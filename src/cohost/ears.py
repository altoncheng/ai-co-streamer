"""Microphone capture, pause detection, and local speech-to-text."""

from __future__ import annotations

import os
import queue
import sys
import threading
from pathlib import Path

import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16_000
FRAME = 480  # 30 ms
TALK_START_FRAMES = 8  # ~240 ms of sound before it counts as "you started talking"

# Whisper sometimes "hears" these in noise or silence.
_HALLUCINATIONS = {
    "", "you", "thank you", "thank you.", "thanks for watching!", "thanks for watching.",
    "bye.", "bye", ".", "so", "okay.", "uh", "um",
}


def find_device(name: str | None, kind: str) -> int | None:
    """Device index whose name contains `name` (case-insensitive). kind: 'input' or 'output'."""
    if name is None:
        return None
    if isinstance(name, int):
        return name
    key = "max_input_channels" if kind == "input" else "max_output_channels"
    for i, d in enumerate(sd.query_devices()):
        if d[key] > 0 and name.lower() in d["name"].lower():
            return i
    raise SystemExit(f"No {kind} device matching '{name}'. List them with: run.bat devices")


class Ears:
    """Splits mic audio into utterances at pauses.

    `deaf` (set by the voice when not on headphones) discards input.
    `talking` is set while you're mid-sentence, so the gremlin can stop and let you speak.
    """

    def __init__(self, pause_seconds: float, sensitivity: float, device=None):
        self.pause_frames = int(pause_seconds * SAMPLE_RATE / FRAME)
        self.sensitivity = sensitivity
        self.device = find_device(device, "input")
        self.deaf = threading.Event()
        self.talking = threading.Event()
        self.utterances: queue.Queue[np.ndarray] = queue.Queue()
        self._frames: queue.Queue[np.ndarray] = queue.Queue()
        self._threshold = 0.01

    def start(self) -> None:
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="float32",
            blocksize=FRAME, device=self.device, callback=self._on_audio,
        )
        self._stream.start()
        threading.Thread(target=self._segment, daemon=True).start()

    def _on_audio(self, indata, frames, time_info, status) -> None:
        self._frames.put(indata[:, 0].copy())

    def _calibrate(self) -> None:
        levels = [_rms(self._frames.get()) for _ in range(50)]  # ~1.5 s
        floor = float(np.median(levels))
        self._threshold = max(floor * self.sensitivity, 0.004)
        print(f"  [ears] room noise {floor:.4f}, speech threshold {self._threshold:.4f}")

    def _segment(self) -> None:
        print("  [ears] measuring room noise, stay quiet for a second...")
        self._calibrate()
        speech: list[np.ndarray] = []
        silent = loud_run = 0
        while True:
            frame = self._frames.get()
            if self.deaf.is_set():
                speech, silent, loud_run = [], 0, 0
                self.talking.clear()
                continue
            loud = _rms(frame) > self._threshold
            if loud:
                speech.append(frame)
                silent = 0
                loud_run += 1
                if loud_run >= TALK_START_FRAMES:
                    self.talking.set()
            elif speech:
                speech.append(frame)
                silent += 1
                loud_run = 0
                too_long = len(speech) * FRAME > 20 * SAMPLE_RATE
                if silent >= self.pause_frames or too_long:
                    audio = np.concatenate(speech)
                    if len(audio) > 0.4 * SAMPLE_RATE:
                        self.utterances.put(audio)
                    speech, silent = [], 0
                    self.talking.clear()


class Transcriber:
    def __init__(self, model_size: str, device: str, threads: int):
        _add_cuda_dlls()
        from faster_whisper import WhisperModel  # slow import; keep it here

        print(f"  [ears] loading Whisper '{model_size}' (first run downloads it)...")
        self.model = None
        if device in ("auto", "cuda"):
            try:
                self.model = WhisperModel(model_size, device="cuda", compute_type="float16")
                print("  [ears] speech-to-text on the NVIDIA GPU")
            except Exception as e:
                if device == "cuda":
                    raise
                print(f"  [ears] GPU not usable ({type(e).__name__}); using CPU")
        if self.model is None:
            self.model = WhisperModel(model_size, device="cpu", compute_type="int8",
                                      cpu_threads=threads)
        self.model.transcribe(np.zeros(SAMPLE_RATE, dtype="float32"))  # warm up

    def transcribe(self, audio: np.ndarray) -> str:
        segments, _ = self.model.transcribe(
            audio, language="en", beam_size=1, vad_filter=True,
            condition_on_previous_text=False,
        )
        text = " ".join(s.text.strip() for s in segments).strip()
        return "" if text.lower() in _HALLUCINATIONS else text


def _add_cuda_dlls() -> None:
    """On Windows, let faster-whisper find the CUDA libraries installed by pip (nvidia-*)."""
    if sys.platform != "win32":
        return
    for site in sys.path:
        nvidia = Path(site) / "nvidia"
        if nvidia.is_dir():
            for bin_dir in nvidia.glob("*/bin"):
                os.add_dll_directory(str(bin_dir))
                os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ["PATH"]


def _rms(frame: np.ndarray) -> float:
    return float(np.sqrt(np.mean(frame * frame)))

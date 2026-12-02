"""Text-to-speech: edge-tts audio, played to one or more output devices, interruptible."""

from __future__ import annotations

import asyncio
import io
import queue
import threading
from collections.abc import Callable, Iterable

import av
import edge_tts
import numpy as np
import sounddevice as sd

from .ears import find_device

RATE = 48_000
BLOCK = 1024


class Mouth:
    def __init__(self, voice: str, rate: str, pitch: str, volume: float,
                 output_devices: list[str] | None):
        self.voice, self.rate, self.pitch, self.volume = voice, rate, pitch, volume
        names = output_devices or [None]
        self.devices = [find_device(n, "output") for n in names]

    def say(self, sentences: Iterable[str], stop, on_sentence: Callable[[str], bool]) -> bool:
        """Speak sentences as they arrive: the next one is voiced while the current one plays.
        `on_sentence` runs just before each one plays; returning False drops the rest.
        Returns False if `stop` cut it off partway. specs/streamed-voice.md

        A plain list of one line works too (one voice request, no streaming)."""
        ready: queue.Queue[tuple[str, np.ndarray] | None] = queue.Queue()
        dropped = threading.Event()      # say nothing more
        interrupted = threading.Event()  # `stop` was seen, even if it has cleared since

        def halted() -> bool:
            if stop.is_set():
                interrupted.set()  # talking over it between sentences ends the line
                dropped.set()
            return dropped.is_set()

        def voice() -> None:
            try:
                for sentence in sentences:  # read to the end even when stopped: cost counting
                    if halted():
                        continue
                    audio = self._synth(sentence)
                    if audio is not None:
                        ready.put((sentence, audio))
            finally:
                ready.put(None)

        threading.Thread(target=voice, daemon=True).start()
        # Wait for the reply to be fully read, so its cost is counted before the next one.
        while (item := ready.get()) is not None:
            if halted():
                continue
            sentence, audio = item
            if not on_sentence(sentence) or not self._play(audio, stop):
                halted()
                dropped.set()
        return not interrupted.is_set()

    def _synth(self, text: str) -> np.ndarray | None:
        try:
            return asyncio.run(asyncio.wait_for(self._edge(text), timeout=8))
        except Exception as e:  # noqa: BLE001 - network blip: skip the line, keep streaming
            print(f"  [mouth] voice failed ({type(e).__name__}); skipping line")
            return None

    async def _edge(self, text: str) -> np.ndarray:
        comm = edge_tts.Communicate(text, self.voice, rate=self.rate, pitch=self.pitch)
        mp3 = bytearray()
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                mp3 += chunk["data"]
        return decode_mp3(bytes(mp3)) * self.volume

    def _play(self, audio: np.ndarray, stop: threading.Event) -> bool:
        threads = [threading.Thread(target=_play_one, args=(audio, d, stop))
                   for d in self.devices]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        return not stop.is_set()


def decode_mp3(data: bytes) -> np.ndarray:
    """MP3 bytes -> mono float32 at RATE."""
    container = av.open(io.BytesIO(data))
    resampler = av.AudioResampler(format="flt", layout="mono", rate=RATE)
    chunks = []
    for frame in container.decode(audio=0):
        chunks.extend(f.to_ndarray().reshape(-1) for f in resampler.resample(frame))
    chunks.extend(f.to_ndarray().reshape(-1) for f in resampler.resample(None))
    container.close()
    return np.concatenate(chunks).astype("float32") if chunks else np.zeros(0, "float32")


def _play_one(audio: np.ndarray, device: int | None, stop: threading.Event) -> None:
    with sd.OutputStream(samplerate=RATE, channels=1, dtype="float32",
                         device=device, blocksize=BLOCK) as out:
        for start in range(0, len(audio), BLOCK):
            if stop.is_set():
                return
            out.write(audio[start:start + BLOCK].reshape(-1, 1))

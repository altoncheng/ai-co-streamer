"""Text-to-speech: edge-tts audio, played to one or more output devices, interruptible."""

from __future__ import annotations

import asyncio
import io
import threading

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

    def say(self, text: str, stop) -> bool:
        """Speak `text`. Returns False if `stop` cut it off partway.

        One voice request per line: lines are 1-2 sentences, and each request costs
        ~1-2 s of network time, so splitting by sentence would leave gaps."""
        audio = self._synth(text)
        if audio is None or stop.is_set():
            return False
        return self._play(audio, stop)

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

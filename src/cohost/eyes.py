"""Takes a picture of the game every few seconds and turns it into one line of description.

By default the picture comes from OBS (one named source, e.g. the Game Capture), so nothing
else on screen is ever sent. Whole-monitor capture is opt-in: EYES_SOURCE = "monitor".
"""

from __future__ import annotations

import base64
import io
import logging
import threading
import time
from collections.abc import Callable

from PIL import Image, ImageStat

Grab = Callable[[], "bytes | None"]


def grab_jpeg(monitor: int, max_width: int) -> bytes:
    """Whole-monitor screenshot. Shows EVERYTHING on that monitor; only used when opted in."""
    import mss

    with getattr(mss, "MSS", mss.mss)() as sct:
        shot = sct.grab(sct.monitors[monitor])
    img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    if img.width > max_width:
        img = img.resize((max_width, round(img.height * max_width / img.width)))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=70)
    return buf.getvalue()


def decode_data_url(url: str) -> bytes:
    """'data:image/jpg;base64,....' -> image bytes."""
    head, sep, data = url.partition(",")
    if not sep or not head.startswith("data:image/") or not head.endswith(";base64"):
        raise ValueError("not an image data URL")
    return base64.b64decode(data)


def is_blank(jpeg: bytes) -> bool:
    """True for a (near) solid black frame, which Game Capture shows when no game is hooked."""
    img = Image.open(io.BytesIO(jpeg)).convert("L")
    img.thumbnail((128, 128))
    stat = ImageStat.Stat(img)
    return stat.mean[0] < 8 and stat.stddev[0] < 4


class ObsGrabber:
    """Pictures of one OBS source via obs-websocket. Returns None (never the monitor) on failure."""

    def __init__(self, source: str, max_width: int, connect: Callable[[], object]):
        self.source = source
        self.max_width = max_width
        self.connect = connect
        self.client = None
        self.down = False

    def __call__(self) -> bytes | None:
        try:
            if self.client is None:
                self.client = self.connect()
            # OBS fits the source inside this box, keeping its shape. A 16:9 box keeps the
            # picture small; an unhooked capture would otherwise fill a huge black box.
            box_height = self.max_width * 9 // 16
            resp = self.client.get_source_screenshot(self.source, "jpg", self.max_width,
                                                     box_height, 70)
            jpeg = decode_data_url(resp.image_data)
        except Exception as e:  # noqa: BLE001 - OBS closed, wrong password, source missing...
            self.client = None
            if not self.down:
                self.down = True
                print(f"  [eyes] can't get '{self.source}' from OBS ({type(e).__name__}); "
                      "no screenshots until it's back")
            return None
        if self.down:
            self.down = False
            print(f"  [eyes] OBS is back; watching '{self.source}'")
        return jpeg


def make_grab(source: str, monitor: int, max_width: int, obs_source: str,
              obs_host: str, obs_port: int, obs_password: str) -> Grab:
    if source == "obs":
        def connect():
            import obsws_python

            # its own error log prints a full traceback; ObsGrabber already says one line
            logging.getLogger("obsws_python").setLevel(logging.CRITICAL)
            return obsws_python.ReqClient(host=obs_host, port=obs_port,
                                          password=obs_password, timeout=3)
        return ObsGrabber(obs_source, max_width, connect)
    if source == "monitor":
        return lambda: grab_jpeg(monitor, max_width)
    raise SystemExit(f'EYES_SOURCE must be "obs" or "monitor", not {source!r} (see settings.py)')


class Eyes:
    def __init__(self, describe: Callable[[bytes, str], str | None],
                 on_line: Callable[[str], None], every: float, grab: Grab,
                 paused: Callable[[], bool]):
        self.describe = describe
        self.on_line = on_line
        self.every = every
        self.grab = grab
        self.paused = paused
        self.previous = ""

    def start(self) -> None:
        threading.Thread(target=self._loop, daemon=True).start()

    def tick(self) -> None:
        """One cycle: grab a frame, skip if none or blank, else describe it."""
        if self.paused():
            return
        try:
            jpeg = self.grab()
            if not jpeg or is_blank(jpeg):
                return
            line = self.describe(jpeg, self.previous)
            if line:
                self.previous = line
                self.on_line(line)
        except Exception as e:  # noqa: BLE001 - eyes must never crash the stream
            print(f"  [eyes] {type(e).__name__}: {e}")

    def _loop(self) -> None:
        while True:
            started = time.time()
            self.tick()
            time.sleep(max(0.5, self.every - (time.time() - started)))

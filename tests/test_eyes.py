"""Eyes see only the game: specs/eyes-game-only.md"""

import base64
import io

import pytest
from PIL import Image

from cohost import eyes


def _jpeg(color, size=(64, 36), noise=False) -> bytes:
    img = Image.new("RGB", size, color)
    if noise:
        for x in range(0, size[0], 3):
            for y in range(0, size[1], 2):
                img.putpixel((x, y), ((x * 7) % 255, (y * 13) % 255, 90))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


GAME = _jpeg((40, 90, 50), noise=True)
BLACK = _jpeg((0, 0, 0))


# --- data URL -------------------------------------------------------------

def test_decode_data_url_returns_image_bytes():
    url = "data:image/jpg;base64," + base64.b64encode(GAME).decode()
    assert eyes.decode_data_url(url) == GAME


def test_decode_rejects_non_image():
    with pytest.raises(ValueError):
        eyes.decode_data_url("data:text/plain;base64,aGk=")
    with pytest.raises(ValueError):
        eyes.decode_data_url("not a data url")


# --- blank frames ---------------------------------------------------------

def test_blank_black_frame():
    assert eyes.is_blank(BLACK)


def test_blank_false_for_game_frame():
    assert not eyes.is_blank(GAME)


# --- one eyes cycle -------------------------------------------------------

def _eyes(grab, paused=False):
    calls, lines = [], []

    def describe(jpeg, previous):
        calls.append(jpeg)
        return "boss fight, low health"

    e = eyes.Eyes(describe, lines.append, every=10, grab=grab, paused=lambda: paused)
    return e, calls, lines


def test_tick_paused_grabs_nothing():
    grabbed = []
    e, calls, _ = _eyes(lambda: grabbed.append(1) or GAME, paused=True)
    e.tick()
    assert grabbed == [] and calls == []


def test_tick_skips_when_grab_returns_nothing():
    e, calls, lines = _eyes(lambda: None)
    e.tick()
    assert calls == [] and lines == []


def test_tick_skips_blank_frame():
    e, calls, lines = _eyes(lambda: BLACK)
    e.tick()
    assert calls == [] and lines == []


def test_tick_describes_frame_and_reports_line():
    e, calls, lines = _eyes(lambda: GAME)
    e.tick()
    assert calls == [GAME]
    assert lines == ["boss fight, low health"]


def test_tick_survives_errors():
    def boom():
        raise RuntimeError("x")
    e, calls, _ = _eyes(boom)
    e.tick()  # must not raise
    assert calls == []


# --- OBS grabber ----------------------------------------------------------

class FakeObs:
    def __init__(self):
        self.asked = []

    def get_source_screenshot(self, name, img_format, width, height, quality):
        self.asked.append((name, img_format, width))

        class R:
            image_data = "data:image/jpg;base64," + base64.b64encode(GAME).decode()
        return R()


def test_obs_asks_for_source():
    obs = FakeObs()
    grab = eyes.ObsGrabber("Game Video Capture", 1024, connect=lambda: obs)
    assert grab() == GAME
    assert obs.asked == [("Game Video Capture", "jpg", 1024)]


def test_obs_down_never_captures_monitor(monkeypatch):
    def monitor_capture(*a, **k):
        raise AssertionError("whole monitor captured")
    monkeypatch.setattr(eyes, "grab_jpeg", monitor_capture)

    def refuse():
        raise ConnectionRefusedError("OBS closed")
    grab = eyes.ObsGrabber("Game Video Capture", 1024, connect=refuse)
    assert grab() is None
    e, calls, _ = _eyes(grab)
    e.tick()
    assert calls == []


def test_obs_logs_once_and_recovers(capsys):
    obs = FakeObs()
    attempts = {"n": 0}

    def connect():
        attempts["n"] += 1
        if attempts["n"] <= 3:
            raise ConnectionRefusedError("OBS closed")
        return obs

    grab = eyes.ObsGrabber("Game Video Capture", 1024, connect=connect)
    assert [grab() for _ in range(3)] == [None, None, None]
    down = capsys.readouterr().out
    assert down.count("\n") == 1
    assert grab() == GAME
    back = capsys.readouterr().out
    assert back.count("\n") == 1
    assert grab() == GAME
    assert capsys.readouterr().out == ""


def test_make_grab_rejects_unknown_source():
    with pytest.raises(SystemExit):
        eyes.make_grab("window", monitor=1, max_width=1024, obs_source="Game",
                       obs_host="localhost", obs_port=4455, obs_password="")

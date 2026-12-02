"""Clip it: specs/clip-markers.md"""

from types import SimpleNamespace

from cohost.clips import heard_clip, save_replay

PHRASES = ["clip that", "clip it"]


def test_clip_phrases_whole_words():
    assert heard_clip("oh my god CLIP THAT!", PHRASES)
    assert heard_clip("clip it, clip it", PHRASES)
    assert not heard_clip("eclipse that", PHRASES)
    assert not heard_clip("the clip was fine", PHRASES)
    assert not heard_clip("clip that", [])


class FakeObs:
    def __init__(self, active):
        self.active, self.saved = active, 0

    def get_replay_buffer_status(self):
        return SimpleNamespace(output_active=self.active)

    def save_replay_buffer(self):
        self.saved += 1


def test_saves_when_replay_buffer_running():
    obs = FakeObs(True)
    ok, message = save_replay(lambda: obs)
    assert ok and obs.saved == 1 and "saved" in message


def test_explains_when_replay_buffer_stopped():
    obs = FakeObs(False)
    ok, message = save_replay(lambda: obs)
    assert not ok and obs.saved == 0 and "Replay Buffer" in message


def test_obs_unreachable_is_reported():
    def boom():
        raise ConnectionRefusedError
    ok, message = save_replay(boom)
    assert not ok and "OBS" in message


def test_connection_is_closed_after_clip():
    obs = FakeObs(True)
    obs.closed = False
    obs.disconnect = lambda: setattr(obs, "closed", True)
    save_replay(lambda: obs)
    assert obs.closed

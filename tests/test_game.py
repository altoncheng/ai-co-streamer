"""Game awareness + per-game notes: specs/game-awareness.md"""

from cohost import game
from cohost.memory import LongTermMemory

FFT = "FINAL FANTASY TACTICS - The Ivalice Chronicles:UnityWndClass:FFT_enhanced.exe"


# --- OBS window setting ---------------------------------------------------

def test_parse_window_title():
    assert game.parse_obs_window(FFT) == "FINAL FANTASY TACTICS - The Ivalice Chronicles"


def test_parse_window_unescapes_colons():
    assert game.parse_obs_window("Halo#3A Reach:Cls:halo.exe") == "Halo: Reach"


def test_parse_window_falls_back_to_exe():
    assert game.parse_obs_window(":SomeClass:my_game.exe") == "my_game"


def test_parse_window_empty_or_malformed():
    assert game.parse_obs_window("") is None
    assert game.parse_obs_window(None) is None
    assert game.parse_obs_window("::") is None


# --- slug -----------------------------------------------------------------

def test_slug_basic():
    assert (game.slug("FINAL FANTASY TACTICS - The Ivalice Chronicles")
            == "final-fantasy-tactics-the-ivalice-chronicles")


def test_slug_strips_unsafe_characters():
    s = game.slug('Halo: Reach / "Remastered"?')
    assert s == "halo-reach-remastered"
    assert game.slug("!!!") != ""


# --- settings vs OBS ------------------------------------------------------

def test_pick_game_setting_wins():
    assert game.pick_game("Sekiro", "FFT") == "Sekiro"


def test_pick_game_falls_back_to_detected():
    assert game.pick_game("", "FFT") == "FFT"
    assert game.pick_game(None, "FFT") == "FFT"


def test_pick_game_none():
    assert game.pick_game("", None) is None


# --- reading from OBS -----------------------------------------------------

class FakeObs:
    def get_input_settings(self, name):
        assert name == "Game Video Capture"

        class R:
            def __init__(self):
                self.input_settings = {"window": FFT, "capture_mode": "window"}
        return R()


def test_detect_game_from_obs():
    found = game.detect_game("Game Video Capture", connect=lambda: FakeObs())
    assert found == "FINAL FANTASY TACTICS - The Ivalice Chronicles"


def test_detect_game_obs_down():
    def refuse():
        raise ConnectionRefusedError
    assert game.detect_game("Game Video Capture", connect=refuse) is None


# --- system prompt --------------------------------------------------------

def test_build_system_order_and_game_section():
    s = game.build_system("PERSONA", "MEMORY", "FFT", "He just recruited Mustadio.")
    assert s.index("PERSONA") < s.index("MEMORY") < s.index("FFT") < s.index("Mustadio")
    assert "spoil" in s.lower()


def test_build_system_without_game():
    s = game.build_system("PERSONA", "MEMORY", None, "")
    assert "PERSONA" in s and "MEMORY" in s
    assert "game you're watching" not in s.lower()


def test_build_system_game_without_notes():
    s = game.build_system("PERSONA", "", "FFT", "")
    assert "FFT" in s and "first time" in s.lower()


# --- notes file -----------------------------------------------------------

def test_notes_save_backup_named_after_file(tmp_path):
    f = tmp_path / "games" / "fft.md"
    f.parent.mkdir()
    f.write_text("old notes", encoding="utf-8")
    notes = LongTermMemory(f, tmp_path / "backups")
    assert notes.save("new notes", stamp="2026-12-01_2100")
    assert (tmp_path / "backups" / "fft_2026-12-01_2100.md").read_text(encoding="utf-8") == "old notes"
    assert f.read_text(encoding="utf-8") == "new notes"
    assert not notes.save("  ", stamp="x")


# --- character sheet (specs/character.md) ----------------------------------

def test_system_includes_character():
    s = game.build_system("PERSONA", "MEMORY", "FFT", "notes", character="I live in his PC.")
    assert s.startswith("# Your character sheet")
    assert s.index("I live in his PC.") < s.index("PERSONA") < s.index("MEMORY") < s.index("FFT")


def test_system_without_character():
    for empty in ("", "   \n"):
        s = game.build_system("PERSONA", "MEMORY", None, "", character=empty)
        assert "character sheet" not in s
    assert "character sheet" not in game.build_system("PERSONA", "MEMORY", None, "")

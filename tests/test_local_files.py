"""Local persona + local settings: specs/local-files.md"""

import importlib.util
import shutil
from pathlib import Path

from cohost.localfiles import copy_if_missing, wake_words

ROOT = Path(__file__).resolve().parents[1]


# --- copy if missing --------------------------------------------------------

def test_copy_creates_from_example(tmp_path):
    example = tmp_path / "persona.example.md"
    example.write_text("You are Gremlin.", encoding="utf-8")
    target = tmp_path / "persona.md"
    assert copy_if_missing(target, example, {"Gremlin": "Bolt"})
    assert target.read_text(encoding="utf-8") == "You are Bolt."


def test_copy_leaves_existing_file_alone(tmp_path):
    example = tmp_path / "persona.example.md"
    example.write_text("generic", encoding="utf-8")
    target = tmp_path / "persona.md"
    target.write_text("my tuned persona", encoding="utf-8")
    assert not copy_if_missing(target, example)
    assert target.read_text(encoding="utf-8") == "my tuned persona"


def test_copy_without_example_does_nothing(tmp_path):
    target = tmp_path / "persona.md"
    assert not copy_if_missing(target, tmp_path / "missing.example.md")
    assert not target.exists()


# --- settings_local.py --------------------------------------------------------

def load_settings(folder: Path, local: str | None):
    shutil.copy(ROOT / "settings.py", folder / "settings.py")
    if local is not None:
        (folder / "settings_local.py").write_text(local, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("settings_under_test", folder / "settings.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_settings_local_overrides_and_sees_defaults(tmp_path):
    s = load_settings(tmp_path, 'MIC_DEVICE = "USB Audio Device"\nWAKE_WORDS = [NAME + "y"]\n')
    assert s.MIC_DEVICE == "USB Audio Device"
    assert s.WAKE_WORDS == [s.NAME + "y"]


def test_settings_defaults_without_local(tmp_path):
    s = load_settings(tmp_path, None)
    assert s.MIC_DEVICE is None
    assert s.OUTPUT_DEVICES is None


def test_settings_unknown_name_is_reported(tmp_path, capsys):
    s = load_settings(tmp_path, 'MIC_DEVICES = "typo"\n')
    assert "MIC_DEVICES" in capsys.readouterr().out
    assert s.MIC_DEVICE is None


# --- wake words -------------------------------------------------------------

def test_wake_words_always_include_name():
    assert wake_words("Bolt", []) == ["Bolt"]
    assert wake_words("Bolt", ["buddy"]) == ["Bolt", "buddy"]


def test_wake_words_no_duplicates():
    assert wake_words("Bolt", ["bolt", "buddy"]) == ["Bolt", "buddy"]


# --- memory size levels: specs/memory-v3.md -----------------------------------

def test_memory_level_light_is_default(tmp_path):
    s = load_settings(tmp_path, None)
    assert s.MEMORY_SIZE == "light"
    assert (s.MEMORY_SECONDS, s.SUMMARY_WORDS, s.KEY_MOMENTS, s.LONG_TERM_WORDS) == (150, 150, 10, 500)


def test_memory_level_rich_and_single_override(tmp_path):
    s = load_settings(tmp_path, 'MEMORY_SIZE = "rich"\nKEY_MOMENTS = 99\n')
    assert (s.MEMORY_SECONDS, s.SUMMARY_WORDS, s.LONG_TERM_WORDS) == (900, 800, 1500)
    assert s.KEY_MOMENTS == 99


# --- character sheet (specs/character.md) ----------------------------------

def test_persona_example_has_character_rules():
    text = (ROOT / "persona.example.md").read_text(encoding="utf-8").lower()
    assert "share something of your own" in text
    assert "never contradict" in text


def test_character_example_has_sections():
    text = (ROOT / "character.example.md").read_text(encoding="utf-8")
    for section in ("Who you are", "Your world", "You and the streamer", "Tastes and opinions",
                    "A flaw", "Something you want", "Running bits", "What you're not"):
        assert section in text
    assert len(text.split()) < 450


def test_character_file_is_gitignored():
    assert "/character.md" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_load_character(tmp_path):
    from cohost.localfiles import load_character
    example = tmp_path / "character.example.md"
    example.write_text("You are {name}.", encoding="utf-8")
    assert load_character(tmp_path / "character.md", example, "Bolt") == "You are Bolt."
    assert (tmp_path / "character.md").exists()
    assert load_character(tmp_path / "none.md", tmp_path / "missing.md", "Bolt") == ""


def test_pre_commit_hook_blocks_private_files():
    hook = (ROOT / ".githooks" / "pre-commit").read_text(encoding="utf-8")
    for pattern in (r"^persona\.md$", r"^character\.md$"):
        assert pattern in hook

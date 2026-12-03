"""Local, gitignored files made from committed examples: specs/local-files.md"""

from __future__ import annotations

from pathlib import Path


def copy_if_missing(path: Path, example: Path, replace: dict[str, str] | None = None) -> bool:
    """Create `path` from `example` if it doesn't exist yet. Never touches an existing file.
    Returns True if it created the file."""
    if path.exists() or not example.exists():
        return False
    text = example.read_text(encoding="utf-8")
    for old, new in (replace or {}).items():
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")
    return True


def wake_words(name: str, extra: list[str]) -> list[str]:
    """NAME is always a wake word; `extra` adds more (case-insensitive duplicates dropped)."""
    words: list[str] = []
    for w in [name, *extra]:
        if w.lower() not in (x.lower() for x in words):
            words.append(w)
    return words


def load_character(path: Path, example: Path, name: str) -> str:
    """The character sheet (specs/character.md): made from the example if missing,
    "" if there is none."""
    copy_if_missing(path, example)
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8").replace("{name}", name).strip()

"""Memory beyond the short transcript window.

StreamSummary: a running "earlier this stream" summary, refreshed every few minutes.
LongTermMemory: memory.md (or a game's notes file), carried between streams, rewritten when
the stream ends.
"""

from __future__ import annotations

import shutil
from pathlib import Path


class StreamSummary:
    def __init__(self, every_seconds: float, start: float = 0.0):
        self.every_seconds = every_seconds
        self.text = ""
        self._last = start

    def due(self, now: float, has_new: bool) -> bool:
        return has_new and now - self._last >= self.every_seconds

    def update(self, text: str, now: float) -> None:
        self.text = text.strip()
        self._last = now


class LongTermMemory:
    def __init__(self, path: Path, backup_dir: Path):
        self.path = path
        self.backup_dir = backup_dir
        self.text = path.read_text(encoding="utf-8").strip() if path.exists() else ""

    def save(self, new_text: str | None, stamp: str) -> bool:
        """Back up the current file, then write `new_text`. Refuses empty text."""
        if not new_text or not new_text.strip():
            return False
        if self.path.exists():
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.path, self.backup_dir / f"{self.path.stem}_{stamp}.md")
        self.path.write_text(new_text.strip(), encoding="utf-8")
        self.text = new_text.strip()
        return True

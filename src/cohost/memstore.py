"""Memory v3: labeled memories, in-stream key moments, scoring. specs/memory-v3.md

A memory is one line:  - date · type · [game ·] imp N · emo N · [pinned ·] [outdated ·] text
The same labels are used for key moments during a stream, so the important ones become
long-term memories at the end without another model call. Pure logic plus one small file.
"""

from __future__ import annotations

import difflib
import re
import shutil
from dataclasses import dataclass, field, replace
from datetime import date as Date
from pathlib import Path

KINDS = ("event", "decision", "promise", "joke", "preference", "insight", "stream", "self")
SEP = " · "
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_IMP = re.compile(r"imp\s*(\d+)", re.IGNORECASE)
_EMO = re.compile(r"emo\s*(\d+)", re.IGNORECASE)
_GAME_BOOST = 0.25
_INSIGHT_FADE = 4  # insights and self-facts fade this many times slower than events
_SLOW_KINDS = ("insight", "self")


@dataclass
class Memory:
    text: str
    kind: str = "event"
    imp: int = 5
    emo: int = 5
    date: str = ""
    game: str = ""
    pinned: bool = False
    outdated: bool = False  # no longer true: kept for history, never loaded
    minute: int | None = field(default=None, compare=False)  # key moments: stream time

    @property
    def words(self) -> int:
        return len(self.text.split())


def _clamp(n: int) -> int:
    return max(1, min(10, n))


def parse_line(line: str) -> Memory | None:
    """A memory line (date and game optional), or None if it isn't one."""
    line = line.strip()
    if line[:2] in ("- ", "* "):
        line = line[2:]
    parts = [p.strip() for p in line.split("·")]
    try:
        i = 0
        day = ""
        if _DATE.fullmatch(parts[0]):
            day, i = parts[0], 1
        kind = parts[i].lower()
        if kind not in KINDS:
            return None
        i += 1
        game = ""
        if not _IMP.fullmatch(parts[i]):
            game, i = parts[i], i + 1
        imp, emo = _IMP.fullmatch(parts[i]), _EMO.fullmatch(parts[i + 1])
        if not imp or not emo:
            return None
        i += 2
        pinned = parts[i].lower() == "pinned"
        i += pinned
        outdated = parts[i].lower() == "outdated"
        i += outdated
        text = SEP.join(parts[i:]).strip()
    except IndexError:
        return None
    if not text:
        return None
    return Memory(text=text, kind=kind, imp=_clamp(int(imp.group(1))),
                  emo=_clamp(int(emo.group(1))), date=day, game=game, pinned=pinned,
                  outdated=outdated)


def format_line(m: Memory) -> str:
    parts = ([m.date] if m.date else []) + [m.kind] + ([m.game] if m.game else [])
    parts += [f"imp {m.imp}", f"emo {m.emo}"] + (["pinned"] if m.pinned else [])
    parts += (["outdated"] if m.outdated else []) + [m.text]
    return "- " + SEP.join(parts)


def parse_lines(text: str | None) -> list[Memory]:
    return [m for m in (parse_line(line) for line in (text or "").splitlines()) if m]


_OUTDATED = re.compile(r"^\s*[-*]?\s*outdated\s*:\s*(?:\([^)]*\)\s*)?(.+?)\s*$", re.IGNORECASE)


def parse_outdated(text: str | None) -> list[str]:
    """`outdated: <text>` lines from the end-of-stream reply: saved memories no longer true."""
    found = (_OUTDATED.match(line) for line in (text or "").splitlines())
    return [f.group(1) for f in found if f]


# --- scoring --------------------------------------------------------------------

def score(m: Memory, today: Date, game: str | None, half_life: float) -> float:
    """Importance and emotion, faded by age, boosted when it's about the current game."""
    base = (m.imp + m.emo) / 20
    age = 0
    if m.date:
        try:
            age = max(0, (today - Date.fromisoformat(m.date)).days)
        except ValueError:
            age = 0
    life = half_life * (_INSIGHT_FADE if m.kind in _SLOW_KINDS else 1)
    s = base * 0.5 ** (age / life)
    if game and m.game and m.game.lower() == game.lower():
        s += _GAME_BOOST
    return s


def select(memories: list[Memory], budget_words: int, today: Date, game: str | None,
           half_life: float) -> list[Memory]:
    """Pinned memories always; then the best-scoring ones that fit the word budget.
    Outdated memories never."""
    memories = [m for m in memories if not m.outdated]
    picked = [m for m in memories if m.pinned]
    used = sum(m.words for m in picked)
    rest = sorted((m for m in memories if not m.pinned),
                  key=lambda m: score(m, today, game, half_life), reverse=True)
    for m in rest:
        if used + m.words <= budget_words:
            picked.append(m)
            used += m.words
    return picked


def render(memories: list[Memory]) -> str:
    """Compact form for the prompt: labels and scores stay on disk."""
    out = []
    for m in memories:
        tag = ", ".join(x for x in (m.date, m.game) if x)
        out.append(f"- ({tag}) {m.text}" if tag else f"- {m.text}")
    return "\n".join(out)


# --- in-stream key moments --------------------------------------------------------

class KeyMoments:
    """Moments the co-host must not lose track of, kept all stream up to `limit`."""

    def __init__(self, limit: int):
        self.limit = limit
        self.items: list[Memory] = []

    def add(self, moments: list[Memory], minute: int) -> None:
        for m in moments:
            self.items.append(replace(m, minute=minute))
        while len(self.items) > max(0, self.limit):
            weakest = min(self.items, key=lambda m: m.imp + m.emo)  # oldest wins a tie
            self.items.remove(weakest)

    def render(self) -> str:
        return "\n".join(f"- at {m.minute // 60}:{m.minute % 60:02d} {m.text}"
                         for m in self.items)

    def promotable(self, min_imp: int) -> list[Memory]:
        return [m for m in self.items if m.imp >= min_imp]


def parse_summary(text: str) -> tuple[str, list[Memory]]:
    """Split the summarizer's reply into (summary, key moments)."""
    found = re.search(r"(?im)^\s*MOMENTS:\s*$", text)
    head, tail = (text[:found.start()], text[found.end():]) if found else (text, "")
    summary = re.sub(r"(?i)^\s*SUMMARY:\s*", "", head.strip()).strip()
    return summary, parse_lines(tail)


# --- the file -----------------------------------------------------------------------

def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


class MemoryStore:
    """memories.md: hand-editable. New memories are appended; near-duplicates are merged
    into the existing line. Any other line (headings, notes, hand edits) is kept as-is."""

    MERGE_SIMILARITY = 0.85
    OUTDATED_SIMILARITY = 0.8

    def __init__(self, path: Path, backup_dir: Path):
        self.path = path
        self.backup_dir = backup_dir
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        self.lines = text.splitlines()
        self._changed = False  # marked outdated, not yet saved
        self._just_outdated: set[int] = set()  # lines marked outdated by this stream

    @property
    def memories(self) -> list[Memory]:
        return [m for m in (parse_line(line) for line in self.lines) if m]

    def stream_count(self) -> int:
        return sum(m.kind == "stream" for m in self.memories)

    def _find_duplicate(self, new: Memory) -> int | None:
        for i, line in enumerate(self.lines):
            if i in self._just_outdated:
                continue  # "not X" mustn't merge into the X it just replaced
            old = parse_line(line)
            if old and old.kind == new.kind and old.game.lower() == new.game.lower():
                ratio = difflib.SequenceMatcher(None, _norm(old.text), _norm(new.text)).ratio()
                if ratio >= self.MERGE_SIMILARITY:
                    return i
        return None

    def mark_outdated(self, texts: list[str]) -> int:
        """Label the closest matching memory outdated, for each text. Pinned ones are the
        streamer's and are left alone. Saved by the next add(). Returns how many were marked."""
        marked = 0
        for text in texts:
            best, best_ratio = None, self.OUTDATED_SIMILARITY
            for i, line in enumerate(self.lines):
                m = parse_line(line)
                if not m or m.pinned or m.outdated:
                    continue
                ratio = difflib.SequenceMatcher(None, _norm(m.text), _norm(text)).ratio()
                if ratio >= best_ratio:
                    best, best_ratio = i, ratio
            if best is not None:
                old = parse_line(self.lines[best])
                self.lines[best] = format_line(replace(old, outdated=True))
                marked += 1
                self._changed = True
                self._just_outdated.add(best)
        return marked

    def add(self, new: list[Memory], stamp: str) -> int:
        """Append new memories (merging near-duplicates). Returns how many lines were added.
        Backs up the old file first; writes nothing if nothing changed."""
        if not new and not self._changed:
            return 0
        lines = self.lines
        added = 0
        for m in new:
            i = self._find_duplicate(m)
            if i is None:
                lines.append(format_line(m))
                added += 1
            else:
                old = parse_line(lines[i])
                lines[i] = format_line(replace(
                    old, imp=max(old.imp, m.imp), emo=max(old.emo, m.emo),
                    date=max(old.date, m.date), pinned=old.pinned or m.pinned,
                    outdated=False))
        if self.path.exists():
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.path, self.backup_dir / f"{self.path.stem}_{stamp}.md")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self._changed = False
        return added


# --- migration from memory.md (v2) ----------------------------------------------------

_SECTIONS = (  # heading keyword -> (type, imp, emo, pinned)
    ("about", ("preference", 7, 3, True)),
    ("joke", ("joke", 5, 6, False)),
    ("nickname", ("joke", 5, 6, False)),
    ("promise", ("promise", 6, 4, False)),
    ("goal", ("promise", 6, 4, False)),
    ("recent stream", ("stream", 4, 4, False)),
    ("game", ("event", 5, 4, False)),
    ("opinion", ("preference", 4, 3, False)),
)


def migrate(old_text: str, today: str) -> list[Memory]:
    """Turn a v2 memory.md into memories. 'About him' becomes pinned; placeholders skipped."""
    out: list[Memory] = []
    kind, imp, emo, pinned = "event", 5, 4, False
    for raw in old_text.splitlines():
        line = raw.strip()
        if line.startswith("#"):
            heading = line.lstrip("#").strip().lower()
            kind, imp, emo, pinned = next(
                (v for k, v in _SECTIONS if k in heading), ("event", 5, 4, False))
            continue
        if line[:2] not in ("- ", "* "):
            continue
        text = line[2:].strip()
        if not text or text.startswith("("):
            continue
        found = _DATE.match(text)
        out.append(Memory(text=text, kind=kind, imp=imp, emo=emo,
                          date=found.group(0) if found else today, pinned=pinned))
    return out

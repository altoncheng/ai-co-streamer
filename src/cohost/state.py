"""Live state: a mood that drifts, a guess at how he's doing, the game's phase.
specs/live-state.md. Pure logic, no API calls; unit-tested in tests/test_live_state.py."""

from __future__ import annotations

import re
import threading
from collections import deque
from typing import ClassVar

PHASES = ("play", "tense", "menu", "loading", "cutscene", "dead", "win")
BREAKPOINTS = frozenset({"menu", "loading", "cutscene", "dead", "win"})  # finding 20
_PHASE_WORDS = {
    "play": "playing", "tense": "in a tense moment", "menu": "in a menu",
    "loading": "on a loading screen", "cutscene": "watching a cutscene",
    "dead": "on a death screen", "win": "on a win screen",
}
_TAG = re.compile(r"\[(\w+)\]")
_END_TAG = re.compile(r"\s*\[(\w+)\]\s*$")

DEATH_WINDOW = 600.0   # deaths counted over the last 10 minutes
QUIET_WINDOW = 120.0   # "focused" if he's said almost nothing for this long while playing
QUIET_WORDS = 5
HYPED_SECONDS = 60.0
FRUSTRATED_ENERGY = 0.25  # its energy is held at or below this while he's frustrated


def parse_eyes(line: str) -> tuple[str, bool, str]:
    """An eyes line is: optional "!" (big moment), optional [phase] tag, in either order, then
    the text. Returns (text, big, phase). Only known phase tags are read and stripped; with no
    tag the phase is "" (unknown: keep the last one)."""
    rest = line.strip()
    big, phase = False, ""
    for _ in range(2):
        if rest.startswith("!"):
            big, rest = True, rest[1:].lstrip()
        m = _TAG.match(rest)
        if m and m.group(1).lower() in PHASES:
            phase = m.group(1).lower()
            rest = rest[m.end():].lstrip()
    # The eyes model sometimes puts the tag last instead ("... [cutscene]"): read that too,
    # unless a tag at the start already said. Strip it either way, so it never reaches the
    # transcript.
    m = _END_TAG.search(rest)
    if m and m.group(1).lower() in PHASES:
        phase = phase or m.group(1).lower()
        rest = rest[:m.start()].rstrip()
    return rest, big, phase


def eyes_line(raw: str) -> tuple[str, bool, str]:
    """What goes into the transcript for an eyes line: no tags, "(big moment) " if big."""
    text, big, phase = parse_eyes(raw)
    return (f"(big moment) {text}" if big else text), big, phase


class StreamerState:
    """A best guess at how he's doing, from the eyes' phases and how much he talks."""

    def __init__(self, started: float, frustrated_deaths: int = 3,
                 stale_seconds: float = 60.0):
        self.started = started
        self.frustrated_deaths = frustrated_deaths
        self.stale_seconds = stale_seconds  # an unconfirmed phase falls back to "play"
        self._phase = "play"
        self._seen: float | None = None
        self._alive = True  # played since the last death: a new death can count
        self._deaths: deque[float] = deque()
        self._last_win: float | None = None
        self._speech: deque[tuple[float, int]] = deque()

    def phase(self, now: float) -> str:
        """The last phase the eyes saw, or "play" if they haven't confirmed it lately (eyes
        paused, errors, blank frames): a stuck "tense" mustn't hold lines forever."""
        if self._seen is None or now - self._seen > self.stale_seconds:
            return "play"
        return self._phase

    def at_breakpoint(self, now: float) -> bool:
        return self.phase(now) in BREAKPOINTS

    def observe(self, phase: str, now: float) -> None:
        """A new eyes line ("" = no tag: the last phase still holds). A death counts once, and
        only after some play since the last one, so a slipped tag or a game-over menu doesn't
        count it twice. A win counts when the phase changes to it."""
        self._seen = now
        if not phase:
            return
        if phase == "dead" and self._phase != "dead" and self._alive:
            self._deaths.append(now)
            self._alive = False
        elif phase in ("play", "tense"):
            self._alive = True
        if phase == "win" and self._phase != "win":
            self._last_win = now
        self._phase = phase

    def heard(self, text: str, now: float) -> None:
        self._speech.append((now, len(text.split())))
        self._prune_speech(now)

    def _prune_speech(self, now: float) -> None:
        while self._speech and now - self._speech[0][0] > QUIET_WINDOW:
            self._speech.popleft()

    def deaths(self, now: float) -> int:
        while self._deaths and now - self._deaths[0] > DEATH_WINDOW:
            self._deaths.popleft()
        return len(self._deaths)

    def _quiet(self, now: float) -> bool:
        if now - self.started < QUIET_WINDOW:
            return False  # too early to tell
        self._prune_speech(now)
        return sum(n for _, n in self._speech) < QUIET_WORDS

    def label(self, now: float) -> str:
        """Checked in this order (specs/live-state.md)."""
        phase = self.phase(now)
        if self.deaths(now) >= self.frustrated_deaths:
            return "frustrated"
        if self._last_win is not None and now - self._last_win <= HYPED_SECONDS:
            return "hyped"
        if phase == "tense" or (phase == "play" and self._quiet(now)):
            return "focused"
        if phase in BREAKPOINTS:
            return "on a break"
        return "relaxed"

    def detail(self, now: float) -> str:
        label = self.label(now)
        if label == "frustrated":
            return f"frustrated ({self.deaths(now)} deaths in the last 10 minutes)"
        if label == "hyped":
            return "hyped (just won)"
        return label


class Mood:
    """Two dials (finding 18): valence -1..1 (unpleasant..pleasant), energy 0..1 (calm..
    excited). Events nudge it; it drifts back to the baseline with a half-life (finding 17)."""

    NUDGES: ClassVar[dict[str, tuple[float, float]]] = {
        "win": (0.5, 0.4), "big": (0.0, 0.3), "dead": (-0.2, -0.15)}

    def __init__(self, baseline: tuple[float, float], half_life: float, now: float):
        self.baseline = baseline
        self.half_life = half_life
        self._v, self._e = baseline
        self._at = now

    def at(self, now: float) -> tuple[float, float]:
        k = 0.5 ** (max(0.0, now - self._at) / self.half_life) if self.half_life > 0 else 0.0
        bv, be = self.baseline
        return bv + (self._v - bv) * k, be + (self._e - be) * k

    def event(self, kind: str, now: float) -> None:
        v, e = self.at(now)
        dv, de = self.NUDGES[kind]
        self._v = min(1.0, max(-1.0, v + dv))
        self._e = min(1.0, max(0.0, e + de))
        self._at = now

    def cap_energy(self, now: float, cap: float) -> None:
        v, e = self.at(now)
        self._v, self._e, self._at = v, min(e, cap), now

    def word(self, now: float, frustrated: bool) -> str:
        """Calm concern while he's frustrated, never excitement (finding 19)."""
        if frustrated:
            return "sympathetic"
        v, e = self.at(now)
        if e >= 0.55:
            return "excited" if v >= 0 else "tense"
        if v >= 0.2:
            return "content"
        return "calm" if v > -0.2 else "down"


class LiveState:
    """The streamer guess plus the mood, fed by the eyes thread and read by the main loop.
    Thread-safe."""

    def __init__(self, started: float, baseline: tuple[float, float] = (0.3, 0.3),
                 half_life: float = 180.0, frustrated_deaths: int = 3,
                 stale_seconds: float = 60.0):
        self.streamer = StreamerState(started, frustrated_deaths, stale_seconds)
        self.mood = Mood(baseline, half_life, started)
        self._lock = threading.Lock()

    def phase(self, now: float) -> str:
        with self._lock:
            return self.streamer.phase(now)

    def on_eyes(self, phase: str, big: bool, now: float) -> None:
        with self._lock:
            s = self.streamer
            before, deaths = s.phase(now), s.deaths(now)
            s.observe(phase, now)
            if s.deaths(now) > deaths:
                self.mood.event("dead", now)
            elif phase == "win" and before != "win":
                self.mood.event("win", now)
            elif big and s.phase(now) not in ("dead", "win"):
                self.mood.event("big", now)  # not on a death screen: calm concern there
            if s.label(now) == "frustrated":
                self.mood.cap_energy(now, FRUSTRATED_ENERGY)

    def heard(self, text: str, now: float) -> None:
        with self._lock:
            self.streamer.heard(text, now)

    def right_now(self, now: float) -> str:
        """One line for the line prompt: a hint for tone, not a topic."""
        with self._lock:
            s = self.streamer
            label = s.label(now)
            who = "he's on a break" if label == "on a break" else f"he seems {s.detail(now)}"
            mood = self.mood.word(now, label == "frustrated")
            return (f"Right now (a guess): {who}, {_PHASE_WORDS[s.phase(now)]}. "
                    f"Your mood: {mood}.")

    def summary(self, now: float) -> str:
        """Short form for the log: label · phase · mood."""
        with self._lock:
            label = self.streamer.label(now)
            mood = self.mood.word(now, label == "frustrated")
            return f"{label} · {self.streamer.phase(now)} · mood {mood}"

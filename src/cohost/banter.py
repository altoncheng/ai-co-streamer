"""Pure logic: what the co-host remembers, when it talks, and what it costs.

No audio, no network. Everything here is unit-tested in tests/test_banter.py.
"""

from __future__ import annotations

import re
import threading
from collections import deque
from dataclasses import dataclass, field

from .state import BREAKPOINTS

BREAK_QUIET_SECONDS = 3.0  # at a breakpoint, a held line waits until he's this quiet

SCREEN = "[screen] "
SELF = "[you said] "

PASS = "(pass)"
_ONLY_SPEAK = (
    "Only speak if you have one of these: an answer to something he asked or wondered about, "
    "a question you actually want answered (usually a follow-up on what he just said or did), "
    "an idea, a joke worth making, or a real insight about what you heard or saw. "
    "Comfortable silence is good; a friend watching doesn't "
    "comment on everything. Don't state the obvious or just agree. If you have nothing like "
    f"that, reply exactly: {PASS}"
)
CUES = {
    "direct": "He just spoke to you directly. Answer him.",
    "asked": ("He may be talking to you: he asked a question or said \"you\". If he's asking "
              "or telling you something, answer him. If he's talking to himself, his chat or "
              f"someone else: {_ONLY_SPEAK}"),
    "reply": f"He just paused. {_ONLY_SPEAK}",
    "idle": ("He's been quiet for a while, playing. Only speak if something on screen is "
             f"genuinely worth a comment. {_ONLY_SPEAK}"),
    # specs/presence-pacing.md: the longer it's been quiet, the lower the bar.
    "react": ("Something big just happened on screen (the last [screen] line). React to him "
              "the way a friend watching would, talking to him, not about him: a few words, at most one short sentence (\"Oof.\", "
              "\"No way!\", \"Ha, called it.\"). Don't describe what happened. If it isn't "
              f"actually big, or he's already talking about it, reply exactly: {PASS}"),
    "checkin": ("You haven't said anything for a couple of minutes. A friend hanging out says "
                "something small now and then so it doesn't feel like they left: a light "
                "comment, a question about what he's doing or planning, a reaction to the "
                "game. One or two short sentences. Don't narrate the screen. If he's in the "
                f"middle of something intense, reply exactly: {PASS}"),
    "reflect": ("It's a calm stretch. If you've noticed something about him over this stream "
                "or past ones, share it like a friend would, in a sentence or two: how he "
                "seems to feel, a pattern in how he plays, how he's changed, a callback to "
                "something earlier. Ground it in the summary, key moments, memories or "
                "transcript; never invent. Keep it warm, not a lecture. If he's mid-action or "
                f"there's nothing real to say, reply exactly: {PASS}"),
}
# A question (Whisper adds the "?") or "you"/"your"/"ya": he may be talking to the co-host.
_ADDRESSED = re.compile(r"\?|\b(?:you(?:rs?|rself)?|ya)\b", re.IGNORECASE)


def looks_addressed(text: str) -> bool:
    """Speech that might be aimed at the co-host. The model makes the final call (CUES)."""
    return bool(_ADDRESSED.search(text))


_PASS_WORDS = {"pass", "silence", "silent", "stay quiet", "nothing", "..."}


def build_line_prompt(earlier: str, moments: str, transcript: str, cue: str,
                      right_now: str = "") -> list[dict]:
    """The user message for a line. The stream summary and key moments change only every few
    minutes, so they go first in their own cacheable block; the recent transcript follows,
    then the live-state hint (specs/live-state.md), then the cue."""
    context = ""
    if earlier:
        context += f"Earlier this stream (summary):\n<earlier>\n{earlier}\n</earlier>\n\n"
    if moments:
        context += ("Key moments this stream (keep track of these):\n"
                    f"<moments>\n{moments}\n</moments>\n")
    hint = f"{right_now}\n\n" if right_now else ""
    recent = (f"Recent stream, oldest first:\n<transcript>\n{transcript}\n</transcript>\n\n"
              f"{hint}{cue}")
    blocks: list[dict] = []
    if context:
        blocks.append({"type": "text", "text": context.strip(),
                       "cache_control": {"type": "ephemeral"}})
    blocks.append({"type": "text", "text": recent})
    return blocks


def is_pass(text: str | None) -> bool:
    """True if the model chose to stay quiet (see CUES), or said nothing at all."""
    t = (text or "").strip().lower().strip("()[]*_\"'`").rstrip(".!").strip("()[]*_ ")
    return t in _PASS_WORDS or not t


class Transcript:
    """Rolling memory of the last `memory_seconds` of the stream. Thread-safe."""

    def __init__(self, memory_seconds: float):
        self.memory_seconds = memory_seconds
        self._lines: deque[tuple[float, str]] = deque()
        self._last_screen: float | None = None
        self._expired: list[str] = []
        self._lock = threading.Lock()

    def add(self, text: str, now: float) -> None:
        text = text.strip()
        if text:
            with self._lock:
                self._lines.append((now, text))

    def add_cohost(self, text: str, now: float) -> None:
        self.add(SELF + text, now)

    def add_screen(self, text: str, now: float) -> None:
        if text.strip():
            self.add(SCREEN + text.strip(), now)
            self._last_screen = now

    def has_screen_since(self, t: float) -> bool:
        return self._last_screen is not None and self._last_screen > t

    def text(self, now: float) -> str:
        with self._lock:
            self._prune(now)
            return "\n".join(line for _, line in self._lines)

    def take_expired(self, now: float) -> list[str]:
        """Lines that aged out of the short window since the last call (for the summary)."""
        with self._lock:
            self._prune(now)
            out, self._expired = self._expired, []
            return out

    def _prune(self, now: float) -> None:
        while self._lines and now - self._lines[0][0] > self.memory_seconds:
            self._expired.append(self._lines.popleft()[1])


class BigMoment:
    """The latest big moment the eyes saw, handed from the eyes thread to the main loop."""

    def __init__(self) -> None:
        self._at: float | None = None
        self._lock = threading.Lock()

    def mark(self, now: float) -> None:
        with self._lock:
            self._at = now

    def take(self, now: float, policy: BanterPolicy) -> bool:
        """True (and cleared) if it's time to react. Kept while fresh but in the cooldown;
        dropped once older than the react window."""
        with self._lock:
            if self._at is None:
                return False
            if now - self._at > policy.react_window:
                self._at = None
                return False
            if not policy.should_react(now, self._at):
                return False
            self._at = None
            return True


@dataclass
class BanterPolicy:
    """Decides whether the co-host speaks."""

    cooldown_seconds: float
    reply_chance: float
    wake_words: list[str] = field(default_factory=list)
    idle_seconds: float = 12.0
    muted: bool = False
    check_in_seconds: float = 0    # its own silence before a lighter idle prompt; 0 = off
    reflect_seconds: float = 0     # gap between reflective lines; 0 = off
    react_window: float = 8.0      # a big moment older than this is too late to react to
    reflect_retry: float = 90.0    # after a reflection passes, other idle prompts get a turn
    started: float = 0.0           # stream start: the timers count from here at first
    breakpoint_wait: float = 0     # check-ins/reflections wait up to this for a break; 0 = off
    _last_reply: float | None = None
    _last_idle_try: float | None = None
    _last_reflect: float | None = None
    _last_reflect_try: float | None = None

    def mark_replied(self, now: float) -> None:
        self._last_reply = now

    def mark_idle_try(self, now: float) -> None:
        """It considered an idle comment (spoken or not). Without this, a pass leaves the idle
        check true, and it asks the API again on every loop."""
        self._last_idle_try = now

    def mark_reflected(self, now: float) -> None:
        """A reflective line was spoken (a pass doesn't count: it tries again later)."""
        self._last_reflect = now

    def idle_cue(self, now: float, phase: str = "play") -> str:
        """Which prompt an idle turn gets: the longer it's been quiet, the lower the bar.
        Check-ins and reflections wait for a breakpoint in the game (specs/live-state.md)."""
        for cue, due in self._due(now):
            if not self._waits(now, due, phase):
                return cue  # a held reflection doesn't block a check-in that's waited enough
        return "idle"

    def _due(self, now: float) -> list[tuple[str, float]]:
        """Non-urgent cues that are due, most important first, with when each became due."""
        due: list[tuple[str, float]] = []
        reflect_at = (self._last_reflect if self._last_reflect is not None
                      else self.started) + self.reflect_seconds
        if self._last_reflect_try is not None:
            reflect_at = max(reflect_at, self._last_reflect_try + self.reflect_retry)
        if self.reflect_seconds and now >= reflect_at:
            due.append(("reflect", reflect_at))
        checkin_at = (self._last_reply if self._last_reply is not None
                      else self.started) + self.check_in_seconds
        if self.check_in_seconds and now >= checkin_at:
            due.append(("checkin", checkin_at))
        return due

    def _waits(self, now: float, due: float, phase: str) -> bool:
        """Hold a non-urgent line until a breakpoint: up to `breakpoint_wait` seconds during
        play, twice that mid-fight. Off when breakpoint_wait is 0."""
        if not self.breakpoint_wait or phase in BREAKPOINTS:
            return False
        limit = self.breakpoint_wait * (2 if phase == "tense" else 1)
        return now - due < limit

    def break_ready(self, now: float, last_heard: float, phase: str) -> bool:
        """A breakpoint arrived while a check-in or reflection is held: take an idle turn now,
        without waiting for a new screen line or the usual idle gap (a menu or death screen
        may only last seconds). Tries at most once per `idle_seconds`."""
        if self.muted or not self.breakpoint_wait or phase not in BREAKPOINTS:
            return False
        if now - last_heard < BREAK_QUIET_SECONDS:
            return False  # he's talking
        if self._last_idle_try is not None and now - self._last_idle_try < self.idle_seconds:
            return False
        return bool(self._due(now))

    def start_idle(self, now: float, phase: str = "play") -> str:
        """An idle turn starts: record the try and pick its prompt."""
        self.mark_idle_try(now)
        cue = self.idle_cue(now, phase)
        if cue == "reflect":
            self._last_reflect_try = now
        return cue

    def start_react(self, now: float) -> None:
        """A reaction starts. Counts as an idle try too, so a pass doesn't make the same
        big moment's screen line trigger an idle turn right after."""
        self.mark_idle_try(now)

    def should_react(self, now: float, moment_at: float) -> bool:
        """A big moment was just seen: react if it's fresh and it isn't too soon after its
        last line."""
        if self.muted or now - moment_at > self.react_window:
            return False
        return self._last_reply is None or now - self._last_reply >= self.cooldown_seconds

    @property
    def last_reply(self) -> float:
        return self._last_reply if self._last_reply is not None else 0.0

    @property
    def idle_since(self) -> float:
        """Only screen changes after this are new for an idle comment."""
        return max(self.last_reply, self._last_idle_try or 0.0)

    def heard_wake_word(self, latest: str) -> bool:
        return any(
            re.search(rf"\b{re.escape(w)}\b", latest, re.IGNORECASE) for w in self.wake_words
        )

    def cue_for(self, latest: str) -> str:
        """Which CUES entry fits what he just said."""
        if self.heard_wake_word(latest):
            return "direct"
        return "asked" if looks_addressed(latest) else "reply"

    def should_reply(self, now: float, latest: str, roll: float, forced: bool = False) -> bool:
        """After the streamer pauses. `roll` is random in [0, 1), passed in for testability."""
        if self.muted:
            return False
        if forced or self.heard_wake_word(latest) or looks_addressed(latest):
            return True
        if self._last_reply is not None and now - self._last_reply < self.cooldown_seconds:
            return False
        return roll < self.reply_chance

    def should_idle_talk(self, now: float, last_heard: float, new_screen: bool) -> bool:
        """When the streamer has gone quiet: comment on the game if something changed."""
        if self.muted or not new_screen:
            return False
        if now - last_heard < self.idle_seconds:
            return False
        return now - self.idle_since >= self.idle_seconds


@dataclass
class SpendTracker:
    """Adds up dollars from API token usage and enforces a per-session cap. Thread-safe."""

    cap_dollars: float
    input_per_mtok: float
    output_per_mtok: float
    cache_read_per_mtok: float = 0.0
    cache_write_per_mtok: float = 0.0
    spent: float = 0.0
    calls: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, input_tokens: int, output_tokens: int,
            cache_read_tokens: int = 0, cache_write_tokens: int = 0) -> None:
        cost = (
            input_tokens * self.input_per_mtok
            + output_tokens * self.output_per_mtok
            + cache_read_tokens * self.cache_read_per_mtok
            + cache_write_tokens * self.cache_write_per_mtok
        ) / 1_000_000
        with self._lock:
            self.calls += 1
            self.spent += cost

    @property
    def over_cap(self) -> bool:
        return self.spent >= self.cap_dollars


_SENTENCE = re.compile(r"[^.!?]+[.!?]+|[^.!?]+$")


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE.findall(text) if s.strip()]


def trim_reply(text: str, max_sentences: int, name: str = "") -> str:
    """Strip echoed labels and quotes, then keep at most N sentences."""
    return " ".join(split_sentences(strip_labels(text, name))[:max_sentences])


def strip_labels(text: str, name: str = "") -> str:
    """Remove a "[you said]" / "Name:" label and quotes the model sometimes echoes."""
    text = text.strip()
    for label in (SELF.strip(), SCREEN.strip()):
        if text.startswith(label):
            text = text[len(label):].strip()
    if name and text.lower().startswith(name.lower() + ":"):
        text = text[len(name) + 1:].strip()
    return text.strip('"“”').strip()


# A sentence ends at . ! or ? (plus closing quotes/brackets) followed by whitespace.
_SENTENCE_END = re.compile(r"[.!?]+[\"”')\]]*\s+")


class SentenceStream:
    """Turns a reply streamed in pieces into whole sentences as soon as each one ends,
    so the voice can start on the first while the rest is still being written."""

    def __init__(self, max_sentences: int, name: str = ""):
        self.max_sentences = max_sentences
        self.name = name
        self.count = 0
        self._buffer = ""

    @property
    def done(self) -> bool:
        return self.count >= self.max_sentences

    def feed(self, delta: str) -> list[str]:
        self._buffer += delta
        out = []
        while not self.done and (end := _SENTENCE_END.search(self._buffer)):
            sentence, self._buffer = self._buffer[:end.end()], self._buffer[end.end():]
            out += self._emit(sentence)
        return out

    def flush(self) -> list[str]:
        rest, self._buffer = self._buffer, ""
        return [] if self.done else self._emit(rest)

    def _emit(self, sentence: str) -> list[str]:
        if self.count == 0:
            sentence = strip_labels(sentence, self.name)  # echoed labels come first
        sentence = sentence.strip().strip('"“”').strip()
        if not sentence:
            return []
        self.count += 1
        return [sentence]

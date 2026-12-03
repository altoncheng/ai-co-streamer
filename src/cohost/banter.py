"""Pure logic: what the co-host remembers, when it talks, and what it costs.

No audio, no network. Everything here is unit-tested in tests/test_banter.py.
"""

from __future__ import annotations

import re
import threading
from collections import deque
from dataclasses import dataclass, field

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
}
# A question (Whisper adds the "?") or "you"/"your"/"ya": he may be talking to the co-host.
_ADDRESSED = re.compile(r"\?|\b(?:you(?:rs?|rself)?|ya)\b", re.IGNORECASE)


def looks_addressed(text: str) -> bool:
    """Speech that might be aimed at the co-host. The model makes the final call (CUES)."""
    return bool(_ADDRESSED.search(text))


_PASS_WORDS = {"pass", "silence", "silent", "stay quiet", "nothing", "..."}


def build_line_prompt(earlier: str, moments: str, transcript: str, cue: str) -> list[dict]:
    """The user message for a line. The stream summary and key moments change only every few
    minutes, so they go first in their own cacheable block; the recent transcript follows."""
    context = ""
    if earlier:
        context += f"Earlier this stream (summary):\n<earlier>\n{earlier}\n</earlier>\n\n"
    if moments:
        context += ("Key moments this stream (keep track of these):\n"
                    f"<moments>\n{moments}\n</moments>\n")
    recent = f"Recent stream, oldest first:\n<transcript>\n{transcript}\n</transcript>\n\n{cue}"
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


@dataclass
class BanterPolicy:
    """Decides whether the co-host speaks."""

    cooldown_seconds: float
    reply_chance: float
    wake_words: list[str] = field(default_factory=list)
    idle_seconds: float = 12.0
    muted: bool = False
    _last_reply: float | None = None
    _last_idle_try: float | None = None

    def mark_replied(self, now: float) -> None:
        self._last_reply = now

    def mark_idle_try(self, now: float) -> None:
        """It considered an idle comment (spoken or not). Without this, a pass leaves the idle
        check true, and it asks the API again on every loop."""
        self._last_idle_try = now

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

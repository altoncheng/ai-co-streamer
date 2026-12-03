"""Calls Claude: the gremlin's next line, screen descriptions, and memory upkeep."""

from __future__ import annotations

import base64
import random
from collections.abc import Iterator

import anthropic

from .banter import (
    CUES,
    SentenceStream,
    SpendTracker,
    build_line_prompt,
    is_pass,
    split_sentences,
    trim_reply,
)
from .game import build_system
from .state import parse_eyes

EYES_PROMPT = (
    "You are the eyes of a live-stream co-host. In one short line (under 25 words), "
    "say what's happening in this game right now that's worth reacting to: actions, "
    "mistakes, danger, wins, menus, deaths, notable text. Be concrete. "
    "If nothing changed from the previous line, reply exactly: same. "
    'Start the line with "!" only for a big moment: the player dies or wins, a boss or '
    "major enemy appears, a big surprise or twist. Most lines aren't."
)
# Added when LIVE_STATE is on (specs/live-state.md).
EYES_PHASES = (
    " Then always one tag for the game's phase: [play] normal play, [tense] fight, chase, "
    "timer or danger, [menu] menu, inventory, map or pause, [loading] loading screen, "
    "[cutscene] cutscene or dialogue scene, [dead] death or game-over screen, [win] victory, "
    "boss beaten or level clear. Example: ! [dead] Knocked off the ledge by the boss."
)

LABELS = """Each moment or memory is one line in exactly this format:
- <type> · imp <1-10> · emo <1-10> · <one short sentence>
imp = how much it will matter later. emo = how strongly he reacted (1 calm, 10 yelling)."""

SUMMARY_PROMPT = """You keep the running memory for a live-stream AI co-host. Two jobs:
1. Merge the new transcript lines into the summary of the stream so far: what happened in \
the game, his mood, the flow. Drop filler. Under {words} words, plain sentences, oldest first.
2. From the NEW lines only, pick out 0-5 key moments the co-host must not lose track of: \
decisions and choices he made, deaths, wins, discoveries, promises, strong reactions, new \
running jokes. Skip anything minor. Types: event, decision, promise, joke, preference.

""" + LABELS + """

Reply in exactly this format:
SUMMARY:
<the updated summary>

MOMENTS:
<moment lines, or nothing>"""

REMEMBER_PROMPT = """You keep the long-term memory of a live-stream AI co-host called {name}. \
The stream just ended. Write the NEW memories worth keeping from it.

""" + LABELS + """
Types: event, decision, promise, joke, preference, stream, self.

Rules:
- Always include exactly one `stream` line: one sentence on what today's stream was.
- Add running jokes and nicknames, promises (new, kept or broken), his preferences and \
opinions, and big moments, but only if they're not already in the saved memories you're \
given. Those are already kept; don't repeat them.
- `self`: new things {name} said about itself on stream (an opinion, a taste, a bit of its \
world or a running bit of its own), written like "{name} thinks fog in games is cheating". \
Only if it's not already in its character sheet or the saved memories. Not what he said.
- Only record stream-safe material: no health, family details, addresses, money, \
relationships, or names of private people. If unsure, leave it out.
- At most 8 lines.
- If this stream made a saved memory no longer true (he changed his mind, finished a goal, \
kept or broke a promise, dropped a nickname), also add a line `outdated: <that saved \
memory's text, copied exactly>`. Only when it's clearly no longer true.
Reply with only the lines."""

REFLECT_PROMPT = """You keep the long-term memory of a live-stream AI co-host called {name}. \
Read these memories from past streams and write up to 3 insights: patterns in how he plays, \
what he enjoys, what frustrates him, that help predict what he'll do or how he'll feel next \
time. Only patterns supported by several memories; no guesses about his private life.

""" + LABELS + """
Use the type `insight`. Reply with only the lines, or nothing if there's no clear pattern."""

NOTES_PROMPT = """You keep the notes for one game that a live-stream AI co-host called {name} \
watches the streamer play: {game}. They're loaded at the start of every stream of this game \
so {name} knows where he is.

Rewrite the notes using the current notes plus what happened in this stream. Rules:
- Keep this structure: ## Where he is, ## His party / build / choices, \
## Things he's figured out, ## Stuck on / goals, ## Hints (his preference), ## Moments.
- Record ONLY what actually happened or was said on stream. Never add story, characters, \
places, items or mechanics from your own knowledge of the game, even as context: these notes \
must never contain anything he hasn't reached.
- "Hints": whether he wants tips for this game, only if he said so (e.g. "okay with small \
tips", "no tips"). Default: "No tips unless he asks."
- He may edit this file by hand. Keep what he wrote unless this stream clearly makes it \
outdated.
- Stream-safe only. Under {max_words} words; merge and drop stale details rather than growing.
- Reply with only the full new notes, no code fences."""


class Brain:
    def __init__(self, persona: str, model: str, effort: str, name: str,
                 max_sentences: int, spend: SpendTracker, eyes_model: str,
                 character: str = ""):
        self.client = anthropic.Anthropic(timeout=15.0, max_retries=1)
        self.persona = persona
        self.character = character
        self.model = model
        self.eyes_model = eyes_model
        self.effort = effort
        self.name = name
        self.max_sentences = max_sentences
        self.spend = spend
        self.system = persona
        self.game: str | None = None
        self.passes = 0  # times it chose to stay quiet
        self.phase_tags = True  # eyes tag the game phase (settings.LIVE_STATE)

    def set_long_term_memory(self, memory: str, game: str | None = None,
                             game_notes: str = "") -> None:
        """Called once at startup; stays fixed all stream so the prefix stays cacheable."""
        self.game = game
        self.system = build_system(self.persona, memory, game, game_notes, self.character)

    def next_line(self, transcript: str, cue: str, earlier: str = "",
                  moments: str = "", right_now: str = "") -> str | None:
        """Return a spoken line, or None to stay quiet (passed, error, refusal, empty)."""
        prompt = build_line_prompt(earlier, moments, transcript, CUES[cue], right_now)
        response = self._call(
            self.model,
            # Persona + long-term memory never change during a stream: mark them cacheable.
            system=[{"type": "text", "text": self.system,
                     "cache_control": {"type": "ephemeral"}}],
            content=prompt,
        )
        if response is None:
            return None
        text = "".join(b.text for b in response.content if b.type == "text")
        if is_pass(text) and cue != "direct":
            self.passes += 1
            return None
        return trim_reply(text, self.max_sentences, name=self.name) or None

    def line_stream(self, transcript: str, cue: str, earlier: str = "",
                    moments: str = "", right_now: str = "") -> Iterator[str]:
        """Like next_line, but yields each sentence as soon as it's written, so the voice can
        start early. Yields nothing to stay quiet. specs/streamed-voice.md"""
        if not self.model.startswith("claude-haiku"):
            # Other models go through the fallback beta, which isn't streamed here.
            line = self.next_line(transcript, cue, earlier, moments, right_now)
            yield from split_sentences(line or "")
            return
        kwargs = self._kwargs(
            self.model,
            system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
            content=build_line_prompt(earlier, moments, transcript, CUES[cue], right_now))
        sentences = SentenceStream(self.max_sentences, name=self.name)
        quiet = False  # passed: keep reading (so the cost is counted) but say nothing
        first = True
        try:
            with self.client.messages.stream(**kwargs) as stream:
                for delta in stream.text_stream:
                    for sentence in sentences.feed(delta):
                        if first:
                            first = False
                            quiet = is_pass(sentence)
                        if not quiet:
                            yield sentence
                for sentence in sentences.flush():
                    if first:
                        first = False
                        quiet = is_pass(sentence)
                    if not quiet:
                        yield sentence
                response = stream.get_final_message()
        except anthropic.APIError as e:
            print(f"  [brain] {_describe(e)}; skipping")
            return
        if self._count(response) is None:
            print("  [brain] reply was refused partway; rest dropped")
            return
        if (first or quiet) and cue != "direct":
            self.passes += 1

    def describe_screen(self, jpeg: bytes, previous: str) -> str | None:
        """One line about the screenshot, or None if nothing changed / error."""
        content = [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                         "data": base64.standard_b64encode(jpeg).decode()}},
            {"type": "text", "text": f"Previous line: {previous or '(none)'}"},
        ]
        system = EYES_PROMPT + (EYES_PHASES if getattr(self, "phase_tags", True) else "")
        if self.game:
            system += (f" The game is {self.game}. Use its proper names for what you see, but "
                       "describe only what's visible; never add story from outside knowledge.")
        response = self._call(self.eyes_model, system=system, content=content)
        if response is None:
            return None
        text = "".join(b.text for b in response.content if b.type == "text").strip()
        body, _, _ = parse_eyes(text)  # "! [menu] same" is still "same"
        if not body or body.lower().rstrip(".") == "same":
            return None
        return text

    def summarize(self, previous: str, new_lines: list[str], words: int) -> str | None:
        """Fold aged-out lines into the stream summary and pick out key moments.
        Raw reply; memstore.parse_summary splits it."""
        content = (f"Summary so far:\n{previous or '(stream just started)'}\n\n"
                   "New transcript lines:\n" + "\n".join(new_lines))
        response = self._call(self.model, system=SUMMARY_PROMPT.format(words=words),
                              content=content)
        return _text(response)

    def remember(self, saved: str, summary: str, moments: str, recent: str,
                 date: str) -> str | None:
        """End of stream: new long-term memory lines (raw; memstore.parse_lines reads them)."""
        content = (f"<character_sheet>\n{self.character.strip() or '(none)'}\n"
                   f"</character_sheet>\n\nToday's date: {date}\n\n<saved_memories>\n"
                   f"{saved or '(none)'}\n"
                   f"</saved_memories>\n\n<this_stream_summary>\n{summary or '(none)'}\n"
                   f"</this_stream_summary>\n\n<key_moments>\n{moments or '(none)'}\n"
                   f"</key_moments>\n\n<last_minutes_transcript>\n{recent}\n"
                   "</last_minutes_transcript>")
        response = self._call(self.model, system=REMEMBER_PROMPT.format(name=self.name),
                              content=content, max_tokens=4000, effort="medium", timeout=60.0)
        return _text(response)

    def reflect(self, memories: str) -> str | None:
        """Every few streams: insight lines drawn from many memories."""
        response = self._call(self.model, system=REFLECT_PROMPT.format(name=self.name),
                              content=f"<memories>\n{memories}\n</memories>",
                              max_tokens=4000, effort="medium", timeout=60.0)
        return _text(response)

    def rewrite_game_notes(self, game: str, old: str, summary: str, recent: str, date: str,
                           max_words: int) -> str | None:
        """End of stream: produce the new notes for this game."""
        content = (f"Today's date: {date}\n\n<current_notes>\n{old or '(none yet)'}\n"
                   f"</current_notes>\n\n<this_stream_summary>\n{summary or '(none)'}\n"
                   f"</this_stream_summary>\n\n<last_minutes_transcript>\n{recent}\n"
                   "</last_minutes_transcript>")
        system = NOTES_PROMPT.format(name=self.name, game=game, max_words=max_words)
        response = self._call(self.model, system=system, content=content,
                              max_tokens=6000, effort="medium", timeout=60.0)
        return _text(response)

    def _kwargs(self, model: str, system, content, max_tokens: int = 1500,
                effort: str | None = None) -> dict:
        return {
            "model": model,
            "max_tokens": max_tokens,  # room for brief thinking; replies themselves are short
            "output_config": {"effort": effort or self.effort},
            "system": system,
            "messages": [{"role": "user", "content": content}],
        }

    def _call(self, model: str, system, content, max_tokens: int = 1500,
              effort: str | None = None, timeout: float | None = None):
        kwargs = self._kwargs(model, system, content, max_tokens, effort)
        try:
            client = self.client.with_options(timeout=timeout) if timeout else self.client
            if model.startswith("claude-haiku"):
                # Haiku has no server-side refusal fallback; a refusal just means silence.
                response = client.messages.create(**kwargs)
            else:
                response = client.beta.messages.create(
                    **kwargs, betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                )
        except anthropic.APIError as e:
            print(f"  [brain] {_describe(e)}; skipping")
            return None
        return self._count(response)

    def _count(self, response):
        """Add the call's cost to the spend; None if it was refused."""
        u = response.usage
        self.spend.add(
            input_tokens=u.input_tokens,
            output_tokens=u.output_tokens,
            cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
            cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
        )
        if response.stop_reason == "refusal":
            return None
        return response


def _describe(e: anthropic.APIError) -> str:
    if isinstance(e, anthropic.RateLimitError):
        return "rate limited"
    if isinstance(e, anthropic.APIStatusError):
        return f"API error {e.status_code}: {e.message}"
    if isinstance(e, anthropic.APIConnectionError):
        return "can't reach the API"
    return f"API error ({type(e).__name__})"


def _text(response) -> str | None:
    if response is None:
        return None
    return "".join(b.text for b in response.content if b.type == "text").strip() or None


class FakeBrain:
    """For --dry-run: canned lines, no API, no cost. Tests audio routing and pacing."""

    LINES = (
        "Bold strategy. Historically terrible, but bold.",
        "I would've jumped there. I don't have legs, and I still would've.",
        "Chat, write this down. He's about to do something regrettable.",
        "That was almost skill. Almost.",
        "You're doing great. I'm legally required to say that.",
    )

    def __init__(self, spend: SpendTracker):
        self.spend = spend
        self.passes = 0

    def set_long_term_memory(self, *args, **kwargs) -> None:
        pass

    def rewrite_game_notes(self, *args, **kwargs) -> str | None:
        return None

    def next_line(self, transcript: str, cue: str, earlier: str = "",
                  moments: str = "", right_now: str = "") -> str | None:
        if cue != "direct" and random.random() < 0.5:
            self.passes += 1  # stays quiet sometimes, like the real one
            return None
        return random.choice(self.LINES)

    def line_stream(self, transcript: str, cue: str, earlier: str = "",
                    moments: str = "", right_now: str = "") -> Iterator[str]:
        yield from split_sentences(self.next_line(transcript, cue) or "")

    def summarize(self, *args, **kwargs) -> str | None:
        return None

    def remember(self, *args, **kwargs) -> str | None:
        return None

    def reflect(self, *args, **kwargs) -> str | None:
        return None

    def describe_screen(self, jpeg: bytes, previous: str) -> str | None:
        return None

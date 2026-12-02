"""Calls Claude: the gremlin's next line, screen descriptions, and memory upkeep."""

from __future__ import annotations

import base64
import random

import anthropic

from .banter import CUES, SpendTracker, is_pass, trim_reply
from .game import build_system

EYES_PROMPT = (
    "You are the eyes of a live-stream co-host. In one short line (under 25 words), "
    "say what's happening in this game right now that's worth reacting to: actions, "
    "mistakes, danger, wins, menus, deaths, notable text. Be concrete. "
    "If nothing changed from the previous line, reply exactly: same."
)

SUMMARY_PROMPT = (
    "You keep the running memory for a live-stream AI co-host. Merge the new transcript "
    "lines into the summary of the stream so far. Keep what matters for callbacks: what "
    "happened in the game, deaths and wins, things he claimed or promised, running jokes, "
    "nicknames, funny moments, his mood. Drop filler. Under 150 words, plain sentences, "
    "oldest first. Reply with only the updated summary."
)

DIARY_PROMPT = """You maintain memory.md, the long-term memory of a live-stream AI co-host called {name}. \
It is loaded at the start of every stream so {name} remembers the streamer between streams.

Rewrite memory.md using the current file plus what happened in this stream. Rules:
- Keep this structure: ## About him, ## Running jokes and nicknames, ## Goals and promises, \
## Games, ## {name}'s opinions, ## Recent streams.
- "Games" is one line per game he plays (name + a few words). Detailed progress lives in \
separate per-game notes, not here.
- "Recent streams" is a list of one-line entries, newest first, dated, at most 5.
- The streamer edits this file by hand. Keep anything he wrote unless this stream clearly \
makes it outdated. Update promises (kept, broken, still open) and progress.
- Only record stream-safe material: no health, family details, addresses, money, \
relationships, or names of private people. If unsure, leave it out.
- Be concise: under {max_words} words total. Merge and drop stale items rather than growing.
- Reply with only the full new contents of memory.md, no code fences."""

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
                 max_sentences: int, spend: SpendTracker, eyes_model: str):
        self.client = anthropic.Anthropic(timeout=15.0, max_retries=1)
        self.persona = persona
        self.model = model
        self.eyes_model = eyes_model
        self.effort = effort
        self.name = name
        self.max_sentences = max_sentences
        self.spend = spend
        self.system = persona
        self.game: str | None = None
        self.passes = 0  # times it chose to stay quiet

    def set_long_term_memory(self, memory: str, game: str | None = None,
                             game_notes: str = "") -> None:
        """Called once at startup; stays fixed all stream so the prefix stays cacheable."""
        self.game = game
        self.system = build_system(self.persona, memory, game, game_notes)

    def next_line(self, transcript: str, cue: str, earlier: str = "") -> str | None:
        """Return a spoken line, or None to stay quiet (passed, error, refusal, empty)."""
        prompt = ""
        if earlier:
            prompt += f"Earlier this stream (summary):\n<earlier>\n{earlier}\n</earlier>\n\n"
        prompt += (f"Recent stream, oldest first:\n<transcript>\n{transcript}\n</transcript>\n\n"
                   f"{CUES[cue]}")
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

    def describe_screen(self, jpeg: bytes, previous: str) -> str | None:
        """One line about the screenshot, or None if nothing changed / error."""
        content = [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                         "data": base64.standard_b64encode(jpeg).decode()}},
            {"type": "text", "text": f"Previous line: {previous or '(none)'}"},
        ]
        system = EYES_PROMPT
        if self.game:
            system += (f" The game is {self.game}. Use its proper names for what you see, but "
                       "describe only what's visible; never add story from outside knowledge.")
        response = self._call(self.eyes_model, system=system, content=content)
        if response is None:
            return None
        text = "".join(b.text for b in response.content if b.type == "text").strip()
        if not text or text.lower().rstrip(".") == "same":
            return None
        return text

    def summarize(self, previous: str, new_lines: list[str]) -> str | None:
        """Fold aged-out transcript lines into the running stream summary."""
        content = (f"Summary so far:\n{previous or '(stream just started)'}\n\n"
                   "New transcript lines:\n" + "\n".join(new_lines))
        response = self._call(self.model, system=SUMMARY_PROMPT, content=content)
        return _text(response)

    def rewrite_memory(self, old: str, summary: str, recent: str, date: str,
                       max_words: int) -> str | None:
        """End of stream: produce the new memory.md."""
        content = (f"Today's date: {date}\n\n<current_memory_md>\n{old or '(empty)'}\n"
                   f"</current_memory_md>\n\n<this_stream_summary>\n{summary or '(none)'}\n"
                   f"</this_stream_summary>\n\n<last_minutes_transcript>\n{recent}\n"
                   "</last_minutes_transcript>")
        system = DIARY_PROMPT.format(name=self.name, max_words=max_words)
        response = self._call(self.model, system=system, content=content,
                              max_tokens=6000, effort="medium", timeout=60.0)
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

    def _call(self, model: str, system, content, max_tokens: int = 1500,
              effort: str | None = None, timeout: float | None = None):
        kwargs = {
            "model": model,
            "max_tokens": max_tokens,  # room for brief thinking; replies themselves are short
            "output_config": {"effort": effort or self.effort},
            "system": system,
            "messages": [{"role": "user", "content": content}],
        }
        try:
            client = self.client.with_options(timeout=timeout) if timeout else self.client
            if model.startswith("claude-haiku"):
                # Haiku has no server-side refusal fallback; a refusal just means silence.
                response = client.messages.create(**kwargs)
            else:
                response = client.beta.messages.create(
                    **kwargs, betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                )
        except anthropic.RateLimitError:
            print("  [brain] rate limited; skipping")
            return None
        except anthropic.APIStatusError as e:
            print(f"  [brain] API error {e.status_code}: {e.message}")
            return None
        except anthropic.APIConnectionError:
            print("  [brain] can't reach the API; skipping")
            return None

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

    def next_line(self, transcript: str, cue: str, earlier: str = "") -> str | None:
        if cue != "direct" and random.random() < 0.5:
            self.passes += 1  # stays quiet sometimes, like the real one
            return None
        return random.choice(self.LINES)

    def summarize(self, previous: str, new_lines: list[str]) -> str | None:
        return None

    def rewrite_memory(self, *args, **kwargs) -> str | None:
        return None

    def describe_screen(self, jpeg: bytes, previous: str) -> str | None:
        return None

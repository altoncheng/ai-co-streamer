"""Which game he's playing, and the system prompt that carries it. specs/game-awareness.md"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable


def parse_obs_window(window: str | None) -> str | None:
    """OBS window setting 'Title:Class:exe.exe' -> the title (or exe name if no title)."""
    if not window:
        return None
    parts = window.split(":")
    if len(parts) < 3:
        return None
    title = parts[0].replace("#3A", ":").strip()
    if title:
        return title
    exe = parts[-1].replace("#3A", ":").strip()
    exe = exe[:-4] if exe.lower().endswith(".exe") else exe
    return exe or None


def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s[:80] or "game"


def pick_game(setting: str | None, detected: str | None) -> str | None:
    return (setting or "").strip() or detected or None


def detect_game(source: str, connect: Callable[[], object]) -> str | None:
    """Ask OBS which window the game capture source is set to. None if OBS can't say."""
    try:
        settings = connect().get_input_settings(source).input_settings
        return parse_obs_window(settings.get("window"))
    except Exception:  # noqa: BLE001 - OBS closed / no such source: just no game
        return None


def obs_connect(host: str, port: int, password: str) -> Callable[[], object]:
    def connect():
        import obsws_python

        logging.getLogger("obsws_python").setLevel(logging.CRITICAL)
        return obsws_python.ReqClient(host=host, port=port, password=password, timeout=3)
    return connect


def build_system(persona: str, memory: str, game: str | None, notes: str,
                 character: str = "") -> str:
    """Character sheet, persona, long-term memories, then the current game and its notes.
    Fixed all stream. Who it is comes first, so the persona's rules on when to speak and
    how to reply come after it and win (an eval found the sheet's details pulled lines
    toward itself when it came later)."""
    system = persona
    if character.strip():
        system = ("# Your character sheet\n"
                  "Background on yourself. It's true: answer from it when asked and never "
                  "contradict it. Bring it up yourself only rarely, when it really adds to "
                  "the moment; most lines aren't about you.\n\n" + character.strip()
                  + "\n\n# How you act on stream\n\n" + persona)
    if memory.strip():
        system += ("\n\n# What you remember from past streams\n"
                   "Use it for callbacks when it fits; don't recite it.\n\n" + memory.strip())
    if game:
        system += (f"\n\n# The game you're watching: {game}\n"
                   "Use what you know about this game only to understand what's on screen. "
                   "Never spoil or hint at anything he hasn't reached; follow the no-spoilers, "
                   "no-backseating rules strictly.\n\n")
        system += (f"## Your notes from his earlier streams of this game\n{notes.strip()}"
                   if notes.strip() else
                   "This is the first time you've watched him play this game on stream.")
    return system

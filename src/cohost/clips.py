"""Clip it: save OBS's replay buffer on a voice phrase or key. specs/clip-markers.md"""

from __future__ import annotations

import re
from collections.abc import Callable

HOW_TO_START = ("OBS's replay buffer isn't running. Turn it on in OBS > Settings > Output > "
                "Replay Buffer, then press Start Replay Buffer.")


def heard_clip(text: str, phrases: list[str]) -> bool:
    return any(re.search(rf"\b{re.escape(p)}\b", text, re.IGNORECASE) for p in phrases)


def save_replay(connect: Callable[[], object]) -> tuple[bool, str]:
    """Save the last minutes of the stream as a clip. (saved?, message to show)."""
    obs = None
    try:
        obs = connect()
        if not obs.get_replay_buffer_status().output_active:
            return False, HOW_TO_START
        obs.save_replay_buffer()
    except Exception as e:  # noqa: BLE001 - OBS closed or refused: report, keep streaming
        return False, f"couldn't reach OBS to save a clip ({type(e).__name__})"
    finally:
        if obs is not None and hasattr(obs, "disconnect"):
            obs.disconnect()
    return True, "clip saved (OBS's replay buffer folder)"

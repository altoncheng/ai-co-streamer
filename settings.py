"""Knobs you can tune between streams. Restart the co-host after editing.

These are the shared defaults. Put your own values (device names, voice, name...) in
settings_local.py next to this file: it's gitignored and overrides anything here.
Start from settings_local.example.py.
"""

from pathlib import Path

# --- Who it is ------------------------------------------------------------
NAME = "Gremlin"                 # what it calls itself; also a wake word
WAKE_WORDS = []                  # extra wake words; saying NAME always works too
PERSONA_FILE = "persona.md"      # your personality (gitignored); made from persona.example.md

# --- Pacing ---------------------------------------------------------------
# It may speak at your pauses, but only when it has something worth saying; otherwise it stays
# quiet. For even less talk: COOLDOWN_SECONDS = 20, REPLY_CHANCE = 0.5.
PAUSE_SECONDS = 0.9      # how long you must be quiet before it answers
COOLDOWN_SECONDS = 6     # minimum gap between its lines (wake word / Enter skip this)
REPLY_CHANCE = 0.85      # after the cooldown, chance it considers talking at a pause
IDLE_TALK_SECONDS = 30   # if you're quiet this long and the game changed, it may talk on its own
MEMORY_SECONDS = 150     # how much of the recent stream it remembers
MAX_SENTENCES = 2        # hard cap on reply length

# --- Brain (Claude) -------------------------------------------------------
MODEL = "claude-haiku-5-5"   # "claude-opus-5-5" is wittier, slower, ~20x the cost
EFFORT = "low"               # low = fastest replies
SPEND_CAP_DOLLARS = 1.00     # per session; it goes quiet when this is reached

# $ per million tokens: input, output, cache read, cache write (5 min)
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
    "claude-opus-5-5":  (4.00, 20.00, 0.20, 5.00),
}

# --- Eyes (screenshots of your game) --------------------------------------
EYES_ON = True
EYES_MODEL = "claude-haiku-5-5"
EYES_EVERY_SECONDS = 10
# Screenshots go to Anthropic. "obs" sends ONLY the OBS source below (the game), never
# anything else on screen. "monitor" sends the WHOLE SCREEN_MONITOR, Discord and DMs included.
EYES_SOURCE = "obs"
OBS_GAME_SOURCE = "Game Video Capture"  # exact name of your Game Capture source in OBS
OBS_HOST = "localhost"
OBS_PORT = 4455            # OBS > Tools > WebSocket Server Settings; password goes in .env
SCREEN_MONITOR = 1         # only for EYES_SOURCE = "monitor"; run `cohost.devices` to list
SCREEN_MAX_WIDTH = 1024    # smaller = cheaper and faster; 768 still reads most games

# --- Ears (speech-to-text, runs on your PC) -------------------------------
WHISPER_MODEL = "small.en"   # on an NVIDIA GPU; on CPU only, use "base.en"
WHISPER_DEVICE = "auto"      # "auto" uses the NVIDIA GPU if it can, else CPU
WHISPER_THREADS = 4          # CPU only
MIC_DEVICE = None            # None = system default; or part of the name, e.g. "Shure"
MIC_SENSITIVITY = 3.0        # speech must be this many times louder than room noise

# --- Voice ----------------------------------------------------------------
VOICE = "en-GB-RyanNeural"   # friendly British guy; edge-tts voice; `edge-tts --list-voices` shows all
VOICE_RATE = "+5%"
VOICE_PITCH = "+0Hz"
VOICE_VOLUME = 1.0
# Where its voice plays. Part of each device name; None = default speakers.
# Windows example: ["CABLE Input", "Headphones"] -> OBS + avatar via the cable, you in headphones.
OUTPUT_DEVICES = None
HEADPHONES = True   # True: mic stays live while it talks, and you can interrupt it.
                    # False (speakers): it ignores the mic while talking, so it can't hear itself.

# --- OBS ------------------------------------------------------------------
CAPTION_FILE = "captions.txt"  # Text source -> "Read from file"
CAPTION_HOLD_SECONDS = 6

# --- Memory -----------------------------------------------------------------
SUMMARY_EVERY_SECONDS = 240   # fold older talk into an "earlier this stream" summary
MEMORY_FILE = "memory.md"     # remembered between streams; edit it by hand any time
MEMORY_MAX_WORDS = 500        # keeps memory.md (and its token cost) small

# --- Game -------------------------------------------------------------------
GAME = ""                     # "" = read it from OBS's game capture window; or type the name
GAME_NOTES_DIR = "games"      # one notes file per game (progress, choices, hint preference)
GAME_NOTES_MAX_WORDS = 300

# --- Your local overrides (settings_local.py, gitignored) --------------------
_local = Path(__file__).with_name("settings_local.py")
if _local.exists():
    _known = {n for n in globals() if n.isupper()}
    exec(compile(_local.read_text(encoding="utf-8"), str(_local), "exec"))  # noqa: S102 (your own file)
    _unknown = sorted(n for n in globals() if n.isupper() and n not in _known)
    if _unknown:
        print(f"  [settings] settings_local.py sets unknown settings (typo?): {', '.join(_unknown)}")

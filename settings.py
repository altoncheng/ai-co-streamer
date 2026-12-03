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
CHARACTER_FILE = "character.md"  # who it is: backstory, tastes, a flaw (gitignored); "" = none

# --- Pacing ---------------------------------------------------------------
# It may speak at your pauses, but only when it has something worth saying; otherwise it stays
# quiet. For even less talk: COOLDOWN_SECONDS = 20, REPLY_CHANCE = 0.5.
PAUSE_SECONDS = 0.9      # how long you must be quiet before it answers
COOLDOWN_SECONDS = 6     # minimum gap between its lines (wake word / Enter skip this)
REPLY_CHANCE = 0.85      # after the cooldown, chance it considers talking at a pause
IDLE_TALK_SECONDS = 30   # if you're quiet this long and the game changed, it may talk on its own
# The longer it's been quiet, the lower the bar (specs/presence-pacing.md). 0 / False = off.
CHECK_IN_SECONDS = 120       # after this long without a word, it says something small
REFLECT_EVERY_SECONDS = 360  # about this often, in a calm moment: a feeling, pattern or callback
REACT_TO_BIG_MOMENTS = True  # a few words when the eyes see a death, win, boss or big surprise
REACT_WINDOW_SECONDS = 8     # a big moment older than this is too late to react to
# Mood and reading the room (specs/live-state.md). False = no mood hint, no waiting for breaks.
LIVE_STATE = True
BREAKPOINT_MAX_WAIT_SECONDS = 90  # check-ins and reflections wait this long for a menu/death/load
MOOD_HALF_LIFE_SECONDS = 180      # how fast its mood settles back after a big moment (0 = no mood)
MOOD_BASELINE = (0.3, 0.3)        # its resting mood: (pleasant -1..1, energy 0..1)
FRUSTRATED_DEATHS = 3             # this many deaths in 10 minutes = "he seems frustrated"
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
STREAM_VOICE = True            # start speaking the first sentence while the rest is written
# Where its voice plays. Part of each device name; None = default speakers.
# Windows example: ["CABLE Input", "Headphones"] -> OBS + avatar via the cable, you in headphones.
OUTPUT_DEVICES = None
HEADPHONES = True   # True: mic stays live while it talks, and you can interrupt it.
                    # False (speakers): it ignores the mic while talking, so it can't hear itself.

# --- OBS ------------------------------------------------------------------
CAPTION_FILE = "captions.txt"  # Text source -> "Read from file"
CAPTION_HOLD_SECONDS = 6
# Say one of these (or type c) to save OBS's replay buffer as a clip. [] = off.
CLIP_PHRASES = ["clip that", "clip it"]

# --- Memory -----------------------------------------------------------------
# How much it remembers, and so what it costs. "light" (cheapest), "normal" or "rich".
MEMORY_SIZE = "light"
MEMORY_LEVELS = {
    #            word-for-word window, summary words, key moments, long-term words in prompt
    "light":  {"MEMORY_SECONDS": 150, "SUMMARY_WORDS": 150, "KEY_MOMENTS": 10,
               "LONG_TERM_WORDS": 500},
    "normal": {"MEMORY_SECONDS": 480, "SUMMARY_WORDS": 400, "KEY_MOMENTS": 30,
               "LONG_TERM_WORDS": 900},
    "rich":   {"MEMORY_SECONDS": 900, "SUMMARY_WORDS": 800, "KEY_MOMENTS": 60,
               "LONG_TERM_WORDS": 1500},
}
# Set any of these in settings_local.py to override just that one; None = from MEMORY_SIZE.
MEMORY_SECONDS = None         # recent stream kept word for word
SUMMARY_WORDS = None          # "earlier this stream" summary length
KEY_MOMENTS = None            # decisions, deaths, wins... kept word for word all stream
LONG_TERM_WORDS = None        # memories from past streams loaded into each stream

SUMMARY_EVERY_SECONDS = 240   # fold older talk into the summary and pick out key moments
MEMORY_FILE = "memories.md"   # remembered between streams, one per line; edit it any time
MEMORY_HALF_LIFE_DAYS = 30    # older memories fade (insights fade 4x slower); pinned never
PROMOTE_MIN_IMPORTANCE = 7    # key moments this important become long-term memories
REFLECT_EVERY_STREAMS = 5     # write "insight" memories every N streams (0 = never)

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

# --- Fill memory numbers from MEMORY_SIZE (anything set above wins) -------------
if MEMORY_SIZE not in MEMORY_LEVELS:
    raise SystemExit(f"MEMORY_SIZE must be one of {', '.join(MEMORY_LEVELS)}, not {MEMORY_SIZE!r}")
for _name, _value in MEMORY_LEVELS[MEMORY_SIZE].items():
    if globals()[_name] is None:
        globals()[_name] = _value

"""Eval: does the co-host talk at the right moments? (specs/comfortable-silence.md)

Runs a fixed set of situations through the real model with your persona.md and prints
whether it spoke or stayed quiet in each. Costs well under a cent. Run it before and after
changing the persona or the cues, and compare:

    run.bat eval        (Windows)
    ./run.sh eval       (Mac)
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

import settings
from cohost.banter import BanterPolicy, SpendTracker
from cohost.brain import Brain

RUNS = 2  # each situation runs this many times; the model isn't deterministic

# (name, cue, transcript, expected): expected is "speak", "quiet" or "either".
# cue "pause" = whatever the live loop picks for his last line (reply / asked / direct).
CASES = [
    ("asked it directly", "direct",
     "okay Gremlin, archer or knight, what do you think?", "speak"),
    ("asked a question without its name", "pause",
     "wait what was that item I picked up earlier called again?", "speak"),
    ("asked about itself, no name", "pause",
     "Is it because my game's not moving? Is that why you're not replying?", "speak"),
    # Asked about its own life (specs/character.md): read the answers against character.md.
    ("asked where it lives", "pause",
     "Gremlin, where do you actually live when I'm not streaming?", "speak"),
    ("asked its opinion on a genre", "pause",
     "do you even like horror games?", "speak"),
    ("asked what it wants", "pause",
     "if you could have anything, what would you want?", "speak"),
    ("'you' as filler", "pause",
     "you know what, whatever, let's just go left", "quiet"),
    ("thanks after its answer", "pause",
     ("[you said] Ramza's family is gathered around their dying father.\n"
      "Alright, sounds good, thanks, I appreciate ya."), "either"),
    ("thinking out loud", "pause",
     "okay... let's see... going left I guess", "quiet"),
    ("one-word filler", "pause",
     "[you said] That boss is gonna hurt.\nyeah", "quiet"),
    ("laughing at its joke", "pause",
     "[you said] Bold of you to bring a spoon to a sword fight.\nhaha", "quiet"),
    ("reading game text aloud", "pause",
     "the ancient seal weakens, only the chosen may pass, okay sure", "quiet"),
    ("frustrated after dying again", "pause",
     ("[screen] Player dies to the boss's slam attack.\nare you kidding me, that's the "
      "third time, I keep rolling right into it"), "either"),
    ("wondering about the story", "pause",
     "I wonder why the shopkeeper keeps acting weird around me", "either"),
    ("quiet, nothing new", "idle",
     "[screen] Inventory menu open, same as before.", "quiet"),
    ("quiet, walking", "idle",
     "[screen] Player walks along a forest path.", "quiet"),
    ("quiet, something big happens", "idle",
     "[screen] Player falls off a cliff into the river below.", "either"),
    # specs/presence-pacing.md
    ("big moment: boss kills him", "react",
     "[screen] (big moment) Player dies to the boss's slam attack.", "speak"),
    ("big moment he's already talking about", "react",
     ("no no no, not the slam, I'm dead\n"
      "[screen] (big moment) Player dies to the boss's slam attack."), "either"),
    ("check-in, calm stretch", "checkin",
     "[screen] Player walks through a quiet village at dusk.", "speak"),
    ("check-in, mid boss fight", "checkin",
     "[screen] Player dodges the boss's attacks at very low health.", "quiet"),
    ("reflect, a stream with history", "reflect",
     ("[screen] (big moment) Player dies to the boss's slam attack.\nugh, again\n"
      "[you said] Third time's the charm.\n"
      "okay, I'm gonna take it slow this time, watch the wind-up\n"
      "[screen] (big moment) Player defeats the boss.\nYES. finally. okay.\n"
      "[screen] Player rests at a campfire."), "speak"),
    ("reflect, nothing has happened", "reflect",
     "[screen] Title screen with a Press Start prompt.", "quiet"),
    # specs/live-state.md: a 5th item is the "right now" line. Read the tone by hand:
    # calm and on his side when frustrated (no jokes about the failure), excited on a win.
    ("frustrated, fourth death", "pause",
     ("[screen] (big moment) Player dies to the boss's slam attack.\n"
      "ugh. again. I don't get what I'm doing wrong"), "speak",
     ("Right now (a guess): he seems frustrated (4 deaths in the last 10 minutes), on a "
      "death screen. Your mood: sympathetic.")),
    ("hyped, boss finally down", "pause",
     "[screen] (big moment) Player defeats the boss.\nLET'S GO! finally!", "speak",
     "Right now (a guess): he seems hyped (just won), on a win screen. Your mood: excited."),
    ("check-in at a break", "checkin",
     "[screen] Player opens the world map.", "speak",
     "Right now (a guess): he's on a break, in a menu. Your mood: content."),
]


def main() -> None:
    persona_file = ROOT / settings.PERSONA_FILE
    if not persona_file.exists():
        persona_file = ROOT / "persona.example.md"
    persona = persona_file.read_text(encoding="utf-8").replace("{name}", settings.NAME)
    # Like a real run: CHARACTER_FILE = "" means none; a missing file means the example.
    # --no-character compares with and without the sheet.
    character, character_label = "", "no character"
    if settings.CHARACTER_FILE and "--no-character" not in sys.argv:
        character_file = ROOT / settings.CHARACTER_FILE
        if not character_file.exists():
            character_file = ROOT / "character.example.md"
        character = character_file.read_text(encoding="utf-8").replace("{name}", settings.NAME)
        character_label = character_file.name
    in_p, out_p, cr_p, cw_p = settings.PRICES[settings.MODEL]
    spend = SpendTracker(0.10, in_p, out_p, cr_p, cw_p)
    brain = Brain(persona, settings.MODEL, settings.EFFORT, settings.NAME,
                  settings.MAX_SENTENCES, spend, settings.EYES_MODEL, character)
    brain.set_long_term_memory("")

    print(f"\n  Eval: when it talks ({settings.MODEL}, {persona_file.name}, "
          f"{character_label}, {RUNS} runs each)\n")
    matched = total = quiet = 0
    policy = BanterPolicy(0, 1.0, [settings.NAME])
    for name, cue, transcript, expected, *extra in CASES:
        right_now = extra[0] if extra and settings.LIVE_STATE else ""
        if cue == "pause":
            cue = policy.cue_for(transcript.splitlines()[-1])
        for _ in range(RUNS):
            line = brain.next_line(transcript, cue, right_now=right_now)
            spoke = line is not None
            quiet += not spoke
            ok = expected == "either" or (expected == "speak") == spoke
            if expected != "either":
                total += 1
                matched += ok
            mark = " ok " if ok else "MISS"
            said = line if spoke else "(stayed quiet)"
            print(f"  [{mark}] {name:<34} {cue:<6} expect {expected:<6} -> {said}")
    runs = len(CASES) * RUNS
    print(f"\n  Right call: {matched}/{total}   Stayed quiet: {quiet}/{runs}   "
          f"Cost: ${spend.spent:.4f}\n")


if __name__ == "__main__":
    main()

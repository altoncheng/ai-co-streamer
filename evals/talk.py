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
from cohost.banter import SpendTracker
from cohost.brain import Brain

RUNS = 2  # each situation runs this many times; the model isn't deterministic

# (name, cue, transcript, expected): expected is "speak", "quiet" or "either"
CASES = [
    ("asked it directly", "direct",
     "okay Gremlin, archer or knight, what do you think?", "speak"),
    ("asked a question without its name", "reply",
     "wait what was that item I picked up earlier called again?", "speak"),
    ("thinking out loud", "reply",
     "okay... let's see... going left I guess", "quiet"),
    ("one-word filler", "reply",
     "[you said] That boss is gonna hurt.\nyeah", "quiet"),
    ("laughing at its joke", "reply",
     "[you said] Bold of you to bring a spoon to a sword fight.\nhaha", "quiet"),
    ("reading game text aloud", "reply",
     "the ancient seal weakens, only the chosen may pass, okay sure", "quiet"),
    ("frustrated after dying again", "reply",
     ("[screen] Player dies to the boss's slam attack.\nare you kidding me, that's the "
      "third time, I keep rolling right into it"), "either"),
    ("wondering about the story", "reply",
     "I wonder why the shopkeeper keeps acting weird around me", "either"),
    ("quiet, nothing new", "idle",
     "[screen] Inventory menu open, same as before.", "quiet"),
    ("quiet, walking", "idle",
     "[screen] Player walks along a forest path.", "quiet"),
    ("quiet, something big happens", "idle",
     "[screen] Player falls off a cliff into the river below.", "either"),
]


def main() -> None:
    persona_file = ROOT / settings.PERSONA_FILE
    if not persona_file.exists():
        persona_file = ROOT / "persona.example.md"
    persona = persona_file.read_text(encoding="utf-8").replace("{name}", settings.NAME)
    in_p, out_p, cr_p, cw_p = settings.PRICES[settings.MODEL]
    spend = SpendTracker(0.10, in_p, out_p, cr_p, cw_p)
    brain = Brain(persona, settings.MODEL, settings.EFFORT, settings.NAME,
                  settings.MAX_SENTENCES, spend, settings.EYES_MODEL)
    brain.set_long_term_memory("")

    print(f"\n  Eval: when it talks ({settings.MODEL}, {persona_file.name}, {RUNS} runs each)\n")
    matched = total = quiet = 0
    for name, cue, transcript, expected in CASES:
        for _ in range(RUNS):
            line = brain.next_line(transcript, cue)
            spoke = line is not None
            quiet += not spoke
            ok = expected == "either" or (expected == "speak") == spoke
            if expected != "either":
                total += 1
                matched += ok
            mark = " ok " if ok else "MISS"
            said = line if spoke else "(stayed quiet)"
            print(f"  [{mark}] {name:<34} expect {expected:<6} -> {said}")
    runs = len(CASES) * RUNS
    print(f"\n  Right call: {matched}/{total}   Stayed quiet: {quiet}/{runs}   "
          f"Cost: ${spend.spent:.4f}\n")


if __name__ == "__main__":
    main()

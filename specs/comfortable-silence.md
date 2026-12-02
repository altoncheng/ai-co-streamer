# Spec: Comfortable with silence

- **Status:** Implemented
- **Date:** 2026-12-02

## Why

In live use the co-host talked after almost every pause, which got tiring. A good co-watching friend is comfortable with silence and speaks when there's something worth saying. Research notes: `docs/conversation.md`.

## What

- **The model can pass.** For `reply` and `idle` cues, the prompt says to speak only with a question, an idea, a joke, or an insight about what it heard or saw, and otherwise to reply exactly `(pass)`. The `direct` cue (wake word, Enter) always gets an answer.
- A pass is detected leniently: `pass`, `(pass)`, `[pass]`, `*pass*`, `PASS.`, `(silence)`, an empty reply. A real line that merely contains the word ("pass me the potion") is not a pass.
- A pass means no speech, no caption, and the cooldown isn't reset (it didn't talk). Passes are counted, shown with spending (`s` and at quit), and written to the session log as `(stayed quiet)`, so pacing can be measured.
- **Pacing defaults are calmer:** longer cooldown, longer wait before idle talk.
- The dry-run fake brain passes sometimes too, so dry runs show the quiet behavior.

## Non-goals

- Learning the streamer's preferred amount of talk automatically.
- Backchannel noises ("mm-hm"): spoken filler is exactly what this removes.

## Acceptance criteria

- [x] Pass replies in the forms above are recognized; empty text is a pass.
- [x] A normal line, including one containing the word "pass", is not a pass.
- [x] The `reply` and `idle` cues offer `(pass)`; the `direct` cue doesn't.

## Test mapping

| Criterion | Test |
|---|---|
| Pass forms | `tests/test_banter.py::test_is_pass_*` |
| Cues | `tests/test_banter.py::test_cues_*` |

## Open questions

- None. Tune with `run.bat eval` and session logs.

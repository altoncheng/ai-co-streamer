# Spec: Answer when asked

- **Status:** Implemented
- **Date:** 2026-12-02

## Why

In the 2026-12-02 test it stayed quiet when spoken to without its name: "How do I change you?", "Is that why you're not replying?", "I wonder how to change that". Only the wake word counted as talking to it. Everything else went through the cooldown and the reply dice, and then a cue that leans hard toward silence (`specs/comfortable-silence.md`). It should answer when spoken to, but still not comment on everything.

## What

- Speech that **looks addressed to it** skips the cooldown and the reply dice, like the wake word does. Looks addressed means a question mark (Whisper adds them to questions) or "you" / "your" / "yours" / "yourself" / "ya" as a whole word.
- Those lines get their own cue, `asked`: if he's asking or telling it something, answer. If he's talking to himself, chat or someone else, the usual rule applies and it may pass. So "you know, whatever" can still get silence; the model decides, not the regex.
- The wake word still forces an answer (`direct`), unchanged.
- All cues list one more reason worth speaking: an answer to something he asked or wondered about.
- Other speech is unchanged: cooldown, dice, and it may pass.

## Non-goals

- Smart turn detection or a classifier for who he's talking to. The model already reads the transcript; this only makes sure it's asked.
- Changing how often it comments unprompted.

## Acceptance criteria

- [x] A question or a "you" line is considered during the cooldown and whatever the dice roll.
- [x] "you" matches only as a whole word ("youth", "bayou" don't).
- [x] Such a line gets the `asked` cue; the wake word still gets `direct`; other speech gets `reply`.
- [x] The `asked` cue tells it to answer when spoken to and still allows a pass.
- [x] Muted: nothing gets a reply.

## Test mapping

| Criterion | Test (tests/test_banter.py) |
|---|---|
| Skips cooldown and dice | `test_policy_addressed_skips_cooldown_and_dice` |
| Whole word | `test_looks_addressed` |
| Cue choice | `test_policy_cue_for` |
| Cue wording | `test_asked_cue_answers_but_may_pass` |
| Muted | `test_policy_muted_ignores_addressed` |

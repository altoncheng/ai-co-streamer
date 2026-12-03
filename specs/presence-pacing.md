# Spec: Presence pacing

- **Status:** Implemented
- **Date:** 2026-12-03

## Why

The co-host should feel like a friend hanging out while you play: not talking much, but never seeming to have left, and now and then saying something that shows it's been paying attention. Today it has one rule for quiet stretches (every 30s, speak only if something on screen is genuinely worth it), which mostly means silence. Research notes: `docs/conversation.md`, findings 8-10.

## What

When the streamer is quiet, the bar for speaking drops the longer the co-host has been quiet:

- **React** (any time): the eyes mark a big moment (death, win, boss appears, big surprise) by starting their line with `!`. If the co-host is free, it reacts within a few seconds of that line: a few words, at most a short sentence. It may pass if it isn't actually big or he's already talking about it. Needs the normal cooldown since its last line; a reaction older than `REACT_WINDOW_SECONDS` (8) is dropped.
- **Idle** (unchanged): after `IDLE_TALK_SECONDS` of quiet with a new screen line, it may comment if something is genuinely worth it.
- **Check-in**: once it hasn't said anything for `CHECK_IN_SECONDS` (120), the idle prompt becomes a lighter one: say something small (a light comment, a question about what he's doing, a reaction) so it doesn't feel like it left. Still passes if he's mid-fight.
- **Reflect**: once `REFLECT_EVERY_SECONDS` (360) have passed since its last reflection (or the stream start), the idle prompt asks for one reflective line in a calm moment: a feeling, a pattern, how he's changed, a callback, grounded in the stream summary, key moments or memories. Never invented. Passes if he's mid-action or there's nothing real to say. After a pass it waits 90s before trying to reflect again, so check-ins still get their turn. Only a spoken reflection resets the timer.
- Order when several are due: reflect, then check-in, then idle.
- A reaction counts as an idle try, so if it passes, the same moment doesn't start an idle turn right after.
- Big moments are kept in the transcript as `(big moment) <line>`, so the react prompt and the stream summary see them. `!same` from the eyes still means nothing changed.
- Settings: `CHECK_IN_SECONDS`, `REFLECT_EVERY_SECONDS`, `REACT_TO_BIG_MOMENTS`, `REACT_WINDOW_SECONDS`; `0`/`False` turns each off.
- Answering when spoken to always comes first (`specs/answer-when-asked.md`).

## Non-goals

- Reacting faster than the screenshot interval (10s): a reaction can come up to ~12s after the moment. Faster needs live game-state or audio detection.
- Reflecting while he's talking: reflections only replace idle comments.
- Sound-only reactions (laughs, sighs) without words; that's the expressive voice roadmap item.

## Acceptance criteria

- [x] A screen line starting with `!` is marked big (without the `!`); `!same` counts as `same`.
- [x] A big moment triggers a reaction when free and past the cooldown; not when muted, not during the cooldown, not after the reaction window. It's taken once, and kept while in the cooldown.
- [x] A reaction counts as an idle try.
- [x] Idle cue is `idle` before `CHECK_IN_SECONDS` of its own silence, `checkin` after.
- [x] Idle cue is `reflect` once `REFLECT_EVERY_SECONDS` have passed since the last spoken reflection (or start); a spoken reflection resets it; after a passed reflection, check-ins come first for 90s; 0 turns it off; same for check-in.
- [x] The `react`, `checkin` and `reflect` cues allow a pass; `reflect` says to stay grounded in what happened.
- [x] The eyes prompt asks for `!` on big moments.

## Test mapping

| Criterion | Test (tests/test_banter.py) |
|---|---|
| `!` marking | `test_split_big_moment`, `test_eyes_bang_same_is_still_same` |
| Reaction timing | `test_policy_react_*`, `test_big_moment_handoff` |
| Reaction is an idle try | `test_react_counts_as_idle_try` |
| Check-in | `test_policy_idle_cue_check_in` |
| Reflect | `test_policy_idle_cue_reflect`, `test_reflect_pass_lets_check_in_through`, `test_spoken_reflection_resets_timer`, `test_policy_idle_cue_off` |
| Cue wording | `test_presence_cues_allow_pass` |
| Eyes prompt | `test_eyes_prompt_marks_big_moments` |

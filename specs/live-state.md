# Spec: Live state (mood and reading the room)

- **Status:** Implemented (needs live testing)
- **Date:** 2026-12-03

## Why

Every line starts emotionally from zero: the co-host has reactions but no mood, and no read on how the streamer is doing beyond the raw transcript. It also times its unprompted lines by the clock only, so a check-in or a reflection can land in the middle of a fight. Research (`docs/conversation.md`, findings 17-20): a mood is longer and milder than a reaction and colors everything for a while; two dials (pleasant, energized) describe it; good support is calm concern, not copied frustration; and interruptions at breakpoints cause much less annoyance than mid-task ones. This is the "live state" layer in the layer map in that doc.

## What

All of it is computed in code from signals we already have. No extra API calls.

### 1. The eyes say what phase the game is in

- `EYES_PROMPT` asks for one tag at the start of each line, after the optional `!`: `[play]`, `[tense]` (fight, chase, timer, danger), `[menu]` (menu, inventory, map, pause), `[loading]`, `[cutscene]`, `[dead]` (death or game-over screen), `[win]` (victory, boss beaten, level clear).
- `parse_eyes(line) -> (text, big, phase)` replaces `split_big`. Only the seven tags are read and stripped ("[Boss] ..." keeps its text). A tag at the end of the line ("... [cutscene]", seen live) is read too, unless one at the start already gave the phase. With no tag the last phase holds. `!same` and `[menu] same` still mean nothing changed; the phase stays as it was.
- If the eyes haven't sent a line for 3 eyes intervals (paused, errors, blank frames), the phase falls back to `play`, so a stuck `tense` can't hold lines forever.
- The tag instruction is only added to the eyes prompt when `LIVE_STATE` is on.
- The tag is stripped before the line goes into the transcript, the same way `!` is now.
- **Breakpoints** are `menu`, `loading`, `cutscene`, `dead`, `win`.

### 2. A best guess at how he's doing

`StreamerState` keeps a short history and gives one label:

| Label | When |
|---|---|
| `frustrated` | 3+ deaths in the last 10 minutes. A death counts when the phase turns `dead` after some `play` or `tense` since the last one, so a slipped tag or a game-over menu doesn't count it twice |
| `hyped` | a `win` in the last 60 seconds |
| `focused` | phase `tense`, or he's said under 5 words in the last 2 minutes while playing (not in the first 2 minutes of the stream) |
| `on a break` | current phase is a breakpoint (and none of the above) |
| `relaxed` | anything else |

Checked in that order. It's a guess: the line prompt says so, and what he actually says wins.

### 3. Its own mood: two dials

- `Mood` has `valence` (-1 unpleasant .. 1 pleasant) and `energy` (0 calm .. 1 excited), starting at a baseline (`MOOD_BASELINE`, default slightly pleasant and calm).
- Events nudge it: a win raises both; a big moment raises energy (not on a death or win screen); a death lowers valence a little and *lowers* energy (calm concern, not copied stress, finding 19); while he's `frustrated` its energy is held at 0.25 or below.
- It drifts back to the baseline with a half-life (`MOOD_HALF_LIFE_SECONDS`, default 180): minutes, not seconds (finding 17).
- It's shown as a word from its quadrant: `excited`, `content`, `calm`, `tense`, `down`, with `sympathetic` in place of `down` or `tense` when he's `frustrated`.

### 4. The line prompt gets one "right now" line

Just before the cue, in the uncached part of the prompt (the system prompt and cached blocks don't change):

> Right now (a guess): he seems frustrated (3 deaths in the last 10 minutes), on a death screen. Your mood: sympathetic.

Persona example rule: let it shape your tone, not your topic. Match his good energy. When he's frustrated, be calm and on his side; don't mirror it and don't joke at the failure. If what he says contradicts the guess, go with what he says.

### 5. Non-urgent lines wait for a breakpoint

- `checkin` and `reflect` are due as now, but while the phase is `play` they wait for the next breakpoint, up to `BREAKPOINT_MAX_WAIT_SECONDS` (default 90), then go anyway. While the phase is `tense` they wait up to twice that.
- When a breakpoint arrives and one is held, it gets an idle turn right away (once he's been quiet 3 seconds), without the usual new-screen and 30-second idle gap: a menu or death screen may only last seconds. At most one try per `IDLE_TALK_SECONDS`.
- A held reflection doesn't block a check-in that has waited long enough on its own.
- Big-moment reactions, plain idle comments, answers and the wake word don't wait: they're about the moment itself.
- Without eyes (screenshots paused or no OBS source) the phase stays `play`, so lines wait at most `BREAKPOINT_MAX_WAIT_SECONDS` longer than today.

### 6. Logging and settings

- The log shows state changes: `[state] frustrated · dead · mood sympathetic`.
- Settings: `LIVE_STATE = True` (False = today's behavior, no "right now" line, no waiting), `BREAKPOINT_MAX_WAIT_SECONDS = 90`, `MOOD_HALF_LIFE_SECONDS = 180`, `MOOD_BASELINE = (0.3, 0.3)`, `FRUSTRATED_DEATHS = 3`.

## Non-goals

- Changing the voice to match the mood. That's expressive voice (roadmap), which will read this mood later.
- Reading his tone of voice from the audio (loudness, pitch). Possible later; see open questions.
- Carrying the mood between streams. Each stream starts at the baseline; the `stream` memory already records how it went.
- A model call to classify his state. The model reads the transcript anyway; this only adds a cheap hint.

## Acceptance criteria

- [x] `parse_eyes` reads `!` and the phase tag in either order, keeps the last phase without a tag, leaves unknown brackets alone, and keeps `same` working. An unconfirmed phase falls back to `play`.
- [x] Phase tags never reach the transcript or the spoken line.
- [x] `StreamerState` labels: 3 deaths in 10 minutes = `frustrated`; recent win = `hyped`; tense or quiet = `focused`; breakpoint = `on a break`; else `relaxed`. A death needs some play since the last one to count.
- [x] `Mood` moves with events, drifts back to the baseline with the set half-life, and reads `sympathetic` (calm, slightly low) when he's frustrated, never `excited`.
- [x] The "right now" line is added to the line prompt only when `LIVE_STATE` is on, and the system prompt and cached blocks are unchanged.
- [x] `checkin` and `reflect` wait during `play` until a breakpoint or the max wait (twice that during `tense`), and a breakpoint lets a held one go at once. Reactions, answers and idle comments never wait.
- [x] `LIVE_STATE = False` behaves as before: no tags asked of the eyes, no hint, no waiting, no speech tracking.
- [x] The talk eval has cases with a "right now" line (frustrated after deaths, hyped after a win) and they read right.

## Test mapping

| Criterion | Test |
|---|---|
| Eyes parsing | `tests/test_live_state.py::test_parse_eyes_*` (incl. `test_parse_eyes_tag_at_the_end`), `test_untagged_line_keeps_last_phase`, `test_unconfirmed_phase_falls_back_to_play` |
| Tags stripped | `tests/test_live_state.py::test_phase_tag_not_in_transcript`, `tests/test_banter.py::test_eyes_bang_same_is_still_same` |
| Eyes prompt | `tests/test_banter.py::test_eyes_prompt_asks_for_phase_tags`, `test_eyes_prompt_without_live_state_has_no_tags` |
| Streamer labels, death counting | `tests/test_live_state.py::test_streamer_*` |
| Mood | `tests/test_live_state.py::test_mood_*`, `test_live_state_big_line_on_death_screen_stays_calm`, `test_live_state_frustrated_holds_energy_low` |
| Right-now line | `tests/test_banter.py::test_line_prompt_right_now`, `test_line_prompt_unchanged_when_off`, `tests/test_live_state.py::test_live_state_right_now_line` |
| Breakpoint waiting | `tests/test_banter.py::test_checkin_waits_for_breakpoint`, `test_reflect_waits_during_tense`, `test_max_wait`, `test_reflect_retry_wait_counts_from_retry`, `test_held_reflect_does_not_block_overdue_checkin`, `test_break_ready`, `test_break_ready_off` |
| Off switch | `tests/test_banter.py::test_live_state_off_is_unchanged` |
| Eval | `evals/talk.py` cases, read by hand |

## Open questions

- How reliable are the eyes' phase tags with the cheap eyes model? Check a stream's log before trusting `frustrated`; tune `FRUSTRATED_DEATHS` from it.
- Voice loudness as a signal: the mic level is already measured, and a spike usually means excitement or frustration. Cheap to add later if the screen alone isn't enough.
- Should the character sheet set the mood baseline (a gloomy character vs a sunny one)? For now it's a setting.

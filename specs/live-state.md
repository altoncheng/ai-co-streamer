# Spec: Live state (mood and reading the room)

- **Status:** Draft
- **Date:** 2026-12-03

## Why

Every line starts emotionally from zero: the co-host has reactions but no mood, and no read on how the streamer is doing beyond the raw transcript. It also times its unprompted lines by the clock only, so a check-in or a reflection can land in the middle of a fight. Research (`docs/conversation.md`, findings 17-20): a mood is longer and milder than a reaction and colors everything for a while; two dials (pleasant, energized) describe it; good support is calm concern, not copied frustration; and interruptions at breakpoints cause much less annoyance than mid-task ones. This is the "live state" layer in the layer map in that doc.

## What

All of it is computed in code from signals we already have. No extra API calls.

### 1. The eyes say what phase the game is in

- `EYES_PROMPT` asks for one tag at the start of each line, after the optional `!`: `[play]`, `[tense]` (fight, chase, timer, danger), `[menu]` (menu, inventory, map, pause), `[loading]`, `[cutscene]`, `[dead]` (death or game-over screen), `[win]` (victory, boss beaten, level clear).
- `parse_eyes(line) -> (text, big, phase)` replaces `split_big`. A missing or unknown tag means `play`. `!same` and `[menu] same` still mean nothing changed (the phase is still updated).
- The tag is stripped before the line goes into the transcript, the same way `!` is now.
- **Breakpoints** are `menu`, `loading`, `cutscene`, `dead`, `win`.

### 2. A best guess at how he's doing

`StreamerState` keeps a short history and gives one label:

| Label | When |
|---|---|
| `frustrated` | 3+ deaths (separate `dead` phases) in the last 10 minutes |
| `focused` | phase `tense`, or he's said almost nothing in the last 2 minutes while playing |
| `hyped` | a `win` in the last 60 seconds |
| `on a break` | current phase is a breakpoint (and none of the above) |
| `relaxed` | anything else |

It's a guess: the line prompt says so, and what he actually says wins.

### 3. Its own mood: two dials

- `Mood` has `valence` (-1 unpleasant .. 1 pleasant) and `energy` (0 calm .. 1 excited), starting at a baseline (`MOOD_BASELINE`, default slightly pleasant and calm).
- Events nudge it: a win raises both; a big moment raises energy; a death lowers valence a little and *lowers* energy (calm concern, not copied stress, finding 19); `frustrated` holds energy low.
- It drifts back to the baseline with a half-life (`MOOD_HALF_LIFE_SECONDS`, default 180): minutes, not seconds (finding 17).
- It's shown as a word from its quadrant: `excited`, `content`, `calm`, `tense`, `down`, with `sympathetic` in place of `down` or `tense` when he's `frustrated`.

### 4. The line prompt gets one "right now" line

Just before the cue, in the uncached part of the prompt (the system prompt and cached blocks don't change):

> Right now (a guess): he seems frustrated (3 deaths in 10 minutes), at a break (death screen). Your mood: sympathetic, calm.

Persona example rule: let it shape your tone, not your topic. Match his good energy. When he's frustrated, be calm and on his side; don't mirror it and don't joke at the failure. If what he says contradicts the guess, go with what he says.

### 5. Non-urgent lines wait for a breakpoint

- `checkin` and `reflect` are due as now, but while the phase is `play` they wait for the next breakpoint, up to `BREAKPOINT_MAX_WAIT_SECONDS` (default 90), then go anyway. While the phase is `tense` they always wait.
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

- [ ] `parse_eyes` reads `!` and the phase tag in either order, defaults to `play`, and keeps `same` working.
- [ ] Phase tags never reach the transcript or the spoken line.
- [ ] `StreamerState` labels: 3 deaths in 10 minutes = `frustrated`; tense = `focused`; recent win = `hyped`; breakpoint = `on a break`; else `relaxed`. Consecutive `dead` lines count as one death.
- [ ] `Mood` moves with events, drifts back to the baseline with the set half-life, and reads `sympathetic` (calm, slightly low) when he's frustrated, never `excited`.
- [ ] The "right now" line is added to the line prompt only when `LIVE_STATE` is on, and the system prompt and cached blocks are unchanged.
- [ ] `checkin` and `reflect` wait during `play` until a breakpoint or the max wait, always wait during `tense`, and go at once on a breakpoint. Reactions, answers and idle comments never wait.
- [ ] `LIVE_STATE = False` behaves exactly as today.
- [ ] The talk eval has cases with a "right now" line (frustrated after deaths, hyped after a win) and they read right.

## Test mapping

| Criterion | Test |
|---|---|
| Eyes parsing | `tests/test_live_state.py::test_parse_eyes_*` |
| Tags stripped | `tests/test_eyes.py::test_phase_tag_not_in_transcript` |
| Streamer labels | `tests/test_live_state.py::test_streamer_*` |
| Mood | `tests/test_live_state.py::test_mood_*` |
| Right-now line | `tests/test_banter.py::test_line_prompt_right_now`, `test_line_prompt_unchanged_when_off` |
| Breakpoint waiting | `tests/test_banter.py::test_checkin_waits_for_breakpoint`, `test_reflect_waits_during_tense`, `test_max_wait`, `test_react_never_waits` |
| Off switch | `tests/test_banter.py::test_live_state_off_is_unchanged` |
| Eval | `evals/talk.py` cases, read by hand |

## Open questions

- How reliable are the eyes' phase tags with the cheap eyes model? Check a stream's log before trusting `frustrated`; tune `FRUSTRATED_DEATHS` from it.
- Voice loudness as a signal: the mic level is already measured, and a spike usually means excitement or frustration. Cheap to add later if the screen alone isn't enough.
- Should the character sheet set the mood baseline (a gloomy character vs a sunny one)? For now it's a setting.

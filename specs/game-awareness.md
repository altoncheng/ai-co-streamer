# Spec: Game awareness + per-game notes

- **Status:** Implemented
- **Date:** 2026-12-01

## Why

The co-host should know which game the streamer is playing and remember where he is in it across streams, so it can follow along like a friend who's watched every session. Knowing the game must never turn into spoilers or backseating (see the persona's "No spoilers, no backseating" rules).

## What

- **Which game:** `GAME` in `settings.py` names it. If `GAME` is empty, the game is read at startup from OBS: the window the Game Capture source (`OBS_GAME_SOURCE`) is set to, i.e. its `window` setting `Title:Class:exe.exe` (OBS escapes `:` in parts as `#3A`). The title is used; if it's blank, the exe name without `.exe`. If neither works, the game is unknown and everything else behaves as before.
- **Fixed for the session.** The game goes in the system prompt, which stays the same all stream so it's cached. Switching games = quit and restart (R in `run.bat`).
- **Per-game notes:** `games/<slug>.md` (gitignored, hand-editable, like `memory.md`). Loaded at startup into the system prompt after `memory.md`. On a clean quit, one extra call rewrites it from the old notes + this stream's summary + recent lines, backing up the old file to `memory_backups/<slug>_<stamp>.md` first. An empty or failed rewrite leaves it untouched.
- Notes record only what happened on stream: where he is, party/build/choices, what he's figured out, what he's stuck on, and his hint preference for this game (e.g. "okay with tips" / "no tips"). Never anything he hasn't reached.
- **Eyes** are told the game name so screen lines name things correctly, and to describe only what's visible.
- `memory.md` keeps a one-line-per-game list; details live in the game notes.

## Non-goals

- Web lookups (wikis, guides): they'd invite spoilers. The model's own knowledge is used only to understand the screen.
- Detecting a game switch mid-stream.

## Acceptance criteria

- [x] An OBS window setting `Title:Class:exe` gives the title; `#3A` in it becomes `:`.
- [x] A blank title falls back to the exe name without `.exe`; an empty or malformed setting gives no game.
- [x] A game name turns into a safe file slug (lowercase, dashes, no punctuation, never empty).
- [x] `GAME` from settings wins over the OBS-detected game; with neither, there's no game.
- [x] Reading the game from OBS returns the parsed title, and returns no game (never raises) when OBS can't be reached.
- [x] The system prompt is persona, then memory, then a section naming the game with its notes and a no-spoiler reminder; with no game there is no game section.
- [x] Saving game notes backs up the old file as `<slug>_<stamp>.md` and refuses empty text (same rules as `memory.md`).

## Test mapping

| Criterion | Test |
|---|---|
| Window parsing | `tests/test_game.py::test_parse_window_*` |
| Slug | `tests/test_game.py::test_slug_*` |
| Settings vs OBS | `tests/test_game.py::test_pick_game_*` |
| Reading from OBS | `tests/test_game.py::test_detect_game_*` |
| System prompt | `tests/test_game.py::test_build_system_*` |
| Notes backup | `tests/test_game.py::test_notes_save_*` |

## Open questions

- None.

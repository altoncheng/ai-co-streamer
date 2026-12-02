# Spec: Conversation mode + eyes (v1)

- **Status:** Implemented
- **Date:** 2026-12-01

## Why

The streamer wants the gremlin talking with them the whole stream, like a live conversation, and commenting on their gameplay from regular screenshots. Runs on a Windows streaming PC with an 8 GB NVIDIA GPU. Budget: as close to free as possible until the stream shows people like it.

## What

- **Brain:** Claude Haiku 5.5 by default (~$0.10/MTok in, $0.50/MTok out, so roughly $0.20–0.40 per 2-hour stream). Opus 5.5 selectable in `settings.py`.
- **Eyes:** a background loop screenshots the game (the OBS game source by default, see `eyes-game-only.md`) every `EYES_EVERY_SECONDS`, downsizes it, and asks the eyes model for one line describing what's happening. Those lines enter the transcript as `[screen] ...`. The talking brain reads text only.
- **Conversation pacing:** short cooldown, high reply chance; when the streamer is quiet for `IDLE_TALK_SECONDS` and the screen has changed since its last line, it talks on its own. (Calmer since: see `specs/comfortable-silence.md`.)
- **Barge-in:** with headphones on, the mic stays live while the gremlin talks; if the streamer starts speaking, playback stops mid-line.
- **Voice out:** edge-tts audio decoded and played to one or more chosen output devices (e.g. VB-Audio CABLE Input plus headphones), interruptible.
- **Speech-to-text:** faster-whisper on the NVIDIA GPU when available, CPU otherwise.
- **Dry run:** `--dry-run` uses canned lines and no API, to test audio routing for free.

## Non-goals

- Twitch chat reading, custom voice, local LLM.

## Acceptance criteria

- [x] Screen descriptions are stored in the transcript as `[screen]` lines and expire like speech.
- [x] The transcript reports whether a screen line arrived after a given time.
- [x] Idle talk happens only when: not muted, the streamer quiet for `idle_seconds`, its own last line at least `idle_seconds` ago, and the screen changed since then.
- [x] Spend tracking is safe to call from the eyes thread and the talk thread at once.
- [x] Replies strip transcript labels (`[you said]`, `[screen]`) if the model echoes them.

## Test mapping

| Criterion | Test |
|---|---|
| Screen lines, has_screen_since | `tests/test_banter.py::test_screen_*` |
| Idle talk | `tests/test_banter.py::test_idle_*` |
| Thread-safe spend | `tests/test_banter.py::test_spend_threads` |
| Label stripping | `tests/test_banter.py::test_trim_strips_transcript_labels` |

## Open questions

- None. Real latency and cost get measured on the first live test (the terminal prints both).

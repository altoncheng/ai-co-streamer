# Spec: Clip it

- **Status:** Implemented
- **Date:** 2026-12-02

## Why

The best moments of a stream are easy to lose. Streamlabs' AI co-host also acts as a producer and captures highlights. `docs/related-projects.md`, idea 3.

## What

- Saying a clip phrase ("clip that", "clip it"; `CLIP_PHRASES` in settings) or typing `c` + Enter saves OBS's replay buffer through obs-websocket, the same connection used to read the game name.
- If the replay buffer isn't running, it says so once with how to turn it on, instead of failing silently.
- Each clip is written to the session log as `[clip]`, so it's easy to find later.
- Nothing is sent anywhere: the clip is saved by OBS on this PC.

## Non-goals

- Clipping automatically from emotion. The key-moment scores arrive minutes late (they come from the stream summary), after the replay buffer has moved on. Revisit with live excitement detection (see the expressive-voice roadmap item).
- Editing or uploading clips.

## Acceptance criteria

- [x] Clip phrases are matched as whole words, case-insensitively ("clip that!" yes, "eclipse that" no).
- [x] With the replay buffer running, it saves and reports success.
- [x] With it stopped, it reports how to start it and doesn't try to save.
- [x] If OBS can't be reached, it reports that instead of raising.

## Test mapping

| Criterion | Test |
|---|---|
| all | `tests/test_clips.py` |

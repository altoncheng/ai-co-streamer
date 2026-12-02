# Spec: Outdated memories

- **Status:** Implemented
- **Date:** 2026-12-02

## Why

Memory v3 only adds lines. Companion apps that work this way (Replika) keep using facts that stopped being true: a changed job, a finished goal. `docs/related-projects.md`, idea 4.

## What

- At the end of a stream, the `remember` call may also write `outdated: <saved memory text>` for any saved memory this stream made untrue (he changed his mind, finished a goal, kept or broke a promise, dropped a nickname).
- The matching memory gets an `outdated` label in `memories.md`. It stays in the file as history but is never loaded into a stream.
- Matching is lenient (the model may paraphrase or copy the date prefix) but only marks one memory per line, and only if it's clearly the same one.
- Pinned memories are the streamer's: the model can't mark them outdated.
- A new memory that repeats an outdated one makes it current again, except one marked outdated by this same stream: the new line is usually its opposite ("loves the bow build" vs "hates the bow build" are 86% similar), so it's added as its own line.
- The streamer can add or remove `outdated` by hand.

## Non-goals

- Deleting memories. Outdated lines stay for history; the backup covers mistakes.
- Rewriting the text of old memories.

## Acceptance criteria

- [x] A line with `outdated ·` round-trips; select() never picks an outdated memory.
- [x] `outdated:` lines are read from the reply, with or without a leading `-` or `(date)` prefix; memory lines are not.
- [x] mark_outdated marks the closest match above the similarity bar, skips pinned and already-outdated ones, and ignores text that matches nothing.
- [x] Marking alone (no new memories) still saves the file, with a backup.
- [x] A new memory that merges into an outdated one clears the label.
- [x] A new memory similar to one outdated in the same stream is added as a new line; the outdated one stays outdated.

## Test mapping

| Criterion | Test |
|---|---|
| all | `tests/test_memstore.py` (`test_outdated_*`) |

# Spec: Memory (v2)

- **Status:** Implemented; long-term part superseded by `specs/memory-v3.md`
- **Date:** 2026-12-01

## Why

The gremlin only remembers the last ~2.5 minutes. the streamer wants callbacks across the whole stream and across streams (running jokes, promises, progress), like a co-host who knows them.

## What

**During the stream:** every `SUMMARY_EVERY_SECONDS`, transcript lines that have aged out of the short window are folded into a running "earlier this stream" summary (≤150 words) by one cheap call. The summary goes with every line the gremlin writes.

**Between streams:** `memory.md` is plain text the streamer can read and edit. It's loaded at startup into the system prompt (after the persona, so it stays cache-friendly). When he quits with `q` (or Ctrl+C), one call rewrites `memory.md` from the old file plus this stream's summary and recent lines. The previous version is saved to `memory_backups/` first.

Rules for the rewrite: keep what the streamer wrote by hand unless clearly outdated; stay under `MEMORY_MAX_WORDS`; record only stream-safe material (no health, family, addresses, finances, or private names); keep a "Recent streams" list of the last 5 one-line entries.

## Non-goals

- Vector search / retrieval. A short curated file is enough at this scale.
- Remembering chat users (comes with chat reading).

## Acceptance criteria

- [x] Lines that leave the short window are kept in an archive until summarized, then removed from it.
- [x] Lines still inside the short window are never handed to the summarizer.
- [x] The summary is due only after `SUMMARY_EVERY_SECONDS` and only if there's something new to fold in.
- [x] Saving memory backs up the old file first and writes the new one.
- [x] An empty or failed rewrite leaves `memory.md` untouched.

## Test mapping

| Criterion | Test |
|---|---|
| Archive / window | `tests/test_memory.py::test_archive_*` |
| Summary timing | `tests/test_memory.py::test_summary_due_*` |
| Backup + save, failed rewrite | `tests/test_memory.py::test_save_*` |

## Open questions

- None.

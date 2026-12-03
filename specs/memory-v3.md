# Spec: Memory v3 (longer in-stream memory, scored long-term memory, size setting)

- **Status:** Implemented
- **Date:** 2026-12-02

## Why

Memory v2 (`specs/memory.md`) keeps ~2.5 minutes word for word plus a 150-word summary, and rewrites a 500-word `memory.md` at the end of each stream. In practice:

- **In-stream:** a decision or event from a few minutes ago gets squeezed into the small summary or lost, so the co-host loses track of what just happened.
- **Between streams:** every rewrite compresses everything again, so details wear away, and an emotional moment competes equally with a passing comment.

The streamer wants more memory without blowing the budget, with a setting to scale it up or down.

## What

### A. Memory size setting

`MEMORY_SIZE = "light" | "normal" | "rich"` in settings (default `light`: same cost as v2, plus key moments and the scored store). Each level sets the numbers below; any single number can still be overridden in `settings_local.py`.

| | light (today) | normal | rich |
|---|---|---|---|
| Word-for-word window | 2.5 min | 8 min | 15 min |
| Stream summary | 150 words | 400 words | 800 words |
| Key moments kept all stream | 10 | 30 | 60 |
| Long-term memories in the prompt | 500 words | 900 words | 1,500 words |
| Est. extra cost per 2-hour stream vs light | - | ~$0.03-0.10 | ~$0.08-0.25 |

Estimates; measured cost replaces them after a few streams (the spend line already reports it).

### B. Key moments (in-stream)

- When older lines are summarized, the same call also returns **key moments**: decisions, choices, deaths, wins, promises, strong reactions, each labeled in the same format as long-term memories (type, importance 1-10, emotion 1-10, text).
- Same labels in and out of the stream means no translation step: at quit, key moments with importance 7+ become long-term memories directly, without an extra model call.
- Labels and scores are for storage and selection only. In the prompt, key moments are rendered compactly (time + text), so the labels don't cost input tokens on every line.
- Key moments are kept **word for word for the whole stream**, up to the level's limit; when full, the lowest-scoring one is dropped. They're sent with every line, so "I picked the archer" twenty minutes ago is still there.
- The summary becomes the loose narrative; key moments are the facts the co-host must not forget.

### C. Keeping it cheap: cache the stable part

- The prompt is ordered most-stable first: system prompt (persona + long-term memory + game notes, fixed all stream) → stream summary + key moments (change every few minutes) → recent transcript (changes every call).
- A second cache breakpoint after the summary/key-moments block means calls between summaries read it at the cached price (about a tenth). Only the recent transcript is paid at full price.

### D. Long-term memory store

- A new file, `memories.md` (replaces `memory.md`) (gitignored, hand-editable), with one memory per line:
  `- 2026-12-01 · event · FFT · imp 8 · emo 9 · Beat the boss after six tries; chat clipped the yell.`
  Types: event, decision, promise, joke, preference, insight, stream, self (`self`: things the co-host said about itself, `specs/character.md`). Game is optional. A line can be marked `pinned`.
- **At quit:** key moments with importance 7+ are promoted directly; one call adds anything else worth keeping (jokes, preferences, promises) plus a one-line `stream` entry for the day. New memories are **appended**. Existing lines are never rewritten by the model; near-duplicates are merged into one stronger entry.
- **At startup:** every memory gets a score from importance, emotion, recency (fades with age, half-life `MEMORY_HALF_LIFE_DAYS`, default 30; insights fade 4x slower) and a boost if it's about the game being played. The top memories that fit the level's word budget go into the system prompt, plus all pinned ones. The rest stay on disk.
- **Reflections:** every `REFLECT_EVERY_STREAMS` streams (default 5, 0 = off), one call reads recent memories and writes a few `insight` memories that predict behavior ("rushes bosses without healing", "goes quiet when stuck, not when bored"). Insights score high and outlast the events behind them.
- **Migration:** on first run, the existing `memory.md` is split into memories (its "About him" section becomes pinned). `memory.md` is backed up, not deleted.
- Stream-safe rules from v2 still apply to everything written.

## Non-goals

- Vector search / embeddings. Scored lines in a text file are enough at this scale.
- Changing memory mid-stream (the system prompt stays fixed so it stays cached).

## Acceptance criteria

- [x] Each `MEMORY_SIZE` level sets the window, summary length, key-moment limit and long-term budget; a value set in `settings_local.py` wins over the level.
- [x] Key moments are kept all stream; when over the limit, the lowest-scoring one is dropped.
- [x] The prompt puts summary + key moments in a cacheable block before the recent transcript.
- [x] A memory line round-trips: parse → write → parse gives the same entry; malformed lines are kept as-is and ignored for scoring.
- [x] Scoring: higher importance, higher emotion, more recent and same-game each raise the score; pinned are always included.
- [x] Selection never exceeds the word budget (pinned first, then by score).
- [x] New memories are appended; existing lines (including hand edits) are never changed except by an explicit merge of near-duplicates.
- [x] Migration splits `memory.md` into memories, backs it up, and runs only once.
- [x] Any failed memory call leaves the files untouched (as in v2).

## Test mapping

| Criterion | Test |
|---|---|
| Size levels and overrides | `tests/test_local_files.py::test_memory_level_*` |
| Key moments | `tests/test_memstore.py::test_key_moments_*`, `test_parse_summary_*` |
| Prompt layout (caching) | `tests/test_memstore.py::test_line_prompt_*` |
| Line format | `tests/test_memstore.py::test_line_*`, `test_malformed_*`, `test_scores_are_clamped` |
| Scoring | `tests/test_memstore.py::test_score_*`, `test_insights_fade_slower` |
| Selection and budget | `tests/test_memstore.py::test_select_*` |
| Append, keep hand edits, merge | `tests/test_memstore.py::test_store_*` |
| Migration | `tests/test_memstore.py::test_migrate_*` |
| Failed calls leave files alone | `tests/test_memstore.py::test_store_add_nothing_leaves_file_alone` |

## Open questions

- None. Decided: default `light`; reflections every 5 streams (setting); 30-day half-life (setting).

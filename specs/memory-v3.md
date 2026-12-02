# Spec: Memory v3 (longer in-stream memory, scored long-term memory, size setting)

- **Status:** Draft
- **Date:** 2026-12-02

## Why

Memory v2 (`specs/memory.md`) keeps ~2.5 minutes word for word plus a 150-word summary, and rewrites a 500-word `memory.md` at the end of each stream. In practice:

- **In-stream:** a decision or event from a few minutes ago gets squeezed into the small summary or lost, so the co-host loses track of what just happened.
- **Between streams:** every rewrite compresses everything again, so details wear away, and an emotional moment competes equally with a passing comment.

The streamer wants more memory without blowing the budget, with a setting to scale it up or down.

## What

### A. Memory size setting

`MEMORY_SIZE = "light" | "normal" | "rich"` in settings (default `normal`). Each level sets the numbers below; any single number can still be overridden in `settings_local.py`.

| | light (today) | normal | rich |
|---|---|---|---|
| Word-for-word window | 2.5 min | 8 min | 15 min |
| Stream summary | 150 words | 400 words | 800 words |
| Key moments kept all stream | 10 | 30 | 60 |
| Long-term memories in the prompt | 500 words | 900 words | 1,500 words |
| Est. extra cost per 2-hour stream vs light | - | ~$0.03-0.10 | ~$0.08-0.25 |

Estimates; measured cost replaces them after a few streams (the spend line already reports it).

### B. Key moments (in-stream)

- When older lines are summarized, the same call also returns **key moments**: decisions, choices, deaths, wins, promises, strong reactions, each with an importance score (1-10) and an emotion score (1-10).
- Key moments are kept **word for word for the whole stream**, up to the level's limit; when full, the lowest-scoring one is dropped. They're sent with every line, so "I picked the archer" twenty minutes ago is still there.
- The summary becomes the loose narrative; key moments are the facts the co-host must not forget.

### C. Keeping it cheap: cache the stable part

- The prompt is ordered most-stable first: system prompt (persona + long-term memory + game notes, fixed all stream) → stream summary + key moments (change every few minutes) → recent transcript (changes every call).
- A second cache breakpoint after the summary/key-moments block means calls between summaries read it at the cached price (about a tenth). Only the recent transcript is paid at full price.

### D. Long-term memory store

- A new file, `memories.md` (gitignored, hand-editable), with one memory per line:
  `- 2026-12-01 · event · FFT · imp 8 · emo 9 · Beat the boss after six tries; chat clipped the yell.`
  Types: event, decision, promise, joke, preference, insight. Game is optional. A line can be marked `pinned`.
- **At quit:** the stream's key moments plus one extra call produce new memories, which are **appended**. Existing lines are never rewritten by the model; near-duplicates are merged into one stronger entry.
- **At startup:** every memory gets a score from importance, emotion, recency (fades with age, half-life ~30 days) and a boost if it's about the game being played. The top memories that fit the level's word budget go into the system prompt, plus all pinned ones. The rest stay on disk.
- **Reflections:** every 5 streams, one call reads recent memories and writes a few `insight` memories that predict behavior ("rushes bosses without healing", "goes quiet when stuck, not when bored"). Insights score high and outlast the events behind them.
- **Migration:** on first run, the existing `memory.md` is split into memories (its "About him" section becomes pinned). `memory.md` is backed up, not deleted.
- Stream-safe rules from v2 still apply to everything written.

## Non-goals

- Vector search / embeddings. Scored lines in a text file are enough at this scale.
- Changing memory mid-stream (the system prompt stays fixed so it stays cached).

## Acceptance criteria

- [ ] Each `MEMORY_SIZE` level sets the window, summary length, key-moment limit and long-term budget; a value set in `settings_local.py` wins over the level.
- [ ] Key moments are kept all stream; when over the limit, the lowest-scoring one is dropped.
- [ ] The prompt puts summary + key moments in a cacheable block before the recent transcript.
- [ ] A memory line round-trips: parse → write → parse gives the same entry; malformed lines are kept as-is and ignored for scoring.
- [ ] Scoring: higher importance, higher emotion, more recent and same-game each raise the score; pinned are always included.
- [ ] Selection never exceeds the word budget (pinned first, then by score).
- [ ] New memories are appended; existing lines (including hand edits) are never changed except by an explicit merge of near-duplicates.
- [ ] Migration splits `memory.md` into memories, backs it up, and runs only once.
- [ ] Any failed memory call leaves the files untouched (as in v2).

## Open questions

- Default level: `normal`?
- Reflection every 5 streams, or on demand only?
- Half-life of ~30 days for fading: right feel?

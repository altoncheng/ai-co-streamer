# Spec: Streamed voice

- **Status:** Implemented
- **Date:** 2026-12-02

## Why

Today it waits for the whole reply, then for the whole voice clip, before saying anything. Open-source AI streamers (kimjammer/Neuro) start speaking while the rest is still being written. `docs/related-projects.md`, idea 1.

## What

- The reply is streamed from Claude. As soon as the first sentence is complete it goes to the voice, and later sentences are voiced while earlier ones play.
- Silence still works: if the first sentence is a pass, nothing is said.
- The reply is still capped at `MAX_SENTENCES`; echoed labels ("Gremlin:", "[you said]") are still stripped.
- The caption grows sentence by sentence.
- Interrupting (talking over it, or muting) stops playback and voicing for the rest of the line, even if you stop talking before the next sentence; the line is logged as cut off. The rest of the reply is still read, and the next line waits for that, so its cost is counted first.
- A reply refused partway stops there (what was already said can't be unsaid).
- The console shows time to the first word instead of time to the full reply.
- `STREAM_VOICE = False` in settings goes back to one voice request per line.

## Non-goals

- Streaming the audio of one sentence while it's being voiced (edge-tts sends MP3 that would need streaming decode). A later step if sentence-level streaming isn't fast enough.
- Streaming for non-Haiku models: they use the server-side fallback beta, which isn't streamed here; they get one voice request per line.

## Acceptance criteria

- [x] Streamed text is split into sentences as each one ends; a period inside a number, or "..." with no space after it, doesn't end one early. ("Well... I think" becomes two pieces, which sounds the same spoken.)
- [x] Labels and quotes are stripped from the first sentence.
- [x] No more than the sentence cap is emitted; the remainder is ignored.
- [x] Leftover text without end punctuation is emitted at the end.

## Test mapping

| Criterion | Test |
|---|---|
| all | `tests/test_banter.py` (`test_sentence_stream_*`) |

## Not covered by tests

Streaming from the API and the voice pipeline (network and audio); checked in a live run.

# Spec: Banter loop (v0)

- **Status:** Implemented
- **Date:** 2026-11-30

## Why

The streamer wants an AI co-host that banters off what they say on stream, Neuro-style, on a laptop with no GPU and a small token budget.

## What

Mic → local speech-to-text (faster-whisper, CPU) → rolling transcript → banter policy decides whether to speak → Claude writes a 1–2 sentence line in the gremlin persona → text-to-speech (edge-tts, macOS `say` as fallback) → caption file for OBS.

Key decisions:
- Hosted LLM (no local model: the CPU is needed for OBS, the game and Whisper).
- The co-host speaks only at pauses, after a cooldown, with a reply chance, so it doesn't talk over the streamer or answer every sentence.
- The mic is ignored while the co-host speaks, so it doesn't hear itself.
- A hard spending cap per session; when hit, the co-host goes quiet instead of spending more.
- Terminal keys instead of global hotkeys (no macOS Accessibility permission needed).

## Non-goals

- Reading Twitch chat (later).
- Animated avatar driving (use a PNGTuber that reacts to audio).
- Local LLM.

## Acceptance criteria

- [x] The transcript keeps only lines from the last `memory_seconds`, oldest first.
- [x] No reply while the cooldown since the last reply is running, unless forced.
- [x] After the cooldown, a pause triggers a reply with probability `reply_chance`.
- [x] A forced reply (Enter key) or the wake word in the latest line skips cooldown and chance.
- [x] Muted means no reply, even when forced.
- [x] Spend is tracked from token usage; once the cap is reached, no more replies.
- [x] Replies longer than the line cap are trimmed to whole sentences.

## Test mapping

| Criterion | Test |
|---|---|
| Transcript window | `tests/test_banter.py::test_transcript_*` |
| Cooldown, chance, forced, wake word, mute | `tests/test_banter.py::test_policy_*` |
| Spend cap | `tests/test_banter.py::test_spend_*` |
| Trimming | `tests/test_banter.py::test_trim_*` |

## Open questions

- None for v0. Tuning numbers are in `settings.py`.

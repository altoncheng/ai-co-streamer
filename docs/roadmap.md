# Roadmap

What's planned next, roughly in order. Each item gets a spec in `specs/` before it's built.

## 1. Memory v3 (built; needs live testing)

- **Within a stream:** keep more context so the co-host doesn't lose track of something from a few minutes ago (a decision, a death, a choice). Important moments are kept word for word for the whole stream.
- **Between streams:** a memory store of individual entries scored for importance and emotional weight, instead of one file rewritten (and compressed) every stream. The best-scoring entries go into the prompt; nothing is thrown away. Occasional "reflections" capture patterns that predict what the streamer will do.
- **A memory size setting** (`light` / `normal` / `rich`) to trade context against cost.
- Spec: `specs/memory-v3.md`.

## 2. Expressive voice

- The co-host's energy should rise and fall with the moment: calm while exploring, hyped at a big win, quiet when things are tense.
- The model tags each line with an energy level; the voice follows it.
- The current voice service (edge-tts) can only change speed, pitch and volume, not emotional style. Bigger swings need a more expressive voice service; compare quality, delay and cost before choosing.

## 3. Avatars and a demo

- New avatars for the streamer and the co-host.
- A short clip at the top of the README showing it on stream.

## Ideas from related projects

See `docs/related-projects.md`.

Built (need live testing):

- **Streamed voice:** starts speaking the first sentence while the rest is written. `specs/streamed-voice.md`.
- **Clip it:** "clip that" saves OBS's replay buffer. `specs/clip-markers.md`.
- **Outdated memories:** the end-of-stream call can mark old memories as no longer true. `specs/outdated-memories.md`.
- **Answer when asked:** questions and "you" lines get an answer without the wake word. `specs/answer-when-asked.md`.
- **Character:** a private character sheet (who it is, its world, tastes, a flaw) and `self` memories for what it says about itself. `specs/character.md`.
- **Presence pacing:** short reactions to big moments, a check-in after 2 quiet minutes, a reflective line every ~6 minutes. `specs/presence-pacing.md`.

Not yet:

- **Live state:** a mood that drifts with events, a guess at how the streamer is doing, and check-ins and reflections saved for breakpoints (menus, deaths, loading). `specs/live-state.md` (draft).

- Smart turn detection instead of a fixed pause.
- Automatic clips on high-excitement moments (needs live excitement detection; pairs with expressive voice).
- Keyword-triggered memories.

## Later

- Reading Twitch chat.
- A faster local voice (e.g. Kokoro on the GPU) to cut reply delay.

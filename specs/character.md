# Spec: Character

- **Status:** Implemented
- **Date:** 2026-12-03

## Why

The persona says *how* the co-host talks, but barely *who* it is ("a friendly little robot who lives in the streamer's computer"). With nothing of its own, it can only react and ask. Research (`docs/conversation.md`, findings 11-16): a chatbot that shares about itself is enjoyed more and gets shared with more deeply; a short seed identity anchors behavior; for an AI streamer, a *consistent* persona is what feels real; a small flaw makes a capable character likable; and it should be openly an AI with a life, not a fake human.

## What

- **A character sheet:** `character.md`, next to `persona.md`. It's personal and gitignored, made from `character.example.md` on first run like the persona. It's loaded into the system prompt under `# Your character sheet`, *before* the persona (then `# How you act on stream`). Who it is comes first so the persona's rules on when to speak and how to reply come last and win: in the talk eval, a sheet placed after the persona made it narrate its reasoning and pulled ordinary lines toward its own bits. It stays fixed all stream, so it's cached and costs almost nothing per line. Sections:
  - **Who you are:** one short paragraph, the seed identity.
  - **Your world:** where it lives, what its days are like when he isn't streaming. An AI's life, not a human one.
  - **You and the streamer:** how they met, what it thinks of him.
  - **Tastes and opinions:** games, genres, music, food it can't eat; a few strong opinions it'll defend.
  - **A flaw:** one harmless, recurring weakness.
  - **Something you want:** a small goal or dream it brings up now and then.
  - **Running bits:** catchphrases or inside jokes to start from.
  - **What you're not:** what it doesn't claim (a body, a human past, real-world feelings it can't have) and how it talks about that.
  - Under ~350 words: detail helps, but a short sheet is easier to keep consistent.
- **Persona rules** (example and the guidance in `docs/conversation.md`):
  - Now and then, share something of your own (an opinion, a bit of your world) when it connects to what's happening, then hand the focus back.
  - Answer questions about yourself from your sheet and memories. Small new details are fine if they fit; never contradict what's written.
- **It grows:** a new memory type, `self`. At the end of a stream, new things the co-host said about itself that aren't in the sheet (a new opinion, a new bit of lore) are saved as `self` memories, which fade as slowly as insights. Next stream they're loaded with the other memories, so what it said stays true. The sheet stays the user's: the AI never edits it.
- Setting: `CHARACTER_FILE = "character.md"`; empty or missing file = no character section.
- Talk eval: cases for being asked about itself, checked by reading (consistency can't be scored automatically).

## Non-goals

- Writing the user's character for them in the repo: `character.md` is private. The example is a fill-in template with one short sample.
- Changing the voice to fit the character (separate voice work).
- Mood or emotion state (see roadmap).
- Letting the AI rewrite its own sheet.

## Acceptance criteria

- [x] `character.md` is created from the example if missing, is gitignored, and is added to the system prompt under `# Your character sheet`, before the persona and memories.
- [x] A missing or empty character file adds nothing.
- [x] `self` is a valid memory kind, fades like `insight`, and the end-of-stream prompt asks for new self-facts not already in the sheet or saved memories.
- [x] The example persona has the share-and-hand-back and don't-contradict rules.
- [x] The talk eval has "asked about itself" cases.

## Test mapping

| Criterion | Test |
|---|---|
| Loaded in the system prompt | `tests/test_game.py::test_system_includes_character` |
| Missing or empty file | `tests/test_game.py::test_system_without_character` |
| `self` memories | `tests/test_memstore.py::test_self_kind_parses`, `test_self_kind_fades_like_insight` |
| Remember prompt | `tests/test_memstore.py::test_remember_prompt_asks_for_self` |
| Persona example | `tests/test_local_files.py::test_persona_example_has_character_rules` |
| Example sheet, gitignore, loading | `tests/test_local_files.py::test_character_example_has_sections`, `test_character_file_is_gitignored`, `test_load_character` |

## Open questions

- None. The user's own sheet is in their private `character.md`.

# AGENTS.md — AI Co-Streamer

Canonical rules for every AI agent working in this repo. `CLAUDE.md` and `GEMINI.md` are import stubs pointing here. Add a rule every time an agent does something it should not do again.

## Project

- **What this is:** A voice-driven AI co-host that listens to the streamer and banters back (mic → faster-whisper → Claude → edge-tts → OBS caption file).
- **Stack:** Python 3.12 (`.venv`), anthropic SDK (Claude Haiku), faster-whisper (NVIDIA GPU or CPU), sounddevice, edge-tts, obsws-python. Runs on Windows (main) and macOS.
- **Owner's notes:** if a gitignored `CLAUDE.local.md` exists, it says where the owner keeps the why/status. This repo holds the what/how: specs and code. Human design decisions are in `docs/decisions.md`.

## Workflow: spec → tests → implement

1. Every feature starts as a spec in `specs/` (copy `specs/_TEMPLATE.md`). No spec, no feature.
2. Acceptance criteria in the spec become failing tests in `tests/` BEFORE implementation. Tests are the contract — when writing them, do not peek at any existing implementation to derive expectations.
3. Implement until tests pass. Definition of done: tests + lint green in CI, spec checklist ticked, human has read the diff.

## Prototype vs production boundary (hard rule)

- `experiments/` is the vibe-coding zone: no specs or tests required. `src/` may NEVER import from it.
- Promoting an experiment to `src/` means writing its spec and tests first — expect a rewrite, not a copy-paste.
- Everything in `src/` is production-grade: spec'd, tested, reviewed.

## Conventions

- User-tunable defaults live in root `settings.py` (per-machine overrides in gitignored `settings_local.py`); personality lives in gitignored `persona.md`, made from committed `persona.example.md`. Pure, testable logic goes in `src/cohost/banter.py`.
- A failed API or TTS call must never crash a live stream: log one line and stay quiet.
- Model defaults to `claude-haiku-5-5` at low effort (cost: ~1,500 calls a stream); only switch models if the streamer asks.
- Match the style of surrounding code; when in doubt, read a neighboring file first.

## Hard rules

- Never commit secrets; `.env` is gitignored and stays that way.
- Never weaken or delete a failing test to make it pass — fix the code or flag the spec conflict to the human.

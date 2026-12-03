# AGENTS.md — AI Co-Streamer

Canonical rules for every AI agent working in this repo. `CLAUDE.md` and `GEMINI.md` are import stubs pointing here. Add a rule every time an agent does something it should not do again.

## Project

- **What this is:** A voice-driven AI co-host that listens to the streamer and banters back (mic → faster-whisper → Claude → edge-tts → OBS caption file).
- **Stack:** Python 3.12 (`.venv`), anthropic SDK (Claude Haiku), faster-whisper (NVIDIA GPU or CPU), sounddevice, edge-tts, obsws-python. Runs on Windows (main) and macOS.
- **Owner's notes:** if a gitignored `CLAUDE.local.md` exists, it says where the owner keeps the why/status. This repo holds the what/how: specs and code. Human design decisions are in `docs/decisions.md`.

## Workflow: spec → tests → implement

1. Every feature starts as a spec in `specs/` (copy `specs/_TEMPLATE.md`). No spec, no feature.
2. Acceptance criteria in the spec become failing tests in `tests/` BEFORE implementation. Tests are the contract — when writing them, do not peek at any existing implementation to derive expectations.
3. Implement until tests pass. Definition of done: the checklist below, spec checklist ticked, human has read the diff.

## Checking work (before calling anything done)

1. **Spec first.** The human agrees the acceptance criteria before tests are written. Cheapest place to catch a wrong idea.
2. **Tests that can fail.** Each criterion has a test that fails without the change. Spot-check by breaking the code once and watching a test go red. No tests that only assert what a mock was told to return.
3. **Automatic checks.** `check.bat` runs lint + tests. The pre-commit hook (`.githooks/pre-commit`, enabled with `git config core.hooksPath .githooks`) runs them plus a private-file and API-key scan on every commit; CI runs them on every push. Never `--no-verify`.
4. **Run it for real.** Audio, pacing or startup changes: `run.bat --dry-run`. Anything the API touches: a short live run. Unit tests mock the edges; the edges are where it breaks.
5. **Evals for behavior.** Prompt, persona or cue changes: run `run.bat eval` before and after and compare. Session logs (`logs/`) are the real-world check.
6. **Second opinion.** Bigger changes get a fresh-context review against the spec (`/code-review`, or the `code-reviewer` agent in `.claude/agents/`).
7. **Small commits.** One change per commit, message says what and why.
8. **Learn from mistakes.** When an agent gets something wrong, add a rule to this file.

## Branches and pull requests

- **Every change goes through a pull request**, even a typo fix: `main` is protected and nobody pushes to it directly.
- Small changes (docs, typos, settings defaults) need only the checks and a quick read of the diff. Features and behavior changes follow all the steps below.
  1. Branch from an up-to-date `main`: `feature/<name>`, `fix/<name>` or `docs/<name>`.
  2. Spec, tests, code, as above. Commit each working step.
  3. Before opening the PR: `check.bat`, a dry run, and the `code-reviewer` agent against the spec. Fix what it finds.
  4. The human pushes and opens the PR (`gh pr create --fill`). The template's checklist is the definition of done.
  5. Review on the PR: `/code-review --comment <PR number>` posts findings as inline comments. The human reads the diff for intent, risk and privacy, not every line.
  6. CI must pass. Squash or rebase merge (keeps `main` a straight line); the branch is deleted.
- Agents never push, merge, or change repository settings; the human does.
- Live-run results go in the PR description when the change touches audio, pacing, the API or OBS.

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

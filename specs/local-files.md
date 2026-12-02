# Spec: Local persona + local settings

- **Status:** Implemented
- **Date:** 2026-12-01

## Why

The repo may go public on GitHub. The streamer's tuned personality and this PC's device setup shouldn't be in it, and the Mac and Windows PC need different settings without overwriting each other. Same pattern as `.env` / `.env.example` and `memories.md` / `memories.example.md`: commit a template, keep the real file local.

## What

- **Persona:** `persona.example.md` is committed (a good generic co-host). `persona.md` is gitignored and is what the co-host actually reads. On startup, if `persona.md` doesn't exist, it's copied from `persona.example.md`. An existing `persona.md` is never touched.
- **Memory** uses the same copy-if-missing helper (it already did this inline).
- **Settings:** `settings.py` holds public defaults. An optional, gitignored `settings_local.py` next to it is run at the end of `settings.py`, so anything it assigns wins, and it can refer to earlier values (e.g. `WAKE_WORDS = [NAME, "buddy"]`). `settings_local.example.py` is committed as a starting point.
- A name in `settings_local.py` that isn't a known setting (e.g. a typo like `MIC_DEVICES`) prints a one-line warning instead of being silently ignored.
- **Wake words:** `NAME` always counts as a wake word; `WAKE_WORDS` lists extra ones, so changing `NAME` in `settings_local.py` updates the wake word too.
- This PC's device names move out of `settings.py` into its `settings_local.py`; the public defaults are `None` (system default devices).

## Non-goals

- Encrypting or syncing local files between machines.
- Cleaning git history (done separately before going public).

## Acceptance criteria

- [x] With no `persona.md`, the copy-if-missing helper creates it from the example (applying name replacements) and reports that it did.
- [x] An existing file is left exactly as it is.
- [x] With neither file present, nothing is created and no error is raised.
- [x] `settings_local.py` values override `settings.py` defaults, and can use earlier values.
- [x] Without `settings_local.py`, the defaults are used.
- [x] An unknown uppercase name in `settings_local.py` is reported.
- [x] `NAME` is always a wake word, plus any in `WAKE_WORDS`.

## Test mapping

| Criterion | Test |
|---|---|
| Copy if missing | `tests/test_local_files.py::test_copy_*` |
| Settings override | `tests/test_local_files.py::test_settings_*` |
| Wake words | `tests/test_local_files.py::test_wake_words_*` |

## Open questions

- None.

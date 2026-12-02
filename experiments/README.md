# experiments/ — the vibe-coding zone

Rules of this folder:

1. Anything goes: no specs, no tests, no review. Explore at full speed.
2. `src/` may never import from here. CI does not run against this folder.
3. Promotion to `src/` = write the spec (`specs/`) and tests first, then rewrite. Copy-paste promotion is how prototypes ship by accident.
4. Stale experiments get deleted, not maintained. If it mattered, it got promoted.

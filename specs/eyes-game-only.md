# Spec: Eyes see only the game

- **Status:** Implemented
- **Date:** 2026-12-01

## Why

The gaming monitor on the streamer's Windows PC also shows sensitive things (Discord, browser, DMs). v1 eyes screenshot the whole monitor and send it to Anthropic. Screenshots must contain the game and nothing else.

## What

- **Default source is OBS.** Eyes ask OBS (built-in obs-websocket v5, `GetSourceScreenshot`) for a picture of one named source: the Game Capture source (`OBS_GAME_SOURCE`, default `"Game Video Capture"`). OBS renders only that source, so windows, popups and notifications on top of the game are not in the picture, and it works whichever monitor the game is on.
- OBS connection: `OBS_HOST`, `OBS_PORT` in `settings.py`; the websocket password comes from `OBS_PASSWORD` in `.env` (the streamer types it there himself; never logged).
- OBS scales the image to `SCREEN_MAX_WIDTH` wide and returns JPEG.
- **Never fall back to the monitor.** If OBS is closed, the password is wrong, or the source is missing, that cycle sends nothing. One console line when it goes down, one when it comes back; no spam. It retries every cycle.
- **Skip blank frames.** Game Capture returns a black frame when no game is hooked; those are not sent (saves money, avoids "the screen is black" lines).
- Whole-monitor capture stays available only as an explicit opt-in: `EYES_SOURCE = "monitor"`. Any other value stops the program at start with a clear message.

## Non-goals

- Cropping or blurring parts of the game image (HUD, chat overlays inside the game).
- Auto-detecting which game is running; the OBS source already targets the game.

## Acceptance criteria

- [x] An OBS data URL (`data:image/jpg;base64,...`) decodes to the image bytes; anything that isn't an image data URL raises `ValueError`.
- [x] An all-black frame counts as blank; a normal game frame does not.
- [x] One eyes cycle: when paused it grabs nothing; when the grab returns nothing or a blank frame it does not call describe; otherwise it describes the frame and reports the line.
- [x] The OBS grabber asks OBS for the configured source name, as JPEG, at `max_width` wide.
- [x] When OBS can't be reached, the OBS grabber returns nothing and the whole-monitor capture is never called.
- [x] While OBS stays down it prints one "down" line, not one per cycle; after it reconnects it prints one "back" line and returns frames again.
- [x] `EYES_SOURCE` values other than `"obs"` or `"monitor"` stop at startup with a message.

## Test mapping

| Criterion | Test |
|---|---|
| Data URL decoding | `tests/test_eyes.py::test_decode_*` |
| Blank frames | `tests/test_eyes.py::test_blank_*` |
| Eyes cycle | `tests/test_eyes.py::test_tick_*` |
| Source name / format / width | `tests/test_eyes.py::test_obs_asks_for_source` |
| No monitor fallback | `tests/test_eyes.py::test_obs_down_never_captures_monitor` |
| Down/back logging | `tests/test_eyes.py::test_obs_logs_once_and_recovers` |
| Bad EYES_SOURCE | `tests/test_eyes.py::test_make_grab_rejects_unknown_source` |

## Open questions

- None.

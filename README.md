# AI Co-Streamer

An AI co-host for live streams. It hangs out with you the whole stream, watches your game through OBS, and remembers your progress between streams.

> **Status:** early, built for one streamer's setup and shared in case it's useful. Windows is the main target. Expect rough edges.

```
your mic ──→ Whisper (on your GPU) ───────────┐
game screen → screenshot every 10 s → Haiku ──┤ "[screen] boss at half health..."
                                              ▼
                          Claude Haiku 5.5 writes the gremlin's line
                                              ▼
        voice (edge-tts) → VB-Cable → OBS + gremlin avatar   (+ your headphones)
```

It's comfortable with silence: it speaks when it has a question, an idea, a joke or something worth noticing, always answers when you talk to it, and stops mid-sentence when you start talking.

Why it's built this way (model choice, cost, privacy): [docs/design-notes.md](docs/design-notes.md). What makes it good company: [docs/conversation.md](docs/conversation.md). Similar projects and what was borrowed: [docs/related-projects.md](docs/related-projects.md).

## Requirements

- Windows 10/11 (macOS works with CPU speech-to-text; less tested)
- Python 3.12
- OBS Studio 30 or newer (WebSocket server built in)
- An Anthropic API key with credit (platform.claude.com)
- VB-Audio Virtual Cable (free), to route the voice into OBS
- Headphones, so it doesn't hear itself
- An NVIDIA GPU is recommended for speech-to-text; CPU works with a smaller model

## Windows setup (once)

1. **Get the code:** `git clone https://github.com/altoncheng/ai-co-streamer.git`, or *Code → Download ZIP* on GitHub and unzip it.
2. **Install Python 3.12:** open PowerShell and run `winget install Python.Python.3.12`.
3. **Double-click `setup.bat`.** It installs everything, including GPU speech-to-text if you have an NVIDIA graphics card. Takes a few minutes.
4. **API key:** at platform.claude.com, buy the minimum $5 of credit and create an API key. Open `.env` in Notepad and paste it after `ANTHROPIC_API_KEY=`. Never share or commit this file.
5. **Install VB-Audio Virtual Cable** (free, vb-audio.com/Cable). Restart afterward.

## Route the audio

1. Run `run.bat devices` (from a terminal in this folder) to see your mics, outputs and monitors.
2. Copy `settings_local.example.py` to `settings_local.py` and set your devices there (it's gitignored and overrides `settings.py`):
   ```python
   OUTPUT_DEVICES = ["CABLE Input", "Headphones"]   # use names from the device list
   MIC_DEVICE = "your mic's name"                   # or None for the Windows default
   OBS_GAME_SOURCE = "Game Video Capture"           # your Game Capture source's name in OBS
   ```
3. **OBS:**
   - Eyes: Tools → WebSocket Server Settings → tick *Enable WebSocket server*, then *Show Connect Info* and copy the Server Password into `.env` after `OBS_PASSWORD=`.
   - Audio: add an *Audio Input Capture* of **CABLE Output**. That's the gremlin's voice.
   - Avatar: add an **Image Reaction** source (OBS plugin) with an idle and a talking image, listening to CABLE Output.
   - If you have your own avatar or VTuber model, keep it listening to your real mic, so each character only animates for its own voice.
   - Caption (optional): a Text source with "Read from file" pointing at `captions.txt` in this folder.
4. **Test for free:** `run.bat --dry-run` speaks canned lines with no API calls. Check that OBS hears it, the avatar flaps, and you hear it in your headphones.

## Run it

Double-click `run.bat`. Stay quiet for a second while it measures room noise, then talk to it. After you quit with `q`, press **R** to start it again (do this after switching games or editing settings or `persona.md`), or **Q** to close the window.

| Key (type in the window, then Enter) | Does |
|---|---|
| Enter | make it say something now |
| `m` | mute / unmute (also pauses screenshots) |
| `c` | save a clip (same as saying "clip that") |
| `s` | show spending so far |
| `q` | quit |

Saying "Gremlin" makes it answer right away. A question or "you" counts too: it always hears those out and answers if you were talking to it, but stays quiet for "you know" filler or talk aimed at chat.

**Clips:** say "clip that" (or type `c`) and OBS saves its replay buffer, the last minute or so of the stream, to your recordings folder. Turn the replay buffer on once in OBS > Settings > Output > Replay Buffer, and press Start Replay Buffer before streaming. Each clip is marked `[clip]` in the session log.

**Wear headphones.** With `HEADPHONES = True` it keeps listening while it talks, so you can interrupt it. On speakers it would hear itself. Set `HEADPHONES = False` if you must use speakers.

**Privacy:** every 10 seconds a picture of your OBS game source (`OBS_GAME_SOURCE`) goes to Anthropic. Only that source: not your desktop, other windows, or popups on top of the game. If OBS is closed or the source is missing, it sends nothing (it never falls back to the whole screen). Anything drawn *inside* the game capture is still sent, and `m` pauses screenshots. `EYES_SOURCE = "monitor"` sends the whole `SCREEN_MONITOR` instead. Don't use it on a monitor with anything personal on it.

## Memory

- **During the stream:** it remembers the last few minutes word for word. Every 4 minutes, older talk is folded into an "earlier this stream" summary, and **key moments** (decisions, deaths, wins, promises, big reactions) are pulled out and kept word for word all stream. So a choice you made an hour ago doesn't get lost.
- **Between streams:** `memories.md` holds one memory per line, each labeled with a type and two scores: how much it will matter (importance) and how strongly you reacted (emotion). At the start of a stream it loads the best ones: important, emotional, recent, and about the game you're playing. The rest stay in the file, never thrown away.
- **When you quit with `q` or Ctrl+C**, the important key moments are saved, plus a few more memories (jokes, promises, preferences) and a one-line note about the stream. Similar memories are merged instead of repeated. Every 5 streams it also writes a few *insights*: patterns like "rushes bosses without healing". Closing the window skips all of this.
- **`memories.md` is yours to edit.** Delete anything wrong or anything you don't want said on stream, change scores, or add `pinned` to a line so it's always loaded. When a stream makes a memory no longer true (you changed your mind, finished a goal), it's labeled `outdated`: kept for history but never loaded. Pinned lines are never marked outdated. Every save backs up the old file to `memory_backups/`. If you have a `memory.md` from an older version, it's converted on first run (and kept).
- **Memory size:** `MEMORY_SIZE` in your settings is `"light"` (default, cheapest), `"normal"` or `"rich"`. Bigger keeps more minutes word for word, a longer summary, more key moments and more long-term memories, for a few cents more per stream. See `specs/memory-v3.md` for the numbers.
- It's told to record only stream-safe things (no health, family, money, addresses, private names).
- **Per game:** at startup it reads which game you're playing from OBS's game capture (or `GAME` in `settings_local.py`) and loads `games/<game>.md`: where you are, your party/choices, what you're stuck on, and whether you want tips. On quit it updates that file too. Edit it by hand any time, e.g. write "okay with small tips" under *Hints*.
- **No spoilers, no backseating:** it only talks about what you've reached on stream, and only gives advice when you ask (smallest hint first).
- **How it "remembers":** Claude itself keeps nothing between calls. Every line it says is sent with the persona, the character sheet, the loaded memories, the game notes, the stream summary, the key moments and the last few minutes of talk. The parts that don't change every call are cached, so resending them is cheap.

## Tuning

Defaults are in `settings.py`. Put your own values in `settings_local.py` so they stay off GitHub and don't clash between computers.

| Setting | Effect |
|---|---|
| `REPLY_CHANCE`, `COOLDOWN_SECONDS` | how chatty it is after you talk |
| `IDLE_TALK_SECONDS` | how long you can be quiet before it may comment on the game |
| `CHECK_IN_SECONDS`, `REFLECT_EVERY_SECONDS`, `REACT_TO_BIG_MOMENTS` | the longer it's been quiet, the lower the bar: a small check-in after 2 min, a reflective line (a feeling, pattern or callback) about every 6 min in a calm moment, and a few words when the game has a big moment. 0 / False turns each off |
| `LIVE_STATE`, `BREAKPOINT_MAX_WAIT_SECONDS`, `MOOD_HALF_LIFE_SECONDS`, `FRUSTRATED_DEATHS` | mood and reading the room: the eyes tag the game's phase, it keeps a mood that settles back over a few minutes and a guess at how you're doing (3 deaths in 10 minutes = frustrated, so it stays calm and on your side), and check-ins and reflections wait up to 90 s for a menu, death or loading screen. The log shows `[state]` lines. `LIVE_STATE = False` turns it all off |
| `PAUSE_SECONDS` | how long you pause before it answers. Lower is snappier but it may jump in mid-thought |
| `EYES_EVERY_SECONDS`, `SCREEN_MAX_WIDTH` | how often and how sharply it sees the game |
| `STREAM_VOICE` | `True`: starts speaking the first sentence while the rest is still being written |
| `CLIP_PHRASES` | what you say to save a clip; `[]` turns it off |
| `MODEL` | `claude-opus-5-5` is wittier, slower, ~20-40x the cost |
| `SPEND_CAP_DOLLARS` | hard stop per session (default $1) |

The personality lives in two files, both made from an example on first run and gitignored, so your versions stay on your computer:

- `persona.md` (from `persona.example.md`): *how* it talks and behaves. Editing it changes more than any setting.
- `character.md` (from `character.example.md`): *who* it is: where it "lives", how it knows you, its tastes, a harmless flaw, something it wants. It's openly an AI with a life, not a pretend human. New things it says about itself on stream are saved as `self` memories, so it stays consistent; the sheet itself only changes when you edit it. Set `CHARACTER_FILE = ""` to go without one.

## What stays on your computer

These are gitignored and never go to GitHub: `.env` (keys), `settings_local.py`, `persona.md`, `character.md`, `memories.md`, `games/`, `logs/`, `memory_backups/`. Each has a committed starting point (`.env.example`, `settings_local.example.py`, `persona.example.md`, `character.example.md`, `memories.example.md`). They don't sync between computers either; copy them by hand if you want the same personality on both.

## Cost and speed

- **Prices** (Claude Haiku 5.5, checked 2026-12-01): $0.10 per million input tokens, $0.50 per million output. Each line reads ~2,000 tokens of recent conversation; each screenshot is ~1,000 tokens.
- **Estimate:** about **$0.30–0.50 per 2-hour stream** talking nonstop with screenshots every 10 s. That's under $15 a month even streaming daily. The terminal shows the running total after every line, and the cap stops it cold.
- **Delay:** roughly 2–4 seconds from when you stop talking to when it speaks. It starts voicing the first sentence while the rest is still being written, and the terminal shows the time to its first word. About half the delay is the voice service; a local voice on your GPU (e.g. Kokoro) is the next upgrade if that feels slow.

## Session logs

Everything you said, everything it said, and every screen description go to `logs/` with timestamps. Good for finding clip moments; saved clips are marked `[clip]`.

## Mac

`./run.sh` works the same way (`./run.sh --dry-run`, `./run.sh devices`). Speech-to-text runs on the CPU there, so set `WHISPER_MODEL = "base.en"`.

## Development

- `check.bat` (Windows) runs lint and tests. CI runs the same on every push.
- Turn on the pre-commit hook once per clone: `git config core.hooksPath .githooks`. It blocks commits that include private files or an API key, or that fail lint or tests.
- `run.bat eval` checks when the co-host chooses to talk, using a fixed set of situations (costs under a cent). Run it before and after editing `persona.md` or `character.md`; read its answers to questions about itself against your character sheet.
- How changes get checked: the "Checking work" section of `AGENTS.md`. Every change goes through a branch and a pull request (template in `.github/`); `main` is protected.

Specs are in `specs/`. Pure logic is in `src/cohost/banter.py` and unit-tested; the audio, screen and API code was tested end to end on the Mac with recorded speech and a fake API.

## Known limitations

- **English only** by default (`small.en` Whisper model).
- **The game is detected once, at startup.** After switching games, quit and press R to restart.
- **Memory saves only on a clean quit** (`q` or Ctrl+C). Closing the window skips it.
- **Games set to "Run as administrator"** need OBS run as administrator too, or OBS's Game Capture (and so the co-host's eyes) sees nothing.
- **edge-tts** uses Microsoft's free online read-aloud voices. It's not an official API and could change or stop working.
- **No Twitch chat** reading yet. It only reacts to your voice and the game.
- **Costs are estimates** from short tests, not long streams.

## License

MIT. See `LICENSE`. Use it, change it, share it; keep the copyright notice.

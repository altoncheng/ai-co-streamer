# Design notes

Short records of the main design choices: what was chosen, why, and the trade-off.

## 1. Hosted language model, local speech-to-text

- **Decision:** Claude (API) writes the co-host's lines; Whisper runs locally for speech-to-text.
- **Why:** a useful language model doesn't fit alongside OBS and a game on a typical streaming PC. Whisper does, and transcribing locally means speech never costs tokens.
- **Trade-off:** needs an internet connection and an API key; not free.

## 2. Haiku at low effort

- **Decision:** `claude-haiku-5-5` by default.
- **Why:** nonstop conversation plus a screenshot every 10 s is roughly 1,500 calls per stream. Local models were too slow for live replies and screenshot reading; Opus is ~20-40x the cost. Haiku keeps a stream well under $1.
- **Trade-off:** less wit than Opus. `MODEL` in settings switches it.

## 3. Pay per use before buying hardware

- **Decision:** no dedicated GPU for local models.
- **Why:** the cost of a high-end GPU covers thousands of Haiku streams, and the local model would be weaker. Revisit if usage grows.

## 4. API keys only

- **Decision:** standard pay-as-you-go API keys, not consumer subscription logins.
- **Why:** subscription logins driven by outside tools can get accounts suspended; the API is the supported path.

## 5. Screenshots of the game source only

- **Decision:** screenshots come from a single OBS source via obs-websocket, never the monitor. If OBS or the source is unavailable, nothing is sent.
- **Why:** every screenshot goes to an external API, and a monitor can show private windows and notifications. Failing closed (send nothing) is safer than failing open (send the whole screen).
- **Trade-off:** it can't see anything outside the game capture.

## 6. Conversation partner, not a heckler

- **Decision:** the default persona is mostly sincere; jokes are occasional and never back to back.
- **Why:** constant quips wore thin in testing. The persona is a plain text file (`persona.md`) so each streamer can tune it.

## 7. No spoilers, no unrequested advice

- **Decision:** it only discusses what has happened on stream, and gives hints only when asked, smallest first. Tips can be enabled per game.
- **Why:** the streamer is playing for themselves. This is also why there are no wiki or web lookups.

## 8. Memory by resending context

- **Decision:** the model is stateless, so every call sends the persona, `memory.md`, per-game notes, a rolling stream summary and the last ~2.5 minutes of talk. The fixed part is prompt-cached.
- **Why:** simple and predictable, and caching keeps the repeated context cheap. Memory files are plain markdown the streamer can read and edit.
- **Trade-off:** memory is bounded by word limits; older detail gets summarized away.

## 9. Personal files stay local

- **Decision:** the repo ships templates (`*.example*`); real keys, persona, settings, memory and logs are gitignored.
- **Why:** the code can be shared without sharing anyone's setup or stream history.

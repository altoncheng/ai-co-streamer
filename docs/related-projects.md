# Related projects

What else exists, and what's worth borrowing. Researched December 2026; most commercial details come from launch coverage, not independent testing.

## AI streamers and co-hosts

| Project | What it is | Notes |
|---|---|---|
| **Neuro-sama** | The best-known AI VTuber. Closed source. | Internals aren't public. Everyone else's design is a guess at hers: voice detection → speech-to-text → LLM → filter → TTS → avatar ([speculation](https://teck78.blogspot.com/2025/11/my-thoughts-on-technology-behind-ai.html)). |
| **[kimjammer/Neuro](https://github.com/kimjammer/Neuro)** | Open-source Neuro recreation, built in a week. | faster-whisper + XTTSv2. **Streams audio while it's still generating.** A `prompter.py` decides when to speak from shared signals (human talking, AI thinking, new chat, time since last message), close to our `BanterPolicy`. |
| **[Open-LLM-VTuber](https://github.com/Open-LLM-VTuber)** | Larger open-source recreation, MIT. | Hands-free voice, voice interruption, Live2D face; every part swappable (LLM, speech-to-text, TTS). |
| **[AIRI](https://github.com/moeru-ai/airi)** | Web-based self-hosted companion, MIT. | Voice chat, plays Minecraft and Factorio, many TTS options including local Kokoro ([overview](https://dev.to/wonderlab/open-source-project-of-the-day-134-airi-self-hosted-ai-vtuber-that-actually-plays-minecraft-4gig)). |
| **[Streamlabs Intelligent Streaming Agent](https://streamlabs.com/intelligent-streaming-agent)** | Commercial co-host built with NVIDIA and Inworld. | Co-host **and producer**: switches scenes, captures highlights, plays replays, watches stream health; vision model reads gameplay ([NVIDIA](https://blogs.nvidia.com/blog/rtx-ai-garage-logitech-streamlabs-agent)). |
| **[Razer Project AVA](https://www.razer.com/concepts/razer-project-ava)** | Desk hologram companion that watches your screen and comments. | Camera and mics always on; coverage flagged the privacy trade-off ([GadgetBond](https://gadgetbond.com/razer-project-ava-ai-companion-ces-2026/)). |
| Small co-host repos | e.g. [ai_streamer_cohost](https://awesome.ecosyste.ms/projects/github.com%2Fmoikapy%2Fai_streamer_cohost), [OpenTAAI](https://github.com/theubie/OpenTAAI) | Mostly early or inactive. |

## Companion and character AI

| Product | Memory approach | Lessons |
|---|---|---|
| **Character.AI** | Pinned messages that survive context trimming, auto-extracted facts you can edit, a short free-text memory field, lorebooks ([overview](https://evermind.ai/blogs/how-character-ai-memory-works)). | Users report saved memories being ignored: saving something doesn't guarantee the model uses it. Memory is per chat. |
| **Replika** | Auto-extracted facts on a viewable, editable memory screen ([help](https://help.replika.com/hc/en-us/articles/37208679176077-How-does-Replika-s-memory-work)). | Adds facts more readily than it overwrites them: tell it you changed jobs and it may keep using the old one ([review](https://aicompanionpick.com/replika-ai-long-term-memory-features-2026)). |
| **SillyTavern** | Keyword-triggered lorebook entries; vector search over chat and files ([docs](https://docs.sillytavern.app/usage/worldinfo/)). | Its own docs say vector memory doesn't guarantee better recall. |
| **Letta (MemGPT) / Mem0** | Letta: the agent edits its own always-loaded memory blocks and searches an archive. Mem0: an extract-and-search memory service ([comparison](https://vectorize.io/articles/mem0-vs-letta)). | Built for agents with thousands of memories; more machinery than a co-host needs today. |

Critiques of companion apps are consistent: sycophancy (validating instead of being honest) and engagement hooks like guilt or fear of missing out ([APA](https://www.apa.org/monitor/2026/01-02/trends-digital-ai-relationships-emotional-connection), [JMIR](https://mental.jmir.org/2026/1/e99354/PDF)), and real distress when an update changes a companion's personality ([Harvard Gazette](https://news.harvard.edu/gazette/story/2025/06/got-emotional-wellness-app-it-may-be-doing-more-harm-than-good)).

## Voice and turn-taking

- **Turn detection:** [Pipecat Smart Turn](https://docs.pipecat.ai/pipecat/learn/speech-input) (audio model) and the [LiveKit turn detector](https://docs.livekit.io/agents/logic/turns/turn-detector/) judge whether someone has *finished* talking, instead of waiting a fixed pause. Both are open-weight. Accuracy is still imperfect (Smart Turn v3.2 reported ~59% recall, ~68% precision in [one talk](https://www.ai.engineer/talks/hMlLw1LeIK8-designing-voice-agents-real-conversations)).
- **Expressive TTS:** [ElevenLabs v3/v4](https://elevenlabs.io/docs/eleven-creative/playground/text-to-speech) take inline tags (whispers, shouts, laughs); v3 Conversational or v4 Turbo for real time. [Orpheus](https://github.com/canopyai/Orpheus-TTS) is open and local with tags like `<laugh>` and `<sigh>`, ~200 ms streaming, but needs roughly 8 GB of VRAM, the whole of an 8 GB card that's also running a game and Whisper.

## What this project does differently

- **Game-only vision that fails closed.** Others capture the screen or a camera; this sends one OBS source and nothing if it's missing.
- **Comfortable with silence.** Most co-hosts are built to respond; this one can choose not to.
- **No spoilers, no backseating** as hard rules.
- **Memory as a plain, editable file** with scores, rather than a hidden database.

## Worth borrowing

1. **Stream the voice** (kimjammer/Neuro). *Built: `specs/streamed-voice.md`.* Start speaking the first sentence while the rest is still being generated. The quickest cut to reply delay.
2. **Smart turn detection** (Pipecat / LiveKit). Fewer replies that jump in mid-thought, without making the fixed pause longer for everyone.
3. **Clip markers** (Streamlabs' producer role). *Built as a voice command for now: `specs/clip-markers.md`.* When a key moment has high emotion, save OBS's replay buffer through obs-websocket, so the best moments are already clipped after the stream.
4. **Let memories be outdated** (Replika's stale-fact problem). *Built: `specs/outdated-memories.md`.* Append-only memory has the same risk: the end-of-stream call should be able to mark an old memory as no longer true.
5. **Expressive tags for voice** (ElevenLabs, Orpheus). The model already writes the line; it can also tag the delivery. Fits the expressive-voice roadmap item; cloud cost vs. local VRAM is the decision.
6. **Keyword-triggered memories** (SillyTavern lorebooks). Later: pull in a memory when its game, character or nickname comes up, instead of only at startup.

## Worth avoiding

- **Sycophancy:** a co-host that agrees with everything is boring and, for companion apps, harmful. The persona already says "don't just agree".
- **Engagement hooks:** no guilt trips or "don't go yet" when the stream ends.
- **Surprise personality changes:** `persona.md` is under the streamer's control and backed up when changed.
- **Always-on cameras and mics beyond what's needed:** keep vision limited to the game.

"""Run the co-host. Start with run.bat (Windows) or ./run.sh (Mac) from the project folder.

    run.bat            normal
    run.bat --dry-run  canned lines, no API, no cost (test your audio routing)
"""

from __future__ import annotations

import os
import queue
import random
import sys
import threading
import time
from datetime import date, datetime
from pathlib import Path

import settings

from .banter import BanterPolicy, BigMoment, SpendTracker, Transcript
from .brain import Brain, FakeBrain
from .clips import heard_clip, save_replay
from .ears import Ears, Transcriber
from .eyes import Eyes, make_grab
from .game import detect_game, obs_connect, pick_game, slug
from .localfiles import copy_if_missing, load_character, wake_words
from .memory import LongTermMemory, StreamSummary
from .memstore import (
    KeyMoments,
    Memory,
    MemoryStore,
    format_line,
    migrate,
    parse_lines,
    parse_outdated,
    parse_summary,
    render,
    select,
)
from .mouth import Mouth
from .state import LiveState, eyes_line

ROOT = Path(__file__).resolve().parents[2]

HELP = """
  Keys (type in this window, then press Enter):
    Enter   make it say something now
    m       mute / unmute it (also pauses screenshots)
    c       clip the last moments (OBS replay buffer; or say "clip that")
    s       show spending
    q       quit
"""


class Either:
    """Looks like an Event; is_set() if any of the given events is set."""

    def __init__(self, *events: threading.Event):
        self.events = events

    def is_set(self) -> bool:
        return any(e.is_set() for e in self.events)


def main() -> None:
    dry_run = "--dry-run" in sys.argv
    in_p, out_p, cr_p, cw_p = settings.PRICES[settings.MODEL]
    spend = SpendTracker(settings.SPEND_CAP_DOLLARS, in_p, out_p, cr_p, cw_p)
    persona_path = ROOT / settings.PERSONA_FILE
    if copy_if_missing(persona_path, ROOT / "persona.example.md"):
        print(f"  [persona] made {settings.PERSONA_FILE} from persona.example.md; edit it freely")
    persona = persona_path.read_text(encoding="utf-8")
    persona = persona.replace("{name}", settings.NAME)
    character = ""
    if settings.CHARACTER_FILE:
        character_path = ROOT / settings.CHARACTER_FILE
        made = not character_path.exists()
        character = load_character(character_path, ROOT / "character.example.md", settings.NAME)
        if made and character:
            print(f"  [character] made {settings.CHARACTER_FILE} from character.example.md; "
                  "make it yours")
        print(f"  [character] {len(character.split())} words")

    if dry_run:
        brain = FakeBrain(spend)
    else:
        brain = Brain(persona, settings.MODEL, settings.EFFORT, settings.NAME,
                      settings.MAX_SENTENCES, spend, settings.EYES_MODEL, character)
        brain.phase_tags = settings.LIVE_STATE
    policy = BanterPolicy(settings.COOLDOWN_SECONDS, settings.REPLY_CHANCE,
                          wake_words(settings.NAME, settings.WAKE_WORDS),
                          settings.IDLE_TALK_SECONDS,
                          check_in_seconds=settings.CHECK_IN_SECONDS,
                          reflect_seconds=settings.REFLECT_EVERY_SECONDS,
                          react_window=settings.REACT_WINDOW_SECONDS,
                          started=time.time(),
                          breakpoint_wait=(settings.BREAKPOINT_MAX_WAIT_SECONDS
                                           if settings.LIVE_STATE else 0))
    live = LiveState(policy.started, tuple(settings.MOOD_BASELINE),
                     settings.MOOD_HALF_LIFE_SECONDS, settings.FRUSTRATED_DEATHS,
                     stale_seconds=3 * settings.EYES_EVERY_SECONDS)
    transcript = Transcript(settings.MEMORY_SECONDS)
    ears = Ears(settings.PAUSE_SECONDS, settings.MIC_SENSITIVITY, settings.MIC_DEVICE)
    transcriber = Transcriber(settings.WHISPER_MODEL, settings.WHISPER_DEVICE,
                              settings.WHISPER_THREADS)
    mouth = Mouth(settings.VOICE, settings.VOICE_RATE, settings.VOICE_PITCH,
                  settings.VOICE_VOLUME, settings.OUTPUT_DEVICES)
    caption = Caption(ROOT / settings.CAPTION_FILE, settings.CAPTION_HOLD_SECONDS)

    today = f"{datetime.now():%Y-%m-%d}"
    backups = ROOT / "memory_backups"
    store = open_memories(ROOT / settings.MEMORY_FILE, backups, today)

    obs = obs_connect(settings.OBS_HOST, settings.OBS_PORT, os.environ.get("OBS_PASSWORD", ""))
    current_game = pick_game(settings.GAME, detect_game(settings.OBS_GAME_SOURCE, obs))
    game_notes = None
    if current_game:
        game_notes = LongTermMemory(ROOT / settings.GAME_NOTES_DIR / f"{slug(current_game)}.md",
                                    ROOT / "memory_backups")
        print(f"  [game] {current_game} (notes: {len(game_notes.text.split())} words)")
    else:
        print("  [game] unknown (set GAME in settings_local.py, or point OBS's game capture at it)")
    loaded = select(store.memories, settings.LONG_TERM_WORDS, date.today(), current_game,
                    settings.MEMORY_HALF_LIFE_DAYS)
    print(f"  [memory] {settings.MEMORY_SIZE}: loaded {len(loaded)} of {len(store.memories)} "
          f"memories ({sum(m.words for m in loaded)} words)")
    brain.set_long_term_memory(render(loaded), current_game,
                               game_notes.text if game_notes else "")
    stream_start = time.time()
    summary = StreamSummary(settings.SUMMARY_EVERY_SECONDS, start=stream_start)
    moments = KeyMoments(settings.KEY_MOMENTS)
    unsummarized: list[str] = []  # aged-out lines waiting for the next summary

    def keep_summary() -> None:
        """Background: every few minutes, fold older talk into the running summary and keep
        any key moments from it."""
        while True:
            time.sleep(15)
            now = time.time()
            unsummarized.extend(transcript.take_expired(now))
            if summary.due(now, bool(unsummarized)) and not spend.over_cap:
                batch = list(unsummarized)
                raw = brain.summarize(summary.text, batch, settings.SUMMARY_WORDS)
                if raw:
                    text, new_moments = parse_summary(raw)
                    summary.update(text or summary.text, now)
                    moments.add(new_moments, minute=int((now - stream_start) // 60))
                    del unsummarized[:len(batch)]
                    write_log(f"[summary] {summary.text}")
                    for m in new_moments:
                        write_log(f"[moment] {format_line(m)}")

    threading.Thread(target=keep_summary, daemon=True).start()

    log_dir = ROOT / "logs"
    log_dir.mkdir(exist_ok=True)
    log = (log_dir / f"{datetime.now():%Y-%m-%d_%H%M}.log").open("a", encoding="utf-8")
    log_lock = threading.Lock()

    def write_log(line: str) -> None:
        with log_lock:
            log.write(f"{datetime.now():%H:%M:%S} {line}\n")
            log.flush()

    big_moment = BigMoment()  # specs/presence-pacing.md

    last_state = ""

    def on_screen(raw: str) -> None:
        nonlocal last_state
        now = time.time()
        line, big, phase = eyes_line(raw)
        if big and settings.REACT_TO_BIG_MOMENTS:
            big_moment.mark(now)
        transcript.add_screen(line, now)
        print(f"  [screen] {line}")
        write_log(f"[screen] {line}")
        if settings.LIVE_STATE:
            live.on_eyes(phase, big, now)
            state = live.summary(now)
            if state != last_state:
                last_state = state
                write_log(f"[state] {state}")

    if settings.EYES_ON and not dry_run:
        grab = make_grab(settings.EYES_SOURCE, settings.SCREEN_MONITOR, settings.SCREEN_MAX_WIDTH,
                         settings.OBS_GAME_SOURCE, settings.OBS_HOST, settings.OBS_PORT,
                         os.environ.get("OBS_PASSWORD", ""))
        Eyes(brain.describe_screen, on_screen, settings.EYES_EVERY_SECONDS, grab,
             paused=lambda: policy.muted or spend.over_cap).start()

    keys: queue.Queue[str] = queue.Queue()
    threading.Thread(target=_read_keys, args=(keys,), daemon=True).start()

    hush = threading.Event()  # set by the mute key to cut it off mid-line
    stop_speaking = Either(hush, ears.talking) if settings.HEADPHONES else Either(hush)
    speaker: threading.Thread | None = None

    def talk(cue: str) -> None:
        """Runs in its own thread: think, then speak (sentence by sentence when streaming)."""
        if spend.over_cap:
            print(f"  [cap] spending cap ${spend.cap_dollars:.2f} reached; staying quiet")
            return
        started = time.time()
        passes = brain.passes
        said: list[str] = []
        first_word = 0.0

        def on_sentence(sentence: str) -> bool:
            nonlocal first_word
            if not said:
                if policy.muted or (settings.HEADPHONES and ears.talking.is_set()):
                    return False  # muted, or you started talking while it was thinking
                first_word = time.time() - started
                policy.mark_replied(time.time())
                if not settings.HEADPHONES:
                    ears.deaf.set()
                print(f"  {settings.NAME}: {sentence}   ({first_word:.1f}s to first word, "
                      f"${spend.spent:.3f})")
            else:
                print(f"    {sentence}")
            said.append(sentence)
            caption.show(" ".join(said))
            return True

        args = (transcript.text(started) or "(nothing yet)", cue)
        kwargs = {"earlier": summary.text, "moments": moments.render(),
                  "right_now": live.right_now(started) if settings.LIVE_STATE else ""}
        if settings.STREAM_VOICE:
            sentences = brain.line_stream(*args, **kwargs)
        else:
            line = brain.next_line(*args, **kwargs)
            sentences = [line] if line else []
        try:
            finished = mouth.say(sentences, stop_speaking, on_sentence)
        finally:
            ears.deaf.clear()
        if brain.passes > passes:
            write_log(f"{settings.NAME}: (stayed quiet)")
        if not said:
            return
        line = " ".join(said)
        if cue == "reflect":
            policy.mark_reflected(time.time())
        transcript.add_cohost(line if finished else line + " (he cut you off)", time.time())
        tag = f" [{cue}]" if cue in ("react", "checkin", "reflect") else ""
        write_log(f"{settings.NAME}{tag}: {line}" + ("" if finished else " [cut off]"))
        caption.clear_later()

    def clip() -> None:
        """Runs in its own thread: OBS can take a moment to answer."""
        ok, message = save_replay(obs)
        print(f"  [clip] {message}")
        write_log(f"[clip] {'saved' if ok else message}")

    def start_talking(cue: str) -> None:
        nonlocal speaker
        hush.clear()
        speaker = threading.Thread(target=talk, args=(cue,), daemon=True)
        speaker.start()

    ears.start()
    mode = "DRY RUN (no API)" if dry_run else f"{settings.MODEL}, cap ${spend.cap_dollars:.2f}"
    print(f"\n  {settings.NAME} is listening. {mode}.{HELP}")

    last_heard = time.time()
    pending = ""  # your latest words, waiting for a pause to answer
    try:
        while True:
            busy = speaker is not None and speaker.is_alive()

            try:
                key = keys.get_nowait()
            except queue.Empty:
                key = None
            if key == "q":
                break
            if key == "m":
                policy.muted = not policy.muted
                if policy.muted:
                    hush.set()
                print(f"  [{'muted' if policy.muted else 'unmuted'}]")
            elif key == "c":
                threading.Thread(target=clip, daemon=True).start()
            elif key == "s":
                print(f"  [spend] ${spend.spent:.3f} over {spend.calls} calls "
                      f"(cap ${spend.cap_dollars:.2f}); stayed quiet {brain.passes} times")
            elif key == "" and not busy and policy.should_reply(time.time(), "", 0, forced=True):
                start_talking("direct")

            try:
                audio = ears.utterances.get(timeout=0.1)
            except queue.Empty:
                audio = None
            if audio is not None:
                text = transcriber.transcribe(audio)
                if text:
                    last_heard = time.time()
                    print(f"  you: {text}")
                    write_log(f"you: {text}")
                    transcript.add(text, last_heard)
                    if settings.LIVE_STATE:
                        live.heard(text, last_heard)
                    if heard_clip(text, settings.CLIP_PHRASES):
                        threading.Thread(target=clip, daemon=True).start()
                    pending = f"{pending} {text}".strip()

            if busy or ears.talking.is_set() or not ears.utterances.empty():
                continue
            now = time.time()
            if pending:
                latest, pending = pending, ""
                if policy.should_reply(now, latest, random.random()):
                    start_talking(policy.cue_for(latest))
            elif big_moment.take(now, policy):
                policy.start_react(now)
                start_talking("react")
            elif (policy.should_idle_talk(now, last_heard,
                                          transcript.has_screen_since(policy.idle_since))
                  or policy.break_ready(now, last_heard, live.phase(now))):
                start_talking(policy.start_idle(now, live.phase(now)))

    except KeyboardInterrupt:
        pass
    hush.set()

    if not dry_run:
        print(f"  [memory] saving memories to {settings.MEMORY_FILE}...")
        now = time.time()
        leftover = unsummarized + transcript.take_expired(now)
        recent = "\n".join(leftover + [transcript.text(now)])
        stamp = f"{datetime.now():%Y-%m-%d_%H%M}"
        promoted = moments.promotable(settings.PROMOTE_MIN_IMPORTANCE)
        raw = brain.remember(render(loaded + promoted), summary.text, moments.render(),
                             recent, today)
        new = date_and_tag(promoted + parse_lines(raw), today, current_game)
        gone = store.mark_outdated(parse_outdated(raw))
        added = store.add(new, stamp=stamp)
        print(f"  [memory] {added} new, {len(new) - added} merged into existing, "
              f"{gone} marked outdated ({len(store.memories)} total); "
              "old version in memory_backups/")
        every = settings.REFLECT_EVERY_STREAMS
        if every and any(m.kind == "stream" for m in new) and store.stream_count() % every == 0:
            print("  [memory] reflecting on recent streams...")
            about_him = [m for m in store.memories if m.kind != "self"]  # insights are about him
            sample = select(about_him, 2000, date.today(), None, settings.MEMORY_HALF_LIFE_DAYS)
            insights = [m for m in parse_lines(brain.reflect(render(sample))) if m]
            for m in insights:
                m.kind = "insight"
            insights = date_and_tag(insights, today, None)
            print(f"  [memory] {store.add(insights, stamp=stamp + '_insights')} new insights")
        if moments.items:
            recent = f"Key moments:\n{moments.render()}\n\n{recent}"
        if current_game and game_notes:
            print(f"  [game] updating notes for {current_game}...")
            game_notes.path.parent.mkdir(parents=True, exist_ok=True)
            new_notes = brain.rewrite_game_notes(
                current_game, game_notes.text, summary.text, recent,
                f"{datetime.now():%Y-%m-%d}", settings.GAME_NOTES_MAX_WORDS)
            if game_notes.save(new_notes, stamp=f"{datetime.now():%Y-%m-%d_%H%M}"):
                print(f"  [game] notes saved to {game_notes.path.relative_to(ROOT)}")
            else:
                print("  [game] couldn't update the game notes this time; they're unchanged")

    log.close()
    caption.clear_now()
    print(f"  Bye. Spent ${spend.spent:.3f} on {spend.calls} calls; "
          f"stayed quiet {brain.passes} times.")


GAME_KINDS = ("event", "decision", "promise", "stream")  # tagged with the game being played


def open_memories(path: Path, backups: Path, today: str) -> MemoryStore:
    """memories.md; on first run, made from the old memory.md (kept) or the example."""
    old = ROOT / "memory.md"
    if not path.exists() and old.exists():
        store = MemoryStore(path, backups)
        moved = store.add(migrate(old.read_text(encoding="utf-8"), today), stamp="migrated")
        print(f"  [memory] moved {moved} entries from memory.md into {path.name} "
              "(memory.md is kept; you can delete it)")
        return store
    if copy_if_missing(path, ROOT / "memories.example.md", {"Gremlin": settings.NAME}):
        print(f"  [memory] made {path.name} from memories.example.md")
    return MemoryStore(path, backups)


def date_and_tag(memories: list[Memory], today: str, game: str | None) -> list[Memory]:
    for m in memories:
        m.date = m.date or today
        if game and not m.game and m.kind in GAME_KINDS:
            m.game = game
    return memories


class Caption:
    def __init__(self, path: Path, hold: float):
        self.path, self.hold = path, hold
        self._token = 0
        self.clear_now()

    def show(self, text: str) -> None:
        self._token += 1
        self.path.write_text(text, encoding="utf-8")

    def clear_now(self) -> None:
        self.path.write_text("", encoding="utf-8")

    def clear_later(self) -> None:
        token = self._token

        def clear() -> None:
            time.sleep(self.hold)
            if token == self._token:
                self.clear_now()

        threading.Thread(target=clear, daemon=True).start()


def _read_keys(keys: queue.Queue[str]) -> None:
    while True:
        try:
            keys.put(input().strip().lower())
        except EOFError:
            return


if __name__ == "__main__":
    main()

from cohost.banter import (
    BanterPolicy,
    SentenceStream,
    SpendTracker,
    Transcript,
    build_line_prompt,
    trim_reply,
)

# --- Transcript ---------------------------------------------------------

def test_transcript_drops_old_lines():
    t = Transcript(memory_seconds=60)
    t.add("old line", now=0)
    t.add("new line", now=90)
    assert t.text(now=90) == "new line"


def test_transcript_keeps_order():
    t = Transcript(memory_seconds=60)
    t.add("one", now=10)
    t.add("two", now=20)
    t.add_cohost("hah", now=25)
    assert t.text(now=30) == "one\ntwo\n[you said] hah"


def test_transcript_ignores_blank():
    t = Transcript(memory_seconds=60)
    t.add("   ", now=0)
    assert t.text(now=0) == ""


# --- Policy -------------------------------------------------------------

def make_policy(**kw):
    args = {"cooldown_seconds": 30, "reply_chance": 0.5, "wake_words": ["gremlin"]}
    args.update(kw)
    return BanterPolicy(**args)


def test_policy_cooldown_blocks():
    p = make_policy()
    p.mark_replied(now=100)
    assert not p.should_reply(now=110, latest="anything", roll=0.0)


def test_policy_chance_after_cooldown():
    p = make_policy()
    p.mark_replied(now=100)
    assert p.should_reply(now=140, latest="anything", roll=0.2)
    assert not p.should_reply(now=140, latest="anything", roll=0.9)


def test_policy_first_reply_has_no_cooldown():
    p = make_policy()
    assert p.should_reply(now=5, latest="hi", roll=0.1)


def test_policy_forced_skips_cooldown():
    p = make_policy()
    p.mark_replied(now=100)
    assert p.should_reply(now=101, latest="", roll=0.99, forced=True)


def test_policy_wake_word_skips_cooldown():
    p = make_policy()
    p.mark_replied(now=100)
    assert p.should_reply(now=101, latest="Hey Gremlin, thoughts?", roll=0.99)


def test_policy_wake_word_whole_word_only():
    p = make_policy()
    p.mark_replied(now=100)
    assert not p.should_reply(now=101, latest="gremlins everywhere", roll=0.99)


def test_policy_muted_blocks_everything():
    p = make_policy()
    p.muted = True
    assert not p.should_reply(now=500, latest="gremlin", roll=0.0, forced=True)


# --- Spend --------------------------------------------------------------

def test_spend_tracks_cost():
    s = SpendTracker(cap_dollars=1.0, input_per_mtok=4.0, output_per_mtok=20.0)
    s.add(input_tokens=1_000_000, output_tokens=0)
    assert abs(s.spent - 4.0) < 1e-9


def test_spend_cap_stops():
    s = SpendTracker(cap_dollars=0.01, input_per_mtok=4.0, output_per_mtok=20.0)
    assert not s.over_cap
    s.add(input_tokens=1000, output_tokens=500)  # 0.004 + 0.01
    assert s.over_cap


def test_spend_counts_cache_reads_cheaper():
    s = SpendTracker(cap_dollars=1.0, input_per_mtok=4.0, output_per_mtok=20.0,
                     cache_read_per_mtok=0.2, cache_write_per_mtok=5.0)
    s.add(input_tokens=0, output_tokens=0, cache_read_tokens=1_000_000)
    assert abs(s.spent - 0.2) < 1e-9


# --- Trimming -----------------------------------------------------------

def test_trim_keeps_short():
    assert trim_reply("Nice. Real nice.", max_sentences=2) == "Nice. Real nice."


def test_trim_cuts_to_sentences():
    assert trim_reply("One. Two! Three? Four.", max_sentences=2) == "One. Two!"


def test_trim_strips_quotes_and_labels():
    assert trim_reply('Gremlin: "you missed."', max_sentences=2, name="Gremlin") == "you missed."


# --- Conversation mode --------------------------------------------------

def test_screen_lines_are_labeled_and_expire():
    t = Transcript(memory_seconds=60)
    t.add_screen("boss at half health", now=0)
    t.add("ok here we go", now=50)
    assert t.text(now=50) == "[screen] boss at half health\nok here we go"
    assert t.text(now=100) == "ok here we go"


def test_screen_since():
    t = Transcript(memory_seconds=60)
    assert not t.has_screen_since(0)
    t.add_screen("menu", now=10)
    assert t.has_screen_since(5)
    assert not t.has_screen_since(10)


def test_idle_needs_quiet_and_new_screen():
    p = make_policy(idle_seconds=12)
    assert p.should_idle_talk(now=20, last_heard=5, new_screen=True)
    assert not p.should_idle_talk(now=20, last_heard=15, new_screen=True)  # he just talked
    assert not p.should_idle_talk(now=20, last_heard=5, new_screen=False)  # nothing new


def test_idle_respects_own_last_line():
    p = make_policy(idle_seconds=12)
    p.mark_replied(now=15)
    assert not p.should_idle_talk(now=20, last_heard=0, new_screen=True)
    assert p.should_idle_talk(now=28, last_heard=0, new_screen=True)


# --- answer when asked: specs/answer-when-asked.md ----------------------------

def test_looks_addressed():
    from cohost.banter import looks_addressed
    for text in ["How do I change you?", "Do you know what's going on", "What's your plan",
                 "You're quiet today", "I appreciate ya", "Thoughts?", "did YOU see that"]:
        assert looks_addressed(text), text
    for text in ["I wonder how to change that", "Testing one two three.", "the youth are back",
                 "bayou level", "Oh, he's a king."]:
        assert not looks_addressed(text), text


def test_policy_addressed_skips_cooldown_and_dice():
    p = make_policy()
    p.mark_replied(now=100)
    assert p.should_reply(now=101, latest="What do you think?", roll=0.99)
    assert not p.should_reply(now=101, latest="Testing, one two three.", roll=0.0)


def test_policy_muted_ignores_addressed():
    p = make_policy()
    p.muted = True
    assert not p.should_reply(now=500, latest="Can you hear me?", roll=0.0)


def test_policy_cue_for():
    p = make_policy()
    assert p.cue_for("Gremlin, you there?") == "direct"
    assert p.cue_for("What do you think?") == "asked"
    assert p.cue_for("Nice jump.") == "reply"


def test_asked_cue_answers_but_may_pass():
    from cohost.banter import CUES
    assert "answer him" in CUES["asked"] and "(pass)" in CUES["asked"]


# --- presence pacing: specs/presence-pacing.md --------------------------------

def test_eyes_prompt_asks_for_phase_tags():
    from cohost.brain import EYES_PHASES as EYES_PROMPT
    for tag in ("[play]", "[tense]", "[menu]", "[loading]", "[cutscene]", "[dead]", "[win]"):
        assert tag in EYES_PROMPT, tag


def test_policy_react_when_free():
    p = make_policy(cooldown_seconds=6)
    assert p.should_react(now=105, moment_at=100)


def test_policy_react_not_during_cooldown_or_muted():
    p = make_policy(cooldown_seconds=6)
    p.mark_replied(now=100)
    assert not p.should_react(now=103, moment_at=102)
    assert p.should_react(now=107, moment_at=102)
    p.muted = True
    assert not p.should_react(now=200, moment_at=199)


def test_policy_react_window():
    p = make_policy(react_window=8)
    assert p.should_react(now=108, moment_at=100)
    assert not p.should_react(now=109, moment_at=100)


def test_policy_idle_cue_check_in():
    p = make_policy(check_in_seconds=120, started=0)
    p.mark_replied(now=100)
    assert p.idle_cue(now=219) == "idle"
    assert p.idle_cue(now=220) == "checkin"
    fresh = make_policy(check_in_seconds=120, started=1000)
    assert fresh.idle_cue(now=1100) == "idle"  # counts from the stream start
    assert fresh.idle_cue(now=1120) == "checkin"


def test_policy_idle_cue_reflect():
    p = make_policy(check_in_seconds=120, reflect_seconds=360, started=0)
    p.mark_replied(now=300)
    assert p.idle_cue(now=359) == "idle"
    assert p.idle_cue(now=360) == "reflect"  # beats check-in and idle
    p.mark_reflected(now=400)
    p.mark_replied(now=400)
    assert p.idle_cue(now=450) == "idle"
    assert p.idle_cue(now=759) == "checkin"
    assert p.idle_cue(now=760) == "reflect"


def test_reflect_pass_lets_check_in_through():
    # A passed reflection mustn't block check-ins until one is finally spoken.
    p = make_policy(check_in_seconds=120, reflect_seconds=360, reflect_retry=90, started=0)
    assert p.start_idle(now=400) == "reflect"  # passes: mark_reflected not called
    assert p.start_idle(now=430) == "checkin"
    assert p.start_idle(now=489) == "checkin"
    assert p.start_idle(now=490) == "reflect"  # retry


def test_spoken_reflection_resets_timer():
    p = make_policy(reflect_seconds=360, reflect_retry=90, started=0)
    assert p.start_idle(now=400) == "reflect"
    p.mark_reflected(now=405)
    assert p.start_idle(now=600) == "idle"
    assert p.start_idle(now=765) == "reflect"


def test_react_counts_as_idle_try():
    # Otherwise a passed reaction lets the same big moment's screen line start an idle turn.
    p = make_policy(idle_seconds=30)
    p.start_react(now=100)
    assert p.idle_since == 100
    assert not p.should_idle_talk(now=110, last_heard=0, new_screen=True)


def test_big_moment_handoff():
    from cohost.banter import BigMoment
    p = make_policy(cooldown_seconds=6, react_window=8)
    b = BigMoment()
    assert not b.take(now=100, policy=p)  # nothing seen
    p.mark_replied(now=100)
    b.mark(now=101)
    assert not b.take(now=103, policy=p)  # cooldown: kept
    assert b.take(now=106, policy=p)      # fresh and free: react
    assert not b.take(now=107, policy=p)  # taken once
    b.mark(now=200)
    assert not b.take(now=209, policy=p)  # too old: dropped
    assert not b.take(now=209, policy=p)


def test_policy_idle_cue_off():
    p = make_policy(check_in_seconds=0, reflect_seconds=0, started=0)
    assert p.idle_cue(now=10_000) == "idle"


def test_presence_cues_allow_pass():
    from cohost.banter import CUES
    for cue in ["react", "checkin", "reflect"]:
        assert "(pass)" in CUES[cue], cue
    assert "never invent" in CUES["reflect"].lower()


def test_eyes_bang_same_is_still_same():
    from types import SimpleNamespace

    from cohost.brain import Brain
    b = Brain.__new__(Brain)  # no client: _call is replaced below
    b.game, b.eyes_model = None, "m"
    for reply, expected in [("!same", None), ("! Same.", None), ("[menu] same", None),
                            ("! [tense] Same.", None),
                            ("! Boss appears.", "! Boss appears."),
                            ("! [tense] Boss appears.", "! [tense] Boss appears.")]:
        b._call = lambda *a, r=reply, **k: SimpleNamespace(
            content=[SimpleNamespace(type="text", text=r)])
        assert b.describe_screen(b"jpeg", "") == expected, reply


def test_eyes_prompt_marks_big_moments():
    from cohost.brain import EYES_PROMPT
    assert '"!"' in EYES_PROMPT


def test_idle_waits_after_staying_quiet():
    # A pass doesn't count as a reply; it must still stop it asking again every loop.
    p = make_policy(idle_seconds=12)
    p.mark_idle_try(now=20)
    assert not p.should_idle_talk(now=21, last_heard=0, new_screen=True)
    assert not p.should_idle_talk(now=31, last_heard=0, new_screen=True)
    assert p.should_idle_talk(now=32, last_heard=0, new_screen=True)


def test_idle_new_screen_counts_from_last_try():
    p = make_policy(idle_seconds=12)
    assert p.idle_since == 0.0
    p.mark_replied(now=10)
    p.mark_idle_try(now=40)
    assert p.idle_since == 40
    p.mark_replied(now=50)
    assert p.idle_since == 50


def test_idle_muted():
    p = make_policy(idle_seconds=12)
    p.muted = True
    assert not p.should_idle_talk(now=100, last_heard=0, new_screen=True)


def test_spend_threads():
    import threading
    s = SpendTracker(cap_dollars=100, input_per_mtok=1.0, output_per_mtok=0.0)

    def work():
        for _ in range(1000):
            s.add(input_tokens=1, output_tokens=0)

    threads = [threading.Thread(target=work) for _ in range(8)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert s.calls == 8000


def test_trim_strips_transcript_labels():
    assert trim_reply("[you said] Nice jump.", max_sentences=2) == "Nice jump."
    assert trim_reply("[screen] lol", max_sentences=2) == "lol"


# --- comfortable with silence: specs/comfortable-silence.md -------------------

def test_is_pass_recognizes_forms():
    from cohost.banter import is_pass
    for text in ["pass", "(pass)", "[pass]", "*pass*", "PASS.", " (Pass) ", "(silence)", "", "  "]:
        assert is_pass(text), text


def test_is_pass_ignores_real_lines():
    from cohost.banter import is_pass
    for text in ["Pass me the potion, I'm dying here.", "Nice pass.", "Should we pass on that?"]:
        assert not is_pass(text), text


def test_cues_offer_pass_except_direct():
    from cohost.banter import CUES
    assert "(pass)" in CUES["reply"] and "(pass)" in CUES["idle"]
    assert "(pass)" not in CUES["direct"]


# --- streamed voice (specs/streamed-voice.md) -------------------------------------

def _feed_all(stream, deltas):
    out = []
    for d in deltas:
        out += stream.feed(d)
    return out + stream.flush()


def test_sentence_stream_emits_each_sentence_as_it_ends():
    s = SentenceStream(3)
    assert s.feed("Bold str") == []
    assert s.feed("ategy. Histor") == ["Bold strategy."]
    assert s.feed("ically terrible!") == []  # might continue: wait for the next char
    assert s.feed(" But") == ["Historically terrible!"]
    assert s.flush() == ["But"]


def test_sentence_stream_does_not_split_numbers_or_ellipsis_mid_thought():
    s = SentenceStream(3)
    assert _feed_all(s, ["That's 3", ".5 seconds", "...really? Wow."]) == [
        "That's 3.5 seconds...really?", "Wow."]


def test_sentence_stream_strips_labels_from_first_sentence():
    s = SentenceStream(3, name="Gremlin")
    assert _feed_all(s, ['Gremlin: "Nice', ' jump." Ha.']) == ["Nice jump.", "Ha."]
    s = SentenceStream(3)
    assert _feed_all(s, ["[you said] Again? Really."]) == ["Again?", "Really."]


def test_sentence_stream_caps_sentences():
    s = SentenceStream(2)
    assert _feed_all(s, ["One. Two. Three. Four."]) == ["One.", "Two."]
    assert s.done


# --- live state: breakpoints and the "right now" line (specs/live-state.md) ------

def test_line_prompt_right_now():
    blocks = build_line_prompt("", "", "hello", "CUE", right_now="Right now (a guess): calm.")
    assert blocks[-1]["text"].endswith("Right now (a guess): calm.\n\nCUE")
    cached = build_line_prompt("summary", "", "hello", "CUE", right_now="Right now: x")
    assert "Right now" not in cached[0]["text"]  # the cached block doesn't change


def test_line_prompt_unchanged_when_off():
    assert build_line_prompt("s", "m", "hello", "CUE") == build_line_prompt(
        "s", "m", "hello", "CUE", right_now="")


def test_checkin_waits_for_breakpoint():
    p = make_policy(check_in_seconds=120, breakpoint_wait=90, started=0)
    assert p.idle_cue(now=130, phase="play") == "idle"      # due at 120, waiting
    assert p.idle_cue(now=130, phase="menu") == "checkin"   # a break: go now
    assert p.idle_cue(now=130, phase="dead") == "checkin"


def test_max_wait():
    p = make_policy(check_in_seconds=120, breakpoint_wait=90, started=0)
    assert p.idle_cue(now=209, phase="play") == "idle"
    assert p.idle_cue(now=210, phase="play") == "checkin"   # waited long enough


def test_reflect_waits_during_tense():
    p = make_policy(reflect_seconds=360, breakpoint_wait=90, started=0)
    assert p.idle_cue(now=500, phase="tense") == "idle"     # play would go at 450
    assert p.idle_cue(now=539, phase="tense") == "idle"
    assert p.idle_cue(now=540, phase="tense") == "reflect"  # capped at twice the wait
    assert p.idle_cue(now=400, phase="play") == "idle"
    assert p.idle_cue(now=400, phase="loading") == "reflect"
    assert p.idle_cue(now=450, phase="play") == "reflect"


def test_reflect_retry_wait_counts_from_retry():
    p = make_policy(reflect_seconds=360, reflect_retry=90, breakpoint_wait=90, started=0)
    assert p.start_idle(now=400, phase="menu") == "reflect"  # passes
    assert p.idle_cue(now=500, phase="play") == "idle"       # retry due at 490: waiting
    assert p.idle_cue(now=580, phase="play") == "reflect"


def test_held_reflect_does_not_block_overdue_checkin():
    p = make_policy(check_in_seconds=120, reflect_seconds=360, breakpoint_wait=90, started=0)
    p.mark_replied(now=100)            # check-in due at 220, reflect due at 360
    assert p.idle_cue(now=300, phase="play") == "idle"     # check-in held 80s
    assert p.idle_cue(now=380, phase="play") == "checkin"  # reflect held 20s, check-in 160s
    assert p.idle_cue(now=450, phase="play") == "reflect"  # reflect now waited 90s too


def test_break_ready():
    p = make_policy(check_in_seconds=120, breakpoint_wait=90, idle_seconds=30, started=0)
    assert not p.break_ready(now=110, last_heard=0, phase="menu")   # nothing due yet
    assert p.break_ready(now=130, last_heard=0, phase="menu")       # due and at a break
    assert not p.break_ready(now=130, last_heard=0, phase="play")   # not a break
    assert not p.break_ready(now=130, last_heard=128, phase="menu")  # he's talking
    p.start_idle(now=130, phase="menu")                             # passes
    assert not p.break_ready(now=150, last_heard=0, phase="dead")   # tried just now
    assert p.break_ready(now=160, last_heard=0, phase="dead")
    p.muted = True
    assert not p.break_ready(now=200, last_heard=0, phase="dead")


def test_break_ready_off():
    p = make_policy(check_in_seconds=120, started=0)  # breakpoint_wait=0
    assert not p.break_ready(now=500, last_heard=0, phase="menu")


def test_live_state_off_is_unchanged():
    p = make_policy(check_in_seconds=120, reflect_seconds=360, started=0)  # breakpoint_wait=0
    for phase in ("play", "tense", "menu", ""):
        assert p.idle_cue(now=130, phase=phase) == "checkin"
        assert p.idle_cue(now=400, phase=phase) == "reflect"


def test_eyes_prompt_without_live_state_has_no_tags():
    from types import SimpleNamespace

    from cohost.brain import Brain
    seen = {}
    b = Brain.__new__(Brain)
    b.game, b.eyes_model, b.phase_tags = None, "m", False
    b._call = lambda model, system, content: seen.update(system=system) or SimpleNamespace(
        content=[SimpleNamespace(type="text", text="Walking.")])
    b.describe_screen(b"jpeg", "")
    assert "[tense]" not in seen["system"]
    b.phase_tags = True
    b.describe_screen(b"jpeg", "")
    assert "[tense]" in seen["system"]

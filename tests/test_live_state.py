"""Live state: specs/live-state.md"""

from cohost.state import LiveState, Mood, StreamerState, eyes_line, parse_eyes

# --- eyes tags ----------------------------------------------------------------

def test_parse_eyes_tag_and_bang_in_either_order():
    assert parse_eyes("! [dead] He falls into the pit.") == ("He falls into the pit.", True, "dead")
    assert parse_eyes("[dead] ! He falls into the pit.") == ("He falls into the pit.", True, "dead")
    assert parse_eyes("![win]Boss down.") == ("Boss down.", True, "win")
    assert parse_eyes("[menu] Inventory open.") == ("Inventory open.", False, "menu")


def test_parse_eyes_without_tag_keeps_text():
    assert parse_eyes("Walking through a village.") == ("Walking through a village.", False, "")
    assert parse_eyes("[Boss] Gaffgarion attacks.") == ("[Boss] Gaffgarion attacks.", False, "")
    assert parse_eyes("! Boss appears.") == ("Boss appears.", True, "")
    assert parse_eyes("He says hi! Then [leaves].") == ("He says hi! Then [leaves].", False, "")


def test_untagged_line_keeps_last_phase():
    s = StreamerState(started=0)
    s.observe("menu", 10)
    s.observe("", 20)
    assert s.phase(21) == "menu"


def test_unconfirmed_phase_falls_back_to_play():
    s = StreamerState(started=0, stale_seconds=60)
    assert s.phase(5) == "play"  # nothing seen yet
    s.observe("tense", 10)
    assert s.phase(70) == "tense"
    assert s.phase(71) == "play"  # eyes went quiet: don't hold lines forever


def test_parse_eyes_same_still_same():
    for raw in ("same", "!same", "[menu] same", "! [tense] Same."):
        text, _, _ = parse_eyes(raw)
        assert text.lower().rstrip(".") == "same", raw


def test_phase_tag_not_in_transcript():
    assert eyes_line("! [dead] He falls.") == ("(big moment) He falls.", True, "dead")
    assert eyes_line("[menu] Map open.") == ("Map open.", False, "menu")
    assert "[" not in eyes_line("[loading] Loading screen.")[0]


# --- the streamer ---------------------------------------------------------------

def streamer(**kw):
    return StreamerState(started=0, **kw)


def test_streamer_frustrated_after_three_deaths():
    s = streamer()
    for t, phase in [(10, "dead"), (20, "play"), (100, "dead"), (110, "play"), (200, "dead")]:
        s.observe(phase, t)
    assert s.label(210) == "frustrated"
    assert "3 deaths" in s.detail(210)


def test_streamer_consecutive_dead_lines_count_once():
    s = streamer()
    for t in (10, 20, 30, 40):
        s.observe("dead", t)
    assert s.deaths(50) == 1


def test_streamer_death_needs_play_in_between():
    s = streamer()
    for t, phase in [(10, "dead"), (20, ""), (30, "dead"), (40, "menu"), (50, "dead")]:
        s.observe(phase, t)  # slipped tag, game-over menu: still one death
    assert s.deaths(60) == 1
    s.observe("play", 70)
    s.observe("dead", 80)
    assert s.deaths(90) == 2


def test_streamer_hyped_beats_focused():
    s = streamer()
    s.observe("win", 100)
    s.observe("tense", 120)
    assert s.label(130) == "hyped"   # the order in the spec
    assert s.label(161) == "focused"


def test_streamer_speech_is_pruned():
    s = streamer()
    for t in range(0, 10_000, 10):
        s.heard("hello there", t)
    assert len(s._speech) <= 13


def test_streamer_deaths_age_out():
    s = streamer()
    for t, phase in [(0, "dead"), (5, "play"), (10, "dead"), (15, "play"), (20, "dead"),
                     (25, "play")]:
        s.observe(phase, t)
    assert s.label(30) == "frustrated"
    assert s.label(700) != "frustrated"


def test_streamer_focused_when_tense():
    s = streamer()
    s.heard("talking a lot here to be sure", 290)
    s.observe("tense", 300)
    assert s.label(301) == "focused"


def test_streamer_focused_when_quiet_while_playing():
    s = streamer()
    s.observe("play", 200)
    assert s.label(201) == "focused"        # nothing said for 2+ minutes
    s.heard("okay where do I go now", 200)
    assert s.label(201) == "relaxed"
    early = StreamerState(started=1000)
    early.observe("play", 1010)
    assert early.label(1020) == "relaxed"   # stream just started: not a guess yet


def test_streamer_hyped_after_win():
    s = streamer()
    s.heard("let's go", 99)
    s.observe("win", 100)
    s.observe("play", 110)
    assert s.label(150) == "hyped"
    assert s.label(161) != "hyped"


def test_streamer_on_a_break():
    s = streamer()
    s.heard("let me check the map", 99)
    s.observe("menu", 100)
    assert s.label(101) == "on a break"
    assert s.at_breakpoint(101)


# --- its mood -------------------------------------------------------------------

def test_mood_starts_at_baseline_and_drifts_back():
    m = Mood(baseline=(0.3, 0.3), half_life=180, now=0)
    m.event("win", 0)
    v, e = m.at(0)
    assert v > 0.3 and e > 0.3
    v2, e2 = m.at(180)
    assert abs((v2 - 0.3) - (v - 0.3) / 2) < 1e-9  # half the gap after one half-life
    assert abs((e2 - 0.3) - (e - 0.3) / 2) < 1e-9
    assert m.at(100_000) == (0.3, 0.3) or abs(m.at(100_000)[0] - 0.3) < 1e-6


def test_mood_death_is_calm_concern():
    m = Mood(baseline=(0.3, 0.3), half_life=180, now=0)
    m.event("dead", 0)
    v, e = m.at(0)
    assert v < 0.3 and e < 0.3  # less pleasant, and calmer, not wound up


def test_mood_big_moment_raises_energy():
    m = Mood(baseline=(0.3, 0.3), half_life=180, now=0)
    m.event("big", 0)
    assert m.at(0)[1] > 0.3


def test_mood_stays_in_range():
    m = Mood(baseline=(0.3, 0.3), half_life=180, now=0)
    for _ in range(20):
        m.event("win", 0)
    v, e = m.at(0)
    assert v <= 1 and e <= 1
    for _ in range(40):
        m.event("dead", 0)
    v, e = m.at(0)
    assert v >= -1 and e >= 0


def test_mood_words():
    m = Mood(baseline=(0.3, 0.3), half_life=180, now=0)
    assert m.word(0, frustrated=False) == "content"
    for _ in range(3):
        m.event("win", 0)
    assert m.word(0, frustrated=False) == "excited"
    assert m.word(0, frustrated=True) == "sympathetic"  # never excited while he's frustrated
    assert Mood(baseline=(-0.5, 0.8), half_life=180, now=0).word(0, False) == "tense"
    assert Mood(baseline=(-0.5, 0.1), half_life=180, now=0).word(0, False) == "down"
    assert Mood(baseline=(0.0, 0.1), half_life=180, now=0).word(0, False) == "calm"


# --- together -------------------------------------------------------------------

def test_live_state_right_now_line():
    live = LiveState(started=0)
    for t, phase in [(10, "dead"), (20, "play"), (100, "dead"), (110, "play"), (200, "dead")]:
        live.on_eyes(phase, big=phase == "dead", now=t)
    line = live.right_now(205)
    assert line.startswith("Right now (a guess):")
    assert "frustrated" in line and "3 deaths" in line
    assert "death screen" in line
    assert "Your mood: sympathetic" in line


def test_live_state_big_line_on_death_screen_stays_calm():
    live = LiveState(started=0)
    live.on_eyes("dead", big=True, now=10)
    _, e = live.mood.at(10)
    live.on_eyes("dead", big=True, now=11)  # same death, the eyes say "!" again
    assert live.mood.at(11)[1] < e + 0.05  # drifting back, but no +0.3 "big" jump


def test_live_state_frustrated_holds_energy_low():
    live = LiveState(started=0)
    live.on_eyes("win", big=True, now=1)  # excited...
    for t, phase in [(10, "dead"), (20, "play"), (30, "dead"), (40, "play"), (50, "dead")]:
        live.on_eyes(phase, big=False, now=t)
    assert live.mood.at(50)[1] <= 0.25
    assert "sympathetic" in live.right_now(51)


def test_live_state_summary_for_log():
    live = LiveState(started=0)
    live.heard("let's go", 99)
    live.on_eyes("win", big=True, now=100)
    assert live.summary(100) == "hyped · win · mood excited"


def test_parse_eyes_tag_at_the_end():
    # Seen live: the eyes model sometimes puts the tag last.
    assert parse_eyes("Ramza gives the order. [cutscene]") == ("Ramza gives the order.", False,
                                                               "cutscene")
    assert parse_eyes("! Boss down. [win]") == ("Boss down.", True, "win")
    assert parse_eyes("Argath levels up.[play]") == ("Argath levels up.", False, "play")
    assert parse_eyes("A sign reads [Exit]") == ("A sign reads [Exit]", False, "")
    assert parse_eyes("[menu] Map open. [play]") == ("Map open.", False, "menu")  # first wins

"""Memory v3: specs/memory-v3.md"""

from datetime import date

from cohost.banter import build_line_prompt
from cohost.memstore import (
    KeyMoments,
    Memory,
    MemoryStore,
    format_line,
    migrate,
    parse_line,
    parse_outdated,
    parse_summary,
    score,
    select,
)

TODAY = date(2026, 12, 2)


# --- line format ------------------------------------------------------------

def test_line_round_trip():
    line = "- 2026-12-01 · event · FFT · imp 8 · emo 9 · pinned · Beat the boss · finally."
    m = parse_line(line)
    assert (m.date, m.kind, m.game, m.imp, m.emo, m.pinned) == ("2026-12-01", "event", "FFT", 8, 9, True)
    assert m.text == "Beat the boss · finally."
    assert parse_line(format_line(m)) == m


def test_line_without_game_or_date():
    m = parse_line("joke · imp 5 · emo 7 · Calls the healer 'Nurse Steve'.")
    assert (m.date, m.kind, m.game, m.pinned) == ("", "joke", "", False)
    assert parse_line(format_line(m)) == m


def test_malformed_lines_are_not_memories():
    for line in ["## About him", "", "- just a note", "- 2026-12-01 · event · imp x · emo 2 · t",
                 "- 2026-12-01 · nonsense · imp 2 · emo 2 · t"]:
        assert parse_line(line) is None, line


def test_scores_are_clamped():
    m = parse_line("event · imp 14 · emo 0 · x")
    assert (m.imp, m.emo) == (10, 1)


# --- scoring and selection ----------------------------------------------------

def mem(text="x", kind="event", imp=5, emo=5, d="2026-12-01", game="", pinned=False):
    return Memory(text=text, kind=kind, imp=imp, emo=emo, date=d, game=game, pinned=pinned)


def test_score_rises_with_importance_emotion_recency_and_game():
    base = score(mem(), TODAY, None, 30)
    assert score(mem(imp=9), TODAY, None, 30) > base
    assert score(mem(emo=9), TODAY, None, 30) > base
    assert score(mem(d="2026-10-01"), TODAY, None, 30) < base
    assert score(mem(game="FFT"), TODAY, "FFT", 30) > score(mem(game="FFT"), TODAY, "Sekiro", 30)


def test_insights_fade_slower():
    old = "2026-09-01"
    assert score(mem(kind="insight", d=old), TODAY, None, 30) > score(mem(d=old), TODAY, None, 30)


def test_select_fits_budget_pinned_first():
    ms = [mem("one two three", imp=1, pinned=True), mem("a b c d e", imp=9), mem("f g h i j", imp=8),
          mem("k l m n o", imp=2)]
    picked = select(ms, budget_words=13, today=TODAY, game=None, half_life=30)
    assert picked[0].pinned
    assert [m.text for m in picked[1:]] == ["a b c d e", "f g h i j"]
    assert sum(len(m.text.split()) for m in picked) <= 13


def test_select_keeps_pinned_even_over_budget():
    ms = [mem("one two three four", pinned=True), mem("a b", imp=10)]
    picked = select(ms, budget_words=2, today=TODAY, game=None, half_life=30)
    assert [m.text for m in picked] == ["one two three four"]


# --- key moments (in-stream) --------------------------------------------------

def test_key_moments_keep_all_until_full_then_drop_lowest():
    k = KeyMoments(limit=2)
    k.add([mem("picked the archer", imp=7, emo=3)], minute=5)
    k.add([mem("died to slam", imp=3, emo=4)], minute=9)
    k.add([mem("beat the boss", imp=9, emo=9)], minute=14)
    assert [m.text for m in k.items] == ["picked the archer", "beat the boss"]
    assert k.render() == "- at 0:05 picked the archer\n- at 0:14 beat the boss"


def test_key_moments_promote_important_ones():
    k = KeyMoments(limit=5)
    k.add([mem("big", imp=7), mem("small", imp=6)], minute=1)
    assert [m.text for m in k.promotable(min_imp=7)] == ["big"]


def test_parse_summary_splits_summary_and_moments():
    text = ("SUMMARY:\nHe explored the caves and grumbled about bats.\n\nMOMENTS:\n"
            "- decision · imp 8 · emo 4 · Chose the archer over the knight.\n- junk line\n")
    summary, moments = parse_summary(text)
    assert summary == "He explored the caves and grumbled about bats."
    assert [m.text for m in moments] == ["Chose the archer over the knight."]


def test_parse_summary_without_moments_section():
    summary, moments = parse_summary("Just a plain summary.")
    assert summary == "Just a plain summary." and moments == []


# --- prompt layout (caching) ----------------------------------------------------

def test_line_prompt_caches_summary_and_moments_before_transcript():
    blocks = build_line_prompt("He explored caves.", "- at 0:05 chose archer", "hello", "CUE")
    assert len(blocks) == 2
    assert "cache_control" in blocks[0]
    assert "explored caves" in blocks[0]["text"] and "chose archer" in blocks[0]["text"]
    assert "hello" in blocks[1]["text"] and blocks[1]["text"].endswith("CUE")
    assert "cache_control" not in blocks[1]


def test_line_prompt_without_earlier_context():
    blocks = build_line_prompt("", "", "hello", "CUE")
    assert len(blocks) == 1 and "hello" in blocks[0]["text"]


# --- the store file -------------------------------------------------------------

def test_store_appends_and_keeps_hand_edits(tmp_path):
    f = tmp_path / "memories.md"
    f.write_text("# My notes\n- 2026-11-30 · preference · imp 6 · emo 3 · pinned · Hates spiders.\n"
                 "random hand-written line\n", encoding="utf-8")
    store = MemoryStore(f, tmp_path / "backups")
    added = store.add([mem("Beat the boss", d="2026-12-01")], stamp="s1")
    assert added == 1
    text = f.read_text(encoding="utf-8")
    assert text.startswith("# My notes\n- 2026-11-30 · preference")
    assert "random hand-written line" in text and "Beat the boss" in text
    assert (tmp_path / "backups" / "memories_s1.md").exists()


def test_store_merges_near_duplicates(tmp_path):
    f = tmp_path / "memories.md"
    store = MemoryStore(f, tmp_path / "b")
    store.add([mem("Calls the healer Nurse Steve.", kind="joke", imp=4, emo=6, d="2026-11-01")], "s1")
    added = store.add([mem("Calls the healer 'Nurse Steve'", kind="joke", imp=6, emo=5,
                           d="2026-12-01")], "s2")
    assert added == 0
    [m] = store.memories
    assert (m.imp, m.emo, m.date) == (6, 6, "2026-12-01")


def test_store_add_nothing_leaves_file_alone(tmp_path):
    f = tmp_path / "memories.md"
    f.write_text("keep me", encoding="utf-8")
    assert MemoryStore(f, tmp_path / "b").add([], "s") == 0
    assert f.read_text(encoding="utf-8") == "keep me"
    assert not (tmp_path / "b").exists()


def test_store_counts_streams(tmp_path):
    store = MemoryStore(tmp_path / "m.md", tmp_path / "b")
    store.add([mem("Stream one.", kind="stream"), mem("Stream two, different.", kind="stream")], "s")
    assert store.stream_count() == 2


# --- migration from memory.md ---------------------------------------------------

def test_migrate_splits_sections():
    old = ("## About him\n- Plays tactics games.\n- (Add anything you want the gremlin to know.)\n\n"
           "## Running jokes and nicknames\n- Nurse Steve.\n\n## Recent streams\n"
           "- 2026-11-30: Long FFT stream.\n")
    ms = migrate(old, today="2026-12-02")
    by_text = {m.text: m for m in ms}
    assert by_text["Plays tactics games."].pinned
    assert by_text["Nurse Steve."].kind == "joke"
    assert by_text["2026-11-30: Long FFT stream."].kind == "stream"
    assert by_text["2026-11-30: Long FFT stream."].date == "2026-11-30"
    assert not any(t.startswith("(Add") for t in by_text)


# --- outdated memories (specs/outdated-memories.md) ------------------------------

def test_outdated_round_trip_and_never_selected():
    m = parse_line("- 2026-11-01 · promise · imp 9 · emo 9 · outdated · Will beat the boss.")
    assert m.outdated and m.text == "Will beat the boss."
    assert parse_line(format_line(m)) == m
    fresh = Memory("Likes archers.", imp=1, emo=1)
    assert select([m, fresh], 500, TODAY, None, 30) == [fresh]


def test_outdated_lines_are_read_from_reply():
    raw = ("- 2026-12-02 · stream · imp 4 · emo 4 · Played FFT.\n"
           "outdated: Will beat the boss before Friday.\n"
           "- Outdated: (2026-11-01, FFT) Hates the knight.\n")
    assert parse_outdated(raw) == ["Will beat the boss before Friday.", "Hates the knight."]
    assert parse_outdated(None) == []


def _store(tmp_path, *lines):
    path = tmp_path / "memories.md"
    path.write_text("# Memories\n" + "\n".join(lines) + "\n", encoding="utf-8")
    return MemoryStore(path, tmp_path / "backups")


def test_outdated_marks_closest_match_only(tmp_path):
    store = _store(tmp_path,
                   "- 2026-11-01 · promise · imp 6 · emo 4 · Will beat the boss before Friday.",
                   "- 2026-11-01 · preference · imp 6 · emo 4 · pinned · Hates the knight class.",
                   "- 2026-11-01 · joke · imp 5 · emo 6 · Calls the healer Nurse Steve.")
    gone = store.mark_outdated(["will beat the boss before friday",
                                "Hates the knight class.",
                                "Something that was never said."])
    assert gone == 1
    by_text = {m.text: m for m in store.memories}
    assert by_text["Will beat the boss before Friday."].outdated
    assert not by_text["Hates the knight class."].outdated  # pinned: the streamer's
    assert not by_text["Calls the healer Nurse Steve."].outdated
    assert store.mark_outdated(["Will beat the boss before Friday."]) == 0  # already


def test_outdated_alone_still_saves_with_backup(tmp_path):
    store = _store(tmp_path, "- 2026-11-01 · joke · imp 5 · emo 6 · Calls the healer Nurse Steve.")
    store.mark_outdated(["Calls the healer Nurse Steve."])
    assert store.add([], stamp="x") == 0
    assert "outdated" in store.path.read_text(encoding="utf-8")
    assert (tmp_path / "backups" / "memories_x.md").exists()


def test_repeating_an_outdated_memory_revives_it(tmp_path):
    store = _store(tmp_path,
                   "- 2026-11-01 · joke · imp 5 · emo 6 · outdated · Calls the healer Nurse Steve.")
    store.add([Memory("Calls the healer Nurse Steve.", kind="joke", date="2026-12-02")], stamp="y")
    assert not store.memories[0].outdated


def test_opposite_of_just_outdated_memory_is_added_not_merged(tmp_path):
    store = _store(tmp_path, "- 2026-11-01 · preference · imp 6 · emo 4 · He hates the bow build.")
    assert store.mark_outdated(["He hates the bow build."]) == 1
    assert store.add([Memory("He loves the bow build.", kind="preference")], stamp="z") == 1
    by_text = {m.text: m for m in store.memories}
    assert by_text["He hates the bow build."].outdated
    assert not by_text["He loves the bow build."].outdated


# --- self memories (specs/character.md) ------------------------------------

def test_self_kind_parses():
    m = parse_line("- 2026-12-03 · self · imp 6 · emo 5 · Gremlin thinks fog is cheating.")
    assert m is not None and m.kind == "self"


def test_self_kind_fades_like_insight():
    old = "2026-06-01"
    assert score(mem(kind="self", d=old), TODAY, None, 30) == score(mem(kind="insight", d=old), TODAY, None, 30)
    assert score(mem(kind="self", d=old), TODAY, None, 30) > score(mem(d=old), TODAY, None, 30)


def test_remember_prompt_asks_for_self():
    from cohost.brain import REMEMBER_PROMPT
    assert "`self`" in REMEMBER_PROMPT
    assert "character sheet" in REMEMBER_PROMPT


def _brain_capturing(character):
    from cohost.brain import Brain
    brain = Brain.__new__(Brain)  # no API client needed
    brain.name, brain.model, brain.character = "Gremlin", "claude-haiku-5-5", character
    sent = {}
    brain._call = lambda model, system, content, **kw: sent.update(content=content)
    return brain, sent


def test_remember_sends_character_sheet():
    brain, sent = _brain_capturing("Gremlin thinks horror games are rude.")
    brain.remember("", "", "", "transcript", "2026-12-03")
    assert "<character_sheet>\nGremlin thinks horror games are rude." in sent["content"]
    brain, sent = _brain_capturing("")
    brain.remember("", "", "", "transcript", "2026-12-03")
    assert "<character_sheet>\n(none)" in sent["content"]

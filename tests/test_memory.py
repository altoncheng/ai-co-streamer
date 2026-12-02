from cohost.banter import Transcript
from cohost.memory import LongTermMemory, StreamSummary


def test_archive_keeps_expired_lines_until_taken():
    t = Transcript(memory_seconds=60)
    t.add("early", now=0)
    t.add("late", now=100)
    assert t.text(now=100) == "late"  # short window dropped "early"
    assert t.take_expired(now=100) == ["early"]
    assert t.take_expired(now=100) == []  # taken once


def test_archive_never_returns_lines_in_window():
    t = Transcript(memory_seconds=60)
    t.add("recent", now=90)
    assert t.take_expired(now=100) == []


def test_summary_due_needs_time_and_material():
    s = StreamSummary(every_seconds=240)
    assert not s.due(now=100, has_new=True)  # too soon after start (t=0)
    assert s.due(now=250, has_new=True)
    assert not s.due(now=250, has_new=False)
    s.update("he died a lot", now=250)
    assert s.text == "he died a lot"
    assert not s.due(now=300, has_new=True)


def test_save_backs_up_and_writes(tmp_path):
    f = tmp_path / "memory.md"
    f.write_text("old memory", encoding="utf-8")
    m = LongTermMemory(f, tmp_path / "backups")
    assert m.text == "old memory"
    assert m.save("new memory", stamp="2026-12-01_2100")
    assert f.read_text(encoding="utf-8") == "new memory"
    assert (tmp_path / "backups" / "memory_2026-12-01_2100.md").read_text(encoding="utf-8") == "old memory"


def test_save_rejects_empty(tmp_path):
    f = tmp_path / "memory.md"
    f.write_text("keep me", encoding="utf-8")
    m = LongTermMemory(f, tmp_path / "backups")
    assert not m.save("   ", stamp="x")
    assert not m.save(None, stamp="x")
    assert f.read_text(encoding="utf-8") == "keep me"


def test_missing_file_starts_empty(tmp_path):
    m = LongTermMemory(tmp_path / "memory.md", tmp_path / "backups")
    assert m.text == ""

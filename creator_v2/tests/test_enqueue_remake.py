"""`remake_of` chỉ miễn so trùng với đúng bản cũ, không miễn với video khác."""
import importlib.util
from pathlib import Path

from factory.lines import novelty

ROOT = Path(__file__).resolve().parents[1]


def _mod():
    p = ROOT / "motion" / "stier" / "enqueue.py"
    spec = importlib.util.spec_from_file_location("stier_enqueue_remake", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_remake_ids():
    m = _mod()
    assert m._remake_ids({"remake_of": "abc"}) == {"abc"}
    assert m._remake_ids({}) == set()
    assert m._remake_ids({"remake_of": ""}) == set()


def test_only_old_video_is_exempt(monkeypatch):
    t = "Điều 173: Peruggia lấy Mona Lisa khỏi Louvre năm 1911"
    m = _mod()
    vids = [{"id": "old", "title": t}]
    monkeypatch.setattr(novelty, "_load", lambda ch: (vids, frozenset()))
    assert novelty.duplicate_on_channel("CL", t, m._remake_ids({}))["id"] == "old"
    assert novelty.duplicate_on_channel("CL", t, m._remake_ids({"remake_of": "old"})) is None
    vids.append({"id": "other", "title": t})
    assert novelty.duplicate_on_channel("CL", t, m._remake_ids({"remake_of": "old"}))["id"] == "other"


def test_replaced_slot_is_free_only_after_unschedule():
    import sqlite3
    m = _mod()
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE item (channel, publish_at, video_id)")
    c.execute("CREATE TABLE upload_log (channel, publish_at, video_id)")
    c.executemany("INSERT INTO item VALUES ('CL', ?, ?)", [("t1", "old"), ("t2", "still"), ("t3", None)])
    c.executemany("INSERT INTO upload_log VALUES ('CL', ?, ?)", [(None, "old"), ("t2", "still")])
    assert m._used_slots(c, set()) == {"t1", "t2", "t3"}
    assert m._used_slots(c, {"old", "still"}) == {"t2", "t3"}

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import plan_status as ps  # noqa: E402

CAL = Path(__file__).resolve().parent.parent / "data" / "plan" / "calendar.json"


def test_calendar_shape():
    cal = json.loads(CAL.read_text(encoding="utf-8"))
    assert len(cal["days"]) == 32
    assert cal["days"][0]["date"] == "2026-12-15" and cal["days"][-1]["date"] == "2027-01-15"
    for d in cal["days"]:
        for ch in ps.CHANNELS:
            assert len(d["channels"][ch]["shorts"]) == 3
            assert d["channels"][ch]["long"]["topic"]


def test_detect_stage(tmp_path):
    data, out = tmp_path / "data", tmp_path / "out"
    today = date(2026, 12, 20)
    kw = dict(data_dir=data, out_dir=out)
    assert ps.detect_stage("a", {}, today, **kw) == "queued"
    (data / "a").mkdir(parents=True)
    (data / "a" / "plan.md").write_text("x")
    assert ps.detect_stage("a", {}, today, **kw) == "plan"
    (data / "a" / "script.md").write_text("x")
    assert ps.detect_stage("a", {}, today, **kw) == "script"
    (data / "a" / "ch00.json").write_text("{}")
    assert ps.detect_stage("a", {}, today, **kw) == "scenes"
    (out / "a" / "ch00").mkdir(parents=True)
    (out / "a" / "ch00" / "timing.json").write_text("{}")
    assert ps.detect_stage("a", {}, today, **kw) == "voice"
    (out / "a" / "final.run.json").write_text("{}")
    assert ps.detect_stage("a", {}, today, **kw) == "QA"
    sched = {"a": {"topic": "a", "publish": "2026-12-25T13:00:00Z"}}
    assert ps.detect_stage("a", sched, today, **kw) == "scheduled"
    assert ps.detect_stage("a", sched, date(2026, 12, 26), **kw) == "published"


def test_late_and_empty(tmp_path):
    cal = json.loads(CAL.read_text(encoding="utf-8"))
    rows = ps.analyse(cal, {}, date(2026, 12, 20), data_dir=tmp_path / "d", out_dir=tmp_path / "o")
    late = [r for r in rows if r["late"]]
    assert late and all(r["topic"] != "TRỐNG" for r in late)
    text = ps.render(rows, date(2026, 12, 20), 7)
    assert "TRỐNG" in text and "Ô trống Long" in text

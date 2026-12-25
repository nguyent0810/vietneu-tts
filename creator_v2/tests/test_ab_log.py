"""scripts/ab_log.py: sổ A/B, đến hạn, chọn theo lượt hiển thị (#657). Không mạng."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ab_log as L  # noqa: E402


def _data():
    d = {"tests": [], "picks": {}}
    L.add(d, "AAA", "cl", "a", "thumb", "2026-12-01")
    L.add(d, "BBB", "MIM", "b", "both", "2026-12-10", "2026-12-24", ["x"])
    return d


def test_add_defaults_and_rejects():
    d = _data()
    assert d["tests"][0]["due"] == "2026-12-15" and d["tests"][0]["channel"] == "CL"
    with pytest.raises(ValueError):
        L.add(d, "AAA", "CL", "dup", "thumb", "2026-12-01")
    with pytest.raises(ValueError):
        L.add(d, "CCC", "CL", "x", "bad", "2026-12-01")


def test_record_and_due():
    d = _data()
    assert [t["video_id"] for t in L.due(d, "2026-12-15")] == ["AAA"]
    assert [t["video_id"] for t in L.due(d, "2026-12-30")] == ["AAA", "BBB"]
    L.record(d, "AAA", "win", "t2", 41.5)
    assert [t["video_id"] for t in L.due(d, "2026-12-30")] == ["BBB"]
    with pytest.raises(ValueError):
        L.record(d, "BBB", "win")
    with pytest.raises(ValueError):
        L.record(d, "BBB", "tie", share=120)
    with pytest.raises(ValueError):
        L.record(d, "ZZZ", "tie")


def test_pick_top3_per_channel_per_week():
    d = _data()
    imp = {"CL": {"AAA": 9999, "v1": 100, "v2": 500, "v3": 300, "v4": 50}, "mim": {"m1": 10}}
    got = L.pick(d, imp, "2026-12-14")
    assert got["CL"] == ["v2", "v3", "v1"] and got["MIM"] == ["m1"]
    # gọi lại cùng tuần: hết chỗ; tuần sau: chọn tiếp
    assert L.pick(d, imp, "2026-12-15")["CL"] == []
    assert L.pick(d, imp, "2026-12-22")["CL"] == ["v4"]


def test_shipped_log_is_valid():
    d = L.load()
    ids = [t["video_id"] for t in d["tests"]]
    assert len(ids) == len(set(ids)) >= 40
    for v in ("g6-4kBteuS8", "3UpV5PJ1cjw", "jFFK59wz-Hc"):
        assert v in ids
    for t in d["tests"]:
        assert t["mode"] in L.MODES and t["channel"] in ("CL", "MIM", "CK") and t["due"] >= t["start"]


def test_cli_roundtrip(tmp_path, monkeypatch, capsys):
    f = tmp_path / "log.json"
    monkeypatch.setattr(L, "LOG", f)
    assert L.main(["add", "--video", "V1", "--channel", "CK", "--topic", "Bánh mì", "--mode", "title", "--start", "2026-12-01"]) == 0
    assert L.main(["record", "--video", "V1", "--result", "tie", "--share", "50"]) == 0
    assert L.main(["due", "--today", "2027-01-01"]) == 0
    assert "0 thử nghiệm" in capsys.readouterr().out
    assert json.loads(f.read_text(encoding="utf-8"))["tests"][0]["result"] == "tie"


def test_patterns_warns_every_5_and_writes(tmp_path):
    d = {"tests": [], "picks": {}}
    for i in range(5):
        L.add(d, f"V{i}", "CK", f"c{i}", "thumb", "2026-12-01")
        assert not L.patterns(d, "CK", docs=tmp_path)[0] or i == 5
        L.record(d, f"V{i}", "tie", share=50)
    need, msg = L.patterns(d, "CK", docs=tmp_path)
    assert need and "CẢNH BÁO" in msg
    f = tmp_path / "title-patterns-ck.md"
    f.write_text("# CK\n", encoding="utf-8")
    L.patterns(d, "CK", write=True, docs=tmp_path)
    L.patterns(d, "CK", write=True, docs=tmp_path)  # ghi lại không nhân đôi mục
    text = f.read_text(encoding="utf-8")
    assert text.count(L.SEC_BEGIN) == 1 and "| V4 |" in text
    assert not L.patterns(d, "CK", docs=tmp_path)[0]


def test_concluded_bo_qua_ban_da_huy():
    tests = [{"video_id": str(i), "channel": "CL", "result": r} for i, r in enumerate(["win", "tie", "none", "cancelled", None])]
    assert [t["result"] for t in L.concluded({"tests": tests}, "cl")] == ["win", "tie", "none"]

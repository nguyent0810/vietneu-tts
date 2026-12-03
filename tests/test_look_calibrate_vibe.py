"""look_calibrate PR 2 (thiết kế 04/12 §6.1, test 29): label/merge, dist (p50 + ngưỡng đề xuất, giữ shadow khi không tách
được), sheet; scorer giả, không torch/mạng. hf_cleanup giữ log hiệu chỉnh *.jsonl."""
import json
from pathlib import Path
import os
import time

import pytest
from PIL import Image

import hf_cleanup
import hf_vibe
from tests.look_fakes import PROFILES, FakeScorer, save
from tools.long import look_calibrate as LC


@pytest.fixture
def lab(tmp_path, monkeypatch):
    p = tmp_path / "profiles.json"
    p.write_text(json.dumps(PROFILES), encoding="utf-8")
    monkeypatch.setattr(hf_vibe, "PROFILES", p)
    monkeypatch.setattr(hf_vibe, "_PROF", {})
    monkeypatch.setattr(hf_vibe, "SCORER", FakeScorer())
    monkeypatch.setattr(LC, "CALIB_DIR", tmp_path / "calib")
    monkeypatch.setattr(LC, "VIBE_DEFAULT", {"fs": "t.1", "bud": "t.1"})
    rows = []
    for k in range(20):   # 18 ảnh tốt (ấm), 2 tốt nhưng xám; 6 ảnh xấu (neon)
        f = save(tmp_path / "img" / f"g{k}.jpg", "warm" if k < 18 else "mid", size=(48 + k, 27))
        rows.append({"sha256": LC._sha(f), "path": str(f), "source": "commons", "label": "good"})
    for k in range(6):
        f = save(tmp_path / "img" / f"b{k}.jpg", "neon", size=(48 + k, 27))
        rows.append({"sha256": LC._sha(f), "path": str(f), "source": "pexels", "label": "bad"})
    rows = LC.merge([], rows)
    LC.save_rows("fs", rows)
    return rows


def test_label_va_merge_giu_nhan(lab):
    rows = LC.load_rows("fs")
    assert [r["n"] for r in rows] == list(range(1, 27))
    assert LC.parse_labels(["1,3=bad", "5-7=culture:th", "9=none"]) == {1: "bad", 3: "bad", 5: "culture:th", 6: "culture:th",
                                                                         7: "culture:th", 9: "none"}
    assert LC.main(["label", "fs", "1,3=bad", "5-6=culture:th"]) == 0
    rows = LC.load_rows("fs")
    assert rows[0]["label"] == "bad" and rows[4]["label"] == "culture:th"
    again = LC.merge(rows, [{**rows[0], "label": "good"}, {"sha256": "x", "path": "p", "label": None}])
    assert again[0]["label"] == "bad" and again[-1]["n"] == 27
    with pytest.raises(ValueError):
        LC.parse_labels(["3=tot"])


def test_dist_p50_va_nguong(lab, capsys):
    """Test 29: p50 theo nhãn; reject_below loại oan ≤ 2 % good (ở đây 0 %) và bắt hết bad; warn_below = p15 good."""
    rows = LC.load_rows("fs")
    sc = LC.scores_for(rows, "t.1")
    res = LC.dist(rows, sc)
    assert res["n_good"] == 20 and res["n_bad"] == 6
    assert res["pct"]["label:good"]["p50"] > 0.5 and res["pct"]["label:bad"]["p50"] < -0.5
    assert res["fp_good"] == 0.0 and res["caught_bad"] == 1.0 and res["separable"] is True
    assert -0.99 < res["reject_below"] <= 0.0 + 1e-6
    assert LC.main(["dist", "fs"]) == 0
    out = capsys.readouterr().out
    assert "đề xuất: reject_below" in out and "giữ shadow" not in out


def test_dist_khong_tach_duoc_giu_shadow(lab, capsys):
    rows = [dict(r, label="good" if r["label"] == "bad" else "bad") for r in LC.load_rows("fs")]
    res = LC.dist(rows, LC.scores_for(rows, "t.1"))
    assert res["separable"] is False
    LC.save_rows("fs", rows)
    LC.main(["dist", "fs"])
    assert "vibe không tách được, giữ shadow" in capsys.readouterr().out


def test_sheet(lab, tmp_path):
    out = tmp_path / "s.jpg"
    assert LC.main(["sheet", "fs", str(out), "--all"]) == 0
    with Image.open(out) as im:
        assert im.width == 384 * 5 and im.height == 40 + 6 * (216 + 26)


def test_cleanup_giu_log_vibe(tmp_path, monkeypatch):
    root = tmp_path / "vibe"
    (root / "clip-vit-b32-openai" / "ab").mkdir(parents=True)
    vec = root / "clip-vit-b32-openai" / "ab" / "x.npy"
    log = root / "scores.jsonl"
    for f in (vec, log):
        f.write_bytes(b"x")
        t = time.time() - 50 * 86400
        os.utime(f, (t, t))
    monkeypatch.setattr(hf_cleanup, "VIBE_CACHE", root)
    for name in ("published_candidates",):
        monkeypatch.setattr(hf_cleanup, name, lambda: ([], []))
    for name in ("HF_ASSETS", "VOICE_CACHE", "STOCK_CACHE", "TONE_CACHE"):
        monkeypatch.setattr(hf_cleanup, name, tmp_path / "khong_co")
    todo, _ = hf_cleanup.plan()
    assert [f for f, _ in todo] == [vec]


def test_collect_tu_log_co_loi_va_bao_cao_van_hoa(lab, tmp_path, monkeypatch):
    """agy #3: collect lấy ứng viên từ log hf_vibe kèm lời Việt (log cũ không có lời: tra kịch bản theo pid/line);
    _culture_report dùng lời đó -> nhãn culture:th được xét thật."""
    from tools.long import media_plan as M, visual_ledger as VL
    monkeypatch.setattr(VL, "recent", lambda ch, n=8: [])
    thai = save(tmp_path / "img" / "thai.jpg", "thai")
    viet = save(tmp_path / "img" / "viet.jpg", "viet")
    hf_vibe.log({"vibe": "fs.1", "path": str(thai), "pid": "L_fs_x", "line": 3, "q": "temple", "text_vi": "Ngôi chùa làng."})
    hf_vibe.log({"vibe": "fs.1", "path": str(viet), "pid": "L_fs_x", "line": 2, "q": "temple"})
    hf_vibe.log({"vibe": "bud.1", "path": str(viet), "pid": "L_bw_x", "line": 2})
    monkeypatch.setattr(M, "load", lambda pid: ([], {"script": ["a", "Mái chùa rêu phong.", "c"]}))
    rows = LC.collect("fs")
    assert [(Path(r["path"]).name, r["text_vi"]) for r in rows] == [("thai.jpg", "Ngôi chùa làng."), ("viet.jpg", "Mái chùa rêu phong.")]
    rows = LC.merge([], rows)
    rows[0]["label"] = "culture:th"
    lines = LC._culture_report(rows, "t.1")
    assert any("culture:th -> reject th" in x for x in lines)

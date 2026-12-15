"""PR4 v5: cờ tuỳ chọn --exp/--angle/--arm, nạp CTR theo nguồn, đồng hồ âm thanh, khoá thừa trên dòng dự đoán."""
import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "motion" / "long"))
import ab_log  # noqa: E402
import audio_ref  # noqa: E402
import ctr_source_ingest as ci  # noqa: E402
import prediction_gate as pg  # noqa: E402
import shorts_lab as sl  # noqa: E402

T0 = datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)


# ---- ab_log
def test_ab_add_without_flags_is_unchanged():
    d = {"tests": [], "picks": {}}
    t = ab_log.add(d, "V1", "cl", "chủ đề", "thumb", "2026-12-21")
    assert "exp" not in t and "angle" not in t


def test_ab_add_with_exp_angle_and_roundtrip(tmp_path):
    d = {"tests": [], "picks": {}}
    t = ab_log.add(d, "V1", "cl", "chủ đề", "thumb", "2026-12-21", variants=["t1 a"], exp=4, angle="số nghịch lý")
    assert t["exp"] == "4" and t["angle"] == "số nghịch lý"
    p = tmp_path / "ab.json"
    ab_log.save(d, p)
    back = ab_log.load(p)
    assert back["tests"][0]["angle"] == "số nghịch lý"
    ab_log.record(back, "V1", "tie")          # record/due/list không vướng khoá thêm
    assert ab_log.due(back, "2030-01-01") == []
    assert "V1" in ab_log._row(back["tests"][0])


# ---- shorts_lab
def _short(rows, vid, exp=None, arm=None, views=None):
    r = sl.add_row(rows, video_id=vid, channel="CK", publish=sl.iso(T0), fmt="F", variable="v", hypothesis="h",
                   exp=exp, arm=arm)
    if views is not None:
        r.update(views_24h=views, verdict="pass" if views >= 1000 else "fail")
    return r


def test_lab_row_without_flags_has_no_new_keys_and_no_block():
    rows = []
    r = _short(rows, "a", views=2000)
    assert "exp" not in r and "arm" not in r
    assert "thí nghiệm" not in sl.make_report(rows, 7, T0 + timedelta(days=2))


def test_lab_arm_block_median_share_and_small_n():
    rows = []
    for i, v in enumerate([500, 1500, 3000, 800, 2000]):
        _short(rows, f"b{i}", exp="6", arm="b", views=v)
    for i, v in enumerate([100, 900]):
        _short(rows, f"a{i}", exp=6, arm="A", views=v)
    assert rows[0]["arm"] == "B" and rows[-1]["exp"] == "6"
    md = sl.make_report(rows, 7, T0 + timedelta(days=2))
    assert "| 6 | B | 5 | 1500 | 60% |  |" in md
    assert "| 6 | A | 2 | 500 | 0% | chưa đủ mẫu |" in md


# ---- ctr_source_ingest
def test_ingest_normalize_and_medians():
    rows = [
        {"channel": "ck", "video_id": "a", "ctr_home": "3,0%", "ctr_search": 6, "impressions_total": 1000},
        {"channel": "CK", "video_id": "b", "ctr_home": 5, "imp_home": 200},
        {"channel": "CK", "video_id": "a", "ctr_home": 1},          # trùng
        {"channel": "XX", "video_id": "c"},                          # sai kênh
        {"channel": "CL", "video_id": "d", "ctr_home": 140},         # ngoài 0-100
        {"channel": "CL", "video_id": "e", "ctr_home": "abc"},       # không phải số
        "rác",
    ]
    good, warns = ci.normalize(rows)
    assert [r["video_id"] for r in good] == ["a", "b"] and len(warns) == 5
    s = ci.summarize(good, min_n=5)["CK"]
    assert s["n"] == 2 and s["small"] and s["ctr_home"] == 4.0 and s["ctr_search"] == 6.0 and s["ctr_suggested"] is None
    assert "CK" in ci.render({"CK": s})


def test_ingest_cli_writes_out_and_prints_vietnamese(tmp_path, capsys):
    f = tmp_path / "in.json"
    f.write_text(json.dumps({"rows": [{"channel": "MIM", "video_id": "x", "title": "Tiền", "ctr_home": 2}]}), encoding="utf-8")
    out = tmp_path / "o" / "n.json"
    assert ci.main([str(f), "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))[0]["title"] == "Tiền"
    assert "1 video hợp lệ" in capsys.readouterr().out
    assert ci.main([str(tmp_path / "none.json")]) == 2


# ---- audio_ref
def test_audio_ref_parsers_and_syllables():
    err = "silence_start: 1.0\nsilence_end: 1.5 | silence_duration: 0.5\nsilence_start: 200\nsilence_end: 201 | silence_duration: 1\n"
    sil = audio_ref.parse_silences(err, 150)
    assert sil == [{"start": 1.0, "end": 1.5, "dur": 0.5}]
    timing = {"segments": [{"text": "một hai ba bốn", "start": 0, "end": 2}, {"text": "năm sáu", "start": 140, "end": 160}]}
    # 4 từ / 2 s + 2 từ * (10/20) = 5 từ trong 12 s nói -> 25/min
    assert audio_ref.syllables_per_min(timing, 150) == 25.0
    assert audio_ref.syllables_per_min({"segments": []}, 150) is None


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
def test_audio_ref_cli_on_tone_with_gap(tmp_path, capsys):
    wav = tmp_path / "t.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=2",
                    "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=1", "-f", "lavfi", "-i", "sine=f=440:d=2",
                    "-filter_complex", "[0][1][2]concat=n=3:v=0:a=1", str(wav)], check=True)
    (tmp_path / "timing.json").write_text(json.dumps({"segments": [{"text": "a b c", "start": 0, "end": 1}]}), encoding="utf-8")
    log = tmp_path / "ref.jsonl"
    assert audio_ref.main([str(wav), "--first", "10", "--append", str(log)]) == 0
    row = json.loads(log.read_text(encoding="utf-8"))
    assert row["silences_gt_0_3s"] == 1 and row["lufs"] is not None and row["syllables_per_min"] == 180.0
    assert "LUFS" in capsys.readouterr().out


# ---- prediction_gate chịu khoá thừa exp/arm/label
def test_prediction_gate_ignores_exp_arm_label(tmp_path):
    p = tmp_path / "output" / "ops"
    p.mkdir(parents=True)
    row = {"topic": "t1", "channel": "CL", "check": "2030-01-08", "pred": {"views_7d": [10, 50]},
           "exp": 1, "arm": "B", "label": "S"}
    (p / "predictions.jsonl").write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
    assert pg.problems("t1", tmp_path) == []
    assert pg.record_video_id("t1", "VID1", tmp_path)
    back = json.loads((p / "predictions.jsonl").read_text(encoding="utf-8"))
    assert back["exp"] == 1 and back["arm"] == "B" and back["label"] == "S" and back["video_id"] == "VID1"

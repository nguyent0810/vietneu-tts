"""Nhạc theo kịch bản (motion/bgm/score.py): chạy được trên CI không có thư viện mẫu (engine tổng hợp / mẫu giả)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion"), str(ROOT / "motion" / "long"), str(ROOT)]
from bgm import gen, orch, score  # noqa: E402
import variety as V  # noqa: E402


def scenes_demo():
    return [
        {"type": "chapter", "t0": 0, "t1": 4},
        {"type": "photo", "t0": 4, "t1": 20, "caption": "Năm 1999"},
        {"type": "kinetic", "t0": 20, "t1": 40, "date": "Năm 2003"},
        {"type": "slam", "t0": 60, "t1": 64, "at": 62.0},
        {"type": "photo", "t0": 64, "t1": 80, "transition_in": "flash_white"},
        {"type": "cards", "t0": 80, "t1": 100, "flips": [82, 84, 86], "zeroAt": 95.0},
        {"type": "question", "t0": 100, "t1": 106},
        {"type": "seismo", "t0": 200, "t1": 215, "hitAt": 210.0},
    ]


def test_theme_deterministic_per_topic():
    a, b = score.theme("topic-a"), score.theme("topic-a")
    assert a == b and a != score.theme("topic-b")
    assert 0 <= a["root_pc"] < 12 and len(a["motif"][0]) == len(a["motif"][1]) >= 3


def test_cues_gap_and_sfx_conflict():
    cues, skipped = score.plan_cues(scenes_demo(), 260)
    stingers = [c for c in cues if c["kind"] != "silence"]
    for i, a in enumerate(stingers):
        for b in stingers[i + 1:]:
            assert abs(a["t"] - b["t"]) >= score.MIN_GAP
    slam = next(c for c in cues if c.get("slam"))
    assert slam["sfx_conflict"] and not slam["hit"]              # slam đã có boom của sfx_long: chỉ giữ riser, không đè
    assert slam["riser_end"] <= slam["t"] - score.SLAM_DUCK + 1e-6
    for c in stingers:                                            # không stinger nào nằm trong cửa sổ tiếng động nặng
        if c["hit"]:
            assert all(abs(h - c["t"]) > score.SFX_WINDOW for h in score.sfx_hits(scenes_demo()))
    assert any(c["kind"] == "silence" for c in cues)
    assert any("< 90" in s["skip"] or "sfx" in s["skip"] for s in skipped)


def test_curve_rises_then_drops_after_peak_and_drop_windows():
    cues, _ = score.plan_cues(scenes_demo(), 260)
    cur = score.intensity_curve(260, "dark_tension", cues)
    at = lambda t: float(cur[int(t / .5)])
    assert at(61) > at(45) + .1                                   # dâng trước câu đỉnh
    assert at(63) < at(61)                                        # tụt ngay sau
    drops = score.dropouts(cues)
    assert drops and all(1.0 <= z - a <= 4.0 for a, z in drops)


def test_motif_times():
    assert score.motif_times(300, 0, 5, 0, 1500, []) == [3.0]
    assert score.motif_times(300, 2, 5, 600, 1500, [{"peak": True, "t": 140}])[0] == pytest.approx(142.0)   # 750 - 600 = 150, snap tới 142
    t = score.motif_times(300, 4, 5, 1200, 1500, [])
    assert t == [260.0]


def test_motif_not_inside_dropout():
    sc = [{"type": "photo", "t0": 2.5, "t1": 10, "transition_in": "flash_white"}]
    plan = score.plan_item("t-m", "dark_tension", sc, 60, 0, 60, 0, 1, 0, 60)
    assert plan["drops"] and plan["motif_at"]
    for t in plan["motif_at"]:
        assert all(not (a - .3 <= t <= z + .5) for a, z in plan["drops"])


def test_synth_fallback_generate(monkeypatch):
    monkeypatch.setattr(orch, "available", lambda: False)
    sc = [{"type": "slam", "t0": 20, "t1": 24, "at": 22.0}]
    plan = score.plan_item("t-score", "dark_tension", sc, 40, 0, 40, 0, 1, 0, 40)
    a1, eng = score.generate(plan)
    assert eng == "synth" and a1.shape == (2, 40 * gen.SR) and a1.dtype == np.float32
    assert np.array_equal(a1, score.generate(plan)[0])
    st = gen.measure(a1)
    assert st["peak_db"] <= -1.0
    (a, z), = plan["drops"]
    quiet = a1[:, int((a + .5) * gen.SR):int((z - .2) * gen.SR)]
    before = a1[:, int((a - 4) * gen.SR):int((a - 2.5) * gen.SR)]
    assert np.sqrt((quiet ** 2).mean()) < .25 * np.sqrt((before ** 2).mean())        # im quanh câu đỉnh (còn drone nhỏ)
    # ngưỡng ngoài vùng dropout: dải 1-4 kHz vẫn thưa
    tail = a1[:, int((z + 3) * gen.SR):]
    assert gen.measure(tail)["band_1_4k_db"] <= -13.0


def _fake_banks(monkeypatch):
    t = np.arange(int(.8 * gen.SR)) / gen.SR

    def bank(inst):
        if inst in orch.INST:
            return [(m, layer, np.stack([np.sin(2 * np.pi * orch._hz(m) * t) * np.exp(-t * 3)] * 2).astype(np.float32) * .4)
                    for m in range(24, 100, 6) for layer in range(3)]
        return [(n, np.stack([np.sin(2 * np.pi * 90 * t) * np.exp(-t * 6)] * 2).astype(np.float32) * .4, 90.0)
                for n in ("Timpani1_Hit_v1_rr1_Sum", "Timpani2_Hit_v3_rr1_Sum", "x1", "x2")]
    monkeypatch.setattr(orch, "_bank", bank)
    monkeypatch.setattr(orch, "available", lambda: True)


def test_compose_theme_shared_across_moods():
    th = score.theme("t-shared")
    a = orch.compose("melancholy", 60, "x1", th)
    b = orch.compose("warm", 90, "x2", th)
    assert a["motif"] == (th["motif"][0], th["motif"][1]) == b["motif"] and a["root"] % 12 == th["root_pc"] == b["root"] % 12


def test_orch_path_with_fake_banks(monkeypatch):
    _fake_banks(monkeypatch)
    sc = [{"type": "slam", "t0": 14, "t1": 18, "at": 16.0}, {"type": "cards", "t0": 30, "t1": 40, "flips": [32], "zeroAt": 38}]
    plan = score.plan_item("t-orch", "melancholy", sc, 45, 0, 45, 0, 1, 0, 45)
    a, eng = score.generate(plan)
    assert eng == "orch" and a.shape == (2, 45 * gen.SR)
    assert gen.measure(a)["peak_db"] <= -1.0
    assert np.isfinite(a).all() and np.abs(a).max() > 0.01


def test_resolve_bgm_score_defers_generation(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "LIB", tmp_path / "music")
    monkeypatch.setattr(V, "recent", lambda ch, ex, n=3: [])
    monkeypatch.setattr(V, "catalog", lambda: pytest.fail("không đọc danh mục khi dùng nhạc theo kịch bản"))
    monkeypatch.setattr(V, "gen_track", lambda *a, **k: pytest.fail("không sinh bài 420 s ở bước resolve"))
    pp = tmp_path / "bgm_picks.json"
    monkeypatch.setattr(V, "_picks_path", lambda topic: pp)
    chs = [("ch00", {"bgm": {"mood": "tense"}}), ("ch01", {"bgm": [{"mood": "warm"}, {"mood": "warm"}]})]
    V.resolve_bgm("t1", {"channel": "MIM", "bgm_source": "score"}, chs, tmp_path / "od")
    files = [chs[0][1]["bgm"]["file"]] + [q["file"] for q in chs[1][1]["bgm"]]
    assert all(score.is_score(f) and V.is_generated(f) for f in files) and len(set(files)) == 3
    assert not pp.exists()                                          # không ghi picks: tên suy ra tất định
    assert files[0].startswith("gen_dark_tension_sc")


def test_build_item_writes_and_caches(tmp_path, monkeypatch):
    monkeypatch.setattr(orch, "available", lambda: False)
    plan = score.plan_item("t-b", "warm", [], 25, 0, 25, 0, 1, 0, 25)
    dst = tmp_path / "bgm" / "gen_warm_sc12345678.wav"
    assert score.build_item(plan, dst, tmp_path / "lib") == "synth" and dst.exists()
    m = dst.stat().st_mtime_ns
    score.build_item(plan, dst, tmp_path / "lib")
    assert dst.stat().st_mtime_ns == m                              # cùng plan -> không sinh lại
    meta = json.loads((tmp_path / "lib" / "gen_warm_sc12345678.gen.json").read_text(encoding="utf-8"))
    assert meta["engine"] == "synth" and meta["score"] is True
    plan2 = score.plan_item("t-b", "warm", [{"type": "slam", "t0": 5, "t1": 8, "at": 6.0}], 25, 0, 25, 0, 1, 0, 25)
    score.build_item(plan2, dst, tmp_path / "lib")
    assert dst.stat().st_mtime_ns != m                              # cảnh đổi -> sinh lại

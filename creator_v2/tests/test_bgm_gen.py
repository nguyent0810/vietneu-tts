"""Bộ sinh nhạc nền tự tạo (motion/bgm/gen.py) và đường opt-in trong variety.resolve_bgm."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion"), str(ROOT / "motion" / "long"), str(ROOT)]
from bgm import gen  # noqa: E402
import variety as V  # noqa: E402


@pytest.fixture(scope="module")
def tracks():
    return {m: gen.generate(m, 30, "s1") for m in gen.MOODS}


def test_deterministic_and_seed_differs(tracks):
    a = gen.generate("warm", 30, "s1")
    assert np.array_equal(a, tracks["warm"])
    b = gen.generate("warm", 30, "s2")
    assert not np.allclose(a, b)


def test_length_format_levels(tracks):
    for m, au in tracks.items():
        assert au.shape == (2, 30 * gen.SR) and au.dtype == np.float32
        st = gen.measure(au)
        assert st["peak_db"] <= -1.0, (m, st)
        assert st["swing_5s_db"] <= 14.0, (m, st)
        assert st["band_1_4k_db"] <= -15.0, (m, st)
        assert -23 <= st["rms_db"] <= -17, (m, st)


def test_resolve_bgm_gen_opt_in(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "LIB", tmp_path / "music")
    monkeypatch.setattr(V, "GEN_SECONDS", 20)
    monkeypatch.setattr(V, "recent", lambda ch, ex, n=3: [])
    monkeypatch.setattr(V, "catalog", lambda: pytest.fail("không đọc danh mục khi dùng nhạc tự tạo"))
    pp = tmp_path / "bgm_picks.json"
    monkeypatch.setattr(V, "_picks_path", lambda topic: pp)
    chs = [("ch00", {"bgm": {"mood": "tense"}})]
    V.resolve_bgm("t1", {"channel": "MIM", "bgm_source": "gen"}, chs, tmp_path / "od")
    f1 = chs[0][1]["bgm"]["file"]
    assert V.is_generated(f1) and (tmp_path / "od" / "bgm" / f1).exists()
    assert json.loads(pp.read_text(encoding="utf-8"))["ch00.0"] == f1
    pp.unlink()
    chs = [("ch00", {"bgm": {"mood": "tense"}})]
    V.resolve_bgm("t2", {"channel": "MIM", "bgm_source": "gen"}, chs, tmp_path / "od")
    assert chs[0][1]["bgm"]["file"] != f1            # topic khác -> seed khác -> bài khác (audit coi là bài khác)
    pp.write_text(json.dumps({"ch00.0": "gen:warm:abc"}), encoding="utf-8")   # chọn tay qua bgm_picks.json
    chs = [("ch00", {"bgm": {"mood": "tense"}})]
    V.resolve_bgm("t3", {"channel": "MIM"}, chs, tmp_path / "od")
    assert chs[0][1]["bgm"]["file"].startswith("gen_warm_")


def test_description_credit():
    import describe
    assert "Nhạc nền: tự tạo" in describe.music_credit(["gen_warm_12345678.wav"])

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
    return {m: gen.generate(m, 30, "s1", engine="synth") for m in gen.LEGACY_MOODS}


def test_deterministic_and_seed_differs(tracks):
    a = gen.generate("warm", 30, "s1", engine="synth")
    assert np.array_equal(a, tracks["warm"])
    b = gen.generate("warm", 30, "s2", engine="synth")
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
    monkeypatch.setattr(gen, "engine_for", lambda engine="auto": "synth")     # CI không có thư viện mẫu: giữ đường engine cũ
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


# ---------------- engine nhạc cụ thật (cần thư viện mẫu; không có thì skip) ----------------
from bgm import orch  # noqa: E402

needs_samples = pytest.mark.skipif(not orch.available(), reason="chưa tải thư viện mẫu (motion/bgm/fetch_samples.py)")


def test_fallback_without_samples(monkeypatch):
    monkeypatch.setattr(orch, "available", lambda: False)
    a = gen.generate("epic_reveal", 25, "f1")          # mood mới vẫn ra nhạc (engine cũ, rơi về dark_tension)
    assert a.shape == (2, 25 * gen.SR) and gen.engine_for() == "synth"
    assert gen.measure(a)["peak_db"] <= -1.0


def test_credit_lines(tmp_path, monkeypatch):
    import describe
    monkeypatch.setattr(V, "LIB", tmp_path)
    (tmp_path / "gen_warm_aaaa1111.gen.json").write_text('{"engine": "orch"}', encoding="utf-8")
    (tmp_path / "gen_warm_bbbb2222.gen.json").write_text('{"engine": "synth"}', encoding="utf-8")
    c = describe.music_credit(["gen_warm_aaaa1111.wav"])
    assert c[0] == "Nhạc nền: tự tạo" and any("VSCO 2 Community Edition" in x and "CC0" in x for x in c)
    assert describe.music_credit(["gen_warm_bbbb2222.wav"]) == ["Nhạc nền: tự tạo"]
    assert not any(w in " ".join(c).lower() for w in ("ai ", "claude", "bot"))


def test_manifest_is_cc0_and_pinned():
    m = json.loads((ROOT / "motion" / "bgm" / "samples_manifest.json").read_text(encoding="utf-8"))
    assert m["license"] == "CC0-1.0" and len(m["commit"]) == 40
    assert all(len(h) == 64 for h in m["files"].values())


@needs_samples
def test_orch_levels_deterministic_and_all_moods():
    for m in orch.ORCH_MOODS:
        a = gen.generate(m, 45, "t1")
        st = gen.measure(a)
        assert a.shape == (2, 45 * gen.SR) and a.dtype == np.float32
        assert st["peak_db"] <= -1.0 and st["swing_5s_db"] <= 14.0, (m, st)
        assert st["band_1_4k_db"] <= -13.0 and -23 <= st["rms_db"] <= -17, (m, st)
    assert np.array_equal(gen.generate("melancholy", 40, "t1"), gen.generate("melancholy", 40, "t1"))


@needs_samples
def test_same_mood_differs_in_arrangement():
    # cùng mood, nhiều seed: phải khác nhạc cụ chính / tempo / thang / motif, không chỉ khác tông
    for m in ("melancholy", "wonder", "warm", "investigative"):
        d = [orch.describe(m, 90, f"v{i}") for i in range(8)]
        assert len({x["setup"] for x in d}) >= 2, m
        assert len({round(x["bpm"]) for x in d}) >= 5, m
        assert len({x["motif"] for x in d}) >= 4, m
        assert len({(x["scale"], tuple(x["prog"])) for x in d}) >= 3, m


@needs_samples
def test_longer_than_gen_seconds_not_silent():
    a = gen.generate("investigative", 460, "long1")        # > GEN_SECONDS (420)
    assert a.shape[1] == 460 * gen.SR
    tail = a[:, 440 * gen.SR:455 * gen.SR]
    assert gen.measure(tail)["rms_db"] > -30               # đoạn cuối vẫn có nhạc


def test_ensure_gen_length_regenerates(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "LIB", tmp_path / "music")
    monkeypatch.setattr(gen, "engine_for", lambda engine="auto": "synth")
    name = V.gen_track("warm", "len1", 20)
    import soundfile as sf
    assert sf.info(str(V.LIB / name)).duration == pytest.approx(20, abs=.1)
    od = tmp_path / "od" / "bgm"
    V.ensure_gen_length(name, od, 70)                      # chương cần 70 s -> sinh lại, làm tròn lên 120 s
    assert sf.info(str(V.LIB / name)).duration >= 70 and sf.info(str(od / name)).duration >= 70
    V.ensure_gen_length(name, od, 60)                      # đủ dài rồi thì không sinh lại
    assert sf.info(str(V.LIB / name)).duration == pytest.approx(120, abs=.1)


def test_gen_track_reads_gen_seconds_at_call_time(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(gen, "engine_for", lambda engine="auto": "synth")
    monkeypatch.setattr(V, "LIB", tmp_path / "music")
    monkeypatch.setattr(V, "GEN_SECONDS", 7)
    monkeypatch.setattr(V, "_gen_write", lambda dst, gm, seed, seconds, eng: seen.append(seconds))
    V.gen_track("warm", "late-bind")
    assert seen == [7]

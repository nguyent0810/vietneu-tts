"""Trộn tiếng Long theo khối (hf_mixbuf): tiếng không đổi so với bản tính cả mảng, đỉnh RAM không tăng theo số lớp."""
import shutil
import tracemalloc

import numpy as np
import pytest
import soundfile as sf
from scipy.signal import butter, fftconvolve, lfilter

import hf_align
import hf_ambience as ha
import hf_foley as foley
import hf_mixbuf as mb
import hf_sound

SR = mb.SR


def _voice(path, sec: float):
    t = np.arange(int(sec * SR)) / SR
    sf.write(path, (.2 * np.sin(2 * np.pi * 220 * t) * ((t % 5) < 3.8)).astype("float32"), SR)
    return path


def test_store_cong_don_va_cat_cuoi_bai():
    s = mb.Store(10, 2)
    s.add(3, np.ones((4, 2)))
    s.add(6, np.ones((9, 2)) * 2)      # tràn cuối: phần thừa bị cắt
    s.add(12, np.ones((2, 2)))         # ngoài bài: bỏ
    assert s[:, 0].tolist() == [0, 0, 0, 1, 1, 1, 3, 2, 2, 2]
    assert s[-1].tolist() == [2, 2] and s[4:7, 1].tolist() == [1, 1, 3]
    s.add(-2, np.ones((3, 2)) * 5)     # trước đầu bài: chỉ giữ mẫu cuối
    assert s[:2, 0].tolist() == [5, 0]
    with pytest.raises(ValueError):
        s[::-1]
    assert mb.peak(s) == 5 and np.asarray(s).shape == (10, 2)


def test_wav_layer_qua_cuoi_file_la_lang(tmp_path):
    x = np.random.default_rng(1).uniform(-.5, .5, (100, 2))
    sf.write(tmp_path / "a.wav", x, SR, subtype="FLOAT")
    w = mb.WavLayer(tmp_path / "a.wav", 120)
    assert np.allclose(w[90:120], np.vstack([x[90:], np.zeros((20, 2))]), atol=1e-7)
    w.cut(10, 50, 2.0)
    assert len(w) == 50 and np.allclose(w[40:50], x[50:60] * 2, atol=1e-6)


def _loop_ref(tr, n, X):
    """Bản tính cả mảng trước 24/12/2026."""
    res, got, pos = np.zeros((n, 2), dtype="float32"), 0, 0
    while got < n:
        take = min(n - got, len(tr) - pos)
        res[got: got + take] += tr[pos: pos + take]
        got += take
        pos += take
        if got < n:
            back = min(X, got, len(tr))
            ramp = np.linspace(0, 1, back, dtype="float32")[:, None]
            res[got - back: got] = res[got - back: got] * (1 - ramp) + tr[:back] * ramp
            pos = back
    return res


@pytest.mark.parametrize("n", [700, 1000, 1001, 1900, 1901, 5003])
def test_loop_nhu_ban_ca_mang_va_khong_phu_thuoc_khoi(n):
    tr = np.random.default_rng(2).uniform(-1, 1, (1000, 2)).astype("float32")
    ref, lay = _loop_ref(tr, n, 100), foley._loop(tr, n, 100)
    assert np.allclose(lay[:], ref, atol=1e-6)
    assert np.allclose(np.concatenate([lay[a:b] for a, b in mb.spans(n, 137)]), ref, atol=1e-6)


def test_vang_phong_va_duong_bao_lien_mach_qua_moi_noi_khoi():
    v = np.random.default_rng(3).normal(0, .1, SR * 5 + 77).astype("float32")
    lay = foley.voice_layer(v, .2, 7, .38)
    ir = foley.reverb_ir(7, .38)
    ref = v[:, None] + np.stack([fftconvolve(v, ir[:, c])[: len(v)] for c in range(2)], axis=1) * .2
    assert np.abs(np.concatenate([lay[a:b] for a, b in mb.spans(len(v), 50001)]) - ref).max() < 1e-6
    env = foley.envelope(v)
    assert np.array_equal(np.concatenate([env[a:b] for a, b in mb.spans(len(v), 50001)]), env[:])


@pytest.mark.parametrize("kind", ["wind", "room", "river", "night", "dawn"])
def test_ambience_cu_khong_phu_thuoc_do_dai_khoi(monkeypatch, kind):
    a = foley.ambience(kind, 4.0, np.random.default_rng(5))
    monkeypatch.setattr(foley, "spans", lambda n: mb.spans(n, 31337))
    b = foley.ambience(kind, 4.0, np.random.default_rng(5))
    assert np.abs(a - b).max() < 1e-6


def test_lop_ambience_cat_lat_giong_doc_ca_bai(monkeypatch):
    monkeypatch.setattr(foley, "lufs", lambda x: -30.0)
    tl = np.random.default_rng(6).normal(0, .03, (int(ha.TILE_S * SR), 2)).astype("float32")
    monkeypatch.setattr(ha, "tile", lambda kind, seed=11, variant=0: tl if kind == "rain" else -tl)
    ha.tile_lufs.cache_clear()
    lines = [{"sentence_id": i + 1, "start": 5.0 * i, "end": 5.0 * i + 4} for i in range(4)]
    spec = {"ambience": [{"from": 1, "to": 2, "kind": "rain"}, {"from": 3, "to": 4, "kind": "river"}], "beats": {"3": "silence", "4": "hit"}}
    v = np.random.default_rng(7).normal(0, .1, 20 * SR).astype("float32")
    try:
        amb, _ = ha.layer(lines, spec, v, -20.0, 20.0)
        for lay in (amb, ha.music_gain(lines, spec, 20.0), ha.fx_gate(lines, spec, 20.0)):
            assert np.abs(np.concatenate([lay[a:b] for a, b in mb.spans(len(lay), 70001)]) - lay[:]).max() < 1e-6
        assert np.abs(amb[:]).max() > 0
    finally:
        ha.tile_lufs.cache_clear()       # không để mức giả cho test khác


def test_energy_envelope_theo_khoi_y_het(tmp_path):
    y = np.random.default_rng(8).normal(0, .1, SR * 25 + 13).astype("float32")     # > 4096 bước: qua mối nối khối
    sf.write(tmp_path / "v.wav", y, SR, subtype="FLOAT")
    env, hop = hf_align.energy_envelope(tmp_path / "v.wav")
    h, win = int(SR * hf_align.HOP_S), int(SR * .017)
    idx = np.arange(win)[None, :] + h * np.arange((len(y) - win) // h + 1)[:, None]
    ref = np.convolve(np.sqrt((y[idx] ** 2).mean(axis=1)), np.ones(5) / 5, mode="same")
    assert hop == h / SR and np.array_equal(env, ref)


def _khoi(lay, block=70001):
    return np.concatenate([lay[a:b] for a, b in mb.spans(len(lay), block)])


def test_nhac_doi_ban_o_the_chuong_nhu_ban_ca_mang(monkeypatch):
    """Hai bản 20 s, đổi bản ở giây 15: chồng mờ XFADE nửa trước nửa sau mốc, chia khối nào cũng ra cùng mẫu."""
    rng = np.random.default_rng(9)
    tr = {n: rng.uniform(-.5, .5, (20 * SR, 2)).astype("float32") for n in ("a", "b")}
    monkeypatch.setattr(foley, "_trimmed", lambda p, max_s=None: tr[p.name])
    bed, used = foley.music_bed(foley.Path("a"), "x", [15.0], 30.0, foley.Path("/r"), ["a", "b"])
    X, h, cut, N = int(foley.XFADE * SR), int(foley.XFADE * SR) // 2, 15 * SR, 30 * SR
    ref = np.zeros((N, 2))
    ref[:cut + X - h] = tr["a"][:cut + X - h]
    ref[cut + X - h - X:cut + X - h] *= np.linspace(1, 0, X)[:, None]
    b = tr["b"][:N - cut + h].copy()
    b[:X] *= np.linspace(0, 1, X, dtype="float32")[:, None]
    ref[cut - h:] += b
    assert used == ["a", "b"] and np.abs(_khoi(bed) - ref).max() < 1e-6


def test_nhac_preset_c_nen_giong_ngan_va_payoff(monkeypatch):
    monkeypatch.setattr(foley, "lufs", lambda x: -30.0)
    dur, N = 30.0, 30 * SR
    v = np.random.default_rng(10).normal(0, .1, 12 * SR).astype("float32")       # giọng ngắn hơn bài
    cfg = {"mood_segments": [{"start": 0, "end": dur, "track": "drone_bud"}], "music_gap_db": 0, "payoffs": [20.0],
           "pre_payoff_windows": [{"start": 5, "end": 6}]}
    music, _ = hf_sound.build_bgm_layer([], dur, cfg, "bud", v, -30.0)
    t, low = np.arange(N) / SR, 10 ** -.5
    duck = 1 - (1 - 10 ** -.3) * np.pad(foley.envelope(v)[:], (0, N - len(v)))
    duck[(t >= 5) & (t <= 6)] *= low
    duck[(t >= 18.8) & (t <= 20)] *= low
    post = (t > 20) & (t <= 22)
    duck[post] *= np.linspace(low, 1, post.sum())
    ref = foley.Foley.drone_at(0, N, 73.42) * .7 * duck * np.clip((dur - t) / 2, 0, 1)
    assert np.abs(_khoi(music) - ref[:, None]).max() < 1e-6


def test_load_voice_loc_nhu_ca_mang(tmp_path):
    x = np.random.default_rng(11).normal(0, .1, (25 * SR + 7, 2)).astype("float32")
    sf.write(tmp_path / "v.wav", x, SR, subtype="FLOAT")
    n = 26 * SR
    ref = np.pad(x.mean(axis=1), (0, n - len(x)))
    for freq, kind in ((70, "high"), (10500, "low")):
        ref = lfilter(*butter(2, freq / (SR / 2), kind), ref)
    assert np.abs(foley.load_voice(tmp_path / "v.wav", n, 10500.0) - ref).max() < 1e-6


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="cần ffmpeg")
@pytest.mark.parametrize("preset", ["cu", "C"])
def test_ban_tron_tat_dinh_va_khong_phu_thuoc_khoi(monkeypatch, tmp_path, preset):
    """Đủ nhạc, ambience, sfx, vang, beats: chạy lại ra y hệt; đổi độ dài khối lệch < -80 dBFS."""
    monkeypatch.setattr(hf_sound, "normalize_loudness", lambda src, dst, target: shutil.copyfile(src, dst))
    monkeypatch.setattr(ha, "tile", lambda kind, seed=11, variant=0: np.random.default_rng(seed + variant).normal(
        0, .03, (int(ha.TILE_S * SR), 2)).astype("float32"))
    ha.tile_lufs.cache_clear()
    bgm = tmp_path / "nhac.wav"
    sf.write(bgm, np.random.default_rng(12).normal(0, .1, (14 * SR, 2)), SR)
    lines = [{"sentence_id": i + 1, "start": 5.0 * i + .5, "end": 5.0 * i + 4, "words": [], "heading": i == 2} for i in range(6)]
    spec = {"reverb": .15, "voice_eq": True, "music_from": 1, "drops": [3], "ambience": [{"kind": "rain"}],
            "beats": {"4": "silence", "5": "hit"}}
    if preset == "C":
        spec.update(preset_long="C", drops=[17.0], mood_segments=[{"start": 0, "end": 16, "track": str(bgm)},
                                                                  {"start": 15, "end": 30, "track": "drone_bud"}])
    v = _voice(tmp_path / "v.wav", 30)

    def tron(seed=5):
        foley.mix_long(lines, "bud", v, bgm, 30.0, spec, set(), tmp_path / "o.wav", seed=seed, pool=[str(bgm)])
        return sf.read(tmp_path / "o.wav")[0]

    try:
        a = tron()
        assert a.shape == (30 * SR, 2) and np.array_equal(a, tron()) and not np.array_equal(a, tron(seed=6))
        monkeypatch.setattr(mb, "BLOCK", 7 * SR)
        assert np.abs(a - tron()).max() < 1e-4
    finally:
        ha.tile_lufs.cache_clear()


@pytest.mark.parametrize("preset", ["cu", "C"])
def test_dinh_ram_chi_tang_theo_giong(monkeypatch, tmp_path, preset):
    """Bài dài thêm 120 s: RAM thêm cỡ một mảng giọng mono (23 MB), không phải nhiều lớp stereo float64 (mỗi lớp 92 MB)."""
    monkeypatch.setattr(foley, "lufs", lambda x: -30.0)
    monkeypatch.setattr(hf_sound, "normalize_loudness", lambda src, dst, target: None)
    peaks = []
    for sec in (60, 180):
        lines = [{"sentence_id": i + 1, "start": 5.0 * i, "end": 5.0 * i + 3.8, "words": [], "heading": i % 6 == 2}
                 for i in range(sec // 5)]
        spec = {"reverb": .15, "voice_eq": True, "music_from": 2, "beats": {"5": "silence", "8": "hit"}}
        if preset == "C":
            spec.update(preset_long="C", mood_segments=[{"start": 0, "end": sec, "track": "drone_bud"}])
        v = _voice(tmp_path / f"v{sec}.wav", sec)
        tracemalloc.start()
        foley.mix_long(lines, "bud", v, None, float(sec), spec, set(), tmp_path / f"o{sec}.wav")
        peaks.append(tracemalloc.get_traced_memory()[1] / 2**20)
        tracemalloc.stop()
    assert peaks[1] - peaks[0] < 60, peaks

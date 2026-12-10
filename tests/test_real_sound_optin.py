import shutil
"""Âm thật tuỳ chọn cho Long BUD/FS: `sfx_source: ytal` (bed thư viện SFX chung) và `bgm_source: gen` (nhạc cụ tự tạo).

Mặc định TẮT: plan không khai hai khoá thì đầu vào trộn (spec, pool, lớp nền, ghi nguồn) y như trước.
Không mạng: thư viện SFX giả bằng SFX_LIB_DIR tạm + catalog thật trong repo; gen.py thay bằng module giả.
"""
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

import hf_ambience as ha
import hf_foley as foley
import hf_music as M

ROOT = Path(__file__).resolve().parent.parent
SR = ha.SR
LINES = [{"sentence_id": 1, "start": .5, "end": 2.5, "heading": True, "words": []},
         {"sentence_id": 2, "start": 4.5, "end": 6.5, "words": []}]


NEED_FFMPEG = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="cần ffmpeg (máy CI không cài)")


@pytest.fixture(autouse=True)
def _fresh(monkeypatch, tmp_path):  # noqa: PT004
    monkeypatch.setenv("SFX_LIB_DIR", str(tmp_path / "sfx_lib"))     # không bao giờ đụng thư viện thật trên máy
    ha.ytal_tile.cache_clear()
    ha.ytal_lufs.cache_clear()
    ha._YTAL_WARNED.clear()


def _put_bed(tmp_path, sid: str, seconds: float = 12.0, seed: int = 0):
    rng = np.random.default_rng(seed)
    p = tmp_path / "sfx_lib" / "ytal" / f"{sid}.wav"
    p.parent.mkdir(parents=True, exist_ok=True)
    sf.write(p, (rng.standard_normal((int(seconds * SR), 2)) * .05).astype("float32"), SR)


# ------------------------------------------------------------------ mặc định không đổi
def test_absent_keys_spec_and_pool_unchanged(monkeypatch, tmp_path):
    row = {"id": "L_bud_x", "series": "bud", "day": "2026-12-01", "sound": {"music_gap": 16},
           "ambience": [{"kind": "rain"}], "beats": {"2": "silence"}}
    assert ha.sound_spec(row, record_ledger=False) == {"music_gap": 16, "ambience": [{"kind": "rain"}],
                                                       "beats": {"2": "silence"}}
    assert ha.issues({**row, "script": ["a", "b"]}) == []
    monkeypatch.setattr(M, "LEDGER", tmp_path / "ledger.json")
    (tmp_path / "bgm").mkdir()
    for f, _ in M.CATALOG["bud"]:
        (tmp_path / "bgm" / f).write_bytes(b"x")
    pool = M.pool_for(row, tmp_path)
    assert all(p.startswith("bgm/") and p.endswith(".mp3") for p in pool)
    assert "source" not in M.ledger()["L_bud_x"]
    assert M.credit(["starry.mp3"]) == ('Nhạc nền: "Starry" by Kevin MacLeod (incompetech.com), '
                                        "licensed under CC BY 4.0 (http://creativecommons.org/licenses/by/4.0/)")


@NEED_FFMPEG
def test_absent_key_layer_never_touches_library(monkeypatch):
    monkeypatch.setattr(ha, "ytal_tile", lambda *a, **k: pytest.fail("ytal_tile gọi khi plan không bật sfx_source"))
    spec = {"ambience": [{"from": 1, "to": 1, "kind": "forest"}, {"from": 2, "to": 2, "kind": "river"}]}
    ids: list = []
    amb, kinds = ha.layer(LINES, spec, None, -20.0, 8.0, seed=11, used_ids=ids)
    ref, _ = ha.layer(LINES, spec, None, -20.0, 8.0, seed=11)
    assert kinds == ["forest", "river"] and ids == [] and np.array_equal(amb, ref)


@NEED_FFMPEG
def test_mix_long_identical_without_key_and_with_missing_library(tmp_path, capsys):
    """Không khoá -> không .sfx.json; bật ytal mà thư viện chưa kéo -> mix y hệt từng mẫu + một cảnh báo."""
    dur, N = 8.0, int(8.0 * SR)
    t = np.arange(N) / SR
    v = np.where(((t > .5) & (t < 2.5)) | ((t > 4.5) & (t < 6.5)), .25 * np.sin(2 * np.pi * 220 * t), 0).astype("float32")
    sf.write(tmp_path / "voice.wav", np.stack([v, v], axis=1), SR)
    spec = {"music_gap": 16.0, "ambience": [{"from": 1, "to": 1, "kind": "night_insects"}, {"from": 2, "to": 2, "kind": "rain"}]}
    a = foley.mix_long(LINES, "bud", tmp_path / "voice.wav", None, dur, spec, set(), tmp_path / "a.wav", seed=11)
    b = foley.mix_long(LINES, "bud", tmp_path / "voice.wav", None, dur, {**spec, "sfx_source": "ytal"}, set(),
                       tmp_path / "b.wav", seed=11)
    assert np.array_equal(sf.read(a)[0], sf.read(b)[0])
    assert not (tmp_path / "a.sfx.json").exists()
    assert json.loads((tmp_path / "b.sfx.json").read_text()) == []
    assert capsys.readouterr().out.count("pull --group 1") == 1                    # mưa + dế cùng nhóm 1: một cảnh báo
    assert foley.sfx_used(tmp_path / "b.wav", spec) == []            # sidecar cũ bị bỏ qua khi plan không bật


# ------------------------------------------------------------------ sfx_source ytal
@NEED_FFMPEG
def test_ytal_picks_bed_by_tag_only_beds(monkeypatch, tmp_path):
    lookup = ha._sfxlib()
    calls = []
    real = lookup.pick
    monkeypatch.setattr(lookup, "pick", lambda *a, **k: calls.append(k) or real(*a, **k))
    _put_bed(tmp_path, "ytal-small-stream-flowing")
    spec = {"ambience": [{"from": 1, "to": 1, "kind": "forest"}, {"from": 2, "to": 2, "kind": "river"}], "sfx_source": "ytal"}
    ids: list = []
    amb, kinds = ha.layer(LINES, spec, None, -20.0, 8.0, seed=11, used_ids=ids)
    ref, _ = ha.layer(LINES, {k: v for k, v in spec.items() if k != "sfx_source"}, None, -20.0, 8.0, seed=11)
    assert ids == ["ytal-small-stream-flowing"]                      # river -> bed suối; forest chưa có file -> tổng hợp
    assert kinds == ["forest", "river"] and calls and all(k["kind"] == "bed" for k in calls)
    assert {"stream", "water"} <= set(calls[-1]["tags"])
    assert not np.array_equal(amb, ref)
    i = int(5.5 * SR)                                                 # giữa đoạn river: cùng mức đích (LUFS) với nền tổng hợp
    r_y = np.sqrt((amb[i:i + SR] ** 2).mean())
    r_s = np.sqrt((ref[i:i + SR] ** 2).mean())
    assert abs(20 * np.log10(r_y / r_s)) < 6


def test_ytal_tile_loops_and_kinds_without_bed_fall_back(tmp_path):
    _put_bed(tmp_path, "ytal-soft-wind", seconds=10)
    sid, tl = ha.ytal_tile("wind", 11)
    assert sid == "ytal-soft-wind" and tl.shape[1] == 2
    s = ha.ytal_slice(tl, len(tl) - 10, len(tl) + 10)
    assert np.array_equal(s[10:], tl[:10])                           # đọc theo thời gian tuyệt đối, vòng qua cuối ô
    assert ha.ytal_tile("temple_bell_far", 11) is None              # catalog không có bed chuông -> giữ tổng hợp
    assert ha.ytal_tile("fire", 11) is None


def test_ytal_credit_and_upload_line(tmp_path, monkeypatch):
    assert ha.ytal_credit_lines([]) == []
    assert ha.ytal_credit_lines(["ytal-soft-wind", "ytal-soft-wind"]) == [ha.YTAL_COURTESY]
    cwd = os.getcwd()
    spec = importlib.util.spec_from_file_location("upload_long_rs", ROOT / "tools/publish/upload_long.py")
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    finally:
        os.chdir(cwd)
    monkeypatch.setattr(mod, "OUT", tmp_path)
    (tmp_path / "L1.render.json").write_text(json.dumps({"bgm_used": ["starry.mp3"]}))
    base = mod.music_line({"id": "L1"})
    assert base == M.credit(["starry.mp3"])                          # không sfx_used: y như cũ
    (tmp_path / "L1.render.json").write_text(json.dumps({"bgm_used": ["starry.mp3"], "sfx_used": ["ytal-soft-wind"]}))
    assert mod.music_line({"id": "L1"}) == base + "\n" + ha.YTAL_COURTESY


def test_issues_reject_unknown_sources():
    row = {"script": ["a"], "sfx_source": "freesound", "bgm_source": "score"}
    bad = ha.issues(row)
    assert any("sfx_source" in x for x in bad) and any("bgm_source" in x for x in bad)
    assert ha.issues({"script": ["a"], "sfx_source": "ytal", "bgm_source": "gen"}) == []
    assert ha.sound_spec({"sfx_source": "ytal"}, record_ledger=False) == {"sfx_source": "ytal"}


# ------------------------------------------------------------------ bgm_source gen
def _fake_gen(engine="orch"):
    calls = []

    def generate(mood, seconds, seed, fade=0.0, engine="auto"):
        calls.append((mood, seconds, seed, engine))
        return np.zeros((2, SR), dtype="float32")

    def write_wav(path, audio):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(path), audio.T, SR, subtype="PCM_16")
    return SimpleNamespace(generate=generate, write_wav=write_wav, engine_for=lambda e="auto": engine), calls


def test_gen_pool_cached_seeded_ledgered_credited(monkeypatch, tmp_path):
    fake, calls = _fake_gen("orch")
    monkeypatch.setattr(M, "_gen_mod", lambda: fake)
    monkeypatch.setattr(M, "LEDGER", tmp_path / "ledger.json")
    monkeypatch.setattr(M, "ROOT", tmp_path)
    row = {"id": "L_bud_dem01", "series": "bud", "day": "2026-12-20", "bgm_source": "gen"}
    pool = M.pool_for(row, tmp_path)
    assert len(pool) == M.GEN_TRACKS and len(calls) == M.GEN_TRACKS
    assert all((tmp_path / p).is_file() and Path(p).name.startswith("gen_bud_") for p in pool)
    assert [c[2] for c in calls] == [f"L_bud_dem01:{i}" for i in range(M.GEN_TRACKS)]   # seed = id plan
    assert {c[0] for c in calls} <= {"warm", "melancholy"} and {c[3] for c in calls} == {"orch"}
    assert M.pool_for(row, tmp_path) == pool and len(calls) == M.GEN_TRACKS              # cache: không sinh lại
    e = M.ledger()["L_bud_dem01"]
    assert e["source"] == "gen" and e["pool"] == pool and e["series"] == "bud" and e["day"] == "2026-12-20"
    M.record("L_bud_dem01", [Path(p).name for p in pool[:2]])
    assert M.ledger()["L_bud_dem01"]["used"] == [Path(p).name for p in pool[:2]] and M.audit("L_bud_dem01") == []
    names = [Path(p).name for p in pool[:2]]
    assert M.credit(names) == M.GEN_CREDIT == "Nhạc nền: tự tạo (mẫu nhạc cụ VSCO2 CC0)"
    both = M.credit(["starry.mp3", *names]).split("\n")
    assert "Kevin MacLeod" in both[0] and both[1] == M.GEN_CREDIT
    other = M.pool_for({**row, "id": "L_bud_dem02"}, tmp_path)
    assert not set(other) & set(pool)                                                   # mỗi video bài riêng
    fs = M.pool_for({"id": "L_fs_9", "series": "fs", "day": "2026-12-21", "bgm_source": "gen"}, tmp_path)
    assert {c[0] for c in calls[-M.GEN_TRACKS:]} <= {"wonder", "warm"} and all("gen_fs_" in p for p in fs)


def test_gen_synth_credit_and_switch_back(monkeypatch, tmp_path):
    fake, _ = _fake_gen("synth")
    monkeypatch.setattr(M, "_gen_mod", lambda: fake)
    monkeypatch.setattr(M, "LEDGER", tmp_path / "ledger.json")
    monkeypatch.setattr(M, "ROOT", tmp_path)
    row = {"id": "L_fs_1", "series": "fs", "day": "2026-12-20", "bgm_source": "gen"}
    pool = M.pool_for(row, tmp_path)
    assert M.credit([Path(pool[0]).name]) == M.GEN_CREDIT_SYNTH                         # không mẫu VSCO2 -> không ghi VSCO2
    (tmp_path / "bgm").mkdir()
    for f, _ in M.CATALOG["fs"]:
        (tmp_path / "bgm" / f).write_bytes(b"x")
    back = M.pool_for({k: v for k, v in row.items() if k != "bgm_source"}, tmp_path)   # bỏ khoá -> về kho incompetech
    assert all(p.startswith("bgm/") for p in back) and "source" not in M.ledger()["L_fs_1"]
    with pytest.raises(SystemExit):
        M.pool_for({**row, "bgm_source": "score"}, tmp_path)


# ------------------------------------------------------------------ vòng review (agy REQUEST_CHANGES)
def _voice(tmp_path, dur=8.0):
    N = int(dur * SR)
    t = np.arange(N) / SR
    v = np.where(((t > .5) & (t < 2.5)) | ((t > 4.5) & (t < 6.5)), .25 * np.sin(2 * np.pi * 220 * t), 0).astype("float32")
    p = tmp_path / "voice.wav"
    sf.write(p, np.stack([v, v], axis=1), SR)
    return p


def test_remix_long_drops_stale_sfx_used(monkeypatch, tmp_path):
    import contextlib
    import hf_batch_render as R
    import hyperframes_bridge as HB
    rid = "L_bud_rm"
    cdir = tmp_path / f"{rid}_chapters"
    cdir.mkdir()
    for f in (f"{rid}.txt", f"{rid}.wav", f"{rid}.mp4"):
        (tmp_path / f).write_bytes(b"x")
    (cdir / "silent.mp4").write_bytes(b"x")
    (tmp_path / f"{rid}.json").write_text(json.dumps({"duration_s": 8.0}))
    rj = tmp_path / f"{rid}.render.json"
    monkeypatch.setattr(R, "pick_bgm", lambda row, wav: ("", 0))
    monkeypatch.setattr(R, "final_mix_lock", lambda rid: contextlib.nullcontext())
    monkeypatch.setattr(R, "mix_log", lambda *a, **k: None)
    monkeypatch.setattr(HB, "build_lines", lambda *a, **k: [])
    monkeypatch.setattr(HB, "apply_visuals", lambda *a, **k: None)
    monkeypatch.setattr(HB, "mux_audio", lambda silent, mixed, out, **k: Path(out).write_bytes(b"x"))
    ids = {"v": ["ytal-soft-wind"]}

    def fake_mix(lines, series, wav, bgm, dur, spec, silence, out_wav, **k):
        if spec.get("sfx_source"):
            foley.write_sfx_used(out_wav, ids["v"])
        return out_wav
    monkeypatch.setattr(foley, "mix_long", fake_mix)
    row = {"id": rid, "series": "bud", "sound": {}, "sfx_source": "ytal"}
    rj.write_text(json.dumps({"ok": True}))
    assert R.remix_long(row, tmp_path)[0]
    assert json.loads(rj.read_text())["sfx_used"] == ["ytal-soft-wind"]
    ids["v"] = []                                                        # bật khoá mà rơi về tổng hợp -> không ghi []
    assert R.remix_long(row, tmp_path)[0] and "sfx_used" not in json.loads(rj.read_text())
    ids["v"] = ["ytal-soft-wind"]
    R.remix_long(row, tmp_path)
    off = {k: v for k, v in row.items() if k != "sfx_source"}           # gỡ khoá -> bỏ ghi công cũ dù sidecar còn
    assert R.remix_long(off, tmp_path)[0] and "sfx_used" not in json.loads(rj.read_text())


def test_gen_credit_survives_cache_cleanup(monkeypatch, tmp_path):
    fake, _ = _fake_gen("orch")
    monkeypatch.setattr(M, "_gen_mod", lambda: fake)
    monkeypatch.setattr(M, "LEDGER", tmp_path / "ledger.json")
    monkeypatch.setattr(M, "ROOT", tmp_path)
    pool = M.pool_for({"id": "L_bud_c", "series": "bud", "day": "2026-12-20", "bgm_source": "gen"}, tmp_path)
    assert M.ledger()["L_bud_c"]["engines"] == ["orch"] * M.GEN_TRACKS
    gone = tmp_path / "trash"
    (tmp_path / M.GEN_REL).rename(gone)                                 # dọn chunks_cache trước lúc đăng
    assert M.credit([Path(p).name for p in pool]) == M.GEN_CREDIT
    assert M.credit(["gen_bud_warm_synth_0123456789.wav"]) == M.GEN_CREDIT_SYNTH


def test_ambience_ledger_records_ytal_source(monkeypatch, tmp_path):
    monkeypatch.setattr(ha, "LEDGER", tmp_path / "amb.json")
    _put_bed(tmp_path, "ytal-small-stream-flowing")
    row = {"id": "L_bud_l", "series": "bud", "day": "2026-12-20", "sound": {},
           "ambience": [{"kind": "river"}, {"chapter": 1, "kind": "temple_bell_far"}]}
    ha.sound_spec(row)
    assert "CC0" in ha.ledger()["L_bud_l"]["sources"]["river"]["giay_phep"]           # không khoá: như cũ
    ha.sound_spec({**row, "sfx_source": "ytal"})
    src = ha.ledger()["L_bud_l"]["sources"]
    assert src["river"]["id"] == "ytal-small-stream-flowing" and "YouTube Audio Library" in src["river"]["giay_phep"]
    assert "CC0" not in src["river"]["giay_phep"] and "CC0" in src["temple_bell_far"]["giay_phep"]   # không bed -> tổng hợp


def test_pull_hint_names_right_group(capsys):
    assert ha.ytal_tile("night_insects", 1) is None and ha.ytal_tile("forest", 1) is None
    out = capsys.readouterr().out
    assert "pull --group 1" in out and "pull --group 6" in out                         # dế: nhóm 1; chim: nhóm 6


def test_ytal_silent_file_falls_back(tmp_path):
    p = tmp_path / "sfx_lib" / "ytal" / "ytal-soft-wind.wav"
    p.parent.mkdir(parents=True)
    sf.write(p, np.zeros((int(12 * SR), 2), dtype="float32"), SR)
    assert ha.ytal_tile("wind", 11) is None


def test_ytal_slice_streams_without_index_array():
    tl = np.arange(10, dtype="float32")[:, None].repeat(2, axis=1)
    s = ha.ytal_slice(tl, 7, 32)
    assert s[:, 0].tolist() == [i % 10 for i in range(7, 32)] and ha.ytal_slice(tl, 5, 5).shape == (0, 2)


def test_ytal_credit_lines_attribution_required(monkeypatch):
    lookup = ha._sfxlib()
    cat = {"items": [{"id": "x1", "title": "Bell", "source": "Lib", "attribution_required": True, "credit": "Bell by A (CC BY)"},
                     {"id": "x2", "title": "Wind", "source": "Lib", "attribution_required": False}]}
    monkeypatch.setattr(lookup, "load_catalog", lambda path=None: cat)
    assert ha.ytal_credit_lines(["x1", "x2"]) == ["Bell by A (CC BY)", ha.YTAL_COURTESY]


@NEED_FFMPEG
def test_mix_long_c_ytal_seed_sidecar_and_gen_pool(monkeypatch, tmp_path):
    import hf_sound
    _put_bed(tmp_path, "ytal-small-stream-flowing")
    seen = {}
    real_layer = ha.layer
    monkeypatch.setattr(ha, "layer", lambda *a, **k: seen.update(seed=k.get("seed")) or real_layer(*a, **k))
    real_bgm = hf_sound.build_bgm_layer
    monkeypatch.setattr(hf_sound, "build_bgm_layer", lambda *a, **k: seen.update(gen_pool=k.get("gen_pool")) or real_bgm(*a, **k))
    lines = [{"start": .5, "end": 2.5, "sentence_id": 1, "heading": True, "text": "a", "words": []},
             {"start": 4.5, "end": 6.5, "sentence_id": 2, "text": "b", "words": []}]
    spec = {**hf_sound.new_sound("bud"), "ambience": [{"kind": "river"}], "sfx_source": "ytal"}
    out = tmp_path / "c.wav"
    hf_sound.mix_long_c(lines, "bud", _voice(tmp_path), None, 8.0, spec, set(), out, seed=77, pool=["bgm/starry.mp3"])
    assert seen == {"seed": 77, "gen_pool": None}                                       # pool incompetech: luồng mood cũ
    assert json.loads(out.with_suffix(".sfx.json").read_text()) == ["ytal-small-stream-flowing"]
    gp = ["chunks_cache/bgm_gen/gen_bud_warm_synth_0123456789.wav"]
    monkeypatch.setattr(hf_sound, "build_bgm_layer", lambda *a, **k: seen.update(gen_pool=k.get("gen_pool")) or
                        (np.zeros((int(8.0 * SR), 2), dtype="float32"), []))
    hf_sound.mix_long_c(lines, "bud", _voice(tmp_path), None, 8.0, spec, set(), out, seed=77, pool=gp)
    assert seen["gen_pool"] == gp

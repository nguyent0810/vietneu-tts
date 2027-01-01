"""Khối "audio" của spec Short studio: bộ nhạc theo kênh, mốc tiếng động, khoảng lặng; trống trận trong hf_sfx."""
import numpy as np
import pytest

import hf_music
import hf_sfx
import studio

L = [{"start": 0.0, "end": 2.0, "text": "a b", "words": [{"w": "a", "t": 0.1}, {"w": "b", "t": 1.2}]},
     {"start": 2.0, "end": 4.0, "text": "c d", "words": [{"w": "c", "t": 2.1}, {"w": "d", "t": 3.0}]}]


def test_vsd_defaults_to_vsd_pool_and_other_channels_keep_theme():
    assert studio.audio_opts({"channel": "vsd"}, L)["pool"] == "vsd"
    assert studio.audio_opts({"channel": "fs"}, L)["pool"] is None
    assert studio.audio_opts({"channel": "vsd", "audio": {"pool": "fs"}}, L)["pool"] == "fs"


def test_cues_and_hush_resolve_anchors_to_seconds():
    a = studio.audio_opts({"channel": "vsd", "audio": {"cues": [{"at": [1, "d"], "sfx": "drum_roll", "gain": .9}],
                                                       "hush": [[[0, 0.5], [1, "d"]]]}}, L)
    assert a["cues"] == [(3.0, "drum_roll", .9)]
    assert a["hush"] == [(1.0, 3.0)]


def test_cue_delay_lands_inside_a_silence():
    a = studio.audio_opts({"audio": {"cues": [{"at": [0, 1], "sfx": "woodblock", "tre": 1.5}, {"at": [0, 1], "sfx": "drum"}]}}, L)
    assert [c[0] for c in a["cues"]] == [3.5, 2.0]


@pytest.mark.parametrize("tre", [-1, 5.1, "2", True, None, float("nan")])
def test_bad_cue_delay_fails_before_render(tre):
    with pytest.raises(SystemExit):
        studio.audio_opts({"audio": {"cues": [{"at": [0, 1], "sfx": "bell", "tre": tre}]}}, L)


@pytest.mark.parametrize("audio", [
    {"pool": "rock"},
    {"bgm": "bgm/asian_drums.mp3"},
    {"bgm": "khong_co.mp3"},
    {"bgm_gain": "to"},
    {"bgm_gain": -1},
    {"hush": [[[1, "d"], [0, 0.5]]]},
    {"hush": [[[1, "d"], [1, "d"]]]},
])
def test_bad_audio_block_fails_before_render(audio):
    with pytest.raises(SystemExit):
        studio.audio_opts({"channel": "vsd", "audio": audio}, L)


def test_null_fields_fall_back_to_defaults():
    a = studio.audio_opts({"channel": "vsd", "audio": {"pool": None, "cues": None, "hush": None, "bgm_gain": None}}, L)
    assert (a["pool"], a["cues"], a["hush"], a["bgm_gain"]) == ("vsd", [], [], None)


def test_pinned_bgm_must_exist_in_bgm_dir(monkeypatch, tmp_path):
    (tmp_path / "bgm").mkdir()
    (tmp_path / "bgm" / "asian_drums.mp3").write_bytes(b"x")
    monkeypatch.setattr(studio, "ROOT", tmp_path)
    assert studio.audio_opts({"channel": "vsd", "audio": {"bgm": "asian_drums.mp3", "bgm_gain": 0}}, L)["bgm_gain"] == 0.0


def test_short_pick_vsd_creates_ledger_dir(monkeypatch, tmp_path):
    (tmp_path / "bgm").mkdir()
    for f in hf_music.SHORT_POOL["vsd"]:
        (tmp_path / "bgm" / f).write_bytes(b"x")
    monkeypatch.setattr(hf_music, "short_bed", lambda name, series, root: root / "bgm" / name)
    bed, gain = hf_music.short_pick({"id": "vsd_x", "series": "vsd", "day": "2026-12-22", "slot": "11:00"}, tmp_path)
    assert (tmp_path / "output/cl_staging/vsd/bgm_shorts.json").exists()
    assert bed.startswith("bgm/") and gain == hf_music.SHORT_REF["vsd"][1]


def test_unknown_sfx_and_missing_word_fail_before_render():
    with pytest.raises(SystemExit):
        studio.audio_opts({"audio": {"cues": [{"at": 1.0, "sfx": "cannon"}]}}, L)
    with pytest.raises(SystemExit):
        studio.audio_opts({"audio": {"cues": [{"at": [0, "zzz"], "sfx": "drum"}]}}, L)


def test_vsd_pool_is_not_meditation_and_has_credits():
    assert "meditation_impromptu_01.mp3" not in hf_music.SHORT_POOL["vsd"]
    assert all(f in hf_music.TITLES for f in hf_music.SHORT_POOL["vsd"])
    assert hf_music.SHORT_REF["vsd"][0] in hf_music.SHORT_POOL["vsd"]


def test_drum_sounds_are_finite_and_audible():
    p = hf_sfx.Mix(3.0, 1).p
    for sig in (p.drum(), p.drum_roll()):
        assert np.isfinite(sig).all() and np.abs(sig).max() > .1
    assert len(p.drum_roll()) > len(p.drum())
    a, b = hf_sfx.Mix(3.0, 7).p, hf_sfx.Mix(3.0, 7).p      # cùng seed -> cùng mẫu (render tất định)
    assert np.array_equal(a.drum(), b.drum()) and np.array_equal(a.drum_roll(), b.drum_roll())


def test_cue_past_the_end_is_dropped_with_a_warning(tmp_path, capsys):
    studio.sfx_track(tmp_path / "s.wav", [], {"cues": [(1.0, "tick", .5), (2.5, "drum", .5)]}, 2.0)
    err = capsys.readouterr().err
    assert "'drum' ở giây 2.50" in err and "tick" not in err


def test_mix_audio_pins_bgm_applies_cues_and_hush(monkeypatch, tmp_path):
    import hyperframes_bridge as HB
    import hf_music as M
    calls = []
    monkeypatch.setattr(M, "short_bed", lambda name, series, root: root / "bgm" / name)
    monkeypatch.setattr(M, "short_pick", lambda *a, **k: pytest.fail("không được xoay bài khi đã ghim"))
    monkeypatch.setattr(studio, "ROOT", tmp_path)
    monkeypatch.setattr(studio.subprocess, "run", lambda cmd, **k: calls.append(cmd))
    monkeypatch.setattr(HB, "normalize_loudness", lambda *a, **k: None)
    put = []
    orig = hf_sfx.Mix.put
    monkeypatch.setattr(hf_sfx.Mix, "put", lambda self, t, sig, g=1.0, pan=0.0: (put.append(round(t, 2)), orig(self, t, sig, g, pan)))
    audio = {"pool": "vsd", "bgm": "asian_drums.mp3", "bgm_gain": 0.0, "cues": [(1.0, "drum", .7), (9.0, "drum_roll", .8)], "hush": [(2.0, 3.0)]}
    bgm, gain = studio.mix_audio(tmp_path, tmp_path / "s.mp4", tmp_path / "v.wav", [(0.5, "whoosh", .3)], {"bgm": "bud"}, 4.0,
                                 tmp_path / "o.mp4", "vsd_x", audio)
    assert bgm == "bgm/asian_drums.mp3" and gain == 0.0
    assert put == [0.5, 1.0]
    fc = calls[0][calls[0].index("-filter_complex") + 1]
    assert "volume=0.0,volume=enable='between(t,2.000,3.000)':volume=0" in fc


def test_mix_audio_without_audio_block_keeps_theme_pool(monkeypatch, tmp_path):
    import hyperframes_bridge as HB
    import hf_music as M
    seen = {}
    monkeypatch.setattr(M, "short_pick", lambda row, root: (seen.update(row), ("bgm/x.mp3", .33))[1])
    monkeypatch.setattr(studio.subprocess, "run", lambda cmd, **k: None)
    monkeypatch.setattr(HB, "normalize_loudness", lambda *a, **k: None)
    studio.mix_audio(tmp_path, tmp_path / "s.mp4", tmp_path / "v.wav", [], {"bgm": "bud"}, 2.0, tmp_path / "o.mp4", "bud_x")
    assert seen["series"] == "bud"


# ---------------- bài phát lặp (audio.loop_bed) ----------------
def _tone(path, f, dur, sr=48000, vol=.2):
    import wave
    t = np.arange(int(dur * sr)) / sr
    x = (np.sin(2 * np.pi * f * t) * vol * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes(np.repeat(x, 2).tobytes())


def _run_mix(tmp_path, monkeypatch, audio, dur=4.0, events=()):
    """Chạy mix_audio thật với nhạc, lời và video giả; trả (lệnh trộn, mẫu tiếng trước chuẩn âm lượng)."""
    import shutil
    import subprocess

    import hf_music as M
    import hyperframes_bridge as HB
    (tmp_path / "bgm").mkdir(exist_ok=True)
    if not (tmp_path / "s.mp4").exists():
        _tone(tmp_path / "bgm" / "n.wav", 220.3, 9.7)
        _tone(tmp_path / "v.wav", 500, 2)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=64x64:r=30:d=5", str(tmp_path / "s.mp4")], check=True)
    monkeypatch.setattr(studio, "ROOT", tmp_path)
    monkeypatch.setattr(M, "short_pick", lambda row, root: ("bgm/n.wav", .5))
    real, cmds, got = subprocess.run, [], []
    monkeypatch.setattr(studio.subprocess, "run", lambda c, **k: (cmds.append(c), real(c, **k))[1])
    monkeypatch.setattr(HB, "normalize_loudness", lambda a, b, *x, **k: (got.append(np.frombuffer(real(["ffmpeg", "-v", "error", "-i", str(a), "-f", "f32le", "-"], capture_output=True).stdout, "<f4").reshape(-1, 2)), shutil.copy(a, b)))
    studio.mix_audio(tmp_path, tmp_path / "s.mp4", tmp_path / "v.wav", list(events), {"bgm": "bud"}, dur, tmp_path / "o.mp4", "x", audio)
    monkeypatch.undo()
    return next(c for c in cmds if "-filter_complex" in c), got[0]


needs_ffmpeg = pytest.mark.skipif(not __import__("shutil").which("ffmpeg"), reason="máy không có ffmpeg")


@needs_ffmpeg
def test_default_mix_is_sample_identical_to_the_old_command(monkeypatch, tmp_path):
    """FS/BUD/VSD thường: đúng lệnh cũ, đúng từng mẫu. Lệnh cũ chép nguyên ở đây làm mốc."""
    import subprocess
    dur = 4.0
    cmd, x = _run_mix(tmp_path, monkeypatch, {"pool": "bud"}, dur, [(0.0, "bell", .6), (3.5, "gong", .5)])
    out = cmd[-1]
    old = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_path / "s.mp4"), "-i", str(tmp_path / "v.wav"), "-stream_loop", "-1", "-i", str(tmp_path / "bgm/n.wav"), "-i", str(tmp_path / "sfx.wav"),
           "-filter_complex", f"[1:a]apad[v];[2:a]volume=0.4,afade=t=out:st={dur - 1.2}:d=1.2[m];[v][m][3:a]amix=inputs=3:duration=first:normalize=0[a]",
           "-map", "[a]", "-t", str(dur), "-c:a", "pcm_f32le", "-ar", "48000", "-ac", "2", out]
    assert cmd == old
    mix = hf_sfx.Mix(dur, 11)
    mix.put(0.0, mix.p.bell(), .6)
    mix.put(3.5, mix.p.gong(), .5)
    mix.write(tmp_path / "cu.wav", dur)
    assert (tmp_path / "cu.wav").read_bytes() == (tmp_path / "sfx.wav").read_bytes()
    raw = subprocess.run([*old[:-1], "-f", "f32le", "-"], capture_output=True, check=True).stdout
    assert np.array_equal(np.frombuffer(raw, "<f4").reshape(-1, 2), x)


@needs_ffmpeg
def test_loop_bed_has_no_fade_and_joins_its_own_start(monkeypatch, tmp_path):
    _, plain = _run_mix(tmp_path, monkeypatch, {"pool": "bud"})
    cmd, x = _run_mix(tmp_path, monkeypatch, {"pool": "bud", "loop_bed": True})
    assert "afade" not in cmd[cmd.index("-filter_complex") + 1] and len(x) == len(plain) == 4 * 48000
    rms = lambda a: float(np.sqrt((a ** 2).mean()))  # noqa: E731
    assert rms(plain[-4800:]) < .1 * rms(x[-4800:])                       # bản cũ tắt dần, bản lặp thì không
    twice, step = np.concatenate([x, x]), np.abs(np.diff(x[96000:-10], axis=0)).max()     # sau 2 giây chỉ còn nhạc
    # tới đúng mẫu 0 của lượt sau (từ mẫu 1 là lời đọc giả bắt đầu kêu)
    assert np.abs(np.diff(twice[len(x) - 2:len(x) + 1], axis=0)).max() < 4 * step
    assert .6 < rms(x[96000:120000]) / rms(x[-24000:]) < 1.6


def test_sfx_tail_wraps_to_the_start():
    m = hf_sfx.Mix(2 + studio.LOOP_RING, 1)
    m.put(1.9, np.ones(hf_sfx.SR), 1.0)
    studio.wrap_ring(m, 2.0)
    k = int(.9 * hf_sfx.SR)
    assert m.bus[k - 100, 0] == 1 and m.bus[k + 100, 0] == 0 and not m.bus[2 * hf_sfx.SR:].any()

"""build_bud_clip_scene: cổng clip dọc (không gọi ffmpeg, không mạng)."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_bud_clip_scene", ROOT / "builders" / "short" / "build_bud_clip_scene.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)


def test_landscape_refused_without_allow_crop(tmp_path):
    info = {"w": 1920, "h": 1080, "dur": 8.0}
    with pytest.raises(SystemExit, match="NGANG"):
        S.video_only(tmp_path / "clip.mp4", info, 13.0, tmp_path / "o.mp4", allow_crop=False)


def test_landscape_with_allow_crop_reaches_ffmpeg(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(S, "run", lambda cmd: seen.append(cmd))
    hold = S.video_only(tmp_path / "clip.mp4", {"w": 1920, "h": 1080, "dur": 8.0}, 13.0, tmp_path / "o.mp4", allow_crop=True)
    assert seen and hold == pytest.approx(13.0 - (5.0 + S.SLOW_TAIL * S.SLOW_FACTOR))


def test_portrait_passes_check(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "run", lambda cmd: None)
    S.video_only(tmp_path / "c.mp4", {"w": 720, "h": 1280, "dur": 8.0}, 13.0, tmp_path / "o.mp4", allow_crop=False)


def test_pick_music_unknown_name_exits():
    with pytest.raises(SystemExit):
        S.pick_music("bud", "khong_co.mp3", "k")


def test_short_clip_builds_single_slowed_chain(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(S, "run", lambda cmd: seen.append(cmd))
    hold = S.video_only(tmp_path / "c.mp4", {"w": 720, "h": 1280, "dur": 2.0}, 13.0, tmp_path / "o.mp4", allow_crop=False)
    fc = seen[0][seen[0].index("-filter_complex") + 1]
    assert "concat" not in fc and "split" not in fc and f"setpts=(PTS-STARTPTS)*{S.SLOW_FACTOR}" in fc
    assert hold == pytest.approx(13.0 - 2.0 * S.SLOW_FACTOR)
    assert "trim=0:-" not in fc


def test_clip_option_with_missing_work_dir(tmp_path, monkeypatch):
    clip = tmp_path / "ext.mp4"
    clip.write_bytes(b"x")
    monkeypatch.setattr(S, "probe", lambda p: {"w": 720, "h": 1280, "dur": 8.0} if p == clip else {"w": 1080, "h": 1920, "dur": 13.0})
    monkeypatch.setattr(S, "video_only", lambda c, i, sec, out, ac: out.write_bytes(b"v") or 0.0)
    monkeypatch.setattr(S, "pick_music", lambda *a, **k: tmp_path / "m.mp3")
    monkeypatch.setattr(S, "mix", lambda v, m, s, out: {"lufs": -15.0, "true_peak_db": -1.5, "lra": 1.0})
    monkeypatch.setattr(S, "contact_sheet", lambda *a, **k: None)
    work = tmp_path / "nowork"
    rep = S.build_one("s1", work, {}, clip, 13.0, "bud", None, False)
    assert rep["id"] == "s1" and (work / "s1" / "report.json").exists()


def test_loudness_target_matches_upload_gate():
    import importlib.util
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("short_loudness", root / "tools" / "publish" / "short_loudness.py")
    sl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sl)
    assert S.TARGET_LUFS == sl.TARGET and S.MAX_DEV == sl.MAX_DEV

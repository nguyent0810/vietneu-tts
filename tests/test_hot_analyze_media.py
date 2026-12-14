"""tools/hot_analyze audio.py / edit.py / thumb.py / vision.py: stderr ffmpeg mẫu + ảnh/video/tiếng TỰ SINH trong test.
Thiếu ffmpeg / tesseract / opencv thì bỏ qua phần cần chúng (CI không bắt buộc có)."""
import shutil
import subprocess
import wave

import numpy as np
import pytest

from tools.hot_analyze import audio as A
from tools.hot_analyze import edit as E
from tools.hot_analyze import thumb as T
from tools.hot_analyze import vision as V
from tools.hot_analyze.common import optional_import

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="không có ffmpeg")

EBUR = """[Parsed_silencedetect_0 @ 0x1] silence_start: 0
[Parsed_silencedetect_0 @ 0x1] silence_end: 0.510839 | silence_duration: 0.510839
[Parsed_silencedetect_0 @ 0x1] silence_start: 2.02
[Parsed_silencedetect_0 @ 0x1] silence_end: 2.507755 | silence_duration: 0.487
[Parsed_silencedetect_0 @ 0x1] silence_start: 5.0
[Parsed_silencedetect_0 @ 0x1] silence_end: 5.2 | silence_duration: 0.2
[Parsed_silencedetect_0 @ 0x1] silence_start: 9.5
[Parsed_ebur128_1 @ 0x2] t: 1.0 TARGET:-23 LUFS M: -20.0 S:-120.7 I: -19.0 LUFS LRA: 0.0 LU
[Parsed_ebur128_1 @ 0x2] Summary:

  Integrated loudness:
    I:         -14.2 LUFS
    Threshold: -24.5 LUFS

  Loudness range:
    LRA:         5.3 LU
    Threshold: -34.6 LUFS

  True peak:
    Peak:       -0.5 dBFS
"""


def test_parse_ebur128_summary_only():
    assert A.parse_ebur128(EBUR) == {"I": -14.2, "LRA": 5.3, "true_peak": -0.5}
    assert A.parse_ebur128("no summary") == {"I": None, "LRA": None, "true_peak": None}


def test_silences_first_voice_pauses():
    sil = A.parse_silences(EBUR)
    assert sil[0] == (0.0, 0.510839) and sil[-1] == (9.5, None)
    fv = A.first_voice(sil)
    assert fv == 0.510839
    assert A.pauses(sil, fv, 10.0) == 1               # 2.02-2.51 (>0,3); 5.0-5.2 ngắn; 9.5-hết chạm cuối
    assert A.first_voice([(0.5, 1.0)]) == 0.0
    assert A.first_voice([(0.0, None)]) is None and A.pauses([(0.0, None)], None, 3) is None
    assert abs(A.silent_total(sil, 10.0) - (0.510839 + 0.487755 + 0.2 + 0.5)) < 1e-6


def test_music_bed_detects_bgm_and_silence():
    db = np.full(200, -20.0)                          # 10 s @ 50 ms
    segs = [{"start": 1.0, "end": 4.0}, {"start": 6.0, "end": 9.0}]
    db_music = db.copy()
    t = (np.arange(200) + 0.5) * 0.05
    gap = (t < 0.75) | ((t > 4.25) & (t < 5.75)) | (t > 9.25)
    db_music[gap] = -38.0
    r = A.music_bed(db_music, segs)
    assert r["bgm_present"] is True and r["music_under_voice_db"] == -18.0 and r["bgm_confidence"] == "vừa"
    db_quiet = db.copy()
    db_quiet[gap] = -90.0
    r = A.music_bed(db_quiet, segs)
    assert r["bgm_present"] is False and r["music_under_voice_db"] is None and r["reason"]
    r = A.music_bed(db, [{"start": 0.0, "end": 10.0}])
    assert r["bgm_present"] is None and "liền" in r["reason"]


def test_onsets_numpy_on_clicks():
    sr = 16000
    y = np.zeros(sr * 4, np.float32)
    for s in (0.5, 1.5, 2.5, 3.5):
        i = int(s * sr)
        y[i: i + 200] = np.hanning(200) * 0.9
    on = A.onset_times_numpy(y, sr)
    assert len(on) == 4 and all(abs(a - b) < 0.05 for a, b in zip(on, (0.5, 1.5, 2.5, 3.5)))


def test_read_wav_and_frame_db(tmp_path):
    p = tmp_path / "a.wav"
    sr = 16000
    y = (0.5 * np.sin(2 * np.pi * 440 * np.arange(sr) / sr) * 32767).astype("<i2")
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(y.tobytes())
    yy, s2 = A.read_wav(str(p))
    assert s2 == sr and len(yy) == sr
    db = A.frame_db(yy, sr)
    assert len(db) == 20 and abs(float(np.median(db)) - (-9.03)) < 0.2   # sin biên 0,5 -> RMS -9 dBFS


def test_audio_without_media_is_null():
    d = A.analyze(None, None, 30.0, None)
    assert d["values"]["lufs_integrated"] is None and d["null_reasons"]["lufs_integrated"]


# ---------------- edit ----------------
def test_detect_cuts_synthetic_frames():
    rng = np.random.default_rng(0)
    scenes = [rng.integers(0, 60, (144, 144)), rng.integers(100, 160, (144, 144)), rng.integers(190, 255, (144, 144))]
    frames = []
    for s in scenes:                                    # mỗi cảnh 1 s @15 fps, rung nhẹ (giả chuyển động)
        for k in range(15):
            frames.append(np.clip(np.roll(s, k, axis=1) + rng.integers(-3, 4, s.shape), 0, 255).astype(np.uint8))
    hd, md = E.frame_diffs(np.stack(frames))
    cuts = E.detect_cuts(hd, md)
    assert cuts == [1.0, 2.0]
    assert E.cuts_per_10s(cuts, 0, 3) == pytest.approx(20 / 3)
    assert E.cuts_per_10s(cuts, 0, 0.5) is None
    assert E.motion_intensity(md, cuts) > 0


def test_fade_is_not_a_cut():
    a = np.full((144, 144), 30, np.uint8)
    b = np.full((144, 144), 220, np.uint8)
    frames = [((1 - k / 29) * a + (k / 29) * b).astype(np.uint8) for k in range(30)]   # mờ dần 2 s
    hd, md = E.frame_diffs(np.stack(frames))
    assert E.detect_cuts(hd, md) == []


def test_textured_crossfade_is_not_a_cut():
    rng = np.random.default_rng(1)
    a = rng.integers(0, 120, (144, 144)).astype(np.float64)
    b = rng.integers(120, 255, (144, 144)).astype(np.float64)
    fade = [((1 - k / 14) * a + (k / 14) * b).astype(np.uint8) for k in range(15)]   # crossfade 1 s
    frames = [fade[0]] * 15 + fade + [fade[-1]] * 15
    hd, md = E.frame_diffs(np.stack(frames))
    assert E.detect_cuts(hd, md) == []


def test_aspect_and_rate():
    assert E.aspect_label(1080, 1920) == "9:16" and E.aspect_label(1280, 720) == "16:9"
    assert E.parse_rate("30000/1001") == pytest.approx(29.97, abs=0.01) and E.parse_rate("0/0") is None


@pytest.fixture(scope="module")
def syn_video(tmp_path_factory):
    if not HAS_FFMPEG:
        pytest.skip("không có ffmpeg")
    d = tmp_path_factory.mktemp("syn")
    out = d / "v.mp4"
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "lavfi", "-i", "color=c=red:s=180x320:r=30:d=2",
           "-f", "lavfi", "-i", "color=c=blue:s=180x320:r=30:d=2",
           "-f", "lavfi", "-i", "testsrc2=s=180x320:r=30:d=2",
           "-f", "lavfi", "-i", "sine=f=330:d=6",
           "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0,format=yuv420p[v];"
                              "[3:a]volume='if(lt(t,1),0,1)':eval=frame[a]",
           "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-c:a", "aac", str(out)]
    if subprocess.run(cmd).returncode != 0:
        pytest.skip("ffmpeg không dựng được video thử (thiếu libx264?)")
    return out


@needs_ffmpeg
def test_edit_analyze_on_generated_video(syn_video, tmp_path):
    d = E.analyze(str(syn_video), 6.0, work=tmp_path)
    v = d["values"]
    assert v["aspect"] == "9:16" and v["fps"] == pytest.approx(30)
    assert v["cuts"] == 2 and v["avg_shot_s"] == pytest.approx(2.0, abs=0.1)
    assert v["first_frame_motion"] is False             # khung đầu màu đỏ đứng yên
    assert v["saturation_mean"] > 0.3
    assert not list(tmp_path.glob("frames_*"))          # khung mẫu đã xoá


@needs_ffmpeg
def test_audio_analyze_on_generated_video(syn_video, tmp_path):
    from tools.hot_analyze.fetch import extract_wav
    wav = tmp_path / "a.wav"
    assert extract_wav(str(syn_video), wav, 6.0)
    d = A.analyze(str(syn_video), str(wav), 6.0, [{"start": 1.0, "end": 6.0, "text": "x"}])
    v = d["values"]
    assert v["first_voice_s_mix"] == pytest.approx(1.0, abs=0.1)
    assert v["first_voice_s_transcript"] == 1.0
    assert v["lufs_integrated"] is not None and v["true_peak_dbfs"] is not None
    assert v["pauses_gt_0_3"] == 0


# ---------------- thumb / vision ----------------
def test_kmeans_and_center_share():
    img = np.zeros((90, 160, 3), np.uint8)
    img[:, :80] = (255, 0, 0)
    img[:, 80:] = (0, 0, 255)
    cols = V.kmeans_colors(img, 3)
    assert {c["hex"] for c in cols[:2]} == {"#ff0000", "#0000ff"} and abs(cols[0]["share"] - 0.5) < 0.05
    blank = np.zeros((90, 160, 3), np.uint8)
    assert V.center_edge_share(blank) is None
    box = blank.copy()
    box[30:60, 60:100] = 255
    assert V.center_edge_share(box) > 0.9
    assert V.boxes_area_share([(0, 0, 10, 10), (5, 5, 10, 10)], 20, 20) == pytest.approx(175 / 400)


def test_legible_matches():
    assert T.legible_matches(["BÍ", "MẬT", "2027"], ["bí", "2027", "rác"]) == 2
    assert T.legible_matches(["A", "A"], ["a"]) == 1


def test_thumb_missing_file_is_null():
    d = T.analyze(None)
    assert d["values"]["brightness"] is None and d["null_reasons"]["ocr_word_count"] == "không có thumbnail"


@pytest.mark.skipif(optional_import("PIL.Image") is None, reason="không có Pillow")
def test_thumb_basic_stats(tmp_path):
    pil = optional_import("PIL.Image")
    img = np.zeros((720, 1280, 3), np.uint8)
    img[:] = (200, 30, 30)
    p = tmp_path / "t.png"
    pil.fromarray(img).save(p)
    d = T.analyze(str(p), small_out=tmp_path / "s.png")
    v = d["values"]
    assert v["width"] == 1280 and v["warmth"] > 0.5 and v["dominant_colors"][0]["hex"] == "#c81e1e"
    if v["ocr_word_count"] is not None:                 # có tesseract: ảnh phẳng không có chữ
        assert v["ocr_word_count"] == 0 and v["legibility_168"] is None
    else:
        assert d["null_reasons"]["ocr_word_count"]


# ---------------- sửa sau review ----------------
def test_kmeans_on_noisy_multicolour_image():
    rng = np.random.default_rng(7)
    img = rng.integers(0, 256, (120, 200, 3), dtype=np.uint8)     # 24 000 điểm ảnh, gần như mọi màu khác nhau
    for seed in range(5):
        cols = V.kmeans_colors(img, 3, seed=seed)
        assert len(cols) == 3 and abs(sum(c["share"] for c in cols) - 1) < 0.01


def test_silent_total_clamped():
    assert A.silent_total([(0.0, 6.04)], 6.0) == 6.0              # silence_end vượt nhẹ -t 6.0
    assert A.silent_total([(5.0, 7.0), (7.5, None)], 6.0) == 1.0


def test_audio_unknown_window_is_null():
    d = A.analyze("x.mp4", None, None, None)
    assert d["values"]["lufs_integrated"] is None and "độ dài" in d["null_reasons"]["lufs_integrated"]


@needs_ffmpeg
def test_speech_share_in_unit_range(syn_video):
    d = A.analyze(str(syn_video), None, 6.0, None)
    assert 0.0 <= d["values"]["speech_share_mix"] <= 1.0


@needs_ffmpeg
def test_edit_keeps_cut_metrics_when_frames_unreadable(syn_video, tmp_path, monkeypatch):
    def boom(path):
        raise V.Unavailable("thiếu cả opencv lẫn Pillow để đọc ảnh")
    monkeypatch.setattr(V, "load_rgb", boom)
    d = E.analyze(str(syn_video), 6.0, work=tmp_path)
    assert d["values"]["cuts"] == 2 and d["values"]["fps"] == pytest.approx(30)
    assert d["values"]["text_frame_share_60s"] is None and "opencv" in d["null_reasons"]["text_frame_share_60s"]


@needs_ffmpeg
def test_edit_unknown_window_uses_ffprobe_duration(syn_video, tmp_path):
    assert E.analyze(str(syn_video), None, work=tmp_path)["values"]["cuts"] == 2


@pytest.mark.parametrize("dur,rot,exp_dur,exp_wh", [
    ("N/A", "-90.0", None, (1080, 1920)),
    ("12.5", None, 12.5, (1920, 1080)),
    (None, "abc", None, (1920, 1080)),
    ("nan", "90", None, (1080, 1920)),
])
def test_probe_tolerates_bad_duration_and_rotation(monkeypatch, dur, rot, exp_dur, exp_wh):
    """ffprobe WebM/MKV hay trả duration "N/A", rotation "-90.0" -> không được crash cả video."""
    import json as _json
    st = {"width": 1920, "height": 1080, "avg_frame_rate": "30/1", "side_data_list": [{"rotation": rot}]}
    out = _json.dumps({"streams": [st], "format": {"duration": dur}})
    monkeypatch.setattr(E, "run_cmd", lambda *a, **k: (0, out, ""))
    p = E.probe("x.webm")
    assert p["duration"] == exp_dur and (p["width"], p["height"]) == exp_wh and p["fps"] == 30.0


def test_first_voice_silent_to_eof_is_none():
    """ffmpeg mới in silence_end ở EOF: lặng cả đoạn phải là None, không phải 6.0."""
    assert A.first_voice([(0.0, 6.0)], duration=6.0) is None
    assert A.first_voice([(0.0, 6.04)], duration=6.0) is None
    assert A.first_voice([(0.0, 1.2)], duration=6.0) == 1.2
    assert A.first_voice([(0.5, 1.0)], duration=6.0) == 0.0


def test_sample_frames_first_frame_is_t0(tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("không có ffmpeg")
    vid = tmp_path / "v.mp4"
    # 0–1 s đen, 1–4 s trắng: khung mẫu đầu phải là đen (t = 0), không phải khung ~1 s
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=64x64:d=1:r=10", "-f", "lavfi",
                    "-i", "color=white:s=64x64:d=3:r=10", "-filter_complex", "[0][1]concat=n=2:v=1", "-y", str(vid)],
                   check=True)
    frames = E.sample_frames(str(vid), 4.0, tmp_path / "f")
    assert frames
    from PIL import Image
    assert np.asarray(Image.open(frames[0]).convert("L")).mean() < 60

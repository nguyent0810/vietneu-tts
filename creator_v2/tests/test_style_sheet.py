"""style_sheet (GH #727): đọc số đo ffmpeg + nhịp cắt, không cần video."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import style_sheet as ss  # noqa: E402


def test_parse_scene_times():
    err = "n:0 pts:100 pts_time:1.5 x\nn:1 pts:200 pts_time:4.25 y\nnoise"
    assert ss.parse_scene_times(err) == [1.5, 4.25]
    assert ss.parse_scene_times("") == []


def test_cadence_segments_and_stats():
    c = ss.cadence([2.0, 5.0, 6.0], 10.0)
    assert c["cuts"] == 3
    assert c["segments"] == [2.0, 3.0, 1.0, 4.0]
    assert c["mean_s"] == 2.5 and c["median_s"] == 2.5
    assert c["min_s"] == 1.0 and c["max_s"] == 4.0
    assert c["cuts_per_10s"] == 3.0


def test_cadence_ignores_out_of_range_and_empty():
    assert ss.cadence([0.0, 12.0], 10.0)["cuts"] == 0
    assert ss.cadence([], 0)["segments"] == []


def test_parse_ebur128_summary():
    err = "noise\n  Summary:\n\n  Integrated loudness:\n    I:         -14.1 LUFS\n    Threshold: -24.1 LUFS\n\n  Loudness range:\n    LRA:         2.8 LU\n\n  True peak:\n    Peak:       -1.5 dBFS\n"
    assert ss.parse_ebur128(err) == {"lufs": -14.1, "lra": 2.8, "true_peak_db": -1.5}


def test_parse_silences_pairs_and_drops_open():
    err = ("silence_start: 1.0\nsilence_end: 2.5 | silence_duration: 1.5\n"
           "silence_start: 8.0\n")
    assert ss.parse_silences(err) == [{"start": 1.0, "end": 2.5, "dur": 1.5}]


def test_parse_astats_trough_typo_and_music_guess():
    err = "x\nOverall\n RMS level dB: -17.0\n RMS through dB: -53.4\n"
    trough, mean = ss.parse_astats(err)
    assert (trough, mean) == (-53.4, -17.0)
    assert ss.music_guess([], trough, mean)["present"] is True
    assert ss.music_guess([{"start": 1, "end": 2, "dur": 1}], trough, mean)["present"] is False
    assert ss.music_guess([], None, None)["present"] is None
    # ffmpeg mới in đúng chính tả "trough" (#734)
    assert ss.parse_astats("Overall\n RMS level dB: -17.0\n RMS trough dB: -53.4\n") == (-53.4, -17.0)

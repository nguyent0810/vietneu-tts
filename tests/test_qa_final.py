"""QA kỹ thuật sau render (tools/long/qa_final.py): tách black/silence/loudness từ stderr ffmpeg."""
import shutil
import subprocess
from pathlib import Path

import pytest

from tools.long import qa_final as Q

STDERR = """Input #0, mov,mp4,m4a,3gp,3g2,mj2, from 'L_x.mp4':
  Duration: 00:30:05.20, start: 0.000000, bitrate: 2000 kb/s
[Parsed_silencedetect_0 @ 0x1] silence_start: 120.5
[Parsed_silencedetect_0 @ 0x1] silence_end: 123.0 | silence_duration: 2.5
[Parsed_silencedetect_0 @ 0x1] silence_start: 600
[Parsed_silencedetect_0 @ 0x1] silence_end: 603.5 | silence_duration: 3.5
[Parsed_ebur128_1 @ 0x2] Summary:

  Integrated loudness:
    I:         -16.4 LUFS
    Threshold: -26.4 LUFS

  Loudness range:
    LRA:         6.0 LU
[Parsed_blackdetect_0 @ 0x3] black_start:435.3 black_end:438.2 black_duration:2.9
[Parsed_silencedetect_0 @ 0x1] silence_start: 1803.7
"""


def test_parse_black_silence_lufs():
    rep = Q.parse(STDERR)
    assert rep["duration"] == pytest.approx(1805.2)
    assert rep["black"] == [{"start": 435.3, "end": 438.2, "dur": 2.9}]
    # lặng cuối không có silence_end: kéo tới hết file, tối thiểu SILENCE_D (silencedetect chỉ in start khi đã lặng đủ d)
    assert [s["dur"] for s in rep["silence"]] == [2.5, 3.5, pytest.approx(2.0)]
    assert rep["lufs"] == -16.4


def test_issues_thuong_va_dem():
    rep = Q.parse(STDERR)
    bad = Q.issues(rep, night=False, target=-16.0)
    assert any(x.startswith("ĐEN 435.3") for x in bad)
    assert sum(x.startswith("LẶNG") for x in bad) == 2          # 2.5 s và 3.5 s > 2 s; lặng mép cuối 1.5 s bỏ qua
    assert not any(x.startswith("ĐỘ_TO") for x in bad)
    night = Q.issues(rep, night=True, target=-16.0)
    assert not any(x.startswith("LẶNG") for x in night)          # tập đêm cho phép tới 4 s


def test_issues_do_to_lech():
    rep = {"black": [], "silence": [], "lufs": -19.0, "duration": 60.0}
    assert Q.issues(rep, target=-16.0) == ["ĐỘ_TO -19.0 LUFS lệch mục tiêu -16 ±1.5"]
    assert Q.issues({**rep, "lufs": -15.0}, target=-16.0) == []
    assert Q.issues({**rep, "lufs": None}, target=-16.0)[0].startswith("ĐỘ_TO: không đo được")


def test_loud_target_tu_bridge():
    assert Q.loud_target() == -16.0


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="không có ffmpeg")
def test_main_tren_video_that(tmp_path, capsys):
    mp4 = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=64x36:d=4:r=10",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "4", "-pix_fmt", "yuv420p", "-shortest",
                    str(mp4)], check=True)
    assert Q.main([str(mp4)]) == 1
    out = capsys.readouterr().out
    assert "QA kỹ thuật LỖI" in out and "ĐEN" in out and "LẶNG" in out
    assert Q.main([str(tmp_path / "khong_co.mp4")]) == 2
    out = capsys.readouterr().out
    assert f"thiếu {tmp_path / 'khong_co.mp4'}\n" == out   # không ghép nhầm thành .mp4.mp4


def test_parse_ky_phap_khoa_hoc_va_clamp():
    err = ("[b] black_start:3.33333e-05 black_end:2.5 black_duration:2.49997\n"
           "[s] silence_start: 1.5e-05\n[s] silence_end: 3 | silence_duration: 2.999985\n"
           "[s] silence_start: 10.2\n")
    rep = Q.parse(err, duration=10.0)   # audio dài hơn header Duration
    assert rep["black"] == [{"start": pytest.approx(3.33333e-05), "end": 2.5, "dur": pytest.approx(2.49997)}]
    assert rep["silence"][0]["start"] == pytest.approx(0.0, abs=1e-4)
    assert rep["silence"][1]["dur"] == pytest.approx(Q.SILENCE_D) and rep["silence"][1]["dur"] > 0


@pytest.mark.parametrize("night,dur,bad", [(False, 2.0, False), (False, 2.01, True),
                                           (True, 4.0, False), (True, 4.01, True)])
def test_bien_lang_2s_va_4s(night, dur, bad):
    rep = {"black": [], "silence": [{"start": 100.0, "end": 100.0 + dur, "dur": dur}], "lufs": -16.0, "duration": 600.0}
    assert bool(Q.issues(rep, night=night, target=-16.0)) is bad


def test_main_theo_render_id_ghi_json_va_nhan_tap_dem(tmp_path, monkeypatch, capsys):
    import json
    import unicodedata
    from tools.long import qa_gate as QG
    data = tmp_path / "long"
    (data / "out").mkdir(parents=True)
    monkeypatch.setattr(Q, "DATA", data)
    monkeypatch.setattr(QG, "DATA", data)
    (data / "out/L_bw_dem.mp4").write_bytes(b"x")
    (data / "plan_L_bw_dem.json").write_text(json.dumps([{"id": "L_bw_dem", "series": "bud", "title": unicodedata.normalize(
        "NFD", "Đêm nghe lời Phật dạy")}], ensure_ascii=False), encoding="utf-8")
    stderr = ("  Duration: 00:10:00.00, start: 0\n[s] silence_start: 100\n[s] silence_end: 103.5 | silence_duration: 3.5\n"
              "  Integrated loudness:\n    I:         -16.2 LUFS\n")
    monkeypatch.setattr(Q, "run_ffmpeg", lambda mp4: stderr)
    assert Q.main(["L_bw_dem"]) == 0   # tập đêm: lặng 3,5 s được phép
    rep = json.loads((data / "out/L_bw_dem.qa_final.json").read_text(encoding="utf-8"))
    assert rep["night"] is True and rep["status"] == "pass" and rep["lufs"] == -16.2
    assert "tập đêm" in capsys.readouterr().out
    (data / "plan_L_bw_dem.json").write_text(json.dumps([{"id": "L_bw_dem", "series": "bud", "title": "Chuyện thường"}]),
                                             encoding="utf-8")
    assert Q.main(["L_bw_dem"]) == 1   # tập thường: 3,5 s > 2 s
    rep = json.loads((data / "out/L_bw_dem.qa_final.json").read_text(encoding="utf-8"))
    assert rep["status"] == "fail" and rep["issues"] == ["LẶNG 100.0-103.5s (3.5s > 2s)"]

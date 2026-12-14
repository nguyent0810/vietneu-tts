"""tools/ops/short_opening_measure.py: hàm thuần trên chuỗi stderr ffmpeg mẫu (không chạy ffmpeg thật)."""
from datetime import date

from tools.ops import short_opening_measure as M

STDERR = """Input #0, mov,mp4,m4a,3gp,3g2,mj2, from 'x.mp4':
  Duration: 00:00:10.00, start: 0.000000, bitrate: 3937 kb/s
  Stream #0:0[0x1](und): Video: h264 (High) (avc1 / 0x31637661), yuv420p(tv, bt709, progressive), 1080x1920 [SAR 1:1 DAR 9:16], 30 fps
  Stream #0:1[0x2](und): Audio: aac (LC) (mp4a / 0x6134706D), 48000 Hz, stereo, fltp, 193 kb/s (default)
[Parsed_silencedetect_0 @ 0x1] silence_start: 0
[Parsed_silencedetect_0 @ 0x1] silence_end: 0.450646 | silence_duration: 0.450646
[Parsed_showinfo_2 @ 0x2] n:   0 pts:    512 pts_time:0.0333333 duration:512
[Parsed_silencedetect_0 @ 0x1] silence_start: 1.208104
[Parsed_silencedetect_0 @ 0x1] silence_end: 1.472146 | silence_duration: 0.264042
[Parsed_showinfo_2 @ 0x2] n:   1 pts:  68096 pts_time:4.433333 duration:512
[Parsed_silencedetect_0 @ 0x1] silence_start: 2.875125
[Parsed_silencedetect_0 @ 0x1] silence_end: 3.19175 | silence_duration: 0.316625
[Parsed_silencedetect_0 @ 0x1] silence_start: 6.509771
[Parsed_silencedetect_0 @ 0x1] silence_end: 7.077333 | silence_duration: 0.567562
[Parsed_showinfo_2 @ 0x2] n:   2 pts: 120000 pts_time:7.8125 duration:512
[Parsed_silencedetect_0 @ 0x1] silence_start: 7.440354
[Parsed_silencedetect_0 @ 0x1] silence_end: 9.984 | silence_duration: 2.543646
  Stream #0:0(und): Video: wrapped_avframe, yuv420p(progressive), 270x480 [SAR 1:1 DAR 9:16]
"""


def test_tach_stderr():
    assert M.parse_duration(STDERR) == 10.0
    assert M.parse_size(STDERR) == (1080, 1920)
    sil = M.parse_silences(STDERR)
    assert sil[0] == (0.0, 0.450646) and sil[-1] == (7.440354, 9.984) and len(sil) == 5
    assert M.parse_scene_times(STDERR) == [0.0333333, 4.433333, 7.8125]


def test_do_tu_stderr():
    m = M.measure_from_stderr(STDERR)
    # lặng 0,45 s đầu; quãng 0,32 và 0,57 s tính, 0,26 s không, quãng chạm cuối file bỏ
    assert m == {"duration_s": 10.0, "first_voice_s": 0.451, "pauses_gt_0_3": 2, "cuts_per_10s": 2.0}


def test_vao_tieng_ngay_va_lang_ca_file():
    assert M.first_voice([]) == 0.0
    assert M.first_voice([(0.8, 1.2)]) == 0.0
    assert M.first_voice([(0.0, None)]) is None
    assert M.count_pauses([(0.0, None)], None, 5.0) is None
    # silence_start chưa có silence_end (ffmpeg cũ không in end ở cuối file) không phải quãng nghỉ
    assert M.parse_silences("silence_start: 2.5\nsilence_start: 4\n") == [(2.5, None), (4.0, None)]
    assert M.count_pauses([(2.5, 3.0), (4.0, None)], 0.0, 9.0) == 1


def test_cuts_bo_khung_dau():
    assert M.cuts_per_10s([0.0333, 5.0, 10.0, 15.0], 20.0) == 1.5
    assert M.cuts_per_10s([], None) is None


def test_chu_moi_giay_tu_moc_tung_chu_va_uoc_luong():
    words = [{"start": 0.5, "end": 3.0, "text": "a b c d",
              "words": [{"start": 0.5}, {"start": 1.0}, {"start": 3.4}, {"start": 3.6}]},
             {"start": 3.6, "end": 5.0, "text": "e", "words": [{"start": 3.6}]}]
    assert M.words_per_s(words) == (1.0, "words")              # 3 chữ trong [0,5; 3,5)
    segs = [{"start": 0.0, "end": 2.0, "text": "một hai ba bốn"},          # trọn 4 chữ
            {"start": 2.0, "end": 4.0, "text": "năm sáu bảy tám"}]        # nửa câu: 2 chữ
    assert M.words_per_s(segs) == (2.0, "segments")
    assert M.words_per_s([]) == (None, None)


def test_doc_srt():
    srt = "1\n00:00:00,000 --> 00:00:03,900\nkhi tu viện ồn ào\n\n2\n00:00:04,080 --> 00:00:08,780\ntại kosamb\nđông quá\n"
    segs = M.parse_srt(srt)
    assert segs == [{"start": 0.0, "end": 3.9, "text": "khi tu viện ồn ào"},
                    {"start": 4.08, "end": 8.78, "text": "tại kosamb đông quá"}]


def test_tom_tat_kenh_va_chia_nhom_xem():
    rows = [{"channel": "fs", "first_voice_s": 0.0, "pauses_gt_0_3": 0, "cuts_per_10s": 1.0, "views_7d": 1000},
            {"channel": "fs", "first_voice_s": 0.2, "pauses_gt_0_3": 2, "cuts_per_10s": 3.0, "views_7d": 3000},
            {"channel": "fs", "first_voice_s": 0.9, "pauses_gt_0_3": 0, "cuts_per_10s": None, "views_7d": 100},
            {"channel": "fs", "first_voice_s": None, "pauses_gt_0_3": None, "cuts_per_10s": 2.0, "views_7d": None}]
    s = M.summarize(rows)
    assert s["n"] == 4 and s["n_measured"] == 3 and s["median_first_voice"] == 0.2
    assert s["clean_n"] == 1 and s["both_n"] == 3
    assert s["view_key"] == "views_7d" and s["fast_median"] == 2000 and s["slow_median"] == 100
    assert s["median_cuts"] == 2.0 and s["median_wps"] is None


def test_khong_co_so_xem_la_unknown():
    rows = [{"channel": "vsd", "id": "x", "first_voice_s": 0.0, "pauses_gt_0_3": 0, "views_24h": None}]
    assert M.summarize(rows)["view_key"] is None
    md = M.render(rows, ["vsd"], date(2026, 12, 14), {"vsd": ["views_24h: UNKNOWN"]})
    assert "Đo, không phải cổng" in md and "| VSD | 1 | 1 | 0.00 | 100% (1/1) |" in md
    assert "| UNKNOWN | UNKNOWN (n=0) | UNKNOWN (n=0) |" in md and "- VSD: views_24h: UNKNOWN" in md


def test_ghi_csv_unknown(tmp_path):
    rows = [{"channel": "fs", "id": "a", "video_id": None, "first_voice_s": 0.1, "views_7d": None, "views_life": 5.0}]
    p = M.write_outputs(rows, "x\n", tmp_path / "o" / "2026-12-14.md")
    text = p.with_suffix(".csv").read_text(encoding="utf-8")
    assert text.splitlines()[0].startswith("channel,id,video_id")
    assert ",UNKNOWN,UNKNOWN,5.0," in text

"""tools/hot_analyze seo.py + script.py: hàm thuần trên info JSON giả và phụ đề VTT giả (không mạng)."""
from tools.hot_analyze import script as S
from tools.hot_analyze import seo as SEO
from tools.hot_analyze.common import QuoteBudget

INFO = {
    "id": "abcdefghijk", "title": "Năm 2027, 4 Con Giáp Này TỰ ĐÓN ĐẠI LỘC | Cả Năm Sung Túc! #tuvi",
    "description": "Tử vi năm 2027 cho 4 con giáp đón đại lộc, sung túc cả năm.\n\n#tuvi #phongthuy #TuVi",
    "tags": ["tử vi", "phong thủy"], "duration": 58, "view_count": 20000, "like_count": 500, "comment_count": 40,
    "channel_follower_count": 10000, "timestamp": 1765674000,   # 2025-12-14 01:00 UTC = 08:00 VN
}


def v(d, k):
    return d["values"][k]


def test_seo_title_and_rates():
    d = SEO.analyze(INFO, now_ts=1765674000 + 10 * 3600)
    assert v(d, "title_has_number") and v(d, "title_has_brackets_or_pipe") and not v(d, "title_has_question")
    assert 0 < v(d, "title_caps_share") < 1
    assert "đại lộc" in v(d, "title_trigger_words") and "sung túc" in v(d, "title_trigger_words")
    assert v(d, "hashtag_count") == 2                    # #tuvi và #TuVi trùng (không phân biệt hoa thường)
    assert v(d, "tag_count") == 2 and v(d, "chapters_count") == 0
    assert v(d, "upload_hour_vn") == 8 and v(d, "upload_weekday_vn") == 7
    assert v(d, "like_rate") == 0.025 and v(d, "comment_rate") == 0.002 and v(d, "views_per_sub") == 2.0
    assert v(d, "age_h_at_analysis") == 10.0 and v(d, "views_per_hour") == 2000.0
    assert v(d, "desc_first150_present") is True and v(d, "desc_head_title_overlap") > 0.3
    assert "method" in d and d["method"]["like_rate"]


def test_seo_missing_numbers_are_null_with_reason():
    d = SEO.analyze({"title": "x", "upload_date": "20261214"})
    for k in ("views", "likes", "like_rate", "upload_hour_vn", "views_per_sub", "tag_count"):
        assert v(d, k) is None and d["null_reasons"][k]


def test_trigger_word_boundary():
    assert SEO.trigger_hits("Tiền bạc", ("tiền",)) == ["tiền"]
    assert SEO.trigger_hits("Tiềnz", ("tiền",)) == []
    assert SEO.caps_share("ABC def GH i") == 2 / 3


AUTO_VTT = """WEBVTT
Kind: captions
Language: vi

00:00:00.320 --> 00:00:02.270 align:start position:0%

bạn<00:00:00.640><c> có</c><00:00:00.960><c> biết</c><00:00:01.280><c> tại</c><00:00:01.600><c> sao</c>

00:00:02.270 --> 00:00:02.280 align:start position:0%
bạn có biết tại sao


00:00:02.280 --> 00:00:04.500 align:start position:0%
bạn có biết tại sao
cuối<00:00:02.600><c> video</c><00:00:02.900><c> sẽ</c><00:00:03.200><c> rõ</c>

00:00:04.500 --> 00:00:04.510 align:start position:0%
cuối video sẽ rõ

"""

MANUAL_VTT = """WEBVTT

1
00:00:01.000 --> 00:00:04.000
Ba con giáp này sắp đổi đời?

2
00:00:04.000 --> 00:00:08.000
Thứ nhất là tuổi Tý. Hãy <i>đăng ký</i> kênh.

3
00:00:08.000 --> 00:00:08.500
Thứ nhất là tuổi Tý. Hãy <i>đăng ký</i> kênh.

4
00:01:10.000 --> 00:01:12.000
Các bạn nhớ bấm chuông nhé.
"""


def test_parse_vtt_auto_rolling_dedup_and_word_times():
    segs, word_mode = S.parse_vtt(AUTO_VTT)
    assert word_mode
    assert [s["text"] for s in segs] == ["bạn có biết tại sao", "cuối video sẽ rõ"]
    assert segs[0]["words"][0] == (0.32, "bạn") and segs[0]["words"][1] == (0.64, "có")
    tw, exact = S.timed_words(segs)
    assert exact and len(tw) == 9


def test_parse_vtt_manual_strips_tags_and_dups():
    segs, word_mode = S.parse_vtt(MANUAL_VTT)
    assert not word_mode and len(segs) == 3
    assert segs[1]["text"] == "Thứ nhất là tuổi Tý. Hãy đăng ký kênh."
    assert S.ts_to_s("01:02:03.500") == 3723.5 and S.ts_to_s("02:03,250") == 123.25


def test_script_metrics_manual():
    segs, _ = S.parse_vtt(MANUAL_VTT)
    d = S.analyze(segs, "manual_subs", 120.0, QuoteBudget())
    assert v(d, "source") == "manual_subs" and v(d, "first_word_s") == 1.0
    assert v(d, "sentences") == 4 and v(d, "short_sentence_share") == 0.75   # câu hỏi đầu 7 chữ
    assert v(d, "questions_per_min") == 0.5
    assert v(d, "cta_counts")["subscribe"] == 1 and v(d, "cta_first_t")["subscribe"] == 4.0
    assert v(d, "cta_counts")["bell"] == 1 and v(d, "cta_first_t")["like"] is None
    assert v(d, "list_markers") == 1
    assert v(d, "cac_ban_per_min") == 0.5 and v(d, "ban_per_min") == 0.0
    assert set(v(d, "hook_types")) >= {"question", "number"}
    assert "Ba con giáp" in v(d, "first15_quote") and len(v(d, "first15_quote")) <= 150
    assert v(d, "promise_90s") is False and v(d, "promise_t") is None and d["null_reasons"]["promise_t"]


def test_script_metrics_auto_unpunctuated():
    segs, _ = S.parse_vtt(AUTO_VTT)
    d = S.analyze(segs, "auto_subs", 30.0)
    assert v(d, "sentences") is None and "dấu câu" in d["null_reasons"]["sentences"]
    assert v(d, "questions_per_min") == 2.0             # 'tại sao' heuristic, 1 lần / 0,5 phút
    assert v(d, "promise_90s") is True and v(d, "promise_t") == 2.28   # chữ đầu dòng = mốc cue
    assert v(d, "words_per_s_3s") == 3.0                # cả 9 chữ nằm trong [0,32; 3,32)
    assert "direct_address" in v(d, "hook_types")


def test_script_empty_is_null_with_reason():
    d = S.analyze(None, None, 60.0, null_reason="thiếu faster-whisper")
    assert v(d, "wpm") is None and d["null_reasons"]["wpm"] == "thiếu faster-whisper"


def test_quote_budget_total_300():
    b = QuoteBudget(300)
    a = b.take("x " * 200, 150)
    assert len(a) <= 150
    b.take("y " * 200, 150)
    assert b.take("z", 60) is None or b.left >= 0
    assert b.left >= 0


def test_quote_budget_no_spaces_never_exceeds():
    b = QuoteBudget(300)
    got = [b.take("x" * 200, 150), b.take("#tag" * 100, 150), b.take("y" * 50, 60)]
    assert len(got[0]) <= 150 and len(got[1]) <= 150
    assert sum(len(g or "") for g in got) <= 300 and b.left >= 0
    b2 = QuoteBudget(1)
    assert b2.take("abc", 10) is None and b2.left == 1          # không đủ chỗ cho chữ + "…"
    assert QuoteBudget().take("   \n ", 50) is None             # chỉ khoảng trắng -> None, không phải ""
    b3 = QuoteBudget(10)
    assert b3.take("abcdefghijk", 50) == "abcdefghi…" and b3.left == 0


def test_script_unknown_duration_and_empty_window():
    segs, _ = S.parse_vtt(MANUAL_VTT)
    d = S.analyze(segs, "manual_subs", None)
    assert v(d, "words") > 0 and v(d, "wpm") is None and "độ dài" in d["null_reasons"]["wpm"]
    assert v(d, "ban_per_min") is None and v(d, "window_s") is None
    d = S.analyze([{"start": 400.0, "end": 402.0, "text": "Muộn."}], "whisper", 300.0)
    assert v(d, "wpm") is None and d["null_reasons"]["sentences"] == "không có lời trong đoạn phân tích"


def test_hook_types_and_repeat():
    assert S.hook_types("Ngày xưa có một vị sư") == ["story_scene"]
    assert "conflict_paradox" in S.hook_types("ai ngờ đó lại là sai lầm")
    assert "number" in S.hook_types("ba con giáp may mắn")
    assert "story_scene" not in S.hook_types("năm 2027 tuổi tý")
    assert S.repeat_trigram_share("a b c a b c".split()) == 0.5
    assert S.repeat_trigram_share("a b".split()) is None


def test_quote_budget_redacts_pii():
    b = QuoteBudget(300)
    q = b.take("Liên hệ thayboi.vn@gmail.com hoặc https://zalo.me/0123 ip 192.168.1.10 và 2001:db8::1", 300)
    assert "gmail" not in q and "zalo" not in q and "192.168" not in q and "2001:db8" not in q
    assert "<email>" in q and "<url>" in q and q.count("<ip>") == 2
    assert b.left == 300 - len(q)                     # ngân sách tính trên chuỗi ĐÃ che


def test_quote_redaction_reaches_script_quotes():
    vtt = ("WEBVTT\n\n00:00:00.000 --> 00:00:03.000\nGhé https://example.com/x hoặc mail a.b@example.vn nhé.\n\n"
           "00:00:03.000 --> 00:00:06.000\nCuối video sẽ rõ.\n")
    segs, _ = S.parse_vtt(vtt)
    d = S.analyze(segs, "manual_subs", 6.0, QuoteBudget())
    q = d["values"].get("first15_quote") or ""
    assert q and "example" not in q and "<url>" in q and "<email>" in q


ENTITY_VTT = ("WEBVTT\n\n00:00:00.000 --> 00:00:02.000\n&gt;&gt; Tom&amp;Jerry&nbsp;nói &#39;chào&#39; &quot;bạn&quot;\n\n"
              "00:00:02.000 --> 00:00:04.000\nhết.\n")
ENTITY_AUTO = ("WEBVTT\nKind: captions\n\n00:00:00.000 --> 00:00:02.000\n"
               "&gt;&gt;<00:00:00.500><c> xin&nbsp;chào</c><00:00:01.000><c> Tom&amp;Jerry</c>\n")


def test_vtt_html_entities_decoded():
    segs, _ = S.parse_vtt(ENTITY_VTT)
    txt = segs[0]["text"]
    assert txt.startswith(">> Tom&Jerry") and "'chào'" in txt and '"bạn"' in txt
    assert not any(e in txt for e in ("&gt;", "&amp;", "&nbsp;", "&#39;", "&quot;"))
    toks = [w.lower() for w in S.tokens(txt)]
    assert "nbsp" not in toks and "gt" not in toks and "39" not in toks and "quot" not in toks
    segs, word_mode = S.parse_vtt(ENTITY_AUTO)
    assert word_mode
    allw = " ".join(w for s in segs for _, w in s["words"])
    assert "&" not in allw.replace("Tom&Jerry", "") and "nbsp" not in allw and "gt" not in allw


def test_seo_no_info_json_chapters_null():
    d = SEO.analyze({})
    assert v(d, "chapters_count") is None and d["null_reasons"]["chapters_count"] == "không có info JSON"
    d = SEO.analyze({"duration": 30.0})          # analyze --media không --info: chỉ có duration từ ffprobe
    assert v(d, "chapters_count") is None
    assert v(SEO.analyze({"id": "x", "title": "a"}), "chapters_count") == 0
    assert v(SEO.analyze(INFO | {"chapters": [{}, {}]}), "chapters_count") == 2


def test_seo_bad_timestamp_no_crash():
    d = SEO.analyze({"id": "x", "title": "a", "timestamp": "bad", "view_count": 10}, now_ts=1765674000)
    assert v(d, "age_h_at_analysis") is None and v(d, "upload_hour_vn") is None and v(d, "views_per_hour") is None
    d = SEO.analyze(INFO, now_ts=1765674000 + 10 * 3600)
    assert abs(v(d, "age_h_at_analysis") - 10.0) < 1e-6

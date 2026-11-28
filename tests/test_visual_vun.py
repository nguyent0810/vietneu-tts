"""PO 28/11: không dựng thẻ từ nửa câu, không timeline một chấm, không đè tiêu đề chương."""
import json
from pathlib import Path

from library.tools import plan_enrich as pe
from library.tools import scene_picker as sp

ROOT = Path(__file__).resolve().parents[1]
CAT = sp.load_json(sp.CATALOG)


def test_timeline_needs_three_distinct_years():
    assert sp._visual_payload("timeline", "Tuổi Mậu Thìn 1988 của người con.", 3) is None
    assert sp._visual_payload("timeline", "Hai tuổi 1964 và 2000 lại vướng Kim Lâu.", 3) is None
    assert sp._visual_payload("timeline", "Năm 1988, rồi 1988 nữa, và 2000.", 3) is None
    spec = sp._visual_payload("timeline", "Ba mốc 1952, 1976 và 1988.", 3)
    assert [i["yr"] for i in spec["items"]] == ["1952", "1976", "1988"]
    assert spec["title"] == "Ba mốc 1952, 1976 và 1988"


def test_timeline_title_never_truncated():
    long = "Ba tuổi Nhâm Thìn 1952, Bính Thìn 1976 và Mậu Thìn 1988 đều không dính Kim Lâu năm nay."
    spec = sp._visual_payload("timeline", long, 1)
    assert spec is not None and "title" not in spec


def test_stat_requires_whole_short_sentence_and_real_number():
    assert sp._visual_payload("stat", "Hai tuổi 1952 và 1976 gặp cung Nhất Cát.", 1) is None  # số đếm nhỏ
    assert sp._visual_payload("stat", "Tết năm ấy rơi vào ngày hai mươi bảy tháng một dương lịch.", 1) is None  # câu dài
    spec = sp._visual_payload("stat", "Nhóm này ở tuổi mụ hai mươi tám.", 1)
    assert spec["value"] == 28 and spec["label"] == "Nhóm này ở tuổi mụ hai mươi tám"
    pct = sp._visual_payload("stat", "Có 5% người xem ở lại.", 1)
    assert pct["value"] == 5


def test_word_never_takes_sentence_prefix():
    assert sp._visual_payload("word", "Cho tới khi người bố đặt câu hỏi kế tiếp: không vướng hạn sao?", 1) is None
    assert sp._visual_payload("kinetic_punch", "Cho tới khi người bố đặt câu hỏi kế tiếp.", 1) is None
    assert sp._visual_payload("word", "Bà khóc.", 1)["text"] == "Bà khóc"
    assert sp._visual_payload("word", "Đó là chữ **Tam Tai** mà ai cũng sợ nhắc tới.", 1)["text"] == "Tam Tai"
    assert pe.marked_word("**Sao hạn từng năm sinh là gì?**") is None


def test_compare_sides_must_be_whole():
    assert pe.compare_spec("Người cha muốn làm nhà ngay trong mùa xuân năm tới cho kịp, nhưng người con lại muốn chờ thêm một năm nữa.") is None
    spec = pe.compare_spec("Cha muốn làm ngay, nhưng con muốn chờ.")
    assert spec["left"]["title"] and spec["right"]["title"]


def test_choose_skips_chapter_headings():
    prof = {"window_k": 4, "forbidden_types": [], "tags": {
        "so_don": [{"type": "stat", "requires": []}],
        "khai_niem": [{"type": "word", "requires": []}]}}
    row = {"id": "h", "series": "fs", "script": ["**Có 42 người?**", "Có 42 người."], "visuals": {}, "media": {}}
    out, _ = sp.choose(row, prof, CAT)
    assert "1" not in out


def test_replace_ask_rejects_fragments():
    ok = {"stat", "timeline", "word", "compare", "list", "quote", "map", "illus"}
    assert pe._replace_ask("Nghe tới đoạn này, người con trai sinh năm 1988 khựng lại.", 5, "s", set(), ok) is None
    spec = pe._replace_ask("Ba mốc 1952, 1976 và 1988.", 5, "s", set(), ok)
    assert spec["type"] == "timeline" and len(spec["items"]) == 3


def test_enrich_c27_like_plan_has_no_junk():
    row = {"id": "L_fs_test_vun", "lane": "long", "series": "fs", "visuals": {}, "media": {},
           "script": ["**Tuổi Thìn năm 2027 có phạm gì?**",
                      "Nghe tới đoạn này, người con trai sinh năm 1988 khựng lại.",
                      "Cho tới khi người bố đặt câu hỏi kế tiếp: không vướng hạn sao?",
                      "Tết năm ấy rơi vào ngày mười bảy tháng hai dương lịch.",
                      "Đầu tiên là năm 1952."]}
    out = pe.enrich_long_plan(row, "fs")
    for k, spec in (out.get("visuals") or {}).items():
        assert k != "1", f"đè tiêu đề chương: {spec}"
        if spec.get("type") == "timeline":
            assert len(spec["items"]) >= 3, spec
        # Thẻ word không có "text" (xoay hiệu ứng chữ) thì renderer hiện trọn câu, không cắt.
        if spec.get("type") in ("word", "kinetic_punch") and "text" in spec:
            assert len(spec["text"].split()) <= 5, spec


def test_lint_flags_junk_in_existing_plan():
    import long_script_lint as L
    row = {"script": ["**Tuổi Thìn có phạm gì?**", "Cho tới khi người bố đặt câu hỏi kế tiếp.",
                      "Nhìn ngay vào tuổi Mậu Thìn 1988 của người con.", "Hai tuổi 1952 và 1976 gặp cung Nhất Cát.",
                      "**Chương hai**", "Đó là chữ **Tam Tai** đáng sợ.",
                      "Cha muốn làm ngay, nhưng con muốn chờ.",
                      "Người cha muốn làm nhà ngay trong mùa xuân năm tới, nhưng người con lại muốn chờ.",
                      "Cho tới khi người bố đặt câu hỏi **tiếp theo**.",
                      "**Chương ba** "],
           "visuals": {"1": {"type": "ask"}, "2": {"type": "word", "text": "Cho tới khi người bố"},
                       "3": {"type": "timeline", "title": "Nhìn ngay vào tuổi Mậu Thìn 1988 của",
                             "items": [{"yr": "1988", "label": "1988", "at": 3}]},
                       "4": {"type": "stat", "value": 2, "label": "Hai tuổi 1952 và 1976 gặp cung Nhất"},
                       "5": {"type": "woodcut", "text": "Chương hai"},
                       "6": {"type": "word", "text": "Tam Tai"},
                       "7": {"type": "compare", "left": {"title": "Cha muốn làm ngay"}, "right": {"title": "con muốn chờ"}},
                       "8": {"type": "compare", "left": {"title": "Người cha muốn làm nhà ngay trong mùa"},
                             "right": {"title": "người con lại muốn chờ"}},
                       "9": {"type": "word", "text": "Cho tới khi người bố"},
                       "10": {"type": "ask"}}}
    msgs = [m for _, m in L.visual_junk_warnings(row)]
    flagged = {int(m.split(":")[0].split()[1]) for m in msgs}
    assert flagged == {1, 2, 3, 4, 8, 9, 10}, msgs


def test_years_requires_two_distinct_years():
    assert sp._visual_payload("years", "Năm 1988 người con sinh ra.", 1) is None
    assert sp._visual_payload("years", "Năm 1988 và 1988.", 1) is None
    assert len(sp._visual_payload("years", "Hai mốc 1964 và 2000.", 1)["items"]) == 2


def test_keyword_spotlight_only_marked_or_whole():
    assert sp._visual_payload("keyword_spotlight", "Cho tới khi người bố đặt câu hỏi kế tiếp.", 1) is None
    assert sp._visual_payload("keyword_spotlight", "Đó là chữ **Tam Tai** đáng sợ.", 1)["text"] == "Tam Tai"

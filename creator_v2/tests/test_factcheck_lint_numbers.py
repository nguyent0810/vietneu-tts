"""Số trên hình so với factcheck: dấu phẩy thập phân, dấu chấm ngăn nghìn, triệu/tỷ (CK C13, 30/11/2026)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
import factcheck_lint as F  # noqa: E402

MISSING = "số/ngày không có trong factcheck.md hoặc research.md: "


def _missing(article, evidence):
    return [issue[len(MISSING):] for issue in F.lint_content(article, evidence, "") if issue.startswith(MISSING)]


@pytest.mark.parametrize("article, evidence", [
    ("NĂM 2009 · TĂNG TỪ ĐÁY LÊN 624 ĐIỂM", "năm 2009 đỉnh VN-Index là 624,1 điểm"),
    ("22/01: 991", "22/01/2020 991,46; 24/03/2020 659,21"),
    ("24/03: 659", "22/01/2020 991,46; 24/03/2020 659,21."),
    ("ĐỈNH 1170", "12/03/2007, 1.170,67; nguồn"),
    ("ĐỈNH 1.170", "12/03/2007, 1.170,67; nguồn"),
    ("ĐỈNH 1.170,67", "12/03/2007, 1.170,67; nguồn"),
    ("ĐỈNH 1.170", "đỉnh 1170 điểm"),
])
def test_rounded_on_screen_number_matches_vietnamese_decimal_in_evidence(article, evidence):
    assert _missing(article, evidence) == []


@pytest.mark.parametrize("article, evidence", [
    ("CÒN LẠI 2500000 ĐỒNG", "ví dụ: lỗ 2,5 triệu đồng"),
    ("CÒN LẠI 2.500.000 ĐỒNG", "ví dụ: lỗ 2,5 triệu đồng"),
    ("2,5 TRIỆU", "ví dụ: lỗ 2.500.000 đồng"),
    ("2,5 TRIỆU", "ví dụ: lỗ 2,5 triệu đồng"),
    ("VỐN HOÁ 1500000000", "vốn hoá 1,5 tỷ đồng"),
    ("1,5 TỶ", "vốn hoá 1.500.000.000 đồng"),
    ("12 TỶ", "khoảng 12 tỉ đồng"),
])
def test_trieu_and_ty_amounts_match_the_full_number(article, evidence):
    assert _missing(article, evidence) == []


@pytest.mark.parametrize("article, evidence, missing", [
    ("ĐỈNH 625", "đỉnh 624,1 điểm", ["625"]),           # chỉ nhận phần nguyên, không làm tròn lên
    ("ĐỈNH 62", "đỉnh 624,1 điểm", ["62"]),             # không khớp tiền tố
    ("ĐỈNH 6241", "đỉnh 6.241,5 điểm", []),
    ("CÒN 1 ĐIỂM", "đỉnh 624,1 điểm", ["1"]),           # phần thập phân không phải một số riêng
    ("10 TÀI KHOẢN", "10,000 customer accounts", ["10"]),  # 10,000 kiểu Anh là mười nghìn
    ("LỖ 2 ĐỒNG", "lỗ 2,5 triệu đồng", ["2"]),          # 2,5 triệu chỉ là 2500000
    ("LỖ 25 ĐỒNG", "lỗ 2,5 triệu đồng", ["25"]),
    ("LỖ 3 TRIỆU", "lỗ 2,5 triệu đồng", ["3000000"]),
    ("NĂM 1171", "12/03/2007, 1.170,67", ["1171"]),
    ("TĂNG 624,1 ĐIỂM", "đỉnh 624 điểm", ["6241"]),     # nguồn tròn không chứng minh số lẻ trên hình
])
def test_matcher_is_not_loosened_further(article, evidence, missing):
    assert _missing(article, evidence) == missing


def test_evidence_numbers_keeps_exact_forms_and_adds_integer_part():
    assert F.evidence_numbers("991,46; 1.170,67; 3,31%") == {"99146", "991", "117067", "1170", "331", "3"}
    assert F.evidence_numbers("2,5 triệu; 0,8 tỷ") == {"2500000", "800000000"}
    assert F.evidence_numbers("0,35") == {"035".lstrip("0")}


def test_decimal_label_is_one_number_not_an_asset_id():
    # "3,5 NĂM" trên hình chuẩn hoá thành 35: nguồn phải có 3,5, số 35 lẻ loi là do nhãn này chứ không phải id ảnh.
    assert F.numbers("SỨC MUA SAU 3,5 NĂM") == {"35"}
    assert _missing("SỨC MUA SAU 3,5 NĂM", "giả định 3,5 năm") == []


def test_asset_ids_and_technical_keys_do_not_reach_the_lint():
    scene = {"type": "photo", "img": "ai35.png", "id": "ai35", "vid": "clip_14.mp4", "veil": 0.35, "at": 14,
             "label": "VN-INDEX"}
    assert F._display_strings(scene) == ["VN-INDEX"]
    assert F.numbers("ai35 clip_14 #35") == set()


def test_candle_mark_iso_date_is_a_data_coordinate_but_its_text_is_checked():
    scene = {"type": "candles", "marks": [{"date": "2022-11-14", "text": "15/11: 911"}]}
    assert F._display_strings(scene) == ["15/11: 911"]
    # cảnh type "date" hiện chữ nên vẫn được soát
    assert F._display_strings({"type": "date", "date": "12.03.2007", "day": "THỨ HAI"}) == ["12.03.2007", "THỨ HAI"]

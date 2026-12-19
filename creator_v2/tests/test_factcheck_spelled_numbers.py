"""Lời đọc viết số bằng chữ thì mục factcheck ghi bằng chữ số không bị coi là lệch bản (19/12/2026)."""
import pytest

from motion.long import factcheck_lint as F


@pytest.mark.parametrize("text, number", [
    ("mất hơn tám nghìn sáu trăm tỷ đồng", "8600000000000"),
    ("gần ba nghìn tỷ", "3000000000000"),
    ("một phẩy bốn tỷ mỗi tháng", "1400000000"),
    ("một tỷ rưỡi", "1500000000"),
    ("hai nghìn một trăm bốn mươi cửa hàng", "2140"),
    ("sáu mươi lăm triệu mỗi ngày", "65000000"),
    ("bốn nghìn sáu trăm điểm bán", "4600"),
    ("mười cửa hàng", "10"),
    ("khoảng một tỷ bốn", "1400000000"),
    ("năm mươi lăm nghìn rưỡi", "55500"),
    ("ba nghìn một trăm linh năm", "3105"),
])
def test_doc_so_viet_bang_chu(text, number):
    assert number in F.spelled_numbers(text)


def test_muc_con_so_bang_chu_khong_bi_coi_la_lech():
    row = "| CH00 | Chuỗi lỗ hơn 8.600 tỷ | https://example.com | OK |"
    assert F.stale_factcheck_issues("Chuỗi ấy lỗ hơn tám nghìn sáu trăm tỷ.", row) == []


def test_so_khong_con_trong_bai_van_bi_bao():
    row = "| CH00 | Chuỗi lỗ hơn 8.600 tỷ | https://example.com | OK |"
    assert len(F.stale_factcheck_issues("Chuỗi ấy lỗ hơn bảy nghìn tỷ.", row)) == 1

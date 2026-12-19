"""Biến thể ledger "register" (máy tính bỏ túi) chỉ được tự chọn khi mọi dòng có số."""
from unittest.mock import patch

from motion.long import build_long as b


def _variant(rows, **extra):
    sc = [{"type": "ledger", "rows": rows, **extra}]
    with patch.object(b, "scene_variant", return_value="register"):
        b.apply_scene_variants("moi", {}, 0, sc)
    return sc[0].get("variant")


def test_dong_chu_khong_len_may_tinh():
    assert _variant([{"k": "FBI", "v": "SÚNG GỖ"}, {"k": "BLUNK", "v": "SÚNG THẬT"}]) is None


def test_dong_so_van_dung_may_tinh():
    assert _variant([{"k": "THUÊ", "v": "35 TRIỆU"}, {"k": "ĐIỆN", "v": "30 TRIỆU"}]) == "register"


def test_ghi_tay_thang():
    assert _variant([{"k": "A", "v": "CHỮ"}], variant="register") == "register"

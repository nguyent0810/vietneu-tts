"""Màu hợp theo ngũ hành cho short FS (nguồn sự thật dùng chung, có track trong git).

Bảng chép nguyên từ HANH_MAU của kênh (output/cl_staging/build_shorts_bu_1006.py, đọc bởi
output/cl_staging/grok/fs_mau_ngay.py): mỗi hành = (màu bản mệnh, hành sinh ra mệnh, màu hành đó,
hành khắc mệnh, màu hành khắc). Màu hợp = màu bản mệnh + màu của hành sinh ra mệnh.
"""
from __future__ import annotations

HANH_MAU = {"Hỏa": ("đỏ, hồng, tím", "Mộc", "xanh lá", "Thủy", "đen, xanh nước biển"),
            "Thủy": ("đen, xanh nước biển", "Kim", "trắng, xám, bạc", "Thổ", "vàng, nâu đất"),
            "Mộc": ("xanh lá", "Thủy", "đen, xanh nước biển", "Kim", "trắng, xám"),
            "Thổ": ("vàng, nâu đất", "Hỏa", "đỏ, hồng, tím", "Mộc", "xanh lá"),
            "Kim": ("trắng, xám, bạc", "Thổ", "vàng, nâu đất", "Hỏa", "đỏ, hồng")}


def _split(s: str) -> list[str]:
    return [x.strip() for x in s.split(",") if x.strip()]


def join_vi(items) -> str:
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " và " + items[-1]


def mau(h: str) -> dict:
    """Danh sách màu của hành h, đúng chữ trong HANH_MAU."""
    ban, sinh, smau, khac, kmau = HANH_MAU[h]
    d = {"hanh": h, "ban": _split(ban), "sinh": sinh, "sinh_mau": _split(smau), "khac": khac, "han": _split(kmau)}
    d["hop"] = d["ban"] + d["sinh_mau"]
    return d


def mau_mo_ta(h: str) -> str:
    """Câu mô tả (packaging) sinh từ cùng danh sách màu."""
    m = mau(h)
    return f"Mệnh {h} hợp màu {join_vi(m['hop'])}; nên hạn chế màu {join_vi(m['han'])}."

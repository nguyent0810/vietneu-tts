"""Chấm điểm bản đọc (take) theo chữ Whisper nghe lại: dùng chung cho `build_long.py pick` và `stt_takes.py` (dừng sớm).

Lỗi = khoảng cách sửa theo KÝ TỰ / độ dài, cả hai phía qua cùng bộ chuẩn hoá của vieneu (số -> chữ).
Module thuần Python, không import vieneu: bộ chuẩn hoá `nz` (PuncNormalizer) do người gọi truyền vào.
"""
from __future__ import annotations

import re


def chars(text: str, nz) -> str:
    """So theo KÝ TỰ, bỏ khoảng trắng/dấu câu: tên Ý Whisper viết dính ("Capachy" ~ "Ca pa chi") chỉ lệch 1-2 ký tự,
    còn đọc sai số ("hai mươi bảy" thay "năm mươi bảy") vẫn lệch rõ."""
    return "".join(re.findall(r"[^\W_]+", nz.normalize(text).lower()))


def edit(a, b) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def line_error(text: str, heard: str, nz) -> float:
    """Lỗi của một bản nghe được so với câu viết."""
    ref = chars(text, nz)
    return edit(ref, chars(heard, nz)) / max(1, len(ref))


def best_error(row: dict, hyp: dict, nz):
    """Lỗi nhỏ nhất trong các bản ĐÃ có chữ nghe của câu; None nếu chưa bản nào có."""
    errs = [line_error(row["text"], hyp[f], nz) for f in row["files"] if f in hyp]
    return min(errs) if errs else None

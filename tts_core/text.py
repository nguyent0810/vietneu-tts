"""Vá chữ trước khi đọc và ghép khúc sau khi đọc, dùng như nhau cho mọi engine mới.

Engine cũ (`src/vieneu_utils`) mang sẵn cùng các bản vá này và để nguyên: sửa nó là đổi tiếng của bài cũ.
tests/test_tts_core_text.py so hai bên.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np

# "Kinh Dịch / Đạo giáo": bộ chuẩn hoá đọc "/" thành "trên" (3.9.1 mới sửa trường hợp dính liền "nam/nữ").
_VA_HOAC = re.compile(r"\bvà\s*/\s*hoặc\b", re.IGNORECASE)
_WORD_SLASH = re.compile(r"(\S)\s*/\s*(\S)")
# "03 năm" -> "3 năm" (3.9.1 vẫn đọc "không ba năm"). Chỉ khi đứng trước từ chỉ đơn vị: "mã 012", số điện thoại phải giữ số 0.
_ZERO_PAD = re.compile(
    r"\b0+([1-9]\d?)\b(?=\s+(?:(?:năm|tháng|ngày|điều|khoản|giờ|phút|giây|lần|người|tình tiết|mức|cấp|độ|vòng|đợt|kỳ|buổi|tuần|quý)\b|đến\b))",
    re.IGNORECASE)
# "1-3" -> "1 đến 3" (đọc thành ngày một tháng ba). Ngày 12-7-2025, số điện thoại giữ nguyên.
_RANGE = re.compile(r"(?<![\d/.:-])(\d{1,4})\s*[-–]\s*(\d{1,4})(?![\d-]|[/.:]\d)")
# "500k" -> "500 nghìn" (3.9.1 đọc "năm trăm ca"). Chỉ số tròn chục: "vàng 24k", "màn 4K" vẫn đọc là ca.
_THOUSAND = re.compile(r"(?<![\w.,])(\d*0)[kK]\b")
_EN_TAG = re.compile(r"<en>(.*?)</en>", re.IGNORECASE | re.DOTALL)


def before_tts(text: str) -> str:
    """Áp TRƯỚC bộ chuẩn hoá của engine. Áp hai lần không đổi gì thêm."""
    def slash(m: re.Match) -> str:
        a, b = m.groups()
        # số: tỉ số, ngày tháng, để bộ chuẩn hoá đọc. "<": thẻ </en> trong lời đã chuẩn hoá, bản cũ phá nhầm thẻ này.
        return m.group(0) if a.isdigit() or b.isdigit() or a == "<" else f"{a} và {b}"

    for k in readings()["text_overrides"]:                  # "P/E", "24/7" đã có cách đọc riêng: giấu dấu "/" khỏi luật bên dưới
        if "/" in k:
            text = re.sub(rf"(?<!\w){re.escape(k)}(?!\w)", k.replace("/", "\ue000"), text)
    text = _RANGE.sub(r"\1 đến \2", text)                  # trước số 0 đệm: "01-05 năm" cần cả hai
    text = _VA_HOAC.sub(lambda m: "và hoặc" if m.group(0)[0].islower() else "Và hoặc", text)
    text = _ZERO_PAD.sub(r"\1", _WORD_SLASH.sub(slash, text))
    return _THOUSAND.sub(r"\1 nghìn", text).replace("\ue000", "/")


@lru_cache(maxsize=1)
def readings() -> dict[str, dict[str, str]]:
    """Bảng cách đọc chung (readings.json): {"text_overrides": {...}, "phoneme_dict": {...}}."""
    data = json.loads(Path(__file__).with_name("readings.json").read_text(encoding="utf-8"))
    return {k: data[k] for k in ("text_overrides", "phoneme_dict")}


def sound_key(text: str) -> str:
    """Những gì quyết định tiếng của `text` ở engine mới: chữ sau khi vá + các mục bảng đọc có mặt trong câu. Vào khoá cache,
    nên đổi luật vá hay đổi một mục chỉ làm đọc lại đúng những câu dính tới nó."""
    text, table = before_tts(text), readings()
    used = [[k, v] for k, v in table["text_overrides"].items() if k in text]
    used += [[k, v] for k, v in table["phoneme_dict"].items() if k.lower() in text.lower()]
    return text + ("|" + json.dumps(used, ensure_ascii=False) if used else "")


def strip_en_tag_for_display(text: str) -> str:
    """Bỏ thẻ <en> khỏi phụ đề / manifest. Lời đưa vào TTS vẫn cần thẻ."""
    return _EN_TAG.sub(r"\1", text)


# ---------------- ranh giới và ghép ----------------
GAP_SILENCE = {"para": 0.35, "sentence": 0.18, "minor": 0.04}


def classify_newline_run(sep: str) -> str:
    """Một lần xuống dòng = hết câu (kịch bản mỗi câu một dòng); từ hai lần = hết đoạn."""
    return "para" if sep.replace("\r\n", "\n").replace("\r", "\n").count("\n") >= 2 else "sentence"


def collapse_blank_lines(text: str) -> str:
    """Dòng chỉ có khoảng trắng tính là dòng trống."""
    return re.sub(r"(?<=[\r\n])[ \t]+(?=[\r\n])", "", text)


def gaps_to_silence(gaps: list[str], silence_map: dict | None = None) -> list[float]:
    m = GAP_SILENCE if silence_map is None else silence_map
    return [m.get(g, m.get("sentence", GAP_SILENCE["sentence"])) for g in gaps]


def join_chunks(chunks: list[np.ndarray], sr: int, silence: list[float]) -> tuple[np.ndarray, list[tuple[float, float]]]:
    """Ghép khúc, chèn ĐÚNG `silence[i]` giây sau khúc i. Trả (audio, [(bắt đầu, kết thúc) của từng khúc, giây]).

    Mốc sinh ra cùng chỗ với tiếng nên không lệch được. Hàm cùng việc của vieneu 3.9.1 chỉ chèn phần CÒN THIẾU so với đuôi lặng
    sẵn có: mốc cộng tay theo bảng nghỉ thì lệch dần, 10 khúc đã 3,4 giây."""
    parts, marks, t = [], [], 0.0
    for i, a in enumerate(chunks):
        end = t + len(a) / sr
        marks.append((t, end))
        parts.append(a)
        t = end
        if i < len(chunks) - 1 and i < len(silence):
            gap = np.zeros(max(0, int(sr * silence[i])), dtype=np.float32)
            parts.append(gap)
            t += silence[i]
    return (np.concatenate(parts) if parts else np.array([], dtype=np.float32)), marks

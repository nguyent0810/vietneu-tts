"""Vá chữ trước khi đọc và ghép khúc sau khi đọc, dùng như nhau cho mọi engine mới.

Engine cũ (`src/vieneu_utils`) mang sẵn cùng các bản vá này và để nguyên: sửa nó là đổi tiếng của bài cũ.
tests/test_tts_core_text.py so hai bên.
"""
from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np

# "Kinh Dịch / Đạo giáo": bộ chuẩn hoá đọc "/" thành "trên" (3.9.1 mới sửa trường hợp dính liền "nam/nữ").
_VA_HOAC = re.compile(r"\bvà\s*/\s*hoặc\b", re.IGNORECASE)
_SLASH = re.compile(r"([^\s/]+)\s*/\s*(?=([^\s/]+))")
# "km/h", "triệu/tháng": phải đọc "trên", để 3.9.1 tự đọc
_UNITS = frozenset("h s m m2 m² m3 m³ km km2 km² cm mm kg g mg l ml dl ha w kwh giây phút giờ ngày tuần tháng quý năm người lần vòng kỳ vụ cp "
                   "lít tấn tạ yến lạng lượng chỉ mẫu sào".split())
_DATE_PARTS = {("ngày", "tháng"), ("tháng", "năm")}         # "ngày/tháng/năm": liệt kê, không phải đơn vị
# "03 năm" -> "3 năm" (3.9.1 vẫn đọc "không ba năm"). Chỉ khi đứng trước từ chỉ đơn vị: "mã 012", số điện thoại phải giữ số 0.
_ZERO_PAD = re.compile(
    r"(?<![\w–-])0+([1-9]\d?)\b(?=\s+(?:(?:năm|tháng|ngày|điều|khoản|giờ|phút|giây|lần|người|tình tiết|mức|cấp|độ|vòng|đợt|kỳ|buổi|tuần|quý)\b|đến\b))",
    re.IGNORECASE)
# "2-3 lần", "1-2 hôm": 3.9.1 hay đọc thành ngày hai tháng ba, nhất là sau chữ "ngày", "tháng", "năm". Đổi thành "2 đến 3" khi hai số
# tăng dần và ngay sau là đơn vị đếm. Không có đơn vị theo sau ("Ngày 30-4 và 2-9") thì để nguyên cho 3.9.1 đọc ra ngày.
_NUM = r"(?<![\w/.:,-])(0?[1-9]\d?)[-–](0?[1-9]\d?)"
_COUNT_SURE = "lần|lượt|phút|giây|bữa|chén|nén|tuổi"         # không bao giờ đứng ngay sau một ngày lễ
_COUNT = (r"tháng|ngày|tuần|giờ|hôm|đêm|buổi|người|câu|bài|bước|cái|con|món|cuốn|quyển|trang|đoạn|vòng|loại|thứ|điều|cây|bông|ngọn|ly|cốc|quả|trái|"
          r"viên|vị|nhà|khoản|mục|triệu|tỷ|tỉ|nghìn|ngàn|đồng|điểm|độ|năm(?!\s+(?:\d|nay|đó|ấy|sau|trước|tới|ngoái|âm|dương))")
_RANGE = re.compile(rf"{_NUM}(?=\s+(?:({_COUNT_SURE})|{_COUNT})(?!\w))", re.IGNORECASE)
# "Dịp 2-9 người dân", "Ngày 2-9 câu chuyện": chữ chỉ ngày lễ hay tỉ số đứng ngay trước thì đơn vị theo sau chỉ là tình cờ...
_DATE_BEFORE = re.compile(
    r"\b(?:ngày|mùng|mồng|rằm|lễ|tết|tháng|dịp|quốc khánh|thắng|thua|hoà|hòa|dẫn|tỉ số|tỷ số|số|gọi|hotline)\s+(?:[\d/–-]+(?:\s*(?:,|và|đến|tới)\s*)?)*$",
    re.IGNORECASE)
_PER = re.compile(r"\b(?:mỗi|một|trong|hằng|hàng|từng|nửa|cả)\s+$", re.IGNORECASE)       # ... trừ "mỗi ngày 2-3 câu"
# "Tháng 3-5 nên cẩn thận": khoảng tháng, trừ khi phía trước đã có ngày
_MONTHS = re.compile(rf"(?<!\w)(tháng)\s+{_NUM}(?![\w/.:–-]*\d)", re.IGNORECASE)
_DAY_BEFORE = re.compile(r"\b(?:ngày|mùng|mồng)\s+(?:\d+\s+)?$", re.IGNORECASE)
# "Quý 1-2 năm sau"
_QUARTERS = re.compile(r"(?<!\w)(quý)\s+([1-4])[-–]([1-4])(?![\w/.:–-]*\d)(?!\s+(?:đứa|người|vị|ông|bà|điều|thứ|khách)(?!\w))", re.IGNORECASE)
# "Mùng 3-4 tháng giêng", "mùng 1-3 Tết", "ngày 10-15 tháng 3": sau khoảng số là tên tháng hay Tết thì đó là khoảng NGÀY.
# "Ngày 8-12 âm lịch" thì ngược lại: ngày 8 tháng 12, để nguyên cho 3.9.1 đọc.
_DAYS = re.compile(rf"(?<!\w)(ngày|mùng|mồng)\s+{_NUM}(?=\s+(?:tết|tháng(?!\s+(?:ấy|đó|này|nào)))(?!\w))", re.IGNORECASE)
# "500k" -> "500 nghìn" (3.9.1 đọc "năm trăm ca"). Chỉ số tròn chục: "vàng 24k", "màn 4K" vẫn đọc là ca.
_THOUSAND = re.compile(r"(?<![\w.,])(\d*0)[kK]\b")
_EN_TAG = re.compile(r"<en>(.*?)</en>", re.IGNORECASE | re.DOTALL)


def fix_ranges(text: str) -> str:
    def count(m: re.Match) -> str:
        a, b, before = int(m[1]), int(m[2]), text[: m.start()]
        day = None if m[3] else _DATE_BEFORE.search(before)
        return f"{a} đến {b}" if a < b and (not day or _PER.search(before[: day.start()])) else m[0]

    def months(m: re.Match) -> str:
        a, b = int(m[2]), int(m[3])
        return f"{m[1]} {a} đến tháng {b}" if a < b <= 12 and not _DAY_BEFORE.search(text[: m.start()]) else m[0]

    def pair(m: re.Match) -> str:                           # nhắc lại chữ đứng đầu: "mùng 3 đến mùng 4"
        a, b = int(m[2]), int(m[3])
        return f"{m[1]} {a} đến {m[1].lower()} {b}" if a < b else m[0]

    text = _QUARTERS.sub(pair, _DAYS.sub(pair, text))
    text = _RANGE.sub(count, text)
    return _MONTHS.sub(months, text)


def _slash(m: re.Match) -> str:
    left, right = m[1], m[2]
    a, b = left.strip("“\"'(").lower(), re.sub(r"[^\w²³]+$", "", right).lower()
    # số: ngày tháng, tỉ lệ. "<": thẻ </en> trong lời đã chuẩn hoá, bản cũ phá nhầm thẻ này.
    keep = left[-1].isdigit() or right[0].isdigit() or left[-1] == "<" or (b in _UNITS and (a, b) not in _DATE_PARTS)
    return m[0] if keep else f"{left} và "


def before_tts(text: str) -> str:
    """Áp TRƯỚC bộ chuẩn hoá của engine. Áp hai lần không đổi gì thêm."""
    for k in readings()["text_overrides"]:                  # "P/E" đã có cách đọc riêng: giấu dấu "/" khỏi luật bên dưới
        if "/" in k:
            text = re.sub(rf"(?<!\w){re.escape(k)}(?!\w)", k.replace("/", "\ue000"), text)
    text = _VA_HOAC.sub(lambda m: "và hoặc" if m.group(0)[0].islower() else "Và hoặc", fix_ranges(text))
    text = _ZERO_PAD.sub(r"\1", _SLASH.sub(_slash, text))
    return _THOUSAND.sub(r"\1 nghìn", text).replace("\ue000", "/")


@lru_cache(maxsize=1)
def readings() -> dict[str, dict[str, str]]:
    """Bảng cách đọc chung (readings.json): {"text_overrides": {...}, "phoneme_dict": {...}}."""
    data = json.loads(Path(__file__).with_name("readings.json").read_text(encoding="utf-8"))
    return {k: data[k] for k in ("text_overrides", "phoneme_dict")}


SOUND_REV = "im1"        # đổi cách máy đọc ra tiếng mà lời không đổi thì đổi nhãn này: im1 = mồi khung im lặng đầu câu


def sound_key(text: str) -> str:
    """Những gì quyết định tiếng của `text` ở engine mới: chữ sau khi vá + các mục bảng đọc có mặt trong câu. Vào khoá cache,
    nên đổi luật vá hay đổi một mục chỉ làm đọc lại đúng những câu dính tới nó."""
    text, table = before_tts(text), readings()
    used = [[k, v] for k, v in table["text_overrides"].items() if k in text]
    used += [[k, v] for k, v in table["phoneme_dict"].items() if k.lower() in text.lower()]
    return text + "|" + SOUND_REV + ("|" + json.dumps(used, ensure_ascii=False) if used else "")


def lines_key(lines: list[str]) -> str:
    """Băm tiếng của cả bài. Vào dấu của wav đã ghép: đổi bảng đọc hay luật vá thì bài có chữ đó phải đọc lại."""
    return hashlib.sha1("\n".join(map(sound_key, lines)).encode("utf-8")).hexdigest()[:12]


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

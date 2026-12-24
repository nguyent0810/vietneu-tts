"""Chống đọc thừa: tiếng lòi ra sau khi hết câu, câu đọc lặp hai lần, câu bị cụt. Chỉ nhìn lời và tiếng, không biết engine nào đọc.

Áp như nhau cho mọi engine: vieneu 3.9.1 chỉ tự đọc lại câu từ ba tiếng trở xuống, câu dài vẫn cần các hàm này.
Đổi hàm hay ngưỡng ở đây thì tăng hf_voice.PROCESS_VERSION.
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np

TAIL_GAP_S, TAIL_BLOB_S = 0.40, 0.62      # ở tốc độ 1,0
SYL_MIN_S = 0.10                          # một tiếng đọc nhanh nhất còn nghe được (trung vị 0,2)
_BREAKS = re.compile(r"(?:(?<!\d)[,.:]|[,.:](?!\d)|[;!?…–—])+(?=[\s\"“”'‘’«»()\[\]]*\w)|\s-\s")


def _syllables(text: str) -> int:
    from hf_align import vi_number_syllables  # noqa: PLC0415
    text = re.sub(r"(?<=\d)\.(?=\d{3})", "", text)       # 10.000 -> 10000
    return sum(vi_number_syllables(int(w)) if w.isdecimal() else 1 for w in re.findall(r"\d+|[^\W\d]+", text))


def cut_tail(text: str, a: np.ndarray, sr: int, k: float = 1.0) -> np.ndarray:
    """Bỏ tiếng thừa cuối câu: đọc hết lời, im ~0,5-0,9 s, rồi lòi ra một hai tiếng vô nghĩa ("Các nơi không thống nhất. ... vui vẻ").
    Soát 23/12 trên 4 Long FS: 4-5% số câu, `suspect` và QA độ to đều không thấy. Chỉ cắt khi số khoảng lặng dài NHIỀU HƠN số dấu
    ngắt trong lời và phần giữ lại đủ dài để chứa hết lời; còn ngờ thì để nguyên. k = tốc độ đã áp cho audio."""
    win = max(1, int(sr * 0.01))
    n = len(a) // win
    if n < 40:
        return a
    slow = 100 / max(k, 0.1)                                # giây ở tốc độ 1,0 -> số khung 10 ms
    mono = a if a.ndim == 1 else a.mean(axis=1)
    rms = np.sqrt((mono[: n * win].reshape(n, win) ** 2).mean(axis=1) + 1e-12)
    loud = np.flatnonzero(rms > np.percentile(rms, 95) * 10 ** (-32 / 20))
    gaps = np.flatnonzero(np.diff(loud) - 1 >= TAIL_GAP_S * slow)
    parts = [p for p in _BREAKS.split(text) if re.search(r"\w", p)]
    if not parts or len(gaps) < len(parts):                 # mỗi dấu ngắt được một khoảng lặng
        return a
    end, start = loud[gaps[-1]], loud[gaps[-1] + 1]
    if loud[-1] - start + 1 > TAIL_BLOB_S * slow or gaps[-1] + 1 < SYL_MIN_S * slow * _syllables(text):
        return a                                            # khúc sau dài, hoặc khúc trước không đủ chứa hết lời
    if len(parts) > 1:                                      # "..., ngày Tết.": khúc sau có thể chính là vế cuối thật
        last = _syllables(parts[-1])
        prev = gaps[-2] + 1 if len(gaps) > 1 else 0         # số khung có tiếng trước khúc liền trước
        mid = gaps[-1] + 1 - prev
        if (mid > (0.15 + 0.3 * last) * slow or mid < SYL_MIN_S * slow * last
                or prev < SYL_MIN_S * slow * sum(_syllables(p) for p in parts[:-1])):
            return a                                        # khúc liền trước không phải vế cuối
    return a[: min(len(a), (end + 1) * win + int(0.04 * sr))]


# Câu bị đọc LẶP: (giây ở tốc độ 1,0 - PACE_BASE_S) / số tiếng, chia trung vị của cùng giọng trong bài. Đo 23/12 trên các Long
# giọng nữ đang dùng (18.434 câu): hai ca đọc đôi đã nghe là 2,0-2,2; p99,9 của câu từ 7 tiếng là 1,47; quá 1,6 có 28 câu.
PACE_MAX, PACE_BASE_S = 1.6, 0.35
PACE_EXTRA_S = 0.6                        # phải thừa chừng này giây: câu 1-3 tiếng chỉ cần ngân dài là tỉ lệ đã vọt
PACE_MIN_LINES = 8                        # ít câu hơn thì trung vị không đáng tin: không xét
PACE_RETRIES = 3
PACE_FLOOR = 0.45                         # bản đọc lại ngắn hơn chừng này của thời lượng dự kiến là cụt (41.000 câu cũ từ 2 tiếng: 2 câu dưới mức)


def pace_syllables(text: str) -> int:
    """Số tiếng đọc ra: số theo cách đọc Việt (1984 = 7), "5,1" và "30/1" có thêm một tiếng ở dấu, tên Pali đếm cụm nguyên âm."""
    n = _syllables(re.sub(r"[^\W\d_]+", " ", text)) + len(re.findall(r"(?<=\d)[,/](?=\d)", text))
    for w in re.findall(r"[^\W\d_]+", text):
        plain = "".join(c for c in unicodedata.normalize("NFD", w.lower()) if unicodedata.category(c) != "Mn")
        n += max(1, len(re.findall(r"[aeiouy]+", plain)))
    return n


def pace_medians(rows: list[tuple[str, float, tuple]]) -> dict[tuple, float]:
    """{nhóm giọng: giây mỗi tiếng}. rows = (lời đọc, giây ở tốc độ 1,0, nhóm). Nhóm ít câu thì dùng trung vị cả bài."""
    by: dict[tuple, list[float]] = {}
    for text, secs, group in rows:
        if (n := pace_syllables(text)) >= 4:
            by.setdefault(group, []).append((secs - PACE_BASE_S) / n)
    every = [x for v in by.values() for x in v]
    if len(every) < PACE_MIN_LINES:
        return {}
    return {g: float(np.median(by[g] if len(by.get(g, [])) >= PACE_MIN_LINES else every)) for g in {r[2] for r in rows}}


def pace_ratio(text: str, secs: float, median: float | None) -> tuple[float, bool]:
    """(chậm gấp mấy lần trung vị, có nghi đọc lặp). Chỉ bắt được câu bị đọc đôi; chen vài tiếng vào câu dài thì tỉ lệ chỉ ~1,1."""
    n = pace_syllables(text)
    if not median or median <= 0 or not n:
        return 0.0, False
    ratio = (secs - PACE_BASE_S) / n / median
    return ratio, ratio > PACE_MAX and secs - PACE_BASE_S - n * median > PACE_EXTRA_S


def pace_too_short(text: str, secs: float, median: float) -> bool:
    """Bản đọc bị cụt. So cả thời lượng chứ không so `pace_ratio`: câu 2-3 tiếng đọc đủ vẫn chỉ có tỉ lệ 0,44-0,6."""
    n = pace_syllables(text)
    return secs < (PACE_FLOOR if n > 1 else 0.3) * (PACE_BASE_S + n * median)

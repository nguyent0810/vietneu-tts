"""Bộ lọc nhiễu đề nóng: video phát trực tiếp và video tổng hợp/playlist (PO 14/12, #778).

Danh sách nằm ở `intel/data/noise_filter.json` (dữ liệu, không phải code). Hai chỗ dùng:
- `yt_api.parse_videos`: bỏ video có `snippet.liveBroadcastContent` thuộc `live_broadcast_drop` (đang/sắp phát);
- `topics.score_channel` + `topics.top_breakouts`: bỏ video đối thủ có tiêu đề khớp `live_title_markers` hay
  `compilation_markers` (buổi phát trực tiếp đã kết thúc vẫn mang dấu "LIVE"/"trực tiếp" trên tiêu đề).

Truyện/phim nối tiếp (#897: "Phong Thủy Chi Vương ... Tập 668" là truyện mạng, không phải đề phong thủy): `serial_stems`
+ `serial` loại mọi tín hiệu (video, gợi ý, Trends) có dấu tập ("tập 668", "phần 2", "chap 12", "ep 3"), và cả các cụm
cùng một tên nối tiếp có >= 3 biến thể chỉ khác số cuối ("phong thủy chi vương 712/694/695" -> loại luôn cụm trần
"phong thủy chi vương"). Số dạng năm (19xx/20xx) và số sau từ chỉ ngày giờ ("tháng 12", "ngày 17") không tính là số tập.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from . import config

_KEYS = ("live_broadcast_drop", "live_title_markers", "compilation_markers")


@lru_cache(maxsize=1)
def data() -> dict:
    raw = config.data_file("noise_filter") or {}
    for key in _KEYS:
        words = raw.get(key)
        if not isinstance(words, list) or not words or not all(isinstance(w, str) and w.strip() for w in words):
            raise config.ConfigError(f"intel/data/noise_filter.json: {key} phải là danh sách chuỗi không rỗng")
    return raw


@lru_cache(maxsize=4)
def _patterns(key: str) -> tuple[re.Pattern, ...]:
    """Khớp nguyên cụm theo từ, không phân biệt hoa thường, phân biệt dấu. Ranh giới từ chỉ đặt ở đầu/cuối là chữ-số:
    dấu không phải chữ như "🔴" khớp cả khi viết liền ("🔴Tụng kinh", "Tụng kinh🔴")."""
    out = []
    for word in data()[key]:
        word = unicodedata.normalize("NFC", word.strip()).casefold()
        head = r"(?<!\w)" if re.match(r"\w", word) else ""
        tail = r"(?!\w)" if re.search(r"\w$", word) else ""
        out.append(re.compile(head + re.escape(word) + tail))
    return tuple(out)


def live_drop() -> frozenset[str]:
    return frozenset(data()["live_broadcast_drop"])


def reason(title: str) -> str | None:
    """'live' | 'compilation' nếu tiêu đề là nhiễu, None nếu sạch."""
    folded = " ".join(unicodedata.normalize("NFC", title or "").split()).casefold()   # gom khoảng trắng: "Tổng  hợp"
    for name, key in (("live", "live_title_markers"), ("compilation", "compilation_markers")):
        if any(pattern.search(folded) for pattern in _patterns(key)):
            return name
    return None


# ---------------- truyện / phim nối tiếp (#897) ----------------
SERIAL_MIN_VARIANTS = 3
_EPISODE = re.compile(r"(?<!\w)(?:tập|phần|chap(?:ter)?|ep(?:isode)?)\.?\s*\d+(?!\w)")
_TRAILING = re.compile(r"^(.*?)(?:\s+(?:tập|phần|chap(?:ter)?|ep(?:isode)?)\.?)?\s+(\d{1,4})$")
# số đứng sau các từ này là ngày/tháng/thứ hạng, không phải số tập ("tử vi ngày 17 tháng 12", "top 5")
_COUNTING = re.compile(r"(?<!\w)(?:tháng|ngày|năm|mùng|mồng|giờ|tuổi|số|top|lớp|thứ|kỷ|tuần|quý|đời)$")
_SEPARATORS = ("-", "–", "—", "|", ":", ",")


def _fold(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text or "").split()).casefold()


def _serial_number(folded: str) -> tuple[str, str] | None:
    """(tên, số) nếu cụm kết thúc bằng một số kiểu số tập; None nếu không (số năm / số ngày tháng không tính)."""
    match = _TRAILING.match(folded)
    if not match:
        return None
    stem, number = match.group(1).strip(" " + "".join(_SEPARATORS)), match.group(2)
    if not stem or _COUNTING.search(stem) or (len(number) == 4 and number[:2] in ("19", "20")):
        return None
    return stem, number


def serial_stems(texts) -> frozenset[str]:
    """Tên nối tiếp trong một lô cụm: tên có >= SERIAL_MIN_VARIANTS biến thể chỉ khác số cuối."""
    numbers: dict[str, set[str]] = {}
    for text in texts:
        hit = _serial_number(_fold(text))
        if hit:
            numbers.setdefault(hit[0], set()).add(hit[1])
    return frozenset(stem for stem, seen in numbers.items() if len(seen) >= SERIAL_MIN_VARIANTS)


def serial(text: str, stems: frozenset[str] = frozenset()) -> bool:
    """True nếu cụm/tiêu đề là truyện, phim nối tiếp: có dấu tập, hoặc thuộc một tên nối tiếp trong `stems` (đúng tên,
    tên + số, hay tên + dấu ngăn như "Tên - phụ đề")."""
    folded = _fold(text)
    if _EPISODE.search(folded):
        return True
    hit = _serial_number(folded)
    if hit and hit[0] in stems:
        return True
    return any(folded == stem or (folded.startswith(stem) and folded[len(stem):].lstrip().startswith(_SEPARATORS))
               for stem in stems)

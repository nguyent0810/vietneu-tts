"""Bộ lọc nhiễu đề nóng: video phát trực tiếp và video tổng hợp/playlist (PO 14/12, #778).

Danh sách nằm ở `intel/data/noise_filter.json` (dữ liệu, không phải code). Hai chỗ dùng:
- `yt_api.parse_videos`: bỏ video có `snippet.liveBroadcastContent` thuộc `live_broadcast_drop` (đang/sắp phát);
- `topics.score_channel` + `topics.top_breakouts`: bỏ video đối thủ có tiêu đề khớp `live_title_markers` hay
  `compilation_markers` (buổi phát trực tiếp đã kết thúc vẫn mang dấu "LIVE"/"trực tiếp" trên tiêu đề).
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

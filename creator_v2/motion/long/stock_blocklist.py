"""Danh sách cấm có phạm vi cho các bộ tìm stock của MIM/CK/CL (#984).

Đọc `library/media_blocklist.json` (cùng file BUD/FS dùng, định dạng `entries` có `scope`, `kind`, `value`). Phạm vi áp dụng:
CHỈ mục ghi đúng tên kênh của topic (`mim`, `ck`, `cl`; kênh lấy từ `data/long/<topic>/spec.json`). Mục `all` hiện do FS/BUD
viết cho kênh của họ (cờ quốc gia, thuốc lá): KHÔNG áp cho MIM/CK/CL, vì đó là quyết định nội dung của từng kênh. Muốn chặn cho
kênh mình thì thêm mục với scope là tên kênh (từ gốc repo: `python tools/long/media_plan.py blocklist add cl "<cụm | id>" --why "..."`).
Hiện chưa có mục nào cho ba kênh, nên bước này chưa loại gì cho tới khi Lead thêm mục.
Chỉ THÊM một bước loại cho `pexels.py`, `coverr.py`, `pixabay.py`; không thay bộ lọc có sẵn (`ban.txt` của topic vẫn như cũ).
File thiếu hoặc hỏng: bỏ qua và in một cảnh báo (không dừng tìm kiếm). `MEDIA_BLOCKLIST=<file>` đổi file (test). Chỉ thư viện chuẩn.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_warned: set = set()


def blocklist_path(repo: Path | None = None) -> Path:
    env = os.environ.get("MEDIA_BLOCKLIST")
    return Path(env) if env else Path(repo or ROOT.parent) / "library" / "media_blocklist.json"


def topic_channel(topic: str, root: Path | None = None) -> str | None:
    try:
        spec = json.loads((Path(root or ROOT) / "data" / "long" / topic / "spec.json").read_text(encoding="utf-8"))
        return str(spec.get("channel") or "").strip().lower() or None
    except (OSError, ValueError, AttributeError):
        return None


def load(channel: str | None, path: Path | None = None, include_all: bool = False) -> list[dict]:
    """Các mục có phạm vi đúng `channel` (thêm mục `all` chỉ khi `include_all=True`). Lỗi đọc: [] kèm một cảnh báo."""
    p = Path(path) if path else blocklist_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        entries = [e for e in data.get("entries") or [] if isinstance(e, dict) and e.get("value")]
    except FileNotFoundError:
        return []
    except (OSError, ValueError, AttributeError) as exc:
        if str(p) not in _warned:
            _warned.add(str(p))
            print(f"! Không đọc được danh sách cấm ({type(exc).__name__}): bỏ qua bước loại theo danh sách", file=sys.stderr)
        return []
    scopes = ({"all"} if include_all else set()) | ({str(channel).lower()} if channel else set())
    return [e for e in entries if str(e.get("scope", "all")).lower() in scopes]


def _has(text: str, term: str) -> bool:
    return bool(re.search(rf"(?<!\w){re.escape(term.lower())}(?!\w)", re.sub(r"[-_./:]+", " ", str(text).lower())))


def query_blocked(entries: list[dict], query: str) -> str | None:
    for e in entries:
        if e.get("kind", "query") == "query" and _has(query, str(e["value"])):
            return str(e.get("why") or e["value"])
    return None


def hit_blocked(entries: list[dict], ids, text: str = "") -> str | None:
    """`ids`: các dạng id của một kết quả (vd "pexels:123"). `text`: tiêu đề/tag/slug để khớp mục `caption`."""
    want = {str(i).lower() for i in ids}
    for e in entries:
        kind, val = e.get("kind", "query"), str(e["value"])
        if kind == "id" and val.lower() in want:
            return str(e.get("why") or val)
        if kind == "caption" and _has(text, val):
            return str(e.get("why") or val)
    return None


def for_topic(topic: str) -> list[dict]:
    """Mục cấm áp cho topic (chỉ mục ghi đúng kênh của topic, không lấy mục `all`). Không bao giờ ném lỗi."""
    try:
        return load(topic_channel(topic))
    except Exception:   # noqa: BLE001
        return []

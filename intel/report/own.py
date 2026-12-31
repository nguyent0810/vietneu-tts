"""Số nhà: video công khai của kênh mình được bao nhiêu view, để đọc cạnh đề nóng (#642 phần không cần Analytics).

Chỉ view công khai, không có CTR hay giữ chân. View là số trọn đời tại lần chụp gần nhất, nên chỉ so các bài 2–60 ngày tuổi:
trẻ hơn thì chưa kịp phân phối, già hơn thì cộng dồn lâu. Dưới `MIN_N` bài thì không in trung vị.

`summary` chạy lúc dựng báo cáo ngày (có DB) và ghi vào JSON công khai; `entry_line`, `section` chạy lúc dựng bản tin (chỉ có
JSON). Nhóm theo chủ đề là regex `intel.brief.own_groups` của kênh; kênh có tiêu đề không chia được bằng chữ (BUD, VSD) thì
bỏ trống, khi đó chỉ so Short với Long và bài cùng đề.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from statistics import median

from .. import config
from ..score import novelty, topics
from ..store import iso

MIN_AGE, MAX_AGE, RECENT = timedelta(days=2), timedelta(days=60), timedelta(days=14)
MIN_N = 3
TOP = 3
SAME_MAX = 2
MOVE = 1.5                      # trung vị 14 ngày gần đây hơn/kém phần còn lại từ ngần này lần mới nói lên/xuống
FORMAT_NAME = {"short": "Short", "long": "Long"}


def _rows(conn: sqlite3.Connection, kenh: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT v.video_id, v.title, v.published_at, v.format, s.views FROM video v JOIN channel c ON c.channel_id = v.channel_id "
        "JOIN own_video_snapshot s ON s.video_id = v.video_id AND s.captured_at = "
        "(SELECT MAX(x.captured_at) FROM own_video_snapshot x WHERE x.video_id = v.video_id) "
        "WHERE c.kenh = ? AND v.privacy_status = 'public' AND s.privacy_status = 'public' AND v.published_at IS NOT NULL "
        "ORDER BY v.published_at DESC, v.video_id", (kenh,)).fetchall()


def group_of(title: str, cfg: config.IntelConfig) -> str:
    return next((group.ten for group in cfg.brief.own_groups if group.mau.search(title)), "")


def _stat(name: str, fmt: str, rows: list, recent_from: str) -> dict:
    new = [row["views"] for row in rows if row["published_at"] >= recent_from]
    old = [row["views"] for row in rows if row["published_at"] < recent_from]
    return {"ten": name, "format": fmt, "n": len(rows), "median": int(median(row["views"] for row in rows)),
            "new_n": len(new), "new_median": int(median(new)) if new else None,
            "old_n": len(old), "old_median": int(median(old)) if old else None}


def summary(conn: sqlite3.Connection, cfg: config.IntelConfig, now: datetime, outside: dict[str, str]) -> dict:
    """`outside` = {video_id đối thủ: tiêu đề} của các đề trong báo cáo hôm nay."""
    rows = _rows(conn, cfg.kenh)
    recent_from = iso(now - RECENT)
    window = [row for row in rows if iso(now - MAX_AGE) <= row["published_at"] <= iso(now - MIN_AGE) and row["format"] in FORMAT_NAME]
    buckets: dict[tuple[str, str], list] = {}
    for row in window:
        buckets.setdefault(("", row["format"]), []).append(row)
        name = group_of(row["title"], cfg)
        if name:
            buckets.setdefault((name, row["format"]), []).append(row)
    stats = [_stat(name, fmt, items, recent_from) for (name, fmt), items in buckets.items() if len(items) >= MIN_N]
    stats.sort(key=lambda s: (s["ten"] != "", s["format"] != "short", -s["median"], s["ten"]))
    best = sorted((row for row in window if row["published_at"] >= recent_from), key=lambda row: (-row["views"], row["video_id"]))[:TOP]

    generic = novelty.generic_bigrams([row["title"] for row in rows])
    normal = [(topics.normalize(row["title"], cfg.kenh), row) for row in rows]
    same = {}
    for video_id, title in outside.items():
        wanted = topics.normalize(title, cfg.kenh)
        hits, by = [row for text, row in normal if topics.same_topic(wanted, text, generic)], "đề"
        name = group_of(title, cfg)
        if not hits and name:                   # không bài nào trùng đề: bài mạnh nhất cùng nhóm vẫn cho biết nhóm có người xem
            hits, by = [row for row in window if group_of(row["title"], cfg) == name], "nhóm"
        if hits:
            hits.sort(key=lambda row: (-row["views"], row["video_id"]))
            same[video_id] = {"by": by, "n": len(hits), "top": [_video(row, now) for row in hits[:SAME_MAX]]}
    return {"stats": stats, "best": [_video(row, now) for row in best], "same": same}


def _video(row: sqlite3.Row, now: datetime) -> dict:
    age = now - datetime.fromisoformat(row["published_at"].replace("Z", "+00:00"))
    return {"video_id": row["video_id"], "title": row["title"], "views": row["views"], "age_days": max(0, age.days)}


# ---------------- in trong bản tin (đầu vào là JSON của báo cáo ngày) ----------------
def _num(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def _stats_of(data: object) -> list[dict]:
    stats = data.get("stats") if isinstance(data, dict) else None
    return [s for s in stats if isinstance(s, dict) and isinstance(s.get("median"), int) and isinstance(s.get("ten"), str)
            and s.get("format") in FORMAT_NAME] if isinstance(stats, list) else []


def _videos_of(items: object) -> list[dict]:
    return [v for v in items if isinstance(v, dict) and isinstance(v.get("video_id"), str) and isinstance(v.get("views"), int)
            and isinstance(v.get("age_days"), int) and isinstance(v.get("title"), str)] if isinstance(items, list) else []


def entry_line(data: object, video_id: str, title: str, cfg: config.IntelConfig) -> str:
    """'nhóm bàn thờ, cúng: Short 6 bài, trung vị 2.300; cùng đề 2 bài, cao nhất 12.000 view (link, 9 ngày)' | ''."""
    parts = []
    name = group_of(title, cfg)
    mine = [f"{FORMAT_NAME[s['format']]} {s['n']} bài, trung vị {_num(s['median'])} view" for s in _stats_of(data) if name and s["ten"] == name]
    if mine:
        parts.append(f"nhóm {name}: " + ", ".join(mine))
    same = data.get("same") if isinstance(data, dict) else None
    hit = same.get(video_id) if isinstance(same, dict) else None
    top = _videos_of(hit.get("top")) if isinstance(hit, dict) else []
    if top:
        what = "cùng nhóm" if hit.get("by") == "nhóm" else "cùng đề"
        parts.append(f"{what} {hit.get('n', len(top))} bài, cao nhất [{_num(top[0]['views'])} view](https://youtu.be/{top[0]['video_id']}) "
                     f"({top[0]['age_days']} ngày tuổi)")
    return "; ".join(parts)


def _move(stat: dict) -> str:
    new, old = stat.get("new_median"), stat.get("old_median")
    if not isinstance(new, int) or not isinstance(old, int) or min(stat.get("new_n") or 0, stat.get("old_n") or 0) < MIN_N:
        return ""
    if new >= MOVE * max(old, 1):
        return f", 14 ngày gần đây lên {_num(new)}"
    if old >= MOVE * max(new, 1):
        return f", 14 ngày gần đây xuống {_num(new)}"
    return ""


def section(data: object, title) -> list[str]:
    """Mục "Kênh mình". `title` = hàm làm sạch tiêu đề của bản tin."""
    stats, best = _stats_of(data), _videos_of(data.get("best") if isinstance(data, dict) else None)
    if not stats and not best:
        return []
    whole = [s for s in stats if not s["ten"]]
    lines = ["", "**Kênh mình** (bài 2–60 ngày tuổi, trung vị view)"
             + (": " + "; ".join(f"{FORMAT_NAME[s['format']]} {_num(s['median'])} ({s['n']} bài{_move(s)})" for s in whole) if whole else "")]
    lines += [f"- {s['ten']}, {FORMAT_NAME[s['format']]}: {_num(s['median'])} ({s['n']} bài{_move(s)})" for s in stats if s["ten"]]
    if best:
        lines.append("- Cao nhất 14 ngày: " + "; ".join(
            f"[{title(v['title'], 50)}](https://youtu.be/{v['video_id']}) {_num(v['views'])}" for v in best))
    return lines

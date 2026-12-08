"""Bộ theo dõi đối thủ: bảng `competitor` = danh sách cố định trong hồ sơ kênh + kênh tự dò (yt_api.discover).

Trạng thái (migration 0004): chỉ 'active' được feeds/radar/top_breakouts đọc. 'muted' = Lead tắt (giữ dữ liệu),
'rejected' = bộ lọc liên quan loại lúc dò (`note` ghi lý do, giữ dòng để không kiểm lại).

Bộ lọc liên quan (T6, ticket 183): `relevance` chấm <= 20 tiêu đề gần nhất của kênh ứng viên theo từ khoá ngách của
hồ sơ kênh (niche_regex + seeds) và từ cấm ngách (`intel/data/competitor_filter.json`).
"""
from __future__ import annotations

import re
import statistics
from datetime import timedelta
from functools import lru_cache

from .. import config
from ..store import iso
from .base import Ctx

MIN_MATCH = 0.40            # >= 40% tiêu đề khớp ngách
MAX_OFF = 0.20              # <= 20% tiêu đề dính từ cấm
VET_TITLES = 20             # số tiêu đề gần nhất đem chấm
VET_MIN_KNOWN = 5           # dọn lần đầu: kênh có ít hơn chừng này tiêu đề thì chưa đủ dữ liệu để xử
_PLACEHOLDER = {"private video", "deleted video"}     # playlistItems trả tiêu đề này cho video riêng tư/đã xoá


@lru_cache(maxsize=1)
def _filter() -> dict:
    data = config.data_file("competitor_filter") or {}
    for key in ("title_terms", "name_terms"):
        words = data.get(key)
        if not isinstance(words, list) or not words or not all(isinstance(w, str) and w.strip() for w in words):
            raise config.ConfigError(f"intel/data/competitor_filter.json: {key} phải là danh sách chuỗi không rỗng")
    return data


@lru_cache(maxsize=64)
def _terms(words: tuple[str, ...]) -> tuple[tuple[str, re.Pattern], ...]:
    """Khớp nguyên cụm theo từ, không phân biệt hoa thường, phân biệt dấu."""
    return tuple((word, re.compile(r"(?<!\w)" + re.escape(word.casefold()) + r"(?!\w)")) for word in words)


def _hits(text: str, terms) -> list[str]:
    folded = (text or "").casefold()
    return [word for word, pattern in terms if pattern.search(folded)]


def clean_titles(titles) -> list[str]:
    out = []
    for title in titles:
        title = " ".join((title or "").split())
        if title and title.casefold() not in _PLACEHOLDER:
            out.append(title)
    return out[:VET_TITLES]


def relevance(cfg, titles, name: str = "") -> dict:
    """Chấm một kênh ứng viên. Thuần, tất định. Trả {"ok", "n", "match", "off", "reason"}.

    Khớp ngách: niche_regex của hồ sơ HOẶC một cụm seeds (nguyên cụm theo từ). Từ cấm: `title_terms`. Tên kênh dính
    `name_terms` (báo tổng hợp, nhạc, game…) thì loại thẳng dù tiêu đề có khớp."""
    data = _filter()
    titles = clean_titles(titles)
    seeds = _terms(tuple(cfg.seeds))
    banned = _terms(tuple(data["title_terms"]))
    match = sum(1 for t in titles if cfg.niche_match(t) or _hits(t, seeds))
    off_words: dict[str, int] = {}
    off = 0
    for title in titles:
        found = _hits(title, banned)
        if found:
            off += 1
            for word in found:
                off_words[word] = off_words.get(word, 0) + 1
    n = len(titles)
    out = {"n": n, "match": match, "off": off, "ok": False, "reason": ""}
    name_hit = _hits(name, _terms(tuple(data["name_terms"])))
    if name_hit:
        out["reason"] = f"tên kênh dính từ cấm: {', '.join(name_hit)}"
    elif not n:
        out["reason"] = "không có tiêu đề nào để chấm"
    elif match / n < MIN_MATCH:
        out["reason"] = f"khớp ngách {match}/{n} ({match * 100 // n}%) < {int(MIN_MATCH * 100)}%"
    elif off / n > MAX_OFF:
        top = sorted(off_words, key=lambda w: (-off_words[w], w))[:3]
        out["reason"] = f"từ cấm {off}/{n} ({off * 100 // n}%) > {int(MAX_OFF * 100)}%: {', '.join(top)}"
    else:
        out["ok"] = True
        out["reason"] = f"khớp {match}/{n}, cấm {off}/{n}"
    return out


def known_titles(conn, channel_id: str, limit: int = VET_TITLES) -> list[str]:
    """Tiêu đề gần nhất của một kênh đối thủ đã có trong `ext_video` (không tốn quota)."""
    return [row[0] for row in conn.execute(
        "SELECT title FROM ext_video WHERE channel_id = ? AND title != '' "
        "ORDER BY COALESCE(published_at, '') DESC, video_id LIMIT ?", (channel_id, limit))]


# ---------------- đồng bộ + đọc ----------------
def upsert_fixed(conn, kenh: str, channel_id: str, name: str | None, handle: str | None, stamp: str) -> None:
    """Đối thủ cố định: dòng mới 'active'; dòng có sẵn chuyển origin 'fixed', bỏ 'rejected' nhưng GIỮ 'muted' của Lead."""
    conn.execute(
        "INSERT INTO competitor (kenh, channel_id, name, handle, origin, status, first_seen_at) "
        "VALUES (?, ?, ?, ?, 'fixed', 'active', ?) "
        "ON CONFLICT(kenh, channel_id) DO UPDATE SET name = COALESCE(excluded.name, competitor.name), origin = 'fixed', "
        "handle = COALESCE(excluded.handle, competitor.handle), "
        "status = CASE WHEN competitor.status = 'rejected' THEN 'active' ELSE competitor.status END",
        (kenh, channel_id, name, handle, stamp))


def sync_fixed(ctx: Ctx) -> int:
    """Đưa đối thủ cố định (đã có channel_id) từ hồ sơ kênh vào DB. Mục chỉ có handle chờ yt_api.resolve_handles."""
    count = 0
    for kenh, cfg in sorted(ctx.configs.items()):
        for item in cfg.competitors.fixed:
            if "channel_id" not in item:
                continue
            upsert_fixed(ctx.conn, kenh, item["channel_id"], item["name"], item.get("handle"), ctx.stamp)
            count += 1
    return count


def active(ctx: Ctx, kenh: str | None = None) -> list:
    sql = "SELECT kenh, channel_id, name, last_checked_at FROM competitor WHERE status = 'active'"
    params: tuple = ()
    if kenh:
        sql, params = sql + " AND kenh = ?", (kenh,)
    return ctx.conn.execute(sql + " ORDER BY kenh, channel_id", params).fetchall()


def channel_ids(ctx: Ctx) -> list[str]:
    """channel_id không trùng của mọi đối thủ đang theo dõi (một kênh có thể là đối thủ của hai kênh mình)."""
    return [row[0] for row in ctx.conn.execute(
        "SELECT DISTINCT channel_id FROM competitor WHERE status = 'active' ORDER BY channel_id")]


# ---------------- lệnh Lead ----------------
class NotFound(LookupError):
    pass


def _find(conn, kenh: str, ident: str) -> list[str]:
    if ident.startswith("@"):
        rows = conn.execute("SELECT channel_id FROM competitor WHERE kenh = ? AND handle = ? COLLATE NOCASE", (kenh, ident))
    else:
        rows = conn.execute("SELECT channel_id FROM competitor WHERE kenh = ? AND channel_id = ?", (kenh, ident))
    return [row[0] for row in rows]


def set_status(conn, kenh: str, ident: str, status: str, stamp: str) -> int:
    """mute/unmute theo channel_id hoặc @handle; không xoá dữ liệu. Handle còn chờ resolve: mute = bỏ khỏi hàng chờ."""
    if status not in ("muted", "active"):
        raise ValueError(status)
    ids = _find(conn, kenh, ident)
    if not ids and ident.startswith("@") and status == "muted":
        gone = conn.execute("DELETE FROM competitor_pending WHERE kenh = ? AND handle = ?", (kenh, ident)).rowcount
        if gone:
            return gone
    if not ids:
        raise NotFound(f"{kenh}: không có đối thủ {ident}")
    for channel_id in ids:
        conn.execute("UPDATE competitor SET status = ?, note = ? WHERE kenh = ? AND channel_id = ?",
                     (status, f"{'mute' if status == 'muted' else 'unmute'} tay {stamp[:10]}", kenh, channel_id))
    return len(ids)


def add(conn, kenh: str, ident: str, name: str | None, stamp: str) -> str:
    """Thêm đối thủ cố định do Lead chọn (bật lại cả khi đang muted/rejected).
    channel_id -> vào bảng ngay; @handle chưa biết -> hàng chờ `competitor_pending`, `yt_api.resolve_handles` đổi ở vòng sau."""
    if config._CHANNEL_ID.match(ident):
        ids, handle = [ident], None
    elif config._HANDLE.match(ident):
        ids, handle = _find(conn, kenh, ident), ident
    else:
        raise ValueError(f"{ident!r} không phải channel_id (UC… 24 ký tự) hay @handle")
    if not ids:
        conn.execute("INSERT INTO competitor_pending (kenh, handle, name, added_at, force_active) VALUES (?, ?, ?, ?, 1) "
                     "ON CONFLICT(kenh, handle) DO UPDATE SET name = COALESCE(excluded.name, competitor_pending.name), "
                     "force_active = 1, last_tried_at = NULL",
                     (kenh, ident, name, stamp))
        return "pending"
    for channel_id in ids:
        upsert_fixed(conn, kenh, channel_id, name, handle, stamp)
        conn.execute("UPDATE competitor SET status = 'active', note = ? WHERE kenh = ? AND channel_id = ?",
                     (f"add tay {stamp[:10]}", kenh, channel_id))
    return "active"


def table(conn, now, kenh: str | None = None) -> list[dict]:
    """Bảng cho Lead: tên, origin, status, số video 28 ngày, trung vị view (snapshot mới nhất từng video); kèm handle chờ."""
    since, until = iso(now - timedelta(days=28)), iso(now)
    rows = conn.execute("SELECT kenh, channel_id, name, handle, origin, status, note FROM competitor"
                        + (" WHERE kenh = ?" if kenh else "") + " ORDER BY kenh, status, name, channel_id",
                        (kenh,) if kenh else ()).fetchall()
    out = []
    for row in rows:
        views = [r[0] for r in conn.execute(
            "SELECT (SELECT s.views FROM ext_video_snapshot s WHERE s.video_id = v.video_id AND s.captured_at <= ? "
            "ORDER BY s.captured_at DESC LIMIT 1) "
            "FROM ext_video v WHERE v.channel_id = ? AND v.title != '' AND v.published_at >= ? AND v.published_at <= ?",
            (until, row["channel_id"], since, until))]
        seen = [v for v in views if v is not None]
        out.append({"kenh": row["kenh"], "channel_id": row["channel_id"], "name": row["name"] or row["handle"] or "",
                    "origin": row["origin"], "status": row["status"], "videos_28d": len(views),
                    "median_views": int(statistics.median(seen)) if seen else None, "note": row["note"] or ""})
    for row in conn.execute("SELECT kenh, handle, name, note FROM competitor_pending" + (" WHERE kenh = ?" if kenh else "")
                            + " ORDER BY kenh, handle", (kenh,) if kenh else ()):
        out.append({"kenh": row["kenh"], "channel_id": row["handle"], "name": row["name"] or row["handle"], "origin": "fixed",
                    "status": "pending", "videos_28d": 0, "median_views": None, "note": row["note"] or "chờ resolve"})
    return out


def _cut(text: object, width: int) -> str:
    text = "" if text is None else str(text)
    return text if len(text) <= width else text[:width - 1] + "…"


def render(rows: list[dict], columns: list[tuple[str, str, int]]) -> str:
    """Bảng chữ gọn: columns = [(khoá, tiêu đề, độ rộng tối đa)]."""
    if not rows:
        return "(trống)"
    cells = [[_cut(row.get(key), width) for key, _, width in columns] for row in rows]
    widths = [max(len(head), *(len(cell[i]) for cell in cells)) for i, (_, head, _) in enumerate(columns)]
    lines = ["  ".join(head.ljust(widths[i]) for i, (_, head, _) in enumerate(columns)).rstrip(),
             "  ".join("-" * w for w in widths)]
    lines += ["  ".join(cell[i].ljust(widths[i]) for i in range(len(columns))).rstrip() for cell in cells]
    return "\n".join(lines)


LIST_COLUMNS = [("kenh", "kenh", 4), ("name", "tên", 28), ("channel_id", "channel_id", 24), ("origin", "origin", 6),
                ("status", "status", 8), ("videos_28d", "video28", 7), ("median_views", "tv_view", 9), ("note", "ghi chú", 40)]


# ---------------- dọn lần đầu (ticket 183 mục 4) ----------------
def cleanup_plan(conn, configs: dict, kenh: str | None = None, fetch=None) -> list[dict]:
    """Chấm lại mọi đối thủ origin 'auto' đang 'active'. Tiêu đề lấy ở `ext_video` (0 quota); thiếu thì gọi `fetch(channel_id)`
    nếu có (playlistItems, 1 đơn vị; không gọi cho kênh đã trượt vì tên). Không ghi gì: trả kế hoạch [{..., "action": "mute" | "keep" | "skip"}]."""
    rows = conn.execute("SELECT kenh, channel_id, name FROM competitor WHERE origin = 'auto' AND status = 'active'"
                        + (" AND kenh = ?" if kenh else "") + " ORDER BY kenh, name, channel_id", (kenh,) if kenh else ()).fetchall()
    plan = []
    for row in rows:
        cfg = configs.get(row["kenh"])
        if cfg is None:
            continue
        titles = known_titles(conn, row["channel_id"])
        name_hit = _hits(row["name"] or "", _terms(tuple(_filter()["name_terms"])))
        if len(clean_titles(titles)) < VET_MIN_KNOWN and fetch is not None and not name_hit:
            fetched = fetch(row["channel_id"])     # lỗi mạng/quota trả []: giữ tiêu đề đã có trong DB
            if clean_titles(fetched):
                titles = fetched
        score = relevance(cfg, titles, row["name"] or "")
        action = "keep" if score["ok"] else "mute"
        if not score["ok"] and score["n"] < VET_MIN_KNOWN and not score["reason"].startswith("tên kênh"):
            action, score["reason"] = "skip", f"chỉ {score['n']} tiêu đề, chưa đủ để xử ({score['reason']})"
        plan.append({"kenh": row["kenh"], "channel_id": row["channel_id"], "name": row["name"] or "", "n": score["n"],
                     "match": f"{score['match']}/{score['n']}", "off": f"{score['off']}/{score['n']}", "action": action,
                     "reason": score["reason"]})
    return plan


def apply_cleanup(conn, plan: list[dict], stamp: str) -> int:
    count = 0
    for item in plan:
        if item["action"] == "mute":
            count += conn.execute(
                "UPDATE competitor SET status = 'muted', note = ? WHERE kenh = ? AND channel_id = ? AND status = 'active'",
                (f"dọn {stamp[:10]}: {item['reason']}"[:300], item["kenh"], item["channel_id"])).rowcount
    return count


CLEANUP_COLUMNS = [("kenh", "kenh", 4), ("action", "xử", 4), ("name", "tên", 28), ("channel_id", "channel_id", 24),
                   ("match", "khớp", 5), ("off", "cấm", 5), ("reason", "lý do", 60)]

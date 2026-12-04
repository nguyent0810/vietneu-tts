"""Bộ theo dõi đối thủ: bảng `competitor` = danh sách cố định trong hồ sơ kênh + kênh tự dò (yt_api.discover)."""
from __future__ import annotations

from .base import Ctx


def sync_fixed(ctx: Ctx) -> int:
    """Đưa đối thủ cố định (đã có channel_id) từ hồ sơ kênh vào DB. Mục chỉ có handle chờ yt_api.resolve_handles."""
    count = 0
    for kenh, cfg in sorted(ctx.configs.items()):
        for item in cfg.competitors.fixed:
            if "channel_id" not in item:
                continue
            ctx.conn.execute(
                "INSERT INTO competitor (kenh, channel_id, name, handle, origin, status, first_seen_at) "
                "VALUES (?, ?, ?, ?, 'fixed', 'active', ?) "
                "ON CONFLICT(kenh, channel_id) DO UPDATE SET name = excluded.name, origin = 'fixed', "
                "handle = COALESCE(excluded.handle, competitor.handle)",
                (kenh, item["channel_id"], item["name"], item.get("handle"), ctx.stamp))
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

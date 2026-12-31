"""View CÔNG KHAI của video kênh mình (Data API bằng khoá, không cần token): ghi `own_video_snapshot`.

Danh sách video do `corpus-sync` nạp mỗi sáng vào bảng `video`; ở đây chỉ hỏi những video đang ghi là công khai, 50 video
một đơn vị quota. Video dưới 14 ngày chụp như video đối thủ (cách 5,5 giờ), cũ hơn thì tuần một lần.

Video không còn trong câu trả lời (đã ẩn, đã gỡ) thì trạng thái về "chưa biết": tầng công khai coi như riêng tư, và lượt
`corpus-sync` sau sẽ hỏi lại bằng token chủ kênh.
"""
from __future__ import annotations

from datetime import timedelta

from ..store import iso
from .base import Ctx
from .yt_rss import _utc

RECENT = timedelta(days=14)
RECENT_GAP = timedelta(hours=5, minutes=30)
OLD_GAP = timedelta(days=7)


def due(ctx: Ctx) -> list[str]:
    return [row[0] for row in ctx.conn.execute(
        "SELECT v.video_id FROM video v JOIN channel c ON c.channel_id = v.channel_id "
        "LEFT JOIN (SELECT video_id, MAX(captured_at) AS last FROM own_video_snapshot GROUP BY video_id) s ON s.video_id = v.video_id "
        "WHERE v.privacy_status = 'public' AND (s.last IS NULL OR s.last <= ? OR (v.published_at >= ? AND s.last <= ?)) "
        "ORDER BY v.video_id", (iso(ctx.now - OLD_GAP), iso(ctx.now - RECENT), iso(ctx.now - RECENT_GAP)))]


def collect(ctx: Ctx, api) -> int:
    """Trả số video đã chụp. `api` là `yt_api.Api` (đã trừ sổ quota trước mỗi lượt gọi)."""
    from . import yt_api                        # nạp trễ: yt_api gọi mô-đun này
    ids, count = due(ctx), 0
    for start in range(0, len(ids), 50):
        batch = ids[start:start + 50]
        data = api.call("videos.list", {"part": "snippet,contentDetails,statistics,status", "id": ",".join(batch), "maxResults": 50})
        items = {item.get("id"): item for item in data.get("items", []) if isinstance(item, dict)}
        public = {key for key, item in items.items() if (item.get("status") or {}).get("privacyStatus") == "public"}
        for video in yt_api.parse_videos(data):
            if video["video_id"] not in public or video["video_id"] not in batch:
                continue
            ctx.conn.execute(
                "UPDATE video SET title = ?, published_at = COALESCE(?, published_at), format = COALESCE(?, format), "
                "duration_seconds = COALESCE(?, duration_seconds) WHERE video_id = ?",
                (video["title"], _utc(video["published_at"]), video["format"], video["duration_seconds"], video["video_id"]))
            ctx.conn.execute(
                "INSERT OR IGNORE INTO own_video_snapshot (video_id, captured_at, channel_id, views, likes, comments, privacy_status, source) "
                "VALUES (?, ?, ?, ?, ?, ?, 'public', 'yt_api')",
                (video["video_id"], ctx.stamp, video["channel_id"], video["views"], video["likes"], video["comments"]))
            count += 1
        if items:                               # trả rỗng cả lô thì nghi API trục trặc, không đổi trạng thái
            ctx.conn.executemany("UPDATE video SET privacy_status = NULL WHERE video_id = ?",
                                 [(video_id,) for video_id in batch if video_id not in public])
    return count

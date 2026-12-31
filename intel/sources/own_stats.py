"""View CÔNG KHAI của video kênh mình (Data API bằng khoá, không cần token): ghi `own_video_snapshot`.

Danh sách video do `corpus-sync` nạp mỗi sáng vào bảng `video`; ở đây chỉ hỏi những video đang ghi là công khai, 50 video
một đơn vị quota. Video dưới 14 ngày chụp như video đối thủ (cách 5,5 giờ), cũ hơn thì tuần một lần.

Video không còn công khai thì trạng thái về "chưa biết": tầng công khai coi như riêng tư, và lượt `corpus-sync` sau sẽ hỏi lại
bằng token chủ kênh. Video vắng trong câu trả lời thì hỏi lại một lần kèm một video mốc: mốc có mặt mà nó vẫn vắng mới tính
là đã ẩn hoặc gỡ, để một câu trả lời thiếu của API không ẩn oan cả lô.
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


def _ask(api, ids: list[str]) -> dict:
    return api.call("videos.list", {"part": "snippet,contentDetails,statistics,status", "id": ",".join(ids), "maxResults": 50})


def _privacy(data: dict) -> dict[str, str | None]:
    return {item["id"]: (item.get("status") or {}).get("privacyStatus") for item in data.get("items", []) if item.get("id")}


def _gone(ctx: Ctx, api, absent: list[str], anchor: str | None) -> list[str]:
    """Video vắng cả ở lượt hỏi lại, khi mốc chứng tỏ API trả lời bình thường."""
    if anchor is None:
        row = ctx.conn.execute(
            "SELECT v.video_id FROM video v JOIN own_video_snapshot s ON s.video_id = v.video_id WHERE v.privacy_status = 'public' "
            f"AND v.video_id NOT IN ({','.join('?' * len(absent))}) ORDER BY s.captured_at DESC, v.video_id LIMIT 1", absent).fetchone()
        anchor = row[0] if row else None
    out = []
    for start in range(0, len(absent) if anchor else 0, 49):
        part = absent[start:start + 49]
        seen = _privacy(_ask(api, [*part, anchor]))
        out += [video_id for video_id in part if seen.get(video_id) != "public"] if anchor in seen else []
    return out


def collect(ctx: Ctx, api) -> int:
    """Trả số video đã chụp. `api` là `yt_api.Api` (đã trừ sổ quota trước mỗi lượt gọi)."""
    from . import yt_api                        # nạp trễ: yt_api gọi mô-đun này
    ids, count = due(ctx), 0
    for start in range(0, len(ids), 50):
        batch = ids[start:start + 50]
        data = _ask(api, batch)
        privacy = _privacy(data)
        public = [video_id for video_id in batch if privacy.get(video_id) == "public"]
        for video in yt_api.parse_videos(data):
            if video["video_id"] not in public:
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
        absent = [video_id for video_id in batch if video_id not in privacy]
        hidden = [video_id for video_id in batch if video_id in privacy and video_id not in public]
        hidden += _gone(ctx, api, absent, public[0] if public else None) if absent else []
        ctx.conn.executemany("UPDATE video SET privacy_status = NULL WHERE video_id = ?", [(video_id,) for video_id in hidden])
    return count

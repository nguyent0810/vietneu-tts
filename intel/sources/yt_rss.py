"""RSS kênh YouTube: 15 video mới nhất + `media:statistics views` (plan 2.1).

ĐANG TẮT: robots.txt của youtube.com cấm `/feeds/videos.xml` (đọc 04/12/2026, ghi ở intel/data/sources.json). Parser giữ
lại và có test; `collect` chỉ chạy khi sổ nguồn đổi `yt_rss.tos_status` thành ok (quyết định của PO), và khi đó
PoliteClient vẫn kiểm robots ở lần gọi thật.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET

from . import competitors, registry
from .base import Ctx, Skip

NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
      "media": "http://search.yahoo.com/mrss/"}


def parse_feed(payload: bytes) -> list[dict]:
    """[{video_id, channel_id, title, published_at, views, format}]. `format` = 'short' khi link là /shorts/, ngược lại None
    (feed không có độ dài nên không khẳng định được 'long')."""
    root = ET.fromstring(payload)
    videos = []
    for entry in root.findall("a:entry", NS):
        video_id = (entry.findtext("yt:videoId", "", NS) or "").strip()
        title = " ".join((entry.findtext("a:title", "", NS) or "").split())
        if not video_id or not title:
            continue
        stats = entry.find("media:group/media:community/media:statistics", NS)
        views = stats.get("views") if stats is not None else None
        link = next((node.get("href", "") for node in entry.findall("a:link", NS) if node.get("rel") == "alternate"), "")
        videos.append({
            "video_id": video_id,
            "channel_id": (entry.findtext("yt:channelId", "", NS) or "").strip(),
            "title": title,
            "published_at": (entry.findtext("a:published", "", NS) or "").strip() or None,
            "views": int(views) if views and views.isdigit() else None,
            "format": "short" if "/shorts/" in link else None,
        })
    return videos


def store(ctx: Ctx, videos: list[dict], source: str) -> int:
    """Ghi `ext_video` (không đè tiêu đề/độ dài đã có từ API bằng giá trị rỗng) + một dòng snapshot nếu có view."""
    for video in videos:
        published = _utc(video.get("published_at"))
        ctx.conn.execute(
            "INSERT INTO ext_video (video_id, channel_id, title, published_at, duration_seconds, format, source, first_seen_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(video_id) DO UPDATE SET title = excluded.title, "
            "published_at = COALESCE(excluded.published_at, ext_video.published_at), "
            "duration_seconds = COALESCE(excluded.duration_seconds, ext_video.duration_seconds), "
            "format = COALESCE(excluded.format, ext_video.format)",
            (video["video_id"], video["channel_id"], video["title"], published, video.get("duration_seconds"),
             video.get("format"), source, ctx.stamp))
        if video.get("views") is not None:
            ctx.conn.execute(
                "INSERT OR IGNORE INTO ext_video_snapshot (video_id, captured_at, views, likes, comments, source) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (video["video_id"], ctx.stamp, video["views"], video.get("likes"), video.get("comments"), source))
    return len(videos)


def _utc(text: str | None) -> str | None:
    """ISO-8601 bất kỳ -> 'YYYY-MM-DDTHH:MM:SSZ' (so sánh chuỗi được)."""
    if not text:
        return None
    from datetime import datetime, timezone
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def collect(ctx: Ctx) -> int:
    endpoint = registry.endpoint("yt_rss")
    if not registry.enabled(endpoint):
        raise Skip("yt_rss tắt theo robots.txt của youtube.com (xem intel/data/sources.json)", "tos_blocked")
    count = 0
    for channel_id in competitors.channel_ids(ctx):
        url = endpoint["url"].format(channel_id=channel_id)
        if ctx.fetched_within(url, 3 * 3600):
            continue
        body = ctx.fetch("yt_rss", url)
        if body:
            count += store(ctx, [v for v in parse_feed(body) if v["channel_id"] == channel_id], "yt_rss")
    return count

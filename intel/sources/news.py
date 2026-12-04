"""RSS báo + Hacker News (plan 2.1, 2.3): dùng lại `parse_rss` / `parse_json` của V2. Chỉ lưu tiêu đề, URL, tóm tắt <= 300 ký tự.

Chỉ quét feed `tos_status = ok` mà kênh có khai; mỗi feed tối thiểu 3 giờ/lần; feed nào hỏng thì bỏ feed đó.
"""
from __future__ import annotations

import hashlib
import json

from .. import v2
from . import gtrends, registry
from .base import Ctx, Skip, SourceError

MIN_GAP_SECONDS = 3 * 3600
HN_ITEMS = 30                           # sources.json của V2: gọi tuần tự tối đa 30 item/lần
HN_ITEM_URL = "https://hacker-news.firebaseio.com/v0/item/{id}.json"


def parse(payload: bytes, source: dict, now, fetch=None) -> list[dict]:
    """Bài báo theo khuôn V2 (`url`, `title`, `summary` <= 300, `published_at`, `source_id`, `owner_group`)."""
    scan = v2.scan()
    if source["kind"] == "json_hn":
        top = json.loads(payload.decode("utf-8"))
        if not isinstance(top, list):
            raise ValueError("hacker news: sai khuôn")
        return scan.parse_json(json.dumps(top[:HN_ITEMS]).encode(), source, now, fetch)
    return scan.parse_rss(payload, source, now)


def store(ctx: Ctx, articles: list[dict]) -> int:
    new = 0
    for article in articles:
        url = article["url"].strip()
        if not url.startswith(("http://", "https://")) or not article["title"]:
            continue
        cursor = ctx.conn.execute(
            "INSERT OR IGNORE INTO news_item (item_id, source_id, owner_group, url, title, summary, published_at, first_seen_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (hashlib.sha256(url.encode("utf-8")).hexdigest(), article["source_id"], article["owner_group"], url,
             article["title"], (article.get("summary") or "")[:300] or None,
             None if article.get("undated") else article["published_at"].replace("+00:00", "Z"), ctx.stamp))
        new += cursor.rowcount
    return new


def collect(ctx: Ctx) -> tuple[int, str]:
    sources = {fid: s for fid, s in registry.channel_feeds(ctx.configs, ("rss", "json_hn")).items() if fid != gtrends.FEED_ID}
    if not sources:
        raise Skip("không có feed báo nào đang ok", "no_config")
    count, failed = 0, []
    for feed_id, source in sorted(sources.items()):
        if ctx.fetched_within(source["url"], MIN_GAP_SECONDS):
            continue
        try:
            body = ctx.fetch("news", source["url"])
            if body is None:
                continue
            fetch = (lambda url: ctx.fetch("news", url, conditional=False) or b"null") if source["kind"] == "json_hn" else None
            count += store(ctx, parse(body, source, ctx.now, fetch))
        except Exception as exc:  # noqa: BLE001 - một feed hỏng không được chặn feed khác
            failed.append(f"{feed_id}: {type(exc).__name__}: {exc}")
    if failed and len(failed) == len(sources):
        raise SourceError("; ".join(failed), "http_error")
    return count, "partial" if failed else ""

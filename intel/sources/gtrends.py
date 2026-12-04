"""Google Trends VN (feed thịnh hành): dùng lại `parse_trends_rss` của V2. Chỉ là tín hiệu T; lọc ngách ở bước chấm điểm."""
from __future__ import annotations

from .. import v2
from . import registry
from .base import Ctx, Skip

FEED_ID = "google_trends_vn"
MIN_GAP_SECONDS = 2 * 3600


def parse(payload: bytes, source: dict, now) -> list[dict]:
    """[{title, approx_traffic}] (bỏ trùng tiêu đề)."""
    seen, out = set(), []
    for signal in v2.scan().parse_trends_rss(payload, source, now):
        if signal["title"] not in seen:
            seen.add(signal["title"])
            out.append({"title": signal["title"], "approx_traffic": int(signal["value"]) if signal["value"] is not None else None})
    return out


def collect(ctx: Ctx) -> int:
    source = registry.channel_feeds(ctx.configs, ("rss",)).get(FEED_ID)
    if not source:
        raise Skip("không kênh nào khai google_trends_vn hoặc nguồn không còn ok", "no_config")
    if ctx.fetched_within(source["url"], MIN_GAP_SECONDS):
        return 0, "not_modified"
    body = ctx.fetch("gtrends", source["url"])
    if body is None:
        return 0, "not_modified"
    items = parse(body, source, ctx.now)
    for item in items:
        ctx.conn.execute("INSERT OR IGNORE INTO trend_obs (geo, title, observed_at, approx_traffic) VALUES ('VN', ?, ?, ?)",
                         (item["title"], ctx.stamp, item["approx_traffic"]))
    return len(items)

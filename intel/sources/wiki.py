"""Wikipedia pageviews (plan 2.1): top bài mỗi ngày của vi/en.wikipedia qua `parse_wiki_pageviews` của V2, cộng lịch sử
28 ngày từng bài (`per-article`) cho những bài khớp ngách để tính W = hôm qua / trung vị 28 ngày − 1.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from urllib.parse import quote

from .. import v2
from . import registry
from .base import Ctx, Skip, SourceError

PER_ARTICLE = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{project}/all-access/user/"
               "{article}/daily/{start}/{end}")
BACKFILL_PER_RUN = 10
HISTORY_DAYS = 28
MIN_HISTORY_DAYS = 7                    # khớp topics.WIKI_MIN_HISTORY
_PROJECT = re.compile(r"/top/([a-z-]+\.wikipedia)/")


def project_of(source: dict) -> str:
    match = _PROJECT.search(source["url"])
    if not match:
        raise ValueError(f"không đọc được project từ URL nguồn {source['id']}")
    return match[1]


def top_url(source: dict, day: date) -> str:
    return source["url"].replace("{YYYY}", f"{day.year:04d}").replace("{MM}", f"{day.month:02d}").replace("{DD}", f"{day.day:02d}")


def parse_top(payload: bytes, source: dict, now) -> list[dict]:
    """[{article (dấu cách, không gạch dưới), views}] đã bỏ trang đặc biệt (lọc của V2)."""
    return [{"article": signal["title"].replace("_", " "), "views": int(signal["value"])}
            for signal in v2.scan().parse_wiki_pageviews(payload, source, now)]


def parse_per_article(payload: bytes) -> list[tuple[str, int]]:
    """[(YYYY-MM-DD, views)]."""
    out = []
    for item in json.loads(payload.decode("utf-8")).get("items", []):
        stamp = str(item.get("timestamp", ""))
        if len(stamp) >= 8 and stamp[:8].isdigit():
            out.append((f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}", int(item.get("views", 0))))
    return out


def collect(ctx: Ctx) -> tuple[int, str]:
    sources = registry.channel_feeds(ctx.configs, ("wiki_pageviews",))
    if not sources:
        raise Skip("không kênh nào khai nguồn wikipedia pageviews", "no_config")
    day = (ctx.now - timedelta(hours=30)).date()            # số của một ngày UTC có sau nửa đêm vài giờ
    count, failed = 0, []
    for feed_id, source in sorted(sources.items()):
        project = project_of(source)
        try:
            have_top = ctx.conn.execute("SELECT 1 FROM wiki_obs WHERE project = ? AND obs_date = ? LIMIT 1",
                                        (project, day.isoformat())).fetchone()
            body = None if have_top else ctx.fetch("wiki", top_url(source, day))
            if body is not None:
                articles = parse_top(body, source, ctx.now)
                for item in articles:
                    ctx.conn.execute("INSERT OR IGNORE INTO wiki_obs (project, article, obs_date, views) VALUES (?, ?, ?, ?)",
                                     (project, item["article"], day.isoformat(), item["views"]))
                count += len(articles)
            # Backfill chạy cả khi top của ngày đã có từ vòng trước: bù bài lỗi lần trước và bài vượt trần 10 bài/vòng.
            todays = [{"article": row["article"], "views": row["views"]} for row in ctx.conn.execute(
                "SELECT article, views FROM wiki_obs WHERE project = ? AND obs_date = ? ORDER BY views DESC, article",
                (project, day.isoformat()))]
            added, errors = _backfill(ctx, project, [ctx.configs[k] for k in source["kenh"]], todays, day)
            count += added
            if errors:
                failed.append(f"{feed_id}: backfill hỏng {errors} bài")
        except Exception as exc:  # noqa: BLE001
            failed.append(f"{feed_id}: {type(exc).__name__}: {exc}")
    if failed and len(failed) == len(sources) and not count:
        raise SourceError("; ".join(failed), "http_error")
    return count, "partial" if failed else ""


def history_days(ctx: Ctx, project: str, article: str, day: date) -> int:
    """Số ngày lịch sử trong đúng cửa sổ mà bước chấm điểm dùng: [day − 28 ngày, day), KHÔNG tính ngày `day`."""
    return ctx.conn.execute("SELECT COUNT(*) FROM wiki_obs WHERE project = ? AND article = ? AND obs_date >= ? AND obs_date < ?",
                            (project, article, (day - timedelta(days=HISTORY_DAYS)).isoformat(), day.isoformat())).fetchone()[0]


def _backfill(ctx: Ctx, project: str, configs: list, articles: list[dict], day: date) -> tuple[int, int]:
    """Lấy 28 ngày lịch sử cho bài khớp ngách còn thiếu lịch sử (tối đa 10 lượt gọi mỗi vòng; vòng sau làm tiếp).
    Một bài lỗi (404, 5xx) không chặn các bài sau. Trả (số dòng thêm, số bài lỗi)."""
    asked = count = errors = 0
    for item in articles:
        if asked >= BACKFILL_PER_RUN:
            break
        if not any(cfg.niche_match(item["article"]) for cfg in configs):
            continue
        if history_days(ctx, project, item["article"], day) >= MIN_HISTORY_DAYS:
            continue
        url = PER_ARTICLE.format(project=project, article=quote(item["article"].replace(" ", "_"), safe=""),
                                 start=f"{day - timedelta(days=HISTORY_DAYS):%Y%m%d}", end=f"{day:%Y%m%d}")
        if ctx.fetched_within(url, 20 * 3600):          # đã lấy được hôm nay mà vẫn thiếu: bài mới, lịch sử chưa đủ, không hỏi lại
            continue
        asked += 1
        try:
            body = ctx.fetch("wiki", url, conditional=False)
            rows = parse_per_article(body or b"{}")
        except (SourceError, ValueError):
            errors += 1
            continue
        for obs_date, views in rows:
            count += ctx.conn.execute("INSERT OR IGNORE INTO wiki_obs (project, article, obs_date, views) VALUES (?, ?, ?, ?)",
                                      (project, item["article"], obs_date, views)).rowcount
    return count, errors

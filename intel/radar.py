"""Radar đề nóng, đầu-cuối: thu nguồn -> chấm điểm -> báo cáo ngày (T2, #642).

    python -m intel radar --fixtures tests/fixtures/intel --out /tmp/intel_out     # chạy mẫu ngoại tuyến, DB tạm
    python -m intel radar                                                          # chạy thật (cần INTEL_CONTACT)

Một nguồn hỏng không chặn nguồn khác, một kênh lỗi không chặn kênh khác; báo cáo luôn được dựng.
"""
from __future__ import annotations

import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from . import config, store
from . import http as polite
from .report import agent, daily
from .score import topics
from .sources import (base, calendar, competitors, fixtures, gtrends, news, niche_scan, suggest, trends_rising, wiki, yt_api,
                      yt_rss)

# Thứ tự có nghĩa: lịch (không mạng) trước; đối thủ cố định trước khi API/RSS cần danh sách kênh. Dò ngách tuần (#856) chạy
# SAU gợi ý tìm kiếm (lấy cụm đang lên làm truy vấn) và sau yt_api (việc theo dõi đối thủ dùng quota trước).
SOURCES = [("calendar", calendar.collect), ("competitors", competitors.sync_fixed), ("yt_api", yt_api.collect),
           ("yt_rss", yt_rss.collect), ("suggest", suggest.collect), ("gtrends", gtrends.collect),
           ("trends_rising", trends_rising.collect), ("news", news.collect), ("wiki", wiki.collect),
           ("niche_scan", niche_scan.collect)]


def run(ctx: base.Ctx, out_dir: Path | None = None, *, only: set[str] | None = None, persist: bool = True) -> dict:
    results = base.run_all(ctx, SOURCES, only)
    scores = topics.score_all(ctx.conn, ctx.configs, ctx.now, env=ctx.env, persist=persist)
    report = daily.build(ctx.conn, ctx.configs, ctx.now, scores=scores, env=ctx.env, persist=persist)
    report["results"] = results
    if out_dir is not None:
        report["paths"] = daily.write(report, out_dir)
        # Gói thống kê gọn cho agent (#642, ticket 181): chỉ đọc DB; hỏng thì báo cáo ngày vẫn còn nguyên.
        try:
            report["agent"] = agent.run(ctx.conn, ctx.configs, ctx.now, out_dir, env=ctx.env)
        except Exception as exc:  # noqa: BLE001
            report["agent_error"] = f"{type(exc).__name__}: {exc}"
    return report


def live_context(conn: sqlite3.Connection, now: datetime | None = None, env: dict | None = None) -> base.Ctx:
    env = dict(os.environ) if env is None else env
    client = polite.PoliteClient(conn, contact=polite.contact_from_env(env))        # thiếu liên hệ -> ContactMissing
    return base.Ctx(conn, client, store.RawStore(conn, config.raw_dir(env)), now or datetime.now(timezone.utc),
                    config.load_all(), env=env)


def run_fixtures(directory: Path, out_dir: Path | None = None, db: Path | None = None, now: datetime | None = None) -> dict:
    """Chạy mẫu trên fixture. Không truyền `db` thì dùng DB + kho raw trong thư mục tạm (xoá sau khi xong)."""
    with tempfile.TemporaryDirectory(prefix="intel_radar_") as tmp:
        conn = store.open_db(db or Path(tmp) / "intel.sqlite", now)
        try:
            ctx = fixtures.context(directory, conn, (db.parent if db else Path(tmp)) / "raw", now=now)
            return run(ctx, out_dir)
        finally:
            conn.close()

"""Chạy radar NGOẠI TUYẾN trên fixture đã lưu (`tests/fixtures/intel/`): cùng đường code với chạy thật, chỉ thay tầng
vận chuyển HTTP bằng bảng tra file và đồng hồ giả (không chờ thật, không gọi mạng).

`manifest.json`: {"now", "env", "robots": {host: file}, "routes": [{"match": regex trên URL, "file" | "status"}], "seed": file}.
URL không có trong bảng trả 503 (đóng vai nguồn hỏng); robots.txt không khai trả 404 (không có robots).
`seed`: dữ liệu nền (đối thủ tự dò, lịch sử snapshot/gợi ý/pageview, video của kênh mình) để báo cáo mẫu có đủ loại tín hiệu.
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from .. import config
from .. import http as polite
from ..selftest import FakeClock
from ..store import RawStore
from .base import Ctx

CONTACT = "fixtures@example.invalid"


def load_manifest(directory: Path) -> dict:
    return json.loads((directory / "manifest.json").read_text(encoding="utf-8"))


def transport(directory: Path, manifest: dict, log: list | None = None):
    routes = [(re.compile(route["match"]), route) for route in manifest.get("routes", [])]
    robots = manifest.get("robots", {})

    def send(url: str, headers: dict, timeout: float, max_bytes: int) -> tuple:
        if log is not None:
            log.append(url)
        parts = urlsplit(url)
        if parts.path == "/robots.txt":
            name = robots.get(parts.hostname or "")
            return (200, {"content-type": "text/plain"}, (directory / name).read_bytes()) if name else (404, {}, b"")
        for pattern, route in routes:
            if pattern.search(url):
                if "file" not in route:
                    return int(route.get("status", 503)), {}, b""
                return 200, {"content-type": route.get("content_type", "application/octet-stream")}, (directory / route["file"]).read_bytes()
        return 503, {}, b""

    return send


def seed(conn: sqlite3.Connection, data: dict) -> None:
    """Nạp dữ liệu nền vào DB (INSERT OR IGNORE: chạy lại không nhân đôi)."""
    tables = {
        "channel": ("kenh", "channel_id", "ten_hien_thi", "handle", "updated_at"),
        "competitor": ("kenh", "channel_id", "name", "origin", "status", "first_seen_at"),
        "ext_video": ("video_id", "channel_id", "title", "published_at", "duration_seconds", "format", "source", "first_seen_at"),
        "ext_video_snapshot": ("video_id", "captured_at", "views", "source"),
        "video": ("video_id", "channel_id", "title", "duration_seconds", "format", "privacy_status"),
        "own_video_snapshot": ("video_id", "captured_at", "channel_id", "views", "privacy_status", "source"),
        "suggest_obs": ("kenh", "seed", "phrase", "rank", "observed_at"),
        "wiki_obs": ("project", "article", "obs_date", "views"),
    }
    for table, columns in tables.items():
        marks = ", ".join("?" * len(columns))
        for row in data.get(table, []):
            conn.execute(f"INSERT OR IGNORE INTO {table} ({', '.join(columns)}) VALUES ({marks})",
                         tuple(row.get(column) for column in columns))


def context(directory: Path, conn: sqlite3.Connection, raw_dir: Path, *, now: datetime | None = None,
            configs: dict | None = None, log: list | None = None, env: dict | None = None) -> Ctx:
    manifest = load_manifest(directory)
    moment = now or datetime.fromisoformat(manifest["now"].replace("Z", "+00:00"))
    clock = FakeClock(moment.timestamp())
    client = polite.PoliteClient(conn, contact=CONTACT, transport=transport(directory, manifest, log), clock=clock, sleep=clock.sleep)
    if manifest.get("seed"):
        seed(conn, json.loads((directory / manifest["seed"]).read_text(encoding="utf-8")))
    return Ctx(conn, client, RawStore(conn, raw_dir), moment, configs or config.load_all(),
               env=dict(manifest.get("env", {})) if env is None else env)

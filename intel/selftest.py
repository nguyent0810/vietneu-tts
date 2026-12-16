"""`python -m intel selftest`: tự kiểm phần nền, hoàn toàn ngoại tuyến.

Mọi thứ chạy trong thư mục tạm; HTTP chỉ nói chuyện với máy chủ giả trên 127.0.0.1. Không đọc bí mật, không chạm DB thật.
`FakeServer` và `FakeClock` cũng được tests/test_intel_*.py dùng lại.
"""
from __future__ import annotations

import platform
import random
import sqlite3
import sys
import tempfile
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import config, quota, store
from . import http as polite
from .report import tiers

CONTACT = "selftest@example.invalid"


class FakeClock:
    """Đồng hồ giả: `sleep` chỉ đẩy thời gian, không chờ thật."""

    def __init__(self, start: float = 1_800_000_000.0):
        self.now, self.sleeps = float(start), []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class FakeServer:
    """Máy chủ HTTP cục bộ. `routes[path]` là hàm `(headers) -> (mã, header, thân)` hoặc một bộ ba cố định;
    `log` ghi (path, header chữ thường) của từng request theo thứ tự."""

    def __init__(self, routes: dict | None = None):
        self.routes, self.log = dict(routes or {}), []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                headers = {k.lower(): v for k, v in self.headers.items()}
                outer.log.append((self.path, headers))
                route = outer.routes.get(self.path, (404, {}, b"not found"))
                status, extra, body = route(headers) if callable(route) else route
                self.send_response(status)
                for key, value in extra.items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if body:
                    self.wfile.write(body)

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self._server.server_address[1]}"
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)

    def paths(self) -> list[str]:
        return [path for path, _ in self.log]

    def __enter__(self) -> "FakeServer":
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)


def etag_route(body: bytes, etag: str = '"v1"'):
    def route(headers):
        if headers.get("if-none-match") == etag:
            return 304, {"ETag": etag}, b""
        return 200, {"ETag": etag, "Content-Type": "application/xml"}, body
    return route


def flaky_route(failures: int, body: bytes, status: int = 503):
    left = [failures]

    def route(headers):
        if left[0] > 0:
            left[0] -= 1
            return status, {}, b"busy"
        return 200, {}, body
    return route


def client(conn: sqlite3.Connection, clock: FakeClock, **kwargs) -> polite.PoliteClient:
    return polite.PoliteClient(conn, contact=CONTACT, clock=clock, sleep=clock.sleep, rng=random.Random(7), **kwargs)


# ---------------- các bước kiểm ----------------
def _check_store(tmp: Path) -> str:
    now = datetime(2026, 12, 4, 23, 0, tzinfo=timezone.utc)
    conn = store.connect(tmp / "db" / "intel.sqlite")
    first, again = store.migrate(conn, now), store.migrate(conn, now)
    expected = [number for number, _, _ in store.migrations()]
    assert first == expected and again == [], (first, again)
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    raw = store.RawStore(conn, tmp / "raw")
    one, two = raw.put("selftest", b"<feed/>", now=now), raw.put("selftest", b"<feed/>", now=now)
    assert one.is_new and not two.is_new and one.sha256 == two.sha256
    assert conn.execute("SELECT COUNT(*) FROM raw_blob").fetchone()[0] == 1
    assert raw.get(one.sha256) == b"<feed/>"
    conn.close()
    return f"schema v{expected[-1]}, raw không nhân đôi"


def _check_config(tmp: Path) -> str:
    configs = config.load_all()
    assert len(configs) >= 6, sorted(configs)
    return f"{len(configs)} kênh: {', '.join(sorted(configs))}"


def _check_quota(tmp: Path) -> str:
    conn = store.open_db(tmp / "quota.sqlite")
    now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    ledger = quota.QuotaLedger(conn, daily_cap=150)
    assert ledger.reserve("search.list", now=now) == 100 and ledger.reserve("videos.list", 50, now=now) == 50
    try:
        ledger.reserve("videos.list", now=now)
    except quota.QuotaExceeded:
        pass
    else:
        raise AssertionError("sổ quota không chặn khi vượt trần")
    assert ledger.used(now) == 150
    conn.close()
    return "chặn đúng tại trần"


def _check_http(tmp: Path) -> str:
    conn, clock = store.open_db(tmp / "http.sqlite"), FakeClock()
    routes = {
        "/robots.txt": (200, {}, b"User-agent: *\nDisallow: /private/\n"),
        "/feed.xml": etag_route(b"<rss/>"),
        "/private/x": (200, {}, b"secret"),
        "/flaky": flaky_route(2, b"ok"),
    }
    with FakeServer(routes) as server:
        web = client(conn, clock)
        first, second = web.get(server.base + "/feed.xml"), web.get(server.base + "/feed.xml")
        assert first.status == 200 and second.not_modified and second.sha256 == first.sha256
        try:
            web.get(server.base + "/private/x")
        except polite.RobotsDisallowed:
            pass
        else:
            raise AssertionError("không tôn trọng robots.txt")
        assert web.get(server.base + "/flaky").body == b"ok"
        assert server.paths().count("/robots.txt") == 1 and "/private/x" not in server.paths()
        assert all(headers["user-agent"].startswith(polite.PRODUCT + "/") for _, headers in server.log)
    assert sum(clock.sleeps) >= 2.0 * 3, clock.sleeps
    try:
        polite.user_agent(None)
    except polite.ContactMissing:
        pass
    else:
        raise AssertionError("thiếu liên hệ mà vẫn tạo được User-Agent")
    conn.close()
    return "robots, ETag 304, giãn cách host, backoff"


def _check_tiers(tmp: Path) -> str:
    conn = store.open_db(tmp / "tiers.sqlite")
    levels = tiers.classify(conn)
    unknown = {table: sorted(set(cols) - set(levels.get(table, {}))) for table, cols in tiers.PUBLIC.items()}
    assert not any(unknown.values()), unknown
    for table in ("video_metrics_period", "daily_metrics", "traffic_source", "retention", "content_metadata", "comment"):
        assert set(levels[table].values()) == {"private"}, table
    conn.close()
    return f"{sum(len(c) for c in tiers.PUBLIC.values())} cột công khai / {sum(len(c) for c in levels.values())} cột"


def _check_radar(tmp: Path) -> str:
    """Radar đầu-cuối trên fixture đã lưu (không mạng). Bản clone thưa không có tests/ thì bỏ qua, không tính là hỏng."""
    from . import radar
    directory = config.REPO / "tests" / "fixtures" / "intel"
    if not (directory / "manifest.json").is_file():
        return "bỏ qua (không có tests/fixtures/intel trong bản clone này)"
    report = radar.run_fixtures(directory, tmp / "out")
    channels = report["public"]["channels"]
    assert sorted(channels) == sorted(config.channel_ids()), sorted(channels)
    assert all(data["candidates"] for data in channels.values()), {k: len(v["candidates"]) for k, v in channels.items()}
    assert report["paths"]["md"].is_file() and len(report["markdown"].splitlines()) <= 300
    skipped = {r.name: r.note for r in report["results"] if r.status != "ok"}
    assert skipped == {"yt_rss": "tos_blocked"}, skipped
    return f"{sum(len(d['candidates']) for d in channels.values())} đề ứng viên cho {len(channels)} kênh từ fixture"


def _check_budget(tmp: Path) -> str:
    """Free tier (#856): ước lượng/ngày theo cấu hình kênh hiện tại không được vượt giới hạn; trần cứng giữ nguyên."""
    from . import budget
    rows = budget.estimate(config.load_all())
    problems = budget.warnings(rows)
    assert not problems, problems
    assert quota.DEFAULT_DAILY_CAP == 8_000 and quota.DEFAULT_CALL_CAPS["search.list"] == 60
    return " · ".join(f"{row['resource']} {row['estimate']}/{row['limit']}" for row in rows)


def _check_hot_inbox(tmp: Path) -> str:
    """Hộp thư video hot: file hợp lệ ra bảng, file quá lớn / hỏng / bị chặn chỉ ra lý do (không ném lỗi)."""
    import json
    from datetime import date
    from .report import hot
    inbox, day = tmp / "inbox" / "hot", date(2026, 12, 14)
    folder = inbox / "2026-12-13"
    folder.mkdir(parents=True)
    video = {"video_id": "AAAAAAAAAAA", "kenh": "fs", "format": "short", "flat": {"wpm": 180, "lufs": -14.0}}
    data = {"schema_version": 1, "date": "2026-12-13", "status": "ok", "videos": [video], "evil": "x"}
    (folder / "summary.json").write_text(json.dumps(data), encoding="utf-8")
    good = hot.load(inbox, day)
    count, table = hot.channel_table(good, "fs")
    assert good["ok"] and count == 1 and "| Chữ / phút | 180 (n=1) |" in table, table
    (folder / "summary.json").write_text(json.dumps({**data, "status": "blocked_by_bot"}), encoding="utf-8")
    assert "blocked_by_bot" in hot.load(inbox, day)["reason"]
    (folder / "summary.json").write_bytes(b" " * (hot.MAX_BYTES + 1))
    assert "quá lớn" in hot.load(inbox, day)["reason"]
    return "bảng từ summary.json hợp lệ; quá lớn / bị chặn chỉ ra một dòng lý do"


CHECKS = (("store", _check_store), ("config", _check_config), ("quota", _check_quota), ("http", _check_http),
          ("tiers", _check_tiers), ("radar", _check_radar), ("budget", _check_budget), ("hot_inbox", _check_hot_inbox))


def run(out=None) -> int:
    out = out or sys.stdout
    print(f"intel selftest · python {platform.python_version()} · sqlite {sqlite3.sqlite_version} · "
          f"{platform.system()} {platform.machine()}", file=out)
    failed = 0
    for name, check in CHECKS:
        with tempfile.TemporaryDirectory(prefix="intel_selftest_") as tmp:
            try:
                print(f"  OK    {name}: {check(Path(tmp))}", file=out)
            except Exception as exc:  # noqa: BLE001 - selftest phải báo hết lỗi rồi mới thoát
                failed += 1
                print(f"  HỎNG  {name}: {type(exc).__name__}: {exc}", file=out)
    print(f"selftest: {len(CHECKS) - failed}/{len(CHECKS)} OK", file=out)
    return 1 if failed else 0

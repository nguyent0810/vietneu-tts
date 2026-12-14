"""`python -m intel corpus-sync` (PO 14/12, #778): video kênh mình qua token OAuth chỉ-đọc -> corpus chống trùng; và bộ lọc
nhiễu (phát trực tiếp, tổng hợp) của radar. Không mạng: OAuth + Data API là máy chủ giả trên 127.0.0.1."""
from __future__ import annotations

import json
import sys
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import cli, config, noise, quota, radar, store  # noqa: E402
from intel import http as polite  # noqa: E402
from intel.report import daily  # noqa: E402
from intel.score import novelty, topics  # noqa: E402
from intel.selftest import FakeClock  # noqa: E402
from intel.sources import base, fixtures, own_channel, yt_api  # noqa: E402

NOW = datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc)
OWN = "UC" + "own0fs0channel000000000"[:22]
REFRESH, ACCESS = "1//refresh-fs-chi-doc", "at-fs-chi-doc"
FIX = ROOT / "tests" / "fixtures" / "intel"

VIDEOS = {   # id -> (tiêu đề, trạng thái)
    "pub00000001": ("Tử vi tuổi Kỷ Mùi 2027 nữ mạng", "public"),
    "unl00000002": ("Nhân quả báo ứng bản nháp", "unlisted"),
    "sch00000003": ("Việc nên làm đầu tháng Chạp", "private"),          # video hẹn giờ
    "pub00000004": ("Xem hướng nhà tuổi Thìn 2027", "public"),
    "sch00000005": ("Lịch xuất hành mùng 1 Tết 2027", "private"),       # chỉ search forMine thấy
}


class FakeGoogle:
    """POST /token (OAuth) + GET /youtube/v3/* (Data API của chủ kênh). Ghi (phương thức, đường dẫn, header)."""

    def __init__(self):
        self.log, self.channel_id, self.videos = [], OWN, {k: list(v) for k, v in VIDEOS.items()}
        self.forbid, self.fail_videos = False, False      # 403 thiếu scope / videos.list hỏng
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _reply(self, status, payload):
                data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                form = parse_qs(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode())
                outer.log.append(("POST", self.path, {}))
                if self.path == "/token" and form.get("refresh_token") == [REFRESH] and form.get("grant_type") == ["refresh_token"]:
                    return self._reply(200, {"access_token": ACCESS, "expires_in": 3599})
                return self._reply(400, {"error": "invalid_grant"})

            def do_GET(self):
                headers = {k.lower(): v for k, v in self.headers.items()}
                outer.log.append(("GET", self.path, headers))
                if headers.get("authorization") != f"Bearer {ACCESS}":
                    return self._reply(401, {"error": "unauthorized"})
                return self._reply(*outer.route(self.path))

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self._server.server_address[1]}"
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()

    def close(self):
        self._server.shutdown()
        self._server.server_close()

    def route(self, path):
        parts = urlsplit(path)
        query = {k: v[0] for k, v in parse_qs(parts.query).items()}
        name = parts.path.rsplit("/", 1)[-1]
        if self.forbid:
            return 403, {"error": {"code": 403, "message": "insufficientPermissions"}}
        if name == "channels":
            assert query["mine"] == "true"
            return 200, {"items": [{"id": self.channel_id, "contentDetails": {"relatedPlaylists": {"uploads": "UU" + self.channel_id[2:]}}}]}
        if name == "playlistItems":
            ids = ["pub00000004", "sch00000003", "unl00000002", "pub00000001"]
            page = ids[:2] if "pageToken" not in query else ids[2:]
            body = {"items": [{"contentDetails": {"videoId": v}, "snippet": {"title": self.videos[v][0]}} for v in page]}
            if "pageToken" not in query:
                body["nextPageToken"] = "TRANG2"
            return 200, body
        if name == "search":
            assert query["forMine"] == "true" and query["type"] == "video"
            return 200, {"items": [{"id": {"kind": "youtube#video", "videoId": "sch00000005"}}]}
        if name == "videos" and self.fail_videos:
            return 500, {"error": "backend"}
        if name == "videos":
            items = [{"id": v, "snippet": {"title": self.videos[v][0]}, "status": {"privacyStatus": self.videos[v][1]},
                      "contentDetails": {"duration": "PT9M"}} for v in query["id"].split(",") if v in self.videos]
            return 200, {"items": items}
        return 404, {"error": "not found"}

    def calls(self, name: str) -> int:
        return sum(1 for method, path, _ in self.log if method == "GET" and f"/youtube/v3/{name}?" in path)


@pytest.fixture
def google():
    server = FakeGoogle()
    yield server
    server.close()


@pytest.fixture
def setup(tmp_path, google):
    tokens = tmp_path / "yt_ro"
    tokens.mkdir()
    (tokens / "fs.json").write_text(json.dumps({"client_id": "cid", "client_secret": "csecret", "refresh_token": REFRESH}))
    env = {"INTEL_YT_RO_DIR": str(tokens), "INTEL_OAUTH_TOKEN_URL": google.base + "/token",
           "INTEL_YT_API_BASE": google.base + "/youtube/v3", "INTEL_HOME": str(tmp_path / "home")}
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    yield {"conn": conn, "env": env, "tmp": tmp_path, "google": google}
    conn.close()


def make_ctx(setup, now=NOW, cap: int | None = None, call_caps: dict | None = None) -> base.Ctx:
    clock = FakeClock(now.timestamp())
    client = polite.PoliteClient(setup["conn"], contact="test@example.invalid", clock=clock, sleep=clock.sleep)
    ledger = quota.QuotaLedger(setup["conn"], daily_cap=cap or quota.DEFAULT_DAILY_CAP, call_caps=call_caps) \
        if cap or call_caps is not None else None
    return base.Ctx(setup["conn"], client, store.RawStore(setup["conn"], setup["tmp"] / "raw"), now,
                    {"fs": config.load("fs"), "bud": config.load("bud")}, env=setup["env"], ledger=ledger)


def own_rows(conn) -> dict:
    return {r["video_id"]: (r["title"], r["privacy_status"]) for r in conn.execute("SELECT video_id, title, privacy_status FROM video")}


def test_first_sync_imports_private_and_scheduled_videos_and_books_quota(setup):
    ctx = make_ctx(setup)
    result = own_channel.run(ctx, ["fs"])
    assert result["fs"] == {"channel_id": OWN, "listed": 4, "searched": 1, "imported": 5, "search": "ok"}
    assert own_rows(setup["conn"]) == {k: tuple(v) for k, v in VIDEOS.items()}
    assert setup["conn"].execute("SELECT channel_id FROM channel WHERE kenh = 'fs'").fetchone()[0] == OWN
    booked = {r["method"]: (r["calls"], r["units"]) for r in setup["conn"].execute(
        "SELECT method, SUM(calls) AS calls, SUM(units) AS units FROM quota_ledger GROUP BY method")}
    assert booked == {"channels.list": (1, 1), "playlistItems.list": (2, 2), "search.list": (1, 100), "videos.list": (1, 1)}
    g = setup["google"]
    assert g.calls("playlistItems") == 2 and g.calls("search") == 1 and g.calls("videos") == 1
    # Token chỉ đi trên header: không nằm trong URL, http_cache, job_run hay raw.
    assert not any(ACCESS in path or REFRESH in path for _, path, _ in g.log)
    dump = "\n".join(str(tuple(row)) for table in ("http_cache", "job_run", "raw_blob")
                     for row in setup["conn"].execute(f"SELECT * FROM {table}"))
    assert ACCESS not in dump and REFRESH not in dump


def test_second_sync_is_incremental_and_refreshes_scheduled_status(setup):
    own_channel.run(make_ctx(setup), ["fs"])
    g = setup["google"]
    g.log.clear()
    g.videos["sch00000003"][1] = "public"                      # video hẹn giờ đã lên sóng
    later = NOW + timedelta(days=1)
    result = own_channel.run(make_ctx(setup, later), ["fs"])
    assert result["fs"]["search"] == "skipped:7d" and result["fs"]["listed"] == 2      # dừng ở trang 1 (đã gặp video cũ)
    assert g.calls("playlistItems") == 1 and g.calls("search") == 0
    asked = [parse_qs(urlsplit(p).query)["id"][0].split(",") for m, p, _ in g.log if "/videos?" in p]
    assert sorted(asked[0]) == ["sch00000003", "sch00000005", "unl00000002"]          # chỉ video chưa công khai
    assert own_rows(setup["conn"])["sch00000003"][1] == "public"
    full = own_channel.run(make_ctx(setup, later), ["fs"], full=True)
    assert full["fs"]["listed"] == 4 and full["fs"]["search"] == "ok"


def test_search_skipped_when_quota_is_short(setup):
    result = own_channel.run(make_ctx(setup, cap=50), ["fs"])
    assert result["fs"]["search"] == "skipped:quota" and result["fs"]["imported"] == 4
    assert setup["google"].calls("search") == 0


def test_search_quota_reserves_room_for_videos_list(setup):
    # 1 channels + 2 playlist = 3 đơn vị đã dùng; còn đúng 100 cho search nhưng không còn cho videos.list -> bỏ search.
    result = own_channel.run(make_ctx(setup, cap=103), ["fs"])
    assert result["fs"]["search"] == "skipped:quota" and result["fs"]["imported"] == 4
    assert setup["google"].calls("search") == 0


def test_search_respects_daily_call_cap(setup):
    result = own_channel.run(make_ctx(setup, call_caps={"search.list": 0}), ["fs"])
    assert result["fs"]["search"] == "skipped:call_cap" and result["fs"]["imported"] == 4
    assert setup["google"].calls("search") == 0


def test_search_mark_written_only_after_import_succeeds(setup):
    setup["google"].fail_videos = True
    result = own_channel.run(make_ctx(setup), ["fs"])
    assert "HTTP 500" in result["fs"]["error"] and own_rows(setup["conn"]) == {}
    assert setup["conn"].execute("SELECT COUNT(*) FROM job_run WHERE job = 'corpus_search:fs'").fetchone()[0] == 0
    setup["google"].fail_videos = False
    again = own_channel.run(make_ctx(setup, NOW + timedelta(hours=1)), ["fs"])
    assert again["fs"]["search"] == "ok" and again["fs"]["imported"] == 5       # không bị "skipped:7d" oan


def test_oauth_403_does_not_trip_shared_circuit_breaker(setup):
    setup["google"].forbid = True
    for _ in range(4):
        assert "HTTP 403" in own_channel.run(make_ctx(setup), ["fs"])["fs"]["error"]
    rows = setup["conn"].execute("SELECT host, fail_count, open_until FROM http_host").fetchall()
    assert all(r["fail_count"] == 0 and r["open_until"] == 0 for r in rows)        # radar (khoá API) không bị ngắt mạch


def test_token_for_another_channel_is_refused(setup):
    setup["conn"].execute("INSERT INTO channel (kenh, channel_id, updated_at) VALUES ('fs', ?, '2026-12-01T00:00:00Z')",
                          ("UC" + "x" * 22,))
    result = own_channel.run(make_ctx(setup), ["fs"])
    assert "kênh khác" in result["fs"]["error"] and own_rows(setup["conn"]) == {}
    assert setup["conn"].execute("SELECT status FROM job_run WHERE job = 'corpus_sync:fs'").fetchone()[0] == "failed"


def test_token_duplicating_another_kenh_channel_is_refused(setup):
    setup["conn"].execute("INSERT INTO channel (kenh, channel_id, updated_at) VALUES ('bud', ?, '2026-12-01T00:00:00Z')",
                          (OWN,))
    result = own_channel.run(make_ctx(setup), ["fs"])
    assert "trùng kênh của bud" in result["fs"]["error"] and own_rows(setup["conn"]) == {}


def test_run_passes_opener_to_own_api(setup):
    import urllib.request
    inner = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    seen = []

    class Recorder:
        def open(self, request, *args, **kwargs):
            seen.append(request.full_url)
            return inner.open(request, *args, **kwargs)

    result = own_channel.run(make_ctx(setup), ["fs"], opener=Recorder())
    assert result["fs"]["imported"] == 5
    assert any(url.endswith("/token") for url in seen)
    assert any("/youtube/v3/channels?" in url for url in seen) and any("/youtube/v3/videos?" in url for url in seen)


def test_missing_token_or_bad_refresh_does_not_stop_other_channels(setup):
    tokens = Path(setup["env"]["INTEL_YT_RO_DIR"])
    (tokens / "bud.json").write_text(json.dumps({"client_id": "c", "client_secret": "s", "refresh_token": "1//sai"}))
    result = own_channel.run(make_ctx(setup), ["bud", "fs"])
    assert "HTTP 400" in result["bud"]["error"] and "1//sai" not in result["bud"]["error"]
    assert result["fs"]["imported"] == 5
    (tokens / "bud.json").unlink()
    assert "chưa có token" in own_channel.run(make_ctx(setup), ["bud"])["bud"]["error"]
    assert own_channel.default_kenhs({"fs": 1, "bud": 1, "vsd": 1}, setup["env"]) == ["fs"]


def test_own_channel_listed_as_competitor_gets_muted(setup):
    setup["conn"].execute("INSERT INTO competitor (kenh, channel_id, name, origin, status, first_seen_at) "
                          "VALUES ('bud', ?, 'Kênh mình bị dò nhầm', 'auto', 'active', '2026-12-01T00:00:00Z')", (OWN,))
    own_channel.run(make_ctx(setup), ["fs"])
    assert setup["conn"].execute("SELECT status FROM competitor WHERE channel_id = ?", (OWN,)).fetchone()[0] == "muted"


def test_synced_corpus_feeds_already_on_channel_without_leaking_private_titles(setup):
    own_channel.run(make_ctx(setup), ["fs"])
    corpus = novelty.build(setup["conn"], config.load("fs"), NOW, setup["env"])
    public = novelty.assess(corpus, "Tử vi tuổi Kỷ Mùi 2027 nữ mạng xem gì")
    assert public.status in ("da_co", "nhan_khuon") and public.public_links == ("https://youtu.be/pub00000001",)
    scheduled = novelty.assess(corpus, "Lịch xuất hành mùng 1 Tết 2027 hướng nào")
    assert scheduled.status == "da_co" and scheduled.public_links == () and scheduled.hidden == 1


def test_cli_corpus_sync_all(setup, monkeypatch, capsys):
    monkeypatch.setattr(radar, "live_context", lambda conn, now=None, env=None: make_ctx({**setup, "conn": conn}))
    for key, value in setup["env"].items():
        monkeypatch.setenv(key, value)
    db = setup["tmp"] / "cli.sqlite"
    assert cli.main(["corpus-sync", "--kenh", "all", "--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert "fs: playlist 4 video, search 1 (ok), nạp 5 tiêu đề" in out
    assert ACCESS not in out and REFRESH not in out and "Việc nên làm" not in out     # không in tiêu đề riêng tư
    assert cli.main(["corpus-sync", "--kenh", "xyz", "--db", str(db)]) == 2


# ---------------------------------------------------------------- bộ lọc nhiễu

@pytest.mark.parametrize("title, expected", [
    ("Pháp Âm Phật Đà đang phát trực tiếp thời công phu tối 12-12-26", "live"),
    ("🔴 LIVE: Tụng kinh Dược Sư", "live"),
    ("Livestream giải đáp tử vi 2027", "live"),
    ("Tổng hợp 10 bài giảng hay nhất", "compilation"),
    ("Nhạc thiền | FULL PLAYLIST", "compilation"),
    ("🔴Tụng kinh Dược Sư", "live"),
    ("Tụng kinh🔴", "live"),
    ("Phật dạy sống an nhiên", None),
    ("Olive và sống khoẻ (alive)", None),
    ("Tử vi tuổi Mùi 2027", None),
    ("Tổng  hợp 10 bài giảng hay nhất", "compilation"),            # khoảng trắng kép trong tiêu đề thô của DB
    ("Pháp âm đang phát trực \t tiếp", "live"),
    ("Tô\u0309ng hơ\u0323p bài giảng", "compilation"),                # NFD
])
def test_noise_reason(title, expected):
    assert noise.reason(title) == expected


def test_noise_lists_live_in_data_file():
    data = json.loads((ROOT / "intel" / "data" / "noise_filter.json").read_text(encoding="utf-8"))
    assert set(data["live_broadcast_drop"]) == noise.live_drop() == {"live", "upcoming"}
    assert "tổng hợp" in data["compilation_markers"] and "trực tiếp" in data["live_title_markers"]
    parsed = yt_api.parse_videos({"items": [
        {"id": "a", "snippet": {"title": "x", "liveBroadcastContent": "upcoming"}, "statistics": {"viewCount": "5"}},
        {"id": "b", "snippet": {"title": "y", "liveBroadcastContent": "none"}, "statistics": {"viewCount": "5"}}]})
    assert [v["video_id"] for v in parsed] == ["b"]


def test_live_and_compilation_videos_drop_out_of_candidates_and_breakouts(tmp_path):
    conn = store.open_db(tmp_path / "intel.sqlite", None)
    try:
        ctx = fixtures.context(FIX, conn, tmp_path / "raw")
        report = radar.run(ctx, tmp_path / "out")
        breakouts = report["public"]["breakouts"]
        assert breakouts
        target = breakouts[0]
        conn.execute("UPDATE ext_video SET title = title || ' | LIVE' WHERE video_id = ?", (target["video_id"],))
        second = breakouts[1]
        conn.execute("UPDATE ext_video SET title = 'Tổng hợp ' || title WHERE video_id = ?", (second["video_id"],))
        again = daily.build(conn, ctx.configs, ctx.now, env=ctx.env, persist=False)
        ids = {b["video_id"] for b in again["public"]["breakouts"]}
        assert target["video_id"] not in ids and second["video_id"] not in ids
        urls = {e.get("url") for ch in again["public"]["channels"].values() for c in ch["candidates"] for e in c["evidence"]}
        assert f"https://youtu.be/{target['video_id']}" not in urls and f"https://youtu.be/{second['video_id']}" not in urls
        dropped = again["public"]["channels"]
        assert dropped[target["kenh"]]["dropped_noise"] >= 1 and dropped[second["kenh"]]["dropped_noise"] >= 1
        assert report["public"]["channels"]["fs"]["dropped_noise"] == 0       # fixture gốc không có video nhiễu
        result = topics.score_channel(conn, ctx.configs[target["kenh"]], ctx.now, persist=False)
        assert result.dropped_noise >= 1
    finally:
        conn.close()


def test_noise_videos_stay_out_of_breakout_baseline(tmp_path):
    from intel.store import iso
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    try:
        def video(vid, born, views, title):
            conn.execute("INSERT INTO ext_video (video_id, channel_id, title, published_at, format, source, first_seen_at) "
                         "VALUES (?, 'UCcompetitor0000000000001', ?, ?, 'long', 'yt_api', ?)", (vid, title, iso(born), iso(born)))
            conn.execute("INSERT INTO ext_video_snapshot (video_id, captured_at, views, source) VALUES (?, ?, ?, 'yt_api')",
                         (vid, iso(born + timedelta(hours=24)), views))
        start = NOW - timedelta(days=30)
        for n in range(5):
            video(f"base{n}", start + timedelta(days=n), 100, f"Bài giảng số {n}")
            video(f"live{n}", start + timedelta(days=n, hours=12), 100_000, f"🔴 LIVE thời khoá {n}")
        video("target", start + timedelta(days=10), 1000, "Bài giảng mới")
        ratios = topics.breakout_ratios(conn, NOW)
        assert not any(k.startswith("live") for k in ratios)
        assert ratios["target"]["r"][24.0] == pytest.approx(10.0)        # nền chỉ gồm 5 video thường (100 view)
    finally:
        conn.close()


def test_access_token_does_not_follow_redirect(tmp_path):
    """307 sẽ gửi lại nguyên body có client_secret/refresh_token: phải dừng, không theo."""
    from intel.sources import own_channel

    leaked = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if self.path == "/token":
                self.send_response(307)
                self.send_header("Location", f"http://127.0.0.1:{srv.server_address[1]}/stolen")
                self.end_headers()
            else:
                leaked.append(body)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"access_token": "x"}')

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        tok = tmp_path / "fs.json"
        tok.write_text(json.dumps({"client_id": "cid", "client_secret": "SECRETX", "refresh_token": "RTX"}), encoding="utf-8")
        with pytest.raises(own_channel.SyncError, match="HTTP 307"):
            own_channel.access_token(tok, token_url=f"http://127.0.0.1:{srv.server_address[1]}/token")
        assert leaked == []
    finally:
        srv.shutdown()

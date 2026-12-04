"""intel/http.py: robots, ETag, giãn cách theo host, backoff, ngắt mạch. Chỉ nói chuyện với máy chủ giả 127.0.0.1;
đồng hồ giả nên không chờ thật (T1, #642)."""
from __future__ import annotations

import socket
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import http as polite  # noqa: E402
from intel import redact, store  # noqa: E402
from intel.selftest import CONTACT, FakeClock, FakeServer, client, etag_route, flaky_route  # noqa: E402

ALLOW_ALL = (200, {}, b"User-agent: *\nDisallow:\n")


@pytest.fixture
def conn(tmp_path):
    connection = store.open_db(tmp_path / "intel.sqlite")
    yield connection
    connection.close()


@pytest.fixture
def clock():
    return FakeClock()


def test_user_agent_requires_real_contact(conn, clock, monkeypatch):
    monkeypatch.delenv("INTEL_CONTACT", raising=False)
    monkeypatch.delenv("TREND_CONTACT", raising=False)
    with pytest.raises(polite.ContactMissing):
        polite.PoliteClient(conn, clock=clock, sleep=clock.sleep)
    for bad in ("", "   ", "khong-phai-lien-he", "a@b.vn\r\nX-Evil: 1", "http://khong-https.vn"):
        with pytest.raises(polite.ContactMissing):
            polite.user_agent(bad)
    assert polite.user_agent("lead@example.invalid") == "vietneu-intel/0.1 (+lead@example.invalid)"
    assert polite.contact_from_env({"TREND_CONTACT": "t@example.invalid"}) == "t@example.invalid"      # luật TREND_CONTACT cũ
    assert polite.contact_from_env({"INTEL_CONTACT": "i@example.invalid", "TREND_CONTACT": "t@example.invalid"}) == "i@example.invalid"


def test_robots_disallow_is_respected_and_cached(conn, clock):
    routes = {"/robots.txt": (200, {}, b"User-agent: *\nDisallow: /cam/\n"), "/ok": (200, {}, b"a"), "/cam/x": (200, {}, b"b")}
    with FakeServer(routes) as server:
        web = client(conn, clock)
        assert web.get(server.base + "/ok").body == b"a"
        with pytest.raises(polite.RobotsDisallowed):
            web.get(server.base + "/cam/x")
        assert web.get(server.base + "/ok", conditional=False).status == 200
        assert server.paths() == ["/robots.txt", "/ok", "/ok"]                 # robots tải 1 lần, đường cấm không bị gọi

        clock.now += 86_400 + 1                                               # hết hạn cache 24 giờ -> hỏi lại robots
        web.get(server.base + "/ok", conditional=False)
        assert server.paths()[-2:] == ["/robots.txt", "/ok"]
    assert conn.execute("SELECT fail_count FROM http_host").fetchone()[0] == 0  # bị robots cấm không tính là hỏng


def test_robots_group_for_our_product_token_wins(conn, clock):
    body = b"User-agent: *\nDisallow:\n\nUser-agent: vietneu-intel\nDisallow: /\n"
    with FakeServer({"/robots.txt": (200, {}, body), "/ok": (200, {}, b"a")}) as server:
        with pytest.raises(polite.RobotsDisallowed):
            client(conn, clock).get(server.base + "/ok")


@pytest.mark.parametrize("status, allowed, ttl", [
    (404, True, 86_400), (410, True, 86_400), (401, False, 86_400), (403, False, 86_400), (500, False, 3600), (503, False, 3600),
    (429, False, 3600), (408, False, 3600),      # vòng sửa (review mục 1): 4xx tạm thời không được coi là "không có robots"
])
def test_robots_fetch_status_rules(conn, clock, status, allowed, ttl):
    with FakeServer({"/robots.txt": (status, {}, b""), "/ok": (200, {}, b"a")}) as server:
        web = client(conn, clock)
        if allowed:
            assert web.get(server.base + "/ok").status == 200
        else:
            with pytest.raises(polite.RobotsDisallowed):
                web.get(server.base + "/ok")
            assert "/ok" not in server.paths()
        row = conn.execute("SELECT fetched_at, expires_at FROM http_robots").fetchone()
        assert row["expires_at"] - row["fetched_at"] == ttl
        if ttl == 3600:                                                        # lỗi tạm thời: hết 1 giờ là hỏi lại robots
            server.routes["/robots.txt"] = ALLOW_ALL
            clock.now += 3601
            assert web.get(server.base + "/ok").status == 200
            assert server.paths().count("/robots.txt") == 2


def test_robots_with_utf8_bom_still_disallows(conn, clock):
    """Vòng sửa (review mục 4): BOM đầu file làm robotparser không nhận dòng User-agent đầu tiên -> mất luật Disallow."""
    body = b"\xef\xbb\xbfUser-agent: *\nDisallow: /\n"
    with FakeServer({"/robots.txt": (200, {}, body), "/ok": (200, {}, b"a")}) as server:
        with pytest.raises(polite.RobotsDisallowed):
            client(conn, clock).get(server.base + "/ok")
        assert "/ok" not in server.paths()
    assert not conn.execute("SELECT body FROM http_robots").fetchone()[0].startswith("\ufeff")


class RawSocketServer:
    """Máy chủ TCP thô: trả đúng chuỗi byte cho trước rồi đóng kết nối (để dựng phản hồi HTTP hỏng)."""

    def __init__(self, payload: bytes):
        self.payload, self.hits = payload, 0
        self._sock = socket.socket()
        self._sock.bind(("127.0.0.1", 0))
        self._sock.listen(8)
        self._sock.settimeout(0.05)
        self.base = f"http://127.0.0.1:{self._sock.getsockname()[1]}"
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)

    def _serve(self):
        while not self._stop.is_set():
            try:
                peer, _ = self._sock.accept()
            except OSError:
                continue
            with peer:
                self.hits += 1
                peer.settimeout(1)
                try:
                    peer.recv(65536)
                    peer.sendall(self.payload)
                except OSError:
                    pass

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join(timeout=5)
        self._sock.close()


@pytest.mark.parametrize("payload", [
    b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n64\r\nabc",   # http.client.IncompleteRead khi đọc thân
    b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nabc",       # ngắt giữa chừng: read(n) im lặng trả thân cụt
    b"day khong phai http\r\n\r\n",                              # http.client.BadStatusLine
])
def test_broken_http_responses_become_net_errors(conn, clock, payload):
    """Vòng sửa (review mục 2): HTTPException không phải OSError; lọt ra ngoài thì mất retry, ngắt mạch và fail-closed robots."""
    with RawSocketServer(payload) as server:
        with pytest.raises(polite._NetError):
            polite.urllib_transport(server.base + "/x", {"User-Agent": "t"}, 5, 1000)
        web = client(conn, clock)
        before = server.hits
        with pytest.raises(polite.FetchFailed):
            web.get(server.base + "/x", robots=False)
        assert server.hits - before == 3                                       # có thử lại đủ 3 lần
        assert conn.execute("SELECT fail_count FROM http_host").fetchone()[0] == 1
        with pytest.raises(polite.RobotsDisallowed):                           # robots hỏng kiểu này -> cấm, không sập
            web.get(server.base + "/y")


def test_unreachable_robots_means_no_fetch_and_is_retried_within_the_hour(conn, clock):
    calls = []

    def transport(url, headers, timeout, max_bytes):
        calls.append(url)
        raise polite._NetError("không kết nối được")

    web = client(conn, clock, transport=transport)
    with pytest.raises(polite.RobotsDisallowed):
        web.get("https://nguon.example.invalid/feed")
    with pytest.raises(polite.RobotsDisallowed):
        web.get("https://nguon.example.invalid/feed")
    assert calls == ["https://nguon.example.invalid/robots.txt"]
    clock.now += 3601
    with pytest.raises(polite.RobotsDisallowed):
        web.get("https://nguon.example.invalid/feed")
    assert len(calls) == 2


def test_crawl_delay_from_robots_widens_the_gap(conn, clock):
    routes = {"/robots.txt": (200, {}, b"User-agent: *\nCrawl-delay: 10\nDisallow:\n"), "/a": (200, {}, b"a")}
    with FakeServer(routes) as server:
        web = client(conn, clock)
        web.get(server.base + "/a", conditional=False)
        clock.sleeps.clear()
        web.get(server.base + "/a", conditional=False)
    assert len(clock.sleeps) == 1 and 10.0 <= clock.sleeps[0] <= 12.0


def test_etag_conditional_get_returns_304_without_body(conn, clock):
    with FakeServer({"/robots.txt": ALLOW_ALL, "/feed.xml": etag_route(b"<rss>1</rss>", '"abc"')}) as server:
        web = client(conn, clock)
        first = web.get(server.base + "/feed.xml")
        second = web.get(server.base + "/feed.xml")
        third = web.get(server.base + "/feed.xml", conditional=False)
        requests = [headers for path, headers in server.log if path == "/feed.xml"]
    assert first.status == 200 and first.ok and first.body == b"<rss>1</rss>" and not first.not_modified
    assert second.status == 304 and second.ok and second.not_modified and second.body is None
    assert second.sha256 == first.sha256 is not None                          # 304 vẫn chỉ ra bản raw đã lưu
    assert third.status == 200 and third.body == first.body
    assert "if-none-match" not in requests[0] and requests[1]["if-none-match"] == '"abc"' and "if-none-match" not in requests[2]


def test_last_modified_conditional_get(conn, clock):
    stamp = "Fri, 04 Dec 2026 01:00:00 GMT"

    def route(headers):
        if headers.get("if-modified-since") == stamp:
            return 304, {}, b""
        return 200, {"Last-Modified": stamp}, b"x"

    with FakeServer({"/robots.txt": ALLOW_ALL, "/lm": route}) as server:
        web = client(conn, clock)
        assert web.get(server.base + "/lm").status == 200
        assert web.get(server.base + "/lm").not_modified


def test_per_host_minimum_gap_with_additive_jitter(conn, clock):
    with FakeServer({"/robots.txt": ALLOW_ALL, "/a": (200, {}, b"a"), "/b": (200, {}, b"b")}) as server:
        web = client(conn, clock)
        stamps = []
        inner = web.transport
        web.transport = lambda *args: (stamps.append(clock()), inner(*args))[1]
        for path in ("/a", "/b", "/a", "/b"):
            web.get(server.base + path, conditional=False)
        again = client(conn, clock)                                            # client mới (tiến trình khác): mốc nằm trong DB
        again.transport = web.transport
        again.get(server.base + "/a", conditional=False)
    gaps = [later - earlier for earlier, later in zip(stamps, stamps[1:])]
    assert len(stamps) == 6 and len(gaps) == 5                                 # robots + 5 trang
    assert all(2.0 <= gap <= 2.4 + 1e-9 for gap in gaps), gaps                 # không bao giờ dưới 2 giây, jitter tối đa +20%
    assert len(set(round(gap, 6) for gap in gaps)) > 1                         # có jitter thật


def test_gap_is_per_host_not_global(conn, clock):
    with FakeServer({"/robots.txt": ALLOW_ALL, "/a": (200, {}, b"a")}) as one, \
            FakeServer({"/robots.txt": ALLOW_ALL, "/a": (200, {}, b"a")}) as two:
        web = client(conn, clock)
        web.get(one.base + "/a")
        clock.sleeps.clear()
        web._split = lambda url: (polite.urlsplit(url), "host-khac" if url.startswith(two.base) else "127.0.0.1")
        web.get(two.base + "/a")
    assert len(clock.sleeps) == 1                                              # chỉ chờ giữa robots và trang của host mới
    assert conn.execute("SELECT COUNT(*) FROM http_host").fetchone()[0] == 2


def test_min_interval_override_cannot_go_below_the_floor(conn, clock):
    with FakeServer({"/robots.txt": ALLOW_ALL, "/a": (200, {}, b"a")}) as server:
        web = client(conn, clock)
        web.get(server.base + "/a", conditional=False)
        clock.sleeps.clear()
        web.get(server.base + "/a", conditional=False, min_interval=0.1)
        web.get(server.base + "/a", conditional=False, min_interval=72)
    assert 2.0 <= clock.sleeps[0] <= 2.4 and 72.0 <= clock.sleeps[1] <= 86.4


def test_backoff_on_503_then_success(conn, clock):
    with FakeServer({"/robots.txt": ALLOW_ALL, "/flaky": flaky_route(2, b"ok")}) as server:
        web = client(conn, clock)
        response = web.get(server.base + "/flaky")
        assert server.paths() == ["/robots.txt", "/flaky", "/flaky", "/flaky"]
    assert response.body == b"ok"
    assert [s for s in clock.sleeps if s in (2.0, 4.0)] == [2.0, 4.0]          # backoff luỹ thừa 2s, 4s
    assert conn.execute("SELECT fail_count FROM http_host").fetchone()[0] == 0


def test_429_honours_retry_after_capped(conn, clock):
    left = [1]

    def route(headers):
        if left[0]:
            left[0] -= 1
            return 429, {"Retry-After": "30"}, b""
        return 200, {}, b"ok"

    with FakeServer({"/robots.txt": ALLOW_ALL, "/r": route, "/s": lambda h: (429, {"Retry-After": "99999"}, b"")}) as server:
        web = client(conn, clock)
        assert web.get(server.base + "/r").body == b"ok"
        assert 30.0 in clock.sleeps
        with pytest.raises(polite.FetchFailed) as failure:
            web.get(server.base + "/s")
    assert failure.value.status == 429 and max(clock.sleeps) == 300.0          # Retry-After vô lý bị chặn ở 300 giây


def test_three_consecutive_failures_open_the_circuit_for_24h(conn, clock):
    routes = {"/robots.txt": ALLOW_ALL, "/down": (503, {}, b""), "/ok": (200, {}, b"a")}
    with FakeServer(routes) as server:
        web = client(conn, clock)
        for _ in range(3):
            with pytest.raises(polite.FetchFailed):
                web.get(server.base + "/down")
        seen = len(server.log)
        assert seen == 1 + 3 * 3                                               # robots + 3 lượt × 3 lần thử
        with pytest.raises(polite.CircuitOpen):
            web.get(server.base + "/ok")
        clock.now += 86_400 - 60
        with pytest.raises(polite.CircuitOpen):
            web.get(server.base + "/ok")
        assert len(server.log) == seen                                         # đang ngắt mạch: không request nào đi ra
        clock.now += 120
        assert web.get(server.base + "/ok").status == 200                      # hết 24 giờ: thử lại, thành công thì đóng mạch
    row = conn.execute("SELECT fail_count, open_until FROM http_host").fetchone()
    assert tuple(row) == (0, 0)


def test_success_resets_the_failure_streak(conn, clock):
    with FakeServer({"/robots.txt": ALLOW_ALL, "/down": (500, {}, b""), "/ok": (200, {}, b"a")}) as server:
        web = client(conn, clock)
        for _ in range(2):
            with pytest.raises(polite.FetchFailed):
                web.get(server.base + "/down")
        web.get(server.base + "/ok")
        for _ in range(2):
            with pytest.raises(polite.FetchFailed):
                web.get(server.base + "/down")
        assert web.get(server.base + "/ok").status == 200                      # 2 + 2 hỏng không liên tiếp: mạch vẫn đóng


def test_404_is_returned_not_retried_and_403_counts_towards_breaker(conn, clock):
    with FakeServer({"/robots.txt": ALLOW_ALL, "/chan": (403, {}, b"")}) as server:
        web = client(conn, clock)
        missing = web.get(server.base + "/khong-co")
        assert missing.status == 404 and not missing.ok
        assert server.paths().count("/khong-co") == 1
        for _ in range(3):
            assert web.get(server.base + "/chan").status == 403
        assert server.paths().count("/chan") == 3                              # 403 không thử lại
        with pytest.raises(polite.CircuitOpen):
            web.get(server.base + "/chan")


def test_redirect_is_followed_through_the_same_gates(conn, clock):
    routes = {"/robots.txt": (200, {}, b"User-agent: *\nDisallow: /cam/\n"), "/cu": (301, {"Location": "/moi"}, b""),
              "/moi": (200, {}, b"moi"), "/lua": (302, {"Location": "/cam/x"}, b""), "/cam/x": (200, {}, b"cam"),
              "/vong": (302, {"Location": "/vong"}, b""), "/ra-ngoai": (302, {"Location": "http://example.invalid/x"}, b"")}
    with FakeServer(routes) as server:
        web = client(conn, clock)
        moved = web.get(server.base + "/cu")
        assert moved.body == b"moi" and moved.url.endswith("/moi")
        with pytest.raises(polite.RobotsDisallowed):
            web.get(server.base + "/lua")                                      # chuyển hướng vào vùng robots cấm
        assert "/cam/x" not in server.paths()
        with pytest.raises(polite.FetchFailed, match="chuyển hướng"):
            web.get(server.base + "/vong")
        with pytest.raises(polite.HttpError):
            web.get(server.base + "/ra-ngoai")                                 # http không mã hoá ra ngoài máy cục bộ


@pytest.mark.parametrize("url", ["http://example.invalid/x", "ftp://example.invalid/x", "file:///etc/hosts", "https:///x",
                                 "https://user:pass@example.invalid/x", "không phải url"])
def test_bad_urls_never_reach_the_network(conn, clock, url):
    def transport(*args):
        raise AssertionError("không được gọi mạng")
    with pytest.raises(polite.HttpError):
        client(conn, clock, transport=transport).get(url)


def test_oversize_body_is_refused(conn, clock):
    with FakeServer({"/robots.txt": ALLOW_ALL, "/to": (200, {}, b"x" * 2000)}) as server:
        with pytest.raises(polite.HttpError, match="vượt"):
            client(conn, clock, max_bytes=1000).get(server.base + "/to")


def test_api_key_never_lands_in_db_or_errors(conn, clock):
    with FakeServer({"/api?part=id&key=BIMAT_ABC123": etag_route(b"{}"), "/loi?key=BIMAT_ABC123": (500, {}, b"")}) as server:
        web = client(conn, clock)
        response = web.get(server.base + "/api?part=id&key=BIMAT_ABC123", robots=False)
        assert response.status == 200 and "BIMAT" not in response.url and response.url.endswith("key=***")
        assert "/robots.txt" not in server.paths()                             # robots=False: API có khoá, không phải quét trang
        assert web.get(server.base + "/api?part=id&key=BIMAT_ABC123", robots=False).not_modified
        with pytest.raises(polite.FetchFailed) as failure:
            web.get(server.base + "/loi?key=BIMAT_ABC123", robots=False)
    assert "BIMAT" not in str(failure.value)
    assert not any("BIMAT" in line for line in conn.iterdump())


def test_304_with_entity_content_length_is_not_truncation():
    with RawSocketServer(b"HTTP/1.1 304 Not Modified\r\nContent-Length: 50\r\nETag: \"e\"\r\n\r\n") as server:
        status, headers, body = polite.urllib_transport(server.base + "/x", {"User-Agent": "t"}, 5, 1000)
    assert (status, body, headers["etag"]) == (304, b"", '"e"')


def test_page_token_is_not_masked_and_pages_do_not_share_cache(conn, clock):
    """Vòng sửa (review mục 3): `token=` từng khớp đuôi của `pageToken=` -> mọi trang chung một khoá http_cache."""
    assert redact.scrub("https://x.invalid/v3/playlistItems?pageToken=CAoQAA&key=BIMAT") == \
        "https://x.invalid/v3/playlistItems?pageToken=CAoQAA&key=***"
    assert redact.scrub("nextPageToken=CDIQAA") == "nextPageToken=CDIQAA"
    for secret in ("token=abc", "?token=abc", "&access_token=abc", "refresh_token=abc", "x-api-key=abc", "client_key=abc", "KEY=abc"):
        assert "abc" not in redact.scrub(secret), secret                       # biên trái không làm lọt bí mật thật
    routes = {"/api?pageToken=AAA&key=BIMAT": etag_route(b"trang A", '"a"'), "/api?pageToken=BBB&key=BIMAT": etag_route(b"trang B", '"b"')}
    with FakeServer(routes) as server:
        web = client(conn, clock)
        page_a = web.get(server.base + "/api?pageToken=AAA&key=BIMAT", robots=False)
        page_b = web.get(server.base + "/api?pageToken=BBB&key=BIMAT", robots=False)
        again_a = web.get(server.base + "/api?pageToken=AAA&key=BIMAT", robots=False)
        sent = [headers.get("if-none-match") for _, headers in server.log]
    assert (page_a.body, page_b.body) == (b"trang A", b"trang B") and page_a.url != page_b.url
    assert sent == [None, None, '"a"'] and again_a.not_modified and again_a.sha256 == page_a.sha256
    assert conn.execute("SELECT COUNT(*) FROM http_cache").fetchone()[0] == 2
    assert not any("BIMAT" in line for line in conn.iterdump())


def test_scrub_matches_hf_evidence():
    hf_evidence = pytest.importorskip("hf_evidence")
    samples = ["https://x.invalid/a?key=AAA&b=1", "token=abc def", "Authorization: Bearer abc.def-123", "api_key=zzz#frag",
               "không có gì", "", "access_token=q&wskey=w"]
    for text in samples:
        assert redact.scrub(text) == hf_evidence.scrub(text)
    assert redact.scrub(None) == ""


def test_default_transport_uses_no_proxy_and_sends_contact(conn, clock, monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")                      # proxy chết: nếu bị dùng thì request hỏng
    with FakeServer({"/robots.txt": ALLOW_ALL, "/a": (200, {}, b"a")}) as server:
        assert client(conn, clock).get(server.base + "/a").body == b"a"
        assert all(headers["user-agent"] == f"vietneu-intel/0.1 (+{CONTACT})" for _, headers in server.log)

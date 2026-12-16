"""GET lịch sự cho mọi nguồn ngoài (plan mục 2.5): lịch sự trước, không lách.

- User-Agent thật có liên hệ ($INTEL_CONTACT, lùi về $TREND_CONTACT); thiếu thì từ chối gọi mạng.
- Tôn trọng robots.txt (cache 24 giờ trong DB), kể cả Crawl-delay.
- GET có điều kiện (ETag / Last-Modified): 304 không tải lại thân.
- Mỗi host: gọi tuần tự (một kết nối một lúc), cách nhau tối thiểu 2 giây + jitter (chỉ cộng thêm, không bao giờ dưới mức tối thiểu).
- 429/5xx/lỗi mạng: thử lại với backoff luỹ thừa (tôn trọng Retry-After); 3 lượt hỏng liên tiếp thì ngắt mạch host 24 giờ.
- Không proxy, không tự theo redirect mù: mỗi bước chuyển hướng đi lại đủ các cổng trên.

Mọi phụ thuộc thời gian/mạng (clock, sleep, rng, transport) đều tiêm được để test tất định. Module tên `http` nằm trong
package nên `import http.client` ở nơi khác vẫn là stdlib (import tuyệt đối).
"""
from __future__ import annotations

import hashlib
import http.client
import os
import random
import sqlite3
import time
import urllib.error
import urllib.request
import urllib.robotparser
from dataclasses import dataclass, field
from typing import Callable
from urllib.parse import urljoin, urlsplit

from .redact import scrub

PRODUCT = "vietneu-intel"                 # tên khớp nhóm User-agent trong robots.txt
VERSION = "0.1"
RETRY_STATUS = frozenset({429, 500, 502, 503, 504})
REDIRECT_STATUS = frozenset({301, 302, 303, 307, 308})
ROBOTS_TEMPORARY = frozenset({408, 429})    # 4xx tạm thời: KHÔNG phải "không có robots.txt" (RFC 9309), xử như 5xx
LOOPBACK = frozenset({"127.0.0.1", "localhost", "::1"})

Transport = Callable[[str, dict, float, int], tuple]


class HttpError(RuntimeError):
    pass


class ContactMissing(HttpError):
    """Chưa đặt liên hệ nên không được gọi mạng."""


class RobotsDisallowed(HttpError):
    pass


class CircuitOpen(HttpError):
    pass


class FetchFailed(HttpError):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


class _NetError(Exception):
    pass


@dataclass(frozen=True)
class Response:
    url: str                    # URL cuối (sau chuyển hướng), đã che bí mật
    status: int
    headers: dict = field(default_factory=dict)
    body: bytes | None = None   # None khi 304
    sha256: str | None = None   # băm thân; với 304 là băm của lần 200 đã lưu
    not_modified: bool = False

    @property
    def ok(self) -> bool:
        return self.status == 200 or self.not_modified


def contact_from_env(env: dict | None = None) -> str | None:
    env = os.environ if env is None else env
    value = (env.get("INTEL_CONTACT") or env.get("TREND_CONTACT") or "").strip()
    return value or None


def user_agent(contact: str | None) -> str:
    """`vietneu-intel/0.1 (+liên hệ)`. Liên hệ phải là email hoặc URL thật; không có thì ContactMissing."""
    contact = (contact or "").strip()
    if not contact or not ("@" in contact or contact.startswith("https://")) or any(c in contact for c in "\r\n()"):
        raise ContactMissing("đặt INTEL_CONTACT (email hoặc https://…) trước khi gọi mạng")
    return f"{PRODUCT}/{VERSION} (+{contact})"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def urllib_transport(url: str, headers: dict, timeout: float, max_bytes: int) -> tuple:
    """(mã, header chữ thường, thân). Không proxy, không tự theo redirect. Lỗi mạng -> _NetError."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        try:
            response = opener.open(request, timeout=timeout)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            body = response.read(max_bytes + 1)
            got = {k.lower(): v for k, v in response.headers.items()}
        # read(n) không báo lỗi khi máy chủ ngắt giữa chừng: thân ngắn hơn Content-Length là thân bị cắt, không được lưu.
        declared = str(got.get("content-length", "")).strip()
        status = getattr(response, "status", None) or response.code
        if status not in (204, 304) and declared.isdigit() and len(body) <= max_bytes and len(body) < int(declared):
            raise _NetError(f"thân bị cắt: nhận {len(body)}/{declared} byte")
        return status, got, body
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as exc:   # IncompleteRead, BadStatusLine…
        raise _NetError(scrub(f"{type(exc).__name__}: {exc}")) from None


class PoliteClient:
    def __init__(self, conn: sqlite3.Connection, *, contact: str | None = None, transport: Transport | None = None,
                 clock: Callable[[], float] = time.time, sleep: Callable[[float], None] = time.sleep,
                 rng: random.Random | None = None, min_interval: float = 2.0, jitter: float = 0.2,
                 max_attempts: int = 3, backoff_base: float = 2.0, backoff_cap: float = 300.0, timeout: float = 20.0,
                 max_bytes: int = 5_000_000, robots_ttl: float = 86_400.0, breaker_threshold: int = 3,
                 breaker_seconds: float = 86_400.0, max_redirects: int = 3):
        self.conn = conn
        self.ua = user_agent(contact if contact is not None else contact_from_env())
        self.transport = transport or urllib_transport
        self.clock, self.sleep, self.rng = clock, sleep, rng or random.Random()
        self.min_interval, self.jitter = float(min_interval), float(jitter)
        self.max_attempts, self.backoff_base, self.backoff_cap = int(max_attempts), float(backoff_base), float(backoff_cap)
        self.timeout, self.max_bytes = float(timeout), int(max_bytes)
        self.robots_ttl, self.max_redirects = float(robots_ttl), int(max_redirects)
        self.breaker_threshold, self.breaker_seconds = int(breaker_threshold), float(breaker_seconds)

    # ---------------- cổng URL ----------------
    @staticmethod
    def _split(url: str):
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        if parts.scheme not in ("http", "https") or not host:
            raise HttpError(f"URL không hợp lệ: {scrub(url)}")
        if parts.username or parts.password:
            raise HttpError("URL không được chứa tài khoản/mật khẩu")
        if parts.scheme == "http" and host not in LOOPBACK:
            raise HttpError(f"chỉ nhận https (http chỉ cho máy cục bộ): {scrub(url)}")
        return parts, host

    @staticmethod
    def _origin(parts) -> str:
        return f"{parts.scheme}://{parts.netloc.lower()}"

    # ---------------- trạng thái theo host ----------------
    def _host_row(self, host: str) -> sqlite3.Row:
        self.conn.execute("INSERT OR IGNORE INTO http_host (host) VALUES (?)", (host,))
        return self.conn.execute("SELECT * FROM http_host WHERE host = ?", (host,)).fetchone()

    def _check_breaker(self, host: str) -> None:
        row = self._host_row(host)
        if row["open_until"] > self.clock():
            raise CircuitOpen(f"{host}: đang ngắt mạch sau {row['fail_count']} lượt hỏng liên tiếp ({row['last_error']})")

    def _record(self, host: str, error: str | None) -> None:
        if error is None:
            self.conn.execute("UPDATE http_host SET fail_count = 0, open_until = 0, last_error = NULL WHERE host = ?", (host,))
            return
        fails = self._host_row(host)["fail_count"] + 1
        open_until = self.clock() + self.breaker_seconds if fails >= self.breaker_threshold else 0
        self.conn.execute("UPDATE http_host SET fail_count = ?, open_until = ?, last_error = ? WHERE host = ?",
                          (fails, open_until, scrub(error)[:200], host))

    def _send(self, url: str, host: str, headers: dict, min_interval: float, max_bytes: int) -> tuple:
        """Một request thật, sau khi chờ đủ khoảng cách của host. Client gọi tuần tự (kết nối SQLite gắn với một luồng) nên
        mỗi host chỉ có một kết nối một lúc; giữa các tiến trình, mốc `last_request_at` trong DB giữ khoảng cách."""
        last = self._host_row(host)["last_request_at"]
        gap = min_interval * (1.0 + self.rng.uniform(0.0, self.jitter))
        wait = last + gap - self.clock()
        if last and wait > 0:
            self.sleep(wait)
        try:
            status, got, body = self.transport(url, headers, self.timeout, max_bytes)
        finally:
            self.conn.execute("UPDATE http_host SET last_request_at = ? WHERE host = ?", (self.clock(), host))
        if len(body) > max_bytes:
            raise HttpError(f"thân vượt {max_bytes} byte: {scrub(url)}")
        return status, got, body

    def _backoff(self, attempt: int, headers: dict) -> float:
        retry_after = str(headers.get("retry-after", "")).strip()
        base = self.backoff_base * (2 ** (attempt - 1))
        if retry_after.isdigit():
            base = max(base, float(retry_after))
        return min(base, self.backoff_cap)

    # ---------------- robots ----------------
    def _robots(self, parts, host: str) -> tuple[int, str]:
        origin = self._origin(parts)
        row = self.conn.execute("SELECT status, body, expires_at FROM http_robots WHERE origin = ?", (origin,)).fetchone()
        if row and row["expires_at"] > self.clock():
            return row["status"], row["body"]
        url, status, body = origin + "/robots.txt", 0, b""
        for _ in range(self.max_redirects + 1):
            try:
                status, got, body = self._send(url, host, {"User-Agent": self.ua, "Accept": "text/plain,*/*;q=0.1"},
                                               self.min_interval, 512_000)
            except (_NetError, HttpError):
                status, body = 0, b""
                break
            target = got.get("location")
            if status in REDIRECT_STATUS and target:
                url = urljoin(url, target)
                try:
                    _, host = self._split(url)
                except HttpError:
                    status, body = 0, b""
                    break
                continue
            break
        text = body.decode("utf-8-sig", errors="replace") if status == 200 else ""    # utf-8-sig: BOM làm robotparser bỏ nhóm đầu
        now = self.clock()
        # Không đọc được robots (lỗi mạng/5xx/408/429/chuyển hướng hỏng): coi như cấm, và hỏi lại sau 1 giờ thay vì 24 giờ.
        settled = status == 200 or (400 <= status < 500 and status not in ROBOTS_TEMPORARY)
        ttl = self.robots_ttl if settled else min(self.robots_ttl, 3600.0)
        self.conn.execute(
            "INSERT INTO http_robots (origin, status, body, fetched_at, expires_at) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(origin) DO UPDATE SET status = excluded.status, body = excluded.body, "
            "fetched_at = excluded.fetched_at, expires_at = excluded.expires_at", (origin, status, text, now, now + ttl))
        return status, text

    def _robots_gate(self, url: str, parts, host: str) -> float:
        """Trả Crawl-delay (0 nếu không có); bị cấm thì RobotsDisallowed. Theo urllib.robotparser: 401/403 = cấm hết,
        4xx khác = cho hết; ở đây thêm: không đọc được (mạng/5xx) và 408/429 (lỗi tạm thời) = cấm."""
        status, text = self._robots(parts, host)
        if status == 200:
            parser = urllib.robotparser.RobotFileParser()
            parser.parse(text.splitlines())
            if not parser.can_fetch(PRODUCT, url):
                raise RobotsDisallowed(f"robots.txt cấm: {scrub(url)}")
            delay = parser.crawl_delay(PRODUCT)
            return min(float(delay), 60.0) if delay else 0.0
        if status in (401, 403) or status in ROBOTS_TEMPORARY or not 400 <= status < 500:
            raise RobotsDisallowed(f"không đọc được robots.txt ({status or 'lỗi mạng'}) nên không quét: {parts.netloc}")
        return 0.0

    # ---------------- GET ----------------
    def get(self, url: str, *, robots: bool = True, conditional: bool = True, min_interval: float | None = None,
            headers: dict | None = None, max_bytes: int | None = None, attempts: int | None = None) -> Response:
        """GET một URL. Trả Response cho mọi mã không thuộc diện thử lại (kể cả 404); 429/5xx/lỗi mạng sau khi thử lại
        hết lượt -> FetchFailed. `robots=False` CHỈ dành cho API có khoá/điều khoản riêng (vd Data API), không dùng để lách.
        `attempts` chỉ GIẢM được số lượt (vd 1 cho endpoint không chính thức: gặp 429 là dừng ngay, không thử lại)."""
        tries = self.max_attempts if attempts is None else max(1, min(int(attempts), self.max_attempts))
        interval = self.min_interval if min_interval is None else max(float(min_interval), self.min_interval)
        limit = self.max_bytes if max_bytes is None else int(max_bytes)
        for _ in range(self.max_redirects + 1):
            parts, host = self._split(url)
            self._check_breaker(host)
            gap = max(interval, self._robots_gate(url, parts, host)) if robots else interval
            response = self._get_once(url, host, gap, conditional, headers or {}, limit, tries)
            target = response.headers.get("location")
            if response.status in REDIRECT_STATUS and target:
                url = urljoin(url, target)
                continue
            return response
        raise FetchFailed(f"quá {self.max_redirects} lần chuyển hướng: {scrub(url)}")

    def _get_once(self, url: str, host: str, gap: float, conditional: bool, extra: dict, limit: int,
                  tries: int | None = None) -> Response:
        tries = self.max_attempts if tries is None else tries
        key = scrub(url)
        send = {"User-Agent": self.ua, "Accept-Encoding": "identity", **extra}
        cached = self.conn.execute("SELECT etag, last_modified, sha256 FROM http_cache WHERE url = ? AND status = 200",
                                   (key,)).fetchone() if conditional else None
        if cached:
            if cached["etag"]:
                send["If-None-Match"] = cached["etag"]
            if cached["last_modified"]:
                send["If-Modified-Since"] = cached["last_modified"]
        error = ""
        for attempt in range(1, tries + 1):
            got: dict = {}
            try:
                status, got, body = self._send(url, host, send, gap, limit)
            except _NetError as exc:
                status, body, error = 0, b"", str(exc)
            else:
                error = f"HTTP {status}"
            if status and status not in RETRY_STATUS:
                break
            if attempt < tries:
                self.sleep(self._backoff(attempt, got))
        else:
            self._record(host, error)
            raise FetchFailed(f"{key}: {error} sau {tries} lượt", status)
        if status == 304 and cached:
            self._record(host, None)
            return Response(key, 304, got, None, cached["sha256"], True)
        if status == 200:
            digest = hashlib.sha256(body).hexdigest()
            self.conn.execute(
                "INSERT INTO http_cache (url, etag, last_modified, sha256, status, fetched_at) VALUES (?, ?, ?, ?, 200, ?) "
                "ON CONFLICT(url) DO UPDATE SET etag = excluded.etag, last_modified = excluded.last_modified, "
                "sha256 = excluded.sha256, status = 200, fetched_at = excluded.fetched_at",
                (key, got.get("etag"), got.get("last-modified"), digest, self.clock()))
            self._record(host, None)
            return Response(key, 200, got, body, digest)
        if status == 403:                    # bị chặn: không thử lại, nhưng tính vào ngắt mạch
            self._record(host, error)
        return Response(key, status, got, body, hashlib.sha256(body).hexdigest())

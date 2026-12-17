"""`python3 -m intel corpus-sync`: nạp video của KÊNH MÌNH (kể cả riêng tư/hẹn giờ) vào corpus chống trùng (PO 14/12, #778).

Dùng token OAuth CHỈ-ĐỌC riêng của từng kênh (youtube.readonly), file `<thư mục>/<kênh>.json` cùng khuôn với
`youtube_auth.py` (`client_id`, `client_secret`, `refresh_token`). Thư mục: `$INTEL_YT_RO_DIR`, mặc định
`~/.config/intel/yt_ro` của user chạy intel. Không bao giờ in, ghi DB hay ghi raw token; access token chỉ sống trong bộ nhớ.

Mỗi kênh (mọi lượt đều trừ sổ quota TRƯỚC khi gọi, `QuotaLedger.reserve`):
  1. `channels.list mine=true` (1 đơn vị): channel_id + playlist uploads. Khác channel_id DB đang ghi cho kênh -> dừng
     (token nhầm kênh).
  2. `playlistItems.list` playlist uploads (1 đơn vị/trang 50). Chủ kênh thấy cả video riêng tư/hẹn giờ. Lượt thường
     dừng ở trang đầu tiên gặp video đã biết; `--full` đi hết.
  3. `search.list forMine=true type=video order=date` (100 đơn vị/trang), mặc định 1 trang, tối đa 1 lần/7 ngày/kênh
     (`--full` bỏ giãn cách), chỉ khi quota còn đủ; bắt video hẹn giờ mà playlist bỏ sót.
  4. `videos.list` (1 đơn vị/50 video) cho video mới + video đã biết chưa công khai (cập nhật hẹn giờ -> công khai).
Rồi đi ĐÚNG đường của `corpus-import` (`novelty.import_titles`). Tiêu đề chưa công khai chỉ nằm trong DB trên máy.
Kênh mình lỡ nằm trong danh sách đối thủ (tự dò trước khi biết channel_id) thì bị mute.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from .. import quota
from ..redact import scrub
from ..score import novelty
from ..store import iso
from . import yt_api
from .base import Ctx, SourceError

ENV_DIR = "INTEL_YT_RO_DIR"
DEFAULT_DIR = "~/.config/intel/yt_ro"
TOKEN_URL = "https://oauth2.googleapis.com/token"
ENV_TOKEN_URL, ENV_API_BASE = "INTEL_OAUTH_TOKEN_URL", "INTEL_YT_API_BASE"    # chỉ để test trỏ vào máy chủ giả
MAX_PLAYLIST_PAGES = 120              # 6.000 video
MAX_REFRESH = 500                     # video đã biết chưa công khai được hỏi lại mỗi lượt
SEARCH_EVERY = timedelta(days=7)
LOOPBACK = frozenset({"127.0.0.1", "localhost", "::1"})


class SyncError(RuntimeError):
    """Lỗi cấu hình/đăng nhập của một kênh (thông điệp đã che bí mật)."""


def token_dir(env: dict) -> Path:
    return Path(env.get(ENV_DIR) or DEFAULT_DIR).expanduser()


def token_file(env: dict, kenh: str) -> Path:
    return token_dir(env) / f"{kenh}.json"


def _check_url(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme != "https" and not (parts.scheme == "http" and parts.hostname in LOOPBACK):
        raise SyncError("URL OAuth/API phải là https (http chỉ cho máy cục bộ)")
    if parts.username or parts.password:
        raise SyncError("URL không được chứa thông tin đăng nhập")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def access_token(path: Path, token_url: str = TOKEN_URL, opener=None) -> str:
    """Đổi refresh_token chỉ-đọc lấy access_token (POST form). Lỗi -> SyncError không mang giá trị bí mật nào."""
    _check_url(token_url)
    try:
        creds = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise SyncError(f"không đọc được file token {path.name}") from None
    if not isinstance(creds, dict) or not all(isinstance(creds.get(k), str) and creds[k]
                                              for k in ("client_id", "client_secret", "refresh_token")):
        raise SyncError(f"file token {path.name} thiếu client_id/client_secret/refresh_token")
    data = urlencode({"client_id": creds["client_id"], "client_secret": creds["client_secret"],
                      "refresh_token": creds["refresh_token"], "grant_type": "refresh_token"}).encode("utf-8")
    request = urllib.request.Request(token_url, data=data, method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
    # không theo chuyển hướng: 307 sẽ gửi lại nguyên body có client_secret/refresh_token sang chỗ khác
    opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)
    try:
        with opener.open(request, timeout=30) as response:
            body = json.loads(response.read(200_000))
    except urllib.error.HTTPError as exc:
        raise SyncError(f"đổi access token hỏng: HTTP {exc.code} (token chỉ-đọc bị thu hồi? đăng nhập lại)") from None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise SyncError(f"đổi access token hỏng: {type(exc).__name__}") from None
    token = body.get("access_token") if isinstance(body, dict) else None
    if not isinstance(token, str) or not token:
        raise SyncError("máy chủ OAuth không trả access_token")
    return token


class OwnApi:
    """Data API bằng access token của chủ kênh (header Bearer, không có trong URL nên không vào http_cache/log).

    Đi đường HTTP RIÊNG, không qua `PoliteClient` của radar: lỗi quyền OAuth của một kênh (403 do thiếu scope, token bị
    thu hồi) không được cộng vào bộ ngắt mạch `http_host` của www.googleapis.com, kẻo radar (khoá API) tê liệt 24 giờ."""

    def __init__(self, ctx: Ctx, token: str, base: str = yt_api.BASE, job: str = "corpus_sync", opener=None):
        _check_url(base)
        self.ctx, self.token, self.base, self.job = ctx, token, base.rstrip("/"), job
        self.opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)

    def call(self, method: str, params: dict) -> dict:
        self.ctx.ledger.reserve(method, job=self.job, now=self.ctx.now)
        url = f"{self.base}/{yt_api.PATHS[method]}?{urlencode(params)}"
        request = urllib.request.Request(url, method="GET", headers={
            "Authorization": f"Bearer {self.token}", "Accept": "application/json", "User-Agent": "vietneu-intel-corpus-sync"})
        try:
            with self.opener.open(request, timeout=30) as response:
                body = response.read(5_000_000)
        except urllib.error.HTTPError as exc:
            raise SourceError(f"{method}: HTTP {exc.code}", "http_error") from None
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise SourceError(scrub(f"{method}: {type(exc).__name__}").replace(self.token, "***"), "http_error") from None
        data = json.loads(body or b"{}")
        if not isinstance(data, dict):
            raise SourceError(f"{method}: phản hồi không phải object", "parse_error")
        return data


def _stale_count(conn, channel_id: str) -> int:
    """Số video đã biết mà chưa công khai (sẽ hỏi lại videos.list lượt này)."""
    return conn.execute("SELECT COUNT(*) FROM (SELECT 1 FROM video WHERE channel_id = ? AND (privacy_status IS NULL OR "
                        "privacy_status != 'public') LIMIT ?)", (channel_id, MAX_REFRESH)).fetchone()[0]


def _pages(api: OwnApi, method: str, params: dict, limit: int, stop=None):
    token = None
    for _ in range(limit):
        data = api.call(method, {**params, **({"pageToken": token} if token else {})})
        yield data
        token = data.get("nextPageToken")
        if not token or (stop and stop(data)):
            return


def parse_own_videos(data: dict) -> list[dict]:
    """videos.list của chủ kênh -> [{"id", "title", "privacy_status", "duration_seconds"}] (khuôn corpus-import)."""
    out = []
    for item in data.get("items", []):
        snippet, status = item.get("snippet", {}), item.get("status", {})
        title = " ".join(str(snippet.get("title") or "").split())
        if not item.get("id") or not title:
            continue
        out.append({"id": item["id"], "title": title, "privacy_status": status.get("privacyStatus"),
                    "duration_seconds": yt_api.seconds(item.get("contentDetails", {}).get("duration")) or 0})
    return out


def sync_channel(ctx: Ctx, kenh: str, api: OwnApi, *, full: bool = False, search_pages: int = 1) -> dict:
    """Một kênh. Trả {"channel_id", "listed", "searched", "imported", "search": "ok|skipped:<lý do>|off"}."""
    conn = ctx.conn
    found = api.call("channels.list", {"part": "id,contentDetails", "mine": "true"}).get("items") or []
    if not found or not found[0].get("id"):
        raise SyncError(f"{kenh}: channels.list mine=true không trả kênh nào")
    channel_id = found[0]["id"]
    uploads = (found[0].get("contentDetails", {}).get("relatedPlaylists", {}) or {}).get("uploads") or yt_api.uploads_playlist(channel_id)
    row = conn.execute("SELECT channel_id FROM channel WHERE kenh = ?", (kenh,)).fetchone()
    if row and row["channel_id"] and row["channel_id"] != channel_id:
        raise SyncError(f"{kenh}: token thuộc kênh khác kênh DB đang ghi; kiểm lại file token")
    other = conn.execute("SELECT kenh FROM channel WHERE channel_id = ? AND kenh != ?", (channel_id, kenh)).fetchone()
    if other:
        raise SyncError(f"{kenh}: token trùng kênh của {other['kenh']}; kiểm lại file token")
    known = {r[0] for r in conn.execute("SELECT video_id FROM video WHERE channel_id = ?", (channel_id,))}

    ids: list[str] = []
    stop = None if full else (lambda data: any(v["video_id"] in known for v in yt_api.parse_playlist_items(data)))
    for data in _pages(api, "playlistItems.list", {"part": "snippet,status", "playlistId": uploads, "maxResults": 50},
                       MAX_PLAYLIST_PAGES, stop):
        ids += [v["video_id"] for v in yt_api.parse_playlist_items(data)]
    listed = len(ids)

    search_note, searched = "off", 0
    if search_pages > 0:
        last = conn.execute("SELECT MAX(finished_at) FROM job_run WHERE job = ? AND status = 'ok'",
                            (f"corpus_search:{kenh}",)).fetchone()[0]
        # Chỉ search khi còn đủ cho trọn các trang search VÀ các lượt videos.list sau đó (kể cả video search có thể thêm),
        # và chưa chạm trần LƯỢT search.list/ngày: hết giữa chừng thì mất luôn video đã lấy từ playlist.
        pending = len({i for i in ids if i not in known}) + _stale_count(conn, channel_id) + search_pages * 50
        need = search_pages * quota.UNIT_COST["search.list"] + -(-pending // 50) * quota.UNIT_COST["videos.list"]
        cap = ctx.ledger.call_caps.get("search.list")
        if not full and last and last > iso(ctx.now - SEARCH_EVERY):
            search_note = "skipped:7d"
        elif ctx.ledger.remaining(ctx.now) < need:
            search_note = "skipped:quota"
        elif cap is not None and ctx.ledger.calls("search.list", ctx.now) + search_pages > cap:
            search_note = "skipped:call_cap"
        else:
            for data in _pages(api, "search.list", {"part": "id", "forMine": "true", "type": "video", "order": "date",
                                                    "maxResults": 50}, search_pages):
                got = [item["id"]["videoId"] for item in data.get("items", [])
                       if isinstance(item.get("id"), dict) and item["id"].get("videoId")]
                searched += len(got)
                ids += got
            search_note = "ok"

    stale = [r[0] for r in conn.execute(
        "SELECT video_id FROM video WHERE channel_id = ? AND (privacy_status IS NULL OR privacy_status != 'public') "
        "ORDER BY video_id LIMIT ?", (channel_id, MAX_REFRESH))]
    wanted = list(dict.fromkeys([i for i in ids if i not in known] + stale))
    videos: list[dict] = []
    for start in range(0, len(wanted), 50):
        data = api.call("videos.list", {"part": "snippet,status,contentDetails", "id": ",".join(wanted[start:start + 50]),
                                        "maxResults": 50})
        videos += parse_own_videos(data)
    imported = novelty.import_titles(conn, kenh, videos, ctx.now, channel_id)
    if search_note == "ok":                    # chỉ ghi mốc giãn cách 7 ngày khi lượt search đã nạp xong
        conn.execute("INSERT INTO job_run (job, started_at, finished_at, status, exit_code, note) VALUES (?, ?, ?, 'ok', 0, '')",
                     (f"corpus_search:{kenh}", ctx.stamp, ctx.stamp))
    conn.execute("UPDATE competitor SET status = 'muted', note = 'kênh mình (corpus-sync)' "
                 "WHERE channel_id = ? AND status = 'active'", (channel_id,))
    return {"channel_id": channel_id, "listed": listed, "searched": searched, "imported": imported, "search": search_note}


def run(ctx: Ctx, kenhs: list[str], *, full: bool = False, search_pages: int = 1, opener=None,
        log=print) -> dict[str, dict]:
    """Đồng bộ nhiều kênh; một kênh hỏng (thiếu token, token nhầm, hết quota) không chặn kênh khác."""
    env = ctx.env
    token_url = env.get(ENV_TOKEN_URL) or TOKEN_URL
    base = env.get(ENV_API_BASE) or yt_api.BASE
    out: dict[str, dict] = {}
    for kenh in kenhs:
        path = token_file(env, kenh)
        if not path.is_file():
            out[kenh] = {"error": f"chưa có token chỉ-đọc ({ENV_DIR}/{kenh}.json)"}
            continue
        try:
            token = access_token(path, token_url, opener)
            out[kenh] = sync_channel(ctx, kenh, OwnApi(ctx, token, base, opener=opener), full=full, search_pages=search_pages)
        except (SyncError, SourceError, quota.QuotaExceeded, ValueError) as exc:
            if ctx.conn.in_transaction:
                ctx.conn.execute("ROLLBACK")
            out[kenh] = {"error": scrub(str(exc))}
        status = "ok" if "error" not in out[kenh] else "failed"
        ctx.conn.execute(
            "INSERT INTO job_run (job, started_at, finished_at, status, exit_code, message, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (f"corpus_sync:{kenh}", ctx.stamp, ctx.stamp, status, 0 if status == "ok" else 1,
             scrub(out[kenh].get("error", ""))[:500], "" if status == "ok" else "error"))
    return out


def default_kenhs(configs: dict, env: dict) -> list[str]:
    """`--kenh all`: mọi kênh có khối intel VÀ có file token chỉ-đọc."""
    return [k for k in sorted(configs) if token_file(env, k).is_file()]


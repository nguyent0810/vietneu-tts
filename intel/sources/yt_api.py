"""YouTube Data API v3, dữ liệu công khai bằng API key (plan 2.1, 2.4). Tự tắt khi chưa có `$INTEL_YT_API_KEY`.

Mọi lượt gọi trừ sổ quota TRƯỚC khi gọi (`QuotaLedger.reserve`); vượt trần thì dừng. Không dùng OAuth, không ghi gì
lên YouTube. `robots=False` vì đây là API chính thức có điều khoản riêng (không phải quét trang).

Việc mỗi vòng (`collect`):
  1. đổi handle -> channel_id cho đối thủ cố định chưa có id (`channels.list`, 1 đơn vị/kênh, một lần);
  2. liệt kê video mới của từng đối thủ (`playlistItems.list`, 1 đơn vị/kênh, tối đa 2 vòng/ngày);
  3. chụp view video dưới 14 ngày (`videos.list`, 1 đơn vị/50 video, cách nhau >= 5,5 giờ);
  4. SAU CÙNG, dò đối thủ cho MỘT kênh mỗi ngày, xoay vòng (`search.list`, 8 lượt × 100 = 800 đơn vị; logic của
     hf_trends.discover), chỉ khi quota còn đủ cho trọn 8 lượt + lượt kiểm ứng viên. Kênh CHƯA từng dò được ưu tiên
     (T6: FS/MIM/VSD còn rỗng). Mỗi ứng viên mới qua bộ lọc liên quan (`competitors.relevance`, <= 20 tiêu đề gần nhất
     qua `playlistItems.list`, 1 đơn vị); trượt thì lưu `status='rejected'` kèm lý do để không kiểm lại.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timedelta
from urllib.parse import urlencode

from .. import deny, noise, quota
from ..store import iso
from . import competitors, own_stats, registry
from .base import Ctx, Skip, SourceError
from .yt_rss import _utc, store

BASE = "https://www.googleapis.com/youtube/v3"
ENV_KEY = "INTEL_YT_API_KEY"
PATHS = {"videos.list": "videos", "playlistItems.list": "playlistItems", "channels.list": "channels", "search.list": "search"}
SHORT_MAX_SECONDS = 180                 # cùng quy ước với bảng `video` (intel/schema.sql): short <= 180 s
LIST_ROUNDS_PER_DAY = 2                 # playlistItems mỗi đối thủ: cách nhau >= 11 giờ
SNAPSHOT_MIN_GAP = timedelta(hours=5, minutes=30)
SNAPSHOT_MAX_AGE = timedelta(days=14)
DISCOVER_EVERY = timedelta(days=5)      # 6 kênh xoay vòng theo ngày PT: tới lượt (6 ngày/lần) thì chắc chắn đã quá 5 ngày
DISCOVER_DURATIONS = ("long", "medium")
DISCOVER_KEEP = 20
DISCOVER_MIN_HITS = 2
RESOLVE_RETRY = timedelta(days=1)       # handle hỏi hụt: thử lại tối đa một lần/ngày
_DURATION = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")


def api_key(env: dict) -> str | None:
    return (env.get(ENV_KEY) or "").strip() or None


def seconds(duration: str | None) -> int | None:
    """'PT1H2M3S' -> 3723. Không đọc được -> None."""
    match = _DURATION.match(duration or "")
    if not match or not any(match.groups()):
        return None
    days, hours, minutes, secs = (int(part or 0) for part in match.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + secs


def uploads_playlist(channel_id: str) -> str:
    return "UU" + channel_id[2:]


# ---------------- parser thuần ----------------
def parse_channels(data: dict) -> list[dict]:
    return [{"channel_id": item["id"], "title": item.get("snippet", {}).get("title", ""),
             "handle": item.get("snippet", {}).get("customUrl")} for item in data.get("items", []) if item.get("id")]


def parse_playlist_items(data: dict) -> list[dict]:
    out = []
    for item in data.get("items", []):
        details, snippet = item.get("contentDetails", {}), item.get("snippet", {})
        video_id = details.get("videoId") or snippet.get("resourceId", {}).get("videoId")
        if video_id:
            out.append({"video_id": video_id, "published_at": details.get("videoPublishedAt") or snippet.get("publishedAt"),
                        "title": snippet.get("title", "")})
    return out


def parse_videos(data: dict) -> list[dict]:
    """Chỉ video công khai có số view (kênh ẩn view hoặc video riêng tư bị bỏ). Video đang/sắp phát trực tiếp bị bỏ
    theo `intel/data/noise_filter.json` (live_broadcast_drop)."""
    out = []
    for item in data.get("items", []):
        snippet, stats = item.get("snippet", {}), item.get("statistics", {})
        if "viewCount" not in stats or not snippet.get("title") or snippet.get("liveBroadcastContent") in noise.live_drop():
            continue
        length = seconds(item.get("contentDetails", {}).get("duration"))
        out.append({
            "video_id": item["id"], "channel_id": snippet.get("channelId", ""), "title": " ".join(snippet["title"].split()),
            "published_at": snippet.get("publishedAt"), "duration_seconds": length,
            "format": None if length is None else ("short" if length <= SHORT_MAX_SECONDS else "long"),
            "views": int(stats["viewCount"]),
            "likes": int(stats["likeCount"]) if str(stats.get("likeCount", "")).isdigit() else None,
            "comments": int(stats["commentCount"]) if str(stats.get("commentCount", "")).isdigit() else None,
        })
    return out


def parse_search(data: dict) -> list[dict]:
    out = []
    for item in data.get("items", []):
        snippet = item.get("snippet", {})
        video_id = item.get("id", {}).get("videoId") if isinstance(item.get("id"), dict) else None
        if video_id and snippet.get("channelId"):
            out.append({"video_id": video_id, "channel_id": snippet["channelId"], "channel_title": snippet.get("channelTitle", ""),
                        "title": snippet.get("title", ""), "description": snippet.get("description", "")})
    return out


# ---------------- gọi API ----------------
class Api:
    def __init__(self, ctx: Ctx, key: str, job: str = "radar"):
        self.ctx, self.key, self.job = ctx, key, job

    def call(self, method: str, params: dict, attempts: int | None = None) -> dict:
        """`attempts` chỉ giảm số lượt thử của PoliteClient (vd 1 cho search.list của dò ngách: 429 là dừng, không thử lại);
        None giữ mặc định của client."""
        self.ctx.ledger.reserve(method, job=self.job, now=self.ctx.now)
        url = f"{BASE}/{PATHS[method]}?{urlencode({**params, 'key': self.key})}"
        body = self.ctx.fetch("yt_api", url, robots=False, conditional=False, attempts=attempts)
        data = json.loads(body or b"{}")
        if not isinstance(data, dict):
            raise SourceError(f"{method}: phản hồi không phải object", "parse_error")
        return data


def _handles(ctx: Ctx) -> list[tuple[str, str, str | None]]:
    """(kênh, handle, tên) chờ đổi ra channel_id: mục chỉ có handle trong hồ sơ kênh + hàng chờ `competitor add`."""
    out: dict[tuple[str, str], tuple[str, str, str | None]] = {}
    for kenh, cfg in sorted(ctx.configs.items()):
        for item in cfg.competitors.fixed:
            if "channel_id" not in item:
                out.setdefault((kenh, item["handle"].casefold()), (kenh, item["handle"], item["name"]))
    for row in ctx.conn.execute("SELECT kenh, handle, name FROM competitor_pending ORDER BY kenh, handle"):
        out[(row[0], row[1].casefold())] = (row[0], row[1], row[2] or out.get((row[0], row[1].casefold()), (0, 0, None))[2])
    return [out[key] for key in sorted(out)]


def resolve_handles(ctx: Ctx, api: Api) -> int:
    """Đổi handle -> channel_id (`channels.list`, 1 đơn vị). Đã biết thì không hỏi; hỏi hụt/hỏng thì ghi hàng chờ, thử lại
    sau 1 ngày. Một handle hỏng không chặn handle khác."""
    done = 0
    retry_after = iso(ctx.now - RESOLVE_RETRY)
    for kenh, handle, name in _handles(ctx):
        known = ctx.conn.execute("SELECT 1 FROM competitor WHERE kenh = ? AND handle = ? COLLATE NOCASE", (kenh, handle)).fetchone()
        if known:
            ctx.conn.execute("DELETE FROM competitor_pending WHERE kenh = ? AND handle = ?", (kenh, handle))
            continue
        tried = ctx.conn.execute("SELECT last_tried_at FROM competitor_pending WHERE kenh = ? AND handle = ?", (kenh, handle)).fetchone()
        if tried and tried[0] and tried[0] > retry_after:
            continue
        try:
            found = parse_channels(api.call("channels.list", {"part": "id,snippet", "forHandle": handle}))
            note = "" if found else "channels.list không thấy handle"
        except SourceError as exc:
            found, note = [], f"lỗi {exc.note}"
        if found:
            competitors.upsert_fixed(ctx.conn, kenh, found[0]["channel_id"], name or found[0]["title"], handle, ctx.stamp)
            forced = ctx.conn.execute("SELECT force_active FROM competitor_pending WHERE kenh = ? AND handle = ?",
                                      (kenh, handle)).fetchone()
            if forced and forced[0]:        # Lead `add` tay: bật lại cả kênh auto đang muted/rejected
                ctx.conn.execute("UPDATE competitor SET status = 'active', note = ? WHERE kenh = ? AND channel_id = ?",
                                 (f"add tay {ctx.stamp[:10]}", kenh, found[0]["channel_id"]))
            ctx.conn.execute("DELETE FROM competitor_pending WHERE kenh = ? AND handle = ?", (kenh, handle))
            done += 1
            continue
        ctx.conn.execute(
            "INSERT INTO competitor_pending (kenh, handle, name, added_at, last_tried_at, tries, note) VALUES (?, ?, ?, ?, ?, 1, ?) "
            "ON CONFLICT(kenh, handle) DO UPDATE SET last_tried_at = excluded.last_tried_at, tries = competitor_pending.tries + 1, "
            "note = excluded.note", (kenh, handle, name, ctx.stamp, ctx.stamp, note))
    return done


def fetch_titles(api: Api, channel_id: str) -> list[str]:
    """<= 20 tiêu đề gần nhất qua uploads playlist (`playlistItems.list` part=snippet, 1 đơn vị)."""
    data = api.call("playlistItems.list", {"part": "snippet", "playlistId": uploads_playlist(channel_id),
                                           "maxResults": competitors.VET_TITLES})
    return [item["title"] for item in parse_playlist_items(data)]


def rank_discovered(cfg, hits: list[dict], own_channel_id: str | None = None) -> list[dict]:
    """Kênh có >= 2 video khớp ngách (tiêu đề + mô tả) và không dính deny-list, xếp theo số lần xuất hiện; giữ 20."""
    count: Counter = Counter()
    names: dict[str, str] = {}
    seen_videos: set[str] = set()       # một video khớp nhiều truy vấn gần nghĩa chỉ tính một lần
    for hit in hits:
        text = f"{hit['title']} {hit['description']}"
        if hit["video_id"] in seen_videos:
            continue
        seen_videos.add(hit["video_id"])
        if hit["channel_id"] == own_channel_id or not cfg.niche_match(text) or deny.reason(hit["title"], cfg):
            continue
        count[hit["channel_id"]] += 1
        names.setdefault(hit["channel_id"], hit["channel_title"])
    ranked = sorted(count.items(), key=lambda pair: (-pair[1], pair[0]))
    return [{"channel_id": cid, "name": names[cid], "hits": n} for cid, n in ranked if n >= DISCOVER_MIN_HITS][:DISCOVER_KEEP]


def _pick_kenh(ctx: Ctx) -> str | None:
    """Kênh dò hôm nay. Kênh chưa từng dò xong được ưu tiên (xoay trong nhóm đó), rồi mới xoay vòng cả 6 theo ngày PT.
    Mỗi ngày PT dò tối đa một kênh; mỗi kênh cách nhau >= 5 ngày."""
    kenhs = sorted(k for k, cfg in ctx.configs.items() if cfg.competitors.auto_discover)
    if not kenhs:
        return None
    today = quota.pacific_date(ctx.now)
    last_any = ctx.conn.execute("SELECT MAX(finished_at) FROM job_run WHERE job LIKE 'discover:%' AND status = 'ok'").fetchone()[0]
    if last_any and quota.pacific_date(datetime.fromisoformat(last_any.replace("Z", "+00:00"))) == today:
        return None
    done = {row[0].split(":", 1)[1] for row in ctx.conn.execute(
        "SELECT DISTINCT job FROM job_run WHERE job LIKE 'discover:%' AND status = 'ok'")}
    pool = [k for k in kenhs if k not in done] or kenhs
    kenh = pool[today.toordinal() % len(pool)]
    last = ctx.conn.execute("SELECT MAX(finished_at) FROM job_run WHERE job = ? AND status = 'ok'", (f"discover:{kenh}",)).fetchone()[0]
    if last and last > iso(ctx.now - DISCOVER_EVERY):
        return None
    return kenh


def discover(ctx: Ctx, api: Api) -> int:
    """Dò đối thủ cho kênh tới lượt hôm nay (theo ngày PT), lọc liên quan từng ứng viên mới. Trả số kênh được NHẬN."""
    kenh = _pick_kenh(ctx)
    if kenh is None:
        return 0
    cfg = ctx.configs[kenh]
    # Dò là việc "được ăn cả, ngã về không": chỉ bắt đầu khi quota còn đủ cho TRỌN bộ truy vấn + lượt kiểm ứng viên, kẻo
    # đốt vài trăm đơn vị rồi vứt kết quả giữa chừng.
    calls = len(cfg.competitors.discover_queries) * len(DISCOVER_DURATIONS)
    need = calls * quota.UNIT_COST["search.list"] + DISCOVER_KEEP * quota.UNIT_COST["playlistItems.list"]
    cap = ctx.ledger.call_caps.get("search.list")
    if ctx.ledger.remaining(ctx.now) < need or (cap is not None and ctx.ledger.calls("search.list", ctx.now) + calls > cap):
        raise quota.QuotaExceeded(f"dò đối thủ {kenh} cần {need} đơn vị ({calls} lượt search.list + {DISCOVER_KEEP} lượt kiểm), "
                                  f"quota còn {ctx.ledger.remaining(ctx.now)}: bỏ qua, không gọi lượt nào")
    own = ctx.conn.execute("SELECT channel_id FROM channel WHERE kenh = ?", (kenh,)).fetchone()
    after = iso(ctx.now - timedelta(days=120))
    hits: list[dict] = []
    for query in cfg.competitors.discover_queries:
        for duration in DISCOVER_DURATIONS:
            hits += parse_search(api.call("search.list", {
                "part": "snippet", "q": query, "type": "video", "order": "viewCount", "regionCode": "VN",
                "relevanceLanguage": "vi", "publishedAfter": after, "videoDuration": duration, "maxResults": 50}))
    accepted = 0
    for item in rank_discovered(cfg, hits, own[0] if own else None):
        known = ctx.conn.execute("SELECT status FROM competitor WHERE kenh = ? AND channel_id = ?", (kenh, item["channel_id"])).fetchone()
        if known:                       # đã có (kể cả muted/rejected): không kiểm lại, chỉ cập nhật số lần xuất hiện
            if known[0] == "active":
                ctx.conn.execute("UPDATE competitor SET note = ? WHERE kenh = ? AND channel_id = ?",
                                 (f"hits={item['hits']}", kenh, item["channel_id"]))
            continue
        try:
            titles = fetch_titles(api, item["channel_id"])
        except SourceError:             # kênh hỏng: bỏ, lần dò sau thử lại
            continue
        score = competitors.relevance(cfg, titles, item["name"])
        status = "active" if score["ok"] else "rejected"
        accepted += score["ok"]
        ctx.conn.execute(
            "INSERT INTO competitor (kenh, channel_id, name, origin, status, first_seen_at, note) VALUES (?, ?, ?, 'auto', ?, ?, ?)",
            (kenh, item["channel_id"], item["name"], status, ctx.stamp, f"hits={item['hits']}; {score['reason']}"[:300]))
    ctx.conn.execute("INSERT INTO job_run (job, started_at, finished_at, status, exit_code, note) VALUES (?, ?, ?, 'ok', 0, '')",
                     (f"discover:{kenh}", ctx.stamp, ctx.stamp))
    return accepted


def list_new_videos(ctx: Ctx, api: Api) -> int:
    """15 video mới nhất của từng đối thủ; ghi `ext_video` tạm (tiêu đề lấy ở bước snapshot)."""
    gap = iso(ctx.now - timedelta(hours=24 / LIST_ROUNDS_PER_DAY - 1))
    count, failed, asked = 0, 0, 0
    for channel_id in competitors.channel_ids(ctx):
        last = ctx.conn.execute("SELECT MAX(last_checked_at) FROM competitor WHERE channel_id = ?", (channel_id,)).fetchone()[0]
        if last and last > gap:
            continue
        asked += 1
        try:
            data = api.call("playlistItems.list", {"part": "contentDetails", "playlistId": uploads_playlist(channel_id), "maxResults": 15})
        except SourceError as exc:
            if exc.status == 404:       # kênh đã xoá hoặc ẩn: API vẫn khoẻ, vòng sau hỏi lại như kênh khác
                print(f"  yt_api: kênh đối thủ {channel_id} trả 404 (đã xoá hoặc ẩn)")
                ctx.conn.execute("UPDATE competitor SET last_checked_at = ? WHERE channel_id = ?", (ctx.stamp, channel_id))
            else:
                failed += 1
            continue
        for item in parse_playlist_items(data):
            known = ctx.conn.execute("SELECT 1 FROM ext_video WHERE video_id = ?", (item["video_id"],)).fetchone()
            if not known:
                ctx.conn.execute(
                    "INSERT INTO ext_video (video_id, channel_id, title, published_at, source, first_seen_at) VALUES (?, ?, '', ?, 'yt_api', ?)",
                    (item["video_id"], channel_id, _utc(item["published_at"]), ctx.stamp))
                count += 1
        ctx.conn.execute("UPDATE competitor SET last_checked_at = ? WHERE channel_id = ?", (ctx.stamp, channel_id))
    if failed and failed == asked:
        raise SourceError(f"playlistItems.list hỏng cả {failed} kênh", "http_error")
    return failed


def snapshot(ctx: Ctx, api: Api) -> int:
    """Chụp view các video đối thủ dưới 14 ngày chưa chụp trong 5,5 giờ gần đây (và video vừa thấy, chưa có tiêu đề).
    Chỉ video của kênh còn 'active' ở ít nhất một ngách: kênh đã mute/reject không tốn quota."""
    rows = ctx.conn.execute(
        "SELECT v.video_id FROM ext_video v WHERE (v.published_at IS NULL OR v.published_at >= ? OR v.title = '') "
        "AND EXISTS (SELECT 1 FROM competitor c WHERE c.channel_id = v.channel_id AND c.status = 'active') "
        "AND NOT EXISTS (SELECT 1 FROM ext_video_snapshot s WHERE s.video_id = v.video_id AND s.captured_at > ?) "
        "ORDER BY v.video_id", (iso(ctx.now - SNAPSHOT_MAX_AGE), iso(ctx.now - SNAPSHOT_MIN_GAP))).fetchall()
    ids = [row[0] for row in rows]
    count = 0
    for start in range(0, len(ids), 50):
        batch = ids[start:start + 50]
        data = api.call("videos.list", {"part": "snippet,contentDetails,statistics", "id": ",".join(batch), "maxResults": 50})
        count += store(ctx, parse_videos(data), "yt_api")
    # Video đã thấy ở playlist nhưng API không trả (riêng tư/xoá/ẩn view): bỏ dòng tạm chưa có tiêu đề.
    ctx.conn.execute("DELETE FROM ext_video WHERE title = '' AND first_seen_at < ?", (iso(ctx.now - timedelta(days=2)),))
    return count


def collect(ctx: Ctx) -> tuple[int, str]:
    if not registry.enabled(registry.endpoint("yt_api")):
        raise Skip("yt_api tắt trong sổ nguồn", "tos_blocked")
    key = api_key(ctx.env)
    if not key:
        raise Skip(f"chưa đặt {ENV_KEY}", "no_api_key")
    api = Api(ctx, key)
    # Việc P0 rẻ (1 đơn vị/lượt) chạy TRƯỚC; dò đối thủ (800 đơn vị) chạy sau cùng và chỉ khi quota còn đủ trọn bộ.
    resolve_handles(ctx, api)
    note = "partial" if list_new_videos(ctx, api) else ""
    count = snapshot(ctx, api)
    try:
        own_stats.collect(ctx, api)
    except (SourceError, quota.QuotaExceeded):
        note = note or "partial"        # thiếu số nhà không làm hỏng phần đối thủ
    try:
        discover(ctx, api)
    except quota.QuotaExceeded:
        note = "quota"                  # không đủ quota cho search hôm nay: việc theo dõi đối thủ ở trên đã xong
    except SourceError:
        note = "partial"                # dò đối thủ hỏng không ảnh hưởng số đã thu
    return count, note


RESERVE_ROW = "dành sẵn: search.list theo cầu (<= 20 lượt; #856 dò ngách tuần dùng <= 12 lượt, 1 ngày/tuần)"


def daily_budget(competitors: int = 150, own_videos: int = 4200, own_recent: int = 400, ext_tracked: int = 2100) -> dict:
    """Ước tính đơn vị Data API mỗi ngày (plan 2.4, cập nhật cho việc yt_rss bị robots chặn). Tổng phải <= 4.000.

    T2 chỉ tiêu ba dòng đầu; các dòng 'T3'/'T5' là phần dành sẵn cho ticket sau, tính vào tổng để không vượt trần chung."""
    pages = lambda n: -(-n // 50)       # noqa: E731
    rows = {
        "T2 playlistItems.list đối thủ": competitors * LIST_ROUNDS_PER_DAY,
        "T2 videos.list snapshot đối thủ (4 lần/ngày)": pages(ext_tracked) * 4,
        "T2 search.list dò đối thủ (1 kênh/ngày, 8 lượt)": 8 * quota.UNIT_COST["search.list"],
        "T2 channels.list đổi handle (hiếm)": 6,
        "video của mình: chụp view cả kho (đủ lượt trong tuần, tính trọn một ngày)": pages(own_videos) * 2,
        "video của mình dưới 14 ngày (4 lần/ngày)": pages(own_recent) * 4,
        "T3 corpus-sync search.list forMine (6 kênh, 1 trang/7 ngày)": -(-6 * quota.UNIT_COST["search.list"] // 7),
        RESERVE_ROW: 20 * quota.UNIT_COST["search.list"],
        "T5 bình luận": 150,
    }
    return {"rows": rows, "total": sum(rows.values()), "t2_only": sum(v for k, v in rows.items() if k.startswith("T2")),
            "target": 4000, "hard_cap": quota.DEFAULT_DAILY_CAP}

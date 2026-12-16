"""Dò kênh/ngách mới mỗi tuần một lần (#856 v3): video tiếng Việt 7 ngày có view vượt xa số người đăng ký của kênh.

Mỗi tuần một lượt (cách nhau >= 7 ngày, chỉ trong lượt radar có khoá Data API):
  1. `search.list` (100 đơn vị/lượt) cho truy vấn `discovery.scan` của từng kênh + tối đa 3 cụm gợi ý ĐANG LÊN (mới so với 28
     ngày), video đăng trong 7 ngày, regionCode=VN, relevanceLanguage=vi, xếp theo view; tổng <= 12 lượt (1.200 đơn vị);
  2. `videos.list` (1 đơn vị/50 video) lấy view, `channels.list` (1 đơn vị/50 kênh) lấy số người đăng ký công khai;
  3. giữ video tiêu đề tiếng Việt (có dấu), khớp ngách kênh, không dính deny-list/nhiễu; chấm r = view / max(sub, 100).
Ước lượng và ghi sổ quota TRƯỚC khi gọi (`QuotaLedger.reserve` trong `yt_api.Api.call`); chỉ bắt đầu khi quota còn đủ cho
trọn lượt dò + 1.000 đơn vị dự phòng cho các vòng radar còn lại trong ngày, và search.list còn trong trần 60 lượt/ngày.
Mọi lệnh gọi chỉ thử 1 lần; 429/403/cầu dao mở thì dừng nguồn đến hết ngày (`source_halt`). Một ngày PT chỉ chạy search.list
của dò ngách một lượt: lượt trước hỏng giữa chừng (videos/channels lỗi) thì lượt radar sau cùng ngày Skip("quota").

Kết quả ở `niche_hit`, chỉ để ĐỀ XUẤT trong báo cáo. Máy KHÔNG tự thêm kênh nào vào danh sách theo dõi: Lead duyệt bằng
`python3 -m intel competitor add <kênh> <channel_id> --name "…"`.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta

from .. import deny, noise, quota
from ..store import iso
from . import registry, yt_api
from .base import HALT_STATUS, NOTES, VN, Ctx, DayBudget, Skip, SourceError

JOB = "niche:scan"
LEDGER_JOB = "niche_scan"       # nhãn `job` trong quota_ledger + tên nguồn trong source_halt
SCAN_EVERY = timedelta(days=7)
MAX_SEARCH_CALLS = 12
RISING_EXTRA = 3
RESERVE_AFTER = 1000
MIN_SUBS = 100                  # kênh dưới 100 sub: chia cho 100 để r không nổ vì mẫu số tí hon
HALT_NOTES = ("rate_limited", "circuit_open", "robots_blocked")
OUTLIER_RATIO = 3.0             # "vượt xa kênh": view >= 3 lần số người đăng ký
_VI = re.compile(r"[ăâđêôơưạảãáàặẳẵắằậẩẫấầẹẻẽéèệểễếềịỉĩíìọỏõóòộổỗốồợởỡớờụủũúùựửữứừỵỷỹýỳ]", re.IGNORECASE)


def vietnamese(text: str) -> bool:
    """Tiêu đề có chữ tiếng Việt có dấu (relevanceLanguage=vi của search.list chỉ là gợi ý, không phải bộ lọc)."""
    return bool(_VI.search(text or ""))


def parse_channel_stats(data: dict) -> dict[str, dict]:
    """channels.list part=snippet,statistics -> {channel_id: {"title", "subs" (None khi kênh ẩn số)}}."""
    out = {}
    for item in data.get("items", []):
        if not item.get("id"):
            continue
        stats = item.get("statistics", {})
        hidden = bool(stats.get("hiddenSubscriberCount"))
        subs = stats.get("subscriberCount")
        out[item["id"]] = {"title": item.get("snippet", {}).get("title", ""),
                           "subs": int(subs) if not hidden and str(subs or "").isdigit() else None}
    return out


def ratio(views: int, subs: int | None) -> float | None:
    return None if subs is None else round(views / max(subs, MIN_SUBS), 2)


def queries(conn, configs: dict, now: datetime) -> list[tuple[str, str]]:
    """[(truy vấn, kênh)]: `discovery.scan` của từng kênh, rồi cụm đang lên mạnh nhất (mới so với 28 ngày), tối đa 12."""
    from ..score import rising            # nạp trễ: score.rising đọc bảng do nguồn ghi, không ngược lại
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for kenh, cfg in sorted(configs.items()):
        for query in cfg.discovery.scan:
            if query not in seen:
                seen.add(query)
                out.append((query, kenh))
    extra = 0
    for phrase, kenh in rising.scan_candidates(conn, {k: c for k, c in configs.items() if c.discovery.scan}, now):
        if extra >= RISING_EXTRA:
            break
        if phrase not in seen:
            seen.add(phrase)
            out.append((phrase, kenh))
            extra += 1
    return out[:MAX_SEARCH_CALLS]


def due(conn, now: datetime) -> bool:
    last = conn.execute("SELECT MAX(finished_at) FROM job_run WHERE job = ? AND status = 'ok'", (JOB,)).fetchone()[0]
    return not last or last <= iso(now - SCAN_EVERY + timedelta(hours=2))      # 2 giờ dung sai: lượt radar lệch giờ vẫn đủ tuần


def searched_today(conn, now: datetime) -> int:
    """Số lượt search.list của dò ngách đã ghi sổ trong ngày PT hiện tại (kể cả lượt hỏng: Google vẫn trừ quota)."""
    return int(conn.execute(
        "SELECT COALESCE(SUM(calls), 0) FROM quota_ledger WHERE api = ? AND pt_date = ? AND method = 'search.list' AND job = ?",
        (quota.API, quota.pacific_date(now).isoformat(), LEDGER_JOB)).fetchone()[0])


def _halts(exc: SourceError) -> bool:
    return exc.status in HALT_STATUS or exc.note in HALT_NOTES


def _stop(budget: DayBudget, exc: SourceError) -> None:
    """Bị giới hạn/chặn/cầu dao mở: dừng nguồn đến hết ngày (lượt radar sau cùng ngày Skip, mai thử lại)."""
    budget.halt(exc.note if exc.note in NOTES else "rate_limited")


def need_units(calls: int) -> int:
    """Đơn vị tối đa của một lượt dò: search.list + videos.list (<= 50 video/lượt search) + channels.list (<= 1 trang/lượt)."""
    return calls * quota.UNIT_COST["search.list"] + calls * quota.UNIT_COST["videos.list"] + calls * quota.UNIT_COST["channels.list"]


def collect(ctx: Ctx) -> tuple[int, str]:
    if not registry.enabled(registry.endpoint("yt_api")):
        raise Skip("yt_api tắt trong sổ nguồn", "tos_blocked")
    key = yt_api.api_key(ctx.env)
    if not key:
        raise Skip(f"chưa đặt {yt_api.ENV_KEY}", "no_api_key")
    if not due(ctx.conn, ctx.now):
        return 0, "not_modified"
    plan = queries(ctx.conn, ctx.configs, ctx.now)
    if not plan:
        raise Skip("không kênh nào khai intel.discovery.scan", "no_config")
    budget = DayBudget(ctx, LEDGER_JOB, MAX_SEARCH_CALLS)
    budget.skip_if_halted()
    need, calls = need_units(len(plan)), len(plan)
    done = searched_today(ctx.conn, ctx.now)
    if done or done + calls > MAX_SEARCH_CALLS:
        # Lượt dò trước trong cùng ngày PT đã gọi search.list (rồi hỏng ở videos/channels...): không đốt lại trọn lượt dò.
        raise Skip(f"dò ngách đã gọi {done} lượt search.list trong ngày PT, thử lại ngày mai", "quota")
    cap = ctx.ledger.call_caps.get("search.list")
    if ctx.ledger.remaining(ctx.now) < need + RESERVE_AFTER or (cap is not None and ctx.ledger.calls("search.list", ctx.now) + calls > cap):
        # Không đủ cho trọn lượt dò + dự phòng: bỏ qua, KHÔNG gọi lượt nào; lượt radar sau (hoặc ngày mai) thử lại.
        raise Skip(f"dò ngách cần {need} đơn vị + {RESERVE_AFTER} dự phòng ({calls} lượt search.list), "
                   f"quota còn {ctx.ledger.remaining(ctx.now)}", "quota")
    api = yt_api.Api(ctx, key, job="niche_scan")
    after = iso(ctx.now - timedelta(days=7))
    hits: list[tuple[str, str, dict]] = []
    failed = 0
    for query, kenh in plan:
        try:
            found = yt_api.parse_search(api.call("search.list", {
                "part": "snippet", "q": query, "type": "video", "order": "viewCount", "regionCode": "VN",
                "relevanceLanguage": "vi", "publishedAfter": after, "maxResults": 50}, attempts=1))
        except SourceError as exc:
            failed += 1
            if _halts(exc):
                # Bị giới hạn/chặn/cầu dao mở: DỪNG ngay, không gọi (và không ghi sổ quota cho) truy vấn sau; dừng cả ngày.
                _stop(budget, exc)
                if not hits or exc.note == "circuit_open":
                    raise                       # cầu dao host mở: videos/channels cùng host, không gọi tiếp
                break
            if failed == len(plan):
                raise SourceError(f"search.list hỏng cả {failed} truy vấn dò ngách: {exc}", exc.note, exc.status) from None
            continue
        hits += [(query, kenh, item) for item in found]
    video_ids = sorted({item["video_id"] for _, _, item in hits})
    videos: dict[str, dict] = {}
    channels: dict[str, dict] = {}
    try:
        for start in range(0, len(video_ids), 50):
            data = api.call("videos.list", {"part": "snippet,statistics", "id": ",".join(video_ids[start:start + 50]),
                                            "maxResults": 50}, attempts=1)
            videos.update({video["video_id"]: video for video in yt_api.parse_videos(data)})
        channel_ids = sorted({video["channel_id"] for video in videos.values() if video["channel_id"]})
        for start in range(0, len(channel_ids), 50):
            channels.update(parse_channel_stats(api.call("channels.list", {
                "part": "snippet,statistics", "id": ",".join(channel_ids[start:start + 50]), "maxResults": 50}, attempts=1)))
    except SourceError as exc:
        # 429/403/cầu dao: một request, không thử lại, dừng cả ngày. Lỗi khác: không ghi job_run 'ok' nhưng search.list
        # đã ghi sổ hôm nay nên lượt radar sau cùng ngày PT Skip("quota"), không đốt lại trọn lượt dò.
        if _halts(exc):
            _stop(budget, exc)
        raise
    own = {row[0] for row in ctx.conn.execute("SELECT channel_id FROM channel WHERE channel_id IS NOT NULL")}
    day = ctx.now.astimezone(VN).date().isoformat()
    count = 0
    for query, kenh, item in hits:
        video, cfg = videos.get(item["video_id"]), ctx.configs[kenh]
        if not video or video["channel_id"] in own or not vietnamese(video["title"]):
            continue
        text = f"{video['title']} {item.get('description', '')}"
        if not cfg.niche_match(text) or deny.reason(video["title"], cfg) or noise.reason(video["title"]):
            continue
        info = channels.get(video["channel_id"], {})
        known = ctx.conn.execute("SELECT 1 FROM competitor WHERE kenh = ? AND channel_id = ?", (kenh, video["channel_id"])).fetchone()
        count += ctx.conn.execute(
            "INSERT OR IGNORE INTO niche_hit (scan_date, kenh, query, video_id, channel_id, channel_title, title, published_at, "
            "views, ext_subs, ratio, known) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (day, kenh, query, video["video_id"], video["channel_id"], info.get("title") or item.get("channel_title", ""),
             video["title"], video.get("published_at"), video["views"], info.get("subs"), ratio(video["views"], info.get("subs")),
             int(bool(known)))).rowcount
    ctx.conn.execute("INSERT INTO job_run (job, started_at, finished_at, status, exit_code, note) VALUES (?, ?, ?, 'ok', 0, ?)",
                     (JOB, ctx.stamp, ctx.stamp, "partial" if failed else ""))
    return count, "partial" if failed else ""


def proposals(conn, configs: dict, now: datetime, per_kenh: int = 5) -> dict:
    """Đề xuất từ lượt dò gần nhất (<= 8 ngày): {"scan_date", "channels": {kênh: [kênh lạ vượt xa…]}}. Chỉ dữ liệu công khai
    (tên kênh, video, view, số người đăng ký công khai của kênh NGOÀI)."""
    last = conn.execute("SELECT MAX(finished_at) FROM job_run WHERE job = ? AND status = 'ok' AND finished_at <= ?",
                        (JOB, iso(now))).fetchone()[0]
    if not last or last < iso(now - timedelta(days=8)):
        return {"scan_date": None, "channels": {}}
    scan_date, out = datetime.fromisoformat(last.replace("Z", "+00:00")).astimezone(VN).date().isoformat(), {}
    for kenh in sorted(configs):
        best: dict[str, dict] = {}
        for hit in conn.execute(
                "SELECT channel_id, channel_title, video_id, title, views, ext_subs, ratio, query FROM niche_hit "
                # `known` chụp lúc dò; Lead có thể `competitor add` sau đó: soát lại bảng competitor lúc dựng báo cáo.
                "WHERE scan_date = ? AND kenh = ? AND known = 0 AND ratio >= ? AND NOT EXISTS (SELECT 1 FROM competitor c "
                "WHERE c.kenh = niche_hit.kenh AND c.channel_id = niche_hit.channel_id) ORDER BY ratio DESC, views DESC, video_id",
                (scan_date, kenh, OUTLIER_RATIO)):
            floor = configs[kenh].floors.get("ext_min_views", 0)
            if hit["views"] < floor:
                continue
            entry = best.setdefault(hit["channel_id"], {
                "channel_id": hit["channel_id"], "channel": hit["channel_title"] or "", "ext_subs": hit["ext_subs"],
                "video_id": hit["video_id"], "title": hit["title"], "views": hit["views"], "r": hit["ratio"],
                "query": hit["query"], "videos": 0})
            entry["videos"] += 1
        ranked = sorted(best.values(), key=lambda e: (-e["r"], -e["views"], e["channel_id"]))
        if ranked:
            out[kenh] = ranked[:per_kenh]
    return {"scan_date": scan_date, "channels": out}


def weekly_units(configs: dict) -> dict:
    """Đơn vị Data API của MỘT lượt dò theo cấu hình (cho bảng free tier)."""
    scan = sum(len(cfg.discovery.scan) for cfg in configs.values())
    demand = scan + RISING_EXTRA if scan else 0          # không kênh nào khai scan: nguồn Skip, không tốn lượt nào
    calls = min(MAX_SEARCH_CALLS, demand)
    peak = need_units(calls)
    return {"search_calls": calls, "demand_calls": demand, "peak_day": peak, "per_day": math.ceil(peak / 7)}

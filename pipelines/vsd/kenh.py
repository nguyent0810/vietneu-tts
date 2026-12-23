"""Bài VSD THẬT trên kênh (công khai, riêng tư, đang hẹn giờ): nguồn chung cho chống trùng và số liệu.

Sổ uploaded.json chỉ có bài đăng từ máy này; bài Lead hẹn từ máy khác chỉ thấy khi quét kênh. Mỗi lần quét được, pipeline
lưu một bản ở BASE/kenh_da_dang.json; bản ấy không bao giờ bị xoá, nên mất mạng thì vẫn còn bản gần nhất để so.
Không có bản nào nghĩa là KHÔNG BIẾT, không phải là kênh trống.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import pipeline as P
from .auto import rules

SINCE = "2026-11-15"                                         # kênh đổi sang Văn Sử Địa; video cũ hơn không phải của VSD
STALE = timedelta(hours=24)


def item_id(row: dict) -> str | None:
    """id mục hàng đợi mà bước đăng gắn vào video (thẻ vsd-<id>, hoặc #vsd:<id> trong mô tả)."""
    for t in row.get("tags") or []:
        if isinstance(t, str) and t.startswith("vsd-") and len(t) > 4:
            return t[4:]
    m = re.search(r"#vsd:([a-z0-9_]+)", row.get("description") or "")
    return m[1] if m else None


def book() -> tuple[list[dict] | None, datetime | None]:
    """(bài VSD trên kênh theo lần quét gần nhất, lúc quét). (None, None) = chưa quét được lần nào."""
    d = P._json(P.channel_book_path(), {})
    rows = d.get("rows") if isinstance(d, dict) else None
    if not isinstance(rows, list):
        return None, None
    out = []
    for r in rows:
        when = r.get("publish_at") or r.get("published_at") or ""
        if (i := item_id(r)) or when >= SINCE:
            out.append({"id": i, "video_id": r.get("id"), "title": r.get("title") or "", "luc": when})
    try:
        at = datetime.fromisoformat(d["at"])
    except (KeyError, TypeError, ValueError):
        at = None
    return sorted(out, key=lambda r: r["luc"], reverse=True), at


def stale_note(now: datetime | None = None) -> str | None:
    rows, at = book()
    if rows is None:
        return "CHƯA có danh sách bài thật trên kênh: không biết bài nào đã đăng từ máy khác, chưa thể kết luận là không trùng"
    if at is None or (now or datetime.now(timezone.utc)) - at > STALE:
        return f"danh sách bài trên kênh là bản lưu lúc {at.isoformat(timespec='minutes') if at else 'không rõ'}: có thể thiếu bài mới đăng"
    return None


def clashes(path: Path) -> list[str]:
    """Đề nháp có cụm từ khoá chính nằm trong tiêu đề một bài trên kênh. Chỉ để cảnh báo: cùng nhân vật khác sự việc vẫn làm được."""
    rows, _ = book()
    out = []
    for t in json.loads(Path(path).read_text(encoding="utf-8")).get("topics", []):
        keys = [k for k in (t.get("seo_keywords") or [])[:2] if len(str(k).split()) >= 2]
        hit = [f"“{r['title']}”" for r in rows or [] if any(rules.has_phrase(r["title"], k) for k in keys)]
        if hit:
            out.append(f"{t.get('id')}: có thể trùng với bài trên kênh {', '.join(hit[:3])}")
    return out


# ---------------- số liệu ----------------
def _kind(iid: str | None) -> str | None:
    """lap_vong | explainer | studio; None = bài đăng từ máy khác, không có hồ sơ ở đây."""
    it = P._json(P.QUEUED / "uploaded" / f"{iid}.json", None) if iid else None
    if not isinstance(it, dict):
        return "explainer" if (iid or "").startswith(("ex_", "vsd_ex_")) else None
    return it.get("loai") or ("explainer" if P.is_explainer(it) else "studio")


def _analytics(creds: str, ids: list[str], query) -> tuple[dict[str, dict], str | None]:
    """({video_id: số}, lý do không có). Thiếu quyền hay lỗi mạng thì trả lý do ngắn, không kèm nội dung lỗi."""
    got: dict[str, dict] = {}
    names = ["engagedViews", "averageViewPercentage", "averageViewDuration"]
    base = {"ids": "channel==MINE", "startDate": SINCE, "endDate": datetime.now(timezone.utc).date().isoformat(), "dimensions": "video",
            "maxResults": 200, "sort": "-averageViewDuration"}    # có maxResults thì API đòi sort; chỉ số này có ở cả hai lần hỏi
    for i in range(0, len(ids), 200):
        q = {**base, "filters": "video==" + ",".join(ids[i:i + 200])}
        try:
            try:
                rep = query(creds, {**q, "metrics": ",".join(names)})
            except Exception as exc:  # noqa: BLE001
                if "(400)" not in str(exc) or "engagedViews" not in names:
                    raise
                names = names[1:]                            # chỉ số bị từ chối: để trống, không lấy views thế vào
                rep = query(creds, {**q, "metrics": ",".join(names)})
        except Exception as exc:  # noqa: BLE001
            return got, "không có quyền" if re.search(r"\((?:401|403)\)", str(exc)) else f"chưa lấy được ({type(exc).__name__})"
        head = [h["name"] for h in rep.get("columnHeaders", [])]
        for row in rep.get("rows", []):
            r = dict(zip(head, row))
            got[r["video"]] = r
    return got, None


def stats(creds: str, get=None, query=None) -> dict:
    """Mọi Short VSD đã công khai, kể cả bài đăng từ máy khác."""
    if get is None:
        from youtube_catalog import _get as get
    if query is None:
        from youtube_analytics import _query as query
    try:
        P.remote_snapshot(creds)
        note = None
    except Exception as exc:  # noqa: BLE001
        note = f"không quét được kênh ({type(exc).__name__})"
    rows, _ = book()
    iid = {r["video_id"]: r["id"] for r in rows or []} | {e["video_id"]: e.get("id") for e in P.upload_ledger() if e.get("video_id")}
    ids, out = list(iid), []
    for i in range(0, len(ids), 50):
        rep = get(creds, "https://www.googleapis.com/youtube/v3/videos",
                  {"part": "snippet,statistics,status,contentDetails", "id": ",".join(ids[i:i + 50])})
        for v in rep.get("items", []):
            if v["status"]["privacyStatus"] == "public":
                s, d = v.get("statistics", {}), re.fullmatch(r"PT(?:(\d+)M)?(?:(\d+)S)?", v.get("contentDetails", {}).get("duration", ""))
                out.append({"id": iid[v["id"]], "loai": _kind(iid[v["id"]]), "video_id": v["id"], "title": v["snippet"]["title"],
                            "published": v["snippet"]["publishedAt"], "giay": int(d[1] or 0) * 60 + int(d[2] or 0) if d else None,
                            "views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)), "comments": int(s.get("commentCount", 0))})
    more, why = _analytics(creds, [r["video_id"] for r in out], query) if out else ({}, None)
    for r in out:
        a = more.get(r["video_id"], {})
        r.update(engagedViews=a.get("engagedViews"), avp=a.get("averageViewPercentage"), giay_xem_tb=a.get("averageViewDuration"))
    out.sort(key=lambda r: -r["views"])
    return {"analytics": why or "có (cộng dồn từ lúc đăng, trễ 2–3 ngày; trống = chưa có số)", "canh_bao": [x for x in (note, stale_note()) if x], "bai": out}

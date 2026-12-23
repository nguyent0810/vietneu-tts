"""Bài VSD THẬT trên kênh (công khai, riêng tư, đang hẹn giờ): nguồn chung cho chống trùng và số liệu.

Sổ uploaded.json chỉ có bài đăng từ máy này; bài Lead hẹn từ máy khác chỉ thấy khi quét kênh. Mỗi lần quét được, pipeline
lưu một bản ở BASE/kenh_da_dang.json; bản ấy không bao giờ bị xoá, nên mất mạng thì vẫn còn bản gần nhất để so.
Không có bản nào nghĩa là KHÔNG BIẾT, không phải là kênh trống.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import unicodedata
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import pipeline as P
from .auto import rules

SINCE = "2026-11-15"                                         # kênh đổi sang Văn Sử Địa; video cũ hơn không phải của VSD
STALE = timedelta(hours=24)
TOPICS = Path(__file__).resolve().parent / "topics"          # đề đi theo repo; đề agent nạp nằm ở BASE/topics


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


# Từ khoá đặt cho cả mảng hay cả triều đại: hai đề chung nó chưa nói lên điều gì.
GENERAL = {"việt nam", "đại việt", "lịch sử việt nam", "văn học việt nam", "địa lý việt nam", "sử việt", "sử việt nam", "văn sử địa",
           "truyền thuyết việt nam", "giai thoại việt nam", "di tích lịch sử",
           "nhà lý", "nhà trần", "nhà lê", "nhà hồ", "nhà mạc", "nhà nguyễn", "nhà tây sơn", "thời lý", "thời trần", "thời lê", "thời nguyễn"}
COMMON = 4                                                   # đã có ở chừng này đề thì coi là từ khoá chung


def _keys(t: dict) -> set[str]:
    """Từ khoá SEO để so bằng nhau: gộp dấu cách, chữ thường, giữ dấu tiếng Việt, bỏ dấu câu ở hai đầu."""
    ks = t.get("seo_keywords")
    return {" ".join(unicodedata.normalize("NFC", str(k)).lower().split()).strip(" .,;:?!…\"'“”‘’") for k in (ks if isinstance(ks, list) else [])} - {""}


def _topic_files():
    """Mọi đề trong các file đề: bản đi theo repo và bản agent nạp."""
    for d in dict.fromkeys([TOPICS, P.BASE / "topics"]):
        for p in sorted(d.glob("*.json")):
            if p.name != "schema.json":
                yield from (t for t in P._json(p, {}).get("topics", []) if isinstance(t, dict))


def _live_topics() -> dict[str, tuple[dict, str]]:
    """{id: (đề, trạng thái)} từ file đề và sổ, trừ đề failed. Không đọc được sổ thì để lỗi bay lên: đừng coi là không trùng."""
    db, rows = P.BASE / "autoloop" / "state.sqlite", []
    if db.is_file():
        c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            rows = c.execute("SELECT id, status, data FROM topics ORDER BY batch, file, pos, id").fetchall()
        finally:
            c.close()
    st = {i: s for i, s, _ in rows}
    out = {str(t.get("id")): (t, st.get(t.get("id"), "chưa vào sổ")) for t in _topic_files()}
    out |= {i: (json.loads(d or "{}"), s) for i, s, d in rows if i not in out}
    return {i: v for i, v in out.items() if v[1] != "failed"}


def overlaps(path: Path) -> list[str]:
    """Đề nháp chung từ khoá SEO với đề đã có, hoặc với đề đứng trước nó trong cùng file. Chỉ cảnh báo, như clashes."""
    have = _live_topics()
    n = Counter(k for t, _ in have.values() for k in _keys(t))
    drafts = json.loads(Path(path).read_text(encoding="utf-8")).get("topics", [])
    out, common = [], set()
    for i, t in enumerate(drafts):
        mine = _keys(t) - GENERAL
        common |= {k for k in mine if n[k] >= COMMON}
        mine -= common
        rows = [(mine & _keys(o), o, "cùng file nháp") for o in drafts[:i]] + [(mine & _keys(o), o, s) for o, s in have.values()]
        hit = sorted((r for r in rows if r[0]), key=lambda r: -len(r[0]))
        out += [f"{t.get('id')}: chung từ khoá {', '.join(f'“{k}”' for k in sorted(ks))} với {o.get('id')} “{o.get('title_hint') or ''}” [{s}]"
                for ks, o, s in hit[:5]]
        if len(hit) > 5:
            out.append(f"{t.get('id')}: còn {len(hit) - 5} đề khác chung từ khoá")
    if common:                                               # nói ra, kẻo một đề bị nạp trùng nhiều lần lại thành "từ khoá chung"
        out.append(f"không so theo từ khoá đã có ở từ {COMMON} đề trở lên: {', '.join(sorted(common))}; tự tra bằng `used`")
    return out


# ---------------- tra một đề ----------------
def bare(i: str) -> str:
    """id bỏ tiền tố của từng dây chuyền: ex_coloa, vsd_ex_coloa, al_coloa là một."""
    return re.sub(r"^(?:vsd_ex_|vsd_|ex_|al_)", "", str(i))


def _topic_status() -> dict[str, str]:
    db = P.BASE / "autoloop" / "state.sqlite"
    if not db.is_file():
        return {}
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return {bare(i): s for i, s in c.execute("SELECT id, status FROM topics")}
    except sqlite3.Error:
        return {}
    finally:
        c.close()


def _queue_items() -> list[tuple[str, str, str]]:
    """(id, tiêu đề, chỗ đang nằm) của mọi mục hàng đợi. failed_retried/ là bản lưu có dấu giờ trong tên, không phải mục."""
    out = []
    for p in sorted(P.QUEUED.glob("**/*.json")):
        if not p.name.endswith((".log.json", ".studio.json")) and p.parent.name != "failed_retried":
            it = P._json(p, {})
            if isinstance(it, dict):
                out.append((p.stem, str((it.get("packaging") or {}).get("title", "")), str(p.parent.relative_to(P.QUEUED))))
    return out


def fate(i: str, now: datetime | None = None) -> str:
    """Đề/bài `i` đang ở đâu: ngày hẹn hoặc ngày đăng, chỗ trong hàng đợi, trạng thái trong sổ đề (todo/doing/done/failed)."""
    now, b, out = now or datetime.now(timezone.utc), bare(i), []
    e = next((e for e in P.upload_ledger() if bare(e.get("id")) == b), {})
    at = e.get("publish_at") or next((r["luc"] for r in book()[0] or [] if r["id"] and bare(r["id"]) == b or i == f"video {r['video_id']}"),
                                     None) or e.get("uploaded_at")
    try:
        t = datetime.fromisoformat(str(at).replace("Z", "+00:00"))
        t = t.astimezone(timezone.utc) if t.tzinfo else t.replace(tzinfo=timezone.utc)
        out.append(f"{'hẹn đăng' if t > now else 'đã đăng'} {t:%d/%m/%Y %H:%M} UTC")
    except ValueError:
        pass
    if not out:
        out += [f"hàng đợi: {w}" for w in sorted({w for q, _, w in _queue_items() if bare(q) == b} - {"uploaded"})]
    if s := _topic_status().get(b):
        out.append(f"sổ đề: {s}")
    return ", ".join(out) or "chưa rõ trạng thái"


def _ex_drafts() -> list[tuple[str, str, str]]:
    """(id, tiêu đề, từ khoá) bài explainer trong thư mục nháp của agent. File đang viết dở thì vẫn tính theo tên thư mục."""
    work, out = Path(os.environ.get("VSD_LEAD_WORK", Path.home() / "vsd-lead" / "work")), []
    for d in sorted((work / "ex").glob("ex_*")):
        if d.is_dir():
            try:
                pack = P._json(d / "spec.json", {})["packaging"]
                out.append((d.name, str(pack.get("title") or ""), " ".join(map(str, pack.get("seo_keywords") or []))))
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                out.append((d.name, "", ""))
    return out


def find(phrase: str) -> list[dict]:
    """Đề và bài có cụm từ trong id, tiêu đề, góc kể hay từ khoá; không phân biệt dấu và hoa thường."""
    want, rows = rules.fold(bare(phrase.strip().lower()).replace("_", " ")), []
    if not want:
        return []
    rows += [(str(t.get("id") or ""), str(t.get("title_hint") or ""), " ".join([str(t.get("angle") or ""), *map(str, t.get("seo_keywords") or [])]))
             for t in _topic_files()]
    queue, drafts = _queue_items(), _ex_drafts()
    rows += [(i, t, "") for i, t, _ in queue]
    rows += [(r["id"] or f"video {r['video_id']}", r["title"], "") for r in book()[0] or []]
    rows += [(str(e.get("id") or ""), "", "") for e in P.upload_ledger()] + drafts
    drafting = {bare(i) for i, *_ in drafts} - {bare(i) for i, *_ in queue}
    out: dict[str, dict] = {}
    tight = want.replace(" ", "")                            # id hay viết liền (van_trangquynh); cụm ngắn thì không so kiểu này
    for i, title, more in rows:
        name = "" if i.startswith("video ") else bare(i).lower()
        if rules.has_phrase(f"{name.replace('_', ' ')} . {title} . {more}", want) or len(tight) >= 4 and tight in name.replace("_", ""):
            r = out.setdefault(bare(i), {"id": i, "tieu_de": title, "trang_thai": fate(i)})
            r["tieu_de"] = r["tieu_de"] or title
    for b in drafting & set(out):                            # chưa vào hàng đợi, chưa lên kênh; thư mục nháp còn nguyên sau khi đăng nên phải xét
        s = out[b]["trang_thai"]
        if s == "chưa rõ trạng thái" or s.startswith("sổ đề:"):
            out[b]["trang_thai"] = "đang soạn" + (f", {s}" if s.startswith("sổ đề:") else "")
    return list(out.values())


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

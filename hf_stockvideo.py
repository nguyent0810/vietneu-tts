"""Video stock ngoài Pexels cho Long BUD/FS: Pixabay, Coverr (thiết kế 03/12 §2.7,
`docs/research/2026-12-03-community-sources-integration-design.md`).

`fetch` có chữ ký khớp `tools/pexels_long.fetch` và cắt đúng khuôn Pexels (6 s giữa clip, chậm 0,8×, bỏ tiếng, hạ về
1080p) qua `pexels_long._slow_video(max_h=1080)`, nên mọi cổng (nhịp 120 s, đứng hình, `PEXELS_CLIP_MAX_S`) giữ nguyên.
`pexels_long.prepare` gọi module này khi shotlist có `rebalance.stock_order`.

- Khoá `PIXABAY_API_KEY`, `COVERR_API_KEY` đọc qua `stock_image.env_key` (không in, không ghi giá trị).
- Lệnh TÌM và lệnh TẢI file đều bọc `source_capacity.guard("<nhà>:shared", …)`: 429/Cloudflare -> `limited`, 401 ->
  `blocked`, 5xx/timeout -> `error`; caller nhận `SourceDown` và nhường nhà kế, không dừng.
- Lọc: clip AI, premium, dọc, < 1920×1080, < `STOCK_MIN_SRC_S`; tag tôn giáo khác/địa danh ngoài/cảnh hiện đại theo
  `RC.STOCK_TAG_REJECT`; thư viện chặn (`media_blocklist`) trước hết.
- Cache phản hồi tìm: Pixabay 24 h (điều khoản API), Coverr tới 0 h UTC kế tiếp (URL tải mang token sống tới lúc đó).
- Sidecar `<key>_<id>.source.json` mang khối `evidence` (hf_evidence) với snapshot `tracked_copy` từ `library/licences/`.

Chỉ stdlib + ffmpeg (qua pexels_long). Coverr đang `enabled: False` trong registry (chờ PO), module vẫn dựng đủ.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import asset_safety  # noqa: E402
import stock_image  # noqa: E402

PROVIDERS = ("pixabay", "coverr")
CACHE: Path | None = None          # None = stock_image.CACHE_DIR / "stock_video" (đọc lúc gọi; test thay được)
TIMEOUT_S = 20
TRIES = 2
GAP_S = {"pixabay": .7, "coverr": 1.0}
LICENCE_NAME = {"pexels": "Pexels License", "pixabay": "Pixabay Content License", "coverr": "Coverr License"}
SPEED = .8                          # = pexels_long._slow_video (setpts 1.25)
EXCERPT_S = 6.0
_LAST: dict[str, float] = {}


def _cache() -> Path:
    return Path(CACHE) if CACHE is not None else stock_image.CACHE_DIR / "stock_video"


def _rc():
    from tools.long import rebalance_config as RC  # noqa: PLC0415
    return RC


def _sc():
    from tools.long import source_capacity as SC  # noqa: PLC0415
    return SC


def _key(name: str) -> str:
    v = stock_image.env_key(name)
    if not v:
        raise ValueError(f"thiếu khoá {name}")
    return v


# ---------------- mạng ----------------
def _wait(provider: str) -> None:
    gap = GAP_S.get(provider, 1.0)
    last = _LAST.get(provider)
    if last is not None:
        left = gap - (time.monotonic() - last)
        if left > 0:
            time.sleep(left)
    _LAST[provider] = time.monotonic()


def _open(provider: str, url: str, headers: dict | None = None, method: str | None = None) -> bytes:
    """Một lệnh HTTP: timeout 20 s, thử 2 lần; 429/401/403 ném ngay (guard phân loại), 404/400 ném ngay."""
    hdr = {"User-Agent": stock_image.USER_AGENT, **(headers or {})}
    for k in range(TRIES):
        _wait(provider)
        try:
            req = urllib.request.Request(url, headers=hdr, method=method)
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code < 500 or k == TRIES - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if k == TRIES - 1:
                raise
    raise RuntimeError("unreachable")


# ---------------- chuẩn hoá ứng viên ----------------
def _pixabay_hits(payload: dict) -> list[dict]:
    RC = _rc()
    out = []
    for h in payload.get("hits") or []:
        tags = str(h.get("tags") or "")
        if (h.get("isAiGenerated") or re.search(r"\bai[ -]generated\b", tags, re.I) or h.get("isGRated") is False
                or h.get("isLowQuality") or (h.get("type") or "film") != "film"
                or float(h.get("duration") or 0) < RC.STOCK_MIN_SRC_S):
            continue
        vids = h.get("videos") or {}
        ok = [v for v in (vids.get(n) or {} for n in ("small", "medium", "large"))
              if v.get("url") and int(v.get("width") or 0) >= RC.STOCK_MIN_W and int(v.get("height") or 0) >= RC.STOCK_MIN_H
              and int(v.get("width") or 0) > int(v.get("height") or 0)]
        if not ok:
            continue
        pick = min(ok, key=lambda v: int(v["width"]) * int(v["height"]))   # bản NHỎ nhất còn đạt 1920×1080 ngang
        out.append({"id": str(h.get("id")), "page": h.get("pageURL") or f"https://pixabay.com/videos/id-{h.get('id')}/",
                    "author": str(h.get("user") or ""), "title": str(h.get("name") or ""), "tags": tags,
                    "description": str(h.get("description") or ""), "duration": float(h.get("duration") or 0),
                    "w": int(pick["width"]), "h": int(pick["height"]), "url": pick["url"], "ai": bool(h.get("isAiGenerated")),
                    "premium": False, "record": h})
    return out


def _coverr_hits(payload: dict) -> list[dict]:
    RC = _rc()
    out = []
    for h in payload.get("hits") or []:
        try:
            dur = float(h.get("duration") or 0)
        except (TypeError, ValueError):
            dur = 0.0
        urls = h.get("urls") or {}
        if (h.get("is_ai_generated") or h.get("is_premium") or h.get("is_vertical")
                or int(h.get("max_width") or 0) <= int(h.get("max_height") or 0)      # dọc/vuông dù thiếu cờ is_vertical
                or int(h.get("max_width") or 0) < RC.STOCK_MIN_W or int(h.get("max_height") or 0) < RC.STOCK_MIN_H
                or dur < RC.STOCK_MIN_SRC_S or not urls.get("mp4_download")):
            continue
        tags = h.get("tags") or []
        out.append({"id": str(h.get("id")), "page": f"https://coverr.co/videos/{h.get('slug') or ''}-{h.get('id')}".replace("/-", "/"),
                    "author": "Coverr", "title": str(h.get("title") or ""),
                    "tags": ", ".join(str(t) for t in tags) if isinstance(tags, list) else str(tags),
                    "description": str(h.get("description") or ""), "duration": dur,
                    "w": int(h.get("max_width") or 0), "h": int(h.get("max_height") or 0), "url": urls["mp4_download"],
                    "ai": bool(h.get("is_ai_generated")), "premium": bool(h.get("is_premium")), "record": h})
    return out


def _search_url(provider: str, query: str) -> tuple[str, dict]:
    if provider == "pixabay":
        url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
            {"key": _key("PIXABAY_API_KEY"), "q": query[:100], "video_type": "film", "safesearch": "true",
             "per_page": 50, "lang": "en"})
        return url, {}
    if provider == "coverr":
        url = "https://api.coverr.co/videos?" + urllib.parse.urlencode({"query": query, "page_size": 25, "urls": "true"})
        return url, {"Authorization": f"Bearer {_key('COVERR_API_KEY')}"}
    raise ValueError(f"nhà stock lạ {provider!r} (có: {', '.join(PROVIDERS)})")


def _expires(provider: str, now: float) -> float:
    if provider == "coverr":   # URL tải mang token sống tới 0 h UTC
        d = datetime.fromtimestamp(now, timezone.utc)
        return (datetime(d.year, d.month, d.day, tzinfo=timezone.utc) + timedelta(days=1)).timestamp()
    return now + _rc().STOCK_SEARCH_TTL_H.get(provider, 24) * 3600


_CACHE_FIELDS = ("id", "page", "author", "title", "tags", "description", "duration", "w", "h", "url", "ai", "premium")


def _strip_query(url: str) -> str:
    """Bỏ query string (Coverr: token gắn khoá trong `mp4_download`) — không token nào được ghi ra đĩa."""
    return str(url or "").split("?", 1)[0]


def search(provider: str, query: str) -> list[dict]:
    """Ứng viên đã chuẩn hoá (lọc AI/premium/dọc/độ phân giải/độ dài), có cache. Lỗi mạng ném nguyên (guard ở fetch).

    Cache chỉ ghi trường đã chuẩn hoá (không phản hồi thô), URL tải đã bỏ query string: URL Coverr mang token, lúc tải
    `_download_url` lấy lại URL mới qua API (chỉ trong bộ nhớ). Ứng viên vừa gọi mạng giữ URL đầy đủ trong bộ nhớ."""
    folder = _cache() / provider / "_search"
    p = folder / f"{hashlib.sha256(query.encode()).hexdigest()[:20]}.json"
    now = time.time()
    if p.is_file():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if float(d.get("expires") or 0) > now and isinstance(d.get("hits"), list):
                return [dict(h) for h in d["hits"]]
        except (OSError, ValueError):
            pass
    url, headers = _search_url(provider, query)
    payload = json.loads(_open(provider, url, headers).decode("utf-8"))
    hits = _pixabay_hits(payload) if provider == "pixabay" else _coverr_hits(payload)
    keep = [{**{k: h.get(k) for k in _CACHE_FIELDS}, "url": _strip_query(h.get("url"))} for h in hits]
    folder.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"query": query, "fetched": now, "expires": _expires(provider, now), "hits": keep},
                            ensure_ascii=False), encoding="utf-8")
    return hits


def _download_url(provider: str, c: dict) -> str:
    """URL tải thật. Coverr từ cache (đã bỏ token) -> GET /videos/<id>?urls=true lấy URL mới, không ghi ra đĩa."""
    url = str(c.get("url") or "")
    if provider != "coverr" or "?" in url:
        return url
    d = json.loads(_open("coverr", f"https://api.coverr.co/videos/{urllib.parse.quote(str(c['id']))}?urls=true",
                         {"Authorization": f"Bearer {_key('COVERR_API_KEY')}"}).decode("utf-8"))
    fresh = (d.get("urls") or {}).get("mp4_download")
    if not fresh:
        raise ValueError(f"coverr:{c['id']}: không có mp4_download")
    return fresh


# ---------------- lọc theo kênh ----------------
def _norm(text: str) -> str:
    return re.sub(r"[-_./:,;|]+", " ", str(text or "")).lower()


def tag_reject(text: str, scope: str | None) -> str | None:
    """Từ cấm đầu tiên của STOCK_TAG_REJECT[scope] có trong text (nguyên từ), hoặc None. Nhánh Pexels chỉ dùng với thế giới của tập
    (bud_ancient): mô tả Pexels hay ghi "portrait", "model" cho cảnh vẫn dùng được."""
    low = _norm(text)
    return next((t for t in _rc().STOCK_TAG_REJECT.get(str(scope or "").lower(), ()) if re.search(rf"(?<![\w]){re.escape(_norm(t))}(?![\w])", low)), None)


def acceptable(c: dict, channel: str | None, world: str | None, avoid_ids=()) -> str | None:
    """Lý do loại (None = nhận): thư viện chặn, rồi STOCK_TAG_REJECT all/kênh/thế giới (nguyên từ), rồi id đã dùng/bị cấm."""
    from tools.long import media_blocklist as MB  # noqa: PLC0415
    RC = _rc()
    text = " ".join(str(c.get(k) or "") for k in ("tags", "title", "description", "page"))
    why = MB.caption_blocked(text, channel, world)
    if why:
        return f"thư viện chặn: {why}"
    for scope in ("all", str(channel or "").lower(), str(world or "").lower()):
        if (term := tag_reject(text, scope)):
            return f"tag cấm ({scope}): {term}"
    provider = c.get("provider") or ""
    ref = f"{provider}:{c.get('id')}" if provider else str(c.get("id"))
    if ref in {str(x) for x in avoid_ids or ()} or ref in MB.ids(channel, world):
        return f"id đã dùng/bị cấm: {ref}"
    return None


# ---------------- bằng chứng ----------------
def cut_info(duration: float) -> dict:
    """Đoạn cắt của `pexels_long._slow_video`: 6 s giữa clip, chậm 0,8×, bỏ tiếng."""
    src = max(0.0, float(duration or 0))
    ex = min(EXCERPT_S, src) if src else EXCERPT_S
    return {"start": round(max(0.0, (src - ex) / 2), 3), "dur": round(ex, 3), "speed": SPEED, "fit": "cover", "audio": "removed"}


def evidence(provider: str, c: dict, raw: bytes | None, local: Path, *, video: bool = True) -> dict | None:
    """Khối evidence cho clip/ảnh stock; lỗi -> None (không chặn tải)."""
    import hf_evidence as E  # noqa: PLC0415
    try:
        name = LICENCE_NAME[provider]
        src_url = str(c.get("url") or "")
        if provider == "coverr":
            src_url = src_url.split("?", 1)[0]          # token gắn với khoá: bỏ hẳn query string
        credit = f"{name.split()[0]}: {c.get('author', '')} ({c.get('page', '')})"
        return E.record(source=provider, asset_id=f"{provider}:{c.get('id')}", page_url=str(c.get("page") or ""),
                        licence=E.licence(name, basis=f"{name} (nhà cung cấp stock)"), snapshot=E.tracked_licence(provider),
                        source_url=src_url, source_bytes=raw, local=local, credit=credit, title=str(c.get("title") or ""),
                        author=str(c.get("author") or ""), institution=name.split()[0],
                        cut=cut_info(c.get("duration") or 0) if video else None,
                        modifications=("cut", "speed", "audio_removed", "scale") if video else ("resize",),
                        flags={"ai_generated": bool(c.get("ai")), "premium": bool(c.get("premium"))})
    except Exception as e:  # noqa: BLE001
        print(f"  (evidence {provider}:{c.get('id')}: {E.scrub(str(e))[:80]})", file=sys.stderr)
        return None


# ---------------- tải + đóng băng ----------------
def _ping_coverr(cid: str) -> None:
    """Coverr khuyến nghị báo lượt tải; lỗi thì bỏ qua."""
    try:
        _open("coverr", f"https://api.coverr.co/videos/{urllib.parse.quote(cid)}/stats/downloads",
              {"Authorization": f"Bearer {_key('COVERR_API_KEY')}"}, method="PATCH")
    except Exception:  # noqa: BLE001
        pass


def fetch(provider: str, query: str, used: set, avoid_ids=(), channel=None, world=None) -> tuple[Path, dict]:
    """Như `pexels_long.fetch` (kind video): cache trước, mạng sau. Hết ứng viên -> ValueError; nguồn chết -> SourceDown."""
    from tools import pexels_long as PL  # noqa: PLC0415
    SC = _sc()
    if provider not in PROVIDERS:
        raise ValueError(f"nhà stock lạ {provider!r}")
    gkey = f"{provider}:shared"
    avoid = {str(x) for x in avoid_ids or ()}
    key = hashlib.sha256(f"{provider}|video|{query}".encode()).hexdigest()[:20]
    folder = _cache() / provider
    folder.mkdir(parents=True, exist_ok=True)
    for meta in sorted(folder.glob(f"{key}_*.source.json")):     # đã đóng băng: không cần mạng
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        path = folder / str(data.get("filename") or "")
        if not path.is_file() or acceptable({**data, "provider": provider}, channel, world, avoid):
            continue
        asset_safety.assert_asset_safe_for_assembly(path)
        if (not PL.has_visible_text(path) and not PL.is_hdr(path)
                and hashlib.sha256(path.read_bytes()).hexdigest() not in used
                and not PL.vibe_reject(path, "video", query)):
            return path, data
    cands = SC.guard(gkey, lambda: search(provider, query))
    for c in cands:
        c = {**c, "provider": provider}
        if acceptable(c, channel, world, avoid):
            continue
        path = folder / f"{key}_{c['id']}.mp4"
        asset_safety.assert_asset_safe_for_assembly(path)
        raw = None
        if not path.exists():
            try:
                raw = SC.guard(gkey, lambda: _open(provider, _download_url(provider, c)))
            except (urllib.error.HTTPError, ValueError, OSError):
                continue                                         # một file hỏng (404...): bỏ ứng viên, không khoá nguồn
            if len(raw) < 4096:
                continue
            try:
                data = PL._slow_video(raw, c["duration"], max_h=1080)
            except ValueError:
                continue
            path.write_bytes(data)
            asset_safety.assert_asset_safe_for_assembly(path)
            asset_safety.write_asset_safety_record(
                path, asset_safety.AssetSafetyStatus.SAFE,
                reason=f"{LICENCE_NAME[provider].split()[0]} video id {c['id']}; chưa duyệt nội dung bằng mắt",
                source="fetched_stock_no_content_review")
            if provider == "coverr":
                _ping_coverr(c["id"])
        asset_safety.assert_asset_safe_for_assembly(path)
        meta = {"provider": provider, "id": c["id"], "page": c["page"], "author": c["author"], "query": query,
                "filename": path.name, "title": c.get("title", ""), "tags": c.get("tags", "")}
        old = path.with_suffix(".source.json")
        ev = None
        if raw is None and old.is_file():
            try:
                ev = json.loads(old.read_text(encoding="utf-8")).get("evidence")
            except (OSError, ValueError):
                ev = None
        if ev is None:
            ev = evidence(provider, c, raw, path)
        if ev:
            meta["evidence"] = ev
        old.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        if PL.has_visible_text(path):
            continue                                             # dính chữ (OCR) -> ứng viên kế
        if PL.is_hdr(path):
            continue                                             # HDR (PQ/HLG) -> ứng viên kế
        if hashlib.sha256(path.read_bytes()).hexdigest() not in used:
            if PL.vibe_reject(path, "video", query):
                continue                                         # look PR 2: trời xanh / quá sáng / lệch vibe -> ứng viên kế
            return path, meta
    raise ValueError(f"{provider}: hết clip khác nhau cho {query!r}")


if __name__ == "__main__":   # thử tay: python hf_stockvideo.py pixabay "misty mountain"  (chỉ in số đếm)
    prov, q = sys.argv[1], " ".join(sys.argv[2:])
    hits = search(prov, q)
    print(f"{prov} {q!r}: {len(hits)} ứng viên đạt lọc cứng; nhận cho fs: "
          f"{sum(1 for h in hits if not acceptable({**h, 'provider': prov}, 'fs', None))}")

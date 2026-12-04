"""Fallback for AI image slots that Google Flow could not produce (usage limit): public sources instead of waiting.

    python motion/long/ai_fallback.py <topic> [ai05 ai09 ...]     # fill the given (default: all missing) slots

Order per slot (owner rule 03/12/2026): Wikimedia Commons (public domain / CC0 / CC BY only, never BY-SA)
-> Pexels -> Pixabay -> reuse another image of the same topic with a different crop.

For each filled slot `aiNN`:
- `output/long/<t>/img/stkNN.jpg` (1920x1080 cover) + `stkNN.json` {file, license, artist, title, source, page, query}
  (`file` = `File:<Commons title>` | `EXT:pexels:<id>` | `EXT:pixabay:<id>`; engine and describe.py read it);
- `data/long/<t>/ai_remap.json` gets {"aiNN": "stkNN"}  (applied by `ai_remap.py`);
- `output/long/<t>/ai_fallback.json` keeps the details (query, source, page) for the review sheet.

Query: built from the slot's English prompt in `data/long/<t>/ai_prompts.md` (first sentence, style/noise words removed,
<= 6 words). Optional override per slot: `data/long/<t>/ai_fallback_queries.json` {"ai05": "stone staircase silhouettes"}.
Results already used in the topic, or listed in `library/media_blocklist.json` (scope "all"), are skipped.
Keys are read only through the existing helpers (PEXELS_API_KEY, PIXABAY_API_KEY); a missing key skips that source.
"""
from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

import requests
from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

UA = {"User-Agent": "yt-factory-research/1.0 (https://github.com/nguyent0810/vietneu-tts)"}
SIZE = (1920, 1080)
MIN_W = 1200
SOURCES = ("commons", "pexels", "pixabay")
PD_LIC = re.compile(r"public domain|^pd\b|cc0|cc[- ]?zero", re.I)
BY_LIC = re.compile(r"^cc[- ]by(?![- ]?sa)(?![- ]?n[cd])[- ]?[\d.]*$", re.I)
STOP = set("""a an the of in on at to for with and or by from into onto over under near behind beside between across through
 its it is are as this that these those one two three few single small large tall short long wide soft warm dark pale
 painterly cinematic style illustration lit light lighting shallow depth field focus blurred blurry grey gray lines text
 no not never only visible seen view side edge frame foreground background left right upper lower while each other
 feeling mood quiet calm still slightly tense ai image picture photo showing shows shot close up detail painting""".split())


# ---------------------------------------------------------------- slots and queries
def parse_prompts_md(text: str) -> dict:
    """{"ai05": {"n": 5, "title": ..., "prompt": ...}} from data/long/<t>/ai_prompts.md."""
    out = {}
    for blk in re.split(r"(?m)^## ", text)[1:]:
        m = re.match(r"ai_?(\d+)(?:\.png)?\s*[—\-–:]\s*(.*)", blk)
        if not m:
            continue
        pm = re.search(r"(?m)^- Prompt:\s*(.+)$", blk)
        n = int(m.group(1))
        out["ai%02d" % n] = {"n": n, "title": m.group(2).strip(), "prompt": pm.group(1).strip() if pm else ""}
    return out


def build_queries(title: str, prompt: str, override: str | None = None) -> list[str]:
    """Search queries, most specific first. Override wins; otherwise content words of the prompt's first sentence."""
    if override and override.strip():
        o = override.strip()
        short = " ".join(o.split()[:3])
        return [o] + ([short] if short != o else [])
    first = re.split(r"[.;]", prompt or "", 1)[0]
    first = re.sub(r"\([^)]*\)", " ", first)
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z'-]+", first) if w.lower() not in STOP and len(w) > 2]
    seen, kept = set(), []
    for w in words:
        if w.lower() not in seen:
            seen.add(w.lower())
            kept.append(w.lower())
    kept = kept[:6]
    if not kept:
        return []
    qs = [" ".join(kept)]
    if len(kept) > 3:
        qs.append(" ".join(kept[:3]))
    return qs


def load_slots(topic: str) -> dict:
    p = ROOT / "data" / "long" / topic / "ai_prompts.md"
    return parse_prompts_md(p.read_text(encoding="utf-8")) if p.exists() else {}


def load_overrides(topic: str) -> dict:
    p = ROOT / "data" / "long" / topic / "ai_fallback_queries.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except ValueError:
        return {}


# ---------------------------------------------------------------- blocklist / used
def blocklist() -> dict:
    p = ROOT / "library" / "media_blocklist.json"
    ids, caps, queries = set(), [], []
    try:
        entries = json.loads(p.read_text(encoding="utf-8")).get("entries", [])
    except (OSError, ValueError):
        entries = []
    for e in entries:
        if e.get("scope") != "all":
            continue
        v = str(e.get("value", "")).lower()
        {"id": ids.add, "caption": caps.append, "query": queries.append}.get(e.get("kind"), lambda _: None)(v)
    return {"ids": ids, "caption": caps, "query": queries}


def _blocked(bl: dict, cand: dict) -> bool:
    if f"{cand['source']}:{cand['id']}".lower() in bl["ids"]:
        return True
    text = " ".join(str(cand.get(k, "")) for k in ("title", "tags")).lower()
    return any(c and c in text for c in bl["caption"])


def used_refs(topic: str) -> set:
    """File refs already used in the topic (sidecars + spec imgs): never pick the same picture twice."""
    used = set()
    od = ROOT / "output" / "long" / topic
    for js in (od / "img").glob("*.json"):
        try:
            f = json.loads(js.read_text(encoding="utf-8")).get("file")
        except (OSError, ValueError):
            continue
        if f:
            used.add(str(f))
    sp = ROOT / "data" / "long" / topic / "spec.json"
    try:
        used |= {str(v) for v in json.loads(sp.read_text(encoding="utf-8")).get("imgs", {}).values()}
    except (OSError, ValueError):
        pass
    return used


# ---------------------------------------------------------------- network (monkeypatched in tests)
def _get_json(url, **kw):
    r = requests.get(url, headers=kw.pop("headers", UA), timeout=45, **kw)
    r.raise_for_status()
    return r.json()


def _get_bytes(url, headers=None):
    r = requests.get(url, headers=headers or UA, timeout=120)
    r.raise_for_status()
    return r.content


def _plain(s) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", str(s or ""))).strip()


def search_commons(q: str) -> list[dict]:
    data = _get_json("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "generator": "search", "gsrsearch": f"{q} filetype:bitmap", "gsrnamespace": 6, "gsrlimit": 20,
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1920, "format": "json", "formatversion": "2"})
    out = []
    for pg in (data.get("query") or {}).get("pages", []):
        ii = (pg.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        lic = _plain((md.get("LicenseShortName") or {}).get("value"))
        if not (PD_LIC.search(lic) or BY_LIC.match(lic)):
            continue
        if ii.get("mime") not in ("image/jpeg", "image/png"):
            continue
        w, h = ii.get("width", 0), ii.get("height", 0)
        if w < MIN_W or w < h * 1.3:
            continue
        out.append({"source": "commons", "id": pg["title"], "file": pg["title"], "license": lic,
                    "artist": _plain((md.get("Artist") or {}).get("value"))[:120],
                    "title": re.sub(r"^File:|\.\w+$", "", pg["title"]), "page": ii.get("descriptionurl", ""),
                    "url": ii.get("thumburl") or ii["url"], "tags": _plain((md.get("ImageDescription") or {}).get("value"))})
    return out


def search_pexels(q: str) -> list[dict]:
    import pexels
    data = _get_json("https://api.pexels.com/v1/search", headers={"Authorization": pexels.key()},
                     params={"query": q, "orientation": "landscape", "per_page": 20, "size": "large"})
    return [{"source": "pexels", "id": str(p["id"]), "file": f"EXT:pexels:{p['id']}", "license": "Pexels License",
             "artist": p.get("photographer", ""), "title": p.get("alt") or q, "page": p.get("url", ""),
             "url": (p.get("src") or {}).get("large2x") or (p.get("src") or {}).get("original"), "tags": p.get("alt", "")}
            for p in data.get("photos", []) if p.get("width", 0) >= MIN_W and p.get("width", 0) >= p.get("height", 1) * 1.3]


def search_pixabay(q: str) -> list[dict]:
    import pixabay
    data = _get_json("https://pixabay.com/api/", params={"key": pixabay.key(), "q": q, "image_type": "photo",
                                                       "orientation": "horizontal", "safesearch": "true", "per_page": 20})
    return [{"source": "pixabay", "id": str(h["id"]), "file": f"EXT:pixabay:{h['id']}", "license": "Pixabay Content License",
             "artist": h.get("user", ""), "title": (h.get("tags") or q)[:80], "page": h.get("pageURL", ""),
             "url": h.get("largeImageURL") or h.get("webformatURL"), "tags": h.get("tags", "")}
            for h in data.get("hits", []) if h.get("imageWidth", 0) >= MIN_W]


SEARCHERS = {"commons": search_commons, "pexels": search_pexels, "pixabay": search_pixabay}


def find(queries: list[str], used: set, bl: dict, log=print):
    """First acceptable candidate walking sources in order, then queries. None when nothing found."""
    queries = [q for q in queries if not any(b and b in q.lower() for b in bl["query"])]
    for src in SOURCES:
        for q in queries:
            try:
                cands = SEARCHERS[src](q)
            except (Exception, SystemExit) as e:   # missing key (SystemExit), HTTP, JSON: this source is skipped for this query
                log(f"   {src} '{q}': {type(e).__name__}")
                if isinstance(e, SystemExit):
                    break
                continue
            for c in cands:
                if c.get("url") and c["file"] not in used and not _blocked(bl, c):
                    c["query"] = q
                    return c
    return None


# ---------------------------------------------------------------- images
def cover(raw: bytes, crop=None) -> Image.Image:
    im = Image.open(io.BytesIO(raw)) if isinstance(raw, (bytes, bytearray)) else raw
    if im.mode in ("RGBA", "LA", "P"):
        bg = Image.new("RGB", im.size, (255, 255, 255))
        im = im.convert("RGBA")
        bg.paste(im, mask=im.split()[-1])
        im = bg
    im = im.convert("RGB")
    if crop:
        w, h = im.size
        cw, ch = int(w * crop[2]), int(h * crop[2])
        x, y = int((w - cw) * crop[0]), int((h - ch) * crop[1])
        im = im.crop((x, y, x + cw, y + ch))
    return ImageOps.fit(im, SIZE, Image.LANCZOS)


CROPS = [(0.0, 0.5, 0.6), (1.0, 0.5, 0.6), (0.5, 0.0, 0.62), (0.5, 1.0, 0.62), (0.5, 0.5, 0.7)]


def reuse(topic: str, key: str, done: dict, idx: int, protect=()):
    """Reuse an existing image of the topic with a different crop. Returns the sidecar dict or None."""
    od = ROOT / "output" / "long" / topic / "img"
    pool = []
    for js in sorted(od.glob("*.json")):
        k = js.stem
        if k == key or k in protect or not (od / f"{k}.jpg").is_file():
            continue
        pool.append(k)
    if not pool:
        return None
    src = pool[idx % len(pool)]
    meta = json.loads((od / f"{src}.json").read_text(encoding="utf-8"))
    im = cover(Image.open(od / f"{src}.jpg"), CROPS[idx % len(CROPS)])
    im.save(od / f"stk{key[2:]}.jpg", quality=92)
    meta = {**meta, "reuse_of": src}
    return meta


# ---------------------------------------------------------------- main fill
def fill(topic: str, keys: list[str] | None = None, log=print) -> dict:
    """Fill the given AI slots (default: every slot of ai_prompts.md without an image). Returns {"aiNN": record|None}."""
    od = ROOT / "output" / "long" / topic
    idir = od / "img"
    idir.mkdir(parents=True, exist_ok=True)
    slots = load_slots(topic)
    over = load_overrides(topic)
    if keys is None:
        keys = [k for k in sorted(slots) if not (idir / f"{k}.jpg").is_file()]
    bl = blocklist()
    used = used_refs(topic)
    mp = ROOT / "data" / "long" / topic / "ai_remap.json"
    remap = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    detp = od / "ai_fallback.json"
    details = json.loads(detp.read_text(encoding="utf-8")) if detp.exists() else {}
    result = {}
    for i, key in enumerate(keys):
        stk = "stk" + key[2:]
        if (idir / f"{stk}.jpg").is_file() and (idir / f"{stk}.json").is_file() and key in remap:
            result[key] = details.get(key) or {"slot": key, "stk": stk}
            continue
        info = slots.get(key, {"title": "", "prompt": ""})
        qs = build_queries(info.get("title", ""), info.get("prompt", ""), over.get(key))
        log(f"{key}: queries {qs}")
        cand = find(qs, used, bl, log) if qs else None
        rec = None
        if cand:
            try:
                im = cover(_get_bytes(cand["url"]))
                im.save(idir / f"{stk}.jpg", quality=92)
                meta = {"file": cand["file"], "license": cand["license"], "artist": cand["artist"], "title": cand["title"],
                        "source": cand["source"], "page": cand["page"], "query": cand["query"]}
                used.add(cand["file"])
            except Exception as e:
                log(f"   download failed: {type(e).__name__}")
                cand = None
        if not cand:
            meta = reuse(topic, key, result, i, protect=set(keys))
            if meta:
                meta["source"] = "reuse"
        if cand or meta:
            (idir / f"{stk}.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            remap[key] = stk
            rec = {"slot": key, "stk": stk, "title": info.get("title", ""), "source": meta.get("source", ""),
                   "license": meta.get("license", ""), "page": meta.get("page", ""), "query": meta.get("query", ""),
                   "reuse_of": meta.get("reuse_of", "")}
            details[key] = rec
            log(f"   -> {stk} ({rec['source']}) {meta.get('title', '')[:60]}")
        else:
            log("   -> nothing found")
        result[key] = rec
    mp.parent.mkdir(parents=True, exist_ok=True)
    mp.write_text(json.dumps(remap, ensure_ascii=False, indent=1), encoding="utf-8")
    detp.write_text(json.dumps(details, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


def contact_sheet(topic: str) -> Path | None:
    """output/long/<t>/ai_fallback_sheet.jpg: slot, original Vietnamese title, chosen image, source."""
    from PIL import ImageDraw, ImageFont
    od = ROOT / "output" / "long" / topic
    detp = od / "ai_fallback.json"
    if not detp.exists():
        return None
    details = json.loads(detp.read_text(encoding="utf-8"))
    recs = [r for r in details.values() if r and (od / "img" / f"{r['stk']}.jpg").is_file()]
    if not recs:
        return None
    try:
        f1 = ImageFont.truetype(str(HERE / "fonts" / "BeVietnamPro-Black.ttf"), 20)
        f2 = ImageFont.truetype(str(HERE / "fonts" / "BeVietnamPro-Black.ttf"), 15)
    except OSError:
        f1 = f2 = ImageFont.load_default()
    cols, tw, th, cap = 3, 640, 360, 96
    rows = (len(recs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + cap)), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    for i, r in enumerate(sorted(recs, key=lambda x: x["slot"])):
        x, y = (i % cols) * tw, (i // cols) * (th + cap)
        with Image.open(od / "img" / f"{r['stk']}.jpg") as im:
            sheet.paste(im.convert("RGB").resize((tw, th)), (x, y))
        src = r["source"] + (f" · {r['license']}" if r.get("license") else "") + (f" · of {r['reuse_of']}" if r.get("reuse_of") else "")
        d.text((x + 8, y + th + 6), f"{r['slot']} -> {r['stk']}   {src}", fill=(255, 220, 90), font=f2)
        d.text((x + 8, y + th + 30), (r.get("title") or "")[:46], fill=(235, 235, 235), font=f1)
        d.text((x + 8, y + th + 62), (r.get("title") or "")[46:100], fill=(235, 235, 235), font=f1)
    out = od / "ai_fallback_sheet.jpg"
    sheet.save(out, quality=88)
    return out


if __name__ == "__main__":
    from factory.console import utf8_console
    utf8_console()
    topic, ks = sys.argv[1], sys.argv[2:] or None
    res = fill(topic, ks)
    print("sheet:", contact_sheet(topic))
    sys.exit(0 if all(res.values()) else 2)

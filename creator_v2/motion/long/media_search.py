"""Tư liệu hình NGOÀI Wikimedia Commons cho video dài — chỉ các nguồn đã kiểm tra giấy phép dùng thương mại (04/10/2026).

    python motion/long/media_search.py search <topic> "opium den" [--src met,dpla,openverse,wellcome,artic,europeana,nasa,smithsonian]
    python motion/long/media_search.py catalog saigon        # phim PD tuyển tay (Lumière, Kahn, chính phủ Mỹ, Prelinger) -> cảnh "pd"
    python motion/long/media_search.py get <topic> <key> X12          # tải ứng viên X12 thành ảnh <key>
    python motion/long/media_search.py sat <topic> <key> <minlon> <minlat> <maxlon> <maxlat> [2023-11-15/2024-01-31]   (mùa khô ít khói đốt nương: tháng 11–1)

Nguồn (xem motion/long/SOURCES.md):
- openverse : kho tổng hợp Creative Commons (Flickr, Wikimedia, bảo tàng…). Chỉ nhận CC0 / PDM / CC BY / CC BY-SA.
              Ảnh Flickr: cẩn thận "rửa giấy phép" (người đăng không phải tác giả) — xem kỹ trước khi dùng.
- wellcome  : Wellcome Collection — lịch sử y học, thuốc phiện, châu Á thế kỷ 19 (PDM / CC0 / CC BY).
- artic     : Art Institute of Chicago — tác phẩm phạm vi công cộng, CC0 (có ảnh Hồng Kông, Trung Hoa thế kỷ 19).
              Bắt buộc header AIC-User-Agent; IIIF công khai tối đa 843px (1686 -> 403).
- nasa      : NASA Image and Video Library — không cần key; ảnh NASA không có bản quyền ở Mỹ. KHÔNG dùng logo NASA
              (meatball/worm), không gợi ý NASA bảo trợ; một số ảnh có bên thứ ba -> xem mô tả trước khi dùng.
              https://www.nasa.gov/nasa-brand-center/images-and-media/
- smithsonian: Smithsonian Open Access — chỉ nhận media có usage.access = "CC0". Cần key miễn phí api.data.gov
              (SI_API_KEY hoặc DATA_GOV_API_KEY trong môi trường hoặc ../.local.env). https://www.si.edu/openaccess
- europeana : thư viện/bảo tàng châu Âu (ảnh thuộc địa châu Á của KITLV, Tropenmuseum…). reusability=open.
              Đặt EUROPEANA_KEY (đăng ký miễn phí), không có thì dùng khóa demo "api2demo".
- sat       : ảnh vệ tinh Sentinel-2 L2A qua Microsoft Planetary Computer (truy cập ẩn danh).
              Dữ liệu Copernicus: dùng thương mại tự do, BẮT BUỘC ghi "Contains modified Copernicus Sentinel data <năm>".
KHÔNG dùng: EOX Sentinel-2 cloudless (thương mại phải mua), Gallica/BnF (thương mại phải trả phí), kho ảnh chính phủ
Hồng Kông GRS (phải xin phép), British Pathé / AP / Reuters / Getty (trả phí).

Ảnh tải về: output/long/<topic>/img/<key>.jpg + <key>.json {file, license, artist, title, source} — build_long.fetch_img
thấy đủ hai file thì dùng luôn; spec.json "imgs" được ghi "<key>": "EXT:<nguồn>:<id>"; describe.py in credit tự động.
"""
from __future__ import annotations

import io
import json
import os
import re
import sys
import time
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
H = {"User-Agent": "yt-factory-research/1.0 (https://github.com/nguyent0810/Youtube_Creator_V2)"}
KEY_FILES = (ROOT.parent / ".local.env",)
HIRES_W = 2560
OK_LIC = re.compile(r"^(cc0|pdm|by|by-sa)$")


def out(topic):
    d = ROOT / "output" / "long" / topic
    d.mkdir(parents=True, exist_ok=True)
    return d


AIC_H = {**H, "AIC-User-Agent": "yt-factory-research (https://github.com/nguyent0810/Youtube_Creator_V2)"}


def jget(url, headers=None, **kw):
    for k in range(4):
        try:
            r = requests.get(url, headers=headers or H, timeout=60, **kw)
            if r.status_code == 429:
                time.sleep(5 * (k + 1)); continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if k == 3:
                raise
            time.sleep(3 * (k + 1))


# ---------- nguồn: mỗi hàm trả về list ứng viên {src, id, title, license, artist, thumb, full, w, h, page} ----------
def s_openverse(q):
    # Phiên ẩn danh: page_size tối đa 20, lớn hơn -> 401 (v1 hf_openverse đã gặp; nguồn này hỏng từ đó tới 06/10/2026).
    d = jget("https://api.openverse.org/v1/images/", params={"q": q, "license": "cc0,pdm,by,by-sa", "page_size": 20, "mature": "false"})
    res = []
    for i in d.get("results", []):
        lic = i.get("license", "")
        if not OK_LIC.match(lic):
            continue
        lab = {"cc0": "CC0", "pdm": "Public domain"}.get(lic, f"CC {lic.upper()} {i.get('license_version') or ''}".strip())
        res.append({"src": "openverse:" + (i.get("source") or ""), "id": i["id"], "title": i.get("title") or "", "license": lab,
                    "artist": i.get("creator") or "", "thumb": i.get("thumbnail") or i["url"], "full": i["url"],
                    "w": i.get("width") or 0, "h": i.get("height") or 0, "page": i.get("foreign_landing_url") or ""})
    return res


def s_wellcome(q):
    d = jget("https://api.wellcomecollection.org/catalogue/v2/images", params={"query": q, "pageSize": 40, "locations.license": "cc-0,cc-by,pdm"})
    res = []
    for i in d.get("results", []):
        loc = (i.get("locations") or [{}])[0]
        lic = (loc.get("license") or {}).get("id", "")
        lab = {"cc-0": "CC0", "pdm": "Public domain", "cc-by": "CC BY 4.0"}.get(lic)
        if not lab:
            continue
        base = loc["url"].rsplit("/info.json", 1)[0]
        ar = i.get("aspectRatio") or 1.3
        res.append({"src": "wellcome", "id": i["id"], "title": (i.get("source") or {}).get("title", ""), "license": lab,
                    "artist": "Wellcome Collection", "thumb": base + "/full/300,/0/default.jpg", "full": base + "/full/1920,/0/default.jpg",
                    "w": 1920, "h": int(1920 / ar), "page": f"https://wellcomecollection.org/works/{(i.get('source') or {}).get('id', '')}"})
    return res


def s_artic(q):
    d = jget("https://api.artic.edu/api/v1/artworks/search", headers=AIC_H,
             params={"q": q, "limit": 40, "fields": "id,title,image_id,artist_display,is_public_domain,thumbnail"})
    res = []
    for i in d.get("data", []):
        if not i.get("is_public_domain") or not i.get("image_id"):
            continue
        t = i.get("thumbnail") or {}
        w, h = t.get("width") or 1686, t.get("height") or 1200
        base = f"https://www.artic.edu/iiif/2/{i['image_id']}"
        res.append({"src": "artic", "id": str(i["id"]), "title": i.get("title", ""), "license": "CC0",
                    "artist": (i.get("artist_display") or "").split("\n")[0], "thumb": base + "/full/300,/0/default.jpg",
                    "full": base + "/full/843,/0/default.jpg", "w": w, "h": h, "page": f"https://www.artic.edu/artworks/{i['id']}"})
    return res


def s_met(q, cap=30):
    """Met Museum Open Access: chỉ hiện vật isPublicDomain (ảnh CC0). Không cần khóa.
    03/12/2026: /v1/search bị khai tử 01/10/2026 (HTTP 410), dùng /v1.1/search; search chỉ trả id nên lấy chi tiết từng hiện vật."""
    base = "https://collectionapi.metmuseum.org/public/collection"
    ids = (jget(f"{base}/v1.1/search", params={"q": q, "hasImages": "true"}).get("objectIDs") or [])[:cap]
    res = []
    for i in ids:
        try:
            o = jget(f"{base}/v1/objects/{i}")
        except Exception:  # noqa: BLE001 - một hiện vật lỗi không bỏ cả lượt
            continue
        if not o.get("isPublicDomain") or not o.get("primaryImage"):
            continue
        res.append({"src": "met", "id": str(i), "title": o.get("title", ""), "license": "CC0",
                    "artist": o.get("artistDisplayName") or "The Metropolitan Museum of Art",
                    "thumb": o.get("primaryImageSmall") or o["primaryImage"], "full": o["primaryImage"],
                    "w": 0, "h": 0, "page": o.get("objectURL") or f"https://www.metmuseum.org/art/collection/search/{i}"})
    return res


def _extmedia():
    """hf_extmedia ở gốc repo (BUD/FS, PR #628): DPLA đã có danh sách trắng quyền, chặn nhà cung cấp, tải ảnh cỡ lớn nhất."""
    root = str(Path(__file__).resolve().parents[3])
    if root not in sys.path:
        sys.path.insert(0, root)
    import hf_extmedia  # noqa: PLC0415
    return hf_extmedia


def s_dpla(q):
    """DPLA (khoá DPLA_KEY, biến môi trường): chỉ 'Unlimited Re-Use' + quyền PD/CC0/CC BY/CC BY-SA/NoC-US.
    Mạnh ở ảnh Lưu trữ Quốc gia Mỹ, NYPL, thư viện đại học: Sài Gòn/Hà Nội/Đông Dương, Nga Sa hoàng, máy tính, sàn chứng khoán."""
    res = []
    for c in _extmedia().search(q, srcs=("dpla",), limit=30):
        res.append({"src": "dpla", "id": c["ref"].split(":", 1)[1], "title": c.get("title", ""), "license": c["license"],
                    "artist": " · ".join(x for x in (c.get("artist"), c.get("provider")) if x)[:120],
                    "thumb": c["thumb"], "full": c["full"], "w": 0, "h": 0, "page": c["page"]})
    return res


def s_europeana(q):
    key = os.environ.get("EUROPEANA_KEY", "api2demo")
    d = jget("https://api.europeana.eu/record/v2/search.json", params={"wskey": key, "query": q, "reusability": "open", "media": "true",
                                                                       "qf": "TYPE:IMAGE", "rows": 40, "profile": "rich"})
    res = []
    for i in d.get("items", []):
        r = (i.get("rights") or [""])[0]
        if "publicdomain/mark" in r:
            lab = "Public domain"
        elif "publicdomain/zero" in r:
            lab = "CC0"
        elif m := re.search(r"licenses/(by(?:-sa)?)/(\d\.\d)", r):
            lab = f"CC {m.group(1).upper()} {m.group(2)}"
        else:
            continue
        full = (i.get("edmIsShownBy") or [None])[0]
        if not full:
            continue
        res.append({"src": "europeana:" + ((i.get("dataProvider") or [""])[0])[:40], "id": i["id"], "title": (i.get("title") or [""])[0],
                    "license": lab, "artist": ((i.get("dcCreator") or [""])[0])[:80] or ((i.get("dataProvider") or [""])[0]),
                    "thumb": (i.get("edmPreview") or [full])[0], "full": full, "w": 0, "h": 0, "page": (i.get("guid") or "")})
    return res


def s_nasa(q):
    d = jget("https://images-api.nasa.gov/search", params={"q": q, "media_type": "image", "page_size": 40})
    res = []
    for i in (d.get("collection") or {}).get("items", []):
        m = (i.get("data") or [{}])[0]
        nid, thumb = m.get("nasa_id"), ((i.get("links") or [{}])[0]).get("href", "")
        if not nid or not thumb:
            continue
        who = " — ".join(x for x in (f"NASA/{m['center']}" if m.get("center") else "NASA", m.get("photographer") or "") if x)
        res.append({"src": "nasa", "id": nid, "title": m.get("title", ""), "license": "Public domain (NASA)",
                    "artist": who, "thumb": thumb, "full": thumb.replace("~medium", "~large").replace("~thumb", "~large"),
                    "w": 0, "h": 0, "page": f"https://images.nasa.gov/details/{nid}"})
    return res


def si_key() -> str:
    for k in ("SI_API_KEY", "DATA_GOV_API_KEY"):
        if os.environ.get(k):
            return os.environ[k].strip()
    for f in KEY_FILES:
        if f.exists():
            m = re.search(r"^(?:SI_API_KEY|DATA_GOV_API_KEY|SMITHSONIAN[A-Z_]*)\s*=\s*(.+)$", f.read_text(encoding="utf-8-sig"), re.M)
            if m and m.group(1).strip().strip('"'):
                return m.group(1).strip().strip('"')
    raise SystemExit("Smithsonian cần key miễn phí: đăng ký ở https://api.data.gov/signup/ rồi ghi SI_API_KEY=... vào .local.env")


def s_smithsonian(q):
    # key trong header (api.data.gov nhận X-Api-Key): để trong URL thì thông báo lỗi requests in ra cả key
    d = jget("https://api.si.edu/openaccess/api/v1.0/search", headers={**H, "X-Api-Key": si_key()}, params={"q": q, "rows": 40})
    res = []
    for row in (d.get("response") or {}).get("rows", []):
        c = row.get("content") or {}
        dn = c.get("descriptiveNonRepeating") or {}
        who = (((c.get("freetext") or {}).get("name") or [{}])[0]).get("content", "") or "Smithsonian Institution"
        for m in (dn.get("online_media") or {}).get("media", []):
            if (m.get("usage") or {}).get("access") != "CC0" or not m.get("content"):
                continue
            res.append({"src": "smithsonian", "id": m.get("idsId") or m["content"], "title": row.get("title", ""),
                        "license": "CC0", "artist": who, "thumb": m.get("thumbnail") or m["content"],
                        "full": m["content"], "w": 0, "h": 0, "page": dn.get("record_link", "")})
    return res


SRC = {"met": s_met, "dpla": s_dpla, "openverse": s_openverse, "wellcome": s_wellcome, "artic": s_artic, "europeana": s_europeana,
       "nasa": s_nasa, "smithsonian": s_smithsonian}


def sheet(path: Path, cands: list[dict], start: int):
    cells = []
    for k, c in enumerate(cands):
        try:
            b = requests.get(c["thumb"], headers=H, timeout=30).content
            t = Image.open(io.BytesIO(b)).convert("RGB")
            t.thumbnail((300, 300))
            cells.append((start + k, t, c))
        except Exception:
            continue
    if not cells:
        return
    cols = 6
    S = Image.new("RGB", (cols * 310, ((len(cells) + cols - 1) // cols) * 340), (20, 20, 20))
    dr = ImageDraw.Draw(S)
    try:
        f = ImageFont.truetype("arial.ttf", 20)
    except OSError:
        f = ImageFont.load_default()
    for n, (k, t, c) in enumerate(cells):
        x, y = (n % cols) * 310 + 5, (n // cols) * 340 + 30
        S.paste(t, (x, y))
        dr.text((x, y - 26), f"X{k} {c['license'][:10]} {c['src'].split(':')[0][:9]}", fill=(255, 220, 90), font=f)
    S.save(path, quality=80)


def cmd_search(topic, q, srcs):
    od = out(topic)
    db_p = od / "ext.json"
    db = json.loads(db_p.read_text(encoding="utf-8")) if db_p.exists() else []
    seen = {(c["src"], c["id"]) for c in db}
    new = []
    for s in srcs:
        try:
            got = SRC[s](q)
        except Exception as e:
            print(f"  {s}: LỖI {e}")
            continue
        got = [c for c in got if (c["src"], c["id"]) not in seen]
        print(f"  {s}: {len(got)} ứng viên mới")
        new += got
        time.sleep(1)
    start = len(db)
    for k, c in enumerate(new):
        c["x"] = f"X{start + k}"
        c["q"] = q
        c["hires"] = int(c.get("w") or 0) >= HIRES_W   # #674 P9: ảnh >= 2560 px cho cảnh có máy quay (zoom/pano/2.5D)
        print(f"  {c['x']:5s} {c['license'][:13]:13s} {c['src'][:28]:28s} {'2560+' if c['hires'] else '     '} {c['title'][:70]}")
    db += new
    db_p.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")
    if new:
        sp = od / f"ext_sheet_{start}.jpg"
        sheet(sp, new[:48], start)
        print("bảng ảnh:", sp)


def save_img(raw: bytes, dst: Path):
    im = Image.open(io.BytesIO(raw))
    if im.mode in ("RGBA", "LA", "P"):
        bg = Image.new("RGB", im.size, (255, 255, 255)); im = im.convert("RGBA"); bg.paste(im, mask=im.split()[-1]); im = bg
    im = im.convert("RGB")
    if max(im.size) > 2400:
        im.thumbnail((2400, 2400))
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, quality=90)
    return im.size


def register(topic, key, ref):
    sp = ROOT / "data" / "long" / topic / "spec.json"
    if sp.exists():
        s = json.loads(sp.read_text(encoding="utf-8"))
        s.setdefault("imgs", {})[key] = ref
        sp.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")


def cmd_get(topic, key, x):
    od = out(topic)
    db = json.loads((od / "ext.json").read_text(encoding="utf-8"))
    c = next((c for c in db if c["x"] == x), None)
    if not c:
        raise SystemExit(f"không có {x} trong ext.json")
    if c["src"].startswith("openverse"):
        # Openverse chỉ tổng hợp: giấy phép có thể đổi/bị gỡ sau lúc tìm -> kiểm lại ngay trước khi tải (như v1).
        r = jget(f"https://api.openverse.org/v1/images/{c['id']}/")
        if not OK_LIC.match((r.get("license") or "").lower()):
            raise SystemExit(f"{x}: giấy phép giờ là '{r.get('license')}' -- không dùng được (cần CC0/PDM/CC BY/CC BY-SA)")
    if c["src"] == "dpla":   # ảnh lớn nhất qua IIIF/isShownBy/mẫu nhà cung cấp, kiểm lại quyền (hf_extmedia.fetch)
        raw = Path(_extmedia().fetch("dpla:" + c["id"])[0]).read_bytes()
    else:
        raw = requests.get(c["full"], headers=AIC_H if c["src"] == "artic" else H, timeout=120).content
    w, h = save_img(raw, od / "img" / f"{key}.jpg")
    ref = f"EXT:{c['src'].split(':')[0]}:{c['id']}"
    (od / "img" / f"{key}.json").write_text(json.dumps({"file": ref, "license": c["license"], "artist": c["artist"], "title": c["title"],
                                                        "source": c["src"], "page": c["page"]}, ensure_ascii=False), encoding="utf-8")
    register(topic, key, ref)
    print(f"{key}: {w}x{h} {c['license']} · {c['src']} · {c['title'][:70]}")


def cmd_sat(topic, key, bbox, dates):
    """Sentinel-2 L2A ít mây nhất, chọn cảnh mà ô ảnh phủ trọn bbox; xuất ảnh màu thật theo đúng bbox."""
    st = requests.post("https://planetarycomputer.microsoft.com/api/stac/v1/search", headers=H, timeout=60, json={
        "collections": ["sentinel-2-l2a"], "bbox": bbox, "datetime": dates, "query": {"eo:cloud_cover": {"lt": 10}},
        "limit": 50, "sortby": [{"field": "eo:cloud_cover", "direction": "asc"}]}).json()
    pick = None
    for f in st.get("features", []):
        b = f["bbox"]
        if b[0] <= bbox[0] and b[1] <= bbox[1] and b[2] >= bbox[2] and b[3] >= bbox[3]:
            pick = f
            break
    if not pick:
        raise SystemExit("không có cảnh Sentinel-2 nào phủ trọn vùng này trong khoảng thời gian đã chọn — thu nhỏ bbox hoặc đổi thời gian")
    lon_span, lat_span = bbox[2] - bbox[0], bbox[3] - bbox[1]
    W = 1920
    Hh = max(400, int(W * lat_span / lon_span))
    u = f"https://planetarycomputer.microsoft.com/api/data/v1/item/bbox/{bbox[0]},{bbox[1]},{bbox[2]},{bbox[3]}/{W}x{Hh}.jpg"
    r = requests.get(u, params={"collection": "sentinel-2-l2a", "item": pick["id"], "assets": "visual", "nodata": 0}, headers=H, timeout=180)
    r.raise_for_status()
    od = out(topic)
    w, h = save_img(r.content, od / "img" / f"{key}.jpg")
    year = pick["properties"]["datetime"][:4]
    ref = f"EXT:sentinel2:{pick['id']}"
    (od / "img" / f"{key}.json").write_text(json.dumps({"file": ref, "license": "Copernicus Sentinel data licence",
                                                        "artist": f"Contains modified Copernicus Sentinel data {year}", "title": f"Sentinel-2 {pick['properties']['datetime'][:10]}",
                                                        "source": "sentinel2", "page": "https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a"},
                                                       ensure_ascii=False), encoding="utf-8")
    register(topic, key, ref)
    print(f"{key}: {w}x{h} · {pick['id']} · mây {pick['properties']['eo:cloud_cover']:.1f}%")


if __name__ == "__main__":
    import pathlib, sys  # noqa: E401
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()  # console Windows cp1252 không in được tiếng Việt (retro 2 mục 7)
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] in ("pd", "pd-strip"):
        import argparse
        import pdvideo
        parser = argparse.ArgumentParser(prog="media_search.py " + a[0])
        parser.add_argument("query")
        if a[0] == "pd":
            parser.add_argument("--decade", type=int)
            parser.add_argument("--src", choices=("commons", "ia", "nasa"))
            parser.add_argument("--n", type=int, default=20)
            args = parser.parse_args(a[1:])
            if args.n < 1:
                parser.error("--n phải lớn hơn 0")
            shown = 0
            for src in ([args.src] if args.src else ["commons", "ia", "nasa"]):
                for candidate in pdvideo.hf.search(args.query, src=src, n=args.n):
                    try:
                        row = pdvideo.checked_info(candidate["ref"])
                    except ValueError:
                        continue
                    year = re.search(r"\b(?:18|19|20)\d{2}\b", str(row.get("date") or ""))
                    if args.decade is not None and (not year or not args.decade <= int(year.group()) < args.decade + 10):
                        continue
                    print(pdvideo.hf._fmt(row))
                    shown += 1
                    if shown >= args.n:
                        break
                if shown >= args.n:
                    break
        else:
            args = parser.parse_args(a[1:])
            pdvideo.checked_info(args.query)
            pdvideo.hf.CACHE = ROOT / "output" / "long" / "pd-search"
            print(pdvideo.hf.strip(args.query))
    elif a[0] == "catalog":   # phim PD tuyển tay (library/public_catalog, PR #623/#625/#627): dùng cho cảnh "pd"
        words = [w.lower() for w in a[1:]]
        for f in sorted((ROOT.parent / "library" / "public_catalog").glob("*.json")):
            for e in json.loads(f.read_text(encoding="utf-8")):
                text = " ".join(str(e.get(k, "")) for k in ("title", "note", "ref", "year")).lower()
                if all(w in text for w in words):
                    print(f'{f.stem:26} {e["ref"][:60]:60} start={e.get("start", 0)} dur={e.get("dur")} '
                          f'{e.get("year", "")} {e.get("title", "")[:70]}')
    elif a[0] == "search":
        srcs = a[a.index("--src") + 1].split(",") if "--src" in a else list(SRC)
        cmd_search(a[1], a[2], srcs)
    elif a[0] == "get":
        cmd_get(a[1], a[2], a[3])
    elif a[0] == "sat":
        cmd_sat(a[1], a[2], [float(v) for v in a[3:7]], a[7] if len(a) > 7 else "2023-11-15/2024-01-31")
    else:
        raise SystemExit(__doc__)

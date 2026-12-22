"""Ảnh tư liệu từ Wikimedia Commons -- CHỈ phạm vi công cộng / CC0.

Port từ Youtube_Creator_V2 (motion/stier/build.py + research.py). Vì sao dùng:
ảnh stock (Pexels) cho kênh Phật giáo / Phong Thuỷ hay trả sai ngữ cảnh (đền
Hindu, ly rượu, nữ tu Công giáo...); tranh Phật cổ, kinh lá bối, la bàn cổ trên
Commons vừa thật vừa đúng chủ đề.

    python hf_commons.py search "palm leaf manuscript buddhist"   # ứng viên PD
    media spec trong plan: {"kind": "commons", "file": "File:Tên.jpg"}

upload.wikimedia.org chặn tải bản gốc (429) -> luôn xin ảnh thu nhỏ cỡ chuẩn.
"""
from __future__ import annotations

import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
CACHE = ROOT / "chunks_cache" / "commons"
UA = {"User-Agent": "vietneu-tts/1.0 (documentary shorts; contact via channel)"}
PD = re.compile(r"public domain|^pd|cc0|no restrictions", re.I)
# Video dài (theo V2 build_long): nhận thêm CC BY / CC BY-SA, KHÔNG nhận NC/ND; ghi tác giả + giấy phép.
BY = re.compile(r"^cc[ -]by(-sa)?([ -][\d.]+)?$|^cc[ -]by(-sa)?$|attribution", re.I)
BAD = re.compile(r"\bNC\b|\bND\b", re.I)


def ok_license(lic: str, allow_by: bool = False) -> bool:
    if PD.search(lic):
        return True
    return allow_by and bool(BY.search(lic.strip())) and not BAD.search(lic)
SKIP = re.compile(r"(logo|icon|flag_of|\.svg$|signature|coat_of_arms|map_marker|\.pdf$|\.djvu$|\.tif)", re.I)


def _get(url: str, tries: int = 6) -> bytes:
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return r.read()
        except Exception as e:  # 429/5xx: lùi dần
            if k == tries - 1:
                raise
            time.sleep(3 * (k + 1) + (10 if "429" in str(e) else 0))
    raise RuntimeError("unreachable")


def _api(**params) -> dict:
    """Commons báo bận bằng HTTP 200 kèm {"error": ...}: thử lại, hết lượt thì ném lỗi (đừng để đọc nhầm là "không có ảnh")."""
    params |= {"format": "json", "formatversion": "2"}
    url, code = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params), ""
    for wait in (0.3, 4, 8, 12):
        time.sleep(wait)
        d = json.loads(_get(url))
        code = str((d.get("error") or {}).get("code") or "") if isinstance(d, dict) else ""
        if not re.search(r"too-busy|maxlag|ratelimited", code):
            return d
    raise RuntimeError(f"Commons đang bận: {code}")


def license_of(ii: dict) -> str:
    return ii.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "")


def _provider_denied(*texts) -> bool:
    """Nhà cung cấp bị chặn mọi nơi (rebalance_config.PROVIDER_DENY: Science Museum Group, PO 04/12)."""
    from tools.long import rebalance_config as RC  # noqa: PLC0415
    return RC.provider_denied(*texts)


_SOURCE_KEYS = ("Credit", "Artist", "Attribution", "ImageDescription")


def _ii_source_text(ii: dict) -> str:
    """Credit / Artist / Attribution / ImageDescription của extmetadata (bỏ thẻ HTML) -> lưu vào sidecar để nhánh cache kiểm."""
    em = (ii or {}).get("extmetadata") or {}
    return " | ".join(re.sub(r"<[^>]+>", " ", str((em.get(k) or {}).get("value", "")))[:300] for k in _SOURCE_KEYS)


def _ii_denied(ii: dict) -> bool:
    """Credit / Artist / nguồn trong extmetadata nêu nhà cung cấp bị chặn."""
    return _provider_denied(_ii_source_text(ii))


def search(query: str, limit: int = 30, allow_by: bool = False) -> list[dict]:
    """Ứng viên ảnh PD/CC0: [{file, w, h, license, thumb}]."""
    d = _api(action="query", generator="search", gsrnamespace=6, gsrsearch=query, gsrlimit=limit,
             prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=400)
    out = []
    for p in (d.get("query") or {}).get("pages", []):
        ii = (p.get("imageinfo") or [{}])[0]
        if SKIP.search(p["title"]) or not ok_license(license_of(ii), allow_by) or _ii_denied(ii):
            continue
        out.append({"file": p["title"], "w": ii.get("width"), "h": ii.get("height"),
                    "license": license_of(ii), "thumb": ii.get("thumburl")})
    return out


def article_images(title: str, lang: str = "en", allow_by: bool = False) -> list[dict]:
    """Ảnh nằm trong một bài Wikipedia (theo research_long.py của Youtube_Creator_V2): đúng chủ đề hơn tìm từ khoá.
    Chỉ giữ file ở Commons có giấy phép tự do (ảnh "fair use" tải riêng lên wiki ngôn ngữ bị bỏ). Bài tiếng Việt
    (lang="vi") có nhiều ảnh chùa, di tích, phong tục Việt mà Commons tìm theo từ khoá tiếng Anh khó ra."""
    url = f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "prop": "images", "titles": title, "redirects": 1, "imlimit": 100, "format": "json", "formatversion": "2"})
    time.sleep(0.3)
    pages = json.loads(_get(url)).get("query", {}).get("pages", [])
    files = [i["title"] for pg in pages for i in pg.get("images", [])]
    files = ["File:" + f.split(":", 1)[1] for f in files if ":" in f and not SKIP.search(f)]
    out = []
    for i in range(0, len(files), 40):
        d = _api(action="query", titles="|".join(files[i:i + 40]), prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=400)
        for pg in (d.get("query") or {}).get("pages", []):
            ii = (pg.get("imageinfo") or [{}])[0]
            if pg.get("missing") or not ii or not ok_license(license_of(ii), allow_by) or min(ii.get("width", 0), ii.get("height", 0)) < 400:
                continue
            out.append({"file": pg["title"], "w": ii.get("width"), "h": ii.get("height"), "license": license_of(ii), "thumb": ii.get("thumburl")})
    return out


def fetch(file: str, allow_by: bool = False, page: int | None = None):
    """Tải (có cache) ảnh PD, trả (đường dẫn jpg, Credit). Credit là str (dòng ghi công cũ) mang `.evidence` (cache cũ:
    None). Không PD -> ValueError.
    page: trang thứ N của file PDF/DjVu (vd trang sách cổ trên Wikisource) -- Commons trả ảnh trang ấy."""
    from PIL import Image  # noqa: PLC0415
    from hf_evidence import Credit  # noqa: PLC0415
    CACHE.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w.-]+", "_", file.replace("File:", ""))[:120]
    dst = CACHE / (Path(safe).stem + (f"_p{int(page)}" if page else "") + ".jpg")
    meta = dst.with_suffix(".json")
    if dst.exists() and meta.exists():
        m = json.loads(meta.read_text(encoding="utf-8"))
        if not ok_license(m.get("license", ""), allow_by):
            raise ValueError(f"{file}: giấy phép '{m.get('license')}' cần allow_by")
        ev = m.get("evidence") or {}
        if _provider_denied(m.get("credit"), m.get("source_credit"), ev.get("institution"), ev.get("author")):
            raise ValueError(f"{file}: nhà cung cấp bị chặn (PROVIDER_DENY)")
        return dst, Credit(m["credit"], m.get("evidence"))

    def info(width=None):
        prm = {"action": "query", "prop": "imageinfo", "titles": file, "iiprop": "url|size|extmetadata"}
        if width:
            prm["iiurlwidth"] = width
            if page:
                prm["iiurlparam"] = f"page{int(page)}-{width}px"
        return _api(**prm)["query"]["pages"][0]["imageinfo"][0]

    ii = info()
    w = next((x for x in (1920, 1280, 960, 500) if x < ii["width"]), None) or (ii["width"] if page else None)
    if w == 500 and not page and file.lower().endswith((".jpg", ".jpeg", ".png")) and min(ii["width"], ii.get("height") or 0) >= 640:
        w = None        # ảnh gốc 641–960 px: bản 500 px sẽ trượt cổng cạnh ngắn, dùng bản gốc
    if w:
        ii = info(w)
    if page and not ii.get("thumburl"):
        raise ValueError(f"{file}: không lấy được trang {page}")
    lic = license_of(ii)
    if not ok_license(lic, allow_by):
        raise ValueError(f"{file}: giấy phép '{lic}' không dùng được (cần PD/CC0, hoặc CC BY/BY-SA khi allow_by)")
    if _ii_denied(ii):
        raise ValueError(f"{file}: nhà cung cấp bị chặn (PROVIDER_DENY)")
    raw = _get(ii.get("thumburl") or ii["url"])
    im = Image.open(io.BytesIO(raw))
    if im.mode in ("RGBA", "LA", "P"):
        bg = Image.new("RGB", im.size, (255, 255, 255))
        im = im.convert("RGBA")
        bg.paste(im, mask=im.split()[-1])
        im = bg
    im = im.convert("RGB")
    if max(im.size) > 2400:
        im.thumbnail((2400, 2400))
    im.save(dst, quality=90)
    artist = re.sub(r"<[^>]+>", "", ii.get("extmetadata", {}).get("Artist", {}).get("value", "")).strip()
    credit = f"{file.replace('File:', '')}{f' (tr. {int(page)})' if page else ''} — {artist + ', ' if artist else ''}{lic}, Wikimedia Commons"
    ev = _evidence(file, ii, lic, raw, dst, credit, artist)
    meta.write_text(json.dumps({"file": file, "license": lic, "credit": credit, "source_credit": _ii_source_text(ii),
                                **({"evidence": ev} if ev else {})},
                               ensure_ascii=False), encoding="utf-8")
    return dst, Credit(credit, ev)


def _evidence(file: str, ii: dict, lic: str, raw: bytes, dst: Path, credit: str, artist: str) -> dict | None:
    """Bằng chứng từ imageinfo đã có (descriptionurl + extmetadata); lỗi -> None, không chặn tải."""
    import hf_evidence as E  # noqa: PLC0415
    try:
        ext = ii.get("extmetadata") or {}
        name = "Public domain" if PD.search(lic) and not re.search(r"cc0", lic, re.I) else lic
        lurl = (ext.get("LicenseUrl") or {}).get("value", "")
        L = E.licence(name, url=lurl, basis=f"Commons extmetadata LicenseShortName = {lic}")
        snap = E.snapshot(ii, kind="api_record", url=ii.get("descriptionurl") or "")
        title = re.sub(r"<[^>]+>", "", (ext.get("ObjectName") or {}).get("value", "")).strip() or file.replace("File:", "")
        return E.record(source="commons", asset_id="commons:" + file, licence=L, snapshot=snap, credit=credit,
                        page_url=ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(file.replace(' ', '_'))}",
                        source_url=ii.get("thumburl") or ii.get("url") or "", source_bytes=raw, local=dst,
                        title=title, author=artist, institution="Wikimedia Commons", modifications=("resize",))
    except Exception as e:  # noqa: BLE001
        print(f"  (evidence {file}: {E.scrub(str(e))[:80]})", file=sys.stderr)
        return None


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "search":
        for c in search(" ".join(sys.argv[2:])):
            print(f"{c['w']}x{c['h']}  {c['license']:<22} {c['file']}")
    elif len(sys.argv) >= 3 and sys.argv[1] == "fetch":
        print(fetch(sys.argv[2]))

"""Tư liệu bảo tàng mở (CC0 / phạm vi công cộng) -- đào sâu hơn Wikimedia Commons.

    The Met Open Access   collectionapi.metmuseum.org
        search: /public/collection/v1.1/search
            (v1/search nghỉ 2026-10-01, HTTP 410; tài liệu https://metmuseum.github.io/)
        object: /public/collection/v1/objects/{id}
        chỉ giữ isPublicDomain (Open Access của Met = CC0). Không khoá API.
    Art Institute Chicago api.artic.edu + IIIF           (is_public_domain = CC0)
    Cleveland Museum      openaccess-api.clevelandart.org (cc0)
    Smithsonian (si)      api.si.edu Open Access, khoá SMITHSONIAN_API_KEY; CHỈ CC0 + danh sách trắng đơn vị nghệ thuật
    Japan Search (jps)    jpsearch.go.jp, không khoá; tự động chỉ ColBase (cobas), ghi nguồn bắt buộc (tương thích CC BY 4.0)
    Rijksmuseum (rijks)   data.rijksmuseum.nl Linked Art, không khoá; chỉ Public Domain Mark / CC0
    (03/12: ba nguồn mới chỉ gọi khi truyền `sources=`; mặc định `search` vẫn aic+cma+met. Thiết kế
     docs/research/2026-12-03-community-sources-integration-design.md §2.3.)

Vì sao: video dài 30+ phút cần 60-100 tư liệu thật cho một chủ đề. Commons có nhiều nhưng
lẫn ảnh chụp chất lượng thấp; ba bảo tàng này có ảnh chụp chuẩn bảo tàng của tượng, phù điêu,
tranh cuộn, la bàn, lịch cổ... kèm niên đại và xuất xứ (dùng luôn làm nhãn trên màn hình).

    python hf_museum.py search "gandhara relief buddha"      # gộp 3 nguồn, chỉ CC0
    python hf_museum.py search --src si "Buddha"              # một nguồn (si | jps | rijks | met | cma | aic)
    python hf_museum.py fetch met:38123                       # -> (đường dẫn jpg, ghi công)
    plan: {"type": "museum"|"doc"|"photo", "museum": "aic:16568", ...}
"""
from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
CACHE = ROOT / "chunks_cache" / "museum"
UA = {"User-Agent": "vietneu-tts/1.0 (documentary research; non-commercial tooling)",
      "AIC-User-Agent": "vietneu-tts (educational documentaries)"}   # AIC IIIF: thiếu header này hoặc xin > 843px -> 403


def safe_url(url: str) -> str:
    """URL ảnh bảo tàng có khoảng trắng/ký tự điều khiển trong đường dẫn (Met: `.../original/30 DP130034R1_61C.jpg`)
    -> mã hoá %; giữ nguyên %XX đã có và ký tự cú pháp URL."""
    return urllib.parse.quote(str(url).strip(), safe=":/?#[]@!$&'()*+,;=%~")


def _get(url: str, tries: int = 4, raw: bool = False, headers: dict | None = None, fail_fast: bool = False):
    """`fail_fast`: 401/403/429 ném ngay (để `source_capacity.guard` ghi sổ), không chờ thử lại."""
    url = safe_url(url)
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={**UA, **(headers or {})})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    b = r.read()
            except urllib.error.URLError as e:
                ctx = _certifi_ctx() if _cert_error(e) else None
                if ctx is None:
                    raise
                # ColBase (colbase.nich.go.jp) dùng gốc SECOM ECC mà kho CA hệ thống của Python macOS thiếu: thử lại với certifi
                with urllib.request.urlopen(req, timeout=60, context=ctx) as r:
                    b = r.read()
            return b if raw else json.loads(b)
        except Exception as e:  # noqa: BLE001 -- mạng chập chờn / 429: lùi dần
            if k == tries - 1 or (fail_fast and isinstance(e, urllib.error.HTTPError) and e.code in (401, 403, 429)):
                raise
            time.sleep(2 * (k + 1) + (8 if "429" in str(e) and not fail_fast else 0))
    return None


def _cert_error(e: urllib.error.URLError) -> bool:
    import ssl  # noqa: PLC0415
    return not isinstance(e, urllib.error.HTTPError) and isinstance(getattr(e, "reason", None), ssl.SSLCertVerificationError)


def _certifi_ctx():
    try:
        import ssl  # noqa: PLC0415
        import certifi  # noqa: PLC0415
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:  # noqa: BLE001  không có certifi: giữ lỗi gốc
        return None


def _min_edge() -> int:
    try:
        from tools.long import rebalance_config as RC  # noqa: PLC0415
        return int(RC.PUBLIC_MIN_LONG_EDGE)
    except Exception:  # noqa: BLE001  chạy rời (CLI ngoài repo)
        return 1600


def _rc(name: str, default):
    try:
        from tools.long import rebalance_config as RC  # noqa: PLC0415
        return getattr(RC, name, default)
    except Exception:  # noqa: BLE001
        return default


# ---------------- The Met ----------------
# /v1/search nghỉ 2026-10-01 (thân 410 nêu replacement và https://metmuseum.github.io/).
# /v1.1/search cùng bộ lọc, trả {total, objectIDs} theo trang (limit tối đa 500, mặc định 100).
# Hồ sơ hiện vật vẫn là /v1/objects/{id}. CSV GitHub (metmuseum/openaccess) không kèm ảnh.
MET_SEARCH = "https://collectionapi.metmuseum.org/public/collection/v1.1/search"
MET_OBJECT = "https://collectionapi.metmuseum.org/public/collection/v1/objects/"


def _met_search(q: str, limit: int) -> list[dict]:
    page = min(500, max(1, limit * 3))
    ids = (_get(MET_SEARCH + "?hasImages=true&q=" + urllib.parse.quote(q) + f"&limit={page}")
           or {}).get("objectIDs") or []
    out = []
    for oid in ids[: limit * 3]:
        try:
            o = _get(f"{MET_OBJECT}{oid}")
        except Exception:  # noqa: BLE001
            continue
        if not o.get("isPublicDomain") or not o.get("primaryImage"):
            continue
        out.append({"ref": f"met:{oid}", "title": o.get("title", ""), "date": o.get("objectDate", ""),
                    "place": o.get("culture") or o.get("country") or "", "img": o.get("primaryImage"),
                    "thumb": o.get("primaryImageSmall"), "credit": f"The Met, {o.get('creditLine', '')} (CC0)",
                    "license": "CC0", "page": o.get("objectURL") or "", "w": None, "h": None,
                    "caption": f"{o.get('title', '')} {o.get('objectName', '')} {o.get('culture', '')}".strip()})
        if len(out) >= limit:
            break
        time.sleep(.05)
    return out


# ---------------- Art Institute of Chicago ----------------
def _aic_search(q: str, limit: int) -> list[dict]:
    d = _get("https://api.artic.edu/api/v1/artworks/search?q=" + urllib.parse.quote(q)
             + f"&limit={limit * 2}&fields=id,title,image_id,is_public_domain,date_display,place_of_origin,credit_line")
    out = []
    for a in (d or {}).get("data", []):
        if not a.get("is_public_domain") or not a.get("image_id"):
            continue
        base = f"https://www.artic.edu/iiif/2/{a['image_id']}/full"
        out.append({"ref": f"aic:{a['id']}", "title": a.get("title", ""), "date": a.get("date_display", ""),
                    "place": a.get("place_of_origin", ""), "img": f"{base}/1686,/0/default.jpg",
                    "thumb": f"{base}/400,/0/default.jpg", "credit": f"Art Institute of Chicago, {a.get('credit_line', '')} (CC0)",
                    "license": "CC0", "page": f"https://www.artic.edu/artworks/{a['id']}", "w": None, "h": None,
                    "caption": a.get("title", "")})
        if len(out) >= limit:
            break
    return out


# ---------------- Cleveland Museum of Art ----------------
def _cma_search(q: str, limit: int) -> list[dict]:
    d = _get("https://openaccess-api.clevelandart.org/api/artworks/?cc0=1&has_image=1&limit="
             + str(limit) + "&q=" + urllib.parse.quote(q))
    out = []
    for a in (d or {}).get("data", []):
        im = (a.get("images") or {})
        url = ((im.get("print") or {}).get("url")) or ((im.get("web") or {}).get("url"))
        if not url:
            continue
        out.append({"ref": f"cma:{a['id']}", "title": a.get("title", ""), "date": a.get("creation_date", ""),
                    "place": a.get("culture", [""])[0] if a.get("culture") else "", "img": url,
                    "thumb": (im.get("web") or {}).get("url"), "credit": "Cleveland Museum of Art, Open Access (CC0)",
                    "license": "CC0", "page": a.get("url") or "",
                    "w": _int((im.get("print") or im.get("web") or {}).get("width")),
                    "h": _int((im.get("print") or im.get("web") or {}).get("height")),
                    "caption": f"{a.get('title', '')} {a.get('type', '')}".strip()})
    return out


def _int(x) -> int | None:
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


# ---------------- Smithsonian Open Access (si) ----------------
# Chỉ CC0 và chỉ đơn vị nghệ thuật/nhân học: `media_usage:"CC0"` một mình vẫn lọt tiêu bản NMNH (thực vật, côn trùng).
SI_SEARCH = "https://api.si.edu/openaccess/api/v1.0/search"
SI_CONTENT = "https://api.si.edu/openaccess/api/v1.0/content/"
SI_UNITS = ("NMAA", "FSG", "SAAM", "CHNDM", "NMAfA", "NMAI", "NMNHANTHRO", "NAA", "HMSG")
SI_UNIT_NAME = {"NMAA": "National Museum of Asian Art", "FSG": "Freer Gallery of Art and Arthur M. Sackler Gallery",
                "SAAM": "American Art Museum", "CHNDM": "Cooper Hewitt, Smithsonian Design Museum",
                "NMAfA": "National Museum of African Art", "NMAI": "National Museum of the American Indian",
                "NMNHANTHRO": "National Museum of Natural History (Anthropology)", "NAA": "National Anthropological Archives",
                "HMSG": "Hirshhorn Museum and Sculpture Garden"}


def _si_key() -> str:
    import stock_image  # noqa: PLC0415
    key = stock_image.env_key("SMITHSONIAN_API_KEY")
    if not key:
        raise ValueError("thiếu SMITHSONIAN_API_KEY (video_tool_clone/.env)")
    return key


def _si_row(row: dict) -> dict | None:
    """Hàng Smithsonian -> ứng viên, hoặc None nếu không đạt (đơn vị, CC0, ảnh lớn, tiêu đề cấm)."""
    if row.get("unitCode") not in SI_UNITS:
        return None
    content = row.get("content") or {}
    dnr = content.get("descriptiveNonRepeating") or {}
    media = ((dnr.get("online_media") or {}).get("media") or [None])[0] or {}
    if media.get("type") != "Images" or (media.get("usage") or {}).get("access") != "CC0" or not media.get("idsId"):
        return None
    hi = next((r for r in media.get("resources") or [] if r.get("label") == "High-resolution JPEG"), None)
    w, h = _int((hi or {}).get("width")), _int((hi or {}).get("height"))
    if not hi or max(w or 0, h or 0) < _min_edge():
        return None
    title = row.get("title") or (dnr.get("title") or {}).get("content") or ""
    if re.search(_rc("SI_TITLE_REJECT", r"skull|cranium|human remains|skeleton|scalp|mummy"), title, re.I):
        return None
    free = content.get("freetext") or {}
    first = lambda k: ((free.get(k) or [{}])[0] or {}).get("content", "")  # noqa: E731
    unit = dnr.get("data_source") or SI_UNIT_NAME.get(row["unitCode"], row["unitCode"])
    inst = unit if unit.lower().startswith("smithsonian") or "smithsonian" in unit.lower() else f"Smithsonian {unit}"
    return {"ref": f"si:{row.get('id')}", "title": title, "date": first("date"), "place": first("place"),
            "img": f"https://ids.si.edu/ids/deliveryService?id={media['idsId']}&max=2600", "thumb": media.get("thumbnail"),
            "credit": f"{title} — {inst}, CC0", "license": "CC0", "page": dnr.get("record_link") or "", "w": w, "h": h,
            "institution": inst, "caption": f"{title} {first('objectType')} {first('name')}".strip()}


def _si_search(q: str, limit: int) -> list[dict]:
    query = f'({q}) AND online_media_type:"Images" AND unit_code:('  + " OR ".join(SI_UNITS) + ")"
    url = SI_SEARCH + "?" + urllib.parse.urlencode({"q": query, "rows": min(100, limit * 4), "api_key": _si_key()})
    d = _get(url, tries=2, fail_fast=True) or {}
    out = []
    for row in (d.get("response") or {}).get("rows") or []:
        c = _si_row(row)
        if c:
            out.append(c)
        if len(out) >= limit:
            break
    return out


# ---------------- Japan Search (jps): tự động chỉ ColBase ----------------
JPS_SEARCH = "https://jpsearch.go.jp/api/item/search/jps-cross"
JPS_ITEM = "https://jpsearch.go.jp/api/item/"
JPS_RIGHTS = {"ccby": ("CC BY 4.0", "ColBase, 政府標準利用規約 2.0 (tương thích CC BY 4.0)"),
              "cc0": ("CC0", "contentsRightsType = cc0"), "pdm": ("Public domain", "contentsRightsType = pdm")}
JPS_PROVIDER = {"tnm": "Tokyo National Museum", "kyohaku": "Kyoto National Museum", "narahaku": "Nara National Museum",
                "kyuhaku": "Kyushu National Museum", "tobunken": "Tokyo Research Institute for Cultural Properties",
                "nabunken": "Nara National Research Institute for Cultural Properties"}
COLBASE = "ColBase (https://colbase.nich.go.jp/)"


def _nfkc(x) -> str:
    if isinstance(x, (list, tuple)):
        x = " ".join(str(v) for v in x)
    return unicodedata.normalize("NFKC", str(x or ""))


def _first(x) -> str:
    if isinstance(x, (list, tuple)):
        return str(x[0]) if x else ""
    return str(x or "")


def _jps_row(item: dict, keyword: str | None) -> dict | None:
    c = item.get("common") or {}
    rights = c.get("contentsRightsType")
    db = c.get("database") or str(item.get("id", "")).split("-", 1)[0]
    if rights not in JPS_RIGHTS or db not in _rc("JPS_AUTO_DBS", ("cobas",)) or c.get("contentsAccess", "") != "internet":
        return None
    raw = _first(c.get("contentsUrl"))
    if not raw:
        return None
    title = _nfkc(c.get("title"))
    text = f"{title} {_nfkc(c.get('description'))}"
    if keyword and _nfkc(keyword) not in text:
        return None
    if any(bad in title for bad in _rc("JPS_TITLE_REJECT", ())):
        return None
    lic, basis = JPS_RIGHTS[rights]
    museum = JPS_PROVIDER.get(_first(c.get("provider")), "ColBase")
    shown = _nfkc(c.get("titleEn")) or title
    credit = f"{shown} — {museum}, {lic}" + (f", {COLBASE}" if db == "cobas" else "")
    return {"ref": f"jps:{item.get('id')}", "title": shown, "date": _nfkc(c.get("temporal") or ""), "place": "",
            "img": raw.replace("/slideshow_s/", "/"), "img_fallback": raw, "thumb": raw, "credit": credit, "license": lic,
            "license_basis": basis, "page": c.get("linkUrl") or f"https://jpsearch.go.jp/item/{item.get('id')}",
            "w": None, "h": None, "institution": museum, "caption": text.strip()}


def _jps_search(q: str, limit: int) -> list[dict]:
    url = JPS_SEARCH + "?" + urllib.parse.urlencode({"keyword": q, "f-rights": "com",
                                                     "f-db": ",".join(_rc("JPS_AUTO_DBS", ("cobas",))),
                                                     "size": min(100, limit * 4)})
    d = _get(url, tries=2, fail_fast=True) or {}
    time.sleep(.3)
    out = []
    for item in d.get("list") or []:
        c = _jps_row(item, q)
        if c:
            out.append(c)
        if len(out) >= limit:
            break
    return out


# ---------------- Rijksmuseum (rijks): Linked Art, chỉ PDM / CC0 ----------------
RIJKS_SEARCH = "https://data.rijksmuseum.nl/search/collection"
RIJKS_ID = "https://id.rijksmuseum.nl/"
LD = {"Accept": "application/ld+json"}
RIJKS_OK = {"publicdomain/mark/1.0": "Public Domain Mark 1.0", "publicdomain/zero/1.0": "CC0 1.0"}


def _rijks_get(url: str) -> dict:
    time.sleep(.2)
    return _get(url, tries=2, headers=LD, fail_fast=True) or {}


def _rijks_ids(field: str, q: str, n: int) -> list[str]:
    d = _rijks_get(RIJKS_SEARCH + "?" + urllib.parse.urlencode({field: q, "imageAvailable": "true"}))
    return [str(x.get("id", "")).rsplit("/", 1)[-1] for x in (d.get("orderedItems") or [])[:n] if x.get("id")]


def _rijks_search(q: str, limit: int) -> list[dict]:
    ids = _rijks_ids("description", q, limit * 2)
    if len(ids) < limit * 2:   # thiết kế §2.3: thiếu thì thêm lượt theo tiêu đề (gộp, giữ thứ tự, bỏ trùng)
        ids = list(dict.fromkeys(ids + _rijks_ids("title", q, limit * 2)))[: limit * 2]
    out = []
    for oid in ids:
        try:
            info = _info(f"rijks:{oid}")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429):
                raise
            continue
        except ValueError:
            continue
        info.pop("_record", None); info.pop("_record_url", None)
        out.append({**info, "ref": f"rijks:{oid}", "place": "", "thumb": None, "w": None, "h": None,
                    "caption": info.get("title", "")})
        if len(out) >= limit:
            break
    return out


SOURCES = {"met": _met_search, "aic": _aic_search, "cma": _cma_search, "si": _si_search, "jps": _jps_search,
           "rijks": _rijks_search}


def search(q: str, limit: int = 8, sources=("aic", "cma", "met"), strict: bool = False) -> list[dict]:
    """Gộp các nguồn. Mặc định nuốt lỗi từng nguồn (in ra); `strict=True` ném lỗi nguồn cho `source_capacity.guard`."""
    out = []
    for s in sources:
        try:
            out += SOURCES[s](q, limit)
        except Exception as e:  # noqa: BLE001 -- một nguồn hỏng không làm hỏng cả lượt tìm
            if strict:
                raise
            import hf_evidence  # noqa: PLC0415
            print(f"  ({s} lỗi: {hf_evidence.scrub(str(e))[:80]})", file=sys.stderr)
    return out


def _info(ref: str) -> dict:
    """Hồ sơ hiện vật lúc tải: kiểm LẠI giấy phép. Trả thêm license, page, institution, `_record` (JSON gốc, cho snapshot)."""
    src, _, oid = ref.partition(":")
    if src == "met":
        o = _get(f"{MET_OBJECT}{oid}")
        if not o.get("isPublicDomain"):
            raise ValueError(f"{ref}: không phải phạm vi công cộng")
        return {"img": o["primaryImage"], "title": o.get("title", ""), "date": o.get("objectDate", ""),
                "credit": f"{o.get('title', '')} — The Met, {o.get('creditLine', '')} (CC0)",
                "license": "CC0", "license_basis": "isPublicDomain = true (Met Open Access)", "page": o.get("objectURL") or "",
                "author": o.get("artistDisplayName") or "", "institution": "The Metropolitan Museum of Art",
                "_record": o, "_record_url": f"{MET_OBJECT}{oid}"}
    if src == "aic":
        a = _get(f"https://api.artic.edu/api/v1/artworks/{oid}?fields=id,title,image_id,is_public_domain,date_display,credit_line")["data"]
        if not a.get("is_public_domain"):
            raise ValueError(f"{ref}: không phải phạm vi công cộng")
        return {"img": f"https://www.artic.edu/iiif/2/{a['image_id']}/full/843,/0/default.jpg", "title": a.get("title", ""),
                "date": a.get("date_display", ""), "credit": f"{a.get('title', '')} — Art Institute of Chicago (CC0)",
                "license": "CC0", "license_basis": "is_public_domain = true", "page": f"https://www.artic.edu/artworks/{oid}",
                "author": "", "institution": "Art Institute of Chicago", "_record": a,
                "_record_url": f"https://api.artic.edu/api/v1/artworks/{oid}"}
    if src == "cma":
        a = _get(f"https://openaccess-api.clevelandart.org/api/artworks/{oid}")["data"]
        if (a.get("share_license_status") or "").upper() != "CC0":
            raise ValueError(f"{ref}: không phải CC0")
        im = a.get("images") or {}
        return {"img": ((im.get("print") or {}).get("url")) or im["web"]["url"], "title": a.get("title", ""),
                "date": a.get("creation_date", ""), "credit": f"{a.get('title', '')} — Cleveland Museum of Art (CC0)",
                "license": "CC0", "license_basis": "share_license_status = CC0", "page": a.get("url") or "",
                "author": "", "institution": "Cleveland Museum of Art", "_record": a,
                "_record_url": f"https://openaccess-api.clevelandart.org/api/artworks/{oid}"}
    if src == "si":
        url = f"{SI_CONTENT}{oid}?" + urllib.parse.urlencode({"api_key": _si_key()})
        row = (_get(url, tries=2, fail_fast=True) or {}).get("response") or {}
        c = _si_row(row)
        if not c:
            raise ValueError(f"{ref}: không phải CC0 ở đơn vị Smithsonian được nhận (hoặc ảnh quá nhỏ)")
        return {"img": c["img"], "title": c["title"], "date": c["date"], "credit": c["credit"], "license": "CC0 1.0",
                "license_basis": "online_media.media[0].usage.access = CC0", "page": c["page"], "author": "",
                "institution": c["institution"], "_record": row, "_record_url": url}
    if src == "jps":
        base, _, page_no = oid.partition("#")
        rec = _get(JPS_ITEM + urllib.parse.quote(base), tries=2, fail_fast=True) or {}
        if base.startswith("dignl-"):
            if not page_no.isdigit() or int(page_no) < 1:
                raise ValueError(f"{ref}: NDL cần số trang ≥ 1 (jps:dignl-<pid>#<n>)")
            c = rec.get("common") or {}
            if c.get("contentsRightsType") not in JPS_RIGHTS:
                raise ValueError(f"{ref}: quyền không mở ({c.get('contentsRightsType')})")
            man = _get(_first(c.get("iiifUrl")), tries=2, fail_fast=True) or {}
            canvases = ((man.get("sequences") or [{}])[0] or {}).get("canvases") or []
            if int(page_no) > len(canvases):
                raise ValueError(f"{ref}: số trang NDL vượt quá {len(canvases)} trang")
            canvas = canvases[int(page_no) - 1]
            svc = canvas["images"][0]["resource"]["service"]["@id"]
            lic, basis = JPS_RIGHTS[c["contentsRightsType"]]
            title = _nfkc(c.get("titleEn")) or _nfkc(c.get("title"))
            return {"img": svc + "/full/1920,/0/default.jpg", "title": title, "date": "",
                    "credit": f"{title} (tr. {page_no}) — National Diet Library, {lic}", "license": lic,
                    "license_basis": basis, "page": c.get("linkUrl") or "", "author": "",
                    "institution": "National Diet Library", "_record": rec, "_record_url": JPS_ITEM + base}
        c = _jps_row({**rec, "id": rec.get("id") or base}, None)
        if not c:
            raise ValueError(f"{ref}: không đạt quyền/CSDL tự động (cần ColBase, pdm|cc0|ccby)")
        return {"img": c["img"], "img_fallback": c["img_fallback"], "title": c["title"], "date": c["date"],
                "credit": c["credit"], "license": c["license"], "license_basis": c["license_basis"], "page": c["page"],
                "author": "", "institution": c["institution"], "_record": rec, "_record_url": JPS_ITEM + base}
    if src == "rijks":
        obj = _rijks_get(RIJKS_ID + oid)
        names = [x for x in obj.get("identified_by") or [] if x.get("type") == "Name"]
        title = (names[0].get("content") if names else "") or ""
        span = ((obj.get("produced_by") or {}).get("timespan") or {})
        date = ((span.get("identified_by") or [{}])[0] or {}).get("content", "")
        shows = (obj.get("shows") or [{}])[0].get("id")
        if not shows:
            raise ValueError(f"{ref}: không có VisualItem")
        vis = _rijks_get(shows)
        lic_ids = [str(k.get("id", "")) for s in vis.get("subject_to") or [] for k in s.get("classified_as") or []]
        lic = next((name for key, name in RIJKS_OK.items() if any(key in i for i in lic_ids)), None)
        if not lic:
            raise ValueError(f"{ref}: không phải Public Domain / CC0")
        dig = (vis.get("digitally_shown_by") or [{}])[0].get("id")
        if not dig:
            raise ValueError(f"{ref}: không có ảnh số")
        img = ((_rijks_get(dig).get("access_point") or [{}])[0] or {}).get("id")
        if not img:
            raise ValueError(f"{ref}: không có access_point")
        return {"img": img, "title": title, "date": date, "credit": f"{title} — Rijksmuseum, Public domain", "license": lic,
                "license_basis": "VisualItem.subject_to = " + ", ".join(i for i in lic_ids if "publicdomain" in i),
                "page": RIJKS_ID + oid, "author": "", "institution": "Rijksmuseum",
                "_record": {"object": obj, "visual": vis}, "_record_url": RIJKS_ID + oid}
    raise ValueError(f"nguồn lạ: {ref}")


_FAMILIES = {"jps": ("cc0", "pd", "pdm", "by")}   # ColBase: ghi nguồn (tương thích CC BY); còn lại chỉ CC0 / PD


def licence_ok(ref: str, name: str) -> bool:
    """Cùng danh sách cho phép như lúc tải mới (dùng lại cho cache): nguồn bảo tàng chỉ CC0/PD, Japan Search thêm CC BY."""
    import hf_evidence  # noqa: PLC0415
    try:
        fam = hf_evidence.licence(name)["family"]
    except ValueError:
        return False
    return fam in _FAMILIES.get(ref.split(":", 1)[0], ("cc0", "pd", "pdm"))


SOURCE_KEY = {"met": "met", "aic": "aic", "cma": "cma", "si": "smithsonian", "jps": "japansearch", "rijks": "rijksmuseum"}


def _evidence(ref: str, info: dict, record: dict | None, record_url: str, raw: bytes, dst: Path, credit: str) -> dict | None:
    """Khối evidence cho sidecar; lỗi (giấy phép lạ...) -> None + cảnh báo, KHÔNG chặn tải (giấy phép đã kiểm ở _info)."""
    import hf_evidence as E  # noqa: PLC0415
    try:
        lic = E.licence(info.get("license") or "CC0", basis=info.get("license_basis", ""))
        snap = E.snapshot(record or {}, kind="api_record", url=record_url)
        return E.record(source=SOURCE_KEY.get(ref.split(":", 1)[0], ref.split(":", 1)[0]), asset_id=ref,
                        page_url=info.get("page") or "", licence=lic, snapshot=snap, source_url=info.get("img") or "",
                        source_bytes=raw, local=dst, credit=credit, title=info.get("title", ""),
                        author=info.get("author", ""), institution=info.get("institution", ""), modifications=("resize",))
    except Exception as e:  # noqa: BLE001
        print(f"  (evidence {ref}: {E.scrub(str(e))[:80]})", file=sys.stderr)
        return None


def fetch(ref: str):
    """Tải (có cache) ảnh CC0/PD của một hiện vật -> (jpg, Credit). Credit là str (dòng ghi công cũ) mang `.evidence`;
    cache cũ thiếu evidence -> Credit(text, None)."""
    import io  # noqa: PLC0415
    from PIL import Image  # noqa: PLC0415
    from hf_evidence import Credit  # noqa: PLC0415
    CACHE.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w]+", "_", ref)
    dst, meta = CACHE / f"{safe}.jpg", CACHE / f"{safe}.json"
    if dst.exists() and meta.exists():
        m = json.loads(meta.read_text(encoding="utf-8"))
        if not m.get("license"):
            # cache cũ (trước 03/12) không lưu giấy phép: kiểm lại hồ sơ quyền (không tải lại ảnh); không đạt -> ValueError
            info = _info(ref)
            info.pop("_record", None); info.pop("_record_url", None)
            m = {**info, **m, "license": info["license"], "license_basis": info.get("license_basis", "")}
            meta.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
        if not licence_ok(ref, m["license"]):
            raise ValueError(f"{ref}: giấy phép trong cache {m['license']!r} không còn hợp lệ")
        return dst, Credit(m["credit"], m.get("evidence"))
    info = _info(ref)
    record, record_url = info.pop("_record", None), info.pop("_record_url", "")
    try:
        raw = _get(info["img"], raw=True)
    except urllib.error.HTTPError:
        if not info.get("img_fallback") or info["img_fallback"] == info["img"]:
            raise
        info["img"] = info["img_fallback"]          # ColBase: bản gốc hỏng -> lùi về ảnh slideshow
        raw = _get(info["img"], raw=True)
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    if max(im.size) > 2600:
        im.thumbnail((2600, 2600))
    im.save(dst, quality=90)
    ev = _evidence(ref, info, record, record_url, raw, dst, info["credit"])
    meta.write_text(json.dumps({**info, **({"evidence": ev} if ev else {})}, ensure_ascii=False), encoding="utf-8")
    return dst, Credit(info["credit"], ev)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "search":
        args = sys.argv[2:]
        srcs = ("aic", "cma", "met")
        if args[:1] == ["--src"] and len(args) >= 3:
            srcs, args = tuple(args[1].split(",")), args[2:]
        for c in search(" ".join(args), sources=srcs):
            print(f"{c['ref']:12s} {str(c.get('date', ''))[:22]:22s} {str(c.get('place', ''))[:18]:18s} {c['title'][:70]}")
    elif len(sys.argv) >= 3 and sys.argv[1] == "fetch":
        print(fetch(sys.argv[2]))

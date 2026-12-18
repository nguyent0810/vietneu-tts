"""Bằng chứng giấy phép có cấu trúc cho asset cộng đồng (thiết kế 03/12, `docs/research/2026-12-03-community-sources-
integration-design.md` §2.2, §4).

Mỗi fetcher (hf_museum, hf_commons, hf_openverse, hf_extmedia; PR 2 thêm stock/pdvideo) ghi một khối `evidence` vào sidecar
`.json` sẵn có cạnh asset. Chuỗi `credit` cũ giữ nguyên; `Credit` là `str` mang thêm `.evidence` để mọi chỗ cũ vẫn chạy.

Snapshot (bản ghi API gốc, trang giấy phép) lưu theo nội dung ở `chunks_cache/licence_snapshots/<sha256>.<ext>` (ngoài
`beat_assets`: hf_cleanup không dọn). Mọi URL/lỗi ghi ra đĩa hoặc in phải qua `scrub` (không lộ khoá API). Chỉ stdlib.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCHEMA = 1
SNAP_DIR = ROOT / "chunks_cache" / "licence_snapshots"      # ngoài beat_assets: hf_cleanup không dọn
TRACKED = ROOT / "library" / "licences"                     # <provider>.md: bản chép điều khoản có ngày, có URL


class Credit(str):
    """Chuỗi ghi công cũ + bằng chứng có cấu trúc. Dùng như str ở mọi chỗ cũ (json.dumps, ==, split...)."""
    evidence: dict | None

    def __new__(cls, text: str, evidence: dict | None = None):
        obj = super().__new__(cls, text or "")
        obj.evidence = evidence
        return obj


_SECRET = re.compile(r"((?:api_key|apikey|wskey|key|token|access_token)=)[^&\s\"'#]+", re.I)
_BEARER = re.compile(r"(Bearer\s+)[A-Za-z0-9._~+/=-]+", re.I)


def scrub(text) -> str:
    """`api_key=…`, `wskey=…`, `key=…`, `token=…`, `Bearer …` -> `***`. Dùng cho MỌI url/lỗi ghi ra đĩa hoặc in."""
    return _BEARER.sub(r"\1***", _SECRET.sub(r"\1***", str(text or "")))


_LIC_URL = {
    "cc0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "pdm": "https://creativecommons.org/publicdomain/mark/1.0/",
}
_PLATFORM = {"pexels license": "https://www.pexels.com/license/",
             "pixabay content license": "https://pixabay.com/service/license-summary/",
             "coverr license": "https://coverr.co/license"}


def licence(name: str, url: str = "", basis: str = "") -> dict:
    """Chuẩn hoá giấy phép -> {name, url, family, attribution_required, basis}. Tên lạ, NC, ND -> ValueError."""
    raw = " ".join(str(name or "").split())
    low = raw.lower()
    if not low:
        raise ValueError("giấy phép rỗng")
    if re.search(r"\bnc\b|non-?commercial|\bnd\b|no-?deriv", low):
        raise ValueError(f"giấy phép {raw!r} không dùng được (NC/ND)")
    m = re.match(r"^cc[ -]?by(-sa)?(?:[ -]?(\d\.\d))?(?:[ -](?:international|unported|generic|migrated|[a-z]{2,4}))*$", low)
    # "CC BY-SA 3.0 igo/de", "CC BY-SA 3.0 Unported", "CC BY 4.0 International", "CC-BY-SA-3.0-migrated"
    if low in _PLATFORM:
        fam, url = "platform", url or _PLATFORM[low]
    elif re.match(r"^(cc0|cc-0|cc zero)( 1\.0)?$", low) or "publicdomain/zero" in low:
        fam, url = "cc0", url or _LIC_URL["cc0"]
    elif low in ("public domain mark", "pdm", "public domain mark 1.0") or "publicdomain/mark" in low:
        fam, url = "pdm", url or _LIC_URL["pdm"]
    elif low.startswith(("public domain", "pd-", "pd ")) or low in ("pd", "no restrictions"):
        fam, url = "pd", url or _LIC_URL["pdm"]
    elif m:
        fam = "by-sa" if m.group(1) else "by"
        ver = m.group(2) or "4.0"
        url = url or f"https://creativecommons.org/licenses/{fam}/{ver}/"
    elif "rightsstatements.org/vocab/noc-us" in low or low in ("no copyright - united states", "noc-us"):
        # rightsstatements.org NoC-US (DPLA, 04/12): không còn bản quyền tại Mỹ -> họ "pd", không bắt buộc ghi công
        fam, url = "pd", url or "http://rightsstatements.org/vocab/NoC-US/1.0/"
    elif low.startswith("attribution"):
        fam = "by-sa" if re.search(r"share-?alike", low) else "by"
        url = url or f"https://creativecommons.org/licenses/{fam}/4.0/"
    elif "colbase" in low:
        fam, url = "by", url or "https://creativecommons.org/licenses/by/4.0/"
    else:
        raise ValueError(f"giấy phép lạ {raw!r}")
    return {"name": raw, "url": url, "family": fam, "attribution_required": fam in ("by", "by-sa"), "basis": basis}


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def snapshot(payload, *, kind: str, url: str = "", ext: str = "json") -> dict:
    """Ghi `SNAP_DIR/<sha256>.<ext>` (trùng nội dung thì không ghi lại) -> {kind, sha256, path, url(đã scrub)}."""
    if isinstance(payload, (dict, list)):
        data = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    elif isinstance(payload, str):
        data = payload.encode("utf-8")
    else:
        data = bytes(payload or b"")
    data = scrub(data.decode("utf-8", "replace")).encode("utf-8") if kind == "api_record" else data
    sha = _sha256(data)
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    p = SNAP_DIR / f"{sha}.{ext}"
    if not p.exists():
        p.write_bytes(data)
    return {"kind": kind, "sha256": sha, "path": _rel(p), "url": scrub(url)}


def tracked_licence(provider: str) -> dict:
    """Snapshot kind="tracked_copy" từ `library/licences/<provider>.md` (khi trang giấy phép không tải được)."""
    p = TRACKED / f"{provider}.md"
    if not p.is_file():
        raise ValueError(f"thiếu bản chép giấy phép {p}")
    url = next((m.group(0) for m in re.finditer(r"https?://\S+", p.read_text(encoding="utf-8"))), "")
    return snapshot(p.read_bytes(), kind="tracked_copy", url=url.rstrip(").,"), ext="md")


def record(*, source: str, asset_id: str, page_url: str, licence: dict, snapshot: dict, source_url: str,
           source_bytes: bytes | None, local: Path, credit: str, title: str = "", author: str = "",
           institution: str = "", cut: dict | None = None, modifications: tuple[str, ...] = (),
           flags: dict | None = None, now: datetime | None = None) -> dict:
    """Khối `evidence` (schema mục 4). `source_bytes=None` (đọc HTTP range) -> chỉ có `local_sha256`."""
    now = now or datetime.now(timezone.utc)
    local = Path(local)
    file = {"source_url": scrub(source_url), "source_sha256": _sha256(source_bytes) if source_bytes is not None else None,
            "bytes": len(source_bytes) if source_bytes is not None else None, "w": None, "h": None,
            "local": _rel(local), "local_sha256": _sha256(local.read_bytes()) if local.is_file() else None}
    try:
        from PIL import Image  # noqa: PLC0415
        with Image.open(local) as im:
            file["w"], file["h"] = im.size
    except Exception:  # noqa: BLE001  video/không đọc được: bỏ cỡ
        pass
    return {"schema": SCHEMA, "source": source, "asset_id": asset_id, "page_url": page_url, "title": title,
            "author": author, "institution": institution, "licence": licence, "snapshot": snapshot,
            "downloaded_utc": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "file": file, "cut": cut,
            "modifications": list(modifications), "flags": dict(flags or {}), "credit": str(credit)}


def validate(ev: dict) -> list[str]:
    """[] = hợp lệ; còn lại là danh sách lỗi."""
    errs = []
    if not isinstance(ev, dict):
        return ["evidence không phải dict"]
    for k in ("source", "asset_id", "page_url", "downloaded_utc", "credit"):
        if not ev.get(k):
            errs.append(f"thiếu {k}")
    lic = ev.get("licence") or {}
    for k in ("name", "family"):
        if not lic.get(k):
            errs.append(f"thiếu licence.{k}")
    if lic.get("family") in ("by", "by-sa", "cc0", "pdm", "platform") and not lic.get("url"):
        errs.append("thiếu licence.url")
    snap = ev.get("snapshot") or {}
    if not snap.get("sha256") or not snap.get("kind"):
        errs.append("thiếu snapshot.sha256/kind")
    f = ev.get("file") or {}
    if not f.get("source_url"):
        errs.append("thiếu file.source_url")
    if not f.get("source_sha256") and not f.get("local_sha256"):
        errs.append("thiếu file.source_sha256 (hoặc local_sha256 khi đọc HTTP range)")
    if "modifications" not in ev:
        errs.append("thiếu modifications")
    return errs


_SOURCE_NAME = {"smithsonian": "Smithsonian", "japansearch": "ColBase / Japan Search", "rijksmuseum": "Rijksmuseum",
                "met": "The Met", "cma": "Cleveland Museum of Art", "aic": "Art Institute of Chicago",
                "commons": "Wikimedia Commons", "openverse": "Openverse", "wellcome": "Wellcome Collection",
                "europeana": "Europeana", "artic": "Art Institute of Chicago", "pexels": "Pexels", "pixabay": "Pixabay",
                "coverr": "Coverr", "pdvideo": "Phim tư liệu", "dpla": "Digital Public Library of America",
                "nasa": "NASA Image and Video Library", "loc": "Library of Congress", "archive": "Internet Archive"}
_MOD_VI = {"resize": "thu nhỏ", "cut": "cắt đoạn", "speed": "chỉnh tốc độ", "crop": "cắt khung", "scale": "đổi cỡ",
           "audio_removed": "bỏ tiếng", "upscale_2x_realesrgan": "phóng to",
           "color": "chỉnh màu", "grain": "thêm hạt phim", "soften": "làm mềm"}   # hf_tone (look 04/12)
UPSCALE_EDIT = "upscale_2x_realesrgan"   # hf_upscale: phóng to 2× bằng Real-ESRGAN (04/12)


def _name(ev: dict) -> str:
    return _SOURCE_NAME.get(ev.get("source", ""), ev.get("source", "") or "Nguồn")


def _cut(s: str, n: int) -> str:
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def description_lines(evs: list[dict], compact: bool = False, ids: bool = True, tight: bool = False) -> list[str]:
    """Dòng ghi công cho mô tả video (bảng mục 2.9). Thứ tự: theo nguồn (A–Z) rồi theo `line`.
    `ids=False` (chỉ khi bản gọn vẫn > 5000 byte): bỏ danh sách mã ảnh/clip nền tảng (Pexels/Pixabay không bắt buộc
    ghi công); mã đầy đủ vẫn nằm trong `<id>.render.json`.
    `tight=True` (bậc cuối, Long ~2 giờ nhiều ảnh CC, 14/12): CC BY/BY-SA còn `tác giả (giấy phép): trang`, link giấy
    phép và câu chia sẻ tương tự gom một lần ở cuối; nền tảng chỉ ghi số tư liệu."""
    evs = sorted(evs, key=lambda e: (_name(e).lower(), int(e.get("line") or 0)))
    out: list[str] = []
    grouped: dict[tuple[str, str, str], list[dict]] = {}
    legend: dict[tuple[str, str], None] = {}
    noauth: dict[tuple[str, str], list[str]] = {}
    sa_mod = False
    for ev in evs:
        lic = ev.get("licence") or {}
        fam, lname, lurl = lic.get("family", ""), lic.get("name", ""), lic.get("url", "")
        page = ev.get("page_url", "")
        if tight and fam in ("by", "by-sa"):
            who = _cut(ev.get("author"), 30)
            mods = list(ev.get("modifications") or [])
            if fam == "by":
                mods = [m for m in mods if m != "resize"]
            if lurl:
                legend[(lname, lurl)] = None
            # CC 2.x/3.0 bắt buộc giữ tên tác phẩm nếu có (CC 4.0 thì không): giữ bản rút gọn.
            old = "4.0" not in lname and "/4.0" not in lurl
            title = _cut(ev.get("title"), 25) if old and ev.get("title") else ""
            if not who and not mods and not title and page:   # tư liệu bảo tàng không tác giả: một nhãn, link đủ từng tác phẩm
                noauth.setdefault((_name(ev), lname), []).append(page)
                continue
            line = f"• {who or _name(ev)}{' «' + title + '»' if title else ''} ({lname}): {page}"
            if mods:
                line += " — đã chỉnh"
                sa_mod = sa_mod or fam == "by-sa"
            out.append(line)
            continue
        if fam in ("by", "by-sa"):
            title = _cut(ev.get("title"), 30 if compact else 60)
            author = _cut(ev.get("author"), 40)
            line = f"• {_name(ev)} — {title}{' / ' + author if author else ''} ({lname}, {lurl}): {page}"
            mods = [m for m in ev.get("modifications") or [] if m != "resize"] if fam == "by" else list(ev.get("modifications") or [])
            if mods and fam == "by-sa":
                line += f" — đã {', '.join(_MOD_VI.get(m, m) for m in mods)}; phần đã chỉnh phát hành theo {lname}"
            elif mods and UPSCALE_EDIT in mods:   # BY + phóng to AI: nói rõ bản đã chỉnh (04/12)
                line += " — đã phóng to" + (", chỉnh sửa" if len(mods) > 1 else "")
            elif mods:
                line += " — đã chỉnh sửa"
            out.append(line)
        elif ev.get("source") == "pdvideo" or (ev.get("cut") and fam in ("cc0", "pdm", "pd")):
            author = _cut(ev.get("author"), 40)
            out.append(f"• {_name(ev)} — «{_cut(ev.get('title'), 60)}»{' / ' + author if author else ''} ({lname}): {page}")
        elif compact or tight:
            grouped.setdefault((_name(ev), lname, fam), []).append(ev)
        elif fam == "platform":
            out.append(f"• {_name(ev)} — {_cut(ev.get('author'), 40) or 'không rõ tác giả'} ({lname}): {page}")
        else:
            out.append(f"• {_name(ev)} — {_cut(ev.get('title'), 60)} ({lname}): {page}")
    for (name, lname, fam), items in grouped.items():
        if fam == "platform":
            authors = list(dict.fromkeys(_cut(e.get("author"), 40) for e in items if e.get("author")))
            more = len(authors) - 12
            # mỗi asset vẫn nhận diện được (review 03/12): mã clip/ảnh trên trang nhà cung cấp, ngắn hơn URL
            codes = list(dict.fromkeys(str(e.get("asset_id") or "").split(":", 1)[-1] for e in items if e.get("asset_id")))
            if tight or (not authors and not (codes and ids)):
                out.append(f"• {name} ({lname}): {len(items)} tư liệu")
            else:
                out.append(f"• {name} ({lname}): {', '.join(authors[:12])}" + (f" và {more} tác giả khác" if more > 0 else "")
                           + (f" — mã: {', '.join(codes)}" if codes and ids else ""))
        else:
            out.append(f"• {name} ({lname}): {len(items)} tư liệu")
    for (name, lname), pages in noauth.items():
        out.append(f"• {name} ({lname}): " + ", ".join(dict.fromkeys(pages)))
    tail = []
    if legend:
        tail.append("Giấy phép: " + "; ".join(f"{k} {v}" for k, v in legend))
    if sa_mod:
        tail.append("Tư liệu CC BY-SA đã chỉnh, phần chỉnh phát hành theo cùng giấy phép.")
    if tail:
        out.append(". ".join(t.rstrip(".") for t in tail) + ".")
    return out

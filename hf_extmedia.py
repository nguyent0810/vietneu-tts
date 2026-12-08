"""Ảnh tư liệu NGOÀI Commons/Openverse cho BUD/FS: Wellcome Collection, Art Institute of Chicago, Europeana.

Port motion/long/media_search.py của Youtube_Creator_V2 (04/10/2026) — chỉ nguồn đã kiểm giấy phép dùng thương mại
(kênh bật kiếm tiền): PDM / CC0 / CC BY / CC BY-SA. Không NC/ND.
- wellcome  : tranh/ảnh Ấn Độ, Trung Hoa thế kỷ 18-19 (nghệ nhân, lễ hội, y học cổ) — IIIF.
- artic     : Art Institute of Chicago, tác phẩm phạm vi công cộng (CC0) — tượng Phật, tranh Á Đông — IIIF.
- europeana : bảo tàng/lưu trữ châu Âu (Tropenmuseum, KITLV...) — ảnh Đông Dương đầu thế kỷ 20. Khoá miễn phí
              EUROPEANA_KEY trong video_tool_clone/.env (stock_image.env_key; không có thì khoá demo api2demo).
- dpla      : Digital Public Library of America (PO 04/12), khoá DPLA_KEY. Luôn lọc rightsCategory "Unlimited Re-Use" VÀ
              danh sách trắng URL quyền (rebalance_config.DPLA_RIGHTS: PDM, CC0, CC BY, CC BY-SA, NoC-US); loại nội dung
              chiến tranh/quân sự (ARCHIVE_REJECT_TERMS). Ảnh `object` thường là thumbnail -> lúc tải thử IIIF/bản lớn
              trước, giữ bản lớn nhất. Khoá không bao giờ vào chỉ mục, sidecar, bằng chứng hay tên cache.

    python hf_extmedia.py search "pagoda tonkin"            # in ứng viên (ref, giấy phép, tiêu đề)
    media trong plan: {"kind": "ext", "ref": "europeana:/2048128/618564", "tagged": true}

Ảnh tải về: chunks_cache/extmedia/<src>_<id>.jpg + .json {credit, license, page}. Giữ file .json (bằng chứng giấy phép).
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

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "chunks_cache" / "extmedia"
UA = {"User-Agent": "vietneu-tts/1.0 (educational documentaries; Buddhism & feng shui channels)",
      # AIC chặn IIIF (403) nếu thiếu header riêng của họ -- đây là lý do hf_museum "aic:" tải hỏng từ trước 04/10/2026
      "AIC-User-Agent": "vietneu-tts (educational documentaries)"}
SRC_NAME = {"wellcome": "Wellcome Collection", "artic": "Art Institute of Chicago", "europeana": "Europeana",
            "dpla": "Digital Public Library of America"}
SOURCES = ("wellcome", "artic", "europeana")      # mặc định của search() (giữ như cũ); dpla gọi riêng qua srcs=("dpla",)


# Tải ảnh DPLA: tường lửa ids.si.edu từ chối UA có dấu "&" ("Request Rejected", HTML 200) -> UA riêng, không ký tự lạ.
DPLA_UA = {"User-Agent": "vietneu-tts/1.0 (educational documentaries)"}


def _get(url: str, tries: int = 4, headers: dict | None = None) -> bytes:
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers or UA), timeout=90) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001 -- 429/5xx: lùi dần
            if k == tries - 1:
                raise
            time.sleep(3 * (k + 1) + (6 if "429" in str(e) else 0))
    raise RuntimeError("unreachable")


def _provider_denied(*texts) -> bool:
    """Nhà cung cấp bị chặn mọi nơi (rebalance_config.PROVIDER_DENY: Science Museum Group, PO 04/12)."""
    from tools.long import rebalance_config as RC  # noqa: PLC0415
    return RC.provider_denied(*texts)


def _eu_key() -> str:
    """Khoá Europeana: `EUROPEANA_KEY` trong video_tool_clone/.env (hoặc biến môi trường), không có thì khoá demo."""
    import stock_image  # noqa: PLC0415
    return stock_image.env_key("EUROPEANA_KEY") or "api2demo"


def _json(url: str, **params) -> dict:
    return json.loads(_get(url + ("?" + urllib.parse.urlencode(params) if params else "")))


def _wellcome(i: dict) -> dict | None:
    loc = (i.get("locations") or [{}])[0]
    lab = {"cc-0": "CC0", "pdm": "Public domain", "cc-by": "CC BY 4.0"}.get((loc.get("license") or {}).get("id", ""))
    if not lab or not loc.get("url"):
        return None
    base = loc["url"].rsplit("/info.json", 1)[0]
    src = i.get("source") or {}
    return {"ref": f"wellcome:{i['id']}", "title": src.get("title", ""), "license": lab, "artist": "Wellcome Collection",
            "thumb": base + "/full/300,/0/default.jpg", "full": base + "/full/1920,/0/default.jpg",
            "page": f"https://wellcomecollection.org/works/{src.get('id', '')}"}


def _artic(i: dict) -> dict | None:
    if not i.get("is_public_domain") or not i.get("image_id"):
        return None
    base = f"https://www.artic.edu/iiif/2/{i['image_id']}"
    return {"ref": f"artic:{i['id']}", "title": i.get("title", ""), "license": "CC0",
            "artist": (i.get("artist_display") or "").split("\n")[0][:80], "thumb": base + "/full/300,/0/default.jpg",
            "full": base + "/full/843,/0/default.jpg",   # IIIF công khai của AIC tối đa 843px (1686 -> 403)
            "page": f"https://www.artic.edu/artworks/{i['id']}"}


def _eu_license(rights: str) -> str | None:
    if "publicdomain/mark" in rights:
        return "Public domain"
    if "publicdomain/zero" in rights:
        return "CC0"
    m = re.search(r"licenses/(by(?:-sa)?)/(\d\.\d)", rights)
    return f"CC {m.group(1).upper()} {m.group(2)}" if m else None


def _europeana(i: dict) -> dict | None:
    lab = _eu_license((i.get("rights") or [""])[0])
    full = (i.get("edmIsShownBy") or [None])[0]
    if not lab or not full:
        return None
    if _provider_denied(*(i.get("dataProvider") or []), *(i.get("provider") or []), *(i.get("dcCreator") or [])):
        return None
    prov = ((i.get("dataProvider") or [""])[0])[:40]
    return {"ref": f"europeana:{i['id']}", "title": (i.get("title") or [""])[0], "license": lab,
            "artist": ((i.get("dcCreator") or [""])[0])[:80] or prov, "thumb": (i.get("edmPreview") or [full])[0],
            "full": full, "page": i.get("guid") or "", "provider": prov}


def _dpla_key() -> str:
    import stock_image  # noqa: PLC0415
    k = stock_image.env_key("DPLA_KEY")
    if not k:
        raise RuntimeError("thiếu DPLA_KEY trong video_tool_clone/.env")
    return k


def dpla_rights(url) -> str | None:
    """URL quyền DPLA -> nhãn giấy phép nếu nằm trong danh sách trắng `DPLA_RIGHTS` (so tiền tố, bỏ scheme); khác -> None.
    CC BY/BY-SA giữ phiên bản ("CC BY 4.0"); NC/ND không bao giờ khớp tiền tố."""
    from tools.long import rebalance_config as RC  # noqa: PLC0415
    u = re.sub(r"^https?://", "", str(url or "").strip().lower())
    if not u:
        return None
    for pre, lab in RC.DPLA_RIGHTS.items():
        if u.startswith(pre):
            ver = re.match(r"(\d\.\d)", u[len(pre):])
            return f"{lab} {ver.group(1)}" if ver and lab.startswith("CC BY") else lab
    return None


def archive_rejected(text: str) -> bool:
    """Nội dung chiến tranh/quân sự (rebalance_config.ARCHIVE_REJECT_TERMS, so nguyên từ) -> True."""
    from tools.long import rebalance_config as RC  # noqa: PLC0415
    return bool(re.search(r"(?<!\w)(?:" + "|".join(RC.ARCHIVE_REJECT_TERMS) + r")(?!\w)", str(text or ""), re.I))


def _flat(v) -> list[str]:
    out = []
    for x in v if isinstance(v, list) else [v]:
        if isinstance(x, dict):
            x = x.get("name") or x.get("displayDate") or ""
        if x:
            out.append(str(x))
    return out


def _dpla(i: dict) -> dict | None:
    """Một doc DPLA -> ứng viên chuẩn; quyền ngoài danh sách trắng, không có ảnh, nội dung chiến tranh -> None."""
    if str(i.get("rightsCategory") or "") != "Unlimited Re-Use":
        return None
    rights_all = i.get("rights")
    rights_all = [x for x in (rights_all if isinstance(rights_all, list) else [rights_all]) if x]
    rights = rights_all[0] if rights_all else None
    # nhiều mục quyền: MỌI mục phải nằm trong danh sách trắng (một mục InC/NC là loại)
    lab = dpla_rights(rights) if rights_all and all(dpla_rights(x) for x in rights_all) else None
    obj = i.get("object") or i.get("isShownBy")
    obj = obj[0] if isinstance(obj, list) and obj else obj
    if not lab or not obj or not i.get("id"):
        return None
    sr = i.get("sourceResource") or {}
    types = {t.lower() for t in _flat(sr.get("type"))}
    if types and "image" not in types:   # thẻ nhập tịch, vận đơn... (type "text") khớp chữ "Mandala"/"Lotus": không phải ảnh
        return None
    title = " ".join(_flat(sr.get("title"))[:1])
    subj = "; ".join(_flat(sr.get("subject"))[:12])
    desc = " ".join(_flat(sr.get("description")))[:400]
    prov = str((i.get("provider") or {}).get("name") or "")
    dprov = str((i.get("dataProvider") or {}).get("name") or "") if isinstance(i.get("dataProvider"), dict) else \
        " ".join(_flat(i.get("dataProvider")))
    if archive_rejected(" ".join((title, subj, desc, prov, dprov))) or _provider_denied(prov, dprov):
        return None
    shown_by = i.get("isShownBy")
    shown_by = shown_by[0] if isinstance(shown_by, list) and shown_by else shown_by
    return {"ref": f"dpla:{i['id']}", "title": title, "license": lab, "license_url": str(rights),
            "artist": (" ".join(_flat(sr.get("creator"))[:1]) or dprov)[:80], "thumb": str(obj), "full": str(obj),
            "shown_by": str(shown_by or ""), "iiif": str(i.get("iiifManifest") or ""),
            "page": str(i.get("isShownAt") or f"https://dp.la/item/{i['id']}"), "provider": dprov[:60],
            "hub": prov[:60], "caption": f"{title} {subj} {desc[:200]}".strip()}


def search(q: str, srcs: tuple[str, ...] = SOURCES, limit: int = 15,
           strict: bool = False) -> list[dict]:
    """Gộp các kho. Mặc định nuốt lỗi từng kho (in ra); `strict=True` ném lỗi cho `source_capacity.guard`."""
    out = []
    for s in srcs:
        try:
            if s == "wellcome":
                d = _json("https://api.wellcomecollection.org/catalogue/v2/images", query=q, pageSize=40, **{"locations.license": "cc-0,cc-by,pdm"})
                rows = [_wellcome(i) for i in d.get("results", [])]
            elif s == "dpla":
                d = _json("https://api.dp.la/v2/items", q=q, api_key=_dpla_key(), rightsCategory="Unlimited Re-Use",
                          page_size=min(100, max(limit * 4, 20)), **{"sourceResource.type": "image"})
                rows = [_dpla(i) for i in d.get("docs", [])]
            elif s == "artic":
                d = _json("https://api.artic.edu/api/v1/artworks/search", q=q, limit=40, fields="id,title,image_id,artist_display,is_public_domain")
                rows = [_artic(i) for i in d.get("data", [])]
            else:
                d = _json("https://api.europeana.eu/record/v2/search.json", wskey=_eu_key(), query=q,
                          reusability="open", media="true", qf="TYPE:IMAGE", rows=40, profile="rich")
                rows = [_europeana(i) for i in d.get("items", [])]
        except Exception as e:  # noqa: BLE001 -- một kho lỗi không chặn các kho khác
            if strict:
                raise
            import hf_evidence  # noqa: PLC0415
            print(f"{s} lỗi: {hf_evidence.scrub(str(e))}")
            continue
        got = [r for r in rows if r]
        if s == "artic":   # AIC trả danh sách mặc định khi từ khoá không khớp -> chỉ giữ kết quả có từ khoá trong tiêu đề
            keys = [w for w in q.lower().split() if len(w) > 3]
            got = [r for r in got if any(k in (r["title"] + " " + r["artist"]).lower() for k in keys)]
        got = got[:limit]
        CACHE.mkdir(parents=True, exist_ok=True)
        idx = CACHE / "index.json"
        known = json.loads(idx.read_text(encoding="utf-8")) if idx.exists() else {}
        known.update({r["ref"]: r for r in got})
        idx.write_text(json.dumps(known, ensure_ascii=False), encoding="utf-8")
        out += got
    return out


def licence_ok(name) -> bool:
    """Cùng danh sách cho phép như lúc tìm/tải mới: PD / CC0 / CC BY / CC BY-SA (không NC/ND, không tên lạ)."""
    import hf_evidence  # noqa: PLC0415
    try:
        return hf_evidence.licence(str(name or ""))["family"] in ("cc0", "pd", "pdm", "by", "by-sa")
    except ValueError:
        return False


def _lookup(ref: str, fresh: bool = False) -> dict:
    idx = CACHE / "index.json"
    known = json.loads(idx.read_text(encoding="utf-8")) if idx.exists() and not fresh else {}
    if ref in known:
        return known[ref]
    src, oid = ref.split(":", 1)
    if src == "wellcome":
        r = _wellcome(_json(f"https://api.wellcomecollection.org/catalogue/v2/images/{oid}", include="source"))
    elif src == "artic":
        r = _artic(_json(f"https://api.artic.edu/api/v1/artworks/{oid}", fields="id,title,image_id,artist_display,is_public_domain")["data"])
    elif src == "dpla":
        try:
            docs = _json(f"https://api.dp.la/v2/items/{urllib.parse.quote(oid)}", api_key=_dpla_key()).get("docs") or [{}]
        except Exception as e:  # noqa: BLE001  HTTP/mạng/thiếu khoá -> ValueError (bridge: HyperFramesError), không lộ khoá
            import hf_evidence  # noqa: PLC0415
            raise ValueError(f"{ref}: DPLA tra bản ghi lỗi ({hf_evidence.scrub(str(e))[:120]})") from None
        r = _dpla(docs[0])
    elif src == "europeana":
        rec = _json(f"https://api.europeana.eu/record/v2{oid}.json", wskey=_eu_key())["object"]
        agg = (rec.get("aggregations") or [{}])[0]
        r = _europeana({"id": oid, "rights": [((agg.get("edmRights") or {}).get("def") or [""])[0]],
                        "edmIsShownBy": [agg.get("edmIsShownBy")], "title": [(rec.get("title") or {}).get("def", [""])[0]],
                        "dataProvider": [((agg.get("edmDataProvider") or {}).get("def") or [""])[0]], "guid": agg.get("edmIsShownAt")})
    else:
        raise ValueError(f"{ref}: nguồn không hỗ trợ (wellcome|artic|europeana|dpla)")
    if not r:
        raise ValueError(f"{ref}: giấy phép không dùng được (cần PD/CC0/CC BY/CC BY-SA)")
    return r


def fetch(ref: str):
    """(đường dẫn jpg, Credit). Credit là str (dòng ghi công cũ) mang `.evidence` (cache cũ: None).
    Giấy phép không dùng được -> ValueError."""
    from PIL import Image  # noqa: PLC0415
    from hf_evidence import Credit  # noqa: PLC0415
    safe = re.sub(r"[^\w-]+", "_", ref)
    CACHE.mkdir(parents=True, exist_ok=True)
    dst, meta = CACHE / f"{safe}.jpg", CACHE / f"{safe}.json"
    if dst.exists() and meta.exists():
        m = json.loads(meta.read_text(encoding="utf-8"))
        if not m.get("license"):   # cache thiếu giấy phép: hỏi lại bản ghi quyền ở nguồn (bỏ chỉ mục), không tải lại ảnh
            m["license"] = _lookup(ref, fresh=True)["license"]   # giấy phép không dùng được -> ValueError trong _lookup
            if licence_ok(m["license"]):
                meta.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
        if not licence_ok(m["license"]):
            raise ValueError(f"{ref}: giấy phép trong cache '{m['license']}' không dùng được (cần PD/CC0/CC BY/CC BY-SA)")
        if not ref.startswith("wellcome:") and _provider_denied(m.get("provider"), m.get("credit")):
            raise ValueError(f"{ref}: nhà cung cấp bị chặn (PROVIDER_DENY)")
        return dst, Credit(m["credit"], m.get("evidence"))
    r = _lookup(ref)
    r["full"] = r["full"].replace("/full/1686,/", "/full/843,/")   # chỉ mục cũ: AIC tối đa 843px
    if ref.startswith("dpla:"):
        r["full"], raw, im = _dpla_largest(r)
    else:
        raw = _get(r["full"])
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
    src = ("DPLA" if ref.startswith("dpla:") else SRC_NAME[ref.split(":", 1)[0]]) + (f" ({r['provider']})" if r.get("provider") else "")
    title = re.sub(r"\s+", " ", r.get("title") or "").strip()[:80]
    credit = f"{title} — {r.get('artist') or 'không rõ tác giả'}, {r['license']}, {src}"
    ev = _evidence(ref, r, raw, dst, credit, title)
    meta.write_text(json.dumps({**r, "credit": credit, **({"evidence": ev} if ev else {})}, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return dst, Credit(credit, ev)


def _iiif_full(service: str) -> str:
    return service.rstrip("/") + "/full/!2400,2400/0/default.jpg"


def dpla_candidates(r: dict) -> list[str]:
    """URL ảnh DPLA theo thứ tự dự kiến lớn -> nhỏ: IIIF của manifest, isShownBy, `object` nâng cỡ theo mẫu nhà cung cấp
    đã biết (ContentDM getthumbnail -> IIIF, IIIF sẵn -> !2400, ids.si.edu max=2400, Islandora JPG, NYPL t=w), cuối cùng
    `object` (thumbnail)."""
    out: list[str] = []
    if r.get("iiif"):
        try:
            man = json.loads(_get(r["iiif"], tries=2, headers=DPLA_UA))
            seq = (man.get("sequences") or [{}])[0]
            img = (((seq.get("canvases") or [{}])[0].get("images") or [{}])[0].get("resource") or {})
            svc = img.get("service") or {}
            svc = svc[0] if isinstance(svc, list) and svc else svc
            if svc.get("@id") or svc.get("id"):
                out.append(_iiif_full(svc.get("@id") or svc.get("id")))
            elif img.get("@id"):
                out.append(img["@id"])
            items = man.get("items") or []   # IIIF v3
            if not out and items:
                body = ((((items[0].get("items") or [{}])[0].get("items") or [{}])[0]).get("body") or {})
                svc3 = body.get("service") or []
                svc3 = svc3[0] if isinstance(svc3, list) and svc3 else svc3
                if isinstance(svc3, dict) and (svc3.get("id") or svc3.get("@id")):
                    out.append(_iiif_full(svc3.get("id") or svc3.get("@id")))
                elif body.get("id"):
                    out.append(body["id"])
        except Exception as e:  # noqa: BLE001 -- manifest hỏng: thử các URL khác
            import hf_evidence  # noqa: PLC0415
            print(f"  (dpla manifest {r.get('ref')}: {hf_evidence.scrub(str(e))[:80]})", file=sys.stderr)
    if r.get("shown_by"):
        out.append(r["shown_by"])
    obj = str(r.get("thumb") or r.get("full") or "")
    m = re.match(r"(https?://[^/]+)/utils/getthumbnail/collection/([^/]+)/id/(\d+)", obj)
    if m:
        out.append(f"{m.group(1)}/digital/iiif/{m.group(2)}/{m.group(3)}/full/!2400,2400/0/default.jpg")
    if re.search(r"/full/[^/]+/0/default\.(jpg|png)$", obj):   # IIIF sẵn trong `object` (Duke...): xin cỡ lớn
        out.append(re.sub(r"/full/[^/]+/0/default\.(jpg|png)$", "/full/!2400,2400/0/default.jpg", obj))
    if "ids.si.edu/ids/deliveryService" in obj:
        base, _, query = obj.partition("?")
        query = "&".join(x for x in query.split("&") if x and not x.startswith("max="))
        base = re.sub(r"/\d+$", "", base)
        out.append(f"{base}?{query + '&' if query else ''}max=2400")
    if "/datastream/TN/view" in obj:   # Islandora: TN = thumbnail, JPG = bản trung bình
        out.append(obj.replace("/datastream/TN/view", "/datastream/JPG/view"))
    if "images.nypl.org" in obj and "t=" in obj:
        out.append(re.sub(r"([?&])t=\w+", r"\1t=w", obj))
    if obj:
        out.append(obj)
    return list(dict.fromkeys(u for u in out if u))


DPLA_MAX_TRIES = 3


def _dpla_largest(r: dict):
    """Tải tối đa DPLA_MAX_TRIES URL ứng viên, giữ ảnh có cạnh dài lớn nhất; đủ 2400 px thì dừng. Không tải được -> ValueError."""
    from PIL import Image  # noqa: PLC0415
    best = None
    tries = 0
    cands = dpla_candidates(r)
    for k, u in enumerate(cands):
        # tối đa DPLA_MAX_TRIES URL, nhưng `object` gốc (cuối danh sách) luôn được thử khi chưa có ảnh nào
        if tries >= DPLA_MAX_TRIES and not (best is None and k == len(cands) - 1):
            continue
        tries += 1
        try:
            raw = _get(u, tries=2, headers=DPLA_UA)
            im = Image.open(io.BytesIO(raw))
            im.load()
        except Exception:  # noqa: BLE001 -- URL này hỏng: URL kế
            continue
        if best is None or max(im.size) > max(best[2].size):
            best = (u, raw, im)
        if max(im.size) >= 2400:
            break
    if best is None:
        raise ValueError(f"{r.get('ref')}: không tải được ảnh nào")
    return best


def _evidence(ref: str, r: dict, raw: bytes, dst: Path, credit: str, title: str) -> dict | None:
    """Bằng chứng từ bản ghi chỉ mục đã có (page, license); lỗi -> None, không chặn tải."""
    import hf_evidence as E  # noqa: PLC0415
    try:
        src = ref.split(":", 1)[0]
        lic = E.licence(r["license"], url=str(r.get("license_url") or "") if src == "dpla" else "",
                        basis=f"{SRC_NAME.get(src, src)} API: {r['license']}"
                        + (f" (rightsCategory Unlimited Re-Use; {r.get('hub')} / {r.get('provider')})" if src == "dpla" else ""))
        snap = E.snapshot({k: v for k, v in r.items() if k != "credit"}, kind="api_record", url=r.get("page") or "")
        return E.record(source=src, asset_id=ref, page_url=r.get("page") or "", licence=lic, snapshot=snap,
                        source_url=r["full"], source_bytes=raw, local=dst, credit=credit, title=title,
                        author=r.get("artist") or "", institution=r.get("provider") or SRC_NAME.get(src, ""),
                        modifications=("resize",))
    except Exception as e:  # noqa: BLE001
        print(f"  (evidence {ref}: {E.scrub(str(e))[:80]})", file=sys.stderr)
        return None


if __name__ == "__main__":
    if sys.argv[1:2] == ["search"]:
        args = sys.argv[2:]
        srcs = SOURCES
        if args[:1] == ["--src"]:
            srcs, args = tuple(args[1].split(",")), args[2:]
        for c in search(" ".join(args), srcs=srcs):
            print(f"{c['ref']:<46} {c['license']:<14} {c['title'][:70]}")

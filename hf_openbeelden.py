"""Open Beelden (openbeelden.nl: Beeld en Geluid, EYE...) — phim tư liệu cho làn pdvideo (PO 04/12).

Không có API tìm: thu một lần cả feed OAI-PMH (`ListRecords`, metadataPrefix `oai_oi`, 100 bản ghi/trang, ~111 trang,
nghỉ giữa trang, làm tiếp được nhờ resumptionToken) vào chỉ mục cục bộ `chunks_cache/openbeelden/index.jsonl`, làm mới tối
đa mỗi `OPENBEELDEN_REFRESH_DAYS` ngày. Tìm = so từ khoá (tiếng Hà Lan + tiếng Anh qua `TERMS`) trên tiêu đề, chủ đề, địa
danh, mô tả, tóm tắt.

Giấy phép theo TỪNG bản ghi (`oi:license`, URL): chỉ PDM / CC0 / CC BY / CC BY-SA (NC/ND/khác -> loại). Bộ `euscreen` loại
(điều khoản phi thương mại). Nội dung chiến tranh/quân sự/bạo lực thuộc địa loại (rebalance_config.ARCHIVE_REJECT_TERMS).
Bản ghi bị loại vẫn nằm trong chỉ mục với `ok: false` + `reason` (để đếm phân bố giấy phép), không bao giờ được trả khi tìm.

Cắt đoạn đi qua `hf_pdvideo.fetch("ob:<số>", start, dur)` (ffmpeg đọc HTTP range, ≤ 10 s ở đạo diễn).

    python hf_openbeelden.py harvest [--pages 3]       # thu (làm tiếp nếu đang dở)
    python hf_openbeelden.py search "Java"             # ứng viên đạt
    python hf_openbeelden.py stats                     # phân bố giấy phép / bộ / lý do loại
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "chunks_cache" / "openbeelden"
FEED = "https://www.openbeelden.nl/feeds/oai/"
SITE = "https://www.openbeelden.nl"
PAGE_SLEEP_S = 1.5
NS = {"oai": "http://www.openarchives.org/OAI/2.0/", "oi": "http://www.openbeelden.nl/oai/"}
GET = None      # test: callable(url) -> bytes (thay mạng)
PROBE = None    # test: callable(url) -> {"w","h","dur"} | {} (thay ffprobe qua mạng)
# Đo 03/12: file "hd" mp4 có khi 404 hoặc moov nằm cuối (máy chủ không trả Content-Range -> ffmpeg không mở được qua
# HTTP range); "hd" ogv / "source" mp4 thường 1080p, "hd" webm chỉ 576p. Nên info() ffprobe theo thứ tự dưới, nhận file
# đầu tiên đạt 720p, không có thì file lớn nhất mở được.
# Từ khoá tìm -> các dạng tiếng Hà Lan/Anh (so không phân hoa thường, đầu từ). Thêm mục ở đây.
TERMS = {
    "indie": ("Indië", "Indie", "Nederlands-Indië", "Nederlandsch-Indië", "Dutch East Indies", "Oost-Indië"),
    "java": ("Java", "Javaans", "Javanese"), "bali": ("Bali", "Balinees", "Balinese"), "borobudur": ("Borobudur", "Boroboedoer"),
    "tempel": ("tempel", "tempels", "temple"), "boeddha": ("boeddha", "boeddhisme", "boeddhistisch", "Buddha", "Buddhist"),
    "pagode": ("pagode", "pagodes", "pagoda"), "rijst": ("rijst", "rijstvelden", "rijstbouw", "rice", "paddy"),
    "sawah": ("sawah", "sawahs"), "batavia": ("Batavia", "Jakarta"), "indochina": ("Indochina", "Indo-China", "Indochine",
    "Vietnam", "Annam", "Tonkin", "Saigon", "Hanoi", "Cambodja", "Laos"), "china": ("China", "Chinees", "Chinese", "Chinezen"),
    "japan": ("Japan", "Japans", "Japanese"), "wierook": ("wierook", "incense"), "lotus": ("lotus", "lotusbloem"),
    "monnik": ("monnik", "monniken", "monk", "monks"),
}
ASIA = ("indie", "java", "bali", "borobudur", "batavia", "indochina", "china", "japan", "sawah")


def _get(url: str) -> bytes:
    if GET is not None:
        return GET(url)
    import hf_pdvideo  # noqa: PLC0415  (cùng UA, lùi dần khi 429/5xx)
    return hf_pdvideo._get(url)


def _dur(iso: str) -> float | None:
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?", (iso or "").strip())
    if not m or not any(m.groups()):
        return None
    h, mi, s = (float(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


def licence_label(url: str) -> str:
    """URL oi:license -> nhãn ngắn nếu PDM/CC0/CC BY/CC BY-SA; NC/ND/khác -> ""."""
    import hf_pdvideo  # noqa: PLC0415
    return hf_pdvideo.license_from_url(url)


def parse_record(rec: ET.Element, harvested: str = "") -> dict | None:
    """Một <record> OAI -> dòng chỉ mục (có `ok`, `reason`). Bản ghi xoá -> None."""
    from hf_extmedia import archive_rejected  # noqa: PLC0415
    from tools.long import rebalance_config as RC  # noqa: PLC0415
    hd = rec.find("oai:header", NS)
    if hd is None or hd.get("status") == "deleted":
        return None
    ident = (hd.findtext("oai:identifier", "", NS) or "").strip()
    num = ident.rsplit(":", 1)[-1]
    if not num.isdigit():
        return None
    sets = [s.text or "" for s in hd.findall("oai:setSpec", NS)]
    oi = rec.find("oai:metadata", NS)
    oi = oi[0] if oi is not None and len(oi) else None
    if oi is None:
        return None

    def all_(tag):
        return [" ".join((e.text or "").split()) for e in oi.findall(f"oi:{tag}", NS) if (e.text or "").strip()]

    def one(tag):
        v = all_(tag)
        return v[0] if v else ""

    media = [{"format": e.get("format") or "", "url": (e.text or "").strip()} for e in oi.findall("oi:medium", NS)]
    lic_url = one("license")
    lab = licence_label(lic_url)
    row = {"id": int(num), "ref": f"ob:{num}", "sets": sets, "title": one("title"), "creator": one("creator"),
           "subjects": all_("subject"), "spatial": all_("spatial"), "desc": one("description")[:600],
           "abstract": one("abstract")[:600], "date": one("date"), "dur": _dur(one("extent")),
           "media": [m for m in media if m["url"]], "license_url": lic_url, "license": lab,
           "attribution": one("attributionName"), "page": f"{SITE}/media/{num}", "harvested": harvested,
           "oai_id": ident}
    reason = ""
    if not lab:
        reason = "licence"
    elif any(d in s.lower() for s in sets for d in RC.OPENBEELDEN_DENY_SETS):   # "euscreen", "euscreenxl"...
        reason = "set"
    elif archive_rejected(" ".join(all_("title") + all_("alternative") + all_("subject") + all_("description")
                                   + all_("abstract") + all_("creator") + all_("spatial"))):   # mọi ngôn ngữ, không cắt
        reason = "war"
    elif not _best_media(row):
        reason = "no_video"
    row["ok"], row["reason"] = not reason, reason
    return row


def _best_media(row: dict) -> str:
    """URL phát được tốt nhất (chưa kiểm sống): mp4 hd > webm hd > mp4 khác > webm/ogv; không có -> ""."""
    urls = media_urls(row)
    return urls[0] if urls else ""


def media_urls(row: dict) -> list[str]:
    """Mọi URL video xếp hạng theo khả năng 1080p mở được: hd ogv > source > hd mp4 > webm hd/khác > sd."""
    vids = [m for m in row.get("media") or [] if re.search(r"\.(mp4|webm|ogv|m4v|mov)(?:\?|$)", m["url"], re.I)]

    def rank(m):
        fmt, u = m["format"].lower(), m["url"].lower()
        if fmt == "hd" and u.endswith(".ogv"):
            return 0
        if fmt.startswith("source"):
            return 1
        if fmt == "hd" and u.endswith(".mp4"):
            return 2
        return 3 if fmt in ("hd", "unknown", "intermediate") else 4 if fmt.startswith(("sd", "mobile")) else 5
    vids.sort(key=rank)
    return [urllib.parse.urljoin(SITE, m["url"]) for m in vids]


PROBE_TIMEOUT_S = 30


def _probe(url: str) -> dict:
    """ffprobe một URL (≤ PROBE_TIMEOUT_S); không mở được / quá giờ -> {} (thử file kế)."""
    if PROBE is not None:
        return PROBE(url)
    import subprocess  # noqa: PLC0415
    import hf_pdvideo  # noqa: PLC0415
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-user_agent", hf_pdvideo.UA_STR, "-rw_timeout", "20000000",
                            "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json",
                            url], capture_output=True, text=True, timeout=PROBE_TIMEOUT_S)
        d = json.loads(r.stdout or "{}")
        st = (d.get("streams") or [{}])[0]
        return {"w": st.get("width"), "h": st.get("height"), "dur": float((d.get("format") or {}).get("duration") or 0) or None}
    except (subprocess.TimeoutExpired, OSError, ValueError, TypeError):
        return {}


class BadToken(ValueError):
    """OAI badResumptionToken (token hết hạn)."""


def parse_page(xml: bytes, harvested: str = "") -> tuple[list[dict], str, int | None]:
    """Một trang ListRecords -> (dòng, resumptionToken hoặc "", completeListSize)."""
    root = ET.fromstring(xml)
    lr = root.find("oai:ListRecords", NS)
    if lr is None:
        err = root.find("oai:error", NS)
        if err is not None and err.get("code") == "noRecordsMatch":
            return [], "", 0
        if err is not None and err.get("code") == "badResumptionToken":
            raise BadToken("badResumptionToken")
        raise ValueError(f"OAI lỗi: {err.get('code') if err is not None else 'không có ListRecords'}")
    rows = [r for r in (parse_record(x, harvested) for x in lr.findall("oai:record", NS)) if r]
    tok = lr.find("oai:resumptionToken", NS)
    size = int(tok.get("completeListSize")) if tok is not None and tok.get("completeListSize") else None
    return rows, ((tok.text or "").strip() if tok is not None else ""), size


def _paths() -> tuple[Path, Path, Path]:
    return CACHE / "index.jsonl", CACHE / "index.part.jsonl", CACHE / "harvest.json"


def _state() -> dict:
    st = _paths()[2]
    try:
        return json.loads(st.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def fresh(days: float | None = None) -> bool:
    """Chỉ mục đầy đủ và mới hơn `days` (mặc định OPENBEELDEN_REFRESH_DAYS)."""
    from tools.long import rebalance_config as RC  # noqa: PLC0415
    days = RC.OPENBEELDEN_REFRESH_DAYS if days is None else days
    st = _state()
    return bool(st.get("finished") and _paths()[0].is_file()
                and time.time() - float(st.get("finished_t") or 0) < days * 86400)


def _restart(part: Path) -> dict:
    part.write_text("", encoding="utf-8")
    return {"started": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "token": "", "pages": 0}


def harvest(max_pages: int | None = None, sleep_s: float = PAGE_SLEEP_S, force: bool = False) -> dict:
    """Thu feed (làm tiếp từ token đã lưu; `force` hoặc token hết hạn -> thu lại từ đầu). Xong hết -> thay `index.jsonl`
    (bản cũ vẫn dùng được trong lúc thu). Dòng hỏng (tiến trình chết giữa lúc ghi) bị `load_index` bỏ qua; trang ghi lại
    sau khi làm tiếp trùng id thì bản sau thắng. Trả trạng thái {pages, size, token, finished}."""
    full, part, stp = _paths()
    CACHE.mkdir(parents=True, exist_ok=True)
    if fresh() and not force:
        return {**_state(), "skipped": True}
    st = _state()
    if force or not st.get("token") or st.get("finished"):
        st = _restart(part)
    day = st["started"]
    pages = 0
    while max_pages is None or pages < max_pages:
        q = {"verb": "ListRecords"} | ({"resumptionToken": st["token"]} if st.get("token") else {"metadataPrefix": "oai_oi"})
        try:
            rows, tok, size = parse_page(_get(FEED + "?" + urllib.parse.urlencode(q)), day)
        except BadToken:
            if not st.get("token"):
                raise
            print("  ! Open Beelden: resumptionToken hết hạn -> thu lại từ đầu", file=sys.stderr)
            st = _restart(part)
            day = st["started"]
            continue
        with open(part, "a", encoding="utf-8") as f:   # một lần ghi cho cả trang
            f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
        pages += 1
        st |= {"token": tok, "pages": int(st.get("pages") or 0) + 1, "size": size if size is not None else st.get("size")}
        if not tok:
            part.replace(full)
            st |= {"finished": True, "finished_t": time.time()}
            stp.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
            break
        stp.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
        time.sleep(sleep_s)
    return st


def load_index() -> list[dict]:
    """Chỉ mục: bản đầy đủ + phần đang thu dở (cùng id: bản sau thắng)."""
    rows: dict[int, dict] = {}
    for p in _paths()[:2]:
        if p.is_file():
            for line in p.read_text(encoding="utf-8").splitlines():
                try:
                    r = json.loads(line)
                    rows[int(r["id"])] = r
                except (ValueError, KeyError, TypeError):
                    continue
    return list(rows.values())


def _forms(q: str) -> list[str]:
    key = q.strip().lower()
    for k, forms in TERMS.items():
        if key == k or key in (f.lower() for f in forms):
            return [k, *forms]
    return [q.strip()]


def _hay(r: dict) -> str:
    return " ".join([r.get("title", ""), *r.get("subjects", []), *r.get("spatial", []), r.get("desc", ""), r.get("abstract", "")])


def matches(r: dict, q: str) -> int:
    hay = _hay(r)
    return sum(1 for f in dict.fromkeys(x.lower() for x in _forms(q)) if f and re.search(rf"(?<!\w){re.escape(f)}(?!\w)", hay, re.I))


def _row_out(r: dict) -> dict:
    """Dạng ứng viên như hf_pdvideo.search (src "ob")."""
    return {"ref": r["ref"], "src": "ob", "title": r.get("title", "")[:90], "license": r.get("license", ""),
            "license_url": r.get("license_url", ""), "ok": bool(r.get("ok")), "author": r.get("attribution") or r.get("creator", ""),
            "date": r.get("date", ""), "dur": r.get("dur"), "w": None, "h": None, "page": r.get("page", ""), "risk": False,
            "desc": " ".join([r.get("desc", ""), "; ".join(r.get("subjects", []))])[:300]}


def search(q: str, n: int = 20) -> list[dict]:
    """Ứng viên đạt (giấy phép, bộ, lọc chiến tranh) khớp từ khoá; nhiều dạng khớp trước. Chỉ mục trống -> []."""
    hits = [(matches(r, q), r) for r in load_index() if r.get("ok")]
    hits = [(k, r) for k, r in hits if k]
    hits.sort(key=lambda kr: (-kr[0], kr[1]["id"]))
    return [_row_out(r) for _, r in hits[:n]]


def _stale(r: dict) -> bool:
    from tools.long import rebalance_config as RC  # noqa: PLC0415
    try:
        day = datetime.strptime(str(r.get("harvested") or ""), "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return True
    return (datetime.now(timezone.utc) - day).days >= RC.OPENBEELDEN_REFRESH_DAYS


def get_record(num: str) -> dict:
    """GetRecord (kiểm lại giấy phép/bộ ở nguồn). Lỗi mạng ném nguyên (guard phân loại); không có bản ghi -> ValueError."""
    try:
        root = ET.fromstring(_get(FEED + "?" + urllib.parse.urlencode(
            {"verb": "GetRecord", "metadataPrefix": "oai_oi", "identifier": f"oai:openimages.eu:{num}"})))
    except ET.ParseError as e:
        raise ValueError(f"ob:{num}: GetRecord hỏng ({e})") from e
    rec = root.find("oai:GetRecord/oai:record", NS)
    r = parse_record(rec, datetime.now(timezone.utc).strftime("%Y-%m-%d")) if rec is not None else None
    if r is None:
        raise ValueError(f"ob:{num}: không có bản ghi")
    return r


def info(num: str) -> dict:
    """Siêu dữ liệu + url phát cho hf_pdvideo.fetch. Chỉ mục trước; thiếu, hoặc bản ghi thu đã cũ hơn
    OPENBEELDEN_REFRESH_DAYS -> GetRecord kiểm lại giấy phép ở nguồn. Không đạt -> ValueError."""
    r = next((x for x in load_index() if str(x.get("id")) == str(num)), None)
    if r is None or _stale(r):
        r = get_record(num)
    if not r.get("ok"):
        raise ValueError(f"ob:{num}: không dùng được ({r.get('reason')}: {r.get('license_url') or r.get('sets')})")
    out = _row_out(r)
    best: tuple[str, dict] | None = None
    for u in media_urls(r)[:6]:
        pr = _probe(u) or {}
        if not pr.get("w"):
            continue
        if best is None or int(pr.get("h") or 0) > int(best[1].get("h") or 0):
            best = (u, pr)
        if int(pr.get("h") or 0) >= 720:
            break
    if best is None:
        raise ValueError(f"ob:{num}: không file video nào mở được")
    out |= {"w": best[1].get("w"), "h": best[1].get("h"), "dur": best[1].get("dur") or out.get("dur")}
    out |= {"media_url": best[0], "basis": f"Open Beelden OAI-PMH {r.get('oai_id')} (bộ {', '.join(r.get('sets') or [])}; "
            f"thu {r.get('harvested')}; ghi công: {r.get('attribution')}): {r.get('license_url')}", "credit_note": ""}
    return out


def stats() -> dict:
    rows = load_index()
    asia = [r for r in rows if r.get("ok") and any(matches(r, k) for k in ASIA)]
    return {"rows": len(rows), "ok": sum(1 for r in rows if r.get("ok")),
            "licence": Counter(r.get("license_url") or "?" for r in rows).most_common(),
            "sets": Counter(s for r in rows for s in r.get("sets") or []).most_common(),
            "reason": Counter(r.get("reason") or "ok" for r in rows).most_common(), "asia_ok": len(asia)}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["harvest"]:
        pages = int(a[a.index("--pages") + 1]) if "--pages" in a else None
        print(json.dumps({k: v for k, v in harvest(pages).items() if k != "token"}, ensure_ascii=False))
    elif a[:1] == ["search"]:
        for c in search(" ".join(a[1:])):
            print(f"{c['ref']:<12} {c['license']:<24} {c['dur'] or '?':>6} {c['title'][:70]}")
    elif a[:1] == ["stats"]:
        print(json.dumps(stats(), ensure_ascii=False, indent=1))
    else:
        print(__doc__)

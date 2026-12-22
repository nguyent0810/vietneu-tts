"""B-roll Coverr cho video dài (ngang 16:9), nguồn thứ ba bên cạnh pexels.py và pixabay.py.

Giấy phép Coverr: dùng thương mại miễn phí, không bắt buộc ghi công (describe.py vẫn ghi "Coverr").
Bỏ clip premium và clip Coverr đánh dấu là AI tạo. Kho nhỏ, mạnh cảnh thành phố, văn phòng, công nghệ.

    python motion/long/coverr.py search <topic> "fog forest" "office night" ...   -> ghi ứng viên vào broll/index.json
    python motion/long/coverr.py get <topic> <id danh mục> [...]                 -> tải bản 1080p về broll/<id>.mp4

Id trong danh mục = 800000000 + số đuôi tên file Coverr (vd coverr-woods-covered-by-fog-8066 -> 800008066),
chỉ gồm chữ số như Pexels/Pixabay (ban.txt và gen_scenes đọc id bằng regex \\d+). Mục có "src": "coverr".
Key: biến môi trường COVERR_API_KEY, rồi ../.local.env. Gửi trong header, không in ra.
"""
import json
import os
import re
import sys
import zlib
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
KEY_FILES = (ROOT.parent / ".local.env",)
OFFSET = 800_000_000
API = "https://api.coverr.co/videos"


try:      # #984: danh sách cấm có phạm vi kênh
    import stock_blocklist as SB
except ImportError:      # pragma: no cover
    SB = None


def key(files=KEY_FILES) -> str:
    if os.environ.get("COVERR_API_KEY", "").strip():
        return os.environ["COVERR_API_KEY"].strip()
    for f in files:
        if f.exists():
            m = re.search(r"^COVERR_API_KEY\s*=\s*(.+)$", f.read_text(encoding="utf-8-sig"), re.M)
            if m and m.group(1).strip().strip('"'):
                return m.group(1).strip().strip('"')
    raise SystemExit("không thấy Coverr key (biến môi trường COVERR_API_KEY hoặc .local.env)")


def _h() -> dict:
    return {"Authorization": f"Bearer {key()}", "User-Agent": "Mozilla/5.0 (yt-factory b-roll)"}


def api(path: str = "", params: dict | None = None) -> dict:
    try:
        r = httpx.get(API + path, headers=_h(), timeout=30, params=params or {})
    except httpx.HTTPError as e:
        raise SystemExit(f"Coverr: lỗi mạng {type(e).__name__}") from None
    if r.status_code != 200:
        raise SystemExit(f"Coverr: HTTP {r.status_code}")
    return r.json()


def cat_id(hit: dict) -> str:
    m = re.search(r"-(\d+)$", hit.get("base_filename") or "")
    n = int(m.group(1)) if m else zlib.crc32(str(hit["id"]).encode()) % 90_000_000
    return str(OFFSET + n)


def usable(hit: dict) -> bool:
    return (not hit.get("is_premium") and not hit.get("is_ai_generated") and not hit.get("is_vertical")
            and bool((hit.get("urls") or {}).get("mp4")))


def entry(hit: dict, q: str) -> dict:
    """Một hit Coverr -> mục danh mục cùng dạng Pexels. urls.mp4 là bản 1080p (cạnh dài 1920 với clip 16:9)."""
    w, h = int(hit.get("max_width") or 1920), int(hit.get("max_height") or 1080)
    fw = 1920 if w >= h else 1080
    fh = round(fw * h / w) if w else 1080
    return {"dur": round(float(hit.get("duration") or 0)), "slug": hit.get("slug") or hit.get("base_filename") or "",
            "user": "Coverr", "q": q, "src": "coverr", "cid": hit["id"],
            "files": [{"w": fw, "h": fh, "link": hit["urls"]["mp4"]}]}


def out(topic):
    d = Path(topic) if Path(topic).is_absolute() else ROOT / "output" / "long" / topic / "broll"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _load(p):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def search(topic, queries):
    idx_p = out(topic) / "index.json"
    idx = _load(idx_p)
    bl = SB.for_topic(topic) if SB else []
    for q in queries:
        why = SB.query_blocked(bl, q) if SB else None
        if why:
            print(f"\n== {q}: bỏ truy vấn (danh sách cấm: {why})")
            continue
        d = api(params={"query": q, "page_size": 30, "urls": "true"})
        print(f"\n== {q} ({d.get('total')})")
        for hit in d.get("hits", []):
            if not usable(hit):
                continue
            i = cat_id(hit)
            if SB and SB.hit_blocked(bl, (f"coverr:{hit['id']}", f"coverr:{i}"), f"{hit.get('slug') or ''} {hit.get('base_filename') or ''}"):
                continue
            idx[i] = entry(hit, q)
            print(f"{i:>10} {idx[i]['dur']:>3}s  {idx[i]['slug'][:70]}")
    idx_p.write_text(json.dumps(idx, ensure_ascii=False, indent=0), encoding="utf-8")


def get(topic, ids):
    idx_p = out(topic) / "index.json"
    idx = _load(idx_p)
    for i in ids:
        if not i.isdigit():   # id gốc Coverr (vd aIWKDyCvD8)
            hit = api(f"/{i}", {"urls": "true"})
            if not usable(hit):
                print(f"{i}: premium / AI / dọc -- bỏ qua")
                continue
            i = cat_id(hit)
            idx[i] = entry(hit, "id")
            idx_p.write_text(json.dumps(idx, ensure_ascii=False, indent=0), encoding="utf-8")
        dst = out(topic) / f"{i}.mp4"
        if dst.exists():
            continue
        if i not in idx:
            print(f"{i}: chưa có trong danh mục, chạy search trước hoặc dùng id gốc Coverr")
            continue
        f = idx[i]["files"][0]
        part = dst.with_suffix(".mp4.part")
        with httpx.stream("GET", f["link"], headers={"User-Agent": "Mozilla/5.0"}, timeout=120, follow_redirects=True) as r:
            r.raise_for_status()
            with open(part, "wb") as fh:
                for ch in r.iter_bytes():
                    fh.write(ch)
        os.replace(part, dst)
        print(f"{i}: {f['w']}x{f['h']} {idx[i]['dur']}s {dst.stat().st_size // 1024}KB  {idx[i]['slug'][:50]}")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()
    cmd, topic, *rest = sys.argv[1:]
    if cmd == "search":
        search(topic, rest)
    else:
        get(topic, rest)

"""B-roll Pixabay cho video dài (ngang 16:9), nguồn thứ hai bên cạnh pexels.py.

Giấy phép Pixabay Content License: dùng thương mại, được chỉnh sửa, không bắt buộc ghi công
(describe.py vẫn ghi "Pixabay" trong mô tả cho minh bạch). Không dùng clip có logo, nhãn hiệu, người nổi tiếng.

    python motion/long/pixabay.py search <topic> "fog forest" "candle dark" ...  -> ghi ứng viên vào broll/index.json
    python motion/long/pixabay.py get <topic> <id> [<id> ...]                   -> tải bản ngang ≤1920 về broll/<id>.mp4

Id trong danh mục = 900000000 + id Pixabay (chỉ gồm chữ số, không trùng id Pexels hay clip Flow 99xxxxxx;
ban.txt và gen_scenes đọc id bằng regex \\d+). Mỗi mục có "src": "pixabay" để describe tách dòng ghi công.
Hồ cảnh (gen_scenes POOLS) chọn clip theo trường "q" như Pexels: search đúng câu query của hồ là clip vào hồ.
Key: biến môi trường PIXABAY_API_KEY, rồi ../.local.env. Đọc lúc cần, không in ra.
"""
import json
import os
import re
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
KEY_FILES = (ROOT.parent / ".local.env",)
OFFSET = 900_000_000
API = "https://pixabay.com/api/videos/"


try:      # #984: danh sách cấm có phạm vi kênh
    import stock_blocklist as SB
except ImportError:      # pragma: no cover
    SB = None


def key(files=KEY_FILES) -> str:
    if os.environ.get("PIXABAY_API_KEY", "").strip():
        return os.environ["PIXABAY_API_KEY"].strip()
    for f in files:
        if f.exists():
            m = re.search(r"^PIXABAY_API_KEY\s*=\s*(.+)$", f.read_text(encoding="utf-8-sig"), re.M)
            if m and m.group(1).strip().strip('"'):
                return m.group(1).strip().strip('"')
    raise SystemExit("không thấy Pixabay key (biến môi trường PIXABAY_API_KEY hoặc .local.env)")


H = {"User-Agent": "Mozilla/5.0 (yt-factory b-roll)"}


def api(params: dict) -> dict:
    """Gọi API; key nằm trong query nên lỗi chỉ báo mã HTTP, không in URL (URL chứa key)."""
    import time
    # 03/12/2026: Pixabay trả 429 thất thường dù X-RateLimit-Remaining còn 99 (đo được: 1 lượt qua rồi 429
    # 5-10 s, qua lại sau ~20 s) -> chờ lùi dần rồi thử lại, tối đa ~2,5 phút mỗi lượt.
    for wait in (20, 40, 90, None):
        try:
            r = httpx.get(API, headers=H, timeout=30, params={"key": key(), **params})
        except httpx.HTTPError as e:
            raise SystemExit(f"Pixabay: lỗi mạng {type(e).__name__}") from None
        if r.status_code != 429 or wait is None:
            break
        time.sleep(wait)
    if r.status_code != 200:
        raise SystemExit(f"Pixabay: HTTP {r.status_code}" + (" (quá hạn mức 100 lượt/phút, chờ rồi chạy lại)" if r.status_code == 429 else ""))
    return r.json()


def cat_id(pid) -> str:
    return str(OFFSET + int(pid))


def entry(hit: dict, q: str) -> dict:
    """Một hit của API video Pixabay -> mục danh mục cùng dạng Pexels (dur, slug, user, q, files)."""
    files = []
    for size in ("large", "medium", "small", "tiny"):
        f = (hit.get("videos") or {}).get(size) or {}
        if f.get("url") and f.get("width") and f.get("height"):
            files.append({"w": int(f["width"]), "h": int(f["height"]), "link": f["url"]})
    slug = (hit.get("pageURL") or "").rstrip("/").split("/")[-1] or str(hit.get("id"))
    return {"dur": int(hit.get("duration") or 0), "slug": slug, "user": hit.get("user") or "", "q": q,
            "src": "pixabay", "pid": int(hit["id"]), "files": files}


def out(topic):
    d = Path(topic) if Path(topic).is_absolute() else ROOT / "output" / "long" / topic / "broll"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _load(idx_p):
    return json.loads(idx_p.read_text(encoding="utf-8")) if idx_p.exists() else {}


def search(topic, queries):
    idx_p = out(topic) / "index.json"
    idx = _load(idx_p)
    bl = SB.for_topic(topic) if SB else []
    for q in queries:
        why = SB.query_blocked(bl, q) if SB else None
        if why:
            print(f"\n== {q}: bỏ truy vấn (danh sách cấm: {why})")
            continue
        d = api({"q": q, "video_type": "film", "per_page": 30})
        print(f"\n== {q} ({d.get('totalHits')})")
        for hit in d.get("hits", []):
            e = entry(hit, q)
            if not any(f["h"] <= f["w"] for f in e["files"]):   # bỏ clip dọc
                continue
            i = cat_id(hit["id"])
            if SB and SB.hit_blocked(bl, (f"pixabay:{hit['id']}", f"pixabay:{i}"), f"{e['slug']} {hit.get('tags') or ''}"):
                continue
            idx[i] = e
            print(f"{i:>10} {e['dur']:>3}s  {e['slug'][:70]}")
    idx_p.write_text(json.dumps(idx, ensure_ascii=False, indent=0), encoding="utf-8")


def by_id(i):
    pid = int(i) - OFFSET if int(i) >= OFFSET else int(i)
    hits = api({"id": pid}).get("hits") or []
    if not hits:
        raise SystemExit(f"{i}: Pixabay không có video id {pid}")
    return entry(hits[0], "id")


def pick(files):
    fs = sorted((f for f in files if f["h"] <= f["w"] <= 1920), key=lambda f: -f["w"])
    return fs[0] if fs else None


def get(topic, ids):
    idx_p = out(topic) / "index.json"
    idx = _load(idx_p)
    for i in ids:
        i = cat_id(i) if int(i) < OFFSET else str(i)
        dst = out(topic) / f"{i}.mp4"
        if dst.exists():
            continue
        if i not in idx:
            idx[i] = by_id(i)
            idx_p.write_text(json.dumps(idx, ensure_ascii=False, indent=0), encoding="utf-8")
        f = pick(idx[i]["files"])
        if not f:
            print(f"{i}: không có bản ngang ≤1920 -- bỏ qua")
            continue
        part = dst.with_suffix(".mp4.part")
        with httpx.stream("GET", f["link"], headers=H, timeout=120, follow_redirects=True) as r:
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

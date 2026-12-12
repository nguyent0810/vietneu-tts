"""Tải ảnh stock `EXT:pexels:<id>` / `EXT:pixabay:<id>` trong spec.imgs về output/long/<topic>/img/<key>.jpg (+ .json).

    python scripts/fetch_stock_imgs.py <topic>

Chỉ tải key chưa có file .jpg. Pexels: GET /v1/photos/<id>, lấy src.large2x. Pixabay: GET /api/?id=<id>, lấy largeImageURL.
Khoá API đọc từ motion/long/pexels.py và pixabay.py (biến môi trường), không in ra. Ảnh thu về cạnh rộng tối đa 2400, jpg q92.
Sidecar: {file, license, artist, title, source, page}, cùng dạng ai_fallback.py ghi.
"""
from __future__ import annotations

import io
import json
import re
import sys
import time
from pathlib import Path

import httpx
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motion" / "long"))

MAX_W = 2400
EXT_RE = re.compile(r"^EXT:(pexels|pixabay):(\d+)$")


def _get(url: str, headers=None, params=None) -> httpx.Response:
    """Mạng nằm ở đây để test thay thế. Thử lại có lùi khi 429/5xx."""
    for attempt in range(4):
        r = httpx.get(url, headers=headers, params=params, timeout=60, follow_redirects=True)
        if r.status_code in (429, 500, 502, 503) and attempt < 3:
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
        return r
    raise RuntimeError("unreachable")


def _meta_pexels(pid: str) -> dict:
    import pexels
    p = _get(f"https://api.pexels.com/v1/photos/{pid}", headers={"Authorization": pexels.key()}).json()
    src = p.get("src") or {}
    return {"url": src.get("large2x") or src.get("original"), "license": "Pexels License",
            "artist": p.get("photographer", ""), "title": p.get("alt") or f"Pexels {pid}", "page": p.get("url", "")}


def _meta_pixabay(pid: str) -> dict:
    import pixabay
    data = _get("https://pixabay.com/api/", params={"key": pixabay.key(), "id": pid}).json()
    hits = data.get("hits") or []
    if not hits:
        raise ValueError(f"Pixabay không có ảnh {pid}")
    h = hits[0]
    return {"url": h.get("largeImageURL") or h.get("webformatURL"), "license": "Pixabay Content License",
            "artist": h.get("user", ""), "title": (h.get("tags") or f"Pixabay {pid}")[:80], "page": h.get("pageURL", "")}


META = {"pexels": _meta_pexels, "pixabay": _meta_pixabay}


def fetch_one(source: str, pid: str, ref: str, dest: Path) -> dict:
    m = META[source](pid)
    if not m.get("url"):
        raise ValueError(f"{ref}: không có URL ảnh")
    im = Image.open(io.BytesIO(_get(m["url"]).content)).convert("RGB")
    if im.width > MAX_W:
        im = im.resize((MAX_W, round(im.height * MAX_W / im.width)), Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, "JPEG", quality=92)
    side = {"file": ref, "license": m["license"], "artist": m["artist"], "title": m["title"],
            "source": source, "page": m["page"]}
    dest.with_suffix(".json").write_text(json.dumps(side, ensure_ascii=False, indent=2), encoding="utf-8")
    return side


def run(topic: str, root: Path = ROOT, log=print) -> int:
    spec = json.loads((root / "data" / "long" / topic / "spec.json").read_text(encoding="utf-8"))
    img_dir = root / "output" / "long" / topic / "img"
    fails = 0
    for key, ref in (spec.get("imgs") or {}).items():
        m = EXT_RE.match(str(ref))
        if not m or (img_dir / f"{key}.jpg").is_file():
            continue
        try:
            fetch_one(m.group(1), m.group(2), str(ref), img_dir / f"{key}.jpg")
            log(f"ok   {key} <- {ref}")
        except (Exception, SystemExit) as e:  # thiếu khoá (SystemExit), HTTP, ảnh hỏng: báo, làm tiếp key khác
            fails += 1
            log(f"LỖI  {key} <- {ref}: {type(e).__name__} {e}")
    return 1 if fails else 0


if __name__ == "__main__":
    from factory.console import utf8_console
    utf8_console()
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(run(sys.argv[1]))

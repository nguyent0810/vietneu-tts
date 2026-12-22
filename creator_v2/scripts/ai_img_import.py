"""Chép ảnh minh hoạ (do chủ kênh nhờ bot tạo) vào chỗ engine đọc (26/10/2026).

    python scripts/ai_img_import.py <topic>

Chủ kênh thả ảnh vào `motion/hf/assets/long/<topic>/img/ai/ai_NN.png`. Đường dẫn này có trong `AGENTS.md`
và trong tin nhắn gửi bot.

Engine (`build_long.fetch_img`) chỉ đọc ảnh ngoài Commons ở `output/long/<topic>/img/<key>.jpg`, kèm `<key>.json`.
Script này đổi ảnh sang RGB 1920x1080 (cover), lưu thành `ai0N.jpg` và ghi `.json`.
- License ghi "no restrictions": ảnh không vào danh sách ghi công Commons.
- Cảnh dùng ảnh AI phải đặt `"credit": false`, để engine không in "TƯ LIỆU · PHẠM VI CÔNG CỘNG" lên tranh minh hoạ.
- Một ảnh hỏng không chặn các ảnh còn lại: script in `!! <tên> hỏng`, làm tiếp, cuối cùng thoát mã 1.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from PIL import Image, ImageOps

NAME = re.compile(r"^ai_?(\d+)$", re.I)   # 01/12: fail_ai_11.png (ảnh chụp lỗi Flow) từng ghi đè ai_11
BAND_LUMA = 10      # hàng/cột có độ sáng TB dưới ngưỡng này ở mép = viền đen
BAND_MIN = 0.02     # chỉ cắt khi viền dày hơn 2% cạnh ngắn (Nano Banana Pro hay để dải đen 150-250 px)


def trim_bands(im):
    """Cắt dải đen liền mép (trên/dưới/trái/phải) của ảnh AI; trả ảnh gốc nếu không có viền đáng kể."""
    g = im.convert("L")
    w, h = g.size
    px = g.load()

    def run(n, mean):
        i = 0
        while i < n and mean(i) < BAND_LUMA:
            i += 1
        return i
    step = max(1, min(w, h) // 200)
    row = lambda y: sum(px[x, y] for x in range(0, w, step)) / len(range(0, w, step))
    col = lambda x: sum(px[x, y] for y in range(0, h, step)) / len(range(0, h, step))
    t = run(h, row)
    b = run(h, lambda i: row(h - 1 - i))
    l = run(w, col)
    r = run(w, lambda i: col(w - 1 - i))
    if max(t, b, l, r) <= BAND_MIN * min(w, h) or t + b >= h or l + r >= w:
        return im
    return im.crop((l, t, w - r, h - b))

ROOT = Path(__file__).resolve().parents[1]


def dhash(im) -> str:
    """dHash 64 bit (16 chữ số hex) bằng Pillow thuần: dự phòng khi không nạp được `image_phash` của kho."""
    g = im.convert("L").resize((9, 8), Image.LANCZOS)
    px = list(g.tobytes())
    v = 0
    for r in range(8):
        for c in range(8):
            v = (v << 1) | int(px[r * 9 + c] > px[r * 9 + c + 1])
    return f"{v:016x}"


_ASSETS: dict = {}   # đường dẫn assets.py -> module (None khi không nạp được): nạp một lần cho cả lô ảnh


def image_hash(im) -> tuple[str, str]:
    """(tên trường, băm 16 chữ số hex). Bình thường là ("phash", pHash của kho: `library/tools/assets.py:image_phash`, cùng loại
    với chống trùng của kho). Không nạp được kho (thiếu numpy, không có thư mục library) thì ("dhash", dHash): hai loại băm
    KHÔNG so được với nhau nên ghi vào trường khác tên, không giả làm `phash`. Không bao giờ ném lỗi."""
    path = ROOT.parent / "library" / "tools" / "assets.py"
    key = str(path)
    if key not in _ASSETS:
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location("library_assets_imp", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _ASSETS[key] = mod
        except Exception:   # noqa: BLE001
            _ASSETS[key] = None
    mod = _ASSETS[key]
    if mod is not None:
        try:
            return "phash", mod.image_phash(im)
        except Exception:   # noqa: BLE001  thiếu numpy: không được làm hỏng việc chép ảnh
            pass
    return "dhash", dhash(im)


def extra_meta(src: Path, topic: str, key: str) -> dict:
    """Thông tin kho/prompt/nguồn cho file phụ (#984). Nguồn: `<tên ảnh gốc>.json` cạnh ảnh gốc (asset_id, prompt, source,
    ai_generated; do `assets.py place` hoặc người dựng ghi), prompt còn thiếu thì lấy từ `ai_prompts.md` của topic.
    Chỉ trường có giá trị mới được thêm; mọi lỗi đọc bị bỏ qua."""
    out: dict = {}
    try:
        meta = json.loads(src.with_suffix(".json").read_text(encoding="utf-8"))
        if isinstance(meta, dict):
            for k in ("asset_id", "prompt", "source", "ai_generated"):
                if meta.get(k) not in (None, ""):
                    out[k] = meta[k]
            if isinstance(out.get("source"), dict):   # kho ghi {"type", "ref"}; file phụ của Long quen `source` là chuỗi
                src = out["source"]
                out["source"] = ":".join(str(src[x]) for x in ("type", "ref") if src.get(x)) or "kho"
    except (OSError, ValueError):
        pass
    if "prompt" not in out:
        try:
            if str(ROOT / "motion" / "long") not in sys.path:
                sys.path.insert(0, str(ROOT / "motion" / "long"))
            import ai_fallback
            p = (ai_fallback.load_slots(topic).get(key) or {}).get("prompt")
            if p:
                out["prompt"] = p
        except Exception:   # noqa: BLE001
            pass
    return out


def main() -> int:
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console
    utf8_console()
    topic = sys.argv[1]
    src_dir = ROOT / "motion" / "hf" / "assets" / "long" / topic / "img" / "ai"
    dst_dir = ROOT / "output" / "long" / topic / "img"
    dst_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in src_dir.glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
    if not files:
        print(f"chưa có ảnh trong {src_dir}")
        return 1
    failed, used = [], {}
    for p in files:
        m = NAME.match(p.stem)
        if not m:
            print(f"bỏ qua {p.name}: không phải ai_NN")
            continue
        key = f"ai{int(m.group(1)):02d}"
        if key in used:
            print(f"!! {p.name} trùng khoá {key} với {used[key]}: ảnh sau ghi đè ảnh trước")
        part = dst_dir / f"{key}.jpg.part"
        try:
            with Image.open(p) as src:
                size = src.size
                im = ImageOps.fit(trim_bands(src.convert("RGB")), (1920, 1080), Image.LANCZOS)
            im.save(part, format="JPEG", quality=92)
            os.replace(part, dst_dir / f"{key}.jpg")
            side = {"file": f"EXT:ai:{p.stem}", "license": "no restrictions", "artist": ""}
            side.update(extra_meta(p, topic, key))
            hash_key, hash_val = image_hash(im)
            side[hash_key] = hash_val
            (dst_dir / f"{key}.json").write_text(json.dumps(side, ensure_ascii=False), encoding="utf-8")
        except Exception as e:   # ảnh cụt/hỏng: báo, làm tiếp ảnh sau (trước đây dừng cả lô)
            print(f"!! {p.name} hỏng: {type(e).__name__}: {e}", flush=True)
            failed.append(p.name)
            if part.exists():
                part.unlink()
            continue
        used[key] = p.name
        print(f"{p.name} -> {key}.jpg ({size[0]}x{size[1]} -> 1920x1080)")
    if failed:
        print(f"!! {len(failed)} ảnh không import được: {', '.join(failed)}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

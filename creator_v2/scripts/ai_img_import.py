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
            (dst_dir / f"{key}.json").write_text(json.dumps(
                {"file": f"EXT:ai:{p.stem}", "license": "no restrictions", "artist": ""}, ensure_ascii=False), encoding="utf-8")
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

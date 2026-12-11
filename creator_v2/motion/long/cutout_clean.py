"""Dọn PNG cắt rời (rembg) trước khi dùng cho cảnh `escape` (#733): xoá mảnh vụn tách rời khỏi chủ thể.

rembg hay để lại vài mảnh nhỏ (chân đế TV, vệt bóng) cách xa chủ thể; khi chủ thể "bật khỏi khung" các mảnh đó trôi lơ lửng.
`drop_fragments` giữ thành phần liên thông lớn nhất cùng mọi thành phần >= keep_frac diện tích của nó, xoá phần còn lại.
Chỉ dùng PIL (không numpy/opencv); công cụ tuỳ chọn, không đổi cutout.py hay collage.py.

    python motion/long/cutout_clean.py <vào.png> [<ra.png>] [--keep 0.1]
"""
from __future__ import annotations

import sys
from pathlib import Path

ALPHA_ON = 128      # alpha >= ngưỡng này tính là "có hình" khi tìm thành phần liên thông
MAX_SIDE = 256      # tìm thành phần trên mặt nạ thu nhỏ cho nhanh


def label_components(mask, w, h):
    """mask: bytes w*h (0/1). Trả (nhãn từng điểm ảnh 0 = nền, diện tích theo nhãn). 4 láng giềng, tìm bằng ngăn xếp."""
    lab = [0] * (w * h)
    areas = [0]
    for start in range(w * h):
        if not mask[start] or lab[start]:
            continue
        n = len(areas)
        areas.append(0)
        lab[start] = n
        stack = [start]
        while stack:
            p = stack.pop()
            areas[n] += 1
            x, y = p % w, p // w
            for q, ok in ((p - 1, x > 0), (p + 1, x < w - 1), (p - w, y > 0), (p + w, y < h - 1)):
                if ok and mask[q] and not lab[q]:
                    lab[q] = n
                    stack.append(q)
    return lab, areas


def kept_labels(areas, keep_frac):
    """Nhãn được giữ: thành phần lớn nhất và mọi thành phần >= keep_frac * diện tích lớn nhất."""
    if len(areas) <= 1:
        return set()
    top = max(areas[1:])
    return {i for i in range(1, len(areas)) if areas[i] >= top * keep_frac}


def drop_fragments(im, keep_frac=0.10, grow=6):
    """RGBA -> RGBA; alpha ngoài các thành phần được giữ (nở thêm `grow` px để không ăn mép) về 0. Ảnh không có hình thì trả nguyên."""
    from PIL import Image, ImageFilter  # noqa: PLC0415
    im = im.convert("RGBA")
    a = im.getchannel("A")
    s = min(1.0, MAX_SIDE / max(im.size))
    w, h = max(1, round(im.size[0] * s)), max(1, round(im.size[1] * s))
    small = a.resize((w, h), Image.BILINEAR).point(lambda v: 1 if v >= ALPHA_ON else 0)
    lab, areas = label_components(small.tobytes(), w, h)
    keep = kept_labels(areas, keep_frac)
    if not keep:
        return im
    keep_mask = Image.frombytes("L", (w, h), bytes(255 if lab[i] in keep else 0 for i in range(w * h)))
    keep_full = keep_mask.resize(im.size, Image.NEAREST)
    if grow > 0:
        keep_full = keep_full.filter(ImageFilter.MaxFilter(2 * grow + 1))
    from PIL import ImageChops  # noqa: PLC0415
    im.putalpha(ImageChops.multiply(a, keep_full.point(lambda v: 255 if v else 0)))
    return im


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    keep = 0.10
    if "--keep" in args:
        i = args.index("--keep")
        keep = float(args[i + 1])
        del args[i:i + 2]
    if not 1 <= len(args) <= 2:
        print("usage: cutout_clean.py <in.png> [<out.png>] [--keep 0.1]", file=sys.stderr)
        return 2
    from PIL import Image  # noqa: PLC0415
    src = Path(args[0])
    dst = Path(args[1]) if len(args) == 2 else src
    with Image.open(src) as im:
        out = drop_fragments(im, keep)
    out.save(dst)
    print(f"{src.name} -> {dst}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()
    raise SystemExit(main())

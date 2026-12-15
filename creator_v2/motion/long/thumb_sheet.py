"""Tờ so thumbnail (opt-in, chỉ để Lead nhìn): xếp các biến thể tN của một Long cạnh nhau ở cỡ feed 168 px.

    python motion/long/thumb_sheet.py <topic | thư_mục_thumb> [--vs thư_mục_ảnh_tham_chiếu] [--out file.jpg]
                                      [--cols 4] [--scale 1]

- Biến thể: mỗi `tN.jpg` có `tN_tiny.jpg` (thumb.py dựng, 168x94) thì dùng đúng ảnh đó; không có thì thu từ `tN.jpg`.
- `--vs`: thư mục jpg của thumbnail top trong ngách (Lead tải, giữ ngoài git); thu về cùng cỡ để đặt sát nhau.
- `--scale`: nhân cỡ ô theo số nguyên (mặc định 1 = đúng cỡ feed; 2 để dễ soi, nhưng quyết định vẫn ở cỡ 1).
Không lint, không chặn gì, không ghi vào thư mục thumb: chỉ ghi một tờ jpg (mặc định `thumb_sheet.jpg` ở thư mục hiện tại).
"""
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TINY = (168, 94)
BG, FG, GAP, PAD, LABEL_H = (18, 22, 32), (203, 213, 225), 14, 16, 22


def resolve_dir(arg: str) -> Path:
    p = Path(arg)
    return p if p.is_dir() else ROOT / "output" / "long" / arg


def variants(d: Path) -> list[tuple[str, Path]]:
    """[(nhãn, đường dẫn ảnh)] theo thứ tự t1, t2, ...; ưu tiên tN_tiny.jpg."""
    out = []
    for jpg in sorted(d.glob("t*.jpg"), key=lambda p: p.name):
        m = re.fullmatch(r"(t\d+)\.jpg", jpg.name)
        if not m:
            continue
        tiny = d / f"{m.group(1)}_tiny.jpg"
        out.append((m.group(1), tiny if tiny.is_file() else jpg))
    return sorted(out, key=lambda x: int(x[0][1:]))


def references(d: Path) -> list[tuple[str, Path]]:
    exts = {".jpg", ".jpeg", ".png", ".webp"}
    return [(p.stem[:20], p) for p in sorted(d.iterdir()) if p.suffix.lower() in exts]


def _font(size: int):
    for name in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def build_sheet(rows: list[tuple[str, list[tuple[str, Path]]]], cols: int = 4, scale: int = 1) -> Image.Image:
    cw, ch = TINY[0] * scale, TINY[1] * scale
    font = _font(13)
    blocks, y = [], PAD
    width = PAD * 2 + cols * cw + (cols - 1) * GAP
    for title, items in rows:
        if not items:
            continue
        n_rows = -(-len(items) // cols)
        blocks.append((title, items, y))
        y += LABEL_H + n_rows * (ch + LABEL_H) + (n_rows - 1) * 0 + GAP
    sheet = Image.new("RGB", (width, max(y + PAD - GAP, PAD * 2)), BG)
    draw = ImageDraw.Draw(sheet)
    for title, items, y0 in blocks:
        draw.text((PAD, y0), title, fill=FG, font=font)
        for i, (label, path) in enumerate(items):
            r, c = divmod(i, cols)
            x = PAD + c * (cw + GAP)
            yy = y0 + LABEL_H + r * (ch + LABEL_H)
            with Image.open(path) as im:
                sheet.paste(im.convert("RGB").resize((cw, ch), Image.LANCZOS), (x, yy))
            draw.text((x, yy + ch + 3), label, fill=FG, font=font)
    return sheet


def main(argv: list[str]) -> int:
    args, opts, i = [], {}, 0
    while i < len(argv):
        if argv[i] in ("--vs", "--out", "--cols", "--scale") and i + 1 < len(argv):
            opts[argv[i]] = argv[i + 1]
            i += 2
        else:
            args.append(argv[i])
            i += 1
    if len(args) != 1:
        print(__doc__)
        return 2
    d = resolve_dir(args[0])
    mine = variants(d) if d.is_dir() else []
    if not mine:
        print(f"Không có tN.jpg trong {d}")
        return 1
    rows = [(f"Biến thể ({d.name}), cỡ feed {TINY[0]} px", mine)]
    if "--vs" in opts:
        rd = Path(opts["--vs"])
        refs = references(rd) if rd.is_dir() else []
        if not refs:
            print(f"Không có ảnh tham chiếu trong {rd}")
            return 1
        rows.append(("Tham chiếu trong ngách", refs))
    sheet = build_sheet(rows, int(opts.get("--cols", 4)), int(opts.get("--scale", 1)))
    out = Path(opts.get("--out", "thumb_sheet.jpg"))
    sheet.save(out, quality=92)
    print(out)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()
    raise SystemExit(main(sys.argv[1:]))

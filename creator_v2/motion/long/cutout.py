"""Tách nền (rembg, chạy offline) cho thumbnail Long: ảnh vào -> PNG có kênh alpha. Tuỳ chọn, không đổi thumb.py hay mẫu có sẵn.

    python motion/long/cutout.py <vào.jpg> <ra.png> [--model isnet-general-use]

Cài một lần: `pip install "rembg[cpu]"`. Mô hình (u2net ~176 MB) tải một lần về `~/.u2net/` (ngoài git); lần sau chạy offline.
Dùng trong mẫu thumbnail (`motion/long/thumbs/<topic>_tN.html`): đặt PNG cạnh ảnh thumb và chèn như ảnh chủ thể, nền gradient/màu của
mẫu hiện ra sau hình cắt, ví dụ
    <img src="../../../output/long/<topic>/cut/rice1.png" style="position:absolute;right:40px;bottom:0;height:900px;filter:drop-shadow(0 0 24px #000)">
Lỗi (thiếu rembg, ảnh hỏng) -> in một dòng và thoát mã 1, không để lại file dở.
"""
from __future__ import annotations

import sys
from pathlib import Path

DEFAULT_MODEL = "u2net"


def out_path(src, dst=None):
    """Đích mặc định cạnh ảnh gốc: <stem>_cut.png. Luôn đuôi .png (alpha)."""
    src = Path(src)
    p = Path(dst) if dst else src.with_name(f"{src.stem}_cut.png")
    return p if p.suffix.lower() == ".png" else p.with_suffix(".png")


def parse_args(argv):
    args = list(argv)
    model = DEFAULT_MODEL
    if "--model" in args:
        i = args.index("--model")
        if i + 1 >= len(args):
            raise ValueError("--model needs a value")
        model = args[i + 1]
        del args[i:i + 2]
    if not 1 <= len(args) <= 2:
        raise ValueError("usage: cutout.py <in.jpg> [<out.png>] [--model NAME]")
    return Path(args[0]), out_path(args[0], args[1] if len(args) == 2 else None), model


def cutout(src, dst, model=DEFAULT_MODEL):
    from PIL import Image  # noqa: PLC0415
    from rembg import new_session, remove  # noqa: PLC0415
    with Image.open(src) as im:
        out = remove(im.convert("RGB"), session=new_session(model))
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    out.save(dst)
    return dst


def main(argv=None):
    try:
        src, dst, model = parse_args(sys.argv[1:] if argv is None else argv)
        cutout(src, dst, model)
    except Exception as e:  # noqa: BLE001
        print(f"cutout failed: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    print(f"{src.name} -> {dst}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()
    raise SystemExit(main())

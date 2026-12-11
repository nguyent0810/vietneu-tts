"""webauto.upscale: phóng 2x ảnh nhỏ (Bing 1248x832, Leonardo 1344x768) bằng hf_upscale.py (Real-ESRGAN x2plus, gốc của repo).

Không chép mã mô hình: chỉ gọi `hf_upscale.upscale()` (đúng 2x, kiểm nhoè Laplace, trả None khi lỗi). Ảnh kho (stock/AI) không
có vai (CHAR/REACT) nên luật "không phóng ảnh có mặt người" của hf_upscale (theo vai trong plan) KHÔNG áp dụng ở đây: mọi
ảnh đều được phóng; muốn tránh mặt người thì loại ảnh đó khỏi thư mục trước khi chạy.

    python -m webauto upscale <file|thư mục> [--force] [--dry-run]
"""
import sys
import time
from pathlib import Path

IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}
SUFFIX = "_up2x"          # trùng hf_upscale.SUFFIX (bản phóng: <stem>_up2x.jpg + <stem>_up2x.json)
SKIP_STEM_SUFFIXES = (SUFFIX, "_16x9")  # bản phóng cũ và bản cắt 16:9 không phóng lại


def _hf():
    root = str(Path(__file__).resolve().parents[2])
    if root not in sys.path:
        sys.path.insert(0, root)
    import hf_upscale  # noqa: PLC0415
    return hf_upscale


def up_path(src):
    src = Path(src)
    return src.with_name(f"{src.stem}{SUFFIX}.jpg")


def is_candidate(path):
    """Ảnh gốc cần phóng: đuôi ảnh, chưa phải bản _up2x, không phải bản cắt _16x9."""
    p = Path(path)
    return p.suffix.lower() in IMG_EXT and not p.stem.endswith(SKIP_STEM_SUFFIXES)


def collect(target):
    """File -> [file]; thư mục -> các ảnh gốc trong thư mục đó (đệ quy), theo tên. Không ảnh gốc nào -> []."""
    t = Path(target)
    if t.is_file():
        return [t] if is_candidate(t) else []
    return sorted(p for p in t.rglob("*") if p.is_file() and is_candidate(p))


def needs_work(src, force=False):
    return force or not up_path(src).is_file()


def upscale_one(src, force=False, say=print, upscaler=None):
    """Trả đường dẫn bản _up2x hoặc None. Lỗi/thiếu mô hình -> một dòng log, không ném."""
    try:
        up = (upscaler or _hf().upscale)(Path(src), force=force)
    except Exception as e:  # noqa: BLE001
        up = None
        say(f"  ! upscale {Path(src).name}: {type(e).__name__}: {str(e)[:80]}")
    if up is None:
        say(f"  upscale skipped: {Path(src).name} (model unavailable, blurry or failed)")
    return up


def upscale_many(files, force=False, dry_run=False, say=print, upscaler=None):
    """Phóng từng file; trả {file: bản_up2x hoặc None}. Ghi thời gian mỗi ảnh."""
    out = {}
    for f in files:
        if dry_run:
            say(f"  {f} -> {up_path(f).name}" + ("" if needs_work(f, force) else " (exists)"))
            continue
        t0 = time.time()
        out[f] = upscale_one(f, force, say, upscaler)
        if out[f]:
            say(f"  {Path(f).name} -> {Path(out[f]).name} ({time.time() - t0:.1f} s)")
    return out


def add_parser(sub):
    u = sub.add_parser("upscale", help="Real-ESRGAN 2x for a file or folder (hf_upscale.py); writes <stem>_up2x.jpg beside it")
    u.add_argument("path", help="image file or folder")
    u.add_argument("--force", action="store_true", help="redo even if <stem>_up2x.jpg exists")
    u.add_argument("--dry-run", action="store_true")
    u.set_defaults(func=_run)


def _run(a):
    files = collect(a.path)
    print(f"{len(files)} image(s)")
    res = upscale_many(files, a.force, a.dry_run)
    if not a.dry_run and files and not any(res.values()):
        raise SystemExit(1)

"""Thống nhất tông media Long BUD/FS lúc nạp (thiết kế `docs/research/2026-12-04-vibe-filter-tone-unify-design.md` §4, PR 1).

Mỗi asset có MỘT hàm màu toàn cục `rgb -> rgb` (LAB kiểu Reinhard, kéo về tham chiếu là ảnh AI của chính kênh: màu 50 %,
độ sáng 30 %, kẹp ±6 L; PO 04/12). Ảnh tĩnh áp bằng numpy + Pillow; clip áp bằng LUT 3D `.cube` sinh từ CHÍNH hàm đó, chạy một
lệnh ffmpeg (`lut3d` + hạt `noise` có seed). Hạt (và làm mềm stock quá nét) nướng vào file dẫn xuất; vignette KHÔNG nướng mà
là lớp CSS tĩnh trên khung media (bridge, PO 04/12).

Bản đã chỉnh là file dẫn xuất `chunks_cache/tone/<tone_id>/<sha[:2]>/<sha nguồn>_<mode>[_<lớp>].<jpg|mp4>` (+ `.json` cạnh nó;
`_<lớp>` chỉ với profile có `classes` như fs.2/bud.2),
khoá theo sha256 nội dung file gốc. Plan vẫn trỏ file gốc + khoá `"tone"`; dHash, `stock_sha256`, sổ cái tính trên gốc.

Mode: `std` (mặc định), `gentle` (tượng Phật / hiện vật BUD: nửa lực, kẹp chặt, không làm mềm, không bao giờ đơn sắc;
ảnh tượng đen trắng: nửa sepia), `sepia` (ảnh tư liệu đen trắng lẻ), `memory` (khối ký ức 2–3 shot đen trắng liền nhau:
cùng một sắc đơn, hạt dày hơn, vignette đậm hơn).

Luật như hf_upscale: hàm công khai không ném (lỗi -> None + một dòng stderr). Chỉ numpy + Pillow + ffmpeg (clip), không torch.

    .venv/bin/python hf_tone.py in.jpg fs.1 [std|gentle|sepia|memory]     # xem thử một file (in đường dẫn bản dẫn xuất)
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "chunks_cache" / "tone"
PROFILES = ROOT / "library" / "look" / "profiles.json"
ALGO = 1
MODES = ("std", "gentle", "sepia", "memory")
RUN_FFMPEG = None        # test: callable(cmd: list[str]) -> int (thay ffmpeg; phải tự ghi file đích = cmd[-1])
FRAMES = None            # test: callable(path, fracs) -> list[PIL.Image] (thay ffmpeg lấy khung clip)
LUT_N = 33
MAX_H = 2560             # như hyperframes_bridge._shrink_image: ảnh cao hơn đằng nào cũng bị thu khi render
VIDEO_EXT = (".mp4", ".mov", ".webm", ".m4v", ".ogv", ".mkv")
# Nhóm "tư liệu" (= rebalance_config.LOOK_ARCHIVAL_KINDS): chỉ nhóm này được tăng tương phản màu khi gần đen trắng và được
# nhuộm nửa sepia ở mode gentle. Ảnh AI/stock gần đen trắng (đêm, sương) chỉ được dịch màu, không khuếch đại nhiễu màu.
ARCHIVAL = ("pdvideo", "museum", "commons", "ext", "openverse", "dpla")   # = pdvideo + STILL_SOURCES
# Lớp nguồn (fs.2/bud.2, docs/research/2026-12-04-look-strength-research.md "Chốt"): profile có khoá `classes` chỉnh lực / kẹp /
# vignette mode std theo lớp. Profile không có `classes` (fs.1, bud.1) chạy y như cũ từng byte.
STOCK_SOURCES = ("pexels", "pixabay", "coverr")
STILL_SOURCES = ("museum", "commons", "ext", "openverse", "dpla")
CLASSES = ("ai", "stock", "still", "archival")
_PROFILES: dict = {}
_MEASURE: dict = {}


# ---------------- cấu hình ----------------
def profile(tone_id: str) -> dict:
    """Profile tone trong library/look/profiles.json; id lạ -> ValueError."""
    key = (str(PROFILES), PROFILES.stat().st_mtime if PROFILES.is_file() else 0)
    if _PROFILES.get("key") != key:
        _PROFILES.clear()
        _PROFILES["key"] = key
        _PROFILES["data"] = json.loads(PROFILES.read_text(encoding="utf-8")) if PROFILES.is_file() else {}
    prof = (_PROFILES["data"].get("tone") or {}).get(str(tone_id))
    if not isinstance(prof, dict):
        raise ValueError(f"tone id lạ {tone_id!r} (có: {', '.join(_PROFILES['data'].get('tone') or {})})")
    return prof


def source_class(source: str) -> str:
    """Lớp nguồn theo tên nguồn (chưa đo): stock | still (ảnh cộng đồng/bảo tàng) | archival (phim tư liệu) | ai (còn lại).
    Ảnh tĩnh cộng đồng đo ra đen trắng được `params` xếp lại vào archival (cùng sha -> cùng kết quả, khoá cache vẫn đúng)."""
    s = str(source or "")
    if s in STOCK_SOURCES:
        return "stock"
    if s == "pdvideo":
        return "archival"
    return "still" if s in STILL_SOURCES else "ai"


def spec_source(spec: dict) -> str:
    """Nguồn của một spec media plan (như bridge truyền cho for_render): stock -> nhà stock; còn lại -> kind."""
    spec = spec if isinstance(spec, dict) else {}
    if spec.get("provider") == "pexels":
        return str((spec.get("stock_source") or {}).get("provider") or "pexels")
    return str(spec.get("kind") or "")


def _cache_class(prof: dict, source: str) -> str | None:
    """Lớp ghi vào tên file dẫn xuất: chỉ profile có `classes` (id .1 giữ đường dẫn cũ -> cache cũ vẫn trúng)."""
    return source_class(source) if prof.get("classes") else None


def vignette(tone_id: str, mode: str = "std", source: str = "") -> float:
    """Độ đậm vignette CSS của media đã tone. memory: số riêng của khối ký ức; std + profile có `classes`: theo lớp nguồn;
    gentle (ảnh Phật: .2 phải y hệt .1) và sepia lẻ: số cấp profile. id lạ -> 0."""
    try:
        prof = profile(tone_id)
    except (ValueError, OSError):
        return 0.0
    if mode == "memory":
        return float((prof.get("memory") or {}).get("vignette", 0.34))
    if mode != "std":
        return float(prof.get("vignette", 0.0))
    cls = (prof.get("classes") or {}).get(source_class(source)) or {}
    return float(cls.get("vignette", prof.get("vignette", 0.0)))


# ---------------- màu ----------------
_M = [[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]]
_WHITE = (0.95047, 1.0, 1.08883)
_D = 6.0 / 29.0


def rgb_to_lab(a):
    """sRGB 0–255 (uint8/float, (..., 3)) -> LAB float32 (D65). Tự viết, không skimage."""
    import numpy as np  # noqa: PLC0415
    c = np.asarray(a, dtype=np.float32) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = lin @ np.asarray(_M, dtype=np.float32).T / np.asarray(_WHITE, dtype=np.float32)
    f = np.where(xyz > _D ** 3, np.cbrt(np.maximum(xyz, 0)), xyz / (3 * _D * _D) + 4.0 / 29.0)
    L = 116.0 * f[..., 1] - 16.0
    return np.stack([L, 500.0 * (f[..., 0] - f[..., 1]), 200.0 * (f[..., 1] - f[..., 2])], axis=-1).astype(np.float32)


def lab_to_rgb(a):
    """LAB (..., 3) -> sRGB float32 0–255 (đã kẹp)."""
    import numpy as np  # noqa: PLC0415
    lab = np.asarray(a, dtype=np.float32)
    fy = (lab[..., 0] + 16.0) / 116.0
    f = np.stack([fy + lab[..., 1] / 500.0, fy, fy - lab[..., 2] / 200.0], axis=-1)
    xyz = np.where(f > _D, f ** 3, 3 * _D * _D * (f - 4.0 / 29.0)) * np.asarray(_WHITE, dtype=np.float32)
    lin = xyz @ np.linalg.inv(np.asarray(_M, dtype=np.float64)).astype(np.float32).T
    lin = np.clip(lin, 0.0, 1.0)
    c = np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    return np.clip(c * 255.0, 0.0, 255.0).astype(np.float32)


def _stats(rgb) -> dict:
    import numpy as np  # noqa: PLC0415
    lab = rgb_to_lab(rgb).reshape(-1, 3)
    chroma = np.hypot(lab[:, 1], lab[:, 2])
    return {"mean": [round(float(x), 3) for x in lab.mean(0)], "std": [round(float(x), 3) for x in lab.std(0)],
            "chroma_mean": round(float(chroma.mean()), 3), "chroma_p95": round(float(np.percentile(chroma, 95)), 3)}


def _sharp(im) -> float:
    """Phương sai Laplace 4-lân-cận trên ảnh xám thu về cạnh dài 1024 (như hf_upscale.sharpness)."""
    import numpy as np  # noqa: PLC0415
    from PIL import Image  # noqa: PLC0415
    g = im.convert("L")
    if max(g.size) > 1024:
        g = g.copy()
        g.thumbnail((1024, 1024), Image.LANCZOS)
    a = np.asarray(g, dtype=np.float32)
    if a.shape[0] < 3 or a.shape[1] < 3:
        return 0.0
    lap = a[1:-1, :-2] + a[1:-1, 2:] + a[:-2, 1:-1] + a[2:, 1:-1] - 4 * a[1:-1, 1:-1]
    return float(lap.var())


def _is_mono(st: dict, prof: dict | None = None) -> bool:
    mono = (prof or {}).get("mono") or {"chroma_mean": 4.0, "chroma_p95": 8.0}
    return st["chroma_mean"] < float(mono["chroma_mean"]) and st["chroma_p95"] < float(mono["chroma_p95"])


def _frames(path: Path, fracs) -> list:
    """Khung clip ở các tỉ lệ thời lượng (ffprobe + ffmpeg -> PNG qua pipe)."""
    if FRAMES is not None:
        return list(FRAMES(path, fracs))
    import io  # noqa: PLC0415
    from PIL import Image  # noqa: PLC0415
    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                        capture_output=True, text=True, timeout=60)
    dur = float((pr.stdout or "0").strip() or 0)
    out = []
    for fr in fracs:
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{dur * fr:.3f}", "-i", str(path), "-frames:v", "1",
                            "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, timeout=120)
        if r.returncode == 0 and r.stdout:
            out.append(Image.open(io.BytesIO(r.stdout)).convert("RGB"))
    return out


def measure(path: Path, prof: dict | None = None) -> dict | None:
    """Số đo màu: ảnh thu về 256 px; clip = trung vị 5 khung 10/30/50/70/90 %.
    -> {"mean":[L,a,b], "std":[..], "chroma_mean", "chroma_p95", "mono", "sharp", "w", "h", "kind"}; lỗi -> None."""
    try:
        import numpy as np  # noqa: PLC0415
        from PIL import Image  # noqa: PLC0415
        path = Path(path)
        key = (str(path), path.stat().st_size, path.stat().st_mtime_ns, json.dumps((prof or {}).get("mono")))
        if key in _MEASURE:
            return dict(_MEASURE[key])
        video = path.suffix.lower() in VIDEO_EXT
        if video:
            ims = _frames(path, (0.1, 0.3, 0.5, 0.7, 0.9))
            if not ims:
                return None
        else:
            with Image.open(path) as im0:
                im0.draft("RGB", (1024, 1024))
                ims = [im0.convert("RGB")]
        w, h = ims[0].size
        if not video:
            with Image.open(path) as im0:
                w, h = im0.size
        per, sharp = [], []
        for im in ims:
            sharp.append(_sharp(im))
            t = im.copy()
            t.thumbnail((256, 256), Image.BILINEAR)
            per.append(_stats(np.asarray(t)))
        med = lambda xs: float(np.median(xs))  # noqa: E731
        st = {"mean": [round(med([p["mean"][c] for p in per]), 3) for c in range(3)],
              "std": [round(med([p["std"][c] for p in per]), 3) for c in range(3)],
              "chroma_mean": round(med([p["chroma_mean"] for p in per]), 3),
              "chroma_p95": round(med([p["chroma_p95"] for p in per]), 3),
              "sharp": round(med(sharp), 1), "w": int(w), "h": int(h), "kind": "video" if video else "image"}
        st["mono"] = _is_mono(st, prof)
        _MEASURE[key] = dict(st)
        return st
    except Exception as e:  # noqa: BLE001
        print(f"  ! tone: đo {Path(path).name} lỗi ({type(e).__name__}: {str(e)[:80]})", file=sys.stderr)
        return None


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def params(stats: dict, prof: dict, mode: str = "std", source: str = "", seed: int = 0) -> dict:
    """Tham số hàm màu cho một asset (công thức §4.1). Mode lạ -> ValueError."""
    if mode not in MODES:
        raise ValueError(f"tone_mode lạ {mode!r} (có: {', '.join(MODES)})")
    ref, cl = prof["ref"], prof["clamp"]
    mu, sd = [float(x) for x in stats["mean"]], [float(x) for x in stats["std"]]
    archival = source in ARCHIVAL
    mono = bool(stats.get("mono"))
    grain = dict(prof.get("grain") or {})
    sigma, clip_sigma = float(grain.get("sigma", 0)), int(grain.get("clip_sigma", 0))
    tint = None
    if mode in ("std", "gentle"):
        st = prof["strength"] if mode == "std" else prof["gentle"]
        lim = float(cl["shift"] if mode == "std" else cl["gentle_shift"])
        lo, hi = cl["scale"] if mode == "std" else cl["gentle_scale"]
        lim_ab = lim
        if mode == "std" and prof.get("classes"):   # fs.2/bud.2: lực/kẹp theo lớp nguồn; gentle KHÔNG BAO GIỜ đổi (ảnh Phật)
            name = source_class(source)
            name = "archival" if name == "still" and mono else name
            c = prof["classes"].get(name) or {}
            st = c.get("strength") or st
            ccl = c.get("clamp") or {}
            lim = float(ccl.get("shift", lim))
            lim_ab = float(ccl.get("ab_shift", lim))
            lo, hi = ccl.get("scale") or (lo, hi)
        k = [float(st["L"]), float(st["ab"]), float(st["ab"])]
        lims = [lim, lim_ab, lim_ab]
        shift = [_clamp(k[c] * (float(ref["mean"][c]) - mu[c]), -lims[c], lims[c]) for c in range(3)]
        scale = [_clamp(1 + k[c] * (float(ref["std"][c]) / max(sd[c], 1e-3) - 1), float(lo), float(hi)) for c in range(3)]
        if stats["chroma_mean"] < float((prof.get("mono") or {}).get("chroma_mean", 4.0)) and not archival:
            scale[1] = scale[2] = 1.0   # ảnh đêm/sương gần xám (stock, AI): chỉ dịch, không khuếch đại nhiễu màu
        if mode == "gentle":
            sigma, clip_sigma = sigma * 0.6, int(round(clip_sigma * 0.6))
            if mono and archival:   # tượng/hiện vật chụp đen trắng: nửa sepia, L chỉ dịch (§4.3)
                sp = prof["sepia"]
                shift, scale = [shift[0], 0.0, 0.0], [1.0, 1.0, 1.0]
                tint = [float(sp["ab"][0]), float(sp["ab"][1]), float(sp["amount"]) * 0.5, float(sp["keep"])]
    else:
        blk = prof["sepia"] if mode == "sepia" else prof["memory"]
        lim = float(cl["shift"])
        shift = [_clamp(float(prof["strength"]["L"]) * (float(ref["mean"][0]) - mu[0]), -lim, lim), 0.0, 0.0]
        scale = [1.0, 1.0, 1.0]
        tint = [float(blk["ab"][0]), float(blk["ab"][1]), float(blk["amount"]), float(blk["keep"])]
        if mode == "memory":
            sigma, clip_sigma = float(blk.get("grain", sigma)), int(blk.get("clip_grain", 8))
    soften = 0.0
    sf = prof.get("soften") or {}
    if mode == "std" and source in (sf.get("sources") or ()) and float(stats.get("sharp") or 0) > float(sf.get("above", 1e18)):
        soften = round(min(float(sf.get("max_radius", 1.2)),
                           0.5 + 0.6 * math.log2(float(stats["sharp"]) / float(sf["above"]))), 3)
    return {"algo": ALGO, "mode": mode, "shift": [round(x, 4) for x in shift], "scale": [round(x, 4) for x in scale],
            "mu": [round(x, 4) for x in mu], "tint": tint, "soften": soften, "grain": round(sigma, 3),
            "clip_grain": clip_sigma, "seed": int(seed)}


def _apply_float(rgb, p: dict):
    """Hàm màu toàn cục THUẦN trên float 0–255 -> float 0–255 (không hạt, không làm mềm)."""
    import numpy as np  # noqa: PLC0415
    lab = rgb_to_lab(rgb)
    mu = np.asarray(p["mu"], dtype=np.float32)
    out = (lab - mu) * np.asarray(p["scale"], dtype=np.float32) + mu + np.asarray(p["shift"], dtype=np.float32)
    if p.get("tint"):
        ta, tb, amount, keep = (float(x) for x in p["tint"])
        w = np.clip(1.0 - np.abs(lab[..., 0] - 50.0) / 50.0, 0.0, 1.0) * amount   # nhuộm vùng trung tính, giữ đen/trắng sạch
        out[..., 1] = keep * lab[..., 1] + w * ta
        out[..., 2] = keep * lab[..., 2] + w * tb
    return lab_to_rgb(out)


def apply_array(rgb_uint8, p: dict):
    """Ảnh uint8 (h, w, 3) -> uint8 sau hàm màu (thuần, tất định)."""
    import numpy as np  # noqa: PLC0415
    return np.clip(np.rint(_apply_float(rgb_uint8, p)), 0, 255).astype(np.uint8)


# ---------------- file dẫn xuất ----------------
def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def derived_path(src_sha: str, tone_id: str, mode: str, ext: str, cls: str | None = None) -> Path:
    """Khoá = tone id (thư mục) + sha nguồn + mode (+ lớp nguồn với profile có `classes`): fs.1 và fs.2 không bao giờ đụng nhau."""
    return CACHE / str(tone_id) / src_sha[:2] / f"{src_sha}_{mode}{'_' + cls if cls else ''}.{ext.lstrip('.')}"


def write_cube(path: Path, p: dict, n: int = LUT_N) -> Path:
    """LUT 3D `.cube` (R chạy nhanh nhất) sinh từ CHÍNH `_apply_float` -> clip và ảnh tĩnh cùng một công thức."""
    import numpy as np  # noqa: PLC0415
    g = np.linspace(0.0, 1.0, n, dtype=np.float32)
    b, gg, r = np.meshgrid(g, g, g, indexing="ij")
    rgb = np.stack([r, gg, b], axis=-1).reshape(-1, 3) * 255.0
    out = _apply_float(rgb, p) / 255.0
    lines = [f"TITLE \"vieneu tone {p.get('mode')}\"", f"LUT_3D_SIZE {n}", "DOMAIN_MIN 0 0 0", "DOMAIN_MAX 1 1 1"]
    lines += [f"{x:.6f} {y:.6f} {z:.6f}" for x, y, z in out.tolist()]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _grain(arr, sigma: float, seed: int):
    """Hạt đơn sắc Gauss có seed, lưới "tương đương 1080 dòng" (cỡ hạt như nhau ở 1080p và 4K)."""
    import numpy as np  # noqa: PLC0415
    h, w = arr.shape[:2]
    if sigma <= 0:
        return arr
    cell = max(1, round(h / 1080))
    gh, gw = -(-h // cell), -(-w // cell)
    noise = np.random.default_rng(seed).standard_normal((gh, gw), dtype=np.float32) * np.float32(sigma)
    if cell > 1:
        noise = np.repeat(np.repeat(noise, cell, axis=0), cell, axis=1)
    noise = noise[:h, :w, None]
    return np.clip(np.rint(arr.astype(np.float32) + noise), 0, 255).astype(np.uint8)


def _tone_image(src: Path, out: Path, p: dict) -> None:
    import numpy as np  # noqa: PLC0415
    from PIL import Image, ImageFilter  # noqa: PLC0415
    with Image.open(src) as im0:
        orient = im0.getexif().get(0x0112)
        im = im0.convert("RGB")
    if im.height > MAX_H:
        im = im.resize((round(im.width * MAX_H / im.height), MAX_H), Image.LANCZOS)
    a = np.asarray(im)
    res = np.empty_like(a)
    for r0 in range(0, a.shape[0], 384):   # theo dải: ảnh lớn không tốn bộ nhớ gấp nhiều lần
        res[r0:r0 + 384] = apply_array(a[r0:r0 + 384], p)
    if p.get("soften"):
        res = np.asarray(Image.fromarray(res).filter(ImageFilter.GaussianBlur(float(p["soften"]) * res.shape[0] / 1080)))
    res = _grain(res, float(p.get("grain") or 0), int(p["seed"]))
    exif = Image.Exif()
    if orient:
        exif[0x0112] = orient
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(f"{out.stem}.part{os.getpid()}.jpg")
    Image.fromarray(res).save(part, "JPEG", quality=95, subsampling=0, exif=exif.tobytes())
    part.replace(out)


def _run(cmd: list[str], cwd: Path) -> int:
    if RUN_FFMPEG is not None:
        return int(RUN_FFMPEG(cmd))
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, timeout=1800).returncode


def ffmpeg_cmd(src: Path, part: Path, cube_name: str, p: dict, h: int) -> list[str]:
    vf = f"lut3d=file={cube_name}:interp=tetrahedral"
    if p.get("soften"):
        vf += f",gblur=sigma={float(p['soften']) * max(h, 1) / 1080:.3f}"
    if p.get("clip_grain"):
        vf += f",noise=c0s={int(p['clip_grain'])}:c0f=t:all_seed={int(p['seed']) % 2147483647}"
    vf += ",format=yuv420p"
    return ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-an", "-vf", vf, "-c:v", "libx264", "-preset", "medium",
            "-crf", "18", "-movflags", "+faststart", str(part)]


def _tone_video(src: Path, out: Path, p: dict, stats: dict) -> None:
    cube = write_cube(out.with_suffix(".cube"), p)
    part = out.with_name(f"{out.stem}.part{os.getpid()}.mp4").resolve()
    rc = _run(ffmpeg_cmd(src, part, cube.name, p, int(stats.get("h") or 1080)), cube.parent)   # cwd = thư mục cube: tên file
    if rc != 0 or not part.is_file():                                                       # không cần thoát ký tự filtergraph
        part.unlink(missing_ok=True)
        raise RuntimeError(f"ffmpeg trả {rc}")
    part.replace(out)


def _read_meta(out: Path) -> dict:
    try:
        return json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ensure(src: Path, tone_id: str, *, mode: str = "std", source: str = "") -> Path | None:
    """Bản dẫn xuất của `src` theo tone + mode (cache theo sha256 nguồn + ALGO; trúng cache -> os.utime cho hf_cleanup).
    Lỗi bất kỳ (file hỏng, thiếu numpy/ffmpeg, id lạ) -> None + một dòng stderr. Không bao giờ ném."""
    try:
        src = Path(src).resolve()   # ffmpeg chạy với cwd = thư mục .cube: đường dẫn nguồn phải tuyệt đối
        prof = profile(tone_id)
        sha = _sha(src)
        video = src.suffix.lower() in VIDEO_EXT
        cls = _cache_class(prof, source)
        out = derived_path(sha, tone_id, mode, "mp4" if video else "jpg", cls)
        m = _read_meta(out)
        if (out.is_file() and m.get("algo") == ALGO and m.get("src_sha256") == sha and m.get("source", "") == source
                and m.get("sha256") == _sha(out)):   # source đổi tham số (làm mềm stock, nửa sepia tư liệu) -> tính lại
            for f in (out, out.with_suffix(".json"), out.with_suffix(".cube")):
                if f.is_file():
                    os.utime(f)
            return out
        stats = measure(src, prof)
        if stats is None:
            return None
        p = params(stats, prof, mode, source, seed=int(sha[:8], 16))
        t0 = time.time()
        (_tone_video(src, out, p, stats) if video else _tone_image(src, out, p))
        after = measure(out, prof) if not video or RUN_FFMPEG is None else None
        meta = {"algo": ALGO, "tone": str(tone_id), "mode": mode, "source": source, **({"class": cls} if cls else {}),
                "src": src.name, "src_sha256": sha,
                "sha256": _sha(out), "stats_before": stats, "stats_after": after, "params": p,
                "seconds": round(time.time() - t0, 2), "w": (after or stats).get("w"), "h": (after or stats).get("h")}
        out.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        return out
    except Exception as e:  # noqa: BLE001
        print(f"  ! tone {Path(src).name} ({tone_id}/{mode}) lỗi ({type(e).__name__}: {str(e)[:80]}) -> giữ file gốc",
              file=sys.stderr)
        return None


def sidecar(src: Path, tone_id: str, mode: str = "std", source: str = "") -> dict | None:
    """Sidecar của bản dẫn xuất đã có (không tính); không có -> None. Cổng `look_lech_tong` đọc ở đây."""
    try:
        src = Path(src)
        try:
            cls = _cache_class(profile(tone_id), source)
        except ValueError:
            return None
        out = derived_path(_sha(src), tone_id, mode, "mp4" if src.suffix.lower() in VIDEO_EXT else "jpg", cls)
        m = _read_meta(out)
        return m or None
    except OSError:
        return None


def with_edit(credit, out: Path, meta: dict | None = None):
    """Credit mới có evidence ghi bản chỉnh (`edits`, `modifications`, `file.toned`). Credit không có evidence -> giữ."""
    from hf_evidence import Credit, _rel  # noqa: PLC0415
    ev = getattr(credit, "evidence", None)
    if not isinstance(ev, dict):
        return credit
    m = meta if meta is not None else _read_meta(Path(out))
    p = m.get("params") or {}
    mods = ["color", "grain"] + (["soften"] if p.get("soften") else [])
    ev = json.loads(json.dumps(ev))
    ev["edits"] = list(dict.fromkeys([*(ev.get("edits") or []), f"tone:{m.get('tone')}:{m.get('mode')}"]))
    ev["modifications"] = list(dict.fromkeys([*(ev.get("modifications") or []), *mods]))
    ev.setdefault("file", {})["toned"] = {"local": _rel(Path(out)), "local_sha256": m.get("sha256"), "tone": m.get("tone"),
                                          "mode": m.get("mode"), "shift": p.get("shift"), "scale": p.get("scale")}
    return Credit(str(credit), ev)


def for_render(src: Path, credit, media: dict, source: str = ""):
    """Bridge: spec có `tone` -> (bản dẫn xuất, Credit có edit). Bản dẫn xuất thường đã có từ lúc fill/prepare (chỉ tra
    cache); thiếu thì tính lại. Không tính được -> (file gốc, credit) + cảnh báo stderr, không ném."""
    tone_id = (media or {}).get("tone")
    if not tone_id or not isinstance(tone_id, str):
        return src, credit
    mode = (media or {}).get("tone_mode") or "std"
    out = ensure(Path(src), tone_id, mode=mode, source=source)
    if out is None:
        print(f"  ! tone: {Path(src).name} không chỉnh được -> render file gốc", file=sys.stderr)
        return src, credit
    return out, with_edit(credit, out)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) not in (2, 3):
        print("dùng: hf_tone.py <file> <tone_id> [std|gentle|sepia|memory]")
        return 2
    out = ensure(Path(args[0]), args[1], mode=args[2] if len(args) == 3 else "std")
    if out is None:
        return 1
    m = _read_meta(out)
    print(f"{out}\n  trước {m['stats_before']['mean']} -> sau {(m.get('stats_after') or {}).get('mean')}  "
          f"shift {m['params']['shift']} scale {m['params']['scale']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

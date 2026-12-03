"""Phóng to 2× ảnh tĩnh công cộng nhỏ bằng Real-ESRGAN x2plus cục bộ (PO 04/12).

Luật (tools/long/rebalance_config.py): chỉ ảnh cộng đồng/công cộng có cạnh dài trong [PUBLIC_UPSCALE_MIN, 1600), đúng 2×
(không bao giờ hơn), không cho vai có mặt người (CHAR/REACT). Sau khi phóng, `media_plan` kiểm lại cỡ + dHash như ảnh thường;
ở đây chỉ thêm chốt chống nhoè rẻ: phương sai Laplace (xám, thu về cạnh dài 1024) dưới ngưỡng -> bỏ.

Mô hình: RealESRGAN_x2plus.pth (BSD-3, github.com/xinntao/Real-ESRGAN v0.2.1), nạp bằng `spandrel`, chạy MPS (Apple) ->
CUDA -> CPU. Trọng số tải một lần bằng `--fetch-weights` về `chunks_cache/models/` (ngoài git), ghim sha256. Thiếu
spandrel/torch/trọng số hoặc lỗi bất kỳ -> `upscale()` trả None (không ném): `fill` giữ sàn 1600 như cũ. Lúc render, plan có
`upscale` mà thiếu bản phóng -> UpscaleMissing (to), không lặng lẽ dùng ảnh nhỏ.

Bản phóng nằm cạnh ảnh gốc: `<stem>_up2x.jpg` + `<stem>_up2x.json` (model, sha256 nguồn/kết quả, độ nét, thời gian).
Bằng chứng (`hf_evidence`) của ảnh dùng bản phóng được thêm `edits: ["upscale_2x_realesrgan"]` và cùng mục trong
`modifications` -> mô tả của ảnh CC BY / BY-SA ghi "đã phóng to".

    .venv/bin/python tools/long/upscale_still.py --fetch-weights     # tải trọng số một lần (đường tự động không tải)
    .venv/bin/python tools/long/upscale_still.py in.jpg out.jpg      # xem trước (Lead)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL_DIR = Path(os.environ.get("VIETNEU_MODEL_DIR") or ROOT / "chunks_cache" / "models")
WEIGHTS = {"name": "RealESRGAN_x2plus.pth",
           "url": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth",
           "sha256": "49fafd45f8fd7aa8d31ab2a22d14d91b536c34494a5cfe31eb5d89c2fa266abb", "licence": "BSD-3-Clause"}
EDIT = "upscale_2x_realesrgan"
SUFFIX = "_up2x"
SCALE = 2
UPSCALER = None          # test: callable(PIL.Image) -> PIL.Image (thay mô hình; không cần torch/trọng số)
_STATE: dict = {}        # {"model": ..., "device": ..., "error": str}


def upscaled_path(src: Path) -> Path:
    src = Path(src)
    return src.with_name(f"{src.stem}{SUFFIX}.jpg")


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def weights_path(download: bool = False) -> Path | None:
    """Đường dẫn trọng số đã kiểm sha256; thiếu thì tải CHỈ khi download=True (CLI `upscale_still.py --fetch-weights`).
    Sai sha -> đổi tên `.bad`, None. Đường tự động (`fill`, render) không bao giờ gọi mạng."""
    p = MODEL_DIR / WEIGHTS["name"]
    if not p.is_file() and download:
        try:
            MODEL_DIR.mkdir(parents=True, exist_ok=True)
            part = p.with_suffix(".part")
            with urllib.request.urlopen(WEIGHTS["url"], timeout=120) as r, open(part, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            part.replace(p)
        except Exception as e:  # noqa: BLE001
            _STATE["error"] = f"tải trọng số lỗi: {e}"
            return None
    if not p.is_file():
        return None
    key = (str(p), p.stat().st_size, p.stat().st_mtime)
    if _STATE.get("weights_ok") == key:
        return p
    if _sha(p) != WEIGHTS["sha256"]:
        _STATE["error"] = "sha256 trọng số sai"
        p.rename(p.with_suffix(".bad"))
        return None
    _STATE["weights_ok"] = key
    return p


def _model():
    if "model" in _STATE:
        return _STATE["model"]
    _STATE["model"] = None
    try:
        import spandrel  # noqa: PLC0415
        import torch  # noqa: PLC0415
        w = weights_path(download=False)
        if w is None:
            _STATE.setdefault("error", "thiếu trọng số (chạy upscale_still.py --fetch-weights)")
            return None
        desc = spandrel.ModelLoader().load_from_file(str(w))
        if int(getattr(desc, "scale", 0)) != SCALE:
            _STATE["error"] = f"mô hình scale {desc.scale} != {SCALE}"
            return None
        dev = ("mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu")
        desc.model.eval().to(dev)
        _STATE["model"], _STATE["device"] = desc.model, dev
    except Exception as e:  # noqa: BLE001  thiếu spandrel/torch, file hỏng...
        _STATE["error"] = f"{type(e).__name__}: {e}"
    return _STATE["model"]


def available() -> bool:
    """Phóng to dùng được: hook test, hoặc spandrel + torch cài sẵn + trọng số có sẵn đúng sha256. Kiểm nhẹ: không gọi mạng,
    không nạp torch/mô hình (mô hình chỉ nạp khi `upscale()` thật sự chạy)."""
    if UPSCALER is not None:
        return True
    import importlib.util  # noqa: PLC0415
    try:
        if importlib.util.find_spec("spandrel") is None or importlib.util.find_spec("torch") is None:
            return False
    except (ImportError, ValueError):   # module giả trong sys.modules (test khác thay torch) -> coi như không có
        return False
    return weights_path(download=False) is not None


def _run_model(im):
    import numpy as np  # noqa: PLC0415
    import torch  # noqa: PLC0415
    from PIL import Image  # noqa: PLC0415
    model, dev = _model(), _STATE.get("device", "cpu")
    if model is None:
        raise RuntimeError(_STATE.get("error") or "mô hình không sẵn sàng")
    x = torch.from_numpy(np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0).permute(2, 0, 1)[None]
    h, w = x.shape[2], x.shape[3]
    # x2plus dùng pixel_unshuffle(2): cạnh lẻ (AIC 843 px) -> đệm phản chiếu 1 px rồi cắt lại đúng 2× cỡ gốc
    ph, pw = h % 2, w % 2
    if ph or pw:
        x = torch.nn.functional.pad(x, (0, pw, 0, ph), mode="reflect")
    with torch.no_grad():
        try:
            y = model(x.to(dev))
        except RuntimeError:
            if dev == "cpu":
                raise
            # lỗi riêng của MPS/CUDA (hết bộ nhớ, op chưa hỗ trợ): chạy lại ảnh NÀY trên CPU, thiết bị giữ nguyên cho ảnh sau
            model.to("cpu")
            try:
                y = model(x)
            finally:
                model.to(dev)
    y = y[:, :, : h * SCALE, : w * SCALE]
    a = (y[0].clamp(0, 1).permute(1, 2, 0).float().cpu().numpy() * 255.0).round().astype("uint8")
    return Image.fromarray(a)


def sharpness(im) -> float:
    """Phương sai Laplace 4-lân-cận trên ảnh xám đã thu về cạnh dài 1024 (so được giữa ảnh khác cỡ). Cao = nét."""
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


def upscale(src: Path, dst: Path | None = None, *, min_sharpness: float = 0.0, force: bool = False) -> Path | None:
    """Phóng đúng 2× -> `dst` (mặc định `<stem>_up2x.jpg` cạnh gốc, có cache theo sha256 nguồn). Không sẵn sàng / lỗi /
    nhoè (độ nét < min_sharpness) -> None. Không bao giờ ném."""
    from PIL import Image  # noqa: PLC0415
    src = Path(src)
    dst = Path(dst) if dst else upscaled_path(src)
    meta = dst.with_suffix(".json")
    try:
        src_sha = _sha(src)
        if not force and dst.is_file() and meta.is_file():
            m = json.loads(meta.read_text(encoding="utf-8"))
            if m.get("src_sha256") == src_sha and m.get("sha256") == _sha(dst):   # cache đúng nguồn, kết quả không bị sửa
                return dst if float(m.get("sharpness") or 0) >= min_sharpness else None
        if not available():
            return None
        with Image.open(src) as im0:
            im = im0.convert("RGB")
        t0 = time.time()
        out = UPSCALER(im) if UPSCALER is not None else _run_model(im)
        secs = round(time.time() - t0, 2)
        if out.size != (im.size[0] * SCALE, im.size[1] * SCALE):
            out = out.resize((im.size[0] * SCALE, im.size[1] * SCALE), Image.LANCZOS)
        sh = round(sharpness(out), 1)
        dst.parent.mkdir(parents=True, exist_ok=True)
        out.save(dst, quality=92)
        meta.write_text(json.dumps({"edit": EDIT, "model": WEIGHTS["name"], "weights_sha256": WEIGHTS["sha256"],
                                    "weights_licence": WEIGHTS["licence"], "scale": SCALE, "src": src.name,
                                    "src_sha256": src_sha, "src_w": im.size[0], "src_h": im.size[1], "w": out.size[0],
                                    "h": out.size[1], "sha256": _sha(dst), "sharpness": sh, "seconds": secs,
                                    "device": "hook" if UPSCALER is not None else _STATE.get("device")},
                                   ensure_ascii=False, indent=1), encoding="utf-8")
        if sh < min_sharpness:
            print(f"  ! phóng to {src.name}: nhoè (độ nét {sh} < {min_sharpness}) -> bỏ", file=sys.stderr)
            return None
        return dst
    except Exception as e:  # noqa: BLE001
        print(f"  ! phóng to {src.name} lỗi ({type(e).__name__}: {str(e)[:80]}) -> bỏ", file=sys.stderr)
        return None


def with_edit(credit, up: Path):
    """Credit mới có evidence ghi bản phóng (`edits`, `modifications`, `file.upscaled`). Credit không có evidence -> giữ."""
    from hf_evidence import Credit, _rel  # noqa: PLC0415
    ev = getattr(credit, "evidence", None)
    if not isinstance(ev, dict):
        return credit
    ev = json.loads(json.dumps(ev))
    ev["edits"] = list(dict.fromkeys([*(ev.get("edits") or []), EDIT]))
    ev["modifications"] = list(dict.fromkeys([*(ev.get("modifications") or []), EDIT]))
    m = {}
    try:
        m = json.loads(Path(up).with_suffix(".json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    ev.setdefault("file", {})["upscaled"] = {"local": _rel(Path(up)), "local_sha256": m.get("sha256"), "w": m.get("w"),
                                             "h": m.get("h"), "model": WEIGHTS["name"], "scale": SCALE}
    return Credit(str(credit), ev)


class UpscaleMissing(ValueError):
    """Plan đòi bản phóng mà không có (và không phóng được) lúc render: dừng to, không lặng lẽ dùng ảnh nhỏ."""


def ready_upscaled(src: Path) -> Path | None:
    """Bản phóng đã có từ lúc `fill` (cạnh `src`, sidecar khớp sha256 nguồn và sha256 kết quả) -> đường dẫn; khác -> None."""
    src = Path(src)
    up = upscaled_path(src)
    try:
        m = json.loads(up.with_suffix(".json").read_text(encoding="utf-8"))
        return up if up.is_file() and m.get("src_sha256") == _sha(src) and m.get("sha256") == _sha(up) else None
    except (OSError, ValueError):
        return None


def for_render(src: Path, credit, media: dict, *, min_edge: int = 800, max_edge: int = 1600, min_sharpness: float = 0.0):
    """Bridge: spec có `upscale` -> (bản phóng, Credit có edit). Bản phóng là asset đã tạo lúc `fill` (cache theo sha256,
    nằm cạnh ảnh gốc trong chunks_cache/<nguồn>/, hf_cleanup không dọn) nên render không cần mô hình. Ảnh gốc đã đủ lớn
    (≥ max_edge) -> dùng gốc, không phóng. Thiếu bản phóng: phóng lại nếu mô hình có VÀ cạnh dài trong [min_edge, max_edge);
    không thì UpscaleMissing (bridge -> HyperFramesError), không bao giờ lặng lẽ render ảnh nhỏ."""
    if not (media or {}).get("upscale"):
        return src, credit
    from PIL import Image  # noqa: PLC0415
    with Image.open(src) as im:
        edge = max(im.size)
    if edge >= max_edge:
        return src, credit
    up = ready_upscaled(Path(src))
    if up is None:
        if not min_edge <= edge < max_edge:
            raise UpscaleMissing(f"{Path(src).name}: cạnh dài {edge} px ngoài khoảng phóng [{min_edge}, {max_edge})")
        up = upscale(Path(src), min_sharpness=min_sharpness)
    if up is None:
        raise UpscaleMissing(f"{Path(src).name}: plan cần bản phóng 2× nhưng không có và không phóng được "
                             f"({_STATE.get('error') or 'mô hình không sẵn sàng'}); chạy lại `media_plan.py fill --online` "
                             "trên máy có mô hình hoặc `upscale_still.py --fetch-weights`")
    return up, with_edit(credit, up)


def main(argv: list[str] | None = None) -> int:
    from PIL import Image  # noqa: PLC0415
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--fetch-weights"]:
        p = weights_path(download=True)
        print(f"trọng số: {p}" if p else f"không tải được: {_STATE.get('error')}")
        return 0 if p else 1
    if len(args) != 2:
        print("dùng: upscale_still.py <vào.jpg> <ra.jpg>  |  upscale_still.py --fetch-weights")
        return 2
    src, dst = Path(args[0]), Path(args[1])
    with Image.open(src) as im:
        w, h = im.size
    t0 = time.time()
    out = upscale(src, dst, force=True)
    if out is None:
        print(f"không phóng được: {_STATE.get('error') or 'xem log'}")
        return 1
    m = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    print(f"{src.name} {w}x{h} -> {m['w']}x{m['h']} ({m['device']}, mô hình {m['seconds']} s, tổng {time.time() - t0:.1f} s, "
          f"độ nét {m['sharpness']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

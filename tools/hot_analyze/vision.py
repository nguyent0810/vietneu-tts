"""Hàm hình ảnh dùng chung (thumbnail + khung hình video). numpy bắt buộc; cv2 / pytesseract / PIL tuỳ chọn."""
from __future__ import annotations

import numpy as np

from .common import have, optional_import, sanitize

OCR_MIN_CONF = 60


class Unavailable(RuntimeError):
    """Thiếu thư viện/chương trình tuỳ chọn -> chỉ số null kèm lý do."""


def cv2():
    return optional_import("cv2")


def load_rgb(path: str) -> np.ndarray:
    c = cv2()
    if c is not None:
        bgr = c.imread(str(path), c.IMREAD_COLOR)
        if bgr is None:
            raise ValueError("không đọc được ảnh (file hỏng hoặc định dạng lạ)")
        return bgr[:, :, ::-1].copy()
    pil = optional_import("PIL.Image")
    if pil is None:
        raise Unavailable("thiếu cả opencv lẫn Pillow để đọc ảnh")
    try:
        with pil.open(path) as im:
            return np.asarray(im.convert("RGB")).copy()
    except OSError as e:
        raise ValueError("không đọc được ảnh (file hỏng hoặc định dạng lạ)") from e


def resize(img: np.ndarray, w: int, h: int, up: bool = False) -> np.ndarray:
    c = cv2()
    if c is not None:
        interp = c.INTER_CUBIC if up else c.INTER_AREA
        return c.resize(img, (w, h), interpolation=interp)
    pil = optional_import("PIL.Image")
    if pil is None:
        raise Unavailable("thiếu opencv/Pillow để đổi cỡ ảnh")
    return np.asarray(pil.fromarray(img).resize((w, h), pil.BICUBIC if up else pil.BOX))


def luma(img: np.ndarray) -> np.ndarray:
    f = img.astype(np.float32)
    return 0.299 * f[..., 0] + 0.587 * f[..., 1] + 0.114 * f[..., 2]


def saturation(img: np.ndarray) -> np.ndarray:
    """S của HSV (0..1): (max-min)/max, max=0 -> 0."""
    f = img.astype(np.float32)
    mx, mn = f.max(axis=-1), f.min(axis=-1)
    return np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0.0)


def colorfulness(img: np.ndarray) -> float:
    """Hasler & Süsstrunk (2003): ~0 xám, > 60 rất rực."""
    f = img.astype(np.float32)
    rg = f[..., 0] - f[..., 1]
    yb = 0.5 * (f[..., 0] + f[..., 1]) - f[..., 2]
    return float(np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean()))


def warmth(img: np.ndarray) -> float:
    """(R trung bình - B trung bình)/255: > 0 ấm, < 0 lạnh (thô, không phải nhiệt độ màu thật)."""
    f = img.astype(np.float32)
    return float((f[..., 0].mean() - f[..., 2].mean()) / 255.0)


def kmeans_colors(img: np.ndarray, k: int = 3, iters: int = 20, seed: int = 0, sample: int = 4096) -> list[dict]:
    """Màu chủ đạo: k-means trên tối đa `sample` điểm ảnh, khởi tạo k-means++ seed cố định -> tất định."""
    px = img.reshape(-1, 3).astype(np.float32)
    rng = np.random.default_rng(seed)
    if len(px) > sample:
        px = px[rng.choice(len(px), sample, replace=False)]
    k = max(1, min(k, len(np.unique(px, axis=0))))
    centers = [px[rng.integers(len(px))]]
    for _ in range(1, k):
        d2 = np.min(((px[:, None, :] - np.array(centers)[None]) ** 2).sum(-1), axis=1).astype(np.float64)
        s = float(d2.sum())
        p = None
        if s > 0:   # float64 + chuẩn hoá lại: choice() đòi tổng xác suất đúng 1 (float32 lệch ~1e-6 -> ValueError)
            p = d2 / s
            p /= p.sum()
        centers.append(px[rng.choice(len(px), p=p)])
    c = np.array(centers)
    for _ in range(iters):
        lab = np.argmin(((px[:, None, :] - c[None]) ** 2).sum(-1), axis=1)
        new = np.array([px[lab == i].mean(0) if np.any(lab == i) else c[i] for i in range(k)])
        if np.allclose(new, c, atol=0.5):
            c = new
            break
        c = new
    lab = np.argmin(((px[:, None, :] - c[None]) ** 2).sum(-1), axis=1)
    out = []
    for i in range(k):
        share = float(np.mean(lab == i))
        r, g, b = (int(round(v)) for v in np.clip(c[i], 0, 255))
        out.append({"hex": f"#{r:02x}{g:02x}{b:02x}", "share": round(share, 3)})
    return sorted(out, key=lambda d: -d["share"])


def center_edge_share(img: np.ndarray) -> float | None:
    """Tỉ lệ năng lượng biên (gradient) nằm trong ô giữa (50% rộng x 50% cao = 25% diện tích). 0.25 = đều khắp;
    càng cao càng dồn vào một chủ thể ở giữa."""
    g = luma(img)
    gy, gx = np.gradient(g)
    mag = np.hypot(gx, gy)
    tot = float(mag.sum())
    if tot <= 0:
        return None
    h, w = g.shape
    return float(mag[h // 4: h - h // 4, w // 4: w - w // 4].sum() / tot)


def faces(img: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Khuôn mặt nhìn thẳng (Haar cascade của opencv). Thiếu cv2 -> Unavailable."""
    c = cv2()
    if c is None:
        raise Unavailable("thiếu opencv-python-headless")
    path = getattr(getattr(c, "data", None), "haarcascades", None)
    if not path:
        raise Unavailable("opencv không kèm haarcascades")
    casc = c.CascadeClassifier(path + "haarcascade_frontalface_default.xml")
    if casc.empty():
        raise Unavailable("không nạp được haarcascade_frontalface_default.xml")
    gray = c.cvtColor(np.ascontiguousarray(img), c.COLOR_RGB2GRAY)
    m = max(24, int(0.05 * min(gray.shape)))
    found = casc.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(m, m))
    return [tuple(int(v) for v in f) for f in (found if len(found) else [])]


def _clean_word(w: str) -> str:
    return w.strip(" \t\n.,;:!?\"'“”‘’()[]{}|-–—_*·•")


def ocr_words(img: np.ndarray, lang: str = "vie+eng", psm: int = 11, min_conf: int = OCR_MIN_CONF) -> list[dict]:
    """[{text, conf, box:(x,y,w,h)}] chữ tesseract đọc được với độ tin >= min_conf và >= 2 ký tự chữ/số (hoặc 1 chữ số).
    Thiếu pytesseract / tesseract / gói ngôn ngữ -> Unavailable."""
    pt = optional_import("pytesseract")
    if pt is None:
        raise Unavailable("thiếu pytesseract")
    if not have("tesseract"):
        raise Unavailable("thiếu chương trình tesseract (apt install tesseract-ocr tesseract-ocr-vie)")
    pil = optional_import("PIL.Image")
    if pil is None:
        raise Unavailable("thiếu Pillow")
    try:
        d = pt.image_to_data(pil.fromarray(img), lang=lang, config=f"--psm {psm}", output_type=pt.Output.DICT)
    except Exception as e:  # noqa: BLE001 — TesseractError (thiếu traineddata ...)
        raise Unavailable(f"tesseract lỗi: {sanitize(str(e))[:120]}") from e
    out = []
    for i, raw in enumerate(d.get("text", [])):
        w = _clean_word(raw or "")
        try:
            conf = float(d["conf"][i])
        except (TypeError, ValueError):
            conf = -1
        alnum = sum(ch.isalnum() for ch in w)
        if conf < min_conf or not (alnum >= 2 or (alnum == 1 and w.isdigit())):
            continue
        out.append({"text": w, "conf": conf, "box": (int(d["left"][i]), int(d["top"][i]), int(d["width"][i]),
                                                     int(d["height"][i]))})
    return out


def boxes_area_share(boxes, w: int, h: int) -> float:
    """Diện tích hợp các ô chữ / diện tích ảnh (tô mặt nạ nên ô chồng nhau không đếm hai lần)."""
    if not boxes or w <= 0 or h <= 0:
        return 0.0
    mask = np.zeros((h, w), dtype=bool)
    for x, y, bw, bh in boxes:
        mask[max(0, y): min(h, y + bh), max(0, x): min(w, x + bw)] = True
    return float(mask.mean())

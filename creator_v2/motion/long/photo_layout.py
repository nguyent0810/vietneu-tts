"""Bố cục ảnh theo tỉ lệ khung + vùng an toàn của mặt (#532).

Vấn đề gốc (chủ kênh 25/11/2026, HKV): `B.photo` trải mọi ảnh tràn 16:9 (cover) nên chân dung bị cắt mặt. PR #533 chỉ vá nhanh
(ảnh w/h < 1.25 luôn vào khung). Module này làm đủ bảng tỉ lệ, KHÔNG cần trình duyệt để chọn và kiểm:

    w/h >= 2.0     "wide"    tràn khung, lia ngang chậm về phía tiêu điểm
    1.6 .. 2.0     "cover"   tràn khung (như cũ), Ken Burns theo tiêu điểm
    1.25 .. 1.6    "cover"   tràn khung, zoom <= 6%; nếu mặt không an toàn khi cắt 16:9 -> "framed"
    0.8 .. 1.25    "framed"  khung giấy giữa màn trên nền mờ của chính ảnh
    < 0.8          "tilt"    khung dọc, ảnh trượt dọc từ chân lên mặt (thay cho zoom)

Thêm (#532 phần 2), cả hai chỉ do người viết cảnh chọn, không tự gán:
    "triptych"  2-3 ảnh dọc cạnh nhau (`imgs` = [khoá, ...], `img` = khoá đầu): ba khung giấy, mỗi ảnh cắt đúng quanh mặt (`tri`)
    "parallax"  ảnh ngang 2.5D: dùng lại cơ chế `depth` (cinematic_v3.py + cine_v3.js, PNG tách chủ thể trong output/long/<t>/depth);
                cần spec `"cinematic": "v3"`, không có thì chạy như "cover" (và cổng cảnh báo)

Chỉ chạy khi spec bật `"photo_layout": "auto"`; không bật thì cảnh photo ra đúng như trước (chủ kênh duyệt showreel rồi mới
bật mặc định). Người viết cảnh luôn ép được bằng `layout` trong cảnh: "cover" | "framed" | "tilt" | "wide".

Mặt: `img/<khoá>.json` có `face_box` = [x0, y0, x1, y1] (0..1 theo ảnh) do `ensure_face_box` ghi (YuNet qua cv2.FaceDetectorYN, mô hình tải lần đầu có sha256; Haar nếu OpenCV còn cascade; có cache sidecar;
người viết ghi tay được, hoặc `face_skip`: true để khỏi dò);
cổng `check` báo LỖI khi mặt rơi ra ngoài vùng nhìn thấy ở BẤT KỲ thời điểm nào của cảnh (tính cả zoom/cam/lia/tilt)
với lề >= 8% cỡ mặt, và CẢNH BÁO khi ảnh < 1000 px bị phóng > 1.5x.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

W, H = 1920, 1080
LAYOUTS = ("cover", "framed", "tilt", "wide", "triptych", "parallax")
MARGIN = 0.08            # lề quanh mặt, theo cỡ mặt
COVER_ZOOM = 0.12        # độ zoom tối đa của cảnh photo tràn khung cũ (move in/out/pan)
NEAR_43_ZOOM = 0.06      # 4:3 .. 3:2: zoom <= 6%
PAN_PX = 60              # move "pan" cũ lệch +-60 px
WIDE_SPEED = 60.0        # px/giây khi lia ngang "wide"
TILT_WIN = (620, 760)    # cửa sổ ảnh dọc trong khung (px)
TRI_H, TRI_AREA, TRI_GAP, TRI_MAX_W = 780, 1700, 36, 560   # triptych: cao ô, bề rộng vùng, khe, rộng tối đa một ô (px)
PARALLAX_ZOOM, PARALLAX_PAN = 0.17, 56                      # lớp trước của cine_v3.js phóng 1.17 và trôi +-40 px (dư lề)
CAM_EXTENT = {           # (scale tối đa, |x| px, |y| px) của bảng CAM trong casewide.js
    "push_in": (1.16, 0, 0), "pull_out": (1.16, 0, 0), "dolly": (1.15, 36, 0), "pan": (1.12, 90, 0), "tilt_up": (1.12, 0, 56)}


def ratio_class(w: float, h: float) -> str:
    r = w / h
    return "superwide" if r >= 2.0 else "landscape" if r >= 1.6 else "classic" if r >= 1.25 else "square" if r >= 0.8 else "portrait"


def _cover_region(w: int, h: int, focus: tuple[float, float], zoom: float, tx: float = 0.0, ty: float = 0.0):
    """Vùng ảnh (0..1) còn thấy ở trường hợp xấu nhất khi phủ kín 16:9, phóng `zoom` quanh tiêu điểm và lệch +-tx/ty px."""
    k = max(W / w, H / h)
    iw, ih = w * k, h * k
    il, it = min(0.0, max(W - iw, W / 2 - focus[0] * iw)), min(0.0, max(H - ih, H / 2 - focus[1] * ih))
    ox, oy = il + focus[0] * iw, it + focus[1] * ih
    z = 1.0 + zoom
    x0, x1 = ox + (0 - ox) / z + tx / z, ox + (W - ox) / z - tx / z
    y0, y1 = oy + (0 - oy) / z + ty / z, oy + (H - oy) / z - ty / z
    return ((x0 - il) / iw, (y0 - it) / ih, (x1 - il) / iw, (y1 - it) / ih)


def _inside(face, region, margin: float = MARGIN) -> bool:
    fw, fh = face[2] - face[0], face[3] - face[1]
    return (face[0] - margin * fw >= region[0] - 1e-9 and face[1] - margin * fh >= region[1] - 1e-9
            and face[2] + margin * fw <= region[2] + 1e-9 and face[3] + margin * fh <= region[3] + 1e-9)


def _focus(scene: dict) -> tuple[float, float]:
    f = scene.get("focus")
    return (float(f[0]), float(f[1])) if isinstance(f, (list, tuple)) and len(f) == 2 else (0.5, 0.4)


def _cover_extent(scene: dict, zoom_base: float) -> tuple[float, float, float]:
    """(zoom, tx, ty) lớn nhất của cảnh cover: move/cam/zoom (camera_zoom) của cảnh."""
    zoom, tx, ty = zoom_base, (PAN_PX if scene.get("move") == "pan" else 0), 0
    cam = CAM_EXTENT.get(scene.get("cam") or "")
    if cam:
        zoom, tx, ty = max(zoom, cam[0] - 1), max(tx, cam[1]), max(ty, cam[2])
    z = scene.get("zoom")
    if isinstance(z, dict):
        zoom = max(zoom, float(z.get("z", 1.6)) - 1)
    return zoom, tx, ty


def wide_glide(meta: dict, scene: dict) -> tuple[float, float]:
    """Hai vị trí trái ảnh (px, trong [W-iw, 0]) mà "wide" lia từ-tới; tới = chỗ canh theo tiêu điểm. Lia không quá WIDE_SPEED px/s."""
    k = max(W / meta["w"], H / meta["h"])
    iw = meta["w"] * k
    fx = _focus(scene)[0]
    end = min(0.0, max(W - iw, W / 2 - fx * iw))
    dur = max(0.3, float(scene.get("t1", 0)) - float(scene.get("t0", 0)) + 0.3)
    travel = min(abs(end - (W - iw if fx < 0.5 else 0.0)), WIDE_SPEED * dur)
    start = end + travel if fx < 0.5 else end - travel      # bắt đầu ở phía xa tiêu điểm, đi về nó
    return (round(min(0.0, max(W - iw, start)), 1), round(end, 1))


def _tilt_geometry(meta: dict) -> tuple[float, float]:
    """(cao ảnh sau khi vừa bề rộng cửa sổ, phần cửa sổ nhìn thấy trên chiều cao ảnh)."""
    ih = meta["h"] * TILT_WIN[0] / meta["w"]
    return ih, min(1.0, TILT_WIN[1] / ih)


def tilt_range(meta: dict, face: list[float] | None) -> list[float]:
    """[bắt đầu, kết thúc] vị trí cửa sổ trượt (0 = sát đỉnh ảnh, 1 = sát chân). Kết thúc ở đầu; bắt đầu càng gần chân càng tốt
    nhưng mặt vẫn lọt cửa sổ ở CẢ HAI đầu (và mọi điểm giữa, vì cửa sổ liên tục)."""
    _ih, vis = _tilt_geometry(meta)
    if vis >= 1.0:
        return [0.0, 0.0]
    span = 1.0 - vis
    if not face:
        return [0.4, 0.0]
    fw, fh = face[2] - face[0], face[3] - face[1]
    top_max = face[1] - MARGIN * fh                      # đỉnh cửa sổ không được thấp hơn đỉnh mặt
    top_min = face[3] + MARGIN * fh - vis                # đáy cửa sổ không được cao hơn đáy mặt
    lo, hi = max(0.0, top_min), min(span, top_max)
    if lo > hi:                                          # mặt cao hơn cửa sổ: giữ nguyên ở chỗ nhìn được nhiều mặt nhất
        return [0.0, 0.0]
    return [round(hi / span, 3), round(lo / span, 3)]


def tri_panel_w(n: int) -> float:
    return min(float(TRI_MAX_W), (TRI_AREA - TRI_GAP * (n - 1)) / n)


def tri_anchor(meta: dict, face: list[float] | None, n: int) -> list[float]:
    """Vị trí cửa sổ cắt [ax, ay] (0 = sát trái/đỉnh ảnh, 1 = sát phải/chân) của một ô triptych (ảnh phủ kín ô, giữ mặt trong ô)."""
    pw = tri_panel_w(n)
    k = max(pw / meta["w"], TRI_H / meta["h"])
    vis = (min(1.0, pw / (meta["w"] * k)), min(1.0, TRI_H / (meta["h"] * k)))
    out = []
    for axis, v in enumerate(vis):
        if v >= 1.0:
            out.append(0.0)
            continue
        if face:
            fc = (face[axis] + face[axis + 2]) / 2
            start = fc - v / 2
        else:
            start = (0.0 if axis == 1 else (1 - v) / 2)   # không biết mặt: sát đỉnh (đầu người), giữa theo chiều ngang
        out.append(round(min(1.0, max(0.0, start / (1 - v))), 3))
    return out


def tri_visible(meta: dict, face: list[float], anchor: list[float], n: int) -> bool:
    pw = tri_panel_w(n)
    k = max(pw / meta["w"], TRI_H / meta["h"])
    vx, vy = min(1.0, pw / (meta["w"] * k)), min(1.0, TRI_H / (meta["h"] * k))
    x0, y0 = anchor[0] * (1 - vx), anchor[1] * (1 - vy)
    return _inside(face, (x0, y0, x0 + vx, y0 + vy))


def tri_keys(scene: dict) -> list[str]:
    keys = scene.get("imgs") if isinstance(scene.get("imgs"), list) else [scene.get("img")]
    return [k for k in keys if k]


def choose(meta: dict, scene: dict, face: list[float] | None = None) -> dict[str, Any]:
    """Cảnh photo -> các khoá layout cần gắn vào cảnh ({} = để engine chạy như cũ). Cảnh tự ghi `layout` thì giữ nguyên lựa chọn đó."""
    layout = scene.get("layout")
    cls = ratio_class(meta["w"], meta["h"])
    if layout is None:
        if "frame" in scene:                              # khoá cũ: frame true/false vẫn là lệnh của người viết
            layout = "framed" if scene["frame"] else "cover"
        elif cls == "superwide":
            layout = "wide"
        elif cls in ("square",):
            layout = "framed"
        elif cls == "portrait":
            layout = "tilt"
        elif cls == "classic":
            layout = "cover"
            if face and not _inside(face, _cover_region(meta["w"], meta["h"], _focus(scene), *_cover_extent(scene, NEAR_43_ZOOM))):
                layout = "framed"
        else:
            layout = "cover"
    out: dict[str, Any] = {"layout": layout}
    if layout == "parallax":
        out["depth"] = True                                # cinematic_v3.plan_depth tách chủ thể cho cảnh ép depth=True
    if layout == "cover" and cls == "classic":
        out["zmax"] = NEAR_43_ZOOM
    if layout == "wide":
        out["glide"] = list(wide_glide(meta, scene))
    if layout == "tilt":
        out["tilt"] = tilt_range(meta, face)
    return out


def _visible_ok(face, meta, scene) -> bool:
    layout = scene.get("layout")
    if layout == "framed" or (layout is None and scene.get("frame", meta["w"] / meta["h"] < 1.25)):
        cam = CAM_EXTENT.get(scene.get("cam") or "")
        if not cam:
            return True                                   # cả tấm ảnh nằm trong khung
        k = min((720 if scene.get("kin") else 1300) / meta["w"], 760 / meta["h"])   # cam phóng ảnh TRONG khung (cắt mép)
        z = cam[0]
        dx, dy = cam[1] / (meta["w"] * k), cam[2] / (meta["h"] * k)
        return _inside(face, (0.5 - 0.5 / z + dx / z, 0.5 - 0.5 / z + dy / z, 0.5 + 0.5 / z - dx / z, 0.5 + 0.5 / z - dy / z))
    if layout == "tilt":
        _ih, vis = _tilt_geometry(meta)
        span = 1.0 - vis
        t = scene.get("tilt") or tilt_range(meta, face)
        for o in t:
            top = o * span
            if not (face[1] - MARGIN * (face[3] - face[1]) >= top - 1e-9 and face[3] + MARGIN * (face[3] - face[1]) <= top + vis + 1e-9):
                return False
        return True
    if layout == "wide":                                   # không zoom/cam: chỉ cần mặt lọt ở hai đầu đường lia
        iw = meta["w"] * max(W / meta["w"], H / meta["h"])
        return all(_inside(face, (-il / iw, 0.0, (-il + W) / iw, 1.0)) for il in (scene.get("glide") or wide_glide(meta, scene)))
    if layout == "parallax":                               # lớp trước phóng 1.17 + trôi: vùng nhìn thấy hẹp hơn cover thường
        return _inside(face, _cover_region(meta["w"], meta["h"], _focus(scene), PARALLAX_ZOOM, PARALLAX_PAN))
    zoom, tx, ty = _cover_extent(scene, scene.get("zmax", COVER_ZOOM))
    return _inside(face, _cover_region(meta["w"], meta["h"], _focus(scene), zoom, tx, ty))


def check(ch: str, scenes: list[dict], imgs: dict[str, dict]) -> tuple[list[str], list[str]]:
    """(lỗi, cảnh báo) cho các cảnh photo đã có bố cục: mặt ra ngoài vùng nhìn thấy; ảnh nhỏ bị phóng lớn."""
    errors, warnings = [], []
    for i, sc in enumerate(scenes):
        if not isinstance(sc, dict) or sc.get("type") != "photo":
            continue
        meta = imgs.get(sc.get("img")) or {}
        if not (meta.get("w") and meta.get("h")):
            continue
        layout = sc.get("layout")
        if layout == "triptych":
            keys = tri_keys(sc)
            if not 2 <= len(keys) <= 3:
                errors.append(f"{ch}#{i} photo triptych: cần 2-3 ảnh trong `imgs`, đang có {len(keys)}")
                continue
            for j, key in enumerate(keys):
                m = imgs.get(key) or {}
                if not (m.get("w") and m.get("h")):
                    errors.append(f"{ch}#{i} photo triptych: ảnh {key} không có trong spec.imgs")
                    continue
                if m["w"] / m["h"] >= 1.0:
                    warnings.append(f"{ch}#{i} photo triptych {key}: ảnh {m['w']}x{m['h']} không phải ảnh dọc — bị cắt hai bên")
                sc_k = max(tri_panel_w(len(keys)) / m["w"], TRI_H / m["h"])
                if sc_k > 1.5 and max(m["w"], m["h"]) < 1000:
                    warnings.append(f"{ch}#{i} photo triptych {key}: ảnh {m['w']}x{m['h']} (<1000 px) bị phóng {sc_k:.1f}x — mờ khi lên màn")
                tri = sc.get("tri") or []
                if m.get("face_box") and j < len(tri) and not tri_visible(m, m["face_box"], tri[j], len(keys)):
                    errors.append(f"{ch}#{i} photo triptych {key}: vùng mặt rơi ra ngoài ô cắt — đổi ảnh hoặc chỉnh `tri`")
            continue
        if layout == "parallax" and meta["w"] / meta["h"] < 1.25:
            warnings.append(f"{ch}#{i} photo {sc.get('img')}: layout parallax chỉ hợp ảnh ngang (w/h >= 1.25); ảnh này chạy như cover")
        scale = None
        if layout in (None, "cover", "wide", "parallax") and not (layout is None and sc.get("frame", meta["w"] / meta["h"] < 1.25)):
            scale = max(W / meta["w"], H / meta["h"]) * (1 + (0 if layout == "wide" else PARALLAX_ZOOM if layout == "parallax" else _cover_extent(sc, sc.get("zmax", COVER_ZOOM))[0]))
        elif layout == "framed" or layout is None:
            fk = min(1300 / meta["w"], 760 / meta["h"])
            scale = fk * 1.04
        elif layout == "tilt":
            scale = TILT_WIN[0] / meta["w"]
        if scale and scale > 1.5 and max(meta["w"], meta["h"]) < 1000:
            warnings.append(f"{ch}#{i} photo {sc.get('img')}: ảnh {meta['w']}x{meta['h']} (<1000 px) bị phóng {scale:.1f}x — mờ khi lên màn")
        face = meta.get("face_box")
        if face and not _visible_ok(face, meta, sc):
            errors.append(f"{ch}#{i} photo {sc.get('img')}: vùng mặt {[round(v, 2) for v in face]} rơi ra ngoài khung nhìn thấy "
                          f"(layout {layout or 'cũ'}, focus/zoom/cam của cảnh) — đặt layout \"framed\" hoặc đổi focus/cam")
    return errors, warnings


def apply(ch: str, scenes: list[dict], imgs: dict[str, dict], spec: dict) -> tuple[list[str], list[str]]:
    """Gắn bố cục vào cảnh photo (chỉ khi spec.photo_layout == "auto" hoặc cảnh có `layout`), rồi chạy cổng. Trả (lỗi, cảnh báo)."""
    auto = spec.get("photo_layout") == "auto"
    for sc in scenes:
        if not isinstance(sc, dict) or sc.get("type") != "photo":
            continue
        meta = imgs.get(sc.get("img")) or {}
        if not (meta.get("w") and meta.get("h")):
            continue
        if sc.get("layout") == "triptych":
            keys = tri_keys(sc)
            if 2 <= len(keys) <= 3 and all((imgs.get(k) or {}).get("w") for k in keys):
                sc.setdefault("tri", [tri_anchor(imgs[k], imgs[k].get("face_box"), len(keys)) for k in keys])
            continue
        if auto or sc.get("layout"):
            for key, val in choose(meta, sc, meta.get("face_box")).items():
                sc.setdefault(key, val)
    errs, warns = check(ch, scenes, imgs)
    if any(isinstance(sc, dict) and sc.get("layout") == "parallax" for sc in scenes) and spec.get("cinematic") != "v3":
        warns.append(f"{ch}: layout \"parallax\" cần spec \"cinematic\": \"v3\" (tách chủ thể) — không có thì chạy như cover")
    return errs, warns


# ---------------- tìm mặt (OpenCV, ngoại tuyến sau lần tải mô hình đầu, tất định) ----------------
# OpenCV 5 bỏ Haar cascade nên dùng YuNet (cv2.FaceDetectorYN, ~230 KB). Mô hình KHÔNG nằm trong repo: tải lần đầu về thư mục
# cache, kiểm sha256, hỏng/không mạng thì bộ dò im lặng không làm gì (ensure_face_box trả None, không ghi sidecar).
MODEL_NAME = "face_detection_yunet_2023mar.onnx"
MODEL_URL = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/" + MODEL_NAME
MODEL_SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
DETECTOR_TAG = "yunet-2023mar"
_MODEL_STATE: dict[str, Any] = {}


def model_dir() -> Path:
    import os
    env = os.environ.get("PHOTO_LAYOUT_MODEL_DIR")
    return Path(env) if env else Path.home() / ".cache" / "creator_v2" / "models"


def _sha256(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ensure_model(fetch=None) -> Path | None:
    """Đường dẫn mô hình YuNet đã kiểm sha256; chưa có thì tải (fetch(url) -> bytes, mặc định urllib). Lỗi thì None (nhớ trong tiến trình)."""
    path = model_dir() / MODEL_NAME
    if path.is_file() and _sha256(path) == MODEL_SHA256:
        return path
    if _MODEL_STATE.get("failed") and fetch is None:
        return None
    try:
        if fetch is None:
            import urllib.request
            with urllib.request.urlopen(MODEL_URL, timeout=30) as resp:
                data = resp.read(5_000_000)
        else:
            data = fetch(MODEL_URL)
        import hashlib
        if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
            raise ValueError("sha256 không khớp")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)
        return path
    except Exception:
        _MODEL_STATE["failed"] = True
        return None


def _union(boxes: list[tuple[float, float, float, float]], w: int, h: int) -> list[float] | None:
    """boxes (x, y, bề rộng, bề cao) px -> [x0, y0, x1, y1] 0..1 bao các mặt >= 40% mặt lớn nhất."""
    if not boxes:
        return None
    boxes = sorted(boxes, key=lambda b: (-b[2] * b[3], b[0], b[1]))
    big = boxes[0][2] * boxes[0][3]
    keep = [b for b in boxes if b[2] * b[3] >= 0.4 * big]
    clip = lambda v: round(min(1.0, max(0.0, v)), 4)  # noqa: E731
    return [clip(min(b[0] for b in keep) / w), clip(min(b[1] for b in keep) / h),
            clip(max(b[0] + b[2] for b in keep) / w), clip(max(b[1] + b[3] for b in keep) / h)]


def _detect_yunet(img, w: int, h: int) -> tuple[bool, list[float] | None]:
    """(đã chạy được, hộp mặt). Đã chạy được = bộ dò có mặt và chạy xong, kể cả khi không thấy mặt nào."""
    import cv2
    if not hasattr(cv2, "FaceDetectorYN"):
        return False, None
    model = ensure_model()
    if model is None:
        return False, None
    scale = min(1.0, 960.0 / max(w, h))
    sw, sh = max(32, round(w * scale)), max(32, round(h * scale))
    small = cv2.resize(img, (sw, sh)) if scale < 1.0 else img
    try:
        det = cv2.FaceDetectorYN.create(str(model), "", (sw, sh), 0.7, 0.3, 5000)
        _ok, faces = det.detect(small)
    except Exception:
        return False, None
    boxes = [(float(f[0]), float(f[1]), float(f[2]), float(f[3])) for f in (faces if faces is not None else [])
             if f[2] >= sw * 0.04 and f[3] >= sh * 0.04]
    return True, _union(boxes, sw, sh)


def _detect_haar(img, w: int, h: int) -> tuple[bool, list[float] | None]:
    import cv2
    if not (hasattr(cv2, "CascadeClassifier") and hasattr(cv2, "data")):
        return False, None
    cas = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
    if cas.empty():
        return False, None
    gray = cv2.equalizeHist(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    found = cas.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(max(24, w // 20), max(24, h // 20)))
    return True, _union([tuple(float(v) for v in b) for b in found], w, h)


def detect(path: Path) -> tuple[bool, list[float] | None]:
    """(đã dò được, [x0, y0, x1, y1] 0..1 bao các mặt lớn nhất). (False, None) khi không có OpenCV/bộ dò/mô hình: coi như chưa dò."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return False, None
    try:
        img = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)   # đường dẫn Unicode trên Windows
    except OSError:
        return False, None
    if img is None:
        return False, None
    h, w = img.shape[:2]
    for fn in (_detect_yunet, _detect_haar):
        ran, box = fn(img, w, h)
        if ran:
            return True, box
    return False, None


def detect_faces(path: Path) -> list[float] | None:
    return detect(path)[1]


def ensure_face_box(img_path: Path) -> list[float] | None:
    """Đọc `face_box` trong `<img>.json`; chưa dò thì dò và ghi lại để lần sau khỏi dò (cache theo ảnh).
    Giữ nguyên khi người viết ghi tay (`face_box` có giá trị, hoặc `face_skip`: true = ảnh này không có mặt cần giữ).
    Không dò được (không bộ dò/mô hình) thì KHÔNG ghi sidecar, để lần sau có bộ dò vẫn dò."""
    side = img_path.with_suffix(".json")
    data = json.loads(side.read_text(encoding="utf-8")) if side.exists() else {}
    if data.get("face_box") or data.get("face_skip") or (data.get("face_checked") and data.get("face_detector")):
        return data.get("face_box")
    ran, box = detect(img_path)
    if not ran:
        return None
    data.update({"face_box": box, "face_checked": 1, "face_detector": DETECTOR_TAG})
    side.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return box

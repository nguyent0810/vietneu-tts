"""Nghệ thuật hoá Long v3 (#674 P1/P2/P3/P8 + P5/P6/P7/P9): chọn cảnh 2.5D, tách chủ thể có cache, letterbox cho cảnh phỏng dựng,
chartcam (máy bám đầu vẽ biểu đồ CK/MIM), thẻ ledger/source phóng to trên nền mờ/mặt bàn, bàn hiện vật `desk`, soát ảnh nguồn >= 2560 px.

Chỉ chạy khi `build_long.cinematic_mode` trả "v3" (Long mới); Long cũ không gọi gì ở đây nên HTML/data.js không đổi byte.
Phần động (parallax, rack focus, ẩn HUD, thanh đen) nằm ở assets/engine/cine_v3.js, đọc `CASE.cv3` và các khoá `lb` / `depth`
mà module này gắn vào cảnh. Tất cả tất định: chọn cảnh theo băm (không random), tween trên timeline GSAP tạm dừng.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

HF_CLI = "hyperframes@0.8.75"
DEFAULT_RATIO = 0.15          # ~10-20% cảnh ảnh (sau khi bỏ cảnh tách hỏng)
MASK_MIN, MASK_MAX = 0.05, 0.60   # tỉ lệ diện tích chủ thể (alpha > 128) chấp nhận được
HUD_HOLD = 4.5
LETTERBOX_BAR = round((1080 - 1920 / 2.39) / 2)   # 138 px mỗi thanh = khung 2.39:1 trên 1920x1080
LETTERBOX_LABELS = ("PHỎNG DỰNG",)

# ---- P5 chartcam: biểu đồ có "đầu vẽ" chạy ngang; máy phóng vào đầu vẽ, bám theo rồi lùi ra. Kênh CK/MIM (spec chartcam:true ép bật ở kênh khác).
CHARTCAM_TYPES = ("candles", "race")
CHARTCAM_CHANNELS = ("CK", "MIM")
CHARTCAM_ZOOM = 1.45
CHARTCAM_MIN_DRAW = 1.5       # giây đầu vẽ chạy tối thiểu, ngắn hơn thì máy không kịp bám
CHARTCAM_MIN_TAIL = 0.6       # giây còn lại sau khi vẽ xong để máy lùi ra
# ---- P6 thẻ ledger/source choán 55-65% khung trên nền ảnh mờ hoặc mặt bàn
CARD_TYPES = ("ledger", "source")
CARD_TARGET = 0.60
CARD_LOOKBACK = 4             # tìm ảnh nền từ tối đa ngần này cảnh liền trước
# ---- P9 ảnh nguồn cho cảnh có máy quay
HIRES_W = 2560
LOWRES_ZMAX = 0.08            # ảnh dưới HIRES_W: zoom mặc định của photo tối đa 1,08 (zmax của #532)
CAMERA_PRESETS = ("push_in", "pull_out", "dolly", "pan", "tilt_up")
FEATURES = ("chartcam", "cardfill", "hires")


def _score(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode("utf-8")).hexdigest()[:8], 16)


def mask_stats(png: Path) -> tuple[float, float]:
    """(diện tích chủ thể / khung, chiều cao hộp bao / khung) của kênh alpha."""
    from PIL import Image
    with Image.open(png) as im:
        alpha = im.convert("RGBA").getchannel("A")
        hist = alpha.point(lambda v: 255 if v > 128 else 0).convert("1")
        w, h = alpha.size
        box = hist.getbbox()
        count = sum(1 for v in hist.getdata() if v) if box else 0
    return (count / float(w * h), ((box[3] - box[1]) / float(h)) if box else 0.0)


def mask_ok(coverage: float, height: float = 1.0) -> bool:
    """Mask quá nhỏ (không thấy chủ thể) hoặc quá lớn (không tách nổi nền) thì bỏ."""
    return MASK_MIN <= coverage <= MASK_MAX and height >= 0.25


def run_remove_background(src: Path, dst: Path) -> bool:
    """Gọi CLI HyperFrames (model u2net chạy cục bộ, ~vài giây/ảnh trên CPU)."""
    npx = shutil.which("npx") or "npx"
    try:
        proc = subprocess.run([npx, "--yes", HF_CLI, "remove-background", str(src), "-o", str(dst)],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return proc.returncode == 0 and dst.is_file()


GENERAL_MODEL = Path.home() / ".cache" / "hyperframes" / "background-removal" / "models" / "isnet-general-use.onnx"
_SESSION = {}


def _threads(ort):
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2   # máy đang render: giữ CPU nhẹ
    return opts


def run_general(src: Path, dst: Path) -> bool:
    """Dự phòng cho vật thể (tàu, máy móc, đồ vật): isnet-general-use qua onnxruntime. Model người (u2net_human_seg) cho mask nhỏ
    trên ảnh không có người; model này không có sẵn trong CLI nên đọc thẳng file .onnx trong cache của HyperFrames."""
    if not GENERAL_MODEL.is_file():
        return False
    try:
        import numpy as np
        import onnxruntime as ort
        from PIL import Image
        if "s" not in _SESSION:
            _SESSION["s"] = ort.InferenceSession(str(GENERAL_MODEL), _threads(ort), providers=["CPUExecutionProvider"])
        sess = _SESSION["s"]
        with Image.open(src) as im0:
            im = im0.convert("RGB")
        w, h = im.size
        x = np.asarray(im.resize((1024, 1024), Image.BILINEAR), dtype=np.float32)
        x = (x / max(float(x.max()), 1e-6) - 0.5).transpose(2, 0, 1)[None]
        out = sess.run(None, {sess.get_inputs()[0].name: x})[0][0, 0]
        m = (out - out.min()) / (out.max() - out.min() + 1e-8)
        mask = Image.fromarray((m * 255).astype("uint8")).resize((w, h), Image.LANCZOS)
        rgba = im.copy()
        rgba.putalpha(mask)
        rgba.save(dst)
        return True
    except Exception:   # model/onnxruntime hỏng: coi như không tách được, cảnh giữ nguyên
        return False


def cutout(src: Path, cache_dir: Path, runner=run_remove_background, fallback=None) -> Path | None:
    """PNG đã tách nền cho ảnh `src`, cache theo băm nội dung; None khi tách hỏng (kết quả hỏng cũng được nhớ).
    `fallback` (vd run_general) chạy khi mask của `runner` không đạt."""
    if not src.is_file():
        return None
    digest = hashlib.sha256(src.read_bytes()).hexdigest()[:16]
    out, verdict = cache_dir / f"{digest}.png", cache_dir / f"{digest}.json"
    cache_dir.mkdir(parents=True, exist_ok=True)
    if verdict.is_file():
        data = json.loads(verdict.read_text(encoding="utf-8"))
        return out if data.get("ok") and out.is_file() else None
    from PIL import Image
    ok, cov, hgt, used = False, 0.0, 0.0, ""
    for name, run in (("human", runner), ("general", fallback)):
        if run is None:
            continue
        if out.is_file():
            out.unlink()
        if not (run(src, out) and out.is_file()):
            continue
        try:
            with Image.open(src) as a, Image.open(out) as b:
                same = a.size == b.size
            cov, hgt = mask_stats(out)
            ok, used = same and mask_ok(cov, hgt), name
        except OSError:
            ok = False
        if ok:
            break
    verdict.write_text(json.dumps({"ok": ok, "coverage": round(cov, 4), "height": round(hgt, 4), "model": used}), encoding="utf-8")
    if not ok and out.is_file():
        out.unlink()
    return out if ok else None


def is_reenactment(scene: dict) -> bool:
    """Cảnh phỏng dựng (nhãn PHỎNG DỰNG) dùng khung 2.39:1; `letterbox` trong spec ghi đè."""
    if "letterbox" in scene:
        return bool(scene["letterbox"])
    if scene.get("type") not in ("photo", "pano", "broll"):
        return False
    label = str(scene.get("illus") or "").upper()
    return any(token in label for token in LETTERBOX_LABELS)


def depth_candidates(scenes: list, imgs: dict) -> list[int]:
    """Cảnh photo tràn khung (ảnh ngang), không reveal/zoom/vòng khoanh, chưa tắt `depth`."""
    out = []
    for i, s in enumerate(scenes):
        if s.get("type") != "photo" or s.get("depth") is False or not s.get("img") or s.get("vid"):
            continue
        meta = imgs.get(s["img"])
        if not meta or meta.get("w", 0) / max(1, meta.get("h", 1)) < 1.25 or s.get("frame"):
            continue
        if s.get("reveal") or s.get("zoom") or s.get("circles") or s.get("draw"):
            continue
        out.append(i)
    return out


def plan_depth(topic: str, chapter: str, scenes: list, imgs: dict, local_path, cutter, ratio: float = DEFAULT_RATIO) -> dict:
    """Gắn `depth` {cut, rack, dir} vào ~ratio cảnh ảnh; trả thống kê. `cutter(path) -> Path|None`, `local_path(src) -> Path`.
    Thứ tự thử theo băm (tất định); cảnh tách hỏng bị bỏ qua và cảnh kế tiếp thế chỗ, tối đa 2*quota+2 lần thử."""
    cands = depth_candidates(scenes, imgs)
    forced = [i for i in cands if scenes[i].get("depth") is True]
    quota = max(len(forced), round(ratio * len(cands)))
    order = forced + sorted((i for i in cands if i not in forced), key=lambda i: _score(topic, chapter, i, scenes[i]["img"]))
    done, tries, skipped = [], 0, 0
    for i in order:
        if len(done) >= quota or tries >= 2 * quota + 2:
            break
        tries += 1
        s = scenes[i]
        png = cutter(local_path(imgs[s["img"]]["src"]))
        if png is None:
            skipped += 1
            continue
        h = _score(topic, chapter, "rack", i)
        s["depth"] = {"cut": f"assets/long/{topic}/depth/{png.name}", "rack": bool(h & 1) if s.get("rack") is None else bool(s["rack"]),
                      "dir": 1 if h & 2 else -1}
        done.append(i)
    return {"candidates": len(cands), "quota": quota, "done": len(done), "skipped": skipped,
            "rack": sum(1 for i in done if scenes[i]["depth"]["rack"])}


def plan_chapter_card(topic: str, scenes: list, imgs: dict, local_path, cutter) -> int:
    """P2: thẻ chương có ảnh nền tách được chủ thể thì chữ nằm giữa chủ thể và nền."""
    n = 0
    for s in scenes:
        key = s.get("bg")
        if s.get("type") != "chapter" or not key or s.get("vid") or s.get("cam") or s.get("depth") is False or key not in imgs:
            continue
        png = cutter(local_path(imgs[key]["src"]))
        if png is not None:
            s["depth"] = {"cut": f"assets/long/{topic}/depth/{png.name}", "chapter": True}
            n += 1
    return n


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def chart_draw_window(s: dict) -> tuple[float, float] | None:
    """(bắt đầu vẽ, vẽ xong) của candles/race, cùng mặc định với chart.js. None khi mốc chưa là số giây."""
    t0, t1 = s.get("t0"), s.get("t1")
    if not (_num(t0) and _num(t1)):
        return None
    if s.get("type") == "candles":
        a0 = s.get("drawAt", t0 + 0.3)
        a1 = s.get("until", min(t1 - 0.6, a0 + max(1.2, len(s.get("bars") or []) * 0.035))) if _num(a0) else None
    else:
        a0 = s.get("drawAt", t0 + 0.5)
        a1 = s.get("until", min(t1 - 1, a0 + 4)) if _num(a0) else None
    return (float(a0), float(a1)) if _num(a0) and _num(a1) else None


def plan_chartcam(scenes: list, channel: str | None) -> int:
    """P5: gắn `chartcam` {a0, a1, zoom} cho candles/race đủ dài. Scene `chartcam: false` tắt; `true` ép bật ở kênh khác."""
    n = 0
    for s in scenes:
        if s.get("type") not in CHARTCAM_TYPES or s.get("chartcam") is False:
            continue
        if channel not in CHARTCAM_CHANNELS and s.get("chartcam") is not True:
            continue
        win = chart_draw_window(s)
        if not win or win[1] - win[0] < CHARTCAM_MIN_DRAW or s["t1"] - win[1] < CHARTCAM_MIN_TAIL:
            s.pop("chartcam", None)
            continue
        cfg = s["chartcam"] if isinstance(s.get("chartcam"), dict) else {}
        s["chartcam"] = {"a0": round(win[0], 3), "a1": round(win[1], 3), "zoom": float(cfg.get("zoom", CHARTCAM_ZOOM))}
        n += 1
    return n


def plan_cardfill(scenes: list, imgs: dict) -> dict:
    """P6: ledger/source phóng 55-65% khung. Cảnh chưa có nền thì lấp nền ảnh mờ (ảnh gần nhất trước đó trong chương) hoặc mặt bàn."""
    photo = mesa = keep = 0
    for i, s in enumerate(scenes):
        if s.get("type") not in CARD_TYPES or s.get("cardfill") is False:
            continue
        cfg = {"target": CARD_TARGET}
        if s.get("bg") or s.get("vid"):
            keep += 1                      # đã có nền: chỉ phóng thẻ
        else:
            key = next((q["img"] for q in reversed(scenes[max(0, i - CARD_LOOKBACK):i])
                        if q.get("img") in imgs and q.get("type") in ("photo", "pano", "print", "split", "file")), None)
            if key:
                cfg["img"] = key
                photo += 1
            else:
                mesa += 1
        s["cardfill"] = cfg
    return {"photo": photo, "desk": mesa, "keep": keep}


def lowres_camera(scenes: list, imgs: dict) -> list[tuple[str, int]]:
    """P9: (khoá ảnh, bề rộng) của cảnh photo có máy quay/zoom/2.5D mà ảnh nguồn rộng < 2560 px."""
    out = []
    for s in scenes:
        if s.get("type") != "photo" or not s.get("img") or s.get("vid"):
            continue
        moving = s.get("cam") in CAMERA_PRESETS or s.get("zoom") or s.get("depth")
        w = (imgs.get(s["img"]) or {}).get("w", 0)
        if moving and 0 < w < HIRES_W:
            out.append((s["img"], int(w)))
    return out


def cap_lowres_zoom(scenes: list, imgs: dict) -> int:
    """P9: ảnh < 2560 px dùng zoom mặc định (không cam/zoom/layout riêng) thì giới hạn scale 1,08 qua `zmax` có sẵn (#532)."""
    n = 0
    for s in scenes:
        if s.get("type") != "photo" or s.get("zmax") is not None or s.get("cam") or s.get("zoom") or s.get("layout") or s.get("depth"):
            continue
        w = (imgs.get(s.get("img")) or {}).get("w", 0)
        if 0 < w < HIRES_W:
            s["zmax"] = LOWRES_ZMAX
            n += 1
    return n


def apply(topic: str, chapter: str, scenes: list, imgs: dict, local_path, cutter, ratio: float = DEFAULT_RATIO,
          channel: str | None = None, features=FEATURES) -> dict:
    """Điểm vào cho build_long: gắn `lb` + `depth` (P1-P3, P8) và P5/P6/P9, trả `cv3` cho CASE và thống kê.
    `features` (spec "cine_features") chọn lại P5/P6/P9; cảnh `desk` (P7) chỉ có khi spec viết tay."""
    for s in scenes:
        if is_reenactment(s):
            s["lb"] = True
    stats = plan_depth(topic, chapter, scenes, imgs, local_path, cutter, ratio)
    stats["chapter_cards"] = plan_chapter_card(topic, scenes, imgs, local_path, cutter)
    stats["letterbox"] = sum(1 for s in scenes if s.get("lb"))
    if "hires" in features:
        stats["lowres_capped"] = cap_lowres_zoom(scenes, imgs)
        stats["lowres_camera"] = len(lowres_camera(scenes, imgs))
    if "chartcam" in features:
        stats["chartcam"] = plan_chartcam(scenes, channel)
    if "cardfill" in features:
        stats["cardfill"] = plan_cardfill(scenes, imgs)
    stats["desk"] = sum(1 for s in scenes if s.get("type") == "desk")
    cv3 = {"hud": {"hold": HUD_HOLD}, "bar": LETTERBOX_BAR}
    return {"cv3": cv3, "stats": stats}


if __name__ == "__main__":   # xem trước mask: python motion/long/cinematic_v3.py <out_dir> <ảnh>...
    from factory.console import utf8_console
    utf8_console()
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for arg in sys.argv[2:]:
        res = cutout(Path(arg), out / "cache")
        print(Path(arg).name, "OK" if res else "BO QUA", flush=True)

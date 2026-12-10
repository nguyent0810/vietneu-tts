"""Cinematic v3 cho Short dọc của studio.py (port có chọn lọc từ Long #680 `creator_v2/motion/long/cinematic_v3.py`).

OPT-IN: chỉ chạy khi spec có `"cine": "v3"`. Không có khoá -> studio.py không gọi gì ở đây ngoài `strip_scene_keys`,
nên HTML/JS sinh ra giống hệt bản trước (compose() không đổi; phần v3 chỉ được CHÈN vào HTML sau khi dựng).

    spec:  "cine": "v3"            bật
           "cine_hud": false       không ẩn kicker/chân trang
           "cine_depth": false     không tách lớp bằng hf_depth (luôn dùng tách giả CSS)
    scene: "cine_v3": {"layers": bool, "rack": bool, "letterbox": bool, "hero": bool} | false (tắt hết cho cảnh)

Mặc định: 2.5D trên cảnh ảnh (pan_tour, hook_* có img); rack focus chỉ pan_tour và chỉ khi có layers; letterbox (matte
mảnh trong khung ảnh, chỉ cảnh ảnh) khi có nhãn PHỎNG DỰNG hoặc khai `letterbox: true`; hero (ẩn phụ đề) chỉ khi khai. Phần động nằm ở
`hyperframes_short/studio/cine_v3.js`. Depth: tái dùng `hf_depth.split_depth` (cache `chunks_cache/depth`, cùng Long);
không có/không tách được -> tách giả bằng mặt nạ CSS quanh tâm chú ý, không bao giờ làm hỏng render.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JS = ROOT / "hyperframes_short" / "studio" / "cine_v3.js"
SCENE_KEY = "cine_v3"
SCENE_OPTS = ("layers", "rack", "letterbox", "hero")
PHOTO_DEVICES = ("pan_tour", "hook_slam", "hook_poster")
REENACT_LABELS = ("PHỎNG DỰNG",)
LABEL_KEYS = ("label", "kick", "tag", "chip", "badge", "lab")


def enabled(spec: dict) -> bool:
    """Chỉ None / False / "" / "off" là tắt, "v3" là bật; mọi giá trị khác (0, "v1", "v2"...) là lỗi spec.
    So sánh bằng `is` vì `0 == False` trong Python."""
    v = spec.get("cine")
    if v is None or v is False or (isinstance(v, str) and v in ("", "off")):
        return False
    if isinstance(v, str) and v == "v3":
        return True
    raise SystemExit(f"[spec] cine = {v!r}: chỉ nhận \"v3\" (tắt: bỏ khoá, false, \"off\")")


def scene_opts(raw, where: str = "scene") -> dict:
    """Khoá `cine_v3` của một cảnh -> dict ghi đè (chỉ các khoá đã khai)."""
    if raw is None:
        return {}
    if raw is False:
        return {k: False for k in SCENE_OPTS}
    if not isinstance(raw, dict):
        raise SystemExit(f"[spec] {where}.cine_v3 phải là object hoặc false")
    bad = set(raw) - set(SCENE_OPTS)
    if bad:
        raise SystemExit(f"[spec] {where}.cine_v3: khoá lạ {sorted(bad)} (có: {', '.join(SCENE_OPTS)})")
    for k, v in raw.items():
        if not isinstance(v, bool):
            raise SystemExit(f"[spec] {where}.cine_v3.{k} phải là bool")
    return dict(raw)


def strip_scene_keys(scene: dict) -> dict:
    """Bỏ khoá `cine_v3` khỏi cảnh trước khi vào DATA của HTML (cờ tắt -> HTML như chưa có khoá)."""
    scene.pop(SCENE_KEY, None)
    return scene


def _upper(s) -> str:
    return unicodedata.normalize("NFC", str(s)).upper()


def is_reenactment(scene: dict) -> bool:
    texts = [scene.get(k) for k in LABEL_KEYS] + [st.get("note") for st in scene.get("stops") or [] if isinstance(st, dict)]
    return any(t and any(lab in _upper(t) for lab in REENACT_LABELS) for t in texts)


def _focus(scene: dict) -> tuple[float, float]:
    stops = [st for st in scene.get("stops") or [] if isinstance(st, dict)]
    if scene["device"] == "pan_tour" and stops:
        return float(stops[0].get("x", .5)), float(stops[0].get("y", .45))
    m = re.match(r"\s*([\d.]+)%\s+([\d.]+)%", str(scene.get("imgPos") or ""))
    if m:
        return float(m.group(1)) / 100, float(m.group(2)) / 100
    return .5, .45


def _default_depth(path: Path):
    import hf_depth  # noqa: PLC0415
    return hf_depth.split_depth(path)


def _split(path: Path, job: Path, depth_fn, memo: dict):
    """(bg, fg) trong job/assets hoặc None. Mọi lỗi (không có Vision, ảnh hỏng, mask xấu) -> None."""
    key = str(path)
    if key in memo:
        return memo[key]
    out = None
    try:
        res = depth_fn(path) if path.is_file() else None
        if res:
            bg, fg = Path(res[0]), Path(res[1])
            if bg.is_file() and fg.is_file():
                stem = hashlib.sha1(path.read_bytes()).hexdigest()[:12]
                dbg, dfg = job / "assets" / f"cv3_{stem}_bg.jpg", job / "assets" / f"cv3_{stem}_fg.png"
                dbg.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(bg, dbg)
                shutil.copy(fg, dfg)
                out = (f"assets/{dbg.name}", f"assets/{dfg.name}")
    except Exception as exc:  # noqa: BLE001 -- depth là phần phụ, không được làm hỏng render
        print(f"  [cine v3] depth bỏ qua {path.name}: {str(exc)[:120]}", file=sys.stderr)
        out = None
    memo[key] = out
    return out


def plan(spec: dict, scenes: list[dict], opts: list[dict], windows: list, job: Path, loop: bool, depth_fn=None) -> dict:
    """cfg cho HFS_CINE.run + thống kê. `opts[i]` = ghi đè đã kiểm của cảnh i (cảnh lặp cuối dùng opts của cảnh 0)."""
    depth_fn = depth_fn or _default_depth
    use_depth = spec.get("cine_depth", True) is not False
    memo: dict = {}
    out, stats = [], {"layers": 0, "depth": 0, "css": 0, "rack": 0, "letterbox": 0, "hero": 0}
    for i, (s, (a, b)) in enumerate(zip(scenes, windows)):
        o = opts[i] if i < len(opts) else {}
        dev = s["device"]
        src = s.get("img") or s.get("src")
        photo = dev in PHOTO_DEVICES and bool(src)
        want = {"layers": photo, "rack": photo and dev == "pan_tour", "letterbox": is_reenactment(s), "hero": False}
        want.update(o)
        if want["letterbox"] and not photo:     # matte chỉ nằm trong khung ảnh; cảnh không ảnh (ai_cards có chip PHỎNG DỰNG...) bỏ qua
            want["letterbox"] = False
        fx, fy = _focus(s)
        sc = {"t0": round(float(a), 3), "t1": round(float(b), 3), "device": dev}
        if want["layers"] and photo:
            sp = None
            if use_depth and isinstance(src, str) and not src.startswith(("data:", "http")):
                sp = _split(job / src, job, depth_fn, memo)
            sc["layers"] = {"mode": "depth", "bg": sp[0], "fg": sp[1], "fx": fx, "fy": fy} if sp else {"mode": "css", "fx": fx, "fy": fy}
            stats["layers"] += 1
            stats["depth" if sp else "css"] += 1
        if want["rack"] and "layers" in sc:     # rack cần lớp chủ thể nét; không có thì chỉ làm mờ cả ảnh
            sc["rack"] = True
            stats["rack"] += 1
        for k in ("letterbox", "hero"):  # letterbox đã lọc theo ảnh ở trên
            if want[k]:
                sc[k] = True
                stats[k] += 1
        out.append(sc if len(sc) > 3 else None)
    # HUD ẩn từ cảnh 1 tới cảnh kết; cần ít nhất một cảnh thân giữa móc và kết (last > 1), nếu không HUD
    # sẽ tắt đúng ở cảnh kết và không hiện lại (khung cuối lệch khung đầu khi lặp).
    hud = None
    last = len(windows) - (2 if loop else 1)
    if spec.get("cine_hud", True) is not False and last > 1:
        hud = {"hide": round(float(windows[1][0]), 3), "show": round(float(windows[last][0]), 3)}
    stats["hud"] = bool(hud)
    dur = round(float(windows[-1][1]), 3) if windows else 0.0
    return {"cfg": {"v": 3, "dur": dur, "hud": hud, "scenes": out}, "stats": stats}


def js_version() -> str:
    return hashlib.sha1(JS.read_bytes()).hexdigest()[:10]


def inject(html: str, cfg: dict) -> str:
    """Chèn cine_v3.js + lời gọi vào HTML compose() đã dựng (sau HFS.run, trong cùng <script>)."""
    meta = '<meta name="hfs-engine"'
    k = html.index(meta)
    html = html[:k] + f'<meta name="hfs-cine" content="v3-{js_version()}" />\n' + html[k:]
    tail = "\n</script>\n</body>"
    j = html.rindex(tail)
    call = f"\n{JS.read_text(encoding='utf-8')}\nHFS_CINE.run({json.dumps(cfg, ensure_ascii=False)});"
    return html[:j] + call + html[j:]

"""Showreel bố cục ảnh (#532): dựng composition HTML thử cho đủ sáu bố cục (cover, framed, tilt, wide, triptych, parallax).

Không render video, không cần giọng/mạng: ảnh mẫu vẽ bằng PIL (mặt giả có `face_box`, lớp tách chủ thể cho parallax), cảnh gắn bố cục
qua đúng `photo_layout.apply` như build_long.do_html. Chạy `python scripts/photo_showreel.py` (không có tham số) từ creator_v2/.
Ra: motion/hf/assets/long/_photo_showreel/ (ảnh) và motion/hf/compositions/long/_photo_showreel_ch01.html (đã gitignore).
Lead render bằng `hyperframes render` như chương Long thường để chủ kênh duyệt trước khi bật `photo_layout` mặc định.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT)]

TOPIC, CH, SEC = "_photo_showreel", "ch01", 6.0
SAMPLES = {   # khoá -> (rộng, cao, tâm mặt x, y, tên hiển thị)
    "wide21": (3240, 1080, 0.62, 0.42, "21:9"), "land169": (1920, 1080, 0.5, 0.4, "16:9"), "classic43": (1600, 1200, 0.5, 0.3, "4:3"),
    "square": (1000, 1000, 0.5, 0.4, "1:1"), "port23": (800, 1200, 0.5, 0.3, "2:3"),
    "tri_a": (800, 1200, 0.5, 0.28, "2:3 A"), "tri_b": (900, 1200, 0.45, 0.32, "3:4 B"), "tri_c": (800, 1200, 0.55, 0.25, "2:3 C"),
}
PALETTE = {"wide21": (58, 74, 96), "land169": (92, 70, 54), "classic43": (70, 90, 70), "square": (96, 62, 80),
           "port23": (60, 70, 110), "tri_a": (110, 80, 60), "tri_b": (60, 100, 100), "tri_c": (100, 60, 60)}


def _figure(draw, w, h, cx, cy, fill):
    """Đầu + vai giả: đầu là hình elip cao ~0.22 chiều cao ảnh; trả hộp mặt chuẩn hoá."""
    fh = 0.22 * h
    fw = fh * 0.78
    x, y = cx * w, cy * h
    draw.ellipse((x - fw / 2, y - fh / 2, x + fw / 2, y + fh / 2), fill=fill)
    draw.ellipse((x - fw * 1.6, y + fh * 0.62, x + fw * 1.6, y + fh * 0.62 + fh * 2.4), fill=fill)
    return [round((x - fw / 2) / w, 4), round((y - fh / 2) / h, 4), round((x + fw / 2) / w, 4), round((y + fh / 2) / h, 4)]


def make_samples(img_dir: Path) -> dict[str, dict]:
    from PIL import Image, ImageDraw
    img_dir.mkdir(parents=True, exist_ok=True)
    (img_dir.parent / "depth").mkdir(parents=True, exist_ok=True)
    imgs = {}
    for key, (w, h, cx, cy, name) in SAMPLES.items():
        base = PALETTE[key]
        im = Image.new("RGB", (w, h))
        px = ImageDraw.Draw(im)
        for yy in range(0, h, 4):   # nền chuyển sắc dọc
            t = yy / h
            px.rectangle((0, yy, w, yy + 4), fill=tuple(int(c * (0.55 + 0.6 * t)) for c in base))
        for gx in range(0, w, max(80, w // 24)):   # lưới nhạt để thấy rõ chuyển động của nền
            px.line((gx, 0, gx, h), fill=tuple(min(255, c + 25) for c in base), width=2)
        box = _figure(px, w, h, cx, cy, (222, 190, 160))
        px.text((24, 24), name, fill=(255, 255, 255))
        im.save(img_dir / f"{key}.jpg", quality=88)
        if key == "land169":   # lớp chủ thể cho parallax (PNG alpha cùng cỡ, chỉ có người)
            cut = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            _figure(ImageDraw.Draw(cut), w, h, cx, cy, (222, 190, 160, 255))
            cut.save(img_dir.parent / "depth" / f"{key}.png")
        imgs[key] = {"src": f"assets/long/{TOPIC}/img/{key}.jpg", "w": w, "h": h, "face_box": box}
    return imgs


def make_scenes() -> list[dict]:
    seq = [("cover", "land169"), ("auto", "classic43"), ("auto", "square"), ("auto", "port23"), ("auto", "wide21"),
           ("triptych", "tri_a"), ("triptych2", "tri_b"), ("parallax", "land169")]
    scenes = []
    for i, (kind, key) in enumerate(seq):
        sc = {"type": "photo", "t0": i * SEC, "t1": (i + 1) * SEC, "img": key, "focus": [SAMPLES[key][2], SAMPLES[key][3]]}
        if kind == "cover":
            sc["layout"] = "cover"
        elif kind.startswith("triptych"):
            sc.update({"layout": "triptych", "imgs": ["tri_a", "tri_b", "tri_c"] if kind == "triptych" else ["tri_a", "tri_b"]})
            sc.pop("focus")
        elif kind == "parallax":
            sc["layout"] = "parallax"
        scenes.append(sc)
    return scenes


def build() -> Path:
    import build_long as BL
    import photo_layout
    hf = BL.HF
    imgs = make_samples(hf / "assets" / "long" / TOPIC / "img")
    scenes = make_scenes()
    errors, warns = photo_layout.apply(CH, scenes, imgs, {"photo_layout": "auto", "cinematic": "v3"})
    for sc in scenes:
        if sc.get("layout") == "parallax":
            sc["depth"] = {"cut": f"assets/long/{TOPIC}/depth/{sc['img']}.png", "rack": True, "dir": 1}
    dur = SEC * len(scenes)
    case = {"topic": TOPIC, "ch": CH, "dur": dur, "seed": 7, "accent": "#e2402d", "look": None, "theme": None, "autoTr": False, "hud": {},
            "acc": [], "lines": [], "imgs": imgs, "geo": {}, "scenes": scenes, "prog0": 0, "prog1": 1,
            "cv3": {"hud": {"hold": 4.5}, "bar": BL.cinematic_v3.LETTERBOX_BAR}}
    data = hf / "assets" / "long" / TOPIC / CH / "data.js"
    data.parent.mkdir(parents=True, exist_ok=True)
    data.write_text("window.CASE = " + json.dumps(case, ensure_ascii=False) + ";\n", encoding="utf-8")
    comp = hf / "compositions" / "long" / f"{TOPIC}_{CH}.html"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(BL.html_for(False, False, True).replace("{fonts}", BL.variety.fonts_url(None)).replace("{data}", f"assets/long/{TOPIC}/{CH}/data.js")
                    .replace("{dur}", f"{dur:.3f}").replace("{title}", "Showreel bố cục ảnh #532").replace("{videos}", ""), encoding="utf-8")
    for line in errors:
        print("LỖI", line)
    for line in warns:
        print("CẢNH BÁO", line)
    print(f"{len(scenes)} cảnh, {dur:.0f}s -> {comp}")
    return comp


if __name__ == "__main__":
    from factory.console import utf8_console
    utf8_console()
    build()

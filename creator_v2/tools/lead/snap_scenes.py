"""Chụp thử mọi cảnh đồ hoạ của một Long bằng trình duyệt, TRƯỚC khi xếp render (~3 phút so với ~2 giờ dựng lại).

    python tools/lead/snap_scenes.py <topic> [--out DIR] [--only ledger,bars]

Cần chạy `build_long.py <topic> html` trước. Ra DIR/sheet_N.jpg (mặc định output/long/<topic>/snap/) và in các lỗi đếm được:
mốc `at` lùi, thẻ redact không có cụm [[...]] (che đen suốt cảnh), dòng "\\n" trong myth (dính chữ).
Nhìn tờ ảnh: chữ đọc được ở cỡ điện thoại, cột nào cũng có số, không chữ chồng, tiêu đề không đè dòng tên kênh.
Video nền có thể trống trong ảnh chụp; chỉ soát đồ hoạ.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP = {"photo", "broll", "pano", "question", "slam", "kinetic", "endcard"}


def load_case(path: Path) -> dict:
    x = path.read_text(encoding="utf-8")
    return json.loads(x[x.index("{"):x.rindex("}") + 1])


def problems(scene: dict) -> list[str]:
    out = []
    for key in ("rows", "items", "layers"):
        v = scene.get(key)
        if isinstance(v, list) and v and all(isinstance(q, dict) and isinstance(q.get("at"), (int, float)) for q in v):
            at = [q["at"] for q in v]
            if isinstance(scene.get("total"), dict) and "at" in scene["total"]:
                at.append(scene["total"]["at"])
            if any(b < a - 0.01 for a, b in zip(at, at[1:])):
                out.append(f"{key}: mốc at lùi")
    if scene.get("variant") == "redact" and "[[" not in str(scene.get("snippet", "")):
        out.append("redact không có [[cụm]]: che đen suốt cảnh")
    if scene.get("type") == "myth" and any("\n" in str(scene.get(k, "")) for k in ("myth", "truth")):
        out.append("myth có xuống dòng: vài biến thể dính chữ")
    return out


# Ngoài khung chạy HyperFrames không ai ẩn clip hết giờ: video cuối chương nằm đè lên mọi cảnh trong ảnh chụp.
SEEK_JS = """t => {
  const x = Object.values(window.__timelines)[0]; x.pause(); x.seek(t, false);
  for (const v of document.querySelectorAll('video.clip[data-start][data-duration]')) {
    const a = parseFloat(v.dataset.start), on = t >= a && t < a + parseFloat(v.dataset.duration);
    v.style.visibility = on ? '' : 'hidden';
    if (on) v.currentTime = t - a + parseFloat(v.dataset.mediaStart || 0);
  }
}"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topic")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--only", default="")
    a = ap.parse_args(argv)
    only = {x for x in a.only.split(",") if x}
    hf, od = ROOT / "motion" / "hf", ROOT / "output" / "long" / a.topic
    out = a.out or od / "snap"
    out.mkdir(parents=True, exist_ok=True)
    shots, bad = [], 0
    for f in sorted(od.glob("ch*/data.js")):
        for s in load_case(f)["scenes"]:
            for p in problems(s):
                bad += 1
                print(f"  ! {f.parent.name} {s['t0']:.1f}s {s['type']}: {p}")
            if (s["type"] in only) if only else (s["type"] not in SKIP):
                shots.append((f.parent.name, s["type"], s["t1"] - 0.45))
    if not shots:
        print("không có cảnh nào để chụp (đã chạy html chưa?)")
        return 1
    from PIL import Image, ImageDraw
    from playwright.sync_api import sync_playwright
    tmp, ims, cur = hf / f"_snap_{a.topic}.html", [], None
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(channel="chrome")
            pg = b.new_page(viewport={"width": 1920, "height": 1080})
            for ch, kind, t in shots:
                if ch != cur:      # đường dẫn assets/ trong composition tính từ motion/hf
                    tmp.write_text((hf / "compositions" / "long" / f"{a.topic}_{ch}.html").read_text(encoding="utf-8"), encoding="utf-8")
                    pg.goto(tmp.as_uri(), wait_until="domcontentloaded")
                    pg.wait_for_function("window.__timelines && Object.keys(window.__timelines).length", timeout=60000)
                    pg.wait_for_timeout(2500)
                    pg.evaluate("() => Promise.race([Promise.all(Object.values((window.__hf || {}).buildReady || {})), new Promise(r => setTimeout(r, 30000))])")
                    cur = ch
                pg.evaluate(SEEK_JS, t)
                pg.wait_for_timeout(350)
                shot = out / "_shot.png"
                pg.screenshot(path=str(shot))
                im = Image.open(shot).convert("RGB").resize((480, 270))
                ImageDraw.Draw(im).text((4, 256), f"{ch} {t:.0f}s {kind}", fill="white")
                ims.append(im)
            b.close()
    finally:
        tmp.unlink(missing_ok=True)
        (out / "_shot.png").unlink(missing_ok=True)
    per = 48
    for n in range(math.ceil(len(ims) / per)):
        part = ims[n * per:(n + 1) * per]
        sh = Image.new("RGB", (6 * 480, math.ceil(len(part) / 6) * 270))
        for i, im in enumerate(part):
            sh.paste(im, (i % 6 * 480, i // 6 * 270))
        sh.save(out / f"sheet_{n + 1}.jpg", quality=88)
        print(out / f"sheet_{n + 1}.jpg")
    print(f"{len(ims)} cảnh, {bad} lỗi đếm được")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

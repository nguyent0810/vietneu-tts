"""Xem thử bố cục ba vùng, khuôn cực ngắn và khung cuối đứng yên (#913): showreel ngắn, không TTS, không đụng output/.

    python motion/stier/zone3_preview.py <thư mục ra> [--theme mim|ck|case] [--fps 15] [--no-video]

Ra (mỗi phần một file):
  zone3-<nền>.jpg      khung giữa cảnh zone3 với từng nền tunnel / grid3d / mapdrift / waves
  loopcard-start.jpg, loopcard-end.jpg   khung đầu = khung cuối (khép vòng liền mạch)
  hold-a.jpg, hold-b.jpg                 hai khung cách nhau 1 s trong đoạn hold_end: phải giống nhau từng điểm ảnh
  zone3-showreel.mp4, loopcard.mp4       (bỏ qua nếu --no-video) dựng từ khung seek; ảnh mẫu tự vẽ, lời mẫu, không có tiếng
Cần playwright + Chrome/Edge và ffmpeg (FFMPEG_DIR hoặc PATH). Tải gsap từ CDN như build.py.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parents[1]))
import themes  # noqa: E402
import build  # noqa: E402

HF = HERE.parent / "hf"
BGS = ("tunnel", "grid3d", "mapdrift", "waves")
SEG = 5.0
HOLD = 2.5
SAY = ("Một ly nước ba mươi nghìn ở buffet, quán chỉ giữ lại hai mươi hai nghìn năm trăm. "
       "Phần còn lại là tiền ly, tiền đá và tiền đứng bàn. Bạn trả 30.000, quán nhận 22.500.")
LOOP_ROWS = ["Gửi *100 triệu* một năm", "Lãi *5,5%*", "Nhận về *5,5 triệu*", "Nhưng giá cả tăng *4%*"]
LOOP_Q = "Vậy bạn thật sự *lời* bao nhiêu?"


def make_images(tmp: Path) -> dict:
    """Ảnh mẫu tự vẽ (không phải tư liệu thật): chỉ để thử chuyển ảnh + máy quay."""
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 150)
    except OSError:
        font = ImageFont.load_default()
    imgs = {}
    palette = [("#2b3a67", "#f4b942"), ("#5b2a4e", "#7ee0d0"), ("#1f4d3a", "#f28a65"), ("#4a3d32", "#e9eef7"), ("#6b2d2d", "#9fd3ff")]
    for i, (bgc, fg) in enumerate(palette):
        w, h = 1600, 1200
        im = Image.new("RGB", (w, h), bgc)
        dr = ImageDraw.Draw(im)
        for x in range(-h, w, 120):
            dr.line([(x, 0), (x + h, h)], fill=fg, width=6)
        dr.ellipse([w * .28, h * .2, w * .72, h * .8], fill=fg, outline="#ffffff", width=14)
        dr.text((w * .5, h * .5), f"ẢNH {i + 1}", fill=bgc, font=font, anchor="mm")
        f = tmp / f"pic{i + 1}.jpg"
        im.save(f, quality=86)
        imgs[f"pic{i + 1}"] = {"src": f.as_uri(), "w": w, "h": h}
    return imgs


def words_for(text: str, t0: float, span: float) -> list[dict]:
    toks = text.split()
    step = (span * 0.92) / max(1, len(toks))
    return [{"w": w, "t": round(t0 + 0.12 + j * step, 3)} for j, w in enumerate(toks)]


def case_data(theme: str, scenes: list[dict], lines: list[dict], dur: float, hold: float, imgs: dict) -> dict:
    th = themes.THEMES[theme]
    return {"slug": "zone3-preview", "dur": round(dur + hold, 3), "seed": 11, "accent": th["accent"], "kicker": "XEM THỬ", "sub": "BA VÙNG",
            "acc": ["30.000", "22.500", "100", "5,5%", "4%", "triệu"], "lines": lines, "imgs": imgs, "geo": {}, "scenes": scenes, "theme": th["js"],
            **({"hold_end": hold} if hold else {})}


def html_for(case: dict, theme: str) -> str:
    th = themes.THEMES[theme]
    html = (build.HTML.replace("{slug}", "zone3-preview").replace("{dur}", str(case["dur"])).replace("{title}", "xem thử")
            .replace("{cls}", th["js"].get("cls", "")).replace("{videos}", "")
            .replace("{css}", (f'\n<link rel="stylesheet" href="assets/engine/{th["js"]["css"]}" />' if th["js"].get("css") else "")))
    html = html.replace('<script src="assets/cases/zone3-preview/data.js"></script>', "<script>window.CASE = " + json.dumps(case, ensure_ascii=False) + ";</script>")
    return html.replace("<head>", f'<head><base href="{HF.as_uri()}/" />', 1)


def compose_zone3(theme: str, imgs: dict) -> tuple[str, list[float]]:
    """Bốn cảnh zone3 (mỗi nền một cảnh, SEG giây) + khung cuối đứng yên HOLD giây. Trả (html, các giây giữa mỗi cảnh)."""
    scenes, lines = [], []
    keys = list(imgs)
    for i, bg in enumerate(BGS):
        t0 = round(i * SEG, 3)
        shots = [{"img": keys[(i + j) % len(keys)]} for j in range(3)]
        scenes.append({"type": "zone3", "bg": bg, "shots": shots, "every": 2.4, "t0": t0, "t1": round(t0 + SEG, 3)})
        lines.append({"start": t0, "end": round(t0 + SEG, 3), "text": SAY, "words": words_for(SAY, t0, SEG)})
    dur = len(BGS) * SEG
    case = case_data(theme, scenes, lines, dur, HOLD, imgs)
    return html_for(case, theme), [round(i * SEG + SEG * 0.55, 3) for i in range(len(BGS))]


def compose_loop(theme: str, imgs: dict, span: float = 9.0) -> str:
    text = "Gửi một trăm triệu một năm, lãi năm phẩy năm phần trăm, nhận về năm phẩy năm triệu. Nhưng giá cả tăng bốn phần trăm. Vậy bạn thật sự lời bao nhiêu?"
    scenes = [{"type": "loopcard", "bg": "tunnel", "lines": LOOP_ROWS, "question": LOOP_Q, "t0": 0.0, "t1": span}]
    lines = [{"start": 0.0, "end": span, "text": text, "words": words_for(text, 0.0, span)}]
    return html_for(case_data(theme, scenes, lines, span, 0.0, imgs), theme)


def _browser(p):
    try:
        return p.chromium.launch(channel="chrome")
    except Exception:  # noqa: BLE001
        return p.chromium.launch(channel="msedge")


def _open(b, html: str, tmp: Path, name: str):
    f = tmp / name
    f.write_text(html, encoding="utf-8")
    pg = b.new_page(viewport={"width": 1080, "height": 1920})
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    pg.goto(f.as_uri())
    pg.wait_for_function("!!(window.__timelines && window.__timelines.main)", timeout=30000)
    pg.evaluate("document.fonts.ready")
    pg.wait_for_timeout(1200)
    return pg, errs


def seek(pg, t: float) -> None:
    pg.evaluate(f"(window.__timelines.main.pause().time({t}, false), 0)")   # `; 0`: không trả timeline về cho evaluate (treo trình duyệt)
    pg.wait_for_timeout(60)


def frames_to_mp4(pg, out: Path, dur: float, fps: int, tmp: Path) -> None:
    ff = Path(build.FF) / "ffmpeg.exe"
    exe = str(ff) if ff.exists() else (shutil.which("ffmpeg") or "ffmpeg")
    fd = tmp / ("f_" + out.stem)
    fd.mkdir(exist_ok=True)
    n = int(dur * fps)
    for i in range(n):
        seek(pg, min(dur - 0.001, i / fps))
        pg.screenshot(path=str(fd / f"{i:05d}.jpg"), type="jpeg", quality=85)
    r = subprocess.run([exe, "-v", "error", "-y", "-framerate", str(fps), "-i", str(fd / "%05d.jpg"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-crf", "21", str(out)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("ffmpeg lỗi: " + r.stderr[-800:])


def main(argv: list[str]) -> None:
    from factory.console import utf8_console
    utf8_console()
    from playwright.sync_api import sync_playwright
    out = Path(argv[0])
    theme = argv[argv.index("--theme") + 1] if "--theme" in argv else "mim"
    fps = int(argv[argv.index("--fps") + 1]) if "--fps" in argv else 15
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="zone3_"))
    imgs = make_images(tmp)
    html, mids = compose_zone3(theme, imgs)
    with sync_playwright() as p:
        b = _browser(p)
        pg, errs = _open(b, html, tmp, "zone3.html")
        for bg, t in zip(BGS, mids):
            seek(pg, t)
            pg.screenshot(path=str(out / f"zone3-{bg}.jpg"), type="jpeg", quality=88)
        end = len(BGS) * SEG
        seek(pg, end + 0.4)
        pg.screenshot(path=str(out / "hold-a.jpg"), type="jpeg", quality=88)
        seek(pg, end + 1.4)
        pg.screenshot(path=str(out / "hold-b.jpg"), type="jpeg", quality=88)
        if "--no-video" not in argv:
            frames_to_mp4(pg, out / "zone3-showreel.mp4", end + HOLD, fps, tmp)
        pg.close()
        pg, errs2 = _open(b, compose_loop(theme, imgs), tmp, "loop.html")
        seek(pg, 0.0)
        pg.screenshot(path=str(out / "loopcard-start.jpg"), type="jpeg", quality=88)
        seek(pg, 4.5)
        pg.screenshot(path=str(out / "loopcard-mid.jpg"), type="jpeg", quality=88)
        seek(pg, 8.995)
        pg.screenshot(path=str(out / "loopcard-end.jpg"), type="jpeg", quality=88)
        if "--no-video" not in argv:
            frames_to_mp4(pg, out / "loopcard.mp4", 9.0, fps, tmp)
        b.close()
    errs += errs2
    if errs:
        print("LỖI JS:", *errs, sep="\n  ")
    print(f"đã dựng preview -> {out}")


if __name__ == "__main__":
    main(sys.argv[1:])

"""Xem thử biến thể cảnh Short (#885): dựng một composition nhiều cảnh (mỗi biến thể một cảnh), chụp khung cuối từng cảnh.

    python motion/stier/variant_preview.py <thư mục ra> [--theme case|mim|ck]

Ra: <thư mục>/<loại>-<biến thể>.jpg (1080x1920) + all.jpg (lưới 4 cột, mỗi ô 360x640). Không TTS, không render video, không đụng output/.
Cần playwright + Chrome/Edge cài sẵn. Tải gsap từ CDN như build.py.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parents[1]))   # factory.console
import themes  # noqa: E402
import build  # noqa: E402

HF = HERE.parent / "hf"
SEG = 3.4
WORDS = "Câu đọc mẫu để kiểm vùng phụ đề dưới đáy".split()


def sample_scenes() -> list[dict]:
    out = []

    def add(sc, **kw):
        out.append({**sc, **kw})
    for v, c in (("stack", dict(to=2500000, label="NGƯỜI MẤT VIỆC", sub={"text": "THEO BÁO CÁO NĂM 2023", "at": 2.0})),
                 ("ring", dict(to=73, suffix="%", label="DOANH NGHIỆP ĐÓNG CỬA", sub={"text": "THEO BÁO CÁO NĂM 2023", "at": 2.0})),
                 ("odometer", dict(to=26000, suffix=" LẠNG VÀNG", label="GIẤU TRONG TƯỜNG KÉP", sub={"text": "THANH SỬ CẢO", "at": 2.0}))):
        add({"type": "counter", "variant": v, "from": 0, "at": 0.4, "until": 1.8, "labelAt": 1.7, **c})
    for v, c in (("tearcal", dict(date="21.08.1911", day="THỨ HAI", groupAt=[0.4, 0.8, 1.2], sub={"text": "BẢO TÀNG LOUVRE", "at": 1.6}, stamp={"text": "ĐÓNG CỬA", "at": 2.0})),
                 ("postmark", dict(date="11.06.1962", day="ĐÊM", groupAt=[0.5, 0.9, 1.3], sub={"text": "VỊNH SAN FRANCISCO", "at": 1.7}, stamp={"text": "MẤT TÍCH", "at": 2.1})),
                 ("typed", dict(date="THÁNG 3 NĂM 1911", day="HỒ SƠ", groupAt=[0.4, 0.9, 1.4], sub={"text": "VỤ ÁN CHƯA CÓ LỜI ĐÁP", "at": 2.0}))):
        add({"type": "date", "variant": v, "dayAt": 0.2, **c})
    for v, t in (("glitch", "CHÍ MẠNG"), ("slice", "CHƯA GỒM VAT"), ("zoom", "CHƯA PHẢI\nRADIO ĐẦU"), ("outline", "AN TOÀN"), ("ink", "CHƯA CHẮC\nĐÃ AN TOÀN"), ("banner", "THỨ TỰ ẤY\nLÀ CẢ BÀI HỌC")):
        add({"type": "slam", "variant": v, "text": t, "sub": "PHÒNG THÍ NGHIỆM DÈ DẶT ≠ THỊ TRƯỜNG", "at": 0.9})
    items = [{"text": "Một khoản vay", "at": 0.3}, {"text": "TRẢ 8 NĂM", "at": 0.9, "acc": True}, {"text": "lãi suất thả nổi, tăng", "at": 1.5, "sm": True}, {"text": "mà không ai báo", "at": 2.1}]
    for v in ("wordstack", "ticker", "karaoke"):
        add({"type": "kinetic", "variant": v, "items": [dict(q) for q in items]})
    return out


def compose(theme: str) -> tuple[str, list[str]]:
    th = themes.THEMES[theme]
    scenes = sample_scenes()
    names = []
    for i, s in enumerate(scenes):
        s["t0"], s["t1"] = round(i * SEG, 3), round((i + 1) * SEG, 3)
        for key in ("at", "until", "labelAt", "dayAt"):
            if key in s:
                s[key] = round(s["t0"] + s[key], 3)
        if "groupAt" in s:
            s["groupAt"] = [round(s["t0"] + x, 3) for x in s["groupAt"]]
        for key in ("sub", "stamp"):
            if isinstance(s.get(key), dict) and "at" in s[key]:
                s[key] = {**s[key], "at": round(s["t0"] + s[key]["at"], 3)}
        for q in s.get("items", []):
            q["at"] = round(s["t0"] + q["at"], 3)
        names.append(f'{s["type"]}-{s.get("variant", "classic")}')
    dur = round(len(scenes) * SEG, 3)
    lines = [{"start": sc["t0"], "end": sc["t1"], "text": " ".join(WORDS),
              "words": [{"w": w, "t": round(sc["t0"] + 0.3 + j * 0.3, 3)} for j, w in enumerate(WORDS)]} for sc in scenes]
    case = {"slug": "variant-preview", "dur": dur, "seed": 7, "accent": th["accent"], "kicker": "XEM THỬ", "sub": "BIẾN THỂ CẢNH", "acc": [],
            "lines": lines, "imgs": {}, "geo": {}, "scenes": scenes, "theme": th["js"]}
    html = (build.HTML.replace("{slug}", "variant-preview").replace("{dur}", str(dur)).replace("{title}", "xem thử")
            .replace("{cls}", th["js"].get("cls", "")).replace("{videos}", "")
            .replace("{css}", (f'\n<link rel="stylesheet" href="assets/engine/{th["js"]["css"]}" />' if th["js"].get("css") else "")))
    html = html.replace('<script src="assets/cases/variant-preview/data.js"></script>', "<script>window.CASE = " + json.dumps(case, ensure_ascii=False) + ";</script>")
    html = html.replace("<head>", f'<head><base href="{HF.as_uri()}/" />', 1)
    return html, names


def main(argv: list[str]) -> None:
    from factory.console import utf8_console
    utf8_console()
    from PIL import Image
    from playwright.sync_api import sync_playwright
    out = Path(argv[0])
    theme = argv[argv.index("--theme") + 1] if "--theme" in argv else "case"
    out.mkdir(parents=True, exist_ok=True)
    html, names = compose(theme)
    tmp = Path(tempfile.mkdtemp(prefix="shortvar_")) / "p.html"
    tmp.write_text(html, encoding="utf-8")
    shots = []
    with sync_playwright() as p:
        try:
            b = p.chromium.launch(channel="chrome")
        except Exception:
            b = p.chromium.launch(channel="msedge")
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(tmp.as_uri())
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        try:
            pg.wait_for_function("!!(window.__timelines && window.__timelines.main)", timeout=30000)
        except Exception:
            print("timeline không đăng ký:", *errs, sep="\n  ")
            raise
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(1500)
        for i, name in enumerate(names):
            pg.evaluate(f"(window.__timelines.main.pause().time({(i + 1) * SEG - 0.35}, false), 0)")
            pg.wait_for_timeout(150)
            f = out / f"{name}.jpg"
            pg.screenshot(path=str(f), type="jpeg", quality=88)
            shots.append(f)
        b.close()
    if errs:
        print("LỖI JS:", *errs, sep="\n  ")
    cols = 4
    rows = (len(shots) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 360, rows * 640), "#222")
    for i, f in enumerate(shots):
        sheet.paste(Image.open(f).convert("RGB").resize((360, 640)), ((i % cols) * 360, (i // cols) * 640))
    sheet.save(out / "all.jpg", quality=90)
    print(f"đã chụp {len(shots)} khung -> {out}")


if __name__ == "__main__":
    main(sys.argv[1:])

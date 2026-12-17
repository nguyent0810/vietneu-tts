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
    # đợt 2
    for v, kw in (("polaroid", dict(label={"text": "SALON CARRÉ, 1911", "at": 1.2}, credit="TƯ LIỆU LỊCH SỬ", stamp={"text": "BỊ ĐÁNH CẮP", "at": 2.0})),
                  ("halfsplit", dict(label={"text": "KHÔNG AI CANH PHÒNG NÀY", "at": 1.0}, credit="TƯ LIỆU LỊCH SỬ", stamp={"text": "MẤT TÍCH", "at": 2.0})),
                  ("stampcrop", dict(label={"text": "CHI TIẾT CHƯA AI THẤY", "at": 1.2}, credit="TƯ LIỆU LỊCH SỬ", stamp={"text": "CHƯA GIẢI", "at": 2.0}))):
        add({"type": "photo", "variant": v, "img": "pic1" if v != "halfsplit" else "pic2"}, at=0.2, **kw)
    bars = [{"label": "VÀNG", "v": 78, "text": "+78%", "at": 0.4}, {"label": "CHỨNG KHOÁN", "v": 41, "text": "+41%", "at": 0.9, "c": "ref"}, {"label": "TIẾT KIỆM", "v": 6, "text": "+6%", "at": 1.4, "c": "down"}, {"label": "USD", "v": 22, "text": "+22%", "at": 1.9}]
    for v in ("race", "lollipop"):
        add({"type": "chart", "variant": v, "title": "LỢI NHUẬN 2020-2025", "unit": "% / 5 NĂM", "bars": [dict(b) for b in bars], "note": "NGUỒN: SỐ LIỆU TỰ TÍNH"})
    add({"type": "chart", "variant": "area", "kind": "line", "title": "VN-INDEX 2022", "unit": "ĐIỂM", "min": 850, "max": 1600, "note": "DỮ LIỆU: VN-INDEX",
         "points": [{"x": 0, "v": 1528, "at": 0.3, "tag": "1.529", "pos": "t"}, {"x": 2.8, "v": 1292, "at": 1.0, "tag": "1.292", "pos": "b"}, {"x": 6, "v": 1100, "at": 1.7, "tag": "1.100", "pos": "b"}, {"x": 10, "v": 1020, "at": 2.4, "tag": "1.020", "pos": "b"}],
         "ticks": [{"x": 0, "label": "6/1"}, {"x": 6, "label": "30/6"}, {"x": 10, "label": "15/11"}]})
    add({"type": "ledger", "variant": "receipt", "title": "BẰNG CHỨNG", "rows": [{"k": "TÌNH BÁO ANH", "v": "KHÔNG", "at": 0.5}, {"k": "TÌNH BÁO PHÁP", "v": "KHÔNG", "at": 1.0}, {"k": "NHÂN CHỨNG", "v": "1 NGƯỜI", "at": 1.5}], "total": {"k": "TỔNG BẰNG CHỨNG", "v": "0", "at": 2.1}})
    add({"type": "cards3d", "variant": "versus", "title": "AI THẮNG?", "cards": [{"k": "MÁY", "v": "99,8%", "sub": "ĐỘ CHÍNH XÁC", "at": 0.6, "c": "acc"}, {"k": "NGƯỜI", "v": "94%", "sub": "ĐỘ CHÍNH XÁC", "at": 1.5}], "note": "NGUỒN: BÁO CÁO 2023"})
    items = [{"year": "1911", "text": "Bức tranh biến mất", "at": 0.4}, {"year": "1913", "text": "Tìm thấy ở Florence", "at": 1.0}, {"year": "1914", "text": "Trở lại Louvre", "at": 1.6}, {"year": "KHÔNG HỐI LỘ", "text": "Sử không nói ông nhận tiền", "at": 2.2}]
    for v in ("zigzag", "bigyear"):
        add({"type": "timeline", "variant": v, "title": "DÒNG THỜI GIAN", "items": [dict(q) for q in items]})
    add({"type": "explode", "variant": "layers", "title": "MỘT KHOẢN PHÍ CÓ BỐN TẦNG", "explodeAt": 0.8, "layers": [
        {"t": "PHÍ QUẢN LÝ", "s": "TRỪ NGẦM MỖI NĂM", "at": 0.3}, {"t": "PHÍ GIAO DỊCH", "s": "MỖI LẦN MUA BÁN", "at": 0.5, "acc": True},
        {"t": "THUẾ", "s": "KHI CHỐT LỜI", "at": 0.7}, {"t": "TIỀN GỐC", "s": "PHẦN CÒN LẠI", "at": 0.9}]})
    return out


def make_images(tmp: Path) -> dict:
    from PIL import Image, ImageDraw
    imgs = {}
    for key, (w, h) in {"pic1": (1600, 1100), "pic2": (1200, 1500)}.items():
        im = Image.new("RGB", (w, h), "#3a2f26")
        dr = ImageDraw.Draw(im)
        for i in range(0, w, 80):
            dr.rectangle([i, 0, i + 40, h], fill="#4a3d32")
        dr.ellipse([w * .3, h * .15, w * .7, h * .75], fill="#b89a6a", outline="#f4f1ea", width=12)
        dr.rectangle([w * .1, h * .8, w * .9, h * .95], fill="#241b14")
        f = tmp / f"{key}.jpg"
        im.save(f, quality=85)
        imgs[key] = {"src": f.as_uri(), "w": w, "h": h}
    return imgs


def _shift(o, t0: float) -> None:
    """Mốc thời gian trong dữ liệu mẫu tính từ đầu cảnh -> tuyệt đối (mọi khoá at/until/labelAt/dayAt/groupAt, lồng nhau)."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("at", "until", "labelAt", "dayAt") and isinstance(v, (int, float)):
                o[k] = round(t0 + v, 3)
            elif k == "groupAt":
                o[k] = [round(t0 + x, 3) for x in v]
            else:
                _shift(v, t0)
    elif isinstance(o, list):
        for x in o:
            _shift(x, t0)


def compose(theme: str, imgs: dict | None = None) -> tuple[str, list[str]]:
    th = themes.THEMES[theme]
    scenes = sample_scenes()
    names = []
    for i, s in enumerate(scenes):
        s["t0"], s["t1"] = round(i * SEG, 3), round((i + 1) * SEG, 3)
        _shift(s, s["t0"])
        names.append(f'{s["type"]}-{s.get("variant", "classic")}')
    dur = round(len(scenes) * SEG, 3)
    lines = [{"start": sc["t0"], "end": sc["t1"], "text": " ".join(WORDS),
              "words": [{"w": w, "t": round(sc["t0"] + 0.3 + j * 0.3, 3)} for j, w in enumerate(WORDS)]} for sc in scenes]
    case = {"slug": "variant-preview", "dur": dur, "seed": 7, "accent": th["accent"], "kicker": "XEM THỬ", "sub": "BIẾN THỂ CẢNH", "acc": [],
            "lines": lines, "imgs": imgs or {}, "geo": {}, "scenes": scenes, "theme": th["js"]}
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
    tdir = Path(tempfile.mkdtemp(prefix="shortvar_"))
    html, names = compose(theme, make_images(tdir))
    tmp = tdir / "p.html"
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

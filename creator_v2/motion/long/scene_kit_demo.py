"""Tờ xem thử scene_kit (#876 đợt B): dựng mỗi loại cảnh mới / ít dùng bằng hàm scene_kit trên ảnh tổng hợp, chụp khung cuối ->
lưới 2 cột 800x450 (all.jpg). Chạy từ creator_v2 (cần Pillow, playwright + Chrome):

    python motion/long/scene_kit_demo.py [thư mục ra] [--only compare,doc]

Không render video, không ghi vào data/ hay output/. Ảnh tạm nằm ở motion/hf/_skdemo* và được xoá khi xong."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "motion"), str(ROOT)]

import build_long as BL  # noqa: E402
import scene_kit as K  # noqa: E402

SEG = 10.0
TMP = BL.HF / "_skdemo"


def make_images() -> dict:
    from PIL import Image, ImageDraw
    TMP.mkdir(parents=True, exist_ok=True)
    imgs = {}

    def save(key, im, **extra):
        p = TMP / f"{key}.png" if im.mode == "RGBA" else TMP / f"{key}.jpg"
        im.save(p)
        imgs[key] = {"src": p.as_uri(), "w": im.width, "h": im.height, **extra}

    im = Image.new("RGB", (2400, 1200))
    d = ImageDraw.Draw(im)
    for y in range(1200):
        d.line([(0, y), (2400, y)], fill=(40 + y // 12, 55 + y // 14, 80 + y // 9))
    for x, h in [(150, 500), (500, 760), (900, 420), (1300, 820), (1750, 600), (2100, 700)]:
        d.rectangle([x, 1200 - h, x + 260, 1200], fill=(22, 26, 34))
        for wy in range(1200 - h + 40, 1180, 70):
            d.rectangle([x + 40, wy, x + 80, wy + 30], fill=(230, 200, 110))
            d.rectangle([x + 150, wy, x + 190, wy + 30], fill=(230, 200, 110))
    save("pic", im)
    from PIL import ImageFont
    page = Image.new("RGB", (1200, 1700), (232, 222, 196))
    d = ImageDraw.Draw(page)
    try:
        big, body = ImageFont.truetype("times.ttf", 64), ImageFont.truetype("times.ttf", 42)
    except OSError:
        big = body = ImageFont.load_default()
    d.text((80, 80), "BIÊN BẢN VỤ VIỆC", fill=(50, 40, 30), font=big)
    d.line([(80, 170), (1120, 170)], fill=(90, 80, 70), width=3)
    lines = ["Ngày 14 tháng 3, lúc 21 giờ 40 phút, tổ công tác", "đã có mặt tại hiện trường theo tin báo của người dân.",
             "Nạn nhân được phát hiện trong căn phòng khoá trái,", "cửa sổ đóng, không có dấu hiệu bị cạy phá.",
             "Trên bàn có một lá thư viết dở chưa ký tên.", "Chữ viết khác hẳn các tài liệu lưu trong hồ sơ.",
             "Nhân chứng khai rằng nghe tiếng động lúc 21 giờ.", "Không ai thấy người lạ ra vào toà nhà đêm đó."] * 3
    for k, ln in enumerate(lines[:20]):
        d.text((80, 220 + k * 70), ln, fill=(55, 48, 40), font=body)
    save("page", page)
    fig = Image.new("RGBA", (1200, 700), (0, 0, 0, 0))
    ImageDraw.Draw(fig).ellipse([420, 90, 780, 700], fill=(180, 70, 60, 255))
    save("pic_cut", fig)
    imgs["pic"]["cut"] = imgs["pic_cut"]["src"]
    return imgs


def specs() -> list[tuple[str, dict, float]]:
    """(nhãn, cảnh, giây chụp tính từ đầu cảnh)."""
    return [
        ("compare", K.compare({"eyebrow": "PHƯƠNG ÁN A", "title": "Gửi tiết kiệm", "body": "Lãi thấp, gần như không rủi ro.", "badge": "AN TOÀN"},
                              {"eyebrow": "PHƯƠNG ÁN B", "title": "Mua cổ phiếu", "body": "Lãi cao hơn nhưng có thể lỗ.", "badge": "RỦI RO"},
                              title="HAI CÁCH GIỮ TIỀN", bg="pic"), 7.5),
        ("doc", K.doc("page", [(0.5, 0.12, 1.0, 1.0), (0.5, 0.27, 1.12, 3.5), (0.5, 0.45, 1.12, 7.0)], marks=[(0.06, 0.25, 0.88, 0.032, 3.8)]), 5.0),
        ("stat", K.stat(72, "NGƯỜI DÙNG BỊ LỪA QUA TIN NHẮN", suffix="%", ring=0.72, at=0.5, until=3.0, bg="pic", sub={"text": "THEO KHẢO SÁT MẪU", "at": 4.0}), 8.0),
        ("list", K.list_([("Kiểm tra số gửi", 1.0), ("Không bấm đường dẫn lạ", 2.5), ("Gọi lại số chính thức", 4.0), ("Báo cho ngân hàng", 5.5)],
                         title="BỐN BƯỚC", how="stack", bg="pic"), 8.0),
        ("glass", K.glass("Có những quyết định *không* ai thấy,\nnhưng nó đổi cả đời.", bg="pic", k_label="LỜI KỂ", by="NHÂN CHỨNG"), 6.5),
        ("pano", K.pano("pic", [(0.0, 0.5), (1.0, 9.5)]), 6.0),
        ("escape", K.escape("pic", head="BƯỚC RA KHỎI KHUNG", push_at=2.0), 8.0),
        ("zoom", K.zoom("pic", dive=0.8), 9.0),
        ("calendar", K.calendar([1, 3, 2024], 6, 8.0, label="NGÀY", bg="pic"), 9.0),
        ("woodcut", K.woodcut("BẢN ÁN · TỬ HÌNH", motif="house", sid=1), 6.0),
        ("film16", K.film16("NGÀY CUỐI", kicker="HỒ SƠ", sub="Thư viện tư liệu", year=1962, sid=2), 6.0),
        ("blueprint", K.blueprint(scene="house", title="MẶT BẰNG", sub="Hiện trường", sid=3), 6.0),
        ("pencil", K.pencil("pagoda", title="KÝ HOẠ", sub="Nét chì", sid=4), 6.0),
        ("papercut", K.papercut("pagoda", text="ĐÊM CUỐI", sub="Cắt giấy", time="night", sid=5), 6.0),
        ("oneline", K.oneline([{"motif": "lotus", "at": 0.8, "label": "MỘT"}, {"motif": "mountain", "at": 2.4, "label": "HAI"}], title="MỘT NÉT", sid=6), 6.0),
    ]


def main(argv=None) -> int:
    from factory.console import utf8_console
    utf8_console()
    argv = list(sys.argv[1:] if argv is None else argv)
    only = None
    if "--only" in argv:
        i = argv.index("--only")
        only = set(argv[i + 1].split(","))
        del argv[i:i + 2]
    out = Path(argv[0]) if argv else ROOT / "output" / "_scene_kit_preview"
    out.mkdir(parents=True, exist_ok=True)
    from PIL import Image, ImageDraw
    from playwright.sync_api import sync_playwright
    try:
        imgs = make_images()
        items = [x for x in specs() if not only or x[0] in only]
        scenes, times = [], []
        for i, (label, sc, cap) in enumerate(items):
            sc = {**sc, "t0": i * SEG, "t1": (i + 1) * SEG}
            # mốc tương đối trong cảnh -> tuyệt đối (tay viết trong specs() là giây từ đầu cảnh)
            sc = _shift(sc, i * SEG)
            scenes.append(sc)
            times.append(i * SEG + cap)
        case = {"dur": len(items) * SEG, "seed": 876, "hud": {"t": "SCENE KIT"}, "lines": [], "imgs": imgs, "scenes": scenes, "look": None}
        html = BL.html_for(True)
        html = html.replace('<script src="{data}"></script>', '<script>window.CASE = ' + json.dumps(case, ensure_ascii=False).replace("</", "<\\/") + ";</script>")
        html = (html.replace("{fonts}", BL.variety.fonts_url(None)).replace("{dur}", str(int(case["dur"])))
                .replace("{title}", "scene kit").replace("{videos}", ""))
        page_file = BL.HF / "_skdemo.html"
        page_file.write_text(html, encoding="utf-8")
        frames = []
        with sync_playwright() as p:
            b = p.chromium.launch(channel="chrome")
            pg = b.new_page(viewport={"width": 1920, "height": 1080})
            errs = []
            pg.on("pageerror", lambda e: (errs.append(str(e)), print("pageerror", str(e)[:300])))
            pg.on("console", lambda m: print("console", m.type, m.text[:200]) if True else None)
            pg.set_default_timeout(30000)
            pg.goto(page_file.as_uri(), wait_until="load")
            print("state", pg.evaluate("[Object.keys(window.__timelines), document.getElementById(\"stage\").children.length]"))
            pg.wait_for_function("!!(window.__timelines && window.__timelines.main)")
            pg.wait_for_timeout(1500)
            for (label, _, _), t in zip(items, times):
                pg.evaluate(f"(window.__timelines.main.pause().seek({t}, false), 0)")
                pg.wait_for_timeout(250)
                f = out / f"{label}.png"
                pg.screenshot(path=str(f))
                frames.append((label, f))
            b.close()
        if errs:
            print("LỖI JS:", errs[:3])
        cols, w, h = 2, 800, 450
        sheet = Image.new("RGB", (cols * w, ((len(frames) + 1) // cols) * h), (20, 20, 20))
        for k, (label, f) in enumerate(frames):
            cell = Image.open(f).convert("RGB").resize((w, h))
            dr = ImageDraw.Draw(cell)
            dr.rectangle([0, h - 34, 190, h], fill=(0, 0, 0))
            dr.text((8, h - 29), label, fill=(255, 235, 120), font=_font())
            sheet.paste(cell, ((k % cols) * w, (k // cols) * h))
            f.unlink()
        sheet.save(out / "all.jpg", quality=88)
        print(out / "all.jpg", [x[0] for x in frames])
        return 1 if errs else 0
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
        (BL.HF / "_skdemo.html").unlink(missing_ok=True)


def _font():
    from PIL import ImageFont
    try:
        return ImageFont.truetype("arialbd.ttf", 22)
    except OSError:
        return ImageFont.load_default()


def _shift(o, dt):
    """Cộng dt vào mọi khoá mốc (at, *At, until, endAt) kiểu số."""
    if isinstance(o, dict):
        return {k: (round(v + dt, 3) if (k in ("at", "until", "endAt", "panelAt", "textAt", "pushAt", "labelAt") or k.endswith("At")) and isinstance(v, (int, float)) and not isinstance(v, bool) else _shift(v, dt)) for k, v in o.items()}
    if isinstance(o, list):
        return [_shift(x, dt) for x in o]
    return o


if __name__ == "__main__":
    raise SystemExit(main())

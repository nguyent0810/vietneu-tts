"""Bản hình mới cho fs_bang3_17..20 (24/12/2026): giữ lưới lịch cả tháng + khoanh ngày, dữ kiện, lời, giọng của build_fs_nt_t3t4;
đổi khung 0 thành đúng câu người ta gõ tìm, đáp án sáng ngay trong lịch, mỗi bài một bộ tranh nền hợp việc.

Tranh nền: output/cl_staging/fs/art_nt_t3t4/*.png (không chữ). Giọng lấy nguyên từ hyperframes_short/jobs/<id>/assets/vo.wav.
    .venv/bin/python builders/short/build_fs_nt_t3t4_v2.py --html [--only id]
    .venv/bin/python builders/short/build_fs_nt_t3t4_v2.py --render --only id
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import inspect
import io
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_fs_nt_t3t4 as V1  # noqa: E402

M, T = V1.M, V1.T
G, B = M.G, M.B
ROOT, FS, OUT = V1.ROOT, V1.FS, V1.OUT
ART = FS / "art_nt_t3t4"
RENDER_DIR = T.GROK / "render_fs_nt_v2"
RENDER_DIR.mkdir(parents=True, exist_ok=True)
M.RENDER_DIR = G.RENDER_DIR = B.RENDER_DIR = B.ROOT_RENDER_DIR = T.RENDER_DIR = RENDER_DIR
B.BATCH = T.BATCH = "fs_nt_t3t4_v2"


def _render_9s():
    """render_one của shortbuild/fs_bang.py với sàn 9 giây như bản gốc (chỉ đổi hằng số, không sửa engine)."""
    src = inspect.getsource(B.render_one)
    assert src.count("10.0") == 2, src.count("10.0")
    ns = B.__dict__.copy()
    exec(compile(src.replace("10.0", "9.0"), "render_9s", "exec"), ns)  # noqa: S102
    return ns["render_one"]


def art(name: str, ha: int = 0, nen: str = "#000000", toi: int = 215) -> str:
    """Ảnh nền phủ 1080x1920; ha > 0: hạ phần dưới xuống bấy nhiêu px bằng cách giãn mảng nền trơn ở giữa."""
    from PIL import Image
    im = Image.open(ART / name).convert("RGB")
    w, h = im.size
    k = max(1080 / w, 1920 / h)
    im = im.resize((round(w * k), round(h * k)), Image.LANCZOS)
    x, y = (im.width - 1080) // 2, (im.height - 1920) // 2
    im = im.crop((x, y, x + 1080, y + 1920))
    if ha:
        z = Image.new("RGB", im.size)
        z.paste(im.crop((0, 0, 1080, 560)), (0, 0))
        z.paste(im.crop((0, 560, 1080, 1160)).resize((1080, 600 + ha), Image.LANCZOS), (0, 560))
        z.paste(im.crop((0, 1160, 1080, 1920 - ha)), (0, 1160 + ha))
        im = z
    if toi:                                  # hoạ tiết góc trên tối bớt ở chỗ có chữ tiêu đề, sáng dần ra mép
        from PIL import ImageDraw, ImageFilter
        m = Image.new("L", im.size, 0)
        ImageDraw.Draw(m).rounded_rectangle((150, 60, 930, 400), 60, fill=toi)
        im = Image.composite(Image.new("RGB", im.size, nen), im, m.filter(ImageFilter.GaussianBlur(38)))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


SKIN = {
    "fs_bang3_17": {"art": "cuoi_phuong_thap_916.png", "gold": "#ffd77e", "ink": "#fff3dc", "deep": "#3a0505", "hot": "#a3140f", "bgm": "bathed_in_the_light.mp3",
                    "title": ["THÁNG 3/2027", "NGÀY NÀO TỐT", "ĐỂ CƯỚI HỎI?"], "twist": "KHÔNG CÓ NGÀY CƯỚI ĐỦ LUẬT", "tag": {17: "ĂN HỎI"},
                    "the": [["CƯỚI SỚM", "26/2", "Thứ Sáu", "21/1 âm", 8 / 17], ["ĂN HỎI", "17/3", "Thứ Tư", "10/2 âm", 4 / 17], ["CƯỚI MUỘN", "5/4", "Thứ Hai", "29/2 âm", 14 / 17]],
                    "chinh": 1, "shown": ["Tháng 3 không có ngày cưới đủ luật.", "Ăn hỏi có ngày 17. Cưới thì 26/2, hoặc mùng 5/4."], "cap_w": 430, "ha": 150},
    # Ba bài dưới: chờ Lead duyệt mẫu 17 rồi mới tạo tranh và dựng. Tranh cùng nguyên tắc: giữa trơn tối, hoạ tiết ở hai góc trên và dải đáy.
    "fs_bang3_18": {"mai": True, "bq": (540, 775, 405), "art": "nen_18.png", "gold": "#ffd98a", "ink": "#eef4ff", "deep": "#050d22", "hot": "#a3140f", "bgm": "ripples.mp3",
                    "title": ["THÁNG 3/2027", "NGÀY NÀO ĐẸP?", "NGÀY NÀO KIÊNG?"], "fs_b": 82, "twist": "11 NGÀY ĐẸP · 10 NGÀY KIÊNG", "kieng": True,
                    "shown": ["Tháng 3 có 11 ngày hoàng đạo sạch.", "Ngày khoanh đỏ là đẹp, dải dưới là ngày kiêng."], "cap_w": 620},
    "fs_bang3_19": {"mai": True, "lb": (510, 1768, 132), "art": "nen_19.png", "gold": "#ffcf7a", "ink": "#fff4e0", "deep": "#1d0f05", "hot": "#9c2412", "bgm": "wood_and_metal_and_water.mp3",
                    "title": ["THÁNG 4/2027", "NGÀY NÀO TỐT", "ĐỂ LÀM NHÀ?"], "fs_b": 88, "twist": "CHỈ 2 NGÀY ĐỦ LUẬT", "gio": True,
                    "shown": ["Tháng 4 có 2 ngày làm nhà.", "Ngày 5 và 17, lưu lại nhé."], "cap_w": 800},
    "fs_bang3_20": {"mai": True, "art": "nen_20.png", "gold": "#ffd98a", "ink": "#f3fff6", "deep": "#03231a", "hot": "#a3140f", "bgm": "clean_soul.mp3",
                    "title": ["THÁNG 4/2027", "KHAI TRƯƠNG", "NGÀY NÀO TỐT?"], "fs_b": 88, "twist": "2 NGÀY, HỢP CẢ NHẬP TRẠCH", "gio": True,
                    "shown": ["Tháng 4 có 2 ngày khai trương.", "Ngày 5 và 17, về nhà mới cũng được."], "cap_w": 620},
}


def rgb(h: str) -> str:
    return ",".join(str(int(h[i:i + 2], 16)) for i in (1, 3, 5))


HAU_THIEN = [("Khảm", "010"), ("Cấn", "100"), ("Chấn", "001"), ("Tốn", "110"), ("Ly", "101"), ("Khôn", "000"), ("Đoài", "011"), ("Càn", "111")]
# Theo chiều kim đồng hồ từ Bắc (trên cùng); hào ghi từ ngoài vào tâm (hào trên cùng ở ngoài). Khớp assets/symbol_library/bat_quai_hau_thien_gold.png.


def bat_quai(mau: str, r1: float, r0: float, day: float = 1.0) -> str:
    """Tám quẻ Hậu Thiên trong vành r0..r1, tâm (0, 0)."""
    h = (r1 - r0) / 3.7
    w = r1 * .40
    out = ""
    for i, (_ten, hao) in enumerate(HAU_THIEN):
        b = ""
        for k, v in enumerate(hao):
            y = -r1 + k * h * 1.35
            b += (f'<rect x="{-w / 2:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}"/>' if v == "1" else
                  f'<rect x="{-w / 2:.1f}" y="{y:.1f}" width="{w * .43:.1f}" height="{h:.1f}"/><rect x="{w * .07:.1f}" y="{y:.1f}" width="{w * .43:.1f}" height="{h:.1f}"/>')
        out += f'<g transform="rotate({i * 45})">{b}</g>'
    return f'<g fill="{mau}" opacity="{day}">{out}</g>'


def thai_cuc(r: float, sang: str, toi: str) -> str:
    return (f'<circle r="{r}" fill="{toi}"/><path d="M0,{-r} A{r / 2},{r / 2} 0 0 1 0,0 A{r / 2},{r / 2} 0 0 0 0,{r} A{r},{r} 0 0 1 0,{-r} Z" fill="{sang}"/>'
            f'<circle cy="{-r / 2}" r="{r * .15}" fill="{toi}"/><circle cy="{r / 2}" r="{r * .15}" fill="{sang}"/>')


def la_ban(r: float, gold: str) -> str:
    """La bàn vẽ bằng mã: 12 chi đúng phương (Tý Bắc, Mão Đông, Ngọ Nam, Dậu Tây), 8 quẻ Hậu Thiên, kim chỉ Bắc."""
    chi = "".join(f'<text transform="rotate({i * 30}) translate(0 {-r * .845:.1f})" text-anchor="middle" dominant-baseline="middle" font-size="{r * .115:.1f}" font-weight="900" fill="#3a1505">{c}</text>' for i, c in enumerate(M.CHI))
    vach = "".join(f'<path transform="rotate({i * 15 + 7.5})" d="M0,{-r * .93:.1f} V{-r * .76:.1f}" stroke="#7a4a14" stroke-width="{r * .008:.1f}"/>' for i in range(24) if i % 2)
    return (f'<g filter="url(#bong)"><circle r="{r}" fill="#5a2d0c"/><circle r="{r * .96:.1f}" fill="{gold}"/><circle r="{r * .93:.1f}" fill="#f6dfa6"/></g>{chi}{vach}<circle r="{r * .74:.1f}" fill="#3b1a08" stroke="{gold}" stroke-width="{r * .02:.1f}"/>'
            f'{bat_quai(gold, r * .69, r * .46)}<circle r="{r * .40:.1f}" fill="#fff4d6" stroke="{gold}" stroke-width="{r * .025:.1f}"/>'
            f'<g id="kim"><path d="M0,{-r * .36:.1f} L{r * .05:.1f},0 H{-r * .05:.1f} Z" fill="#c3231a"/><path d="M0,{r * .36:.1f} L{r * .05:.1f},0 H{-r * .05:.1f} Z" fill="#33363d"/><circle r="{r * .05:.1f}" fill="{gold}"/></g>')


def lop_phu(it: dict) -> str:
    """Lớp vẽ bằng mã đè lên tranh: thứ phải đúng (quẻ, phương vị) thì không giao cho ảnh AI."""
    s = SKIN[it["id"]]
    if s.get("bq"):
        x, y, r = s["bq"]
        return f'<g transform="translate({x} {y})">{bat_quai("#7a4e12", r, r * .66, .78)}<circle r="{r * .60:.1f}" fill="none" stroke="#7a4e12" stroke-width="5" opacity=".6"/><g opacity=".85">{thai_cuc(r * .42, "#fff3cf", "#6b430f")}</g></g>'
    if s.get("lb"):
        x, y, r = s["lb"]
        return f'<g transform="translate({x} {y})">{la_ban(r, s["gold"])}</g>'
    return ""


def khoi_duoi(it: dict) -> tuple[str, list[float]]:
    """Khối dưới lịch: thẻ ngày (17), dải ngày kiêng (18), hai thẻ lớn có giờ hoàng đạo (19, 20). Trả HTML và mốc nhấn theo câu 2."""
    s = SKIN[it["id"]]
    if s.get("the"):
        return "".join(f'<div class="th{" chinh" if i == s["chinh"] else ""}"><div class="l1">{a}</div><div class="l2">{b}</div><div class="l3">{c}<br/>{d}</div></div>'
                       for i, (a, b, c, d, _w) in enumerate(s["the"])), [w for *_x, w in s["the"]]
    if s.get("kieng"):
        kg = [x["ngay_so"] for x in V1.month(it["m"]) if x["kieng"]]
        return f'<div class="th kg"><div class="l1">{len(kg)} NGÀY HAY KIÊNG VIỆC LỚN</div><div class="ks">{"".join(f"<span>{n}</span>" for n in kg)}</div></div>', [.55]
    out = ""
    for x in it["days"]:
        gio = " · ".join(M.HOURS[g] for g in x["gio"] if 3 <= g <= 9)
        out += (f'<div class="th to"><div class="l2">{x["ngay_so"]}/{it["m"]}</div><div class="l1">{x["thu"]} · {x["am"]} âm</div><div class="l3">Trực {x["truc"]} · xung {x["xung"]}<br/>{gio.replace(" · ", ", ")}</div></div>')
    return out, [.12, .3]


def check(it: dict, F: dict) -> None:
    """Thẻ và lịch phải khớp facts của bản 1 (đã assert hai cách tính)."""
    if it["id"] == "fs_bang3_17":
        for _lab, d, thu, am, _w in SKIN[it["id"]]["the"]:
            a, b = map(int, d.split("/"))
            x = M.day(dt.date(2027, b, a))
            assert x["hoang"] and not x["kieng"] and x["thu"] == thu and f"{x['am']} âm" == am, (d, x)


def html(it: dict, dur: float, segs: list[dict]) -> str:
    s = SKIN[it["id"]]
    gold, ink, deep, hot = s["gold"], s["ink"], s["deep"], s["hot"]
    good = {x["ngay_so"] for x in it["days"]}
    rows = V1.month(it["m"])
    kieng = {x["ngay_so"] for x in rows if x["kieng"]} if s.get("kieng") else set()
    first = (dt.date(2027, it["m"], 1).weekday() + 1) % 7
    cells = '<div class="ce rong"></div>' * first
    pos = {}
    for x in rows:
        n = x["ngay_so"]
        k = "tot" if n in good else "ki" if n in kieng else ""
        tag = f'<em>{s["tag"][n]}</em>' if n in s.get("tag", {}) else f"<i>{x['am']}</i>"
        cells += f'<div class="ce {k}" data-d="{x["duong"]}"><b>{n}</b>{tag}</div>'
        pos[n] = ((first + n - 1) % 7, (first + n - 1) // 7)
    CW, CH, GX, GY = 116, 108, 9, 8
    rings = ""
    for i, n in enumerate(sorted(good)):
        cx, cy = pos[n][0] * (CW + GX) + CW / 2, pos[n][1] * (CH + GY) + CH / 2
        sp = "".join(f'<path class="sp" transform="translate({cx + dx} {cy + dy})" d="M0,-15 L4,-4 L15,0 L4,4 L0,15 L-4,4 L-15,0 L-4,-4 Z" fill="#fff6d8"/>' for dx, dy in ((-74, -50), (74, -46), (-70, 52), (72, 50)))
        q, dy = (1.14, 6) if s.get("tag") else (.86, 0)         # vòng hẹp lại khi hai ngày đẹp đứng sát nhau
        X = lambda v: f"{cx + v * q:.1f}"        # noqa: E731
        Y = lambda v: f"{cy + v * (1.0 if s.get('tag') else .93):.1f}"  # noqa: E731
        rings += (f'<path class="ring" pathLength="100" d="M{X(-8)},{Y(-63)} C{X(96)},{Y(-71)} {X(108)},{Y(52 + dy)} {X(6)},{Y(63 + dy)} C{X(-104)},{Y(70 + dy)} {X(-110)},{Y(-47)} {X(18)},{Y(-65)}" '
                  f'fill="none" stroke="{hot}" stroke-width="9" stroke-linecap="round" stroke-dasharray="100" stroke-dashoffset="0"/>{sp}')
    mai = bool(s.get("mai"))                 # bố cục có mái: tiêu đề gọn lên, chừa dải mái/trăng/cổng trên tờ lịch
    yt, y0, cc, hh = (500, 594, 1512, 236) if mai else (420, 518, 1500, 258)
    wh = 58 if s.get("kieng") else 48        # bài 18 có vòng khoanh ngay hàng đầu: chừa thêm chỗ dưới tên thứ
    nr = (first + len(rows) + 6) // 7
    the, moc = khoi_duoi(it)
    s2 = segs[1]
    stop = max(3.0, segs[-1]["end"] - .2)
    vien = f"0 0 0 6px {gold}, 0 0 40px 10px {gold}" if len(moc) == 3 else f"0 0 0 4px {gold}, 0 0 16px 2px {gold}"   # hai thẻ rộng: viền mảnh để không dính nhau
    glow = "".join(f'tl.to(th[{i}], {{ scale: {1.05 if len(moc) == 3 else 1.015}, boxShadow: "{vien}", duration: .3, ease: "power2.out" }}, {s2["start"] + (s2["end"] - s2["start"]) * w:.2f})'
                   f'.to(th[{i}], {{ scale: 1, boxShadow: "0 0 0 0px {gold}, 0 0 0px 0px {gold}", duration: .4 }}, {min(stop - .4, s2["start"] + (s2["end"] - s2["start"]) * w + 1.05):.2f});' for i, w in enumerate(moc))
    dust = "".join(f'<circle class="dust" cx="{(i * 397 + 60) % 1080}" cy="{(i * 613 + 90) % 1880}" r="{2 + i % 4}" fill="{gold}" opacity="{.35 + (i % 4) * .12:.2f}"/>' for i in range(34))
    return f"""<!doctype html>
<html lang="vi" data-needs-fit="1">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" />
<style>
{B.font_css()}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: {deep}; font-family: "Be Vietnam Pro", sans-serif; }}
#root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; background: {deep}; }}
#art {{ position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; background: url("{art(s["art"], s.get("ha", 0), deep)}") center / cover; z-index: 0; }}
#orn {{ position: absolute; left: 0; top: 0; z-index: 1; }}
#title {{ position: absolute; left: 40px; width: 1000px; top: {64 if mai else 84}px; text-align: center; z-index: 4; font-weight: 900; line-height: 1.16; color: {ink}; text-shadow: 0 4px 18px rgba(0,0,0,.65); white-space: nowrap; background: radial-gradient(52% 62% at 50% 50%, rgba({rgb(deep)},.80) 0%, rgba({rgb(deep)},.55) 55%, rgba({rgb(deep)},0) 100%); }}
#title .a {{ font-size: {70 if mai else 78}px; color: {gold}; letter-spacing: .01em; }} #title .b {{ font-size: {s.get("fs_b", 98)}px; }}
#twist {{ position: absolute; left: 60px; width: 884px; top: {yt}px; height: 82px; border-radius: 18px; background: linear-gradient(180deg, #ffe7a6, #f0b94a); color: #7a0d08; font-weight: 900; font-size: 50px; line-height: 1.2; display: flex; align-items: center; justify-content: center; z-index: 5; box-shadow: 0 10px 30px rgba(0,0,0,.5); white-space: nowrap; }}
#cal {{ position: absolute; left: 60px; top: {y0}px; width: 884px; border-radius: 26px; padding: 8px 9px 12px; background: rgba({rgb(deep)},{.88 if mai else .66}); border: 3px solid {gold}; z-index: 4; }}
.wd {{ display: grid; grid-template-columns: repeat(7, {CW}px); column-gap: {GX}px; height: {wh}px; }} .wd div {{ text-align: center; font-size: 36px; font-weight: 900; color: {gold}; line-height: 1.25; }}
#luoi {{ position: relative; display: grid; grid-template-columns: repeat(7, {CW}px); grid-auto-rows: {CH}px; gap: {GY}px {GX}px; }}
.ce {{ border-radius: 16px; display: flex; flex-direction: column; align-items: center; justify-content: center; background: rgba(255,226,180,.07); color: rgba(255,236,208,.72); }} .rong {{ background: none; }}
.ce b {{ font-size: 56px; font-weight: 800; line-height: 1.08; }} .ce i {{ font-style: normal; font-size: 27px; font-weight: 700; line-height: 1.15; color: rgba(255,226,186,.72); }}
.tot {{ background: linear-gradient(180deg, #fff0c2, #ffc94f); color: {hot}; box-shadow: 0 0 34px 10px rgba(255,205,90,.65); }} .tot b {{ font-size: 72px; font-weight: 900; line-height: 1; }} .tot em {{ letter-spacing: -.02em; }} .tot em, .tot i {{ font-style: normal; font-size: 27px; font-weight: 900; color: {hot}; line-height: 1.1; white-space: nowrap; }}
#rg {{ position: absolute; left: 0; top: 0; overflow: visible; }}
#the {{ position: absolute; left: 60px; top: {y0 + wh + 20 + nr * (CH + GY) + 14}px; width: 884px; display: grid; grid-template-columns: repeat({len(moc)}, 1fr); gap: {16 if len(moc) == 3 else 28}px; z-index: 5; }}
.th {{ height: {hh}px; border-radius: 24px; background: linear-gradient(180deg, #fff6e0, #ffe3ad); border: 4px solid {gold}; text-align: center; color: {deep}; padding-top: 8px; box-shadow: 0 10px 26px rgba(0,0,0,.45); }}
.l1 {{ font-size: 38px; font-weight: 900; line-height: 1.25; color: {hot}; }} .l2 {{ font-size: 94px; font-weight: 900; line-height: 1.06; letter-spacing: -.02em; color: {hot}; }} .l3 {{ font-size: 36px; font-weight: 800; line-height: 1.2; color: {deep}; }}
.ki {{ background: rgba(190,40,30,.34); }} .to {{ padding-top: 4px; }} .to .l2 {{ font-size: 90px; line-height: 1; }} .to .l3 {{ line-height: 1.16; }} .to .l1 {{ font-size: 40px; }} .kg .l1 {{ font-size: 40px; margin: 0 0 6px; }} .nho .tot b {{ font-size: 62px; }} .ks {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px 12px; padding: 0 18px; }} .ks span {{ font-size: 60px; font-weight: 900; line-height: 1.16; color: #fff; background: {hot}; border-radius: 16px; }}
.chinh {{ background: linear-gradient(180deg, #c3231a, #8a0f0a); }} .chinh .l1, .chinh .l2 {{ color: #ffe39a; }} .chinh .l3 {{ color: #fff3dc; }}
#caption-box {{ position: absolute; left: {510 - s["cap_w"] // 2}px; width: {s["cap_w"]}px; top: {cc}px; text-align: center; z-index: 6; }}
.cap-line {{ {"display: inline-block; padding: 4px 26px 8px; border-radius: 22px; background: rgba(" + rgb(deep) + ",.78);" if mai else ""} font-size: {44 if mai else 40}px; font-weight: 800; line-height: 1.32; color: #fff; text-shadow: 0 0 16px rgba(30,0,0,.95), 0 3px 8px rgba(0,0,0,.95); }} .cw {{ opacity: .62; color: #fff; }} .cw.on {{ opacity: 1; color: {gold}; }}
</style>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="1080" data-height="1920">
  <div id="art" data-layout-ignore></div>
  <svg id="orn" data-layout-ignore data-layout-allow-overflow width="1080" height="1920" viewBox="0 0 1080 1920" aria-hidden="true"><defs><filter id="bong" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="0" dy="10" stdDeviation="16" flood-color="#000" flood-opacity=".7"/></filter></defs>{lop_phu(it)}{dust}</svg>
  <div id="title"><div class="a">{s["title"][0]}</div><div class="b">{s["title"][1]}</div><div class="b">{s["title"][2]}</div></div>
  <div id="twist">{s["twist"]}</div>
  <div id="cal" class="{"nho" if s.get("kieng") else ""}"><div class="wd">{"".join(f"<div>{x}</div>" for x in V1.L.WD)}</div>
    <div id="luoi">{cells}<svg id="rg" data-layout-ignore data-layout-allow-overflow width="866" height="{nr * (CH + GY)}" aria-hidden="true">{rings}</svg></div></div>
  <div id="the">{the}</div>
  <div id="caption-box"></div>
</div>
<script>(function(){{ {B._cap_js(dur, json.dumps(segs, ensure_ascii=False))}
    tl.fromTo("#art", {{ scale: 1.05 }}, {{ scale: 1, duration: {stop:.2f}, ease: "sine.out", transformOrigin: "50% 100%" }}, 0);
    const kim = document.getElementById("kim");   // xoay bằng thuộc tính transform quanh (0, 0): tâm kim không thể lệch
    if (kim) {{ const kq = {{ a: -38 }}; kim.setAttribute("transform", "rotate(-38)"); tl.to(kq, {{ a: 0, duration: {stop:.2f}, ease: "elastic.out(1, .35)", onUpdate: () => kim.setAttribute("transform", "rotate(" + kq.a.toFixed(2) + ")") }}, 0); }}
    tl.fromTo(".dust", {{ y: 70 }}, {{ y: 0, duration: {stop:.2f}, ease: "sine.out" }}, 0);
    document.querySelectorAll(".ring").forEach((el, i) => {{ tl.fromTo(el, {{ strokeDashoffset: 100 }}, {{ strokeDashoffset: 0, duration: .55, ease: "power2.inOut" }}, .25 + i * .22); }});
    document.querySelectorAll(".sp").forEach((el, i) => {{ tl.fromTo(el, {{ opacity: 0 }}, {{ opacity: 1, duration: .18 }}, .72 + Math.floor(i / 4) * .22 + (i % 4) * .05).to(el, {{ opacity: 0, duration: .5 }}, 1.35 + Math.floor(i / 4) * .22); }});
    document.querySelectorAll(".tot").forEach((el, i) => {{ tl.to(el, {{ scale: 1.1, duration: .2, ease: "power2.out" }}, .62 + i * .22).to(el, {{ scale: 1, duration: .35 }}, .84 + i * .22); }});
    const th = Array.from(document.querySelectorAll(".th"));
    {glow}
}})();</script>
</body></html>"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--only", default="fs_bang3_17")
    a = ap.parse_args()
    F, items = V1.build()
    one = _render_9s()
    B.HTML_BUILDERS["nt_v2"] = html
    for it in items:
        rid = it["id"]
        if rid not in a.only.split(",") or rid not in SKIN:
            continue
        check(it, F)
        src = V1.studio.JOBS / rid / "assets"
        segs = json.loads((src / "vo.json").read_text(encoding="utf-8"))["segments"]
        assert len(segs) == len(it["lines"]) == len(SKIN[rid]["shown"])
        it.update({"style": "nt_v2", "script": it["lines"], "display_script": SKIN[rid]["shown"], "slot": "08:00", "bgm_file": SKIN[rid]["bgm"]})
        sg = [{"start": x["start"], "end": x["end"], "text": t} for x, t in zip(segs, it["display_script"])]
        if a.html:
            (B.COMP / f"_tb_{rid}.html").write_text(html(it, max(9.0, round(sg[-1]["end"] + 3.2, 2)), sg), encoding="utf-8")
        if a.render:
            for x in ("wav", "json"):
                shutil.copy2(src / f"vo.{x}", RENDER_DIR / f"{rid}.{x}")
            for x in ("mp4", "render.json"):
                G.trash(RENDER_DIR / f"{rid}.{x}")
            one(it)
            T.normalize_loudness(it)
            for x in ("mp4", "render.json"):
                bak = OUT / f"{rid}.v1.{x}.bak"
                if not bak.exists():
                    shutil.copy2(OUT / f"{rid}.{x}", bak)
            sheet_bak = OUT / f"{rid}_sheet.v1.jpg.bak"
            if not sheet_bak.exists():
                shutil.copy2(OUT / f"{rid}_sheet.jpg", sheet_bak)
            T.publish_to_out(it)
            print("tờ khung:", M.sheet(it), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

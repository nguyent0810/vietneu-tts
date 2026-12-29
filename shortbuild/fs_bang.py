"""Khung dựng Short bảng của FS: HTML_BUILDERS, _base, _shell, _cap_js, render_one (TTS + QA + render + trộn nhạc).

build_fs_tet_0117 -> tet_som, bang -> bang2 -> bang3, nt_t3t4_v2 đứng trên file này và gán đè RENDER_DIR / PLAN_FILE / BATCH.
Chép nguyên từ output/cl_staging/grok/build_fs_dot3_1123.py ngày 25/12/2026, chỉ đổi đường nạp (mã lịch từ fs_calendar;
font_css, measure_lufs chép từ build_fs_phu_1104.py). Dữ liệu lô dot3 còn nằm chung ở đây, tách ở ticket #1060.

Lô gốc fs_dot3_1123: Phủ FS đợt 3 (21 short 10–16s, 23/11–03/12/2026).

Phân bổ 21 short (slot UTC; 19:00 VN / 12:00 UTC là Long — không dùng):
- 23/11 (1): 15:00 ledger 1985
- 24/11 (2): 04:00 wheel Mùi t11 · 15:00 split Mộc Đức nam/nữ
- 25/11 (1): 15:00 ledger 1988
- 26/11 (2): 04:00 month_sheet Chạp · 10:00 list_build Mão t11
- 27/11 (2): 04:00 ledger 1989 · 15:00 unit_grid Hợi t11
- 28/11 (2): 04:00 calendar 12+24/12 · 15:00 ledger 1990
- 29/11 (2): 04:00 bars Chạp · 15:00 wheel Dậu t11
- 30/11 (3): 04:00 ledger 1992 · 08:00 month_sheet T1 KT · 15:00 split Thái Âm nam/nữ
- 01/12 (2): 04:00 list_build Thìn t11 · 15:00 ledger 1995
- 02/12 (2): 04:00 unit_grid tam hợp T11 · 15:00 ledger 1996
- 03/12 (2): 04:00 calendar 6+8/1 · 15:00 wheel Thân t11

Mọi số tính bằng code. audio_profile short_win_9_18, duration_band [10, 16].
Không trùng slot đã có (pl_sh 08:00 23–25, HD 23:00, Long 12:00).
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import hf_batch_render as R  # noqa: E402
from fs_calendar import canchi, hoangdao_daily, saohan, tuvi_year  # noqa: E402
from fs_calendar import mau as FMN  # noqa: E402

RENDER_DIR = ROOT / "output" / "cl_staging" / "grok" / "render_fs_dot3"
RENDER_DIR.mkdir(parents=True, exist_ok=True)
ROOT_RENDER_DIR = RENDER_DIR

HF = ROOT / "hyperframes_short"
COMP = HF / "compositions"
PLAN_FILE = ROOT / "output" / "cl_staging" / "fs" / "plan_fs_dot3_1123.json"
PKG_DIR = ROOT / "output" / "cl_staging" / "fs" / "packaging"
PKG_DIR.mkdir(parents=True, exist_ok=True)
BATCH = "fs_dot3_1123"
BGM_TITLES = {
    "eastminster.mp3": "Eastminster",
    "frozen_star.mp3": "Frozen Star",
    "clean_soul.mp3": "Clean Soul",
    "shores_of_avalon.mp3": "Shores of Avalon",
    "senbazuru.mp3": "Senbazuru",
    "ishikari_lore.mp3": "Ishikari Lore",
}
BGM_CYCLE = list(BGM_TITLES.items())

def font_css() -> str:
    faces = json.loads((HF / "studio" / "fonts" / "faces.json").read_text(encoding="utf-8"))
    out = []
    for face in faces:
        fam = face.get("family")
        css = face.get("css", "")
        if fam == "Be Vietnam Pro" and re.search(r"font-weight:\s*(600|700|800|900)", css):
            out.append(css.replace("url('fonts/", "url('../studio/fonts/"))
        elif fam == "JetBrains Mono" and "font-weight: 500" in css:
            out.append(css.replace("url('fonts/", "url('../studio/fonts/"))
    return "\n".join(out)


def measure_lufs(path: Path) -> float:
    cmd = ["ffmpeg", "-i", str(path), "-af", "ebur128=framelog=verbose", "-f", "null", "-"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    m = re.findall(r"I:\s+([-\d.]+)\s+LUFS", p.stderr)
    return float(m[-1]) if m else -20.0


YEARS = list(range(1950, 2011))
PROF27 = {y: tuvi_year.profile(y, start=2027, n_years=1) for y in YEARS}
R27 = {y: PROF27[y]["cac_nam"][0] for y in YEARS}

# ---------------------------------------------------------------- Số liệu tính bằng code
CHI12 = list(canchi.CHI)
_U = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def year_words(y: int) -> str:
    a, b, c, d = (int(x) for x in f"{y:04d}")
    last = "lăm" if d == 5 else _U[d]
    return f"{_U[a]} {_U[b]} {_U[c]} {last}"


def years_of_chi(chi: str) -> list[int]:
    return [y for y in YEARS if canchi.CHI[(y - 4) % 12] == chi]


def prof(y: int) -> dict:
    return PROF27[y]


MENH_YEARS = [1976, 1979, 1980, 1981, 1984, 1989, 1996, 1998, 1999]
MENH_P = {y: tuvi_year.profile(y, start=2027, n_years=1) for y in MENH_YEARS}
assert MENH_P[1980]["can_chi"] == "Canh Thân" and MENH_P[1980]["nap_am"] == "Thạch Lựu Mộc"
assert MENH_P[1981]["can_chi"] == "Tân Dậu" and MENH_P[1981]["nap_am"] == "Thạch Lựu Mộc"
assert MENH_P[1984]["can_chi"] == "Giáp Tý" and MENH_P[1984]["nap_am"] == "Hải Trung Kim"
assert MENH_P[1989]["can_chi"] == "Kỷ Tỵ" and MENH_P[1989]["nap_am"] == "Đại Lâm Mộc"
assert MENH_P[1996]["can_chi"] == "Bính Tý" and MENH_P[1996]["nap_am"] == "Giản Hạ Thủy"
assert MENH_P[1998]["can_chi"] == "Mậu Dần" and MENH_P[1998]["nap_am"] == "Thành Đầu Thổ"
assert MENH_P[1999]["can_chi"] == "Kỷ Mão" and MENH_P[1999]["nap_am"] == "Thành Đầu Thổ"
assert MENH_P[1976]["can_chi"] == "Bính Thìn" and MENH_P[1976]["nap_am"] == "Sa Trung Thổ"
assert MENH_P[1979]["can_chi"] == "Kỷ Mùi" and MENH_P[1979]["nap_am"] == "Thiên Thượng Hỏa"

SAO_VAN_HON_NAM = [y for y in YEARS if saohan.sao(y, True, at=2027) == "Vân Hớn"]
SAO_VAN_HON_NU = [y for y in YEARS if saohan.sao(y, False, at=2027) == "Vân Hớn"]
assert SAO_VAN_HON_NAM and SAO_VAN_HON_NU

SAO_MOC_DUC_NAM = [y for y in YEARS if saohan.sao(y, True, at=2027) == "Mộc Đức"]
SAO_MOC_DUC_NU = [y for y in YEARS if saohan.sao(y, False, at=2027) == "Mộc Đức"]
SAO_THAI_AM_NAM = [y for y in YEARS if saohan.sao(y, True, at=2027) == "Thái Âm"]
SAO_THAI_AM_NU = [y for y in YEARS if saohan.sao(y, False, at=2027) == "Thái Âm"]
assert SAO_MOC_DUC_NAM == [1956, 1965, 1974, 1983, 1992, 2001, 2010]
assert SAO_MOC_DUC_NU == [1953, 1962, 1971, 1980, 1989, 1998, 2007]
assert SAO_THAI_AM_NAM == [1957, 1966, 1975, 1984, 1993, 2002]
assert SAO_THAI_AM_NU == [1952, 1961, 1970, 1979, 1988, 1997, 2006]

CHI_MUI = years_of_chi("Mùi")
CHI_MAO = years_of_chi("Mão")
CHI_HOI = years_of_chi("Hợi")
CHI_DAU = years_of_chi("Dậu")
CHI_THIN = years_of_chi("Thìn")
CHI_THAN = years_of_chi("Thân")
CHI_TY = years_of_chi("Tý")
TAM_HOP_T11 = list(canchi.tam_hop_of("Tý"))  # tháng 11 âm = Tý
assert TAM_HOP_T11 == ["Thân", "Tý", "Thìn"] or TAM_HOP_T11 == ("Thân", "Tý", "Thìn")
HOP_T11_YEARS = sorted(set(CHI_THAN + CHI_TY + CHI_THIN))

# Tháng Chạp (12 âm): 08/01/2027–05/02/2027
CHAP_START, CHAP_END = dt.date(2027, 1, 8), dt.date(2027, 2, 5)
DAYS_CHAP = FMN.month_cells(CHAP_START, CHAP_END, lunar_axis=True)
_c = FMN.counts(DAYS_CHAP)
N_HD_CHAP, N_GOOD_CHAP = _c["hoang"], _c["thuan_loi"]
CHAP_OFFSET = CHAP_START.weekday()  # 4 (Thứ Sáu)
assert N_HD_CHAP == 15 and N_GOOD_CHAP == 10

# Khai trương tháng 1/2027
DAYS_JAN_KT = FMN.month_cells(dt.date(2027, 1, 1), dt.date(2027, 1, 31), special=FMN.khai_truong)
_c = FMN.counts(DAYS_JAN_KT)
JAN_KT_DAYS, JAN_KT_TRUC = _c["special"], _c["truc_special"]
JAN_OFFSET = dt.date(2027, 1, 1).weekday()
assert JAN_KT_DAYS == [6, 8]

# Việc lớn tháng 12/2026
DAYS_DEC_VL = FMN.month_cells(dt.date(2026, 12, 1), dt.date(2026, 12, 31), special=FMN.viec_lon)
_c = FMN.counts(DAYS_DEC_VL)
DEC_VL_DAYS, DEC_VL_TRUC = _c["special"], _c["truc_special"]
DEC_OFFSET = dt.date(2026, 12, 1).weekday()
assert DEC_VL_DAYS == [12, 24]

LINE_O_LICH = ("Ô vàng là hoàng đạo thuận lợi, ô vàng góc đỏ là hoàng đạo vướng ngày kỵ, "
               "ô đỏ là ngày kỵ cần tránh việc lớn.")


def _kt_chip(days: list[int], am: bool = False) -> str:
    head = f"MÙNG {days[0]}" if (am and days[0] <= 10) else str(days[0])
    return ", ".join([head] + [str(d) for d in days[1:]])


def _bgm(i: int) -> dict:
    f, t = BGM_CYCLE[i % len(BGM_CYCLE)]
    return {"bgm_file": f, "bgm_title": t}


def menh_short(year: int) -> dict:
    p = MENH_P[year]
    chi = p["can_chi"].split()[-1]
    yw = year_words(year)
    nghia = canchi.NGHIA[p["nap_am"]]
    fields = FMN.menh_fields(p["hanh"], year, p["can_chi"], chi, yw, p["nap_am"], "tức " + nghia)
    q = f"Sinh năm {yw} mệnh gì?"
    qd = f"Sinh năm {year} mệnh gì?"
    fields["script"] = [q, "Dừng hình tra bảng năm sinh của bạn."]
    fields["display_script"] = [qd, "Dừng hình tra bảng năm sinh của bạn."]
    fields["title"] = f"Sinh năm {year} {p['can_chi']} mệnh gì, hợp màu gì?"
    fields["title_html"] = (
        f'<span class="l s">SINH NĂM {year} {p["can_chi"].upper()}</span>'
        f'<span class="l gold">MỆNH GÌ, HỢP MÀU GÌ?</span>'
    )
    fields["chip"] = "BẢN MỆNH · MÀU HỢP MỆNH"
    return fields


# ---------------------------------------------------------------- HTML GENERATORS
def build_yeartable_custom(t: dict, dur: float, segs: list[dict]) -> str:
    """Xây HTML yeartable với override font-size và hold frame chống tràn tuyệt đối."""
    base = (COMP / "review_yeartable.html").read_text(encoding="utf-8")

    theme_amber = (
        'amber: { b1: "#d97706", b2: "#b45309", b3: "#78350f", b4: "#451a03", '
        'r1: "rgba(120,53,15,.94)", r2: "rgba(69,26,3,.94)", gold: "#fde68a", gold2: "#fef08a", '
        'chip: "#fffbeb", chipfg: "#78350f", chiptop: "#fde68a", chiptopfg: "#78350f" },'
    )
    if "amber:" not in base:
        base = base.replace("const THEMES = {", f"const THEMES = {{\n    {theme_amber}")

    layout_override = """
  #head { top: 90px; }
  #title { font-size: 68px !important; }
  #title .gold { font-size: 56px !important; }
  #title .s { font-size: 56px !important; }
  #rows { top: 430px; bottom: 310px; gap: 14px; }
  .row, #rows.big .row { padding: 12px 18px; }
  .years.col4 { grid-template-columns: repeat(4, 1fr) !important; gap: 8px 10px !important; }
  .years.col4 .y, #rows.big .years.col4 .y { font-size: 52px !important; padding: 6px 0 !important; border-radius: 14px !important; white-space: nowrap !important; }
  #cap { bottom: 195px; font-size: 44px; }
  #subfoot { position: absolute; left: 50px; right: 50px; bottom: 120px; text-align: center;
             color: var(--gold2); font-weight: 800; font-size: 32px; letter-spacing: .05em;
             text-shadow: 0 2px 8px rgba(0,0,0,.6); }
  #foot { bottom: 65px; font-size: 24px; opacity: .82; }
  #root.ivory #subfoot { color: #b01e14; text-shadow: none; }
  #root.ivory #foot { color: #7a1410; }
  .chi.sm { font-size: 38px !important; line-height: 1.1 !important; }
  /* chip màu (chữ, không phải năm sinh): tự xuống dòng theo số màu, tên dài như "Xanh nước biển" không tràn */
  .years.txt { display: flex !important; flex-wrap: wrap; align-content: center; gap: 10px 12px !important; }
  .years.txt .y, #rows.big .years.txt .y { font-size: 62px !important; padding: 6px 24px !important; border-radius: 16px !important; white-space: nowrap !important; flex: 0 0 auto; }
"""
    base = base.replace("</style>", layout_override + "</style>")
    subfoot_div = '<div id="subfoot">DỪNG HÌNH TÌM NĂM SINH CỦA BẠN</div>'
    base = base.replace('<div id="foot">', f"{subfoot_div}\n  <div id=\"foot\">")

    old_big = 'if ((DATA.rows || []).length && DATA.rows.length <= 3) rows.classList.add("big");'
    new_big = (
        'const maxYears = Math.max(...(DATA.rows || []).map(r => (r.years || []).length), 0);\n'
        '  if ((DATA.rows || []).length && DATA.rows.length <= 3 && maxYears < 7) rows.classList.add("big");'
    )
    base = base.replace(old_big, new_big)

    old_row_gen = '<div class="years">${r.years.map((y) => `<span class="y">${y}</span>`).join("")}</div>'
    new_row_gen = (
        '<div class="years${r.years && r.years.length >= 7 ? " col4" : ""}${r.years && r.years.some((y) => isNaN(+y)) ? " txt" : ""}">'
        '${r.years.map((y) => `<span class="y">${y}</span>`).join("")}</div>'
    )
    base = base.replace(old_row_gen, new_row_gen)

    # Đóng băng chuyển động trong 3.2s cuối để khung cuối hoàn toàn tĩnh (Luật 20)
    old_onupdate = """  tl.to(st, { t: DUR, duration: DUR, ease: "none", onUpdate: () => {
    const t = st.t, p = t / DUR;           // p: 0 -> 1, khung cuối = khung đầu (lặp liền)
    svg.style.transform = `rotate(${p * 45}deg)`;   // 45 độ = một quẻ -> trùng khung đầu
    document.getElementById("glow").style.opacity = 0.85 + 0.15 * Math.sin(p * Math.PI * 2);
    SP.forEach((o) => { o.d.style.opacity = 0.25 + 0.6 * (0.5 + 0.5 * Math.sin(o.ph + p * Math.PI * 2 * Math.round(o.sp * 2))); });  // số vòng nguyên -> lặp liền
    // dải sáng quét từng hàng trong 75% đầu, rồi nghỉ
    // vệt cuối xong trước 85% thời lượng (bảng 6 hàng từng kẹt ở khung cuối)
    shines.forEach((el, i) => { const a = 0.12 + i * (0.5 / Math.max(1, shines.length - 1)), q = (p - a) / 0.22; el.style.transform = `translateX(${-260 + Math.min(Math.max(q, 0), 1) * 1300}px)`; el.style.opacity = q > 0 && q < 1 ? 1 : 0; });
    // viên năm sinh sáng lần lượt (nhịp nhẹ)
    ys.forEach((el, i) => { const q = Math.sin((p * ys.length * 0.5 - i * 0.5) * Math.PI); el.style.transform = `scale(${1 + Math.max(q, 0) * 0.035})`; });
    // phụ đề: câu đang đọc
    const cur = DATA.segs.find((sg) => t >= sg.start - 0.05 && t < sg.end + 0.25);
    if (cur) {
      if (cap.dataset.s !== cur.text) { cap.dataset.s = cur.text; cap.innerHTML = words.filter((w) => w.s === cur).map((w) => `<span class="cw" data-t="${w.t}">${w.w}</span>`).join(" "); }
      cap.querySelectorAll(".cw").forEach((e) => e.classList.toggle("on", +e.dataset.t <= t + 0.02));
      cap.style.opacity = 1;
    } else { cap.style.opacity = 0; }
  } });"""

    new_onupdate = """  const tStop = (DATA.segs && DATA.segs.length) ? DATA.segs[DATA.segs.length - 1].end : Math.max(1.0, DUR - 3.2);
  tl.to(st, { t: DUR, duration: DUR, ease: "none", onUpdate: () => {
    const t = st.t;
    const p = Math.min(1.0, t / tStop);
    svg.style.transform = `rotate(${p * 45}deg)`;
    document.getElementById("glow").style.opacity = 0.85 + 0.15 * Math.sin(p * Math.PI * 2);
    SP.forEach((o) => { o.d.style.opacity = 0.25 + 0.6 * (0.5 + 0.5 * Math.sin(o.ph + p * Math.PI * 2 * Math.round(o.sp * 2))); });
    shines.forEach((el, i) => { const a = 0.12 + i * (0.5 / Math.max(1, shines.length - 1)), q = (p - a) / 0.22; el.style.transform = `translateX(${-260 + Math.min(Math.max(q, 0), 1) * 1300}px)`; el.style.opacity = q > 0 && q < 1 ? 1 : 0; });
    ys.forEach((el, i) => { const q = Math.sin((p * ys.length * 0.5 - i * 0.5) * Math.PI); el.style.transform = `scale(${1 + Math.max(q, 0) * 0.035})`; });

    const cur = t < tStop ? DATA.segs.find((sg) => t >= sg.start - 0.05 && t < sg.end) : null;
    if (cur) {
      if (cap.dataset.s !== cur.text) { cap.dataset.s = cur.text; cap.innerHTML = words.filter((w) => w.s === cur).map((w) => `<span class="cw" data-t="${w.t}">${w.w}</span>`).join(" "); }
      cap.querySelectorAll(".cw").forEach((e) => e.classList.toggle("on", +e.dataset.t <= t + 0.02));
      cap.style.opacity = 1;
    } else { cap.style.opacity = 0; }
  } });"""
    base = base.replace(old_onupdate, new_onupdate)

    data = {
        "dur": dur,
        "theme": t.get("theme", "navy"),
        "segs": segs,
        "rows": [{"chi": c, "tag": tag, "years": ys} for c, tag, ys in t["rows"]],
    }

    title_val = t.get("title_html") or t["title"]
    html = (
        base.replace("__DUR__", str(dur))
        .replace("__CHIP__", t["chip"])
        .replace("__TITLE__", title_val)
        .replace("__DATA__", json.dumps(data, ensure_ascii=False))
    )
    return html


def build_month_sheet_generic(t: dict, dur: float, segs: list[dict]) -> str:
    """Tạo HTML month_sheet tổng quát, hỗ trợ offset và số ngày bất kỳ."""
    fonts = font_css()
    days = t["days"]
    offset = t["offset"]

    cells_html = ['<div class="cal-cell empty"></div>'] * offset

    for d_item in days:
        d = d_item["solar_day"]
        l_str = d_item["lunar_str"]
        c_type = d_item["cell_type"]

        corner_html = '<div class="corner-red" data-layout-allow-overflow></div>' if c_type == "gold-tn" else ""
        cell_str = f"""
      <div class="cal-cell {c_type}" id="day-cell-{d}">
        {corner_html}
        <div class="day-solar">{d}</div>
        <div class="day-lunar">{l_str}</div>
      </div>"""
        cells_html.append(cell_str)

    # Đủ 5 hoặc 6 tuần
    total_cells = math.ceil(len(cells_html) / 7) * 7
    total_cells = max(35, total_cells)
    while len(cells_html) < total_cells:
        cells_html.append('<div class="cal-cell empty"></div>')

    grid_content = "\n".join(cells_html)
    segs_json = json.dumps(segs, ensure_ascii=False)

    kicker = t.get("kicker", "LỊCH VẠN NIÊN")
    title_main = t.get("title_main", "")
    title_gold = t.get("title_gold", "")
    subchip = t.get("subchip_text", "")
    legend = t.get("legend_text", "Vàng: hoàng đạo · Góc đỏ: trùng Tam Nương · Đỏ: ngày kỵ · Tham khảo")
    subfoot = t.get("subfoot_text", "DỪNG HÌNH LƯU LẠI LỊCH NHÉ")
    n_rows = total_cells // 7
    row_height = 135 if n_rows >= 6 else 156

    html = f"""<!doctype html>
<html lang="vi" data-needs-fit="1">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" />
<style>
{fonts}
    * {{ box-sizing: border-box; }}
    html, body {{ margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden;
      background: #070b14; font-family: "Be Vietnam Pro", sans-serif; }}
    #root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden;
      background: radial-gradient(90% 70% at 50% 18%, #142036 0%, #0a111f 45%, #050810 100%); }}
    #grain {{ position: absolute; inset: 0; width: 1080px; height: 1920px; opacity: 0.22;
      pointer-events: none; mix-blend-mode: overlay; z-index: 20; }}
    #mountains {{ position: absolute; left: 0; bottom: 0; width: 1080px; height: 220px; pointer-events: none; z-index: 1; }}

    /* Header */
    #kicker {{ position: absolute; left: 60px; top: 118px; width: 870px; text-align: center;
      font-family: "JetBrains Mono", monospace; font-weight: 500; font-size: 24px;
      letter-spacing: 0.16em; color: #e7c56a; z-index: 4; }}
    #title {{ position: absolute; left: 60px; top: 165px; width: 870px; text-align: center;
      font-weight: 900; font-size: 54px; line-height: 1.18; letter-spacing: -0.01em; color: #f8fafc; z-index: 4; }}
    #title .gold {{ color: #fde68a; display: block; }}
    #subchip {{ position: absolute; left: 60px; top: 345px; width: 870px; display: flex; align-items: center; justify-content: center; z-index: 4; }}
    .chip-tag {{ display: inline-block; padding: 7px 28px; border-radius: 20px;
      background: rgba(231,197,106,0.12); border: 1.5px solid rgba(231,197,106,0.45);
      font-weight: 700; font-size: 22px; color: #fde68a; }}

    /* Shimmer Beam */
    #shimmer-wrap {{ position: absolute; inset: 0; overflow: hidden; pointer-events: none; z-index: 6; }}
    #shimmer-beam {{ position: absolute; top: 0; left: -140px; width: 120px; height: 100%;
      background: linear-gradient(90deg, transparent, rgba(255,255,255,0.7), transparent);
      transform: skewX(-20deg); opacity: 0; }}

    /* Month Sheet Grid */
    #calendar-wrap {{ position: absolute; left: 64px; top: 430px; width: 872px; z-index: 5; }}
    .weekday-row {{ display: grid; grid-template-columns: repeat(7, 1fr); column-gap: 8px; margin-bottom: 8px; }}
    .wd {{ text-align: center; font-family: "JetBrains Mono", monospace; font-size: 24px; font-weight: 800; color: #e7c56a; }}
    .wd.sun {{ color: #f87171; }}

    .month-grid {{ display: grid; grid-template-columns: repeat(7, 1fr); grid-template-rows: repeat({n_rows}, {row_height}px); gap: 8px; }}
    .cal-cell {{ position: relative; border-radius: 10px; display: flex; flex-direction: column; align-items: center; justify-content: center; overflow: hidden; }}
    .cal-cell.empty {{ background: rgba(15, 23, 42, 0.25); border: 1px dashed rgba(100, 116, 139, 0.15); }}

    /* Day typography */
    .day-solar {{ font-size: {54 if n_rows >= 6 else 64}px; font-weight: 900; line-height: 1; margin-top: 4px; }}
    .day-lunar {{ font-size: {26 if n_rows >= 6 else 30}px; font-weight: 700; line-height: 1; margin-top: 6px; }}

    /* Cell Types with High Contrast */
    .cal-cell.gold-good {{
      background: linear-gradient(145deg, rgba(234, 179, 8, 0.32) 0%, rgba(161, 98, 7, 0.45) 100%);
      border: 2px solid rgba(253, 224, 71, 0.95);
      box-shadow: inset 0 0 14px rgba(234, 179, 8, 0.25);
    }}
    .cal-cell.gold-good .day-solar {{ color: #fef08a; }}
    .cal-cell.gold-good .day-lunar {{ color: #fef9c3; }}

    .cal-cell.gold-tn {{
      background: linear-gradient(145deg, rgba(234, 179, 8, 0.32) 0%, rgba(161, 98, 7, 0.45) 100%);
      border: 2px solid rgba(253, 224, 71, 0.95);
      box-shadow: inset 0 0 14px rgba(234, 179, 8, 0.25);
    }}
    .cal-cell.gold-tn .day-solar {{ color: #fef08a; }}
    .cal-cell.gold-tn .day-lunar {{ color: #fef9c3; }}
    .corner-red {{
      position: absolute; top: 0; right: 0; width: 0; height: 0;
      border-style: solid; border-width: 0 34px 34px 0;
      border-color: transparent #ef4444 transparent transparent;
      z-index: 3;
    }}

    .cal-cell.red-bad {{
      background: linear-gradient(145deg, rgba(220, 38, 38, 0.35) 0%, rgba(153, 27, 27, 0.50) 100%);
      border: 2px solid rgba(248, 113, 113, 0.95);
      box-shadow: inset 0 0 14px rgba(239, 68, 68, 0.30);
    }}
    .cal-cell.red-bad .day-solar {{ color: #ffffff; }}
    .cal-cell.red-bad .day-lunar {{ color: #fecaca; }}

    .cal-cell.neutral-cell {{
      background: rgba(30, 41, 59, 0.50);
      border: 1px solid rgba(148, 163, 184, 0.30);
    }}
    .cal-cell.neutral-cell .day-solar {{ color: #f1f5f9; }}
    .cal-cell.neutral-cell .day-lunar {{ color: #cbd5e1; }}

    /* Legend & Subfoot */
    #legend {{ position: absolute; left: 40px; top: 1338px; width: 920px; text-align: center;
      font-size: 21px; font-weight: 700; color: #fde68a; letter-spacing: 0.01em; white-space: nowrap; z-index: 5; }}
    #subfoot {{ position: absolute; left: 64px; top: 1386px; width: 872px; text-align: center;
      font-size: 26px; font-weight: 800; color: #e2e8f0; letter-spacing: 0.08em; z-index: 5; }}

    /* Seal Tham Khao */
    #seal-thamkhao {{ position: absolute; left: 64px; top: 110px; width: 78px; height: 78px; z-index: 10;
      border: 3px solid #b91c1c; border-radius: 8px; background: rgba(185, 28, 28, 0.40);
      display: flex; align-items: center; justify-content: center; transform: rotate(-8deg); }}
    .seal-text {{ font-family: "Be Vietnam Pro", sans-serif; font-weight: 900; font-size: 15px;
      line-height: 1.15; color: #fecaca; text-align: center; letter-spacing: 0.05em; }}

    /* Subtitle caption */
    #caption-box {{ position: absolute; left: 60px; right: 60px; top: 1490px; text-align: center; z-index: 5; pointer-events: none; }}
    .cap-line {{ font-size: 40px; font-weight: 800; line-height: 1.32; color: #ffffff; text-shadow: 0 3px 8px rgba(0,0,0,0.85); }}
    .cw {{ opacity: 0.38; color: #ffffff; transition: color 0.1s ease, opacity 0.1s ease; }}
    .cw.on {{ opacity: 1; color: #fde68a; }}
</style>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="1080" data-height="1920">
  <div id="grain" data-layout-allow-overflow></div>
  <svg id="mountains" viewBox="0 0 1080 220" fill="none" xmlns="http://www.w3.org/2000/svg" data-layout-allow-overflow>
    <path d="M0 140 Q 270 40 540 130 T 1080 120 L 1080 220 L 0 220 Z" fill="#050810" opacity="0.9"/>
  </svg>

  <div id="shimmer-wrap"><div id="shimmer-beam" data-layout-allow-overflow></div></div>
  <div id="seal-thamkhao"><div class="seal-text">THAM<br>KHẢO</div></div>

  <div id="kicker">{kicker}</div>
  <div id="title">
    {title_main}<br/>
    <span class="gold">{title_gold}</span>
  </div>

  <div id="subchip">
    <div class="chip-tag">{subchip}</div>
  </div>

  <div id="calendar-wrap">
    <div class="weekday-row">
      <div class="wd">T2</div>
      <div class="wd">T3</div>
      <div class="wd">T4</div>
      <div class="wd">T5</div>
      <div class="wd">T6</div>
      <div class="wd">T7</div>
      <div class="wd sun">CN</div>
    </div>
    <div class="month-grid">
{grid_content}
    </div>
  </div>

  <div id="legend">{legend}</div>
  <div id="subfoot">{subfoot}</div>
  <div id="caption-box"></div>
</div>

<script>
  (function() {{
    const segs = {segs_json};
    const tStop = (segs && segs.length) ? segs[segs.length - 1].end : Math.max(1.0, {dur} - 3.2);
    const capBox = document.getElementById("caption-box");

    const words = [];
    segs.forEach((sg) => {{
      const ws = sg.text.split(/\\s+/).filter(Boolean);
      ws.forEach((w, idx) => {{
        const tWord = sg.start + (sg.end - sg.start) * idx / Math.max(1, ws.length);
        words.push({{ w, t: Math.round(tWord * 100) / 100, s: sg }});
      }});
    }});

    const tl = gsap.timeline({{ paused: true }});
    window.__timelines = {{ main: tl }};

    tl.fromTo("#shimmer-beam", {{ x: 0, opacity: 0 }}, {{ x: 1080, opacity: 0.85, duration: 1.2, ease: "power1.inOut" }}, 0.6);
    tl.to("#shimmer-beam", {{ opacity: 0, duration: 0.25 }}, 1.8);
    tl.fromTo("#seal-thamkhao", {{ scale: 1.5, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.4, ease: "back.out(2)" }}, 0.4);

    const st = {{ t: 0 }};
    tl.to(st, {{
      t: {dur},
      duration: {dur},
      ease: "none",
      onUpdate: () => {{
        const curT = st.t;
        const cur = curT < tStop ? segs.find((sg) => curT >= sg.start - 0.05 && curT < sg.end) : null;
        if (cur) {{
          if (capBox.dataset.s !== cur.text) {{
            capBox.dataset.s = cur.text;
            capBox.innerHTML = '<div class="cap-line">' +
              words.filter((w) => w.s === cur).map((w) => `<span class="cw" data-t="${{w.t}}">${{w.w}}</span>`).join(" ") +
              '</div>';
          }}
          capBox.querySelectorAll(".cw").forEach((el) => {{
            el.classList.toggle("on", +el.dataset.t <= curT + 0.02);
          }});
          capBox.style.opacity = "1";
        }} else {{
          capBox.style.opacity = "0";
        }}
      }}
    }}, 0);
  }})();
</script>
</body>
</html>"""
    return html


THEME_BG = {
    "navy": ("#142036", "#050810", "#e7c56a"),
    "red": ("#7d0d08", "#3a0604", "#ffd34d"),
    "amber": ("#78350f", "#451a03", "#fde68a"),
    "jade": ("#0f4a37", "#08301f", "#ffe08a"),
    "ivory": ("#fff7e3", "#e9cf98", "#9b1c12"),
}


def _cap_js(dur: float, segs_json: str) -> str:
    return f"""
    const segs = {segs_json};
    const tStop = (segs && segs.length) ? segs[segs.length - 1].end : Math.max(1.0, {dur} - 3.2);
    const capBox = document.getElementById("caption-box");
    const words = [];
    segs.forEach((sg) => {{
      const ws = sg.text.split(/\\s+/).filter(Boolean);
      ws.forEach((w, idx) => {{
        const tWord = sg.start + (sg.end - sg.start) * idx / Math.max(1, ws.length);
        words.push({{ w, t: Math.round(tWord * 100) / 100, s: sg }});
      }});
    }});
    const tl = gsap.timeline({{ paused: true }});
    window.__timelines = {{ main: tl }};
    const st = {{ t: 0 }};
    tl.to(st, {{ t: {dur}, duration: {dur}, ease: "none", onUpdate: () => {{
      const curT = st.t;
      const cur = curT < tStop ? segs.find((sg) => curT >= sg.start - 0.05 && curT < sg.end) : null;
      if (cur) {{
        if (capBox.dataset.s !== cur.text) {{
          capBox.dataset.s = cur.text;
          capBox.innerHTML = '<div class="cap-line">' +
            words.filter((w) => w.s === cur).map((w) => `<span class="cw" data-t="${{w.t}}">${{w.w}}</span>`).join(" ") +
            '</div>';
        }}
        capBox.querySelectorAll(".cw").forEach((el) => el.classList.toggle("on", +el.dataset.t <= curT + 0.02));
        capBox.style.opacity = "1";
      }} else {{ capBox.style.opacity = "0"; }}
    }} }}, 0);
"""


def _shell(t: dict, dur: float, segs: list[dict], extra_css: str, body: str) -> str:
    fonts = font_css()
    b1, b4, gold = THEME_BG.get(t.get("theme", "navy"), THEME_BG["navy"])
    ink = "#7a1410" if t.get("theme") == "ivory" else "#f8fafc"
    segs_json = json.dumps(segs, ensure_ascii=False)
    kicker = t.get("kicker", "TRA CỨU")
    title_main = t.get("title_main", "")
    title_gold = t.get("title_gold", "")
    subfoot = t.get("subfoot_text", "DỪNG HÌNH TRA CỨU NĂM SINH")
    return f"""<!doctype html>
<html lang="vi" data-needs-fit="1">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" />
<style>
{fonts}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden;
  background: {b4}; font-family: "Be Vietnam Pro", sans-serif; }}
#root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden;
  background: radial-gradient(90% 70% at 50% 18%, {b1} 0%, {b4} 100%); }}
#kicker {{ position: absolute; left: 60px; top: 118px; width: 870px; text-align: center;
  font-family: "JetBrains Mono", monospace; font-weight: 500; font-size: 24px;
  letter-spacing: 0.16em; color: {gold}; z-index: 4; }}
#title {{ position: absolute; left: 50px; top: 160px; width: 980px; text-align: center;
  font-weight: 900; font-size: 52px; line-height: 1.16; color: {ink}; z-index: 4; }}
#title .gold {{ color: {gold}; display: block; }}
#subfoot {{ position: absolute; left: 64px; top: 1386px; width: 872px; text-align: center;
  font-size: 28px; font-weight: 800; color: {gold}; letter-spacing: 0.06em; z-index: 5; }}
#seal-thamkhao {{ position: absolute; left: 64px; top: 110px; width: 78px; height: 78px; z-index: 10;
  border: 3px solid #b91c1c; border-radius: 8px; background: rgba(185, 28, 28, 0.40);
  display: flex; align-items: center; justify-content: center; transform: rotate(-8deg); }}
.seal-text {{ font-weight: 900; font-size: 15px; line-height: 1.15; color: #fecaca; text-align: center; }}
#caption-box {{ position: absolute; left: 60px; right: 60px; top: 1490px; text-align: center; z-index: 5; }}
.cap-line {{ font-size: 40px; font-weight: 800; line-height: 1.32; color: #ffffff;
  text-shadow: 0 3px 8px rgba(0,0,0,0.85); }}
.cw {{ opacity: 0.38; color: #ffffff; }} .cw.on {{ opacity: 1; color: {gold}; }}
#root.ivory .chi {{ color: #7a1410; }}
#root.ivory .chi.hot {{ color: #9b1c12; }}
#root.ivory .ug {{ color: #7a1410; background: #fff8e8; border-color: #9b1c12; }}
#root.ivory .plab, #root.ivory .lt, #root.ivory .blab, #root.ivory .cd {{ color: #7a1410; }}
#root.ivory .lt small, #root.ivory .ptag, #root.ivory .cl, #root.ivory .ch {{ color: #7a1410; }}
#root.ivory .panel, #root.ivory .li, #root.ivory .card {{ background: rgba(255,247,227,.92); }}
#root.ivory .cap-line {{ color: #4a0d08; text-shadow: none; }}
#root.ivory .cw {{ color: #4a0d08; }} #root.ivory .cw.on {{ color: #9b1c12; }}
#root.ivory #seal-thamkhao {{ background: #fff3d0; border-color: #7a1410; }}
#root.ivory .seal-text {{ color: #7a1410; }}
{extra_css}
</style>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
</head>
<body>
<div id="root" class="{'ivory' if t.get('theme')=='ivory' else ''}" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="1080" data-height="1920">
  <div id="seal-thamkhao"><div class="seal-text">THAM<br>KHẢO</div></div>
  <div id="kicker">{kicker}</div>
  <div id="title">{title_main}<br/><span class="gold">{title_gold}</span></div>
  {body}
  <div id="subfoot">{subfoot}</div>
  <div id="caption-box"></div>
</div>
<script>(function(){{ {_cap_js(dur, segs_json)} }})();</script>
</body></html>"""


def build_split(t: dict, dur: float, segs: list[dict]) -> str:
    a, b = t["panel_a"], t["panel_b"]
    def chips(ys):
        return "".join(f'<span class="chip">{y}</span>' for y in ys)
    css = """
    #panels { position: absolute; left: 50px; top: 360px; width: 980px; height: 980px;
      display: flex; flex-direction: column; gap: 22px; z-index: 5; }
    .panel { flex: 1; border-radius: 28px; padding: 22px 28px; border: 3px solid var(--g,#e7c56a);
      background: rgba(8,12,24,.72); }
    .plab { font-size: 36px; font-weight: 900; color: #fde68a; letter-spacing: .04em; }
    .ptag { font-size: 28px; font-weight: 800; color: #fecaca; margin: 6px 0 14px; }
    .chips { display: flex; flex-wrap: wrap; gap: 10px 12px; }
    .chip { font-size: 56px; font-weight: 900; padding: 6px 18px; border-radius: 14px;
      background: #fffbeb; color: #78350f; }
    """
    body = f"""
    <div id="panels">
      <div class="panel"><div class="plab">{a['lab']}</div><div class="ptag">{a['tag']}</div>
        <div class="chips">{chips(a['years'])}</div></div>
      <div class="panel"><div class="plab">{b['lab']}</div><div class="ptag">{b['tag']}</div>
        <div class="chips">{chips(b['years'])}</div></div>
    </div>"""
    return _shell(t, dur, segs, css, body)


def build_wheel(t: dict, dur: float, segs: list[dict]) -> str:
    target = t["target"]
    also = set(t.get("also") or [])
    years = t["years"]
    labels = []
    for i, c in enumerate(CHI12):
        if c == target:
            continue
        ang = -90 + i * 30
        rad = math.radians(ang)
        x = 540 + 310 * math.cos(rad)
        y = 780 + 310 * math.sin(rad)
        cls = "also" if c in also else ""
        labels.append(f'<div class="chi {cls}" style="left:{x-70:.0f}px;top:{y-40:.0f}px">{c}</div>')
    chips = "".join(f'<span class="chip">{y}</span>' for y in years)
    css = """
    .chi { position: absolute; width: 140px; text-align: center; font-size: 42px; font-weight: 900;
      color: #cbd5e1; z-index: 5; }
    .chi.hot { color: #fde68a; font-size: 52px; text-shadow: 0 0 18px rgba(253,230,138,.8); }
    .chi.also { color: #86efac; }
    #hub { position: absolute; left: 430px; top: 670px; width: 220px; height: 220px; border-radius: 50%;
      border: 4px solid #e7c56a; background: rgba(20,32,54,.85); z-index: 4;
      display: flex; align-items: center; justify-content: center; font-size: 56px; font-weight: 900; color: #fde68a; }
    #yearrow { position: absolute; left: 50px; top: 1160px; width: 980px; display: flex; flex-wrap: wrap;
      gap: 10px 12px; justify-content: center; z-index: 5; }
    .chip { font-size: 52px; font-weight: 900; padding: 6px 16px; border-radius: 14px;
      background: #fffbeb; color: #78350f; }
    """
    body = f'<div id="hub">{target}</div>{"".join(labels)}<div id="yearrow">{chips}</div>'
    return _shell(t, dur, segs, css, body)


def build_unit_grid(t: dict, dur: float, segs: list[dict]) -> str:
    years = t["years"]
    n = len(years)
    cols = 4 if n >= 7 else 3
    chips = "".join(f'<span class="ug">{y}</span>' for y in years)
    css = f"""
    #grid {{ position: absolute; left: 50px; top: 380px; width: 980px; display: grid;
      grid-template-columns: repeat({cols}, 1fr); gap: 16px; z-index: 5; }}
    .ug {{ display: flex; align-items: center; justify-content: center; height: 150px;
      border-radius: 22px; background: rgba(253,230,138,.18); border: 3px solid #fde68a;
      font-size: 72px; font-weight: 900; color: #fef9c3; }}
    """
    body = f'<div id="grid">{chips}</div>'
    return _shell(t, dur, segs, css, body)


def build_list_build(t: dict, dur: float, segs: list[dict]) -> str:
    rows = []
    for i, it in enumerate(t["items"], 1):
        rows.append(
            f'<div class="li"><div class="lk">{i:02d}</div>'
            f'<div class="lt">{it["text"]}<small>{it.get("sub","")}</small></div></div>'
        )
    css = """
    #list { position: absolute; left: 50px; top: 360px; width: 980px; display: flex;
      flex-direction: column; gap: 18px; z-index: 5; }
    .li { display: grid; grid-template-columns: 110px 1fr; align-items: center; gap: 18px;
      background: rgba(8,12,24,.72); border: 2px solid #e7c56a; border-radius: 18px; padding: 14px 18px; }
    .lk { width: 96px; height: 96px; border-radius: 14px; background: #e7c56a; color: #1a1204;
      display: flex; align-items: center; justify-content: center; font-weight: 900; font-size: 40px; }
    .lt { font-size: 48px; font-weight: 900; color: #f8fafc; line-height: 1.15; }
    .lt small { display: block; font-size: 28px; font-weight: 700; color: #fde68a; margin-top: 4px; }
    """
    body = f'<div id="list">{"".join(rows)}</div>'
    return _shell(t, dur, segs, css, body)


def build_calendar_cards(t: dict, dur: float, segs: list[dict]) -> str:
    cards = []
    for p in t["pages"]:
        cards.append(
            f'<div class="card"><div class="ch">{p["head"]}</div>'
            f'<div class="cd">{p["day"]}</div><div class="cw2">{p["wd"]}</div>'
            f'<div class="cl">{p["lun"]}</div><div class="ct">{p.get("tag","")}</div></div>'
        )
    css = """
    #cards { position: absolute; left: 40px; top: 360px; width: 1000px; display: flex; gap: 18px; z-index: 5; }
    .card { flex: 1; background: rgba(8,12,24,.8); border: 3px solid #e7c56a; border-radius: 24px;
      padding: 22px 12px; text-align: center; }
    .ch { font-size: 26px; font-weight: 800; color: #fde68a; letter-spacing: .06em; }
    .cd { font-size: 140px; font-weight: 900; color: #fff7cc; line-height: 1; margin: 10px 0; }
    .cw2 { font-size: 32px; font-weight: 800; color: #e2e8f0; }
    .cl { font-size: 28px; font-weight: 700; color: #fde68a; margin-top: 8px; }
    .ct { font-size: 30px; font-weight: 900; color: #86efac; margin-top: 16px; }
    """
    body = f'<div id="cards">{"".join(cards)}</div>'
    return _shell(t, dur, segs, css, body)


def build_bars(t: dict, dur: float, segs: list[dict]) -> str:
    mx = max(b["value"] for b in t["bars"]) or 1
    rows = []
    for b in t["bars"]:
        pct = 100.0 * b["value"] / mx
        rows.append(
            f'<div class="br"><div class="blab"><span>{b["label"]}</span><b>{b["value"]}</b></div>'
            f'<div class="btrack"><div class="bfill" style="width:{pct:.1f}%"></div></div></div>'
        )
    css = """
    #bars { position: absolute; left: 60px; top: 400px; width: 960px; display: flex; flex-direction: column;
      gap: 48px; z-index: 5; }
    .blab { display: flex; justify-content: space-between; font-size: 40px; font-weight: 900; color: #f8fafc; margin-bottom: 12px; }
    .blab b { font-family: "JetBrains Mono", monospace; color: #fde68a; font-size: 52px; }
    .btrack { height: 72px; background: rgba(148,163,184,.25); border-radius: 12px; overflow: hidden; }
    .bfill { height: 100%; background: #e7c56a; }
    """
    body = f'<div id="bars">{"".join(rows)}</div>'
    return _shell(t, dur, segs, css, body)


HTML_BUILDERS = {
    "yeartable": build_yeartable_custom,
    "ledger": build_yeartable_custom,
    "month_sheet": build_month_sheet_generic,
    "split": build_split,
    "wheel": build_wheel,
    "unit_grid": build_unit_grid,
    "list_build": build_list_build,
    "calendar": build_calendar_cards,
    "bars": build_bars,
}


def _base(id_, day, slot, style, theme, lane, i_bgm, **kw):
    f, title_bgm = BGM_CYCLE[i_bgm % len(BGM_CYCLE)]
    d = {
        "id": id_,
        "day": day,
        "slot": slot,
        "series": "fs",
        "lane": lane,
        "style": style,
        "device": style,
        "format_subtag": style,
        "theme": theme,
        "bgm_file": f,
        "bgm_title": title_bgm,
        "hook_type": "search_intent",
        "narrative_structure": f"{style}_lookup",
        "hypothesis": "loop_16s_lookup",
        "batch_id": BATCH,
        "audio_profile": "short_win_9_18",
        "duration_band": [10, 16],
    }
    d.update(kw)
    return d


def _am_days(rows: list[dict]) -> list[int]:
    return [int(r["am"].split("/")[0]) for r in rows]


def _join_days(days: list[int]) -> str:
    s = [str(d) for d in days]
    if len(s) == 1:
        return s[0]
    return ", ".join(s[:-1]) + " và " + s[-1]


def _load_facts(chi: str, lunar_year: int, lunar_month: int) -> dict:
    from tools.fs_month_tuoi import facts
    return facts(chi, lunar_year, lunar_month)


def _cells_marked(data: dict, mark) -> list[dict]:
    cells = []
    for r in data["days"]:
        duong = dt.date.fromisoformat(r["duong"])
        cells.append({
            "solar_day": int(r["am"].split("/")[0]),
            "lunar_str": f"{duong.day}/{duong.month}",
            "cell_type": mark(r),
            "date": r["duong"],
        })
    assert [c["solar_day"] for c in cells] == list(range(1, len(cells) + 1))
    return cells


def _mark_tot_xung(data: dict):
    best = {r["duong"] for r in data["best_days"]}
    good = {r["duong"] for r in data["good_days"]}
    xung = {r["duong"] for r in data["xung_days"]}

    def mark(r):
        if r["duong"] in best:
            return "gold-good"
        if r["duong"] in xung:
            return "red-bad"
        if r["duong"] in good:
            return "gold-tn"
        return "neutral-cell"

    return mark


def tuoi_month_item(id_, day, slot, theme, i_bgm, *, chi, lunar_year, lunar_month,
                    month_label, title, title_main, title_gold, related_long=None,
                    kicker="THEO TRUYỀN THỐNG · THAM KHẢO"):
    """Tờ lịch tháng: ô vàng = ngày tốt (hợp + hoàng đạo + không kỵ), ô đỏ = ngày xung."""
    data = _load_facts(chi, lunar_year, lunar_month)
    years = [r["nam_sinh"] for r in data["birth_years"]]
    assert years == years_of_chi(chi), (chi, years)
    n_tot, n_xung = len(data["best_days"]), len(data["xung_days"])
    cells = _cells_marked(data, _mark_tot_xung(data))
    start = dt.date.fromisoformat(data["khoang_duong"]["start"])
    screen_month = "Chạp" if month_label == "Chạp" else str(lunar_month)
    if n_tot == 0:
        spoken2 = f"Tháng {month_label} không có ngày tốt trọn. Dừng hình xem ngày xung."
        shown2 = f"Tháng {screen_month} không có ngày tốt trọn. Dừng hình xem ngày xung."
        chip = f"KHÔNG NGÀY TỐT TRỌN · {n_xung} NGÀY XUNG"
    else:
        spoken2 = (
            f"Tháng {month_label}: có {FMN.so_doc(n_tot)} ngày tốt, "
            f"{FMN.so_doc(n_xung)} ngày xung. Dừng hình."
        )
        shown2 = f"Tháng {screen_month}: có {n_tot} ngày tốt, {n_xung} ngày xung. Dừng hình."
        chip = f"{n_tot} NGÀY TỐT · {n_xung} NGÀY XUNG"
    kw = dict(
        kicker=kicker,
        title=title,
        title_main=title_main,
        title_gold=title_gold,
        subchip_text=chip,
        legend_text="Vàng: ngày tốt · Góc đỏ: hợp nhưng kỵ · Đỏ: ngày xung",
        subfoot_text="NĂM SINH " + " · ".join(str(y) for y in years),
        days=cells,
        offset=start.weekday(),
        script=[f"Tuổi {chi}, ngày tốt?", spoken2],
        display_script=[f"Tuổi {chi}, ngày tốt?", shown2],
        fact_chi=chi,
        fact_month=lunar_month,
        fact_year=lunar_year,
    )
    if related_long:
        kw["related_long"] = related_long
    return _base(id_, day, slot, "month_sheet", theme, "tuoi", i_bgm, **kw)


def tam_hop_ty_item(id_, day, slot, theme, i_bgm):
    """Ngày chi thuộc tam hợp Thân–Tý–Thìn, và ngày Ngọ (xung tháng Tý)."""
    data = _load_facts("Tý", 2026, 11)
    tam = set(canchi.tam_hop_of("Tý"))
    assert tam == {"Thân", "Tý", "Thìn"}
    n_hop = n_xung = 0

    def mark(r):
        nonlocal n_hop, n_xung
        if r["chi"] in tam and not r["dan"]:
            n_hop += 1
            return "gold-good"
        if r["chi"] in tam:
            return "gold-tn"
        if r["chi"] == "Ngọ":
            n_xung += 1
            return "red-bad"
        return "neutral-cell"

    cells = _cells_marked(data, mark)
    start = dt.date.fromisoformat(data["khoang_duong"]["start"])
    return _base(
        id_, day, slot, "month_sheet", theme, "tuoi", i_bgm,
        kicker="THÁNG 11 ÂM · TAM HỢP",
        title="Tam hợp tháng 11: ngày nào hợp, ngày nào xung?",
        title_main="TAM HỢP THÁNG 11 ÂM",
        title_gold="NGÀY HỢP, NGÀY XUNG",
        subchip_text=f"{n_hop} NGÀY HỢP · {n_xung} NGÀY XUNG",
        legend_text="Vàng: ngày tam hợp · Góc đỏ: vướng kỵ · Đỏ: ngày xung",
        subfoot_text="THÂN · TÝ · THÌN",
        days=cells,
        offset=start.weekday(),
        script=[
            "Tam hợp tháng Tý?",
            f"Có {FMN.so_doc(n_hop)} ngày hợp, {FMN.so_doc(n_xung)} ngày xung. Dừng hình.",
        ],
        display_script=[
            "Tam hợp tháng Tý?",
            f"Có {n_hop} ngày hợp, {n_xung} ngày xung. Dừng hình.",
        ],
        related_long="L_fs_t11_ty",
        fact_chi="Tý",
        fact_month=11,
        fact_year=2026,
    )


# ---------------------------------------------------------------- MAKE PLAN
def make_plan() -> list[dict]:
    plan = []

    def menh_item(id_, day, slot, year, theme, i_bgm):
        p = MENH_P[year]
        fields = menh_short(year)
        return _base(
            id_, day, slot, "ledger", theme, "nam_sinh_menh", i_bgm,
            chip=fields["chip"], title_html=fields["title_html"], title=fields["title"],
            rows=fields["rows"], script=fields["script"], display_script=fields["display_script"],
            hanh=fields["hanh"],
        )

    def chi_items(chi, years):
        return [{"text": str(y), "sub": f"tuổi {chi}"} for y in years]

    plan.append(menh_item("fs_d3_23_1", "2026-11-23", "15:00", 1980, "navy", 0))

    plan.append(tuoi_month_item(
        "fs_d3_24_1", "2026-11-24", "04:00", "red", 1,
        chi="Mùi", lunar_year=2026, lunar_month=11, month_label=FMN.so_doc(11),
        title="Tuổi Mùi tháng 11 âm: ngày nào tốt, ngày nào tránh?",
        title_main="TUỔI MÙI THÁNG 11 ÂM", title_gold="NGÀY TỐT, NGÀY TRÁNH",
        related_long="L_fs_t11_mui",
    ))
    plan.append(_base(
        "fs_d3_24_2", "2026-11-24", "15:00", "split", "amber", "tuoi", 2,
        kicker="CỬU DIỆU 2027 · CÁT TINH",
        title="Bảng năm sinh sao Mộc Đức Đinh Mùi nam và nữ",
        title_main="SAO MỘC ĐỨC 2027",
        title_gold="NAM VÀ NỮ MẠNG",
        panel_a={"lab": "NAM MẠNG", "tag": "SAO MỘC ĐỨC", "years": SAO_MOC_DUC_NAM},
        panel_b={"lab": "NỮ MẠNG", "tag": "SAO MỘC ĐỨC", "years": SAO_MOC_DUC_NU},
        script=["Tuổi nào sao Mộc Đức?", "Dừng hình tra năm sinh nam và nữ mạng."],
        display_script=["Tuổi nào sao Mộc Đức?", "Dừng hình tra năm sinh nam và nữ mạng."],
        subfoot_text="DỪNG HÌNH TRA NĂM SINH CỦA BẠN",
    ))

    plan.append(menh_item("fs_d3_25_1", "2026-11-25", "15:00", 1981, "jade", 3))

    plan.append(_base(
        "fs_d3_26_1", "2026-11-26", "04:00", "month_sheet", "navy", "lich", 4,
        kicker="LỊCH HOÀNG ĐẠO · THÁNG CHẠP",
        title="Lịch âm Chạp 2027: khoanh ô hoàng đạo cả tháng",
        title_main="THÁNG CHẠP ÂM LỊCH",
        title_gold="BẢNG TRA NGÀY HOÀNG ĐẠO",
        subchip_text=f"{N_HD_CHAP} NGÀY HOÀNG ĐẠO · {N_GOOD_CHAP} NGÀY THUẬN LỢI",
        legend_text=FMN.LEGEND_HD,
        subfoot_text="DỪNG HÌNH LƯU LẠI LỊCH THÁNG CHẠP",
        days=DAYS_CHAP, offset=CHAP_OFFSET,
        script=[
            "Ngày hoàng đạo tháng Chạp?",
            "Dừng hình lưu lịch cả tháng Chạp.",
        ],
        display_script=[
            "Ngày hoàng đạo tháng Chạp?",
            "Dừng hình lưu lịch cả tháng Chạp.",
        ],
    ))
    plan.append(tuoi_month_item(
        "fs_d3_26_2", "2026-11-26", "10:00", "amber", 5,
        chi="Mão", lunar_year=2026, lunar_month=11, month_label=FMN.so_doc(11),
        title="Tuổi Mão tháng 11 âm: ngày nào tốt, ngày nào tránh?",
        title_main="TUỔI MÃO THÁNG 11 ÂM", title_gold="NGÀY TỐT, NGÀY TRÁNH",
        related_long="L_fs_t11_mao",
    ))

    plan.append(menh_item("fs_d3_27_1", "2026-11-27", "04:00", 1989, "red", 0))
    plan.append(tuoi_month_item(
        "fs_d3_27_2", "2026-11-27", "15:00", "jade", 1,
        chi="Hợi", lunar_year=2026, lunar_month=11, month_label=FMN.so_doc(11),
        title="Tuổi Hợi tháng 11 âm: ngày nào tốt, ngày nào tránh?",
        title_main="TUỔI HỢI THÁNG 11 ÂM", title_gold="NGÀY TỐT, NGÀY TRÁNH",
        related_long="L_fs_t11_hoi",
    ))

    d12 = hoangdao_daily.day_data(dt.date(2026, 12, 12))
    d24 = hoangdao_daily.day_data(dt.date(2026, 12, 24))
    plan.append(_base(
        "fs_d3_28_1", "2026-11-28", "04:00", "calendar", "jade", "lich", 2,
        kicker="THÁNG 12/2026 · VIỆC LỚN",
        title=f"Tháng 12 năm 2026: {len(DEC_VL_DAYS)} ngày hoàng đạo hợp việc lớn",
        title_main="THÁNG 12 NĂM 2026",
        title_gold="NGÀY HỢP VIỆC LỚN",
        pages=[
            {"head": "THÁNG 12 · 2026", "day": str(DEC_VL_DAYS[0]), "wd": d12["dow_vi"].upper(),
             "lun": f"{d12['ld']}/{d12['lm']} ÂM", "tag": f"TRỰC {d12['truc'].upper()}"},
            {"head": "THÁNG 12 · 2026", "day": str(DEC_VL_DAYS[1]), "wd": d24["dow_vi"].upper(),
             "lun": f"{d24['ld']}/{d24['lm']} ÂM", "tag": f"TRỰC {d24['truc'].upper()}"},
        ],
        script=[
            "Hai ngày việc lớn tháng mười hai?",
            "Dừng hình lưu ngày mười hai và hai bốn.",
        ],
        display_script=[
            "Hai ngày việc lớn tháng 12?",
            "Dừng hình lưu ngày 12 và 24.",
        ],
        subfoot_text="DỪNG HÌNH LƯU NGÀY VIỆC LỚN",
    ))
    plan.append(menh_item("fs_d3_28_2", "2026-11-28", "15:00", 1984, "navy", 3))

    plan.append(menh_item("fs_d3_29_1", "2026-11-29", "04:00", 1976, "red", 4))
    plan.append(tuoi_month_item(
        "fs_d3_29_2", "2026-11-29", "15:00", "ivory", 5,
        chi="Dậu", lunar_year=2026, lunar_month=11, month_label=FMN.so_doc(11),
        title="Tuổi Dậu tháng 11 âm: ngày nào tốt, ngày nào tránh?",
        title_main="TUỔI DẬU THÁNG 11 ÂM", title_gold="NGÀY TỐT, NGÀY TRÁNH",
        related_long="L_fs_t11_dau",
    ))

    plan.append(menh_item("fs_d3_30_1", "2026-11-30", "04:00", 1998, "amber", 0))
    d6 = hoangdao_daily.day_data(dt.date(2027, 1, 6))
    d8 = hoangdao_daily.day_data(dt.date(2027, 1, 8))
    plan.append(_base(
        "fs_d3_30_2", "2026-11-30", "08:00", "month_sheet", "jade", "lich", 1,
        kicker="KHAI TRƯƠNG · THÁNG 1/2027",
        title="Hai ngày trực Khai Thành tháng 1 năm 2027",
        title_main="THÁNG 1 NĂM 2027",
        title_gold="NGÀY TỐT KHAI TRƯƠNG",
        subchip_text=f"{len(JAN_KT_DAYS)} NGÀY MỞ HÀNG · {_kt_chip(JAN_KT_DAYS)} THÁNG 1",
        legend_text="Vàng: ngày mở hàng đẹp · Đỏ: ngày kỵ · Tham khảo",
        subfoot_text="DỪNG HÌNH LƯU LỊCH MỞ HÀNG",
        days=DAYS_JAN_KT, offset=JAN_OFFSET,
        script=[
            "Tháng một, ngày mở hàng nào?",
            f"Ngày {FMN.so_doc(JAN_KT_DAYS[0])} và {FMN.so_doc(JAN_KT_DAYS[1])} dương lịch.",
        ],
        display_script=[
            "Tháng 1, ngày mở hàng nào?",
            f"Ngày {JAN_KT_DAYS[0]} và {JAN_KT_DAYS[1]} dương lịch.",
        ],
    ))
    plan.append(_base(
        "fs_d3_30_3", "2026-11-30", "15:00", "split", "navy", "tuoi", 2,
        kicker="CỬU DIỆU 2027 · CÁT TINH",
        title="Năm 2027: nam nữ mạng sao Thái Âm là những năm nào?",
        title_main="SAO THÁI ÂM 2027",
        title_gold="NAM VÀ NỮ MẠNG",
        panel_a={"lab": "NAM MẠNG", "tag": "SAO THÁI ÂM", "years": SAO_THAI_AM_NAM},
        panel_b={"lab": "NỮ MẠNG", "tag": "SAO THÁI ÂM", "years": SAO_THAI_AM_NU},
        script=["Tuổi nào sao Thái Âm?", "Dừng hình tra năm sinh nam và nữ mạng."],
        display_script=["Tuổi nào sao Thái Âm?", "Dừng hình tra năm sinh nam và nữ mạng."],
        subfoot_text="DỪNG HÌNH TRA NĂM SINH CỦA BẠN",
    ))

    plan.append(tuoi_month_item(
        "fs_d3_01_1", "2026-12-01", "04:00", "red", 3,
        chi="Thìn", lunar_year=2026, lunar_month=11, month_label=FMN.so_doc(11),
        title="Tuổi Thìn tháng 11 âm: ngày nào tốt, ngày nào tránh?",
        title_main="TUỔI THÌN THÁNG 11 ÂM", title_gold="NGÀY TỐT, NGÀY TRÁNH",
        related_long="L_fs_t11_thin",
    ))
    plan.append(menh_item("fs_d3_01_2", "2026-12-01", "15:00", 1999, "ivory", 4))

    plan.append(tam_hop_ty_item("fs_d3_02_1", "2026-12-02", "04:00", "amber", 5))
    plan.append(menh_item("fs_d3_02_2", "2026-12-02", "15:00", 1996, "jade", 0))

    plan.append(_base(
        "fs_d3_03_1", "2026-12-03", "04:00", "split", "navy", "tuoi", 1,
        kicker="CỬU DIỆU 2027 · SAO HẠN",
        title="Sao Vân Hớn năm 2027: nam và nữ mạng năm sinh nào?",
        title_main="SAO VÂN HỚN 2027",
        title_gold="NAM VÀ NỮ MẠNG",
        panel_a={"lab": "NAM MẠNG", "tag": "SAO VÂN HỚN", "years": SAO_VAN_HON_NAM},
        panel_b={"lab": "NỮ MẠNG", "tag": "SAO VÂN HỚN", "years": SAO_VAN_HON_NU},
        script=["Sao Vân Hớn, năm sinh nào?", "Dừng hình tra nam và nữ mạng."],
        display_script=["Sao Vân Hớn, năm sinh nào?", "Dừng hình tra nam và nữ mạng."],
        subfoot_text="DỪNG HÌNH TRA NĂM SINH CỦA BẠN",
    ))
    plan.append(tuoi_month_item(
        "fs_d3_03_2", "2026-12-03", "15:00", "red", 2,
        chi="Thân", lunar_year=2026, lunar_month=11, month_label=FMN.so_doc(11),
        title="Tuổi Thân tháng 11 âm: ngày nào tốt, ngày nào tránh?",
        title_main="TUỔI THÂN THÁNG 11 ÂM", title_gold="NGÀY TỐT, NGÀY TRÁNH",
        related_long="L_fs_t11_than",
    ))
    return plan


def plan_guard(plan: list[dict]) -> None:
    assert len(plan) == 21, f"Tổng số bài phải là 21, got {len(plan)}"
    days_count = {}
    for it in plan:
        days_count[it["day"]] = days_count.get(it["day"], 0) + 1
    expect = {
        "2026-11-23": 1, "2026-11-24": 2, "2026-11-25": 1, "2026-11-26": 2,
        "2026-11-27": 2, "2026-11-28": 2, "2026-11-29": 2, "2026-11-30": 3,
        "2026-12-01": 2, "2026-12-02": 2, "2026-12-03": 2,
    }
    assert days_count == expect, f"Phân bổ ngày sai: {days_count}"
    devices = {it["style"] for it in plan}
    known = {"ledger", "wheel", "unit_grid", "month_sheet", "calendar", "bars", "list_build", "split"}
    # 000c đổi bài mỏng sang tờ lịch / mệnh / sao hạn. Luật lô gốc: ít nhất 4 thiết bị,
    # không 3 bài liền cùng thiết bị và theme. Không còn buộc đủ 8 thiết bị.
    assert devices <= known, sorted(devices - known)
    assert len(devices) >= 4, sorted(devices)
    themes = {it["theme"] for it in plan}
    assert len(themes) >= 5, f"Cần ≥5 theme, got {themes}"
    chis = ("Tý", "Sửu", "Dần", "Mão", "Thìn", "Tỵ", "Ngọ", "Mùi", "Thân", "Dậu", "Tuất", "Hợi")
    for it in plan:
        assert it.get("audio_profile") == "short_win_9_18"
        assert it.get("duration_band") == [10, 16]
        for idx, line in enumerate(it["script"]):
            found = [c for c in chis if c in line]
            assert len(found) <= 3, f"Quá 3 tên chi ở {it['id']} câu {idx + 1}: {found}"
    for i in range(len(plan) - 2):
        a, b, c = plan[i:i + 3]
        if a["style"] == b["style"] == c["style"] and a["theme"] == b["theme"] == c["theme"]:
            raise AssertionError(f"3 bài liền cùng device+theme: {a['id']} {b['id']} {c['id']}")
    from library.tools.lib import enforce_lane
    for it in plan:
        enforce_lane("fs", it["lane"])
    occupied = {
        ("2026-11-23", "08:00"), ("2026-11-23", "12:00"), ("2026-11-23", "14:00"), ("2026-11-23", "23:00"),
        ("2026-11-24", "08:00"), ("2026-11-24", "12:00"), ("2026-11-24", "23:00"),
        ("2026-11-25", "08:00"), ("2026-11-25", "12:00"), ("2026-11-25", "23:00"),
        ("2026-11-26", "12:00"), ("2026-11-26", "13:00"), ("2026-11-26", "23:00"),
        ("2026-11-27", "12:00"), ("2026-11-27", "23:00"),
        ("2026-11-28", "12:00"), ("2026-11-28", "13:00"), ("2026-11-28", "23:00"),
        ("2026-11-29", "12:00"), ("2026-11-29", "23:00"),
        ("2026-11-30", "12:00"),
        ("2026-12-01", "12:00"), ("2026-12-01", "13:30"),
        ("2026-12-02", "12:00"), ("2026-12-02", "13:00"),
        ("2026-12-03", "12:00"), ("2026-12-03", "13:30"),
    }
    for it in plan:
        key = (it["day"], it["slot"])
        assert key not in occupied, f"Trùng slot {it['id']} {key}"
        assert it["slot"] != "12:00", f"Không dùng slot Long {it['id']}"
    print(f"PLAN GUARD: PASS ({len(plan)}/{len(plan)} bài, devices={sorted(devices)}, themes={sorted(themes)})")


# ---------------------------------------------------------------- PACKAGING
def write_packaging(plan: list[dict]) -> None:
    for it in plan:
        pkg_file = PKG_DIR / f"{it['id']}.json"
        title = it["title"]
        insight = f"{title}. Bảng tra cứu phong thủy và tử vi truyền thống, nội dung mang tính tham khảo chiêm nghiệm."
        if it.get("hanh"):  # mô tả màu sinh từ cùng bảng HANH_MAU với chip và lời đọc
            insight += " " + FMN.mau_mo_ta(it["hanh"])
        tags = [
            "tu vi",
            "phong thuy",
            "tra nam sinh",
            "nam 2027",
            "dinh mui 2027",
            "van han",
        ]
        tags_vi = [
            "tử vi",
            "phong thủy",
            "tra năm sinh",
            "năm 2027",
            "Đinh Mùi 2027",
            "vận hạn",
        ]
        hashtags = ["#Shorts", "#tuvi", "#phongthuy", "#dinhmui2027"]
        cta = "Bạn sinh năm nào? Dừng hình tra cứu và để lại bình luận nhé."

        pkg = {
            "insight": insight,
            "hashtags": hashtags,
            "tags": tags,
            "tags_vi": tags_vi,
            "cta": cta,
        }
        if it.get("related_long"):
            pkg["related_long"] = it["related_long"]
        pkg_file.write_text(json.dumps(pkg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Packaging written: {len(plan)} files -> {PKG_DIR}")


# ---------------------------------------------------------------- RENDER
def render_one(item: dict) -> None:
    rid = item["id"]
    meta_file, mp4 = RENDER_DIR / f"{rid}.render.json", RENDER_DIR / f"{rid}.mp4"
    if mp4.exists() and meta_file.exists():
        print(f"[{rid}] đã có mp4 + meta, bỏ qua render lại", flush=True)
        return

    txt, wav = RENDER_DIR / f"{rid}.txt", RENDER_DIR / f"{rid}.wav"
    txt.write_text("\n".join(item["script"]) + "\n", encoding="utf-8")
    if not wav.exists():
        assert R.render_tts(txt, wav, item["script"], voice="Sơn"), f"TTS lỗi {rid}"
    raw = json.loads(wav.with_suffix(".json").read_text(encoding="utf-8"))["segments"]
    last_end = raw[-1]["end"]

    # 10–16s: lời ngắn + khung đứng ≥ 3s. Không cắt hold dưới 3s.
    hold = 3.2
    final_dur = round(last_end + hold, 2)
    if final_dur < 10.0:
        final_dur = 10.0
    if final_dur > 16.0:
        final_dur = 16.0
        assert last_end <= 13.0, f"{rid} lời {last_end:.2f}s quá dài, hold < 3s"
    item["dur"] = final_dur

    c1_dur = raw[0]["end"] - raw[0]["start"]
    print(f"[{rid}] Câu 1: {c1_dur:.2f}s ({raw[0]['start']:.2f} -> {raw[0]['end']:.2f}) | audio: {last_end:.2f}s | dur: {final_dur:.2f}s")
    if c1_dur > 2.5:
        print(f"  CẢNH BÁO câu 1 {c1_dur:.2f}s > 2.5s (luật hỏi tìm kiếm) — vẫn render, Lead soát")

    disp = item.get("display_script") or item["script"]
    segs = [
        {"start": s["start"], "end": s["end"], "text": disp[i] if i < len(disp) else s["text"]}
        for i, s in enumerate(raw)
    ]
    builder = HTML_BUILDERS.get(item["style"])
    assert builder, f"Không có HTML builder cho {item['style']}"
    html = builder(item, final_dur, segs)
    comp = f"_tb_{rid}.html"
    (COMP / comp).write_text(html, encoding="utf-8")

    # QA trước render
    ovf_res = subprocess.run(
        [sys.executable, str(ROOT / "hf_qa.py"), "--overflow", str(COMP / comp)],
        capture_output=True,
        text=True,
    )
    assert "ĐẠT" in ovf_res.stdout, f"QA overflow thất bại ở {rid}:\n{ovf_res.stdout}\n{ovf_res.stderr}"

    ctr_res = subprocess.run(
        [sys.executable, str(ROOT / "hf_qa.py"), "--contrast", str(COMP / comp)],
        capture_output=True,
        text=True,
    )
    assert "ĐẠT" in ctr_res.stdout, f"QA contrast thất bại ở {rid}:\n{ctr_res.stdout}\n{ctr_res.stderr}"
    ovf_line = next((ln for ln in ovf_res.stdout.splitlines() if "ĐẠT" in ln or "TRÀN" in ln), ovf_res.stdout.strip()[-180:])
    ctr_line = next((ln for ln in ctr_res.stdout.splitlines() if "ĐẠT" in ln or "WCAG" in ln or "chuẩn" in ln), ctr_res.stdout.strip()[-180:])
    print(f"[{rid}] QA overflow: {ovf_line}")
    print(f"[{rid}] QA contrast: {ctr_line}")
    (RENDER_DIR / "qa_log.txt").open("a", encoding="utf-8").write(f"{rid}\t{ovf_line}\t{ctr_line}\n")

    silent = RENDER_DIR / f"{rid}_silent.mp4"
    silent.unlink(missing_ok=True)
    mp4.unlink(missing_ok=True)

    cmd = (
        f'export NVM_DIR="$HOME/.nvm"; . "$NVM_DIR/nvm.sh" >/dev/null 2>&1; nvm use 26 >/dev/null 2>&1 || nvm use 22 >/dev/null 2>&1; '
        f'cd "{HF}" && npx --yes hyperframes@0.8.75 render . -c compositions/{comp} --output "{silent}" '
        f"--quality looks --fps 30 --quiet"
    )
    pr = subprocess.run(["/bin/bash", "-lc", cmd], capture_output=True, text=True, timeout=1200)
    assert pr.returncode == 0 and silent.exists(), f"render lỗi {rid}: " + (pr.stdout + pr.stderr)[-800:]

    bgm = ROOT / "bgm" / item["bgm_file"]
    assert bgm.exists()
    vl, bl = measure_lufs(wav), measure_lufs(bgm)
    gain = 10 ** ((vl - 20.0 - bl) / 20.0)
    flt = (
        f"[1:a]apad[v];[2:a]volume={gain:.4f},afade=t=out:st={final_dur - 2.5:.2f}:d=2.5[m];"
        f"[v][m]amix=inputs=2:duration=first:normalize=0[a]"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(silent),
            "-i",
            str(wav),
            "-stream_loop",
            "-1",
            "-i",
            str(bgm),
            "-filter_complex",
            flt,
            "-map",
            "0:v",
            "-map",
            "[a]",
            "-t",
            str(final_dur),
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(mp4),
        ],
        check=True,
    )
    silent.unlink(missing_ok=True)
    mix = measure_lufs(mp4)

    pr = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)],
        capture_output=True,
        text=True,
    )
    real = float(pr.stdout.strip())
    t_last, t_hold = real - 0.25, max(0.1, real - 3.0)
    ims = []
    for tt in (t_hold, t_last):
        f = RENDER_DIR / f"_st_{rid}.png"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-ss", str(tt), "-vframes", "1", str(f)],
            check=True,
        )
        ims.append(Image.open(f).convert("L").copy())
        f.unlink(missing_ok=True)
    diff = ImageStat.Stat(ImageChops.difference(*ims)).mean[0]
    assert diff < 1.0, f"{rid} khung cuối không tĩnh {diff}"

    f1080 = RENDER_DIR / f"frame_last_1080_{rid}.png"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-ss", str(t_last), "-vframes", "1", str(f1080)],
        check=True,
    )
    t_mid = min(last_end * 0.8, last_end - 0.3)
    f_mid = RENDER_DIR / f"frame_mid_1080_{rid}.png"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(mp4),
            "-ss",
            f"{t_mid:.2f}",
            "-vframes",
            "1",
            str(f_mid),
        ],
        check=True,
    )
    f0 = RENDER_DIR / f"frame_0_1080_{rid}.png"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-ss", "0.05", "-vframes", "1", str(f0)],
        check=True,
    )

    meta = {
        "id": rid,
        "style": item["style"],
        "day": item["day"],
        "slot": item["slot"],
        "duration_s": real,
        "audio_s": last_end,
        "c1_s": round(c1_dur, 2),
        "hold_diff": round(diff, 4),
        "lufs_mix": round(mix, 1),
        "qa_overflow": ovf_line,
        "qa_contrast": ctr_line,
        "rendered_at": dt.datetime.now().isoformat(),
        "ok": True,
    }
    meta_file.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[{rid}] xong {real:.1f}s c1={c1_dur:.2f}s hold_diff={diff:.4f} mix={mix:.1f} LUFS", flush=True)


def export_preview(plan: list[dict]) -> None:
    cw, ch = 360, 640
    sheet = Image.new("RGB", (cw * len(plan), ch * 3 + 50), (10, 12, 18))
    dr = ImageDraw.Draw(sheet)
    for i, it in enumerate(plan):
        rid = it["id"]
        for row, kind in enumerate(("0", "mid", "last")):
            f = RENDER_DIR / (
                f"frame_0_1080_{rid}.png"
                if kind == "0"
                else f"frame_mid_1080_{rid}.png"
                if kind == "mid"
                else f"frame_last_1080_{rid}.png"
            )
            if f.exists():
                sheet.paste(
                    Image.open(f).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS),
                    (i * cw, 50 + row * ch),
                )
        dr.text((i * cw + 8, 12), f"{it['id']} {it['day'][5:]} {it['slot']}", fill=(253, 230, 138))

    preview_path = RENDER_DIR / "preview_fs_dot3.jpg"
    sheet.save(preview_path, quality=90)
    sheet.save(ROOT_RENDER_DIR / "preview_fs_dot3.jpg", quality=90)
    print("Preview sheet saved:", preview_path)

    # Bản 168px cho Lead soát độ đọc trên mobile
    w_168 = 168 * len(plan)
    h_168 = round((ch * 3 + 50) * (168 / cw))
    sheet_168 = sheet.resize((w_168, h_168), Image.Resampling.LANCZOS)
    sheet_168.save(RENDER_DIR / "preview_fs_dot3_168.jpg", quality=90)
    sheet_168.save(ROOT_RENDER_DIR / "preview_fs_dot3_168.jpg", quality=90)
    print("Preview 168 saved:", RENDER_DIR / "preview_fs_dot3_168.jpg")


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="+")
    ap.add_argument("--plan-only", action="store_true")
    a = ap.parse_args()

    plan = make_plan()
    plan_guard(plan)

    clean_plan = []
    for it in plan:
        cp = {k: v for k, v in it.items()}
        clean_plan.append(cp)

    PLAN_FILE.write_text(json.dumps(clean_plan, ensure_ascii=False, indent=2), encoding="utf-8")
    import hf_novelty as NV
    NV.corpus.cache_clear()
    batch_ids = {it["id"] for it in plan}
    for it in plan:
        dups = [
            (k, t) for k, t in NV.duplicates("fs", it["title"], self_id=it["id"])
            if not (k.startswith("plan:") and k.split(":", 1)[1] in batch_ids)
        ]
        if dups:
            print(f"TRÙNG {it['id']} {it['title']}")
            for k, t in dups[:5]:
                print(f"  {k}: {t}")
            raise SystemExit(f"novelty fail {it['id']}")
        print(f"novelty {it['id']}: ĐẠT")
    (RENDER_DIR / "plan_fs_dot3_1123.json").write_text(
        json.dumps(clean_plan, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("plan ->", PLAN_FILE)

    write_packaging(plan)

    if not a.plan_only:
        for it in plan:
            if a.only and it["id"] not in a.only:
                continue
            render_one(it)
        for it in clean_plan:
            mf = RENDER_DIR / f"{it['id']}.render.json"
            if mf.exists():
                it["dur"] = round(json.loads(mf.read_text(encoding="utf-8"))["duration_s"], 2)
        PLAN_FILE.write_text(json.dumps(clean_plan, ensure_ascii=False, indent=2), encoding="utf-8")
        (RENDER_DIR / "plan_fs_dot3_1123.json").write_text(
            json.dumps(clean_plan, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        export_preview(plan)

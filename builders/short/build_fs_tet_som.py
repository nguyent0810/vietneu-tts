"""FS Short "Tết sớm" Đinh Mùi 2027: 20 bài tra cứu 10–16 s, đón cầu tìm kiếm Tết từ cuối tháng 12 (PO 18/12/2026).

Cùng khuôn với build_fs_tet_0117.py (câu 1 = năm + chìa khoá + vấn đề, câu 2 = "Dừng hình, tìm ... rồi lưu lại nhé",
bảng tự dò, khung cuối đứng), cùng HTML builder (shortbuild/fs_bang.py + phần vá của tet_0117), cùng render_one / QA.
Đề KHÔNG trùng 19 bài tet_0117 và các lô FS đã hẹn (d6/d7: xông đất theo tuổi chủ nhà, giờ mùng 2–4, rằm Giêng,
lập xuân, ông Táo, tuổi mụ 8x 9x...). Không Thái Tuế / Tam Tai / Kim Lâu.

Mọi ngày, thứ, can chi, giờ hoàng đạo sinh bằng `fs_calendar` (amlich, canchi, hoangdao_daily); không vnlunar.
Mùng 1 = 06/02/2027, giao thừa đêm 05/02 (Chạp thiếu, 29 Chạp là ngày cuối năm).

KHUNG GIỜ: PO 18/12 — lô này KHÔNG mở khung mới, chỉ thay vào khung của Short FS thua do Lead gỡ lịch.
`day`/`slot` (UTC) = khung ĐỀ XUẤT trong PROPOSED (ô của bài thua theo bảng thay Lead 18/12, hoặc khung trống 15h/21h
20–25/01); mọi bài `hold` ở plan + packaging. Lead gỡ lịch bài thua, rồi bỏ `hold` ở packaging/<id>.json để upload_fs.py đăng.

    .venv/bin/python builders/short/build_fs_tet_som.py --plan-only
    .venv/bin/python builders/short/build_fs_tet_som.py --render [--only id,id]
    .venv/bin/python builders/short/build_fs_tet_som.py --sheet          # tờ khung 168 px từ frame đã render
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_fs_tet_0117 as T  # noqa: E402  (nạp khuôn + vá HTML builder)

from PIL import Image, ImageDraw  # noqa: E402

A, K, B, FMN = T.A, T.K, T.B, T.FMN
ROOT, FS, OUT, PKG = T.ROOT, T.FS, T.OUT, T.PKG
PLAN_FILE = FS / "plan_fs_tet_som.json"
BATCH = "fs_tet_som"
SLOT = ""  # điền từ PROPOSED trong build_all
RENDER_DIR = T.GROK / "render_fs_tet_som"
RENDER_DIR.mkdir(parents=True, exist_ok=True)
SHEET = FS / "sheet_fs_tet_som_168.png"
# render_one / chuẩn hoá độ to / chép out đọc biến module của B và T
B.RENDER_DIR = B.ROOT_RENDER_DIR = RENDER_DIR
B.PLAN_FILE, B.BATCH = PLAN_FILE, BATCH
T.RENDER_DIR, T.BATCH, T.PLAN_FILE = RENDER_DIR, BATCH, PLAN_FILE

WIN0, WIN1 = dt.date(2026, 12, 21), dt.date(2027, 1, 31)
TET = T.TET
D = dt.date
CTA2 = T.CTA2
fact, dd, so = T.fact, T.dd, T.so

# Khung ĐỀ XUẤT (UTC) cho Lead, 18/12: lô 01–08 thay bài thua trong bảng ops/2026-12-18/khung_gio_fs_bud.md (mục 3a);
# 12 bài giờ xuất hành theo tuổi vào khung trống 15h/21h VN ngày 20–25/01. Vẫn hold: Lead gỡ bài thua rồi mới nhả.
PROPOSED = {
    "fs_tet_som_01": ("04:00", "872aksvkXIw Tết 6/2 là mùng mấy, trực gì (22/12 11:00 VN)"),
    "fs_tet_som_05": ("14:00", "i3htP5kI5_M Năm 2027 nam mạng sao cát, mốc 1956 (22/12 21:00 VN)"),
    "fs_tet_som_02": ("15:00", "MJBUVF_47QA Ông Táo 30/1/2027 trực gì (23/12 22:00 VN)"),
    "fs_tet_som_03": ("15:00", "rPpu7DRWcno Tháng 11 dương lịch và tháng 1 năm sau cùng 15 ngày (24/12 22:00 VN)"),
    "fs_tet_som_04": ("14:00", "rb2VLvUx2Kc Rằm Chạp 22/1 là ngày hoàng hay hắc (25/12 21:00 VN)"),
    "fs_tet_som_06": ("15:00", "COh9ZqgTx_s Nam mạng lặp La Hầu từ 1955 tới 2009 (30/12 22:00 VN)"),
    "fs_tet_som_08": ("14:00", "haCyaYQJ7gA Ngày 11 tháng 2 ứng mùng sáu (01/01 21:00 VN)"),
    "fs_tet_som_07": ("04:00", "45XedCE9U3I Ba mốc tuổi mụ 1995 1991 1955 (08/01 11:00 VN)"),
} | {f"fs_tet_som_{9 + i:02d}": (("08:00", "14:00")[i % 2], "khung trống (15h/21h VN)") for i in range(12)}

# Hỷ thần theo can ngày (bảng Ngọc Hạp thông dụng): Giáp Kỷ Đông Bắc, Ất Canh Tây Bắc, Bính Tân Tây Nam,
# Đinh Nhâm Chính Nam, Mậu Quý Đông Nam.
HY_THAN = {"Giáp": "Đông Bắc", "Kỷ": "Đông Bắc", "Ất": "Tây Bắc", "Canh": "Tây Bắc", "Bính": "Tây Nam",
           "Tân": "Tây Nam", "Đinh": "Chính Nam", "Nhâm": "Chính Nam", "Mậu": "Đông Nam", "Quý": "Đông Nam"}
XUNG = {a: b for a, b in K.LUC_XUNG} | {b: a for a, b in K.LUC_XUNG}


def code_proof() -> list[str]:
    L = T.code_proof()
    assert (D(2027, 1, 1).weekday(), A.solar2lunar(1, 1, 2027)[:3]) == (4, (24, 11, 2026)), "1/1/2027"
    L.append(f"1/1/2027 = {fact(D(2027, 1, 1))['dow_vi']}, âm {A.solar2lunar(1, 1, 2027)[:3]}")
    t = A.solar2lunar(25, 1, 2028)
    assert t[:3] == (29, 12, 2027) and tuple(A.lunar2solar(1, 1, 2028, 0))[:3] == (26, 1, 2028), t
    L.append(f"amlich.solar2lunar(25,1,2028) = {t} -> ngày cuối năm Đinh Mùi; Tết Mậu Thân 26/1/2028")

    def leaps(a: dt.date, b: dt.date) -> set:
        out, d = set(), a
        while d < b:
            x = A.solar2lunar(d.day, d.month, d.year)
            if x[3]:
                out.add((x[2], x[1]))
            d += dt.timedelta(1)
        return out
    assert leaps(D(2027, 2, 6), D(2028, 1, 26)) == set(), "Đinh Mùi có tháng nhuận?"
    assert leaps(D(2028, 1, 26), D(2029, 2, 13)) == {(2028, 5)}, "Mậu Thân nhuận tháng 5?"
    L.append("năm Đinh Mùi không nhuận; Mậu Thân 2028 nhuận tháng 5 (dòng 'tháng nhuận sang năm 2028')")
    return L


# ------------------------------------------------------------------ dựng bài
_ITEMS: list[dict] = []


def base(rid, day, style, theme, lane, **kw):
    item = B._base(rid, day.isoformat(), SLOT, style, theme, lane, len(_ITEMS), **kw)
    item["format_test"] = kw.get("format_test", "khuon1")
    item.setdefault("subfoot_text", T.SUB_NGAY)
    item["batch_id"] = BATCH
    item["hold"] = "chờ Lead gỡ bài thua / duyệt khung (PO 18/12)"
    item["desired_day"] = day.isoformat()
    item["hypothesis"] = kw.get("hypothesis", "tet_som_search_lookup")
    item["tet_key"] = kw.get("tet_key", "")
    _ITEMS.append(item)
    return item


def gio_label(chi: str) -> str:
    i = K.CHI.index(chi)
    return f"{chi} {(2 * i - 1) % 24}–{(2 * i + 1) % 24}h"


def card(d: dt.date, head: str, tag: str | None = None) -> dict:
    f = fact(d)
    return {"head": head, "day": str(d.day), "wd": f"{f['dow_vi'].upper()} · {d.day}/{d.month}",
            "lun": f"{f['ld']}/{f['lm']} ÂM", "tag": tag or f"{f['can_chi_ngay'].upper()} · {f['hoang_hac_str']}"}


# ------------------------------------------------------------------ khuôn bảng Tết (tet_calendar, 78k view 04/11)
PAL = {  # nền, giữa, đáy, viền/vàng
    "red": ("#c21d13", "#87100b", "#4a0604", "#fde68a"),
    "navy": ("#23406e", "#132544", "#060b18", "#fde68a"),
    "jade": ("#14674c", "#0b4433", "#04231a", "#ffe08a"),
    "amber": ("#b45309", "#78350f", "#3a1a03", "#fef08a"),
}


def build_tet_table(t: dict, dur: float, segs: list[dict]) -> str:
    """Bảng Tết nhiều cột (khuôn tet_calendar của fs_phu_1104_1, tổng quát hoá: cột/hàng/nền theo bài).
    Hàng = list ô; ô là chuỗi hoặc (chính, phụ)."""
    c0, c1, c2, gold = PAL[t["theme"]]
    cols = t["cols"]
    widths = " ".join(f"{w}px" for _h, w in cols)
    rh, gap, fs = t.get("row_h", 140), t.get("row_gap", 14), t.get("cell_fs", 38)

    def cell(v, k):
        main, sub = (v if isinstance(v, (list, tuple)) else (v, ""))
        s = f'<span class="sub">{sub}</span>' if sub else ""
        return f'<div class="c c{k}">{main}{"<br/>" if sub else ""}{s}</div>'
    head = "".join(f'<div class="th">{h}</div>' for h, _w in cols)
    body = "".join('<div class="tr">' + "".join(cell(v, k) for k, v in enumerate(r)) + "</div>" for r in t["table"])
    hl = t.get("hl_rows", [])
    hl_css = "".join(f".tr:nth-child({i + 1}) {{ border-color: {gold}; background: rgba(0,0,0,.55); }}" for i in hl)
    return f"""<!doctype html>
<html lang="vi" data-needs-fit="1">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" />
<style>
{B.font_css()}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: {c2}; font-family: "Be Vietnam Pro", sans-serif; }}
#root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden;
  background: radial-gradient(110% 75% at 50% 25%, {c0} 0%, {c1} 45%, {c2} 100%); }}
#head {{ position: absolute; left: 60px; right: 60px; top: 100px; text-align: center; z-index: 4; }}
#chip {{ display: inline-block; padding: 10px 32px; border-radius: 40px; background: {gold}; color: #5a2a06;
  font-weight: 900; font-size: 30px; letter-spacing: .06em; }}
#title {{ margin-top: 20px; font-weight: 900; font-size: 64px; line-height: 1.15; color: #fff7ed; }}
#title .gold {{ color: {gold}; display: block; }}
#seal-thamkhao {{ position: absolute; left: 44px; top: 92px; width: 78px; height: 78px; z-index: 10;
  border: 3px solid #fecaca; border-radius: 8px; background: rgba(185, 28, 28, 0.55);
  display: flex; align-items: center; justify-content: center; transform: rotate(-8deg); }}
.seal-text {{ font-weight: 900; font-size: 15px; line-height: 1.15; color: #fff1f2; text-align: center; }}
#table-wrap {{ position: absolute; left: 60px; top: {t.get("table_top", 430)}px; width: 960px; z-index: 5; }}
.thead, .tr {{ display: grid; grid-template-columns: {widths}; align-items: center; }}
.thead {{ height: 76px; margin-bottom: 12px; border-radius: 16px; background: rgba(254,240,138,.22); border: 2px solid {gold}; }}
.th {{ text-align: center; font-size: 26px; font-weight: 800; color: {gold}; }}
.rows {{ display: flex; flex-direction: column; gap: {gap}px; }}
.tr {{ height: {rh}px; border-radius: 18px; background: rgba(0,0,0,.42); border: 2.5px solid rgba(253,230,138,.35);
  box-shadow: 0 8px 24px rgba(0,0,0,.35); }}
.c {{ text-align: center; font-size: {fs}px; font-weight: 800; color: #ffffff; line-height: 1.18; padding: 0 6px; }}
.c0 {{ color: {gold}; font-weight: 900; }}
.sub {{ font-size: {max(20, fs - 14)}px; font-weight: 700; color: #fde7b0; }}
{hl_css}
#subfoot {{ position: absolute; left: 60px; right: 60px; bottom: 130px; text-align: center;
  font-size: 32px; font-weight: 800; color: {gold}; letter-spacing: .05em; z-index: 5; }}
#foot {{ position: absolute; left: 60px; right: 60px; bottom: 70px; text-align: center;
  font-size: 24px; font-weight: 700; color: #fed7aa; z-index: 5; }}
#caption-box {{ position: absolute; left: 60px; right: 60px; top: 1440px; text-align: center; z-index: 5; }}
.cap-line {{ font-size: 40px; font-weight: 800; line-height: 1.32; color: #ffffff; text-shadow: 0 3px 8px rgba(0,0,0,.85); }}
.cw {{ opacity: .38; color: #ffffff; }} .cw.on {{ opacity: 1; color: {gold}; }}
</style>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="1080" data-height="1920">
  <div id="seal-thamkhao"><div class="seal-text">THAM<br>KHẢO</div></div>
  <div id="head"><div id="chip">{t["kicker"]}</div>
    <div id="title">{t["title_main"]}<br/><span class="gold">{t["title_gold"]}</span></div></div>
  <div id="table-wrap"><div class="thead">{head}</div><div class="rows">{body}</div></div>
  <div id="subfoot">{t["subfoot_text"]}</div>
  <div id="foot">{T.TETFOOT}</div>
  <div id="caption-box"></div>
</div>
<script>(function(){{ {B._cap_js(dur, json.dumps(segs, ensure_ascii=False))} }})();</script>
</body></html>"""


B.HTML_BUILDERS["tet_table"] = build_tet_table


def tt(d: dt.date) -> tuple[str, str]:
    f = fact(d)
    return (f"{d.day}/{d.month}", f["dow_vi"].upper())


def tuoi_mu_item(rid, day, lo, theme):
    years = list(range(lo, lo + 10))
    table = []
    for y in years:
        mu = 2027 - y + 1
        assert mu == 2027 - y + 1 and K.can_chi(y)
        table.append([str(y), " ".join(K.can_chi(y)), f"{mu} tuổi"])
    key = f"{lo}–{lo + 9}"
    spoken = "từ năm hai nghìn đến hai nghìn lẻ chín" if lo == 2000 else f"những năm {so(lo % 100)}"
    q = f"Tết Đinh Mùi, người sinh {spoken} bao nhiêu tuổi mụ?"
    shown = f"Tết Đinh Mùi, người sinh {key} bao nhiêu tuổi mụ?"
    return base(rid, day, "tet_table", theme, "nam_sinh_menh", tet_key="tuoi_mu",
                kicker="TUỔI MỤ TẾT ĐINH MÙI 2027", title=f"Tuổi mụ Tết 2027: người sinh {key}",
                title_main=f"NGƯỜI SINH {key}", title_gold="TUỔI MỤ TẾT 2027",
                cols=[("NĂM SINH", 300), ("CAN CHI", 360), ("TUỔI MỤ 2027", 300)], table=table,
                row_h=78, row_gap=8, cell_fs=40, table_top=400, subfoot_text=T.SUB_NAM,
                pkg_note="Tuổi mụ = 2027 trừ năm sinh cộng 1 (tính từ Tết Đinh Mùi 6/2/2027).",
                script=[q, CTA2.format(x="năm sinh của bạn")], display_script=[shown, CTA2.format(x="năm sinh của bạn")])


def xuat_hanh_item(rid, day, chi, theme):
    d0 = TET
    if XUNG[chi] == fact(TET)["chi_ngay"]:  # mùng 1 (ngày Thìn) xung tuổi Tuất -> xem mùng 2
        d0 = TET + dt.timedelta(1)
    f = fact(d0)
    assert XUNG[chi] != f["chi_ngay"], (chi, d0)
    hop = set(K.tam_hop_of(chi)) | {K.luc_hop_of(chi)}
    hop.discard(chi)
    good = [g for g in f["gio_hoang_dao"] if g in hop]
    other = [g for g in f["gio_hoang_dao"] if g not in hop and g != XUNG[chi]]
    assert good, (chi, d0, f["gio_hoang_dao"])
    mung = f["ld"]
    ys = K.years_of(chi, 1950, 2010)
    rows = [(chi.upper(), "NĂM SINH", [str(y) for y in ys]),
            ("GIỜ HỢP", f"MÙNG {mung} · {dd(d0)}", [gio_label(g) for g in good])]
    if other:
        rows.append(("CÒN LẠI", "HOÀNG ĐẠO", [gio_label(g) for g in other]))
    q = f"Tuổi {chi} xuất hành mùng {so(mung)} Tết Đinh Mùi, giờ nào hợp?"
    shown = f"Tuổi {chi} xuất hành mùng {mung} Tết Đinh Mùi, giờ nào hợp?"
    html = (f'<span class="l s">TUỔI {chi.upper()} · TẾT 2027</span>'
            f'<span class="l gold">XUẤT HÀNH MÙNG {mung}</span>')
    note = (f"Mùng {mung} ({dd(d0)}, ngày {f['can_chi_ngay']}) giờ hoàng đạo: {f['gio_display']}. "
            f"Giờ hợp tuổi {chi} (tam hợp, lục hợp): {', '.join(gio_label(g) for g in good)}; bỏ giờ {XUNG[chi]} xung tuổi.")
    if d0 != TET:
        note += f" Mùng 1 là ngày {fact(TET)['chi_ngay']} xung tuổi {chi} nên bảng lấy mùng {mung}."
    return base(rid, day, "yeartable", theme, "tuoi", tet_key="gio_xuat_hanh_theo_tuoi", chi=chi,
                chip="XUẤT HÀNH ĐẦU NĂM · THAM KHẢO", title=f"Tuổi {chi} xuất hành mùng {mung} Tết 2027: giờ nào hợp?",
                title_html=html, rows=rows, subfoot_text=T.SUB_GIO, nam_sinh=ys, pkg_note=note,
                script=[q, CTA2.format(x="giờ hợp tuổi")], display_script=[shown, CTA2.format(x="giờ hợp tuổi")])


def build_all() -> list[dict]:
    _ITEMS.clear()
    # Tết từng ngày thứ mấy (29 Chạp → mùng 5)
    days = [D(2027, 2, 5) + dt.timedelta(n) for n in range(6)]
    assert fact(days[0])["ld"] == 29 and fact(days[1])["ld"] == 1 and fact(days[-1])["ld"] == 5
    table = []
    for d in days:
        f = fact(d)
        table.append(["29 CHẠP" if f["lm"] == 12 else f"MÙNG {f['ld']}", tt(d),
                      (f["can_chi_ngay"], f["hoang_hac_str"]), ("Giao thừa" if f["lm"] == 12 else f"Trực {f['truc']}")])
    q = "Tết Đinh Mùi, từ hai mươi chín Chạp đến mùng năm là thứ mấy?"
    base("fs_tet_som_01", D(2026, 12, 22), "tet_table", "red", "lich", tet_key="tet_tung_ngay_thu",
         kicker="LỊCH TẾT ĐINH MÙI 2027", title="Tết 2027: 29 Chạp đến mùng 5 là thứ mấy?",
         title_main="29 CHẠP → MÙNG 5", title_gold="TẾT 2027 RƠI VÀO THỨ MẤY",
         cols=[("ÂM LỊCH", 210), ("DƯƠNG LỊCH", 250), ("CAN CHI", 270), ("GHI CHÚ", 230)], table=table,
         row_h=120, row_gap=12, cell_fs=38, hl_rows=[1], subfoot_text=T.SUB_NGAY,
         pkg_note="29 Chạp (5/2/2027) là ngày cuối năm Bính Ngọ, Chạp thiếu không có ngày 30; mùng 1 Tết là Thứ Bảy 6/2/2027.",
         script=[q, CTA2.format(x="ngày")],
         display_script=["Tết Đinh Mùi, từ 29 Chạp đến mùng 5 là thứ mấy?", CTA2.format(x="ngày")])
    # năm Đinh Mùi dài bao nhiêu ngày
    end = D(2028, 1, 25)
    n_days = (end - TET).days + 1
    assert n_days == 354
    nxt = end + dt.timedelta(1)
    assert A.solar2lunar(nxt.day, nxt.month, nxt.year)[:2] == (1, 1)
    table = [["MỞ NĂM", (f"6/2/2027", fact(TET)["dow_vi"].upper()), ("Mùng 1 Giêng", fact(TET)["can_chi_ngay"])],
             ["CUỐI NĂM", (f"25/1/2028", fact(end)["dow_vi"].upper()), ("29 tháng Chạp", fact(end)["can_chi_ngay"])],
             ["CẢ NĂM", (f"{n_days} ngày", "12 THÁNG ÂM"), ("Không nhuận", "tháng nhuận sang năm 2028")],
             ["TẾT SAU", (f"26/1/2028", fact(nxt)["dow_vi"].upper()), ("Tết Mậu Thân", fact(nxt)["can_chi_ngay"])]]
    q = "Năm Đinh Mùi dài bao nhiêu ngày, có tháng nhuận không?"
    base("fs_tet_som_02", D(2026, 12, 23), "tet_table", "navy", "lich", tet_key="nam_dinh_mui_dai",
         kicker="NĂM ÂM LỊCH ĐINH MÙI 2027", title=f"Năm Đinh Mùi 2027 dài {n_days} ngày, không nhuận",
         title_main=f"ĐINH MÙI DÀI {n_days} NGÀY", title_gold="CÓ THÁNG NHUẬN KHÔNG",
         cols=[("MỐC", 220), ("DƯƠNG LỊCH", 330), ("ÂM LỊCH", 410)], table=table, hl_rows=[2],
         subfoot_text=T.SUB_NGAY,
         pkg_note=f"Năm Đinh Mùi từ 6/2/2027 đến 25/1/2028, {n_days} ngày, không có tháng nhuận; Tết Mậu Thân 26/1/2028.",
         script=[q, CTA2.format(x="mốc của bạn")], display_script=[q, CTA2.format(x="mốc của bạn")])
    # Tết Dương cách Tết Âm
    td = D(2027, 1, 1)
    gap = (TET - td).days
    assert gap == 36
    ftd, fte = fact(td), fact(TET)
    table = [["TẾT DƯƠNG", ("1/1/2027", ftd["dow_vi"].upper()), (f"{ftd['ld']}/{ftd['lm']} âm", ftd["can_chi_ngay"])],
             ["TẾT ÂM", ("6/2/2027", fte["dow_vi"].upper()), ("Mùng 1 Giêng", fte["can_chi_ngay"])],
             ["CÁCH NHAU", (f"{gap} ngày", "TỪ 1/1 ĐẾN 6/2"), ("Chạp thiếu", "giao thừa đêm 5/2")]]
    q = "Tết Dương sắp tới cách Tết Đinh Mùi bao nhiêu ngày?"
    base("fs_tet_som_03", D(2026, 12, 24), "tet_table", "jade", "lich", tet_key="tet_duong_cach_tet_am",
         kicker="TẾT DƯƠNG · TẾT ÂM 2027", title=f"Tết Dương 2027 cách Tết Âm {gap} ngày",
         title_main="1/1 → 6/2/2027", title_gold=f"CÁCH NHAU {gap} NGÀY",
         cols=[("MỐC", 240), ("DƯƠNG LỊCH", 330), ("ÂM LỊCH", 390)], table=table, hl_rows=[2],
         subfoot_text=T.SUB_NGAY,
         pkg_note=f"Tết Dương lịch 1/1/2027 (Thứ Sáu, 24/11 âm) cách mùng 1 Tết Đinh Mùi 6/2/2027 (Thứ Bảy) {gap} ngày.",
         script=[q, CTA2.format(x="hai mốc")], display_script=[q, CTA2.format(x="hai mốc")])
    # tuổi mụ theo thập niên (8x 9x đã có ở fs_dt_1224)
    tuoi_mu_item("fs_tet_som_04", D(2026, 12, 25), 1970, "amber")
    tuoi_mu_item("fs_tet_som_05", D(2026, 12, 22), 1960, "navy")
    tuoi_mu_item("fs_tet_som_06", D(2026, 12, 30), 2000, "red")
    tuoi_mu_item("fs_tet_som_07", D(2027, 1, 8), 1950, "jade")
    # hướng xuất hành mùng 1–3 (Hỷ thần theo can ngày)
    ds = [TET + dt.timedelta(n) for n in range(3)]
    huong = [HY_THAN[fact(d)["can_ngay"]] for d in ds]
    assert huong == ["Tây Nam", "Chính Nam", "Đông Nam"], huong
    table = [[f"MÙNG {fact(d)['ld']}", tt(d), (fact(d)["can_chi_ngay"], f"CAN {fact(d)['can_ngay'].upper()}"), h.upper()]
             for d, h in zip(ds, huong)]
    q = "Tết Đinh Mùi, xuất hành mùng một đến mùng ba đi hướng nào?"
    base("fs_tet_som_08", D(2027, 1, 1), "tet_table", "red", "lich", tet_key="huong_xuat_hanh_hy_than",
         kicker="XUẤT HÀNH ĐẦU NĂM 2027", title="Xuất hành mùng 1–3 Tết 2027 đi hướng nào?",
         title_main="XUẤT HÀNH MÙNG 1 → 3", title_gold="HƯỚNG HỶ THẦN",
         cols=[("NGÀY", 200), ("DƯƠNG LỊCH", 240), ("CAN CHI", 260), ("HỶ THẦN", 260)], table=table,
         row_h=150, cell_fs=40, subfoot_text=T.SUB_NGAY,
         pkg_note="Hướng Hỷ thần theo can ngày: " + "; ".join(
             f"mùng {fact(d)['ld']} ({dd(d)}, ngày {fact(d)['can_chi_ngay']}) hướng {h}" for d, h in zip(ds, huong)) + ".",
         script=[q, CTA2.format(x="ngày của bạn")],
         display_script=["Tết Đinh Mùi, xuất hành mùng 1 đến mùng 3 đi hướng nào?", CTA2.format(x="ngày của bạn")])
    # giờ xuất hành theo tuổi (12 chi): cầu tìm sát Tết -> 20–25/01, hai bài/ngày (Lead 18/12)
    themes = ["navy", "amber", "jade", "red", "ivory"]
    for i, chi in enumerate(K.CHI):
        xuat_hanh_item(f"fs_tet_som_{9 + i:02d}", D(2027, 1, 20) + dt.timedelta(i // 2), chi, themes[i % 5])
    for it in _ITEMS:
        it["slot"], it["replaces"] = PROPOSED[it["id"]][0], PROPOSED[it["id"]][1]
        assert it["day"] == it["desired_day"]
    return sorted(_ITEMS, key=lambda r: (r["day"], r["slot"]))


# ------------------------------------------------------------------ lint
def lint(plan: list[dict]) -> list[str]:
    import glob
    import hf_novelty as nv
    from audio_script_rules import comma_ending, markup_leaks
    from library.tools.lib import enforce_lane

    msgs, errs = [], []
    nv.corpus.cache_clear()
    _items, generic = nv.corpus("fs")
    uploaded = json.loads((FS / "uploaded.json").read_text(encoding="utf-8"))
    # đề của lô 0117 (không trùng tet_key)
    t0117 = {r["tet_key"] for r in json.loads((FS / "plan_fs_tet_0117.json").read_text(encoding="utf-8"))}
    ids = set()
    for f in glob.glob(str(FS / "plan_*.json")):
        if Path(f) == PLAN_FILE:
            continue
        try:
            data = json.loads(Path(f).read_text(encoding="utf-8"))
        except ValueError:
            continue
        ids |= {r["id"] for r in (data if isinstance(data, list) else []) if isinstance(r, dict) and "id" in r}
    BAN = ("tam tai", "kim lâu", "thái tuế", "hoang ốc", "tuổi nào nên tránh", "nên tránh", "tuổi lợn", "tuổi dê",
           "tuổi mèo", "phát tài", "giàu", "tai ương", "hậu họa", "tiền vào", "trúng")
    titles = []
    for it in plan:
        rid = it["id"]
        if rid in uploaded or rid in ids:
            errs.append(f"{rid}: id đã có")
        if it["tet_key"] in t0117:
            errs.append(f"{rid}: tet_key trùng lô 0117 ({it['tet_key']})")
        if not (WIN0.isoformat() <= it["day"] <= WIN1.isoformat()):
            errs.append(f"{rid}: ngày mong muốn ngoài cửa sổ {it['day']}")
        if not it.get("hold"):
            errs.append(f"{rid}: thiếu hold (lô chờ Lead thay khung)")
        enforce_lane("fs", it["lane"])
        if len(it["title"]) > 56:
            errs.append(f"{rid}: tiêu đề dài {len(it['title'])}")
        dups = [(k, t) for k, t in nv.duplicates("fs", it["title"]) if BATCH not in k]
        if dups:
            msgs.append(f"CB gần đề cũ {rid} '{it['title']}' ~ {dups[0][0]} '{dups[0][1]}'")
        for p in titles:
            if nv.similar(it["title"], p, generic) and it["tet_key"] not in ("tuoi_mu", "gio_xuat_hanh_theo_tuoi"):
                msgs.append(f"CB tiêu đề gần nhau trong lô: '{it['title']}' ~ '{p}'")
        titles.append(it["title"])
        blob = " ".join(it["script"] + [it["title"]]).lower()
        for b in BAN:
            if b in blob:
                errs.append(f"{rid}: cụm cấm '{b}'")
        for n, line in enumerate(it["script"]):
            chis = [c for c in K.CHI if c in line.replace(",", " ").replace(".", " ").replace("?", " ").split()]
            if len(chis) > 3:
                errs.append(f"{rid} câu {n + 1}: {len(chis)} tên chi")
            if comma_ending(line):
                errs.append(f"{rid} câu {n + 1}: kết bằng phẩy")
            if any(ch.isdigit() for ch in line):
                errs.append(f"{rid} câu {n + 1}: lời đọc còn chữ số (TTS) '{line}'")
        if markup_leaks(it["script"]):
            errs.append(f"{rid}: markup lọt vào lời")
        if len(it["script"]) != len(it["display_script"]) or len(it["script"]) != 2:
            errs.append(f"{rid}: phải đúng 2 câu, script/display_script khớp")
        assert it["audio_profile"] == "short_win_9_18" and it["duration_band"] == [10, 16], rid
        if not it["script"][1].startswith("Dừng hình, tìm"):
            errs.append(f"{rid}: câu 2 không theo khuôn")
    for i in range(len(plan) - 2):
        a, b, c = plan[i:i + 3]
        if a["style"] == b["style"] == c["style"] and a["theme"] == b["theme"] == c["theme"]:
            errs.append(f"3 bài liền cùng style+theme {a['id']} {b['id']} {c['id']}")
    if errs:
        raise SystemExit("LINT LỖI:\n" + "\n".join(errs))
    msgs.append(f"LINT: PASS {len(plan)} bài, {len({p['style'] for p in plan})} khuôn hình, "
                f"{len({p['theme'] for p in plan})} nền, ngày mong muốn {plan[0]['day']} → {plan[-1]['day']}")
    return msgs


def write_packaging(plan: list[dict]) -> None:
    PKG.mkdir(parents=True, exist_ok=True)
    for it in plan:
        insight = f"{it['title']}. Bảng tra cứu phong thủy theo truyền thống, để tham khảo."
        if it.get("pkg_note"):
            insight += " " + it["pkg_note"]
        pkg = {
            "insight": insight,
            "hashtags": ["#Shorts", "#phongthuy", "#tet2027", "#dinhmui2027"],
            "tags": ["phong thuy", "tet 2027", "dinh mui 2027", "lich tet 2027", "xuat hanh dau nam", "tuoi mu 2027"],
            "tags_vi": ["phong thủy", "Tết 2027", "Đinh Mùi 2027", "lịch Tết 2027", "xuất hành đầu năm", "tuổi mụ 2027"],
            "cta": "Bạn sinh năm nào? Dừng hình tra cứu và để lại bình luận nhé.",
            "format_test": it["format_test"],
            "audio_profile": it["audio_profile"],
            "duration_band": it["duration_band"],
            "device": it["style"],
            "theme": it["theme"],
            "tet_key": it["tet_key"],
            "desired_day": it["desired_day"],
            "day": it["day"],
            "slot": it["slot"],
            "replaces": it["replaces"],
            "hold": it["hold"],
        }
        f = PKG / f"{it['id']}.json"
        if f.exists():  # Lead đã điền khung / nhả hold thì giữ
            old = json.loads(f.read_text(encoding="utf-8"))
            if "hold" not in old:  # Lead đã nhả thì giữ
                pkg.pop("hold", None)
        f.write_text(json.dumps(pkg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def make_sheet(plan: list[dict]) -> Path | None:
    """Tờ khung: khung 0 + khung cuối mỗi bài, rộng 168 px (cỡ xem trên điện thoại / lưới gợi ý)."""
    tw, th, lab = 168, 299, 34
    cells = []
    for it in plan:
        for kind in ("0", "last"):
            p = RENDER_DIR / f"frame_{kind}_1080_{it['id']}.png"
            if p.exists():
                cells.append((it["id"].replace("fs_tet_som_", "") + (" dau" if kind == "0" else " cuoi"), p))
    if not cells:
        return None
    cols = 10
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + lab)), "white")
    d = ImageDraw.Draw(sheet)
    for i, (name, p) in enumerate(cells):
        im = Image.open(p).convert("RGB").resize((tw, th), Image.LANCZOS)
        x, y = (i % cols) * tw, (i // cols) * (th + lab)
        sheet.paste(im, (x, y))
        d.text((x + 4, y + th + 8), name, fill="black")
    sheet.save(SHEET)
    return SHEET


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--sheet", action="store_true")
    a = ap.parse_args()
    for ln in code_proof():
        print("CODE:", ln)
    plan = build_all()
    T.keep_hold(plan, PLAN_FILE)
    for ln in lint(plan):
        print(ln)
    PLAN_FILE.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    write_packaging(plan)
    T.ledger_bgm(plan)
    print(f"plan -> {PLAN_FILE} ({len(plan)} bài); packaging -> {PKG}")
    for it in plan:
        print(f"  {it['id']:15s} muốn {it['day']} {it['style']:10s} {it['theme']:6s} {it['tet_key']:24s} | {it['title']}")
        for s in it["script"]:
            print(f"        > {s}")
    if a.sheet:
        print("tờ khung:", make_sheet(plan))
    if a.plan_only or not (a.render or a.only):
        return 0
    want = set(filter(None, a.only.split(",")))
    failed: list[str] = []
    for it in plan:
        if want and it["id"] not in want:
            continue
        free = shutil.disk_usage("/").free / 1e9
        if free < 3:
            raise SystemExit(f"DỪNG: đĩa còn {free:.1f} GB < 3 GB")
        for attempt in (1, 2):  # máy quá tải thì hf_qa có thể hết giờ: thử lại 1 lần, vẫn lỗi thì bỏ qua bài, chạy tiếp
            try:
                B.render_one(it)
                break
            except (AssertionError, subprocess.TimeoutExpired) as e:
                print(f"[{it['id']}] LỖI lượt {attempt}: {str(e)[:300]}", flush=True)
        else:
            failed.append(it["id"])
            continue
        T.normalize_loudness(it)
        T.publish_to_out(it)
    print("tờ khung:", make_sheet(plan))
    if failed:
        print("CHƯA RENDER ĐƯỢC:", ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

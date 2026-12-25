"""FS Short "Tết sớm" lô 2: 18 bài tra cứu 10–16 s thay đúng 18 Short FS thua còn đang hẹn (PO duyệt 20/12/2026).

Cùng khuôn với lô 1 (build_fs_tet_som.py): câu 1 = năm + chìa khoá + vấn đề, câu 2 = "Dừng hình, tìm ... rồi lưu lại nhé",
bảng tự dò, khung cuối đứng; cùng HTML builder tet_table (khuôn tet_calendar), yeartable (tuoi/A), chirows (dauto 1218),
cùng render_one / QA / chuẩn hoá độ to / chép out.

Đề: Tết (còn bao nhiêu ngày, gia chủ tự xông đất, Hỷ thần + Tài thần mùng 1–5, dọn nhà tháng Chạp, lễ chùa cuối tuần
tháng Giêng, hoá vàng) + đầu to theo thập niên (sao hạn 1940s/1950s/2000s nam + nữ, làm nhà 5x/6x/7x, tuổi mụ
1940s/2010s/2020s). Không trùng lô 1, tet_0117, dot6, dot7. Không Thái Tuế / Tam Tai / Kim Lâu (làm nhà chỉ đưa kết
quả đủ tuổi / mượn tuổi, không nêu tên phép trong lời và tiêu đề). Bỏ: màu 2027 (trùng d6_1229_2 + c7_0108 + 5 bài
tet_0117), tuổi xông nhiều nhà (trùng d7_0116_15), mùng 1–3 thứ mấy (trùng fs_tet_som_01), lịch nghỉ Tết (chưa có văn bản).

Mọi ngày, thứ, can chi, hoàng/hắc, trực, kỵ sinh bằng `fs_calendar` (amlich, canchi, hoangdao_daily, saohan, tuvi_year)
có assert; không vnlunar. Mùng 1 = 06/02/2027.

KHUNG GIỜ: mỗi bài gắn đúng một khung UTC của bài thua (SLOTS). Mọi bài `hold: true` ở plan + packaging; Lead gỡ bài
thua rồi nhả hold.

    .venv/bin/python builders/short/build_fs_tet_som2.py --plan-only
    .venv/bin/python builders/short/build_fs_tet_som2.py --render [--only id,id]
    .venv/bin/python builders/short/build_fs_tet_som2.py --sheet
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
import build_fs_tet_som as S  # noqa: E402  (nạp T, B, tet_table, HY_THAN)

from PIL import Image, ImageDraw  # noqa: E402

from fs_calendar import saohan as SH  # noqa: E402
from fs_calendar import tuvi_year as TY  # noqa: E402

T, B, A, K = S.T, S.B, S.A, S.K
ROOT, FS, OUT, PKG = T.ROOT, T.FS, T.OUT, T.PKG
PLAN_FILE = FS / "plan_fs_tet_som2.json"
BATCH = "fs_tet_som2"
RENDER_DIR = T.GROK / "render_fs_tet_som2"
RENDER_DIR.mkdir(parents=True, exist_ok=True)
SHEET = FS / "sheet_fs_tet_som2_168.png"
B.RENDER_DIR = B.ROOT_RENDER_DIR = RENDER_DIR
B.PLAN_FILE, B.BATCH = PLAN_FILE, BATCH
T.RENDER_DIR, T.BATCH, T.PLAN_FILE = RENDER_DIR, BATCH, PLAN_FILE

D = dt.date
TET = T.TET
CTA2 = T.CTA2
fact, dd, so = T.fact, T.dd, T.so
WIN0, WIN1 = D(2026, 12, 22), D(2027, 1, 4)

# Khung (UTC) = bài thua đang giữ khung đó (Lead 20/12). 37FFjpDnDQw (Kim Lâu 1957, 04/01 04:00Z) GIỮ, không thay.
SLOTS = {
    "fs_tet_som2_01": ("2026-12-22", "08:00", "Hzd4c8Bq5Ao"),
    "fs_tet_som2_02": ("2026-12-22", "15:00", "hiE9V1T3g6I"),
    "fs_tet_som2_03": ("2026-12-23", "14:00", "zc3AJ-rTgcQ"),
    "fs_tet_som2_04": ("2026-12-24", "08:00", "XKokRRJcx1s"),
    "fs_tet_som2_05": ("2026-12-25", "04:00", "coiC9R5K6Kk"),
    "fs_tet_som2_06": ("2026-12-25", "08:00", "ZM-CV-AsHow"),
    "fs_tet_som2_07": ("2026-12-25", "15:00", "iecepIm-vOc"),
    "fs_tet_som2_08": ("2026-12-26", "14:00", "rT9_YoWcjHE"),
    "fs_tet_som2_09": ("2026-12-27", "14:00", "w9OKpG-Urlg"),
    "fs_tet_som2_10": ("2026-12-28", "14:00", "NzyfMkxvJoI"),
    "fs_tet_som2_11": ("2026-12-29", "04:00", "PM_9ohRj8KI"),
    "fs_tet_som2_12": ("2026-12-31", "14:00", "GsXuHpIBrL8"),
    "fs_tet_som2_13": ("2027-01-02", "14:00", "hAmR18AXBr0"),
    "fs_tet_som2_14": ("2027-01-02", "15:00", "vpcodJm-1zY"),
    "fs_tet_som2_15": ("2027-01-03", "04:00", "08DS_xUxExQ"),
    "fs_tet_som2_16": ("2027-01-03", "14:00", "vcZKfxFq_Mo"),
    "fs_tet_som2_17": ("2027-01-04", "14:00", "GIoFb_ygetM"),
    "fs_tet_som2_18": ("2027-01-04", "15:00", "pANv0ezm7WY"),
}
assert len(SLOTS) == 18 and len({(d, s) for d, s, _ in SLOTS.values()}) == 18
assert "37FFjpDnDQw" not in {v for _d, _s, v in SLOTS.values()}

# Tài thần theo can ngày (bảng Ngọc Hạp thông dụng). Đối chiếu lịch quantrimang 20/12/2026 cho ngày Bính Thìn 6/2
# (Đông), Mậu Ngọ 8/2 (Bắc), Kỷ Mùi 9/2 (Nam), Canh Thân 10/2 (Tây Nam); Giáp Thân (Đông Nam).
TAI_THAN = {"Giáp": "Đông Nam", "Ất": "Đông Nam", "Bính": "Chính Đông", "Đinh": "Chính Đông", "Mậu": "Chính Bắc",
            "Kỷ": "Chính Nam", "Canh": "Tây Nam", "Tân": "Tây Nam", "Nhâm": "Chính Tây", "Quý": "Tây Bắc"}
HY_THAN = S.HY_THAN


def code_proof() -> list[str]:
    L = S.code_proof()
    assert fact(TET)["can_chi_ngay"] == "Bính Thìn" and fact(TET)["dow_vi"] == "Thứ Bảy"
    L.append("mùng 1 = Thứ Bảy 6/2/2027, Bính Thìn")
    return L


# ------------------------------------------------------------------ quan hệ chi (cùng logic build_fs_dauto_1218.rels)
def rels(a: str, b: str) -> set[str]:
    if a == b:
        return {"năm tuổi"}
    pair = lambda tb: any({a, b} == set(p) for p in tb)  # noqa: E731
    out = set()
    if any(a in g and b in g for g in K.TAM_HOP):
        out.add("tam hợp")
    if pair(K.LUC_HOP):
        out.add("lục hợp")
    if pair(K.LUC_XUNG):
        out.add("xung")
    if pair(K.LUC_HAI):
        out.add("hại")
    if any(a in g and b in g for g in K.TAM_HINH) or pair(K.TU_HINH_PAIRS):
        out.add("hình")
    if pair(K.LUC_PHA):
        out.add("phá")
    return out


# ------------------------------------------------------------------ HTML
def build_chirows(t: dict, dur: float, segs: list[dict]) -> str:
    """Chép từ build_fs_dauto_1218.build_chirows (không import module đó vì nó ghi đè biến của B)."""
    def blk(lab, cls, items):
        rows = "".join(
            f'<div class="cr"><div class="cn">{c}</div><div class="cx"><div class="cw2">{why}</div>'
            f'<div class="cy">{" · ".join(str(y) for y in ys)}</div></div></div>' for c, why, ys in items)
        return f'<div class="cb {cls}"><div class="cbl">{lab}</div>{rows}</div>'
    css = """
    #crs { position: absolute; left: 50px; top: 350px; width: 980px; display: flex; flex-direction: column; gap: 20px; z-index: 5; }
    .cb { border-radius: 26px; padding: 14px 22px; border: 3px solid #86efac; background: rgba(8,24,16,.6); }
    .cb.bad { border-color: #fca5a5; background: rgba(60,8,6,.6); }
    .cbl { font-size: 34px; font-weight: 900; letter-spacing: .06em; color: #86efac; margin-bottom: 6px; }
    .cb.bad .cbl { color: #fca5a5; }
    .cr { display: grid; grid-template-columns: 215px 1fr; align-items: center; gap: 14px; padding: 8px 0; }
    .cn { font-size: 72px; font-weight: 900; color: #fff7e3; text-align: center; line-height: 1; }
    .cw2 { font-size: 28px; font-weight: 800; color: #fde68a; }
    .cy { font-size: 42px; font-weight: 900; color: #ffffff; margin-top: 2px; }
    """
    ca, cb_ = ("bad", "") if t.get("bad_first") else ("", "bad")
    body = f'<div id="crs">{blk(t["lab_a"], ca, t["rows_a"])}{blk(t["lab_b"], cb_, t["rows_b"])}</div>'
    return B._shell(t, dur, segs, css, body)


def build_tet_table2(t: dict, dur: float, segs: list[dict]) -> str:
    """tet_table của lô 1 + tô hàng xấu (viền đỏ) và chữ xanh/đỏ trong ô."""
    html = S.build_tet_table(t, dur, segs)
    css = ".ok { color: #86efac; } .bad { color: #fca5a5; }\n"
    css += "".join(f".tr:nth-child({i + 1}) {{ border-color: #fca5a5; background: rgba(110,10,6,.55); }}"
                   for i in t.get("bad_rows", []))
    assert "</style>" in html
    return html.replace("</style>", css + "\n</style>", 1)


B.HTML_BUILDERS["chirows"] = build_chirows
B.HTML_BUILDERS["tet_table2"] = build_tet_table2


# ------------------------------------------------------------------ dựng bài
_ITEMS: list[dict] = []


def base(rid, style, theme, lane, **kw):
    day, slot, old = SLOTS[rid]
    item = B._base(rid, day, slot, style, theme, lane, len(_ITEMS) + 7, **kw)
    item["format_test"] = kw.get("format_test", "khuon1")
    item.setdefault("subfoot_text", T.SUB_NGAY)
    item["batch_id"] = BATCH
    item["hold"] = True
    item["desired_day"] = day
    item["replaces"] = old
    item["hypothesis"] = kw.get("hypothesis", "tet_som2_replace_loser")
    item["tet_key"] = kw.get("tet_key", "")
    _ITEMS.append(item)
    return item


def mark(s: str, good: bool | None) -> str:
    return s if good is None else f'<span class="{"ok" if good else "bad"}">{s}</span>'


def decade_say(lo: int, hi: int) -> tuple[str, str]:
    """(lời đọc, chữ hiện) cho khoảng năm sinh."""
    if lo < 2000:
        assert lo % 10 == 0 and hi == lo + 9
        return f"những năm {so(lo % 100)}", f"{lo}–{hi}"
    a = "hai nghìn" if lo == 2000 else f"hai nghìn {so(lo % 100)}"
    b = f"hai nghìn lẻ {so(hi % 100)}" if hi < 2010 else f"hai nghìn {so(hi % 100)}"
    return f"từ {a} đến {b}", f"{lo}–{hi}"


def sao_item(rid, lo, hi, nam, theme):
    rows, bad, nhom = [], [], {}
    for i, y in enumerate(range(lo, hi + 1)):
        s, h = SH.sao(y, nam), SH.han(y, nam)
        assert s == TY.year_row(y, 2027)["sao_nam" if nam else "sao_nu"] and h
        g = {"cát": True, "hung": False}.get(SH.NHOM[s])
        if g is False:
            bad.append(i)
        nhom.setdefault(SH.NHOM[s], []).append(y)
        rows.append([str(y), " ".join(K.can_chi(y)), mark(s, g), h])
    gioi = "nam" if nam else "nữ"
    spoken, shown = decade_say(lo, hi)
    q = f"Năm Đinh Mùi, {gioi} mạng sinh {spoken} gặp sao gì?"
    qd = f"Năm Đinh Mùi, {gioi} mạng sinh {shown} gặp sao gì?"
    note = "; ".join(f"{y} {SH.sao(y, nam)} – hạn {SH.han(y, nam)}" for y in range(lo, hi + 1))
    return base(rid, "tet_table2", theme, "nam_sinh_menh", tet_key=f"sao_han_{'nam' if nam else 'nu'}_{lo}",
                kicker="SAO HẠN 2027 · XANH: SAO TỐT · ĐỎ: SAO XẤU",
                title=f"Sao hạn 2027 {gioi} mạng sinh {shown}",
                title_main=f"{gioi.upper()} MẠNG {shown}", title_gold="GẶP SAO GÌ, HẠN GÌ",
                cols=[("NĂM SINH", 180), ("CAN CHI", 250), ("SAO", 250), ("HẠN", 280)], table=rows,
                bad_rows=bad, row_h=86, row_gap=8, cell_fs=34, table_top=400, subfoot_text=T.SUB_NAM,
                pkg_note=f"Sao hạn {gioi} mạng năm Đinh Mùi 2027 (theo tuổi mụ): {note}.",
                facts={str(y): [SH.sao(y, nam), SH.han(y, nam)] for y in range(lo, hi + 1)},
                script=[q, CTA2.format(x="năm sinh của bạn")], display_script=[qd, CTA2.format(x="năm sinh của bạn")])


def tuoi_mu_item(rid, lo, hi, theme):
    table = []
    for y in range(lo, hi + 1):
        mu = 2027 - y + 1
        assert mu == SH.tuoi(y) == TY.tuoi(y, 2027)
        table.append([str(y), " ".join(K.can_chi(y)), f"{mu} tuổi"])
    spoken, shown = decade_say(lo, hi)
    q = f"Tết Đinh Mùi, người sinh {spoken} bao nhiêu tuổi mụ?"
    shown_q = f"Tết Đinh Mùi, người sinh {shown} bao nhiêu tuổi mụ?"
    n = len(table)
    return base(rid, "tet_table", theme, "nam_sinh_menh", tet_key=f"tuoi_mu_{lo}",
                kicker="TUỔI MỤ TẾT ĐINH MÙI 2027", title=f"Tuổi mụ Tết 2027: người sinh {shown}",
                title_main=f"NGƯỜI SINH {shown}", title_gold="TUỔI MỤ TẾT 2027",
                cols=[("NĂM SINH", 300), ("CAN CHI", 360), ("TUỔI MỤ 2027", 300)], table=table,
                row_h=78 if n > 8 else 96, row_gap=8 if n > 8 else 12, cell_fs=40, table_top=400, subfoot_text=T.SUB_NAM,
                pkg_note="Tuổi mụ = 2027 trừ năm sinh cộng 1 (tính từ Tết Đinh Mùi 6/2/2027).",
                script=[q, CTA2.format(x="năm sinh của bạn")], display_script=[shown_q, CTA2.format(x="năm sinh của bạn")])


def lam_nha_item(rid, lo, theme):
    ok, muon = [], []
    for y in range(lo, lo + 10):
        r = TY.year_row(y, 2027)
        (muon if (r["tam_tai"] or r["kim_lau"] or r["hoang_oc_xau"]) else ok).append(y)
    assert ok and muon
    ho = sorted({TY.year_row(y, 2027)["hoang_oc"] for y in ok}, key=TY.HOANG_OC.index)
    spoken, shown = decade_say(lo, lo + 9)
    q = f"Năm Đinh Mùi, người sinh {spoken} làm nhà được không?"
    qd = f"Năm Đinh Mùi, người sinh {shown} làm nhà được không?"
    x = f"{lo % 100 // 10}X"
    return base(rid, "yeartable", theme, "nam_sinh_menh", tet_key=f"lam_nha_{lo}",
                chip=f"LÀM NHÀ 2027 · TUỔI {x}", title=f"Làm nhà 2027: tuổi {x.lower()} năm nào đủ tuổi?",
                title_html=f'<span class="l s">LÀM NHÀ ĐINH MÙI 2027</span><span class="l gold">TUỔI {x} NĂM NÀO ĐỦ TUỔI</span>',
                rows=[("ĐỦ TUỔI", " · ".join(h.upper() for h in ho), ok), ("MƯỢN TUỔI", "NHỜ NGƯỜI HỢP TUỔI ĐỨNG", muon)],
                subfoot_text=T.SUB_NAM, nam_sinh=ok + muon,
                pkg_note=(f"Người sinh {shown} đủ tuổi làm nhà năm 2027: {', '.join(map(str, ok))} (tuổi mụ "
                          f"{', '.join(str(TY.tuoi(y, 2027)) for y in ok)}, cung Hoang Ốc {', '.join(TY.year_row(y, 2027)['hoang_oc'] for y in ok)}). "
                          f"Các năm còn lại phạm một trong ba phép xét tuổi làm nhà nên mượn tuổi."),
                facts={str(y): {k: TY.year_row(y, 2027)[k] for k in ("tuoi", "tam_tai", "kim_lau", "hoang_oc")} for y in range(lo, lo + 10)},
                script=[q, CTA2.format(x="năm sinh của bạn")], display_script=[qd, CTA2.format(x="năm sinh của bạn")])


def hh(f: dict) -> str:
    """hoàng/hắc + kỵ, có màu."""
    if f["is_hoang"] and not f["dan"]:
        return mark("Hoàng đạo", True)
    if f["is_hoang"]:
        return mark(f"Kỵ {f['dan'][0]}", False)
    return mark("Hắc đạo", False)


def build_all() -> list[dict]:
    _ITEMS.clear()
    # 01, 05, 09, 10, 14, 16 sao hạn theo thập niên
    sao_item("fs_tet_som2_01", 2000, 2009, True, "navy")
    sao_item("fs_tet_som2_05", 2000, 2009, False, "jade")
    sao_item("fs_tet_som2_09", 1950, 1959, True, "jade")
    sao_item("fs_tet_som2_10", 1950, 1959, False, "amber")
    sao_item("fs_tet_som2_14", 1940, 1949, True, "navy")
    sao_item("fs_tet_som2_16", 1940, 1949, False, "amber")
    # 02 gia chủ tự xông đất
    y27 = K.CHI[(2027 - 4) % 12]
    assert y27 == "Mùi"
    hop = [c for c in K.CHI if c != y27 and rels(c, y27) & {"tam hợp", "lục hợp"} and not rels(c, y27) & {"xung", "hại", "hình", "phá"}]
    nho = [c for c in K.CHI if c != y27 and rels(c, y27) & {"xung", "hại", "hình"}]
    assert hop == ["Mão", "Ngọ", "Hợi"] and nho == ["Tý", "Sửu", "Tuất"], (hop, nho)
    why = {"Hợi": "tam hợp Hợi Mão Mùi", "Mão": "tam hợp Hợi Mão Mùi", "Ngọ": "lục hợp Ngọ Mùi",
           "Sửu": "xung, hình với Mùi", "Tuất": "hình, phá với Mùi", "Tý": "hại với Mùi"}
    for c, w in why.items():
        assert all(r in rels(c, y27) for r in ("tam hợp", "lục hợp", "xung", "hình", "phá", "hại") if r in w), c
    ys = {c: [y for y in range(1966, 2007) if K.can_chi(y)[1] == c] for c in hop + nho}
    q = "Tết Đinh Mùi, gia chủ tuổi nào không nên tự xông đất nhà mình?"
    base("fs_tet_som2_02", "chirows", "jade", "tuoi", tet_key="gia_chu_tu_xong_dat",
         kicker="XÔNG ĐẤT TẾT ĐINH MÙI 2027", title="Tết 2027: gia chủ tuổi nào tự xông đất được?",
         title_main="GIA CHỦ TỰ XÔNG ĐẤT", title_gold="TUỔI NÀO ĐƯỢC TỰ XÔNG",
         lab_a="NÊN NHỜ NGƯỜI XÔNG", lab_b="TỰ XÔNG ĐẤT ĐƯỢC", bad_first=True,
         rows_a=[(c, why[c], ys[c]) for c in ["Sửu", "Tuất", "Tý"]],
         rows_b=[(c, why[c], ys[c]) for c in ["Hợi", "Mão", "Ngọ"]],
         subfoot_text="DỪNG HÌNH TÌM TUỔI GIA CHỦ",
         pkg_note=("Gia chủ tuổi Sửu (xung, hình), Tuất (hình, phá), Tý (hại) với năm Mùi nên nhờ người hợp tuổi xông đất; "
                   "gia chủ tuổi Hợi, Mão (tam hợp) và Ngọ (lục hợp) tự xông đất nhà mình được. Năm sinh 1966–2006."),
         facts={c: [sorted(rels(c, y27)), ys[c]] for c in hop + nho},
         script=[q, CTA2.format(x="tuổi gia chủ")], display_script=[q, CTA2.format(x="tuổi gia chủ")])
    # 03 Tết còn bao nhiêu ngày (tính từ ngày đăng, giờ VN)
    d0 = D(2026, 12, 23)
    assert SLOTS["fs_tet_som2_03"][0] == d0.isoformat() and int(SLOTS["fs_tet_som2_03"][1][:2]) + 7 < 24
    moc = [("TẾT DƯƠNG", D(2027, 1, 1), "1/1/2027"), ("ÔNG TÁO", T.TAO, "23 Chạp"), ("GIAO THỪA", D(2027, 2, 5), "29 Chạp"),
           ("MÙNG 1 TẾT", TET, "Đinh Mùi")]
    assert fact(T.TAO)["ld"] == 23 and fact(D(2027, 2, 5))["ld"] == 29
    table = [[m, (dd(d), fact(d)["dow_vi"].upper()), (f"{(d - d0).days} ngày", am)] for m, d, am in moc]
    assert [(d - d0).days for _m, d, _a in moc] == [9, 38, 44, 45]
    q = "Tết Đinh Mùi còn bao nhiêu ngày nữa?"
    base("fs_tet_som2_03", "tet_table", "red", "lich", tet_key="tet_con_bao_nhieu_ngay",
         kicker="ĐẾM NGƯỢC TẾT ĐINH MÙI 2027", title="Tết 2027 còn bao nhiêu ngày? Tính từ 23/12",
         title_main="TÍNH TỪ 23/12/2026", title_gold="TẾT CÒN 45 NGÀY",
         cols=[("MỐC", 270), ("DƯƠNG LỊCH", 330), ("CÒN", 360)], table=table, hl_rows=[3],
         row_h=140, row_gap=14, cell_fs=40, subfoot_text="DỪNG HÌNH TÌM MỐC CỦA BẠN",
         pkg_note="Tính từ 23/12/2026: Tết Dương 1/1/2027 (Thứ Sáu) còn 9 ngày; ông Công ông Táo 23 Chạp 30/1 (Thứ Bảy) còn 38 ngày; "
                  "giao thừa 29 Chạp 5/2 (Thứ Sáu) còn 44 ngày; mùng 1 Tết Đinh Mùi 6/2/2027 (Thứ Bảy) còn 45 ngày.",
         script=[q, CTA2.format(x="mốc của bạn")], display_script=[q, CTA2.format(x="mốc của bạn")])
    # 04, 08, 13 làm nhà
    lam_nha_item("fs_tet_som2_04", 1970, "navy")
    lam_nha_item("fs_tet_som2_08", 1960, "red")
    lam_nha_item("fs_tet_som2_13", 1950, "jade")
    # 06 dọn nhà tháng Chạp: ngày hoàng đạo không kỵ 8/1 → 5/2
    days = T.hoang_clean(D(2027, 1, 8), D(2027, 2, 5))
    assert fact(D(2027, 1, 8))["am_str"] == "1/12" and fact(D(2027, 2, 5))["am_str"] == "29/12"
    assert days == [D(2027, 1, 8), D(2027, 1, 11), D(2027, 1, 17), D(2027, 1, 19), D(2027, 1, 23), D(2027, 1, 24),
                    D(2027, 1, 31), D(2027, 2, 1), D(2027, 2, 4), D(2027, 2, 5)], days
    wd = {"Thứ Hai": "T2", "Thứ Ba": "T3", "Thứ Tư": "T4", "Thứ Năm": "T5", "Thứ Sáu": "T6", "Thứ Bảy": "T7", "Chủ Nhật": "CN"}
    table = [[dd(d), wd[fact(d)["dow_vi"]], f"{fact(d)['ld']} Chạp", f"Trực {fact(d)['truc']}"] for d in days]
    q = "Dọn nhà đón Tết Đinh Mùi, tháng Chạp ngày nào đẹp?"
    base("fs_tet_som2_06", "tet_table", "amber", "lich", tet_key="don_nha_thang_chap",
         kicker="THÁNG CHẠP · HOÀNG ĐẠO · KHÔNG KỴ", title="Dọn nhà đón Tết 2027: 10 ngày đẹp tháng Chạp",
         title_main="DỌN NHÀ ĐÓN TẾT", title_gold="10 NGÀY ĐẸP THÁNG CHẠP",
         cols=[("DƯƠNG", 220), ("THỨ", 160), ("ÂM LỊCH", 280), ("TRỰC", 300)], table=table,
         row_h=78, row_gap=8, cell_fs=38, table_top=400, subfoot_text=T.SUB_NGAY,
         pkg_note="Tháng Chạp Bính Ngọ (8/1–5/2/2027), ngày hoàng đạo không phạm Tam Nương, Nguyệt kỵ, Dương Công: "
                  + ", ".join(f"{dd(d)} ({fact(d)['ld']} Chạp, {fact(d)['dow_vi']})" for d in days) + ".",
         script=[q, CTA2.format(x="ngày")], display_script=[q, CTA2.format(x="ngày")])
    # 07, 11, 18 tuổi mụ
    tuoi_mu_item("fs_tet_som2_07", 2010, 2019, "navy")
    tuoi_mu_item("fs_tet_som2_11", 1940, 1949, "red")
    tuoi_mu_item("fs_tet_som2_18", 2020, 2026, "navy")
    # 12 Hỷ thần + Tài thần mùng 1–5
    ds = [TET + dt.timedelta(n) for n in range(5)]
    cans = [fact(d)["can_ngay"] for d in ds]
    assert cans == ["Bính", "Đinh", "Mậu", "Kỷ", "Canh"], cans
    hy, tai = [HY_THAN[c] for c in cans], [TAI_THAN[c] for c in cans]
    assert hy[:3] == ["Tây Nam", "Chính Nam", "Đông Nam"]  # khớp fs_tet_som_08
    assert (tai[0], tai[2], tai[3], tai[4]) == ("Chính Đông", "Chính Bắc", "Chính Nam", "Tây Nam")
    table = [[f"MÙNG {fact(d)['ld']}", (dd(d), fact(d)["can_chi_ngay"]), h.upper(), t_.upper()] for d, h, t_ in zip(ds, hy, tai)]
    q = "Tết Đinh Mùi, mùng một đến mùng năm Tài thần ở hướng nào?"
    base("fs_tet_som2_12", "tet_table", "red", "lich", tet_key="huong_tai_than_mung1_5",
         kicker="XUẤT HÀNH ĐẦU NĂM 2027", title="Mùng 1–5 Tết 2027: Tài thần ở hướng nào?",
         title_main="MÙNG 1 → MÙNG 5", title_gold="HỶ THẦN · TÀI THẦN",
         cols=[("NGÀY", 190), ("DƯƠNG LỊCH", 250), ("HỶ THẦN", 260), ("TÀI THẦN", 260)], table=table,
         row_h=130, row_gap=12, cell_fs=36, subfoot_text=T.SUB_NGAY,
         pkg_note="Hướng theo can ngày (bảng Ngọc Hạp thông dụng): " + "; ".join(
             f"mùng {fact(d)['ld']} ({dd(d)}, ngày {fact(d)['can_chi_ngay']}) Hỷ thần {h}, Tài thần {t_}"
             for d, h, t_ in zip(ds, hy, tai)) + ".",
         script=[q, CTA2.format(x="ngày của bạn")],
         display_script=["Tết Đinh Mùi, mùng 1 đến mùng 5 Tài thần ở hướng nào?", CTA2.format(x="ngày của bạn")])
    # 15 lễ chùa: cuối tuần tháng Giêng
    we = [d for d in (TET + dt.timedelta(n) for n in range(23)) if d.weekday() >= 5]
    assert we[0] == TET and len(we) == 8 and fact(we[-1])["lm"] == 1, we
    good = [d for d in we if fact(d)["is_hoang"] and not fact(d)["dan"]]
    assert good == [D(2027, 2, 6), D(2027, 2, 7), D(2027, 2, 14), D(2027, 2, 21)], good
    table = [[dd(d), wd[fact(d)["dow_vi"]], f"{fact(d)['ld']} Giêng" if fact(d)["ld"] > 10 else f"Mùng {fact(d)['ld']}", hh(fact(d))]
             for d in we]
    q = "Đi lễ chùa đầu năm Đinh Mùi, cuối tuần nào đẹp?"
    base("fs_tet_som2_15", "tet_table2", "jade", "lich", tet_key="le_chua_cuoi_tuan_gieng",
         kicker="THÁNG GIÊNG ĐINH MÙI 2027", title=f"Lễ chùa đầu năm 2027: {len(good)} ngày cuối tuần đẹp",
         title_main="ĐI LỄ CHÙA ĐẦU NĂM", title_gold="CUỐI TUẦN NÀO ĐẸP",
         cols=[("DƯƠNG", 200), ("THỨ", 150), ("ÂM LỊCH", 280), ("NGÀY", 330)], table=table,
         bad_rows=[i for i, d in enumerate(we) if d not in good],
         row_h=96, row_gap=10, cell_fs=38, table_top=400, subfoot_text=T.SUB_NGAY,
         pkg_note="Thứ Bảy, Chủ Nhật tháng Giêng Đinh Mùi: " + "; ".join(
             f"{dd(d)} {fact(d)['dow_vi']} ({fact(d)['am_str']} âm, {fact(d)['can_chi_ngay']}, "
             f"{'hoàng đạo' if fact(d)['is_hoang'] else 'hắc đạo'}{', kỵ ' + ', '.join(fact(d)['dan']) if fact(d)['dan'] else ''})"
             for d in we) + ".",
         script=[q, CTA2.format(x="ngày")], display_script=[q, CTA2.format(x="ngày")])
    # 17 hoá vàng mùng 3–7
    hv = [TET + dt.timedelta(n) for n in range(2, 7)]
    assert [fact(d)["ld"] for d in hv] == [3, 4, 5, 6, 7]
    ok = [d for d in hv if fact(d)["is_hoang"] and not fact(d)["dan"]]
    assert ok == [D(2027, 2, 9)], ok
    table = [[f"MÙNG {fact(d)['ld']}", (dd(d), fact(d)["dow_vi"].upper()), fact(d)["can_chi_ngay"], hh(fact(d))] for d in hv]
    q = "Tết Đinh Mùi, hoá vàng mùng mấy thì đẹp?"
    base("fs_tet_som2_17", "tet_table2", "red", "lich", tet_key="hoa_vang_mung3_7",
         kicker="HOÁ VÀNG TẾT ĐINH MÙI 2027", title="Hoá vàng Tết 2027: mùng 4 là ngày đẹp nhất",
         title_main="HOÁ VÀNG MÙNG 3 → 7", title_gold="NGÀY NÀO ĐẸP",
         cols=[("NGÀY", 190), ("DƯƠNG LỊCH", 240), ("CAN CHI", 230), ("NGÀY", 300)], table=table,
         bad_rows=[i for i, d in enumerate(hv) if d not in ok], hl_rows=[1],
         row_h=130, row_gap=12, cell_fs=36, subfoot_text=T.SUB_NGAY,
         pkg_note="Mùng 3 đến mùng 7 Tết Đinh Mùi: " + "; ".join(
             f"mùng {fact(d)['ld']} ({dd(d)}, {fact(d)['can_chi_ngay']}, {'hoàng đạo' if fact(d)['is_hoang'] else 'hắc đạo'}"
             f"{', kỵ ' + ', '.join(fact(d)['dan']) if fact(d)['dan'] else ''})" for d in hv)
             + ". Chỉ mùng 4 (9/2) vừa hoàng đạo vừa không kỵ.",
         script=[q, CTA2.format(x="ngày")], display_script=[q, CTA2.format(x="ngày")])
    for it in _ITEMS:
        assert (it["day"], it["slot"], it["replaces"]) == SLOTS[it["id"]]
    assert len(_ITEMS) == 18 and {i["id"] for i in _ITEMS} == set(SLOTS)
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
    keys_other = set()
    for name in ("plan_fs_tet_0117.json", "plan_fs_tet_som.json"):
        keys_other |= {r.get("tet_key") for r in json.loads((FS / name).read_text(encoding="utf-8"))}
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
    titles, seen = [], set()
    for it in plan:
        rid = it["id"]
        if rid in uploaded or rid in ids:
            errs.append(f"{rid}: id đã có")
        if it["tet_key"] in keys_other:
            errs.append(f"{rid}: tet_key trùng lô 1 / 0117 ({it['tet_key']})")
        if (it["day"], it["slot"]) in seen:
            errs.append(f"{rid}: trùng khung trong lô")
        seen.add((it["day"], it["slot"]))
        if not (WIN0.isoformat() <= it["day"] <= WIN1.isoformat()):
            errs.append(f"{rid}: ngày ngoài cửa sổ {it['day']}")
        if it.get("hold") is not True:
            errs.append(f"{rid}: thiếu hold")
        if it["style"] in ("bars", "calendar", "list_build"):
            errs.append(f"{rid}: khuôn cấm {it['style']}")
        enforce_lane("fs", it["lane"])
        if len(it["title"]) > 56:
            errs.append(f"{rid}: tiêu đề dài {len(it['title'])}")
        dups = [(k, t) for k, t in nv.duplicates("fs", it["title"]) if BATCH not in k]
        if dups:
            msgs.append(f"CB gần đề cũ {rid} '{it['title']}' ~ {dups[0][0]} '{dups[0][1]}'")
        for p in titles:
            if nv.similar(it["title"], p, generic) and not it["tet_key"].startswith(("tuoi_mu", "sao_han", "lam_nha")):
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
                f"{len({p['theme'] for p in plan})} nền, {plan[0]['day']} → {plan[-1]['day']}")
    return msgs


def write_packaging(plan: list[dict]) -> None:
    PKG.mkdir(parents=True, exist_ok=True)
    for it in plan:
        insight = f"{it['title']}. Bảng tra cứu phong thủy theo truyền thống, để tham khảo."
        if it.get("pkg_note"):
            insight += " " + it["pkg_note"]
        k = it["tet_key"]
        extra = (["sao han 2027"] if k.startswith("sao_han") else ["lam nha 2027"] if k.startswith("lam_nha")
                 else ["tuoi mu 2027"] if k.startswith("tuoi_mu") else ["xong dat 2027"] if "xong" in k else ["lich tet 2027"])
        extra_vi = (["sao hạn 2027"] if k.startswith("sao_han") else ["làm nhà 2027"] if k.startswith("lam_nha")
                    else ["tuổi mụ 2027"] if k.startswith("tuoi_mu") else ["xông đất 2027"] if "xong" in k else ["lịch Tết 2027"])
        pkg = {
            "insight": insight,
            "hashtags": ["#Shorts", "#phongthuy", "#tet2027", "#dinhmui2027"],
            "tags": ["phong thuy", "tet 2027", "dinh mui 2027"] + extra,
            "tags_vi": ["phong thủy", "Tết 2027", "Đinh Mùi 2027"] + extra_vi,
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
            "hold": it.get("hold", True),
        }
        f = PKG / f"{it['id']}.json"
        if f.exists():
            old = json.loads(f.read_text(encoding="utf-8"))
            if "hold" not in old:  # Lead đã nhả thì giữ
                pkg.pop("hold", None)
        if "hold" not in it:
            pkg.pop("hold", None)
        f.write_text(json.dumps(pkg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def make_sheet(plan: list[dict]) -> Path | None:
    """Tờ khung: khung 0 + khung cuối mỗi bài, rộng 168 px."""
    tw, th, lab = 168, 299, 34
    cells = []
    for it in plan:
        for kind in ("0", "last"):
            p = RENDER_DIR / f"frame_{kind}_1080_{it['id']}.png"
            if p.exists():
                cells.append((it["id"].replace("fs_tet_som2_", "") + (" dau" if kind == "0" else " cuoi"), p))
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
        print(f"  {it['id']:15s} {it['day']} {it['slot']} {it['replaces']:12s} {it['style']:10s} {it['theme']:6s} | {it['title']}")
        for s in it["script"]:
            print(f"        > {s}")
    if a.sheet:
        print("tờ khung:", make_sheet(plan))
    if a.plan_only or not (a.render or a.only):
        return 0
    want = list(filter(None, a.only.split(",")))
    order = [it for w in want for it in plan if it["id"] == w] if want else plan
    failed: list[str] = []
    for it in order:
        free = shutil.disk_usage("/").free / 1e9
        if free < 3:
            raise SystemExit(f"DỪNG: đĩa còn {free:.1f} GB < 3 GB")
        for attempt in (1, 2):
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

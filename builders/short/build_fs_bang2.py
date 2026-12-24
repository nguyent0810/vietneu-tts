"""10 Short FS "bảng nhiều tuổi / lịch" lô 2 (23/12/2026), theo nghiên cứu output/cl_staging/ops/nghien_cuu_short_2312.

Khuôn bài thắng (một bảng, 2-3 câu, khung cuối đứng) nhưng bảng đọc được NGAY khung 0, nằm trong x 60-940 (tránh nút Shorts),
mỗi bài một nền + màu + cách chuyển động riêng. Mỗi bảng số liệu tính bằng HAI cách độc lập rồi assert bằng nhau:
  cách A = fs_calendar (amlich, canchi, hoangdao_daily, tuvi_year);
  cách B = hoangdao_indep_check (trăng mới + kinh độ Mặt Trời theo Meeus, vòng thần trực nhật) và công thức số học trên chi.
Dùng lại TTS + QA + render + trộn nhạc + chuẩn hoá độ to của build_fs_bang / build_fs_tet_0117; không sửa engine chung.

    .venv/bin/python builders/short/build_fs_bang2.py --html            # facts + plan + packaging + HTML xem thử
    .venv/bin/python builders/short/build_fs_bang2.py --render [--only id,id] [--force]
    .venv/bin/python builders/short/build_fs_bang2.py --verify          # đọc chữ trong HTML đã render, so với facts
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_fs_bang as G  # noqa: E402

from fs_calendar import hoangdao_indep_check as I  # noqa: E402

T, B, A, K, H, TY = G.T, G.B, G.A, G.K, G.H, G.TY
ROOT, FS, OUT, PKG, CHI = G.ROOT, G.FS, G.OUT, G.PKG, G.CHI
BATCH = "fs_bang2_1223"
PLAN_FILE = FS / f"plan_{BATCH}.json"
FACTS_FILE = FS / "research" / "fs_bang2_facts.json"
RENDER_DIR = T.GROK / "render_fs_bang2"
RENDER_DIR.mkdir(parents=True, exist_ok=True)
G.RENDER_DIR = B.RENDER_DIR = B.ROOT_RENDER_DIR = T.RENDER_DIR = RENDER_DIR
B.PLAN_FILE = T.PLAN_FILE = PLAN_FILE
B.BATCH = T.BATCH = BATCH
D = dt.date
LENH = ".venv/bin/python builders/short/build_fs_bang2.py --html"
HOURS = [f"{(2 * i - 1) % 24}–{(2 * i + 1) % 24}h" for i in range(12)]
BAD = ("xung", "hình", "hại", "phá")


# ================================================================== CÁCH B (không dùng fs_calendar)
def rels_b(a: str, b: str) -> list[str]:
    """Quan hệ hai chi bằng số học trên thứ tự chi (Tý = 0)."""
    i, j = I.CHI.index(a), I.CHI.index(b)
    if i == j:
        return []
    hinh = any({i, j} <= g for g in ({2, 5, 8}, {1, 7, 10}, {0, 3}))
    even, odd = (i, j) if i % 2 == 0 else (j, i)
    t = [("tam hợp", (i - j) % 4 == 0), ("lục hợp", (i + j) % 12 == 1), ("xung", (i - j) % 12 == 6), ("hình", hinh),
         ("hại", (i + j) % 12 == 7), ("phá", (i + j) % 2 == 1 and (even - 3) % 12 == odd)]
    return [n for n, ok in t if ok]


def tet_b(y: int) -> D:
    """Mùng 1 Tết = trăng mới cuối cùng không muộn hơn ngày Mặt Trời tới 330 độ (Vũ thuỷ), giờ VN."""
    d = D(y, 2, 10)
    while not (I.sun_lon(I.jdn(d) + .5 - 7 / 24 - 1e-6) >= 330):
        d += dt.timedelta(1)
    k0 = round((y - 2000) * 12.3685)
    return max(x for x in (I.vn_date(I.newmoon_jd(k)) for k in range(k0 - 3, k0 + 5)) if x <= d)


def day_b(d: D) -> dict:
    """Âm lịch, can chi, hoàng đạo theo tháng âm, ngày kiêng, giờ hoàng đạo."""
    j, (ld, lm) = I.jdn(d), I.lunar(d)
    chi = (j + 1) % 12
    kieng = [n for n, s in (("Tam Nương", I.TAM_NUONG), ("Nguyệt kỵ", I.NGUYET_KY), ("Dương Công", I.DUONG_CONG[lm])) if ld in s]
    # giờ hoàng đạo: cùng vòng thần, chi NGÀY đóng vai chi tháng (Thanh Long khởi như bảng tháng)
    gio = [h for h in range(12) if (h - I.TL_START[chi]) % 12 in I.HD]
    return {"am": f"{ld}/{lm}", "ngay": f"{I.CAN[(j + 9) % 10]} {I.CHI[chi]}", "hoang": (chi - I.TL_START[(lm + 1) % 12]) % 12 in I.HD,
            "kieng": kieng, "xung": I.CHI[(chi + 6) % 12], "gio": gio, "thu": ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"][j % 7]}


def day_a(d: D) -> dict:
    h = H.day_data(d)
    return {"am": h["am_str"], "ngay": h["can_chi_ngay"], "hoang": bool(h["is_hoang"]), "kieng": list(h["dan"]), "xung": h["xung_chi"],
            "gio": list(h["gio_indices"]), "thu": h["dow_vi"]}


def day(d: D) -> dict:
    a, b = day_a(d), day_b(d)
    assert a == b, (d, a, b)
    return {**a, "duong": d.isoformat()}


def span(a: D, b: D) -> list[D]:
    return [a + dt.timedelta(i) for i in range((b - a).days + 1)]


def dm(x) -> str:
    d = D.fromisoformat(x) if isinstance(x, str) else x
    return f"{d.day}/{d.month}"


def rels(a: str, b: str) -> list[str]:
    r = G.rels(a, b)
    assert r == rels_b(a, b), (a, b, r, rels_b(a, b))
    return r


def years(c: str, lo: int, hi: int) -> list[int]:
    return [y for y in range(lo, hi + 1) if K.can_chi(y)[1] == c]


# ================================================================== SỐ LIỆU
def compute() -> dict:
    F: dict = {"lenh": LENH, "cach_a": "fs_calendar: amlich, canchi, hoangdao_daily, tuvi_year (hoàng đạo theo THÁNG ÂM)",
               "cach_b": "fs_calendar/hoangdao_indep_check.py (Meeus, không import module nào của cách A) + công thức số học trên chi trong builder",
               "ket_qua": "mọi ô đều assert A == B khi chạy; lệch thì builder dừng"}
    # 1 dọn ban thờ
    sach = [day(d) for d in span(D(2027, 1, 23), D(2027, 2, 5))]
    ok = [x for x in sach if x["hoang"] and not x["kieng"]]
    pick = [x for x in ok if int(x["am"].split("/")[0]) <= 25]
    assert [dm(x["duong"]) for x in pick] == ["23/1", "24/1", "31/1", "1/2"]
    F["fs_bang2_01"] = {"cach_tinh": "Ngày hoàng đạo theo tháng âm, không Tam Nương/Nguyệt kỵ/Dương Công, từ 16 tới 25 tháng Chạp: đúng 4 ngày. "
                        "Giờ: giờ hoàng đạo ban ngày (5–19h).", "ngay": [{**x, "gio_ngay": [g for g in x["gio"] if 3 <= g <= 9]} for x in pick],
                        "ngoai_khoang": [dm(x["duong"]) for x in ok if x not in pick],
                        "ghi_chu": "28 và 29 Chạp (4/2, 5/2) cũng là hoàng đạo theo tháng âm nhưng ngoài khoảng 16–25 Chạp; tính theo tiết khí thì hai ngày này khác."}
    # 2 rằm 2027
    rows = []
    for m in range(1, 13):
        a1, a15 = (D(*reversed(A.lunar2solar(q, m, 2027, 0)[:3])) for q in (1, 15))
        assert I.lunar(a1) == (1, m) and I.lunar(a15) == (15, m)
        rows.append({"thang": m, "mung1": a1.isoformat(), "ram": a15.isoformat(), "thu": day(a15)["thu"]})
    F["fs_bang2_02"] = {"cach_tinh": "Mùng 1 và ngày 15 âm của 12 tháng năm Đinh Mùi (không nhuận), đổi sang dương lịch.", "ram": rows,
                        "cuoi_tuan": [r["thang"] for r in rows if r["thu"] in ("Thứ Bảy", "Chủ Nhật")]}
    # 3 hợp xung
    R = {c: {q: rels(c, q) for q in CHI} for c in CHI}
    tab = {c: {n: [q for q in CHI if n in R[c][q]] for n in ("tam hợp", "lục hợp", "xung", "hại")} for c in CHI}
    assert all(len(v["tam hợp"]) == 2 and all(len(v[n]) == 1 for n in ("lục hợp", "xung", "hại")) for v in tab.values())
    F["fs_bang2_03"] = {"cach_tinh": "Tam hợp: cách nhau 4 chi. Lục hợp: Tý–Sửu, Dần–Hợi, Mão–Tuất, Thìn–Dậu, Tỵ–Thân, Ngọ–Mùi. Lục xung: đối nhau 6 chi. "
                        "Lục hại: Tý–Mùi, Sửu–Ngọ, Dần–Tỵ, Mão–Thìn, Thân–Hợi, Dậu–Tuất. Chưa liệt kê hình, phá.", "bang": tab}
    # 4 sinh đầu năm 197x
    rows = []
    for y in range(1970, 1980):
        t = D(*reversed(A.lunar2solar(1, 1, y, 0)[:3]))
        assert t == tet_b(y), (y, t, tet_b(y))
        assert K.can_chi(y)[1] == I.CHI[(y - 4) % 12]
        rows.append({"nam": y, "tet": t.isoformat(), "truoc": K.can_chi(y - 1)[1], "tu": K.can_chi(y)[1]})
    F["fs_bang2_04"] = {"cach_tinh": "Mốc đổi tuổi = mùng 1 Tết từng năm (giờ VN). Sinh trước mốc thì thuộc chi năm trước.", "nam": rows}
    # 5 lịch 23–29 Chạp
    F["fs_bang2_05"] = {"cach_tinh": "Ngày âm, ngày dương, thứ; tháng Chạp Bính Ngọ có 29 ngày.", "ngay": [day(d) for d in span(D(2027, 1, 30), D(2027, 2, 5))]}
    assert [x["am"] for x in F["fs_bang2_05"]["ngay"]] == [f"{i}/12" for i in range(23, 30)] and day(D(2027, 2, 6))["am"] == "1/1"
    # 6 Tam Nương, Nguyệt kỵ tháng 1
    ds = [day(d) for d in span(D(2027, 1, 1), D(2027, 1, 31))]
    kk = [x for x in ds if set(x["kieng"]) & {"Tam Nương", "Nguyệt kỵ"}]
    assert len(kk) == 9 and all(len(x["kieng"]) == 1 for x in kk)
    F["fs_bang2_06"] = {"cach_tinh": "Tam Nương: mùng 3, 7, 13, 18, 22, 27 âm. Nguyệt kỵ: mùng 5, 14, 23 âm.", "ngay": kk,
                        "duong_cong": [dm(x["duong"]) for x in ds if "Dương Công" in x["kieng"]]}
    # 7 tự xông đất
    yr = {c: rels(c, "Mùi") for c in CHI}
    tu = [c for c in ("Hợi", "Mão", "Ngọ")]
    nho = [c for c in ("Sửu", "Tuất", "Tý")]
    assert set(tu) == {c for c in CHI if {"tam hợp", "lục hợp"} & set(yr[c])} and set(nho) == {c for c in CHI if c != "Mùi" and set(BAD) & set(yr[c])}
    mui = json.loads((G.RES / "fs_xongdat2027" / "tables.json").read_text(encoding="utf-8"))
    moi = {}
    for c in nho:  # người hợp gia chủ và không vướng năm Mùi; hợp cả năm thì đứng trước
        good = [q for q in CHI if {"tam hợp", "lục hợp"} & set(rels(c, q)) and not set(BAD) & set(yr[q])]
        moi[c] = sorted(good, key=lambda q: (not {"tam hợp", "lục hợp"} & set(yr[q]), CHI.index(q)))
    md = (G.RES / "fs_xongdat2027" / "tables.md").read_text(encoding="utf-8")
    long_row = {m[1].strip(): [x.strip() for x in m[0].strip().strip("|").split("|")] for m in re.finditer(r"^\| (\S+) \|.*\|$", md, re.M)}
    for c in tu + nho:
        r = long_row[c]
        assert r[4] == ("Được" if c in tu else "Không nên"), r
        if c in nho:
            assert moi[c] == [x.strip() for x in (r[1] + "," + r[2]).split(",") if x.strip() != "—"], (c, moi[c], r)
    F["fs_bang2_07"] = {"cach_tinh": "Tiêu chí tự xông: chi gia chủ tam hợp hoặc lục hợp với chi năm Mùi. Nên nhờ người: chi gia chủ xung, hình, hại hoặc phá "
                        "với Mùi. Người nên mời: hợp chi gia chủ và không vướng chi năm. Sáu tuổi còn lại không hợp không vướng (Mùi là năm tuổi): nên mời.",
                        "tu_xong": tu, "nho_nguoi": nho, "quan_he": yr, "moi": moi, "doi_chieu_long": "khớp bảng tóm tắt output/cl_staging/long/research/fs_xongdat2027/tables.md "
                        "(cột Tự xông?, Mời trước, Mời được)", "co_bang_long": sorted(mui)[:12]}
    # 8 Thái Tuế 2027 -> 2028
    tt = {y: {c: (["năm tuổi"] if c == K.can_chi(y)[1] else [r for r in rels(c, K.can_chi(y)[1])]) for c in CHI} for y in (2027, 2028)}
    pham = {y: [c for c in CHI if {"năm tuổi", *BAD} & set(tt[y][c])] for y in tt}
    assert set(pham[2027]) == set(json.loads(G.FACTS_FILE.read_text(encoding="utf-8"))["fs_bang_08"]["pham_thai_tue"])
    assert not set(pham[2027]) & set(pham[2028]) and len(pham[2027]) == len(pham[2028]) == 4
    F["fs_bang2_08"] = {"cach_tinh": "Phạm Thái Tuế = trùng chi năm (năm tuổi) hoặc xung, hình, hại, phá với chi năm; cùng công thức bài fs_bang_08.",
                        "ra": ["Mùi", "Sửu", "Tuất", "Tý"], "vao": ["Thân", "Dần", "Tỵ", "Hợi"], "quan_he": {str(y): tt[y] for y in tt}}
    assert set(F["fs_bang2_08"]["ra"]) == set(pham[2027]) and set(F["fs_bang2_08"]["vao"]) == set(pham[2028])
    # 9 Tam Tai
    nhom = []
    for g in (("Hợi", "Mão", "Mùi"), ("Dần", "Ngọ", "Tuất"), ("Tỵ", "Dậu", "Sửu"), ("Thân", "Tý", "Thìn")):
        a = [y for y in range(2025, 2037) if K.can_chi(y)[1] in TY.tam_tai_years(g[0])]
        s = (I.CHI.index(g[0]) + 6) % 12  # chi đầu nhóm là nơi trường sinh; Tam Tai khởi ở chi đối diện
        b = [y for y in range(2025, 2037) if (y - 4 - s) % 12 < 3]
        assert a == b and len(a) == 3 and all(TY.tam_tai_years(c) == TY.tam_tai_years(g[0]) for c in g), (g, a, b)
        nhom.append({"chi": list(g), "nam": a})
    F["fs_bang2_09"] = {"cach_tinh": "Nhóm tam hợp nào thì ba năm liền đó: Hợi Mão Mùi gặp Tỵ Ngọ Mùi; Dần Ngọ Tuất gặp Thân Dậu Tuất; Tỵ Dậu Sửu gặp Hợi Tý Sửu; "
                        "Thân Tý Thìn gặp Dần Mão Thìn.", "nhom": nhom}
    # 10 Kim Lâu cô dâu
    ky = {}
    for y in range(1997, 2007):
        ky[str(y)] = []
        for at in range(2027, 2032):
            a = TY.tuoi(y, at) % 9 in TY.KIM_LAU
            n = at - y + 1
            assert a == ((n // 10 + n % 10 - 1) % 9 + 1 in (1, 3, 6, 8)), (y, at)
            if not a:
                ky[str(y)].append(at)
    F["fs_bang2_10"] = {"cach_tinh": "Tuổi mụ = năm cưới − năm sinh + 1; chia 9 dư 1, 3, 6, 8 là Kim Lâu. Cách B: cộng hai chữ số tuổi mụ. "
                        "Chỉ xét Kim Lâu của cô dâu.", "khong_pham": ky, "khoang": [2027, 2031]}
    return json.loads(json.dumps(F, ensure_ascii=False))


# ================================================================== NỀN
TH = {  # nền sáng, giữa, tối, vàng, mực, xanh, đỏ, ô
    **{k: G.TH[k] for k in ("navy", "red", "jade", "amber", "tim", "ivory", "son", "cham")},
    "giay": ("#f4ead2", "#e6d2a6", "#b99a63", "#7c2413", "#2f1408", "#1c5a3a", "#8f2015", "rgba(255,250,236,.88)"),
    "dem": ("#1b2f55", "#0a1530", "#03060f", "#ffd98a", "#fbf6ea", "#1c7a4a", "#a1261a", "rgba(6,12,30,.70)"),
    "hong": ("#8e1f3f", "#4b0c20", "#1b030a", "#ffd58a", "#fff4ec", "#1f7a4d", "#7d1230", "rgba(38,4,15,.68)"),
}
LIGHT = ("ivory", "giay")


def _cloud(x, y, s, c, op):
    return (f'<g transform="translate({x} {y}) scale({s})" fill="none" stroke="{c}" stroke-width="7" stroke-linecap="round" opacity="{op}">'
            '<path d="M-150,40 H150 M-110,40 C-170,-10 -90,-60 -60,-10 C-50,-90 70,-90 70,-15 C110,-60 175,-5 115,40"/>'
            '<path d="M-60,-10 C-40,20 -80,28 -84,6 M70,-15 C55,18 20,10 32,-14"/></g>')


def _lantern(x, y, s, gold, op=1.0, day=260):
    ribs = "".join(f'<ellipse rx="{r}" ry="66" fill="none" stroke="{gold}" stroke-width="2.5" opacity=".7"/>' for r in (22, 50))
    return (f'<g class="lan" transform="translate({x} {y}) scale({s})" opacity="{op}"><path d="M0,-{day} V-78" stroke="{gold}" stroke-width="4"/>'
            f'<circle r="130" fill="#ff7a2a" opacity=".22" filter="url(#bl)"/><ellipse rx="78" ry="66" fill="#c3231a"/>{ribs}'
            f'<rect x="-34" y="-80" width="68" height="16" fill="{gold}"/><rect x="-34" y="64" width="68" height="16" fill="{gold}"/>'
            f'<path d="M-14,80 V150 M0,80 V165 M14,80 V150" stroke="{gold}" stroke-width="5"/></g>')


def _flower(x, y, s, c, op):
    p = "".join(f'<circle cx="{math.cos(math.radians(a)) * 24:.1f}" cy="{math.sin(math.radians(a)) * 24:.1f}" r="19"/>' for a in range(-90, 270, 72))
    return f'<g transform="translate({x} {y}) scale({s})" opacity="{op}"><g fill="{c}">{p}</g><circle r="11" fill="#f6c44c"/></g>'


def scene(t: dict, gold: str) -> str:
    """Nền SVG riêng từng bài. #mv: lớp trôi/quay chậm rồi đứng; .dust: bụi vàng."""
    k, light = t["nen"], t["theme"] in LIGHT
    base = mv = ""
    rot = False
    if k == "huong":       # khói hương + lư hương
        mv = "".join(f'<path d="M{x},1690 C{x + 90 * s},1500 {x - 90 * s},1320 {x + 50 * s},1120 S{x + 150 * s},800 {x},560" fill="none" stroke="#ffeccb" '
                     f'stroke-width="{w}" stroke-linecap="round" opacity="{o}" filter="url(#{b})"/>'
                     for x, s in ((440, -1), (500, 1), (560, 1)) for w, o, b in ((70, .10, "bl"), (18, .20, "bs")))
        base = "".join(f'<rect x="{x - 4}" y="1690" width="8" height="110" fill="#8b4516"/><circle cx="{x}" cy="1690" r="9" fill="#ff9a4a"/>'
                       f'<circle cx="{x}" cy="1690" r="30" fill="#ff7a22" opacity=".4" filter="url(#bs)"/>' for x in (440, 500, 560))
        base += (f'<path d="M330,1790 H670 L650,1830 C660,1890 600,1915 500,1915 S340,1890 350,1830 Z" fill="#6b3a10" stroke="{gold}" stroke-width="5"/>'
                 f'<path d="M330,1800 C270,1790 280,1870 345,1850 M670,1800 C730,1790 720,1870 655,1850" fill="none" stroke="{gold}" stroke-width="9"/>'
                 f'<path d="M430,1870 H570 M460,1850 H540" stroke="{gold}" stroke-width="5"/>')
    elif k == "trang":     # trăng rằm + mây
        base = (f'<circle cx="500" cy="1860" r="420" fill="{gold}" opacity=".14" filter="url(#bl)"/><circle cx="500" cy="1880" r="255" fill="{gold}" opacity=".62"/>'
                f'<circle cx="430" cy="1770" r="34" fill="#8a6a2a" opacity=".20"/><circle cx="575" cy="1810" r="50" fill="#8a6a2a" opacity=".16"/>')
        mv = _cloud(180, 1800, 1.5, gold, .8) + _cloud(850, 1850, 1.7, gold, .8) + _cloud(860, 300, 1.1, gold, .13) + _cloud(120, 250, .9, gold, .13)
    elif k == "laban":     # la bàn 12 chi
        rot = True
        r = "".join(f'<circle r="{q}" fill="none" stroke="{gold}" stroke-width="4"/>' for q in (610, 520, 420, 250))
        r += "".join(f'<g transform="rotate({i * 15})"><path d="M0,-610 V-{520 if i % 2 else 420}" stroke="{gold}" stroke-width="4"/></g>' for i in range(24))
        r += "".join(f'<g transform="rotate({i * 30 + 7.5})"><text y="-446" text-anchor="middle" font-size="54" font-weight="900" fill="{gold}">{c}</text></g>' for i, c in enumerate(CHI))
        r += f'<path d="M0,-240 L26,0 L0,240 L-26,0 Z" fill="{gold}"/>'
        mv, base = f'<g opacity=".26">{r}</g>', ""
    elif k == "mai":       # cành đào + cánh hoa rơi
        base = ('<g fill="none" stroke="#5b3219" stroke-linecap="round"><path d="M1090,1560 C960,1640 900,1760 640,1800" stroke-width="22"/>'
                '<path d="M930,1690 C880,1640 830,1650 770,1610" stroke-width="12"/><path d="M800,1765 C740,1830 700,1860 600,1880" stroke-width="12"/></g>')
        base += "".join(_flower(x, y, s, c, 1) for x, y, s, c in ((1000, 1625, 1.5, "#d9566b"), (905, 1700, 1.2, "#e9808d"), (770, 1608, 1.3, "#d9566b"), (840, 1655, .9, "#f0a5ad"),
                                                                 (790, 1775, 1.4, "#e9808d"), (650, 1800, 1.2, "#d9566b"), (610, 1882, 1.1, "#e9808d"), (720, 1850, .9, "#d9566b")))
        mv = "".join(f'<ellipse cx="{(i * 283 + 90) % 1040 + 20}" cy="{(i * 331 + 40) % 1840}" rx="15" ry="9" transform="rotate({i * 47} {(i * 283 + 90) % 1040 + 20} {(i * 331 + 40) % 1840})" '
                     f'fill="#d9566b" opacity=".34"/>' for i in range(16))
    elif k == "bep":       # lửa bếp + mây
        base = ('<ellipse cx="500" cy="1900" rx="560" ry="230" fill="#ff8a2a" opacity=".42" filter="url(#bl)"/>' +
                "".join(f'<path d="M{x},1925 C{x - 75 * s:.0f},1800 {x - 10 * s:.0f},1790 {x},{1925 - 260 * s:.0f} C{x + 20 * s:.0f},1790 {x + 85 * s:.0f},1810 {x},1925 Z" fill="{c}" opacity="{o}"/>'
                        for x, s, c, o in ((300, .8, "#ff7a1c", .7), (700, .85, "#ff7a1c", .7), (500, 1.05, "#ff7a1c", .85), (500, .62, "#ffd05a", .95), (300, .45, "#ffd05a", .8), (700, .48, "#ffd05a", .8))))
        mv = _cloud(150, 260, 1.1, gold, .20) + _cloud(900, 230, 1.1, gold, .20) + _cloud(120, 1600, 1.0, gold, .30) + _cloud(930, 1640, 1.0, gold, .30)
    elif k == "nui":       # núi mực + trăng khuyết
        base = (f'<circle cx="985" cy="118" r="52" fill="{gold}" opacity=".6"/><circle cx="1006" cy="104" r="50" fill="#2b154a"/>'
                '<path d="M0,1720 L170,1580 L300,1690 L470,1540 L640,1700 L800,1590 L1080,1740 V1920 H0 Z" fill="#6b46a0" opacity=".38"/>'
                '<path d="M0,1810 L220,1670 L400,1790 L600,1660 L820,1800 L960,1710 L1080,1790 V1920 H0 Z" fill="#381c5e" opacity=".9"/>'
                '<path d="M0,1880 L260,1790 L520,1870 L760,1790 L1080,1880 V1920 H0 Z" fill="#14082a"/>')
        mv = f'<g filter="url(#bs)"><path d="M-80,1690 H700" stroke="#e5d5ff" stroke-width="22" opacity=".16"/><path d="M330,1775 H1180" stroke="#e5d5ff" stroke-width="22" opacity=".16"/></g>'
    elif k == "cua":       # cửa son + đèn lồng
        gold = "#f0c258"
        studs = "".join(f'<circle cx="{x}" cy="{y}" r="13" fill="{gold}"/>' for x in (250, 330, 410, 590, 670, 750) for y in (1735, 1815, 1895))
        base = (f'<path d="M110,1660 C250,1650 400,1610 500,1590 C600,1610 750,1650 890,1660 L850,1690 H150 Z" fill="#7a2410" stroke="{gold}" stroke-width="5"/>'
                f'<rect x="190" y="1690" width="620" height="240" fill="#8d1a12" stroke="{gold}" stroke-width="6"/><path d="M500,1690 V1920" stroke="{gold}" stroke-width="6"/>{studs}'
                f'<circle cx="465" cy="1810" r="24" fill="none" stroke="{gold}" stroke-width="8"/><circle cx="535" cy="1810" r="24" fill="none" stroke="{gold}" stroke-width="8"/>')
        mv = _lantern(60, 1690, .8, gold) + _lantern(940, 1690, .8, gold)
    elif k == "trong":     # mặt trống đồng
        rot = True
        star = "".join(f'<path transform="rotate({i * 360 / 14:.2f})" d="M-24,-70 L0,-205 L24,-70 Z"/>' for i in range(14))
        ring = "".join(f'<circle r="{q}" fill="none" stroke="{gold}" stroke-width="4"/>' for q in (215, 245, 330, 360, 470, 500, 600, 625))
        zig = "".join(f'<path transform="rotate({i * 7.5})" d="M-13,-255 L0,-320 L13,-255 Z"/>' for i in range(48))
        bird = "".join(f'<path transform="rotate({i * 36})" d="M-70,-405 L-20,-425 L10,-455 L22,-425 L75,-418 L22,-402 L0,-380 L-18,-402 Z"/>' for i in range(10))
        dash = "".join(f'<path transform="rotate({i * 5})" d="M0,-512 V-588" stroke="{gold}" stroke-width="7"/>' for i in range(72))
        mv = f'<g opacity=".24" fill="{gold}"><circle r="80"/>{star}{ring}{zig}{bird}{dash}</g>'
    elif k == "vong":
        rot = True
        mv = f'<g opacity=".22" transform="scale(1.24)">{G.batquai(gold)}</g>'
    elif k == "hy":        # song hỷ + đèn lồng
        def hy(x):
            bars = [(-20, -210, 40, 60), (-90, -175, 180, 24), (-70, -128, 140, 22), (-70, -90, 140, 20), (-70, -20, 140, 20), (-70, -90, 20, 90), (50, -90, 20, 90),
                    (-45, 15, 20, 42), (25, 15, 20, 42), (-110, 57, 220, 24), (-70, 105, 140, 20), (-70, 190, 140, 20), (-70, 105, 20, 105), (50, 105, 20, 105)]
            return "".join(f'<rect x="{x + a}" y="{b}" width="{w}" height="{h}"/>' for a, b, w, h in bars)
        base = f'<g transform="translate(500 1775) scale(.62)" fill="{gold}" opacity=".9">{hy(-108)}{hy(108)}</g>'
        mv = _lantern(130, 1760, .95, gold, day=150) + _lantern(870, 1760, .95, gold, day=150)
    if rot:
        cx, cy = t.get("tam", (510, 1780))
        mv = f'<g transform="translate({cx} {cy})"><g id="mv">{mv}</g></g>'
    else:
        mv = f'<g id="mv">{mv}</g>'
    dots = "".join(f'<circle class="dust" cx="{(i * 397 + 60) % 1080}" cy="{(i * 613 + 90) % 1880}" r="{2 + i % 4}" fill="{gold}" opacity="{(.18 if light else .3) + (i % 4) * .08:.2f}"/>' for i in range(24))
    return ('<svg id="orn" data-layout-ignore data-layout-allow-overflow width="1080" height="1920" viewBox="0 0 1080 1920" aria-hidden="true"><defs>'
            '<filter id="bl" x="-200%" y="-60%" width="500%" height="220%"><feGaussianBlur stdDeviation="30"/></filter>'
            f'<filter id="bs" x="-200%" y="-200%" width="500%" height="500%"><feGaussianBlur stdDeviation="9"/></filter></defs>{dots}{base}{mv}</svg>')


# ================================================================== KHUNG
ANIM = {
    # Lead 23/12: khung giây 0 là bảng đứng yên, đủ chữ; không hàng nào bay vào. Chỉ nhấn tại chỗ, mỗi bài một kiểu.
    "quet": """rv.forEach((el, i) => { tl.to(el, { scale: 1.022, duration: .16, ease: "power1.out" }, T2 + i * STEP).to(el, { scale: 1, duration: .26 }, T2 + i * STEP + .18); });""",
    "xoe": """rv.forEach((el, i) => { tl.to(el, { scaleX: 1.014, scaleY: 1.05, duration: .2, ease: "sine.out" }, .5 + i * .09).to(el, { scaleX: 1, scaleY: 1, duration: .3, ease: "sine.in" }, .7 + i * .09); });""",
    "noi": """rv.forEach((el, i) => { const at = .5 + (i % COLS + Math.floor(i / COLS)) * .16; tl.to(el, { y: -9, duration: .24, ease: "power2.out" }, at).to(el, { y: 0, duration: .34, ease: "power2.in" }, at + .24); });""",
    "hai_phe": """rv.forEach((el) => { const at = el.dataset.side === "l" ? .6 : T2 + .2; tl.to(el, { scale: 1.035, duration: .26, ease: "power2.out" }, at).to(el, { scale: 1, duration: .4 }, at + .32); });""",
    "lat": """rv.forEach((el, i) => { const at = .5 + i * .28; tl.to(el, { rotationX: 9, transformPerspective: 900, duration: .28, ease: "sine.out" }, at).to(el, { rotationX: 0, duration: .4, ease: "sine.inOut" }, at + .28); });""",
}


def shell(t: dict, dur: float, segs: list[dict], css: str, body: str) -> str:
    c0, c1, c2, gold, ink, good, bad, cell = TH[t["theme"]]
    light = t["theme"] in LIGHT
    css = G.BASE_CSS + ".wk { color: GOLD; font-weight: 900; } .hd { color: GOLD; font-weight: 900; font-size: 32px; letter-spacing: .03em; text-align: center; line-height: 1.25; }" + css
    for k, v in (("VGOOD", good), ("VBAD", bad), ("GOLD", gold), ("CELL", cell), ("INK", ink)):
        css = css.replace(k, v)
    cap_on, cap_ink, shadow = ((bad, ink, "0 0 14px rgba(255,248,228,.95)") if light else (gold, "#ffffff", "0 3px 10px rgba(0,0,0,.9)"))
    t2 = segs[1]["start"] if len(segs) > 1 else 2.0
    t3 = segs[2]["start"] if len(segs) > 2 else t2 + 2
    stop = max(3.0, segs[-1]["end"] - .3)
    rot = t["nen"] in ("laban", "trong", "vong")
    mv = (f'tl.fromTo("#mv", {{ rotation: -16 }}, {{ rotation: 8, duration: {stop:.2f}, ease: "sine.out", svgOrigin: "0 0" }}, 0);' if rot else
          f'tl.fromTo("#mv", {{ x: -22, y: 16 }}, {{ x: 12, y: 0, duration: {stop:.2f}, ease: "sine.out" }}, 0);')
    pulse = "".join(f'document.querySelectorAll({json.dumps(q)}).forEach((el, i) => {{ tl.to(el, {{ scale: {s}, duration: .24, ease: "power2.out" }}, {at:.2f} + i * .12)'
                    f'.to(el, {{ scale: 1, duration: .34 }}, {at + .3:.2f} + i * .12); }});' for q, at, s in ((t.get("pulse2"), t2, 1.05), (t.get("pulse3"), t3, 1.05)) if q)
    return f"""<!doctype html>
<html lang="vi" data-needs-fit="1">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" />
<style>
{B.P.font_css()}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: {c2}; font-family: "Be Vietnam Pro", sans-serif; }}
#root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; background: {t.get("bg") or f"radial-gradient(105% 70% at 46% 28%, {c0} 0%, {c1} 52%, {c2} 100%)"}; }}
#orn {{ position: absolute; left: 0; top: 0; z-index: 1; }}
#kicker {{ position: absolute; left: 76px; width: 868px; top: 112px; text-align: center; font-weight: 800; font-size: 32px; letter-spacing: .06em; line-height: 1.3; color: {gold}; z-index: 4; }}
#title {{ position: absolute; left: 76px; width: 868px; top: 158px; text-align: center; font-weight: 900; font-size: {t.get("title_fs", 64)}px; line-height: 1.27; color: {ink}; z-index: 4; white-space: nowrap; }}
#title .gold {{ color: {gold}; display: block; }}
#board {{ position: absolute; left: 76px; top: 346px; width: 868px; height: 1056px; z-index: 5; display: flex; flex-direction: column; justify-content: space-between; }}
#subfoot {{ position: absolute; left: 76px; width: 868px; top: 1414px; text-align: center; font-size: 31px; font-weight: 800; color: {gold}; letter-spacing: .02em; line-height: 1.3; z-index: 5; white-space: nowrap; }}
#caption-box {{ position: absolute; left: 90px; width: 840px; top: 1478px; text-align: center; z-index: 6; }}
.cap-line {{ font-size: 42px; font-weight: 800; line-height: 1.32; color: {cap_ink}; text-shadow: {shadow}; }}
.cw {{ opacity: {".68" if light else ".5"}; color: {cap_ink}; }} .cw.on {{ opacity: 1; color: {cap_on}; }}
{css}
</style>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="1080" data-height="1920">
  {scene(t, gold)}
  <div id="kicker">{t["kicker"]}</div>
  <div id="title">{t["title_main"]}<br/><span class="gold">{t["title_gold"]}</span></div>
  <div id="board">{body}</div>
  <div id="subfoot">{t["subfoot_text"]}</div>
  <div id="caption-box"></div>
</div>
<script>(function(){{ {B._cap_js(dur, json.dumps(segs, ensure_ascii=False))}
    const rv = Array.from(document.querySelectorAll(".rv")), T2 = {t2:.2f}, STEP = Math.min(.22, 2.4 / Math.max(1, rv.length)), COLS = {t.get("cols_n", 3)};
    {ANIM[t["anim"]]}
    {mv}
    tl.fromTo(".dust", {{ y: 46 }}, {{ y: 0, duration: {stop:.2f}, ease: "sine.out" }}, 0);
    {pulse}
}})();</script>
</body></html>"""


def head(cols, w):
    return f'<div class="hr" style="grid-template-columns:{w}">' + "".join(f'<div class="hd">{c}</div>' for c in cols) + "</div>"


ROWCSS = """.hr, .rw { display: grid; align-items: center; } .rw { border-radius: 18px; background: CELL; border: 2px solid GOLD; }
    .rw > div { text-align: center; line-height: 1.2; font-weight: 900; color: INK; }"""


# ================================================================== 10 THIẾT BỊ
def d_banthe(t, dur, segs):
    """4 thẻ ngày lớn, chia trước / sau lễ tiễn ông Táo."""
    out = ""
    for g in t["nhom"]:
        cards = ""
        for x in g["ngay"]:
            gio = "".join(f'<span class="pill hop gx">{CHI[i]} {HOURS[i]}</span>' for i in x["gio_ngay"])
            cards += (f'<div class="bt rv" data-d="{x["duong"]}"><div class="bd"><div class="d1">{dm(x["duong"])}</div><div class="d2">{x["thu"]}</div></div>'
                      f'<div><div class="d3"><span>{x["am"].split("/")[0]} Chạp</span><span class="xg">xung {x["xung"]}</span></div><div class="gs">{gio}</div></div></div>')
        out += f'<div class="gp"><div class="lab gl">{g["lab"]}</div>{cards}</div>'
    css = """
    .gp { display: flex; flex-direction: column; gap: 12px; } .gl { font-size: 36px; color: GOLD; text-align: center; }
    .bt { height: 222px; display: grid; grid-template-columns: 268px 1fr; align-items: center; border-radius: 26px; background: CELL; border: 3px solid GOLD; padding-right: 14px; }
    .bd { text-align: center; } .d1 { font-size: 96px; font-weight: 900; color: GOLD; line-height: 1.12; } .d2 { font-size: 40px; font-weight: 900; color: INK; line-height: 1.2; }
    .d3 { display: flex; justify-content: space-between; align-items: center; font-size: 42px; font-weight: 900; color: INK; margin: 0 6px 10px; line-height: 1.2; }
    .xg { font-size: 36px; color: #ffc9ae; } .gs { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; } .gx { font-size: 36px; padding: 5px 0 10px; border-radius: 16px; }"""
    return shell(t, dur, segs, css, out)


THANG = ["Giêng", "Hai", "Ba", "Tư", "Năm", "Sáu", "Bảy", "Tám", "Chín", "Mười", "Mười Một", "Chạp"]


def d_ram12(t, dur, segs):
    w = "236px 142px 226px 1fr"
    rows = "".join(f'<div class="rw rv" data-m="{r["thang"]}" style="grid-template-columns:{w}"><div class="th">{THANG[r["thang"] - 1]}</div><div class="m1">{dm(r["mung1"])}</div>'
                   f'<div class="rm">{dm(r["ram"])}{"<small>/2028</small>" if r["ram"][:4] == "2028" else ""}</div>'
                   f'<div><span class="tu{" hop pill we" if r["thu"] in ("Thứ Bảy", "Chủ Nhật") else ""}">{r["thu"]}</span></div></div>' for r in t["ram"])
    css = ROWCSS + """ .rw { height: 77px; } .th { font-size: 43px; } .rw .m1 { font-size: 40px; font-weight: 700; } .rw .rm { font-size: 54px; color: GOLD; } .rm small { font-size: 28px; }
    .tu { font-size: 42px; } .we { display: inline-block; padding: 2px 16px 8px; }"""
    return shell(t, dur, segs, css, head(["THÁNG ÂM", "MÙNG 1", "RẰM", "THỨ"], w) + rows)


def d_hopxung(t, dur, segs):
    w = "146px 268px 160px 1fr 1fr"
    rows = ""
    for c, v in t["bang"].items():
        cell = lambda n, k: f'<div><span class="pill {k} hx">{" · ".join(v[n])}</span></div>'  # noqa: E731
        rows += f'<div class="rw rv" data-chi="{c}" style="grid-template-columns:{w}"><div class="chi c0">{c}</div>{cell("tam hợp", "hop")}{cell("lục hợp", "hop")}{cell("xung", "xau")}{cell("hại", "xau hai")}</div>'
    css = ROWCSS + """ .rw { height: 77px; } .c0 { font-size: 50px; } .hd { font-size: 31px; letter-spacing: 0; } .hx { display: block; font-size: 40px; padding: 3px 0 9px; border-radius: 14px; margin: 0 5px; }
    .hai { background: #8a4a12; }"""
    return shell(t, dur, segs, css, head(["TUỔI", "TAM HỢP", "LỤC HỢP", "XUNG", "HẠI"], w) + rows)


def d_sinhdau(t, dur, segs):
    w = "240px 250px 1fr 1fr"
    rows = "".join(f'<div class="rw rv" data-y="{r["nam"]}" style="grid-template-columns:{w}"><div class="ny">{r["nam"]}</div><div class="tt">{dm(r["tet"])}</div>'
                   f'<div class="a1">{r["truoc"]}</div><div class="a2">{r["tu"]}</div></div>' for r in t["nam"])
    css = ROWCSS + """ .hd { font-size: 33px; } .rw { height: 88px; border-width: 0 0 3px 0; border-radius: 14px; } .rw .ny { font-size: 60px; color: GOLD; } .rw .tt { font-size: 50px; }
    .rw .a1 { font-size: 52px; color: #fff; background: VBAD; border-radius: 14px 0 0 14px; padding: 6px 0 12px; } .rw .a2 { font-size: 52px; color: #fff; background: VGOOD; border-radius: 0 14px 14px 0; padding: 6px 0 12px; margin-right: 8px; }"""
    return shell(t, dur, segs, css, head(["NĂM SINH", "MÙNG 1 TẾT", "SINH TRƯỚC", "TỪ NGÀY ĐÓ"], w) + rows)


def d_lich7(t, dur, segs):
    out = ""
    for x in t["ngay"]:
        n = int(x["am"].split("/")[0])
        note = {23: "TIỄN ÔNG TÁO", 29: "GIAO THỪA"}.get(n, "")
        out += (f'<div class="l7 rv{" key" if note else ""}" data-am="{n}"><div class="am"><b>{n}</b><span>Chạp</span></div><div class="du">{dm(x["duong"])}</div>'
                f'<div class="th7">{x["thu"]}{f"<i>{note}</i>" if note else ""}</div></div>')
    css = """
    .l7 { height: 138px; display: grid; grid-template-columns: 290px 220px 1fr; align-items: center; border-radius: 24px; background: CELL; border: 2px solid GOLD; overflow: hidden; }
    .am { height: 100%; background: #fff3d8; color: #8c140c; display: flex; align-items: center; justify-content: center; gap: 14px; } .am b { font-size: 92px; font-weight: 900; line-height: 1.1; }
    .am span { font-size: 40px; font-weight: 900; } .du { font-size: 72px; font-weight: 900; color: INK; text-align: center; line-height: 1.2; }
    .th7 { font-size: 54px; font-weight: 900; color: INK; text-align: center; line-height: 1.2; } .th7 i { display: block; font-style: normal; font-size: 36px; color: GOLD; letter-spacing: .02em; }
    .key { border: 6px solid GOLD; }"""
    return shell(t, dur, segs, css, out)


def d_luoi9(t, dur, segs):
    out = ""
    for x in t["ngay"]:
        k = x["kieng"][0]
        out += (f'<div class="tl rv {"nk" if k == "Nguyệt kỵ" else "tn"}" data-d="{x["duong"]}"><div class="t1">{x["thu"]}</div><div class="t2">{dm(x["duong"])}</div>'
                f'<div class="t3">{x["am"]} âm</div><div class="t4">{k}</div></div>')
    css = """
    .g9 { display: grid; grid-template-columns: repeat(3, 1fr); grid-auto-rows: 1fr; gap: 16px; height: 1056px; }
    .tl { border-radius: 24px; background: CELL; border: 3px solid GOLD; display: flex; flex-direction: column; align-items: center; justify-content: space-between; overflow: hidden; padding-top: 16px; }
    .t1 { font-size: 42px; font-weight: 900; color: INK; line-height: 1.25; } .t2 { font-size: 100px; font-weight: 900; color: GOLD; line-height: 1.12; } .t3 { font-size: 40px; font-weight: 800; color: INK; line-height: 1.25; }
    .t4 { width: 100%; text-align: center; font-size: 42px; font-weight: 900; color: #fff; padding: 6px 0 14px; line-height: 1.25; } .tn .t4 { background: #7b3fb0; } .nk .t4 { background: VBAD; }"""
    return shell(t, dur, segs, css, f'<div class="g9">{out}</div>')


def d_xong(t, dur, segs):
    """Hai cột như hai cánh cửa: 3 tuổi tự xông | 3 tuổi nhờ người, có dòng mời tuổi nào."""
    out = '<div class="xg2">'
    for k, side, b in (("hop", "l", t["blocks"][0]), ("xau", "r", t["blocks"][1])):
        out += f'<div class="xc"><div class="lab {k} xl"><b>3</b><span>{b["lab"]}</span></div>'
        for r in b["rows"]:
            ft = f'<div class="mo mk">Mời {", ".join(r["moi"])}</div>' if r.get("moi") else '<div class="mo tk">Khỏi nhờ ai</div>'
            out += (f'<div class="xk rv {k}k" data-side="{side}" data-chi="{r["chi"]}"><div class="chi">{r["chi"]}</div><div class="wy">{r["why"]}</div>'
                    f'<div class="yr">{" · ".join(map(str, r["years"][:2]))}<br/>{" · ".join(map(str, r["years"][2:]))}</div>{ft}</div>')
        out += "</div>"
    css = """
    .xg2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; height: 1056px; } .xc { display: flex; flex-direction: column; gap: 14px; }
    .xl { height: 104px; border-radius: 20px; display: flex; align-items: center; justify-content: center; gap: 14px; font-size: 36px; letter-spacing: 0; } .xl b { font-size: 84px; line-height: 1.1; }
    .xk { flex: 1; min-height: 0; border-radius: 26px; background: CELL; display: flex; flex-direction: column; align-items: center; justify-content: space-between; padding-top: 6px; overflow: hidden; } .hopk { border: 4px solid VGOOD; } .xauk { border: 4px solid VBAD; }
    .xk .chi { font-size: 82px; line-height: 1.15; } .wy { font-size: 32px; font-weight: 900; color: GOLD; line-height: 1.2; } .xk .yr { font-size: 38px; text-align: center; line-height: 1.18; }
    .mo { width: 100%; text-align: center; font-size: 37px; font-weight: 900; color: #fff; padding: 4px 0 11px; line-height: 1.25; } .mk { background: VBAD; } .tk { background: VGOOD; }"""
    return shell(t, dur, segs, css, out + "</div>")


def d_ravao(t, dur, segs):
    out = '<div class="rv2">'
    for k, side, b in (("hop", "l", t["blocks"][0]), ("xau", "r", t["blocks"][1])):
        out += f'<div class="co"><div class="lab {k} cl">{b["lab"]}</div>' + "".join(
            f'<div class="rc rv {k}c" data-side="{side}" data-chi="{r["chi"]}"><div class="chi">{r["chi"]}</div><div class="qh">{r["why"]}</div>'
            f'<div class="yr">{" · ".join(map(str, r["years"][:2]))}<br/>{" · ".join(map(str, r["years"][2:]))}</div></div>' for r in b["rows"]) + "</div>"
    css = """
    .rv2 { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; height: 1056px; } .co { display: flex; flex-direction: column; gap: 14px; }
    .cl { height: 84px; border-radius: 20px; font-size: 36px; display: flex; align-items: center; justify-content: center; letter-spacing: 0; }
    .rc { flex: 1; min-height: 0; border-radius: 24px; background: CELL; display: flex; flex-direction: column; align-items: center; justify-content: center; } .hopc { border: 4px solid #58b98a; } .xauc { border: 4px solid #e2604c; }
    .rc .chi { font-size: 72px; line-height: 1.15; } .qh { font-size: 32px; font-weight: 900; color: GOLD; line-height: 1.25; } .rc .yr { font-size: 38px; text-align: center; line-height: 1.16; }"""
    return shell(t, dur, segs, css, out + "</div>")


def d_tamtai(t, dur, segs):
    out = ""
    for i, g in enumerate(t["nhom"]):
        out += (f'<div class="tg rv{" now" if i == 0 else ""}"><div class="gc3">' + "".join(f'<span class="chi" data-c="{c}">{c}</span>' for c in g["chi"]) +
                '</div><div class="gy">' + f'<span class="pill {"xau" if i == 0 else "ny3"}">{" · ".join(map(str, g["nam"]))}</span>' + "</div></div>")
    css = """
    .tg { height: 249px; border-radius: 30px; background: CELL; border: 3px solid GOLD; display: flex; flex-direction: column; justify-content: center; gap: 12px; padding: 0 20px; } .now { border: 6px solid #ff8a6b; }
    .gc3 { display: grid; grid-template-columns: repeat(3, 1fr); } .gc3 .chi { text-align: center; font-size: 88px; line-height: 1.15; }
    .gy .pill { display: block; font-size: 60px; letter-spacing: .02em; padding: 3px 0 11px; border-radius: 18px; } .ny3 { background: GOLD; color: #10233a; }"""
    return shell(t, dur, segs, css, out)


def d_codau(t, dur, segs):
    w = "240px repeat(5, 1fr)"
    ok = '<svg viewBox="0 0 48 48" width="50" height="50"><path d="M8,25 L20,37 L41,12" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    no = '<svg viewBox="0 0 48 48" width="34" height="34"><path d="M10,10 L38,38 M38,10 L10,38" fill="none" stroke="GOLD" stroke-width="6" stroke-linecap="round" opacity=".55"/></svg>'.replace("GOLD", TH[t["theme"]][3])
    rows = ""
    for y, good in t["bang"].items():
        rows += f'<div class="rw rv" data-y="{y}" style="grid-template-columns:{w}"><div class="ny">{y}</div>' + "".join(
            f'<div class="ce {"ok" if a in good else "no"}" data-a="{a}">{ok if a in good else no}</div>' for a in range(2027, 2032)) + "</div>"
    css = ROWCSS + """ .hd { font-size: 42px; letter-spacing: 0; } .hd:first-child { font-size: 31px; } .nay { display: block; margin: 0 4px; background: GOLD; color: #4b0c20; border-radius: 12px; font-size: 40px; padding: 0 0 4px; } .rw { height: 88px; padding-right: 8px; } .rw .ny { font-size: 60px; color: GOLD; }
    .ce { height: 70px; margin: 0 5px; border-radius: 14px; display: flex; align-items: center; justify-content: center; } .ce.ok { background: #23905a; } .ce.no { background: rgba(0,0,0,.28); }"""
    return shell(t, dur, segs, css, head(["CÔ DÂU SINH", '<span class="nay">2027</span>', *range(2028, 2032)], w) + rows)


DEV = {"b2_banthe": d_banthe, "b2_ram12": d_ram12, "b2_hopxung": d_hopxung, "b2_sinhdau": d_sinhdau, "b2_lich7": d_lich7, "b2_luoi9": d_luoi9, "b2_xong": d_xong,
       "b2_ravao": d_ravao, "b2_tamtai": d_tamtai, "b2_codau": d_codau}
B.HTML_BUILDERS.update(DEV)


# ================================================================== PLAN
def build_all(F: dict) -> list[dict]:
    items = []

    def add(n, style, theme, nen, anim, bgm, family, title, script, shown, note, tags, day_, slot, lane="tuoi", hook="contrast_count", cta="", **kw):
        rid = f"fs_bang2_{n:02d}"
        it = B._base(rid, day_, slot, style, theme, lane, 0, **kw)
        it.update({"bgm_file": bgm, "bgm_title": bgm[:-4].replace("_", " ").title(), "nen": nen, "anim": anim, "title": title, "script": script, "display_script": shown or script,
                   "hook_type": hook, "narrative_structure": "mot_bang_tra_cuu", "hypothesis": "bang_lich_nhieu_dong_lo2", "topic_family": family, "angle": style, "format_test": "bang2_1223",
                   "khuon": "khuon1", "batch_id": BATCH, "hold": True, "gio_vn": True, "pkg_note": note, "tags_vi": tags, "cta": cta, "facts_ref": f"fs_bang2_facts.json#{rid}"})
        items.append(it)

    j = ", ".join
    f = F["fs_bang2_01"]
    add(1, "b2_banthe", "amber", "huong", "lat", "at_rest.mp3", "ban_tho", "Dọn ban thờ đón Tết 2027: 4 ngày đẹp tháng Chạp",
        ["Dọn ban thờ đón Tết, bốn ngày này đều là hoàng đạo.", "Hai ngày trước lễ ông Táo, hai ngày ngay sau đó.", "Nhà bạn chọn ngày nào để dọn?"], None,
        "Từ 16 đến 25 tháng Chạp Bính Ngọ có bốn ngày hoàng đạo không vướng Tam Nương, Nguyệt kỵ, Dương Công: "
        + "; ".join(f"{x['thu']} {dm(x['duong'])} ({x['am'].split('/')[0]} Chạp, {x['ngay']}), giờ {j(f'{CHI[g]} {HOURS[g]}' for g in x['gio_ngay'])}, xung tuổi {x['xung']}" for x in f["ngay"])
        + ". Nhiều nhà chờ tiễn ông Táo 23 Chạp (30/1) xong mới dọn, khi ấy xem 31/1 và 1/2. Hai ngày sát Tết 28 và 29 Chạp (4/2, 5/2) cũng là hoàng đạo xét theo tháng âm.",
        ["dọn ban thờ Tết 2027", "bao sái ban thờ 2027", "ngày đẹp dọn ban thờ", "tỉa chân nhang"], "2026-12-26", "11:00", lane="lich", cta="Nhà bạn dọn ban thờ trước hay sau lễ ông Táo?",
        kicker="TỪ 16 ĐẾN 25 THÁNG CHẠP", title_main="DỌN BAN THỜ ĐÓN TẾT", title_gold="4 NGÀY ĐẸP THÁNG CHẠP", title_fs=62,
        nhom=[{"lab": "TRƯỚC LỄ ÔNG TÁO", "ngay": f["ngay"][:2]}, {"lab": "SAU LỄ ÔNG TÁO", "ngay": f["ngay"][2:]}], pulse2=".d1", subfoot_text="Ô XANH: GIỜ HOÀNG ĐẠO BAN NGÀY")
    f = F["fs_bang2_02"]
    assert f["cuoi_tuan"] == [1, 5, 6, 11]
    add(2, "b2_ram12", "dem", "trang", "quet", "that_zen_moment.mp3", "lich_2027", "Lịch năm 2027: 12 ngày rằm rơi vào thứ mấy?",
        ["Năm hai không hai bảy, rằm từng tháng rơi vào thứ mấy?", "Bốn ngày rằm rơi đúng cuối tuần.", "Lưu lại, tới rằm khỏi lật lịch."],
        ["Năm 2027, rằm từng tháng rơi vào thứ mấy?", "4 ngày rằm rơi đúng cuối tuần.", "Lưu lại, tới rằm khỏi lật lịch."],
        "Rằm các tháng âm năm Đinh Mùi theo dương lịch: " + "; ".join(f"tháng {THANG[r['thang'] - 1]} {dm(r['ram'])}{'/2028' if r['ram'][:4] == '2028' else ''} ({r['thu']})" for r in f["ram"])
        + ". Năm 2027 không có tháng nhuận. Rằm tháng Chạp Đinh Mùi rơi sang tháng 1 năm 2028. Rằm tháng Chạp Bính Ngọ là 22/1/2027 (Thứ Sáu).",
        ["lịch năm 2027", "lịch âm 2027", "ngày rằm 2027", "rằm tháng Giêng 2027"], "2026-12-26", "15:00", lane="lich", hook="search_intent", cta="Rằm nào nhà bạn cúng lớn nhất?",
        kicker="ĐINH MÙI · KHÔNG THÁNG NHUẬN", title_main="LỊCH NĂM 2027", title_gold="12 NGÀY RẰM THỨ MẤY?", ram=f["ram"], pulse3=".we", subfoot_text="Ô XANH: RẰM RƠI CUỐI TUẦN")
    f = F["fs_bang2_03"]
    add(3, "b2_hopxung", "ivory", "laban", "xoe", "eastern_thought.mp3", "hop_xung", "Bảng hợp xung 12 con giáp, lưu lại dùng dần",
        ["Một bảng này đủ tra cả nhà hợp ai, xung ai.", "Dò ngang tuổi bạn, ô xanh là hợp, ô đỏ là xung.", "Dò xong tuổi mình, tra tiếp cho cả nhà."], None,
        "Mỗi hàng là một tuổi: hai tuổi tam hợp, một tuổi lục hợp, một tuổi xung, một tuổi hại. " + "; ".join(
            f"{c}: tam hợp {j(v['tam hợp'])}, lục hợp {v['lục hợp'][0]}, xung {v['xung'][0]}, hại {v['hại'][0]}" for c, v in f["bang"].items())
        + ". Bảng chỉ xét chi của năm sinh, chưa xét can, mệnh và các phép hình, phá.",
        ["bảng hợp xung 12 con giáp", "tam hợp tứ hành xung", "lục hợp lục hại", "tuổi nào hợp tuổi nào"], "2026-12-27", "11:00", hook="search_intent", cta="Nhà bạn có cặp tuổi nào hợp nhau?",
        kicker="LƯU LẠI DÙNG DẦN", title_main="12 CON GIÁP", title_gold="HỢP AI, XUNG AI?", bang=f["bang"], pulse2=".hx.hop", subfoot_text="XANH: HỢP · ĐỎ: XUNG · NÂU: HẠI")
    f = F["fs_bang2_04"]
    add(4, "b2_sinhdau", "giay", "mai", "noi", "garden_music.mp3", "sinh_dau_nam", "Sinh đầu năm 1970–1979: coi chừng nhầm tuổi",
        ["Sinh tháng Một, tháng Hai? Có thể bạn đang nhớ nhầm tuổi.", "Sinh trước mùng một Tết thì vẫn tính tuổi năm cũ.", "Dò dòng năm sinh, xem mình tuổi nào."],
        ["Sinh tháng 1, tháng 2? Có thể bạn đang nhớ nhầm tuổi.", "Sinh trước mùng 1 Tết thì vẫn tính tuổi năm cũ.", "Dò dòng năm sinh, xem mình tuổi nào."],
        "Mốc đổi tuổi là mùng 1 Tết từng năm: " + "; ".join(f"{r['nam']}: trước {dm(r['tet'])} là {r['truoc']}, từ {dm(r['tet'])} là {r['tu']}" for r in f["nam"])
        + ". Phái Tứ trụ lấy tiết Lập xuân (khoảng 4/2) làm mốc nên có thể khác với người sinh sát ngày ấy.",
        ["sinh tháng 1 tuổi con gì", "tuổi âm lịch", "sinh trước Tết tuổi gì", "sinh năm 1975 tuổi gì"], "2026-12-28", "22:00", lane="nam_sinh_menh", hook="tu_soi", cta="Bạn sinh tháng mấy? Dò xong rồi kể tuổi mình nhé.",
        kicker="SINH THÁNG 1, THÁNG 2 DƯƠNG LỊCH", title_main="SINH ĐẦU NĂM 1970–1979", title_gold="BẠN LÀ TUỔI NÀO?", title_fs=62, nam=f["nam"], cols_n=1, pulse2=".a1", pulse3=".ny",
        subfoot_text="TÍNH THEO MÙNG 1 TẾT TỪNG NĂM")
    f = F["fs_bang2_05"]
    add(5, "b2_lich7", "red", "bep", "lat", "ripples.mp3", "lich_tet", "Từ 23 Chạp đến giao thừa 2027 là thứ mấy?",
        ["Hai mươi ba Chạp năm nay rơi vào thứ Bảy. Giao thừa là thứ mấy?", "Tháng Chạp này không có ngày ba mươi.", "Chụp lại, cả nhà cùng tính ngày về."],
        ["23 Chạp năm nay rơi vào thứ Bảy. Giao thừa là thứ mấy?", "Tháng Chạp này không có ngày 30.", "Chụp lại, cả nhà cùng tính ngày về."],
        "; ".join(f"{x['am'].split('/')[0]} Chạp là {x['thu']} {dm(x['duong'])}" for x in f["ngay"]) + ". Tháng Chạp Bính Ngọ có 29 ngày nên giao thừa là tối Thứ Sáu 5/2/2027, mùng 1 Tết Đinh Mùi là Thứ Bảy 6/2.",
        ["23 tháng Chạp 2027", "giao thừa 2027 ngày nào", "lịch Tết 2027", "ông Công ông Táo 2027 thứ mấy"], "2026-12-29", "15:00", lane="lich", hook="search_intent", cta="Nhà bạn hẹn nhau về ngày nào?",
        kicker="LỊCH TẾT ĐINH MÙI 2027", title_main="TỪ 23 CHẠP", title_gold="ĐẾN GIAO THỪA THỨ MẤY?", title_fs=62, ngay=f["ngay"], pulse2='[data-am="29"]', subfoot_text="MÙNG 1 TẾT: THỨ BẢY 6/2/2027")
    f = F["fs_bang2_06"]
    add(6, "b2_luoi9", "tim", "nui", "noi", "darkling.mp3", "ngay_kieng", "Tháng 1/2027: 9 ngày Tam Nương, Nguyệt Kỵ",
        ["Tháng Một dương lịch có chín ngày các cụ hay kiêng việc lớn.", "Sáu ngày Tam Nương, ba ngày Nguyệt kỵ.", "Việc của bạn có rơi vào ngày nào không?"],
        ["Tháng 1 dương lịch có 9 ngày các cụ hay kiêng việc lớn.", "6 ngày Tam Nương, 3 ngày Nguyệt kỵ.", "Việc của bạn có rơi vào ngày nào không?"],
        "; ".join(f"{x['thu']} {dm(x['duong'])} ({x['am']} âm): {x['kieng'][0]}" for x in f["ngay"])
        + f". Tam Nương là mùng 3, 7, 13, 18, 22, 27 âm; Nguyệt kỵ là mùng 5, 14, 23 âm. Ngoài bảng còn ngày {f['duong_cong'][0]} (19 Chạp) là Dương Công kỵ nhật. Theo tục, kiêng khởi việc lớn; việc hằng ngày vẫn làm bình thường.",
        ["ngày Tam Nương tháng 1 2027", "ngày Nguyệt Kỵ", "ngày kiêng tháng 1 năm 2027", "lịch tháng 1 năm 2027"], "2026-12-30", "11:00", lane="lich", cta="Tháng này bạn có việc lớn nào? Dò thử ngày nhé.",
        kicker="CÁC CỤ HAY KIÊNG VIỆC LỚN", title_main="THÁNG 1/2027", title_gold="9 NGÀY NÊN BIẾT TRƯỚC", ngay=f["ngay"], pulse2=".t2", subfoot_text="TÍM: TAM NƯƠNG · ĐỎ: NGUYỆT KỴ")
    f = F["fs_bang2_07"]
    lab = lambda r: j(x.upper() for x in r)  # noqa: E731
    add(7, "b2_xong", "ivory", "cua", "hai_phe", "starry.mp3", "xong_dat", "Tết 2027: 3 tuổi tự xông đất, 3 tuổi nên nhờ người",
        ["Ba tuổi này tự xông đất nhà mình được, khỏi nhờ ai.", "Ba tuổi kia vướng năm Mùi, nên mời người hợp tuổi vào trước.", "Gia chủ nhà bạn ở bên nào?"],
        ["3 tuổi này tự xông đất nhà mình được, khỏi nhờ ai.", "3 tuổi kia vướng năm Mùi, nên mời người hợp tuổi vào trước.", "Gia chủ nhà bạn ở bên nào?"],
        "Tự xông được: " + "; ".join(f"{c} ({j(f['quan_he'][c])} với Mùi)" for c in f["tu_xong"]) + ". Nên nhờ người: "
        + "; ".join(f"{c} ({j(f['quan_he'][c])} với Mùi), mời {j(f['moi'][c])}" for c in f["nho_nguoi"])
        + ". Tiêu chí: tuổi gia chủ hợp chi năm Mùi thì tự xông; người được mời hợp tuổi gia chủ và không vướng chi năm. Các tuổi còn lại nên mời người hợp tuổi. Tính tuổi theo năm âm lịch.",
        ["xông đất 2027", "tuổi xông đất 2027", "tự xông đất", "gia chủ xông đất"], "2027-01-01", "15:00", cta="Gia chủ nhà bạn tuổi gì?",
        kicker="XÉT TUỔI GIA CHỦ VỚI NĂM MÙI", title_main="XÔNG ĐẤT TẾT 2027", title_gold="3 TUỔI TỰ XÔNG, 3 NHỜ NGƯỜI", title_fs=53,
        blocks=[{"lab": "TỰ XÔNG", "rows": [{"chi": c, "why": lab(f["quan_he"][c]), "years": years(c, 1956, 2003)} for c in f["tu_xong"]]},
                {"lab": "NHỜ NGƯỜI", "rows": [{"chi": c, "why": lab(f["quan_he"][c]), "years": years(c, 1956, 2003), "moi": f["moi"][c]} for c in f["nho_nguoi"]]}],
        pulse3=".mk", subfoot_text="CÁC TUỔI KHÁC: NÊN MỜI NGƯỜI HỢP TUỔI")
    f = F["fs_bang2_08"]
    q = lambda y, c: lab(f["quan_he"][y][c])  # noqa: E731
    add(8, "b2_ravao", "son", "trong", "hai_phe", "lost_time.mp3", "thai_tue", "Thái Tuế 2028: 4 tuổi bước ra, 4 tuổi bước vào",
        ["Bốn tuổi sắp ra khỏi Thái Tuế, bốn tuổi khác bước vào.", "Hết năm Mùi sang năm Thân, bảng đổi trọn cả tám tuổi.", "Tuổi bạn đang ra hay đang vào?"],
        ["4 tuổi sắp ra khỏi Thái Tuế, 4 tuổi khác bước vào.", "Hết năm Mùi sang năm Thân, bảng đổi trọn cả 8 tuổi.", "Tuổi bạn đang ra hay đang vào?"],
        "Hết năm Đinh Mùi 2027 thì ra: " + "; ".join(f"{c} ({j(f['quan_he']['2027'][c])})" for c in f["ra"]) + ". Từ Tết Mậu Thân 26/1/2028 thì vào: "
        + "; ".join(f"{c} ({j(f['quan_he']['2028'][c])})" for c in f["vao"]) + ". Phạm Thái Tuế xét năm tuổi, xung, hình, hại, phá với chi của năm. Riêng Tỵ vừa hình, phá vừa lục hợp với Thân nên các thầy thường coi là nhẹ hơn. "
        "Suốt năm 2027, bốn tuổi bên trái vẫn đang trong hạn.",
        ["Thái Tuế 2028", "Thái Tuế 2027", "năm 2028 tuổi nào hạn", "phạm Thái Tuế"], "2026-12-30", "09:00", cta="Bạn đang ở cột nào?",
        kicker="ĐINH MÙI 2027 → MẬU THÂN 2028", title_main="THÁI TUẾ 2028", title_gold="4 TUỔI RA · 4 TUỔI VÀO",
        blocks=[{"lab": "HẾT 2027 LÀ RA", "rows": [{"chi": c, "why": q("2027", c), "years": years(c, 1955, 2002)} for c in f["ra"]]},
                {"lab": "SANG 2028 LÀ VÀO", "rows": [{"chi": c, "why": q("2028", c).replace("LỤC HỢP, ", ""), "years": years(c, 1955, 2004)[:4] if c != "Thân" else years(c, 1968, 2004)} for c in f["vao"]]}],
        pulse2=".cl", subfoot_text="NĂM TUỔI, XUNG, HÌNH, HẠI, PHÁ VỚI CHI NĂM")
    f = F["fs_bang2_09"]
    add(9, "b2_tamtai", "cham", "vong", "quet", "wood_and_metal_and_water.mp3", "tam_tai", "Tam Tai 12 con giáp: ba năm của bạn là năm nào?",
        ["Mười hai con giáp, ai cũng có ba năm này.", "Tam Tai đi theo nhóm tam hợp, mười hai năm mới quay lại.", "Ba năm của tuổi bạn đã qua hay sắp tới?"],
        ["12 con giáp, ai cũng có 3 năm này.", "Tam Tai đi theo nhóm tam hợp, 12 năm mới quay lại.", "3 năm của tuổi bạn đã qua hay sắp tới?"],
        "Tam Tai giai đoạn 2025–2036: " + "; ".join(f"{j(g['chi'])}: {j(map(str, g['nam']))}" for g in f["nhom"]) + ". Năm 2027 là năm cuối của nhóm Hợi, Mão, Mùi. Tính theo năm âm lịch.",
        ["Tam Tai 2028 tuổi nào", "Tam Tai 2027", "tuổi nào bị Tam Tai", "Tam Tai 12 con giáp"], "2027-01-02", "09:00", cta="Ba năm của tuổi bạn đã qua hay sắp tới?",
        kicker="TAM TAI · 2025 ĐẾN 2036", title_main="AI CŨNG CÓ 3 NĂM NÀY", title_gold="TUỔI BẠN NĂM NÀO?", title_fs=62, nhom=f["nhom"], pulse3=".gc3", subfoot_text="KHUNG ĐỎ: NHÓM ĐANG Ở NĂM CUỐI, 2027")
    f = F["fs_bang2_10"]
    add(10, "b2_codau", "hong", "hy", "xoe", "white_lotus.mp3", "kim_lau", "Cô dâu sinh 1997–2006: cưới năm nào tránh Kim Lâu?",
        ["Cô dâu sinh chín bảy đến linh sáu, cưới năm nào không phạm Kim Lâu?", "Dò dòng năm sinh, ô xanh là năm không phạm.", "Năm hai không hai bảy, tuổi bạn có ô xanh không?"],
        ["Cô dâu sinh 1997 đến 2006, cưới năm nào không phạm Kim Lâu?", "Dò dòng năm sinh, ô xanh là năm không phạm.", "Năm 2027, tuổi bạn có ô xanh không?"],
        "Năm không phạm Kim Lâu trong khoảng 2027–2031, theo năm sinh cô dâu: " + "; ".join(f"{y}: {j(map(str, v))}" for y, v in f["khong_pham"].items())
        + ". Cách tính: tuổi mụ = năm cưới trừ năm sinh cộng 1, chia 9 dư 1, 3, 6, 8 là phạm. Năm sinh và năm cưới tính theo âm lịch. Bảng chỉ xét Kim Lâu, chưa xét tuổi chú rể và ngày cưới. Gặp năm phạm, nhiều nhà vẫn cưới theo cách riêng của gia đình như chọn ngày sau Đông chí hoặc xin dâu hai lần.",
        ["tuổi cưới 2027", "Kim Lâu 2027", "Kim Lâu 2028", "xem tuổi cưới"], "2027-01-03", "15:00", lane="nam_sinh_menh", hook="search_intent", cta="Cô dâu sinh năm nào? Dò rồi kể nhé.",
        kicker="KIM LÂU TÍNH THEO TUỔI MỤ NĂM CƯỚI", title_main="CÔ DÂU 1997–2006", title_gold="CƯỚI NĂM NÀO?", bang=f["khong_pham"], pulse2=".ce.ok", subfoot_text="Ô XANH: NĂM CƯỚI KHÔNG PHẠM KIM LÂU")
    return items


# ================================================================== SOÁT CHỮ TRÊN HTML
def verify(plan: list[dict], F: dict) -> None:
    disk = json.loads(FACTS_FILE.read_text(encoding="utf-8"))
    assert disk == F, "facts trên đĩa khác lần tính lại"
    for it in plan:
        rid, f, n = it["id"], disk[it["id"]], int(it["id"][-2:])
        h = (B.COMP / f"_tb_{rid}.html").read_text(encoding="utf-8").split('<div id="board">')[1].split('<div id="subfoot">')[0]
        blocks = re.split(r'(?=<div class="[^"]*\brv\b)', h)[1:]
        txt = [" ".join(re.sub(r"<[^>]+>", " ", b).split()) for b in blocks]
        if n == 1:
            want = [f"{dm(x['duong'])} {x['thu']} {x['am'].split('/')[0]} Chạp xung {x['xung']} " + " ".join(f"{CHI[g]} {HOURS[g]}" for g in x["gio_ngay"]) for x in f["ngay"]]
            txt = [t.replace(" SAU LỄ ÔNG TÁO", "") for t in txt]
        elif n == 2:
            want = [f"{THANG[r['thang'] - 1]} {dm(r['mung1'])} {dm(r['ram'])}{' /2028' if r['ram'][:4] == '2028' else ''} {r['thu']}" for r in f["ram"]]
        elif n == 3:
            want = [f"{c} {' · '.join(v['tam hợp'])} {v['lục hợp'][0]} {v['xung'][0]} {v['hại'][0]}" for c, v in f["bang"].items()]
        elif n == 4:
            want = [f"{r['nam']} {dm(r['tet'])} {r['truoc']} {r['tu']}" for r in f["nam"]]
        elif n == 5:
            want = [f"{x['am'].split('/')[0]} Chạp {dm(x['duong'])} {x['thu']}" + {"23/12": " TIỄN ÔNG TÁO", "29/12": " GIAO THỪA"}.get(x["am"], "") for x in f["ngay"]]
        elif n == 6:
            want = [f"{x['thu']} {dm(x['duong'])} {x['am']} âm {x['kieng'][0]}" for x in f["ngay"]]
        elif n == 7:
            ys = {c: "{} · {} {} · {}".format(*[y for y in range(1956, 2004) if (y - 4) % 12 == CHI.index(c)]) for c in CHI}
            want = [f"{c} {', '.join(f['quan_he'][c]).upper()} {ys[c]} Khỏi nhờ ai" for c in f["tu_xong"]] + [f"{c} {', '.join(f['quan_he'][c]).upper()} {ys[c]} Mời {', '.join(f['moi'][c])}" for c in f["nho_nguoi"]]
            txt = [t.replace(" 3 NHỜ NGƯỜI", "") for t in txt]
        elif n == 8:
            txt = [t.replace(" SANG 2028 LÀ VÀO", "") for t in txt]
            want = []
            for y, cs in (("2027", f["ra"]), ("2028", f["vao"])):
                for c in cs:
                    k = len(want)
                    yrs = [int(v) for v in re.findall(r"\b(?:19|20)\d\d\b", txt[k])]
                    assert len(yrs) == 4 and all((v - 4) % 12 == CHI.index(c) for v in yrs) and yrs == list(range(yrs[0], yrs[0] + 48, 12)), (c, yrs)
                    why = ", ".join(r for r in f["quan_he"][y][c] if r != "lục hợp").upper()
                    want.append(f"{c} {why} {yrs[0]} · {yrs[1]} {yrs[2]} · {yrs[3]}")
        elif n == 9:
            want = [" ".join(g["chi"]) + " " + " · ".join(map(str, g["nam"])) for g in f["nhom"]]
        else:
            want = list(f["khong_pham"])
            for b, (y, good) in zip(blocks, f["khong_pham"].items(), strict=True):
                assert [int(a) for a in re.findall(r'class="ce ok" data-a="(\d+)"', b)] == good, (y, good)
                assert len(re.findall(r'class="ce ', b)) == 5
        assert txt == want, (rid, [x for x in zip(txt, want) if x[0] != x[1]][:2], len(txt), len(want))
        print(f"  {rid}: {len(want)} hàng/thẻ khớp facts")


def write_packaging(plan: list[dict]) -> None:
    G.write_packaging(plan)
    for it in plan:
        p = PKG / f"{it['id']}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        d["cta"] = it["cta"]
        d["gio_du_kien_vn"] = f"{it['day']} {it['slot']}"  # chỉ gợi ý; Lead điền day/slot (UTC) khi hẹn
        d["insight"] = f"{it['title'].rstrip('?')}{'?' if it['title'].endswith('?') else '.'} {it['pkg_note']} Kiến thức truyền thống, để tham khảo."
        d["hashtags"] = ["#Shorts", "#phongthuy", *{"lich_2027": ["#lichvannien", "#lich2027"], "lich_tet": ["#tet2027", "#lich2027"], "ban_tho": ["#tet2027", "#bantho"], "ngay_kieng": ["#lich2027", "#tamnuong"],
                         "hop_xung": ["#12congiap", "#tuvi"], "sinh_dau_nam": ["#12congiap", "#tuvi"], "xong_dat": ["#xongdat", "#tet2027"], "thai_tue": ["#thaitue", "#12congiap"],
                         "tam_tai": ["#tamtai", "#12congiap"], "kim_lau": ["#kimlau", "#cuoihoi"]}[it["topic_family"]]]
        p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def check_repeat(plan: list[dict]) -> None:
    """Câu có (thời lượng - 0,35 s)/số tiếng > 1,6 lần trung vị: nghi TTS đọc lặp, nghe lại."""
    from statistics import median
    R = []
    for it in plan:
        p = RENDER_DIR / f"{it['id']}.json"
        if p.exists():
            for s, tx in zip(json.loads(p.read_text(encoding="utf-8"))["segments"], it["script"], strict=True):
                R.append(((s["end"] - s["start"] - .35) / len(tx.split()), it["id"], tx))
    if not R:                                                # chưa render bài nào
        return
    m = median(r[0] for r in R)
    for v, i, tx in sorted(R, reverse=True)[:5]:
        print(f"  nhịp {v / m:.2f}x {'NGHI LẶP' if v > 1.6 * m else 'ổn'} {i} | {tx}")


def sheet(it: dict) -> Path:
    """Tờ khung từng bài: khung 0, giữa mỗi câu, khung cuối."""
    from PIL import Image
    rid, mp4 = it["id"], RENDER_DIR / f"{it['id']}.mp4"
    seg = json.loads((RENDER_DIR / f"{rid}.json").read_text(encoding="utf-8"))["segments"]
    dur = json.loads((RENDER_DIR / f"{rid}.render.json").read_text(encoding="utf-8"))["duration_s"]
    ts = [0.0, 0.5] + [(s["start"] + s["end"]) / 2 for s in seg] + [dur - .2]
    ims = [G.grab(mp4, x, 540) for x in ts]
    W = Image.new("RGB", (len(ims) * 546, 960), "white")
    for i, im in enumerate(ims):
        W.paste(im, (i * 546, 0))
    p = OUT / f"{rid}_sheet.jpg"
    W.save(p, quality=88)
    return p


def main() -> int:
    ap = argparse.ArgumentParser()
    for x in ("--html", "--render", "--force", "--verify"):
        ap.add_argument(x, action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    F = compute()
    plan = build_all(F)
    G.lint(plan)
    if a.html or a.render:
        FACTS_FILE.write_text(json.dumps(F, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        T.keep_hold(plan, PLAN_FILE)
        PLAN_FILE.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        write_packaging(plan)
    want = [it for it in plan if not a.only or it["id"] in a.only.split(",")]
    if a.html:
        for it in want:
            segs = [{"start": .1 + i * 3, "end": 3 + i * 3, "text": s} for i, s in enumerate(it["display_script"])]
            (B.COMP / f"_tb_{it['id']}.html").write_text(DEV[it["style"]](it, 12.5, segs), encoding="utf-8")
    bad: list[str] = []
    if a.render:
        for it in want:
            if shutil.disk_usage("/").free < 4e9:
                raise SystemExit("DỪNG: đĩa dưới 4 GB")
            if a.force:
                G.trash(RENDER_DIR / f"{it['id']}.mp4")
                txt = RENDER_DIR / f"{it['id']}.txt"
                if txt.exists() and txt.read_text(encoding="utf-8").split("\n")[:-1] != it["script"]:
                    G.trash(RENDER_DIR / f"{it['id']}.wav")
            try:
                B.render_one(it)
            except (AssertionError, subprocess.SubprocessError) as e:
                print(f"[{it['id']}] LỖI: {str(e)[:900]}", flush=True)
                bad.append(it["id"])
                continue
            T.normalize_loudness(it)
            T.publish_to_out(it)
            print("tờ khung:", sheet(it), flush=True)
        print("CHƯA ĐẠT:", bad or "không có")
    if a.html or a.render or a.verify:
        verify([it for it in want if it["id"] not in bad], F)
        check_repeat(plan)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

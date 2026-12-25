"""16 Short FS "bảng nhiều tuổi / lịch" lô 3 (24/12/2026): thay 33 bài "chia từng tuổi" đã gỡ lịch tháng 1/2027.

Mỗi bài một bảng cho nhiều tuổi hoặc cả dải năm sinh; bảng đứng yên, đọc được ngay khung 0. Bốn bài (04, 08, 11, 12) có đọc lời
giảng 25-35 giây để so với bảng 11-14 giây. Khung, nền, kiểm chữ và hai cách tính số liệu dùng lại build_fs_bang2.

    .venv/bin/python builders/short/build_fs_bang3.py --html
    .venv/bin/python builders/short/build_fs_bang3.py --render [--only id,id] [--force]
    .venv/bin/python builders/short/build_fs_bang3.py --verify
"""
from __future__ import annotations

import argparse
import datetime as dt
import inspect
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_fs_bang2 as M  # noqa: E402

G, T, B, A, K, H, TY, I = M.G, M.T, M.B, M.A, M.K, M.H, M.TY, M.I
ROOT, FS, OUT, PKG, CHI, HOURS, BAD = M.ROOT, M.FS, M.OUT, M.PKG, M.CHI, M.HOURS, M.BAD
D, dm, day, span, rels, years, head = M.D, M.dm, M.day, M.span, M.rels, M.years, M.head
BATCH = "fs_bang3_1224"
PLAN_FILE = FS / f"plan_{BATCH}.json"
FACTS_FILE = FS / "research" / "fs_bang3_facts.json"
RENDER_DIR = T.GROK / "render_fs_bang3"
RENDER_DIR.mkdir(parents=True, exist_ok=True)
M.RENDER_DIR = G.RENDER_DIR = B.RENDER_DIR = B.ROOT_RENDER_DIR = T.RENDER_DIR = RENDER_DIR
M.PLAN_FILE = B.PLAN_FILE = T.PLAN_FILE = PLAN_FILE
M.FACTS_FILE_BANG2, M.FACTS_FILE = M.FACTS_FILE, FACTS_FILE
B.BATCH = T.BATCH = BATCH
GOOD = {"tam hợp", "lục hợp"}


def side(r) -> int:
    return G.side(list(r))


def _render_long():
    """render_one của shortbuild/fs_bang.py với trần 38 s cho bài đọc lời (chỉ đổi hai hằng số, không sửa engine)."""
    src = inspect.getsource(B.render_one)
    for a, b, n in (("16.0", "38.0", 2), ("13.0", "34.8", 1)):
        assert src.count(a) == n, (a, src.count(a))
        src = src.replace(a, b)
    ns = B.__dict__.copy()
    exec(compile(src, "render_long", "exec"), ns)  # noqa: S102
    return ns["render_one"]


# ================================================================== SỐ LIỆU
def compute() -> dict:
    F: dict = {"lenh": ".venv/bin/python builders/short/build_fs_bang3.py --html", "cach_a": "fs_calendar (hoàng đạo theo THÁNG ÂM)",
               "cach_b": "hoangdao_indep_check.py (Meeus) + công thức số học trên chi (build_fs_bang2.rels_b/day_b)", "ket_qua": "mọi ô assert A == B; lệch là dừng"}
    key = lambda n: f"fs_bang3_{n:02d}"  # noqa: E731
    yr = {c: rels(c, "Mùi") for c in CHI}
    # 1 gia chủ mời ai
    md = (G.RES / "fs_xongdat2027" / "tables.md").read_text(encoding="utf-8").split("## Ba tuổi")[0]
    L = {m[1]: [x.strip() for x in m[0].strip().strip("|").split("|")] for m in re.finditer(r"^\| (\S+) \|.*\|$", md, re.M)}
    ten = lambda s: [x.strip() for x in s.split(",") if x.strip() != "—"]  # noqa: E731
    moi = {}
    for c in CHI:
        ok = [q for q in CHI if GOOD & set(rels(c, q)) and not set(BAD) & set(yr[q])]
        moi[c] = {"tron": [q for q in ok if GOOD & set(yr[q])], "duoc": [q for q in ok if not GOOD & set(yr[q])]}
        long_t, long_d = ten(L[c][1]), ten(L[c][2])
        assert set(moi[c]["tron"]) == set(long_t) and set(moi[c]["duoc"]) >= set(long_d), (c, moi[c], L[c])
        moi[c] = {"tron": long_t, "duoc": long_d, "bo_vi_long_loai": sorted(set(moi[c]["duoc"]) - set(long_d))}
        assert 1 <= len(long_t + long_d) <= 3
    F[key(1)] = {"cach_tinh": "Tuổi mời: tam hợp hoặc lục hợp với chi gia chủ và không xung, hình, hại, phá với chi năm Mùi. 'tron' = hợp thêm cả chi năm Mùi. "
                 "Lấy đúng bảng tóm tắt Long fs_xongdat2027/tables.md; tính lại bằng quan hệ chi thì mọi tuổi trong bảng Long đều đạt.", "moi": moi}
    # 2 hai nửa năm
    ms = [G.month_info(2027, m)["chi"] for m in range(1, 13)]
    assert ms == [I.CHI[(m + 1) % 12] for m in range(1, 13)]
    v = {c: [side(rels(c, x)) for x in ms] for c in CHI}
    a, b = {c: sum(v[c][:6]) for c in CHI}, {c: sum(v[c][6:]) for c in CHI}
    dau, cuoi = [c for c in CHI if a[c] > 0 > b[c]], [c for c in CHI if b[c] > 0 > a[c]]
    assert (len(dau), len(cuoi)) == (5, 4)
    F[key(2)] = {"cach_tinh": "Mỗi tháng âm: có tam/lục hợp với chi tháng +1, chỉ vướng xung/hình/hại/phá -1, còn lại 0 (cùng quy tắc fs_bang_05). Cộng tháng 1–6 và 7–12. "
                 "'Lên đầu năm' = nửa đầu dương, nửa cuối âm; 'lên cuối năm' = ngược lại; còn lại là đều đều.", "chi_thang": ms, "thang": v, "nua_dau": a, "nua_cuoi": b,
                 "dau_nam": dau, "cuoi_nam": cuoi, "deu": [c for c in CHI if c not in dau + cuoi]}
    # 3 ông Táo
    ds = [day(d) for d in span(D(2027, 1, 24), D(2027, 1, 30))]
    assert [x["am"] for x in ds] == [f"{i}/12" for i in range(17, 24)] and sum(x["hoang"] for x in ds) == 3
    F[key(3)] = {"cach_tinh": "Hoàng/hắc đạo theo tháng âm; ngày kiêng Tam Nương, Nguyệt kỵ, Dương Công.", "ngay": ds}
    # 4 sinh con
    F[key(4)] = {"cach_tinh": "Quan hệ chi bố/mẹ với chi năm Mùi (6/2/2027–25/1/2028) và Thân (từ 26/1/2028).", "bang": {c: {"mui": yr[c], "than": rels(c, "Thân")} for c in CHI}}
    t28 = D(*reversed(A.lunar2solar(1, 1, 2028, 0)[:3]))
    assert t28 == M.tet_b(2028) == D(2028, 1, 26)
    F[key(4)]["hop_mui"] = [c for c in CHI if side(yr[c]) > 0]
    F[key(4)]["hop_than"] = [c for c in CHI if side(rels(c, "Thân")) > 0]
    assert (F[key(4)]["hop_mui"], F[key(4)]["hop_than"]) == (["Mão", "Ngọ", "Hợi"], ["Tý", "Thìn", "Tỵ"])
    # 5 + 13 tháng 2
    ds = [day(d) for d in span(D(2027, 2, 1), D(2027, 2, 28))]
    for x in ds:
        d = D.fromisoformat(x["duong"])
        x["truc"] = H.day_data(d)["truc"]
        assert x["truc"] == I.TRUC[((I.jdn(d) + 1) % 12 - I.tiet_chi(d)) % 12]
        x["tiet_khi_cung_hoang"] = bool(G.N.fact(d)["hoang"])
    nha = [x for x in ds if x["hoang"] and x["tiet_khi_cung_hoang"] and not x["kieng"] and x["truc"] in ("Thành", "Khai")]
    assert [dm(x["duong"]) for x in nha] == ["1/2", "14/2", "24/2", "26/2"]
    F[key(5)] = {"cach_tinh": "Hoàng đạo (cả tháng âm lẫn tiết khí), không Tam Nương/Nguyệt kỵ/Dương Công, trực Thành hoặc Khai (cùng luật làn ngày làm nhà). Giờ hoàng đạo 5–19h.",
                 "ngay": [{**x, "gio_ngay": [g for g in x["gio"] if 3 <= g <= 9]} for x in nha]}
    dep, kieng = [x for x in ds if x["hoang"] and not x["kieng"]], [x for x in ds if x["kieng"]]
    assert (len(dep), len(kieng)) == (11, 9) and ds[0]["thu"] == "Thứ Hai"
    F[key(13)] = {"cach_tinh": "Đẹp = hoàng đạo theo tháng âm và không ngày kiêng. Kiêng = Tam Nương, Nguyệt kỵ, Dương Công. 4/2 và 5/2 tính theo tiết khí thì khác.", "ngay": ds,
                  "dep": [x["duong"] for x in dep], "kieng": [x["duong"] for x in kieng]}
    # 6 cặp
    prs = lambda n: [[CHI[i], CHI[j]] for i in range(12) for j in range(i + 1, 12) if n in rels(CHI[i], CHI[j])]  # noqa: E731
    F[key(6)] = {"cach_tinh": "Lục hợp: tổng thứ tự chi chia 12 dư 1 (Tý = 0). Lục xung: cách nhau 6 chi.", "hop": prs("lục hợp"), "xung": prs("xung")}
    assert len(F[key(6)]["hop"]) == len(F[key(6)]["xung"]) == 6 and len({c for p in F[key(6)]["hop"] for c in p}) == 12
    # 7 Chạp -> Giêng
    q = {c: (rels(c, "Sửu"), rels(c, "Dần")) for c in CHI}
    up = [c for c in CHI if side(q[c][1]) > 0 and side(q[c][1]) > side(q[c][0])]
    dn = [c for c in CHI if side(q[c][1]) < side(q[c][0])]
    assert set(up) == {"Ngọ", "Tuất", "Hợi"} and set(dn) == {"Tý", "Tỵ", "Thân", "Dậu"}
    F[key(7)] = {"cach_tinh": "So quan hệ chi tuổi với tháng Chạp (Tân Sửu) và tháng Giêng (Nhâm Dần). Lên = vào tháng hợp. Chững = rời tháng hợp hoặc vào tháng vướng. "
                 "Khớp fs_bang_01, fs_bang_02.", "bang": {c: list(q[c]) for c in CHI}, "len": ["Ngọ", "Tuất", "Hợi"], "chung": ["Thân", "Tỵ", "Tý", "Dậu"]}
    # 8 Kim Lâu theo tuổi mụ
    ages = list(range(19, 73))
    ph = [n for n in ages if n % 9 in TY.KIM_LAU]
    assert ph == [n for n in ages if (n // 10 + n % 10 - 1) % 9 + 1 in (1, 3, 6, 8)] and (len(ph), len(ages) - len(ph)) == (24, 30)
    assert not any(n in ph and n + 1 in ph for n in ages)
    F[key(8)] = {"cach_tinh": "Tuổi mụ chia 9 dư 1, 3, 6, 8 là Kim Lâu; cách B cộng hai chữ số. Không có hai tuổi liền nhau cùng phạm.", "khoang": [19, 72], "pham": ph}
    # 9 giờ sinh
    F[key(9)] = {"cach_tinh": "Mỗi giờ chi dài 2 giờ, giờ Tý bắt đầu 23h.", "gio": {c: HOURS[i] for i, c in enumerate(CHI)}}
    assert [tuple(H.GIO_HOURS_MAP[i]) for i in range(12)] == [((23 + 2 * i) % 24, (1 + 2 * i) % 24) for i in range(12)]
    assert all(HOURS[i] == f"{x}–{y}h" for i, (x, y) in H.GIO_HOURS_MAP.items())
    # 10 Tam Tai 2028
    ra, vao = ["Hợi", "Mão", "Mùi"], ["Dần", "Ngọ", "Tuất"]
    for y, g in ((2027, ra), (2028, vao)):
        yc = K.can_chi(y)[1]
        assert {c for c in CHI if yc in TY.tam_tai_years(c)} == set(g) == {c for c in CHI if (CHI.index(yc) - (min(CHI.index(c) % 4 + 4 * k for k in range(3) if (CHI.index(c) % 4 + 4 * k) in (2, 5, 8, 11)) + 6)) % 12 < 3}
    assert not any(K.can_chi(y)[1] in TY.tam_tai_years("Hợi") for y in range(2028, 2037)) and K.can_chi(2037)[1] in TY.tam_tai_years("Hợi")
    F[key(10)] = {"cach_tinh": "Nhóm Hợi Mão Mùi gặp Tam Tai 2025–2027, nghỉ 2028–2036; nhóm Dần Ngọ Tuất gặp 2028–2030.", "ra": ra, "vao": vao}
    # 11 vợ chồng cách tuổi
    gap = {d: [sorted(set(rels(CHI[i], CHI[(i + d) % 12]))) for i in range(12)] for d in range(1, 12)}
    assert all("tam hợp" in r for d in (4, 8) for r in gap[d]) and all("xung" in r for r in gap[6]) and all(not r for d in (2, 10) for r in gap[d])
    F[key(11)] = {"cach_tinh": "Xét cả 12 cặp chi cho mỗi khoảng cách d (năm âm).", "gop": {"4 · 8": ["tam hợp"], "6": ["xung"], "12": [], "2 · 10": [],
                  "3 · 9": sorted({x for d in (3, 9) for r in gap[d] for x in r}), "1 · 5 · 7 · 11": sorted({x for d in (1, 5, 7, 11) for r in gap[d] for x in r})},
                  "bang": {str(d): r for d, r in gap.items()}}
    # 12 giờ xuất hành mùng 1
    m1 = day(D(2027, 2, 6))
    old = json.loads(G.FACTS_FILE.read_text(encoding="utf-8"))["fs_bang_10"]["tuoi"]
    gio = []
    for g in m1["gio"]:
        c = CHI[g]
        hop = [x for x in CHI if x != "Tuất" and x != c and GOOD & set(rels(x, c))]
        assert hop == [x for x in CHI if x != "Tuất" and any(s.startswith(c + " ") for s in old[x]["gio"])], (c, hop)
        gio.append({"gio": c, "khung": HOURS[g], "hop": hop, "xung": CHI[(g + 6) % 12]})
    assert {x for r in gio for x in r["hop"]} == set(CHI) - {"Tuất"}
    F[key(12)] = {"cach_tinh": "Sáu giờ hoàng đạo ngày mùng 1 (6/2/2027, Bính Thìn); tuổi hợp = tam/lục hợp với chi giờ, khớp fs_bang_10. Tuất xung ngày Thìn nên đi mùng 2.", "gio": gio}
    # 14 mốc 49, 53
    F[key(14)] = {"cach_tinh": "Tuổi mụ n rơi vào năm sinh + n − 1.", "nam": [{"sinh": y, "49": next(a for a in range(2000, 2060) if TY.tuoi(y, a) == 49),
                  "53": next(a for a in range(2000, 2060) if TY.tuoi(y, a) == 53)} for y in range(1975, 1987)]}
    assert all(r["49"] == r["sinh"] + 48 and r["53"] == r["sinh"] + 52 for r in F[key(14)]["nam"])
    # 15 làm nhà
    def du(y, at):
        r = TY.year_row(y, at)
        a_ = not r["kim_lau"] and not r["hoang_oc_xau"] and not r["tam_tai"]
        n = at - y + 1
        ho = (n // 10 + n % 10) % 6            # đếm Hoang Ốc: 1 Nhất Cát, 2 Nhì Nghi, 3 Địa Sát, 4 Tấn Tài, 5 Thọ Tử, 0 Hoang Ốc
        s = (CHI.index(K.can_chi(y)[1]) % 4)
        start = {0: 2, 1: 11, 2: 8, 3: 5}[s]   # Thân Tý Thìn -> Dần; Tỵ Dậu Sửu -> Hợi; Dần Ngọ Tuất -> Thân; Hợi Mão Mùi -> Tỵ
        b_ = (n // 10 + n % 10 - 1) % 9 + 1 not in (1, 3, 6, 8) and ho in (1, 2, 4) and (at - 4 - start) % 12 >= 3
        assert a_ == b_, (y, at, r, ho)
        return a_
    d27, d28 = [y for y in range(1955, 2006) if du(y, 2027)], [y for y in range(1955, 2006) if du(y, 2028)]
    old13 = json.loads((FS / "plan_f48.json").read_text(encoding="utf-8"))
    ref = [int(x) for x in re.findall(r"\b(?:19|20)\d\d\b", next(r for r in old13 if "13 năm sinh" in r["title"])["insight"].split("Tam Tai:")[1])]
    assert [y for y in ref if 1955 <= y <= 2005] == d27
    F[key(15)] = {"cach_tinh": "Đủ tuổi = không phạm Kim Lâu, Hoang Ốc (Địa Sát, Thọ Tử, Hoang Ốc), Tam Tai trong năm làm nhà; tuổi mụ. Năm sinh 1955–2005. Năm 2027 khớp bài f48_c.",
                  "2027": d27, "2028": d28, "ca_hai": [y for y in d27 if y in d28]}
    # 16 mùng 6 – rằm
    F[key(16)] = {"cach_tinh": "Ngày âm, dương, thứ.", "ngay": [day(d) for d in span(D(2027, 2, 11), D(2027, 2, 20))]}
    assert [x["am"] for x in F[key(16)]["ngay"]] == [f"{i}/1" for i in range(6, 16)]
    return json.loads(json.dumps(F, ensure_ascii=False))


# ================================================================== NỀN MỚI
_scene2 = M.scene


def scene(t: dict, gold: str) -> str:
    k = t["nen"]
    base = mv = None
    if k == "song":        # sóng cổ
        arcs = lambda x, y, c, o: "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{c}" stroke-width="7" opacity="{o}"/>' for r in (30, 58, 86, 112))  # noqa: E731
        base = ""
        for j in range(5):
            y = 1690 + j * 62
            base += f'<g>{"".join(f"""<circle cx="{x}" cy="{y}" r="118" fill="#0a3444"/>""" + arcs(x, y, gold, .22 + j * .1) for x in range(-60 + (j % 2) * 118, 1200, 236))}</g>'
        mv = M._cloud(170, 250, .9, gold, .15) + M._cloud(900, 220, 1.0, gold, .15)
    elif k == "sao":       # chòm sao + trăng non
        pts = [(90, 1640), (230, 1700), (330, 1660), (450, 1745), (600, 1735), (640, 1840), (480, 1850)]
        base = f'<polyline points="{" ".join(f"{x},{y}" for x, y in pts + [pts[3]])}" fill="none" stroke="{gold}" stroke-width="4" opacity=".55"/>'
        base += "".join(f'<circle cx="{x}" cy="{y}" r="26" fill="{gold}" opacity=".25" filter="url(#bs)"/><circle cx="{x}" cy="{y}" r="10" fill="{gold}"/>' for x, y in pts)
        base += f'<circle cx="860" cy="1740" r="92" fill="{gold}" opacity=".85"/><circle cx="902" cy="1712" r="86" fill="{"#05141c" if t["theme"] == "cham" else "#0a1328"}"/>'
        mv = "".join(f'<path transform="translate({(i * 211 + 70) % 1040} {(i * 173) % 300 + (1600 if i % 2 else 30)}) scale({.5 + i % 3 * .25})" d="M0,-16 L4,-4 L16,0 L4,4 L0,16 L-4,4 L-16,0 L-4,-4 Z" fill="{gold}" opacity=".5"/>' for i in range(18))
    elif k == "tre":       # tre
        def cay(x, w, c, o):
            return "".join(f'<rect x="{x}" y="{y}" width="{w}" height="98" rx="8" fill="{c}" opacity="{o}"/>' for y in range(1590, 1930, 104))

        def la(x, y, s, r, c, o):
            return f'<g transform="translate({x} {y}) rotate({r}) scale({s})" fill="{c}" opacity="{o}"><path d="M0,0 C30,-26 110,-30 170,0 C110,16 40,16 0,0 Z"/><path d="M0,0 C14,-46 60,-100 118,-122 C96,-60 50,-14 0,0 Z"/><path d="M0,0 C40,18 86,64 104,120 C54,92 14,46 0,0 Z"/></g>'
        base = cay(70, 40, "#3fa36f", .75) + cay(150, 26, "#2c8a5a", .6) + cay(900, 42, "#3fa36f", .75) + cay(985, 26, "#2c8a5a", .6)
        mv = la(110, 1730, 1.0, 8, "#58c088", .8) + la(100, 1840, 1.0, -14, "#3fa36f", .8) + la(905, 1740, 1.0, 172, "#58c088", .8) + la(915, 1850, 1.0, 194, "#3fa36f", .8)
    elif k == "quat":      # quạt giấy
        ribs = "".join(f'<path transform="rotate({a})" d="M0,-90 V-330" stroke="#8a3a1c" stroke-width="7"/>' for a in range(-70, 71, 14))
        fan = f'<path d="M-310,-113 A330,330 0 0 1 310,-113 L122,-44 A130,130 0 0 0 -122,-44 Z" fill="#c9553d"/><path d="M-310,-113 A330,330 0 0 1 310,-113" fill="none" stroke="{gold}" stroke-width="9"/>'
        base = f'<g transform="translate(510 1990)" opacity=".92">{fan}{ribs}{M._flower(-120, -225, 1.3, "#f3c0b4", 1)}{M._flower(20, -262, 1.6, "#f9ddd3", 1)}{M._flower(150, -205, 1.1, "#f3c0b4", 1)}<circle r="22" fill="{gold}"/></g>'
        mv = M._cloud(140, 1700, .9, gold, .35) + M._cloud(900, 1690, .9, gold, .35)
    if base is None:
        return _scene2(t, gold)
    # mượn khung svg của lô 2 rồi thay ruột
    html = _scene2({**t, "nen": "trang"}, gold)
    i = html.index('<circle cx="500"')
    return html[:i] + base + f'<g id="mv">{mv}</g></svg>'


M.scene = scene

# ================================================================== THIẾT BỊ
def shell(t: dict, dur: float, segs: list[dict], css: str, body: str) -> str:
    """Khung lô 2 + viền sáng quanh hàng đang được nhắc tới (focus: {số câu: selector}) cho bài đọc lời."""
    html = M.shell(t, dur, segs, css, body)
    gold = M.TH[t["theme"]][3]
    js = "".join(f'document.querySelectorAll({json.dumps(q)}).forEach((el) => {{ tl.to(el, {{ boxShadow: "0 0 0 7px {gold}, 0 0 34px 8px {gold}", duration: .3 }}, {segs[int(i)]["start"] + .15:.2f})'
                 f'.to(el, {{ boxShadow: "0 0 0 0px {gold}, 0 0 0px 0px {gold}", duration: .3 }}, {segs[int(i)]["end"] - .05:.2f}); }});' for i, q in t.get("focus", {}).items())
    assert html.count("})();</script>") == 1
    return html.replace("})();</script>", js + "\n})();</script>")


ROWCSS = M.ROWCSS
pill = lambda s, k, x="": f'<span class="pill {k} {x}">{s}</span>'  # noqa: E731
KLS = {1: "hop", 0: "thuong", -1: "xau"}


def lab_rel(r) -> str:
    g = [G.SHORT_REL[x] for x in r if x in GOOD]
    b = [G.SHORT_REL[x] for x in r if x in BAD]
    return ", ".join(g) + (f" ({', '.join(b)})" if g and b else "") or ", ".join(b) or "BÌNH"


def d_giachu(t, dur, segs):
    out = ""
    for c, m in t["moi"].items():
        chips = "".join(pill(q, "hop", "gx tr") for q in m["tron"]) + "".join(pill(q, "hop", "gx") for q in m["duoc"])
        out += f'<div class="gh rv" data-chi="{c}"><div class="lt"><small>NHÀ</small><div class="chi">{c}</div></div><div class="ch">{chips}</div></div>'
    css = """
    .g12 { display: grid; grid-template-columns: 1fr 1fr; grid-auto-rows: 1fr; gap: 14px 16px; height: 1056px; }
    .gh { display: grid; grid-template-columns: 154px 1fr; align-items: center; border-radius: 22px; background: CELL; border: 2px solid GOLD; } .lt { text-align: center; } .lt small { font-size: 28px; font-weight: 800; color: GOLD; letter-spacing: .08em; }
    .gh .chi { font-size: 55px; line-height: 1.12; } .ch { display: flex; flex-wrap: wrap; gap: 8px; padding-right: 10px; } .gx { font-size: 40px; padding: 3px 0 9px; width: 116px; border-radius: 14px; border: 5px solid transparent; } .tr { border-color: GOLD; }"""
    return shell(t, dur, segs, css, f'<div class="g12">{out}</div>')


def d_nhiet(t, dur, segs):
    out = '<div class="nh"><div></div>' + "".join(f"<div>{m}</div>" for m in range(1, 13)) + "</div>"
    for lab, k, cs in t["nhom"]:
        out += f'<div class="lab {k} nl">{lab}</div>'
        for c in cs:
            cells = "".join(f'<div class="ce s{v}{" gap" if i == 6 else ""}"></div>' for i, v in enumerate(t["thang"][c]))
            out += f'<div class="nr rv" data-chi="{c}"><div class="chi">{c}</div>{cells}</div>'
    css = """
    .nh, .nr { display: grid; grid-template-columns: 172px repeat(12, 1fr); gap: 6px; align-items: center; } .nh { font-size: 32px; font-weight: 900; color: GOLD; text-align: center; height: 40px; }
    .nl { height: 54px; border-radius: 14px; font-size: 34px; display: flex; align-items: center; justify-content: center; } .thuong.nl { border: 2px solid GOLD; }
    .nr { height: 60px; } .nr .chi { font-size: 50px; text-align: center; line-height: 1.15; } .ce { height: 54px; border-radius: 10px; } .s1 { background: #2fae6d; } .s0 { background: rgba(255,255,255,.13); } .s-1 { background: #c8402f; }"""
    return shell(t, dur, segs, css, out)


def d_tao(t, dur, segs):
    out = ""
    for x in t["ngay"]:
        k = "hd" if x["hoang"] else "hh"
        k += " chinh" if x["am"] == "23/12" else ""
        note = x["kieng"][0] if x["kieng"] else ("Tiễn ông Táo" if x["am"] == "23/12" else "")
        note = "LỄ CHÍNH" if x["am"] == "23/12" else note
        out += (f'<div class="tr7 rv {k}" data-d="{x["duong"]}"><div class="ic"></div><div class="d1">{dm(x["duong"])}</div><div class="d2">{x["thu"]}<i>{x["am"].split("/")[0]} Chạp</i></div>'
                f'<div class="d3">{"HOÀNG ĐẠO" if x["hoang"] else "HẮC ĐẠO"}{f"<i>{note}</i>" if note else ""}</div></div>')
    css = """
    .tr7 { height: 138px; display: grid; grid-template-columns: 96px 196px 232px 1fr; align-items: center; border-radius: 24px; background: CELL; border: 3px solid GOLD; } .hh { border-color: rgba(255,255,255,.28); } .chinh { border: 7px solid GOLD; background: #7a1a10; }
    .ic { width: 56px; height: 56px; border-radius: 50%; margin: 0 auto; } .hd .ic { background: GOLD; box-shadow: 0 0 26px 6px GOLD; } .hh .ic { background: #1a0b02; border: 4px solid #b9a48a; }
    .d1 { font-size: 72px; font-weight: 900; color: INK; text-align: center; line-height: 1.2; } .d2 { font-size: 40px; font-weight: 900; color: INK; text-align: center; line-height: 1.25; } .tr7 i { display: block; font-style: normal; font-size: 34px; font-weight: 800; color: #ffd9a8; line-height: 1.25; }
    .d3 { font-size: 42px; font-weight: 900; text-align: center; line-height: 1.25; } .hd .d3 { color: GOLD; } .hh .d3 { color: #e6d8c6; }"""
    return shell(t, dur, segs, css, out)


def d_sinhcon(t, dur, segs):
    w = "176px minmax(0,1fr) minmax(0,1fr)"
    rows = "".join(f'<div class="rw rv" data-chi="{c}" style="grid-template-columns:{w}"><div class="c0">{c}</div>' + "".join(
        f'<div>{pill("CÙNG TUỔI" if c == n else lab_rel(v[k]), KLS[side(v[k])], "rl" + (" kem" if side(v[k]) > 0 and len(v[k]) > 1 else ""))}</div>' for k, n in (("mui", "Mùi"), ("than", "Thân"))) + "</div>" for c, v in t["bang"].items())
    css = ROWCSS + """ .hd { font-size: 36px; } .rw { height: 77px; } .rw .c0 { font-size: 54px; } .rl { display: block; font-size: 36px; padding: 6px 0 11px; border-radius: 14px; margin: 0 6px; } .kem.rl { font-size: 26px; padding: 12px 0 18px; letter-spacing: 0; } .hd { white-space: nowrap; } .thuong.rl { opacity: .92; font-weight: 700; }"""
    return shell(t, dur, segs, css, head(["BỐ / MẸ", "CON MÙI 2027", "CON THÂN 2028"], w) + rows)


def d_4ngay(t, dur, segs):
    out = ""
    for x in t["ngay"]:
        gio = "".join(pill(f"{HOURS[g]}", "hop", "gh4") for g in x["gio_ngay"])
        ld, lm = x["am"].split("/")
        out += (f'<div class="q4 rv" data-d="{x["duong"]}"><div class="t1">{x["thu"]}</div><div class="t2">{dm(x["duong"])}</div><div class="t3">{ld} {"Chạp" if lm == "12" else "tháng Giêng"}</div>'
                f'<div class="t5">Trực {x["truc"]}</div><div class="gs">{gio}</div><div class="t4">Xung tuổi {x["xung"]}</div></div>')
    css = """
    .g4 { display: grid; grid-template-columns: 1fr 1fr; grid-auto-rows: 1fr; gap: 20px; height: 1056px; } .q4 { border-radius: 30px; background: CELL; border: 3px solid GOLD; display: flex; flex-direction: column; align-items: center; justify-content: space-between; overflow: hidden; padding-top: 14px; }
    .t1 { font-size: 46px; font-weight: 900; color: INK; line-height: 1.2; } .t2 { font-size: 136px; font-weight: 900; color: GOLD; line-height: 1.05; } .t3 { font-size: 40px; font-weight: 800; color: INK; line-height: 1.2; } .t5 { font-size: 42px; font-weight: 900; color: GOLD; line-height: 1.2; }
    .gs { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; width: 392px; } .gh4 { font-size: 36px; padding: 2px 0 7px; border-radius: 12px; } .t4 { width: 100%; background: VBAD; color: #fff; font-size: 40px; font-weight: 900; text-align: center; padding: 5px 0 12px; }"""
    return shell(t, dur, segs, css, f'<div class="g4">{out}</div>')


def d_cap(t, dur, segs):
    ic = {"hop": '<svg width="54" height="30" viewBox="0 0 54 30"><circle cx="18" cy="15" r="11" fill="none" stroke="#7be0a8" stroke-width="6"/><circle cx="36" cy="15" r="11" fill="none" stroke="#7be0a8" stroke-width="6"/></svg>',
          "xung": '<svg width="54" height="40" viewBox="0 0 54 40"><path d="M8,20 H46 M8,20 L18,10 M8,20 L18,30 M46,20 L36,10 M46,20 L36,30" fill="none" stroke="#ff9a86" stroke-width="6" stroke-linecap="round"/></svg>'}
    out = ""
    for k, s, lab, kl in (("hop", "l", "6 CẶP HỢP", "hop"), ("xung", "r", "6 CẶP XUNG", "xau")):
        out += f'<div class="co"><div class="lab {kl} cl">{lab}</div>' + "".join(f'<div class="pr rv {k}p" data-side="{s}" data-p="{a}-{b}"><b>{a}</b>{ic[k]}<b>{b}</b></div>' for a, b in t[k]) + "</div>"
    css = """
    .g2 { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; height: 1056px; } .co { display: flex; flex-direction: column; gap: 14px; } .cl { height: 92px; border-radius: 20px; font-size: 44px; display: flex; align-items: center; justify-content: center; }
    .pr { flex: 1; border-radius: 26px; background: CELL; display: grid; grid-template-columns: 1fr 60px 1fr; align-items: center; justify-items: center; } .pr b { font-size: 60px; font-weight: 900; color: INK; line-height: 1.2; } .hopp { border: 4px solid #3fb27a; } .xungp { border: 4px solid #e2604c; }"""
    return shell(t, dur, segs, css, f'<div class="g2">{out}</div>')


def d_doivan(t, dur, segs):
    ar = '<svg width="60" height="40" viewBox="0 0 60 40"><path d="M4,20 H52 M38,7 L53,20 L38,33" fill="none" stroke="GOLD" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>'.replace("GOLD", M.TH[t["theme"]][3])
    out = f'<div class="sh"><div></div><div>THÁNG CHẠP</div><div></div><div>THÁNG GIÊNG</div></div>'
    for lab, k, cs in (("▲ SANG GIÊNG THÌ LÊN", "hop", t["len"]), ("▼ SANG GIÊNG THÌ CHẬM LẠI", "xau", t["chung"])):
        out += f'<div class="lab {k} sl">{lab}</div>'
        for c in cs:
            a, b = t["bang"][c]
            out += f'<div class="sr rv" data-chi="{c}"><div class="chi">{c}</div>{pill(lab_rel(a), KLS[side(a)], "sp")}<div>{ar}</div>{pill(lab_rel(b), KLS[side(b)], "sp" + (" kem" if side(b) > 0 and len(b) > 1 else ""))}</div>'
    css = """
    .sh, .sr { display: grid; grid-template-columns: 206px minmax(0,1fr) 70px minmax(0,1fr); align-items: center; } .sh { font-size: 34px; font-weight: 900; color: GOLD; text-align: center; height: 44px; } .sl { height: 66px; border-radius: 16px; font-size: 40px; display: flex; align-items: center; justify-content: center; }
    .sr { height: 108px; border-radius: 22px; background: CELL; border: 2px solid GOLD; padding-right: 14px; text-align: center; } .sr .chi { font-size: 72px; line-height: 1.15; } .sp { font-size: 38px; padding: 8px 0 14px; border-radius: 16px; } .kem.sp { font-size: 31px; padding: 12px 0 18px; }"""
    return shell(t, dur, segs, css, out)


def d_luoi54(t, dur, segs):
    P = set(t["pham"])
    cols = "".join(f'<div class="dh {"bd" if r in (1, 3, 6, 8) else ""}">{r}</div>' for r in (1, 2, 3, 4, 5, 6, 7, 8, 0))
    cells = "".join(f'<div class="ag rv {"p" if n in P else "k"}" data-n="{n}">{n}</div>' for n in range(19, 73))
    css = """
    .dl { font-size: 38px; font-weight: 900; color: GOLD; text-align: center; line-height: 1.2; } .g9 { display: grid; grid-template-columns: repeat(9, 1fr); gap: 10px 8px; } .dh { height: 66px; border-radius: 14px; background: CELL; border: 2px solid GOLD; color: INK; font-size: 44px; font-weight: 900; display: flex; align-items: center; justify-content: center; }
    .dh.bd { background: VBAD; color: #fff; } .ag { height: 138px; border-radius: 16px; font-size: 58px; font-weight: 900; display: flex; align-items: center; justify-content: center; } .ag.p { background: VBAD; color: #fff; } .ag.k { background: CELL; color: INK; border: 2px solid rgba(138,26,16,.35); }"""
    return shell(t, dur, segs, css, f'<div class="dl">SỐ DƯ KHI LẤY TUỔI MỤ CHIA 9</div><div class="g9">{cols}</div><div class="g9">{cells}</div>')


def d_dongho(t, dur, segs):
    gold = M.TH[t["theme"]][3]
    s = f'<circle r="430" fill="rgba(6,12,30,.72)" stroke="{gold}" stroke-width="7"/><circle r="212" fill="rgba(6,12,30,.6)" stroke="{gold}" stroke-width="4"/>'
    s += "".join(f'<path transform="rotate({i * 30 + 15})" d="M0,-212 V-430" stroke="{gold}" stroke-width="3" opacity=".7"/>' for i in range(12))
    # Mặt đồng hồ có Tý (Bắc) ở trên nên xoay Tiên Thiên 180 độ cho khớp phương: Tý–Khôn, Mão–Ly, Ngọ–Càn, Dậu–Khảm; hào sơ vẫn vào tâm.
    q = list(G.TIEN_THIEN)
    assert [q[(i + 4) % 8] for i in (0, 2, 4, 6)] == ["Khôn", "Ly", "Càn", "Khảm"]
    s += f'<g fill="{gold}" opacity=".9" transform="rotate(180) scale(.36)">{G.batquai(gold)}</g>'
    lab = ""
    for i, c in enumerate(CHI):
        x, y = 434 + 322 * math.sin(math.radians(i * 30)), 470 - 322 * math.cos(math.radians(i * 30))
        lab += f'<div class="gi rv" data-chi="{c}" style="left:{x - 90:.0f}px;top:{y - 62:.0f}px"><div class="chi">{c}</div><div class="kh">{t["gio"][c]}</div></div>'
    css = """
    #dial { position: relative; width: 868px; height: 940px; } #dial svg { position: absolute; left: 0; top: 36px; } .gi { position: absolute; width: 180px; text-align: center; } .gi .chi { font-size: 62px; line-height: 1.12; } .kh { font-size: 38px; font-weight: 900; color: GOLD; line-height: 1.2; }
    .nt { font-size: 40px; font-weight: 800; color: INK; text-align: center; line-height: 1.35; } .nt b { color: GOLD; }"""
    return shell(t, dur, segs, css, f'<div id="dial"><svg width="868" height="868" viewBox="-434 -434 868 868" aria-hidden="true">{s}</svg>{lab}</div><div class="nt">Giờ <b>Tý</b> bắt đầu từ <b>23h</b> đêm hôm trước,<br/>giờ <b>Ngọ</b> đúng giữa trưa</div>')


def d_tamtai28(t, dur, segs):
    out = ""
    for k, lab, cs in (("hop", "HẾT 2027 LÀ RA", t["ra"]), ("xau", "TỪ 2028 LÀ VÀO", t["vao"])):
        cards = "".join(f'<div class="kc rv {k}k" data-chi="{c}"><div class="chi">{c}</div>{"".join(f"<span>{y}</span>" for y in years(c, 1955, 2002))}</div>' for c in cs)
        out += f'<div class="bk"><div class="lab {k} bl">{lab}</div><div class="g3">{cards}</div></div>'
    css = """
    .bk { display: flex; flex-direction: column; gap: 16px; } .bl { height: 84px; border-radius: 20px; font-size: 46px; display: flex; align-items: center; justify-content: center; } .g3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
    .kc { height: 412px; border-radius: 28px; background: CELL; display: flex; flex-direction: column; align-items: center; justify-content: center; } .hopk { border: 4px solid #58b98a; } .xauk { border: 4px solid #e2604c; } .kc .chi { font-size: 100px; line-height: 1.2; } .kc span { font-size: 50px; font-weight: 900; color: GOLD; line-height: 1.28; }"""
    return shell(t, dur, segs, css, out)


def d_cachtuoi(t, dur, segs):
    out = "".join(f'<div class="cg rv" data-k="{a}"><div class="n">{a}<i>TUỔI</i></div><div><div class="pill {k} qh">{q}</div><div class="no">{note}</div></div></div>' for a, q, k, note in t["hang"])
    css = """
    .cg { height: 163px; display: grid; grid-template-columns: 372px 1fr; align-items: center; border-radius: 26px; background: CELL; border: 3px solid GOLD; text-align: center; padding-right: 16px; } .cg .n { font-size: 68px; font-weight: 900; color: INK; line-height: 1.08; white-space: nowrap; } .n i { display: block; font-style: normal; font-size: 32px; color: GOLD; }
    .qh { font-size: 46px; padding: 6px 0 13px; border-radius: 18px; } .thuong.qh { border: 2px solid GOLD; } .no { font-size: 36px; font-weight: 800; color: INK; line-height: 1.25; margin-top: 6px; }"""
    return shell(t, dur, segs, css, out)


def d_gioxh(t, dur, segs):
    w = "266px 1fr 150px"
    rows = "".join(f'<div class="rw rv" data-g="{r["gio"]}" style="grid-template-columns:{w}"><div class="gg"><b>{r["gio"]}</b><i>{r["khung"]}</i></div><div class="hp">{"".join(pill(x, "hop", "hx") for x in r["hop"])}</div>'
                   f'<div>{pill(r["xung"], "xau", "hx")}</div></div>' for r in t["gio"])
    css = ROWCSS + """ .hd { font-size: 36px; } .rw { height: 144px; } .gg b { display: block; font-size: 62px; line-height: 1.1; color: GOLD; } .gg i { font-style: normal; font-size: 42px; } .hp { display: flex; justify-content: center; gap: 10px; } .hx { font-size: 44px; padding: 8px 0 14px; width: 132px; border-radius: 16px; display: inline-block; }"""
    return shell(t, dur, segs, css, head(["GIỜ", "TUỔI HỢP", "XUNG"], w) + rows + f'<div class="lab xau tu" style="height:64px;border-radius:16px;font-size:36px;display:flex;align-items:center;justify-content:center">TUẤT XUNG NGÀY MÙNG 1: ĐỢI MÙNG 2</div>')


def d_lichthang(t, dur, segs):
    dep, kg = set(t["dep"]), set(t["kieng"])
    out = "".join(f'<div class="th">{x}</div>' for x in ("T2", "T3", "T4", "T5", "T6", "T7", "CN"))
    for x in t["ngay"]:
        k = "dp" if x["duong"] in dep else "kg" if x["duong"] in kg else "bt"
        ld, lm = x["am"].split("/")
        out += f'<div class="ng rv {k}" data-d="{x["duong"]}"><b>{int(x["duong"][-2:])}</b><i>{ld}/{lm}</i></div>'
    css = """
    .cal { display: grid; grid-template-columns: repeat(7, 1fr); grid-template-rows: 52px; grid-auto-rows: 212px; gap: 14px 10px; } .th { font-size: 38px; font-weight: 900; color: GOLD; text-align: center; line-height: 1.25; }
    .ng { border-radius: 20px; display: flex; flex-direction: column; align-items: center; justify-content: center; } .ng b { font-size: 74px; font-weight: 900; line-height: 1.12; } .ng i { font-style: normal; font-size: 34px; font-weight: 800; } .dp { background: VGOOD; color: #fff; } .kg { background: VBAD; color: #fff; } .bt { background: CELL; color: INK; border: 2px solid rgba(138,26,16,.3); }
    .cg3 { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; } .cg3 .lab { height: 72px; border-radius: 18px; font-size: 40px; display: flex; align-items: center; justify-content: center; }"""
    return shell(t, dur, segs, css, f'<div class="cal">{out}</div><div class="cg3"><div class="lab hop">11 NGÀY ĐẸP</div><div class="lab xau">9 NGÀY KIÊNG</div></div>')


def d_moc(t, dur, segs):
    w = "1fr 1fr 1fr"
    rows = "".join(f'<div class="rw rv" data-y="{r["sinh"]}" style="grid-template-columns:{w}"><div class="ny">{r["sinh"]}</div>' + "".join(f'<div>{pill(r[k], "nay" if r[k] == 2027 else "thuong", "yy")}</div>' for k in ("49", "53")) + "</div>" for r in t["nam"])
    css = ROWCSS + """ .hd { font-size: 38px; } .rw { height: 76px; } .rw .ny { font-size: 58px; color: GOLD; } .yy { display: block; margin: 0 14px; font-size: 48px; padding: 0 0 7px; border-radius: 14px; } .nay { background: GOLD; color: #26103f; }"""
    return shell(t, dur, segs, css, head(["SINH NĂM", "TUỔI 49", "TUỔI 53"], w) + rows)


def d_haicot(t, dur, segs):
    out = ""
    for k, s, lab, ys in (("hop", "l", "ĐỦ TUỔI 2027", t["a"]), ("thuong", "r", "ĐỦ TUỔI 2028", t["b"])):
        out += f'<div class="co"><div class="lab {k if k == "hop" else "vang"} cl">{lab}</div>' + "".join(f'<div class="yk rv {"dbl" if y in t["ca_hai"] else ""}" data-side="{s}" data-y="{y}">{y}</div>' for y in ys) + "</div>"
    css = """
    .g2 { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; } .co { display: flex; flex-direction: column; gap: 10px; } .cl { height: 90px; border-radius: 20px; font-size: 42px; display: flex; align-items: center; justify-content: center; letter-spacing: 0; } .vang { background: GOLD; color: #10233a; }
    .yk { height: 86px; border-radius: 18px; background: CELL; border: 2px solid GOLD; font-size: 62px; font-weight: 900; color: INK; display: flex; align-items: center; justify-content: center; } .dbl { border: 6px solid GOLD; color: GOLD; }"""
    return shell(t, dur, segs, css, f'<div class="g2">{out}</div>')


def d_giengthu(t, dur, segs):
    w = "300px 230px 1fr"
    out = ""
    for x in t["ngay"]:
        n = int(x["am"].split("/")[0])
        note = {9: "vía Trời", 10: "vía Thần Tài"}.get(n, "")
        out += (f'<div class="rw rv{" ky" if n == 15 else ""}" data-am="{n}" style="grid-template-columns:{w}"><div class="aa">{"Mùng " + str(n) if n <= 10 else "Rằm" if n == 15 else str(n)}</div><div class="du">{dm(x["duong"])}</div>'
                f'<div class="tu">{x["thu"]}{f"<i>{note}</i>" if note else ""}</div></div>')
    css = ROWCSS + """ .rw { height: 89px; } .rw .aa { font-size: 50px; color: GOLD; } .rw .du { font-size: 58px; } .rw .tu { font-size: 44px; line-height: 1.12; } .tu i { display: block; font-style: normal; font-size: 30px; color: GOLD; } .ky { border-width: 6px; background: VBAD; }"""
    return shell(t, dur, segs, css, head(["ÂM LỊCH", "DƯƠNG LỊCH", "THỨ"], w) + out)


DEV = {"b3_giachu": d_giachu, "b3_nhiet": d_nhiet, "b3_tao": d_tao, "b3_sinhcon": d_sinhcon, "b3_4ngay": d_4ngay, "b3_cap": d_cap, "b3_doivan": d_doivan, "b3_luoi54": d_luoi54,
       "b3_dongho": d_dongho, "b3_tamtai28": d_tamtai28, "b3_cachtuoi": d_cachtuoi, "b3_gioxh": d_gioxh, "b3_lichthang": d_lichthang, "b3_moc": d_moc, "b3_haicot": d_haicot, "b3_giengthu": d_giengthu}
B.HTML_BUILDERS.update(DEV)

DAYS = {1: "2027-01-09", 2: "2027-01-20", 3: "2027-01-07", 4: "2027-01-08", 5: "2027-01-05", 6: "2027-01-10", 7: "2027-01-11", 8: "2027-01-12", 9: "2027-01-13", 10: "2027-01-14",
        11: "2027-01-15", 12: "2027-01-16", 13: "2027-01-06", 14: "2027-01-21", 15: "2027-01-22", 16: "2027-01-23"}
SLOT = "08:00"  # UTC = 15:00 VN
_SO = [("mười một ngày đẹp, chín ngày", "11 ngày đẹp, 9 ngày"), ("Tháng Hai", "Tháng 2"), ("Hai mươi ba năm", "23 Chạp năm"), ("bốn ngày này", "4 ngày này"), ("Năm hai không hai bảy", "Năm 2027"), ("năm hai không hai bảy", "năm 2027"), ("hai không hai bảy", "2027"), ("hai không hai tám", "2028"), ("hai mươi ba Chạp", "23 Chạp"),
       ("mùng một", "mùng 1"), ("Mùng một", "Mùng 1"), ("mùng hai", "mùng 2"), ("mùng sáu", "mùng 6"), ("Bốn chín", "49"), ("năm ba đã", "53 đã")]


def shown(s: str) -> str:
    for a, b in _SO:
        s = s.replace(a, b)
    return s


def build_all(F: dict) -> list[dict]:
    items = []
    j = ", ".join

    def add(n, style, theme, nen, anim, bgm, family, title, script, note, tags, tagh, cta, dai=False, lane="tuoi", hook="contrast_count", **kw):
        rid = f"fs_bang3_{n:02d}"
        it = B._base(rid, "", "", style, theme, lane, 0, **kw)
        it.update({"day": DAYS[n], "slot": SLOT, "bgm_file": bgm, "bgm_title": bgm[:-4].replace("_", " ").title(), "nen": nen, "anim": anim, "title": title, "script": script,
                   "display_script": [shown(s) for s in script], "hook_type": hook, "narrative_structure": "bang_doc_loi_30s" if dai else "mot_bang_tra_cuu", "hypothesis": "doc_loi_30s_ra_sub" if dai else "bang_gop_thay_chia_tung_tuoi",
                   "topic_family": family, "angle": style, "format_test": "bang3_doc_loi" if dai else "bang3_1224", "khuon": "khuon1", "batch_id": BATCH, "hold": True, "pkg_note": note, "tags_vi": tags,
                   "hashtags": ["#Shorts", "#phongthuy", *tagh], "cta": cta, "dai": dai, "facts_ref": f"fs_bang3_facts.json#{rid}", "audio_profile": "short_v2" if dai else "short_win_9_18", "duration_band": [24, 38] if dai else [10, 16]})
        items.append(it)

    f = F["fs_bang3_01"]["moi"]
    add(1, "b3_giachu", "red", "cua", "quet", "dewdrop_fantasy.mp3", "xong_dat", "Xông đất 2027: 12 gia chủ mời tuổi nào?",
        ["Mười hai gia chủ, nhà nào cũng có tuổi để mời xông đất.", "Ô viền vàng là hợp cả chủ nhà lẫn năm Mùi.", "Dò tuổi chủ nhà, rồi mời trước cho chắc nhé."],
        "Mời ai xông đất Tết Đinh Mùi 2027 theo tuổi gia chủ: " + "; ".join(f"{c}: {j(m['tron'] + m['duoc'])}" for c, m in f.items()) + ". Tuổi được mời hợp với gia chủ (tam hợp, lục hợp) và không xung, hình, hại, phá với năm Mùi. "
        "Hợp cả gia chủ lẫn năm: " + "; ".join(f"{c} mời {j(m['tron'])}" for c, m in f.items() if m["tron"]) + ". Tính theo năm sinh âm lịch.",
        ["xông đất 2027", "tuổi xông đất 2027", "gia chủ mời ai xông đất", "xông nhà đầu năm 2027"], ["#xongdat", "#tet2027"], "Chủ nhà bạn tuổi gì, định mời ai?",
        kicker="TẾT ĐINH MÙI · XEM TUỔI GIA CHỦ", title_main="XÔNG ĐẤT TẾT 2027", title_gold="12 GIA CHỦ MỜI TUỔI NÀO?", title_fs=60, moi=f, pulse2=".gx.tr", subfoot_text="VIỀN VÀNG: HỢP CẢ GIA CHỦ LẪN NĂM MÙI")
    f = F["fs_bang3_02"]
    add(2, "b3_nhiet", "navy", "sao", "noi", "healing.mp3", "hai_nua_nam", "Năm 2027: 5 tuổi lên đầu năm, 4 tuổi lên cuối năm",
        ["Năm tuổi lên từ đầu năm, bốn tuổi đợi tới cuối năm.", "Mỗi ô là một tháng âm, xanh là hợp, đỏ là vướng.", "Tuổi bạn lên sớm hay lên muộn?"],
        f"Lên từ đầu năm Đinh Mùi 2027: {j(f['dau_nam'])}. Lên về cuối năm: {j(f['cuoi_nam'])}. Đều đều cả năm: {j(f['deu'])}. Cách xét: chi tuổi hợp hay vướng với chi của từng tháng âm, cộng sáu tháng đầu và sáu tháng cuối. Bảng chưa xét chi năm, sao hạn và từng năm sinh.",
        ["tử vi 2027", "12 con giáp 2027", "tuổi nào tốt cuối năm 2027", "vận hạn 12 tháng 2027"], ["#tuvi2027", "#12congiap"], "Tuổi bạn thuộc nhóm nào?",
        kicker="12 THÁNG ÂM NĂM ĐINH MÙI", title_main="NĂM 2027 CỦA 12 TUỔI", title_gold="LÊN SỚM HAY LÊN MUỘN?", title_fs=60, thang=f["thang"], cols_n=1,
        nhom=[["5 TUỔI LÊN TỪ ĐẦU NĂM", "hop", f["dau_nam"]], ["4 TUỔI LÊN VỀ CUỐI NĂM", "hop", f["cuoi_nam"]], ["3 TUỔI ĐỀU ĐỀU", "thuong", f["deu"]]], pulse3=".nl", subfoot_text="XANH: THÁNG HỢP · ĐỎ: THÁNG VƯỚNG")
    f = F["fs_bang3_03"]
    add(3, "b3_tao", "amber", "bep", "lat", "calmant.mp3", "ong_tao", "Ông Táo 2027: lễ chính 23 Chạp, làm sớm ngày nào?",
        ["Lễ ông Táo chính là hai mươi ba Chạp, nhà bận thì làm sớm ngày nào?", "Hai mươi ba năm nay rơi hắc đạo, các cụ vẫn cứ cúng như thường.", "Nhà bạn cúng đúng ngày hay làm sớm?"],
        "; ".join(f"{x['am'].split('/')[0]} Chạp ({x['thu']} {dm(x['duong'])}): {'hoàng đạo' if x['hoang'] else 'hắc đạo'}" + (f", {x['kieng'][0]}" if x["kieng"] else "") for x in f["ngay"])
        + ". Lễ tiễn ông Công ông Táo theo tục vẫn là 23 tháng Chạp, Thứ Bảy 30/1/2027; ngày ấy rơi hắc đạo thì vẫn cứ cúng như mọi năm. Nhà bận có thể làm sớm vài ngày. Hoàng đạo, hắc đạo xét theo tháng âm.",
        ["cúng ông Táo ngày nào 2027", "ông Công ông Táo 2027", "23 tháng Chạp 2027", "cúng ông Táo sớm"], ["#ongcongongtao", "#tet2027"], "Nhà bạn cúng đúng 23 Chạp hay làm sớm?", lane="lich", hook="search_intent",
        kicker="NHÀ BẬN THÌ LÀM SỚM NGÀY NÀO?", title_main="CÚNG ÔNG TÁO 2027", title_gold="LỄ CHÍNH 23 CHẠP, THỨ BẢY 30/1", title_fs=48, ngay=f["ngay"], pulse2=".hd .d3", pulse3='[data-d="2027-01-30"] .d1', subfoot_text="23 CHẠP RƠI HẮC ĐẠO VẪN CÚNG NHƯ THƯỜNG")
    f = F["fs_bang3_04"]
    add(4, "b3_sinhcon", "jade", "tre", "quet", "morning.mp3", "sinh_con", "Sinh con 2027 hay 2028: bố mẹ tuổi nào hợp?",
        ["Con tuổi Mùi hay con tuổi Thân hợp bố mẹ hơn?", "Bé sinh từ mùng một Tết năm hai không hai bảy là tuổi Mùi, hợp Mão, Ngọ và Hợi.", "Sang năm hai không hai tám, bé tuổi Thân lại hợp Tý, Thìn và Tỵ.",
         "Ô đỏ cũng không phải điềm xấu, chỉ là hai chi khác nhịp nhau thôi.", "Xem cho biết vậy thôi, con đến lúc nào cũng là duyên của nhà mình.", "Bạn dò dòng của bố, rồi dò tiếp dòng của mẹ nhé."],
        "Con sinh từ 6/2/2027 đến 25/1/2028 là tuổi Đinh Mùi; từ 26/1/2028 là tuổi Mậu Thân. " + "; ".join(f"{c}: con Mùi {('cùng tuổi' if c == 'Mùi' else j(v['mui']) or 'bình thường')}, con Thân {('cùng tuổi' if c == 'Thân' else j(v['than']) or 'bình thường')}" for c, v in f["bang"].items())
        + ". Chỉ xét chi của năm sinh, không phải lý do để đổi kế hoạch sinh con.",
        ["sinh con năm 2027 hay 2028", "sinh con năm 2027", "sinh con năm 2028", "con tuổi Mùi hợp bố mẹ tuổi gì"], ["#sinhcon2027", "#12congiap"], "Bố mẹ tuổi gì? Dò xong kể nhé.", dai=True, hook="so_sanh",
        kicker="XÉT TUỔI CỦA BỐ VÀ MẸ", title_main="SINH CON 2027 HAY 2028", title_gold="TUỔI NÀO HỢP BỐ MẸ HƠN?", title_fs=56, bang=f["bang"], focus={"1": '[data-chi="Mão"],[data-chi="Ngọ"],[data-chi="Hợi"]', "2": '[data-chi="Tý"],[data-chi="Thìn"],[data-chi="Tỵ"]'}, subfoot_text="CHỈ XÉT CHI NĂM SINH · TÍNH NĂM ÂM")
    f = F["fs_bang3_05"]
    add(5, "b3_4ngay", "cham", "sao", "noi", "thinking_music.mp3", "ngay_lam_nha", "Tháng 2 năm 2027 ngày nào tốt để làm nhà, động thổ?",
        ["Tháng Hai năm hai không hai bảy, bốn ngày này tốt để làm nhà.", "Ngày nào cũng hoàng đạo, trực Khai hoặc trực Thành.", "Nhớ xem tuổi xung trước khi chọn ngày nhé."],
        "; ".join(f"{x['thu']} {dm(x['duong'])}/2027 ({x['am']} âm, ngày {x['ngay']}, trực {x['truc']}), xung tuổi {x['xung']}, giờ {j(f'{CHI[g]} {HOURS[g]}' for g in x['gio_ngay'])}" for x in f["ngay"])
        + ". Ngày hoàng đạo, không Tam Nương, Nguyệt kỵ, Dương Công. Chọn ngày xong vẫn nên xem tuổi người đứng làm nhà.",
        ["lịch tháng 2 năm 2027", "ngày tốt tháng 2 năm 2027", "ngày động thổ tháng 2 năm 2027", "ngày làm nhà 2027"], ["#dongtho", "#lich2027"], "Bạn định khởi công ngày nào?", lane="ngay_tot", hook="search_intent",
        kicker="HOÀNG ĐẠO · KHÔNG NGÀY KIÊNG", title_main="THÁNG 2 NĂM 2027", title_gold="4 NGÀY TỐT ĐỂ LÀM NHÀ", title_fs=62, ngay=f["ngay"], cols_n=2, pulse2=".t5", pulse3=".t4", subfoot_text="Ô XANH: GIỜ HOÀNG ĐẠO BAN NGÀY")
    f = F["fs_bang3_06"]
    add(6, "b3_cap", "hong", "hy", "hai_phe", "clean_soul.mp3", "cap_hop_xung", "12 con giáp: 6 cặp hợp nhau, 6 cặp xung nhau",
        ["Mười hai con giáp chia thành sáu cặp hợp, sáu cặp xung.", "Tuổi nào cũng có đúng một bạn hợp, một bạn xung.", "Nhà bạn đang có cặp nào?"],
        "Sáu cặp lục hợp: " + j("–".join(p) for p in f["hop"]) + ". Sáu cặp lục xung: " + j("–".join(p) for p in f["xung"]) + ". Bảng chỉ xét lục hợp và lục xung theo chi năm sinh; ngoài ra còn tam hợp, hình, hại, phá và mệnh.",
        ["lục hợp", "lục xung", "12 con giáp hợp nhau", "cặp tuổi hợp nhau"], ["#12congiap", "#hoptuoi"], "Nhà bạn có cặp nào trong bảng?", hook="contrast_count",
        kicker="LỤC HỢP VÀ LỤC XUNG", title_main="12 CON GIÁP", title_gold="6 CẶP HỢP · 6 CẶP XUNG", hop=f["hop"], xung=f["xung"], pulse3=".cl", subfoot_text="XÉT CHI NĂM SINH ÂM LỊCH")
    f = F["fs_bang3_07"]
    add(7, "b3_doivan", "jade", "mai", "quet", "dreams_become_real.mp3", "doi_van", "Từ tháng Chạp sang tháng Giêng 2027: 7 tuổi đổi vận",
        ["Từ tháng Chạp sang tháng Giêng, có bảy tuổi đổi vận.", "Ba tuổi gặp tháng hợp, bốn tuổi bớt thuận hơn tháng cũ.", "So hai cột xem tuổi bạn đi hướng nào."],
        "So tháng Chạp Tân Sửu (8/1–5/2/2027) với tháng Giêng Nhâm Dần (6/2–7/3/2027). Lên: " + "; ".join(f"{c} ({j(f['bang'][c][0]) or 'bình'} → {j(f['bang'][c][1]) or 'bình'})" for c in f["len"])
        + ". Chững: " + "; ".join(f"{c} ({j(f['bang'][c][0]) or 'bình'} → {j(f['bang'][c][1]) or 'bình'})" for c in f["chung"]) + ". Các tuổi khác ít đổi. Chỉ xét chi của tháng, chưa xét chi của năm.",
        ["tử vi tháng Giêng 2027", "12 con giáp sau Tết 2027", "tuổi nào tốt tháng Giêng", "đổi vận 2027"], ["#tuvi2027", "#12congiap"], "Tuổi bạn lên hay chững?",
        kicker="SO HAI THÁNG ÂM TRƯỚC VÀ SAU TẾT", title_main="THÁNG CHẠP → THÁNG GIÊNG", title_gold="7 TUỔI ĐỔI VẬN", title_fs=54, bang=f["bang"], len=f["len"], chung=f["chung"], pulse3=".sl", subfoot_text="THEO QUAN HỆ CHI VỚI THÁNG")
    f = F["fs_bang3_08"]
    add(8, "b3_luoi54", "ivory", "laban", "xoe", "eastern_thought.mp3", "kim_lau", "Kim Lâu: 24 tuổi mụ phạm, 30 tuổi không",
        ["Tuổi mụ của bạn có dính Kim Lâu không?", "Cách tính rất gọn, lấy tuổi mụ chia cho chín rồi xem còn dư mấy.", "Dư một, ba, sáu, tám là phạm, chính là bốn cột đỏ trên bảng.",
         "Người xưa xem phép này khi cưới hỏi và làm nhà, việc thường ngày thì không cần.", "Để ý sẽ thấy hai cột đỏ không bao giờ đứng cạnh nhau, nên năm nay phạm thì sang năm đã qua.", "Bạn dò số tuổi mụ của mình xem nằm cột nào."],
        f"Tuổi mụ từ 19 đến 72 phạm Kim Lâu: {j(map(str, f['pham']))}. Cách tính: tuổi mụ chia 9, dư 1 (Kim Lâu Thân), 3 (Thê), 6 (Tử), 8 (Lục Súc). Tuổi mụ = năm đang xét trừ năm sinh cộng 1, tính theo năm âm lịch.",
        ["cách tính Kim Lâu", "Kim Lâu là gì", "tuổi Kim Lâu", "Kim Lâu 2027"], ["#kimlau", "#cuoihoi"], "Tuổi mụ của bạn nằm cột nào?", dai=True,
        kicker="TUỔI MỤ CHIA 9, DƯ 1 · 3 · 6 · 8 LÀ PHẠM", title_main="TUỔI MỤ KIM LÂU", title_gold="24 TUỔI PHẠM · 30 TUỔI KHÔNG", title_fs=51, pham=f["pham"], pulse3=".dh.bd", focus={"1": ".dh", "2": ".dh.bd"}, subfoot_text="CỘT ĐỎ LÀ PHẠM · XÉT KHI CƯỚI HỎI, LÀM NHÀ")
    f = F["fs_bang3_09"]
    add(9, "b3_dongho", "dem", "trang", "noi", "angel_share.mp3", "gio_sinh", "12 giờ con giáp: bạn sinh giờ con gì?",
        ["Bạn sinh giờ con gì? Cứ nhìn mặt đồng hồ này.", "Mỗi giờ của các cụ dài bằng hai giờ bây giờ.", "Hỏi lại mẹ giờ sinh, rồi dò xem mình ở ô nào."],
        "Mười hai giờ theo chi: " + "; ".join(f"giờ {c} {h}" for c, h in f["gio"].items()) + ". Giờ Tý bắt đầu từ 23h đêm hôm trước. Mùa hè từng có năm đổi giờ, sinh sát ranh giới thì nên hỏi kỹ.",
        ["giờ Tý là mấy giờ", "12 giờ con giáp", "sinh giờ nào là giờ con gì", "giờ hoàng đạo"], ["#12congiap", "#giosinh"], "Bạn sinh giờ con gì?", lane="tuoi", hook="tu_soi",
        kicker="MỘT GIỜ XƯA BẰNG HAI GIỜ NAY", title_main="12 GIỜ CON GIÁP", title_gold="BẠN SINH GIỜ CON GÌ?", title_fs=62, gio=f["gio"], cols_n=4, pulse3=".kh", subfoot_text="HỎI MẸ GIỜ SINH RỒI DÒ LẠI")
    f = F["fs_bang3_10"]
    add(10, "b3_tamtai28", "son", "trong", "hai_phe", "lost_time.mp3", "tam_tai", "Tam Tai 2028: 3 tuổi ra, 3 tuổi vào",
        ["Hết năm Mùi, ba tuổi ra khỏi Tam Tai, ba tuổi bước vào.", "Hợi, Mão, Mùi được nghỉ liền chín năm.", "Nhà bạn có ai ra, có ai vào?"],
        "Hết năm Đinh Mùi 2027 thì ra khỏi Tam Tai: Hợi, Mão, Mùi (gặp lại vào 2037). Từ Tết Mậu Thân 26/1/2028 bước vào: Dần, Ngọ, Tuất, gồm ba năm 2028, 2029, 2030. Suốt năm 2027 Hợi, Mão, Mùi vẫn đang ở năm cuối. Tính theo năm âm lịch.",
        ["Tam Tai 2028", "Tam Tai 2027", "tuổi nào bị Tam Tai 2028", "Tam Tai là gì"], ["#tamtai", "#12congiap"], "Nhà bạn có ai sắp ra Tam Tai?",
        kicker="ĐINH MÙI 2027 → MẬU THÂN 2028", title_main="TAM TAI 2028", title_gold="3 TUỔI RA · 3 TUỔI VÀO", ra=f["ra"], vao=f["vao"], pulse3=".bl", subfoot_text="MỖI NHÓM BA NĂM LIỀN · TÍNH NĂM ÂM")
    f = F["fs_bang3_11"]["gop"]
    for k, need in (("3 · 9", {"lục hợp", "hình"}), ("1 · 5 · 7 · 11", {"lục hợp", "hại"})):
        assert need <= set(f[k]), (k, f[k])
    ph = lambda k: j(x for x in ("hình", "hại", "phá") if x in f[k])  # noqa: E731
    add(11, "b3_cachtuoi", "giay", "quat", "lat", "peace_of_mind.mp3", "vo_chong", "Vợ chồng cách mấy tuổi là tam hợp, lục xung?",
        ["Vợ chồng cách nhau bốn tuổi, cặp nào cũng là tam hợp.", "Cách tám tuổi cũng vậy, vì cứ bốn năm lại gặp một chi cùng nhóm.", "Còn cách sáu tuổi thì chi nào cũng rơi vào lục xung.",
         "Nhưng tuổi mới chỉ là một cửa để xem, êm ấm hay không còn ở cách hai người đối đãi với nhau.", "Nhà bạn cách nhau mấy tuổi, dò thử xem?"],
        f"Tính theo năm âm lịch và chỉ xét chi. Cách 4 hoặc 8 tuổi: luôn tam hợp. Cách 6 tuổi: luôn lục xung. Cách 12 tuổi: cùng con giáp. Cách 2 hoặc 10 tuổi: không hợp không xung. Cách 3 hoặc 9 tuổi: có cặp lục hợp, có cặp {ph('3 · 9')}. "
        f"Cách 1, 5, 7 hoặc 11 tuổi: có cặp lục hợp, có cặp {ph('1 · 5 · 7 · 11')}. Muốn chắc thì tra đúng cặp tuổi. Bằng tuổi: cùng chi.",
        ["vợ chồng hơn kém mấy tuổi", "tuổi vợ chồng hợp nhau", "xem tuổi vợ chồng", "vợ chồng cách 6 tuổi"], ["#vochong", "#hoptuoi"], "Hai vợ chồng cách nhau mấy tuổi?", dai=True, hook="tu_soi",
        kicker="ĐẾM SỐ TUỔI CHÊNH NHAU", title_main="VỢ CHỒNG CÁCH MẤY TUỔI", title_gold="THÌ HỢP, THÌ XUNG?", title_fs=57,
        hang=[["4 · 8", "TAM HỢP", "hop", "cặp nào cũng vậy"], ["6", "LỤC XUNG", "xau", "cặp nào cũng vậy"], ["12", "CÙNG CON GIÁP", "thuong", "cặp nào cũng vậy"], ["2 · 10", "BÌNH THƯỜNG", "thuong", "không hợp, không xung"],
              ["3 · 9", "TUỲ CẶP", "thuong", "có cặp hợp, có cặp vướng"], ["1·5·7·11", "TUỲ CẶP", "thuong", "có cặp hợp, có cặp vướng"]], focus={"0": '[data-k="4 · 8"]', "1": '[data-k="4 · 8"]', "2": '[data-k="6"]'}, subfoot_text="TÍNH THEO NĂM ÂM · CHỈ XÉT CHI")
    f = F["fs_bang3_12"]
    g = {r["gio"]: r["hop"] for r in f["gio"]}
    assert g["Thìn"] == ["Tý", "Thân", "Dậu"] and g["Tỵ"] == ["Sửu", "Thân", "Dậu"]
    add(12, "b3_gioxh", "cham", "song", "quet", "garden_music.mp3", "xuat_hanh", "Mùng 1 Tết 2027: 6 giờ xuất hành, giờ nào hợp bạn?",
        ["Mùng một Tết có sáu giờ hoàng đạo, giờ nào hợp tuổi bạn?", "Đi sớm thì có giờ Thìn, từ bảy tới chín giờ sáng, hợp Tý, Thân và Dậu.", "Muộn hơn một chút là giờ Tỵ, hợp Sửu, Thân và Dậu.",
         "Lỡ buổi sáng thì chiều vẫn còn hai giờ nữa.", "Riêng tuổi Tuất xung với ngày mùng một, để sang mùng hai hãy đi.", "Bạn dò tuổi mình, rồi chọn giờ cho cả nhà nhé."],
        "Mùng 1 Tết Đinh Mùi là Thứ Bảy 6/2/2027, ngày Bính Thìn. " + "; ".join(f"giờ {r['gio']} {r['khung']}: hợp {j(r['hop'])}, xung {r['xung']}" for r in f["gio"]) + ". Tuất xung ngày Thìn nên đợi mùng 2 (7/2).",
        ["giờ xuất hành mùng 1 Tết 2027", "xuất hành đầu năm 2027", "giờ hoàng đạo mùng 1 Tết", "xuất hành mùng 1 giờ nào tốt"], ["#xuathanh", "#tet2027"], "Mùng 1 nhà bạn định đi giờ nào?", dai=True, hook="search_intent", lane="lich",
        kicker="THỨ BẢY 6/2/2027 · NGÀY BÍNH THÌN", title_main="XUẤT HÀNH MÙNG 1 TẾT", title_gold="6 GIỜ, GIỜ NÀO HỢP BẠN?", title_fs=59, gio=f["gio"], focus={"1": '[data-g="Thìn"]', "2": '[data-g="Tỵ"]', "3": '[data-g="Thân"],[data-g="Dậu"]', "4": ".tu"}, subfoot_text="GIỜ HOÀNG ĐẠO, TAM HỢP HOẶC LỤC HỢP")
    f = F["fs_bang3_13"]
    add(13, "b3_lichthang", "ivory", "mai", "noi", "that_zen_moment.mp3", "lich_thang", "Lịch tháng 2/2027: 11 ngày đẹp, 9 ngày kiêng",
        ["Tháng Hai dương lịch có mười một ngày đẹp, chín ngày hay kiêng.", "Vừa tròn bốn tuần, gói cả mùng một Tết ở giữa.", "Việc của bạn rơi vào ô màu nào?"],
        f"Ngày hoàng đạo không vướng ngày kiêng: {j(dm(x) for x in f['dep'])}. Ngày kiêng theo tục (Tam Nương, Nguyệt kỵ, Dương Công): {j(dm(x) for x in f['kieng'])}. Các ngày còn lại là ngày hắc đạo, việc thường ngày vẫn làm. Hoàng đạo xét theo tháng âm. Mùng 1 Tết là 6/2, rằm tháng Giêng là 20/2.",
        ["lịch tháng 2 năm 2027", "ngày tốt tháng 2 năm 2027", "ngày đẹp tháng 2 2027", "lịch âm tháng 2 2027"], ["#lich2027", "#tet2027"], "Tháng 2 bạn có việc lớn nào?", lane="lich", hook="search_intent",
        kicker="HOÀNG ĐẠO XÉT THEO THÁNG ÂM", title_main="LỊCH THÁNG 2/2027", title_gold="NGÀY ĐẸP, NGÀY KIÊNG", title_fs=62, ngay=f["ngay"], dep=f["dep"], kieng=f["kieng"], cols_n=7, pulse3='[data-d="2027-02-06"]', subfoot_text="SỐ NHỎ: NGÀY ÂM · MÙNG 1 TẾT LÀ 6/2")
    f = F["fs_bang3_14"]
    add(14, "b3_moc", "tim", "vong", "quet", "starry.mp3", "moc_tuoi", "49 chưa qua, 53 đã tới: bạn rơi vào năm nào?",
        ["Bốn chín chưa qua, năm ba đã tới. Bạn rơi vào năm nào?", "Các cụ tính tuổi mụ, tức là hơn tuổi thật một năm.", "Tới mốc thì giữ sức khoẻ, còn lại cứ sống vui như thường."],
        "Tuổi mụ 49 và 53 rơi vào năm: " + "; ".join(f"sinh {r['sinh']}: {r['49']} và {r['53']}" for r in f["nam"]) + ". Tuổi mụ tính theo năm âm = năm đang xét trừ năm sinh cộng 1. Đây là lời các cụ dặn nhau giữ gìn ở tuổi trung niên, tới mốc thì ăn ngủ điều độ, khám sức khoẻ định kỳ, còn lại cứ sống vui như thường.",
        ["49 chưa qua 53 đã tới", "tuổi 49 53", "hạn 49 53", "tuổi mụ 2027"], ["#tuoimu", "#tuvi"], "Bạn sinh năm nào, năm nào tới mốc?", lane="nam_sinh_menh", hook="tu_soi",
        kicker="TÍNH THEO TUỔI MỤ", title_main="49 CHƯA QUA, 53 ĐÃ TỚI", title_gold="BẠN RƠI VÀO NĂM NÀO?", title_fs=57, nam=f["nam"], pulse3=".nay", subfoot_text="Ô VÀNG: NĂM 2027 · GIỮ SỨC KHOẺ, CỨ SỐNG VUI")
    f = F["fs_bang3_15"]
    add(15, "b3_haicot", "jade", "laban", "hai_phe", "bathed_in_the_light.mp3", "lam_nha", "Làm nhà 2027 hay 2028: năm sinh nào nên đợi?",
        ["Làm nhà năm hai không hai bảy, hay đợi sang hai không hai tám?", "Bảng này tránh cả Kim Lâu, Hoang Ốc lẫn Tam Tai.", "Năm sinh của bạn nằm ở cột nào?"],
        f"Đủ tuổi làm nhà năm Đinh Mùi 2027: {j(map(str, f['2027']))}. Đủ tuổi năm Mậu Thân 2028: {j(map(str, f['2028']))}. Năm {j(map(str, f['ca_hai']))} đủ tuổi cả hai năm. Xét người sinh 1955–2005, theo tuổi mụ, tránh Kim Lâu, Hoang Ốc, Tam Tai. Năm sinh không có trong bảng thì theo tục có thể mượn tuổi.",
        ["tuổi làm nhà 2027", "tuổi làm nhà 2028", "xem tuổi làm nhà", "mượn tuổi làm nhà"], ["#lamnha", "#xemtuoi"], "Bạn làm nhà năm nào?", lane="nam_sinh_menh", hook="so_sanh",
        kicker="TRÁNH KIM LÂU, HOANG ỐC, TAM TAI", title_main="LÀM NHÀ 2027 HAY 2028", title_gold="NĂM SINH NÀO NÊN ĐỢI?", title_fs=58, a=f["2027"], b=f["2028"], ca_hai=f["ca_hai"], pulse3=".cl", subfoot_text="VIỀN ĐẬM: ĐỦ TUỔI CẢ HAI NĂM")
    f = F["fs_bang3_16"]
    add(16, "b3_giengthu", "red", "trang", "quet", "ripples.mp3", "lich_tet", "Mùng 6 đến rằm tháng Giêng 2027 là thứ mấy?",
        ["Hết Tết rồi, từ mùng sáu đến rằm tháng Giêng là thứ mấy?", "Rằm tháng Giêng năm nay rơi đúng thứ Bảy.", "Lưu lại, cả nhà sắp ngày đi lễ."],
        "; ".join(f"{'mùng ' if int(x['am'].split('/')[0]) <= 10 else ''}{x['am'].split('/')[0]} tháng Giêng là {x['thu']} {dm(x['duong'])}" for x in f["ngay"]) + ". Theo tục, mùng 9 vía Trời, mùng 10 vía Thần Tài, 15 là rằm tháng Giêng.",
        ["rằm tháng Giêng 2027", "mùng 10 tháng Giêng 2027", "lịch tháng Giêng 2027", "vía Thần Tài 2027"], ["#ramthanggieng", "#lich2027"], "Rằm này nhà bạn đi lễ ở đâu?", lane="lich", hook="search_intent",
        kicker="LỊCH THÁNG GIÊNG ĐINH MÙI", title_main="MÙNG 6 ĐẾN RẰM", title_gold="THÁNG GIÊNG LÀ THỨ MẤY?", title_fs=60, ngay=f["ngay"], pulse2='[data-am="15"]', subfoot_text="VÍA TRỜI, VÍA THẦN TÀI: THEO TỤC")
    # 24/12: bản thay của bài 09 (chủ kênh đồng ý): vòng quẻ Tiên Thiên đúng chiều, khớp phương với chi. Id riêng để sổ đăng không lẫn.
    moi = {**next(x for x in items if x["id"] == "fs_bang3_09"), "id": "fs_bang3_09b", "thay_cho": "fs_bang3_09", "hold": True}
    items.append(moi)
    return items


# ================================================================== SOÁT CHỮ
def _blocks(h: str) -> list[tuple[str, str]]:
    bl = re.split(r'(?=<div class="[^"]*\brv\b)', h)[1:]
    return [(re.search(r'data-(?!side)\w+="([^"]+)"', b)[1], b) for b in bl]


def _t(b: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", b).split())


def verify(plan: list[dict], F: dict) -> None:
    disk = json.loads(FACTS_FILE.read_text(encoding="utf-8"))
    assert disk == F, "facts trên đĩa khác lần tính lại"
    for it in plan:
        rid, goc = it["id"], it["id"].rstrip("b")
        f, n = disk[goc], int(goc[-2:])
        h = (B.COMP / f"_tb_{rid}.html").read_text(encoding="utf-8").split('<div id="board">')[1].split('<div id="subfoot">')[0]
        bl = _blocks(h)
        keys, tx = [k for k, _ in bl], {k: _t(b) for k, b in bl}
        up = lambda r: lab_rel(r)  # noqa: E731
        if n == 1:
            assert keys == CHI
            for (c, b) in bl:
                assert re.findall(r'gx tr">(\w+)<', b) == f["moi"][c]["tron"] and re.findall(r'gx">(\w+)<', b) == f["moi"][c]["duoc"], (c, b)
        elif n == 2:
            assert keys == f["dau_nam"] + f["cuoi_nam"] + f["deu"]
            for c, b in bl:
                assert [int(x) for x in re.findall(r'class="ce s(-?\d)', b)] == f["thang"][c], c
        elif n == 3:
            for x in f["ngay"]:
                s = tx[x["duong"]]
                assert s.startswith(f"{dm(x['duong'])} {x['thu']} {x['am'].split('/')[0]} Chạp {'HOÀNG' if x['hoang'] else 'HẮC'} ĐẠO") and (x["am"] == "23/12" or all(k in s for k in x["kieng"])), s
        elif n == 4:
            for c, v in f["bang"].items():
                assert tx[c] == f"{c} {'CÙNG TUỔI' if c == 'Mùi' else up(v['mui'])} {'CÙNG TUỔI' if c == 'Thân' else up(v['than'])}", tx[c]
        elif n == 5:
            for x in f["ngay"]:
                assert tx[x["duong"]].startswith(f"{x['thu']} {dm(x['duong'])} {x['am'].split('/')[0]} ") and f"Trực {x['truc']} " + " ".join(HOURS[g] for g in x["gio_ngay"]) + f" Xung tuổi {x['xung']}" in tx[x["duong"]], tx
        elif n == 6:
            assert keys == ["-".join(p) for p in f["hop"] + f["xung"]]
        elif n == 7:
            assert keys == f["len"] + f["chung"]
            for c in keys:
                assert tx[c].split(" ▼")[0] == f"{c} {up(f['bang'][c][0])} {up(f['bang'][c][1])}", tx[c]
        elif n == 8:
            assert [int(k) for k in keys] == list(range(19, 73)) and [int(k) for k, b in bl if "rv p" in b] == f["pham"]
        elif n == 9:
            assert keys == CHI and all(tx[c].startswith(f"{c} {f['gio'][c]}") for c in CHI)
        elif n == 10:
            assert keys == f["ra"] + f["vao"]
            for c in keys:
                ys = [int(y) for y in re.findall(r"\b(?:19|20)\d\d\b", tx[c].split("TỪ")[0])]
                assert len(ys) == 4 and all((y - 4) % 12 == CHI.index(c) for y in ys), (c, ys)
        elif n == 11:
            assert len(bl) == 6
        elif n == 12:
            for r in f["gio"]:
                assert tx[r["gio"]].split(" TUẤT XUNG")[0] == f"{r['gio']} {r['khung']} {' '.join(r['hop'])} {r['xung']}", tx[r["gio"]]
        elif n == 13:
            assert keys == [x["duong"] for x in f["ngay"]] and [k for k, b in bl if "rv dp" in b] == f["dep"] and [k for k, b in bl if "rv kg" in b] == f["kieng"]
            assert all(tx[x["duong"]].startswith(f"{int(x['duong'][-2:])} {x['am']}") for x in f["ngay"])
        elif n == 14:
            assert [tx[k] for k in keys] == [f"{r['sinh']} {r['49']} {r['53']}" for r in f["nam"]]
        elif n == 15:
            assert [int(k) for k in keys] == f["2027"] + f["2028"]
        elif n == 16:
            assert all(f"{dm(x['duong'])} {x['thu']}" in tx[x["am"].split("/")[0]] for x in f["ngay"]) and len(keys) == 10
        print(f"  {rid}: {len(bl)} hàng/thẻ khớp facts")


def lint(plan: list[dict]) -> None:
    G.lint([p for p in plan if not p["dai"]])
    from audio_script_rules import comma_ending, markup_leaks
    for p in plan:
        if p["dai"]:
            s = p["script"]
            assert 4 <= len(s) <= 7 and len(p["title"]) <= 60 and not markup_leaks(s), p["id"]
            assert not any(ch.isdigit() for x in s for ch in x) and not any(comma_ending(x) for x in s), p["id"]
            assert all(len([c for c in CHI if re.search(rf"\b{c}\b", x)]) <= 5 for x in s)
            assert not any(w in " ".join(s + [p["title"], p["pkg_note"]]).lower() for w in ("phát tài", "giàu", "tuổi dê", "tuổi mèo", "tai ương")), p["id"]
            print(f"  {p['id']} [{len(p['title'])}] {p['title']}   (đọc lời, {sum(len(x.split()) for x in s)} tiếng)")


def write_packaging(plan: list[dict]) -> None:
    G.write_packaging(plan)
    for it in plan:
        p = PKG / f"{it['id']}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        d.update({"cta": it["cta"], "day": it["day"] if d["hold"] else d["day"], "slot": it["slot"] if d["hold"] else d["slot"], "gio_du_kien_vn": f"{it['day']} 15:00", "hashtags": it["hashtags"],
                  "insight": f"{it['title'].rstrip('?')}{'?' if it['title'].endswith('?') else '.'} {it['pkg_note']} Kiến thức truyền thống, để tham khảo."})
        p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    for x in ("--html", "--render", "--force", "--verify"):
        ap.add_argument(x, action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    F = compute()
    plan = build_all(F)
    lint(plan)
    if a.html or a.render:
        FACTS_FILE.write_text(json.dumps(F, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        T.keep_hold(plan, PLAN_FILE)
        PLAN_FILE.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        write_packaging(plan)
    want = [it for it in plan if not a.only or it["id"] in a.only.split(",")]
    if a.html:
        for it in want:
            segs = [{"start": .1 + i * 3, "end": 3 + i * 3, "text": s} for i, s in enumerate(it["display_script"])]
            (B.COMP / f"_tb_{it['id']}.html").write_text(DEV[it["style"]](it, 12.5 if not it["dai"] else 28, segs), encoding="utf-8")
    bad: list[str] = []
    if a.render:
        long_one = _render_long()
        for it in want:
            if shutil.disk_usage("/").free < 4e9:
                raise SystemExit("DỪNG: đĩa dưới 4 GB")
            if a.force:
                G.trash(RENDER_DIR / f"{it['id']}.mp4")
                txt = RENDER_DIR / f"{it['id']}.txt"
                if txt.exists() and txt.read_text(encoding="utf-8").split("\n")[:-1] != it["script"]:
                    G.trash(RENDER_DIR / f"{it['id']}.wav")
            try:
                (long_one if it["dai"] else B.render_one)(it)
            except (AssertionError, subprocess.SubprocessError) as e:
                print(f"[{it['id']}] LỖI: {str(e)[:900]}", flush=True)
                bad.append(it["id"])
                continue
            T.normalize_loudness(it)
            T.publish_to_out(it)
            print("tờ khung:", M.sheet(it), flush=True)
        print("CHƯA ĐẠT:", bad or "không có")
    if a.html or a.render or a.verify:
        verify([it for it in want if it["id"] not in bad], F)
        if any((RENDER_DIR / f"{it['id']}.json").exists() for it in plan):
            M.check_repeat(plan)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

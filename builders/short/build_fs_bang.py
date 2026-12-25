"""10 Short FS "một bảng cho nhiều tuổi" (22/12/2026), nhân bài thắng fs_dt_1219 (đếm số tuổi hai phía đối nhau).

Mọi con số sinh bằng code (fs_calendar + facts Long đã soát), ghi ở output/cl_staging/fs/research/fs_bang_facts.json;
không vnlunar. Quy tắc quan hệ chi dùng chung mọi bài (REL_RULE). Không sửa engine chung: khung hình, hoạ tiết và 9 thiết bị
nằm trong file này; TTS + QA + render + trộn nhạc dùng lại render_one của shortbuild/fs_bang.py.

    .venv/bin/python builders/short/build_fs_bang.py --plan-only
    .venv/bin/python builders/short/build_fs_bang.py --render [--only id,id] [--force]
    .venv/bin/python builders/short/build_fs_bang.py --verify      # so chữ trong HTML đã render với facts
    .venv/bin/python builders/short/build_fs_bang.py --sheet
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
import unicodedata
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_fs_tet_0117 as T  # noqa: E402

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from fs_calendar import amlich as A  # noqa: E402
from fs_calendar import canchi as K  # noqa: E402
from fs_calendar import hoangdao_daily as H  # noqa: E402
from fs_calendar import ngaytot as N  # noqa: E402
from fs_calendar import saohan as SH  # noqa: E402
from fs_calendar import tuvi_year as TY  # noqa: E402
from tools.fs_month_tuoi import facts as month_facts  # noqa: E402

B, ROOT, FS, OUT, PKG = T.B, T.ROOT, T.FS, T.OUT, T.PKG
BATCH = "fs_bang_1222"
PLAN_FILE = FS / f"plan_{BATCH}.json"
FACTS_FILE = FS / "research" / "fs_bang_facts.json"
SHEET = OUT / "fs_bang_sheet.jpg"
RENDER_DIR = T.GROK / "render_fs_bang"
RENDER_DIR.mkdir(parents=True, exist_ok=True)
B.RENDER_DIR = B.ROOT_RENDER_DIR = T.RENDER_DIR = RENDER_DIR
B.PLAN_FILE = T.PLAN_FILE = PLAN_FILE
B.BATCH = T.BATCH = BATCH
RES = ROOT / "output" / "cl_staging" / "long" / "research"
CHI = K.CHI
LO, HI = 1955, 2014  # đúng 5 năm sinh mỗi chi, khớp khoảng của facts lenhuong

# ================================================================== SỐ LIỆU
GOOD = ("tam hợp", "lục hợp")
BAD = ("xung", "hình", "hại", "phá")
REL_RULE = ("Có tam hợp hoặc lục hợp với chi của tháng/năm thì xếp THUẬN (kể cả khi kèm phá/hình, vẫn ghi rõ); "
            "có xung, hình, hại hoặc phá mà không có hợp thì xếp VƯỚNG/GIỮ; không có quan hệ nào, hoặc trùng chi tháng, là BÌNH.")


def rels(a: str, b: str) -> list[str]:
    """Mọi quan hệ giữa hai chi (cùng logic build_fs_dauto_1218.rels)."""
    if a == b:
        return []
    pair = lambda tb: any({a, b} == set(p) for p in tb)  # noqa: E731
    tests = [("tam hợp", any(a in g and b in g for g in K.TAM_HOP)), ("lục hợp", pair(K.LUC_HOP)),
             ("xung", pair(K.LUC_XUNG)),
             ("hình", any(a in g and b in g for g in K.TAM_HINH) or pair(K.TU_HINH_PAIRS)),
             ("hại", pair(K.LUC_HAI)), ("phá", pair(K.LUC_PHA))]
    return [n for n, ok in tests if ok]


def side(r: list[str]) -> int:
    return 1 if set(r) & set(GOOD) else -1 if r else 0


def years(chi: str) -> list[int]:
    return [y for y in range(LO, HI + 1) if K.can_chi(y)[1] == chi]


def month_info(ly: int, lm: int) -> dict:
    s = dt.date(*reversed(A.lunar2solar(1, lm, ly, 0)))
    n = next(r for r in A.month_lengths(ly) if r[0] == lm and not r[1])[3]
    can = K.CAN[((ly - 4) % 10 * 2 + 2 + lm - 1) % 10]  # Ngũ Hổ Độn
    return {"can": can, "chi": CHI[(lm + 1) % 12], "start": s.isoformat(), "end": (s + dt.timedelta(n - 1)).isoformat()}


def month_split(ly: int, lm: int) -> dict:
    m = month_info(ly, lm)
    r = {c: rels(c, m["chi"]) for c in CHI}
    return {**m, "quan_he": r, "thuan": [c for c in CHI if side(r[c]) > 0], "vuong": [c for c in CHI if side(r[c]) < 0],
            "binh": [c for c in CHI if side(r[c]) == 0]}


def dm(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.day}/{d.month}"


TRUC_LON = {"Thành", "Khai"}


def month_days(ly: int, lm: int) -> dict:
    """Mỗi tuổi tối đa 3 ngày. Bậc 1 = best_days của tools/fs_month_tuoi (ngày tam/lục hợp tuổi, hoàng đạo, không Tam Nương/
    Nguyệt kỵ/Dương Công), chỉ giữ ngày hoàng đạo theo CẢ HAI cách tính tháng (tháng âm và tháng tiết khí).
    Bậc 2 (chỉ bù khi bậc 1 dưới 2 ngày, bù cho đủ 2) = ngày hoàng đạo không kỵ, không trực Phá, không quan hệ xấu với tuổi."""
    m = month_info(ly, lm)
    d0, d1 = dt.date.fromisoformat(m["start"]), dt.date.fromisoformat(m["end"])
    days = {}
    for i in range((d1 - d0).days + 1):
        d = d0 + dt.timedelta(i)
        h, f = H.day_data(d), N.fact(d)
        assert (h["chi_ngay"], h["truc"], h["dan"]) == (f["chi"], f["truc"], f["dan"])
        if h["is_hoang"] and f["hoang"] and not h["dan"]:
            days[d.isoformat()] = {"chi": h["chi_ngay"], "truc": h["truc"], "am": h["am_str"], "ngay": h["can_chi_ngay"]}
    out = {}
    for c in CHI:
        best = [r["duong"] for r in month_facts(c, ly, lm)["best_days"] if r["duong"] in days]
        for x in best:
            assert set(rels(c, days[x]["chi"])) & set(GOOD)

        def rank(x):
            r = rels(c, days[x]["chi"])
            return (bool(set(r) & set(BAD)), days[x]["truc"] == "Phá", days[x]["truc"] not in TRUC_LON, "tam hợp" not in r, x)
        a = sorted(sorted(best, key=rank)[:3])
        b = []
        if len(a) < 2:
            pool = [x for x, v in days.items() if x not in best and v["truc"] != "Phá" and not set(rels(c, v["chi"]))]
            pool.sort(key=lambda x: (days[x]["truc"] not in TRUC_LON, x))
            b = sorted(pool[:2 - len(a)])
        out[c] = {"hop_tuoi": a, "muon": b, "so_ngay_hop_tuoi": len(best),
                  "chi_tiet": {x: {**days[x], "quan_he": rels(c, days[x]["chi"])} for x in sorted(a + b)}}
    return {**m, "ngay_sach": days, "tuoi": out, "khong_ngay_hop": [c for c in CHI if not out[c]["hop_tuoi"]]}


def load(name: str) -> dict:
    return json.loads((RES / name / "facts.json").read_text(encoding="utf-8"))


REL_LONG = {"tam hợp": "tam hợp", "lục hợp": "lục hợp", "lục xung": "xung", "tam hình": "hình", "tương hình": "hình",
            "lục hại": "hại", "lục phá": "phá"}


def compute() -> dict:
    F = {"quy_tac_quan_he_chi": REL_RULE, "khoang_nam_sinh": [LO, HI],
         "nguon": "fs_calendar (canchi, amlich, hoangdao_daily, ngaytot, saohan, tuvi_year), tools/fs_month_tuoi.py, "
                  "output/cl_staging/long/research/fs_2027_*/facts.json, plan_fs_tet_som.json"}
    LH, KL, TT = load("fs_2027_lenhuong"), load("fs_2027_kimlau"), load("fs_2027_tamtai")
    # 1, 2
    g, c = month_split(2027, 1), month_split(2026, 12)
    assert (g["can"], g["chi"], c["can"], c["chi"]) == ("Nhâm", "Dần", "Tân", "Sửu")
    F["fs_bang_01"] = {"cach_tinh": "Quan hệ chi tuổi với chi tháng Giêng Đinh Mùi (Nhâm Dần). " + REL_RULE, **g}
    F["fs_bang_02"] = {"cach_tinh": "Quan hệ chi tuổi với chi tháng Chạp Bính Ngọ (Tân Sửu). " + REL_RULE, **c}
    # 3, 4
    for rid, (ly, lm) in {"fs_bang_03": (2027, 1), "fs_bang_04": (2026, 12)}.items():
        F[rid] = {"cach_tinh": " ".join(month_days.__doc__.split()) + " Quá 3 ngày thì ưu tiên: không kèm quan hệ xấu, không trực Phá, "
                  "trực Thành/Khai, tam hợp trước lục hợp, ngày sớm trước.", **month_days(ly, lm)}
    # 5
    ms = [month_split(2027, m) for m in (1, 2, 3)]
    assert [m["can"] + m["chi"] for m in ms] == ["NhâmDần", "QuýMão", "GiápThìn"]
    tab = {x: [m["quan_he"][x] for m in ms] for x in CHI}
    pt = {x: sum(side(r) for r in tab[x]) for x in CHI}
    F["fs_bang_05"] = {"cach_tinh": "Mỗi tháng: thuận +1, vướng -1, bình 0 (cùng quy tắc bài 1-2); cộng ba tháng Giêng, Hai, Ba âm: "
                       "> 0 là lên, < 0 là chững, 0 là ngang.",
                       "thang": [{k: m[k] for k in ("can", "chi", "start", "end")} for m in ms], "bang": tab, "diem": pt,
                       "len": sorted([x for x in CHI if pt[x] > 0], key=lambda x: (-pt[x], CHI.index(x))),
                       "chung": [x for x in CHI if pt[x] < 0], "ngang": [x for x in CHI if pt[x] == 0]}
    for x, v in LH["thang_theo_chi"].items():  # đối chiếu bảng tháng Long đã soát
        for kind, sgn in (("thuan", 1), ("giu", -1)):
            for r in v[kind]:
                if r["thang"] <= 3:
                    got = tab[x][r["thang"] - 1]
                    assert REL_LONG[r["quan_he"]] in got and side(got) == sgn, (x, r, got)
    # 6
    yr = {x: rels(x, "Mùi") for x in CHI}
    top, bot = LH["top4"], LH["bot3"]
    F["fs_bang_06"] = {"cach_tinh": "Lấy nguyên top4/bot3 của facts fs_2027_lenhuong (điểm: quan hệ chi với năm Mùi, Tam Tai, Kim Lâu, "
                       "sao hạn, nạp âm). Riêng Dậu không có quan hệ hợp với Mùi: vào bảng nhờ không vướng và điểm trung bình cao nhất nhóm bình.",
                       "len_huong": top, "can_giu": bot, "quan_he_nam": yr, "diem_tb": {x: LH["xep_hang"]["chuan"]["agg"][x]["tb"] for x in CHI},
                       "tam_tai": [x for x in CHI if "Mùi" in TY.tam_tai_years(x)]}
    # 7
    kl = [y for y in range(1950, 2016) if TY.tuoi(y, 2027) % 9 in (1, 3, 6, 8)]
    assert kl == [r["nam_sinh"] for r in KL["nam_sinh_pham"]] and len(kl) == KL["so_pham"]
    F["fs_bang_07"] = {"cach_tinh": "Tuổi mụ = 2027 - năm sinh + 1; chia 9 dư 1, 3, 6, 8 là phạm. Khớp facts fs_2027_kimlau.",
                       "khoang": [1950, 2015], "nam_sinh": kl, "so_pham": len(kl),
                       "theo_thap_nien": {str(d): [y for y in kl if y // 10 * 10 == d] for d in range(1950, 2020, 10)}}
    # 8
    tamtai = [x for x in CHI if "Mùi" in TY.tam_tai_years(x)]
    assert set(tamtai) == set(TT["theo_chi"])
    tt_rel = {x: ["năm tuổi"] if x == "Mùi" else yr[x] for x in CHI}
    phamtt = [x for x in CHI if x == "Mùi" or side(yr[x]) < 0]
    assert all(bool(set(LH["quan_he_chi_voi_mui"][x]["thai_tue"]) & {"truc", "xung", "hinh", "hai", "pha"}) == (x in phamtt) for x in CHI)
    hai = [x for x in CHI if x in tamtai and x in phamtt]
    mot = [x for x in CHI if (x in tamtai) != (x in phamtt)]
    F["fs_bang_08"] = {"cach_tinh": "Hạn 1 = Tam Tai 2027 (nhóm Hợi Mão Mùi, năm cuối). Hạn 2 = phạm Thái Tuế năm Mùi (năm tuổi, xung, hình, hại, phá). "
                       "Đếm số hạn mỗi tuổi.", "tam_tai": tamtai, "pham_thai_tue": phamtt, "quan_he": tt_rel, "hai_han": hai, "mot_han": mot,
                       "khong": [x for x in CHI if x not in hai + mot]}
    # 9
    sao = {y: (SH.sao(y, True), SH.sao(y, False)) for y in range(1955, 2011)}
    nh = {y: (SH.NHOM[a], SH.NHOM[b]) for y, (a, b) in sao.items()}
    nhom = {}
    for y in sao:
        if set(nh[y]) == {"cát", "trung"}:
            nhom.setdefault(" | ".join(sao[y]), []).append(y)
    F["fs_bang_09"] = {"cach_tinh": "Sao theo tuổi mụ 2027 (bảng Cửu Diệu 9 sao trong fs_calendar/saohan.py), năm sinh 1955-2010. Sao tốt: Thái Dương, "
                       "Thái Âm, Mộc Đức. Sao trung: Thổ Tú, Thủy Diệu, Vân Hớn. Sao xấu: La Hầu, Kế Đô, Thái Bạch. "
                       "'Sáng sao' = một người sao tốt, người kia sao trung.", "khoang": [1955, 2010],
                       "ca_hai_sao_tot": [y for y in sao if nh[y] == ("cát", "cát")],
                       "sang_sao": nhom, "so_sang": sum(map(len, nhom.values())),
                       "ca_hai_sao_xau": [y for y in sao if nh[y] == ("hung", "hung")],
                       "sao_xau": sorted({sao[y] for y in sao if nh[y] == ("hung", "hung")})}
    # 10
    plan = {r["chi"]: r for r in json.loads((FS / "plan_fs_tet_som.json").read_text(encoding="utf-8"))
            if r.get("tet_key") == "gio_xuat_hanh_theo_tuoi"}
    tet = dt.date(*reversed(A.lunar2solar(1, 1, 2027, 0)))
    xh = {}
    for x in CHI:
        d = tet if "xung" not in rels(x, H.day_data(tet)["chi_ngay"]) else tet + dt.timedelta(1)
        h = H.day_data(d)
        assert "xung" not in rels(x, h["chi_ngay"])
        g_ = [q for q in h["gio_hoang_dao"] if q != x and set(rels(x, q)) & set(GOOD)]
        lab = [f"{q} {(2 * CHI.index(q) - 1) % 24}–{(2 * CHI.index(q) + 1) % 24}h" for q in g_]
        assert plan[x]["rows"][1][2] == lab and plan[x]["rows"][1][1].startswith(f"MÙNG {h['ld']} "), (x, lab, plan[x]["rows"][1])
        xh[x] = {"mung": h["ld"], "duong": d.isoformat(), "ngay": h["can_chi_ngay"], "gio": lab}
    F["fs_bang_10"] = {"cach_tinh": "Giờ hoàng đạo của ngày mùng 1 (6/2/2027, Bính Thìn) có tam hợp/lục hợp với tuổi; tuổi xung ngày mùng 1 "
                       "thì lấy mùng 2. Khớp 12 bài lẻ fs_tet_som_09..20.", "tuoi": xh, "sang_mung_2": [x for x in CHI if xh[x]["mung"] == 2]}
    return json.loads(json.dumps(F, ensure_ascii=False))


# ================================================================== KHUNG HÌNH CỤC BỘ
TH = {  # nền sáng, nền giữa, nền tối, vàng, mực, xanh, đỏ, nền ô
    "navy": ("#22386a", "#101c3a", "#060a18", "#f2cf73", "#fdf6e3", "#1c7a4a", "#a1261a", "rgba(8,14,34,.72)"),
    "red": ("#a3160f", "#5e0b07", "#260302", "#ffd76a", "#fff6e6", "#1b6b40", "#7f130c", "rgba(42,4,2,.70)"),
    "jade": ("#14674c", "#0a3d2d", "#031a13", "#ffe08a", "#f5fff6", "#1f8a55", "#9b2417", "rgba(2,24,17,.70)"),
    "amber": ("#9a4c0c", "#532506", "#1e0d02", "#ffdd85", "#fff5e2", "#2a7a44", "#93200f", "rgba(32,14,2,.72)"),
    "tim": ("#4a2470", "#26103f", "#0d0518", "#f3cd7a", "#fbf4ff", "#1f7a55", "#a02144", "rgba(20,8,36,.72)"),
    "ivory": ("#fff8e6", "#f3e2b8", "#dfc48a", "#8a1a10", "#4a0d08", "#17633b", "#9b1c12", "rgba(255,251,238,.90)"),
    "son": ("#3b2322", "#1c1010", "#090505", "#f7b94a", "#fff3dc", "#22744a", "#9c2115", "rgba(22,11,10,.76)"),
    "cham": ("#1d4f63", "#0d2b3a", "#041018", "#f1cf7c", "#effbff", "#1f8059", "#a32a1c", "rgba(3,20,28,.72)"),
}
# Tiên Thiên bát quái, Càn (Nam) ở trên, đi theo kim đồng hồ. Mỗi quẻ ghi (hào thượng, hào trung, hào sơ), 1 = vạch liền;
# hào sơ vẽ phía tâm. Sửa 24/12/2026: bản trước xếp ngược chiều (Càn, Đoài, Ly, ...).
TIEN_THIEN = {"Càn": (1, 1, 1), "Tốn": (1, 1, 0), "Khảm": (0, 1, 0), "Cấn": (1, 0, 0),
              "Khôn": (0, 0, 0), "Chấn": (0, 0, 1), "Ly": (1, 0, 1), "Đoài": (0, 1, 1)}
TRIGRAMS = list(TIEN_THIEN.values())
# hai quẻ đối nhau phải trái hẳn từng vạch; số Tiên Thiên (Càn 1 .. Khôn 8) đi 1-2-3-4 về một phía và 5-6-7-8 về phía kia
assert all(tuple(1 - v for v in TRIGRAMS[i]) == TRIGRAMS[i + 4] for i in range(4))
assert [8 - (4 * d + 2 * m + t) for t, m, d in TRIGRAMS] == [1, 5, 6, 7, 8, 4, 3, 2]


def batquai(color: str) -> str:
    """Bát quái + thái cực vẽ bằng SVG (r = 500)."""
    out = [f'<circle r="492" fill="none" stroke="{color}" stroke-width="5"/><circle r="330" fill="none" stroke="{color}" stroke-width="3"/>'
           f'<circle r="205" fill="none" stroke="{color}" stroke-width="5"/>']
    for i, tri in enumerate(TRIGRAMS):
        bars = ""
        for k, yang in enumerate(tri):
            y = -455 + k * 38
            bars += (f'<rect x="-75" y="{y}" width="150" height="22"/>' if yang else
                     f'<rect x="-75" y="{y}" width="64" height="22"/><rect x="11" y="{y}" width="64" height="22"/>')
        out.append(f'<g transform="rotate({i * 45})" fill="{color}">{bars}</g>')
    out.append(f'<path d="M0,-180 A90,90 0 0 1 0,0 A90,90 0 0 0 0,180 A180,180 0 0 1 0,-180 Z" fill="{color}"/>'
               f'<circle cy="90" r="24" fill="{color}"/>')
    return "".join(out)


def ornaments(orn: str, gold: str, light: bool) -> str:
    """Nền huyền bí: bát quái mờ quay chậm rồi dừng, khói hương, bụi vàng. orn: tâm bát quái."""
    cx, cy, r = {"giua": (540, 900, 620), "day": (540, 1560, 640), "phai": (980, 560, 560), "trai": (90, 1240, 600),
                 "dinh": (540, 240, 560)}[orn]
    op = .13 if light else .15
    dots = ""
    for i in range(26):
        x, y = (i * 397 + 60) % 1080, (i * 613 + 90) % 1880
        dots += f'<circle class="dust" cx="{x}" cy="{y}" r="{2 + i % 4}" fill="{gold}" opacity="{.25 + (i % 5) * .09:.2f}"/>'
    smoke = ""
    if not light:
        for x0, s in ((130, 1), (930, -1)):
            pts = f"M{x0},1930 C{x0 + 90 * s},1720 {x0 - 80 * s},1560 {x0 + 40 * s},1380 S{x0 + 130 * s},1120 {x0 + 10 * s},920"
            smoke += (f'<path class="smk" d="{pts}" fill="none" stroke="#fff3d6" stroke-width="54" stroke-linecap="round" opacity=".10" filter="url(#bl)"/>'
                      f'<path class="smk" d="{pts}" fill="none" stroke="#fff3d6" stroke-width="16" stroke-linecap="round" opacity=".16" filter="url(#bs)"/>')
        for x0 in (130, 930):  # nén hương
            smoke += (f'<rect x="{x0 - 4}" y="1800" width="8" height="130" fill="#7a3b12"/>'
                      f'<circle cx="{x0}" cy="1800" r="8" fill="#ff8a3c"/><circle cx="{x0}" cy="1800" r="26" fill="#ff7a22" opacity=".35" filter="url(#bs)"/>')
    return (f'<svg id="orn" data-layout-ignore data-layout-allow-overflow width="1080" height="1920" viewBox="0 0 1080 1920" aria-hidden="true"><defs>'
            f'<filter id="bl" x="-200%" y="-20%" width="500%" height="140%"><feGaussianBlur stdDeviation="30"/></filter>'
            f'<filter id="bs" x="-200%" y="-200%" width="500%" height="500%"><feGaussianBlur stdDeviation="9"/></filter></defs>'
            f'<g transform="translate({cx} {cy}) scale({r / 500:.3f})"><g id="bq" opacity="{op}">{batquai(gold)}</g></g>{dots}{smoke}</svg>')


BASE_CSS = """
.hop { color: #fff; background: VGOOD; } .xau { color: #fff; background: VBAD; } .thuong { color: INK; background: CELL; }
.chi { font-weight: 900; color: INK; line-height: 1.22; } .yr { font-weight: 800; color: INK; line-height: 1.2; }
.lab { font-weight: 900; letter-spacing: .05em; line-height: 1.25; }
.pill { border-radius: 40px; font-weight: 900; line-height: 1.2; text-align: center; white-space: nowrap; }
"""


def shell(t: dict, dur: float, segs: list[dict], css: str, body: str) -> str:
    c0, c1, c2, gold, ink, good, bad, cell = TH[t["theme"]]
    light = t["theme"] == "ivory"
    css = BASE_CSS + css
    for k, v in (("VGOOD", good), ("VBAD", bad), ("GOLD", gold), ("CELL", cell), ("INK", ink)):
        css = css.replace(k, v)
    cap_on, cap_ink, shadow = (("#9b1c12", "#4a0d08", "none") if light else (gold, "#ffffff", "0 3px 10px rgba(0,0,0,.9)"))
    key = json.dumps(t.get("pulse", ""))
    t2 = segs[1]["start"] if len(segs) > 1 else 2.0
    stop = max(3.0, segs[-1]["end"] - .3)
    return f"""<!doctype html>
<html lang="vi" data-needs-fit="1">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" />
<style>
{B.font_css()}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: {c2}; font-family: "Be Vietnam Pro", sans-serif; }}
#root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; background: radial-gradient(105% 70% at 50% 28%, {c0} 0%, {c1} 52%, {c2} 100%); }}
#orn {{ position: absolute; left: 0; top: 0; z-index: 1; }}
#kicker {{ position: absolute; left: 160px; right: 160px; top: 92px; text-align: center; font-weight: 800; font-size: 30px; letter-spacing: .08em; line-height: 1.3; color: {gold}; z-index: 4; }}
#title {{ position: absolute; left: 40px; right: 40px; top: 134px; text-align: center; font-weight: 900; font-size: {t.get("title_fs", 66)}px; line-height: 1.28; color: {ink}; z-index: 4; white-space: nowrap; }}
#title .gold {{ color: {gold}; display: block; }}
#board {{ position: absolute; left: 40px; top: 330px; width: 1000px; height: 1120px; z-index: 5; display: flex; flex-direction: column; justify-content: space-between; }}
#subfoot {{ position: absolute; left: 40px; right: 40px; top: 1462px; text-align: center; font-size: 30px; font-weight: 800; color: {gold}; letter-spacing: .03em; line-height: 1.3; z-index: 5; }}
#caption-box {{ position: absolute; left: 90px; right: 90px; top: 1524px; text-align: center; z-index: 6; }}
.cap-line {{ font-size: 42px; font-weight: 800; line-height: 1.34; color: {cap_ink}; text-shadow: {shadow}; }}
.cw {{ opacity: {".62" if light else ".45"}; color: {cap_ink}; }} .cw.on {{ opacity: 1; color: {cap_on}; }}
{css}
</style>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="1080" data-height="1920">
  {ornaments(t.get("orn", "giua"), gold, light)}
  <div id="kicker">{t["kicker"]}</div>
  <div id="title">{t["title_main"]}<br/><span class="gold">{t["title_gold"]}</span></div>
  <div id="board">{body}</div>
  <div id="subfoot">{t["subfoot_text"]}</div>
  <div id="caption-box"></div>
</div>
<script>(function(){{ {B._cap_js(dur, json.dumps(segs, ensure_ascii=False))}
    const rv = Array.from(document.querySelectorAll(".rv"));
    const step = Math.min(0.16, 1.7 / Math.max(1, rv.length));
    rv.forEach((el, i) => {{ if (i > 0) tl.fromTo(el, {{ opacity: 0, y: 26 }}, {{ opacity: 1, y: 0, duration: 0.3, ease: "power2.out", immediateRender: true }}, 0.15 + i * step); }});
    tl.fromTo("#bq", {{ rotation: -14 }}, {{ rotation: 10, duration: {stop:.2f}, ease: "sine.out", transformOrigin: "50% 50%", svgOrigin: "0 0" }}, 0);
    tl.fromTo(".smk", {{ x: -14, y: 34 }}, {{ x: 12, y: 0, duration: {stop:.2f}, ease: "sine.out" }}, 0);
    tl.fromTo(".dust", {{ y: 40 }}, {{ y: 0, duration: {stop:.2f}, ease: "sine.out" }}, 0);
    const pk = {key};
    if (pk) document.querySelectorAll(pk).forEach((el) => {{
      tl.to(el, {{ scale: 1.03, duration: 0.25, ease: "power2.out" }}, {t2:.2f}).to(el, {{ scale: 1, duration: 0.35, ease: "power2.inOut" }}, {t2 + .45:.2f});
    }});
}})();</script>
</body></html>"""


def ys_txt(ys: list[int]) -> str:
    return " · ".join(str(y) for y in ys)


def dev_khoi(t, dur, segs):
    """Hai khối ngang chồng nhau: mỗi tuổi một hàng tên to + quan hệ + năm sinh."""
    n = sum(len(b["rows"]) for b in t["blocks"])
    h = (1120 - 24 - len(t["blocks"]) * 78) // n
    fs = min(98, int(h * .62))
    out = ""
    for b in t["blocks"]:
        rows = "".join(f'<div class="kr rv" data-chi="{r["chi"]}" style="height:{h - 12}px"><div class="chi">{r["chi"]}</div><div><div class="pill {b["cls"]} why">{r["why"]}</div>'
                       f'<div class="yr">{ys_txt(r["years"])}</div></div></div>' for r in b["rows"])
        out += f'<div class="kb"><div class="lab {b["cls"]} kl">{b["lab"]}</div>{rows}</div>'
    css = f"""
    .kl {{ height: 66px; border-radius: 16px; font-size: 40px; text-align: center; display: flex; align-items: center; justify-content: center; margin-bottom: 12px; }}
    .kr {{ display: grid; grid-template-columns: 296px 1fr; align-items: center; margin-bottom: 12px; border-radius: 22px; background: CELL; border: 2px solid GOLD; padding: 0 22px 0 10px; }}
    .kr .chi {{ font-size: {fs}px; text-align: center; }} .why {{ display: inline-block; font-size: 33px; padding: 3px 24px 7px; margin-bottom: 5px; }}
    .kr .yr {{ font-size: 40px; white-space: nowrap; }}"""
    return shell(t, dur, segs, css, out)


def dev_haicot(t, dur, segs):
    """Hai cột đối nhau, mỗi cột các thẻ tuổi dọc."""
    out = '<div class="hc">'
    for b in t["blocks"]:
        cards = "".join(f'<div class="tc rv" data-chi="{r["chi"]}"><div class="tt"><div class="chi">{r["chi"]}</div><div class="pill {b["cls"]} why">{r["why"]}</div></div>'
                        f'<div class="yr">{ys_txt(r["years"][:3])}<br/>{ys_txt(r["years"][3:])}</div></div>' for r in b["rows"])
        out += f'<div class="col"><div class="lab {b["cls"]} cl"><b>{len(b["rows"])}</b><span>{b["lab"]}</span></div>{cards}</div>'
    css = """
    .hc { display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: 1120px; gap: 24px; }
    .tt { display: flex; align-items: center; justify-content: center; gap: 18px; }
    .col { height: 1120px; display: flex; flex-direction: column; gap: 14px; }
    .cl { height: 120px; border-radius: 22px; display: flex; align-items: center; justify-content: center; gap: 20px; font-size: 38px; }
    .cl b { font-size: 88px; font-weight: 900; line-height: 1.1; }
    .tc { flex: 1; min-height: 0; border-radius: 22px; background: CELL; border: 2px solid GOLD; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; }
    .tc .chi { font-size: 84px; line-height: 1.2; } .why { font-size: 31px; padding: 5px 20px 9px; }
    .tc .yr { font-size: 40px; text-align: center; line-height: 1.25; }"""
    return shell(t, dur, segs, css, out + "</div>")


def day_chips(v: dict) -> str:
    return "".join(f'<span class="pill dc {"hop" if x in v["hop_tuoi"] else "thuong"}" data-d="{x}">{dm(x)}</span>'
                   for x in sorted(v["hop_tuoi"] + v["muon"]))


def dev_so12(t, dur, segs):
    """Sổ 12 hàng: tuổi | 2-3 ngày."""
    rows = "".join(f'<div class="sr rv" data-chi="{c}"><div class="chi">{c}</div><div class="ds">{day_chips(v)}</div></div>' for c, v in t["tuoi"].items())
    css = """
    .sr { height: 84px; display: grid; grid-template-columns: 250px 1fr; align-items: center; border-radius: 16px; background: CELL; border: 2px solid GOLD; }
    .sr .chi { font-size: 60px; text-align: center; line-height: 1.2; }
    .ds { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; padding-right: 16px; }
    .dc { font-size: 46px; padding: 2px 0 6px; } .dc.thuong { border: 2px dashed GOLD; }"""
    return shell(t, dur, segs, css, rows)


def dev_the12(t, dur, segs):
    """12 thẻ 3 cột x 4 hàng, trong thẻ là các ngày xếp dọc."""
    cards = "".join(f'<div class="cd rv" data-chi="{c}"><div class="chi">{c}</div><div class="ds">{day_chips(v)}</div></div>' for c, v in t["tuoi"].items())
    css = """
    .g12 { display: grid; grid-template-columns: repeat(3, 1fr); grid-auto-rows: 1fr; gap: 16px; height: 1120px; }
    .cd { border-radius: 22px; background: CELL; border: 2px solid GOLD; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; }
    .cd .chi { font-size: 72px; line-height: 1.16; }
    .ds { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; padding: 0 6px; }
    .dc { font-size: 42px; padding: 2px 16px 6px; min-width: 138px; } .dc.thuong { border: 2px dashed GOLD; }"""
    return shell(t, dur, segs, css, f'<div class="g12">{cards}</div>')


def dev_gio12(t, dur, segs):
    """12 thẻ 2 cột x 6 hàng: tuổi + giờ hợp (tối đa 2 giờ)."""
    cards = ""
    for c, v in t["tuoi"].items():
        gi = "".join(f'<span class="pill {"hop" if v["mung"] == 1 else "xau"} gc" data-g="{g}">{g.split()[0]} {g.split()[1]}</span>' for g in v["gio"])
        tag = "" if v["mung"] == 1 else f'<span class="m2">ĐI MÙNG {v["mung"]}</span>'
        cards += f'<div class="gd rv{"" if v["mung"] == 1 else " alt"}" data-chi="{c}"><div class="chi">{c}</div><div class="gs">{tag}{gi}</div></div>'
    css = """
    .g2 { display: grid; grid-template-columns: 1fr 1fr; grid-auto-rows: 1fr; gap: 16px; height: 1120px; }
    .gd { border-radius: 22px; background: CELL; border: 2px solid GOLD; display: grid; grid-template-columns: 200px 1fr; align-items: center; padding-right: 14px; }
    .gd.alt { border: 5px solid VBAD; }
    .gd .chi { font-size: 64px; text-align: center; }
    .gs { display: flex; flex-direction: column; gap: 8px; } .gc { font-size: 34px; padding: 6px 0 10px; }
    .m2 { font-size: 32px; font-weight: 900; color: VBAD; text-align: center; line-height: 1.25; }"""
    return shell(t, dur, segs, css, f'<div class="g2">{cards}</div>')


SHORT_REL = {"tam hợp": "TAM HỢP", "lục hợp": "LỤC HỢP", "xung": "XUNG", "hình": "HÌNH", "hại": "HẠI", "phá": "PHÁ"}


def rel_label(r: list[str]) -> str:
    """Có hợp: chỉ ghi hợp, kèm phá/hình ghi trong ngoặc; không hợp: liệt kê phép vướng."""
    g = [SHORT_REL[x] for x in r if x in GOOD]
    b = [SHORT_REL[x] for x in r if x in BAD]
    if g:
        return ", ".join(g) + (f" (KÈM {', '.join(b)})" if b else "")
    return ", ".join(b) if b else "·"


def dev_quy(t, dur, segs):
    """12 tuổi x 3 tháng, xếp theo nhóm lên / ngang / chững."""
    head = '<div class="qr qh"><div>TUỔI</div>' + "".join(f"<div>{h}</div>" for h in t["heads"]) + "</div>"
    out = head
    for g in t["groups"]:
        out += f'<div class="qg"><div class="qs {g["cls"]}">{g["lab"]}</div><div class="ql">'
        for c in g["chi"]:
            cells = "".join(f'<div class="pill qc {("xau", "thuong", "hop")[side(r) + 1]}{" kem" if side(r) > 0 and len(r) > 1 else ""}">{rel_label(r).replace("KÈM ", "")}</div>' for r in t["bang"][c])
            out += f'<div class="qr rv" data-chi="{c}"><div class="chi">{c}</div>{cells}</div>'
        out += "</div></div>"
    css = """
    #board { justify-content: flex-start; gap: 14px; }
    .qr { display: grid; grid-template-columns: 196px repeat(3, minmax(0, 1fr)); gap: 10px; align-items: center; height: 82px; }
    .qh { height: 50px; font-size: 32px; font-weight: 900; color: GOLD; text-align: center; padding-left: 74px; line-height: 1.3; }
    .qg { display: grid; grid-template-columns: 64px 1fr; gap: 10px; border-radius: 20px; background: CELL; border: 2px solid GOLD; overflow: hidden; }
    .qs { writing-mode: vertical-rl; transform: rotate(180deg); font-weight: 900; font-size: 36px; letter-spacing: .06em; text-align: center; line-height: 64px; }
    .ql { padding: 4px 10px 4px 0; } .qr .chi { font-size: 56px; text-align: center; line-height: 1.2; }
    .qc { font-size: 31px; padding: 9px 0 13px; border-radius: 14px; } .qc.kem { font-size: 26px; padding: 12px 0 16px; letter-spacing: 0; }"""
    return shell(t, dur, segs, css, out)


def dev_thapnien(t, dur, segs):
    """Mỗi thập niên một hàng, năm phạm là ô son."""
    rows = "".join(f'<div class="tr rv"><div class="tl">{str(d)[:3]}x</div><div class="tys">' +
                   "".join(f'<span class="pill hopk" data-y="{y}">{y}</span>' for y in ys) + "</div></div>" for d, ys in t["theo"].items())
    css = """
    .tr { height: 149px; display: grid; grid-template-columns: 170px 1fr; align-items: center; border-radius: 22px; background: CELL; border: 2px solid GOLD; }
    .tl { text-align: center; font-size: 50px; font-weight: 900; color: GOLD; line-height: 1.2; }
    .tys { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; padding-right: 12px; }
    .hopk { font-size: 49px; padding: 18px 0 22px; border-radius: 16px; background: VBAD; color: #fff; letter-spacing: -.02em; }"""
    return shell(t, dur, segs, css, rows)


def dev_bac(t, dur, segs):
    """Ba bậc: 1 tuổi hai hạn (thẻ lớn), nhóm một hạn, nhóm không vướng."""
    a, b, c = t["bac"]
    x = a["rows"][0]
    out = (f'<div class="b1 rv" data-chi="{x["chi"]}"><div class="chi">{x["chi"]}</div><div><div class="lab xau hl">{a["lab"]}</div>'
           f'<div class="w1">{x["why"]}</div><div class="yr">{ys_txt(x["years"])}</div></div></div>')
    cell = lambda r: f'<div class="b2 rv" data-chi="{r["chi"]}"><div class="chi">{r["chi"]}</div><div class="w2">{r["why"].replace(", ", "<br/>")}</div></div>'  # noqa: E731
    out += f'<div class="bl"><div class="lab thuong ll">{b["lab"]}</div><div class="g5">{"".join(map(cell, b["rows"]))}</div></div>'
    out += (f'<div class="bl"><div class="lab hop ll">{c["lab"]}</div><div class="g6">' +
            "".join(f'<div class="b3 rv" data-chi="{r["chi"]}"><div class="chi">{r["chi"]}</div></div>' for r in c["rows"]) + "</div></div>")
    css = """
    .b1 { height: 340px; display: grid; grid-template-columns: 340px 1fr; align-items: center; border-radius: 30px; background: CELL; border: 6px solid VBAD; }
    .b1 .chi { font-size: 150px; text-align: center; } .hl { display: inline-block; font-size: 44px; border-radius: 16px; padding: 6px 28px 12px; }
    .w1 { font-size: 42px; font-weight: 900; color: GOLD; line-height: 1.35; margin: 8px 0; } .b1 .yr { font-size: 39px; white-space: nowrap; }
    .ll { height: 64px; border-radius: 16px; border: 2px solid GOLD; font-size: 36px; display: flex; align-items: center; justify-content: center; margin-bottom: 12px; }
    .g5 { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; } .g6 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
    .b2 { height: 236px; border-radius: 20px; background: CELL; border: 2px solid GOLD; display: flex; flex-direction: column; align-items: center; justify-content: center; }
    .b2 .chi { font-size: 62px; } .w2 { font-size: 30px; font-weight: 900; color: GOLD; text-align: center; line-height: 1.3; height: 80px; }
    .b3 { height: 136px; border-radius: 20px; background: CELL; border: 2px solid GOLD; display: flex; align-items: center; justify-content: center; }
    .b3 .chi { font-size: 78px; }"""
    return shell(t, dur, segs, css, out)


def dev_sao(t, dur, segs):
    """Nhóm sao nam | sao nữ + năm sinh; khối cuối là nhóm cùng sao xấu."""
    out = ""
    for g in t["groups"]:
        chips = "".join(f'<span class="pill sy" data-y="{y}">{y}</span>' for y in g["years"])
        out += (f'<div class="sg rv {"bad" if g["bad"] else ""}"><div class="sh"><span class="pill {g["ca"]}">NAM: {g["nam"].upper()}</span>'
                f'<span class="pill {g["cb"]}">NỮ: {g["nu"].upper()}</span></div><div class="sys">{chips}</div></div>')
    css = """
    .sg { border-radius: 24px; background: CELL; border: 2px solid GOLD; padding: 16px 16px 18px; } .sg.bad { border: 5px solid VBAD; }
    .sh { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 14px; } .sh .pill { font-size: 38px; padding: 6px 0 11px; }
    .sh .thuong { border: 2px solid GOLD; }
    .sys { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px 10px; } .sy { font-size: 56px; color: INK; padding: 0 0 5px; }"""
    return shell(t, dur, segs, css, out)


DEV = {"bang_khoi": dev_khoi, "bang_haicot": dev_haicot, "bang_so12": dev_so12, "bang_the12": dev_the12, "bang_gio12": dev_gio12,
       "bang_quy": dev_quy, "bang_thapnien": dev_thapnien, "bang_bac": dev_bac, "bang_sao": dev_sao}
B.HTML_BUILDERS.update(DEV)

# ================================================================== PLAN
SO = {1: "một", 2: "hai", 3: "ba", 4: "bốn", 5: "năm", 6: "sáu", 7: "bảy", 11: "mười một", 19: "mười chín", 29: "hai mươi chín"}


def cap(s: str) -> str:
    return s[0].upper() + s[1:]


def build_all(F: dict) -> list[dict]:
    items = []

    def add(n, style, theme, orn, bgm, family, title, script, shown, note, tags, **kw):
        it = B._base(f"fs_bang_{n:02d}", "", "", style, theme, "tuoi", 0, **kw)
        it.update({"bgm_file": bgm, "bgm_title": bgm[:-4].replace("_", " ").title(), "orn": orn, "title": title, "script": script,
                   "display_script": shown, "hook_type": "contrast_count", "narrative_structure": "mot_bang_nhieu_tuoi",
                   "hypothesis": "bang_nhieu_tuoi_thay_mot_tuoi", "topic_family": family, "angle": style, "format_test": "bang_1222",
                   "khuon": "khuon1", "batch_id": BATCH, "hold": True, "pkg_note": note, "tags_vi": tags, "facts_ref": f"fs_bang_facts.json#fs_bang_{n:02d}"})
        items.append(it)

    def rows(cs, rel):
        return [{"chi": c, "why": rel_label(rel[c]), "years": years(c)} for c in cs]

    def span(m):
        return f"{dm(m['start'])}–{dm(m['end'])}/2027"

    def j(cs):
        return ", ".join(cs)

    # 1
    f = F["fs_bang_01"]
    v, h = f["vuong"], f["thuan"]
    v = sorted(v, key=lambda c: "xung" not in f["quan_he"][c])
    assert v[0] == "Thân" and "xung" in f["quan_he"]["Thân"]
    add(1, "bang_khoi", "navy", "giua", "spellbound.mp3", "thang_gieng", f"Tháng Giêng 2027: {len(v)} tuổi dễ vướng, {len(h)} tuổi thuận",
        [f"Tháng Giêng này, {SO[len(v)]} tuổi dễ vướng mà {SO[len(h)]} tuổi lại thuận.", "Vướng nhất là Thân, vì tháng Dần xung thẳng với tuổi này.",
         "Dừng hình, xem tuổi nhà mình ở bên nào nhé."],
        [f"Tháng Giêng này, {len(v)} tuổi dễ vướng mà {len(h)} tuổi lại thuận.", "Vướng nhất là Thân, vì tháng Dần xung thẳng với tuổi này.",
         "Dừng hình, xem tuổi nhà mình ở bên nào nhé."],
        f"Tháng Giêng Đinh Mùi là tháng {f['can']} {f['chi']} ({span(f)}). Dễ vướng: " + "; ".join(f"{c} ({', '.join(f['quan_he'][c])} với {f['chi']})" for c in v)
        + ". Thuận: " + "; ".join(f"{c} ({', '.join(f['quan_he'][c])})" for c in h) + f". Các tuổi còn lại ({j(f['binh'])}) ở mức bình thường. "
        "Bảng chỉ xét chi của tháng, chưa xét chi của năm.",
        ["tử vi tháng Giêng 2027", "12 con giáp tháng 1 âm 2027", "tuổi nào tốt tháng Giêng 2027", "tháng Nhâm Dần"],
        kicker=f"THÁNG {f['can'].upper()} {f['chi'].upper()} · {span(f)}", title_main="THÁNG GIÊNG 2027", title_fs=62, title_gold=f"{len(v)} TUỔI VƯỚNG · {len(h)} TUỔI THUẬN",
        blocks=[{"lab": "DỄ VƯỚNG, NÊN CHẬM LẠI", "cls": "xau", "rows": rows(v, f["quan_he"])}, {"lab": "GẶP THÁNG THUẬN", "cls": "hop", "rows": rows(h, f["quan_he"])}],
        pulse='[data-chi="Thân"]', subfoot_text="XÉT THEO CHI THÁNG DẦN · TUỔI KHÁC: BÌNH THƯỜNG")
    # 2
    f = F["fs_bang_02"]
    v, h = f["vuong"], f["thuan"]
    v = sorted(v, key=lambda c: ("xung" not in f["quan_he"][c], -len(f["quan_he"][c]), CHI.index(c)))
    assert len(h) == 3
    add(2, "bang_haicot", "son", "day", "mystic_force.mp3", "thang_chap", f"Tháng Chạp Bính Ngọ: {len(h)} tuổi thuận, {len(v)} tuổi nên giữ",
        [f"Tháng Chạp này, {SO[len(h)]} tuổi thuận mà {SO[len(v)]} tuổi nên giữ nhịp.", f"{h[0]}, {h[1]} và {h[2]} gặp đúng tháng hợp, việc cuối năm dễ thở hơn.",
         "Tuổi bạn nằm ở cột nào?"],
        [f"Tháng Chạp này, {len(h)} tuổi thuận mà {len(v)} tuổi nên giữ nhịp.", f"{h[0]}, {h[1]} và {h[2]} gặp đúng tháng hợp, việc cuối năm dễ thở hơn.",
         "Tuổi bạn nằm ở cột nào?"],
        f"Tháng Chạp Bính Ngọ là tháng {f['can']} {f['chi']} ({span(f)}). Thuận: " + "; ".join(f"{c} ({', '.join(f['quan_he'][c])} với {f['chi']})" for c in h)
        + ". Nên giữ: " + "; ".join(f"{c} ({', '.join(f['quan_he'][c])})" for c in v) + f". Các tuổi còn lại ({j(f['binh'])}) ở mức bình thường. "
        "Bảng chỉ xét chi của tháng, chưa xét chi của năm.",
        ["tử vi tháng Chạp Bính Ngọ", "12 con giáp tháng 12 âm 2026", "tuổi nào tốt tháng Chạp", "tháng Tân Sửu"],
        kicker=f"THÁNG {f['can'].upper()} {f['chi'].upper()} · {span(f)}", title_main="THÁNG CHẠP BÍNH NGỌ", title_gold=f"{len(h)} TUỔI THUẬN · {len(v)} TUỔI GIỮ",
        blocks=[{"lab": "TUỔI THUẬN", "cls": "hop", "rows": rows(h, f["quan_he"])}, {"lab": "TUỔI NÊN GIỮ", "cls": "xau", "rows": rows(v, f["quan_he"])}],
        subfoot_text="XÉT THEO CHI THÁNG SỬU · TUỔI KHÁC: BÌNH THƯỜNG")
    # 3, 4
    for n, style, theme, orn, bgm, ten, am in ((3, "bang_so12", "ivory", "giua", "floating_cities.mp3", "Giêng", "Giêng 2027"),
                                               (4, "bang_the12", "red", "giua", "enchanted_journey.mp3", "Chạp", "Chạp Bính Ngọ")):
        f = F[f"fs_bang_{n:02d}"]
        k = f["khong_ngay_hop"]
        ds = f["tuoi"]
        names = k[0] if len(k) == 1 else f"{', '.join(k[:-1])} và {k[-1]}"
        assert 1 <= len(k) <= 3
        tail = "Ngày viền nét đứt là ngày hoàng đạo mượn tạm, không xung tuổi."
        w = {"Giêng": "Tháng Giêng này", "Chạp": "Tháng Chạp này"}[ten]
        add(n, style, theme, orn, bgm, "ngay_tot_thang", f"Ngày tốt tháng {am}: {12 - len(k)} tuổi có, {len(k)} tuổi phải mượn",
            [f"{w}, {SO[len(k)]} tuổi không có ngày nào hợp trọn.", f"{names} đành mượn ngày hoàng đạo không xung tuổi.", "Dừng hình, lưu lại ngày của tuổi bạn nhé."],
            [f"{w}, {len(k)} tuổi không có ngày nào hợp trọn.", f"{names} đành mượn ngày hoàng đạo không xung tuổi.", "Dừng hình, lưu lại ngày của tuổi bạn nhé."],
            f"Tháng {ten} từ {span(f)}. Ngày hợp tuổi = ngày hoàng đạo, có tam hợp hoặc lục hợp với tuổi, không Tam Nương, Nguyệt kỵ, Dương Công. "
            f"{tail} " + "; ".join(f"{c}: {', '.join(dm(x) for x in sorted(v['hop_tuoi'] + v['muon']))}" for c, v in ds.items()) + " (ngày dương lịch).",
            [f"ngày tốt tháng {ten} {'2027' if ten == 'Giêng' else 'Bính Ngọ'}", "ngày hoàng đạo theo tuổi", "xem ngày tốt 12 con giáp"],
            kicker=f"NGÀY DƯƠNG LỊCH · {span(f)}", title_main=f"NGÀY TỐT THÁNG {ten.upper()}", title_gold="12 TUỔI TRONG 1 BẢNG",
            tuoi=ds, pulse=",".join(f'[data-chi="{c}"]' for c in k), subfoot_text="Ô XANH: HỢP TUỔI · NÉT ĐỨT: HOÀNG ĐẠO, MƯỢN TẠM")
    # 5
    f = F["fs_bang_05"]
    ln, ch, ng = f["len"], f["chung"], f["ngang"]
    two = [c for c in CHI if [side(r) for r in f["bang"][c]].count(1) == 2 and -1 not in [side(r) for r in f["bang"][c]]]
    assert two == ["Hợi"] and side(f["bang"]["Tỵ"][0]) < 0
    add(5, "bang_quy", "cham", "phai", "mesmerize.mp3", "quy_dau_nam", f"Đầu năm 2027: {len(ln)} tuổi lên, {len(ch)} tuổi chững",
        [f"Ba tháng đầu năm, {SO[len(ln)]} tuổi đi lên còn {SO[len(ch)]} tuổi chững lại.", "Hợi đẹp nhất, hai tháng đầu đều gặp hợp.",
         "Dò từng tháng của tuổi bạn nhé."],
        [f"Ba tháng đầu năm, {len(ln)} tuổi đi lên còn {len(ch)} tuổi chững lại.", "Hợi đẹp nhất, 2 tháng đầu đều gặp hợp.",
         "Dò từng tháng của tuổi bạn nhé."],
        "Tháng Giêng Nhâm Dần, tháng Hai Quý Mão, tháng Ba Giáp Thìn "
        f"({dm(f['thang'][0]['start'])}–{dm(f['thang'][2]['end'])}/2027). Lên (số tháng hợp nhiều hơn số tháng vướng): {j(ln)}. Chững: {j(ch)}. Ngang: {j(ng)}. "
        "Bảng chỉ xét chi của từng tháng, chưa xét chi của năm.",
        ["tử vi đầu năm 2027", "12 con giáp quý 1 2027", "tháng 1 2 3 âm lịch 2027"],
        kicker=f"BA THÁNG ÂM ĐẦU NĂM · {dm(f['thang'][0]['start'])}–{dm(f['thang'][2]['end'])}/2027", title_main="ĐẦU NĂM 2027",
        title_gold=f"{len(ln)} TUỔI LÊN · {len(ch)} TUỔI CHỮNG", heads=["GIÊNG (DẦN)", "HAI (MÃO)", "BA (THÌN)"], bang=f["bang"],
        groups=[{"lab": "LÊN", "cls": "hop", "chi": ln}, {"lab": "NGANG", "cls": "thuong", "chi": ng}, {"lab": "CHỮNG", "cls": "xau", "chi": ch}],
        pulse='[data-chi="Hợi"]', subfoot_text="HỢP, XUNG, HÌNH, HẠI, PHÁ VỚI CHI THÁNG")
    # 6
    f = F["fs_bang_06"]
    top, bot, yr = f["len_huong"], f["can_giu"], f["quan_he_nam"]
    assert top[0] == "Ngọ" and side(yr["Dậu"]) == 0 and "Dậu" in top and not yr["Dậu"]
    why6 = {c: rel_label(yr[c]) for c in CHI} | {"Dậu": "KHÔNG XUNG, HÌNH, HẠI", "Mùi": "NĂM TUỔI, TAM TAI"}
    for c in ("Mão", "Hợi"):
        assert c in f["tam_tai"]
        why6[c] += ", CUỐI TAM TAI"
    r6 = lambda cs: [{"chi": c, "why": why6[c], "years": years(c)} for c in cs]  # noqa: E731
    add(6, "bang_khoi", "jade", "dinh", "anamalie.mp3", "len_huong", f"Năm 2027: {len(top)} tuổi lên hương, {len(bot)} tuổi cần giữ",
        ["Vừa hết năm tuổi, Ngọ bước ngay lên đầu bảng hai không hai bảy.", f"Cả bảng có {SO[len(top)]} tuổi lên hương, {SO[len(bot)]} tuổi cần giữ.",
         "Nhà bạn có ai trong này không?"],
        ["Vừa hết năm tuổi, Ngọ bước ngay lên đầu bảng 2027.", f"Cả bảng có {len(top)} tuổi lên hương, {len(bot)} tuổi cần giữ.", "Nhà bạn có ai trong này không?"],
        f"Lên hương: Ngọ (lục hợp Mùi), Mão và Hợi (tam hợp Mùi, năm cuối Tam Tai), Dậu (không hợp nhưng cũng không xung, hình, hại với năm Mùi, điểm cộng dồn khá nhất nhóm còn lại). Cần giữ: Sửu (xung, hình), Mùi (năm tuổi), "
        "Tuất (hình, phá). Xếp theo quan hệ chi với năm, có cộng thêm Tam Tai, Kim Lâu, sao hạn và nạp âm; từng năm sinh có thể chênh nhau.",
        ["tuổi lên hương 2027", "con giáp may mắn 2027", "tuổi cần giữ 2027", "tử vi 2027"],
        kicker="ĐINH MÙI · TỪ 6/2/2027", title_main="NĂM 2027", title_gold=f"{len(top)} TUỔI LÊN · {len(bot)} TUỔI GIỮ",
        blocks=[{"lab": "LÊN HƯƠNG", "cls": "hop", "rows": r6(top)}, {"lab": "CẦN GIỮ", "cls": "xau", "rows": r6(bot)}],
        pulse='[data-chi="Ngọ"]', subfoot_text="XÉT CHI NĂM MÙI, TAM TAI, KIM LÂU, SAO HẠN")
    # 7
    f = F["fs_bang_07"]
    add(7, "bang_thapnien", "tim", "giua", "dark_fog.mp3", "kim_lau", f"Kim Lâu 2027: {f['so_pham']} năm sinh, có năm của bạn không?",
        [f"Kim Lâu năm tới gọi tên {SO[f['so_pham']]} năm sinh.", "Lấy tuổi mụ chia chín, dư một, ba, sáu, tám là phạm.", "Dò xem có năm của bạn không nhé."],
        [f"Kim Lâu năm tới gọi tên {f['so_pham']} năm sinh.", "Lấy tuổi mụ chia 9, dư 1, 3, 6, 8 là phạm.", "Dò xem có năm của bạn không nhé."],
        f"Người sinh 1950–2015 phạm Kim Lâu năm Đinh Mùi 2027: {', '.join(map(str, f['nam_sinh']))}. Cách tính: tuổi mụ = 2027 trừ năm sinh cộng 1, chia 9 dư 1, 3, 6, 8. "
        "Người xưa xét Kim Lâu khi cưới hỏi và làm nhà. Sinh trước Tết thì lấy năm âm lịch.",
        ["Kim Lâu 2027", "tuổi Kim Lâu 2027", "Kim Lâu làm nhà 2027", "Kim Lâu cưới hỏi 2027"],
        kicker="XÉT KHI CƯỚI HỎI, LÀM NHÀ", title_main="KIM LÂU 2027", title_gold="CÓ NĂM SINH CỦA BẠN?", theo=f["theo_thap_nien"],
        subfoot_text="TUỔI MỤ CHIA 9 DƯ 1 · 3 · 6 · 8 · TÍNH NĂM ÂM")
    # 8
    f = F["fs_bang_08"]
    assert f["hai_han"] == ["Mùi"]
    why8 = {c: "TAM TAI" if c in f["tam_tai"] else ", ".join(SHORT_REL[x] for x in f["quan_he"][c]) for c in f["mot_han"]}
    tt1, th1 = [c for c in f["mot_han"] if c in f["tam_tai"]], [c for c in f["mot_han"] if c not in f["tam_tai"]]
    k = f["khong"]
    add(8, "bang_bac", "amber", "day", "lightless_dawn.mp3", "tam_tai", f"Tam Tai 2027: 1 tuổi gánh hai hạn, {len(k)} tuổi nhẹ",
        ["Năm hai không hai bảy, chỉ một tuổi gánh hai hạn cùng lúc.", "Đó là Mùi, vừa Tam Tai vừa gặp năm tuổi.", f"Còn {SO[len(k)]} tuổi không vướng hạn nào trong hai hạn này."],
        ["Năm 2027, chỉ 1 tuổi gánh hai hạn cùng lúc.", "Đó là Mùi, vừa Tam Tai vừa gặp năm tuổi.", f"Còn {len(k)} tuổi không vướng hạn nào trong hai hạn này."],
        f"Hai hạn được xét: Tam Tai (nhóm Hợi, Mão, Mùi; 2027 là năm cuối) và phạm Thái Tuế năm Mùi (năm tuổi, xung, hình, hại, phá). Hai hạn: Mùi. "
        f"Một hạn: {j(tt1)} (Tam Tai), " + ", ".join(f"{c} ({', '.join(f['quan_he'][c])})" for c in th1) + f". Không vướng hai hạn này: {j(k)}.",
        ["Tam Tai 2027", "phạm Thái Tuế 2027", "tuổi Mùi 2027", "năm tuổi 2027"],
        kicker="TAM TAI + THÁI TUẾ · ĐINH MÙI", title_main="HẠN NĂM 2027", title_fs=62, title_gold=f"1 TUỔI GÁNH ĐÔI · {len(k)} TUỔI NHẸ",
        bac=[{"lab": "HAI HẠN CÙNG LÚC", "rows": [{"chi": "Mùi", "why": "TAM TAI + NĂM TUỔI", "years": years("Mùi")}]},
             {"lab": f"{len(f['mot_han'])} TUỔI MỘT HẠN", "rows": [{"chi": c, "why": why8[c]} for c in tt1 + th1]},
             {"lab": f"{len(k)} TUỔI KHÔNG VƯỚNG HAI HẠN NÀY", "rows": [{"chi": c, "why": ""} for c in k]}],
        pulse='[data-chi="Mùi"]', subfoot_text="THÁI TUẾ: NĂM TUỔI, XUNG, HÌNH, HẠI, PHÁ")
    # 9
    f = F["fs_bang_09"]
    assert f["ca_hai_sao_tot"] == [] and len(f["sao_xau"]) == 1
    n9, x9 = f["so_sang"], f["ca_hai_sao_xau"]
    cls = {"cát": "hop", "trung": "thuong", "hung": "xau"}
    gs = []
    for key_, ys in sorted(f["sang_sao"].items(), key=lambda kv: kv[1][0]):
        a, b = key_.split(" | ")
        gs.append({"nam": a, "nu": b, "ca": cls[SH.NHOM[a]], "cb": cls[SH.NHOM[b]], "years": ys, "bad": False})
    a, b = f["sao_xau"][0]
    gs.append({"nam": a, "nu": b, "ca": "xau", "cb": "xau", "years": x9, "bad": True})
    add(9, "bang_sao", "navy", "trai", "ossuary_1_a_beginning.mp3", "sao_han", f"Sao hạn 2027: {n9} năm sinh sao sáng, {len(x9)} năm nên giữ",
        ["Năm tới, không năm sinh nào mà nam nữ cùng gặp sao tốt.", f"Nhưng {SO[n9]} năm này một bên sao tốt, bên kia sao trung.", "Dừng hình tìm năm sinh nhà bạn nhé."],
        ["Năm tới, không năm sinh nào mà nam nữ cùng gặp sao tốt.", f"Nhưng {n9} năm này một bên sao tốt, bên kia sao trung.", "Dừng hình tìm năm sinh nhà bạn nhé."],
        f"Tính cho người sinh 1955–2010, theo tuổi mụ năm 2027. {n9} năm sinh có một bên sao tốt, bên kia sao trung: "
        + "; ".join(f"nam {g['nam']}, nữ {g['nu']}: {', '.join(map(str, g['years']))}" for g in gs[:-1])
        + f". {len(x9)} năm sinh nam {a}, nữ {b}: {', '.join(map(str, x9))}. Các năm sinh còn lại nam nữ khác nhau nên tra riêng.",
        ["sao hạn 2027", "sao chiếu mệnh 2027", "cúng sao giải hạn 2027", "bảng sao hạn nam nữ 2027"],
        kicker="NAM NỮ SINH 1955–2010 · ĐINH MÙI", title_main="SAO HẠN 2027", title_gold=f"{n9} NĂM SÁNG · {len(x9)} NĂM GIỮ", groups=gs,
        subfoot_text="XANH: SAO TỐT · ĐỎ: SAO XẤU · CÒN LẠI: SAO TRUNG")
    # 10
    f = F["fs_bang_10"]
    assert f["sang_mung_2"] == ["Tuất"] and f["tuoi"]["Tuất"]["mung"] == 2
    add(10, "bang_gio12", "ivory", "phai", "hiding_your_reality.mp3", "xuat_hanh", "Xuất hành mùng 1 Tết 2027: 11 tuổi đi, 1 tuổi đợi",
        ["Mùng một Tết này, riêng tuổi Tuất nên đợi sang mùng hai.", "Vì mùng một là ngày Thìn, xung với Tuất.", "Dừng hình, lưu giờ của tuổi bạn nhé."],
        ["Mùng 1 Tết này, riêng tuổi Tuất nên đợi sang mùng 2.", "Vì mùng 1 là ngày Thìn, xung với Tuất.", "Dừng hình, lưu giờ của tuổi bạn nhé."],
        "Mùng 1 Tết Đinh Mùi là Thứ Bảy 6/2/2027, ngày Bính Thìn. Giờ hoàng đạo hợp tuổi: " + "; ".join(
            f"{c}: {', '.join(v['gio'])}" + (f" (mùng {v['mung']}, {dm(v['duong'])})" if v["mung"] > 1 else "") for c, v in f["tuoi"].items()) + ".",
        ["xuất hành mùng 1 Tết 2027", "giờ xuất hành đầu năm 2027", "giờ hoàng đạo mùng 1 Tết", "xuất hành theo tuổi"],
        kicker="THỨ BẢY 6/2/2027 · NGÀY BÍNH THÌN", title_main="XUẤT HÀNH MÙNG 1 TẾT", title_gold="GIỜ HỢP 12 TUỔI", tuoi=f["tuoi"],
        pulse='[data-chi="Tuất"]', subfoot_text="GIỜ HOÀNG ĐẠO, TAM HỢP HOẶC LỤC HỢP VỚI TUỔI")
    return items


# ================================================================== SOÁT
def lint(plan: list[dict]) -> None:
    import hf_novelty as nv
    from audio_script_rules import comma_ending, markup_leaks
    errs = []
    nv.corpus.cache_clear()
    for it in plan:
        rid = it["id"]
        if len(it["title"]) > 60:
            errs.append(f"{rid}: tiêu đề {len(it['title'])} ký tự")
        for w in ("phát tài", "giàu", "trúng", "tuổi dê", "tuổi lợn", "tuổi mèo", "tai ương", "tiền"):
            if w in " ".join(it["script"] + [it["title"], it["pkg_note"]]).lower():
                errs.append(f"{rid}: cụm cấm {w}")
        for s in it["script"]:
            if any(ch.isdigit() for ch in s) or comma_ending(s):
                errs.append(f"{rid}: lời lỗi '{s}'")
            if len([c for c in CHI if re.search(rf"\b{c}\b", s)]) > 3:
                errs.append(f"{rid}: quá 3 tên chi '{s}'")
        if markup_leaks(it["script"]) or not 2 <= len(it["script"]) <= 3 or len(it["script"]) != len(it["display_script"]):
            errs.append(f"{rid}: script")
        assert (ROOT / "bgm" / it["bgm_file"]).exists()
        d = [x for x in nv.duplicates("fs", it["title"]) if "fs_bang" not in x[0]]
        print(f"  {rid} [{len(it['title'])}] {it['title']}" + (f"   ~ gần: {d[0][0]} '{d[0][1]}'" if d else ""))
    if errs:
        raise SystemExit("LINT LỖI:\n" + "\n".join(errs))


class _Txt(HTMLParser):
    """Lấy chữ HIỆN trong #board, gom theo thẻ có data-chi, và mọi data-y."""
    def __init__(self):
        super().__init__()
        self.stack, self.chi, self.free, self.board = [], {}, [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("br", "meta", "circle", "rect", "path"):
            return
        self.stack.append((tag, a))
        if a.get("id") == "board":
            self.board = len(self.stack)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        while self.stack and self.stack.pop()[0] != tag:
            pass
        if self.board and len(self.stack) < self.board:
            self.board = None

    def handle_data(self, data):
        s = data.strip()
        if not s or not self.board:
            return
        c = next((a["data-chi"] for _t, a in reversed(self.stack) if "data-chi" in a), None)
        (self.chi.setdefault(c, []) if c else self.free).append((s, self.stack[-1][1].get("class", "")))


def verify(plan: list[dict], F: dict) -> None:
    """Đọc chữ trong HTML đã dùng để render, so với facts (đọc lại từ đĩa)."""
    disk = json.loads(FACTS_FILE.read_text(encoding="utf-8"))
    assert disk == F, "facts trên đĩa khác lần tính lại"
    for it in plan:
        rid, f = it["id"], disk[it["id"]]
        p = _Txt()
        p.feed((B.COMP / f"_tb_{rid}.html").read_text(encoding="utf-8").split("<body>")[1])
        got = p.chi
        for c, toks in got.items():
            assert toks[0][0] == c, (rid, c, toks)
        n = rid[-2:]
        yr_of = lambda c: [int(x) for x in re.findall(r"\b(?:19|20)\d\d\b", " ".join(s for s, _ in got[c]))]  # noqa: E731
        if n in ("01", "02", "06"):
            hi, lo = (f["thuan"], f["vuong"]) if n != "06" else (f["len_huong"], f["can_giu"])
            assert set(got) == set(hi) | set(lo)
            for c in got:
                cls = got[c][1][1]
                assert ("hop" in cls) == (c in hi) and ("xau" in cls) == (c in lo), (rid, c)
                assert yr_of(c) == [y for y in range(LO, HI + 1) if (y - 4) % 12 == CHI.index(c)], (rid, c)
                rel = f["quan_he" if n != "06" else "quan_he_nam"][c]
                assert all(r.upper() in got[c][1][0] for r in rel), (rid, c, got[c])
        elif n in ("03", "04"):
            assert list(got) == CHI
            for c in CHI:
                want = sorted(f["tuoi"][c]["hop_tuoi"] + f["tuoi"][c]["muon"])
                assert [s for s, _ in got[c][1:]] == [dm(x) for x in want] and 2 <= len(want) <= 3, (rid, c, got[c])
                assert ["hop" in k for _, k in got[c][1:]] == [x in f["tuoi"][c]["hop_tuoi"] for x in want]
        elif n == "05":
            assert list(got) == f["len"] + f["ngang"] + f["chung"] and len(got) == 12
            for c in CHI:
                for (s, k), r in zip(got[c][1:], f["bang"][c], strict=True):
                    assert ("hop" in k) == bool(set(r) & set(GOOD)) and (s == "·") == (not r), (rid, c, s, r)
                    assert s == "·" or set(re.split(r", | \(", s.lower().rstrip(")"))) == {SHORT_REL[x].lower() for x in r}, (rid, c, s, r)
        elif n == "07":
            ys = [int(s) for s, k in p.free if "hopk" in k]
            assert ys == f["nam_sinh"] and len(ys) == 29, (rid, ys)
        elif n == "08":
            assert list(got)[:1] == f["hai_han"] and set(list(got)[1:6]) == set(f["mot_han"]) and list(got)[6:] == f["khong"]
            for c in f["mot_han"]:
                assert (got[c][1][0] == "TAM TAI") == (c in f["tam_tai"]), (rid, c)
        elif n == "09":
            ys = [int(s) for s, k in p.free if "sy" in k.split()]
            assert sorted(ys) == sorted(sum(f["sang_sao"].values(), []) + f["ca_hai_sao_xau"]) and len(ys) == len(set(ys)), (rid, ys)
        else:
            assert list(got) == CHI
            for c in CHI:
                assert [s for s, k in got[c] if "gc" in k] == f["tuoi"][c]["gio"], (rid, c)
                assert any("ĐI MÙNG 2" in s for s, _ in got[c]) == (f["tuoi"][c]["mung"] == 2)
        nums = [int(x) for x in re.findall(r"(\d+) tuổi|(\d+) năm", it["title"]) for x in x if x]
        print(f"  {rid}: bảng khớp facts; số trong tiêu đề {nums}")


def write_packaging(plan: list[dict]) -> None:
    def ua(x: str) -> str:
        return "".join(c for c in unicodedata.normalize("NFD", x.replace("đ", "d").replace("Đ", "D")) if not unicodedata.combining(c))
    for it in plan:
        path = PKG / f"{it['id']}.json"
        old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}     # giữ giờ Lead đã hẹn
        pkg = {"insight": f"{it['title']}. {it['pkg_note']} Kiến thức truyền thống, để tham khảo.",
               "hashtags": ["#Shorts", "#phongthuy", "#tuvi2027", "#dinhmui2027"], "tags": [ua(x).lower() for x in it["tags_vi"]], "tags_vi": it["tags_vi"],
               "cta": "Bạn tuổi gì? Dừng hình dò bảng rồi kể ở bình luận nhé.", "format_test": it["format_test"], "audio_profile": it["audio_profile"],
               "duration_band": it["duration_band"], "device": it["style"], "theme": it["theme"], "topic_family": it["topic_family"],
               "angle": it["angle"], "day": old.get("day", ""), "slot": old.get("slot", ""), "hold": old.get("hold", True)}
        path.write_text(json.dumps(pkg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def grab(mp4: Path, t: float, w: int) -> Image.Image:
    p = RENDER_DIR / "_grab.png"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(mp4), "-frames:v", "1", "-vf", f"scale={w}:-2", str(p)], check=True)
    return Image.open(p).convert("RGB").copy()


def make_sheet(plan: list[dict]) -> None:
    w, h, lab, cols = 400, 711, 34, 6
    cells = []
    for it in plan:
        mp4 = OUT / f"{it['id']}.mp4"
        if mp4.exists():
            dur = json.loads((OUT / f"{it['id']}.render.json").read_text(encoding="utf-8"))["duration_s"]
            cells += [(f"{it['id']} · giây 1", grab(mp4, 1.0, w)), (f"{it['id']} · đủ bảng", grab(mp4, dur - 1.0, w))]
    if not cells:
        print("chưa có mp4 để ghép")
        return
    rows = math.ceil(len(cells) / cols)
    sheet = Image.new("RGB", (cols * (w + 8), rows * (h + lab)), "white")
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 22)
    for i, (name, im) in enumerate(cells):
        x, y = i % cols * (w + 8), i // cols * (h + lab)
        sheet.paste(im, (x, y + lab))
        d.text((x + 6, y + 5), name, fill="black", font=font)
    sheet.save(SHEET, quality=90)
    print("tờ ghép:", SHEET, sheet.size)


def trash(p: Path) -> None:
    if p.exists():
        shutil.move(str(p), str(Path.home() / ".Trash" / f"{p.stem}_{dt.datetime.now():%H%M%S%f}{p.suffix}"))


def main() -> int:
    ap = argparse.ArgumentParser()
    for x in ("--plan-only", "--render", "--force", "--verify", "--sheet", "--html"):
        ap.add_argument(x, action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    F = compute()
    plan = build_all(F)
    lint(plan)
    if a.plan_only or a.render or a.html:       # --verify / --sheet chỉ đọc
        FACTS_FILE.parent.mkdir(parents=True, exist_ok=True)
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
                trash(RENDER_DIR / f"{it['id']}.mp4")
                txt = RENDER_DIR / f"{it['id']}.txt"
                if txt.exists() and txt.read_text(encoding="utf-8").split("\n")[:-1] != it["script"]:
                    trash(RENDER_DIR / f"{it['id']}.wav")
            try:
                B.render_one(it)
            except (AssertionError, subprocess.SubprocessError) as e:
                print(f"[{it['id']}] LỖI: {str(e)[:900]}", flush=True)
                bad.append(it["id"])
                continue
            T.normalize_loudness(it)
            T.publish_to_out(it)
        print("CHƯA ĐẠT:", bad or "không có")
    if a.verify or a.render:
        verify([it for it in want if it["id"] not in bad], F)
    if a.sheet or a.render:
        make_sheet(plan)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

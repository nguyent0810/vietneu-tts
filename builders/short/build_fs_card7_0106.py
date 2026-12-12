"""Thử khuôn FS "thẻ con giáp" 7–10 s (6 short, đăng 02:00 UTC 06–11/01/2027).

Chỉ thay vào ô đang THUA (scorecard 12/12): "Tháng X: N ngày hoàng đạo" (fs_d2_*, fsr47_*) và
"Sinh năm X mệnh gì, hợp màu gì" (fs_007_*). Không đụng hd_* / tra cứu 2027 / ngày tốt.

Mọi quan hệ chi (tam hợp, lục hợp, xung, hình, hại, phá) và màu ngũ hành sinh bằng code từ bảng chuẩn:
  fs_calendar.canchi (bảng), fs_calendar.batrach.chi_rel, fs_calendar.amlich (khoảng ngày tháng âm),
  fs_calendar.mau (bảng HANH_MAU của kênh).

    .venv/bin/python builders/short/build_fs_card7_0106.py            # ghi spec + plan + packaging
    .venv/bin/python builders/short/build_fs_card7_0106.py --render   # + render từng bài, tuần tự, có QA
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from fs_calendar import amlich as A  # noqa: E402
from fs_calendar import batrach as BT  # noqa: E402
from fs_calendar import canchi as K  # noqa: E402
from fs_calendar import ngaytot as NT  # noqa: E402
from fs_calendar import mau as FMN  # noqa: E402

FS = ROOT / "output" / "cl_staging" / "fs"
SPECS = ROOT / "output" / "cl_staging" / "studio_specs"
PKG = FS / "packaging"
PLAN = FS / "plan_fs_card7_0106.json"
FACTS = FS / "card7_0106_facts.json"
BATCH = "fs_card7_0106"
SLOT = "02:00"  # UTC = 09:00 VN (PO 12/12)

HAN = dict(zip(K.CHI, "子丑寅卯辰巳午未申酉戌亥"))
HAN_HANH = {"Kim": "金", "Mộc": "木", "Thủy": "水", "Hỏa": "火", "Thổ": "土"}
SO = {2: "hai", 3: "ba", 4: "bốn", 5: "năm"}
# Ô màu (swatch) cho đúng tên màu trong HANH_MAU; thiếu tên -> dừng.
SW = {"trắng": "#F4F1EA", "xám": "#9A9A9A", "bạc": "#C9CDD2", "vàng": "#E3B23C", "nâu đất": "#8A5A2B",
      "xanh lá": "#3E9B4F", "đen": "#141414", "xanh nước biển": "#2F5FA8", "đỏ": "#D3302F", "hồng": "#E889A8", "tím": "#7E4BA8"}

# Trọng số chấm điểm hợp/kỵ (tháng nặng gấp đôi năm). Hình/xung/hại với Thái Tuế loại khỏi danh sách "may".
W_REL = {"tam hợp": 2, "lục hợp": 2, "lục xung": -3, "tam hình": -2, "tương hình": -2, "lục hại": -2, "lục phá": -1}
NEG = {"lục xung", "tam hình", "tương hình", "lục hại"}


def rels(a: str, b: str) -> list[str]:
    """MỌI quan hệ giữa hai chi (chi_rel chỉ trả một; vd Sửu–Mùi vừa xung vừa hình, Dần–Hợi vừa hợp vừa phá)."""
    if a == b:
        return []
    out = []
    pair = lambda T: any({a, b} == set(p) for p in T)  # noqa: E731
    if any(a in g and b in g for g in K.TAM_HOP):
        out.append("tam hợp")
    if pair(K.LUC_HOP):
        out.append("lục hợp")
    if pair(K.LUC_XUNG):
        out.append("lục xung")
    if any(a in g and b in g for g in K.TAM_HINH):
        out.append("tam hình")
    if pair(K.TU_HINH_PAIRS):
        out.append("tương hình")
    if pair(K.LUC_HAI):
        out.append("lục hại")
    if pair(K.LUC_PHA):
        out.append("lục phá")
    rel = BT.chi_rel(a, b)
    assert (rel == "bình thường") if not out else (rel in out), (a, b, out, rel)
    return out


def month(ly: int, lm: int) -> dict:
    s = dt.date(*reversed(A.lunar2solar(1, lm, ly, 0)))
    ent = next(r for r in A.month_lengths(ly) if r[0] == lm and not r[1])
    e = s + dt.timedelta(days=ent[3] - 1)
    mchi = K.CHI[(lm + 1) % 12]                      # Giêng = Dần ... Chạp = Sửu
    assert NT.fact(s)["tiet_thang"] == mchi, (ly, lm, NT.fact(s)["tiet_thang"], mchi)
    ycan, ychi = K.can_chi(ly)
    mcan = K.CAN[((ly - 4) % 10 * 2 + 2 + lm - 1) % 10]   # Ngũ Hổ Độn: năm Giáp/Kỷ -> Giêng Bính Dần
    return {"ly": ly, "lm": lm, "start": s, "end": e, "chi": mchi, "can": mcan, "ychi": ychi, "ycan": ycan}


def lucky(m: dict, n_max: int = 4) -> list[dict]:
    rows = []
    for c in K.CHI:
        if c in (m["chi"],):
            continue
        rm, ry = rels(c, m["chi"]), rels(c, m["ychi"])
        if NEG & set(ry):                              # phạm Thái Tuế năm -> không xếp vào "may"
            continue
        sc = 2 * sum(W_REL[r] for r in rm) + sum(W_REL[r] for r in ry)
        if sc <= 0 or not ({"tam hợp", "lục hợp"} & set(rm + ry)):
            continue
        hop_m = [r for r in rm if r in ("tam hợp", "lục hợp")]
        hop_y = [r for r in ry if r in ("tam hợp", "lục hợp")]
        if hop_m and hop_y:
            why = f"{hop_m[0]} tháng, {hop_y[0]} năm"
        elif hop_m:
            why = f"{hop_m[0]} tháng {m['chi']}"
        else:
            why = f"{hop_y[0]} năm {m['ychi']}"
        rows.append({"chi": c, "score": sc, "rel_thang": rm, "rel_nam": ry, "why": why})
    rows.sort(key=lambda r: (-r["score"], K.CHI.index(r["chi"])))
    return rows[:n_max]


def caution(m: dict) -> list[dict]:
    out = []
    for c in K.CHI:
        rm = [r for r in rels(c, m["chi"]) if r in NEG]
        if rm:
            short = [r.split()[-1] for r in rm]          # "lục xung" -> "xung"
            out.append({"chi": c, "rel_thang": rm, "why": f"{' + '.join(short)} tháng {m['chi']}",
                        "score": -sum(W_REL[r] for r in rm)})
    out.sort(key=lambda r: (-r["score"], K.CHI.index(r["chi"])))
    return out


def rel_path(p: Path) -> str:
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


def hop_text(rows: list[dict], m: dict) -> str:
    """'Tỵ, Dậu hợp tháng Sửu, Dần hợp năm Ngọ': nhóm theo nơi hợp (tháng / năm / cả hai), đúng với dòng `why` trên thẻ."""
    groups: dict[str, list[str]] = {}
    for r in rows:
        hm = {"tam hợp", "lục hợp"} & set(r["rel_thang"])
        hy = {"tam hợp", "lục hợp"} & set(r["rel_nam"])
        key = (f"hợp cả tháng {m['chi']} lẫn năm {m['ychi']}" if hm and hy
               else f"hợp tháng {m['chi']}" if hm else f"hợp năm {m['ychi']}")
        groups.setdefault(key, []).append(r["chi"])
    return ", ".join(f"{', '.join(v)} {k}" for k, v in groups.items())


def ddmm(d: dt.date) -> str:
    return f"{d.day}/{d.month}"


def join_vi(xs):
    return FMN.join_vi(list(xs))


def spec(rid, kicker, lines, card, bgm, foot):
    return {"id": rid, "channel": "fs", "lane": "con_giap_card", "theme": "son-mai", "kicker": kicker,
            "foot": foot, "lines": lines, "scenes": [dict(device="con_giap_card", line=0, ghost="", **card)],
            "tts": True, "voice_series": "fs", "loop": False, "tail": 3.6, "capGroup": 5,
            "audio": {"pool": "fs", "bgm": bgm, "bgm_gain": 0.3},
            "out": f"output/cl_staging/fs/out/{rid}.mp4"}


def build_all() -> tuple[list[dict], list[dict], dict]:
    chap, gieng = month(2026, 12), month(2027, 1)
    assert (chap["can"], chap["chi"], gieng["can"], gieng["chi"]) == ("Tân", "Sửu", "Nhâm", "Dần"), (chap, gieng)
    L1, C1, L2, C2 = lucky(chap), caution(chap), lucky(gieng), caution(gieng)
    tet = gieng["start"]
    xd_good = [c for c in K.CHI if {"tam hợp", "lục hợp"} & set(rels(c, gieng["ychi"]))]
    xd_bad = [c for c in K.CHI if NEG & set(rels(c, gieng["ychi"]))]
    xd_good.sort(key=lambda c: (0 if "tam hợp" in rels(c, gieng["ychi"]) else 1, K.CHI.index(c)))
    facts = {
        "thang_chap_binh_ngo": {"am": "tháng 12 Bính Ngọ", "duong": [chap["start"].isoformat(), chap["end"].isoformat()],
                                "can_chi_thang": f"{chap['can']} {chap['chi']}", "may": L1, "can_trong": C1},
        "thang_gieng_dinh_mui": {"am": "tháng 1 Đinh Mùi", "duong": [gieng["start"].isoformat(), gieng["end"].isoformat()],
                                 "can_chi_thang": f"{gieng['can']} {gieng['chi']}", "may": L2, "can_trong": C2},
        "xong_dat_2027": {"tet": tet.isoformat(), "hop": {c: rels(c, "Mùi") for c in xd_good},
                          "tranh": {c: rels(c, "Mùi") for c in xd_bad}},
        "mau_menh": {h: FMN.mau(h) for h in ("Kim", "Mộc", "Thủy", "Hỏa", "Thổ")},
        "luat": "may = có tam/lục hợp với chi tháng hoặc năm, điểm 2*tháng+năm > 0, không xung/hình/hại Thái Tuế; "
                "cẩn trọng = xung/hình/hại với chi tháng; xông đất = tam/lục hợp với Mùi, tránh xung/hình/hại Mùi.",
    }
    foot = "Theo truyền thống · để tham khảo"
    rng_c = f"{ddmm(chap['start'])}–{ddmm(chap['end'])}/2027"
    rng_g = f"{ddmm(gieng['start'])}–{ddmm(gieng['end'])}/2027"
    items, pkgs = [], {}

    def add(rid, day, sp, title, insight, tags_vi, tags, kind, bgm):
        SPECS.mkdir(parents=True, exist_ok=True)
        (SPECS / f"{rid}.json").write_text(json.dumps(sp, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        assert len(title) <= 40, (title, len(title))
        items.append({"id": rid, "day": day, "slot": SLOT, "series": "fs", "lane": "con_giap_card",
                      "style": "con_giap_card", "device": "con_giap_card", "format_subtag": kind,
                      "theme": "son-mai", "bgm_file": bgm, "batch_id": BATCH, "hook_type": "list_card",
                      "narrative_structure": "pause_card", "hypothesis": "card7_replace_losing",
                      "replaces_lane": "fs_d2/fsr47 hoàng đạo tháng" if kind != "menh_mau" else "fs_007 mệnh màu",
                      "duration_band": [7, 10], "title": title, "kicker": sp["kicker"],
                      "script": [x.replace("**", "") for x in sp["lines"]], "spec": rel_path(SPECS / f"{rid}.json")})
        pkgs[rid] = {"title": title, "insight": insight,
                     "hashtags": ["#Shorts", "#phongthuy", "#congiap", "#dinhmui2027"],
                     "tags": tags, "tags_vi": tags_vi,
                     "cta": "Tuổi bạn có trong thẻ không? Dừng hình lưu lại và để lại bình luận nhé.",
                     "duration_band": [7, 10], "device": "con_giap_card", "theme": "son-mai"}

    def lrows(rows, tone, line, offset=0):
        return [{"han": HAN[r["chi"]], "name": r["chi"].upper(), "why": r["why"], "tone": tone} for r in rows]

    # Hàng hiện sớm (0,3 s + 0,3 s/hàng, mặc định của thiết bị) để thẻ đủ chữ trước khi lời đọc tên chi.
    # (a) may tháng Chạp
    n = len(L1)
    names = [r["chi"] for r in L1]
    lines = [f"Tháng Chạp Bính Ngọ, {SO[n]} con giáp gặp hợp.", f"{join_vi(names)}. Dừng hình lưu lại nhé."]
    add("fs_c7_0106", "2027-01-06",
        spec("fs_c7_0106", f"THÁNG CHẠP · {rng_c}", lines,
             {"num": str(n), "head": "CON GIÁP", "sub": "MAY MẮN THÁNG CHẠP BÍNH NGỌ", "rows": lrows(L1, "good", 1)},
             "mystic_force.mp3", foot),
        f"{n} con giáp may mắn tháng Chạp Bính Ngọ",
        f"Tháng Chạp Bính Ngọ ({rng_c}, tháng {chap['can']} {chap['chi']}): {hop_text(L1, chap)}. Theo truyền thống, để tham khảo.",
        ["con giáp", "tháng Chạp", "Bính Ngọ", "phong thủy", "tam hợp"], ["con giap", "thang chap", "binh ngo", "phong thuy", "tam hop"],
        "may_thang", "mystic_force.mp3")

    # (b) cẩn trọng tháng Chạp
    n = len(C1)
    names = [r["chi"] for r in C1]
    lines = [f"Tháng Chạp Bính Ngọ, {SO[n]} con giáp nên giữ mình.", f"{join_vi(names)}, việc lớn nên chậm lại."]
    add("fs_c7_0107", "2027-01-07",
        spec("fs_c7_0107", f"THÁNG CHẠP · {rng_c}", lines,
             {"num": str(n), "head": "CON GIÁP", "sub": "NÊN GIỮ MÌNH THÁNG CHẠP", "rows": lrows(C1, "warn", 1)},
             "spellbound.mp3", foot),
        f"{n} con giáp cần giữ mình tháng Chạp",
        f"Tháng Chạp Bính Ngọ ({rng_c}) là tháng {chap['can']} {chap['chi']}: "
        + "; ".join(f"{r['chi']} {', '.join(r['rel_thang'])} với {chap['chi']}" for r in C1) + ". Theo truyền thống, để tham khảo.",
        ["con giáp", "tháng Chạp", "Bính Ngọ", "phong thủy", "xung hình hại"], ["con giap", "thang chap", "binh ngo", "phong thuy"],
        "can_trong_thang", "spellbound.mp3")

    # (e) mệnh màu đón Tết
    hs = ["Kim", "Mộc", "Thủy", "Hỏa", "Thổ"]
    mrows = []
    for h in hs:
        m = FMN.mau(h)
        for col in m["hop"]:
            assert col in SW, col
        mrows.append({"han": HAN_HANH[h], "name": f"MỆNH {h.upper()}",
                      "why": ", ".join(m["hop"]), "sw": [SW[c] for c in m["hop"][:4]], "tone": "good"})
    lines = ["Đón Tết Đinh Mùi, mỗi mệnh có màu hợp riêng.", "Tìm mệnh của bạn rồi dừng hình nhé."]
    add("fs_c7_0108", "2027-01-08",
        spec("fs_c7_0108", f"TẾT ĐINH MÙI · {ddmm(tet)}/2027", lines,
             {"num": "", "head": "MẶC MÀU GÌ", "sub": "ĐÓN TẾT ĐINH MÙI 2027", "rows": mrows},
             "enchanted_journey.mp3", "Ngũ hành tương sinh · để tham khảo"),
        "Mệnh nào mặc màu gì đón Tết 2027?",
        "Màu hợp = màu bản mệnh + màu của hành sinh ra mệnh: " + "; ".join(FMN.mau_mo_ta(h) for h in hs) + " Theo ngũ hành truyền thống, để tham khảo.",
        ["màu hợp mệnh", "Tết 2027", "Đinh Mùi", "ngũ hành", "phong thủy"], ["mau hop menh", "tet 2027", "dinh mui", "ngu hanh", "phong thuy"],
        "menh_mau", "enchanted_journey.mp3")

    # (c) may tháng Giêng
    n = len(L2)
    names = [r["chi"] for r in L2]
    lines = [f"Tháng Giêng Đinh Mùi, {SO[n]} con giáp gặp hợp.", f"{join_vi(names)}. Dừng hình lưu lại nhé."]
    add("fs_c7_0109", "2027-01-09",
        spec("fs_c7_0109", f"THÁNG GIÊNG · {rng_g}", lines,
             {"num": str(n), "head": "CON GIÁP", "sub": "MAY MẮN THÁNG GIÊNG 2027", "rows": lrows(L2, "good", 1)},
             "mesmerize.mp3", foot),
        f"{n} con giáp may mắn tháng Giêng 2027",
        f"Tháng Giêng Đinh Mùi ({rng_g}, tháng {gieng['can']} {gieng['chi']}): {join_vi(names)} gặp hợp. Theo truyền thống, để tham khảo.",
        ["con giáp", "tháng Giêng", "Đinh Mùi 2027", "phong thủy", "tam hợp"], ["con giap", "thang gieng", "dinh mui 2027", "phong thuy"],
        "may_thang", "mesmerize.mp3")

    # (d) cẩn trọng tháng Giêng
    n = len(C2)
    names = [r["chi"] for r in C2]
    lines = [f"Tháng Giêng Đinh Mùi, {SO[n]} con giáp nên chậm lại.", f"{join_vi(names)}, việc lớn nên cân nhắc kỹ."]
    add("fs_c7_0110", "2027-01-10",
        spec("fs_c7_0110", f"THÁNG GIÊNG · {rng_g}", lines,
             {"num": str(n), "head": "CON GIÁP", "sub": "NÊN CHẬM LẠI THÁNG GIÊNG", "rows": lrows(C2, "warn", 1)},
             "anamalie.mp3", foot),
        f"{n} con giáp nên chậm lại tháng Giêng 2027",
        f"Tháng Giêng Đinh Mùi ({rng_g}) là tháng {gieng['can']} {gieng['chi']}: "
        + "; ".join(f"{r['chi']} {', '.join(r['rel_thang'])} với {gieng['chi']}" for r in C2) + ". Theo truyền thống, để tham khảo.",
        ["con giáp", "tháng Giêng", "Đinh Mùi 2027", "phong thủy", "xung hình hại"], ["con giap", "thang gieng", "dinh mui 2027", "phong thuy"],
        "can_trong_thang", "anamalie.mp3")

    # (f) xông đất
    rel_why = lambda c: ", ".join(rels(c, "Mùi")) + " Mùi"  # noqa: E731
    xrows = [{"han": HAN[c], "name": c.upper(), "why": rel_why(c), "tone": "good"} for c in xd_good]
    # <= 3 tên chi/câu (câu >= 4 tên chi TTS đọc lồng).
    # Danh sách "nên tránh" chỉ ở thẻ (note), không đọc -> giữ 7–10 s.
    lines = [f"Xông đất Tết Đinh Mùi, {SO[len(xd_good)]} tuổi hợp năm nhất.", f"Đó là {join_vi(xd_good)}."]
    add("fs_c7_0111", "2027-01-11",
        spec("fs_c7_0111", f"MÙNG 1 TẾT · {ddmm(tet)}/2027", lines,
             {"num": "", "head": "TUỔI XÔNG ĐẤT", "sub": "TẾT ĐINH MÙI 2027", "rows": xrows,
              "note": "NÊN TRÁNH: " + " · ".join(c.upper() for c in xd_bad)},
             "eastern_thought.mp3", "Theo quan niệm dân gian · hợp tuổi gia chủ càng tốt"),
        "Tuổi nào xông đất Tết Đinh Mùi 2027?",
        f"Theo quan niệm dân gian, người xông đất Tết Đinh Mùi ({ddmm(tet)}/2027) hợp năm khi thuộc {join_vi(xd_good)} "
        f"(tam hợp, lục hợp với Mùi); nên tránh {join_vi(xd_bad)} (xung, hình, hại với Mùi). Hợp thêm tuổi gia chủ càng tốt. Để tham khảo.",
        ["xông đất", "Tết 2027", "Đinh Mùi", "tuổi xông đất", "phong thủy"], ["xong dat", "tet 2027", "dinh mui", "phong thuy"],
        "xong_dat", "eastern_thought.mp3")
    return items, pkgs, facts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    items, pkgs, facts = build_all()
    FS.mkdir(parents=True, exist_ok=True)
    PKG.mkdir(parents=True, exist_ok=True)
    PLAN.write_text(json.dumps(items, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    FACTS.write_text(json.dumps(facts, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
    PKG.mkdir(parents=True, exist_ok=True)
    for rid, p in pkgs.items():
        (PKG / f"{rid}.json").write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    led_p = FS / "bgm_shorts.json"
    led = json.loads(led_p.read_text(encoding="utf-8")) if led_p.exists() else {}
    for r in items:
        led[r["id"]] = {"day": r["day"], "slot": r["slot"], "file": r["bgm_file"]}
    led_p.write_text(json.dumps(led, ensure_ascii=False, indent=0), encoding="utf-8")
    print(json.dumps({k: v for k, v in facts.items() if k != "mau_menh"}, ensure_ascii=False, indent=1, default=str))
    if a.render:
        want = set(filter(None, a.only.split(",")))
        for r in items:
            if want and r["id"] not in want:
                continue
            print("==", r["id"], flush=True)
            subprocess.run([str(ROOT / ".venv/bin/python"), str(ROOT / "studio.py"), "build", r["spec"], "--render", "--qa"],
                           cwd=ROOT, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

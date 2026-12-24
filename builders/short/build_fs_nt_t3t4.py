"""4 Short "Tháng X năm 2027 ngày nào tốt để ..." (24/12/2026), giữ khuôn đang thắng nt_lamnha_2026_12 / nt_khaithuong_2026_11
(studio tet-poster + thiết bị month_sheet, 9 giây, 2 câu). Chỉ sửa chỗ yếu: chữ phụ to hơn, vòng khoanh hiện sớm.

Ngày tốt = hoàng đạo theo CẢ tháng âm và tiết khí, không Tam Nương/Nguyệt kỵ/Dương Công, đúng trực theo việc (ngaytot.VIEC).

    .venv/bin/python builders/short/build_fs_nt_t3t4.py            # facts + spec + packaging
    .venv/bin/python builders/short/build_fs_nt_t3t4.py --render [--only id,id]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "output/cl_staging/grok/tools"), str(ROOT / "tools/publish")]
import build_fs_bang2 as M  # noqa: E402
import loat07 as L  # noqa: E402  (khuôn tờ lịch tháng của các bài thắng; tự vá studio.compose để chèn post_css)

N, studio, T = L.N, L.studio, M.T
FS, OUT, PKG = M.FS, M.OUT, M.PKG
WORK = T.GROK / "render_fs_nt_t3t4"
WORK.mkdir(parents=True, exist_ok=True)
L.OUT, L.SPEC = WORK, WORK / "specs"
FACTS = FS / "research" / "fs_nt_t3t4_facts.json"
PLAN = FS / "plan_fs_nt_t3t4.json"
CSS = L.P1_CSS + """
.ms-note { font-size: 33px !important; top: 312px !important; } .ms-w { font-size: 30px !important; } .ms-a { font-size: 28px !important; }
.ms-c.good { background: #F7E6C0 !important; }
.ms-lab { font-size: 26px !important; top: 5px !important; letter-spacing: .06em !important; } .ms-sl { font-size: 36px !important; white-space: nowrap; transform: translateY(5px); }
"""


def month(m: int) -> list[dict]:
    """Mọi ngày trong tháng: M.day đã assert hai cách tính (tháng âm) bằng nhau; thêm trực và hoàng đạo theo tiết khí."""
    out = []
    for d in N.month_span(2027, m):
        f, x = N.fact(d), M.day(d)
        assert f["truc"] == M.I.TRUC[((M.I.jdn(d) + 1) % 12 - M.I.tiet_chi(d)) % 12] and f["xung"] == x["xung"] and f["am"].split()[0] == x["am"]
        out.append({**x, "truc": f["truc"], "tiet_khi_hoang": bool(f["hoang"]), "tot_chung": x["hoang"] and bool(f["hoang"]) and not x["kieng"], "ngay_so": d.day})
    return out


def pick(rows: list[dict], viec: str) -> list[dict]:
    r = [x for x in rows if x["tot_chung"] and viec in N.VIEC[x["truc"]]]
    return r


def spec(sid: str, m: int, kicker: str, note: str, lines: list[str], days: list[dict], strip: list[str], lab: str) -> dict:
    good = {x["ngay_so"] for x in days}
    weeks = L.weeks_of([], 2027, m)
    for w in weeks:
        for c in w:
            if c:
                c["good"] = c["d"] in good
    step = min(.5, 2.4 / max(1, len(days)))
    sc = {"device": "month_sheet", "line": 0, "ghost": "", "title": f"THÁNG {m}", "note": note, "wd": L.WD, "weeks": weeks,
          "goods": [{"day": x["ngay_so"], "at": round(.35 + i * step, 2)} for i, x in enumerate(days)], "stripLab": lab, "strip": strip}
    s = L.base_spec(sid, kicker, lines, [sc], CSS)
    s["out"] = str((WORK / f"{sid}.mp4").relative_to(ROOT))
    return s


def build() -> tuple[dict, list[dict]]:
    R = {m: month(m) for m in (2, 3, 4)}
    for m in (3, 4):
        assert [x["ngay_so"] for x in pick(R[m], "cưới hỏi")] == [f["solar_day"] for f in N.select_rows("cưới hỏi", m, 2027, False)[0] if R[m][f["solar_day"] - 1]["hoang"]]
    t4 = {v: pick(R[4], v) for v in ("làm nhà", "khai trương", "nhập trạch")}
    assert all([x["ngay_so"] for x in v] == [5, 17] and {x["truc"] for x in v} == {"Khai"} and {x["xung"] for x in v} == {"Thân"} for v in t4.values())
    assert all(not pick(R[3], v) for v in ("cưới hỏi", "làm nhà", "khai trương", "nhập trạch"))
    hoi = pick(R[3], "đính hôn")
    near = (pick(R[2], "cưới hỏi")[-1], pick(R[4], "cưới hỏi")[0])
    assert [x["ngay_so"] for x in hoi] == [17] and [x["ngay_so"] for x in near] == [26, 5]
    dep, kg = [x for x in R[3] if x["tot_chung"]], [x for x in R[3] if x["kieng"]]
    so = lambda xs: N.liet_ke([N.so(x["ngay_so"]) for x in xs])  # noqa: E731
    ds = lambda xs: ", ".join(str(x["ngay_so"]) for x in xs)  # noqa: E731
    full = lambda x, m: f"{x['thu']} {x['ngay_so']}/{m}/2027 ({x['am']} âm, ngày {x['ngay']}, trực {x['truc']}, xung tuổi {x['xung']})"  # noqa: E731
    items = [
        {"id": "fs_bang3_17", "title": "Tháng 3 năm 2027 ngày nào tốt để cưới hỏi?", "day": "2027-02-05", "m": 3, "days": hoi, "viec": "cưới hỏi",
         "lines": ["Tháng ba không có ngày cưới đủ luật.", "Ăn hỏi có ngày mười bảy. Cưới thì hai mươi sáu tháng hai, hoặc mùng năm tháng tư."],
         "kicker": "CƯỚI HỎI THÁNG 3", "note": "Không có ngày cưới đủ luật · 17/3 ăn hỏi", "lab": "DÙNG BA NGÀY NÀY", "strip": ["Ăn hỏi: 17/3 (10/2 âm)", "Cưới sớm hơn: 26/2 (21/1 âm)", "Cưới muộn hơn: 5/4 (29/2 âm)"],
         "ins": f"Tháng 3 năm 2027 không có ngày cưới nào đủ cả ba điều: hoàng đạo, không vướng ngày kiêng, trực Thành hoặc trực Khai. Ăn hỏi, đính hôn có {full(hoi[0], 3)}. Ngày cưới gần nhất: {full(near[0], 2)} và {full(near[1], 4)}.",
         "tags_vi": ["ngày cưới tháng 3 năm 2027", "lịch tháng 3 năm 2027", "ngày tốt tháng 3 năm 2027", "ngày ăn hỏi 2027"], "h": ["#cuoihoi", "#lich2027"], "cta": "Hai bạn tính cưới tháng mấy?"},
        {"id": "fs_bang3_18", "title": "Tháng 3 năm 2027 ngày nào đẹp, ngày nào kiêng?", "day": "2027-02-08", "m": 3, "days": dep, "viec": "lịch",
         "lines": [f"Tháng ba có {N.so(len(dep))} ngày hoàng đạo sạch.", "Ngày khoanh đỏ là đẹp, dải dưới là ngày kiêng."],
         "kicker": "LỊCH THÁNG 3", "note": "Năm 2027 · khoanh đỏ là ngày đẹp", "lab": f"{len(kg)} NGÀY HAY KIÊNG", "strip": [ds(kg[:5]) + ",", ds(kg[5:])],
         "ins": f"Ngày hoàng đạo không vướng ngày kiêng trong tháng 3 năm 2027: {ds(dep)}. Ngày hay kiêng việc lớn theo tục: " + "; ".join(f"{x['ngay_so']}/3 ({', '.join(x['kieng'])})" for x in kg)
         + ". Tháng này không có ngày hoàng đạo sạch nào rơi trực Thành hoặc trực Khai, nên việc cưới, làm nhà, khai trương nên xem sang 5/4 và 17/4.",
         "tags_vi": ["lịch tháng 3 năm 2027", "ngày tốt tháng 3 năm 2027", "ngày hoàng đạo tháng 3 2027", "lịch âm tháng 3 2027"], "h": ["#lich2027", "#ngaytot"], "cta": "Tháng 3 bạn có việc gì cần chọn ngày?"},
        {"id": "fs_bang3_19", "title": "Tháng 4 năm 2027 ngày nào tốt để làm nhà, động thổ?", "day": "2027-03-12", "m": 4, "days": t4["làm nhà"], "viec": "làm nhà",
         "lines": ["Tháng tư có hai ngày làm nhà.", f"Ngày {so(t4['làm nhà'])}, lưu lại nhé."],
         "kicker": "LÀM NHÀ THÁNG 4", "note": "Năm 2027 · động thổ cùng ngày", "lab": "TRỰC VÀ TUỔI XUNG", "strip": ["5 (29/2 âm) và 17 (11/3 âm)", "trực Khai, tuổi Thân xung"],
         "ins": "Tháng 4 năm 2027 có hai ngày tốt để làm nhà, động thổ: " + " và ".join(full(x, 4) for x in t4["làm nhà"]) + ". Chọn ngày xong vẫn nên xem tuổi người đứng làm nhà.",
         "tags_vi": ["ngày động thổ tháng 4 năm 2027", "lịch tháng 4 năm 2027", "ngày tốt tháng 4 năm 2027", "ngày làm nhà 2027"], "h": ["#dongtho", "#lich2027"], "cta": "Bạn khởi công ngày nào?"},
        {"id": "fs_bang3_20", "title": "Tháng 4 năm 2027 ngày nào tốt để khai trương, nhập trạch?", "day": "2027-03-15", "m": 4, "days": t4["khai trương"], "viec": "khai trương, nhập trạch",
         "lines": ["Tháng tư có hai ngày khai trương.", f"Ngày {so(t4['nhập trạch'])}, về nhà mới cũng được."],
         "kicker": "KHAI TRƯƠNG · NHẬP TRẠCH", "note": "Năm 2027 · hoàng đạo", "lab": "HỢP CẢ HAI VIỆC", "strip": ["5 (29/2 âm) và 17 (11/3 âm)", "trực Khai, tuổi Thân xung"],
         "ins": "Tháng 4 năm 2027 có hai ngày hợp cả khai trương lẫn nhập trạch: " + " và ".join(full(x, 4) for x in t4["khai trương"]) + ".",
         "tags_vi": ["ngày khai trương tháng 4 năm 2027", "ngày nhập trạch tháng 4 năm 2027", "lịch tháng 4 năm 2027", "ngày tốt tháng 4 năm 2027"], "h": ["#khaitruong", "#nhaptrach"], "cta": "Bạn khai trương hay về nhà mới?"},
    ]
    facts = {"lenh": ".venv/bin/python builders/short/build_fs_nt_t3t4.py", "cach_a": "fs_calendar (tháng âm) + ngaytot.fact (tiết khí, trực)", "cach_b": "hoangdao_indep_check (Meeus)",
             "luat": "hoàng đạo theo cả tháng âm và tiết khí, không ngày kiêng; trực: Thành/Khai cho cưới, làm nhà, khai trương; Khai cho nhập trạch; Định cho đính hôn",
             "ngay": {str(m): R[m] for m in (3, 4)}, "chon": {it["id"]: [x["duong"] for x in it["days"]] for it in items}, "thang3_kieng": [x["duong"] for x in kg]}
    return facts, items


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    N.self_check()
    F, items = build()
    FACTS.write_text(json.dumps(F, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    L.SPEC.mkdir(parents=True, exist_ok=True)
    plan = []
    for it in items:
        assert len(it["title"]) <= 60, it["title"]
        it["spec"] = spec(it["id"], it["m"], it["kicker"], it["note"], it["lines"], it["days"], it["strip"], it["lab"])
        (L.SPEC / f"{it['id']}.json").write_text(json.dumps(it["spec"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        p = {"id": it["id"], "day": it["day"], "slot": "08:00", "style": "month_sheet", "series": "fs", "lane": "ngaytot", "title": it["title"], "script": it["lines"], "insight": f"{it['title']} {it['ins']} Kiến thức truyền thống, để tham khảo.",
             "tags_vi": it["tags_vi"], "hashtags": ["#Shorts", "#phongthuy", *it["h"]], "cta": it["cta"], "topic_family": "ngay_tot_thang", "format_test": "nt_month_sheet", "hold": True, "facts_ref": f"fs_nt_t3t4_facts.json#{it['id']}"}
        plan.append(p)
        f = PKG / f"{it['id']}.json"
        old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        if old.get("hold", True):
            f.write_text(json.dumps({k: v for k, v in p.items() if k not in ("id", "style", "series", "script", "title")} | {"tags": p["tags_vi"], "device": "month_sheet", "theme": "tet-poster", "gio_du_kien_vn": f"{it['day']} 15:00",
                         "duration_band": [8, 12]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(it["id"], it["title"], [x["ngay_so"] for x in it["days"]], it["lines"])
    PLAN.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if a.render:
        import short_loudness as SL
        for it in items:
            if a.only and it["id"] not in a.only.split(","):
                continue
            path = L.SPEC / f"{it['id']}.json"
            L.STATE["css"] = it["spec"]["post_css"]
            studio.build(path, render=False, do_qa=False, strict=False, use_ledger=False)
            speech = float(json.loads((studio.JOBS / it["id"] / "assets" / "vo.json").read_text(encoding="utf-8"))["segments"][-1]["end"])
            it["spec"]["tail"] = round(max(9.0, speech + 2.6) - speech, 2)      # bản gốc 9 giây; lời dài hơn thì giữ khung đứng 2,6 giây
            path.write_text(json.dumps(it["spec"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            studio.build(path, render=True, do_qa=True, strict=False, use_ledger=False)
            dur = round(speech + it["spec"]["tail"], 2)
            mp4 = WORK / f"{it['id']}.mp4"
            lufs = SL.fix(mp4, mp4)
            shutil.copy2(mp4, OUT / f"{it['id']}.mp4")
            qa = studio.JOBS / it["id"] / "qa_sheet.jpg"
            if qa.exists():
                shutil.copy2(qa, OUT / f"{it['id']}_sheet.jpg")
            man = json.loads((studio.JOBS / it["id"] / "assets" / "vo.json").read_text(encoding="utf-8"))
            (OUT / f"{it['id']}.render.json").write_text(json.dumps({"id": it["id"], "ok": True, "duration_s": dur, "style": "studio:tet-poster", "lufs_mix": round(lufs, 1), "loudness_normalized": True, "script": it["lines"],
                                                        "bgm": it["spec"].get("bgm", ""), "vo": man["segments"], "rendered_at": dt.datetime.now().isoformat(timespec="seconds")}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"[{it['id']}] xong {dur}s {lufs:.1f} LUFS", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

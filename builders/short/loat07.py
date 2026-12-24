"""Loạt short ngày tốt: P1 tờ lịch tháng, P3 thiệp cho short tổng.

Số lấy từ ngaytot.py (amlich + canchi). Không đăng.

    .venv/bin/python builders/short/loat07.py
    .venv/bin/python builders/short/loat07.py --render
    .venv/bin/python builders/short/loat07.py --render --ids nt_cuoi_2027_02,nt_cuoi_2027_h1 --qa
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

sys.path.insert(0, str(ROOT / "output/cl_staging/long"))
from fs_calendar import ngaytot as N  # noqa: E402
import studio  # noqa: E402

OUT = ROOT / "output/cl_staging/grok/render_loat"
SPEC = OUT / "specs"
WD = ["CN", "T2", "T3", "T4", "T5", "T6", "T7"]
STATE = {"css": ""}
_ORIG = studio.compose

# Phụ đề chưa đọc: token theme đang là alpha .34, đo trên bloom đáy chỉ ~2,1:1. #5A4A40 (ink-soft) đạt ≥ 4,5:1 trên giấy và trên bloom.
P1_CSS = """
:root { --cap-dim: #5A4A40; }
"""

# Phụ đề đặc (không alpha) trên nền #7A1412. Đo trước: #F3E0B0 = 8,31:1, #FFF8E7 = 10,24:1, #F6E3A8 = 8,51:1.
P3_CSS = """
:root {
  --ground: #7A1412;
  --ground2: #5C100E;
  --card: #8E1A16;
  --ink: #FBF3DE;
  --ink-soft: #F3E0B0;
  --soft-text: #F3E0B0;
  --accent: #F6E3A8;
  --accent2: #E4C56A;
  --on-accent: #6A120F;
  --on-accent2: #FBF3DE;
  --glow: #F8E7B5;
  --line: rgba(246,227,168,.55);
  --ghost: rgba(246,227,168,.08);
  --ghost-accent: rgba(246,227,168,.14);
  --cap-dim: #F3E0B0;
  --cap-on: #FFF8E7;
  --shadow: rgba(0,0,0,.35);
}
#grain { opacity: .16; }
"""

def _patched(*a, **k):
    html = _ORIG(*a, **k)
    if STATE["css"]:
        if "</style>" not in html:
            raise SystemExit("job không có </style>")
        html = html.replace("</style>", STATE["css"] + "\n</style>", 1)
    return html

studio.compose = _patched

def _strip_px(text: str, size: float) -> float:
    """Bề rộng Be Vietnam Pro 800. Khung dải dọc ~960px (viền 3px, lề 20px)."""
    from fontTools.ttLib import TTFont
    root = ROOT / "hyperframes_short/studio/fonts/Be_Vietnam_Pro"
    fonts = {
        "vi": TTFont(root / "fc3eca293bdc.woff2"),
        "lat": TTFont(root / "47244f475e79.woff2"),
    }
    total = 0
    for ch in text:
        cp = ord(ch)
        adv = None
        for font in fonts.values():
            cmap = {}
            for table in font["cmap"].tables:
                cmap.update(table.cmap)
            if cp in cmap:
                adv = font["hmtx"].metrics[cmap[cp]][0]
                break
        if adv is None:
            raise SystemExit(f"thiếu glyph {hex(cp)} trong «{text}»")
        total += adv
    return total * size / fonts["lat"]["head"].unitsPerEm

def rel(c: float) -> float:
    c = c / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def contrast(hex_fg: str, hex_bg: str) -> float:
    def lum(h):
        h = h.lstrip("#")
        rgb = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
        return 0.2126 * rel(rgb[0]) + 0.7152 * rel(rgb[1]) + 0.0722 * rel(rgb[2])
    hi, lo = sorted((lum(hex_fg), lum(hex_bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)

def chi_set(*parts: str) -> list[str]:
    seen = []
    for part in parts:
        for name in N.chi_trong(part):
            if name not in seen:
                seen.append(name)
    return seen

def guard(where: str, *parts: str) -> None:
    names = chi_set(*parts)
    if len(names) > 3:
        raise SystemExit(f"{where} quá 3 tên chi ({', '.join(names)})")

def weeks_of(rows: list[dict], year: int, month: int) -> list[list]:
    good = {f["date"] for f in rows}
    weeks, week = [], [None] * 7
    for day in N.month_span(year, month):
        f = N.fact(day)
        col = (day.weekday() + 1) % 7
        week[col] = {"d": day.day, "am": N.am_hien(f), "good": day in good}
        if col == 6:
            weeks.append(week)
            week = [None] * 7
    if any(week):
        weeks.append(week)
    return weeks

def strip_lines(rows: list[dict]) -> list[str]:
    out = []
    for (truc, xung), gs in N.gom_truc(rows):
        bits = [f"{g['solar_day']} ({N.am_hien(g)})" for g in gs]
        if len(bits) == 1:
            left = bits[0]
        elif len(bits) == 2:
            left = f"{bits[0]} và {bits[1]}"
        else:
            left = ", ".join(bits[:-1]) + " và " + bits[-1]
        out.append(left)
        out.append(f"trực {truc}, tuổi {xung} xung.")
    guard("dải", *out)
    return out

def xung_note(facts: list[dict]) -> str:
    seen = []
    for f in facts:
        if f["xung"] not in seen:
            seen.append(f["xung"])
    if not seen:
        return ""
    if len(seen) == 1:
        text = f"Tuổi {seen[0]} xung."
    elif len(seen) == 2:
        text = f"Tuổi {seen[0]} và tuổi {seen[1]} xung."
    else:
        raise SystemExit("một khung quá 3 tên chi: " + ", ".join(seen))
    guard("tuổi xung", text)
    return text

def goods_at(rows: list[dict]) -> list[dict]:
    n = len(rows)
    times = [1.5] if n == 1 else ([1.3, 4.0] if n == 2 else [1.15, 3.2, 5.3])
    return [{"day": f["solar_day"], "at": t} for f, t in zip(rows, times)]

def voice(month: int, noun: str, rows: list[dict]) -> list[str]:
    a = f"Tháng {N.THANG_DOC[month]} có {N.so(len(rows))} ngày {noun}."
    b = f"Ngày {N.liet_ke([N.so(r['solar_day']) for r in rows])}, lưu lại nhé."
    if N.words_of(a) > 10:
        raise SystemExit("câu 1 dài: " + a)
    guard("lời", a, b)
    return [a, b]

def base_spec(sid: str, kicker: str, lines: list[str], scenes: list[dict], css: str) -> dict:
    guard("nhãn", kicker, "Theo truyền thống · tham khảo")
    return {
        "channel": "demo",
        "theme": "tet-poster",
        "kicker": kicker,
        "foot": "Theo truyền thống · tham khảo",
        "voice_series": "fs",
        "tts": True,
        "loop": False,
        "capGroup": 4,
        "lines": lines,
        "tail": 2.2,
        "id": sid,
        "post_css": css,
        "scenes": scenes,
        "out": f"output/cl_staging/grok/render_loat/{sid}.mp4",
    }

def p1_scene(title: str, note: str, year: int, month: int, rows: list[dict], strip: list[str]) -> dict:
    guard("khung P1", title, note, *strip)
    return {
        "device": "month_sheet",
        "line": 0,
        "ghost": "",
        "title": title,
        "note": note,
        "wd": WD,
        "weeks": weeks_of(rows, year, month),
        "goods": goods_at(rows),
        "stripLab": "TRỰC VÀ TUỔI XUNG",
        "strip": strip,
    }

def row_card(f: dict, month: int) -> dict:
    return {
        "day": f"{f['solar_day']}/{month}",
        "am": N.am_hien(f),
        "meta": f"{f['than']} · trực {f['truc']}",
    }

def build_items() -> list[dict]:
    N.self_check()
    for fg in ("#F3E0B0", "#FFF8E7", "#F6E3A8", "#FBF3DE"):
        ratio = contrast(fg, "#7A1412")
        if ratio < 4.5:
            raise SystemExit(f"phụ đề {fg} trên nền đỏ chỉ {ratio:.2f}:1")
    for bg in ("#F3EEE5", "#FBF8F2", "#EBDDD4"):
        ratio = contrast("#5A4A40", bg)
        if ratio < 4.5:
            raise SystemExit(f"phụ đề P1 trên {bg} chỉ {ratio:.2f}:1")
    tet = N.tet_date(2027)
    if tet != dt.date(2027, 2, 6):
        raise SystemExit(f"Tết 2027 lệch: {tet}")
    items = []

    def add_p1(sid, title, pub, viec, month, year, noun, kicker, note, sau_tet=False, strip=None, lines=None):
        rows, skipped, _ = N.select_rows(viec, month, year, sau_tet)
        if not rows:
            items.append({"id": sid, "title": title, "skip": True, "why": "không có ngày qua lọc",
                          "skipped": [f["duong"] for f in skipped]})
            return
        use_strip = strip if strip is not None else strip_lines(rows)
        use_lines = lines if lines is not None else voice(month, noun, rows)
        guard("khung", kicker, note, *use_strip, *use_lines)
        spec = base_spec(sid, kicker, use_lines, [p1_scene(f"THÁNG {month}", note, year, month, rows, use_strip)], P1_CSS)
        items.append({
            "id": sid, "title": title, "pub": pub, "khung": "P1", "viec": viec,
            "rows": rows, "skipped": skipped, "lines": use_lines, "spec": spec,
            "month": month, "year": year,
        })

    add_p1("nt_cuoi_2027_01", "Tháng 1 năm 2027 ngày nào tốt để cưới hỏi?", "2026-10-16",
           "cưới hỏi", 1, 2027, "cưới", "CƯỚI HỎI THÁNG 1", "Năm 2027 · hoàng đạo")
    add_p1("nt_cuoi_2027_02", "Tháng 2 năm 2027 ngày nào tốt để cưới hỏi?", "2026-10-24",
           "cưới hỏi", 2, 2027, "cưới", "CƯỚI HỎI THÁNG 2",
           f"Năm 2027 · từ mùng 1 Tết, {tet.day}/{tet.month}", sau_tet=True)
    add_p1("nt_cuoi_2027_04", "Tháng 4 năm 2027 ngày nào tốt để cưới hỏi?", "2026-12-05",
           "cưới hỏi", 4, 2027, "cưới", "CƯỚI HỎI THÁNG 4", "Năm 2027 · hoàng đạo")
    add_p1("nt_cuoi_2027_05", "Tháng 5 năm 2027 ngày nào tốt để cưới hỏi?", "2027-01-22",
           "cưới hỏi", 5, 2027, "cưới", "CƯỚI HỎI THÁNG 5", "Năm 2027 · hoàng đạo")
    add_p1("nt_cuoi_2027_06", "Tháng 6 năm 2027 ngày nào tốt để cưới hỏi?", "2027-02-01",
           "cưới hỏi", 6, 2027, "cưới", "CƯỚI HỎI THÁNG 6", "Năm 2027 · hoàng đạo")

    # Tháng 3 cưới: ghi nhận, không làm short tháng.
    m3, _, _ = N.select_rows("cưới hỏi", 3, 2027, False)
    if m3:
        raise SystemExit("tháng 3/2027 bất ngờ có ngày cưới")
    items.append({"id": "nt_cuoi_2027_03", "title": "Tháng 3 năm 2027 ngày nào tốt để cưới hỏi?",
                  "skip": True, "why": "không có ngày qua lọc"})

    # Short tổng: 6 hàng, tháng 3 là hàng thật "không có ngày qua lọc". Tách 2 khung vì 4 tên chi.
    picks = []
    for month in range(1, 7):
        rows, _, _ = N.select_rows("cưới hỏi", month, 2027, month == 2)
        picks.append(sorted(rows, key=N.hang)[0] if rows else None)
    if [p is None for p in picks] != [False, False, True, False, False, False]:
        raise SystemExit("tháng trống không còn đúng tháng 3")
    lines_h = [
        "Sáu tháng đầu năm có ngày cưới.",
        "Tháng ba không có ngày qua lọc, lưu lại nhé.",
    ]
    if N.words_of(lines_h[0]) > 10:
        raise SystemExit("câu 1 tổng dài")
    guard("lời tổng", *lines_h)

    def card_rows(months):
        out = []
        for m in months:
            f = picks[m - 1]
            if f is None:
                out.append({"day": "Tháng 3", "am": "không có ngày qua lọc", "meta": "", "mute": True})
            else:
                out.append(row_card(f, m))
        return out
    note_a = xung_note([p for p in picks[:3] if p])
    note_b = xung_note([p for p in picks[3:] if p])
    rows_a, rows_b = card_rows([1, 2, 3]), card_rows([4, 5, 6])
    guard("thiệp 1", note_a, *(f"{r.get('day','')} {r.get('am','')} {r.get('meta','')}" for r in rows_a))
    guard("thiệp 2", note_b, *(f"{r.get('day','')} {r.get('am','')} {r.get('meta','')}" for r in rows_b))
    spec_h = base_spec(
        "nt_cuoi_2027_h1",
        "CƯỚI HỎI 6 THÁNG",
        lines_h,
        [
            {"device": "thiep_cuoi", "line": 0, "ghost": "", "han": "囍",
             "eyebrow": "SÁU THÁNG ĐẦU NĂM", "sub": "THÁNG 1 · 2 · 3",
             "rows": rows_a, "note": note_a},
            {"device": "thiep_cuoi", "line": 1, "seam": "curve", "ghost": "", "han": "囍",
             "eyebrow": "SÁU THÁNG ĐẦU NĂM", "sub": "THÁNG 4 · 5 · 6",
             "rows": rows_b, "note": note_b},
        ],
        P3_CSS,
    )
    items.append({
        "id": "nt_cuoi_2027_h1",
        "title": "6 tháng đầu năm 2027 ngày nào tốt để cưới hỏi?",
        "pub": "2026-10-20", "khung": "P3", "viec": "cưới hỏi",
        "rows": [p for p in picks if p], "picks": picks, "lines": lines_h, "spec": spec_h,
        "month": 0, "year": 2027,
    })

    add_p1("nt_khaithuong_2026_11", "Tháng 11 năm 2026 ngày nào tốt để khai trương?", "2026-10-18",
           "khai trương", 11, 2026, "khai trương", "KHAI TRƯƠNG THÁNG 11", "Năm 2026 · hoàng đạo")

    khai, kskip, _ = N.select_rows("khai trương", 2, 2027, True)
    nhap, nskip, _ = N.select_rows("nhập trạch", 2, 2027, True)
    if not khai or not nhap:
        items.append({"id": "nt_sau_tet_2027_02", "skip": True, "why": "không có ngày sau Tết",
                      "title": "Tháng 2 năm 2027 ngày nào tốt để khai trương, nhập trạch?"})
    else:
        nhap_days = {f["date"] for f in nhap}
        # Hai dòng, mỗi dòng một hàng. Câu đủ «trực / xung / việc» dài ~1064px ở 40px,
        # khung chữ ~960px nên xuống dòng và đè. 32px nowrap: dòng dài nhất ~851px.
        strip = []
        for viec, group in (
            ("khai trương, nhập trạch", [g for g in khai if g["date"] in nhap_days]),
            ("khai trương", [g for g in khai if g["date"] not in nhap_days]),
        ):
            for (truc, xung), gs in N.gom_truc(group):
                days = ", ".join(str(g["solar_day"]) for g in gs)
                strip.append(f"{days}: trực {truc}, xung {xung} · {viec}")
        for line in strip:
            wide = _strip_px(line, 32)
            if wide > 940:
                raise SystemExit(f"dải sau Tết rộng {wide:.0f}px, sẽ tràn: {line}")
        lines = [
            "Tháng hai có ba ngày khai trương.",
            "Ngày " + N.liet_ke([N.so(f["solar_day"]) for f in nhap]) + " cũng nhập trạch.",
        ]
        if [f["solar_day"] for f in khai] != [14, 24, 26]:
            lines = voice(2, "khai trương", khai)
        if N.words_of(lines[0]) > 10:
            raise SystemExit("câu 1 sau Tết dài: " + lines[0])
        guard("sau Tết", *strip, *lines)
        note = f"Năm 2027 · từ mùng 1 Tết, {tet.day}/{tet.month}"
        spec = base_spec(
            "nt_sau_tet_2027_02", "KHAI TRƯƠNG · NHẬP TRẠCH", lines,
            [p1_scene("THÁNG 2", note, 2027, 2, khai, strip)],
            P1_CSS + "\n.ms-sl { font-size: 32px !important; white-space: nowrap; }\n")
        items.append({
            "id": "nt_sau_tet_2027_02",
            "title": "Tháng 2 năm 2027 ngày nào tốt để khai trương, nhập trạch?",
            "pub": "2027-01-17", "khung": "P1", "viec": "khai trương",
            "rows": khai, "nhap": nhap, "skipped": kskip, "lines": lines, "spec": spec,
            "month": 2, "year": 2027,
        })

    add_p1("nt_lamnha_2026_12", "Tháng 12 năm 2026 ngày nào tốt để làm nhà, động thổ?", "2026-10-22",
           "làm nhà", 12, 2026, "làm nhà", "LÀM NHÀ THÁNG 12", "Năm 2026 · động thổ cùng ngày")
    add_p1("nt_lamnha_2027_01", "Tháng 1 năm 2027 ngày nào tốt để làm nhà, động thổ?", "2026-11-07",
           "làm nhà", 1, 2027, "làm nhà", "LÀM NHÀ THÁNG 1", "Năm 2027 · động thổ cùng ngày")
    return items

def write_specs(items: list[dict]) -> None:
    SPEC.mkdir(parents=True, exist_ok=True)
    manifest = []
    for it in items:
        if it.get("skip"):
            manifest.append({k: it[k] for k in ("id", "title", "skip", "why") if k in it})
            continue
        path = SPEC / f"{it['id']}.json"
        path.write_text(json.dumps(it["spec"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        days = []
        for f in it["rows"]:
            days.append(f"{f['date'].strftime('%-d/%-m')} ({N.am_hien(f)}, {f['ngay']}, {f['than']}, trực {f['truc']}, xung {f['xung']})")
        manifest.append({
            "id": it["id"], "title": it["title"], "pub": it["pub"], "khung": it["khung"],
            "days": days, "lines": it["lines"], "spec": str(path.relative_to(ROOT)),
            "mp4": it["spec"]["out"],
        })
        print(f"\n{it['id']}  {it['khung']}  đăng {it['pub']}")
        print(" ", it["title"])
        for d in days:
            print("  -", d)
        for line in it["lines"]:
            print("  lời:", line)
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def fit_and_render(it: dict, do_qa: bool) -> float:
    spec = it["spec"]
    path = SPEC / f"{it['id']}.json"
    STATE["css"] = spec.get("post_css") or ""
    studio.build(path, render=False, do_qa=False, strict=False, use_ledger=False)
    speech = float(json.loads((studio.JOBS / it["id"] / "assets" / "vo.json").read_text(encoding="utf-8"))["segments"][-1]["end"])
    tail = round(9.0 - speech, 2)
    if tail < 0.45:
        raise SystemExit(f"{it['id']}: giọng {speech:.2f}s, không đủ đuôi để thành 9s")
    spec["tail"] = tail
    path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    STATE["css"] = spec.get("post_css") or ""
    studio.build(path, render=True, do_qa=do_qa, strict=False, use_ledger=False)
    dur = round(speech + tail, 2)
    print(f"  {it['id']}: giọng {speech:.2f}s + đuôi {tail}s = {dur:.2f}s")
    mp4 = ROOT / spec["out"]
    job = studio.JOBS / it["id"]
    if (job / "qa_sheet.jpg").is_file():
        shutil.copy(job / "qa_sheet.jpg", mp4.with_name(mp4.stem + "_qa.jpg"))
    if (job / "qa.json").is_file():
        shutil.copy(job / "qa.json", mp4.with_suffix(".qa.json"))
    return dur

def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--qa", action="store_true")
    ap.add_argument("--ids", default="")
    args = ap.parse_args()
    items = build_items()
    write_specs(items)
    if not args.render:
        return 0
    want = {x for x in args.ids.split(",") if x}
    for it in items:
        if it.get("skip"):
            continue
        if want and it["id"] not in want:
            continue
        fit_and_render(it, args.qa)
    return 0

if __name__ == "__main__":
    sys.exit(main())

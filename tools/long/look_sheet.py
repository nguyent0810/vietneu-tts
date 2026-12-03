"""Tờ trước/sau thống nhất tông cho Lead/PO (thiết kế 04/12 §6.2). Không cần torch; ảnh chỉnh tông tính bằng hf_tone.ensure
(cache, tất định). Plan chưa bật look: `--tone` để xem thử -- KHÔNG ghi gì vào plan/shotlist (đóng dấu trên bản sao).

    .venv/bin/python tools/long/look_sheet.py L_fs_xxx [out.jpg] [--tone fs.1] [--chapter 2] [--only community|ai|stock|archival]

Mỗi media theo thứ tự câu: ô trái = gốc, ô phải = sau tone (clip: khung giữa). Nhãn: câu, nguồn, vai, tone_mode; khung tím
nối các shot của một khối ký ức. Cuối tờ: hai "dải phim" (gốc / sau), mỗi shot một ô 96×54 theo thời gian. Terminal: độ lệch
giữa các asset (std của mean L / a / b) trước và sau, và 10 asset còn lệch tham chiếu nhiều nhất sau tone.
"""
from __future__ import annotations

import argparse
import copy
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

CELL_W, CELL_H, LABEL_H, PAIRS_PER_ROW, GAP = 384, 216, 22, 2, 8
STRIP_W, STRIP_H = 96, 54
COMMUNITY = ("museum", "commons", "ext", "openverse", "pdvideo")


def _font(size: int):
    for f in ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def category(spec: dict, mono: bool = False) -> str:
    if spec.get("kind") == "local":
        return "ai"
    if spec.get("provider") == "pexels":
        return "stock"
    if mono:
        return "archival"
    return "community" if spec.get("kind") in COMMUNITY else "other"


def _still(path: Path) -> Image.Image | None:
    import hf_tone
    try:
        if path.suffix.lower() in hf_tone.VIDEO_EXT:
            fr = hf_tone._frames(path, (0.5,))
            return fr[0] if fr else None
        with Image.open(path) as im:
            im.draft("RGB", (CELL_W * 2, CELL_H * 2))
            return im.convert("RGB")
    except Exception:  # noqa: BLE001
        return None


def _fit(im: Image.Image | None, w: int, h: int) -> Image.Image:
    out = Image.new("RGB", (w, h), (20, 20, 24))
    if im is None:
        return out
    t = im.copy()
    t.thumbnail((w, h), Image.LANCZOS)
    out.paste(t, ((w - t.width) // 2, (h - t.height) // 2))
    return out


def collect(row: dict, sl: dict | None, tone: str | None = None, only: str | None = None,
            chapter: int | None = None) -> list[dict]:
    """[{line, spec, src, toned, mode, cat, before, after}] theo thứ tự câu (đóng dấu trên bản sao khi xem thử)."""
    import hf_tone
    from tools.long import media_plan as M
    row, sl = copy.deepcopy(row), copy.deepcopy(sl or {"beats": []})
    look = M.look_of(sl)
    tone = tone or (look or {}).get("tone")
    if not tone:
        raise SystemExit("plan chưa bật look: thêm --tone <id> để xem thử")
    if not look or look.get("tone") != tone:
        prof = M._profile(row, sl) if sl.get("beats") else ("bud" if str(row.get("series")) == "bud" else "fs")
        sl["look"] = {"v": 1, "profile": prof, "tone": tone, "vibe": None, "memory": []}
        M.stamp_tone(row, sl)
        M.assign_tone_modes(row, sl)
    chap = M.chapter_of(row)
    heads = sorted(set(chap.values()) - {0})
    items = []
    beat_of = M._beat_index(sl)
    for line, s in M._tone_shots(row):
        if not isinstance(s.get("tone"), str):
            continue
        if chapter is not None and (not heads or chapter < 1 or chapter > len(heads) or chap.get(line) != heads[chapter - 1]):
            continue
        src = M.media_file(s)
        if src is None:
            continue
        mode = s.get("tone_mode") or "std"
        st = hf_tone.measure(src, hf_tone.profile(tone))
        cat = category(s, bool(st and st.get("mono") and s.get("kind") in COMMUNITY))
        if only and cat != only and not (only == "community" and cat == "archival"):
            continue
        out = hf_tone.ensure(src, tone, mode=mode, source=M.tone_source(s))
        meta = hf_tone._read_meta(out) if out else {}
        items.append({"line": line, "spec": s, "src": src, "toned": out, "mode": mode, "cat": cat,
                      "role": str(s.get("role") or (beat_of.get(line) or {}).get("role") or ""), "before": st,
                      "after": meta.get("stats_after") or (hf_tone.measure(out) if out else None)})
    return items


def spread(stats: list[dict]) -> list[float]:
    """Độ lệch giữa các asset: std (tổng thể) của mean L / a / b."""
    xs = [s["mean"] for s in stats if s and s.get("mean")]
    if len(xs) < 2:
        return [0.0, 0.0, 0.0]
    out = []
    for c in range(3):
        v = [x[c] for x in xs]
        mu = sum(v) / len(v)
        out.append(round(math.sqrt(sum((x - mu) ** 2 for x in v) / len(v)), 2))
    return out


def summary(items: list[dict], tone: str) -> dict:
    import hf_tone
    ref = hf_tone.profile(tone)["ref"]["mean"]
    res = {"n": len(items), "spread_before": spread([i["before"] for i in items]),
           "spread_after": spread([i["after"] for i in items]), "by_cat": {}}
    for cat in sorted({i["cat"] for i in items}):
        sub = [i for i in items if i["cat"] == cat]
        res["by_cat"][cat] = {"n": len(sub), "before": spread([i["before"] for i in sub]),
                              "after": spread([i["after"] for i in sub])}

    def dist(st):
        return math.hypot(st["mean"][0] - ref[0], math.hypot(st["mean"][1] - ref[1], st["mean"][2] - ref[2]))
    res["worst"] = sorted(((round(dist(i["after"]), 1), i["line"], i["cat"], i["src"].name) for i in items if i.get("after")),
                          reverse=True)[:10]
    return res


def draw(items: list[dict], out: Path, title: str = "") -> Path:
    font, small = _font(15), _font(12)
    rows = -(-len(items) // PAIRS_PER_ROW) if items else 0
    pair_w = CELL_W * 2 + 4
    W = PAIRS_PER_ROW * pair_w + (PAIRS_PER_ROW + 1) * GAP
    per_strip = max(1, (W - 2 * GAP) // STRIP_W)
    strip_rows = -(-len(items) // per_strip) if items else 0
    H = 36 + rows * (CELL_H + LABEL_H + GAP) + GAP + 2 * (22 + strip_rows * STRIP_H + GAP) + GAP
    sheet = Image.new("RGB", (W, H), (12, 12, 14))
    d = ImageDraw.Draw(sheet)
    d.text((GAP, 8), title, fill=(235, 230, 210), font=font)
    thumbs = []
    for k, it in enumerate(items):
        r, c = divmod(k, PAIRS_PER_ROW)
        x, y = GAP + c * (pair_w + GAP), 36 + r * (CELL_H + LABEL_H + GAP)
        a, b = _fit(_still(it["src"]), CELL_W, CELL_H), _fit(_still(it["toned"]) if it["toned"] else None, CELL_W, CELL_H)
        sheet.paste(a, (x, y))
        sheet.paste(b, (x + CELL_W + 4, y))
        thumbs.append((a, b))
        mem = it["spec"].get("memory")
        if it["mode"] == "memory":
            d.rectangle([x - 3, y - 3, x + pair_w + 2, y + CELL_H + 2], outline=(170, 90, 220), width=3)
        label = (f"câu {it['line']} · {it['cat']} · {it['spec'].get('kind')}{'/' + str(it['spec'].get('provider')) if it['spec'].get('provider') else ''}"
                 f" · {it['role'] or '-'} · {it['mode']}" + (f" (khối {mem['id']} {mem['pos'] + 1}/{mem['n']})" if mem else ""))
        d.text((x + 2, y + CELL_H + 3), label, fill=(220, 220, 220), font=small)
        d.text((x + 6, y + 4), "gốc", fill=(255, 255, 255), font=small)
        d.text((x + CELL_W + 10, y + 4), "tone", fill=(255, 220, 150), font=small)
    y0 = 36 + rows * (CELL_H + LABEL_H + GAP) + GAP
    for idx, name in ((0, "dải phim gốc"), (1, "dải phim sau tone")):
        d.text((GAP, y0), name, fill=(235, 230, 210), font=font)
        y0 += 22
        for k, pair in enumerate(thumbs):
            r, c = divmod(k, per_strip)
            sheet.paste(pair[idx].resize((STRIP_W, STRIP_H), Image.BILINEAR), (GAP + c * STRIP_W, y0 + r * STRIP_H))
        y0 += strip_rows * STRIP_H + GAP
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, "JPEG", quality=88)
    return out


def report_lines(res: dict) -> list[str]:
    b, a = res["spread_before"], res["spread_after"]
    lines = [f"{res['n']} media; độ lệch giữa các asset (std mean L / a / b): trước {b[0]} / {b[1]} / {b[2]} -> sau {a[0]} / {a[1]} / {a[2]}"]
    for cat, v in res["by_cat"].items():
        lines.append(f"  {cat:9} n={v['n']:3}  trước {v['before']}  sau {v['after']}")
    lines.append("10 asset còn lệch tham chiếu nhiều nhất sau tone (ΔLab, câu, nhóm, file):")
    lines += [f"  {w[0]:5}  câu {w[1]:4}  {w[2]:9}  {w[3]}" for w in res["worst"]]
    return lines


def main(argv: list[str] | None = None) -> int:
    from tools.long import media_plan as M
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan_id")
    ap.add_argument("out", nargs="?", default=None)
    ap.add_argument("--tone", default=None)
    ap.add_argument("--chapter", type=int, default=None)
    ap.add_argument("--only", choices=["community", "ai", "stock", "archival"], default=None)
    a = ap.parse_args(argv)
    _, row = M.load(a.plan_id)
    sl = M.load_shotlist(a.plan_id)
    items = collect(row, sl, a.tone, a.only, a.chapter)
    tone = a.tone or M.look_of(sl)["tone"]
    out = Path(a.out) if a.out else M.DATA / "look_sheets" / f"{a.plan_id}.jpg"
    res = summary(items, tone)
    draw(items, out, f"{a.plan_id} · tone {tone} · {res['n']} media · trái gốc / phải sau tone")
    for x in report_lines(res):
        print(x)
    print(f"-> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Đa dạng hero (ảnh nền) Short BUD ai_cards/statue_cards (PR8): dHash không trùng/gần trùng 8 short gần nhất cùng kênh,
sổ nhẹ `output/cl_staging/<kênh>/hero_ledger.json` (gitignored, mẫu visual_ledger), và prompt hero ghép từ bible tối thiểu.

    .venv/bin/python -m tools.short.hero_ledger check  bud output/cl_staging/bud/plan_001c_bud_dot5_1216.json
    .venv/bin/python -m tools.short.hero_ledger record bud output/cl_staging/bud/plan_001c_bud_dot5_1216.json   # sau khi duyệt
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WINDOW = 8
NEAR_BITS = 10
HERO_STYLES = {"ai_cards", "statue_cards"}

# Bible tối thiểu BUD (luật 17 shorts-studio): Ấn Độ cổ thời Đức Phật, trang nghiêm; cấm con giáp, đồ hiện đại, chữ.
BUD_BIBLE = {
    "world": "ancient India in the time of the Buddha: monastery groves, riverbanks, mud-brick villages, forest hermitages",
    "style": "classical oil painting look, warm earth tones, soft dawn or lamp light, dignified and serene",
    "people": "Vietnamese-Asian or Indian figures in simple monastic robes; if the Buddha appears, face calm, undistorted, never comic",
    "negative": ["no text, letters or captions", "no zodiac animals", "no modern objects, vehicles, electricity or plastic",
                 "no symbols of other religions", "no watermark", "no distorted hands or faces"],
}


def ledger_path(channel: str) -> Path:
    return ROOT / "output/cl_staging" / channel / "hero_ledger.json"


def ledger(channel: str) -> dict:
    p = ledger_path(channel)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def _save(channel: str, d: dict) -> None:
    p = ledger_path(channel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def dhash(path: Path) -> int | None:
    from PIL import Image
    try:
        im = Image.open(path).convert("L").resize((9, 8))
    except (OSError, ValueError):
        return None
    px = list(im.getdata())
    return sum((px[y * 9 + x] > px[y * 9 + x + 1]) << (y * 8 + x) for y in range(8) for x in range(8))


def near(a: int | None, b: int | None, bits: int = NEAR_BITS) -> bool:
    return a is not None and b is not None and (a ^ b).bit_count() <= bits


def _image_path(row: dict) -> Path | None:
    p = row.get("image") or row.get("hero") or row.get("bg")
    if not p:
        return None
    p = Path(str(p))
    return p if p.is_absolute() else ROOT / p


def recent(channel: str, n: int = WINDOW) -> list[tuple[str, dict]]:
    rows = [(i, k, v) for i, (k, v) in enumerate(ledger(channel).items()) if isinstance(v, dict)]
    rows.sort(key=lambda t: (str(t[2].get("day") or ""), t[0]), reverse=True)   # ngày mới trước; cùng ngày: chèn sau trước
    return [(k, v) for _, k, v in rows[:n]]


def check(rows: list[dict], channel: str, n: int = WINDOW) -> list[str]:
    """Cảnh báo hero trùng/gần trùng (dHash ≤ 10 bit) với `n` short gần nhất trong sổ và trong cùng lô."""
    warns, seen = [], []
    ids = {str(r.get("id")) for r in rows}
    prior = [(k, int(v["dhash"])) for k, v in recent(channel, n) if v.get("dhash") is not None and str(k) not in ids]   # không tự so chính nó
    for r in rows:
        if r.get("style") and r["style"] not in HERO_STYLES:
            continue
        p = _image_path(r)
        h = dhash(p) if p and p.is_file() else None
        if h is None:
            continue
        for k, ph in prior:
            if near(h, ph):
                warns.append(f"{r['id']}: hero gần trùng short gần đây {k} (dHash {(h ^ ph).bit_count()} bit) -> đổi ảnh nền")
        for k, sh in seen:
            if near(h, sh):
                warns.append(f"{r['id']}: hero gần trùng {k} trong cùng lô (dHash {(h ^ sh).bit_count()} bit)")
        seen.append((r["id"], h))
    return warns


def record(rows: list[dict], channel: str) -> int:
    d = ledger(channel)
    n = 0
    for r in rows:
        p = _image_path(r)
        h = dhash(p) if p and p.is_file() else None
        if h is None:
            continue
        d[r["id"]] = {"dhash": h, "image": str(r.get("image") or ""), "day": str(r.get("day") or ""), "style": r.get("style", "")}
        n += 1
    _save(channel, d)
    return n


def hero_prompt(row: dict, bible: dict | None = None) -> str:
    """Prompt ảnh nền EN tất định: bible BUD + khoảnh khắc từ câu 1 (giữ tên riêng/địa danh), đuôi cấm."""
    b = bible or BUD_BIBLE
    first = str((row.get("script") or [row.get("title") or ""])[0]).replace("**", "").strip()
    moment = re.sub(r"\s+", " ", first).rstrip("?.!")
    return (f"Setting: {b['world']}. {b['style']}. {b['people']}. Moment: {moment}. "
            f"Vertical 9:16 composition with the upper third quiet for a title and the lower third quiet for cards. "
            + ". ".join(b["negative"]) + ".")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "record", "prompt"])
    ap.add_argument("channel")
    ap.add_argument("plan")
    ap.add_argument("--ids", default="")
    a = ap.parse_args(argv)
    rows = [r for r in json.loads(Path(a.plan).read_text(encoding="utf-8")) if isinstance(r, dict) and r.get("id")]
    if a.ids:
        want = set(a.ids.split(","))
        rows = [r for r in rows if r["id"] in want]
    if a.cmd == "check":
        warns = check(rows, a.channel)
        for w in warns:
            print("  !", w)
        print(f"{a.plan}: {len(rows)} row, {len(warns)} cảnh báo hero")
        return 1 if warns else 0
    if a.cmd == "record":
        print(f"{a.plan}: ghi sổ hero {record(rows, a.channel)} row")
        return 0
    for r in rows:
        print(f"## {r['id']}\n- Prompt (EN): {hero_prompt(r)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Chặn Long mới lặp cảnh mở hoặc tên nhân vật của các Long gần nhất cùng kênh (PO 29/11).

    .venv/bin/python tools/long/opening_dedupe.py L_fs_d25_c27dan            # so với 8 plan gần nhất cùng series
    .venv/bin/python tools/long/opening_dedupe.py --script nhap.txt --series fs [--n 8]

Lô d25 viết ngoài viet_loi_v3 nên không có {TRANH_LAP}. Kết quả: 5 bài mở bằng "Giữa trưa nắng… thước dây thép",
5 bài mở bằng "Trên mặt bàn gỗ…", "Minh" lặp ở 5 bài. Công cụ đo trên plan thật ở output/cl_staging/long:
- MO_DAU_TRUNG: 3 câu đầu chung >= MIN_SHARED cụm hai từ có nghĩa với một bài gần đây (cụm phổ biến của kênh bị loại).
- TEN_TRUNG: tên nhân vật (chữ hoa giữa câu, >= 3 lần trong bài, không phải thuật ngữ chung của kênh) đã dùng ở bài gần đây.
Thoát 1 khi có lỗi, để Lead sửa lời trước khi làm hình.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LONG = ROOT / "output" / "cl_staging" / "long"
N_RECENT = 8
OPEN_LINES = 3
MIN_SHARED = 3          # cụm hai từ chung trong 3 câu đầu
NAME_MIN = 3            # số lần xuất hiện để coi là tên nhân vật
COMMON_SHARE = 0.4      # chữ/cụm có trong >= 40% bài của kênh là của chung (Thái Tuế, năm 2027…)
STOP = set("và là của có cho với một những các này đó thì mà đã đang sẽ rồi lại cũng không trong trên dưới "
           "ra vào lên xuống đến tới từ khi như người ta bạn anh chị ông bà cô chú bác".split())
WORD = re.compile(r"[^\W\d_]+", re.UNICODE)


def clean(line: str) -> str:
    return line.replace("**", "").strip()


def body_lines(script: list[str]) -> list[str]:
    return [clean(l) for l in script if l.strip() and not (l.startswith("**") and l.endswith("**"))]


def bigrams(text: str) -> set[str]:
    w = [x.lower() for x in WORD.findall(text)]
    return {f"{a} {b}" for a, b in zip(w, w[1:]) if a not in STOP and b not in STOP}


# Can, chi, ngũ hành: thuật ngữ, không phải tên người (FS gọi tuổi bằng tên chi).
TERMS = set("Tý Sửu Dần Mão Mẹo Thìn Tỵ Tị Ngọ Mùi Thân Dậu Tuất Hợi Giáp Ất Bính Đinh Mậu Kỷ Canh Tân Nhâm Quý "
            "Kim Mộc Thủy Thuỷ Hỏa Hoả Thổ Tết Phật".split())


def names(lines: list[str]) -> Counter:
    """Tên người: chữ hoa đứng một mình giữa câu (không dính chữ hoa khác như "Thiên Đức", "Diêm Vương")."""
    c: Counter = Counter()
    for l in lines:
        for sent in re.split(r"(?<=[.!?…:])\s+", l):
            toks = WORD.findall(sent)
            cap = [t[0].isupper() for t in toks]
            for i in range(1, len(toks)):
                t = toks[i]
                if not cap[i] or len(t) < 2 or t in TERMS:
                    continue
                if (i > 1 and cap[i - 1]) or (i + 1 < len(toks) and cap[i + 1]):   # chữ đầu câu hoa sẵn
                    continue
                c[t] += 1
    return c


def load_plan(path: Path) -> dict:
    p = json.loads(path.read_text(encoding="utf-8"))
    return p[0] if isinstance(p, list) else p


def corpus(series: str, skip_id: str | None, d: Path = LONG) -> list[tuple[str, list[str], float]]:
    out = []
    for f in d.glob("plan_L_*.json"):
        try:
            p = load_plan(f)
        except (json.JSONDecodeError, IndexError, OSError):
            continue
        if p.get("series") != series or p.get("id") == skip_id or not p.get("script"):
            continue
        out.append((p.get("id") or f.stem, body_lines(p["script"]), f.stat().st_mtime))
    return out


def check(my_id: str, lines: list[str], series: str, n: int = N_RECENT, d: Path = LONG) -> list[str]:
    allp = corpus(series, my_id, d)
    if not allp:
        return []
    k = len(allp)
    df_bi: Counter = Counter()
    df_name: Counter = Counter()
    for _, ls, _ in allp:
        df_bi.update(bigrams(" ".join(ls[:OPEN_LINES])))
        df_name.update({t for t, c in names(ls).items()})
    common_bi = {b for b, c in df_bi.items() if c / k >= COMMON_SHARE}
    common_name = {t for t, c in df_name.items() if c / k >= COMMON_SHARE}
    recent = sorted(allp, key=lambda x: -x[2])[:n]
    mine_bi = bigrams(" ".join(lines[:OPEN_LINES])) - common_bi
    mine_names = {t for t, c in names(lines).items() if c >= NAME_MIN} - common_name
    errs = []
    for pid, ls, _ in recent:
        shared = sorted(mine_bi & (bigrams(" ".join(ls[:OPEN_LINES])) - common_bi))
        if len(shared) >= MIN_SHARED:
            errs.append(f"MO_DAU_TRUNG {pid}: chung {len(shared)} cụm ({', '.join(shared[:6])})")
        theirs = {t for t, c in names(ls).items() if c >= NAME_MIN}
        dup = sorted(mine_names & theirs)
        if dup:
            errs.append(f"TEN_TRUNG {pid}: {', '.join(dup)}")
    return errs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("id", nargs="?", help="id plan Long (đọc output/cl_staging/long/plan_<id>.json)")
    ap.add_argument("--script", type=Path, help="bản nháp: mỗi dòng một câu")
    ap.add_argument("--series", choices=["fs", "bud"])
    ap.add_argument("--dir", type=Path, default=LONG, help="thư mục plan (mặc định output/cl_staging/long)")
    ap.add_argument("--n", type=int, default=N_RECENT, help="số plan gần nhất cùng kênh để so")
    a = ap.parse_args(argv)
    if a.script:
        if not a.series:
            ap.error("--script cần --series")
        my_id, series = a.id or a.script.stem, a.series
        lines = body_lines(a.script.read_text(encoding="utf-8").splitlines())
    elif a.id:
        p = load_plan(a.dir / f"plan_{a.id}.json")
        my_id, series, lines = a.id, a.series or p.get("series"), body_lines(p.get("script") or [])
    else:
        ap.error("cần id plan hoặc --script")
    errs = check(my_id, lines, series, a.n, a.dir)
    for e in errs:
        print(f"  !! {e}")
    print(f"{my_id}: {'LẶP — viết lại cảnh mở / đổi tên nhân vật' if errs else 'không lặp'} (so {a.n} bài {series} gần nhất)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())

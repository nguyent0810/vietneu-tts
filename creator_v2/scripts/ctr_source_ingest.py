"""Nạp bảng CTR theo nguồn (Home / Suggested / Search) Lead đọc từ Studio, kiểm hàng, in median từng kênh (v5, thí nghiệm 5).

    python scripts/ctr_source_ingest.py <file.json> [--out data/analytics/ctr_by_source_2026-12-16.json] [--min-n 5]

File vào: danh sách (hoặc {"rows": [...]}) các dòng
    {"channel": "CL", "video_id": "...", "title": "...", "impressions_total": 1234,
     "ctr_home": 3.1, "ctr_suggested": 2.0, "ctr_search": 5.2,
     "imp_home": 500, "imp_suggested": 300, "imp_search": 100}
CTR tính theo %, nhận cả chuỗi "3,1%". Trường thiếu để trống (null), không bịa. Công cụ chỉ ĐỌC file này, không gọi YouTube,
không chặn gì: dòng lỗi được báo rồi bỏ qua, exit 0 trừ khi không đọc được file. Median chỉ tính trên giá trị có thật;
kênh có ít hơn --min-n video được ghi "n nhỏ". Ngưỡng "bao bì / phân phối" do Lead đọc, công cụ không phán.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANNELS = ("CL", "MIM", "CK")
CTR_KEYS = ("ctr_home", "ctr_suggested", "ctr_search")
INT_KEYS = ("impressions_total", "imp_home", "imp_suggested", "imp_search")
DEFAULT_MIN_N = 5


def _num(v):
    """Số hoặc None; nhận '3,1%' / '1 234'."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("%", "").replace(" ", "").replace(",", ".")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        raise ValueError(f"không phải số: {v!r}")


def normalize(rows: list) -> tuple[list[dict], list[str]]:
    """(dòng hợp lệ đã chuẩn hoá, danh sách cảnh báo). Dòng thiếu channel/video_id hoặc sai kênh bị bỏ."""
    good, warns = [], []
    seen = set()
    for i, r in enumerate(rows, 1):
        if not isinstance(r, dict):
            warns.append(f"dòng {i}: không phải đối tượng, bỏ qua")
            continue
        ch, vid = str(r.get("channel", "")).upper(), r.get("video_id")
        if ch not in CHANNELS or not vid:
            warns.append(f"dòng {i}: thiếu video_id hoặc kênh không thuộc {CHANNELS}, bỏ qua")
            continue
        if (ch, vid) in seen:
            warns.append(f"dòng {i}: {vid} trùng, bỏ qua")
            continue
        out = {"channel": ch, "video_id": vid, "title": r.get("title")}
        try:
            for k in CTR_KEYS:
                x = _num(r.get(k))
                if x is not None and not 0 <= x <= 100:
                    raise ValueError(f"{k}={x} ngoài 0-100 (CTR là %)")
                out[k] = x
            for k in INT_KEYS:
                x = _num(r.get(k))
                if x is not None and x < 0:
                    raise ValueError(f"{k} âm")
                out[k] = None if x is None else int(x)
        except ValueError as e:
            warns.append(f"dòng {i} ({vid}): {e}, bỏ qua")
            continue
        seen.add((ch, vid))
        good.append(out)
    return good, warns


def _med(vals):
    vals = [v for v in vals if v is not None]
    return round(statistics.median(vals), 2) if vals else None


def summarize(rows: list[dict], min_n: int = DEFAULT_MIN_N) -> dict:
    """Median từng kênh: {kênh: {n, ctr_home, ..., impressions_total, small}}."""
    out = {}
    for ch in CHANNELS:
        g = [r for r in rows if r["channel"] == ch]
        if g:
            out[ch] = {"n": len(g), "small": len(g) < min_n,
                       **{k: _med(r[k] for r in g) for k in CTR_KEYS + INT_KEYS}}
    return out


def render(summary: dict) -> str:
    f = lambda v: "-" if v is None else f"{v:g}"
    lines = ["| kênh | n | CTR Home % | CTR Suggested % | CTR Search % | imp tổng | imp Home | imp Suggested | imp Search | ghi chú |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for ch, s in summary.items():
        lines.append(f"| {ch} | {s['n']} | {f(s['ctr_home'])} | {f(s['ctr_suggested'])} | {f(s['ctr_search'])} | "
                     f"{f(s['impressions_total'])} | {f(s['imp_home'])} | {f(s['imp_suggested'])} | {f(s['imp_search'])} | "
                     f"{'n nhỏ' if s['small'] else ''} |")
    return "\n".join(lines)


def main(argv=None) -> int:
    from factory.console import utf8_console
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file")
    ap.add_argument("--out", help="ghi bản đã chuẩn hoá (JSON) vào đường dẫn này")
    ap.add_argument("--min-n", type=int, default=DEFAULT_MIN_N)
    a = ap.parse_args(argv)
    try:
        raw = json.loads(Path(a.file).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"lỗi: không đọc được {a.file}: {e}", file=sys.stderr)
        return 2
    rows, warns = normalize(raw.get("rows", []) if isinstance(raw, dict) else raw)
    for w in warns:
        print(f"! {w}")
    print(f"{len(rows)} video hợp lệ\n")
    print(render(summarize(rows, a.min_n)))
    if a.out:
        p = Path(a.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"\nđã ghi {p}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    raise SystemExit(main())

"""In các câu chậm bất thường (nghi đọc lặp) của một Long đã đọc giọng. Chỉ đọc file, không gọi mô hình.

    python tools/long/slow_lines.py L_fs_2027_kimlau            # đọc output/cl_staging/long/out/<id>.json
    python tools/long/slow_lines.py duong/dan/bai.json --top 15  # kèm 15 câu chậm nhất, kể cả câu đạt

Thoát 1 nếu có câu quá ngưỡng. KHÔNG bắt được ca chen vài tiếng vào câu dài (tỉ lệ chỉ ~1,1): ca ấy phải nghe máy cả bài.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "output" / "cl_staging" / "long" / "out"


def slow_lines(manifest: dict) -> list[dict]:
    """Mọi câu, chậm nhất trước: {line, ratio, bad, secs, start, text}. [] = bài quá ngắn để có trung vị."""
    import hf_voice as V
    segs, spec = manifest.get("segments") or [], {"voice": "", **(manifest.get("tts") or {})}
    rows = []
    for i, s in enumerate(segs, 1):
        _voice, style, k, engine = V.line_cfg(spec, i)
        rows.append((s.get("spoken") or s["text"], (s["end"] - s["start"]) * k, (engine, s.get("voice"), style)))
    med = V.pace_medians(rows)
    out = []
    for i, ((text, secs, group), s) in enumerate(zip(rows, segs), 1):
        ratio, bad = V.pace_ratio(text, secs, med.get(group))
        out.append({"line": i, "ratio": round(ratio, 2), "bad": bad, "secs": round(s["end"] - s["start"], 2), "start": s["start"], "text": s["text"]})
    return sorted(out, key=lambda r: -r["ratio"]) if med else []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bai", help="id Long, hoặc đường dẫn <id>.json")
    ap.add_argument("--top", type=int, default=0, help="in thêm N câu chậm nhất dù đạt")
    a = ap.parse_args(argv)
    f = Path(a.bai) if a.bai.endswith(".json") else OUT / f"{a.bai}.json"
    try:
        rows = slow_lines(json.loads(f.read_text(encoding="utf-8")))
    except (OSError, ValueError) as exc:
        print(f"không đọc được {f.name}: {type(exc).__name__}")
        return 2
    if not rows:
        print("bài quá ngắn: không đủ câu để lấy trung vị")
        return 2
    bad = [r for r in rows if r["bad"]]
    for r in bad + [r for r in rows[: a.top] if not r["bad"]]:
        t = round(r["start"], 1)                             # làm tròn trước khi chia, không thì 59,96 in ra 0:60.0
        print(f"{'NGHI LẶP' if r['bad'] else 'chậm    '}  câu {r['line']:>4}  phút {int(t // 60)}:{t % 60:04.1f}  "
              f"{r['secs']:.2f} giây, gấp {r['ratio']:.2f}  {r['text'][:90]}")
    print(f"{len(bad)}/{len(rows)} câu nghi đọc lặp")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

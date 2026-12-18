"""Ghi dấu duyệt vào data/long/<topic>/spec.json ("approved") sau khi chủ kênh đã duyệt.

    python tools/lead/approve.py --note "<ai duyệt, ngày, câu chủ kênh>" <topic> [<topic> ...]

Chạy từ thư mục creator_v2. --note bắt buộc: dấu duyệt phải trỏ về lời chủ kênh thật, không có giá trị mặc định.
Ghi UTF-8, giữ nguyên các khoá khác.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def approve(topic: str, note: str, root: Path = ROOT) -> Path:
    p = root / "data" / "long" / topic / "spec.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["approved"] = note
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topics", nargs="+")
    ap.add_argument("--note", required=True)
    a = ap.parse_args(argv)
    for t in a.topics:
        approve(t, a.note)
        print(t, "ok")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())

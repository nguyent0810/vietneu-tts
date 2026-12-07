"""Sinh lại library/long_legacy_ids.json: danh sách id Long đã có TRƯỚC cổng 5 trường plan (#672), được miễn cổng.

    python tools/ops/make_long_legacy.py [--long-dir output/cl_staging/long] [--check]

Lấy mọi id trong <long-dir>/plan_*.json, GỘP với danh sách đang có (không bao giờ làm rớt id cũ, kể cả khi chạy ở
worktree không có output/) và các id ghim ALWAYS. File chỉ chứa id, không chứa số liệu kênh.
Chỉ chạy lại khi cần nạp các plan cũ từ máy khác; Long mới KHÔNG thêm vào đây -- điền 5 trường plan.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.ops.prediction_gate import atomic_write_text  # noqa: E402
OUT = ROOT / "library" / "long_legacy_ids.json"
ALWAYS = ("L_bw_a3_giadinh", "L_bw_c3_capcodoc")   # đang dựng dở khi cổng ra đời


def plan_ids(long_dir: Path) -> set[str]:
    ids: set[str] = set()
    for f in sorted(long_dir.glob("plan_*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print(f"  (bỏ qua, không đọc được) {f.name}", file=sys.stderr)
            continue
        for r in data if isinstance(data, list) else []:
            if isinstance(r, dict) and isinstance(r.get("id"), str) and r["id"]:
                ids.add(r["id"])
    return ids


def build(long_dir: Path, current: Path = OUT) -> list[str]:
    old: set[str] = set()
    if current.is_file():
        old = {x for x in json.loads(current.read_text(encoding="utf-8")) if isinstance(x, str)}
    return sorted(old | plan_ids(long_dir) | set(ALWAYS))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--long-dir", default=str(ROOT / "output" / "cl_staging" / "long"))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--check", action="store_true", help="Chỉ báo số id sẽ thêm, không ghi")
    a = ap.parse_args(argv)
    out = Path(a.out)
    ids = build(Path(a.long_dir), out)
    had = len(json.loads(out.read_text(encoding="utf-8"))) if out.is_file() else 0
    if a.check:
        print(f"{len(ids)} id ({len(ids) - had} mới so với file hiện có)")
        return 0
    atomic_write_text(out, json.dumps(ids, ensure_ascii=False, indent=0) + "\n")
    print(f"đã ghi {len(ids)} id vào {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

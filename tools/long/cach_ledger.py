#!/usr/bin/env python3
"""Sổ xoay CÁCH_TRIỂN_KHAI cho lời viết ngoài viet_loi_v3 (FS/BUD qua `agy -p`, VSD) — PO 07/12/2026.

    .venv/bin/python tools/long/cach_ledger.py pick FS                             # gợi ý một cách, KHÔNG ghi sổ
    .venv/bin/python tools/long/cach_ledger.py pick FS --record L_fs_x NGHICH_LY   # ghi cách đã dùng cho tập này

Dùng chung `pick_cach` và file sổ của `creator_v2/scripts/viet_loi_v3.py` (`creator_v2/output/viet_loi/_v3_rotation.json`),
nên bài viết bằng agy, Gemini hay viet_loi_v3 đều xoay trên một sổ: cách chính không lặp 5 bài gần nhất cùng kênh.
Gợi ý xong thì dán dòng mô tả vào {CACH_TRIEN_KHAI}; viết xong nhớ `--record`.
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _v3():
    """Nạp viet_loi_v3 mà không để lại đường dẫn creator_v2 trong sys.path."""
    keep = list(sys.path)
    sys.path.insert(0, str(ROOT / "creator_v2" / "scripts"))
    try:
        import viet_loi_v3 as V
    finally:
        sys.path[:] = keep
    return V


def pick(channel: str, rotation_file: Path | None = None, rng: random.Random | None = None) -> str:
    V = _v3()
    ch = channel.upper()
    if ch not in V.CACH_KENH:
        raise SystemExit(f"kênh {ch} chưa có trong CACH_KENH ({', '.join(V.CACH_KENH)})")
    return V.pick_cach(ch, V.load_json(rotation_file or V.ROTATION), rng=rng)


def record(channel: str, pid: str, cach: str, rotation_file: Path | None = None) -> dict:
    V = _v3()
    ch, code = channel.upper(), cach.upper()
    if code not in V.CACH_KENH.get(ch, ()):
        raise SystemExit(f"{code} không thuộc cách của kênh {ch}: {', '.join(V.CACH_KENH.get(ch, ())) or '(kênh lạ)'}")
    path = rotation_file or V.ROTATION
    rot = V.record_cach(V.load_json(path), ch, code, pid)
    V.save_json(path, rot)
    return rot[ch]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["pick"])
    ap.add_argument("kenh", help="FS | BUD | VSD (hoặc kênh khác có trong CACH_KENH)")
    ap.add_argument("--record", nargs=2, metavar=("ID", "CACH"), help="ghi cách đã dùng cho tập ID vào sổ xoay")
    ap.add_argument("--file", type=Path, help="file sổ xoay khác mặc định (thử nghiệm)")
    a = ap.parse_args(argv)
    V = _v3()
    if a.record:
        r = record(a.kenh, a.record[0], a.record[1], a.file)
        print(f"{a.kenh.upper()}: đã ghi {r['last']} cho {r['slug']}; gần đây: {', '.join(r['recent'])}")
        return 0
    cach = pick(a.kenh, a.file)
    recent = (V.load_json(a.file or V.ROTATION).get(a.kenh.upper()) or {}).get("recent") or []
    print(f"{cach}: {V.cach_descriptions().get(cach, '(chưa có mô tả)')}")
    print(f"[{a.kenh.upper()} gần đây: {', '.join(recent) or 'chưa có'}; viết xong ghi sổ: "
          f"cach_ledger.py pick {a.kenh.upper()} --record <id> {cach}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())

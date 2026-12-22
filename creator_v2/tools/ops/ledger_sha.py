"""So sổ đang chạy giữa hai máy bằng sha256 (không ssh, không ghi gì ngoài --out).

    python tools/ops/ledger_sha.py [--root <creator_v2>] [--out file.json]
    python tools/ops/ledger_sha.py --compare <file json của máy kia>

Các sổ: data/ab_log.json, data/variety/*.json, data/playlists.json. In JSON {đường dẫn: {sha256, sha256_lf, size}}.
`sha256_lf` là sha sau khi đổi CRLF thành LF: hai máy khác kiểu xuống dòng vẫn khớp. Cách dùng giữa hai máy:
chạy lệnh đầu ở máy kia, chép file JSON sang (tay hoặc scp), rồi chạy `--compare` ở máy này.
`--compare` in sổ nào lệch, sổ nào chỉ có ở một máy; mã thoát 0 khi khớp hết, 1 khi có lệch.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def ledger_files(root: Path) -> list[Path]:
    out = [root / "data" / "ab_log.json", root / "data" / "playlists.json"]
    v = root / "data" / "variety"
    if v.is_dir():
        out += sorted(v.glob("*.json"))
    return [p for p in out if p.is_file()]


def describe(root: Path) -> dict:
    res = {}
    for p in ledger_files(root):
        b = p.read_bytes()
        res[p.relative_to(root).as_posix()] = {
            "sha256": hashlib.sha256(b).hexdigest(),
            "sha256_lf": hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest(),
            "size": len(b),
        }
    return res


def compare(mine: dict, other: dict) -> list[str]:
    """Danh sách dòng mô tả chỗ lệch (rỗng = khớp hết)."""
    lines = []
    for k in sorted(set(mine) | set(other)):
        a, b = mine.get(k), other.get(k)
        if a is None:
            lines.append(f"chỉ có ở máy kia: {k}")
        elif b is None:
            lines.append(f"chỉ có ở máy này: {k}")
        elif a.get("sha256") != b.get("sha256") and a.get("sha256_lf") != b.get("sha256_lf"):
            lines.append(f"LỆCH: {k} (máy này {a.get('size')} byte, máy kia {b.get('size')} byte)")
    return lines


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="sha256 của các sổ đang chạy; --compare so với file của máy kia")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--out", help="ghi JSON vào file này thay vì in")
    ap.add_argument("--compare", help="file JSON do lệnh này in ở máy kia")
    a = ap.parse_args(argv)
    mine = describe(Path(a.root).resolve())
    if a.compare:
        try:
            other = json.loads(Path(a.compare).read_text(encoding="utf-8-sig"))
            if not isinstance(other, dict):
                raise ValueError("không phải đối tượng JSON")
        except (OSError, ValueError) as e:
            print(f"Không đọc được {a.compare}: {e}")
            return 2
        diff = compare(mine, other)
        print("\n".join(diff) if diff else f"Khớp hết {len(mine)} sổ.")
        return 1 if diff else 0
    text = json.dumps(mine, ensure_ascii=False, indent=1)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())

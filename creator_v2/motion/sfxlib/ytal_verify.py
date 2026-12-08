"""Kiểm thư viện SFX trên máy này: so sha256 với catalog, báo file thiếu / sai.
    python motion/sfxlib/ytal_verify.py [--root <thư mục sfx_lib>]
Thoát 0 khi đủ, 1 khi thiếu hoặc sai. Không tải gì (xem README.md để lấy file)."""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sfxlib import lookup  # noqa: E402


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def verify(root: Path | None = None, catalog: dict | None = None) -> dict:
    cat = catalog or lookup.load_catalog()
    res = {"ok": [], "missing": [], "bad": []}
    for e in cat["items"]:
        p = lookup.file_path(e, root)
        if not p.is_file():
            res["missing"].append(e["id"])
        elif sha256(p) != e["sha256"]:
            res["bad"].append(e["id"])
        else:
            res["ok"].append(e["id"])
    return res


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path)
    a = ap.parse_args()
    r = verify(a.root)
    print(f"ok {len(r['ok'])} · thiếu {len(r['missing'])} · sai sha256 {len(r['bad'])}")
    for k in ("missing", "bad"):
        for i in r[k]:
            print(f"  {k}: {i}")
    return 0 if not (r["missing"] or r["bad"]) else 1


if __name__ == "__main__":
    sys.exit(main())

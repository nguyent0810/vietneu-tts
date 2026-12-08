"""Sao lưu hằng ngày lên máy phụ: state.sqlite (ảnh chụp nhất quán), predictions.jsonl, danh mục sfx_lib.

    python tools/ops/backup_to_mac.py [--keep-days 30]

Đích: <MAC_ARCHIVE_ROOT>/backups/<YYYY-MM-DD>/ ; xoá thư mục sao lưu cũ hơn --keep-days (chỉ ở máy phụ).
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _macssh import ARCHIVE_ROOT, CREATOR_ROOT, scp_to, say, ssh  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep-days", type=int, default=30)
    a = ap.parse_args()
    day = time.strftime("%Y-%m-%d")
    dest = f"{ARCHIVE_ROOT}/backups/{day}"
    ssh(f"mkdir -p '{dest}'")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        src = sqlite3.connect(f"file:{(CREATOR_ROOT / 'state.sqlite').as_posix()}?mode=ro", uri=True)
        dst = sqlite3.connect(tmp / "state.sqlite")
        src.backup(dst); dst.close(); src.close()
        names = ["state.sqlite"]
        pred = CREATOR_ROOT / "output" / "ops" / "predictions.jsonl"
        if pred.is_file():
            (tmp / "predictions.jsonl").write_bytes(pred.read_bytes()); names.append("predictions.jsonl")
        sfx = CREATOR_ROOT / "output" / "sfx_lib"
        if sfx.is_dir():
            cat = {p.relative_to(sfx).as_posix(): p.stat().st_size for p in sorted(sfx.rglob("*")) if p.is_file()}
            (tmp / "sfx_lib_catalog.json").write_text(json.dumps(cat, ensure_ascii=False, indent=1), encoding="utf-8")
            names.append("sfx_lib_catalog.json")
            # file không phải wav (danh mục thật nếu có) chép nguyên
            for p in sfx.rglob("*"):
                if p.is_file() and p.suffix.lower() not in (".wav", ".mp3", ".ogg"):
                    flat = "sfx_" + p.relative_to(sfx).as_posix().replace("/", "__")
                    (tmp / flat).write_bytes(p.read_bytes()); names.append(flat)
        scp_to(names, dest, cwd=tmp)
    ssh(f"find '{ARCHIVE_ROOT}/backups' -mindepth 1 -maxdepth 1 -type d -mtime +{a.keep_days} -exec rm -rf {{}} +")
    out = ssh(f"ls -l '{dest}'").stdout
    say(out.strip())
    say(f"đã sao lưu vào backups/{day} (giữ {a.keep_days} ngày)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

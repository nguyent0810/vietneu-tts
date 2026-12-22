#!/usr/bin/env python3
"""`node --check` cho mọi file JavaScript đang track (engine dựng hình, studio, tool).

    python scripts/ci/check_js.py              # mọi *.js, *.cjs, *.mjs đang track, trừ apps/hub/
    python scripts/ci/check_js.py a.js b.js    # chỉ các file nêu tên

Chỉ đọc: `node --check` phân tích cú pháp, không chạy mã và không sửa file.
Lỗi cú pháp trong engine nếu không bắt ở đây thì chỉ lộ ra lúc render. Exit 0 =
sạch, 1 = có file lỗi cú pháp, 2 = thiếu node hoặc lỗi chạy. `apps/hub/` đã có CI riêng.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("JS_CHECK_ROOT") or Path(__file__).resolve().parents[2]).resolve()
SUFFIXES = (".js", ".cjs", ".mjs")
EXCLUDE_PREFIX = ("apps/hub/",)
# File không kiểm được bằng `node --check`: điền "đường/dẫn": "lý do". Hiện chưa có.
ALLOW: dict[str, str] = {}


def tracked_js() -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
    return [
        f for f in out.stdout.splitlines()
        if f.endswith(SUFFIXES) and not f.startswith(EXCLUDE_PREFIX) and "node_modules/" not in f and f not in ALLOW
    ]


def main(argv: list[str]) -> int:
    node = shutil.which("node")
    if not node:
        print("JS CHECK: ERROR — không tìm thấy node trong PATH")
        return 2
    try:
        files = argv or tracked_js()
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"JS CHECK: ERROR — lỗi gọi git ({type(exc).__name__})")
        return 2
    bad: list[str] = []
    for f in files:
        path = Path(f) if Path(f).is_absolute() or argv else ROOT / f
        res = subprocess.run([node, "--check", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            bad.append(f)
            # Dòng đầu của node nêu file:dòng; in kèm để biết chỗ sai.
            first = next((l for l in (res.stderr or "").splitlines() if l.strip()), "")
            print(f"JS_SYNTAX_ERROR {f}  ({first.strip()[:160]})")
    if bad:
        print(f"JS CHECK: FAIL — {len(bad)}/{len(files)} file lỗi cú pháp.")
        return 1
    print(f"JS CHECK: OK — {len(files)} file JavaScript qua node --check.")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except (AttributeError, OSError):
            pass
    sys.exit(main(sys.argv[1:]))

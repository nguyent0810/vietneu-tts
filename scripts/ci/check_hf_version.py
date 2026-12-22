#!/usr/bin/env python3
"""Kiểm nhất quán phiên bản HyperFrames trong các file đang track.

Nguồn chuẩn: hằng `LONG_HYPERFRAMES = 'hyperframes@X.Y.Z'` trong
`creator_v2/motion/long/build_long.py` (đọc bằng regex, không import). Mọi chỗ
ghi `hyperframes@X.Y.Z` khác phải trùng. Chỗ ghi `hyperframes@latest` hoặc không
kèm số thì bỏ qua. Exit 0 = nhất quán, 1 = lệch, 2 = không đọc được nguồn chuẩn.
Chỉ in đường dẫn và dòng, không in nội dung dòng.

    python scripts/ci/check_hf_version.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("HF_VERSION_ROOT") or Path(__file__).resolve().parents[2]).resolve()
SOURCE = "creator_v2/motion/long/build_long.py"
CANON_RE = re.compile(r"""^\s*LONG_HYPERFRAMES\s*=\s*['"]hyperframes@(\d+\.\d+\.\d+[\w.-]*)['"]""", re.M)
USE_RE = re.compile(r"hyperframes@(\d+\.\d+\.\d+[\w.-]*)")
# Không quét: thư mục sinh ra, và file ghi lịch sử (log, lock, bản lưu).
SKIP_PARTS = ("node_modules/", "docs/archive/")
SKIP_SUFFIX = (".log", ".out", ".lock", ".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mp3", ".wav", ".woff", ".woff2", ".ttf", ".otf")


def canonical_version(root: Path = ROOT) -> str | None:
    try:
        text = (root / SOURCE).read_text(encoding="utf-8")
    except OSError:
        return None
    m = CANON_RE.search(text)
    return m.group(1) if m else None


def tracked_files(root: Path = ROOT) -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True)
    return [l for l in out.stdout.splitlines() if l.strip()]


def find_mismatches(root: Path, files: list[str], canon: str) -> list[tuple[str, int]]:
    bad: list[tuple[str, int]] = []
    for rel in files:
        if rel.endswith(SKIP_SUFFIX) or any(part in rel for part in SKIP_PARTS):
            continue
        try:
            text = (root / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "hyperframes@" not in text:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            for m in USE_RE.finditer(line):
                if m.group(1) != canon:
                    bad.append((rel, lineno))
    return bad


def main() -> int:
    canon = canonical_version()
    if canon is None:
        print(f"HF VERSION: ERROR — không đọc được hằng LONG_HYPERFRAMES trong {SOURCE}")
        return 2
    try:
        files = tracked_files()
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"HF VERSION: ERROR — lỗi gọi git ({type(exc).__name__})")
        return 2
    bad = find_mismatches(ROOT, files, canon)
    for rel, lineno in bad:
        print(f"HF_VERSION_MISMATCH {rel}:{lineno}")
        if os.environ.get("GITHUB_ACTIONS"):      # chú thích cảnh báo hiện ngay trên PR; không in nội dung dòng
            print(f"::warning file={rel},line={lineno}::hyperframes@ ở đây khác LONG_HYPERFRAMES ({canon})")
    if bad:
        print(f"HF VERSION: FAIL — {len(bad)} chỗ ghi phiên bản khác nguồn chuẩn ({SOURCE}).")
        return 1
    print(f"HF VERSION: OK — mọi chỗ ghi hyperframes@ đều trùng phiên bản của LONG_HYPERFRAMES ({canon}).")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows cp1252 không in được tiếng Việt
        try:
            _s.reconfigure(encoding="utf-8")
        except (AttributeError, OSError):
            pass
    sys.exit(main())

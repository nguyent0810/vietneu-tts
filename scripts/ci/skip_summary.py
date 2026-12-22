#!/usr/bin/env python3
"""Bảng tổng skip từ file junit của pytest (`--junitxml`).

    python scripts/ci/skip_summary.py report.xml [report2.xml ...]

In "đã chạy N, skip M" và bảng skip theo lý do ra log; nếu có biến
`GITHUB_STEP_SUMMARY` thì ghi thêm bảng markdown vào đó. Chỉ báo cáo, luôn
thoát 0 (file junit thiếu hoặc hỏng chỉ in cảnh báo) để không làm đỏ job.
"""
from __future__ import annotations

import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path


def _reason(el: ET.Element) -> str:
    text = (el.get("message") or el.text or "").strip()
    text = re.sub(r"^Skipped:\s*", "", text)
    # Lý do của pytest.skip thường kèm đường dẫn:dòng ở đầu, bỏ phần đó để gộp nhóm.
    text = re.sub(r"^[\w./\\-]+\.py:\d+:\s*", "", text)
    text = " ".join(text.split())
    return (text[:140] + "…") if len(text) > 140 else (text or "(không ghi lý do)")


def summarize(paths: list[str]) -> tuple[int, int, Counter]:
    """Trả (tổng test, số skip, đếm skip theo lý do) trên mọi file junit đọc được."""
    total = 0
    skipped = 0
    reasons: Counter = Counter()
    for p in paths:
        try:
            root = ET.parse(p).getroot()
        except (OSError, ET.ParseError) as exc:
            print(f"CẢNH BÁO: không đọc được {p} ({type(exc).__name__})", file=sys.stderr)
            continue
        for case in root.iter("testcase"):
            total += 1
            sk = case.find("skipped")
            if sk is not None:
                skipped += 1
                reasons[_reason(sk)] += 1
    return total, skipped, reasons


def render(total: int, skipped: int, reasons: Counter, markdown: bool = False) -> str:
    ran = total - skipped
    head = f"đã chạy {ran}, skip {skipped}"
    if not reasons:
        return head if not markdown else f"### Kết quả test\n\n{head}\n"
    if markdown:
        lines = [f"### Kết quả test\n\n**{head}**\n", "| Số test | Lý do skip |", "|---:|---|"]
        lines += [f"| {n} | {r.replace('|', '/')} |" for r, n in reasons.most_common()]
        return "\n".join(lines) + "\n"
    lines = [head, "Skip theo lý do:"]
    lines += [f"  {n:5d}  {r}" for r, n in reasons.most_common()]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    paths = [a for a in argv if not a.startswith("-")]
    if not paths:
        print("Cách dùng: skip_summary.py file.xml [file2.xml ...]", file=sys.stderr)
        return 0
    total, skipped, reasons = summarize(paths)
    print(render(total, skipped, reasons))
    out = os.environ.get("GITHUB_STEP_SUMMARY")
    if out:
        try:
            with open(out, "a", encoding="utf-8") as fh:
                fh.write(render(total, skipped, reasons, markdown=True) + "\n")
        except OSError as exc:
            print(f"CẢNH BÁO: không ghi được step summary ({type(exc).__name__})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows cp1252 không in được tiếng Việt
        try:
            _s.reconfigure(encoding="utf-8")
        except (AttributeError, OSError):
            pass
    sys.exit(main(sys.argv[1:]))

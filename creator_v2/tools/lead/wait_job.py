"""Chờ một job runner (run_seq / run_after) kết thúc: log job_<tên>.log có dòng DONE hoặc FAIL.

    python tools/lead/wait_job.py <tên job> [--logdir DIR] [--poll 30]

Thư mục log: --logdir, rồi <TEMP>/lead (như tools/runners/jobs.py). Thoát 0 khi DONE, 1 khi FAIL.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path


def default_logdir() -> Path:
    return Path(os.environ.get("TEMP") or os.environ.get("TMP") or "/tmp") / "lead"


def state(path: Path) -> str | None:
    try:
        t = path.read_text(encoding="utf-8-sig", errors="ignore")
    except FileNotFoundError:
        return None
    if "\nFAIL" in t:
        return "FAIL"
    if "\nDONE" in t:
        return "DONE"
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("--logdir", default=str(default_logdir()))
    ap.add_argument("--poll", type=float, default=30)
    a = ap.parse_args(argv)
    p = Path(a.logdir) / f"job_{a.name}.log"
    while (s := state(p)) is None:
        time.sleep(a.poll)
    print(f"{s}: {a.name}")
    return 0 if s == "DONE" else 1


if __name__ == "__main__":
    sys.exit(main())

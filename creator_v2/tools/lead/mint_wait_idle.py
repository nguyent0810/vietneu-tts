"""Chờ đến khi render node không còn tiến trình build_long.py (tối đa 4 giờ).

    python tools/lead/mint_wait_idle.py [--host mint] [--max-hours 4]

Host: --host, rồi RENDER_NODE_HOST, mặc định "mint". Thoát 0 khi rảnh, 1 khi quá hạn.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default=os.environ.get("RENDER_NODE_HOST", "mint"))
    ap.add_argument("--max-hours", type=float, default=4)
    a = ap.parse_args(argv)
    for _ in range(int(a.max_hours * 120)):
        r = subprocess.run(["ssh", a.host, "pgrep -f '[m]otion/long/build_long.py' >/dev/null && echo busy || echo idle"],
                           capture_output=True, text=True, timeout=60)
        if "idle" in r.stdout:
            print(f"{a.host} idle")
            return 0
        time.sleep(30)
    return 1


if __name__ == "__main__":
    sys.exit(main())

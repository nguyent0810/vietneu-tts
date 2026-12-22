"""Chờ đến khi render node không còn tiến trình build_long.py (tối đa 4 giờ).

    python tools/lead/mint_wait_idle.py [--host mint] [--max-hours 4]

Host: --host, rồi RENDER_NODE_HOST, mặc định "mint". Mã thoát:
    0  node rảnh
    1  hết giờ chờ, node vẫn trả lời "busy" ở lần hỏi cuối
    2  không hỏi được node (ssh lỗi, quá hạn hoặc không chạy được) ở lần hỏi cuối hoặc chưa lần nào hỏi được
Lỗi ssh không làm script văng: mỗi lần hỏi bị giới hạn 60 giây và đóng stdin.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time

QUERY = "pgrep -f '[m]otion/long/build_long.py' >/dev/null && echo busy || echo idle"


def ask(host: str, runner=None) -> str:
    """'idle', 'busy' hoặc 'error' (không hỏi được node)."""
    runner = runner or subprocess.run
    try:
        r = runner(["ssh", "-n", host, QUERY], capture_output=True, text=True, encoding="utf-8", errors="replace",
                   timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return "error"
    out = r.stdout or ""
    if r.returncode == 255:
        return "error"
    if "idle" in out:
        return "idle"
    if "busy" in out:
        return "busy"
    return "error"


def wait(host: str, max_hours: float, runner=None, sleep=time.sleep) -> int:
    last = "error"
    for _ in range(int(max_hours * 120)):
        last = ask(host, runner)
        if last == "idle":
            print(f"{host} idle")
            return 0
        sleep(30)
    print(f"hết giờ chờ: {host} " + ("vẫn bận" if last == "busy" else "không hỏi được"), file=sys.stderr)
    return 1 if last == "busy" else 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default=os.environ.get("RENDER_NODE_HOST", "mint"))
    ap.add_argument("--max-hours", type=float, default=4)
    a = ap.parse_args(argv)
    return wait(a.host, a.max_hours)


if __name__ == "__main__":
    sys.exit(main())

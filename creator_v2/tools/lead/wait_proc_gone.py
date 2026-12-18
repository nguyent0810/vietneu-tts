"""Chờ đến khi không còn tiến trình python nào có dòng lệnh chứa chuỗi cho trước (Windows, kiểm 30 giây/lần).

    python tools/lead/wait_proc_gone.py <chuỗi> [--poll 30]

Bỏ qua chính nó. Dùng để nối đuôi một job đang chạy (vd. tên topic). In "gone" khi xong.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time


def count(needle: str, me: int) -> int:
    ps = ("(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*" + needle.replace("'", "''") + "*' "
          f"-and $_.Name -like 'python*' -and $_.ProcessId -ne {me} -and $_.CommandLine -notlike '*wait_proc_gone*' }}).Count")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.strip()
    return int(out) if out.isdigit() else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("needle", nargs="+")
    ap.add_argument("--poll", type=float, default=30)
    a = ap.parse_args(argv)
    s = " ".join(a.needle)
    while count(s, os.getpid()):
        time.sleep(a.poll)
    print("gone")
    return 0


if __name__ == "__main__":
    sys.exit(main())

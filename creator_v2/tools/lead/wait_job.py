"""Chờ một job runner (run_seq / run_after) có kết cục: log job_<tên>.log có DONE, FAIL, STOPPED, hoặc runner đã mất.

    python tools/lead/wait_job.py <tên job> [--logdir DIR] [--poll 30]

Thư mục log: --logdir, rồi <TEMP>/lead (như tools/runners/jobs.py).

Mã thoát:
    0  DONE     mọi bước thoát 0
    1  FAIL     một bước lỗi (mã cũ, không đổi)
    2  DEAD     log chưa có DONE/FAIL mà tiến trình runner đã mất (máy khởi động lại, bị giết); chạy `jobs.py resume`
    3  STOPPED  Lead dừng job bằng `jobs.py stop`; không phải lỗi

Log chưa tồn tại nghĩa là job chưa bắt đầu: vẫn chờ. DEAD và STOPPED được thấy ngay ở lượt hỏi đầu tiên (không chờ thêm một chu kỳ).
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import time
from pathlib import Path

EXIT = {"DONE": 0, "FAIL": 1, "DEAD": 2, "STOPPED": 3}


def default_logdir() -> Path:
    return Path(os.environ.get("TEMP") or os.environ.get("TMP") or "/tmp") / "lead"


def _jobs():
    """Nạp tools/runners/jobs.py theo đường dẫn (cùng bộ phân tích log với `jobs.py status`)."""
    p = Path(__file__).resolve().parents[1] / "runners" / "jobs.py"
    spec = importlib.util.spec_from_file_location("jobs_runner_for_wait", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ended(path: Path) -> str | None:
    try:
        t = path.read_text(encoding="utf-8-sig", errors="ignore")
    except FileNotFoundError:
        return None
    if "\nFAIL" in t:
        return "FAIL"
    if "\nDONE" in t:
        return "DONE"
    if "\nSTOPPED" in t:
        return "STOPPED"
    return ""


def state(path: Path, alive=None) -> str | None:
    """DONE / FAIL / STOPPED / DEAD, hoặc None khi job còn chờ hay đang chạy (hoặc chưa có log)."""
    end = _ended(path)
    if end is None or end:
        return end
    try:
        j = _jobs()
        info = j.parse_log(path)
        st = j.classify(info, (alive or j.pid_alive)(info["pid"]), j.boot_time())
    except Exception:   # không phân tích được thì giữ hành vi cũ: chờ tiếp
        return None
    if st != "DEAD":
        return None
    # Runner ghi DONE/FAIL rồi mới thoát: nếu nó thoát giữa lúc đọc log và lúc hỏi tiến trình thì dòng kết cục đã nằm
    # trong log. Đọc lại một lần trước khi kết luận DEAD.
    return _ended(path) or "DEAD"


def main(argv=None, sleep=time.sleep, alive=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("--logdir", default=str(default_logdir()))
    ap.add_argument("--poll", type=float, default=30)
    a = ap.parse_args(argv)
    p = Path(a.logdir) / f"job_{a.name}.log"
    while (s := state(p, alive)) is None:
        sleep(a.poll)
    print(f"{s}: {a.name}")
    return EXIT[s]


if __name__ == "__main__":
    sys.exit(main())

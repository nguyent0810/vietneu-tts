"""Chạy (render +) final --check-variety của một topic trên render node, chặn đến khi xong. Trả mã khác 0 khi final bị từ chối.

    python tools/lead/mint_final.py <topic> [render] [--host mint]

Host: --host, rồi biến RENDER_NODE_HOST, mặc định "mint" (bí danh ssh). Thư mục repo trên node: RENDER_NODE_DIR
(tương đối thư mục nhà, mặc định "vietneu-main/creator_v2"). Log trên node: ~/final_<topic>.log.

Thành công chỉ khi: bước chạy thoát 0, log tồn tại, dòng cuối có "final.mp4 ... phút" (cuối build_long final), và
log không chứa dấu từ chối ("video chương thiếu", "cũ", "Traceback", ...). Lỗi cũ: script trả 0 dù final từ chối
hoặc không có log (retro 18/12). Mã thoát: 0 = final ra; 1 = bị từ chối / lỗi; 2 = không gọi được ssh.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

REMOTE_DIR = os.environ.get("RENDER_NODE_DIR", "vietneu-main/creator_v2")
REFUSE_RE = r"video chương thiếu|chương cũ|từ chối|Traceback|REFUSE|thiếu silent"
OK_RE = re.compile(r"final\.mp4\s+\d+(?:[.,]\d+)?\s*phút")
BAD_RE = re.compile(REFUSE_RE, re.I)


def remote_command(topic: str, render: bool, remote_dir: str = REMOTE_DIR) -> str:
    steps = (["render"] if render else []) + ["final --check-variety"]
    chain = " && ".join(f"nice -n 10 .venv/bin/python motion/long/build_long.py {topic} {s}" for s in steps)
    log = f"$HOME/final_{topic}.log"
    return (f"cd {remote_dir} || {{ echo RC=127; echo '---TAIL---'; echo 'không vào được thư mục repo'; exit 0; }}; "
            f"{chain} > {log} 2>&1; rc=$?; echo RC=$rc; "
            f"echo '---REFUSE---'; grep -n -i -E '{REFUSE_RE}' {log} 2>/dev/null | tail -n 5; "
            f"echo '---TAIL---'; if [ -f {log} ]; then tail -n 5 {log}; else echo 'KHÔNG CÓ LOG'; fi")


def judge(out: str) -> tuple[int, str]:
    """(mã thoát, lý do). Chỉ đọc đầu ra của lệnh remote_command."""
    m = re.search(r"^RC=(\d+)", out, re.M)
    if not m:
        return 1, "không đọc được mã thoát từ node"
    rc = int(m.group(1))
    refuse = out.split("---REFUSE---", 1)[-1].split("---TAIL---", 1)[0].strip() if "---REFUSE---" in out else ""
    tail = out.split("---TAIL---", 1)[-1].strip()
    if "KHÔNG CÓ LOG" in tail:
        return 1, "node không có log final (bước chưa chạy hoặc chết sớm)"
    if rc != 0:
        return 1, f"bước trên node thoát {rc}: {tail[-300:]}"
    if refuse:
        return 1, f"final bị từ chối: {refuse[-400:]}"
    if not OK_RE.search(tail):
        return 1, f"log không có dòng 'final.mp4 N phút': {tail[-300:]}"
    return 0, tail.splitlines()[-1] if tail else "ok"


def run(topic: str, render: bool, host: str, runner=None) -> tuple[int, str]:
    runner = runner or subprocess.run   # tra lúc gọi để test patch được subprocess.run
    try:
        r = runner(["ssh", host, remote_command(topic, render)], capture_output=True, text=True, encoding="utf-8",
                   errors="replace")
    except OSError as e:
        return 2, f"không gọi được ssh: {e}"
    if r.returncode == 255:
        return 2, f"ssh lỗi kết nối: {(r.stderr or '')[-300:]}"
    return judge(r.stdout or "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topic")
    ap.add_argument("render", nargs="?", choices=("render",), help="chạy cả bước render trước final")
    ap.add_argument("--host", default=os.environ.get("RENDER_NODE_HOST", "mint"))
    a = ap.parse_args(argv)
    code, why = run(a.topic, a.render == "render", a.host)
    print(("OK: " if code == 0 else "LỖI: ") + why)
    return code


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())

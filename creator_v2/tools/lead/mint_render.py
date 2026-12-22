"""Chạy tách rời html + render + final trên render node cho một hay nhiều topic, lần lượt.

    python tools/lead/mint_render.py <topic> [<topic> ...] [--host mint]

Host: --host, rồi RENDER_NODE_HOST, mặc định "mint". Repo trên node: RENDER_NODE_DIR. In "started" khi nohup đã lên;
log đầy đủ trên node: ~/render_<tên topic nối>.log.

Trên node có thêm log trạng thái cùng dạng log của run_seq.ps1: ~/lead/job_render-<tên topic nối>.log
(START, STEPS, PID, KIND, "== bước", "exit N", rồi DONE hoặc FAIL). `jobs.py status --nodes <host>` đọc được nó
(RUNNING, DONE, FAIL, DEAD). `git pull --ff-only` hỏng thì KHÔNG phóng chuỗi: log ghi FAIL, in "pullfail", thoát 1.
Mã thoát: 0 = chuỗi đã chạy nền; 1 = pull hỏng hoặc node không báo "started"; 2 = tên topic không hợp lệ.
Theo dõi bằng tools/lead/mint_wait_idle.py rồi tools/lead/mint_final.py.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

REMOTE_DIR = os.environ.get("RENDER_NODE_DIR", "vietneu-main/creator_v2")
PY = "nice -n 10 .venv/bin/python motion/long/build_long.py"
TOPIC_RE = re.compile(r"[A-Za-z0-9_.\-]+")


def job_name(topics: list[str]) -> str:
    return "render-" + "_".join(t[:12] for t in topics)


def remote_command(topics: list[str]) -> str:
    steps = [s for t in topics for s in (f"{PY} {t} html", f"{PY} {t} render", f"{PY} {t} final --check-variety")]
    name = job_name(topics)
    old_log = "$HOME/render_" + "_".join(t[:12] for t in topics) + ".log"
    stamp = "$(date +%Y-%m-%dT%H:%M:%S)"
    head = f'echo "START {stamp}"; echo "STEPS {";".join(steps)}"; echo "PID $$"; echo "KIND seq"'
    # Chuỗi chạy nền (trong nháy đơn: không dùng nháy đơn bên trong). Ghi từng bước vào job log như run_seq.ps1.
    run_fn = (f'run() {{ echo "== $1  {stamp}" >> $L; n=$(wc -l < $O 2>/dev/null || echo 0); sh -c "$1" >> $O 2>&1; rc=$?; '
              f'tail -n +$((n+1)) $O | tail -n 15 >> $L; echo "exit $rc" >> $L; return $rc; }}')
    chain = " && ".join(f'run "{s}"' for s in steps)
    inner = (f'L=$HOME/lead/job_{name}.log; O={old_log}; : > $O; {{ {head}; }} > $L; {run_fn}; '
             f'{chain} && {{ echo "DONE {stamp}" >> $L; exit 0; }}; echo "FAIL {stamp}" >> $L; exit 1')
    fail_log = f'{{ {head}; echo "== git pull --ff-only  {stamp}"; echo "exit 1"; echo "FAIL {stamp}"; }} > $HOME/lead/job_{name}.log'
    return (f"mkdir -p $HOME/lead; cd {REMOTE_DIR} || {{ echo 'không vào được thư mục repo'; exit 1; }}; "
            f"if ! git pull -q --ff-only; then {fail_log}; echo pullfail; exit 1; fi; "
            f"nohup sh -c '{inner}' > /dev/null 2>&1 < /dev/null & echo started")


def run(topics: list[str], host: str, runner=None):
    """(mã thoát, stdout, stderr). `runner` thay được subprocess.run để test."""
    bad = [t for t in topics if not TOPIC_RE.fullmatch(t)]
    if bad:
        return 2, "", f"tên topic không hợp lệ: {bad[0]!r}"
    runner = runner or subprocess.run
    r = runner(["ssh", "-n", host, remote_command(topics)], capture_output=True, text=True, encoding="utf-8",
               errors="replace", timeout=60, stdin=subprocess.DEVNULL)
    out = r.stdout or ""
    if "pullfail" in out:
        return 1, out, (r.stderr or "") + "git pull --ff-only hỏng trên node: chuỗi dựng KHÔNG chạy, log node ghi FAIL"
    return (0 if "started" in out else 1), out, r.stderr or ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topics", nargs="+")
    ap.add_argument("--host", default=os.environ.get("RENDER_NODE_HOST", "mint"))
    a = ap.parse_args(argv)
    code, out, err = run(a.topics, a.host)
    print(out, err)
    return code


if __name__ == "__main__":
    sys.exit(main())

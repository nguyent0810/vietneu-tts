"""Chạy (render +) final --check-variety của một topic trên render node, chặn đến khi xong. Trả mã khác 0 khi final bị từ chối.

    python tools/lead/mint_final.py <topic> [render] [--host mint]

Host: --host, rồi biến RENDER_NODE_HOST, mặc định "mint" (bí danh ssh). Thư mục repo trên node: RENDER_NODE_DIR
(tương đối thư mục nhà, mặc định "vietneu-main/creator_v2"). Log trên node: ~/final_<topic>.log.

Thành công chỉ khi: bước chạy thoát 0, log tồn tại, cả log có dòng "final.mp4 ... phút" (in khi final xong), và
log không chứa dấu từ chối ("video chương thiếu", "cũ", "Traceback", ...). Lỗi cũ: script trả 0 dù final từ chối
hoặc không có log (retro 18/12). Mã thoát: 0 = final ra; 1 = bị từ chối / lỗi; 2 = không gọi được ssh.

Trên node có thêm log trạng thái cùng dạng log của run_seq.ps1: ~/lead/job_final-<topic>.log (START, STEPS, PID, KIND,
"== bước", "exit N", rồi DONE hoặc FAIL). `jobs.py status --nodes <host>` đọc được nó. Chuỗi lệnh và đầu ra mà
judge() đọc không đổi.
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
FINAL_GREP = r"final\.mp4[[:space:]]+[0-9]"   # mẫu `grep -E` chạy trên node (chỉ ASCII); OK_RE kiểm lại cả dòng ở máy này
QA_NOTE_RE = re.compile(r"qa_tech(?: bị lỗi|: (?!đang quét))")   # dòng tóm tắt (hoặc báo lỗi) của lượt QA kỹ thuật sau final


def remote_command(topic: str, render: bool, remote_dir: str = REMOTE_DIR) -> str:
    steps = (["render"] if render else []) + ["final --check-variety"]
    cmds = [f"nice -n 10 .venv/bin/python motion/long/build_long.py {topic} {s}" for s in steps]
    log = f"$HOME/final_{topic}.log"
    stamp = "$(date +%Y-%m-%dT%H:%M:%S)"
    # Log trạng thái trên node (dạng run_seq.ps1). Bước render giữ nguyên chỗ ghi cũ (stdout), bước final vào `log`.
    jl = f"$HOME/lead/job_final-{topic}.log"
    start = (f'mkdir -p $HOME/lead; {{ echo "START {stamp}"; echo "STEPS {";".join(cmds)}"; echo "PID $$"; '
             f'echo "KIND seq"; }} > {jl}')
    run_fn = (f'run() {{ echo "== $1  {stamp}" >> {jl}; if [ -n "$2" ]; then sh -c "$1" > "$2" 2>&1; else sh -c "$1"; fi; '
              f'rc=$?; if [ -n "$2" ] && [ -f "$2" ]; then tail -n 15 "$2" >> {jl}; fi; echo "exit $rc" >> {jl}; return $rc; }}')
    chain = " && ".join(f'run "{c}" ""' if i < len(cmds) - 1 else f'run "{c}" "{log}"' for i, c in enumerate(cmds))
    verdict = (f'if [ $rc -eq 0 ] && ! grep -q -i -E \'{REFUSE_RE}\' {log} 2>/dev/null; then echo "DONE {stamp}" >> {jl}; '
               f'else echo "FAIL {stamp}" >> {jl}; fi')
    return (f"cd {remote_dir} || {{ echo RC=127; echo '---TAIL---'; echo 'không vào được thư mục repo'; exit 0; }}; "
            f"{start}; {run_fn}; "
            f"{chain}; rc=$?; {verdict}; echo RC=$rc; "
            f"echo '---REFUSE---'; grep -n -i -E '{REFUSE_RE}' {log} 2>/dev/null | tail -n 5; "
            f"echo '---TAIL---'; if [ -f {log} ]; then tail -n 5 {log}; else echo 'KHÔNG CÓ LOG'; fi; "
            f"echo '---FINAL---'; grep -E '{FINAL_GREP}' {log} 2>/dev/null | tail -n 1")


def judge(out: str) -> tuple[int, str]:
    """(mã thoát, lý do). Chỉ đọc đầu ra của lệnh remote_command."""
    m = re.search(r"^RC=(\d+)", out, re.M)
    if not m:
        return 1, "không đọc được mã thoát từ node"
    rc = int(m.group(1))
    refuse = out.split("---REFUSE---", 1)[-1].split("---TAIL---", 1)[0].strip() if "---REFUSE---" in out else ""
    tail, _, final = out.split("---TAIL---", 1)[-1].partition("---FINAL---")
    tail, final = tail.strip(), final.strip()
    if "KHÔNG CÓ LOG" in tail:
        return 1, "node không có log final (bước chưa chạy hoặc chết sớm)"
    if rc != 0:
        return 1, f"bước trên node thoát {rc}: {tail[-300:]}"
    if refuse:
        return 1, f"final bị từ chối: {refuse[-400:]}"
    # Dòng "final.mp4 N phút" lấy từ mục FINAL (grep trên cả log). Chỉ đọc 5 dòng cuối là sai từ #979: lượt QA kỹ thuật
    # in thêm tới 6 dòng SAU dòng ấy, nên một final tốt có từ 3 mục đỏ bị báo hỏng. Mục TAIL vẫn đọc (đầu ra kiểu cũ).
    ok_line = next((ln.strip() for ln in final.splitlines()[::-1] + tail.splitlines()[::-1] if OK_RE.search(ln)), None)
    if ok_line is None:
        return 1, f"log không có dòng 'final.mp4 N phút': {tail[-300:]}"
    qa = next((ln.strip() for ln in tail.splitlines()[::-1] if QA_NOTE_RE.search(ln)), "")
    return 0, ok_line + (f" | {qa}" if qa else "")


def run(topic: str, render: bool, host: str, runner=None) -> tuple[int, str]:
    runner = runner or subprocess.run   # tra lúc gọi để test patch được subprocess.run
    try:
        r = runner(["ssh", host, remote_command(topic, render)], capture_output=True, text=True, encoding="utf-8",
                   errors="replace", stdin=subprocess.DEVNULL)   # ssh không chờ stdin (treo 4 giờ ngày 22/12)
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

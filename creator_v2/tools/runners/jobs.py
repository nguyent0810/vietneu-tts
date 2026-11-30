"""Trạng thái và chạy lại các job runner (run_seq / run_after / run_agy) trong <logdir>\\job_<name>.log.

    python tools/runners/jobs.py status [--json] [--hours 24] [--all]
    python tools/runners/jobs.py resume [--dry-run] [--name JOB ...]
    python tools/runners/jobs.py launch --name JOB (--steps "a;b" [--waitlog LOG] | --brief FILE [--model M])
    python tools/runners/jobs.py install-logon-task [--dry-run]

status: một dòng mỗi job (RUNNING / WAITING / DONE / FAIL / DEAD), bước hiện tại, lỗi cuối. Đọc một
lệnh này thay cho tail từng log: đỡ token cho người điều phối (30/11/2026).

resume: job DEAD = log chưa có DONE/FAIL mà tiến trình runner đã mất (máy khởi động lại 30/11 07:38 giết
cả chuỗi). Mặc định chỉ chạy lại job bắt đầu TRƯỚC lần khởi động máy gần nhất; `--name` ép chạy lại job
chỉ định. run_seq làm tiếp từ bước chưa có `exit 0`; run_after chờ lại; agy chạy lại cả brief.

launch: mở job ẩn (conhost --headless), không bật cửa sổ (chủ kênh 30/11: "chạy ẩn").
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKDIR = HERE.parents[1]
END_RE = re.compile(r"^(DONE|FAIL)\b")


def logdir_default() -> Path:
    return Path(os.environ.get("TEMP") or os.environ.get("TMP") or "/tmp") / "lead"


def read_lines(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []
    return [ln.rstrip("\r") for ln in text.split("\n")]


def _meta(lines, key):
    for ln in lines:
        if ln.startswith(key + " "):
            return ln[len(key) + 1:].strip()
    return None


def _time(text):
    try:
        return datetime.fromisoformat(text.strip()[:19])
    except (ValueError, AttributeError):
        return None


def parse_log(path: Path) -> dict:
    """Đọc một job log thành dict: name, kind, steps, done (số bước exit 0), state thô, bước, lỗi."""
    lines = read_lines(path)
    name = path.stem[4:] if path.stem.startswith("job_") else path.stem
    info = {"name": name, "log": str(path), "kind": _meta(lines, "KIND"), "pid": None, "start": None,
            "end": None, "result": None, "step": None, "step_no": 0, "steps": None, "done": 0,
            "waitlog": _meta(lines, "WAITING"), "brief": _meta(lines, "BRIEF"), "model": _meta(lines, "MODEL"),
            "error": None}
    pid = _meta(lines, "PID")
    info["pid"] = int(pid) if pid and pid.isdigit() else None
    steps = _meta(lines, "STEPS")
    if steps is not None:
        info["steps"] = [s.strip() for s in steps.split(";") if s.strip()]
    for ln in lines:
        if ln.startswith("START "):
            info["start"] = _time(ln[6:])
        elif ln.startswith("== "):
            info["step"] = re.sub(r"\s+\d{4}-\d\d-\d\dT[\d:]+$", "", ln[3:]).strip()
            info["step_no"] += 1
        elif ln.startswith("exit 0"):
            info["done"] += 1
        m = END_RE.match(ln)
        if m:
            info["result"] = m.group(1)
            info["end"] = _time(ln[5:])
    if info["kind"] is None:
        info["kind"] = "agy" if (info["step"] or "").startswith("agy ") else "seq"
    if info["result"] == "FAIL":
        body = [ln for ln in lines if ln.strip() and not END_RE.match(ln) and not ln.startswith(("exit ", "== "))
                and not ln.startswith(("START ", "STEPS ", "PID ", "KIND ", "WAITING ", "BRIEF ", "MODEL "))]
        info["error"] = body[-1].strip()[:200] if body else None
    return info


def pid_alive(pid: int | None) -> bool:
    if not pid:
        return False
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    code = ctypes.c_ulong()
    ok = k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return bool(ok) and code.value == 259  # STILL_ACTIVE


def boot_time() -> datetime | None:
    if os.name != "nt":
        return None
    import ctypes
    ms = ctypes.windll.kernel32.GetTickCount64()
    return datetime.fromtimestamp(time.time() - ms / 1000)


def classify(info: dict, alive: bool, boot: datetime | None) -> str:
    """RUNNING / WAITING / DONE / FAIL / DEAD. Log cũ không có PID: còn sống nếu khởi động sau lần boot."""
    if info["result"]:
        return info["result"]
    if info["pid"] is not None:
        if alive:
            return "WAITING" if info["waitlog"] and not info["start"] else "RUNNING"
        return "DEAD"
    started = info["start"]
    if boot and started and started < boot:
        return "DEAD"
    return "WAITING" if info["waitlog"] and not started else "RUNNING"


def collect(logdir: Path, hours: float, show_all: bool) -> list[dict]:
    boot = boot_time()
    cutoff = time.time() - hours * 3600
    out = []
    for path in sorted(logdir.glob("job_*.log"), key=lambda p: p.stat().st_mtime):
        mtime = path.stat().st_mtime
        info = parse_log(path)
        info["state"] = classify(info, pid_alive(info["pid"]), boot)
        info["mtime"] = datetime.fromtimestamp(mtime)
        if show_all or mtime >= cutoff or info["state"] in ("RUNNING", "WAITING"):
            out.append(info)
    return out


def remaining_steps(info: dict) -> list[str] | None:
    """Bước run_seq còn phải chạy: bỏ các bước đã có `exit 0`. None khi log không ghi STEPS."""
    if info["steps"] is None:
        return None
    return info["steps"][info["done"]:]


def fmt_row(info: dict) -> str:
    st = info["state"]
    when = info["mtime"].strftime("%H:%M")
    if st in ("RUNNING", "DEAD"):
        total = len(info["steps"]) if info["steps"] else "?"
        detail = f"[{info['step_no']}/{total}] {info['step'] or ''}"
    elif st == "WAITING":
        detail = f"chờ {Path(info['waitlog']).name if info['waitlog'] else '?'}"
    elif st == "FAIL":
        detail = f"{info['step'] or ''} :: {info['error'] or ''}"
    else:
        detail = ""
    return f"{st:<7} {when} {info['name']:<18} {detail}"[:240]


def _ps(script: str, *args: str) -> list[str]:
    return ["conhost.exe", "--headless", "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(HERE / script), *args]


def launch_cmd(name, steps=None, waitlog=None, brief=None, model=None, logdir=None):
    extra = ["-logdir", str(logdir)] if logdir else []
    if brief:
        return _ps("run_agy.ps1", "-name", name, "-brief", brief, *(["-model", model] if model else []), *extra)
    if waitlog:
        return _ps("run_after.ps1", "-waitlog", waitlog, "-name", name, "-stepstr", steps, *extra)
    return _ps("run_seq.ps1", "-name", name, "-stepstr", steps, *extra)


def _psq(text) -> str:
    return "'" + str(text).replace("'", "''") + "'"


def spawn(cmd: list[str]) -> int:
    """Mở job qua Win32_Process.Create: tiến trình không thuộc cây của người gọi nên sống sót khi phiên
    Claude/terminal đóng. Popen thẳng `conhost --headless` (DETACHED_PROCESS) thoát ngay mà không chạy
    gì (30/11/2026), cách này mới chạy được."""
    if os.name != "nt":
        return subprocess.Popen(cmd, cwd=str(WORKDIR), start_new_session=True, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).pid
    ps = (f"$r = Invoke-CimMethod Win32_Process -MethodName Create -Arguments "
          f"@{{CommandLine={_psq(subprocess.list2cmdline(cmd))}; CurrentDirectory={_psq(WORKDIR)}}}; "
          f"'{{0}} {{1}}' -f $r.ReturnValue, $r.ProcessId")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                         timeout=60).stdout.split()
    if len(out) < 2 or out[0] != "0":
        raise SystemExit(f"jobs.py: Win32_Process.Create lỗi ({' '.join(out) or 'không có kết quả'})")
    return int(out[1])


def resume_plan(info: dict) -> list[str] | None:
    """Lệnh chạy lại một job DEAD, hoặc None khi log không đủ thông tin."""
    if info["kind"] == "agy" and info["brief"]:
        return launch_cmd(info["name"], brief=info["brief"], model=info["model"])
    rest = remaining_steps(info)
    if not rest:
        return None
    if info["kind"] == "after" and info["waitlog"] and not info["start"]:
        return launch_cmd(info["name"], steps=";".join(rest), waitlog=info["waitlog"])
    return launch_cmd(info["name"], steps=";".join(rest))


def cmd_status(a) -> int:
    jobs = collect(Path(a.logdir), a.hours, a.all)
    if a.json:
        keep = ("name", "state", "step", "step_no", "error", "waitlog")
        print(json.dumps([{k: j[k] for k in keep} | {"steps": len(j["steps"]) if j["steps"] else None,
                                                    "at": j["mtime"].strftime("%H:%M")} for j in jobs],
                         ensure_ascii=False))
    else:
        for j in jobs:
            print(fmt_row(j))
    return 0


def cmd_resume(a) -> int:
    boot = boot_time()
    jobs = collect(Path(a.logdir), a.hours, True)
    picked = []
    for j in jobs:
        if a.name:
            if j["name"] in a.name and j["state"] in ("DEAD", "FAIL"):
                picked.append(j)
        elif j["state"] == "DEAD" and (boot is None or (j["start"] or j["mtime"]) < boot):
            picked.append(j)
    if not picked:
        print("không có job nào cần chạy lại")
        return 0
    for j in picked:
        cmd = resume_plan(j)
        if cmd is None:
            print(f"{j['name']}: log không ghi STEPS/BRIEF, phải chạy lại bằng tay")
            continue
        print(f"{j['name']}: chạy lại ({j['state']}) -> {' '.join(cmd[7:])[:200]}")
        if not a.dry_run:
            log = Path(j["log"])
            log.replace(log.with_name(log.name + f".prev-{datetime.now():%m%d%H%M}"))
            spawn(cmd)
    return 0


def cmd_launch(a) -> int:
    if not a.brief and not a.steps:
        raise SystemExit("launch: cần --steps hoặc --brief")
    cmd = launch_cmd(a.name, steps=a.steps, waitlog=a.waitlog, brief=a.brief, model=a.model)
    print(f"launched {a.name} pid={spawn(cmd)}")
    return 0


def cmd_install(a) -> int:
    py = Path(sys.executable)
    tr = f'conhost.exe --headless "{py}" "{HERE / "jobs.py"}" resume'
    cmd = ["schtasks", "/Create", "/F", "/SC", "ONLOGON", "/TN", "creator_v2 resume jobs", "/TR", tr]
    print(" ".join(cmd))
    if not a.dry_run:
        return subprocess.call(cmd)
    return 0


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--logdir", default=str(logdir_default()))
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status")
    s.add_argument("--json", action="store_true")
    s.add_argument("--hours", type=float, default=24)
    s.add_argument("--all", action="store_true")
    s.set_defaults(func=cmd_status)
    r = sub.add_parser("resume")
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--name", action="append")
    r.add_argument("--hours", type=float, default=48)
    r.set_defaults(func=cmd_resume)
    la = sub.add_parser("launch")
    la.add_argument("--name", required=True)
    la.add_argument("--steps")
    la.add_argument("--waitlog")
    la.add_argument("--brief")
    la.add_argument("--model")
    la.set_defaults(func=cmd_launch)
    i = sub.add_parser("install-logon-task")
    i.add_argument("--dry-run", action="store_true")
    i.set_defaults(func=cmd_install)
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())

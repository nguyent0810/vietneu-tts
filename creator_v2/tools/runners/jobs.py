"""Trạng thái và chạy lại các job runner (run_seq / run_after / run_agy) trong <logdir>\\job_<name>.log.

    python tools/runners/jobs.py status [--json] [--hours 24] [--all]
    python tools/runners/jobs.py resume [--dry-run] [--name JOB ...]
    python tools/runners/jobs.py launch --name JOB (--steps "a;b" [--waitlog LOG] | --brief FILE [--model M])
    python tools/runners/jobs.py install-logon-task [--dry-run]
    python tools/runners/jobs.py watch [--stall-min 45] [--hours 48] [--no-notify]
    python tools/runners/jobs.py install-watch-task [--dry-run] [--every 10] [--stall-min 45]
    python tools/runners/jobs.py stop <tên job>
    python tools/runners/jobs.py ready [--clear]

Step modifiers in --steps (prefix of a step): `retry<N>:` reruns a failing step up to N more times (wait
60/120/240 s), `?` makes it soft (failure is logged SOFTFAIL, the chain goes on). Combine: `retry2:? a b`.
Full output of step i is in <logdir>\\job_<name>.<i>.out (status prints the failing one).

watch: scans the logs of the last 48 h for new FAIL, DEAD (runner gone, no DONE/FAIL) and STALLED (RUNNING
but no change to the log / current step output for --stall-min minutes). Alerts once per event (state file
<logdir>\\watch_state.json) to a toast, <logdir>\\ALERTS.txt and, if env JOBS_NTFY_TOPIC is set, ntfy.sh.

Thêm (22/12/2026): watch ghi cả sự kiện DONE vào <logdir>\\READY.txt (không toast, không ntfy), `ready` in file đó
(`--clear` dọn phần đã in). `stop <tên>` dừng đúng job có tên đó (cả cây tiến trình) và ghi dòng STOPPED vào log:
STOPPED là kết cục do Lead chủ động, không phải DEAD, không báo động. `--nodes host1,host2` (hoặc biến JOBS_NODES;
mặc định tắt) cho status/watch hỏi thêm log job trong <HOME>/lead của node bằng MỘT lệnh ssh mỗi node.
`launch` ghi mã commit lúc phóng vào job_<tên>.rev (run_seq.ps1 ghi đè log lúc START nên không ghi vào log được);
status in thêm "[mã lúc phóng chậm N commit]" ở CUỐI dòng của job RUNNING/WAITING khi mã đó chậm hơn origin/main (ref có sẵn,
không fetch). Đó là mã lúc PHÓNG: mỗi bước là một tiến trình python mới, nên bước bắt đầu sau khi checkout được ff sẽ chạy mã mới.
`stop` chỉ dừng khi tiến trình mang PID trong log đúng là runner của job đó (dòng lệnh có run_*.ps1 và `-name <tên>`), và dừng
runner TRƯỚC tiến trình con: dừng con trước thì runner kịp ghi FAIL và job đang -waitlog chờ nó sẽ chạy bước kế.

status: một dòng mỗi job (RUNNING / WAITING / DONE / FAIL / DEAD / STOPPED), bước hiện tại, lỗi cuối. Đọc một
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
END_RE = re.compile(r"^(DONE|FAIL|STOPPED)\b")
NODE_SSH_TIMEOUT = 15   # giây cho MỘT lần hỏi node; quá hạn thì bỏ qua node đó
_MOD_RE = re.compile(r"^(?:\?\s*|retry(\d+):\s*)")


def parse_step(raw: str) -> tuple[bool, int, str]:
    """Split a step string into (soft, retries, command). Mirrors the loop in run_seq.ps1:
    `?` and `retry<N>:` prefixes in any order; no prefix = (False, 0, raw)."""
    soft, retries, cmd = False, 0, raw.strip()
    while True:
        m = _MOD_RE.match(cmd)
        if not m or not m.group(0):
            return soft, retries, cmd
        if m.group(1) is None:
            soft = True
        else:
            retries = int(m.group(1))
        cmd = cmd[m.end():]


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
    name = path.stem[4:] if path.stem.startswith("job_") else path.stem
    return parse_lines(read_lines(path), name, str(path))


def parse_lines(lines: list[str], name: str, log: str) -> dict:
    """Phần phân tích của parse_log, dùng chung cho log cục bộ và log đọc từ node."""
    info = {"name": name, "log": log, "kind": _meta(lines, "KIND"), "pid": None, "start": None,
            "end": None, "result": None, "step": None, "step_no": 0, "steps": None, "done": 0,
            "waitlog": _meta(lines, "WAITING"), "brief": _meta(lines, "BRIEF"), "model": _meta(lines, "MODEL"),
            "error": None, "first": 1, "softfail": 0, "retrying": False}
    first = _meta(lines, "FIRST")
    if first and first.isdigit():
        info["first"] = int(first)
    pid = _meta(lines, "PID")
    info["pid"] = int(pid) if pid and pid.isdigit() else None
    steps = _meta(lines, "STEPS")
    if steps is not None:
        info["steps"] = [s.strip() for s in steps.split(";") if s.strip()]
    block_ok = False   # the current step block ended with `exit 0` or SOFTFAIL
    for ln in lines:
        if ln.startswith("START "):
            info["start"] = _time(ln[6:])
        elif ln.startswith("== "):
            info["done"] += block_ok
            block_ok = False
            info["step"] = re.sub(r"\s+\d{4}-\d\d-\d\dT[\d:]+$", "", ln[3:]).strip()
            info["step_no"] += 1
        elif ln.startswith("exit "):
            block_ok = ln.strip() == "exit 0"
            info["retrying"] = False
        elif ln.startswith("RETRY "):
            info["retrying"] = True
        elif ln.startswith("SOFTFAIL"):
            block_ok = True
            info["softfail"] += 1
        m = END_RE.match(ln)
        if m:
            info["result"] = m.group(1)
            info["end"] = _time(ln[len(m.group(1)):])
    info["done"] += block_ok
    if info["kind"] is None:
        info["kind"] = "agy" if (info["step"] or "").startswith("agy ") else "seq"
    if info["result"] == "FAIL":
        body = [ln for ln in lines if ln.strip() and not END_RE.match(ln) and not ln.startswith(("exit ", "== "))
                and not ln.startswith(("START ", "STEPS ", "PID ", "KIND ", "WAITING ", "BRIEF ", "MODEL ", "FIRST ",
                                                       "RETRY ", "SOFTFAIL"))]
        info["error"] = body[-1].strip()[:200] if body else None
    return info


def step_files(info: dict, logdir: Path | None = None) -> list[Path]:
    """Output files (stdout/stderr, every attempt) of the current step, newest first. Empty for agy/waiting/node."""
    if not info["step_no"] or info["kind"] == "agy" or info.get("node"):
        return []
    d = logdir or Path(info["log"]).parent
    idx = info["first"] + info["step_no"] - 1
    files = [f for f in d.glob(f"job_{info['name']}.{idx}*") if f.suffix in (".out", ".err")]
    return sorted(files, key=lambda f: f.stat().st_mtime, reverse=True)


def fail_out(info: dict) -> Path | None:
    """The .out file of the latest attempt of the step that failed (the .err sits next to it)."""
    outs = [f for f in step_files(info) if f.suffix == ".out"]
    return outs[0] if outs else None


def pid_alive(pid: int | None) -> bool:
    if not pid:
        return False
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except OSError:
            return False
        try:   # Linux: zombie (đã chết, cha chưa wait) không còn sống
            return Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace").rsplit(")", 1)[1].split()[0] != "Z"
        except (OSError, IndexError):
            return True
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
    """RUNNING / WAITING / DONE / FAIL / STOPPED / DEAD. Log cũ không có PID: còn sống nếu khởi động sau lần boot."""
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
    if st in ("RUNNING", "DEAD", "STOPPED"):
        total = len(info["steps"]) if info["steps"] else "?"
        detail = f"[{info['step_no']}/{total}] {info['step'] or ''}"
    elif st == "WAITING":
        detail = f"chờ {Path(info['waitlog']).name if info['waitlog'] else '?'}"
    elif st == "FAIL":
        out = fail_out(info)
        detail = f"{info['step'] or ''} :: {info['error'] or ''}" + (f"  -> {out}" if out else "")
    else:
        detail = f"({info['softfail']} softfail)" if info["softfail"] else ""
    if st == "RUNNING" and info["retrying"]:
        detail += "  (retrying)"
    row = f"{st:<7} {when} {info['name']:<18} {detail}"[:480]
    if st in ("RUNNING", "WAITING") and (info.get("behind") or 0) > 0:
        row += f"  [mã lúc phóng chậm {info['behind']} commit]"   # thêm ở CUỐI dòng: bên đọc cột cũ không bị lệch
    return row


def _ps(script: str, *args: str) -> list[str]:
    return ["conhost.exe", "--headless", "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(HERE / script), *args]


def resolve_waitlog(waitlog, logdir=None) -> str:
    """Tên trần (job_x.log / x) -> đường dẫn trong thư mục log. run_after.ps1 đọc theo thư mục làm việc,
    nên tên trần từng làm job sau chờ mãi (05/12)."""
    w = Path(str(waitlog))
    if w.is_absolute() or len(w.parts) > 1:
        return str(waitlog)   # giữ nguyên chuỗi gốc (Path() đổi / thành \ trên Windows)
    if not w.name.endswith(".log"):
        w = Path(f"job_{w.name}.log")
    return str(Path(logdir or logdir_default()) / w.name)


def launch_cmd(name, steps=None, waitlog=None, brief=None, model=None, logdir=None, first=1):
    extra = ["-logdir", str(logdir)] if logdir else []
    if first > 1:
        extra += ["-first", str(first)]
    if brief:
        return _ps("run_agy.ps1", "-name", name, "-brief", brief, *(["-model", model] if model else []), *extra)
    if waitlog:
        waitlog = resolve_waitlog(waitlog, logdir)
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
    first = info["first"] + info["done"]   # keep the earlier steps' .out files; modifiers stay in the step text
    if info["kind"] == "after" and info["waitlog"] and not info["start"]:
        return launch_cmd(info["name"], steps=";".join(rest), waitlog=info["waitlog"])
    return launch_cmd(info["name"], steps=";".join(rest), first=first)


def cmd_status(a) -> int:
    jobs = collect(Path(a.logdir), a.hours, a.all)
    cache: dict = {}
    for j in jobs:
        annotate_rev(j, cache)
    unreachable = []
    for host in nodes_of(a):
        got, why = fetch_node_jobs(host, a.hours)
        jobs += got
        if why:
            unreachable.append((host, why))
    if a.json:
        keep = ("name", "state", "step", "step_no", "error", "waitlog", "softfail")
        print(json.dumps([{k: j[k] for k in keep} | {"steps": len(j["steps"]) if j["steps"] else None,
                                                    "at": j["mtime"].strftime("%H:%M"),
                                                    "out": str(fail_out(j) or "") if j["state"] == "FAIL" else ""}
                          | {"rev": j.get("rev"), "behind": j.get("behind")}
                          for j in jobs],
                         ensure_ascii=False))
        for host, why in unreachable:
            print(f"không hỏi được node {host} ({why})", file=sys.stderr)
    else:
        for j in jobs:
            print(fmt_row(j))
        for host, why in unreachable:
            print(f"{'NODE':<7} --:-- {host:<18} không hỏi được node ({why})")
    return 0


def cmd_resume(a) -> int:
    boot = boot_time()
    jobs = collect(Path(a.logdir), a.hours, True)
    picked = []
    for j in jobs:
        if a.name:
            if j["name"] in a.name and j["state"] in ("DEAD", "FAIL", "STOPPED"):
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
            write_rev(log.parent, j["name"])
            spawn(cmd)
    return 0


def cmd_launch(a) -> int:
    if not a.brief and not a.steps:
        raise SystemExit("launch: cần --steps hoặc --brief")
    cmd = launch_cmd(a.name, steps=a.steps, waitlog=a.waitlog, brief=a.brief, model=a.model)
    write_rev(logdir_default(), a.name)   # cùng thư mục với log mà run_*.ps1 sẽ ghi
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


# ---------------------------------------------------------------- mã lúc phóng
def git_out(*args: str, cwd: Path | None = None, timeout: float = 10) -> str | None:
    """Chạy git chỉ đọc ở checkout này; None khi lỗi. Không bao giờ fetch."""
    try:
        r = subprocess.run(["git", *args], cwd=str(cwd or WORKDIR), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def rev_path(logdir: Path, name: str) -> Path:
    return Path(logdir) / f"job_{name}.rev"


def write_rev(logdir: Path, name: str) -> str | None:
    """Ghi mã commit lúc phóng cạnh log (dòng 1: sha, dòng 2: giờ). Lỗi thì bỏ qua, không chặn việc phóng job."""
    rev = git_out("rev-parse", "HEAD")
    if not rev:
        return None
    try:
        Path(logdir).mkdir(parents=True, exist_ok=True)
        rev_path(logdir, name).write_text(f"{rev}\n{datetime.now():%Y-%m-%dT%H:%M:%S}\n", encoding="utf-8")
    except OSError:
        return None
    return rev


def read_rev(info: dict) -> str | None:
    """Mã lúc phóng của job, hoặc None khi không có file .rev hoặc file thuộc lần phóng cũ hơn log."""
    if info.get("node"):
        return None
    lines = read_lines(Path(info["log"]).with_suffix(".rev"))
    if not lines or not re.fullmatch(r"[0-9a-f]{7,40}", lines[0].strip()):
        return None
    stamp = _time(lines[1]) if len(lines) > 1 else None
    if stamp and info["start"] and (info["start"] - stamp).total_seconds() < -5:
        return None   # log bắt đầu trước lần phóng ghi .rev: file .rev không thuộc job này
    return lines[0].strip()


def commits_behind(rev: str) -> int | None:
    """Số commit trên origin/main (ref đã có ở máy) mà `rev` chưa chứa."""
    out = git_out("rev-list", "--count", f"{rev}..origin/main")
    return int(out) if out and out.isdigit() else None


def annotate_rev(info: dict, cache: dict) -> None:
    info["rev"], info["behind"] = None, None
    if info["state"] not in ("RUNNING", "WAITING"):
        return
    rev = read_rev(info)
    if rev:
        if rev not in cache:
            cache[rev] = commits_behind(rev)
        info["rev"], info["behind"] = rev[:8], cache[rev]


# ---------------------------------------------------------------- dừng job
def _proc_run(cmd: list[str], timeout: float = 60):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              stdin=subprocess.DEVNULL, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None


def runner_probe(pid: int) -> dict | None:
    """{"cmdline": dòng lệnh của tiến trình pid, "children": [pid con trực tiếp]} hoặc None khi không đọc được.
    Con chỉ tính tiến trình sinh SAU cha (PID cha cũ bị cấp lại không kéo theo tiến trình lạ)."""
    pid = int(pid)
    if os.name == "nt":
        ps = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
              f"$p = Get-CimInstance Win32_Process -Filter 'ProcessId={pid}'; "
              "if ($p) { 'CMD ' + $p.CommandLine; $t = $p.CreationDate; "
              f"Get-CimInstance Win32_Process -Filter 'ParentProcessId={pid}' | "
              "Where-Object { $_.CreationDate -ge $t } | ForEach-Object { 'CHILD ' + $_.ProcessId } }")
        r = _proc_run(["powershell", "-NoProfile", "-Command", ps])
        if r is None or r.returncode != 0:
            return None
        lines = (r.stdout or "").splitlines()
        cmd = next((ln[4:].strip() for ln in lines if ln.startswith("CMD ")), "")
        kids = [int(ln[6:]) for ln in lines if ln.startswith("CHILD ") and ln[6:].strip().isdigit()]
    else:
        r = _proc_run(["ps", "-p", str(pid), "-o", "args="], 30)
        if r is None or r.returncode != 0:
            return None
        cmd = (r.stdout or "").strip()
        k = _proc_run(["pgrep", "-P", str(pid)], 30)
        kids = [int(x) for x in (k.stdout or "").split() if x.isdigit()] if k is not None else []
    return {"cmdline": cmd, "children": kids} if cmd else None


def is_runner_of(cmdline: str | None, name: str) -> bool:
    """Dòng lệnh là runner (run_seq / run_after / run_agy .ps1) của ĐÚNG job `name`: có `-name <name>` nguyên từ."""
    if not cmdline or not re.search(r"run_(?:seq|after|agy)\.ps1", cmdline, re.I):
        return False
    return re.search(r"(?:^|\s)-name\s+[\"']?" + re.escape(name) + r"[\"']?(?=\s|$)", cmdline, re.I) is not None


def _taskkill(pid: int, tree: bool) -> bool:
    r = _proc_run(["taskkill", "/PID", str(pid), *(["/T"] if tree else []), "/F"], 30)
    return r is not None and r.returncode == 0


def _kill_tree_nt(pid: int, children: list[int] | None, me: tuple = ()) -> bool:
    if children is None:   # không biết con: dừng cả cây một lượt
        return _taskkill(pid, tree=True)
    if not _taskkill(pid, tree=False):
        return False
    for c in children:
        if c != pid and c not in me:
            _taskkill(c, tree=True)   # con có thể đã tự thoát: không tính là lỗi
    return True


def kill_tree(pid: int, children: list[int] | None = None) -> bool:
    """Dừng runner `pid` rồi cây con của nó. True khi runner đã nhận lệnh dừng.
    Windows, biết `children`: dừng RUNNER TRƯỚC, sau đó từng con kèm cả cây của con. Dừng con trước thì runner kịp
    ghi `exit 1` và FAIL vào log, và job đang chờ log này (run_after.ps1) sẽ chạy bước kế như sau một FAIL thật."""
    me = (os.getpid(), os.getppid())
    if pid in me:
        return False
    if os.name == "nt":
        return _kill_tree_nt(pid, children, me)
    import signal
    try:
        group = os.getpgid(pid) == pid   # launch mở job bằng start_new_session: cả nhóm là cây của nó
        (os.killpg if group else os.kill)(pid, signal.SIGTERM)
        for _ in range(30):
            if not pid_alive(pid):
                break
            time.sleep(0.1)
        else:
            (os.killpg if group else os.kill)(pid, signal.SIGKILL)
    except OSError:
        return False
    for c in children or []:
        if c != pid and c not in me:
            try:
                os.kill(c, signal.SIGTERM)
            except OSError:
                pass
    return True


def waiting_on(logdir: Path, fname: str) -> list[str]:
    """Tên các job chưa bắt đầu đang chờ log `fname` (run_after.ps1 -waitlog)."""
    out = []
    for path in sorted(Path(logdir).glob("job_*.log")):
        if path.name == fname:
            continue
        o = parse_log(path)
        if (o["waitlog"] and not o["result"] and not o["start"]
                and Path(o["waitlog"].replace("\\", "/")).name == fname and pid_alive(o["pid"])):
            out.append(o["name"])
    return out


def cmd_stop(a, kill=None, probe=None) -> int:
    """Dừng ĐÚNG job có tên a.name (khớp tên chính xác, không mẫu) rồi ghi STOPPED vào log của nó.
    Trước khi dừng: tiến trình mang PID trong log phải đúng là runner của job này (dòng lệnh có run_*.ps1 và
    `-name <tên>`); không xác minh được thì KHÔNG dừng gì (PID của runner đã chết có thể đã thuộc tiến trình khác)."""
    name = a.name
    if not re.fullmatch(r"[\w.\-]+", name):
        print(f"stop: tên job không hợp lệ: {name!r}", file=sys.stderr)
        return 2
    path = Path(a.logdir) / f"job_{name}.log"
    if not path.is_file():
        print(f"stop: không có job tên {name} trong {a.logdir}", file=sys.stderr)
        return 1
    info = parse_log(path)
    state = classify(info, pid_alive(info["pid"]), boot_time())
    if state not in ("RUNNING", "WAITING"):
        print(f"stop: job {name} đang {state}, không có gì để dừng")
        return 1
    if info["pid"] is None:
        print(f"stop: log của {name} không ghi PID, không dừng được an toàn; dừng bằng tay theo đúng PID", file=sys.stderr)
        return 1
    who = (probe or runner_probe)(info["pid"])
    if not is_runner_of((who or {}).get("cmdline"), name):
        print(f"stop: không xác minh được tiến trình {info['pid']} là runner của job {name} (không đọc được dòng lệnh, hoặc "
              f"PID này nay thuộc tiến trình khác). KHÔNG dừng gì; xem `jobs.py status` rồi kiểm tiến trình bằng tay",
              file=sys.stderr)
        return 1
    ok = kill(info["pid"]) if kill else kill_tree(info["pid"], (who or {}).get("children"))
    if not ok:
        print(f"stop: không dừng được tiến trình {info['pid']} của {name}", file=sys.stderr)
        return 1
    for _ in range(50):   # chờ runner chết hẳn rồi mới ghi dòng kết cục
        if not pid_alive(info["pid"]):
            break
        time.sleep(0.1)
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"STOPPED {datetime.now():%Y-%m-%dT%H:%M:%S} dừng bằng jobs.py stop\n")
    print(f"stopped {name} pid={info['pid']}")
    held = waiting_on(Path(a.logdir), path.name)
    if held:
        print(f"lưu ý: job đang chờ sau {name} VẪN CHỜ (STOPPED không kích bước kế): {', '.join(held)}. "
              f"Chạy tiếp: jobs.py resume --name {name}; bỏ hẳn: jobs.py stop <tên job chờ>")
    return 0


# ---------------------------------------------------------------- job trên node
# Mỗi node: MỘT lệnh ssh đọc mọi <HOME>/lead/job_*.log mới (cùng dạng log của run_seq.ps1) kèm cờ tiến trình còn sống.
NODE_SCRIPT = (
    "d=$HOME/lead; for f in $(find $d -maxdepth 1 -name 'job_*.log' -mmin -{mins} 2>/dev/null); do "
    "echo \"@@@ LOG $(basename $f) $(stat -c %Y $f)\"; cat $f; "
    "p=$(sed -n 's/^PID //p' $f | head -n 1); "
    "if [ -n \"$p\" ] && kill -0 $p 2>/dev/null; then echo '@@@ ALIVE 1'; else echo '@@@ ALIVE 0'; fi; done; echo '@@@ END'"
)


def nodes_of(a) -> list[str]:
    """Node cần hỏi: --nodes, rồi biến JOBS_NODES; mặc định rỗng (tắt). Bỏ tên có dạng cờ ssh."""
    raw = getattr(a, "nodes", None)
    if raw is None:
        raw = os.environ.get("JOBS_NODES", "")
    return [h for h in (x.strip() for x in raw.split(",")) if re.fullmatch(r"[A-Za-z0-9_.@][A-Za-z0-9_.@:\-]*", h)]


def parse_node_output(host: str, out: str) -> list[dict] | None:
    """Đầu ra của NODE_SCRIPT thành danh sách info (có state). None khi đầu ra cụt (không có @@@ END)."""
    lines = out.replace("\r", "").split("\n")
    if "@@@ END" not in lines:
        return None
    jobs, cur = [], None
    for ln in lines:
        if ln.startswith("@@@ LOG "):
            parts = ln.split()
            cur = {"file": parts[2] if len(parts) > 2 else "", "mtime": parts[3] if len(parts) > 3 else "0", "lines": []}
        elif ln.startswith("@@@ ALIVE ") and cur is not None:
            base = cur["file"]
            name = base[4:-4] if base.startswith("job_") and base.endswith(".log") else base
            info = parse_lines(cur["lines"], f"{host}:{name}", f"node:{host}/{base}")
            info["node"] = host
            info["state"] = classify(info, ln.strip().endswith("1"), None)
            try:
                info["mtime"] = datetime.fromtimestamp(int(cur["mtime"]))
            except (ValueError, OSError):
                info["mtime"] = datetime.now()
            jobs.append(info)
            cur = None
        elif cur is not None:
            cur["lines"].append(ln)
    return jobs


def fetch_node_jobs(host: str, hours: float = 48, runner=None) -> tuple[list[dict], str | None]:
    """(job trên node, None) hoặc ([], lý do ngắn) khi không hỏi được. Không văng lỗi, không treo quá NODE_SSH_TIMEOUT."""
    runner = runner or subprocess.run
    script = NODE_SCRIPT.replace("{mins}", str(max(1, int(hours * 60))))
    try:
        r = runner(["ssh", "-n", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", host, script],
                   capture_output=True, text=True, encoding="utf-8", errors="replace",
                   stdin=subprocess.DEVNULL, timeout=NODE_SSH_TIMEOUT)
    except subprocess.TimeoutExpired:
        return [], "ssh quá hạn"
    except (OSError, subprocess.SubprocessError):
        return [], "không chạy được ssh"
    if r.returncode != 0:
        return [], f"ssh lỗi mã {r.returncode}"
    got = parse_node_output(host, r.stdout or "")
    if got is None:
        return [], "đầu ra cụt"
    return got, None


# ---------------------------------------------------------------- watch
def _activity(info: dict) -> float:
    """Latest change (epoch) to the job log or any output file of its current step."""
    times = [Path(info["log"]).stat().st_mtime]
    times += [f.stat().st_mtime for f in step_files(info)]
    return max(times)


def watch_events(logdir: Path, hours: float = 48, stall_min: float = 45, now: float | None = None,
                 alive=pid_alive) -> list[dict]:
    """Current problem events: {key, kind FAIL|DEAD|STALLED, name, text}. `key` is stable for one
    occurrence (so it can be deduped) and changes when the job is restarted or reaches a new step."""
    now = time.time() if now is None else now
    out = []
    boot = boot_time()
    for path in sorted(logdir.glob("job_*.log")):
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if mtime < now - hours * 3600:
            continue
        info = parse_log(path)
        state = classify(info, alive(info["pid"]), boot)
        stamp = (info["start"] or datetime.fromtimestamp(mtime)).strftime("%m%dT%H%M%S")
        if state == "FAIL":
            o = fail_out(info)
            text = f"{info['step'] or '?'} :: {info['error'] or ''}" + (f" -> {o}" if o else "")
            out.append({"key": f"FAIL|{info['name']}|{stamp}", "kind": "FAIL", "name": info["name"], "text": text})
        elif state == "DEAD":
            out.append({"key": f"DEAD|{info['name']}|{stamp}", "kind": "DEAD", "name": info["name"],
                        "text": f"runner gone at step {info['step_no']}/{len(info['steps'] or [])}: {info['step'] or ''}"})
        elif state == "RUNNING" and (now - _activity(info)) > stall_min * 60:
            idle = int((now - _activity(info)) / 60)
            out.append({"key": f"STALLED|{info['name']}|{stamp}|{info['step_no']}", "kind": "STALLED",
                        "name": info["name"], "text": f"no output for {idle} min at step {info['step_no']}: {info['step'] or ''}"})
    return out


def done_events(logdir: Path, hours: float = 48, now: float | None = None, extra: list[dict] | None = None) -> list[dict]:
    """Job vừa xong: {key, kind DONE, name, text}. Cùng cách đặt `key` như watch_events nên dùng chung watch_new.
    `text` ghi giờ xong và, nếu biết, job đang chờ chính log này (bước kế do Lead phóng chờ sẵn bằng -waitlog).
    `extra`: info job trên node (đã có state)."""
    now = time.time() if now is None else now
    infos = []
    for path in sorted(logdir.glob("job_*.log")):
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if mtime >= now - hours * 3600:
            infos.append((path.name, mtime, parse_log(path)))
    infos += [(Path(i["log"]).name, i["mtime"].timestamp(), i) for i in extra or [] if i.get("state") == "DONE"]
    out = []
    for fname, mtime, info in infos:
        if info["result"] != "DONE":
            continue
        nxt = sorted(o["name"] for _, _, o in infos
                     if o is not info and o["waitlog"] and not o["result"] and not o["start"]
                     and Path(o["waitlog"].replace("\\", "/")).name == fname)
        text = f"xong lúc {(info['end'] or datetime.fromtimestamp(mtime)).strftime('%H:%M')}"
        if info["softfail"]:
            text += f", {info['softfail']} softfail"
        text += "; bước kế đang chờ: " + ", ".join(nxt) if nxt else "; chưa có job chờ sau nó"
        stamp = (info["start"] or datetime.fromtimestamp(mtime)).strftime("%m%dT%H%M%S")
        out.append({"key": f"DONE|{info['name']}|{stamp}", "kind": "DONE", "name": info["name"], "text": text})
    return out


def node_events(infos: list[dict]) -> list[dict]:
    """FAIL và DEAD của job trên node (không có STALLED: không đọc được mtime file ra của node)."""
    out = []
    for info in infos:
        st = info.get("state")
        if st not in ("FAIL", "DEAD"):
            continue
        stamp = (info["start"] or info["mtime"]).strftime("%m%dT%H%M%S")
        text = (f"{info['step'] or '?'} :: {info['error'] or ''}" if st == "FAIL"
                else f"runner gone at step {info['step_no']}/{len(info['steps'] or [])}: {info['step'] or ''}")
        out.append({"key": f"{st}|{info['name']}|{stamp}", "kind": st, "name": info["name"], "text": text})
    return out


def watch_new(logdir: Path, events: list[dict], keep_days: float = 7) -> list[dict]:
    """Drop events already alerted (state file in the logdir), record the new ones, forget old keys."""
    sf = logdir / "watch_state.json"
    try:
        seen = json.loads(sf.read_text(encoding="utf-8"))
        if not isinstance(seen, dict):
            seen = {}
    except (OSError, ValueError):
        seen = {}
    now = time.time()
    seen = {k: v for k, v in seen.items() if now - v < keep_days * 86400}
    new = [e for e in events if e["key"] not in seen]
    for e in new:
        seen[e["key"]] = now
    if new or seen:
        logdir.mkdir(parents=True, exist_ok=True)
        sf.write_text(json.dumps(seen), encoding="utf-8")
    return new


def notify_toast(title: str, body: str) -> bool:
    """Best-effort Windows toast with the stock .NET/WinRT APIs (no module needed); falls back to a tray
    balloon, then `msg`. Text goes through env vars so quoting cannot break the script."""
    if os.name != "nt":
        return False
    ps = r"""
$ErrorActionPreference = 'Stop'
$t = $env:JOBS_ALERT_TITLE; $b = $env:JOBS_ALERT_BODY
try {
  [void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
  [void][Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime]
  $x = New-Object Windows.Data.Xml.Dom.XmlDocument
  $x.LoadXml('<toast><visual><binding template="ToastGeneric"><text></text><text></text></binding></visual></toast>')
  $n = $x.GetElementsByTagName('text'); $n.Item(0).InnerText = $t; $n.Item(1).InnerText = $b
  $id = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
  [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show([Windows.UI.Notifications.ToastNotification]::new($x))
} catch {
  try {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    $i = New-Object System.Windows.Forms.NotifyIcon
    $i.Icon = [System.Drawing.SystemIcons]::Warning; $i.Visible = $true
    $i.ShowBalloonTip(15000, $t, $b, 'Warning'); Start-Sleep -Seconds 8; $i.Dispose()
  } catch { & msg.exe $env:USERNAME /TIME:60 "$t`n$b"; if ($LASTEXITCODE -ne 0) { exit 1 } }
}
"""
    env = {**os.environ, "JOBS_ALERT_TITLE": title[:120], "JOBS_ALERT_BODY": body[:900]}
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], env=env,
                           capture_output=True, timeout=60)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def notify_ntfy(title: str, body: str) -> bool:
    """Push through ntfy.sh when env JOBS_NTFY_TOPIC is set. The topic is never printed or logged."""
    topic = os.environ.get("JOBS_NTFY_TOPIC", "").strip()
    if not topic:
        return False
    import urllib.parse
    import urllib.request
    try:
        req = urllib.request.Request("https://ntfy.sh/" + urllib.parse.quote(topic, safe=""),
                                     data=body.encode("utf-8"), method="POST",
                                     headers={"Title": title.encode("ascii", "replace").decode(), "Priority": "high"})
        urllib.request.urlopen(req, timeout=15).close()
        return True
    except Exception:
        return False


def write_alerts(logdir: Path, new: list[dict]) -> None:
    logdir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    with open(logdir / "ALERTS.txt", "a", encoding="utf-8") as f:
        for e in new:
            f.write(f"{stamp} {e['kind']} {e['name']}: {e['text']}\n")


def write_ready(logdir: Path, new: list[dict]) -> None:
    logdir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    with open(logdir / "READY.txt", "a", encoding="utf-8") as f:
        for e in new:
            f.write(f"{stamp} DONE {e['name']}: {e['text']}\n")


def cmd_ready(a) -> int:
    """In READY.txt (job vừa xong). --clear: bỏ đúng phần đã in, dòng mới ghi chen vào giữa chừng vẫn còn."""
    path = Path(a.logdir) / "READY.txt"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        text = ""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        print("không có job mới xong")
        return 0
    for ln in lines:
        print(ln)
    if a.clear:
        try:
            now = path.read_text(encoding="utf-8")
            rest = now[len(text):] if now.startswith(text) else now
            if rest.strip():
                path.write_text(rest, encoding="utf-8")
            else:
                path.unlink()
        except OSError:
            pass
    return 0


def cmd_watch(a, notifiers=None) -> int:
    logdir = Path(a.logdir)
    if not logdir.is_dir():
        return 0
    node_infos = []
    for host in nodes_of(a):
        got, why = fetch_node_jobs(host, a.hours)
        node_infos += got
        if why:
            print(f"không hỏi được node {host} ({why})")   # chỉ in, không thành báo động (tránh nhiễu)
    new = watch_new(logdir, watch_events(logdir, a.hours, a.stall_min) + node_events(node_infos))
    ready = watch_new(logdir, done_events(logdir, a.hours, extra=node_infos))
    if ready:
        write_ready(logdir, ready)   # READY.txt chỉ báo, không toast, không ntfy
        for e in ready:
            print(f"DONE {e['name']}: {e['text']}")
    if not new:
        return 0
    write_alerts(logdir, new)
    for e in new:
        print(f"{e['kind']} {e['name']}: {e['text']}")
    if not a.no_notify:
        title = f"creator_v2 jobs: {len(new)} alert(s)"
        body = "\n".join(f"{e['kind']} {e['name']}" for e in new[:6]) + (f"\n+{len(new) - 6} more" if len(new) > 6 else "")
        for fn in (notifiers or (notify_toast, notify_ntfy)):
            fn(title, body + "\nsee ALERTS.txt")
    return 0


def cmd_install_watch(a) -> int:
    py = Path(sys.executable)
    logdir = f' --logdir "{a.logdir}"' if Path(a.logdir) != logdir_default() else ""
    tr = f'conhost.exe --headless "{py}" "{HERE / "jobs.py"}"{logdir} watch --stall-min {a.stall_min:g}'
    cmd = ["schtasks", "/Create", "/F", "/SC", "MINUTE", "/MO", str(a.every), "/TN", "creator_v2 watch jobs", "/TR", tr]
    print(" ".join(f'"{c}"' if " " in c else c for c in cmd))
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
    s.add_argument("--nodes", default=None, help="node hỏi thêm, cách nhau dấu phẩy (mặc định: biến JOBS_NODES, rỗng = tắt)")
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
    w = sub.add_parser("watch")
    w.add_argument("--stall-min", type=float, default=45)
    w.add_argument("--hours", type=float, default=48)
    w.add_argument("--no-notify", action="store_true")
    w.add_argument("--nodes", default=None, help="node hỏi thêm, cách nhau dấu phẩy (mặc định: biến JOBS_NODES, rỗng = tắt)")
    w.set_defaults(func=cmd_watch)
    st = sub.add_parser("stop", help="dừng đúng job có tên này, ghi STOPPED")
    st.add_argument("name")
    st.set_defaults(func=cmd_stop)
    rd = sub.add_parser("ready", help="in READY.txt (job vừa xong)")
    rd.add_argument("--clear", action="store_true", help="dọn phần đã in")
    rd.set_defaults(func=cmd_ready)
    iw = sub.add_parser("install-watch-task")
    iw.add_argument("--dry-run", action="store_true")
    iw.add_argument("--every", type=int, default=10, help="minutes between scans")
    iw.add_argument("--stall-min", type=float, default=45)
    iw.set_defaults(func=cmd_install_watch)
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())

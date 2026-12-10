"""Hàng đợi việc nặng CHẠY TRÊN MÁY PHỤ (chỉ thư viện chuẩn). node.py đẩy file này lên ~/nodeq/runner.py.

    python3 runner.py submit            # đọc json một job từ stdin, ghi vào queue/
    python3 runner.py run               # vòng chạy: giữ khoá flock, chạy lần lượt từng job
    python3 runner.py status            # in json: running, queue, done (5 gần nhất)
    python3 runner.py cancel <tên> <team> [--force]   # huỷ đúng tên VÀ đúng team (khác team: từ chối, trừ --force)
    python3 runner.py busy              # in json; thoát 0 nếu mint bận (job, hàng đợi hoặc render ngoài hàng), 1 nếu rảnh
    python3 runner.py log <tên> [n]     # n dòng cuối của log

Thư mục ~/nodeq (đổi bằng NODEQ_DIR): lock, queue/<tên>.json, running.json, done/<tên>.json, logs/<tên>.log.
Một job nặng tại một thời điểm (flock trên ~/nodeq/lock). Thứ tự: priority lớn trước, cùng mức thì vào trước ra trước.
Job chạy bằng `bash -c "<cmd>"` trong ~/vietneu-main (NODE_REPO), cả runner chạy dưới nice -n 10.
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")


def qdir() -> Path:
    return Path(os.environ.get("NODEQ_DIR") or Path.home() / "nodeq")


def repo_dir() -> Path:
    return Path(os.environ.get("NODE_REPO") or Path.home() / "vietneu-main")


def _dirs() -> dict[str, Path]:
    q = qdir()
    d = {"queue": q / "queue", "done": q / "done", "logs": q / "logs"}
    for p in d.values():
        p.mkdir(parents=True, exist_ok=True)
    return d


def _write_json(path: Path, obj: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def list_queue() -> list[dict]:
    jobs = []
    for p in _dirs()["queue"].glob("*.json"):
        try:
            jobs.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return order_jobs(jobs)


def order_jobs(jobs: list[dict]) -> list[dict]:
    """Priority lớn chạy trước; cùng priority thì submitted sớm hơn trước; cuối cùng theo tên cho ổn định."""
    return sorted(jobs, key=lambda j: (-int(j.get("priority", 0)), float(j.get("submitted", 0)), str(j.get("name", ""))))


def submit(job: dict) -> str:
    name = str(job.get("name", ""))
    if not NAME_RE.match(name):
        raise ValueError("tên job chỉ gồm chữ, số, . _ - (tối đa 80)")
    if not str(job.get("cmd", "")).strip():
        raise ValueError("thiếu cmd")
    d = _dirs()
    running = read_running()
    if (d["queue"] / f"{name}.json").exists() or (running and running.get("name") == name):
        raise ValueError(f"đã có job tên {name} (đang chờ hoặc đang chạy)")
    job = dict(job, priority=int(job.get("priority", 0)), submitted=job.get("submitted") or time.time())
    _write_json(d["queue"] / f"{name}.json", job)
    return name


def read_running() -> dict | None:
    p = qdir() / "running.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def cancel(name: str, team: str = "", kill=None, force: bool = False) -> str:
    """Chỉ khớp ĐÚNG tên (không tiền tố, không chứa). Chỉ huỷ job của CHÍNH team mình (force để vượt).
    Trả 'queued' | 'running' | 'denied' | 'none'."""
    real_kill = kill is None
    if not NAME_RE.match(name):
        return "none"
    qf = _dirs()["queue"] / f"{name}.json"
    if qf.exists():
        if _foreign_team(json.loads(qf.read_text(encoding="utf-8")), team, force):
            return "denied"
        qf.unlink()
        return "queued"
    run = read_running()
    if run and run.get("name") == name and run.get("pgid"):
        if _foreign_team(run, team, force):
            return "denied"
        (qdir() / f"cancel-{name}").write_text("1", encoding="utf-8")
        kill = kill or os.killpg
        try:
            kill(int(run["pgid"]), signal.SIGTERM)
        except ProcessLookupError:
            return "none"
        if real_kill:   # bash bỏ qua SIGTERM thì 8 giây sau giết cứng cả nhóm
            subprocess.Popen(["bash", "-c", f"sleep 8; kill -KILL -- -{int(run['pgid'])} 2>/dev/null"],
                             start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return "running"
    return "none"


def _foreign_team(job: dict, team: str, force: bool) -> bool:
    return bool(job.get("team")) and job.get("team") != team and not force


def status() -> dict:
    d = _dirs()
    done = []
    for p in d["done"].glob("*.json"):
        try:
            done.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    done.sort(key=lambda j: float(j.get("finished", 0)), reverse=True)
    run = read_running()
    waiting = None
    try:
        waiting = json.loads((qdir() / "waiting.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    if run:
        run = dict(run, elapsed_s=round(time.time() - float(run.get("started", time.time()))))
    return {"running": run, "queue": list_queue(), "done": done[:5], "waiting": waiting, "now": time.time()}


HEAVY_SCRIPTS = ("hf_batch_render.py", "hyperframes_bridge.py")
FOREIGN_RECHECK_S = 60


def classify_heavy(argv: list[str], etimes: int) -> bool:
    """Tiến trình nặng (render) theo argv đã tách. Bỏ qua chuỗi `bash -c "..."` (chỉ tính tiến trình thật)."""
    if not argv:
        return False
    base = [os.path.basename(a) for a in argv]
    if base[0].startswith("ffmpeg"):
        return etimes >= 120                       # ffmpeg chạy lâu; lệnh thăm dò ngắn thì bỏ qua
    if base[0] == "chrome-headless-shell":          # Chrome thật của chủ máy KHÔNG nằm trong danh sách này
        return True
    interp = base[0].startswith(("python", "uv"))
    if interp and any(b in HEAVY_SCRIPTS for b in base[1:3]):
        return True
    if interp and "build_long.py" in base[1:3] and any(a in ("render", "final") for a in argv[2:]):
        return True
    if any(b in ("hyperframes", "hyperframes.js", "cli.js") for b in base[:4]) and "render" in argv:
        return True
    return False


def foreign_procs(skip_pids: set[int] | None = None) -> list[dict]:
    """Tiến trình render KHÔNG thuộc job hàng đợi nào (tổ tiên của runner thì bỏ). KHÔNG BAO GIỜ giết."""
    import shlex
    r = subprocess.run(["ps", "-eo", "pid=,ppid=,etimes=,args="], capture_output=True, text=True)
    mine = {os.getpid(), os.getppid()} | (skip_pids or set())
    out = []
    for line in r.stdout.splitlines():
        parts = line.split(None, 3)
        if len(parts) < 4 or not parts[0].isdigit() or int(parts[0]) in mine:
            continue
        try:
            argv = shlex.split(parts[3])
        except ValueError:
            argv = parts[3].split()
        if classify_heavy(argv, int(parts[2]) if parts[2].isdigit() else 0):
            out.append({"pid": int(parts[0]), "cmd": parts[3][:160], "etimes": int(parts[2])})
    return out


def busy(foreign=foreign_procs) -> dict:
    st = status()
    run = st["running"]
    info = {"busy": False, "running": run, "queued": len(st["queue"]), "foreign": [], "eta_s": None}
    if run:
        info["busy"] = True
        est = run.get("eta_s")
        if not est:
            same = [j["duration_s"] for j in st["done"] if j.get("team") == run.get("team") and j.get("rc") == 0]
            est = sum(same) / len(same) if same else None
        info["eta_s"] = max(0, round(est - run["elapsed_s"])) if est else None
    elif st["queue"]:
        info["busy"] = True
    else:
        info["foreign"] = foreign()
        info["busy"] = bool(info["foreign"])
    return info


def run_loop(foreign=None, sleep=time.sleep) -> int:
    import fcntl  # chỉ có trên Linux/macOS
    q = qdir()
    q.mkdir(parents=True, exist_ok=True)
    lock = open(q / "lock", "w")
    deadline = time.time() + 6      # runner khác sắp thoát có thể vừa giữ khoá: thử lại vài giây
    while True:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError:
            if time.time() > deadline:
                return 0            # đã có runner đang chạy: nó sẽ lấy job mới
            time.sleep(0.5)
    d = _dirs()
    foreign = foreign or foreign_procs
    while True:
        jobs = list_queue()
        if not jobs:
            (q / "waiting.json").unlink(missing_ok=True)
            return 0
        others = foreign()
        if others:      # có render ngoài hàng đợi: chờ, không giết, kiểm lại mỗi 60 giây
            msg = "đang có render ngoài hàng đợi: " + "; ".join(f"{o['pid']} {o['cmd']}" for o in others[:3])
            _write_json(q / "waiting.json", {"since": time.time(), "reason": msg, "foreign": others})
            with open(q / "runner.log", "ab") as rl:
                rl.write(f"{time.strftime('%F %T')} {msg}\n".encode())
            sleep(FOREIGN_RECHECK_S)
            continue
        (q / "waiting.json").unlink(missing_ok=True)
        job = jobs[0]
        name = job["name"]
        qf = d["queue"] / f"{name}.json"
        try:
            qf.unlink()
        except FileNotFoundError:
            continue                # vừa bị huỷ
        log = d["logs"] / f"{name}.log"
        t0 = time.time()
        with open(log, "ab") as lf:
            lf.write(f"[nodeq] bắt đầu {time.strftime('%F %T')} priority={job.get('priority', 0)}\n$ {job['cmd']}\n".encode())
            lf.flush()
            proc = subprocess.Popen(["bash", "-c", job["cmd"]], cwd=str(repo_dir()), stdout=lf, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, start_new_session=True)
            _write_json(q / "running.json", dict(job, pid=proc.pid, pgid=os.getpgid(proc.pid), started=t0))
            rc = proc.wait()
            lf.write(f"[nodeq] kết thúc rc={rc} sau {round(time.time() - t0)}s\n".encode())
        cancelled = (q / f"cancel-{name}").exists()
        (q / f"cancel-{name}").unlink(missing_ok=True)
        (q / "running.json").unlink(missing_ok=True)
        _write_json(d["done"] / f"{name}.json", dict(job, rc=rc, started=t0, finished=time.time(),
                                                    duration_s=round(time.time() - t0), cancelled=cancelled))


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "submit":
        try:
            print(submit(json.loads(sys.stdin.read())))
        except ValueError as exc:
            print(f"LỖI: {exc}", file=sys.stderr)
            return 2
        return 0
    if cmd == "run":
        return run_loop()
    if cmd == "status":
        print(json.dumps(status(), ensure_ascii=False))
        return 0
    if cmd == "busy":
        info = busy()
        print(json.dumps(info, ensure_ascii=False))
        return 0 if info["busy"] else 1
    if cmd == "cancel" and len(argv) > 3:
        res = cancel(argv[2], argv[3], force="--force" in argv[4:])
        print(res)
        return 0 if res in ("queued", "running") else 1
    if cmd == "log" and len(argv) > 2:
        n = int(argv[3]) if len(argv) > 3 else 60
        p = _dirs()["logs"] / f"{argv[2]}.log"
        if not NAME_RE.match(argv[2]) or not p.is_file():
            print("không có log", file=sys.stderr)
            return 1
        print("".join(p.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)[-n:]), end="")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))

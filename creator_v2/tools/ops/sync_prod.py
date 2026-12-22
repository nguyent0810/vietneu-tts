"""Sau mỗi merge: đưa checkout sản xuất và các node lên origin/main mà không làm hỏng job đang chạy (runbook mục 5, điểm 8).

    python tools/ops/sync_prod.py [--repo DIR] [--node HOST[:DIR] ...] [--logdir DIR] [--fetch] [--apply]

Mặc định CHỈ IN kế hoạch, không đổi gì:
  - checkout sản xuất chậm hay đi trước origin/main mấy commit (dùng ref đã có, không fetch; thêm --fetch để cập nhật ref trước);
  - job đang chạy: còn bước nào dính cổng nhánh (build_long render/final không --draft, publish_long) và có bị chặn nếu chưa ff không;
  - job đã FAIL vì cổng nhánh, kèm lệnh chạy lại (`jobs.py resume --name ...`; công cụ KHÔNG tự phóng lại);
  - từng node: HEAD hiện tại, job đang chạy trên node, việc sẽ làm.

--apply mới làm: `git fetch origin`, `git merge --ff-only origin/main` ở checkout (chỉ khi đang ở nhánh main và sạch khả năng ff),
rồi với từng node `git pull --ff-only` qua ssh (CHỈ đưa mã; in rõ node nào đang có job trước khi làm).
Không phóng, dừng hay chạy lại job nào. Không có cờ bỏ qua cổng nhánh.

--repo: thư mục checkout cần đồng bộ (mặc định: checkout chứa chính file này). --node HOST[:DIR] lặp lại được; DIR là thư mục
repo trên node, tính từ thư mục nhà (mặc định biến SYNC_PROD_NODE_DIR, rồi "vietneu-main"). Không có --node thì dùng biến
SYNC_PROD_NODES (cách nhau dấu phẩy); cả hai rỗng thì chỉ xử lý checkout. Mọi lệnh ssh đóng stdin (-n) và có giới hạn thời gian.
Mã thoát: 0 = xong (hoặc chỉ in kế hoạch), 1 = một bước --apply lỗi, 2 = không phải repo git.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GATED_RE = re.compile(r"build_long\.py\s+\S+\s+(?:render|final)\b|publish_long\.py")
GATE_TEXT = "chặn nhánh"          # đầu thông báo của motion/long/branch_gate.py
DIR_RE = re.compile(r"[\w./\-]+")
HOST_RE = re.compile(r"[A-Za-z0-9_.@][A-Za-z0-9_.@\-]*")


def default_runner(cmd, cwd=None, timeout=120):
    """Chạy một lệnh, trả CompletedProcess. Lỗi chạy/quá hạn thành mã 255 để phía gọi không phải bắt ngoại lệ."""
    try:   # GIT_OPTIONAL_LOCKS=0: lệnh đọc (status) không giành khoá index với job đang chạy
        return subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", stdin=subprocess.DEVNULL, timeout=timeout,
                              env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))
    except (OSError, subprocess.SubprocessError) as e:
        return subprocess.CompletedProcess(cmd, 255, stdout="", stderr=type(e).__name__)


def _jobs():
    spec = importlib.util.spec_from_file_location("jobs_runner_for_sync", HERE.parent / "runners" / "jobs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(run, root: Path, *args: str, timeout: float = 120):
    return run(["git", *args], cwd=root, timeout=timeout)


def out_of(r) -> str:
    return (r.stdout or "").strip() if r.returncode == 0 else ""


def checkout_state(run, root: Path) -> dict | None:
    """HEAD, origin/main, số commit chậm/đi trước, nhánh, số file đã sửa. None khi không phải repo git."""
    if out_of(git(run, root, "rev-parse", "--is-inside-work-tree")) != "true":
        return None
    st = {"branch": out_of(git(run, root, "rev-parse", "--abbrev-ref", "HEAD")),
          "head": out_of(git(run, root, "rev-parse", "HEAD")),
          "origin": out_of(git(run, root, "rev-parse", "--verify", "--quiet", "origin/main")),
          "behind": None, "ahead": None, "dirty": 0}
    if st["origin"]:
        b = out_of(git(run, root, "rev-list", "--count", "HEAD..origin/main"))
        a = out_of(git(run, root, "rev-list", "--count", "origin/main..HEAD"))
        st["behind"] = int(b) if b.isdigit() else None
        st["ahead"] = int(a) if a.isdigit() else None
    st["dirty"] = len([ln for ln in out_of(git(run, root, "status", "--porcelain", "--untracked-files=no")).splitlines() if ln])
    return st


def gated_steps(info: dict) -> list[str]:
    """Bước chưa bắt đầu của job mà cổng nhánh sẽ kiểm (render/final không --draft, publish_long)."""
    steps = info.get("steps") or []
    unstarted = steps if info["state"] == "WAITING" else steps[info["step_no"]:]
    return [s for s in unstarted if GATED_RE.search(s) and "--draft" not in s]


def failed_by_gate(info: dict) -> bool:
    """Job FAIL mà .err/.out của bước lỗi hoặc dòng lỗi cuối có thông báo của branch_gate."""
    if GATE_TEXT in (info.get("error") or ""):
        return True
    for f in _jobs().step_files(info):
        try:
            if GATE_TEXT in f.read_text(encoding="utf-8", errors="replace")[-4000:]:
                return True
        except OSError:
            continue
    return False


def job_report(logdir: Path, behind: int | None, hours: float = 48) -> tuple[list[str], list[str]]:
    """(dòng về job đang chạy, dòng về job FAIL vì cổng nhánh kèm lệnh chạy lại)."""
    j = _jobs()
    running, failed = [], []
    if not logdir.is_dir():
        return ["(không có thư mục log job)"], []
    for info in j.collect(logdir, hours, False):
        st = info["state"]
        if st in ("RUNNING", "WAITING"):
            g = gated_steps(info)
            if not g:
                running.append(f"{st} {info['name']}: không còn bước nào chịu cổng nhánh")
            elif behind is None:
                running.append(f"{st} {info['name']}: còn {len(g)} bước chịu cổng nhánh; chưa biết checkout chậm hay không (thiếu ref origin/main)")
            elif behind:
                running.append(f"{st} {info['name']}: SẼ BỊ CHẶN ở bước {g[0]} nếu chưa ff (còn {len(g)} bước chịu cổng)")
            else:
                running.append(f"{st} {info['name']}: còn {len(g)} bước chịu cổng nhánh, checkout đã bằng origin/main")
        elif st == "FAIL" and failed_by_gate(info):
            failed.append(f"FAIL {info['name']}: bước {info['step'] or '?'} bị cổng nhánh chặn. Sau khi ff, chạy lại: "
                          f"python tools/runners/jobs.py resume --name {info['name']}")
    return running, failed


def parse_nodes(values: list[str] | None) -> list[tuple[str, str]]:
    raw = list(values or []) or [x for x in os.environ.get("SYNC_PROD_NODES", "").split(",") if x.strip()]
    default_dir = os.environ.get("SYNC_PROD_NODE_DIR", "vietneu-main")
    out = []
    for item in raw:
        host, _, d = item.strip().partition(":")
        d = d or default_dir
        if HOST_RE.fullmatch(host) and DIR_RE.fullmatch(d) and ".." not in d.split("/"):
            out.append((host, d))
        else:
            print(f"bỏ qua node không hợp lệ: {item!r}", file=sys.stderr)
    return out


def ssh_cmd(host: str, remote: str) -> list[str]:
    return ["ssh", "-n", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", host, remote]


def node_head(run, host: str, d: str) -> tuple[str, str]:
    """(nhánh, HEAD đầy đủ) trên node; chuỗi rỗng khi không hỏi được."""
    r = run(ssh_cmd(host, f"cd {d} && git rev-parse --abbrev-ref HEAD && git rev-parse HEAD"), timeout=60)
    parts = (r.stdout or "").split() if r.returncode == 0 else []
    return (parts[0], parts[1]) if len(parts) >= 2 else ("", "")


def node_jobs(host: str, run) -> tuple[list[str], str | None]:
    """Job đang chạy trên node (RUNNING/WAITING) qua jobs.fetch_node_jobs, hoặc lý do không hỏi được."""
    j = _jobs()
    got, why = j.fetch_node_jobs(host, 48, runner=lambda cmd, **kw: run(cmd, timeout=kw.get("timeout", 15)))
    return [i["name"] for i in got if i["state"] in ("RUNNING", "WAITING")], why


def short(sha: str) -> str:
    return sha[:8] if sha else "?"


def sync(root: Path, nodes: list[tuple[str, str]], logdir: Path, apply: bool = False, fetch: bool = False,
         run=default_runner, say=print) -> int:
    if (st := checkout_state(run, root)) is None:
        say(f"{root.name}: không phải repo git")
        return 2
    rc = 0
    if apply or fetch:
        r = git(run, root, "fetch", "origin", timeout=300)
        say("git fetch origin: " + ("xong" if r.returncode == 0 else f"LỖI (mã {r.returncode})"))
        if r.returncode != 0:
            rc = 1
        st = checkout_state(run, root) or st
    say("== Checkout")
    if not st["origin"]:
        say("chưa có ref origin/main; chạy với --fetch hoặc git fetch origin")
    else:
        say(f"nhánh {st['branch']}, HEAD {short(st['head'])}, origin/main {short(st['origin'])}"
            f"{'' if (apply or fetch) else ' (ref chưa fetch)'}; chậm {st['behind']} và đi trước {st['ahead']} commit; "
            f"file đã sửa: {st['dirty']}")
    can_ff = bool(st["origin"]) and st["behind"] and st["ahead"] == 0 and st["branch"] == "main"
    if st["origin"] and st["behind"]:
        if can_ff:
            say("sẽ làm: git merge --ff-only origin/main" if not apply else "đang ff checkout...")
        elif st["ahead"]:
            say("KHÔNG ff được: nhánh đã đi lệch origin/main; Lead xử lý tay")
        elif st["branch"] != "main":
            say(f"KHÔNG ff: checkout đang ở nhánh {st['branch']!r}, không phải main")
    ff_done = False
    if apply and can_ff:
        r = git(run, root, "merge", "--ff-only", "origin/main", timeout=300)
        if r.returncode == 0:
            st = checkout_state(run, root) or st
            ff_done = True
            say(f"ff xong: HEAD {short(st['head'])}")
        else:
            say(f"git merge --ff-only LỖI: {(r.stderr or r.stdout or '').strip()[:800]}")
            rc = 1
    running, failed = job_report(logdir, 0 if ff_done else st["behind"])
    say("== Job trên máy này")
    for ln in running or ["không có job đang chạy"]:
        say(ln)
    for ln in failed:
        say(ln)
    if not failed:
        say("không có job nào FAIL vì cổng nhánh")
    for host, d in nodes:
        say(f"== Node {host}")
        names, why = node_jobs(host, run)
        if why:
            say(f"không hỏi được job trên node ({why})")
        elif names:
            say(f"ĐANG CÓ JOB: {', '.join(names)}; chỉ đưa mã, không dừng gì")
        else:
            say("không có job đang chạy")
        branch, head = node_head(run, host, d)
        if not head:
            say("không hỏi được HEAD của node")
            if not apply:
                continue
        else:
            same = bool(st["origin"]) and head == st["origin"]
            say(f"HEAD {short(head)} (nhánh {branch}); " + ("đã bằng origin/main của checkout" if same else "sẽ ff"))
        if apply:
            r = run(ssh_cmd(host, f"cd {d} && git pull -q --ff-only"), timeout=300)
            if r.returncode == 0:
                say("git pull --ff-only: xong")
            else:
                say(f"git pull --ff-only LỖI (mã {r.returncode})")
                rc = 1
    if not apply:
        say("Chỉ in kế hoạch. Thêm --apply để fetch, ff checkout và ff node. Việc phóng lại job vẫn do Lead bấm.")
    return rc


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=None, help="checkout cần đồng bộ (mặc định: checkout chứa file này)")
    ap.add_argument("--node", action="append", help="HOST[:DIR] của node, lặp lại được")
    ap.add_argument("--logdir", default=None, help="thư mục log job (mặc định như jobs.py)")
    ap.add_argument("--fetch", action="store_true", help="fetch origin trước khi in kế hoạch")
    ap.add_argument("--apply", action="store_true", help="làm thật: fetch, ff checkout, ff node")
    a = ap.parse_args(argv)
    start = Path(a.repo) if a.repo else HERE
    top = out_of(default_runner(["git", "rev-parse", "--show-toplevel"], cwd=start))
    if not top:
        print(f"{start}: không phải repo git", file=sys.stderr)
        return 2
    logdir = Path(a.logdir) if a.logdir else _jobs().logdir_default()
    return sync(Path(top), parse_nodes(a.node), logdir, apply=a.apply, fetch=a.fetch)


if __name__ == "__main__":
    sys.exit(main())

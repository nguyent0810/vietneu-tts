"""tools/ops/sync_prod.py (#976 phần B): mặc định chỉ in; --apply ff checkout và node; job FAIL vì cổng nhánh kèm lệnh chạy lại.
Dùng repo git tạm (origin trần + hai bản sao); ssh đi qua hàm chạy giả, không gọi mạng."""
import importlib.util
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sync_prod_t", ROOT / "tools" / "ops" / "sync_prod.py")
sp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sp)

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="thiếu git")
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}


@pytest.fixture(autouse=True)
def _git_env(monkeypatch):
    for k, v in GIT_ENV.items():
        monkeypatch.setenv(k, v)


def g(cwd, *args):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def commit(repo, name):
    (Path(repo) / f"{name}.txt").write_text(name, encoding="utf-8")
    g(repo, "add", ".")
    g(repo, "commit", "-q", "-m", name)


@pytest.fixture
def repos(tmp_path):
    origin = tmp_path / "origin.git"
    g(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    seed = tmp_path / "seed"
    g(tmp_path, "clone", "-q", str(origin), str(seed))
    g(seed, "checkout", "-q", "-B", "main")
    commit(seed, "c1")
    g(seed, "push", "-q", "origin", "main")
    prod = tmp_path / "prod"
    g(tmp_path, "clone", "-q", "-b", "main", str(origin), str(prod))
    return seed, prod


def run_sync(prod, tmp_path, nodes=(), apply=False, fetch=False, run=sp.default_runner):
    lines = []
    logs = tmp_path / "logs"
    logs.mkdir(exist_ok=True)
    rc = sp.sync(prod, list(nodes), logs, apply=apply, fetch=fetch, run=run, say=lines.append)
    return rc, "\n".join(lines)


def test_default_changes_nothing_and_apply_fast_forwards(repos, tmp_path):
    seed, prod = repos
    commit(seed, "c2")
    g(seed, "push", "-q", "origin", "main")
    head0 = g(prod, "rev-parse", "HEAD")
    cmds = []

    def spy(cmd, cwd=None, timeout=120):
        cmds.append(cmd)
        return sp.default_runner(cmd, cwd, timeout)

    rc, out = run_sync(prod, tmp_path, run=spy)
    assert rc == 0 and g(prod, "rev-parse", "HEAD") == head0 and "Chỉ in kế hoạch" in out
    assert not [c for c in cmds if c[:2] in (["git", "fetch"], ["git", "merge"], ["git", "pull"])]
    # --fetch cập nhật ref để thấy chậm 1 commit, nhưng vẫn không đổi HEAD
    rc, out = run_sync(prod, tmp_path, fetch=True)
    assert "chậm 1" in out and g(prod, "rev-parse", "HEAD") == head0
    rc, out = run_sync(prod, tmp_path, apply=True)
    assert rc == 0 and g(prod, "rev-parse", "HEAD") == g(seed, "rev-parse", "HEAD") and "ff xong" in out


def test_apply_refuses_diverged_or_other_branch(repos, tmp_path):
    seed, prod = repos
    commit(seed, "c2")
    g(seed, "push", "-q", "origin", "main")
    commit(prod, "local")          # đi lệch origin/main
    head0 = g(prod, "rev-parse", "HEAD")
    rc, out = run_sync(prod, tmp_path, apply=True)
    assert "KHÔNG ff được" in out and g(prod, "rev-parse", "HEAD") == head0
    g(prod, "reset", "-q", "--hard", "HEAD~1")
    g(prod, "checkout", "-q", "-b", "other")
    head1 = g(prod, "rev-parse", "HEAD")
    rc, out = run_sync(prod, tmp_path, apply=True)
    assert "không phải main" in out and g(prod, "rev-parse", "HEAD") == head1


def test_not_a_repo(tmp_path):
    rc, out = run_sync(tmp_path, tmp_path)
    assert rc == 2 and "không phải repo git" in out


def _job(logs, name, body):
    Path(logs).mkdir(exist_ok=True)
    (Path(logs) / f"job_{name}.log").write_text(body, encoding="utf-8")


def test_running_job_with_gated_step_is_flagged_and_failed_gate_job_gets_rerun_command(repos, tmp_path):
    seed, prod = repos
    commit(seed, "c2")
    g(seed, "push", "-q", "origin", "main")
    logs = tmp_path / "logs"
    t = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    steps = "motion/long/build_long.py abc render;motion/long/build_long.py abc final --check-variety"
    _job(logs, "chain", f"START {t}\nSTEPS {steps}\nPID {os.getpid()}\nKIND seq\n== motion/long/build_long.py abc render  {t}\n")
    _job(logs, "draftonly", f"START {t}\nSTEPS motion/long/build_long.py abc render --draft\nPID {os.getpid()}\nKIND seq\n== x  {t}\n")
    _job(logs, "gated", f"START {t}\nSTEPS {steps}\nPID 1\nKIND seq\n== motion/long/build_long.py abc final  {t}\n"
                        f"chặn nhánh: HEAD chưa chứa origin/main\nexit 1\nFAIL {t}\n")
    _job(logs, "viaerr", f"START {t}\nSTEPS {steps}\nPID 1\nKIND seq\n== motion/long/build_long.py abc final  {t}\nexit 1\nFAIL {t}\n")
    (logs / "job_viaerr.1.err").write_text("SystemExit: chặn nhánh: HEAD chưa chứa origin/main", encoding="utf-8")
    _job(logs, "plainfail", f"START {t}\nSTEPS a.py\nPID 1\nKIND seq\n== a.py  {t}\nboom\nexit 1\nFAIL {t}\n")
    rc, out = run_sync(prod, tmp_path, fetch=True)
    assert "chain: SẼ BỊ CHẶN ở bước motion/long/build_long.py abc final" in out   # bước render đã bắt đầu, còn lại final
    assert "draftonly: không còn bước nào chịu cổng nhánh" in out
    assert "jobs.py resume --name gated" in out and "jobs.py resume --name viaerr" in out
    assert "plainfail" not in out
    assert out.count("jobs.py resume") == 2   # chỉ in lệnh, không tự phóng lại
    rc, out = run_sync(prod, tmp_path, apply=True)
    assert "chain: còn 1 bước chịu cổng nhánh, checkout đã bằng origin/main" in out   # sau ff hết bị chặn


NODE_JOBS = ("@@@ LOG job_render-a.log 1\nSTART 2026-12-22T01:00:00\nSTEPS s\nPID 9\nKIND seq\n== s\n@@@ ALIVE 1\n@@@ END\n")


def _node_runner(calls, busy=True, pull_rc=0):
    def run(cmd, cwd=None, timeout=120):
        if cmd[0] != "ssh":
            return sp.default_runner(cmd, cwd, timeout)
        calls.append(cmd)
        assert cmd[1] == "-n"   # ssh đóng stdin
        remote = cmd[-1]
        if "git pull" in remote:
            return subprocess.CompletedProcess(cmd, pull_rc, stdout="", stderr="")
        if "rev-parse --abbrev-ref" in remote:
            return subprocess.CompletedProcess(cmd, 0, stdout="main\n" + "0" * 40 + "\n", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout=NODE_JOBS if busy else "@@@ END\n", stderr="")
    return run


def test_nodes_plan_does_not_pull_apply_pulls_and_names_busy_node(repos, tmp_path):
    seed, prod = repos
    commit(seed, "c2")
    g(seed, "push", "-q", "origin", "main")
    calls = []
    rc, out = run_sync(prod, tmp_path, nodes=[("nodex", "vietneu-main")], fetch=True, run=_node_runner(calls))
    assert "ĐANG CÓ JOB: nodex:render-a" in out and not [c for c in calls if "git pull" in c[-1]]
    rc, out = run_sync(prod, tmp_path, nodes=[("nodex", "vietneu-main")], apply=True, run=_node_runner(calls))
    pulls = [c for c in calls if "git pull" in c[-1]]
    assert rc == 0 and len(pulls) == 1 and pulls[0][-1] == "cd vietneu-main && git pull -q --ff-only"
    assert out.index("ĐANG CÓ JOB") < out.index("git pull --ff-only: xong")   # báo job trước khi ff
    rc, out = run_sync(prod, tmp_path, nodes=[("nodex", "vietneu-main")], apply=True, run=_node_runner([], pull_rc=1))
    assert rc == 1 and "LỖI" in out


def test_parse_nodes_validates(monkeypatch):
    monkeypatch.delenv("SYNC_PROD_NODES", raising=False)
    assert sp.parse_nodes(["mint", "mac:repo/x", "-oProxy=x", "h:../etc"]) == [("mint", "vietneu-main"), ("mac", "repo/x")]
    monkeypatch.setenv("SYNC_PROD_NODES", "a,b:d")
    assert sp.parse_nodes(None) == [("a", "vietneu-main"), ("b", "d")]

"""#976 phần A: jobs.py watch báo DONE (READY.txt), stop/STOPPED, job trên node, mã lúc phóng; wait_job.py. Không ssh/mạng thật;
tiến trình giả do test tự tạo và tự dọn."""
import importlib.util
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(rel, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


jobs = _load("tools/runners/jobs.py", "jobs_976")
wj = _load("tools/lead/wait_job.py", "wait_job_976")


def _now():
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def _log(d, name, text):
    p = Path(d) / f"job_{name}.log"
    p.write_text(text, encoding="utf-8")
    return p


def _ns(d, **kw):
    base = dict(logdir=str(d), hours=48, stall_min=45, no_notify=True, nodes="")
    base.update(kw)
    return jobs.argparse.Namespace(**base)


def _sleeper(name=None, code="import time; time.sleep(120)", extra=()):
    """Tiến trình giả. Có `name` thì dòng lệnh mang dấu runner của job đó (run_seq.ps1 -name <tên>), như runner thật."""
    tail = ["run_seq.ps1", "-name", name] if name else []
    return subprocess.Popen([sys.executable, "-c", code, *tail, *extra])


def _gone(p, secs=10):
    """Tiến trình (Popen) đã thoát. wait() cũng dọn zombie trên Linux."""
    try:
        p.wait(timeout=secs)
        return True
    except subprocess.TimeoutExpired:
        return False


@pytest.fixture
def procs():
    made = []
    yield made
    for p in made:
        if p.poll() is None:
            p.kill()
        p.wait()


def _live_log(d, name, pid, extra=""):
    t = _now()
    return _log(d, name, f"START {t}\nSTEPS a.py;b.py\nPID {pid}\nKIND seq\n== a.py  {t}\n{extra}")


# ---------------------------------------------------------------- DONE -> READY.txt
def test_watch_done_writes_ready_once(tmp_path, capsys):
    t = _now()
    _log(tmp_path, "render-x", f"START {t}\nSTEPS a.py\nPID 1\nKIND seq\n== a.py  {t}\nexit 0\nDONE {t}\n")
    _log(tmp_path, "after-x", "WAITING job_render-x.log\nSTEPS b.py\nKIND after\n")
    assert jobs.cmd_watch(_ns(tmp_path)) == 0
    ready = (tmp_path / "READY.txt").read_text(encoding="utf-8")
    assert ready.count("DONE render-x") == 1 and "bước kế đang chờ: after-x" in ready
    jobs.cmd_watch(_ns(tmp_path))
    assert (tmp_path / "READY.txt").read_text(encoding="utf-8").count("DONE render-x") == 1   # không ghi lặp
    assert not (tmp_path / "ALERTS.txt").exists()   # DONE không phải báo động


def test_watch_done_does_not_notify(tmp_path):
    t = _now()
    _log(tmp_path, "ok", f"START {t}\nSTEPS a.py\nPID 1\nKIND seq\nDONE {t}\n")
    calls = []
    jobs.cmd_watch(_ns(tmp_path, no_notify=False), notifiers=[lambda a, b: calls.append(a)])
    assert calls == [] and (tmp_path / "READY.txt").exists()


def test_ready_prints_and_clears(tmp_path, capsys):
    (tmp_path / "READY.txt").write_text("2026-12-22T01:00:00 DONE a: xong\n2026-12-22T02:00:00 DONE b: xong\n", encoding="utf-8")
    assert jobs.main(["--logdir", str(tmp_path), "ready"]) == 0
    out = capsys.readouterr().out
    assert "DONE a" in out and "DONE b" in out and (tmp_path / "READY.txt").exists()   # không --clear thì giữ
    assert jobs.main(["--logdir", str(tmp_path), "ready", "--clear"]) == 0
    assert not (tmp_path / "READY.txt").exists()
    jobs.main(["--logdir", str(tmp_path), "ready"])
    assert "không có job mới xong" in capsys.readouterr().out


def test_old_log_status_unchanged_for_done_job(tmp_path, capsys):
    t = _now()
    _log(tmp_path, "d", f"START {t}\nSTEPS a.py\nPID 1\nKIND seq\n== a.py  {t}\nexit 0\nDONE {t}\n")
    jobs.main(["--logdir", str(tmp_path), "status"])
    line = capsys.readouterr().out.strip()
    assert line.startswith("DONE ") and "chậm" not in line


# ---------------------------------------------------------------- DEAD và STOPPED
def test_killed_job_is_dead_alert_and_stopped_job_is_not(tmp_path, procs, capsys):
    p = _sleeper()
    procs.append(p)
    _live_log(tmp_path, "killed", p.pid)
    p.kill()
    p.wait()
    assert _gone(p)
    jobs.cmd_watch(_ns(tmp_path))
    assert "DEAD killed" in (tmp_path / "ALERTS.txt").read_text(encoding="utf-8")

    q = _sleeper("stopme")
    procs.append(q)
    _live_log(tmp_path, "stopme", q.pid)
    assert jobs.main(["--logdir", str(tmp_path), "stop", "stopme"]) == 0
    assert _gone(q)
    text = (tmp_path / "job_stopme.log").read_text(encoding="utf-8")
    assert any(ln.startswith("STOPPED ") for ln in text.splitlines())
    jobs.cmd_watch(_ns(tmp_path))
    alerts = (tmp_path / "ALERTS.txt").read_text(encoding="utf-8")
    assert "stopme" not in alerts
    capsys.readouterr()
    jobs.main(["--logdir", str(tmp_path), "status"])
    rows = {ln.split()[2]: ln.split()[0] for ln in capsys.readouterr().out.splitlines() if ln.strip()}
    assert rows["stopme"] == "STOPPED" and rows["killed"] == "DEAD"


def test_stop_matches_exact_name_only(tmp_path, procs):
    a, b = _sleeper("abc"), _sleeper("abc2")
    procs += [a, b]
    _live_log(tmp_path, "abc", a.pid)
    _live_log(tmp_path, "abc2", b.pid)
    assert jobs.main(["--logdir", str(tmp_path), "stop", "abc"]) == 0
    assert _gone(a) and b.poll() is None
    assert "STOPPED" not in (tmp_path / "job_abc2.log").read_text(encoding="utf-8")


def test_stop_refuses_when_pid_is_not_this_jobs_runner(tmp_path, procs, capsys):
    """PID trong log nay thuộc tiến trình khác (runner cũ đã chết, hệ điều hành cấp lại PID): không dừng, không ghi STOPPED."""
    other, wrong = _sleeper(), _sleeper("abc2")     # tiến trình lạ; runner của job KHÁC tên
    procs += [other, wrong]
    for name, p in (("abc", other), ("ab", wrong)):
        _live_log(tmp_path, name, p.pid)
        assert jobs.main(["--logdir", str(tmp_path), "stop", name]) == 1
        assert p.poll() is None
        assert "STOPPED" not in (tmp_path / f"job_{name}.log").read_text(encoding="utf-8")
    assert "không xác minh được" in capsys.readouterr().err


def test_is_runner_of_matches_whole_name_only():
    base = r"powershell -NoProfile -ExecutionPolicy Bypass -File tools\runners\run_seq.ps1 -name render-a -stepstr a.py;b.py"
    assert jobs.is_runner_of(base, "render-a")
    assert not jobs.is_runner_of(base, "render")                      # tiền tố của tên khác
    assert not jobs.is_runner_of(base, "a.py")
    assert jobs.is_runner_of(base.replace("run_seq", "run_after").replace("-name render-a", '-Name "render-a"'), "render-a")
    assert not jobs.is_runner_of("python motion/long/build_long.py render-a render -name render-a", "render-a")   # không phải runner
    assert not jobs.is_runner_of(None, "render-a") and not jobs.is_runner_of("", "render-a")


def test_stop_kills_runner_first_then_children(monkeypatch):
    """Runner chết trước con: nó không kịp ghi exit/FAIL làm job chờ phía sau chạy nhầm."""
    calls = []
    monkeypatch.setattr(jobs, "_taskkill", lambda pid, tree: calls.append((pid, tree)) or True)
    assert jobs._kill_tree_nt(4242, [5001, 4242, 77], me=(77,)) is True
    assert calls == [(4242, False), (5001, True)]                                  # bỏ chính runner và tiến trình của người gọi
    calls.clear()
    monkeypatch.setattr(jobs, "_taskkill", lambda pid, tree: calls.append((pid, tree)) or False)
    assert jobs._kill_tree_nt(4242, [5001]) is False and calls == [(4242, False)]  # runner không dừng được: không đụng tới con
    calls.clear()
    assert jobs._kill_tree_nt(4242, None) is False and calls == [(4242, True)]     # không biết con: cả cây một lượt


def test_stop_takes_down_child_process_and_reports_waiting_jobs(tmp_path, procs, capsys):
    pidfile = tmp_path / "child.pid"
    code = ("import subprocess, sys, time; c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)']); "
            "open(sys.argv[-1], 'w').write(str(c.pid)); time.sleep(120)")
    r = _sleeper("tree", code=code, extra=[str(pidfile)])
    procs.append(r)
    end = time.time() + 20
    while time.time() < end and not (pidfile.is_file() and pidfile.read_text().strip().isdigit()):
        time.sleep(0.1)
    child = int(pidfile.read_text())
    _live_log(tmp_path, "tree", r.pid)
    w = _sleeper("after-tree")
    procs.append(w)
    _log(tmp_path, "after-tree", f"WAITING {tmp_path / 'job_tree.log'}\nSTEPS b.py\nPID {w.pid}\nKIND after\n")
    assert jobs.main(["--logdir", str(tmp_path), "stop", "tree"]) == 0
    assert _gone(r)
    end = time.time() + 10
    while time.time() < end and jobs.pid_alive(child):
        time.sleep(0.1)
    assert not jobs.pid_alive(child)
    out = capsys.readouterr().out
    assert "VẪN CHỜ" in out and "after-tree" in out
    assert w.poll() is None                                                        # job chờ không bị đụng tới
    assert "STOPPED" not in (tmp_path / "job_after-tree.log").read_text(encoding="utf-8")


def test_stop_refuses_unknown_finished_or_pattern(tmp_path, capsys):
    t = _now()
    _log(tmp_path, "fin", f"START {t}\nSTEPS a.py\nPID 1\nKIND seq\nDONE {t}\n")
    assert jobs.main(["--logdir", str(tmp_path), "stop", "nope"]) == 1
    assert jobs.main(["--logdir", str(tmp_path), "stop", "fin"]) == 1
    assert jobs.main(["--logdir", str(tmp_path), "stop", "f*"]) == 2
    assert "STOPPED" not in (tmp_path / "job_fin.log").read_text(encoding="utf-8")


def test_stop_does_not_log_when_kill_fails(tmp_path, procs):
    p = _sleeper("k")
    procs.append(p)
    _live_log(tmp_path, "k", p.pid)
    assert jobs.cmd_stop(jobs.argparse.Namespace(logdir=str(tmp_path), name="k"), kill=lambda pid: False) == 1
    assert "STOPPED" not in (tmp_path / "job_k.log").read_text(encoding="utf-8")


def test_resume_default_skips_stopped(tmp_path, capsys):
    _log(tmp_path, "s", f"START 2026-01-01T00:00:00\nSTEPS a.py\nPID 1\nKIND seq\n== a.py\nSTOPPED {_now()} x\n")
    assert jobs.main(["--logdir", str(tmp_path), "resume", "--dry-run"]) == 0
    assert "không có job nào cần chạy lại" in capsys.readouterr().out
    jobs.main(["--logdir", str(tmp_path), "resume", "--dry-run", "--name", "s"])
    assert "chạy lại (STOPPED)" in capsys.readouterr().out


# ---------------------------------------------------------------- wait_job.py
def _no_sleep(_):
    raise AssertionError("wait_job phải thoát ngay trong chu kỳ đầu")


def test_wait_job_exit_codes(tmp_path, capsys):
    t = _now()
    _log(tmp_path, "d", f"START {t}\nSTEPS a\nPID 5\nKIND seq\nDONE {t}\n")
    _log(tmp_path, "f", f"START {t}\nSTEPS a\nPID 5\nKIND seq\nFAIL {t}\n")
    _log(tmp_path, "s", f"START {t}\nSTEPS a\nPID 5\nKIND seq\nSTOPPED {t} x\n")
    _log(tmp_path, "x", f"START {t}\nSTEPS a\nPID 5\nKIND seq\n== a\n")
    gone = lambda pid: False
    for name, code in (("d", 0), ("f", 1), ("x", 2), ("s", 3)):
        assert wj.main([name, "--logdir", str(tmp_path)], sleep=_no_sleep, alive=gone) == code
    assert "DEAD: x" in capsys.readouterr().out


def test_wait_job_keeps_waiting_while_alive_then_sees_dead(tmp_path):
    t = _now()
    _log(tmp_path, "r", f"START {t}\nSTEPS a\nPID 5\nKIND seq\n== a\n")
    seen = []
    state = {"alive": True}

    def sleep(_):
        seen.append(1)
        state["alive"] = False

    assert wj.main(["r", "--logdir", str(tmp_path)], sleep=sleep, alive=lambda pid: state["alive"]) == 2
    assert len(seen) == 1


def test_wait_job_rereads_log_before_calling_dead(tmp_path):
    t = _now()
    p = _log(tmp_path, "race", f"START {t}\nSTEPS a\nPID 5\nKIND seq\n== a\n")

    def alive(pid):     # runner ghi DONE rồi thoát đúng lúc wait_job hỏi tiến trình
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"exit 0\nDONE {t}\n")
        return False

    assert wj.main(["race", "--logdir", str(tmp_path)], sleep=_no_sleep, alive=alive) == 0


# ---------------------------------------------------------------- job trên node
NODE_OUT = """@@@ LOG job_render-a.log 1766400000
START 2026-12-22T01:00:00
STEPS s1;s2
PID 11
KIND seq
== s1  2026-12-22T01:00:00
exit 0
@@@ ALIVE 1
@@@ LOG job_final-b.log 1766400000
START 2026-12-22T01:00:00
STEPS s1
PID 12
KIND seq
== s1  2026-12-22T01:00:00
exit 0
DONE 2026-12-22T01:10:00
@@@ ALIVE 0
@@@ LOG job_final-c.log 1766400000
START 2026-12-22T01:00:00
STEPS s1
PID 13
KIND seq
== s1  2026-12-22T01:00:00
boom
exit 1
FAIL 2026-12-22T01:10:00
@@@ ALIVE 0
@@@ LOG job_render-d.log 1766400000
START 2026-12-22T01:00:00
STEPS s1
PID 14
KIND seq
== s1  2026-12-22T01:00:00
@@@ ALIVE 0
@@@ END
"""


def _cp(out="", rc=0):
    return subprocess.CompletedProcess([], rc, stdout=out, stderr="")


def test_node_jobs_have_all_four_states_and_ssh_is_closed():
    seen = {}

    def runner(cmd, **kw):
        seen.update(cmd=cmd, kw=kw)
        return _cp(NODE_OUT)

    got, why = jobs.fetch_node_jobs("nodex", 48, runner=runner)
    assert why is None
    assert {j["name"]: j["state"] for j in got} == {"nodex:render-a": "RUNNING", "nodex:final-b": "DONE",
                                                    "nodex:final-c": "FAIL", "nodex:render-d": "DEAD"}
    assert seen["kw"]["stdin"] is subprocess.DEVNULL and seen["kw"]["timeout"] == jobs.NODE_SSH_TIMEOUT
    assert "-n" in seen["cmd"] and "ConnectTimeout=5" in seen["cmd"]
    assert jobs.fmt_row(got[0]).startswith("RUNNING")


@pytest.mark.parametrize("fake,why", [
    (lambda cmd, **kw: (_ for _ in ()).throw(subprocess.TimeoutExpired(cmd, 1)), "ssh quá hạn"),
    (lambda cmd, **kw: (_ for _ in ()).throw(OSError("x")), "không chạy được ssh"),
    (lambda cmd, **kw: _cp("", 255), "ssh lỗi mã 255"),
    (lambda cmd, **kw: _cp("@@@ LOG job_a.log 1\nSTART x\n"), "đầu ra cụt"),
])
def test_node_unreachable_returns_reason_not_exception(fake, why):
    assert jobs.fetch_node_jobs("nodex", 48, runner=fake) == ([], why)


def test_status_nodes_off_by_default_and_prints_one_line_when_unreachable(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("JOBS_NODES", raising=False)
    calls = []
    monkeypatch.setattr(jobs.subprocess, "run", lambda *a, **k: calls.append(a) or _cp(""))
    jobs.main(["--logdir", str(tmp_path), "status"])
    assert calls == []   # mặc định tắt: không gọi ssh
    monkeypatch.setattr(jobs.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(subprocess.TimeoutExpired("ssh", 1)))
    jobs.main(["--logdir", str(tmp_path), "status", "--nodes", "nodex"])
    out = capsys.readouterr().out
    assert out.count("không hỏi được node") == 1 and "Traceback" not in out


def test_status_nodes_env_and_watch_node_fail_dead_done(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBS_NODES", "nodex,-bad")
    assert jobs.nodes_of(jobs.argparse.Namespace()) == ["nodex"]
    monkeypatch.setattr(jobs.subprocess, "run", lambda *a, **k: _cp(NODE_OUT))
    jobs.cmd_watch(_ns(tmp_path, nodes=None))
    alerts = (tmp_path / "ALERTS.txt").read_text(encoding="utf-8")
    assert "FAIL nodex:final-c" in alerts and "DEAD nodex:render-d" in alerts and "render-a" not in alerts
    ready = (tmp_path / "READY.txt").read_text(encoding="utf-8")   # DONE trên node cũng vào READY
    assert "DONE nodex:final-b" in ready and "render-a" not in ready


# ---------------------------------------------------------------- mã lúc phóng
def test_rev_roundtrip_stale_and_behind(tmp_path, monkeypatch):
    sha = "a" * 40
    monkeypatch.setattr(jobs, "git_out", lambda *a, **k: sha if a[:1] == ("rev-parse",) else "3")
    assert jobs.write_rev(tmp_path, "j") == sha
    t = _now()
    p = _log(tmp_path, "j", f"START {t}\nSTEPS a.py\nPID 1\nKIND seq\n== a.py\n")
    info = jobs.parse_log(p)
    info["state"] = "RUNNING"
    cache = {}
    jobs.annotate_rev(info, cache)
    assert info["rev"] == "aaaaaaaa" and info["behind"] == 3
    assert jobs.fmt_row(info | {"mtime": datetime.now()}).endswith("[mã lúc phóng chậm 3 commit]")
    # log bắt đầu TRƯỚC lần phóng ghi .rev -> file .rev thuộc lần phóng khác
    old = jobs.parse_log(_log(tmp_path, "j", "START 2020-01-01T00:00:00\nSTEPS a.py\nPID 1\nKIND seq\n== a.py\n"))
    assert jobs.read_rev(old) is None


def test_status_json_keeps_old_keys_and_state_py_still_reads(tmp_path, capsys):
    t = _now()
    _log(tmp_path, "x", f"START {t}\nSTEPS a.py\nPID 1\nKIND seq\n== a.py\nexit 1\nFAIL {t}\n")
    jobs.main(["--logdir", str(tmp_path), "status", "--json"])
    rows = json.loads(capsys.readouterr().out)
    assert {"name", "state", "step", "step_no", "error", "waitlog", "softfail", "steps", "at", "out"} <= set(rows[0])
    assert rows[0]["state"] == "FAIL" and rows[0]["rev"] is None and rows[0]["behind"] is None

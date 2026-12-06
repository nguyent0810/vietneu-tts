"""Runner robustness (jobs.py / run_seq.ps1 / build_long takes guard). Offline; PowerShell tests skip without powershell."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("jobs_rb", ROOT / "tools" / "runners" / "jobs.py")
jobs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jobs)
RUNNERS = ROOT / "tools" / "runners"
POWERSHELL = shutil.which("powershell")


# ---------------------------------------------------------------- modifiers
@pytest.mark.parametrize("raw,expected", [
    ("a.py x", (False, 0, "a.py x")),
    ("?a.py", (True, 0, "a.py")),
    ("? a.py", (True, 0, "a.py")),
    ("retry3: a.py y", (False, 3, "a.py y")),
    ("retry2:? a.py", (True, 2, "a.py")),
    ("?retry2: a.py", (True, 2, "a.py")),
    ("retry: a.py", (False, 0, "retry: a.py")),
])
def test_parse_step(raw, expected):
    assert jobs.parse_step(raw) == expected


def test_resume_keeps_modifiers_and_counts_softfail_as_done(tmp_path):
    log = tmp_path / "job_m.log"
    log.write_text("START 2026-12-04T10:00:00\nSTEPS a.py;?b.py;retry2: c.py;d.py\nPID 5\nKIND seq\nFIRST 1\n"
                   "== a.py  2026-12-04T10:00:00\nexit 0\n"
                   "== ?b.py  2026-12-04T10:01:00\nexit 1\nSOFTFAIL 2026-12-04T10:01:01\n"
                   "== retry2: c.py  2026-12-04T10:02:00\nexit 1\nRETRY 1/2 in 60s 2026-12-04T10:02:01\n"
                   "exit 1\nRETRY 2/2 in 120s 2026-12-04T10:04:00\n", encoding="utf-8")
    info = jobs.parse_log(log)
    assert info["done"] == 2 and info["softfail"] == 1 and info["retrying"] and info["step_no"] == 3
    assert jobs.remaining_steps(info) == ["retry2: c.py", "d.py"]
    cmd = jobs.resume_plan(info)
    assert cmd[cmd.index("-stepstr") + 1] == "retry2: c.py;d.py"
    assert cmd[cmd.index("-first") + 1] == "3"   # step files of the earlier steps are not overwritten


def test_status_points_to_failing_step_out(tmp_path):
    log = tmp_path / "job_f.log"
    log.write_text("START 2026-12-04T10:00:00\nSTEPS a.py;b.py\nPID 5\nKIND seq\nFIRST 1\n== a.py  x\nexit 0\n"
                   "== b.py  x\nboom\nexit 1\nFAIL 2026-12-04T10:01:00\n", encoding="utf-8")
    (tmp_path / "job_f.1.out").write_text("a", encoding="utf-8")
    (tmp_path / "job_f.2.out").write_text("b", encoding="utf-8")
    info = jobs.parse_log(log)
    info["state"], info["mtime"] = "FAIL", datetime.now()
    assert jobs.fail_out(info) == tmp_path / "job_f.2.out"
    assert str(tmp_path / "job_f.2.out") in jobs.fmt_row(info)


# ---------------------------------------------------------------- watch
NOW = datetime(2026, 12, 4, 12, 0, 0).timestamp()


def _job(tmp_path, name, text, age_min=0, outs=()):
    p = tmp_path / f"job_{name}.log"
    p.write_text(text, encoding="utf-8")
    t = NOW - age_min * 60
    os.utime(p, (t, t))
    for fname, out_age in outs:
        f = tmp_path / fname
        f.write_text("x", encoding="utf-8")
        os.utime(f, (NOW - out_age * 60, NOW - out_age * 60))
    return p


HEAD = "START 2026-12-04T10:00:00\nSTEPS a.py;b.py\nPID 99\nKIND seq\nFIRST 1\n== a.py  x\n"


def test_watch_classifies_fail_dead_stalled_and_ignores_healthy(tmp_path):
    _job(tmp_path, "failed", HEAD + "oops\nexit 1\nFAIL 2026-12-04T10:05:00\n", 5)
    _job(tmp_path, "dead", HEAD, 5)
    _job(tmp_path, "stalled", HEAD, 60, outs=[("job_stalled.1.out", 50)])
    _job(tmp_path, "busy", HEAD, 60, outs=[("job_busy.1.out", 2)])           # log old but step output fresh
    _job(tmp_path, "fresh", HEAD, 3)
    _job(tmp_path, "done", HEAD + "exit 0\nDONE 2026-12-04T10:05:00\n", 5)
    _job(tmp_path, "ancient", HEAD + "exit 1\nFAIL x\n", 60 * 72)           # older than 48 h
    def fake_alive(pid):
        return True

    events = jobs.watch_events(tmp_path, hours=48, stall_min=45, now=NOW, alive=fake_alive)
    got = {(e["name"], e["kind"]) for e in events}
    # `dead` has a live pid under fake_alive; check DEAD separately below
    assert got == {("failed", "FAIL"), ("stalled", "STALLED")}
    events = jobs.watch_events(tmp_path, 48, 45, NOW, alive=lambda pid: False)
    assert ("dead", "DEAD") in {(e["name"], e["kind"]) for e in events}
    assert not any(e["name"] in ("done", "ancient") for e in events)


def test_watch_waiting_job_is_not_stalled(tmp_path):
    _job(tmp_path, "w", "WAITING C:/x/job_a.log\nSTEPS a.py\nPID 7\nKIND after\n", 600)
    assert jobs.watch_events(tmp_path, 48, 45, NOW, alive=lambda p: True) == []


def test_watch_dedupes_via_state_file_and_realerts_on_restart(tmp_path):
    _job(tmp_path, "f", HEAD + "oops\nexit 1\nFAIL x\n", 5)
    ev = jobs.watch_events(tmp_path, 48, 45, NOW, alive=lambda p: True)
    assert len(jobs.watch_new(tmp_path, ev)) == 1
    assert jobs.watch_new(tmp_path, ev) == []
    assert (tmp_path / "watch_state.json").exists()
    # the job is relaunched (new START) and fails again: new key, new alert
    _job(tmp_path, "f", HEAD.replace("10:00:00", "11:00:00") + "oops\nexit 1\nFAIL x\n", 1)
    ev2 = jobs.watch_events(tmp_path, 48, 45, NOW, alive=lambda p: True)
    assert len(jobs.watch_new(tmp_path, ev2)) == 1


def test_cmd_watch_writes_alerts_and_calls_notifiers_once(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBS_NTFY_TOPIC", "secret-topic")
    monkeypatch.setattr(jobs.time, "time", lambda: NOW)   # đồng hồ cố định: HEAD/NOW là ngày cứng, quá 48h thì job bị lọc
    _job(tmp_path, "f", HEAD + "oops\nexit 1\nFAIL x\n", 5)
    args = jobs.argparse.Namespace(logdir=str(tmp_path), hours=48, stall_min=45, no_notify=False)
    calls = []
    jobs.cmd_watch(args, notifiers=[lambda t, b: calls.append((t, b))])
    jobs.cmd_watch(args, notifiers=[lambda t, b: calls.append((t, b))])
    assert len(calls) == 1 and "FAIL f" in calls[0][1]
    alerts = (tmp_path / "ALERTS.txt").read_text(encoding="utf-8")
    assert alerts.count("FAIL f") == 1 and "secret-topic" not in alerts


def test_ntfy_noop_without_topic(monkeypatch):
    monkeypatch.delenv("JOBS_NTFY_TOPIC", raising=False)
    assert jobs.notify_ntfy("t", "b") is False


def test_install_watch_task_dry_run(capsys):
    a = jobs.argparse.Namespace(dry_run=True, every=10, stall_min=45.0, logdir=str(jobs.logdir_default()))
    assert jobs.cmd_install_watch(a) == 0
    out = capsys.readouterr().out
    assert "/SC MINUTE /MO 10" in out and "--headless" in out and "watch --stall-min 45" in out


# ---------------------------------------------------------------- run_seq.ps1 (real chain)
@pytest.mark.skipif(POWERSHELL is None, reason="powershell not installed")
def test_run_seq_retry_soft_and_per_step_out(tmp_path):
    (tmp_path / "ok.py").write_text("print('fine')\n", encoding="utf-8")
    (tmp_path / "bad.py").write_text("import sys\nprint('long\\n' * 40 + 'boom')\nsys.exit(3)\n", encoding="utf-8")
    (tmp_path / "flaky.py").write_text(
        "import pathlib, sys\np = pathlib.Path('flaky.cnt')\nn = int(p.read_text()) + 1 if p.exists() else 1\n"
        "p.write_text(str(n))\nsys.exit(0 if n >= 2 else 1)\n", encoding="utf-8")
    steps = "ok.py;?bad.py;retry2: flaky.py;ok.py"
    env = {**os.environ, "JOBS_RETRY_BASE": "1"}
    cmd = [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(RUNNERS / "run_seq.ps1"),
           "-name", "t", "-stepstr", steps, "-logdir", str(tmp_path / "logs"), "-workdir", str(tmp_path),
           "-python", sys.executable]
    assert subprocess.run(cmd, env=env, timeout=180).returncode == 0
    logs = tmp_path / "logs"
    lines = (logs / "job_t.log").read_text(encoding="utf-8-sig").splitlines()
    assert lines[-1].startswith("DONE ") and any(ln.startswith("SOFTFAIL") for ln in lines)
    assert sum(ln.startswith("RETRY 1/2") for ln in lines) == 1 and "FIRST 1" in lines
    # full output kept per step, while the main log only has the tail
    full = (logs / "job_t.2.out").read_text(encoding="utf-8-sig")
    assert full.count("long") == 40 and "boom" in full
    assert sum(ln == "long" for ln in lines) < 40
    assert (logs / "job_t.3.out").exists() and (logs / "job_t.3.a2.out").exists()
    info = jobs.parse_log(logs / "job_t.log")
    assert info["done"] == 4 and info["softfail"] == 1 and info["result"] == "DONE"


@pytest.mark.skipif(POWERSHELL is None, reason="powershell not installed")
def test_run_seq_hard_failure_still_stops_and_status_points_to_out(tmp_path):
    (tmp_path / "bad.py").write_text("import sys\nprint('boom')\nsys.exit(2)\n", encoding="utf-8")
    (tmp_path / "ok.py").write_text("open('never.txt','w').close()\n", encoding="utf-8")
    cmd = [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(RUNNERS / "run_seq.ps1"),
           "-name", "h", "-stepstr", "retry1: bad.py;ok.py", "-logdir", str(tmp_path / "logs"),
           "-workdir", str(tmp_path), "-python", sys.executable]
    assert subprocess.run(cmd, env={**os.environ, "JOBS_RETRY_BASE": "1"}, timeout=120).returncode == 1
    assert not (tmp_path / "never.txt").exists()
    info = jobs.parse_log(tmp_path / "logs" / "job_h.log")
    info["state"], info["mtime"] = "FAIL", datetime.now()
    assert info["result"] == "FAIL" and jobs.fail_out(info).name == "job_h.1.a2.out"


# ---------------------------------------------------------------- takes guard
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT / "motion" / "stier"), str(ROOT)]
import build_long as bl  # noqa: E402


def _topic(tmp_path, monkeypatch, chapters=("ch01", "ch02"), have=("ch01", "ch02")):
    sd = tmp_path / "data" / "long" / "tp"
    sd.mkdir(parents=True)
    (sd / "spec.json").write_text(json.dumps({"chapters": list(chapters)}), encoding="utf-8")
    (sd / "script.md").write_text("## CH01\nline\n", encoding="utf-8")
    for c in have:
        (sd / f"{c}.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(bl, "ROOT", tmp_path)
    return sd


def test_takes_guard_runs_script_lines_when_chapters_missing(tmp_path, monkeypatch):
    _topic(tmp_path, monkeypatch, have=("ch01",))
    calls = []
    assert bl.ensure_lines("tp", runner=lambda cmd: calls.append(cmd) or 0) is True
    assert calls and calls[0][-2].endswith("script_lines.py") and calls[0][-1] == "tp"


def test_takes_guard_runs_when_script_is_newer(tmp_path, monkeypatch):
    sd = _topic(tmp_path, monkeypatch)
    old = time.time() - 3600
    for c in ("ch01", "ch02"):
        os.utime(sd / f"{c}.json", (old, old))
    calls = []
    assert bl.ensure_lines("tp", runner=lambda cmd: calls.append(cmd) or 0) is True and calls


def test_takes_guard_skips_when_fresh_or_no_script(tmp_path, monkeypatch):
    sd = _topic(tmp_path, monkeypatch)
    future = time.time() + 3600
    for c in ("ch01", "ch02"):
        os.utime(sd / f"{c}.json", (future, future))
    assert bl.ensure_lines("tp", runner=lambda cmd: pytest.fail("must not run")) is False
    (sd / "script.md").unlink()
    (sd / "ch02.json").unlink()
    assert bl.ensure_lines("tp", runner=lambda cmd: pytest.fail("must not run")) is False


def test_takes_guard_stops_when_script_lines_fails(tmp_path, monkeypatch):
    _topic(tmp_path, monkeypatch, have=())
    with pytest.raises(SystemExit):
        bl.ensure_lines("tp", runner=lambda cmd: 1)


def test_do_takes_calls_guard_first(monkeypatch):
    seen = []
    monkeypatch.setattr(bl, "ensure_lines", lambda t: seen.append(t))
    monkeypatch.setattr(bl, "load", lambda t: (_ for _ in ()).throw(RuntimeError("stop")))
    with pytest.raises(RuntimeError):
        bl.do_takes("tp")
    assert seen == ["tp"]


def test_resolve_waitlog_bare_name_goes_to_logdir(tmp_path):
    J = jobs
    assert J.resolve_waitlog("job_a.log", tmp_path) == str(tmp_path / "job_a.log")
    assert J.resolve_waitlog("a", tmp_path) == str(tmp_path / "job_a.log")
    full = str(tmp_path / "x" / "job_b.log")
    assert J.resolve_waitlog(full, tmp_path) == full

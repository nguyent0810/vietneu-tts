"""tools/runners/*.ps1: log format DONE/FAIL and the wait rules of run_after.ps1."""
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

RUNNERS = Path(__file__).resolve().parents[1] / "tools" / "runners"
POWERSHELL = shutil.which("powershell")
pytestmark = pytest.mark.skipif(POWERSHELL is None, reason="powershell not installed")


def _cmd(script, tmp_path, **params):
    cmd = [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(RUNNERS / script),
           "-logdir", str(tmp_path / "logs"), "-workdir", str(tmp_path), "-python", sys.executable]
    for key, value in params.items():
        cmd += [f"-{key}", str(value)]
    return cmd


def _steps(tmp_path):
    (tmp_path / "ok.py").write_text("print(1)\n", encoding="utf-8")
    (tmp_path / "bad.py").write_text("import sys\nprint('boom')\nsys.exit(3)\n", encoding="utf-8")
    (tmp_path / "never.py").write_text("open('never.txt', 'w').close()\n", encoding="utf-8")


def _log(tmp_path, name):
    return tmp_path / "logs" / f"job_{name}.log"


def _lines(path):
    return path.read_text(encoding="utf-8-sig").splitlines()


def _waiting(path):
    """run_after writes a WAITING log (for jobs.py) and runs nothing until the waited job ends."""
    lines = _lines(path)
    return lines[0].startswith("WAITING ") and not any(l.startswith(("START", "DONE", "FAIL")) for l in lines)


def test_run_seq_writes_start_steps_exit_done(tmp_path):
    _steps(tmp_path)
    done = subprocess.run(_cmd("run_seq.ps1", tmp_path, name="ok", stepstr="ok.py;ok.py"), timeout=120)
    lines = _lines(_log(tmp_path, "ok"))
    assert done.returncode == 0
    assert lines[0].startswith("START ")
    assert [line for line in lines if line.startswith("== ")][0].startswith("== ok.py  ")
    assert lines.count("exit 0") == 2
    assert "1" in lines
    assert lines[-1].startswith("DONE ")


def test_run_seq_stops_at_the_first_failing_step(tmp_path):
    _steps(tmp_path)
    done = subprocess.run(_cmd("run_seq.ps1", tmp_path, name="bad", stepstr="ok.py;bad.py;never.py"), timeout=120)
    lines = _lines(_log(tmp_path, "bad"))
    assert done.returncode == 1
    assert "boom" in lines and "exit 3" in lines
    assert lines[-1].startswith("FAIL")
    assert not any(line.startswith("DONE") for line in lines)
    assert not (tmp_path / "never.txt").exists()


def test_run_after_waits_while_the_log_is_missing(tmp_path):
    _steps(tmp_path)
    waitlog = tmp_path / "logs" / "job_first.log"
    proc = subprocess.Popen(_cmd("run_after.ps1", tmp_path, waitlog=waitlog, name="second", stepstr="ok.py", poll=1))
    try:
        time.sleep(3)
        assert proc.poll() is None
        assert _waiting(_log(tmp_path, "second"))  # missing log is "not started", not "finished"

        waitlog.parent.mkdir(parents=True, exist_ok=True)
        waitlog.write_text("START x\n== step\n", encoding="utf-8")
        time.sleep(3)
        assert proc.poll() is None
        assert _waiting(_log(tmp_path, "second"))  # a running job has no DONE/FAIL line yet

        waitlog.write_text("START x\n== step\nexit 0\nDONE x\n", encoding="utf-8")
        assert proc.wait(timeout=60) == 0
    finally:
        if proc.poll() is None:
            proc.kill()
    assert _lines(_log(tmp_path, "second"))[-1].startswith("DONE ")


def test_run_after_runs_after_a_failed_job_and_reports_its_own_failure(tmp_path):
    _steps(tmp_path)
    waitlog = tmp_path / "first.log"
    waitlog.write_text("START x\nexit 1\nFAIL\n", encoding="utf-8")
    done = subprocess.run(_cmd("run_after.ps1", tmp_path, waitlog=waitlog, name="third", stepstr="bad.py", poll=1),
                          timeout=120)
    assert done.returncode == 1
    assert _lines(_log(tmp_path, "third"))[-1].startswith("FAIL")


def test_run_after_waitpid_waits_for_the_process_to_exit(tmp_path):
    _steps(tmp_path)
    sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
    proc = subprocess.Popen(_cmd("run_after.ps1", tmp_path, waitpid=sleeper.pid, name="fourth", stepstr="ok.py", poll=1))
    try:
        time.sleep(3)
        assert proc.poll() is None
        assert _waiting(_log(tmp_path, "fourth"))
        sleeper.kill()
        sleeper.wait(timeout=30)
        assert proc.wait(timeout=60) == 0
    finally:
        for running in (sleeper, proc):
            if running.poll() is None:
                running.kill()
    assert _lines(_log(tmp_path, "fourth"))[-1].startswith("DONE ")

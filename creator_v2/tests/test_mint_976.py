"""#976: mint_render/mint_final ghi log dạng run_seq trên node và dừng khi pull hỏng; mint_wait_idle tách mã thoát;
mọi ssh/scp đóng stdin. Chuỗi lệnh sinh ra được chạy THẬT bằng `sh` cục bộ với `git`/python giả (không ssh)."""
import importlib.util
import os
import shutil
import stat
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(rel, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mr = _load("tools/lead/mint_render.py", "mint_render_976")
mf = _load("tools/lead/mint_final.py", "mint_final_976")
mw = _load("tools/lead/mint_wait_idle.py", "mint_wait_976")
pm = _load("tools/lead/mint_push_mix.py", "mint_push_976")
jobs = _load("tools/runners/jobs.py", "jobs_mint_976")

SH = shutil.which("sh")
UTF8 = dict(text=True, encoding="utf-8", errors="replace")   # đầu ra của node là UTF-8; không dựa vào bảng mã mặc định của máy chạy test
needs_sh = pytest.mark.skipif(not (SH and shutil.which("nice") and shutil.which("nohup")),
                              reason="thiếu sh/nice/nohup để chạy chuỗi lệnh của node")


def _cp(out="", rc=0):
    return subprocess.CompletedProcess([], rc, stdout=out, stderr="")


def _exe(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def _fake_node(tmp_path, git_rc=0, fail_step=None, final_text="final.mp4 12 phút"):
    """HOME giả có repo `repo`, .venv/bin/python giả và `git` giả đứng đầu PATH."""
    home = tmp_path / "home"
    _exe(home / "repo/.venv/bin/python",
         '#!/bin/sh\necho "python $@" >> "$HOME/calls.txt"\n'
         f'case "$*" in *" {fail_step}"*) echo boom; exit 1;; esac\n'
         f'case "$*" in *final*) echo "{final_text}";; esac\nexit 0\n')
    _exe(tmp_path / "bin/git", f"#!/bin/sh\nexit {git_rc}\n")
    env = dict(os.environ, HOME=home.as_posix(), PATH=(tmp_path / "bin").as_posix() + os.pathsep + os.environ["PATH"])
    return home, env


def _wait_end(logfile, secs=120):
    end = time.time() + secs
    while time.time() < end:
        t = logfile.read_text(encoding="utf-8") if logfile.exists() else ""
        if "\nDONE" in t or "\nFAIL" in t:
            return t
        time.sleep(0.2)
    raise AssertionError("log node không có DONE/FAIL: " + (logfile.read_text(encoding="utf-8", errors="replace") if logfile.exists() else "không có log"))


def _state(logfile):
    info = jobs.parse_log(logfile)
    return jobs.classify(info, False, None), info


# ---------------------------------------------------------------- mint_render
def test_render_command_stops_when_pull_fails_by_construction():
    cmd = mr.remote_command(["abc"])
    pull = cmd.index("if ! git pull -q --ff-only")
    assert "pullfail" in cmd[pull:cmd.index("nohup")] and "exit 1" in cmd[pull:cmd.index("nohup")]
    assert "git pull -q --ff-only; nohup" not in cmd and "ff-only; nohup" not in cmd   # không còn dạng nối bằng dấu ; làm chuỗi chạy tiếp trên mã cũ
    for word in ('KIND seq', "STEPS", "PID $$", "DONE", "FAIL", "START"):
        assert word in cmd


@needs_sh
def test_render_runs_chain_and_logs_in_run_seq_format(tmp_path, monkeypatch):
    home, env = _fake_node(tmp_path)
    monkeypatch.setattr(mr, "REMOTE_DIR", "repo")
    r = subprocess.run([SH, "-c", mr.remote_command(["abc"])], cwd=home, env=env, capture_output=True, timeout=60, **UTF8)
    assert "started" in r.stdout, r.stderr
    log = home / "lead/job_render-abc.log"
    text = _wait_end(log)
    st, info = _state(log)
    assert st == "DONE" and info["steps"] and len(info["steps"]) == 3 and info["done"] == 3 and info["kind"] == "seq"
    assert (home / "render_abc.log").exists()   # log đầy đủ cũ vẫn có


@needs_sh
def test_render_step_failure_gives_fail_and_stops(tmp_path, monkeypatch):
    home, env = _fake_node(tmp_path, fail_step="render")
    monkeypatch.setattr(mr, "REMOTE_DIR", "repo")
    subprocess.run([SH, "-c", mr.remote_command(["abc"])], cwd=home, env=env, capture_output=True, timeout=60, **UTF8)
    log = home / "lead/job_render-abc.log"
    _wait_end(log)
    st, info = _state(log)
    assert st == "FAIL" and info["done"] == 1
    assert "final" not in (home / "calls.txt").read_text(encoding="utf-8")   # bước sau lỗi không chạy


@needs_sh
def test_render_pull_failure_runs_nothing_and_logs_fail(tmp_path, monkeypatch):
    home, env = _fake_node(tmp_path, git_rc=1)
    monkeypatch.setattr(mr, "REMOTE_DIR", "repo")
    r = subprocess.run([SH, "-c", mr.remote_command(["abc"])], cwd=home, env=env, capture_output=True, timeout=60, **UTF8)
    assert "pullfail" in r.stdout and "started" not in r.stdout
    assert not (home / "calls.txt").exists()   # không có bước dựng nào chạy
    st, _ = _state(home / "lead/job_render-abc.log")
    assert st == "FAIL"


def test_render_run_codes_and_stdin_closed():
    seen = {}

    def runner(cmd, **kw):
        seen.update(cmd=cmd, kw=kw)
        return _cp("started\n")

    assert mr.run(["abc"], "mint", runner)[0] == 0
    assert seen["kw"]["stdin"] is subprocess.DEVNULL and seen["cmd"][:2] == ["ssh", "-n"]
    assert seen["kw"]["encoding"] == "utf-8" and seen["kw"]["errors"] == "replace"   # không dựa vào bảng mã mặc định của máy gọi
    code, _, err = mr.run(["abc"], "mint", lambda c, **k: _cp("pullfail\n", 1))
    assert code == 1 and "pull" in err
    assert mr.run(["abc"], "mint", lambda c, **k: _cp("", 0))[0] == 1
    assert mr.run(["a b; rm"], "mint", runner)[0] == 2


# ---------------------------------------------------------------- mint_final
def test_final_runner_gets_closed_stdin_and_judge_unchanged():
    seen = {}

    def runner(cmd, **kw):
        seen.update(kw=kw, cmd=cmd)
        return _cp("RC=0\n---REFUSE---\n---TAIL---\nfinal.mp4 12 phút\n")

    assert mf.run("t", False, "mint", runner)[0] == 0
    assert seen["kw"]["stdin"] is subprocess.DEVNULL and seen["cmd"][1] == "mint"
    for marker in ("RC=$rc", "---REFUSE---", "---TAIL---", "KHÔNG CÓ LOG", "---FINAL---"):
        assert marker in mf.remote_command("t", True)


@needs_sh
@pytest.mark.parametrize("final_text,expect", [("final.mp4 12 phút", "DONE"), ("Traceback boom", "FAIL")])
def test_final_remote_chain_logs_done_or_fail(tmp_path, monkeypatch, final_text, expect):
    home, env = _fake_node(tmp_path, final_text=final_text)
    cmd = mf.remote_command("abc", True, "repo")
    r = subprocess.run([SH, "-c", cmd], cwd=home, env=env, capture_output=True, timeout=60, **UTF8)
    st, info = _state(home / "lead/job_final-abc.log")
    assert st == expect and len(info["steps"]) == 2
    code, _ = mf.judge(r.stdout)
    assert code == (0 if expect == "DONE" else 1)


def _qa_lines_after_final(n_red: int) -> list[str]:
    """Các dòng mà lượt QA kỹ thuật (#979) in SAU dòng final.mp4, lấy từ chính qa_tech để không lệch định dạng."""
    import sys
    sys.path.insert(0, str(ROOT / "motion" / "long"))
    import qa_tech as Q
    items = [{"kind": "black", "level": Q.LEVEL_RED, "excused": False, "start": 10.0 * i, "end": 10.0 * i + 3, "duration": 3.0,
              "chapter": "ch01", "scene_index": i, "scene_type": "photo"} for i in range(n_red)]
    rep = {"status": "ok", "items": items, "summary": Q.summarize(items), "elapsed_s": 41.2}
    lines: list[str] = []
    Q.run_after_final("abc", ROOT, env={}, printer=lines.append, scanner=lambda *a, **k: rep)
    return lines


@needs_sh
def test_final_remote_chain_ok_when_qa_lines_push_final_line_out_of_tail(tmp_path):
    """Soát PR #993: final tốt nhưng qa_tech in 6 dòng sau dòng final.mp4. `tail -n 5` không còn dòng ấy; mục FINAL vẫn tìm ra."""
    qa = _qa_lines_after_final(4)
    assert len(qa) == 6
    home, env = _fake_node(tmp_path, final_text="\n".join(["final.mp4 12 phút"] + qa))
    r = subprocess.run([SH, "-c", mf.remote_command("abc", True, "repo")], cwd=home, env=env, capture_output=True, timeout=60, **UTF8)
    tail = r.stdout.split("---TAIL---", 1)[1].split("---FINAL---", 1)[0]
    assert "phút" not in tail and "qa_tech đỏ" in tail, r.stdout      # đúng tình huống lỗi: 5 dòng cuối toàn dòng qa_tech
    code, why = mf.judge(r.stdout)
    assert code == 0 and "final.mp4 12 phút" in why and "qa_tech: 4 đỏ" in why, (why, r.stdout, r.stderr)
    assert _state(home / "lead/job_final-abc.log")[0] == "DONE"


# ---------------------------------------------------------------- mint_wait_idle
def test_wait_idle_exit_codes():
    nosleep = lambda s: None
    assert mw.wait("h", 0.05, lambda c, **k: _cp("idle\n"), nosleep) == 0
    assert mw.wait("h", 0.01, lambda c, **k: _cp("busy\n"), nosleep) == 1
    assert mw.wait("h", 0.01, lambda c, **k: _cp("", 255), nosleep) == 2

    def boom(c, **k):
        raise subprocess.TimeoutExpired(c, 1)

    assert mw.wait("h", 0.01, boom, nosleep) == 2


def test_wait_idle_recovers_after_failures_and_closes_stdin():
    answers = iter([_cp("", 255), _cp("busy\n"), _cp("idle\n")])
    seen = []

    def runner(c, **k):
        seen.append(k)
        return next(answers)

    assert mw.wait("h", 1, runner, lambda s: None) == 0
    assert all(k["stdin"] is subprocess.DEVNULL and k["encoding"] == "utf-8" for k in seen)


# ---------------------------------------------------------------- scp
def test_push_mix_scp_stdin_closed(tmp_path, monkeypatch):
    f = tmp_path / "output/long/t/ch01/mix.wav"
    f.parent.mkdir(parents=True)
    f.write_bytes(b"x")
    monkeypatch.setattr(pm, "ROOT", tmp_path)
    real_collect = pm.collect
    monkeypatch.setattr(pm, "collect", lambda topic: real_collect(topic, tmp_path))
    seen = []
    monkeypatch.setattr(pm.subprocess, "run", lambda cmd, **k: seen.append((cmd, k)) or _cp())
    assert pm.main(["t", "--host", "h"]) == 0
    assert seen and seen[0][0][0] == "scp" and seen[0][1]["stdin"] is subprocess.DEVNULL

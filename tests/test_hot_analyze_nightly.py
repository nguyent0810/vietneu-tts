"""deploy/macserver/hot_nightly.sh + requirements của tools/hot_analyze. Không mạng: git, rsync và python của venv đều
là stub trong thư mục tạm."""
from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "deploy" / "macserver" / "hot_nightly.sh"
BASH = shutil.which("bash")
pytestmark = pytest.mark.skipif(BASH is None, reason="không có bash")


def test_script_is_valid_bash():
    proc = subprocess.run([BASH, "-n", str(SCRIPT)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


def test_script_has_no_hardcoded_host_ip_or_home_path():
    text = SCRIPT.read_text(encoding="utf-8")
    assert not re.search(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", text)
    assert "/home/" not in text and "/Users/" not in text
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)                 # không email / user@máy cố định
    assert "${HOT_INBOX_HOST" in text and "\nset -u\n" in text and "\nset -e" not in text
    assert "--include='*.json' --include='*.md' --exclude='*'" in text and "BatchMode=yes" in text


def test_numpy_pin_is_compatible_with_opencv():
    pins = dict(re.findall(r"^([A-Za-z0-9_.-]+)==([0-9.]+)", (ROOT / "tools/hot_analyze/requirements.txt").read_text(),
                           re.M))
    assert pins["opencv-python-headless"] == "4.12.0.88"
    major, minor = (int(x) for x in pins["numpy"].split(".")[:2])
    assert (major, minor) >= (2, 0) and (major, minor) < (2, 3)          # opencv 4.12.0.88: numpy>=2,<2.3.0


def _exe(path: Path, body: str) -> None:
    path.write_text("#!/usr/bin/env bash\n" + body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


@pytest.fixture
def box(tmp_path):
    home = tmp_path / "home"
    repo = home / "vietneu-tts"
    for day in ("2026-12-12", "2026-12-13"):
        d = repo / "docs" / "intel" / "daily" / "2026" / "12"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{day}.json").write_text("{}", encoding="utf-8")
    (repo / "docs" / "intel" / "daily" / "2026" / "12" / "README.json").write_text("{}", encoding="utf-8")
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    calls = tmp_path / "calls.txt"
    _exe(stubs / "git", f'echo "git $*" >> "{calls}"; echo "Already up to date."\n')
    _exe(stubs / "rsync", f'echo "rsync $*" >> "{calls}"; exit "${{STUB_RSYNC_RC:-0}}"\n')
    venv = home / "hot" / "venv" / "bin"
    venv.mkdir(parents=True)
    _exe(venv / "python", f'echo "python $* WHISPER=$HOT_ANALYZE_WHISPER_DIR PATH0=${{PATH%%:*}}" >> "{calls}"\n'
                          'out=""; day=""\n'
                          'while [ $# -gt 0 ]; do case "$1" in --out) out="$2";; --date) day="$2";; esac; shift; done\n'
                          'mkdir -p "$out/$day/videos"; echo "{}" > "$out/$day/summary.json"\n'
                          'exit "${STUB_PY_RC:-0}"\n')
    env = {"HOME": str(home), "PATH": f"{stubs}:/usr/bin:/bin", "HOT_INBOX_HOST": "research.invalid"}
    return {"home": home, "env": env, "calls": calls, "out": home / "hot_out", "venv": venv.parent}


def run(box, **extra) -> subprocess.CompletedProcess:
    return subprocess.run([BASH, str(SCRIPT)], env={**box["env"], **extra}, capture_output=True, text=True, timeout=60)


def test_nightly_picks_newest_intel_and_pushes_only_that_day(box):
    proc = run(box)
    assert proc.returncode == 0, proc.stderr
    calls = box["calls"].read_text()
    assert "git pull --ff-only" in calls
    assert "python -m tools.hot_analyze run --date 2026-12-13 --intel-json" in calls
    assert "docs/intel/daily/2026/12/2026-12-13.json" in calls and f"--out {box['out']}" in calls
    assert f"WHISPER={box['home']}/.cache/hot_analyze/whisper" in calls and f"PATH0={box['venv']}/bin" in calls
    assert (f"rsync -a --include=*/ --include=*.json --include=*.md --exclude=* -e ssh -i {box['home']}/.ssh/hot_to_oracle "
            f"-o BatchMode=yes {box['out']}/2026-12-13/ intel@research.invalid:2026-12-13/") in calls
    log = (box["out"] / "logs" / "2026-12-13.log").read_text()
    assert "hot_analyze rc=0" in log and "rsync rc=0" in log


def test_nightly_blocked_by_bot_leaves_marker_and_passes_code(box):
    proc = run(box, STUB_PY_RC="3")
    assert proc.returncode == 3
    assert (box["out"] / "logs" / "2026-12-13.blocked_by_bot").is_file()
    assert "rsync" in box["calls"].read_text()                          # status blocked vẫn được đẩy cho bản tin


def test_nightly_push_failure_is_exit_4(box):
    assert run(box, STUB_RSYNC_RC="12").returncode == 4


def test_nightly_reads_host_from_env_file_without_executing_it(box, tmp_path):
    cfg = box["home"] / ".config" / "hot"
    cfg.mkdir(parents=True)
    canary = tmp_path / "pwned"
    (cfg / "env").write_text(f"# mẫu\nHOT_INBOX_HOST=\"inbox.invalid\"\ntouch {canary}\nOTHER=$(touch {canary})\n",
                             encoding="utf-8")
    env = dict(box["env"])
    env.pop("HOT_INBOX_HOST")
    proc = subprocess.run([BASH, str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert "intel@inbox.invalid:2026-12-13/" in box["calls"].read_text() and not canary.exists()


def test_nightly_without_host_does_not_push(box):
    env = dict(box["env"])
    env.pop("HOT_INBOX_HOST")
    proc = subprocess.run([BASH, str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 6 and "rsync" not in box["calls"].read_text()


def test_nightly_single_instance(box):
    out = box["out"]
    (out / "logs").mkdir(parents=True)
    if shutil.which("flock"):
        holder = subprocess.Popen(["flock", str(out / ".hot_nightly.lock"), "sleep", "5"])
        try:
            import time
            time.sleep(0.3)
            assert run(box).returncode == 0
        finally:
            holder.kill()
    else:
        (out / ".hot_nightly.lock.d").mkdir()
        assert run(box).returncode == 0
    assert not box["calls"].exists() or "hot_analyze" not in box["calls"].read_text()
    assert "đang có bản khác chạy" in (out / "logs" / "lock.log").read_text()


def test_nightly_without_venv_exits_5(box):
    shutil.rmtree(box["venv"])
    assert run(box).returncode == 5
    assert "thiếu venv" in (box["out"] / "logs" / "2026-12-13.log").read_text()
    assert "rsync" not in (box["calls"].read_text() if box["calls"].exists() else "")


@pytest.mark.parametrize("status,code", [("ok", 0), ("partial", 0), ("blocked_by_bot", 3)])
def test_nightly_rerun_does_not_overwrite_finished_day(box, status, code):
    day = box["out"] / "2026-12-13"
    day.mkdir(parents=True)
    good = '{\n "schema_version": 1,\n "date": "2026-12-13",\n "status": "%s",\n "videos": []\n}' % status
    (day / "summary.json").write_text(good, encoding="utf-8")
    proc = run(box)
    assert proc.returncode == code
    calls = box["calls"].read_text()
    assert "tools.hot_analyze" not in calls and "rsync" in calls          # chỉ đẩy lại, không chạy lại phân tích
    assert (day / "summary.json").read_text() == good


def test_nightly_reruns_day_that_was_not_finished(box):
    day = box["out"] / "2026-12-13"
    day.mkdir(parents=True)
    (day / "summary.json").write_text('{"status": "no_input"}', encoding="utf-8")
    assert run(box).returncode == 0
    assert "tools.hot_analyze run --date 2026-12-13" in box["calls"].read_text()


def test_nightly_without_intel_json_exits_5(box):
    shutil.rmtree(box["home"] / "vietneu-tts" / "docs")
    assert run(box).returncode == 5
    assert os.listdir(box["out"] / "logs")

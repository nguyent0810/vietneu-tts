"""ssh/scp helpers: stdin=DEVNULL + timeout, TimeoutExpired -> RuntimeError (no network)."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "ops"))
import _macssh  # noqa: E402


class _R:
    returncode = 0
    stdout = b"ok"
    stderr = b""


def _capture(monkeypatch):
    calls = []

    def fake(cmd, **kw):
        calls.append((cmd, kw))
        return _R()

    monkeypatch.setattr(subprocess, "run", fake)
    return calls


def test_ssh_devnull_and_timeout(monkeypatch):
    calls = _capture(monkeypatch)
    _macssh.ssh("true")
    cmd, kw = calls[0]
    assert kw["stdin"] is subprocess.DEVNULL and kw["timeout"] == 300
    assert "ServerAliveCountMax=4" in cmd


def test_ssh_with_input_keeps_input(monkeypatch):
    calls = _capture(monkeypatch)
    _macssh.ssh("cat", stdin="x", timeout=5)
    kw = calls[0][1]
    assert kw["input"] == b"x" and "stdin" not in kw and kw["timeout"] == 5


def test_scp_devnull_and_timeout(monkeypatch, tmp_path):
    calls = _capture(monkeypatch)
    (tmp_path / "a.bin").write_bytes(b"1")
    _macssh.scp_to(["a.bin"], "d", tmp_path)
    _macssh.scp_from("d/x", tmp_path / "out")
    for _, kw in calls:
        assert kw["stdin"] is subprocess.DEVNULL and kw["timeout"] >= 600


def test_timeout_becomes_runtimeerror(monkeypatch):
    def boom(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])

    monkeypatch.setattr(subprocess, "run", boom)
    with pytest.raises(RuntimeError, match="quá"):
        _macssh.ssh("true", timeout=1)

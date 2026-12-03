import os

from factory import proc_tune


def test_tune_process_noop_off_windows(monkeypatch):
    monkeypatch.setattr(proc_tune.os, "name", "posix")
    assert proc_tune.tune_process() is False


def test_tune_process_never_raises():
    assert proc_tune.tune_process() in (True, False)
    assert os.name  # sanity

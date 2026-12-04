"""Start-generation precondition wait, SubmitBlocked retry with reload, and the limit exit code. Offline mocks."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from webauto import flow


class Loc:
    def __init__(self, page, sel):
        self.page, self.sel, self.first = page, sel, self

    def count(self):
        if self.sel.startswith(flow.SUBMIT):
            return 1 if self.page.enabled() else 0
        return 0

    def click(self, **kw):
        pass

    def inner_text(self):
        return self.page.text


class FakePage:
    def __init__(self, enable_after=0, limit=False, type_works=True):
        self.text, self.polls, self.enable_after = "", 0, enable_after
        self.limit, self.type_works, self.clicked = limit, type_works, False
        self.keyboard = self

    def press(self, k):
        if k == "Delete":
            self.text = ""

    def insert_text(self, t):
        if self.type_works:
            self.text = t

    def locator(self, sel):
        return Loc(self, sel)

    def enabled(self):
        self.polls += 1
        return bool(self.text) and self.polls > self.enable_after

    def wait_for_timeout(self, ms):
        pass

    def evaluate(self, js):
        return True

    def click(self, sel):
        self.clicked = True

    def get_by_text(self, rx):
        page = self
        return type("T", (), {"count": lambda s: 1 if page.limit else 0})()


def test_waits_for_button_then_clicks(monkeypatch):
    monkeypatch.setattr(flow, "limit_reached", lambda p: p.limit)
    p = FakePage(enable_after=3)
    flow.submit_agent_prompt(p, "hello", wait_s=30)
    assert p.clicked and p.text == "hello"


def test_disabled_raises_submit_blocked_with_diagnostics(monkeypatch):
    monkeypatch.setattr(flow, "limit_reached", lambda p: False)
    p = FakePage(type_works=False)
    with pytest.raises(flow.SubmitBlocked, match="prompt_chars=0"):
        flow.submit_agent_prompt(p, "hello", wait_s=0)
    assert not p.clicked


def test_limit_message_raises_limit_reached(monkeypatch):
    monkeypatch.setattr(flow, "limit_reached", lambda p: p.limit)
    with pytest.raises(flow.LimitReached):
        flow.submit_agent_prompt(FakePage(limit=True), "hello", wait_s=5)


def test_limit_regex_covers_usage_messages():
    for t in ("You've reached your daily limit", "Daily limit reached", "You are out of credits", "Not enough credits"):
        assert flow.LIMIT_RE.search(t), t


def test_retry_backoff_and_recover(monkeypatch, tmp_path):
    sleeps, saved, recovered = [], [], []
    monkeypatch.setattr(flow.time, "sleep", sleeps.append)
    monkeypatch.setattr(flow, "save_fail_artifacts", lambda page, out, name: saved.append(name))
    calls = {"n": 0}

    def run():
        calls["n"] += 1
        if calls["n"] < 3:
            raise flow.SubmitBlocked("disabled")
        return ["clip"]

    got = flow.generate_shot_with_retry(None, tmp_path, "s1", run, lambda: recovered.append(1))
    assert got == ["clip"] and sleeps == [30, 60] and len(recovered) == 2 and saved == ["s1", "s1"]


def test_retry_gives_up_after_three(monkeypatch, tmp_path):
    sleeps = []
    monkeypatch.setattr(flow.time, "sleep", sleeps.append)
    monkeypatch.setattr(flow, "save_fail_artifacts", lambda *a: None)

    def run():
        raise flow.SubmitBlocked("disabled")

    with pytest.raises(flow.SubmitBlocked):
        flow.generate_shot_with_retry(None, tmp_path, "s1", run, lambda: None)
    assert sleeps == [30, 60, 120]


def test_limit_not_retried(monkeypatch, tmp_path):
    monkeypatch.setattr(flow.time, "sleep", lambda s: pytest.fail("slept"))

    def run():
        raise flow.LimitReached("limit")

    with pytest.raises(flow.LimitReached):
        flow.generate_shot_with_retry(None, tmp_path, "s1", run, lambda: None)


def test_run_shots_exits_75_on_limit(monkeypatch):
    monkeypatch.setattr(flow, "parse_shots_file", lambda *a: [])
    def boom(*a, **k):
        raise flow.LimitReached("limit")
    monkeypatch.setattr(flow, "shots_generate", boom)
    a = type("A", (), dict(shots="x", ref=None, out="o", model="m", duration=8, ratio=None, res=None, quality="720p",
                           timeout=None, headless=False, session=None, strip_mark="crop", keep_raw=False,
                           max_per_project=2, purpose="p", no_still=False))()
    with pytest.raises(SystemExit) as e:
        flow._run_shots(a)
    assert e.value.code == flow.LIMIT_EXIT == 75

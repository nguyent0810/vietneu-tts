"""webauto/flow.py: mọi chỗ đóng trình duyệt phải rời trang project trước (close_context), đo 30/11/2026."""
import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from webauto import flow  # noqa: E402


class FakePage:
    def __init__(self, log, fail=False):
        self.log, self.fail, self.url = log, fail, "https://labs.google/fx/tools/flow/project/x"

    def goto(self, url, **kw):
        self.log.append(("goto", url))
        if self.fail:
            raise RuntimeError("page already closed")
        self.url = url


class FakeCtx:
    def __init__(self, log, page=None):
        self.log, self.pages = log, [page] if page else []

    def new_page(self):
        raise AssertionError("not needed")

    def close(self):
        self.log.append(("close", self.pages[0].url if self.pages else None))


def test_close_context_leaves_the_project_before_closing():
    log = []
    page = FakePage(log)
    flow.close_context(FakeCtx(log, page), page)
    assert log == [("goto", "about:blank"), ("close", "about:blank")]


def test_close_context_still_closes_when_the_page_is_gone_or_missing():
    log = []
    page = FakePage(log, fail=True)
    flow.close_context(FakeCtx(log, page), page)
    assert log[-1][0] == "close"

    log2 = []
    flow.close_context(FakeCtx(log2), None)
    assert log2 == [("close", None)]


def test_no_function_but_close_context_calls_ctx_close():
    tree = ast.parse(Path(flow.__file__).read_text(encoding="utf-8"))
    offenders = []
    for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
        for node in ast.walk(fn):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "close"
                    and isinstance(node.func.value, ast.Name) and node.func.value.id in {"ctx", "context", "browser"}
                    and fn.name != "close_context"):
                offenders.append(f"{fn.name}:{node.lineno}")
    assert offenders == []


class _FakePlaywright:
    def __enter__(self):
        return object()

    def __exit__(self, *exc):
        return False


def test_shots_generate_closes_through_close_context_when_the_batch_fails(tmp_path, monkeypatch):
    sync_api = pytest.importorskip("playwright.sync_api")
    log = []
    page = FakePage(log)
    ctx = FakeCtx(log, page)
    monkeypatch.setattr(sync_api, "sync_playwright", lambda: _FakePlaywright())
    monkeypatch.setattr(flow, "launch", lambda *a, **kw: ctx)

    def boom(*a, **kw):
        raise RuntimeError("stop here")

    # whatever shots_generate touches first on the page fails: the finally block must still leave the project
    monkeypatch.setattr(FakePage, "__getattr__", lambda self, name: boom, raising=False)
    with pytest.raises(BaseException):
        flow.shots_generate([{"name": "s01", "prompt": "a", "ref": None}], tmp_path, headless=True)
    assert log[-2:] == [("goto", "about:blank"), ("close", "about:blank")]

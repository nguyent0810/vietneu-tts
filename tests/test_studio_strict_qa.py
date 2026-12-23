"""studio --strict: QA lint/check không đạt thì thoát khác 0; không --strict thì giữ hành vi cũ."""
import sys
from pathlib import Path

import pytest

import studio

OK = {"lint": {"ok": True}, "check": {"ok": True}}


@pytest.mark.parametrize("rep,expected", [
    (OK, True),
    ({"lint": {"ok": False}, "check": {"ok": True}}, False),
    ({"lint": {"ok": True}, "check": {"ok": False}}, False),
    ({"lint": {"raw": "x"}, "check": {"ok": True}}, False),
    ({"lint": {"ok": True}}, False),
])
def test_qa_ok(rep, expected):
    assert studio.qa_ok(rep) is expected


@pytest.mark.parametrize("strict,rep,expected", [
    (True, {"lint": {"ok": False}, "check": {"ok": True}}, False),
    (False, {"lint": {"ok": False}, "check": {"ok": False}}, True),   # không --strict: như cũ
    (True, OK, True),
])
def test_qa_gate(monkeypatch, tmp_path, strict, rep, expected):
    monkeypatch.setattr(studio, "qa", lambda *a, **k: rep)
    assert studio.qa_gate(tmp_path, 10.0, [], None, strict) is expected


@pytest.mark.parametrize("built,code", [(False, 1), (True, 0), (None, 0)])
def test_main_exit_code(monkeypatch, built, code):
    monkeypatch.setattr(studio, "build", lambda *a, **k: built)
    monkeypatch.setattr(sys, "argv", ["studio.py", "build", "s.json", "--qa", "--strict"])
    assert studio.main() == code


def test_canh_bao_lint_khong_day_mat_ly_do_hong(monkeypatch, tmp_path, capsys):
    rep = {"lint": {"ok": False, "warnings": ["gsap_studio_edit_blocked"] * 40}, "check": {"ok": True},
           "overflow": {"ok": False, "at": [13.2]}}
    monkeypatch.setattr(studio, "qa", lambda *a, **k: rep)
    assert studio.qa_gate(tmp_path, 10.0, [], None, True) is False
    dong = [x for x in capsys.readouterr().out.splitlines() if "LỖI (--strict)" in x][0]
    assert "13.2" in dong and "gsap_studio_edit_blocked" not in dong

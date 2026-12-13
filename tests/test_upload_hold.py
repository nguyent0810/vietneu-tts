"""upload_bud / upload_fs bỏ qua hàng plan có hold: true (plan hoặc packaging/<id>.json). Không mạng, không YouTube."""
import json
import sys
import types

import pytest

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "tools" / "publish"))

CH = ["bud", "fs"]


def _setup(mod, monkeypatch, tmp_path, rows, sidecar=None):
    (tmp_path / "out").mkdir()
    (tmp_path / "plan_x.json").write_text(json.dumps(rows), encoding="utf-8")
    if sidecar:
        (tmp_path / "packaging").mkdir()
        for k, v in sidecar.items():
            (tmp_path / "packaging" / f"{k}.json").write_text(json.dumps(v), encoding="utf-8")
    monkeypatch.setattr(mod, "HERE", tmp_path)
    monkeypatch.setattr(mod, "OUT", tmp_path / "out")
    monkeypatch.setattr(mod, "LEDGER", tmp_path / "uploaded.json")
    monkeypatch.setitem(sys.modules, "hf_coverage", types.SimpleNamespace(occupied_slots=lambda c: set()))
    monkeypatch.setattr(sys, "argv", ["x", "--confirm"])
    calls = []

    def boom(*a, **k):
        calls.append(a)
        raise AssertionError("không được gọi upload_short cho bài hold")
    monkeypatch.setattr(mod, "upload_short", boom)
    return calls


def _row(i, **kw):
    return {"id": i, "day": "2099-01-01", "slot": "02:00", "style": "s", "title": "t", "tags": [], "lane": None, **kw}


@pytest.mark.parametrize("ch", CH)
def test_skip_held_helper(ch):
    mod = __import__(f"upload_{ch}")
    assert mod.skip_held({"hold": True}) and mod.skip_held({"hold": "chờ duyệt"})
    assert not mod.skip_held({}) and not mod.skip_held({"hold": False})


@pytest.mark.parametrize("ch", CH)
@pytest.mark.parametrize("where", ["plan", "sidecar"])
def test_main_skips_hold(ch, where, monkeypatch, tmp_path, capsys):
    mod = __import__(f"upload_{ch}")
    if where == "plan":
        calls = _setup(mod, monkeypatch, tmp_path, [_row("h1", hold=True)])
    else:
        calls = _setup(mod, monkeypatch, tmp_path, [_row("h1")], sidecar={"h1": {"hold": True}})
    try:
        rc = mod.main()
    except AssertionError:
        raise
    out = capsys.readouterr()
    assert not calls
    assert "GIỮ h1" in out.out
    assert rc == 0  # hàng giữ không bị tính là "thiếu video"


@pytest.mark.parametrize("ch", CH)
def test_non_held_missing_mp4_still_fails(ch, monkeypatch, tmp_path, capsys):
    mod = __import__(f"upload_{ch}")
    calls = _setup(mod, monkeypatch, tmp_path, [_row("n1"), _row("h1", hold=True)])
    rc = mod.main()
    err = capsys.readouterr().err
    assert rc != 0 and "n1" in err and "h1" not in err
    assert not calls

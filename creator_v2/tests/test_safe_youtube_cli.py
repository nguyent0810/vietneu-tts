"""D10: playlists.py / unschedule.py (long) / publish_long.py không ghi YouTube khi -h, lệnh lạ, thiếu --apply."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT / "scripts"), str(ROOT)]
import playlists as PLS  # noqa: E402
import publish_long as PL  # noqa: E402


def test_playlists_documented_commands_parse():
    assert PLS.parse_args([]).cmd == "plan"
    assert PLS.parse_args(["plan"]).cmd == "plan"
    a = PLS.parse_args(["sync", "--channel", "CK"])
    assert (a.cmd, a.channel) == ("sync", "CK")
    assert PLS.parse_args(["--channel", "CK", "sync"]).channel == "CK"
    assert PLS.parse_args(["plan", "--channel", "MIM"]).channel == "MIM"
    assert PLS.parse_args(["sync"]).channel is None


@pytest.mark.parametrize("argv", [["-h"], ["--help"], ["synk"], ["delete"], ["sync", "--bogus"]])
def test_playlists_unknown_or_help_exits_without_api(argv, monkeypatch):
    monkeypatch.setattr(PLS, "load", lambda: pytest.fail("không được chạm dữ liệu"))
    with pytest.raises(SystemExit):
        PLS.main(argv)


def test_playlists_plan_never_calls_api(monkeypatch, capsys):
    monkeypatch.setattr(PLS, "load", lambda: {"CK": {"a": {"title": "T", "desc": "d", "topics": [], "id": None}}})
    monkeypatch.setattr(PLS, "ensure", lambda *a, **k: pytest.fail("ghi API"))
    PLS.main(["plan"])
    assert "CK/a" in capsys.readouterr().out


def _run_unschedule(monkeypatch, tmp_path, argv):
    import unschedule as U
    calls = {"get": 0, "put": 0}
    (tmp_path / "output/long/t1/pub").mkdir(parents=True, exist_ok=True)
    (tmp_path / "output/long/t1/pub/result.json").write_text(json.dumps({"video_id": "V1"}), encoding="utf-8")
    monkeypatch.setattr(U, "ROOT", tmp_path)
    monkeypatch.setattr(U.channels, "creds_path", lambda ch: _Creds())
    monkeypatch.setattr(U.publish, "access_token", lambda c: "tok")

    class R:
        status_code = 200
        text = ""
        def raise_for_status(self): pass
        def json(self):
            return {"items": [{"id": "V1", "snippet": {"title": "x"}, "contentDetails": {"duration": "PT1M"},
                               "status": {"privacyStatus": "private", "publishAt": "2099-01-01T00:00:00Z"}}]}

    def get(*a, **k): calls["get"] += 1; return R()
    def put(*a, **k): calls["put"] += 1; return R()
    monkeypatch.setattr(U.requests, "get", get)
    monkeypatch.setattr(U.requests, "put", put)
    monkeypatch.setattr(sys, "argv", ["unschedule.py"] + argv)
    U.main()
    return calls


class _Creds:
    def read_text(self, encoding=None): return "{}"


def test_long_unschedule_dry_by_default(monkeypatch, tmp_path, capsys):
    for argv in (["CK", "t1"], ["CK", "t1", "--dry"]):
        assert _run_unschedule(monkeypatch, tmp_path, argv)["put"] == 0
    assert "chạy khô" in capsys.readouterr().out


def test_long_unschedule_apply_writes(monkeypatch, tmp_path):
    assert _run_unschedule(monkeypatch, tmp_path, ["CK", "t1", "--apply"])["put"] == 1


def test_long_unschedule_help_and_unknown_do_nothing(monkeypatch, tmp_path):
    assert _run_unschedule(monkeypatch, tmp_path, ["-h"]) == {"get": 0, "put": 0}
    with pytest.raises(SystemExit):
        _run_unschedule(monkeypatch, tmp_path, ["CK", "t1", "--appl"])


def test_publish_long_guard():
    ok = ["topic", "CK", "2026-12-20T10:00:00Z"]
    assert PL.argv_problem(ok) is None
    assert PL.argv_problem(ok + ["--wait", "--add-to", "PL1", "--allow-edit-published", "--no-prediction", "r", "--skip-meta-lint", "r"]) is None
    assert PL.argv_problem(ok + ["--playlist", "Tên", "mô tả", "id1"]) is None
    assert PL.argv_problem(["-h"]) == "" and PL.argv_problem(ok + ["--help"]) == ""
    assert "--bogus" in PL.argv_problem(ok + ["--bogus"])
    assert PL.argv_problem(["topic"])


def test_publish_long_main_exits_before_any_work(monkeypatch, capsys):
    monkeypatch.setattr(PL.branch_gate, "refuse", lambda *_: pytest.fail("đã chạy tiếp"))
    for argv, code in ((["-h"], 0), (["t", "CK", "x", "--bogus"], 2)):
        monkeypatch.setattr(sys, "argv", ["publish_long.py"] + argv)
        with pytest.raises(SystemExit) as e:
            PL.main()
        assert e.value.code == code
    assert "publish_long.py" in capsys.readouterr().out

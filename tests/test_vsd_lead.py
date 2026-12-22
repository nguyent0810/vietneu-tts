import importlib
import json
import os
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

LEAD = Path(__file__).resolve().parents[1] / "pipelines" / "vsd" / "lead"
NOW = datetime(2026, 12, 22, 7, 0, tzinfo=timezone.utc)


@pytest.fixture
def mods(tmp_path, monkeypatch):
    monkeypatch.setenv("VSD_REPO", str(tmp_path / "repo"))
    monkeypatch.setenv("VSD_LEAD_WORK", str(tmp_path / "lead" / "work"))
    monkeypatch.syspath_prepend(str(LEAD))
    for m in ("tool", "tick"):
        sys.modules.pop(m, None)
    tool, tick = importlib.import_module("tool"), importlib.import_module("tick")
    for d in ("autoloop", "logs", "topics", "queue/uploading"):
        (tool.VSD / d).mkdir(parents=True)
    (tool.WORK / "drafts").mkdir(parents=True)
    yield tool, tick
    for m in ("tool", "tick"):
        sys.modules.pop(m, None)


def _seed(tool, todo=20, last=None, slot=None):
    c = sqlite3.connect(tool.VSD / "autoloop" / "state.sqlite")
    c.execute("CREATE TABLE topics (id TEXT, status TEXT, updated_at TEXT, reason TEXT)")
    c.executemany("INSERT INTO topics VALUES (?,?,?,?)", [(f"t{i}", "todo", "", "") for i in range(todo)])
    c.commit()
    c.close()
    (tool.VSD / "uploaded.json").write_text(json.dumps([{"id": "a", "publish_at": (slot or max(NOW, datetime.now(timezone.utc)) + timedelta(days=5)).isoformat()}]))
    (tool.VSD / "logs" / "vsd_pipeline.jsonl").write_text(json.dumps(last or {"step": "upload", "result": "ok"}) + "\n")


def test_healthy_has_no_alarm(mods):
    tool, _ = mods
    _seed(tool)
    assert tool.status(NOW)["alarms"] == []


def test_token_stuck_dry_and_low_alarms(mods):
    tool, _ = mods
    _seed(tool, todo=0, slot=NOW + timedelta(hours=10),
          last={"step": "reconcile", "result": "deferred", "reason": "Refresh access_token thất bại: invalid_grant"})
    p = tool.VSD / "queue" / "uploading" / "al_x.json"
    p.write_text("{}")
    old = (NOW - timedelta(hours=3)).timestamp()
    os.utime(p, (old, old))
    assert [a.split(":")[0] for a in tool.status(NOW)["alarms"]] == ["TOKEN", "KẸT ĐĂNG", "LỊCH CẠN", "SẮP HẾT ĐỀ"]


def test_decide_gap_cap_and_triggers(mods):
    _, tick = mods
    ok, tok = {"alarms": []}, {"alarms": ["TOKEN: x"]}
    ago = lambda h: (NOW - timedelta(hours=h)).isoformat()  # noqa: E731
    assert tick.decide(ok, [], {}, NOW) == "lượt định kỳ 8 giờ"
    assert tick.decide(ok, [], {"runs": [ago(9)]}, NOW) == "lượt định kỳ 8 giờ"
    assert tick.decide(ok, [], {"runs": [ago(5)]}, NOW) is None
    assert tick.decide(tok, [], {"runs": [ago(1)]}, NOW) is None
    assert "TOKEN" in tick.decide(tok, [], {"runs": [ago(5)]}, NOW)
    assert tick.decide(tok, [], {"runs": [ago(5)], "alarm_kinds": ["TOKEN"]}, NOW) is None
    assert tick.decide(ok, ["f1"], {"runs": [ago(5)]}, NOW) == "có đề mới trượt"
    assert tick.decide({"alarms": ["SẮP HẾT ĐỀ: 0"]}, [], {"runs": [ago(2.9 * i + 2.5) for i in range(8)]}, NOW) is None
    assert tick.decide({"alarms": ["SẮP HẾT ĐỀ: 0"]}, [], {"runs": [ago(3 * i + 3) for i in range(8)]}, NOW)  # lượt cũ nhất vừa ra khỏi 24 giờ
    assert tick.decide(tok, [], {"runs": [ago(2)]}, NOW) and tick.decide(ok, [], {"runs": [ago(8)]}, NOW)


def test_publish_refuses_bad_name_dup_and_overwrite(mods, monkeypatch):
    tool, _ = mods
    calls = []
    monkeypatch.setattr(tool, "_pipeline", lambda *a: calls.append(a) or 0)
    (tool.VSD / "topics" / "dot01.json").write_text(json.dumps({"topics": [{"id": "su_a", "title_hint": "A"}]}))
    d = tool.WORK / "drafts" / "lead_20261222.json"
    d.write_text(json.dumps({"topics": [{"id": "su_a"}]}))
    for name in ("dot01.json", "../../x.json", "lead_20261222.json"):
        with pytest.raises(SystemExit):
            tool.publish(name)
    d.write_text(json.dumps({"topics": [{"id": "su_c"}, {"id": "su_c"}]}))
    with pytest.raises(SystemExit):
        tool.publish(d.name)
    assert [c[0] for c in calls] == ["autoloop-validate"] * 2 and not (tool.VSD / "topics" / d.name).exists()
    d.write_text(json.dumps({"topics": []}))
    with pytest.raises(SystemExit):
        tool.publish(d.name)
    (tool.VSD / "uploaded.json").write_text(json.dumps([{"id": "al_su_d"}]))
    d.write_text(json.dumps({"topics": [{"id": "su_d"}]}))
    with pytest.raises(SystemExit):
        tool.publish(d.name)
    link = d.with_name("lead_20261223.json")
    link.symlink_to(tool.VSD / "topics" / "dot01.json")
    with pytest.raises(SystemExit):
        tool.publish(link.name)
    d.write_text(json.dumps({"topics": [{"id": "su_b"}]}))
    assert tool.publish("lead_20261222.json") == 0 and calls[-1] == ("autoloop-sync",)
    with pytest.raises(SystemExit):
        tool.publish("lead_20261222.json")


def test_retry_rejects_flags_and_reports_refusal(mods, monkeypatch):
    tool, _ = mods
    calls, reply = [], ['{"code": "ok", "result": {"su_a": true}}']
    monkeypatch.setattr(tool.subprocess, "run", lambda cmd, **k: calls.append(cmd[3:]) or type(
        "R", (), {"returncode": 0, "stdout": reply[0]})())
    assert tool.main(["retry", "--force", "su_a"]) == 2 and not calls
    assert tool.main(["retry", "su_a"]) == 0 and calls == [["autoloop-retry", "su_a"]]
    reply[0] = '{"code": "ok", "result": {"su_a": false}}'
    assert tool.main(["retry", "su_a"]) == 1


def test_hold_release_roundtrip(mods):
    tool, _ = mods
    p = tool.VSD / "queue" / "rendered" / "al_x.json"
    p.parent.mkdir(parents=True)
    p.write_text("{}")
    assert tool.main(["hold", "al_x"]) == 0 and not p.exists()
    assert tool.items()["hold"] == ["rendered/al_x"]
    assert tool.main(["release", "al_x"]) == 0 and p.exists()
    assert tool.main(["hold", "../al_x"]) == 2


def test_retry_upload_only_when_absent_on_channel(mods, monkeypatch):
    tool, _ = mods
    calls = []
    monkeypatch.setattr(tool, "retry", lambda *a: calls.append(a) or 0)
    f = tool.VSD / "queue" / "failed"
    f.mkdir(parents=True)
    (f / "al_x.json").write_text("{}")
    monkeypatch.setattr(tool, "_rows", lambda q: [("x",)])
    for step, on_channel in (("render", 0), ("upload", 3), ("upload", 1)):
        (f / "al_x.log.json").write_text(json.dumps({"step": step}))
        monkeypatch.setattr(tool, "_in_repo", lambda *a, r=on_channel: r)
        with pytest.raises(SystemExit):
            tool.retry_upload("al_x")
    monkeypatch.setattr(tool, "_in_repo", lambda *a: 0)
    monkeypatch.setattr(tool, "_rows", lambda q: [])        # sổ chưa sync: chưa quét kênh, chưa retry
    with pytest.raises(SystemExit):
        tool.retry_upload("al_x")
    monkeypatch.setattr(tool, "_rows", lambda q: [("x",)])
    assert not calls and tool.retry_upload("al_x") == 0
    assert calls == [("--force", "x")]


def test_held_item_is_still_live_for_autoloop(mods):
    tool, _ = mods
    from types import SimpleNamespace

    from pipelines.vsd.auto import loop
    p = tool.VSD / "queue" / "rendered" / "al_x.json"
    p.parent.mkdir(parents=True)
    p.write_text("{}")
    tool.hold("al_x")
    assert loop._live(SimpleNamespace(queue=tool.VSD / "queue"), "al_x")
    p.write_text("{}")
    with pytest.raises(SystemExit):
        tool.release("al_x")


def test_is_error(mods):
    _, tick = mods
    assert tick.is_error("") and tick.is_error('cảnh báo\n{"is_error": true}')
    assert not tick.is_error(json.dumps({"is_error": False, "result": "a\nb"}, indent=2))
    assert not tick.is_error('[x]\n{"is_error": false, "result": "ok"}\n')


def test_main_keeps_alarm_when_claude_fails(mods, monkeypatch):
    tool, tick = mods
    _seed(tool, todo=0)
    seen = []

    def fake(rc):
        def call(reason, st):
            seen.append(json.loads((tool.WORK.parent / "state.json").read_text())["runs"])   # đã ghi trước khi gọi
            return rc
        return call
    state = lambda: json.loads((tool.WORK.parent / "state.json").read_text())  # noqa: E731
    monkeypatch.setattr(tick, "call_claude", fake(1))
    assert tick.main() == 1 and state()["alarm_kinds"] == [] and len(seen) == 1
    assert tick.main() == 0 and len(seen) == 1           # giãn cách 2 giờ
    assert "SẮP HẾT ĐỀ" in (tool.WORK.parent / "BAO_DONG.md").read_text()
    (tool.WORK.parent / "state.json").write_text("{}")
    monkeypatch.setattr(tick, "call_claude", fake(0))
    assert tick.main() == 0 and "SẮP HẾT ĐỀ" in state()["alarm_kinds"]


def test_embedded_snippets_compile_and_hide_error_text(mods, monkeypatch, tmp_path):
    tool, _ = mods
    got = []
    monkeypatch.setattr(tool.subprocess, "run", lambda cmd, **k: got.append(cmd[2]) or type("R", (), {"returncode": 0})())
    for code in (tool.ABSENT, tool.STATS):
        tool._in_repo(code, "x")
    for src in got:
        compile(src, "<s>", "exec")
        assert "str(e)" not in src


def test_new_trouble_during_run_is_not_marked_seen(mods, monkeypatch):
    tool, tick = mods
    _seed(tool, todo=0)

    def call(reason, st):
        (tool.VSD / "logs" / "vsd_pipeline.jsonl").write_text(
            json.dumps({"step": "upload", "result": "deferred", "reason": "invalid_grant"}))
        c = sqlite3.connect(tool.VSD / "autoloop" / "state.sqlite")
        c.execute("INSERT INTO topics VALUES ('moi', 'failed', '', 'x')")
        c.commit()
        c.close()
        return 0
    monkeypatch.setattr(tick, "call_claude", call)
    assert tick.main() == 0
    st = json.loads((tool.WORK.parent / "state.json").read_text())
    assert "SẮP HẾT ĐỀ" in st["alarm_kinds"] and "TOKEN" not in st["alarm_kinds"] and st["failed"] == []


def test_claude_command_is_locked_down(mods, monkeypatch):
    _, tick = mods
    got = {}

    def run(cmd, **k):
        got.update(cmd=cmd, env=k["env"])
        k["stdout"].write('{"is_error": false}')
        return type("R", (), {"returncode": 0})()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setenv("CLAUDE_CODE_SUBPROCESS_ENV_SCRUB", "1")
    monkeypatch.setattr(tick.subprocess, "run", run)
    assert tick.call_claude("thử", {"alarms": []}) == 0
    c = got["cmd"]
    assert "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB" not in got["env"]
    assert "ANTHROPIC_API_KEY" not in got["env"] and c[c.index("--permission-mode") + 1] == "dontAsk"
    assert c[c.index("--setting-sources") + 1] == "" and "Grep" not in c[c.index("--tools") + 1]


def test_items_and_release_edge_cases(mods):
    tool, _ = mods
    (tool.VSD / "uploaded.json").write_text(json.dumps([{"id": "cu"}, *({"id": f"n{i}", "uploaded_at": f"2026-12-{i:02}"} for i in range(1, 14))]))
    assert "cu" not in [r["id"] for r in tool.items()["uploaded_recent"]]
    h = tool.VSD / "queue" / "hold_lead" / "rendered" / "n1.json"
    h.parent.mkdir(parents=True)
    h.write_text("{}")
    with pytest.raises(SystemExit):
        tool.release("n1")


def test_token_alarm_survives_empty_upload_rounds(mods):
    tool, _ = mods
    _seed(tool, last={"step": "reconcile", "result": "deferred", "reason": "invalid_grant"})
    with (tool.VSD / "logs" / "vsd_pipeline.jsonl").open("a") as f:
        f.write(json.dumps({"step": "upload", "result": "empty", "reason": "no rendered item"}) + "\n" + "")
        f.write((json.dumps({"step": "render", "result": "empty"}) + "\n") * 500)
    assert [a.split(":")[0] for a in tool.status(NOW)["alarms"]] == ["TOKEN"]
    with (tool.VSD / "logs" / "vsd_pipeline.jsonl").open("a") as f:
        f.write(json.dumps({"step": "upload", "result": "ok"}) + "\n")
    assert tool.status(NOW)["alarms"] == []


def test_lock_and_timeout(mods, monkeypatch):
    import fcntl
    import subprocess
    tool, tick = mods
    _seed(tool, todo=0)

    def boom(*a, **k):
        raise subprocess.TimeoutExpired("claude", 1)
    monkeypatch.setattr(tick.subprocess, "run", boom)
    with (tool.WORK.parent / ".tick.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assert tick.main() == 0 and not (tool.WORK.parent / "state.json").exists()
    assert tick.main() == 1
    st = json.loads((tool.WORK.parent / "state.json").read_text())
    assert len(st["runs"]) == 1 and st["alarm_kinds"] == []


def test_settings_do_not_block_work_and_block_secrets():
    deny = json.loads((LEAD / "settings.json").read_text())["permissions"]["deny"]
    assert not [d for d in deny if "vsd-lead/work" in d or d.endswith("vsd-lead/*)") or d.endswith("vsd-lead/**)")]
    for x in (".config", "rock", ".ssh", ".gemini", ".claude"):
        assert f"Read(//home/ubuntu/{x}/**)" in deny
    for ch in "$`><;|&":
        assert f"Bash(*{ch}*)" in deny


def test_run_step_uses_named_units(mods, monkeypatch):
    tool, _ = mods
    got = []
    monkeypatch.setattr(tool.subprocess, "run", lambda cmd, **k: got.append(cmd) or type("R", (), {"returncode": 0})())
    assert tool.main(["run", "upload"]) == 0 and tool.main(["run", "compose"]) == 0 and tool.main(["run", "xoa"]) == 2
    assert "--unit=vsd-lead-upload" in got[0] and got[0][-1] == "next-upload" and got[1][-1] == "vsd-autoloop.service"

import fcntl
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


def _channel(tool, rows, at=None):
    (tool.VSD / "kenh_da_dang.json").write_text(json.dumps({"at": (at or datetime.now(timezone.utc)).isoformat(), "rows": rows}))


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
    _channel(tool, [])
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
    assert tick.decide({"alarms": ["SẮP HẾT ĐỀ: 0"]}, [], {"runs": [ago(2.9 * i + 2.5) for i in range(8)]}, NOW)     # trần cũ 8 lượt
    assert tick.decide({"alarms": ["SẮP HẾT ĐỀ: 0"]}, [], {"runs": [ago(1.9 * i + 2.5) for i in range(12)]}, NOW) is None
    assert tick.decide({"alarms": ["SẮP HẾT ĐỀ: 0"]}, [], {"runs": [ago(2 * i + 2) for i in range(12)]}, NOW)  # lượt cũ nhất vừa ra khỏi 24 giờ
    assert tick.decide(tok, [], {"runs": [ago(2)]}, NOW) and tick.decide(ok, [], {"runs": [ago(8)]}, NOW)


def test_lead_note_wakes_the_agent_once(mods, monkeypatch):
    """25/12: Lead ghi góp ý lúc agent vừa nghỉ, hôm đó đã nộp đủ bài nên máy nằm im tới lượt 8 giờ."""
    tool, tick = mods
    ago = lambda h: (NOW - timedelta(hours=h)).isoformat()  # noqa: E731
    st = {"alarms": [], "lead_ghi": "## Lead ghi, B", "explainer": {"moc": [], "nop_hom_nay": 5}}
    nghi = {"runs": [ago(5)], "last_end": ago(4), "thuong_end": ago(4), "lead_ghi_xem": "## Lead ghi, A"}
    assert "SO_TAY" in tick.decide(st, [], nghi, NOW)
    assert tick.decide(st, [], {**nghi, "lead_ghi_xem": "## Lead ghi, B"}, NOW) is None
    assert tick.decide(st, [], {**nghi, "thuong_end": ago(1)}, NOW) is None                       # vẫn giữ giãn cách 2 giờ
    assert tick.decide(st, [], {**nghi, "runs": [ago(1.9 * i + 2.5) for i in range(12)]}, NOW) is None    # và trần 12 lượt

    _seed(tool)
    path, so_tay = tool.WORK.parent / "state.json", tool.WORK / "SO_TAY.md"
    gio = lambda h: (datetime.now(timezone.utc) - timedelta(hours=h)).isoformat()  # noqa: E731
    long_cho, goi = [], []
    monkeypatch.setattr(tick.tool, "status", lambda *a: {
        "now": "x", "alarms": [], "explainer": {"moc": [], "nop_hom_nay": 5, "long_cho_ve": list(long_cho)}})
    so_tay.parent.mkdir(parents=True, exist_ok=True)
    so_tay.write_text("## Lead ghi, A\n")
    path.write_text("{}")                        # máy mới, chưa có sổ

    def nhip(rc, them=""):                       # một nhịp, như thể đã qua hơn 2 giờ; `them` là chữ được ghi vào sổ giữa lượt
        def call(reason, st):
            goi.append(reason)
            so_tay.write_text(so_tay.read_text() + them)
            return rc
        monkeypatch.setattr(tick, "call_claude", call)
        n = len(goi)
        tick.main()
        s = json.loads(path.read_text())
        s.update(runs=[gio(3)], last_end=gio(2.5), thuong_end=gio(2.5), long_nghi_toi=None)
        path.write_text(json.dumps(s))
        return goi[n:]
    assert "SO_TAY" in nhip(1)[0] and "SO_TAY" in nhip(124)[0]      # lượt hỏng: góp ý vẫn chờ
    assert "SO_TAY" in nhip(0, "## Lượt 23\nagent tự ghi\n")[0]
    assert nhip(0) == []                                            # đã xem; agent tự ghi sổ không gọi lại chính nó
    so_tay.write_text(so_tay.read_text() + "## Lead ghi, B\n")
    assert "SO_TAY" in nhip(0, "## Lead ghi, C\n")[0]
    assert "SO_TAY" in nhip(0)[0]                                   # Lead ghi C giữa lượt: vẫn được gọi
    long_cho.append("ch01")
    assert nhip(0, "agent ghi trong lượt vẽ\n")[0].startswith(tick.LONG_REASON)
    long_cho.clear()
    assert nhip(0) == []                                            # lượt vẽ Long không sinh góp ý giả


def test_long_chapters_fill_the_gaps_without_starving_the_channel(mods):
    _, tick = mods
    ago = lambda h: (NOW - timedelta(hours=h)).isoformat()  # noqa: E731
    st = lambda *al, **k: {"alarms": list(al), "explainer": {"long_cho_ve": ["ch06", "ch07"], "nop_hom_nay": 5, **k}}  # noqa: E731
    moi = {"runs": [ago(3), ago(.5)], "long_runs": [ago(.5)], "thuong_end": ago(2.5), "last_end": ago(.1)}
    long = tick.LONG_REASON + "ch06, ch07"
    assert tick.decide(st(), [], moi, NOW) == long                                                # vừa vẽ xong 6 phút: vẽ tiếp
    assert tick.decide(st(), [], {**moi, "last_end": ago(.05)}, NOW) is None                      # mới xong 3 phút
    assert "TOKEN" in tick.decide(st("TOKEN: x"), [], moi, NOW)                                   # báo động, đề trượt, bài mới đi trước Long
    assert tick.decide(st(), ["f"], moi, NOW) == "có đề mới trượt" and "chờ soát" in tick.decide(st(moc=["xong:a:1"]), [], moi, NOW)
    assert tick.decide(st("TOKEN: x"), [], {**moi, "runs": [ago(1.5), ago(.5)], "thuong_end": ago(1)}, NOW) == long     # chưa đủ 2 giờ từ lượt thường
    vua = {"runs": [ago(.5)], "thuong_end": ago(.1), "last_end": ago(.1)}
    assert "chưa đủ 5 bài" in tick.decide(st(nop_hom_nay=4), [], vua, NOW)                            # thiếu Short: gọi liền, Long đợi
    assert "chưa đủ 5 bài" in tick.decide(st(nop_hom_nay=4, cho_nop=["ex_xau"]), [], vua, NOW)     # bài đã soát mà bỏ không chiếm suất
    xong = st(nop_hom_nay=4, moc=["xong:ex_e:1"])
    assert "chờ soát" in tick.decide(xong, [], vua, NOW)                                          # bài thứ năm vừa xong: soát và nộp trước, Long sau
    assert tick.decide(xong, [], {**vua, "loi_nghi_toi": ago(-1)}, NOW) == long                   # Claude vừa hỏng: không gọi dồn
    nhieu = {"runs": [ago(2 * i + .2) for i in range(9)], "thuong_end": ago(.1), "last_end": ago(.1)}
    assert tick.decide(st(nop_hom_nay=0), [], nhieu, NOW) == long                                 # chừa 3 lượt cuối
    assert "SO_TAY" in tick.decide({**st(nop_hom_nay=0), "lead_ghi": "## Lead ghi, X"}, [], {**nhieu, "thuong_end": ago(3), "runs": [ago(2 * i + 3) for i in range(9)]}, NOW)
    assert tick.decide(st(nop_hom_nay=4), [], {**vua, "short_nghi_toi": ago(-1)}, NOW) == long        # Short vừa kẹt: nhường chỗ cho Long
    assert "chưa đủ 5 bài" in tick.decide(st(nop_hom_nay=4), [], {**vua, "short_nghi_toi": ago(.2)}, NOW)
    assert tick.decide(st(dang_render=["ex_a"]), [], moi, NOW) is None
    assert tick.decide(st(), [], {**moi, "long_nghi_toi": ago(-1)}, NOW) is None and tick.decide(st(), [], {**moi, "long_nghi_toi": ago(.2)}, NOW) == long
    day = [ago(1.4 * i + .5) for i in range(16)]
    assert tick.decide(st(), [], {"runs": day, "long_runs": day}, NOW) is None                    # hết trần Long, lượt thường không bị tính theo
    assert tick.decide(st("SẮP HẾT ĐỀ: 0"), [], {"runs": day, "long_runs": day}, NOW) == "sắp hết đề"
    assert tick.decide(st(), [], {"runs": [ago(3)], "last_end": ago(2.5)}, NOW) == long           # sổ cũ chưa có khoá mới


def test_long_run_outcomes(mods, monkeypatch):
    """Có tiến triển thì đi tiếp dù lượt bị cắt; không có, hay chết giữa chừng, thì nghỉ. Lượt vẽ không nuốt báo động."""
    tool, tick = mods
    _seed(tool, todo=0)                                     # đang có báo động SẮP HẾT ĐỀ
    con = {"v": ["ch01", "ch02"]}
    monkeypatch.setattr(tool, "explainer", lambda now: {"long_cho_ve": list(con["v"]), "nop_hom_nay": 5})
    path = tool.WORK.parent / "state.json"
    gio = lambda h: (datetime.now(timezone.utc) - timedelta(hours=h)).isoformat()  # noqa: E731

    def chay(rc, sau):
        path.write_text(json.dumps({"runs": [gio(1)], "thuong_end": gio(.5), "long_runs": [gio(9)]}))
        con["v"] = ["ch01", "ch02"]

        def call(reason, st):
            assert reason.startswith(tick.LONG_REASON) and json.loads(path.read_text())["long_nghi_toi"] > gio(-2)   # ghi trước khi gọi: chết là nghỉ
            con["v"] = sau
            return rc
        monkeypatch.setattr(tick, "call_claude", call)
        tick.main()
        return json.loads(path.read_text())
    assert chay(124, ["ch02"])["long_nghi_toi"] is None and chay(0, [])["long_nghi_toi"] is None
    ket = chay(0, ["ch01", "ch02"])
    assert ket["long_nghi_toi"] > gio(-1.9) and ket["alarm_kinds"] == [] and "SẮP HẾT ĐỀ" not in ket["alarm_kinds"]


def test_publish_refuses_bad_name_dup_and_overwrite(mods, monkeypatch):
    tool, _ = mods
    calls = []
    monkeypatch.setattr(tool, "_pipeline", lambda *a: calls.append(a) or 0)
    monkeypatch.setattr(tool, "_in_repo", lambda *a, **k: 0)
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
    for code in (tool.ABSENT, tool.STATS, tool.SCAN, tool.CLASH):
        tool._in_repo(code, "x")
    for src in got:
        compile(src, "<s>", "exec")
        assert "str(e)" not in src


def test_stats_in_moi_bai_mot_dong_bai_moi_len_dau(mods, monkeypatch, capsys):
    from pipelines.vsd import kenh
    tool, _ = mods
    bai = [{"id": i, "loai": "A", "giay": 30, "published": d, "views": 5, "engagedViews": e, "avp": e and 81.6, "giay_xem_tb": e, "title": "x"}
           for i, d, e in (("ex_cu", "2026-12-01T04:00:00Z", 3), ("ex_moi", "2026-12-28T04:00:00Z", None))]
    monkeypatch.setattr(kenh, "stats", lambda creds: {"analytics": "có", "canh_bao": [], "bai": bai})
    monkeypatch.setenv("VSD_CREDS", "x")
    exec(tool.STATS, {})
    assert capsys.readouterr().out.splitlines()[2:] == ["2026-12-28T04:00|A|30|5||||ex_moi", "2026-12-01T04:00|A|30|5|3|82|3|ex_cu"]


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


# ---------------- bài explainer ----------------
def _ex_state(tool, rid, state, at="2026-12-22T06:00:00+00:00"):
    p = tool.REPO / "hyperframes_short" / "jobs" / rid / "ex_state.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"id": rid, "state": state, "at": at, "nop_luc": at}))
    return p.with_name(".render.lock")


def test_ex_commands_only_accept_clean_arguments(mods, monkeypatch):
    tool, _ = mods
    got = []
    monkeypatch.setattr(tool.subprocess, "run", lambda cmd, **k: got.append((cmd, k)) or type("R", (), {"returncode": 0})())
    for bad in (["ex-check"], ["ex-check", "../x"], ["ex-check", "su_a"], ["ex-snap", "ex_abc"], ["ex-snap", "ex_abc", "0,--at"], ["ex-snap", "ex_abc", "1e9"],
                ["ex-render", "ex_abc", "--cpu"], ["ex-styles", "--home"], ["ex-status", "x"], ["ex-submit", "ex_abc", "y"], ["ex-snap", "ex_abc", ",".join("1" * 13)]):
        assert tool.main(bad) == 2 and not got, bad
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "bí mật")
    assert tool.main(["ex-snap", "ex_abc", "0,1.5,3"]) == 0 and tool.main(["ex-styles", "tran_danh"]) == 0 and tool.main(["ex-submit", "ex_abc"]) == 0
    assert [c[3:] for c, _ in got] == [["snap", "ex_abc", "0,1.5,3"], ["styles", "tran_danh"], ["submit", "ex_abc"]]
    assert all("bí mật" not in str(k["env"]) and "VSD_CREDS" not in k["env"] and k["env"]["VSD_LEAD_WORK"] == str(tool.WORK) for _, k in got)


def test_ex_render_checks_then_runs_in_named_unit(mods, monkeypatch):
    tool, _ = mods
    got, rc = [], [0]
    monkeypatch.setattr(tool.shutil, "which", lambda n: "/usr/bin/" + n)
    monkeypatch.setattr(tool.subprocess, "run", lambda cmd, **k: got.append(cmd) or type("R", (), {"returncode": rc[0]})())
    assert tool.main(["ex-render", "ex_abc"]) == 0
    assert got[0][-2:] == ["check", "ex_abc"] and "--unit=vsd-lead-ex-render" in got[1] and got[1][-2:] == ["render", "ex_abc"]
    assert any(x.startswith("--property=MemoryMax") for x in got[1]) and not any("VSD_CREDS" in x or "TOKEN" in x for x in got[1])
    got.clear()
    rc[0] = 1
    assert tool.main(["ex-render", "ex_abc"]) == 1 and len(got) == 1       # chưa đạt ex-check thì không render


def test_long_commands_never_upload_and_run_in_their_own_unit(mods, monkeypatch):
    tool, _ = mods
    got, rc = [], [0]
    monkeypatch.setattr(tool.shutil, "which", lambda n: "/usr/bin/" + n)
    monkeypatch.setattr(tool.subprocess, "run", lambda cmd, **k: got.append(cmd) or type("R", (), {"returncode": rc[0]})())
    for bad in (["long-check"], ["long-check", "ex_abc"], ["long-check", "../x"], ["long-snap", "long_abc", "0"], ["long-snap", "long_abc", "ch1", "0"], ["long-snap", "long_abc", "ch01", "0;ls"],
                ["long-render", "long_abc", "--force"], ["long-status", "x"], ["long-submit", "long_abc", "2027-01-01T05:00Z"], ["long-upload", "long_abc"], ["long-schedule", "long_abc"]):
        assert tool.main(bad) == 2 and not got, bad
    assert tool.main(["long-render", "long_abc"]) == 0 and tool.main(["long-render", "long_abc", "ch03"]) == 0 and tool.main(["long-snap", "long_abc", "ch03", "0,4.5"]) == 0
    assert got[0][-3:] == ["pipelines.vsd.long_ex", "check", "long_abc"] and "--unit=vsd-lead-long-render" in got[1] and got[1][-2:] == ["render", "long_abc"]
    assert got[2][-3:] == ["render", "long_abc", "ch03"] and got[3][-4:] == ["snap", "long_abc", "ch03", "0,4.5"]
    got.clear()
    rc[0] = 1
    assert tool.main(["long-render", "long_abc"]) == 1 and len(got) == 1


def test_ex_check_ok_starts_voice_in_background(mods, monkeypatch):
    tool, _ = mods
    got = []
    monkeypatch.setattr(tool.shutil, "which", lambda n: "/usr/bin/" + n)
    monkeypatch.setattr(tool.subprocess, "run", lambda cmd, **k: got.append(cmd) or type("R", (), {"returncode": int(cmd[0] == "systemd-run")})())
    assert tool.main(["ex-check", "ex_abc"]) == 0           # unit đọc lời đang bận (mã 1) vẫn là ĐẠT
    assert got[0][-2:] == ["check", "ex_abc"] and "--unit=vsd-lead-ex-tts" in got[1] and got[1][-2:] == ["tts", "ex_abc"]


def test_render_finishing_while_we_look_is_not_reported_dead(mods, monkeypatch):
    tool, _ = mods
    _ex_state(tool, "ex_a", "dang_render")
    real = tool.fcntl.flock

    def flock(f, op):                                        # đúng lúc lấy khoá thì render vừa ghi xong và thoát
        _ex_state(tool, "ex_a", "xong")
        return real(f, op)
    monkeypatch.setattr(tool.fcntl, "flock", flock)
    ex = tool.explainer(NOW)
    assert ex["cho_nop"] == ["ex_a"] and ex["hong"] == [] and ex["moc"][0].startswith("xong:ex_a:")


def test_luot_short_khong_ra_bai_thi_nghi(mods, monkeypatch):
    """Lượt ra thêm bài thì gọi tiếp ngay; lượt trắng tay thì nghỉ 2 giờ, không gọi dồn."""
    tool, tick = mods
    _seed(tool)
    ex, path = {}, tool.WORK.parent / "state.json"
    monkeypatch.setattr(tool, "explainer", lambda now: dict(ex))

    def chay(rc=0, **sau):
        ex.clear()
        ex.update(moc=[], nop_hom_nay=2)
        path.write_text("{}")
        monkeypatch.setattr(tick, "call_claude", lambda *a: ex.update(sau) or rc)
        tick.main()
        return json.loads(path.read_text())["short_nghi_toi"]
    assert chay() and chay(1)
    assert chay(moc=["xong:ex_a:1"]) is None and chay(nop_hom_nay=3) is None
    assert chay(moc=["hong:ex_a:1"]) and chay(dang_render=["ex_a"])          # QA hỏng hay còn đang render: chưa phải ra bài
    assert json.loads(path.read_text())["loi_nghi_toi"] is None and chay(124) and json.loads(path.read_text())["loi_nghi_toi"]

    def chet(*a):
        s = json.loads(path.read_text())
        assert s["short_nghi_toi"] and s["loi_nghi_toi"]                     # ghi trước khi gọi: máy tắt giữa lượt cũng không gọi dồn
        return 0
    path.write_text("{}")
    monkeypatch.setattr(tick, "call_claude", chet)
    tick.main()


def test_explainer_wakes_the_agent_once_per_result(mods):
    tool, tick = mods
    assert tool.explainer(NOW) == {"cho_nop": [], "hong": [], "dang_render": [], "long_dang_render": [], "long_cho_ve": [], "moc": [], "nop_hom_nay": 0}
    _ex_state(tool, "ex_a", "xong")
    ago = lambda h: (NOW - timedelta(hours=h)).isoformat()  # noqa: E731
    st = {"alarms": [], "explainer": tool.explainer(NOW)}
    assert "chờ soát và nộp" in tick.decide(st, [], {"runs": [ago(3)]}, NOW)
    assert tick.decide(st, [], {"runs": [ago(.05)]}, NOW) is None                                 # vừa chạy xong 3 phút
    seen = {"ex_seen": st["explainer"]["moc"]}
    assert "chưa đủ 5 bài" in tick.decide(st, [], {"runs": [ago(3)], **seen}, NOW)      # bài đã xem không gọi lại vì nó, chỉ vì còn thiếu Short
    _ex_state(tool, "ex_a", "hong", "2026-12-22T06:30:00+00:00")
    st = {"alarms": [], "explainer": tool.explainer(NOW)}
    assert "QA trượt" in tick.decide(st, [], {"runs": [ago(3)], **seen}, NOW)
    lock = _ex_state(tool, "ex_a", "dang_render")
    with lock.open("a+") as f:                              # render còn sống: đang giữ khoá
        fcntl.flock(f, fcntl.LOCK_EX)
        assert tool.explainer(NOW)["dang_render"] == ["ex_a"]
        assert tick.decide({"alarms": [], "explainer": tool.explainer(NOW)}, [], {"runs": [ago(6)]}, NOW) is None
    _ex_state(tool, "ex_a", "da_nop")
    st = {"alarms": [], "explainer": tool.explainer(NOW)}
    for i in "bcd":                                          # 4 bài: trước 26/12 là đủ, nay 5
        _ex_state(tool, f"ex_{i}", "da_nop")
    st = {"alarms": [], "explainer": tool.explainer(NOW)}
    assert "chưa đủ 5 bài" in tick.decide(st, [], {"runs": [ago(6)]}, NOW) and "chưa đủ 5 bài" in tick.decide(st, [], {"runs": [ago(.2)]}, NOW)
    _ex_state(tool, "ex_e", "da_nop")
    assert tick.decide({"alarms": [], "explainer": tool.explainer(NOW)}, [], {"runs": [ago(6)]}, NOW) is None
    assert tick.decide({"alarms": [], "explainer": tool.explainer(NOW)}, [], {"runs": [ago(2.9 * i + 2.5) for i in range(8)]}, NOW) is None


def test_long_render_in_progress_does_not_stop_daily_shorts(mods):
    tool, tick = mods
    lock = _ex_state(tool, "long_a", "dang_render")
    st = {"runs": [(NOW - timedelta(hours=6)).isoformat()]}
    with lock.open("a+") as f:                              # Long đang dựng thật
        fcntl.flock(f, fcntl.LOCK_EX)
        ex = tool.explainer(NOW)
        assert ex["dang_render"] == [] and ex["long_dang_render"] == ["long_a"] and ex["hong"] == []
        assert "chưa đủ 5 bài" in tick.decide({"alarms": [], "explainer": ex}, [], st, NOW)
    _ex_state(tool, "long_a", "xong")                       # Long xong vẫn gọi agent dậy soát
    assert "chờ soát" in tick.decide({"alarms": [], "explainer": tool.explainer(NOW)}, [], st, NOW)


def test_killed_render_is_reported_and_does_not_block_new_work(mods):
    tool, tick = mods
    _ex_state(tool, "ex_a", "dang_render")                  # bị giết cứng: sổ còn ghi đang render, không ai giữ khoá
    ex = tool.explainer(NOW)
    assert ex["dang_render"] == [] and ex["hong"] == ["ex_a"] and ex["moc"][0].startswith("hong:ex_a:")
    st, ago = {"alarms": [], "explainer": ex}, lambda h: (NOW - timedelta(hours=h)).isoformat()
    assert "render hỏng" in tick.decide(st, [], {"runs": [ago(3)]}, NOW)
    assert "chưa đủ 5 bài" in tick.decide(st, [], {"runs": [ago(6)], "ex_seen": ex["moc"]}, NOW)


def test_long_chapters_assigned_by_lead_wake_the_agent(mods):
    tool, tick = mods
    runs = lambda *h: {"runs": [(NOW - timedelta(hours=x)).isoformat() for x in h]}  # noqa: E731
    ask = lambda *h, **k: tick.decide({"alarms": [], "explainer": {**tool.explainer(NOW), "nop_hom_nay": 9, **k}}, [], runs(*h), NOW)  # noqa: E731
    d = tool.WORK / "long" / "long_a"
    for c in ("ch01", "ch02"):
        (d / c).mkdir(parents=True)
    assert ask(3) is None                                    # chưa giao: đủ Short trong ngày thì nghỉ như cũ
    (d / "GIAO.txt").write_text("ch01 ch01, ch010 ch01_cu\n", encoding="utf-8")
    assert tool.long_todo() == ["long_a/ch01"] and "long_a/ch01" in ask(3)
    assert "long_a/ch01" in ask(1) and ask(.05) is None        # còn chương thì vẽ tiếp ngay, không đợi 2 giờ
    assert "chưa đủ 5 bài" in ask(6, nop_hom_nay=1) and ask(3, dang_render=["ex_a"]) is None      # thiếu Short thì Short đi trước
    (d / "ch01" / "scene.js").write_text("x", encoding="utf-8")
    assert "long_a/ch01" in ask(3)                           # mới có cảnh, chưa có mục soát: có thể là file dở
    (d / "soat.md").write_text("## ch01 Mở đầu\n\nĐạt.\n", encoding="utf-8")
    assert ask(3) is None                                    # vẽ xong thì chờ Lead duyệt


def test_gap_counts_from_the_end_of_a_long_run(mods, monkeypatch):
    tool, tick = mods
    ago = lambda h: (NOW - timedelta(hours=h)).isoformat()  # noqa: E731
    tok = {"alarms": ["TOKEN: x"]}
    assert tick.decide(tok, [], {"runs": [ago(2.6)], "last_end": ago(.1)}, NOW) is None
    assert tick.decide(tok, [], {"runs": [ago(4.5)], "last_end": ago(2)}, NOW)
    _seed(tool, todo=0)
    monkeypatch.setattr(tick, "call_claude", lambda *a: 124)
    assert tick.main() == 1
    st = json.loads((tool.WORK.parent / "state.json").read_text())
    assert tool._dt(st["last_end"]) >= tool._dt(st["runs"][-1])


def test_explainer_result_during_run_is_told_next_time(mods, monkeypatch):
    tool, tick = mods
    _seed(tool)
    _ex_state(tool, "ex_a", "xong")
    monkeypatch.setattr(tick, "call_claude", lambda *a: _ex_state(tool, "ex_b", "xong") and 0)
    assert tick.main() == 0
    st = json.loads((tool.WORK.parent / "state.json").read_text())
    assert [m.split(":")[1] for m in st["ex_seen"]] == ["ex_a"]


def test_retry_upload_puts_explainer_back_in_line(mods, monkeypatch):
    tool, _ = mods
    f = tool.VSD / "queue" / "failed"
    f.mkdir(parents=True)
    (f / "ex_a.json").write_text(json.dumps({"id": "ex_a", "packaging": {"title": "x"}, "lease": {"pid": 1}, "upload_attempt": 1, "attempts": 2, "attempt": 2, "started_at": "x"}))
    (f / "ex_a.log.json").write_text(json.dumps({"step": "upload"}))
    monkeypatch.setattr(tool, "_in_repo", lambda *a: 3)
    with pytest.raises(SystemExit):
        tool.retry_upload("ex_a")
    monkeypatch.setattr(tool, "_in_repo", lambda *a: 0)
    assert tool.retry_upload("ex_a") == 0
    assert json.loads((tool.VSD / "queue" / "rendered" / "ex_a.json").read_text()) == {"id": "ex_a", "packaging": {"title": "x"}}
    assert not list(f.iterdir())                            # cả .log.json cũng đi
    assert len(list((tool.VSD / "queue" / "failed_retried").glob("ex_a.*"))) == 2
    (f / "ex_a.json").write_text(json.dumps({"id": "ex_a"}))
    (f / "ex_a.log.json").write_text(json.dumps({"step": "upload"}))
    with pytest.raises(SystemExit):                         # đã nằm ở rendered: không chép thêm bản nữa
        tool.retry_upload("ex_a")


def test_settings_and_docs_know_every_ex_command(mods):
    tool, _ = mods
    allow = json.loads((LEAD / "settings.json").read_text())["permissions"]["allow"]
    brief = (LEAD / "BRIEF.md").read_text()
    for c in ("ex-styles", "ex-check", "ex-snap", "ex-render", "ex-status", "ex-submit", "long-check", "long-snap", "long-render", "long-status", "long-submit"):
        assert any(f"tool.py {c}" in a for a in allow) and f"`{c}" in brief and c in tool.__doc__


def test_one_run_fits_inside_the_service(mods):
    _, tick = mods
    assert tick.RUN_MAX < int((LEAD / "vsd-lead.service").read_text().split("TimeoutStartSec=")[1].split("h")[0]) * 3600


# ---------------- danh sách bài thật trên kênh ----------------
def test_used_merges_videos_scheduled_from_other_machines(mods, monkeypatch):
    tool, _ = mods
    (tool.VSD / "uploaded.json").write_text(json.dumps([{"id": "al_a"}]))
    _channel(tool, [{"title": "Chu Văn An", "tags": ["vsd-gt_chuvanan"], "privacy": "private", "publish_at": "2027-01-08T04:30:00Z"},
                    {"title": "Rock cũ", "tags": [], "published_at": "2025-01-01T00:00:00Z"}])
    monkeypatch.setattr(tool, "_in_repo", lambda *a: pytest.fail("bản lưu còn mới, không quét"))
    d = tool.used()
    assert d["uploaded"] == ["al_a", "gt_chuvanan"] and [r["title"] for r in d["tren_kenh"]] == ["Chu Văn An"] and d["canh_bao"] is None


def test_used_says_so_when_channel_cannot_be_read(mods, monkeypatch):
    tool, _ = mods
    monkeypatch.setattr(tool, "_in_repo", lambda *a: 1)
    _channel(tool, [{"title": "X", "tags": ["vsd-gt_x"]}], NOW - timedelta(days=400))
    d = tool.used()
    assert "bản lưu lúc" in d["canh_bao"] and d["uploaded"] == ["gt_x"]
    (tool.VSD / "kenh_da_dang.json").unlink()
    d = tool.used()
    assert d["tren_kenh"] == "CHƯA BIẾT" and "đừng coi là chưa có bài" in d["canh_bao"]


def test_publish_refuses_id_already_on_channel(mods, monkeypatch):
    tool, _ = mods
    monkeypatch.setattr(tool, "_pipeline", lambda *a: 0)
    seen = []
    monkeypatch.setattr(tool, "_in_repo", lambda *a, env=None: seen.append(a) or int("VSD_CREDS" in env))
    _channel(tool, [{"title": "X", "tags": ["vsd-al_su_x"]}])
    d = tool.WORK / "drafts" / "lead_20261223.json"
    d.write_text(json.dumps({"topics": [{"id": "su_x"}]}))
    with pytest.raises(SystemExit, match="id trùng"):
        tool.publish(d.name)
    assert seen == [(tool.CLASH, str(d))]


def test_ex_check_refreshes_a_stale_list_first(mods, monkeypatch, capsys):
    tool, _ = mods
    _channel(tool, [], NOW - timedelta(days=400))
    order = []
    monkeypatch.setattr(tool, "_in_repo", lambda *a: order.append("quét") or 1)
    monkeypatch.setattr(tool, "_ex", lambda *a: order.append(a[0]) or 1)
    assert tool.main(["ex-submit", "ex_abc"]) == 1
    assert order == ["quét", "submit"] and "LƯU Ý: KHÔNG quét được" in capsys.readouterr().out


def test_used_stdout_stays_json_when_the_scan_fails(mods, monkeypatch, tmp_path, capfd):
    """Chạy đúng đoạn SCAN trong tiến trình con, nhưng `pipelines.vsd.pipeline` là module giả luôn hỏng: không repo, token hay mạng thật."""
    tool, _ = mods
    fake = tool.REPO / "pipelines" / "vsd"
    for d in (tool.REPO / "pipelines", fake):
        (d / "__init__.py").write_text("")
    (fake / "pipeline.py").write_text("def remote_snapshot(creds):\n    raise OSError('bí mật ' + creds)\n")
    monkeypatch.setenv("PYTHONPATH", str(tool.REPO))
    monkeypatch.setenv("VSD_CREDS", str(tmp_path / "khong_co.json"))
    monkeypatch.setenv("VSD_PIPELINE_HOME", str(tool.VSD))
    py = tool.REPO / ".venv" / "bin" / "python"
    py.parent.mkdir(parents=True)
    py.symlink_to(sys.executable)
    _channel(tool, [{"title": "X", "tags": ["vsd-gt_x"]}], datetime.now(timezone.utc) - timedelta(hours=10))
    assert tool.main(["used"]) == 0
    out, err = capfd.readouterr()
    assert "bản lưu lúc" in json.loads(out)["canh_bao"] and err.strip() == "LỖI OSError"


def test_publish_tells_about_a_ten_hour_old_list(mods, monkeypatch, capsys):
    tool, _ = mods
    monkeypatch.setattr(tool, "_pipeline", lambda *a: 0)
    monkeypatch.setattr(tool, "_in_repo", lambda code, *a, **k: int(code == tool.SCAN))
    _channel(tool, [], datetime.now(timezone.utc) - timedelta(hours=10))
    d = tool.WORK / "drafts" / "lead_20261223.json"
    d.write_text(json.dumps({"topics": [{"id": "su_moi"}]}))
    assert tool.publish(d.name) == 0 and "LƯU Ý: KHÔNG quét được kênh" in capsys.readouterr().out


def test_validate_stops_at_a_broken_draft(mods, monkeypatch):
    tool, _ = mods
    (tool.WORK / "drafts" / "lead_20261223.json").write_text("{hỏng")
    monkeypatch.setattr(tool, "_pipeline", lambda *a: 1)
    monkeypatch.setattr(tool, "_in_repo", lambda *a, **k: pytest.fail("file hỏng thì không so trùng"))
    monkeypatch.setattr(tool, "refresh_channel", lambda: pytest.fail("file hỏng thì không quét kênh"))
    assert tool.main(["validate", "lead_20261223.json"]) == 1


def test_used_theo_tu_khoa_chi_doc_va_khong_nhan_token(mods, monkeypatch):
    tool, _ = mods
    seen = []
    monkeypatch.setattr(tool, "_in_repo", lambda code, *a, env=None: seen.append((code, a, env)) or 0)
    assert tool.main(["used", "Cổ", "Loa"]) == 0 and tool.main(["used", "co loa"]) == 0
    assert [(c, a) for c, a, _ in seen] == [(tool.FIND, ("Cổ Loa",)), (tool.FIND, ("co loa",))]
    assert all("VSD_CREDS" not in env for *_, env in seen)
    assert tool.main(["used", "x" * 61]) == 2 and tool.main(["used", "--"]) == 2 and len(seen) == 2
    allow = json.loads((LEAD / "settings.json").read_text())["permissions"]["allow"]
    assert any(x.endswith("/vsd-lead/tool.py used:*)") for x in allow) and "`used <từ khoá>`" in (LEAD / "BRIEF.md").read_text(encoding="utf-8")


def test_withdraw_chi_nhan_id_va_ly_do_sach(mods, monkeypatch):
    tool, _ = mods
    calls = []
    monkeypatch.setattr(tool, "_pipeline", lambda *a: calls.append(a) or 0)
    for bad in ([], ["su_a"], ["../su_a", "trùng đề"], ["topics/lead_20261223.json", "trùng đề"], ["Su_A", "trùng đề"], ["su_a", "--force"], ["su_a", "   "],
                ["su_a", "x" * 301]):
        assert tool.main(["withdraw", *bad]) == 2
    assert not calls and tool.main(["withdraw", "su_a", "trùng\nvới", "su_b"]) == 0
    assert calls == [("autoloop-withdraw", "su_a", "trùng với su_b")]
    monkeypatch.setattr(tool, "_pipeline", lambda *a: 1)
    assert tool.main(["withdraw", "su_a", "trùng đề"]) == 1
    allow = json.loads((LEAD / "settings.json").read_text())["permissions"]["allow"]
    assert sum("withdraw" in x for x in allow) == 1 and any(x.endswith("/vsd-lead/tool.py withdraw:*)") for x in allow)
    assert "`withdraw <id> <lý do>`" in (LEAD / "BRIEF.md").read_text(encoding="utf-8") and "tool.py withdraw" in tool.__doc__


def test_de_tu_rut_khong_tinh_la_truot(mods):
    from pipelines.vsd.auto import topics
    tool, _ = mods
    assert tool.NO_RETRY == topics.NO_RETRY and tool.NAME.pattern == topics.LEAD_FILE.pattern
    assert f"tối đa {topics.WITHDRAW_MAX_DAY} đề/24 giờ" in tool.__doc__ and f"tối đa {topics.WITHDRAW_MAX_DAY} đề/24 giờ" in (LEAD / "BRIEF.md").read_text(encoding="utf-8")
    _seed(tool, todo=0)
    c = sqlite3.connect(tool.VSD / "autoloop" / "state.sqlite")
    c.executemany("INSERT INTO topics VALUES (?,?,?,?)", [("su_a", "failed", "", topics.WITHDRAWN + "trùng"), ("su_c", "failed", "", "Lead rút 23/12: trùng"), ("su_b", "failed", "", None)])
    c.commit()
    c.close()
    assert [f["id"] for f in tool.failed()] == ["su_b"]


def test_validate_va_publish_noi_ro_khi_khong_so_trung_duoc(mods, monkeypatch, capsys):
    tool, _ = mods
    monkeypatch.setattr(tool, "_pipeline", lambda *a: 0)
    monkeypatch.setattr(tool, "_in_repo", lambda code, *a, **k: int(code == tool.CLASH))
    d = tool.WORK / "drafts" / "lead_20261223.json"
    d.write_text(json.dumps({"topics": [{"id": "su_moi"}]}))
    assert tool.main(["validate", d.name]) == 0 and "chưa so được" in capsys.readouterr().out
    assert tool.main(["publish", d.name]) == 0 and "chưa so được" in capsys.readouterr().out     # cảnh báo, không chặn

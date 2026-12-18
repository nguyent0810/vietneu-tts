"""tools/lead: mint_final trả lỗi khi node từ chối, state.py suy bước đúng, scorecard chạy với dữ liệu rỗng. Không mạng/ssh thật."""
import importlib.util
import json
import sqlite3
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent


def _load(rel, name):
    spec = importlib.util.spec_from_file_location(name, CODE / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


mf = _load("tools/lead/mint_final.py", "lead_mint_final")
st = _load("tools/lead/state.py", "lead_state")
sc = _load("tools/lead/scorecard.py", "lead_scorecard")
sn = _load("tools/ops/sync_topic_to_node.py", "lead_sync_node")


def _fake_ssh(stdout, rc=0):
    def run(cmd, **kw):
        assert cmd[0] == "ssh" and cmd[1] == "mint"
        return subprocess.CompletedProcess(cmd, rc, stdout=stdout, stderr="")
    return run


def test_mint_final_ok():
    out = "RC=0\n---REFUSE---\n\n---TAIL---\n/x/final.mp4 12.34 phút\n"
    assert mf.run("t", False, "mint", _fake_ssh(out))[0] == 0


def test_mint_final_refused_in_log_even_if_rc0():
    out = "RC=0\n---REFUSE---\n12:video chương thiếu, cũ: ch03\n---TAIL---\nxong\n"
    code, why = mf.run("t", True, "mint", _fake_ssh(out))
    assert code == 1 and "từ chối" in why and "chương thiếu" in why


def test_mint_final_no_log_and_nonzero_rc():
    assert mf.run("t", False, "mint", _fake_ssh("RC=0\n---REFUSE---\n---TAIL---\nKHÔNG CÓ LOG\n"))[0] == 1
    assert mf.run("t", False, "mint", _fake_ssh("RC=2\n---REFUSE---\n---TAIL---\nlỗi\n"))[0] == 1
    assert mf.run("t", False, "mint", _fake_ssh("", rc=255))[0] == 2


def test_mint_final_main_exit_code(monkeypatch, capsys):
    monkeypatch.setattr(mf.subprocess, "run", _fake_ssh("RC=0\n---REFUSE---\nvideo chương thiếu\n---TAIL---\nx\n"))
    assert mf.main(["demo"]) == 1
    assert "LỖI" in capsys.readouterr().out


# ---- sync --pull --overwrite: file khoá nhỏ cùng kích thước nhưng khác nội dung phải được kéo ----
def test_pull_overwrite_so_hash_cho_key(tmp_path, monkeypatch):
    T = "demo"
    root = tmp_path
    monkeypatch.setattr(sn, "ROOT", root)
    od = root / "output/long" / T
    (od / "ch01").mkdir(parents=True)
    local_key = od / "ch01/silent.key"
    local_key.write_bytes(b"AAAAAAAA")       # cùng 8 byte, khác nội dung
    same_key = od / "ch01/silent.frozen_ok"
    same_key.write_bytes(b"BBBB")
    remote = {"ch01/silent.key": b"ZZZZZZZZ", "ch01/silent.frozen_ok": b"BBBB"}

    def fake_ssh(host, cmd, **kw):
        if cmd.startswith("cd") and "find" in cmd:
            out = "".join(f"{k}\t{len(v)}\n" for k, v in remote.items())
        else:   # sha256sum qua stdin
            import hashlib
            out = "".join(f"{hashlib.sha256(remote[l.split(T + '/', 1)[1]]).hexdigest()}  {l}\n" for l in kw["input"].split())
        return subprocess.CompletedProcess([], 0, stdout=out, stderr="")

    def fake_run(cmd, stdout=None, **kw):
        rel = cmd[-1].split(T + "/", 1)[1]
        stdout.write(remote[rel])
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(sn, "ssh", fake_ssh)
    monkeypatch.setattr(sn.subprocess, "run", fake_run)
    sn.pull("mint", T, overwrite=True)
    assert local_key.read_bytes() == b"ZZZZZZZZ"     # trước đây bị bỏ vì cùng kích thước
    assert same_key.read_bytes() == b"BBBB"           # cùng nội dung thì không đụng


def test_pull_khong_overwrite_giu_file(tmp_path, monkeypatch):
    T = "demo"
    monkeypatch.setattr(sn, "ROOT", tmp_path)
    od = tmp_path / "output/long" / T / "ch01"
    od.mkdir(parents=True)
    (od / "silent.key").write_bytes(b"AAAA")
    monkeypatch.setattr(sn, "ssh", lambda h, c, **k: subprocess.CompletedProcess([], 0, stdout="ch01/silent.key\t4\n", stderr=""))
    sn.pull("mint", T, overwrite=False)
    assert (od / "silent.key").read_bytes() == b"AAAA"


# ---- state.py ----
def _topic(root, name, files, nch=2, scenes=True):
    d, o = root / "data/long" / name, root / "output/long" / name
    d.mkdir(parents=True)
    for f in files:
        (d / f).write_text("x", encoding="utf-8")
    for i in range(nch):
        (d / f"ch{i:02d}.json").write_text(json.dumps({"scenes": [{"type": "photo"}] if scenes else []}), encoding="utf-8")
    return d, o


NOW = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)


def test_state_suy_buoc(tmp_path):
    root = tmp_path
    _topic(root, "mim-a", ["plan.md"], nch=0)
    _topic(root, "ck-b", ["plan.md", "factcheck.md", "script.md", "director.md", "spec.json"])
    (root / "data/long/ck-b/spec.json").write_text("{}", encoding="utf-8")
    d, o = _topic(root, "cl-c", ["plan.md", "script.md", "director.md", "spec.json"])
    (d / "spec.json").write_text(json.dumps({"approved": "ok"}), encoding="utf-8")
    for i in range(2):
        (o / f"ch{i:02d}").mkdir(parents=True)
        (o / f"ch{i:02d}/voice.wav").write_bytes(b"w")
        (o / f"ch{i:02d}/timing.json").write_text("{}", encoding="utf-8")
    (o / "ch00/silent.mp4").write_bytes(b"v")      # render dở 1/2
    assert st.topic_state("mim-a", root, {}, NOW)["stage"] == "plan"
    b = st.topic_state("ck-b", root, {}, NOW)
    assert b["stage"] == "scenes" and b["next"] == "voice" and b["detail"] == "voice 0/2"
    c = st.topic_state("cl-c", root, {}, NOW)
    assert c["stage"] == "approved" and "render 1/2" in c["detail"] and "html" in c["detail"]
    (root / "motion/hf/compositions/long").mkdir(parents=True)
    (root / "motion/hf/compositions/long/cl-c_ch00.html").write_text("<html>", encoding="utf-8")
    (o / "ch01/silent.mp4").write_bytes(b"v")
    (o / "final.mp4").write_bytes(b"f")
    assert st.topic_state("cl-c", root, {}, NOW)["stage"] == "approved"


def test_state_lich_va_da_dang(tmp_path):
    root = tmp_path
    for t in ("mim-future", "mim-past", "ck-none"):
        _topic(root, t, ["plan.md"], nch=0)
    db = root / "state.sqlite"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE upload_log (channel TEXT, slug TEXT, state TEXT, publish_at TEXT)")
    c.executemany("INSERT INTO upload_log VALUES (?,?,?,?)", [
        ("MIM", "long-mim-future", "done", "2026-12-25T13:00:00Z"),
        ("MIM", "long-mim-past", "done", "2026-12-10T13:00:00Z")])
    c.commit()
    c.close()
    data = st.collect(root, db, show_all=True, now=NOW)
    names = {r["topic"]: r["stage"] for r in data["rows"]}
    assert "mim-past" not in names and data["hidden_published"] == 1
    assert names["mim-future"] == "scheduled" and [r["topic"] for r in data["scheduled"]] == ["mim-future"]
    only_ck = st.collect(root, db, channel="ck", show_all=True, now=NOW)
    assert [r["topic"] for r in only_ck["rows"]] == ["ck-none"]
    assert "mim-future" in st.render_text(data, None)


def test_state_main_json_va_thieu_du_lieu(tmp_path, capsys):
    (tmp_path / "data/long").mkdir(parents=True)
    assert st.main(["--root", str(tmp_path), "--json", "--no-jobs"]) == 0
    assert json.loads(capsys.readouterr().out)["rows"] == []


# ---- scorecard ----
def test_scorecard_du_lieu_rong(tmp_path):
    md = sc.build(tmp_path, tmp_path / "state.sqlite", date(2026, 12, 18), with_jobs=False)
    assert md.count("chưa có") >= 4 and "Thẻ điểm tuần" in md
    assert "Traceback" not in md


def test_scorecard_dem_du_lieu(tmp_path):
    db = tmp_path / "state.sqlite"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE upload_log (channel TEXT, slug TEXT, state TEXT, publish_at TEXT)")
    c.executemany("INSERT INTO upload_log VALUES (?,?,?,?)", [
        ("CK", "long-ck-x", "done", "2026-12-17T13:00:00Z"),
        ("CK", "ck-v5-1", "done", "2026-12-16T09:00:00Z"),
        ("CK", "long-ck-y", "done", "2026-12-30T13:00:00Z")])   # tương lai: không tính
    c.commit()
    c.close()
    ops = tmp_path / "output/ops"
    ops.mkdir(parents=True)
    (ops / "shorts_lab.jsonl").write_text(
        json.dumps({"channel": "CK", "publish_at": "2026-12-16T09:00:00Z", "verdict": "pass"}) + "\n"
        + json.dumps({"channel": "CK", "publish_at": "2026-12-16T10:00:00Z", "verdict": "fail"}) + "\n", encoding="utf-8")
    (ops / "predictions.jsonl").write_text(json.dumps({"video_id": "v1", "channel": "CK"}) + "\n", encoding="utf-8")
    md = sc.build(tmp_path, db, date(2026, 12, 18), now=NOW, with_jobs=False)
    assert "| CK | 1 | 1 |" in md and "| CK | 1 | 2 | 50% | 0 |" in md
    assert "chưa có số thật: 1" in md

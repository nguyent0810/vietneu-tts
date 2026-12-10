"""Máy phụ dùng chung (tools/node): thứ tự hàng đợi, chọn file đồng bộ, huỷ đúng tên. ssh được giả lập."""
from __future__ import annotations

import json
import signal
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "node"))
import node  # noqa: E402
import nodelib as L  # noqa: E402
import runner as R  # noqa: E402


@pytest.fixture()
def q(tmp_path, monkeypatch):
    monkeypatch.setenv("NODEQ_DIR", str(tmp_path / "nodeq"))
    return tmp_path / "nodeq"


def test_priority_then_fifo(q):
    R.submit({"name": "a", "cmd": "x", "priority": 0, "submitted": 1})
    R.submit({"name": "b", "cmd": "x", "priority": 5, "submitted": 3})
    R.submit({"name": "c", "cmd": "x", "priority": 5, "submitted": 2})
    R.submit({"name": "d", "cmd": "x", "priority": 0, "submitted": 0.5})
    assert [j["name"] for j in R.list_queue()] == ["c", "b", "d", "a"]


def test_submit_rejects_bad_and_duplicate_names(q):
    with pytest.raises(ValueError):
        R.submit({"name": "../evil", "cmd": "x"})
    with pytest.raises(ValueError):
        R.submit({"name": "ok", "cmd": "  "})
    R.submit({"name": "dup", "cmd": "x"})
    with pytest.raises(ValueError):
        R.submit({"name": "dup", "cmd": "x"})


def test_cancel_queued_exact_name_only(q):
    R.submit({"name": "fs-ep1", "cmd": "x"})
    R.submit({"name": "fs-ep10", "cmd": "x"})
    assert R.cancel("fs-ep") == "none"          # tiền tố không khớp
    assert R.cancel("fs") == "none"
    assert R.cancel("fs-ep1") == "queued"
    assert [j["name"] for j in R.list_queue()] == ["fs-ep10"]


def test_cancel_running_matches_exact_name_and_kills_group(q):
    q.mkdir(parents=True, exist_ok=True)
    (q / "running.json").write_text(json.dumps({"name": "fs-ep1", "pid": 11, "pgid": 4242}), encoding="utf-8")
    killed = []
    assert R.cancel("fs-ep", kill=lambda g, s: killed.append((g, s))) == "none"
    assert R.cancel("fs-ep10", kill=lambda g, s: killed.append((g, s))) == "none"
    assert killed == []
    assert R.cancel("fs-ep1", kill=lambda g, s: killed.append((g, s))) == "running"
    assert killed == [(4242, signal.SIGTERM)]


def test_status_lists_last_five_done(q):
    R._dirs()
    for i in range(7):
        R._write_json(q / "done" / f"j{i}.json", {"name": f"j{i}", "rc": 0, "finished": i, "duration_s": i})
    st = R.status()
    assert [j["name"] for j in st["done"]] == ["j6", "j5", "j4", "j3", "j2"]
    assert "ĐANG CHẠY: không" in node.fmt_status(st)


@pytest.mark.skipif(sys.platform == "win32", reason="runner dùng fcntl/bash (chạy trên Linux)")
def test_runner_runs_jobs_in_order_with_log(q, tmp_path, monkeypatch):
    monkeypatch.setenv("NODE_REPO", str(tmp_path))
    out = tmp_path / "order.txt"
    R.submit({"name": "low", "cmd": f"echo low >> {out}", "priority": 0, "submitted": 1})
    R.submit({"name": "high", "cmd": f"echo high >> {out}", "priority": 9, "submitted": 2})
    assert R.run_loop() == 0
    assert out.read_text().split() == ["high", "low"]
    assert json.loads((q / "done" / "low.json").read_text())["rc"] == 0
    assert (q / "logs" / "high.log").is_file()
    assert R.list_queue() == []


def test_collect_skips_secrets_and_excludes(tmp_path):
    root = tmp_path / "repo"
    (root / "work" / "credentials").mkdir(parents=True)
    for rel in ["work/a.json", "work/b.png", "work/.env", "work/client_secret_x.json", "work/token.json",
                "work/credentials/k.txt", "work/state.sqlite", "work/sub/c.txt"]:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x")
    got = [r for _, r in L.collect(["work"], ["*.png"], root=root)]
    assert got == ["work/a.json", "work/sub/c.txt"]


def test_collect_rejects_path_outside_repo(tmp_path):
    (tmp_path / "repo").mkdir()
    (tmp_path / "other").mkdir()
    with pytest.raises(SystemExit):
        L.collect(["../other"], root=tmp_path / "repo")


def test_select_changed_uses_size_and_sha_for_small_files(tmp_path):
    small, big = tmp_path / "s.json", tmp_path / "big.bin"
    small.write_text("aaaa")
    big.write_bytes(b"x" * (L.SMALL_FILE + 5))
    files = [(small, "s.json"), (big, "big.bin"), (tmp_path / "s.json", "new.json")]
    remote = {"s.json": (4, "0" * 64),                      # cùng kích thước, khác nội dung -> gửi lại
              "big.bin": (L.SMALL_FILE + 5, None),           # file lớn cùng kích thước -> bỏ qua
              "new.json": (4, L.sha256(small))}              # cùng sha -> bỏ qua
    assert [r for _, r in L.select_changed(files, remote)] == ["s.json"]


def test_remote_stat_parses_with_mock_ssh():
    class R_:
        stdout = "4\tabc\tdir/a.json\n999999999\t-\tdir/big.mp4\nrác\n"
    seen = {}

    def fake(host, cmd, **kw):
        seen.update(host=host, stdin=kw.get("stdin"))
        return R_()
    got = L.remote_stat("mint", ["dir/a.json", "dir/big.mp4"], run=fake)
    assert got == {"dir/a.json": (4, "abc"), "dir/big.mp4": (999999999, None)}
    assert seen["host"] == "mint" and seen["stdin"] == "dir/a.json\ndir/big.mp4\n"


def test_submit_job_installs_runner_submits_and_starts(monkeypatch):
    calls = []

    class Res:
        returncode, stdout, stderr = 0, "", ""

    def fake(host, cmd, **kw):
        calls.append(cmd)
        return Res()
    node.submit_job("mint", {"name": "x", "cmd": "echo"}, run=fake)
    assert "runner.py" in calls[0] and "runner.py submit" in calls[1] and "runner.py run" in calls[2]
    assert "nice -n 10" in calls[2]


def test_wait_done_returns_finished_job():
    seq = [{"running": {"name": "j"}, "queue": [], "done": []},
           {"running": None, "queue": [], "done": [{"name": "j", "rc": 0, "duration_s": 3}]}]

    class Res:
        returncode, stderr = 0, ""

        def __init__(self, out):
            self.stdout = out

    def fake(host, cmd, **kw):
        return Res(json.dumps(seq.pop(0))) if "status" in cmd else Res("")
    res = node.wait_done("mint", "j", poll=0, run=fake, sleep=lambda s: None)
    assert res["rc"] == 0


def test_no_hardcoded_hosts_or_secrets_in_tool_files():
    text = "".join(p.read_text(encoding="utf-8") for p in (Path(node.__file__).parent).glob("*.py"))
    import re
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", text)
    assert "/home/" not in text and "C:\\Users" not in text

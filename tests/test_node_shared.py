"""Máy phụ dùng chung (tools/node): thứ tự hàng đợi, chọn file đồng bộ, huỷ đúng tên. ssh được giả lập."""
from __future__ import annotations

import importlib.util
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


# ---- hai team dùng chung một mint ----

def test_cancel_refuses_other_team_unless_forced(q):
    R.submit({"name": "fs-a", "cmd": "x", "team": "fsbud"})
    assert R.cancel("fs-a", "mim-ck-cl") == "denied"
    assert [j["name"] for j in R.list_queue()] == ["fs-a"]
    assert R.cancel("fs-a", "fsbud") == "queued"
    R.submit({"name": "fs-b", "cmd": "x", "team": "fsbud"})
    assert R.cancel("fs-b", "mim-ck-cl", force=True) == "queued"


def test_cancel_running_other_team_denied(q):
    q.mkdir(parents=True, exist_ok=True)
    (q / "running.json").write_text(json.dumps({"name": "j", "team": "fsbud", "pgid": 7}), encoding="utf-8")
    killed = []
    assert R.cancel("j", "mim-ck-cl", kill=lambda g, s: killed.append(g)) == "denied"
    assert killed == []
    assert R.cancel("j", "fsbud", kill=lambda g, s: killed.append(g)) == "running"
    assert killed == [7]


def test_classify_heavy_detects_renders_not_owner_chrome():
    c = R.classify_heavy
    assert c(["python3", "hf_batch_render.py", "out", "--only", "x"], 5)
    assert c([".venv/bin/python", "motion/long/build_long.py", "t", "render"], 5)
    assert not c([".venv/bin/python", "motion/long/build_long.py", "t", "html"], 5)
    assert c(["/home/u/.cache/hyperframes/chrome/chrome-headless-shell", "--x"], 5)
    assert not c(["/opt/google/chrome/chrome", "--type=renderer"], 9999)
    assert c(["ffmpeg", "-i", "a.mp4"], 300) and not c(["ffmpeg", "-i", "a.mp4"], 3)
    assert not c(["bash", "-c", "python hf_batch_render.py x"], 5)     # chỉ tính tiến trình thật
    assert not c(["tail", "-f", "hf_batch_render.py"], 5)


@pytest.mark.skipif(sys.platform == "win32", reason="runner dùng fcntl/bash (chạy trên Linux)")
def test_runner_waits_for_foreign_render_then_runs(q, tmp_path, monkeypatch):
    monkeypatch.setenv("NODE_REPO", str(tmp_path))
    R.submit({"name": "job", "cmd": f"echo ran > {tmp_path / 'ran.txt'}", "team": "fsbud"})
    seq = [[{"pid": 99, "cmd": "python3 hf_batch_render.py x", "etimes": 500}],
           [{"pid": 99, "cmd": "python3 hf_batch_render.py x", "etimes": 501}], []]
    sleeps = []

    def fake_sleep(s):
        sleeps.append(s)
        assert not (tmp_path / "ran.txt").exists()      # chưa chạy khi còn render ngoài
        assert (q / "waiting.json").is_file()
    assert R.run_loop(foreign=lambda: seq.pop(0), sleep=fake_sleep) == 0
    assert sleeps == [60, 60]
    assert (tmp_path / "ran.txt").read_text().strip() == "ran"
    assert "đang có render ngoài hàng đợi: 99 python3 hf_batch_render.py" in (q / "runner.log").read_text(encoding="utf-8")
    assert not (q / "waiting.json").exists()


def test_busy_reports_running_foreign_and_free(q):
    assert R.busy(foreign=lambda: [])["busy"] is False
    info = R.busy(foreign=lambda: [{"pid": 5, "cmd": "ffmpeg", "etimes": 900}])
    assert info["busy"] and info["foreign"][0]["pid"] == 5
    assert "render ngoài hàng đợi" in node.fmt_busy(info) and "KHÔNG giết" in node.fmt_busy(info)
    import time
    (q / "running.json").write_text(json.dumps({"name": "fs-ep1", "team": "fsbud", "cmd": "python hf_batch_render.py",
                                                 "started": time.time() - 100, "eta_s": 1000, "pgid": 1}), encoding="utf-8")
    info = R.busy(foreign=lambda: [])
    assert info["busy"] and 880 <= info["eta_s"] <= 900
    text = node.fmt_busy(info)
    assert "BẬN" in text and "fs-ep1" in text and "fsbud" in text and "ETA" not in text.replace("ETA", "") and "còn khoảng" in text
    assert node.fmt_busy({"busy": False, "running": None, "queued": 0, "foreign": []}) == "RẢNH"


def test_default_team_env(monkeypatch):
    monkeypatch.setenv("NODE_TEAM", "fsbud")
    assert node.default_team() == "fsbud"
    monkeypatch.delenv("NODE_TEAM")
    assert node.default_team()


def test_render_on_node_builds_queue_command():
    spec = importlib.util.spec_from_file_location(
        "render_on_node", Path(__file__).resolve().parents[1] / "creator_v2" / "tools" / "ops" / "render_on_node.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    cmd = m.build_cmd("ck-abc", ["render", "final"])
    assert "build_long.py ck-abc render" in cmd and "build_long.py ck-abc final" in cmd and "ssh" not in cmd
    assert m.NODE_PY.is_file()
    with pytest.raises(SystemExit):
        m.build_cmd("x; rm -rf /", ["render"])
    with pytest.raises(SystemExit):
        m.build_cmd("ck", ["upload"])


@pytest.mark.parametrize("rel", [
    ".youtube_channels/phat_giao.json", "a/b/.youtube_channels/x.json", "intel_ro/x.txt", "a/yt_ro/b/c.csv",
    ".oci/config", "x/.ssh/id_rsa", "foo.json.bak", "a/b/foo.json.bak", "x__reauth.json", "a/y__reauth_old.txt",
    "A/.YouTube_Channels/x.json", "a/.SSH/k",
])
def test_is_never_blocks_key_dirs_and_patterns(rel):
    assert L.is_never(rel)
    assert L.is_never(rel.replace("/", "\\"))


def test_is_never_allows_normal():
    assert not L.is_never("output/long/x/final.mp4")
    assert not L.is_never("a/b/plan.json")


def test_archive_dir_quotes_dest_with_apostrophe(tmp_path, monkeypatch):
    src = tmp_path / "it's a dir"
    src.mkdir()
    (src / "a.txt").write_text("x")
    cmds = []

    def fake_ssh(host, cmd, **kw):
        cmds.append(cmd)
        return subprocess.CompletedProcess([], 0, stdout="", stderr="")

    class P:
        stdin = __import__("io").BytesIO()
        def __init__(self, args, **kw):
            cmds.append(args[-1])
            P.stdin = type("S", (), {"write": lambda s, b: len(b), "flush": lambda s: None, "close": lambda s: None})()
        def wait(self):
            return 0

    monkeypatch.setattr(L, "ssh", fake_ssh)
    monkeypatch.setattr(L.subprocess, "Popen", P)
    monkeypatch.setattr(L.tarfile, "open", lambda **kw: __import__("contextlib").nullcontext(type("T", (), {"add": lambda s, *a, **k: None})()))
    L.archive_dir(src, "t", host="h", root="/r")
    import shlex
    q = shlex.quote("/r/t/it's a dir")
    assert cmds and all(q in c for c in cmds)
    assert all("'/r/t/it's" not in c for c in cmds)

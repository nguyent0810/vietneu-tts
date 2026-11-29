"""29/11/2026: độ bền của lượt render Long (build_long.py). Không cần ffmpeg/node: mọi tiến trình con đều giả.

0. HYPERFRAMES_RENDER_DETACHED=1 cho mọi lệnh hyperframes render + tự dọn cây tiến trình con.
1. Nhịp tim, render.log, canh treo -> `render_stalled`.
2. Soát đứng hình từng chương TRƯỚC khi công bố video và key.
3/18. Tên chương sai trong `only` -> dừng, liệt kê tên hợp lệ.
4. Kiểm ổ đĩa trước render/final -> `disk_full`.
"""
import io
import re
import subprocess
import sys
from collections import namedtuple
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT / "motion" / "stier"), str(ROOT)]
import build_long as bl  # noqa: E402

OK = SimpleNamespace(returncode=0, stdout="", stderr="")
Usage = namedtuple("Usage", "total used free")
REAL_REFUSE_FROZEN = bl._refuse_frozen      # fixture `chapter` tắt cổng này; test mục 2 bật lại bản thật


class FakeProc:
    """Popen giả: `alive` lần wait() đầu hết giờ, sau đó thoát với `rc` (alive=None: treo mãi cho tới khi bị dừng)."""

    def __init__(self, alive=0, rc=0, stdout="", stderr="", on_wait=None):
        self.pid, self.returncode = 4242, None
        self.stdout, self.stderr = io.StringIO(stdout), io.StringIO(stderr)
        self.alive, self.rc, self.on_wait, self.killed = alive, rc, on_wait, False

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        if self.killed:
            self.returncode = -9
            return self.returncode
        if self.on_wait:
            self.on_wait()
        if self.alive is None or self.alive > 0:
            if self.alive:
                self.alive -= 1
            raise subprocess.TimeoutExpired("fake", timeout)
        self.returncode = self.rc
        return self.rc

    def kill(self):
        self.killed = True


@pytest.fixture
def popen(monkeypatch):
    """Thay Popen và subprocess.run (taskkill); trả về sổ ghi các lần gọi."""
    box = SimpleNamespace(proc=FakeProc(), popen=[], runs=[])

    def fake_popen(cmd, **kw):
        box.popen.append((cmd, kw))
        return box.proc

    def fake_run(cmd, **kw):
        box.runs.append((cmd, kw))
        if cmd[0] == "taskkill":
            box.proc.killed = True
        return SimpleNamespace(returncode=0, stdout="", stderr="")
    monkeypatch.setattr(bl.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(bl.subprocess, "run", fake_run)
    monkeypatch.setenv("LONG_RENDER_HEARTBEAT_S", "0.01")
    return box


@pytest.fixture
def chapter(tmp_path, monkeypatch):
    """Một chương ch01 đã có video + key cũ; mọi cổng nội dung tắt, tiến trình con giả."""
    od = tmp_path
    (od / "ch01").mkdir()
    out = od / "ch01" / "silent.mp4"
    out.write_bytes(b"old good video")
    (od / "ch01" / "data.js").write_text('window.CASE = {"dur": 10};', encoding="utf-8")
    key = out.with_suffix(".key")
    key.write_text("key")
    monkeypatch.setattr(bl.branch_gate, "refuse", lambda *a: None)
    for attr in ("_refuse_unreviewed_sheets", "_refuse_html_lint", "_refuse_floor", "_refuse_craft"):
        monkeypatch.setattr(bl, attr, lambda *a: None)
    monkeypatch.setattr(bl, "load", lambda *a: ({"channel": "MIM", "master": True}, [("ch01", {}), ("ch02", {})], od))
    monkeypatch.setattr(bl, "render_key", lambda *a: "key")
    monkeypatch.setattr(bl, "render_lock", lambda *a, **kw: nullcontext())
    monkeypatch.setattr(bl, "probe_dur", lambda p: 10.0)
    monkeypatch.setattr(bl, "_chapter_duration_ok", lambda *a: True)
    monkeypatch.setattr(bl, "_refuse_frozen", lambda *a: None)
    return out, key


def _render_ok(calls=None):
    def run(cmd, **kw):
        if calls is not None:
            calls.append((cmd, kw))
        Path(cmd[cmd.index("-o") + 1]).write_bytes(b"new video")
        return OK
    return run


# ---------------- 0: detached + dọn cây tiến trình ----------------
def test_run_sets_detached_env_for_plain_and_watched_calls(popen, tmp_path):
    bl.run(["ffmpeg"])
    assert popen.runs[0][1]["env"]["HYPERFRAMES_RENDER_DETACHED"] == "1"
    bl.run(["npx.cmd"], extra_env={"HF_CAPTURE_PARALLEL_STREAM": "true"}, watch=tmp_path / "t.mp4")
    env = popen.popen[0][1]["env"]
    assert env["HYPERFRAMES_RENDER_DETACHED"] == "1" and env["HF_CAPTURE_PARALLEL_STREAM"] == "true"
    assert bl.hf_env()["HYPERFRAMES_RENDER_DETACHED"] == "1"


def test_every_hyperframes_render_caller_opts_out_of_parent_watchdog():
    """Lệnh render nào không đi qua run()/hf_env() là lệnh sẽ chết theo shell đã gọi nó."""
    files = [ROOT / "motion" / "long" / f"{n}.py" for n in
             ("build_long", "brand_sting", "thumb", "still", "chart_demo", "diacritics_gallery")] + [ROOT / "motion" / "stier" / "build.py"]
    for f in files:
        src = f.read_text(encoding="utf-8")
        for m in re.finditer(r'"hyperframes", "render"', src):
            call = src[m.start():m.start() + 700]
            assert "hf_env()" in call or re.search(r"\br = run\(cmd", call), f"{f.name}: lệnh render thiếu HYPERFRAMES_RENDER_DETACHED"
    assert 'env["HYPERFRAMES_RENDER_DETACHED"] = "1"' in files[-1].read_text(encoding="utf-8")


def test_chapter_render_goes_through_watched_run(chapter, monkeypatch):
    out, key = chapter
    calls = []
    monkeypatch.setattr(bl, "run", _render_ok(calls))
    bl.do_render("demo", ["ch01"], force=True)
    cmd, kw = calls[0]
    assert Path(kw["watch"]) == Path(cmd[cmd.index("-o") + 1])
    assert Path(kw["log"]) == out.parent / "render.log"
    assert out.read_bytes() == b"new video" and key.read_text() == "key"


def test_keyboard_interrupt_kills_whole_process_tree(popen, tmp_path):
    def boom():
        raise KeyboardInterrupt
    popen.proc = FakeProc(on_wait=boom)
    with pytest.raises(KeyboardInterrupt):
        bl.run(["npx.cmd"], watch=tmp_path / "t.mp4")
    kills = [c for c, _ in popen.runs if c[0] == "taskkill"]
    if bl.os.name == "nt":
        assert kills == [["taskkill", "/PID", "4242", "/T", "/F"]]
        assert popen.popen[0][1]["creationflags"] == subprocess.CREATE_NEW_PROCESS_GROUP
    assert popen.proc.killed


def test_finished_child_is_not_killed(popen, tmp_path):
    r = bl.run(["npx.cmd"], watch=tmp_path / "t.mp4")
    assert r.returncode == 0 and not popen.proc.killed and not [c for c, _ in popen.runs if c[0] == "taskkill"]


# ---------------- 1: nhịp tim, log, canh treo ----------------
def test_output_is_teed_to_log_and_returned(popen, tmp_path):
    popen.proc = FakeProc(rc=3, stdout="dòng một\ndòng hai\n", stderr="lỗi tiếng Việt\n")
    log = tmp_path / "render.log"
    r = bl.run(["npx.cmd"], watch=tmp_path / "t.mp4", log=log)
    assert (r.returncode, r.stdout, r.stderr) == (3, "dòng một\ndòng hai\n", "lỗi tiếng Việt\n")
    text = log.read_text(encoding="utf-8")
    assert "dòng hai" in text and "lỗi tiếng Việt" in text


def test_heartbeat_line_while_child_runs(popen, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bl, "_render_bytes", lambda watch, since: 2_500_000)
    popen.proc = FakeProc(alive=3, on_wait=lambda: bl.time.sleep(0.02))
    assert bl.run(["npx.cmd"], watch=tmp_path / "t.mp4").returncode == 0
    beat = capsys.readouterr().out
    assert "render" in beat and "2.5 MB" in beat and "phút" in beat


def test_stall_kills_tree_and_exits_with_distinct_message(popen, tmp_path, monkeypatch):
    monkeypatch.setenv("LONG_RENDER_STALL_MIN", "0.001")          # 0,06 s
    monkeypatch.setattr(bl, "_render_bytes", lambda watch, since: 0)
    popen.proc = FakeProc(alive=None, on_wait=lambda: bl.time.sleep(0.03))
    with pytest.raises(SystemExit, match="render_stalled"):
        bl.run(["npx.cmd"], watch=tmp_path / "t.mp4", log=tmp_path / "render.log")
    assert popen.proc.killed


def test_growing_work_files_are_not_a_stall(popen, tmp_path, monkeypatch):
    monkeypatch.setenv("LONG_RENDER_STALL_MIN", "0.001")
    size = [0]

    def grow(watch, since):
        size[0] += 1000
        return size[0]
    monkeypatch.setattr(bl, "_render_bytes", grow)
    popen.proc = FakeProc(alive=8, on_wait=lambda: bl.time.sleep(0.03))
    assert bl.run(["npx.cmd"], watch=tmp_path / "t.mp4").returncode == 0 and not popen.proc.killed


def test_stall_watchdog_can_be_disabled(popen, tmp_path, monkeypatch):
    monkeypatch.setenv("LONG_RENDER_STALL_MIN", "0")
    monkeypatch.setattr(bl, "_render_bytes", lambda watch, since: 0)
    popen.proc = FakeProc(alive=6, on_wait=lambda: bl.time.sleep(0.02))
    assert bl.run(["npx.cmd"], watch=tmp_path / "t.mp4").returncode == 0


def test_render_bytes_counts_output_and_new_hyperframes_work_dir(tmp_path, monkeypatch):
    """Windows: hyperframes ghi video-only.mp4 vào %TEMP%/hf-render-*; file -o chỉ có lúc cuối."""
    tmp = tmp_path / "tmp"
    (tmp / "hf-render-abc").mkdir(parents=True)
    (tmp / "hf-render-abc" / "video-only.mp4").write_bytes(b"x" * 700)
    (tmp / "other").mkdir()
    (tmp / "other" / "big.bin").write_bytes(b"x" * 9999)
    monkeypatch.setattr(bl.tempfile, "gettempdir", lambda: str(tmp))
    watch = tmp_path / "ch01" / ".silent-1234.mp4"
    watch.parent.mkdir()
    assert bl._render_bytes(watch, bl.time.time()) == 700
    watch.write_bytes(b"y" * 50)
    assert bl._render_bytes(watch, bl.time.time()) == 750
    assert bl._render_bytes(watch, bl.time.time() + 3600) == 50      # thư mục của lượt render cũ không tính


# ---------------- 2: đứng hình trước khi công bố ----------------
def test_frozen_chapter_is_not_published_and_gets_no_key(chapter, monkeypatch):
    out, key = chapter
    import frozen_check
    monkeypatch.setattr(bl, "_refuse_frozen", REAL_REFUSE_FROZEN)
    seen = []
    monkeypatch.setattr(frozen_check, "check", lambda video, ff, dur: seen.append(Path(video).name) or True)
    monkeypatch.setattr(bl, "run", _render_ok())
    with pytest.raises(SystemExit, match="đứng hình"):
        bl.do_render("demo", ["ch01"], force=True)
    assert seen and seen[0].startswith(".silent-")                  # soát trên file tạm, trước LO.publish
    assert out.read_bytes() == b"old good video" and not key.exists()
    assert not list(out.parent.glob(".silent-*"))


def test_unreadable_frozen_check_blocks_publish(chapter, monkeypatch):
    out, key = chapter
    import frozen_check
    monkeypatch.setattr(bl, "_refuse_frozen", REAL_REFUSE_FROZEN)

    def broken(*a):
        raise ValueError("không trích được khung 10%")
    monkeypatch.setattr(frozen_check, "check", broken)
    monkeypatch.setattr(bl, "run", _render_ok())
    with pytest.raises(SystemExit, match="không kiểm được video đứng hình"):
        bl.do_render("demo", ["ch01"], force=True)
    assert out.read_bytes() == b"old good video" and not key.exists()


def test_moving_chapter_is_published(chapter, monkeypatch):
    out, key = chapter
    import frozen_check
    monkeypatch.setattr(bl, "_refuse_frozen", REAL_REFUSE_FROZEN)
    monkeypatch.setattr(frozen_check, "check", lambda *a: False)
    monkeypatch.setattr(bl, "run", _render_ok())
    bl.do_render("demo", ["ch01"], force=True)
    assert out.read_bytes() == b"new video" and key.read_text() == "key"


def test_cached_chapter_is_still_skipped_without_render_or_recheck(chapter, monkeypatch):
    """Hàng chờ đang chạy: chương đã render (key khớp) không được render lại vì các kiểm tra mới."""
    out, key = chapter
    monkeypatch.setattr(bl, "_refuse_frozen", lambda *a: pytest.fail("không soát lại chương cache"))
    monkeypatch.setattr(bl, "_refuse_disk_full", lambda *a, **kw: pytest.fail("không kiểm ổ cho chương cache"))
    monkeypatch.setattr(bl, "run", lambda *a, **kw: pytest.fail("không render lại chương cache"))
    bl.do_render("demo", ["ch01"])
    assert out.read_bytes() == b"old good video" and key.read_text() == "key"


# ---------------- 3 / 18: tên chương sai ----------------
@pytest.mark.parametrize("bad", ["ch3", "CH01", "ch01,", "ch99"])
def test_unknown_chapter_name_stops_render_and_lists_valid_names(chapter, monkeypatch, bad):
    monkeypatch.setattr(bl, "run", lambda *a, **kw: pytest.fail("không được render"))
    with pytest.raises(SystemExit) as e:
        bl.do_render("demo", [bad], force=True)
    assert bad in str(e.value) and "ch01, ch02" in str(e.value)


def test_unknown_chapter_name_stops_tts(chapter, monkeypatch):
    monkeypatch.setattr(bl, "is_legacy_topic", lambda t: True)
    monkeypatch.setattr(bl, "speak", lambda *a: pytest.fail("không được gọi TTS"))
    with pytest.raises(SystemExit, match="ch3"):
        bl.do_tts("demo", ["ch3"])


def test_one_bad_name_among_good_ones_still_stops(chapter):
    with pytest.raises(SystemExit, match="ch3"):
        bl.check_only(["ch01", "ch3"], [("ch01", {}), ("ch02", {})])


def test_no_chapters_at_all_is_an_error():
    with pytest.raises(SystemExit, match="không có chương nào"):
        bl.check_only(None, [])


def test_valid_names_and_no_filter_pass():
    chs = [("ch01", {}), ("ch02", {})]
    bl.check_only(None, chs)
    bl.check_only(["ch02"], chs)


def test_only_arg_drops_flags_and_takes_count():
    assert bl.only_arg("render", ["ch03", "--force"]) == ["ch03"]
    assert bl.only_arg("render", ["--draft"]) is None
    assert bl.only_arg("takes", ["3"]) is None                       # trước đây '3' lọc hết chương ở scene_gate
    assert bl.only_arg("takes", ["3", "ch02"]) == ["ch02"]
    assert bl.only_arg("render", ["3"]) == ["3"]                     # ngoài `takes`, số là tên sai -> check_only chặn


# ---------------- 4: ổ đĩa ----------------
def test_low_disk_stops_chapter_before_render_and_keeps_old_key(chapter, monkeypatch):
    out, key = chapter
    monkeypatch.setattr(bl.shutil, "disk_usage", lambda p: Usage(100e9, 99.5e9, 0.5e9))
    monkeypatch.setattr(bl, "run", lambda *a, **kw: pytest.fail("không được render khi ổ đầy"))
    with pytest.raises(SystemExit, match="disk_full: ch01"):
        bl.do_render("demo", ["ch01"], force=True)
    assert out.read_bytes() == b"old good video" and key.read_text() == "key"


def test_disk_floor_adds_needed_bytes_and_is_configurable(tmp_path, monkeypatch):
    monkeypatch.setattr(bl.shutil, "disk_usage", lambda p: Usage(100e9, 96e9, 4e9))
    bl._refuse_disk_full("ch01", tmp_path)                           # 4 GB >= sàn 3 GB
    with pytest.raises(SystemExit, match="disk_full: final"):
        bl._refuse_disk_full("final", tmp_path, need_bytes=2e9)      # cần 3 + 2 GB
    monkeypatch.setenv("LONG_MIN_FREE_GB", "10")
    with pytest.raises(SystemExit, match="disk_full"):
        bl._refuse_disk_full("ch01", tmp_path)
    monkeypatch.setenv("LONG_MIN_FREE_GB", "0")
    bl._refuse_disk_full("final", tmp_path, need_bytes=50e9)         # 0 = tắt


def test_unmeasurable_disk_warns_but_does_not_block(tmp_path, monkeypatch, capsys):
    def broken(p):
        raise OSError("no such drive")
    monkeypatch.setattr(bl.shutil, "disk_usage", broken)
    bl._refuse_disk_full("ch01", tmp_path)
    assert "không đo được dung lượng" in capsys.readouterr().out


@pytest.mark.parametrize("stderr", ["Error: ENOSPC: no space left on device, write",
                                    "av_interleaved_write_frame(): No space left on device",
                                    "There is not enough space on the disk."])
def test_disk_full_in_render_output_is_classified(chapter, monkeypatch, stderr):
    monkeypatch.setattr(bl, "run", lambda cmd, **kw: SimpleNamespace(returncode=1, stdout="", stderr=stderr))
    with pytest.raises(SystemExit, match="ch01: disk_full: render hỏng"):
        bl.do_render("demo", ["ch01"], force=True)


def test_ordinary_render_failure_is_not_called_disk_full(chapter, monkeypatch):
    monkeypatch.setattr(bl, "run", lambda cmd, **kw: SimpleNamespace(returncode=1, stdout="", stderr="TypeError: x is undefined"))
    with pytest.raises(SystemExit) as e:
        bl.do_render("demo", ["ch01"], force=True)
    assert "ch01: render hỏng" in str(e.value) and "disk_full" not in str(e.value)

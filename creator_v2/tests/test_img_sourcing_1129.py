"""Hồi quy cho đợt sửa đường lấy ảnh 29/11/2026 (GrokBot về 2/44 rồi im 50 phút; Muse 401; ảnh trùng/gán nhầm tên).

Không gọi mạng, không gọi muse-cli/webhook thật: mọi thứ ra ngoài đều là mock.
"""
import importlib.util
import io
import json
import subprocess
import sys
import urllib.error
from pathlib import Path
from unittest.mock import Mock

import pytest
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import muse_img_request as M  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(f"{name}_1129", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def png(shade: int, size=(8, 8)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (shade, shade, shade)).save(buf, "PNG")
    return buf.getvalue()


class Clock:
    """Đồng hồ giả: sleep() đẩy thời gian, không chờ thật."""
    def __init__(self):
        self.now = 1000.0
        self.hooks = []

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        for hook in self.hooks:
            hook(self.now - 1000.0)


# ---------------------------------------------------------------- ai_img_request.py (#5, #8, #10)

@pytest.fixture
def air(monkeypatch, tmp_path):
    mod = load("ai_img_request")
    root = tmp_path / "repo"
    prompts = root / "data/long/topic/ai_prompts.md"
    prompts.parent.mkdir(parents=True)
    prompts.write_text("## ai_01.png\na\n## ai_02.png\nb\n## ai_03.png\nc\n", encoding="utf-8")
    share = tmp_path / "shared"
    monkeypatch.setattr(mod, "ROOT", root)
    monkeypatch.setenv("GROKBOT_SHARE_DIR", str(share))
    monkeypatch.setenv("GROKBOT_WEBHOOK_URL", "https://hook.invalid/SECRET-PATH")
    monkeypatch.setenv("GROKBOT_WEBHOOK_KEY", "SECRET-KEY")
    clock = Clock()
    monkeypatch.setattr(mod.time, "time", clock.time)
    monkeypatch.setattr(mod.time, "sleep", clock.sleep)
    run = Mock(return_value=Mock(returncode=0))
    monkeypatch.setattr(mod.subprocess, "run", run)
    out = share / "topic/out"
    out.mkdir(parents=True)
    dest = root / "motion/hf/assets/long/topic/img/ai"
    return mod, clock, out, dest, run


def ok_response(*_a, **_k):
    response = Mock()
    response.__enter__ = Mock(return_value=Mock(status=200))
    response.__exit__ = Mock(return_value=False)
    return response


def test_timeout_still_copies_and_imports_delivered(air, monkeypatch, capsys):
    mod, clock, out, dest, run = air
    (out / "ai_01.png").write_bytes(png(1))
    monkeypatch.setattr(sys, "argv", ["x", "topic", "--no-send", "--wait", "100", "--stall", "0"])
    assert mod.main() == 1
    assert (dest / "ai_01.png").read_bytes() == png(1)
    assert not (dest / "ai_02.png").exists()
    assert not list(dest.glob("*.part"))
    run.assert_called_once()                       # ai_img_import vẫn chạy cho phần đã về
    text = capsys.readouterr().out
    assert "có 1/3, mới nhất ai_01.png" in text
    assert "hết 100s, còn thiếu 2: ['ai_02.png', 'ai_03.png']" in text


def test_rerun_requests_only_the_rest(air, monkeypatch):
    mod, clock, out, dest, run = air
    dest.mkdir(parents=True)
    (dest / "ai_01.png").write_bytes(png(1))       # đã chép về từ lần hết giờ trước
    sent = []

    def send(req, timeout):
        sent.append(json.loads(req.data))
        (out / "ai_02.png").write_bytes(png(2))
        (out / "ai_03.png").write_bytes(png(3))
        return ok_response()

    monkeypatch.setattr(mod.urllib.request, "urlopen", send)
    monkeypatch.setattr(sys, "argv", ["x", "topic", "--wait", "100"])
    assert mod.main() == 0
    assert "ai_02.png, ai_03.png" in sent[0]["instructions"] and "ai_01.png" not in sent[0]["instructions"]
    assert (dest / "ai_03.png").read_bytes() == png(3)


def test_stall_exits_early_with_distinct_message_and_code(air, monkeypatch, capsys):
    mod, clock, out, dest, run = air
    (out / "ai_01.png").write_bytes(png(1))
    monkeypatch.setattr(sys, "argv", ["x", "topic", "--no-send", "--wait", "100000", "--stall", "300"])
    assert mod.main() == mod.EXIT_STALL != 1
    assert clock.now - 1000.0 < 400                # không ngồi hết --wait
    text = capsys.readouterr().out
    assert "bot im lặng" in text and "hết 100000s" not in text
    assert (dest / "ai_01.png").exists()
    run.assert_called_once()


def test_heartbeat_at_least_every_minute(air, monkeypatch, capsys):
    mod, clock, out, dest, run = air
    monkeypatch.setattr(sys, "argv", ["x", "topic", "--no-send", "--wait", "200", "--stall", "0"])
    assert mod.main() == 1
    beats = [line for line in capsys.readouterr().out.splitlines() if line.startswith("có 0/3")]
    assert len(beats) >= 3                         # 0 s, ~60 s, ~120 s, ~180 s
    run.assert_not_called()                        # chưa có ảnh nào: không gọi import


def test_default_wait_scales_with_missing_count(air, monkeypatch, capsys):
    mod, clock, out, dest, run = air
    prompts = mod.ROOT / "data/long/topic/ai_prompts.md"
    prompts.write_text("".join(f"## ai_{i:02d}.png\nx\n" for i in range(1, 45)), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", "topic", "--no-send", "--stall", "0"])
    assert mod.main() == 1
    assert f"hết {44 * mod.PER_FILE}s" in capsys.readouterr().out


def test_half_written_empty_and_corrupt_files_are_not_delivered(air, monkeypatch, capsys):
    mod, clock, out, dest, run = air
    full = png(2, (64, 64))
    (out / "ai_01.png").write_bytes(b"")                    # 0 byte
    (out / "ai_02.png").write_bytes(full[: len(full) // 2])  # bot đang ghi dở
    (out / "ai_03.png").write_bytes(b"not an image")        # hỏng hẳn
    clock.hooks.append(lambda elapsed: elapsed > 40 and (out / "ai_02.png").write_bytes(full))
    monkeypatch.setattr(sys, "argv", ["x", "topic", "--no-send", "--wait", "120", "--stall", "0"])
    assert mod.main() == 1
    assert (dest / "ai_02.png").read_bytes() == full        # chỉ chép khi đã đủ và mở được
    assert not (dest / "ai_01.png").exists() and not (dest / "ai_03.png").exists()


def test_growing_file_needs_two_equal_polls(tmp_path, monkeypatch):
    mod = load("ai_img_request")
    clock = Clock()
    monkeypatch.setattr(mod.time, "time", clock.time)
    monkeypatch.setattr(mod.time, "sleep", clock.sleep)
    checked = []
    monkeypatch.setattr(mod, "file_ok", lambda p: checked.append(p.stat().st_size) or True)
    f = tmp_path / "ai_01.png"
    f.write_bytes(b"a")
    sizes = iter([b"ab", b"abc"])
    clock.hooks.append(lambda _e: f.write_bytes(next(sizes, b"abc")))
    ready, why = mod.wait_delivery(["ai_01.png"], tmp_path, wait=600, stall=0)
    assert (ready, why) == (["ai_01.png"], None)
    assert checked == [3]                                   # không đụng tới file khi cỡ còn đổi


def test_zero_byte_in_dest_is_replaced_and_rerequested(air, monkeypatch):
    mod, clock, out, dest, run = air
    dest.mkdir(parents=True)
    (dest / "ai_01.png").write_bytes(b"")
    for i in (1, 2, 3):
        (out / f"ai_{i:02d}.png").write_bytes(png(i))
    monkeypatch.setattr(sys, "argv", ["x", "topic", "--no-send", "--wait", "0"])
    assert mod.main() == 0
    assert (dest / "ai_01.png").read_bytes() == png(1)


@pytest.mark.parametrize("code, hint", [(401, True), (403, True), (500, False)])
def test_webhook_http_error_prints_status_never_url_or_key(air, monkeypatch, capsys, code, hint):
    mod, clock, out, dest, run = air

    def fail(req, timeout):
        raise urllib.error.HTTPError(req.full_url, code, "Nope", {}, None)

    monkeypatch.setattr(mod.urllib.request, "urlopen", fail)
    monkeypatch.setattr(sys, "argv", ["x", "topic", "--wait", "1"])
    assert mod.main() == 1
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert f"HTTP {code} Nope" in text
    assert ("khoá webhook sai hoặc hết hạn" in text) is hint
    assert "SECRET" not in text and "hook.invalid" not in text


def test_webhook_network_error_prints_class_only(air, monkeypatch, capsys):
    mod, clock, out, dest, run = air

    def fail(req, timeout):
        raise urllib.error.URLError(ConnectionRefusedError("refused by hook.invalid/SECRET-PATH"))

    monkeypatch.setattr(mod.urllib.request, "urlopen", fail)
    monkeypatch.setattr(sys, "argv", ["x", "topic", "--wait", "1"])
    assert mod.main() == 1
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert "ConnectionRefusedError" in text
    assert "SECRET" not in text and "hook.invalid" not in text


# ---------------------------------------------------------------- ai_img_import.py (#9)

def test_import_continues_past_bad_file_and_exits_1(tmp_path, monkeypatch, capsys):
    mod = load("ai_img_import")
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    src = tmp_path / "motion/hf/assets/long/topic/img/ai"
    src.mkdir(parents=True)
    (src / "ai_01.png").write_bytes(png(1))
    (src / "ai_02.png").write_bytes(png(2, (64, 64))[:40])   # cụt
    (src / "ai_03.png").write_bytes(png(3))
    monkeypatch.setattr(sys, "argv", ["ai_img_import.py", "topic"])
    assert mod.main() == 1
    dst = tmp_path / "output/long/topic/img"
    assert (dst / "ai01.jpg").is_file() and (dst / "ai03.jpg").is_file()   # ảnh sau ảnh hỏng vẫn được import
    assert not (dst / "ai02.jpg").exists() and not list(dst.glob("*.part"))
    assert Image.open(dst / "ai03.jpg").size == (1920, 1080)
    assert "!! ai_02.png hỏng" in capsys.readouterr().out


def test_import_all_good_returns_0(tmp_path, monkeypatch):
    mod = load("ai_img_import")
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    src = tmp_path / "motion/hf/assets/long/topic/img/ai"
    src.mkdir(parents=True)
    (src / "ai_01.png").write_bytes(png(1))
    monkeypatch.setattr(sys, "argv", ["ai_img_import.py", "topic"])
    assert mod.main() == 0
    meta = json.loads((tmp_path / "output/long/topic/img/ai01.json").read_text(encoding="utf-8"))
    assert {k: meta[k] for k in ("file", "license", "artist")} == {"file": "EXT:ai:ai_01", "license": "no restrictions", "artist": ""}
    extra = set(meta) - {"file", "license", "artist"}   # #984: file phụ có thêm đúng một trường băm ảnh, ba trường cũ giữ nguyên
    assert extra in ({"phash"}, {"dhash"})


# ---------------------------------------------------------------- fetch_broll.py (#10)

def test_fetch_broll_writes_via_part_and_leaves_no_partial(tmp_path, monkeypatch):
    mod = load("fetch_broll")
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["fetch_broll.py", "topic"])
    chapter = tmp_path / "data/long/topic/ch01.json"
    chapter.parent.mkdir(parents=True)
    chapter.write_text(json.dumps({"scenes": [{"vid": 1}, {"vid": 2}]}), encoding="utf-8")
    catalog = tmp_path / "output/long/other/broll/index.json"
    catalog.parent.mkdir(parents=True)
    catalog.write_text(json.dumps({str(v): {"files": [{"w": 1920, "h": 1080, "link": f"u{v}"}]} for v in (1, 2)}),
                       encoding="utf-8")
    dest = tmp_path / "output/long/topic/broll"
    replaced = []
    real_replace = mod.os.replace

    def replace(src, dst):
        if Path(dst).name == "2.mp4":
            raise OSError("bị giết giữa lúc ghi")
        replaced.append((Path(src).name, Path(dst).name))
        real_replace(src, dst)

    monkeypatch.setattr(mod.os, "replace", replace)

    class Response:
        content = b"y" * 11000

        def raise_for_status(self):
            pass

    class Client:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, url):
            return Response()

    monkeypatch.setattr(mod.httpx, "Client", Client)
    assert mod.main() == 1
    assert ("1.mp4.part", "1.mp4") in replaced and ("index.json.part", "index.json") in replaced
    assert (dest / "1.mp4").read_bytes() == b"y" * 11000
    assert not (dest / "2.mp4").exists()                    # không có clip cụt nằm ở tên thật
    assert not list(dest.glob("*.part"))
    assert list(json.loads((dest / "index.json").read_text(encoding="utf-8"))) == ["1"]


# ---------------------------------------------------------------- muse_img_request.py (#6, #7)

DOC = "".join(f"## ai_{i:02d}.png\n- Prompt: scene {i}\n\n" for i in range(1, 13))


class FakeMuse:
    """Giả muse-cli: mỗi `send` sinh một ảnh trong thread (trừ khi `silent`), `download` ghi file ảnh ra thư mục."""

    def __init__(self):
        self.threads = {}            # thread -> [{"seq", "kind", "message_id"}]
        self.blobs = {}              # message_id -> bytes
        self.calls = []
        self.sends = []              # (thread, prompt)
        self.seq = 0
        self.new_threads = 0
        self.silent = set()          # prompt chứa chuỗi này -> agent không trả ảnh
        self.repeat_on = set()       # thread trả lại NGUYÊN ảnh trước đó (lỗi Muse 29/11)
        self.fail = {}               # lệnh -> exception ném ra
        self.session_start_fails = False

    def add_image(self, thread, data):
        self.seq += 1
        mid = f"m{self.seq}"
        self.threads.setdefault(thread, []).append({"seq": self.seq, "kind": "image", "message_id": mid})
        self.blobs[mid] = data
        return mid

    def __call__(self, *args, timeout=120):
        cmd = args[0]
        self.calls.append(args)
        if cmd in self.fail:
            error = self.fail[cmd]
            raise error(args) if callable(error) and not isinstance(error, BaseException) else error
        if cmd == "session-start":
            if self.session_start_fails:
                raise RuntimeError("muse-cli session-start lỗi: 500")
            self.new_threads += 1
            thread = f"T{self.new_threads}"
            self.threads[thread] = []
            return json.dumps({"session_id": thread})
        thread = args[args.index("--thread") + 1]
        if cmd == "files":
            return json.dumps(self.threads.get(thread, []))
        if cmd == "send":
            prompt = args[-1]
            self.sends.append((thread, prompt))
            if any(s in prompt for s in self.silent):
                return ""
            rows = self.threads.get(thread, [])
            if thread in self.repeat_on and rows:
                self.add_image(thread, self.blobs[rows[-1]["message_id"]])
            else:
                self.add_image(thread, png(len(self.sends) % 250, (8 + len(self.sends), 8)))
            return ""
        if cmd == "download":
            out = Path(args[args.index("-o") + 1])
            (out / f"media-{args[1]}.png").write_bytes(self.blobs[args[1]])
            return ""
        raise AssertionError(f"lệnh lạ: {cmd}")


@pytest.fixture
def muse(monkeypatch, tmp_path):
    root = tmp_path / "repo"
    prompts = root / "data/long/topic/ai_prompts.md"
    prompts.parent.mkdir(parents=True)
    prompts.write_text(DOC, encoding="utf-8")
    fake = FakeMuse()
    clock = Clock()
    monkeypatch.setattr(M, "ROOT", root)
    monkeypatch.setattr(M, "muse", fake)
    monkeypatch.setattr(M, "ROTATE_EVERY", 8)
    monkeypatch.setattr(M.time, "time", clock.time)
    monkeypatch.setattr(M.time, "sleep", clock.sleep)
    run = Mock(return_value=Mock(returncode=0))
    monkeypatch.setattr(M.subprocess, "run", run)
    out = root / "motion/hf/assets/long/topic/img/ai"
    od = root / "output/long/topic"

    def go(*argv):
        monkeypatch.setattr(sys, "argv", ["muse_img_request.py", "topic", *argv])
        return M.main()

    return fake, go, out, od, run


def test_muse_happy_path_and_rotation_every_8(muse):
    fake, go, out, od, run = muse
    assert go("--wait", "30") == 0
    assert len(list(out.glob("ai_*.png"))) == 12 and not list(out.glob("*.part"))
    threads = [t for t, _ in fake.sends]
    assert threads == ["T1"] * 8 + ["T2"] * 4               # đổi luồng sau 8 ảnh
    assert (od / "muse_thread.txt").read_text(encoding="utf-8") == "T2"
    assert json.loads((od / "muse_pending.json").read_text(encoding="utf-8")) == {}
    run.assert_called_once()
    for i, (_, prompt) in enumerate(fake.sends, 1):          # mỗi tên nhận đúng ảnh của prompt mình
        assert f"scene {i}" in prompt
        assert (out / f"ai_{i:02d}.png").read_bytes() == fake.blobs[fake.threads[threads[i - 1]][(i - 1) % 8]["message_id"]]


def test_muse_rotate_env_zero_disables(muse, monkeypatch):
    fake, go, out, od, run = muse
    monkeypatch.setattr(M, "ROTATE_EVERY", 0)
    assert go("--wait", "30") == 0
    assert {t for t, _ in fake.sends} == {"T1"}


def test_muse_timeout_marker_does_not_point_at_previous_image(muse):
    """ai_02 hết giờ: không ghi id ảnh ai_01; ai_03 đi luồng mới; chạy lại lấy đúng ảnh về muộn của ai_02."""
    fake, go, out, od, run = muse
    fake.silent.add("scene 2\n")
    fake.silent.add("scene 2")
    assert go("--only", "ai_01,ai_02,ai_03", "--wait", "30") == 1
    assert (out / "ai_01.png").is_file() and (out / "ai_03.png").is_file() and not (out / "ai_02.png").exists()
    mark = json.loads((od / "muse_pending.json").read_text(encoding="utf-8"))["ai_02.png"]
    assert mark == {"thread": "T1", "seen": [1]}             # mốc = thread + seq đã có, không phải message id cũ
    assert [t for t, _ in fake.sends] == ["T1", "T1", "T2"]  # sau hết giờ, ảnh kế tiếp sang luồng mới
    run.assert_called_once()                                 # import vẫn chạy cho ảnh đã lấy được

    late = fake.add_image("T1", png(200, (33, 8)))           # ảnh ai_02 về muộn trong luồng cũ
    sends_before = len(fake.sends)
    fake.silent.clear()
    assert go("--only", "ai_01,ai_02,ai_03", "--wait", "30") == 0
    assert len(fake.sends) == sends_before                   # không gửi lại prompt
    assert (out / "ai_02.png").read_bytes() == fake.blobs[late]
    assert (out / "ai_02.png").read_bytes() != (out / "ai_01.png").read_bytes()
    assert json.loads((od / "muse_pending.json").read_text(encoding="utf-8")) == {}


def test_muse_rerun_without_late_image_resends_on_fresh_thread(muse):
    fake, go, out, od, run = muse
    fake.silent.add("scene 2")
    assert go("--only", "ai_01,ai_02", "--wait", "30") == 1
    fake.silent.clear()
    assert go("--only", "ai_01,ai_02", "--wait", "30") == 0
    assert fake.sends[-1][0] == "T2" and "scene 2" in fake.sends[-1][1]
    assert (out / "ai_02.png").read_bytes() != (out / "ai_01.png").read_bytes()


def test_muse_legacy_pending_message_id_is_ignored(muse):
    fake, go, out, od, run = muse
    od.mkdir(parents=True)
    (od / "muse_thread.txt").write_text("T0", encoding="utf-8")
    old = fake.add_image("T0", png(9))
    out.mkdir(parents=True)
    (out / "ai_01.png").write_bytes(fake.blobs[old])
    (od / "muse_pending.json").write_text(json.dumps({"ai_02.png": old}), encoding="utf-8")   # id của ảnh TRƯỚC
    assert go("--only", "ai_02", "--wait", "30") == 0
    assert not any(c[0] == "download" and c[1] == old for c in fake.calls)
    assert (out / "ai_02.png").read_bytes() != (out / "ai_01.png").read_bytes()


def test_muse_duplicate_hash_rejected_then_fresh_thread_retry(muse, capsys):
    fake, go, out, od, run = muse
    fake.repeat_on.add("T1")                                 # T1 trả lại nguyên ảnh trước cho prompt sau
    assert go("--only", "ai_01,ai_02", "--wait", "30") == 0
    assert [t for t, _ in fake.sends] == ["T1", "T1", "T2"]  # ai_02 trùng -> luồng mới, gửi lại đúng 1 lần
    assert (out / "ai_02.png").read_bytes() != (out / "ai_01.png").read_bytes()
    assert "TRÙNG" in capsys.readouterr().out


def test_muse_duplicate_twice_is_failed_not_saved(muse, monkeypatch):
    fake, go, out, od, run = muse
    fake.repeat_on.update({"T1", "T2"})
    out.mkdir(parents=True)
    existing = png(77)
    (out / "ai_01.png").write_bytes(existing)
    fake.add_image("T1", existing)
    fake.add_image("T2", existing)                           # luồng mới cũng trả ảnh cũ
    od.mkdir(parents=True)
    (od / "muse_thread.txt").write_text("T1", encoding="utf-8")
    real_start = fake.__call__

    def call(*args, timeout=120):
        if args[0] == "session-start":
            fake.calls.append(args)
            return json.dumps({"session_id": "T2"})
        return real_start(*args, timeout=timeout)

    monkeypatch.setattr(M, "muse", call)
    assert go("--only", "ai_01,ai_02", "--wait", "30") == 1
    assert not (out / "ai_02.png").exists()
    assert len(fake.sends) == 2                              # thử lại đúng một lần


def test_muse_auth_error_aborts_whole_run_with_one_line(muse, capsys, monkeypatch):
    fake, go, out, od, run = muse
    real = fake.__call__

    def call(*args, timeout=120):
        if args[0] == "send" and len(fake.sends) >= 2:
            raise M.MuseAuthError("muse-cli send: hết phiên đăng nhập")
        return real(*args, timeout=timeout)

    monkeypatch.setattr(M, "muse", call)
    assert go("--wait", "30") == M.EXIT_AUTH
    assert M.EXIT_AUTH not in (0, 1)
    text = capsys.readouterr().out
    assert text.count("hết phiên đăng nhập") == 1 and "Traceback" not in text
    assert len(fake.sends) == 2                              # không thử tiếp 10 ảnh còn lại
    assert len(list(out.glob("ai_*.png"))) == 2
    run.assert_called_once()                                 # 2 ảnh đã lấy vẫn được import


def test_muse_auth_error_at_start_sends_nothing_and_skips_import(muse, capsys):
    fake, go, out, od, run = muse
    fake.fail["files"] = M.MuseAuthError("401")
    assert go("--wait", "30") == M.EXIT_AUTH
    assert fake.sends == []
    assert "hết phiên đăng nhập" in capsys.readouterr().out
    run.assert_not_called()


@pytest.mark.parametrize("stderr", ["HTTP 401 Unauthorized", "Error: cookie expired, please log in", "unauthorized"])
def test_muse_wrapper_classifies_auth_errors(monkeypatch, stderr):
    monkeypatch.setattr(M.subprocess, "run", lambda *a, **k: Mock(returncode=1, stderr=stderr, stdout=""))
    with pytest.raises(M.MuseAuthError):
        M.muse("files", "--thread", "t")


def test_muse_wrapper_other_errors_stay_plain(monkeypatch):
    monkeypatch.setattr(M.subprocess, "run", lambda *a, **k: Mock(returncode=1, stderr="HTTP 500 upstream", stdout=""))
    with pytest.raises(RuntimeError) as error:
        M.muse("files", "--thread", "t")
    assert not isinstance(error.value, M.MuseAuthError)


def test_muse_per_image_errors_are_recorded_and_import_still_runs(muse, capsys, monkeypatch):
    fake, go, out, od, run = muse
    real = fake.__call__

    def call(*args, timeout=120):
        if args[0] == "send" and "scene 2" in args[-1]:
            raise subprocess.TimeoutExpired("muse-cli", 200)
        if args[0] == "download" and "scene 3" in fake.sends[-1][1]:
            raise RuntimeError("muse-cli download lỗi: 502")
        return real(*args, timeout=timeout)

    monkeypatch.setattr(M, "muse", call)
    assert go("--only", "ai_01,ai_02,ai_03,ai_04", "--wait", "30") == 1
    assert sorted(p.name for p in out.glob("ai_*.png")) == ["ai_01.png", "ai_04.png"]
    text = capsys.readouterr().out
    assert "!! thiếu 2: ai_02.png, ai_03.png" in text and "Traceback" not in text
    run.assert_called_once()
    pending = json.loads((od / "muse_pending.json").read_text(encoding="utf-8"))
    assert set(pending) == {"ai_02.png", "ai_03.png"}


def test_muse_failed_seen_snapshot_never_sends(muse):
    """Chụp `seen` lỗi: trước đây seen rỗng -> ảnh cũ thành 'ảnh mới'. Giờ không gửi, ảnh tính là hỏng."""
    fake, go, out, od, run = muse
    od.mkdir(parents=True)
    (od / "muse_thread.txt").write_text("T0", encoding="utf-8")
    fake.add_image("T0", png(5))
    fake.fail["files"] = RuntimeError("muse-cli files lỗi: 502")
    assert go("--only", "ai_01", "--wait", "30") == 1
    assert fake.sends == [] and not (out / "ai_01.png").exists()


def test_muse_poll_tolerates_blips_then_gives_up(monkeypatch):
    monkeypatch.setattr(M.time, "sleep", lambda _s: None)
    answers = iter([RuntimeError("502"), RuntimeError("502"), [{"seq": 5, "kind": "image", "message_id": "x"}]])

    def images(_thread):
        value = next(answers)
        if isinstance(value, Exception):
            raise value
        return value

    monkeypatch.setattr(M, "thread_images", images)
    assert M.wait_new_image("t", set(), wait=30, poll=0)["message_id"] == "x"
    monkeypatch.setattr(M, "thread_images", Mock(side_effect=RuntimeError("502")))
    with pytest.raises(RuntimeError):
        M.wait_new_image("t", set(), wait=30, poll=0)
    monkeypatch.setattr(M, "thread_images", Mock(side_effect=M.MuseAuthError("401")))
    with pytest.raises(M.MuseAuthError):
        M.wait_new_image("t", set(), wait=30, poll=0)


def test_muse_no_new_thread_after_timeout_stops_batch(muse, capsys):
    fake, go, out, od, run = muse
    fake.silent.add("scene 1")
    od.mkdir(parents=True)
    (od / "muse_thread.txt").write_text("T0", encoding="utf-8")
    fake.session_start_fails = True
    assert go("--only", "ai_01,ai_02,ai_03", "--wait", "30") == 1
    assert len(fake.sends) == 1                              # không gửi ai_02/03 vào luồng còn ảnh treo
    assert "!! thiếu 3" in capsys.readouterr().out


def test_muse_accepts_faces_flag(muse):
    fake, go, out, od, run = muse
    assert go("--only", "ai_01", "--faces", "--wait", "30") == 0

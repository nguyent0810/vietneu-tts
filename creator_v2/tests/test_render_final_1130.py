"""30/11/2026: dọn cây tiến trình cho lệnh hyperframes nhỏ, hạn chờ ffmpeg ở bước final (`final_stalled`),
dấu .frozen_ok để final không soát đứng hình lại, và mood nhạc dự phòng. Không ffmpeg, không node: tiến trình con giả."""
import hashlib
import json
import re
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT / "motion" / "stier"), str(ROOT),
                str(ROOT / "scripts")]
import audio_lint as AL  # noqa: E402
import build_long as bl  # noqa: E402
import long_output as LO  # noqa: E402
import variety  # noqa: E402

OK = SimpleNamespace(returncode=0, stdout="", stderr="")
REAL_REFUSE_FROZEN = bl._refuse_frozen
TOKEN = hashlib.sha256(b"key").hexdigest()


# ---------------- 1. run_hf: lệnh hyperframes nhỏ ----------------
class Proc:
    def __init__(self, raises=None, rc=0):
        self.pid, self.returncode, self.raises, self.rc, self.killed = 77, None, raises, rc, False

    def communicate(self):
        if self.raises:
            raise self.raises
        self.returncode = self.rc
        return "out", "err"

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        self.returncode = -9
        return -9

    def kill(self):
        self.killed = True


@pytest.fixture
def hf(monkeypatch):
    box = SimpleNamespace(proc=Proc(), popen=[], runs=[])

    def fake_popen(cmd, **kw):
        box.popen.append((cmd, kw))
        return box.proc
    monkeypatch.setattr(bl.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(bl.subprocess, "run", lambda cmd, **kw: box.runs.append(cmd) or OK)
    return box


def test_run_hf_returns_like_subprocess_run_with_detached_env_and_own_group(hf, tmp_path):
    r = bl.run_hf(["npx.cmd", "x"], cwd=tmp_path)
    assert (r.returncode, r.stdout, r.stderr) == (0, "out", "err")
    cmd, kw = hf.popen[0]
    assert cmd == ["npx.cmd", "x"] and kw["cwd"] == tmp_path
    assert kw["env"]["HYPERFRAMES_RENDER_DETACHED"] == "1"
    assert kw["text"] and kw["encoding"] == "utf-8" and kw["errors"] == "replace"
    if sys.platform == "win32":
        assert kw["creationflags"] == subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        assert kw["start_new_session"] is True
    assert hf.runs == []      # tiến trình tự xong: không taskkill


def test_run_hf_passes_through_nonzero_exit(hf):
    hf.proc = Proc(rc=3)
    assert bl.run_hf(["npx.cmd"]).returncode == 3


@pytest.mark.parametrize("exc", [KeyboardInterrupt(), SystemExit("stop"), RuntimeError("boom")])
def test_run_hf_kills_whole_tree_on_any_exception(hf, exc):
    hf.proc = Proc(raises=exc)
    with pytest.raises(type(exc)):
        bl.run_hf(["npx.cmd"])
    if sys.platform == "win32":
        assert hf.runs == [["taskkill", "/PID", "77", "/T", "/F"]]


def test_small_hyperframes_callers_use_run_hf():
    for name in ("thumb", "still", "brand_sting", "chart_demo", "diacritics_gallery"):
        src = (ROOT / "motion" / "long" / f"{name}.py").read_text(encoding="utf-8")
        calls = re.findall(r"(\S+)\(\[(?:\"npx\.cmd\"|BL\.NPX)", src)
        assert calls and all(c == "BL.run_hf" for c in calls), f"{name}: lệnh hyperframes render không dọn cây tiến trình: {calls}"


# ---------------- 2. hạn chờ ffmpeg ở bước final ----------------
def test_final_timeout_scales_with_duration():
    assert bl.final_timeout(10) == 300
    assert bl.final_timeout(1000) == 3000
    assert bl.final_timeout(None) == 300 and bl.final_timeout(float("nan")) == 300


def test_run_final_passes_timeout_and_reports_stall(monkeypatch):
    seen = []
    monkeypatch.setattr(bl, "run", lambda cmd, **kw: seen.append(kw) or OK)
    assert bl._run_final("ch01 mixpad", ["ffmpeg"], 200) is OK
    assert seen == [{"timeout": 600}]

    def hang(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    monkeypatch.setattr(bl, "run", hang)
    with pytest.raises(SystemExit, match=r"final_stalled: ch01 mixpad: .*600 s"):
        bl._run_final("ch01 mixpad", ["ffmpeg"], 200)


def _wav(tmp_path, seconds):
    import numpy as np
    import soundfile as sf
    p = tmp_path / "voice.wav"
    sf.write(str(p), np.zeros(int(8000 * seconds), dtype="float32"), 8000)      # 8 kHz: load() phải đi qua ffmpeg
    return p


def test_audio_lint_timeout_from_wav_header_and_unknown_duration(tmp_path, monkeypatch):
    assert AL.media_timeout(_wav(tmp_path, 2)) == 300
    monkeypatch.setattr(AL.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=0, stdout="1000.0\n", stderr=""))
    assert AL.media_timeout(tmp_path / "final.mp4", "ffmpeg") == 3000
    monkeypatch.setattr(AL.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=1, stdout="", stderr="x"))
    assert AL.media_timeout(tmp_path / "final.mp4", "ffmpeg") == AL.TIMEOUT_UNKNOWN_S


@pytest.mark.parametrize("step,call", [
    ("audio_lint.mastered_voice", lambda p: AL.mastered_voice(p, "highpass=f=80", "ffmpeg")),
    ("audio_lint.load", lambda p: AL.load(p, "ffmpeg")),
    ("audio_lint.true_peak", lambda p: AL.true_peak(p, "ffmpeg")),
])
def test_audio_lint_ffmpeg_calls_time_out_as_final_stalled(tmp_path, monkeypatch, step, call):
    p = _wav(tmp_path, 1)
    seen = []

    def hang(cmd, **kw):
        seen.append(kw.get("timeout"))
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    monkeypatch.setattr(AL.subprocess, "run", hang)
    with pytest.raises(SystemExit, match=f"final_stalled: {step}: ") as e:
        call(p)
    assert seen == [300] and isinstance(e.value, AL.Stalled)


def test_audio_lint_commands_unchanged(tmp_path, monkeypatch):
    """Chỉ thêm timeout; lệnh ffmpeg (chuỗi lọc) giữ nguyên."""
    import numpy as np
    p = _wav(tmp_path, 1)
    seen = []

    def fake(cmd, **kw):
        seen.append((cmd, kw))
        return SimpleNamespace(returncode=0, stdout=np.zeros(4, "<f4").tobytes(), stderr=b"")
    monkeypatch.setattr(AL.subprocess, "run", fake)
    assert AL.mastered_voice(p, "highpass=f=80", "ff").shape == (4,)
    assert seen[0][0] == ["ff", "-v", "error", "-i", str(p), "-af", f"aresample={AL.SR},highpass=f=80", "-f", "f32le", "-ac", "1", "-"]
    assert seen[0][1] == {"capture_output": True, "timeout": 300}


# ---------------- final giả (như test_long_atomic_render) ----------------
@pytest.fixture
def final(tmp_path, monkeypatch):
    od = tmp_path / "out"
    for n in ("ch01", "ch02"):
        (od / n).mkdir(parents=True)
        (od / n / "silent.mp4").write_bytes(b"video")
        (od / n / "silent.key").write_text("key")
        (od / n / "data.js").write_text('window.CASE = {"dur": 10};', encoding="utf-8")
        (od / n / "voice.wav").write_bytes(b"v")
    monkeypatch.setattr(bl.branch_gate, "refuse", lambda *a: None)
    for attr in ("_refuse_unreviewed_sheets", "_refuse_html_lint", "_refuse_floor", "_refuse_craft", "_refuse_factcheck",
                 "_refuse_stale_voice", "_refuse_disk_full", "_check_first_frames"):
        monkeypatch.setattr(bl, attr, lambda *a, **kw: None)
    monkeypatch.setattr(bl, "is_legacy_topic", lambda t: True)
    monkeypatch.setattr(bl, "load", lambda *a: ({"channel": "MIM", "master": True}, [("ch01", {}), ("ch02", {})], od))
    monkeypatch.setattr(bl, "render_key", lambda *a: "key")
    monkeypatch.setattr(bl, "render_lock", lambda *a, **kw: nullcontext())
    monkeypatch.setattr(bl, "probe_dur", lambda p: 200.0)
    monkeypatch.setattr(bl, "_chapter_duration_ok", lambda *a: True)
    monkeypatch.setattr(bl, "_write_final_commit", lambda out: None)
    monkeypatch.setattr(AL, "check_parts", lambda parts, sfx: [])
    monkeypatch.setattr(AL, "check_voices", lambda *a: ([], [], {}))
    monkeypatch.setattr(AL, "check_final", lambda p, ff: ([], {"tp": -1.5, "lufs": -14.0}))
    box = SimpleNamespace(od=od, runs=[], frozen=[], hang=None)
    monkeypatch.setattr(bl, "_refuse_frozen", lambda video, name: box.frozen.append(name))

    def fake_run(cmd, **kw):
        if Path(str(cmd[1])).name == "srt.py":
            Path(cmd[cmd.index("--out") + 1]).write_text("SRT", encoding="utf-8")
            return OK
        out = Path(cmd[-1])
        box.runs.append((out.name, kw))
        if box.hang and box.hang in out.name:
            raise subprocess.TimeoutExpired(cmd, kw["timeout"])
        out.write_bytes(b"x")
        return OK
    monkeypatch.setattr(bl, "run", fake_run)
    return box


def test_final_ffmpeg_calls_carry_duration_scaled_timeouts(final):
    bl.do_final("demo")
    by = {("final" if name.startswith(".final") else name.split(".")[0]): kw for name, kw in final.runs}
    assert by["mixpad"] == {"timeout": 600}             # 3 × 200 s của một chương
    assert by["final"] == {"timeout": 1200}             # 3 × tổng hai chương
    assert json.loads((final.od / LO.MANIFEST).read_text(encoding="utf-8"))["state"] == "ok"


@pytest.mark.parametrize("hang,step", [("mixpad", "ch01 mixpad"), ("final", "concat")])
def test_final_hang_fails_loudly_with_failed_manifest(final, hang, step):
    final.hang = hang
    with pytest.raises(SystemExit, match=f"final_stalled: {step}: "):
        bl.do_final("demo")
    assert json.loads((final.od / LO.MANIFEST).read_text(encoding="utf-8"))["state"] == "failed"
    assert not (final.od / "final.mp4").exists()


def test_stalled_voice_gate_is_not_downgraded_to_warning_on_mim(final, monkeypatch):
    """check_voices nằm trong `except Exception` (MIM/CK chỉ cảnh báo); treo thì phải dừng cả lượt."""
    monkeypatch.setattr(AL, "check_voices", lambda *a: (_ for _ in ()).throw(AL.Stalled("final_stalled: audio_lint.mastered_voice: x")))
    with pytest.raises(SystemExit, match="final_stalled: audio_lint.mastered_voice"):
        bl.do_final("demo")
    assert json.loads((final.od / LO.MANIFEST).read_text(encoding="utf-8"))["state"] == "failed"


# ---------------- 3. dấu .frozen_ok ----------------
def test_final_checks_unmarked_chapters_once_then_marks_them(final):
    (final.od / "ch01" / "silent.frozen_ok").write_text(TOKEN, encoding="utf-8")      # đã soát lúc render
    bl.do_final("demo")
    assert final.frozen == ["ch02"]
    assert (final.od / "ch02" / "silent.frozen_ok").read_text(encoding="utf-8") == TOKEN
    bl.do_final("demo")
    assert final.frozen == ["ch02"]      # lượt final sau không soát lại


def test_marker_of_another_key_is_rechecked(final):
    (final.od / "ch01" / "silent.frozen_ok").write_text(hashlib.sha256(b"old key").hexdigest(), encoding="utf-8")
    bl.do_final("demo")
    assert final.frozen == ["ch01", "ch02"]
    assert (final.od / "ch01" / "silent.frozen_ok").read_text(encoding="utf-8") == TOKEN


def test_frozen_chapter_stops_final_without_marker(final, monkeypatch):
    import frozen_check
    monkeypatch.setattr(bl, "_refuse_frozen", REAL_REFUSE_FROZEN)
    monkeypatch.setattr(frozen_check, "check", lambda *a: True)
    with pytest.raises(SystemExit, match="ch01: video đứng hình"):
        bl.do_final("demo")
    assert not (final.od / "ch01" / "silent.frozen_ok").exists()
    assert final.runs == []      # chưa chạy ffmpeg nào


@pytest.fixture
def render(final, monkeypatch):
    monkeypatch.setattr(bl, "load", lambda *a: ({"channel": "MIM", "master": True}, [("ch01", {})], final.od))

    def fake_run(cmd, **kw):
        Path(cmd[cmd.index("-o") + 1]).write_bytes(b"new video")
        return OK
    monkeypatch.setattr(bl, "run", fake_run)
    return final


def test_render_writes_marker_after_frozen_check_and_final_skips_it(render):
    bl.do_render("demo", only=["ch01"], force=True)
    assert render.frozen == ["ch01"]
    assert (render.od / "ch01" / "silent.frozen_ok").read_text(encoding="utf-8") == TOKEN
    assert bl.frozen_marked(render.od / "ch01" / "silent.mp4", "key")


def test_forced_rerender_that_freezes_drops_the_old_marker(render, monkeypatch):
    (render.od / "ch01" / "silent.frozen_ok").write_text(TOKEN, encoding="utf-8")
    monkeypatch.setattr(bl, "_refuse_frozen", lambda *a: (_ for _ in ()).throw(SystemExit("ch01: video đứng hình")))
    with pytest.raises(SystemExit, match="đứng hình"):
        bl.do_render("demo", only=["ch01"], force=True)
    assert not (render.od / "ch01" / "silent.frozen_ok").exists()
    assert not (render.od / "ch01" / "silent.key").exists()


# ---------------- 4. mood nhạc dự phòng ----------------
@pytest.fixture
def music(tmp_path, monkeypatch):
    lib = tmp_path / "music"
    lib.mkdir()
    for f in ("m1.mp3", "c1.mp3", "e1.mp3"):
        (lib / f).write_bytes(b"x")
    tracks = {"m1": {"file": "m1.mp3", "mood": ["mystery"]}, "c1": {"file": "c1.mp3", "mood": ["curious"]},
              "e1": {"file": "e1.mp3", "mood": ["epic"]}}
    monkeypatch.setattr(variety, "LIB", lib)
    monkeypatch.setattr(variety, "catalog", lambda: {"tracks": tracks})
    monkeypatch.setattr(variety, "_picks_path", lambda t: tmp_path / f"{t}.json")
    monkeypatch.setattr(variety, "recent", lambda *a, **k: [])
    monkeypatch.setattr(variety, "longterm_limits", lambda *a: (set(), {}, 99))
    return SimpleNamespace(lib=lib, tracks=tracks, tmp=tmp_path)


def _resolve(topic, tmp, mood="epic"):
    chs = [("ch04", {"bgm": {"mood": mood}})]
    variety.resolve_bgm(topic, {"channel": "CL"}, chs, tmp)
    return chs[0][1]["bgm"]


def test_chosen_mood_with_tracks_is_used_without_warning(music, capsys):
    assert _resolve("t1", music.tmp)["file"] == "e1.mp3"
    assert "WARNING" not in capsys.readouterr().out


def test_empty_mood_falls_back_to_nearest_available_with_warning(music, capsys):
    (music.lib / "e1.mp3").unlink()      # epic còn trong danh mục nhưng không còn bài dùng được
    bgm = _resolve("t2", music.tmp)
    assert bgm["file"] == "m1.mp3" and bgm["mood"] == "epic"      # epic -> tense (trống) -> mystery
    out = capsys.readouterr().out
    assert "WARNING" in out and "ch04" in out and "'epic'" in out and "'mystery'" in out
    assert json.loads((music.tmp / "t2.json").read_text(encoding="utf-8")) == {"ch04.0": "m1.mp3"}      # render lại giữ bài


def test_fallback_order_is_followed(music):
    for f in ("e1.mp3", "m1.mp3"):
        (music.lib / f).unlink()
    assert _resolve("t3", music.tmp)["file"] == "c1.mp3"


def test_unknown_mood_uses_default_order(music):
    assert _resolve("t4", music.tmp, mood="noir")["file"] == "m1.mp3"


def test_nothing_available_composes_a_track(music, capsys, monkeypatch):
    monkeypatch.setattr(variety, "GEN_SECONDS", 20)
    for f in ("e1.mp3", "m1.mp3", "c1.mp3"):
        (music.lib / f).unlink()
    assert variety.is_generated(_resolve("t5", music.tmp)["file"])
    assert "hết bài hợp lệ mood 'epic'" in capsys.readouterr().out


def test_explicit_pick_wins_over_fallback(music, capsys):
    (music.lib / "e1.mp3").unlink()
    (music.tmp / "t6.json").write_text(json.dumps({"ch04.0": "c1.mp3"}), encoding="utf-8")
    assert _resolve("t6", music.tmp)["file"] == "c1.mp3"
    assert "WARNING" not in capsys.readouterr().out


def test_every_fallback_mood_exists_in_the_catalog():
    moods = {x for m in json.loads((ROOT / "motion" / "long" / "music_catalog.json").read_text(encoding="utf-8"))["tracks"].values()
             for x in m["mood"]}
    used = set(variety.MOOD_FALLBACK) | {x for v in variety.MOOD_FALLBACK.values() for x in v} | set(variety.MOOD_FALLBACK_DEFAULT)
    assert used <= moods
    assert all(k not in v for k, v in variety.MOOD_FALLBACK.items())

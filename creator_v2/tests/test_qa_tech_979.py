"""#979: motion/long/qa_tech.py, lượt quét tự động sau `final` và cảnh báo ở `publish_long`. Video thử vài giây, khung nhỏ;
không mạng, không YouTube. Tự skip khi máy không có ffmpeg/ffprobe hoặc numpy/Pillow."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE / "motion" / "long"))
sys.path.insert(0, str(CODE / "scripts"))
import qa_tech as Q  # noqa: E402

FFMPEG, FFPROBE = shutil.which("ffmpeg"), shutil.which("ffprobe")
needs_ff = pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="máy không có ffmpeg/ffprobe")
pytest.importorskip("numpy")
pytest.importorskip("PIL")

# ngưỡng rút ngắn CHỈ để video thử ngắn (công cụ thật dùng số ghi trong qa_tech.default_thresholds)
SHORT = {
    "black": {"d": 1.0, "pix_th": 0.08},
    "silence": {"noise_db": -50.0, "d": 1.0},
    "freeze": {"n": 0.003, "d": 1.0},
    "blank": {"min": 1.0, "fps": 4.0, "width": 480},
}


def _th():
    t = Q.default_thresholds()
    for k, v in SHORT.items():
        t[k] = {**t[k], **v}
    return t


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    """16 s, 320x180: 0-3 hình động, 3-5 đen, 5-8 hình động, 8-11 ảnh đứng yên, 11-16 hình động; tiếng: lặng 12-15."""
    d = tmp_path_factory.mktemp("qa")
    from PIL import Image
    import random
    rnd = random.Random(1)
    still = Image.new("RGB", (320, 180))
    still.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(320 * 180)])
    still.save(d / "still.png")
    out = d / "t.mp4"
    fg = ("[0:v][1:v][2:v][3:v][4:v]concat=n=5:v=1:a=0[v];"
          "[5:a][6:a][7:a]concat=n=3:v=0:a=1[a]")
    cmd = [FFMPEG, "-v", "error", "-y",
           "-f", "lavfi", "-i", "testsrc2=s=320x180:r=10:d=3",
           "-f", "lavfi", "-i", "color=c=black:s=320x180:r=10:d=2",
           "-f", "lavfi", "-i", "testsrc2=s=320x180:r=10:d=3,hue=h=90",
           "-loop", "1", "-framerate", "10", "-t", "3", "-i", str(d / "still.png"),
           "-f", "lavfi", "-i", "testsrc2=s=320x180:r=10:d=5,hue=h=180",
           "-f", "lavfi", "-i", "sine=f=440:r=48000:d=12",
           "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono:d=3",
           "-f", "lavfi", "-i", "sine=f=440:r=48000:d=1",
           "-filter_complex", fg, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
           "-c:a", "aac", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip("ffmpeg không dựng được video thử: " + r.stderr[-200:])
    return out


def _near(items, kind, s, e, tol=0.8):
    return [i for i in items if i["kind"] == kind and abs(i["start"] - s) <= tol and abs(i["end"] - e) <= tol]


@needs_ff
def test_scan_reports_black_freeze_silence_at_right_marks(clip, tmp_path):
    rep = Q.scan_video(clip, None, ffmpeg=FFMPEG, ffprobe=FFPROBE, thresholds=_th(), out_dir=tmp_path, timeout=120)
    assert rep["status"] == "ok", rep["error"]
    items = rep["items"]
    assert _near(items, "black", 3, 5)
    assert _near(items, "freeze", 8, 11)
    assert _near(items, "silence", 12, 16, tol=1.2)
    merged = _near(items, "black", 3, 5, tol=1.0)[0]      # đen + màn trống cùng mốc = MỘT sự kiện, vẫn ghi cả hai phần
    assert merged["kinds"] == ["black", "blank"] and not [i for i in items if i["kind"] == "blank" and i["start"] < 5.5]
    assert merged["level"] == "đỏ" and merged["level_reason"]
    # sha khớp, ghi nguyên tử, có tờ khung hình
    on_disk = json.loads((tmp_path / "qa_tech.json").read_text(encoding="utf-8"))
    assert on_disk["file"]["sha256"] == Q.sha256_of(clip)
    assert on_disk["file"]["size_bytes"] == clip.stat().st_size
    assert (tmp_path / "qa_tech_sheet.jpg").is_file() and on_disk["sheet"] == "qa_tech_sheet.jpg"
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".")]
    assert on_disk["summary"]["red"] >= 2 and on_disk["summary"]["yellow"] >= 0


@needs_ff
def test_no_sheet_when_nothing_suspicious(tmp_path):
    ok = tmp_path / "ok.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=10:d=3", "-f", "lavfi", "-i", "sine=f=440:d=3",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(ok)], check=True)
    out = tmp_path / "o"
    out.mkdir()
    (out / "qa_tech_sheet.jpg").write_bytes(b"cu")      # tờ cũ phải bị dọn
    rep = Q.scan_video(ok, None, ffmpeg=FFMPEG, ffprobe=FFPROBE, thresholds=_th(), out_dir=out, timeout=60)
    assert rep["status"] == "ok" and rep["items"] == [] and rep["sheet"] is None
    assert not (out / "qa_tech_sheet.jpg").exists()


@needs_ff
def test_trailing_black_is_excused_by_endcard_scene(clip, tmp_path):
    """Có topic + cảnh endcard phủ đoạn đen -> mục vẫn ghi, đánh dấu chừa kèm lý do, không tính đỏ."""
    root = tmp_path / "repo"
    (root / "data" / "long" / "demo").mkdir(parents=True)
    (root / "data" / "long" / "demo" / "spec.json").write_text(json.dumps({"chapters": ["ch01"]}), encoding="utf-8")
    d = root / "output" / "long" / "demo" / "ch01"
    d.mkdir(parents=True)
    case = {"dur": 16.0, "scenes": [{"type": "broll", "t0": 0, "t1": 3}, {"type": "endcard", "t0": 3, "t1": 5},
                                    {"type": "broll", "t0": 5, "t1": 16}]}
    (d / "data.js").write_text("window.CASE = " + json.dumps(case) + ";", encoding="utf-8")
    rep = Q.scan_video(clip, "demo", root=root, ffmpeg=FFMPEG, ffprobe=FFPROBE, thresholds=_th(), timeout=120)
    assert rep["status"] == "ok", rep["error"]
    blacks = _near(rep["items"], "black", 3, 5)
    assert blacks and all(b["excused"] and "màn hình kết" in b["excuse_reason"] for b in blacks)
    assert blacks[0]["chapter"] == "ch01" and blacks[0]["scene_type"] == "endcard"
    assert not [i for i in rep["items"] if i["kind"] in ("black", "blank") and i["start"] < 5.5 and not i["excused"]]
    assert _near(rep["items"], "freeze", 8, 11) and not _near(rep["items"], "freeze", 8, 11)[0]["excused"]


def test_black_touching_file_end_without_topic_is_excused():
    segs = {"black": [(90.0, 99.0)], "freeze": [], "silence": [], "blank": []}
    items = Q.make_items(segs, 99.0, None)
    assert items[0]["excused"] and "cuối file" in items[0]["excuse_reason"]
    assert Q.summarize(items)["red"] == 0 and Q.summarize(items)["excused"] == 1
    mid = Q.make_items({"black": [(10.0, 20.0)]}, 99.0, None)
    assert not mid[0]["excused"] and Q.summarize(mid)["red"] == 1


def test_freeze_in_hold_scene_is_excused_but_not_in_photo():
    tl = [{"chapter": "ch01", "index": 0, "type": "quote", "t0": 0, "t1": 30}, {"chapter": "ch01", "index": 1, "type": "photo", "t0": 30, "t1": 80}]
    q = Q.make_items({"freeze": [(5.0, 20.0), (40.0, 60.0)]}, 80.0, tl)
    assert q[0]["excused"] and "quote" in q[0]["excuse_reason"]
    assert not q[1]["excused"] and q[1]["scene_type"] == "photo" and q[1]["level"] == "đỏ"


def test_scan_never_raises_on_missing_or_bad_file(tmp_path):
    rep = Q.scan_video(tmp_path / "khong_co.mp4", None, out_dir=tmp_path / "o")
    assert rep["status"] == "error" and (tmp_path / "o" / "qa_tech.json").is_file()
    bad = tmp_path / "bad.mp4"
    bad.write_bytes(b"khong phai video")
    rep = Q.scan_video(bad, None, ffmpeg="ffmpeg-khong-ton-tai", ffprobe="ffprobe-khong-ton-tai", out_dir=tmp_path / "o2")
    assert rep["status"] == "error" and rep["items"] == []


def test_run_after_final_prints_warning_and_does_not_raise(tmp_path, monkeypatch, capsys):
    def boom(*a, **k):
        raise RuntimeError("ffmpeg văng")
    with pytest.raises(RuntimeError):     # thư viện có thể ném; lớp bọc của build_long chặn (bên dưới)
        Q.run_after_final("demo", tmp_path, printer=lambda *_: None, scanner=boom, env={})
    import build_long as B
    B._qa_tech_after_final("demo", tmp_path, ())      # LONG_QA_TECH=0 từ conftest: tắt, không ném
    monkeypatch.setenv("LONG_QA_TECH", "1")
    monkeypatch.setattr(Q, "scan_video", boom)
    B._qa_tech_after_final("demo", tmp_path, ())      # lỗi quét: chỉ một dòng cảnh báo
    out = capsys.readouterr().out
    assert "WARNING qa_tech bị lỗi" in out and "ffmpeg văng" in out


def test_timeout_status_written_and_does_not_raise(tmp_path, monkeypatch):
    v = tmp_path / "final.mp4"
    v.write_bytes(b"x")
    monkeypatch.setattr(Q, "_probe", lambda *a, **k: {"width": 320, "height": 180, "audio": False, "duration": 5.0})
    monkeypatch.setattr(Q, "run_pass", lambda *a, **k: ({}, [], True))
    rep = Q.scan_video(v, None, out_dir=tmp_path, timeout=5)
    assert rep["status"] == "timeout" and rep["items"] == []
    assert json.loads((tmp_path / "qa_tech.json").read_text(encoding="utf-8"))["status"] == "timeout"
    assert "timeout" in Q.one_line(rep)


def test_disabled_by_env_and_flag(tmp_path):
    called = []
    sc = lambda *a, **k: called.append(1)       # noqa: E731
    out = []
    assert Q.run_after_final("t", tmp_path, env={"LONG_QA_TECH": "0"}, printer=out.append, scanner=sc) is None
    assert Q.run_after_final("t", tmp_path, env={}, rest=("--no-qa-tech",), printer=out.append, scanner=sc) is None
    assert not called and len(out) == 2
    assert Q.enabled((), {}) and not Q.enabled((), {"LONG_QA_TECH": "0"}) and not Q.enabled(("--no-qa-tech",), {})


def test_do_final_runs_scan_after_ok_and_keeps_result(tmp_path, monkeypatch):
    """do_final: lượt quét chạy SAU _do_final_locked, ngoài khối finish_failed; lỗi quét không đổi kết quả."""
    import build_long as B
    order = []
    monkeypatch.setattr(B, "_refuse_factcheck", lambda *a, **k: None)
    monkeypatch.setattr(B.branch_gate, "refuse", lambda *a, **k: None)
    monkeypatch.setattr(B, "_refuse_unreviewed_sheets", lambda *a, **k: None)
    monkeypatch.setattr(B, "load", lambda t: ({}, [], tmp_path))
    monkeypatch.setattr(B.LO, "begin_run", lambda od: {})
    monkeypatch.setattr(B.LO, "finish_failed", lambda *a: order.append("failed"))
    monkeypatch.setattr(B, "_do_final_locked", lambda *a, **k: order.append("final") or "KQ")
    def scan(topic, od, rest=()):
        order.append("scan")
        raise OSError("lỗi quét")
    monkeypatch.setattr(B, "_qa_tech_after_final", scan)
    monkeypatch.setattr(B, "render_lock", lambda label: __import__("contextlib").nullcontext())
    with pytest.raises(OSError):      # hàm giả ném thẳng để chứng minh vị trí: sau final, ngoài finish_failed
        B.do_final("demo")
    assert order == ["final", "scan"]


def test_publish_notes_missing_mismatch_red_and_ok(tmp_path):
    od = tmp_path / "demo"
    od.mkdir()
    (od / "final.mp4").write_bytes(b"video-1")
    lines, warns = Q.publish_notes(od)
    assert not lines and "chưa có qa_tech.json" in warns[0]
    rep = {"status": "ok", "file": {"sha256": Q.sha256_of(od / "final.mp4")}, "ran_at": "t", "summary": {"red": 0, "yellow": 0, "excused": 1},
           "items": [{"kind": "black", "start": 1, "end": 12, "level": "đỏ", "excused": True}]}
    (od / "qa_tech.json").write_text(json.dumps(rep), encoding="utf-8")
    lines, warns = Q.publish_notes(od)
    assert lines and not warns
    (od / "final.mp4").write_bytes(b"video-2-sua")      # sửa file sau khi quét
    assert any("không khớp final.mp4" in w for w in Q.publish_notes(od)[1])
    rep["file"]["sha256"] = Q.sha256_of(od / "final.mp4")
    rep["status"] = "timeout"
    rep["items"] = [{"kind": "freeze", "start": 5, "end": 40, "chapter": "ch02", "level": "đỏ", "excused": False}]
    (od / "qa_tech.json").write_text(json.dumps(rep), encoding="utf-8")
    ws = Q.publish_notes(od)[1]
    assert any("trạng thái 'timeout'" in w for w in ws) and any("QA kỹ thuật đỏ: freeze" in w and "ch02" in w for w in ws)
    (od / "qa_tech.json").write_text("{hong", encoding="utf-8")
    assert "không đọc được" in Q.publish_notes(od)[1][0]


def test_publish_long_notice_only_warns(tmp_path, capsys):
    import publish_long as PL
    od = tmp_path / "demo"
    od.mkdir()
    (od / "final.mp4").write_bytes(b"v")
    warns = PL.qa_tech_notice(od)      # thiếu qa_tech.json: chỉ in, trả danh sách, không ném, không SystemExit
    out = capsys.readouterr().out
    assert warns and "CẢNH BÁO" in out and "qa_tech.json" in out


def test_clip_sheet_wording_no_longer_claims_final_blocks():
    src = (CODE / "motion" / "long" / "clip_sheet.py").read_text(encoding="utf-8")
    assert "sẽ bắt ở final" not in src and "bắt từ ~20" not in src and "không chặn" in src


# ---------------------------------------------------------------- soát PR #993: Ctrl+C không bị nuốt
class _FfmpegBiNgat:
    """ffmpeg giả: lần đọc khung đầu tiên gặp Ctrl+C."""
    returncode = None

    def __init__(self):
        self.killed = False
        self.stdout = self

    def read(self, n):
        raise KeyboardInterrupt

    def close(self):
        pass

    def kill(self):
        self.killed = True

    def wait(self, timeout=None):
        self.returncode = -9
        return self.returncode


def test_ctrl_c_in_scan_writes_report_kills_ffmpeg_and_reraises(tmp_path, monkeypatch):
    v = tmp_path / "final.mp4"
    v.write_bytes(b"x")
    proc = _FfmpegBiNgat()
    monkeypatch.setattr(Q, "_probe", lambda *a, **k: {"width": 320, "height": 180, "audio": False, "duration": 5.0})
    monkeypatch.setattr(Q.subprocess, "Popen", lambda *a, **k: proc)
    with pytest.raises(KeyboardInterrupt):
        Q.scan_video(v, None, out_dir=tmp_path, timeout=5)
    assert proc.killed      # không chờ ffmpeg quét hết file
    rep = json.loads((tmp_path / "qa_tech.json").read_text(encoding="utf-8"))
    assert rep["status"] == "error" and "bị ngắt" in rep["error"]      # lần đăng sau vẫn thấy lượt quét chưa xong


def test_ctrl_c_passes_through_final_wrapper_but_other_errors_do_not(tmp_path, monkeypatch, capsys):
    import build_long as B
    monkeypatch.setenv("LONG_QA_TECH", "1")

    def ngat(*a, **k):
        raise KeyboardInterrupt

    def thoat(*a, **k):
        raise SystemExit("cấu hình hỏng")

    monkeypatch.setattr(Q, "scan_video", ngat)
    with pytest.raises(KeyboardInterrupt):      # Ctrl+C phải dừng cả lệnh: chuỗi `final && ...` không được chạy tiếp
        B._qa_tech_after_final("demo", tmp_path, ())
    monkeypatch.setattr(Q, "scan_video", thoat)
    B._qa_tech_after_final("demo", tmp_path, ())      # SystemExit và lỗi thường vẫn chỉ là một dòng cảnh báo
    assert "WARNING qa_tech bị lỗi" in capsys.readouterr().out


def test_ctrl_c_during_scan_leaves_final_ok_and_stops_do_final(tmp_path, monkeypatch):
    import build_long as B
    order = []
    monkeypatch.setenv("LONG_QA_TECH", "1")
    monkeypatch.setattr(B, "_refuse_factcheck", lambda *a, **k: None)
    monkeypatch.setattr(B.branch_gate, "refuse", lambda *a, **k: None)
    monkeypatch.setattr(B, "_refuse_unreviewed_sheets", lambda *a, **k: None)
    monkeypatch.setattr(B, "load", lambda t: ({}, [], tmp_path))
    monkeypatch.setattr(B.LO, "begin_run", lambda od: {})
    monkeypatch.setattr(B.LO, "finish_failed", lambda *a: order.append("failed"))
    monkeypatch.setattr(B, "_do_final_locked", lambda *a, **k: order.append("final") or "KQ")
    monkeypatch.setattr(B, "render_lock", lambda label: __import__("contextlib").nullcontext())

    def ngat(*a, **k):
        order.append("scan")
        raise KeyboardInterrupt

    monkeypatch.setattr(Q, "scan_video", ngat)
    with pytest.raises(KeyboardInterrupt):
        B.do_final("demo")
    assert order == ["final", "scan"]      # final đã `ok` trước lượt quét; không có finish_failed


# ---------------------------------------------------------------- soát PR #993: mint_final đọc log có dòng qa_tech
def _mint_final():
    import importlib.util
    spec = importlib.util.spec_from_file_location("mint_final_979", CODE / "tools" / "lead" / "mint_final.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _final_log_with_qa(n_red: int, tmp_path) -> list[str]:
    """Các dòng cuối log của `build_long.py final` thật: dòng final.mp4 rồi tới các dòng run_after_final in ra."""
    items = [{"kind": "black", "level": Q.LEVEL_RED, "excused": False, "start": 10.0 * i, "end": 10.0 * i + 3, "duration": 3.0,
              "chapter": "ch01", "scene_index": i, "scene_type": "photo"} for i in range(n_red)]
    rep = {"status": "ok", "items": items, "summary": Q.summarize(items), "elapsed_s": 41.2}
    lines = ["audio_lint: true peak -1.8 dBTP, -14.2 LUFS", "/x/output/long/demo/final.mp4 12.34 phút"]
    Q.run_after_final("demo", tmp_path, env={}, printer=lines.append, scanner=lambda *a, **k: rep)
    return lines


def _node_output(lines: list[str], with_final_section: bool = True) -> str:
    """Đầu ra của remote_command cho một log: TAIL là 5 dòng cuối, FINAL là dòng final.mp4 cuối cùng của cả log."""
    import re
    out = "RC=0\n---REFUSE---\n---TAIL---\n" + "\n".join(lines[-5:]) + "\n"
    if with_final_section:
        out += "---FINAL---\n" + "\n".join([ln for ln in lines if re.search(r"final\.mp4\s+[0-9]", ln)][-1:]) + "\n"
    return out


@pytest.mark.parametrize("n_red", [0, 1, 2, 3, 4, 9])
def test_mint_final_accepts_good_final_whatever_qa_prints_after_it(n_red, tmp_path):
    mf = _mint_final()
    lines = _final_log_with_qa(n_red, tmp_path)
    assert len(lines) - 2 == 2 + min(n_red, 3) + (n_red > 3)      # số dòng qa_tech in SAU dòng final.mp4 (tới 6)
    code, why = mf.judge(_node_output(lines))
    assert code == 0, why
    assert "final.mp4 12.34 phút" in why and f"qa_tech: {n_red} đỏ" in why      # dòng OK kèm tóm tắt QA kỹ thuật
    assert not mf.BAD_RE.search("\n".join(lines))      # dòng qa_tech không bao giờ khớp dấu từ chối của mint_final


def test_mint_final_old_tail_only_window_was_the_bug_and_command_has_final_section(tmp_path):
    mf = _mint_final()
    lines = _final_log_with_qa(3, tmp_path)
    assert not any(mf.OK_RE.search(ln) for ln in lines[-5:])      # 5 dòng cuối không còn dòng final.mp4: lỗi cũ báo FAIL nhầm
    assert mf.judge(_node_output(lines, with_final_section=False))[0] == 1      # đầu ra kiểu cũ (không có mục FINAL)
    cmd = mf.remote_command("demo", False)
    assert "---FINAL---" in cmd and cmd.index("---FINAL---") > cmd.index("---TAIL---")
    assert f"grep -E '{mf.FINAL_GREP}'" in cmd and all(ord(c) < 128 for c in mf.FINAL_GREP)


def test_mint_final_still_fails_without_final_line_or_with_refusal(tmp_path):
    mf = _mint_final()
    lines = [ln for ln in _final_log_with_qa(4, tmp_path) if "phút" not in ln]      # final không in dòng kết thúc
    code, why = mf.judge(_node_output(lines))
    assert code == 1 and "final.mp4 N phút" in why
    refused = "RC=0\n---REFUSE---\n7:video chương thiếu, cũ: ch03\n---TAIL---\nx\n---FINAL---\n/x/final.mp4 12.34 phút\n"
    assert mf.judge(refused)[0] == 1      # dấu từ chối vẫn thắng dù có dòng final.mp4

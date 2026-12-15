"""tools/runners/jobs.py: status/resume parsing, and the Flow fallbacks of 30/11/2026."""
import importlib.util
import shutil
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("jobs_runner", ROOT / "tools" / "runners" / "jobs.py")
jobs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jobs)


def _write(tmp_path, name, text):
    p = tmp_path / f"job_{name}.log"
    p.write_text(text, encoding="utf-8-sig")
    return p


def test_parse_done_fail_and_error(tmp_path):
    p = _write(tmp_path, "c13", "START 2026-11-30T07:45:17\nSTEPS a.py;b.py\nPID 42\nKIND seq\n"
               "== a.py  2026-11-30T07:45:17\nexit 0\n== b.py x  2026-11-30T08:00:00\nTraceback\n"
               "ValueError: boom\nexit 1\nFAIL 2026-11-30T08:01:00\n")
    info = jobs.parse_log(p)
    assert info["name"] == "c13" and info["kind"] == "seq" and info["pid"] == 42
    assert info["steps"] == ["a.py", "b.py"] and info["done"] == 1
    assert info["result"] == "FAIL" and info["step"] == "b.py x" and info["error"] == "ValueError: boom"
    assert jobs.remaining_steps(info) == ["b.py"]


def test_classify_dead_running_waiting(tmp_path):
    run = jobs.parse_log(_write(tmp_path, "r", "START 2026-11-30T07:00:00\nSTEPS a.py\nPID 7\nKIND seq\n== a.py\n"))
    assert jobs.classify(run, True, None) == "RUNNING"
    assert jobs.classify(run, False, None) == "DEAD"
    wait = jobs.parse_log(_write(tmp_path, "w", "WAITING C:/x/job_a.log\nSTEPS a.py\nPID 8\nKIND after\n"))
    assert jobs.classify(wait, True, None) == "WAITING"
    # old log without PID: dead only when it started before the last boot
    old = jobs.parse_log(_write(tmp_path, "o", "START 2026-11-30T07:00:00\n== a.py\n"))
    assert jobs.classify(old, False, datetime(2026, 11, 30, 7, 38)) == "DEAD"
    assert jobs.classify(old, False, datetime(2026, 11, 30, 6, 0)) == "RUNNING"


def test_resume_plan_skips_done_steps_and_keeps_kind(tmp_path):
    seq = jobs.parse_log(_write(tmp_path, "s", "START 2026-11-30T07:00:00\nSTEPS a.py;b.py;c.py\nPID 1\nKIND seq\n"
                                "== a.py\nexit 0\n== b.py\n"))
    cmd = jobs.resume_plan(seq)
    assert "run_seq.ps1" in cmd[7] and cmd[cmd.index("-stepstr") + 1] == "b.py;c.py"
    after = jobs.parse_log(_write(tmp_path, "a", "WAITING C:/l/job_x.log\nSTEPS a.py\nPID 2\nKIND after\n"))
    cmd = jobs.resume_plan(after)
    assert "run_after.ps1" in cmd[7] and cmd[cmd.index("-waitlog") + 1] == "C:/l/job_x.log"
    agy = jobs.parse_log(_write(tmp_path, "g", "START 2026-11-30T07:00:00\nBRIEF out/b.md\nMODEL m1\nPID 3\n"
                                "KIND agy\n== agy m1 out/b.md\n"))
    cmd = jobs.resume_plan(agy)
    assert "run_agy.ps1" in cmd[7] and cmd[cmd.index("-brief") + 1] == "out/b.md"
    assert cmd[cmd.index("-model") + 1] == "m1"
    legacy = jobs.parse_log(_write(tmp_path, "l", "START 2026-11-30T07:00:00\n== a.py\n"))
    assert jobs.resume_plan(legacy) is None


def test_launch_is_headless():
    cmd = jobs.launch_cmd("x", steps="a.py")
    assert cmd[:2] == ["conhost.exe", "--headless"]


def test_flow_fallback_model_chain():
    from webauto import flow
    assert flow.IMAGE_FALLBACK_MODELS == ()  # owner 30/11: images stay on Nano Banana Pro
    assert flow._fallbacks(None) == ()
    chain = ("Nano Banana 2.1", "Nano Banana 2 Lite")
    assert flow._fallbacks(list(chain)) == chain
    assert flow.next_fallback_model(None, chain) == "Nano Banana 2.1"
    assert flow.next_fallback_model("Nano Banana Pro", chain) == "Nano Banana 2.1"
    assert flow.next_fallback_model("nano banana 2.1", chain) == "Nano Banana 2 Lite"
    assert flow.next_fallback_model("Nano Banana 2 Lite", chain) is None
    assert flow.next_fallback_model(None, ()) is None
    assert flow.LIMIT_RE.search("You've reached your daily limit for Nano Banana Pro.")
    assert flow.LIMIT_RE.search("You've reached your usage limit. Please try again later")


def test_flow_policy_block_detected():
    from webauto import flow
    msg = ("Flow: video failed to generate (warning Failed This prompt might violate our policies about "
           "generating harmful content.)")
    assert flow.is_policy_block(msg)
    assert not flow.is_policy_block("Flow: video failed to generate (unknown error)")


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_still_clip_makes_1080p(tmp_path):
    import subprocess
    from webauto import flow
    img = tmp_path / "f.png"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=blue:s=640x360", "-frames:v",
                    "1", str(img)], check=True)
    out = flow.still_clip(img, tmp_path / "shot_1_1080p.mp4", duration=1)
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height,nb_frames", "-of", "csv=p=0", str(out)],
                           capture_output=True, text=True, check=True).stdout.strip()
    assert probe.startswith("1920,1080")
    assert not list(tmp_path.glob("*.part.mp4"))


def test_resolve_waitlog_keeps_given_separators(tmp_path):
    assert jobs.resolve_waitlog("C:/l/job_x.log") == "C:/l/job_x.log"
    assert jobs.resolve_waitlog("logs/job_x.log") == "logs/job_x.log"
    bare = jobs.resolve_waitlog("x", logdir=tmp_path)
    assert Path(bare) == tmp_path / "job_x.log"

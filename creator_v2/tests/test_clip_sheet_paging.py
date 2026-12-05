"""Tờ soát clip chia trang khi nhiều clip (JPEG trần 65.500 px; Rasputin 05/12 có >181 clip)."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
import clip_sheet as CS  # noqa: E402


def test_pages_split_and_stale_removed(tmp_path, monkeypatch):
    out = tmp_path / "out"
    out.mkdir()
    (out / "qa_clips_p9.jpg").write_bytes(b"old")
    calls = []

    def fake_run(cmd, *a, **k):
        if cmd[0] == "ffprobe":
            return subprocess.CompletedProcess(cmd, 0, stdout="10\n")
        Path(cmd[-1]).write_bytes(b"x")
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    n = CS.PAGE_ROWS * 2 + 5
    uses = [{"id": str(i), "ms": 0.0} for i in range(n)]
    monkeypatch.setattr(CS, "clip_uses", lambda data: uses)
    monkeypatch.setattr(CS, "uses_hash", lambda u: "u")
    monkeypatch.setattr(CS, "assets_hash", lambda d, o, u: "a")
    rec = {}
    monkeypatch.setattr(CS.sheet_stamp, "write_record", lambda p, u, a, sheets: rec.setdefault("s", sheets))
    monkeypatch.setattr(CS.subprocess, "run", fake_run)
    (out / "broll").mkdir()
    for i in range(n):
        (out / "broll" / f"{i}.mp4").write_bytes(b"v")
    first = CS.render_sheet("t", data=tmp_path, out=out)
    assert first == out / "qa_clips.jpg"
    assert [p.name for p in rec["s"]] == ["qa_clips.jpg", "qa_clips_p2.jpg", "qa_clips_p3.jpg"]
    assert not (out / "qa_clips_p9.jpg").exists()
    stacks = [c for c in calls if "-filter_complex" in c and c[c.index("-filter_complex") + 1].startswith("vstack")]
    assert [c[c.index("-filter_complex") + 1] for c in stacks] == [f"vstack={CS.PAGE_ROWS}", f"vstack={CS.PAGE_ROWS}", "vstack=5"]

import shutil
import subprocess
import sys

import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "publish"))
import short_loudness as SL  # noqa: E402


def _quiet_mp4(path: Path, volume: float) -> Path:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=108x192:d=4",
                    "-f", "lavfi", "-i", "anoisesrc=d=4:c=pink:a=0.5", "-filter:a", f"volume={volume}",
                    "-c:v", "libx264", "-c:a", "aac", "-shortest", str(path)], check=True)
    return path


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="CI không có ffmpeg")
def test_quiet_short_is_blocked_then_fixed(tmp_path):
    src = _quiet_mp4(tmp_path / "q.mp4", 0.05)
    assert SL.assert_ok(src) is not None                      # quá nhỏ -> uploader chặn
    out = tmp_path / "out" / "q.mp4"
    got = SL.fix(src, out)
    assert abs(got - SL.TARGET) <= SL.MAX_DEV
    assert SL.assert_ok(out) is None
    v = lambda p: subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                  "stream=codec_name,width,height", "-of", "csv=p=0", str(p)],
                                 capture_output=True, text=True).stdout
    assert v(out) == v(src)                                   # hình giữ nguyên (copy)

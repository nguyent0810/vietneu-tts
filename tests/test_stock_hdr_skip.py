"""Clip stock HDR (PQ/HLG) bị loại: một clip HDR làm cả chương render HEVC 10-bit và hỏng khi ghép (20/12)."""
import shutil
import subprocess

import pytest

from tools import pexels_long as PL

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="cần ffmpeg")


_TRC = {"bt709": (1, 1, 1), "arib-std-b67": (18, 9, 9), "smpte2084": (16, 9, 9)}   # trc, primaries, matrix (H.273)


def _clip(path, trc):
    t, pr, m = _TRC[trc]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=64x36:d=0.2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-bsf:v",
                    f"h264_metadata=transfer_characteristics={t}:colour_primaries={pr}:matrix_coefficients={m}",
                    str(path)], check=True)
    return path


def test_hlg_and_pq_are_hdr(tmp_path):
    assert PL.is_hdr(_clip(tmp_path / "hlg.mp4", "arib-std-b67"))
    assert PL.is_hdr(_clip(tmp_path / "pq.mp4", "smpte2084"))


def test_sdr_and_images_are_not_hdr(tmp_path):
    assert not PL.is_hdr(_clip(tmp_path / "sdr.mp4", "bt709"))
    img = tmp_path / "a.jpg"
    img.write_bytes(b"x")
    assert not PL.is_hdr(img)
    assert not PL.is_hdr(tmp_path / "missing.mp4")

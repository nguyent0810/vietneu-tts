#!/usr/bin/env python3
"""Độ to Short: đo và chuẩn hoá phần tiếng mp4 về -14 LUFS, giữ nguyên hình (không render lại).

    .venv/bin/python tools/publish/short_loudness.py check a.mp4 b.mp4 ...        # in LUFS, thoát 1 nếu có bài lệch
    .venv/bin/python tools/publish/short_loudness.py fix a.mp4 ... --out-dir output/cl_staging/fs/out

29/11: builder Short của thợ (output/cl_staging/grok/build_fs_dot*.py) tự trộn bằng ffmpeg, bỏ qua
hyperframes_bridge.normalize_loudness -> mọi lô từ đầu tháng 11 ra -17,7 đến -21,8 LUFS (đích -14, ticket 68).
YouTube chỉ hạ bài to, không nâng bài nhỏ. upload_fs / upload_bud gọi `assert_ok` để chặn ở lúc đăng.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TARGET = -14.0
MAX_DEV = 1.5      # lệch quá ±1,5 LU so với đích thì chặn đăng
TRUE_PEAK = -1.5


def lufs(mp4: Path) -> float:
    import hyperframes_bridge as HB
    return HB.integrated_lufs(Path(mp4))


def assert_ok(mp4: Path, target: float = TARGET) -> str | None:
    """None nếu đạt; chuỗi lý do nếu lệch (để uploader từ chối)."""
    try:
        got = lufs(mp4)
    except Exception as exc:  # không đo được thì không cho qua
        return f"không đo được độ to ({exc})"
    if abs(got - target) > MAX_DEV:
        return (f"độ to {got:.1f} LUFS, lệch {got - target:+.1f} LU so với {target:.0f} -> "
                f"chạy: .venv/bin/python tools/publish/short_loudness.py fix {mp4} --out-dir {Path(mp4).parent}")
    return None


def fix(src: Path, dst: Path, target: float = TARGET) -> float:
    """Ghi `dst` = hình của `src` (copy) + tiếng đã chuẩn hoá. Trả LUFS sau chuẩn hoá. `dst` có thể trùng `src`."""
    import hyperframes_bridge as HB
    with tempfile.TemporaryDirectory(prefix="short-loud-") as td:
        wav, norm, out = Path(td) / "a.wav", Path(td) / "n.wav", Path(td) / "o.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vn", "-c:a", "pcm_f32le",
                        "-ar", "48000", "-ac", "2", str(wav)], check=True)
        got, _ = HB.normalize_loudness(wav, norm, target, true_peak=TRUE_PEAK)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-i", str(norm), "-map", "0:v",
                        "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out)], check=True)
        dst.parent.mkdir(parents=True, exist_ok=True)
        out.replace(dst)
    return got


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["check", "fix"])
    ap.add_argument("mp4", nargs="+", type=Path)
    ap.add_argument("--out-dir", type=Path, help="fix: thư mục ghi (mặc định ghi đè tại chỗ)")
    a = ap.parse_args(argv)
    bad = 0
    for f in a.mp4:
        if a.cmd == "check":
            why = assert_ok(f)
            print(f"{f.name}: {'ĐẠT' if not why else why}")
            bad += bool(why)
        else:
            dst = (a.out_dir / f.name) if a.out_dir else f
            got = fix(f, dst)
            print(f"{f.name}: -> {got:.1f} LUFS  {dst}")
            bad += abs(got - TARGET) > MAX_DEV
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

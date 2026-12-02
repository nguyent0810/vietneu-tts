"""Một clip image-to-video bằng Grok CLI (công cụ `image_to_video`) — dự phòng khi Flow hết credit (PO 02/12/2026).

    .venv/bin/python tools/long/grok_clip.py --image <ảnh khung đầu> --prompt "<chuyển động EN>" --out <clip.mp4> [--duration 6]

Grok trả clip ~736x400 có kèm tiếng: bỏ tiếng, phóng cover 1920x1080 (lanczos), ghi đè `--out`.
Cần tài khoản Grok KHÔNG bật Zero Data Retention (`/privacy` -> Opt in), nếu không Grok báo
"Video generation tools are unavailable under zero data retention" (exit 3).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ZDR = "zero data retention"
W, H = 1920, 1080


def grok_prompt(motion: str, duration: float) -> str:
    return ("Use your image_to_video tool with the image file frame.png in the current directory as the start frame. "
            f"Motion: {motion.strip()} No text, no captions, no watermark. Landscape 16:9, about {int(round(duration))} seconds. "
            "Save the result as clip.mp4 in the current directory and print its path. Do not generate anything else.")


def upscale_cmd(src: Path, dst: Path) -> list[str]:
    """Bỏ tiếng, phủ kín 1920x1080 (cắt phần thừa, không viền đen), 30 fps, H.264 yuv420p."""
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},"
          "fps=30,format=yuv420p")
    return ["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-an", "-vf", vf,
            "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-movflags", "+faststart", str(dst)]


def probe(path: Path) -> tuple[int, int, float]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    s = d["streams"][0]
    return int(s["width"]), int(s["height"]), float(d["format"]["duration"])


def make_clip(image: Path, motion: str, out: Path, duration: float = 6, timeout: int = 900) -> Path:
    with tempfile.TemporaryDirectory(prefix="grok_clip_") as tmp:
        t = Path(tmp)
        shutil.copy(image, t / "frame.png")
        r = subprocess.run(["grok", "-p", grok_prompt(motion, duration), "--always-approve"], cwd=t,
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
        log = (r.stdout or "") + (r.stderr or "")
        raw = t / "clip.mp4"
        if ZDR in log.lower():
            raise SystemExit(3)
        if not raw.is_file() or raw.stat().st_size < 10_000:
            print(log[-600:], file=sys.stderr)
            raise RuntimeError("Grok không trả clip.mp4")
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.stem + ".tmp.mp4")  # chỉ thay file đích khi clip mới đạt
        try:
            subprocess.run(upscale_cmd(raw, tmp), check=True)
            w, h, dur = probe(tmp)
            if (w, h) != (W, H) or dur < 2:
                raise RuntimeError(f"clip sau xử lý sai: {w}x{h}, {dur:.1f}s")
            os.replace(tmp, out)
        finally:
            tmp.unlink(missing_ok=True)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--image", required=True, type=Path)
    ap.add_argument("--prompt", required=True, help="chuyển động bằng tiếng Anh (máy quay + chủ thể + môi trường)")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--duration", type=float, default=6)
    ap.add_argument("--timeout", type=int, default=900)
    a = ap.parse_args(argv)
    if not a.image.is_file():
        ap.error(f"không thấy ảnh {a.image}")
    try:
        out = make_clip(a.image, a.prompt, a.out, a.duration, a.timeout)
    except SystemExit as e:
        if e.code == 3:
            print("Grok đang bật Zero Data Retention: chạy `grok` (TTY) -> /privacy -> Opt in", file=sys.stderr)
        raise
    w, h, dur = probe(out)
    print(f"OK {out} {w}x{h} {dur:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

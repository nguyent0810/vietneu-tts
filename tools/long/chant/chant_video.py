"""Dựng video nghe tụng kinh (BUD, 12/2026): vòng ảnh lia ngang rất chậm + khói thật + chữ đứng yên,
lặp vòng hình cho đủ độ dài bản tụng; âm thanh = chuông mở/kết + drone thiền nhỏ + loudnorm −16 LUFS.

    python tools/long/chant/chant_video.py --audio kinh.wav --images a.png b.png ... \
        --smoke smoke_loop.mp4 --title "Tụng Kinh Chiều · Phật Giáo Nguyên Thủy" --out out.mp4 \
        [--seg 180] [--xfade 8] [--drone-db -25] [--limit 120]

Bản tụng phải là giọng người thật có giấy phép (CC BY / CC BY-SA / công cộng): TTS không tụng được (PO 01/12).
Lia bằng OpenCV (`pan_clip.py`): cần `opencv-python-headless`; trình Python có cv2 đặt qua CHANT_CV_PY
(mặc định là trình đang chạy). `--smoke`: clip khói/sương thật đã làm chậm + lặp xuôi-ngược để nối không giật.
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
FONTS = ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf")
# Chuông CC0 nằm trong output/ (gitignored) của máy dựng; máy khác truyền --bowl hoặc để trống (bỏ chuông).
BOWL = ROOT / "output/cl_staging/grok/render_nx/assets/tibetan_singing_bowl_cc0.mp3"


def sh(*a):
    subprocess.run(a, check=True)


def title_png(path, title):
    """Lớp chữ trong suốt 1920x1080, góc dưới trái; đứng yên trong khi ảnh lia."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    if title:
        d = ImageDraw.Draw(im)
        font = os.environ.get("CHANT_FONT") or next((p for p in FONTS if Path(p).is_file()), None)
        f = ImageFont.truetype(font, 30) if font else ImageFont.load_default(size=30)
        w = d.textlength(title, font=f)
        d.rounded_rectangle((48, 1080 - 98, 48 + w + 40, 1080 - 46), 12, fill=(0, 0, 0, 90))
        d.text((68, 1080 - 92), title, font=f, fill=(245, 235, 215, 230))
    im.save(path)


def cycle_filter(n, seg, xf):
    """Chuỗi xfade nối n clip + mờ vào/ra ở hai đầu vòng (lặp vòng không giật)."""
    if n < 1 or seg <= 0 or (n > 1 and not 0 <= xf < seg):
        raise ValueError(f"cần n>=1, seg>0, 0<=xfade<seg (n={n}, seg={seg}, xfade={xf})")
    chain, last, off = [], "[0:v]", 0.0
    for k in range(1, n):
        off += seg - xf
        chain.append(f"{last}[{k}:v]xfade=transition=fade:duration={xf}:offset={off:.2f}[v{k}]")
        last = f"[v{k}]"
    total = seg * n - xf * (n - 1)
    d = min(3.0, total / 2)
    chain.append(f"{last}fade=t=in:st=0:d={d:g},fade=t=out:st={total - d:.2f}:d={d:g}[vo]")
    return ";".join(chain)


def cycle(clips, out, seg, xf):
    inputs = [a for c in clips for a in ("-i", str(c))]
    sh("ffmpeg", "-loglevel", "error", "-y", *inputs, "-filter_complex", cycle_filter(len(clips), seg, xf),
       "-map", "[vo]", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", str(out))


def audio(src, out, drone_db, limit, bowl):
    import numpy as np
    import soundfile as sf
    tmp = Path(out).with_suffix(".src.wav")
    args = ["ffmpeg", "-loglevel", "error", "-y", "-i", str(src)]
    if limit:
        args += ["-t", str(limit)]
    sh(*args, "-ac", "2", "-ar", "48000", "-rf64", "auto", str(tmp))
    a, sr = sf.read(tmp)
    lead = 4 * sr
    if bowl:
        b, _ = sf.read(bowl)
        if b.ndim == 1:
            b = np.stack([b, b], 1)
        b = b[: 8 * sr] * 0.3
    else:
        b = np.zeros((0, 2))
    out_len = lead + len(a) + 6 * sr
    mix = np.zeros((out_len, 2))
    mix[: len(b)] += b
    mix[lead: lead + len(a)] += a
    tail = lead + len(a)
    seg_b = b[: out_len - tail]
    mix[tail: tail + len(seg_b)] += seg_b
    if drone_db is not None:
        sys.path.insert(0, str(ROOT))
        import hf_foley
        dr = np.asarray(hf_foley.Foley(7).drone(out_len / sr, root=73.42), dtype="float64")
        if len(dr) != out_len:  # khác tần số mẫu hoặc lệch 1 mẫu do làm tròn
            dr = np.interp(np.linspace(0, len(dr) - 1, out_len), np.arange(len(dr)), dr)
        voice_rms = np.sqrt(np.mean(a ** 2)) + 1e-9
        dr = dr / (np.sqrt(np.mean(dr ** 2)) + 1e-9) * voice_rms * 10 ** (drone_db / 20)
        ramp = np.minimum(1, np.minimum(np.arange(out_len), out_len - np.arange(out_len)) / (6 * sr))
        mix += np.stack([dr * ramp, dr * ramp], 1)
    mixf = tmp.with_suffix(".mix.wav")
    # RF64: WAV thường cắt ở 4 GB (~6,2 giờ stereo float) — bản Pali 7 giờ bị cụt 01/12.
    sf.write(mixf, mix.astype("float32"), sr, format="RF64", subtype="FLOAT")
    sh("ffmpeg", "-loglevel", "error", "-y", "-i", str(mixf),
       "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", str(out))
    tmp.unlink(missing_ok=True)
    mixf.unlink(missing_ok=True)
    return out_len / sr


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--audio", required=True)
    ap.add_argument("--images", nargs="+", required=True)
    ap.add_argument("--smoke", required=True, help="clip khói thật (đã làm chậm, lặp xuôi-ngược)")
    ap.add_argument("--title", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seg", type=float, default=180, help="giây mỗi ảnh")
    ap.add_argument("--xfade", type=float, default=8)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--drone-db", type=float, default=None, help="drone so với giọng (dB), vd -25")
    ap.add_argument("--limit", type=float, default=None, help="chỉ lấy N giây đầu bản tụng (xem thử)")
    ap.add_argument("--bowl", default=str(BOWL) if BOWL.is_file() else "", help="tiếng chuông mở/kết; rỗng = bỏ")
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    cycle_filter(len(a.images), a.seg, a.xfade)  # báo lỗi tham số trước khi tốn công trộn âm
    work = Path(tempfile.mkdtemp(prefix="chant_", dir=Path(a.out).resolve().parent))
    bowl = None
    if a.bowl:
        bowl = work / "bowl.wav"
        sh("ffmpeg", "-loglevel", "error", "-y", "-i", a.bowl, "-ac", "2", "-ar", "48000", str(bowl))
    aud = work / "audio.m4a"
    dur = audio(a.audio, aud, a.drone_db, a.limit, bowl)
    tpng = work / "title.png"
    title_png(tpng, a.title)
    py = os.environ.get("CHANT_CV_PY") or sys.executable
    clips = []
    for i, img in enumerate(a.images):
        c = work / f"c_{i}.mp4"
        sh(py, str(HERE / "pan_clip.py"), str(img), str(c), str(a.seg), str(a.fps), a.smoke, str(tpng))
        clips.append(c)
    cyc = work / "cycle.mp4"
    cycle(clips, cyc, a.seg, a.xfade)
    sh("ffmpeg", "-loglevel", "error", "-y", "-stream_loop", "-1", "-i", str(cyc), "-i", str(aud),
       "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy", "-t", f"{dur:.2f}",
       "-movflags", "+faststart", a.out)
    print(f"OK {a.out} {dur / 60:.1f} phút, vòng hình {len(clips)} ảnh; tạm {work}")


if __name__ == "__main__":
    main()

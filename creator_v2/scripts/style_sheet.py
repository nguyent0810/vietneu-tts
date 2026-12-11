"""style_sheet: rút "phong cách dựng" (không phải nội dung) từ video mẫu (GH #727).

    python scripts/style_sheet.py <video> --out <thư-mục> [--transcribe] [--scene-th 0.15] [--cols 6]

Phần TẤT ĐỊNH (script này, không cần model): ffmpeg 1 khung/giây -> frames/f0001.jpg..., tờ khung contact_NN.jpg
(ô dán nhãn giây), mốc cắt cảnh (select='gt(scene,TH)') + thống kê nhịp cắt, độ to (ebur128: I/LRA/TP),
khoảng lặng (silencedetect), ước lượng "có nhạc nền" (mức nền giữa các câu), chép lời tuỳ chọn bằng
faster-whisper của repo (motion/long/transcribe.py; bỏ qua êm nếu máy không có). Ghi `measure.json`.

Phần PHÁN ĐOÁN (agent làm, KHÔNG nằm trong script): sau khi chạy, agent mở các tờ `contact_*.jpg` bằng mắt
và viết tay `style.json` cạnh `measure.json`. Khung của style.json:
  captions   {position, size, case, box, highlight, words_per_flash}
  palette    [mã màu lấy sơ bộ, không chép logo]
  background mô tả nền
  layout     các mô-típ bố cục (thẻ nổi, nhãn bước, ...)
  steps      hệ nhãn bước/tiêu đề
  transitions, cut_cadence (lấy từ measure.json), opening_3s, music_sfx, ending
Video mẫu chỉ phân tích nội bộ: không commit khung/clip/âm thanh của nó; chỉ style.json (lời mô tả) được giữ.
Khi đăng Short theo khuôn rút từ đây, ghi sổ thí nghiệm kèm tên thư mục: `scripts/shorts_lab.py add ... --style-sheet <tên>`.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- phần thuần (có test, không cần video)
def parse_scene_times(stderr: str) -> list[float]:
    """Giây của các khung đổi cảnh, từ dòng `showinfo` (`pts_time:1.234`) của ffmpeg."""
    return [round(float(m), 3) for m in re.findall(r"pts_time:([0-9.]+)", stderr)]


def cadence(cuts: list[float], duration: float) -> dict:
    """Thống kê nhịp cắt. `cuts` = mốc đổi cảnh (không gồm 0). Đoạn = khoảng giữa hai mốc liên tiếp, kể cả đầu/cuối."""
    edges = [0.0] + sorted(c for c in cuts if 0 < c < duration) + [round(duration, 3)]
    seg = [round(b - a, 3) for a, b in zip(edges, edges[1:])]
    if not seg or duration <= 0:
        return {"cuts": 0, "segments": [], "mean_s": 0, "median_s": 0, "min_s": 0, "max_s": 0, "cuts_per_10s": 0}
    return {
        "cuts": len(edges) - 2,
        "segments": seg,
        "mean_s": round(statistics.mean(seg), 2),
        "median_s": round(statistics.median(seg), 2),
        "min_s": min(seg),
        "max_s": max(seg),
        "cuts_per_10s": round((len(edges) - 2) * 10 / duration, 2),
    }


def parse_ebur128(stderr: str) -> dict:
    """Lấy khối Summary cuối của ebur128: I (LUFS), LRA, True peak."""
    tail = stderr[stderr.rfind("Summary:"):] if "Summary:" in stderr else stderr
    def num(pat):
        m = re.search(pat, tail)
        return float(m.group(1)) if m else None
    return {"lufs": num(r"I:\s+(-?[0-9.]+)\s+LUFS"), "lra": num(r"LRA:\s+(-?[0-9.]+)\s+LU"),
            "true_peak_db": num(r"Peak:\s+(-?[0-9.]+)\s+dBFS")}


def parse_silences(stderr: str) -> list[dict]:
    """silencedetect: danh sách {start, end, dur}; đoạn lặng chưa đóng ở cuối video được bỏ."""
    starts = [float(x) for x in re.findall(r"silence_start:\s*(-?[0-9.]+)", stderr)]
    ends = re.findall(r"silence_end:\s*(-?[0-9.]+)\s*\|\s*silence_duration:\s*([0-9.]+)", stderr)
    out = []
    for s, (e, d) in zip(starts, ends):
        out.append({"start": round(max(0.0, s), 2), "end": round(float(e), 2), "dur": round(float(d), 2)})
    return out


def music_guess(silences: list[dict], rms_floor_db: float | None, rms_mean_db: float | None) -> dict:
    """Ước lượng nhạc nền: nếu video 'ồn' ở mức rất thấp mà không có đoạn lặng tuyệt đối thì có nền liên tục.
    Chỉ là gợi ý để agent kiểm bằng tai/khung sóng; ghi lý do."""
    if rms_floor_db is None or rms_mean_db is None:
        return {"present": None, "why": "không đo được"}
    gap = rms_mean_db - rms_floor_db
    present = rms_floor_db > -60 and not silences
    return {"present": bool(present), "floor_db": rms_floor_db, "mean_db": rms_mean_db, "spread_db": round(gap, 1),
            "why": "nền không bao giờ xuống dưới -60 dB và không có đoạn lặng" if present else "có đoạn lặng hoặc nền rất thấp"}


def parse_astats(stderr: str) -> tuple[float | None, float | None]:
    """astats (Overall): RMS level trung bình và RMS trough (nền yên nhất) theo dB. ffmpeg in "through" (lỗi chính tả) hoặc "trough" tuỳ bản."""
    tail = stderr[stderr.rfind("Overall"):] if "Overall" in stderr else ""
    def num(label):
        m = re.search(label + r"\s+dB:\s*(-?[0-9.]+|-inf)", tail)
        return None if not m or m.group(1) == "-inf" else float(m.group(1))
    return num("RMS t(?:hr?|r)ough"), num("RMS level")


# ---------------------------------------------------------------- phần chạy ffmpeg
def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def probe(video: Path) -> dict:
    r = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(video)])
    info = json.loads(r.stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    num, den = (v.get("r_frame_rate") or "30/1").split("/")
    return {"width": v["width"], "height": v["height"], "fps": round(int(num) / max(1, int(den)), 2),
            "duration": round(float(info["format"]["duration"]), 3), "has_audio": has_audio}


def extract_frames(video: Path, out: Path) -> int:
    fr = out / "frames"
    fr.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vf", "fps=1,scale=360:-2", "-q:v", "3", str(fr / "f%04d.jpg")])
    return len(list(fr.glob("f*.jpg")))


def contact_sheets(out: Path, cols: int = 6, rows: int = 4) -> list[str]:
    """Tờ khung: mỗi ô một giây, dán nhãn giây. Cần Pillow (đã có trong repo)."""
    from PIL import Image, ImageDraw
    frames = sorted((out / "frames").glob("f*.jpg"))
    names = []
    per = cols * rows
    for n in range(0, len(frames), per):
        chunk = frames[n:n + per]
        w, h = Image.open(chunk[0]).size
        sheet = Image.new("RGB", (cols * w, ((len(chunk) + cols - 1) // cols) * h), (0, 0, 0))
        dr = ImageDraw.Draw(sheet)
        for i, f in enumerate(chunk):
            x, y = (i % cols) * w, (i // cols) * h
            sheet.paste(Image.open(f), (x, y))
            dr.rectangle([x, y, x + 54, y + 20], fill=(0, 0, 0))
            dr.text((x + 4, y + 4), f"{n + i}s", fill=(255, 255, 0))
        name = f"contact_{n // per + 1:02d}.jpg"
        sheet.save(out / name, quality=85)
        names.append(name)
    return names


def scene_cuts(video: Path, th: float) -> list[float]:
    r = run(["ffmpeg", "-v", "info", "-i", str(video), "-vf", f"select='gt(scene,{th})',showinfo", "-an", "-f", "null", "-"])
    return parse_scene_times(r.stderr)


def audio_measure(video: Path) -> dict:
    loud = parse_ebur128(run(["ffmpeg", "-nostats", "-i", str(video), "-af", "ebur128=peak=true", "-vn", "-f", "null", "-"]).stderr)
    sil = parse_silences(run(["ffmpeg", "-nostats", "-i", str(video), "-af", "silencedetect=n=-45dB:d=0.3", "-vn", "-f", "null", "-"]).stderr)
    trough, mean = parse_astats(run(["ffmpeg", "-nostats", "-i", str(video), "-af", "astats=metadata=0:reset=0", "-vn", "-f", "null", "-"]).stderr)
    return {**loud, "silences": sil, "silence_total_s": round(sum(s["dur"] for s in sil), 2),
            "music": music_guess(sil, trough, mean)}


def transcribe(video: Path, out: Path) -> dict:
    """Chép lời bằng faster-whisper của repo; bỏ qua êm nếu thiếu thư viện/GPU."""
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return {"skipped": "thiếu faster_whisper"}
    wav = out / "audio.wav"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
    dst = out / "transcript.json"
    r = run([sys.executable, str(ROOT / "motion" / "long" / "transcribe.py"), str(wav), str(dst)])
    wav.unlink(missing_ok=True)
    if r.returncode or not dst.exists():
        return {"skipped": "transcribe.py lỗi", "stderr": r.stderr[-300:]}
    data = json.loads(dst.read_text(encoding="utf-8"))
    words = [w for s in data["segments"] for w in s["words"]]
    span = (words[-1]["e"] - words[0]["s"]) if len(words) > 1 else 0
    return {"file": "transcript.json", "segments": len(data["segments"]), "words": len(words),
            "words_per_s": round(len(words) / span, 2) if span else None}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--scene-th", type=float, default=0.15)
    ap.add_argument("--cols", type=int, default=6)
    ap.add_argument("--transcribe", action="store_true")
    a = ap.parse_args(argv)
    for st in (sys.stdout, sys.stderr):
        if hasattr(st, "reconfigure"):
            st.reconfigure(encoding="utf-8", errors="replace")
    video, out = Path(a.video), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    meta = probe(video)
    cuts = scene_cuts(video, a.scene_th)
    m = {"video": video.name, **meta, "scene_th": a.scene_th, "scene_cuts": cuts,
         "cadence": cadence(cuts, meta["duration"]), "frames": extract_frames(video, out)}
    m["sheets"] = contact_sheets(out, a.cols)
    if meta["has_audio"]:
        m["audio"] = audio_measure(video)
        if a.transcribe:
            m["transcript"] = transcribe(video, out)
    (out / "measure.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"measure.json: {m['frames']} khung, {m['cadence']['cuts']} mốc cắt, nhịp TB {m['cadence']['mean_s']} s, sheets {m['sheets']}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()
    raise SystemExit(main())

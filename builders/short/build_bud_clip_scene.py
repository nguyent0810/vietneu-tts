"""Ghép clip AI một cảnh (image-to-video) thành Short dọc 1080x1920, 12-15 s, không chữ, có nhạc nền.

Dùng cho thử nghiệm "một cảnh liền, chuyển biến thấy được, không lời" (BUD, FS dùng lại được).
Không đăng gì, không gọi mạng. Mỗi truyện cần <work>/<id>/clip.mp4 (clip gốc 9:16) và mục trong stories.json.

    .venv/bin/python builders/short/build_bud_clip_scene.py \
        --stories output/cl_staging/bud/work_clip1213/stories.json \
        --work output/cl_staging/bud/work_clip1213 --ids s01_mucalinda s02_vannupatha \
        [--clip s01_mucalinda=/path/clip.mp4] [--channel bud] [--seconds 13] [--music white_lotus.mp3]

Các bước (mỗi id): kiểm clip (ngang thì DỪNG, không cắt mù; dùng --allow-crop để chủ động cắt giữa) ->
phủ kín 1080x1920 30 fps -> kéo dài tới --seconds bằng làm chậm 2-3 s cuối rồi giữ khung cuối ->
trộn nhạc từ chunks_cache/bgm_short/<kênh>/ (fade vào/ra) loudnorm 2 lượt về -15 LUFS, true peak -1 dBTP ->
final.mp4 + contact.jpg (6 khung) + report.json (LUFS, TP, kích thước, thời lượng).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
W, H, FPS = 1080, 1920, 30
TARGET_LUFS, TARGET_TP = -14.0, -1.0   # khớp short_loudness.TARGET (cổng đăng)
MAX_DEV = 1.5                            # khớp short_loudness.MAX_DEV
SLOW_TAIL = 3.0       # giây cuối clip được làm chậm
SLOW_FACTOR = 1.6     # 1.6x dài hơn (setpts)


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"lỗi {cmd[0]}: {r.stderr[-600:]}")
    return r


def probe(path: Path) -> dict:
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
               "stream=width,height:format=duration", "-of", "json", str(path)]).stdout
    d = json.loads(out)
    return {"w": d["streams"][0]["width"], "h": d["streams"][0]["height"], "dur": float(d["format"]["duration"])}


def pick_music(channel: str, name: str | None, key: str) -> Path:
    d = ROOT / "chunks_cache" / "bgm_short" / channel
    if name:
        p = d / name
        if not p.exists():
            raise SystemExit(f"không có nhạc {p}")
        return p
    files = sorted(d.glob("*.mp3"))
    if not files:
        raise SystemExit(f"kho nhạc trống: {d}")
    return files[sum(map(ord, key)) % len(files)]


def video_only(clip: Path, info: dict, seconds: float, out: Path, allow_crop: bool) -> float:
    if info["h"] < info["w"] and not allow_crop:
        raise SystemExit(f"{clip.name} là clip NGANG {info['w']}x{info['h']}: dừng, báo Lead (hoặc --allow-crop).")
    # phủ kín, không viền đen
    base = f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},fps={FPS},setsar=1"
    d = info["dur"]
    tail = min(d, SLOW_TAIL)
    head = d - tail
    if head <= 0.05:  # clip ngắn hơn đoạn làm chậm: làm chậm cả clip, không tách đôi
        total_slow = d * SLOW_FACTOR
        hold = max(seconds - total_slow, 0.0)
        fc = (f"[0:v]{base},setpts=(PTS-STARTPTS)*{SLOW_FACTOR},fps={FPS},"
              f"tpad=stop_mode=clone:stop_duration={hold:.3f},trim=0:{seconds:.3f},format=yuv420p[v]")
    else:
        total_slow = head + tail * SLOW_FACTOR
        hold = max(seconds - total_slow, 0.0)
        fc = (f"[0:v]{base},split=2[a][b];"
              f"[a]trim=0:{head:.3f},setpts=PTS-STARTPTS[h];"
              f"[b]trim={head:.3f}:{d:.3f},setpts=(PTS-STARTPTS)*{SLOW_FACTOR},fps={FPS}[t];"
              f"[h][t]concat=n=2:v=1:a=0,tpad=stop_mode=clone:stop_duration={hold:.3f},"
              f"trim=0:{seconds:.3f},format=yuv420p[v]")
    run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(clip), "-filter_complex", fc, "-map", "[v]",
         "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-movflags", "+faststart", str(out)])
    return hold


def measure(path: Path) -> dict:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af",
                        f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA=7:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        raise SystemExit("không đo được loudnorm")
    return json.loads(m.group(0))


def mix(video: Path, music: Path, seconds: float, out: Path) -> dict:
    fade = 1.2
    raw = out.with_suffix(".bed.wav")
    run(["ffmpeg", "-loglevel", "error", "-y", "-stream_loop", "-1", "-i", str(music), "-t", f"{seconds:.3f}",
         "-af", f"afade=t=in:d={fade},afade=t=out:st={seconds - 2.0:.3f}:d=2.0,aresample=48000", "-ac", "2", str(raw)])
    m = measure(raw)
    gain = TARGET_LUFS - float(m["input_i"])
    # gain tuyến tính tới -15 LUFS, rồi giới hạn đỉnh -1.5 dBFS (dư an toàn cho true peak sau AAC)
    for limit in (0.84, 0.72, 0.60, 0.50):   # đỉnh AAC có thể vượt: hạ trần limiter tới khi TP <= -1 dBTP
        ln = f"volume={gain:.2f}dB,alimiter=limit={limit}:attack=5:release=60:level=disabled"
        run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(video), "-i", str(raw), "-af", ln, "-map", "0:v", "-map", "1:a",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{seconds:.3f}", "-shortest",
             "-movflags", "+faststart", str(out)])
        f = measure(out)
        if float(f["input_tp"]) <= TARGET_TP - 0.05:
            break
    raw.unlink()
    return {"lufs": float(f["input_i"]), "true_peak_db": float(f["input_tp"]), "lra": float(f["input_lra"])}


def contact_sheet(video: Path, seconds: float, out: Path, n: int = 6) -> None:
    fps = n / seconds
    run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(video), "-vf",
         f"fps={fps:.5f},scale=360:-2,tile={n}x1", "-frames:v", "1", "-q:v", "3", str(out)])


def build_one(sid: str, work: Path, stories: dict, clip: Path | None, seconds: float, channel: str,
              music: str | None, allow_crop: bool) -> dict:
    d = work / sid
    d.mkdir(parents=True, exist_ok=True)
    clip = clip or d / "clip.mp4"
    if not clip.exists():
        raise SystemExit(f"thiếu {clip}")
    info = probe(clip)
    tmp = d / "_video.mp4"
    hold = video_only(clip, info, seconds, tmp, allow_crop)
    mus = pick_music(channel, music, sid)
    final = d / "final.mp4"
    loud = mix(tmp, mus, seconds, final)
    tmp.unlink()
    contact_sheet(final, seconds, d / "contact.jpg")
    out = probe(final)
    rep = {"id": sid, "title": stories.get(sid, {}).get("title"), "clip_native": info, "out": out,
           "hold_s": round(hold, 2), "music": mus.name, **loud,
           "ok": (abs(loud["lufs"] - TARGET_LUFS) <= MAX_DEV and loud["true_peak_db"] <= TARGET_TP + 0.05
                  and 11.9 <= out["dur"] <= 15.15 and (out["w"], out["h"]) == (W, H))}
    (d / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    return rep


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stories", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--ids", nargs="+", required=True)
    ap.add_argument("--clip", action="append", default=[], help="id=đường dẫn clip (mặc định <work>/<id>/clip.mp4)")
    ap.add_argument("--channel", default="bud")
    ap.add_argument("--seconds", type=float, default=13.0)
    ap.add_argument("--music", default=None)
    ap.add_argument("--allow-crop", action="store_true")
    a = ap.parse_args()
    if not 12 <= a.seconds <= 15:
        sys.exit("--seconds phải trong 12..15")
    stories = {s["id"]: s for s in json.loads(Path(a.stories).read_text())}
    clips = {k: Path(v) for k, v in (c.split("=", 1) for c in a.clip)}
    ok = True
    for sid in a.ids:
        rep = build_one(sid, Path(a.work), stories, clips.get(sid), a.seconds, a.channel, a.music, a.allow_crop)
        print(json.dumps(rep, ensure_ascii=False))
        ok &= rep["ok"]
    sys.exit(0 if ok else 2)


if __name__ == "__main__":
    main()

"""Đồng hồ âm thanh tham chiếu cho Long: đo N giây đầu của bản render (v5, L13). Chỉ đo và in; không chặn gì, luôn exit 0.

    python scripts/audio_ref.py <topic | file.mp4|wav> [--first 150] [--append output/ops/audio_ref.jsonl]

Đo bằng ffmpeg: ebur128 (LUFS, LRA, true peak), silencedetect (đoạn lặng > 0.3 s, tổng giây lặng), và nếu có timing.json
(output/long/<topic>/timing.json hoặc cạnh file vào) thì số âm tiết/phút (mỗi từ tiếng Việt = một âm tiết) trong cửa sổ.
Con số để Lead so với bảng tham chiếu của kênh khác; không có ngưỡng đậu/rớt.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
SIL_NOISE_DB, SIL_MIN_S = -35, 0.3


def parse_ebur128(stderr: str) -> dict:
    tail = stderr[stderr.rfind("Summary:"):] if "Summary:" in stderr else stderr

    def num(pat):
        m = re.search(pat, tail)
        return float(m.group(1)) if m else None
    return {"lufs": num(r"I:\s+(-?[0-9.]+)\s+LUFS"), "lra": num(r"LRA:\s+(-?[0-9.]+)\s+LU"),
            "true_peak_db": num(r"Peak:\s+(-?[0-9.]+)\s+dBFS")}


def parse_silences(stderr: str, window: float) -> list[dict]:
    """Đoạn lặng đã đóng, cắt theo cửa sổ [0, window]."""
    starts = [float(x) for x in re.findall(r"silence_start:\s*(-?[0-9.]+)", stderr)]
    ends = re.findall(r"silence_end:\s*(-?[0-9.]+)\s*\|\s*silence_duration:\s*([0-9.]+)", stderr)
    out = []
    for s, (e, d) in zip(starts, ends):
        s = max(0.0, s)
        if s < window:
            out.append({"start": round(s, 2), "end": round(float(e), 2), "dur": round(float(d), 2)})
    return out


def syllables_per_min(timing: dict, window: float) -> float | None:
    """Số từ (= âm tiết tiếng Việt) trong [0, window] chia phút nói; câu chạm biên cửa sổ tính theo tỷ lệ thời gian."""
    n, spoken = 0.0, 0.0
    for s in timing.get("segments", []):
        a, b = float(s.get("start", 0)), float(s.get("end", 0))
        if a >= window or b <= a:
            continue
        frac = (min(b, window) - a) / (b - a)
        n += len(str(s.get("text", "")).split()) * frac
        spoken += min(b, window) - a
    return round(n / spoken * 60, 1) if spoken > 0 else None


def _ffmpeg(args: list[str]) -> str:
    return subprocess.run(["ffmpeg", "-nostats", "-hide_banner", *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stderr


def measure(path: Path, first: float, timing: dict | None = None) -> dict:
    base = ["-t", str(first), "-i", str(path)]
    loud = parse_ebur128(_ffmpeg([*base, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"]))
    sil = parse_silences(_ffmpeg([*base, "-vn", "-af", f"silencedetect=noise={SIL_NOISE_DB}dB:d={SIL_MIN_S}",
                                  "-f", "null", "-"]), first)
    out = {"window_s": first, **loud, "silences_gt_0_3s": len(sil),
           "silence_total_s": round(sum(s["dur"] for s in sil), 2), "silences": sil}
    if timing:
        out["syllables_per_min"] = syllables_per_min(timing, first)
    return out


def resolve(target: str) -> tuple[Path, Path | None]:
    """topic -> output/long/<topic>/final.mp4 (hoặc voice.wav nếu chưa có), kèm timing.json cạnh nó."""
    p = Path(target)
    if p.suffix.lower() in (".mp4", ".wav", ".mkv", ".mov"):
        t = p.parent / "timing.json"
        return p, t if t.exists() else None
    d = ROOT / "output" / "long" / target
    media = next((d / n for n in ("final.mp4", "voice.wav") if (d / n).exists()), None)
    if media is None:
        raise SystemExit(f"không thấy final.mp4/voice.wav trong output/long/{target}")
    t = d / "timing.json"
    return media, t if t.exists() else None


def main(argv=None) -> int:
    from factory.console import utf8_console
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("target")
    ap.add_argument("--first", type=float, default=150.0, help="số giây đầu cần đo (mặc định 150)")
    ap.add_argument("--append", help="ghi thêm một dòng JSON vào file này (vd output/ops/audio_ref.jsonl)")
    a = ap.parse_args(argv)
    media, tj = resolve(a.target)
    timing = json.loads(tj.read_text(encoding="utf-8")) if tj else None
    res = {"target": a.target if not Path(a.target).suffix else Path(a.target).name, "date": date.today().isoformat(),
           **measure(media, a.first, timing)}
    print(f"{res['target']}: {a.first:g} s đầu")
    print(f"  độ to {res['lufs']} LUFS, LRA {res['lra']}, true peak {res['true_peak_db']} dBFS")
    print(f"  lặng > {SIL_MIN_S} s: {res['silences_gt_0_3s']} đoạn, tổng {res['silence_total_s']} s")
    if "syllables_per_min" in res:
        print(f"  tốc độ đọc: {res['syllables_per_min']} âm tiết/phút")
    if a.append:
        p = Path(a.append)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
        print(f"  đã ghi thêm vào {p.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

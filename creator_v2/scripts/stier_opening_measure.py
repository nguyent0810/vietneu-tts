"""Đo mở đầu Short MIM/CK/CL (v5, TN8, Refs #763). ĐO, KHÔNG PHẢI CỔNG: không chặn render/đăng, luôn thoát 0.

Anh em của tools/ops/short_opening_measure.py (FS/BUD/VSD, đọc output/cl_staging). File đó không bị sửa; ở đây đọc
output/stier/<slug>/{final.mp4,timing.json} của builder motion/stier.

    python scripts/stier_opening_measure.py "*-lab-2026121*" [--stier-dir DIR] [--out-dir DIR] [--no-ffmpeg]

Mỗi <slug> khớp glob (nhiều glob cũng được), mỗi Short ra một dòng:
  first_word_s     giây bắt đầu câu đầu trong timing.json (giờ của file lời).
  first_voice_s    giây đầu tiên hết lặng trong final.mp4 (ffmpeg silencedetect -35 dB, d=0,1), đo trên tiếng đã trộn:
                   nhạc nền to hơn -35 dB thì tính là "có tiếng". Đối chiếu với first_word_s (mp4 có thể có phần dẫn).
  silences_3s      số quãng lặng > 0,3 s nằm trong 3 s đầu của final.mp4 (sau first_voice_s; phần vượt mốc 3 s bị cắt).
  gaps_3s          cùng ý nhưng từ timing.json: số khe giữa hai câu liền nhau > 0,3 s mà khe bắt đầu trước giây 3
                   (khe này do builder chèn, chủ đích; đo để biết nhịp, không để sửa).
  wps_3s           số chữ đọc trong 3 s kể từ câu đầu / 3 (chữ = từ tách theo khoảng trắng; câu nằm lưng chừng mốc 3 s
                   chia đều theo thời gian = ước lượng).
  views_24h, verdict  nối từ output/ops/shorts_lab.jsonl theo tên spec (nếu có), không có thì để trống.
Thiếu final.mp4 hoặc ffmpeg lỗi: cột tiếng trống + ghi chú, vẫn đo phần từ timing.json. Không đoán, không tính số liệu ma.
Ra <out-dir>/stier_opening_<ngày>.{csv,json,md} (mặc định output/ops/stier_opening/). CHỈ ĐỌC dữ liệu, không gọi mạng.
Tóm tắt theo lô (mỗi glob) và theo kênh (tiền tố slug): trung vị, không phán từng Short. Lô < 5 Short ghi "chưa đủ mẫu".
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import json
import re
import statistics
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNKNOWN = "UNKNOWN"
SILENCE_DB, SILENCE_D = -35, 0.1
PAUSE_MIN_S = 0.3
WINDOW_S = 3.0
PROBE_S = 6.0                 # đọc 6 s đầu để thấy silence_end của quãng lặng vắt qua mốc 3 s
MIN_LOT = 5
FIELDS = ("slug", "channel", "lot", "duration_s", "first_word_s", "first_voice_s", "silences_3s", "gaps_3s", "wps_3s",
          "words_3s", "first_sentence", "views_24h", "verdict", "note")
_TS = r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"


# ---------------- hàm thuần ----------------
def parse_silences(stderr: str) -> list[tuple[float, float | None]]:
    """[(bắt đầu, kết thúc | None)] từ silencedetect; None = lặng tới hết đoạn đọc."""
    out: list[tuple[float, float | None]] = []
    for m in re.finditer(rf"silence_(start|end):\s*({_TS})", stderr):
        t = max(0.0, float(m[2]))
        if m[1] == "start":
            out.append((t, None))
        elif out and out[-1][1] is None:
            out[-1] = (out[-1][0], t)
    return out


def first_voice(silences: list[tuple[float, float | None]], probe: float = PROBE_S, eps: float = 0.01) -> float | None:
    """Giây có tiếng đầu tiên. Không có quãng lặng mở đầu -> 0.0; lặng suốt đoạn đọc -> None."""
    if not silences or silences[0][0] > eps:
        return 0.0
    end = silences[0][1]
    return None if end is None or end >= probe - 0.05 else end


def silences_in_window(silences: list[tuple[float, float | None]], voice_at: float | None, window: float = WINDOW_S,
                       min_s: float = PAUSE_MIN_S, probe: float = PROBE_S) -> int | None:
    """Số quãng lặng dài hơn min_s (đã cắt ở mốc `window`) bắt đầu sau voice_at và trước `window`."""
    if voice_at is None:
        return None
    n = 0
    for s, e in silences:
        if s < voice_at or s >= window:
            continue
        end = probe if e is None else e
        if min(end, window) - s > min_s:
            n += 1
    return n


def count_words(text: str) -> int:
    return len(re.findall(r"\w+", text or ""))


def valid_segments(timing: dict) -> list[dict]:
    segs = timing.get("segments") if isinstance(timing, dict) else None
    out = [s for s in segs or [] if isinstance(s, dict) and isinstance(s.get("start"), (int, float))
           and isinstance(s.get("end"), (int, float)) and s["end"] > s["start"]]
    return sorted(out, key=lambda s: s["start"])


def words_in_window(segs: list[dict], window: float = WINDOW_S) -> tuple[float | None, float | None]:
    """(chữ trong `window` s kể từ câu đầu, giây câu đầu). Câu vắt qua mốc chia đều theo thời gian (ước lượng)."""
    if not segs:
        return None, None
    t0 = segs[0]["start"]
    t1 = t0 + window
    total = 0.0
    for s in segs:
        a, b = s["start"], s["end"]
        overlap = max(0.0, min(b, t1) - max(a, t0))
        total += count_words(s.get("text", "")) * overlap / (b - a)
    return round(total, 2), t0


def gaps_in_window(segs: list[dict], window: float = WINDOW_S, min_s: float = PAUSE_MIN_S) -> int | None:
    """Số khe giữa hai câu liền nhau > min_s mà khe bắt đầu trong `window` s đầu (tính từ câu đầu)."""
    if not segs:
        return None
    t0 = segs[0]["start"]
    return sum(1 for a, b in zip(segs, segs[1:]) if a["end"] < t0 + window and b["start"] - a["end"] > min_s)


def channel_of(slug: str) -> str:
    return slug.split("-", 1)[0].upper()


def lot_of(slug: str) -> str:
    """ck-lab-20261211-1-xxx -> ck-lab-20261211 (ba phần đầu); slug khác kiểu -> cả slug."""
    m = re.match(r"^([a-z]+-[a-z]+-\d{8})-", slug)
    return m[1] if m else slug


def load_lab(path: Path) -> dict[str, dict]:
    """slug -> dòng sổ shorts_lab (khoá theo tên file spec)."""
    out: dict[str, dict] = {}
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        spec = d.get("spec") if isinstance(d, dict) else None
        if spec:
            out[Path(str(spec)).stem] = d
    return out


def _num(x) -> float | None:
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _med(xs: list[float]) -> float | None:
    return statistics.median(xs) if xs else None


def summarize(rows: list[dict]) -> dict:
    """Trung vị + số liệu đếm cho một nhóm Short. Không phán từng Short."""
    def col(k):
        return [r[k] for r in rows if _num(r.get(k)) is not None]
    fw, fv, sil, wps = col("first_word_s"), col("first_voice_s"), col("silences_3s"), col("wps_3s")
    return {"n": len(rows), "n_audio": len(fv), "median_first_word_s": _med(fw), "median_first_voice_s": _med(fv),
            "median_silences_3s": _med(sil), "with_silence_3s": sum(1 for x in sil if x > 0),
            "median_gaps_3s": _med(col("gaps_3s")), "median_wps_3s": _med(wps),
            "median_views_24h": _med(col("views_24h")), "n_views": len(col("views_24h")),
            "enough": len(rows) >= MIN_LOT}


# ---------------- đọc file ----------------
def probe_audio(mp4: Path) -> tuple[list[tuple[float, float | None]] | None, float | None, str | None]:
    """(quãng lặng, độ dài, lỗi). Chạy ffmpeg trên PROBE_S giây đầu; độ dài lấy từ dòng Duration của chính lần chạy."""
    try:
        p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-t", str(PROBE_S), "-i", str(mp4), "-vn",
                            "-af", f"silencedetect=noise={SILENCE_DB}dB:d={SILENCE_D}", "-f", "null", "-"],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, None, f"ffmpeg không chạy được ({type(e).__name__})"
    err = p.stderr
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
    dur = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None
    if p.returncode != 0:
        return None, dur, f"ffmpeg thoát mã {p.returncode}"
    if not re.search(r"Stream #\d+:\d+.*?Audio:", err):
        return None, dur, "mp4 không có luồng tiếng"
    return parse_silences(err), dur, None


def measure_slug(sdir: Path, lab: dict[str, dict], use_ffmpeg: bool = True) -> dict:
    slug = sdir.name
    notes: list[str] = []
    row = {k: None for k in FIELDS}
    row.update(slug=slug, channel=channel_of(slug), lot=lot_of(slug))
    try:
        timing = json.loads((sdir / "timing.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        timing = {}
        notes.append("thiếu/không đọc được timing.json")
    segs = valid_segments(timing)
    if segs:
        words, t0 = words_in_window(segs)
        row.update(first_word_s=round(t0, 3), words_3s=words, wps_3s=round(words / WINDOW_S, 2),
                   gaps_3s=gaps_in_window(segs), first_sentence=segs[0].get("text", ""))
    elif timing:
        notes.append("timing.json không có segment hợp lệ")
    row["duration_s"] = _num(timing.get("duration")) if isinstance(timing, dict) else None
    mp4 = sdir / "final.mp4"
    if not use_ffmpeg:
        notes.append("bỏ ffmpeg (--no-ffmpeg)")
    elif not mp4.is_file():
        notes.append("thiếu final.mp4: chỉ đo từ timing.json")
    else:
        sil, dur, err = probe_audio(mp4)
        if dur is not None:
            row["duration_s"] = round(dur, 2) if row["duration_s"] is None else row["duration_s"]
        if err:
            notes.append(err)
        else:
            fv = first_voice(sil)
            row["first_voice_s"] = None if fv is None else round(fv, 3)
            row["silences_3s"] = silences_in_window(sil, fv)
            if fv is None:
                notes.append("lặng cả đoạn đầu")
    lab_row = lab.get(slug) or {}
    row["views_24h"] = _num(lab_row.get("views_24h"))
    row["verdict"] = lab_row.get("verdict")
    row["note"] = "; ".join(notes)
    return row


def select_slugs(stier: Path, globs: list[str]) -> list[Path]:
    dirs = sorted(p for p in stier.iterdir() if p.is_dir()) if stier.is_dir() else []
    return [d for d in dirs if any(fnmatch.fnmatch(d.name, g) for g in globs)]


# ---------------- ra file ----------------
def _fmt(x, nd: int = 2) -> str:
    if x is None or x == "":
        return UNKNOWN
    return f"{x:,.{nd}f}" if isinstance(x, float) else str(x)


def build_summary(rows: list[dict], globs: list[str]) -> dict:
    out = {"globs": {}, "channels": {}}
    for g in globs:
        sub = [r for r in rows if fnmatch.fnmatch(r["slug"], g)]
        out["globs"][g] = summarize(sub)
    for ch in sorted({r["channel"] for r in rows}):
        out["channels"][ch] = summarize([r for r in rows if r["channel"] == ch])
    out["all"] = summarize(rows)
    return out


def render_md(rows: list[dict], summary: dict, day: date) -> str:
    L = [f"# Đo mở đầu Short MIM/CK/CL (v5 TN8), ngày {day}", "",
         "**Đo, không phải cổng.** Không chặn render hay đăng, không phán từng Short. Thiếu số ghi UNKNOWN.", "",
         f"first_voice_s và silences_3s đo trên tiếng đã trộn của final.mp4 (silencedetect {SILENCE_DB} dB, "
         f"d={SILENCE_D}): nhạc nền to thì lặng bị che. gaps_3s là khe giữa câu trong timing.json (builder chèn chủ đích). "
         f"wps_3s = chữ/giây trong {WINDOW_S:g} s kể từ câu đầu (ước lượng với câu vắt qua mốc). "
         f"Lô dưới {MIN_LOT} Short ghi chưa đủ mẫu.", ""]

    def table(title, groups):
        L.extend([f"## {title}", "",
                  "| Nhóm | Short | Có tiếng đo | Trung vị first_word_s | Trung vị first_voice_s | Trung vị silences_3s "
                  "| Short có lặng > 0,3 s | Trung vị gaps_3s | Trung vị wps_3s | Trung vị views_24h (n) | Mẫu |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"])
        for name, s in groups:
            L.append(f"| {name} | {s['n']} | {s['n_audio']} | {_fmt(s['median_first_word_s'])} | "
                     f"{_fmt(s['median_first_voice_s'])} | {_fmt(s['median_silences_3s'])} | {s['with_silence_3s']} | "
                     f"{_fmt(s['median_gaps_3s'])} | {_fmt(s['median_wps_3s'])} | "
                     f"{_fmt(s['median_views_24h'], 0)} ({s['n_views']}) | {'đủ' if s['enough'] else 'chưa đủ mẫu'} |")
        L.append("")
    table("Theo lô (glob)", list(summary["globs"].items()) + [("tất cả", summary["all"])])
    table("Theo kênh", list(summary["channels"].items()))
    L += ["## Từng Short", "",
          "| Slug | Dài s | first_word_s | first_voice_s | Lặng > 0,3 s (3 s đầu) | Khe timing (3 s đầu) | Chữ/giây 3 s "
          "| views_24h | Kết luận lab | Ghi chú |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['slug']} | {_fmt(r['duration_s'], 1)} | {_fmt(r['first_word_s'])} | {_fmt(r['first_voice_s'])} | "
                 f"{_fmt(r['silences_3s'])} | {_fmt(r['gaps_3s'])} | {_fmt(r['wps_3s'])} | {_fmt(r['views_24h'], 0)} | "
                 f"{r['verdict'] or UNKNOWN} | {r['note'] or ''} |")
    return "\n".join(L) + "\n"


def write_outputs(rows: list[dict], summary: dict, out_dir: Path, day: date) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    base = out_dir / f"stier_opening_{day}"
    paths = [base.with_suffix(".md"), base.with_suffix(".csv"), base.with_suffix(".json")]
    paths[0].write_text(render_md(rows, summary, day), encoding="utf-8")
    with paths[1].open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows({k: ("" if r.get(k) is None else r[k]) for k in FIELDS} for r in rows)
    paths[2].write_text(json.dumps({"date": str(day), "rows": rows, "summary": summary}, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    return paths


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("globs", nargs="+", help='glob slug, ví dụ "*-lab-2026121*" (nhiều glob = nhiều lô)')
    ap.add_argument("--root", default=str(ROOT), help="gốc creator_v2 (chứa output/)")
    ap.add_argument("--stier-dir", default=None, help="thư mục output/stier khác (chỉ đọc)")
    ap.add_argument("--lab", default=None, help="shorts_lab.jsonl (mặc định <root>/output/ops/shorts_lab.jsonl)")
    ap.add_argument("--out-dir", default=None, help="mặc định <root>/output/ops/stier_opening")
    ap.add_argument("--date", default=date.today().isoformat())
    ap.add_argument("--no-ffmpeg", action="store_true", help="chỉ đo từ timing.json")
    a = ap.parse_args(argv)
    root = Path(a.root)
    stier = Path(a.stier_dir) if a.stier_dir else root / "output" / "stier"
    lab = load_lab(Path(a.lab) if a.lab else root / "output" / "ops" / "shorts_lab.jsonl")
    dirs = select_slugs(stier, a.globs)
    if not dirs:
        print(f"không có slug nào khớp {a.globs} trong {stier.name}/")
    rows = [measure_slug(d, lab, use_ffmpeg=not a.no_ffmpeg) for d in dirs]
    summary = build_summary(rows, a.globs)
    day = date.fromisoformat(a.date)
    for p in write_outputs(rows, summary, Path(a.out_dir) if a.out_dir else root / "output" / "ops" / "stier_opening", day):
        print(p.name)
    s = summary["all"]
    print(f"{s['n']} Short, {s['n_audio']} có tiếng đo; trung vị first_word_s={_fmt(s['median_first_word_s'])}, "
          f"first_voice_s={_fmt(s['median_first_voice_s'])}, silences_3s={_fmt(s['median_silences_3s'])}, "
          f"wps_3s={_fmt(s['median_wps_3s'])}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()
    sys.exit(main())

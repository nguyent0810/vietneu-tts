"""Đo mở đầu Short đã render (TN8, #772). ĐO, KHÔNG PHẢI CỔNG: không chặn render/đăng, chỉ ghi bảng để Lead đọc.

    .venv/bin/python tools/ops/short_opening_measure.py --channels fs,bud,vsd [--limit N] [--out FILE.md]

Mỗi mp4 dọc 9:16 trong output/cl_staging/<kênh>/out/ (và `path` trong sổ đăng kiểu VSD nếu file còn), một lượt ffmpeg:
  first_voice_s    giây đầu tiên hết lặng (silencedetect noise=-35dB:d=0.1); audio vào là có tiếng ngay -> 0.0.
                   Đo trên tiếng đã trộn: nhạc nền to hơn -35 dB thì tính là "có tiếng" (cột tts_first_s để đối chiếu).
  pauses_gt_0_3    số quãng lặng > 0,3 s sau first_voice_s (bỏ quãng lặng chạm cuối file).
  words_per_s_3s   số chữ đọc trong 3 s đầu kể từ câu đầu / 3. Mốc lấy từ manifest TTS `<id>.json` (`segments`, có
                   `words` thì dùng mốc từng chữ, không thì chia đều theo câu = ước lượng), thiếu manifest thì `<id>.srt`;
                   không có gì -> trống.
  cuts_per_10s     số lần đổi cảnh (select='gt(scene,0.3)' + showinfo, bỏ mốc < 0,1 s) trên 10 s, cả video.
                   CHƯA TIN ĐƯỢC (crossfade): Short ta chuyển cảnh bằng crossfade / ken burns nên điểm cảnh gần như luôn
                   dưới ngưỡng, cột ra ~0; sau này đếm từ plan thay cho đo hình.
  ffmpeg lỗi, mp4 không có tiếng, không đọc được độ dài, hoặc lặng cả file -> first_voice_s / pauses_gt_0_3 trống
  (UNKNOWN), có ghi chú; không tính vào "đo được".
Ghép lượt xem theo sổ đăng (output/cl_staging/<kênh>/uploaded.json, pipelines/<kênh>/uploaded.json):
  views_24h  chưa có nguồn số 24 giờ cục bộ -> UNKNOWN; views_7d = hf_brief (chunks_cache/brief/metrics_<kênh>.json,
  cửa sổ 7 ngày đã đóng); views_life = cột lifetime_views của bản xuất Studio mới nhất. Thiếu số -> UNKNOWN, không đoán.
Ghi <out>.md (bảng từng video + tóm tắt từng kênh) và <out>.csv; mặc định output/cl_staging/ops/short_opening/<ngày>.md.
CHỈ ĐỌC dữ liệu, không gọi mạng, không gọi YouTube.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import statistics
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.ops import scorecard as SC  # noqa: E402

CHANNELS = ("fs", "bud", "vsd")
UNKNOWN = "UNKNOWN"
SILENCE_DB, SILENCE_D = -35, 0.1
PAUSE_MIN_S = 0.3
SCENE_TH = 0.3
SCENE_MIN_T = 0.1          # mốc đổi cảnh sớm hơn mức này là khung đầu, không phải cắt cảnh
WINDOW_S = 3.0
FAST_OPEN_S = 0.3          # nhóm "vào lời nhanh": first_voice_s <= mức này
VIEW_KEYS = ("views_24h", "views_7d", "views_life")
FIELDS = ("channel", "id", "video_id", "duration_s", "first_voice_s", "pauses_gt_0_3", "words_per_s_3s", "words_src",
          "tts_first_s", "cuts_per_10s", "views_24h", "views_7d", "views_life", "error", "path")
_TS = r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"     # ffmpeg in mốc bằng %.6g: có thể là 2.08333e-05


# ---------------- hàm thuần: tách stderr ffmpeg ----------------
def parse_duration(stderr: str) -> float | None:
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None


def parse_size(stderr: str) -> tuple[int, int] | None:
    """(rộng, cao) của luồng video ĐẦU VÀO (dòng Stream đầu tiên có Video:)."""
    m = re.search(r"Stream #\d+:\d+.*?Video:.*?\b(\d{2,5})x(\d{2,5})\b", stderr)
    return (int(m[1]), int(m[2])) if m else None


def parse_silences(stderr: str) -> list[tuple[float, float | None]]:
    """[(bắt đầu, kết thúc | None)] từ silencedetect. Quãng lặng chưa có silence_end (tới hết file) -> kết thúc None."""
    out: list[tuple[float, float | None]] = []
    for m in re.finditer(rf"silence_(start|end):\s*({_TS})", stderr):
        t = max(0.0, float(m[2]))
        if m[1] == "start":
            out.append((t, None))
        elif out and out[-1][1] is None:
            out[-1] = (out[-1][0], t)
    return out


def parse_scene_times(stderr: str) -> list[float]:
    """Mốc đổi cảnh từ showinfo (pts_time) sau select='gt(scene,..)'."""
    return [float(x) for x in re.findall(rf"\bpts_time:\s*({_TS})", stderr)]


def has_audio(stderr: str) -> bool:
    """Đầu vào có luồng tiếng (dòng Stream ... Audio:)."""
    return re.search(r"Stream #\d+:\d+.*?Audio:", stderr) is not None


# ---------------- hàm thuần: chỉ số ----------------
def first_voice(silences: list[tuple[float, float | None]], duration: float | None = None, eps: float = 0.01,
                tail_eps: float = 0.1) -> float | None:
    """Giây đầu tiên có tiếng. Không có quãng lặng ở đầu -> 0.0; lặng từ đầu tới hết file (không có silence_end, hoặc
    silence_end sát cuối file như ffmpeg bản mới in) -> None."""
    if not silences or silences[0][0] > eps:
        return 0.0
    end = silences[0][1]
    if end is None or (duration is not None and end >= duration - tail_eps):
        return None
    return end


def count_pauses(silences: list[tuple[float, float | None]], voice_at: float | None, duration: float | None,
                 min_s: float = PAUSE_MIN_S, tail_eps: float = 0.1) -> int | None:
    """Số quãng lặng dài hơn min_s nằm sau voice_at; bỏ quãng lặng ở đầu và quãng chạm cuối file."""
    if voice_at is None:
        return None
    n = 0
    for s, e in silences:
        if s < voice_at:
            continue
        if e is None or (duration is not None and e >= duration - tail_eps):
            continue
        if e - s > min_s:
            n += 1
    return n


def cuts_per_10s(scene_times: list[float], duration: float | None, min_t: float = SCENE_MIN_T) -> float | None:
    if not duration:
        return None
    return round(10.0 * sum(t >= min_t for t in scene_times) / duration, 2)


def _n_words(text: str) -> int:
    return len(re.findall(r"\w+", text or ""))


def words_per_s(segments: list[dict], window: float = WINDOW_S) -> tuple[float | None, str | None]:
    """(chữ/giây trong `window` giây kể từ câu đầu, nguồn mốc). Câu có `words` [{start,..}] thì đếm chữ có start trong
    cửa sổ ("words"); không thì chia đều chữ của câu theo phần câu nằm trong cửa sổ ("segments", ước lượng)."""
    segs = [s for s in segments or [] if isinstance(s, dict) and s.get("start") is not None and s.get("end") is not None
            and (s.get("text") or s.get("words"))]
    if not segs:
        return None, None
    t0 = min(float(s["start"]) for s in segs)
    t1 = t0 + window
    if all(s.get("words") for s in segs):
        n = sum(1 for s in segs for w in s["words"] if isinstance(w, dict) and w.get("start") is not None
                and t0 <= float(w["start"]) < t1)
        return round(n / window, 2), "words"
    total = 0.0
    for s in segs:
        a, b = float(s["start"]), float(s["end"])
        if b <= a:
            continue
        overlap = max(0.0, min(b, t1) - max(a, t0))
        total += _n_words(s.get("text", "")) * overlap / (b - a)
    return round(total / window, 2), "segments"


def parse_srt(text: str) -> list[dict]:
    """SRT -> [{start, end, text}] để đo như manifest không có mốc từng chữ."""
    out = []
    ts = r"(\d+):(\d+):(\d+)[,.](\d+)"
    for block in re.split(r"\n\s*\n", (text or "").replace("\r", "")):
        m = re.search(ts + r"\s*-->\s*" + ts, block)
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        body = " ".join(line for line in block[m.end():].splitlines() if line.strip())
        out.append({"start": start, "end": end, "text": body})
    return out


def measure_from_stderr(stderr: str, returncode: int = 0) -> dict:
    """Mọi chỉ số đo được từ một lượt ffmpeg (silencedetect + select/showinfo). ffmpeg lỗi, không có tiếng, không có
    độ dài hay lặng cả file thì chỉ số tiếng là None (UNKNOWN) kèm `error`, không đoán 0."""
    dur = parse_duration(stderr)
    if returncode != 0:
        return {"duration_s": dur, "first_voice_s": None, "pauses_gt_0_3": None, "cuts_per_10s": None,
                "error": f"ffmpeg thoát mã {returncode}"}
    cuts = cuts_per_10s(parse_scene_times(stderr), dur)
    if dur is None or not has_audio(stderr):
        return {"duration_s": dur, "first_voice_s": None, "pauses_gt_0_3": None, "cuts_per_10s": cuts,
                "error": "không đọc được độ dài" if dur is None else "mp4 không có luồng tiếng"}
    sil = parse_silences(stderr)
    fv = first_voice(sil, dur)
    return {"duration_s": dur, "first_voice_s": None if fv is None else round(fv, 3),
            "pauses_gt_0_3": count_pauses(sil, fv, dur), "cuts_per_10s": cuts,
            "error": "lặng cả file" if fv is None else None}


# ---------------- hàm thuần: tóm tắt ----------------
def _num(x) -> float | None:
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def pick_view_key(rows: list[dict]) -> str | None:
    """Số lượt xem tốt nhất mà kênh có: 24 giờ > 7 ngày (hf_brief) > trọn đời (bản xuất Studio)."""
    for k in VIEW_KEYS:
        if any(_num(r.get(k)) is not None for r in rows):
            return k
    return None


def _med(xs: list[float]) -> float | None:
    return statistics.median(xs) if xs else None


def summarize(rows: list[dict]) -> dict:
    """Tóm tắt một kênh: trung vị first_voice_s, tỉ lệ vào lời <= 0,3 s VÀ 0 quãng lặng, trung vị lượt xem hai nhóm
    first_voice <= 0,3 s / > 0,3 s (tách đơn giản, không phải tương quan)."""
    fv = [r["first_voice_s"] for r in rows if _num(r.get("first_voice_s")) is not None]
    both = [r for r in rows if _num(r.get("first_voice_s")) is not None and _num(r.get("pauses_gt_0_3")) is not None]
    clean = sum(r["first_voice_s"] <= FAST_OPEN_S and r["pauses_gt_0_3"] == 0 for r in both)
    key = pick_view_key(rows)
    fast, slow = [], []
    for r in rows:
        v, f = _num(r.get(key)) if key else None, _num(r.get("first_voice_s"))
        if v is None or f is None:
            continue
        (fast if f <= FAST_OPEN_S else slow).append(v)
    return {"n": len(rows), "n_measured": len(fv), "median_first_voice": _med(fv),
            "clean_share": (clean / len(both)) if both else None, "clean_n": clean, "both_n": len(both),
            "view_key": key, "fast_n": len(fast), "slow_n": len(slow),
            "fast_median": _med(fast), "slow_median": _med(slow),
            "median_cuts": _med([r["cuts_per_10s"] for r in rows if _num(r.get("cuts_per_10s")) is not None]),
            "median_wps": _med([r["words_per_s_3s"] for r in rows if _num(r.get("words_per_s_3s")) is not None])}


def _fmt(x, nd: int = 2) -> str:
    if x is None or x == "":
        return UNKNOWN
    return f"{x:,.{nd}f}" if isinstance(x, float) else str(x)


def render(rows: list[dict], channels: list[str], day: date, notes: dict[str, list[str]] | None = None) -> str:
    notes = notes or {}
    L = [f"# Đo mở đầu Short (TN8), ngày {day}", "",
         "**Đo, không phải cổng.** Bảng chỉ để đọc theo lô; không chặn render hay đăng. Thiếu số ghi UNKNOWN.", "",
         f"first_voice_s đo trên tiếng đã trộn (silencedetect {SILENCE_DB} dB, d={SILENCE_D}): nhạc nền to thì tính là "
         "có tiếng từ 0 s; tts_first_s là giây bắt đầu câu đầu trong manifest TTS (giờ của file lời, chưa cộng phần dẫn "
         "của khuôn) để đối chiếu. words_src = segments là ước lượng chia đều theo câu. "
         "**Đổi cảnh/10 s chưa tin được (crossfade)**: Short chuyển cảnh bằng crossfade / ken burns nên đo hình ra ~0; "
         "đếm từ plan sau. Dòng có cột Lỗi không tính vào \"đo được\".", "",
         "## Tóm tắt theo kênh", "",
         "| Kênh | Video | Đo được | Trung vị first_voice_s | Vào lời <= 0,3 s và 0 quãng lặng | Trung vị đổi cảnh/10 s (chưa tin được) "
         "| Trung vị chữ/giây 3 s đầu | Số xem dùng | Trung vị xem nhóm <= 0,3 s | Trung vị xem nhóm > 0,3 s |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for ch in channels:
        s = summarize([r for r in rows if r["channel"] == ch])
        share = UNKNOWN if s["clean_share"] is None else f"{100 * s['clean_share']:.0f}% ({s['clean_n']}/{s['both_n']})"
        L.append(f"| {ch.upper()} | {s['n']} | {s['n_measured']} | {_fmt(s['median_first_voice'])} | {share} | "
                 f"{_fmt(s['median_cuts'])} | {_fmt(s['median_wps'])} | {s['view_key'] or UNKNOWN} | "
                 f"{_fmt(s['fast_median'], 0)} (n={s['fast_n']}) | {_fmt(s['slow_median'], 0)} (n={s['slow_n']}) |")
    L.append("")
    for ch in channels:
        for line in notes.get(ch, []):
            L.append(f"- {ch.upper()}: {line}")
    L += ["", "## Từng video", "",
          "| Kênh | Id | Video | Dài s | first_voice_s | Lặng > 0,3 s | Chữ/giây 3 s | Nguồn mốc chữ | tts_first_s "
          "| Đổi cảnh/10 s (chưa tin được) | views_24h | views_7d | views_life | Lỗi |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['channel'].upper()} | {r['id']} | {r.get('video_id') or UNKNOWN} | {_fmt(r.get('duration_s'), 1)} | "
                 f"{_fmt(r.get('first_voice_s'))} | {_fmt(r.get('pauses_gt_0_3'))} | {_fmt(r.get('words_per_s_3s'))} | "
                 f"{r.get('words_src') or UNKNOWN} | {_fmt(r.get('tts_first_s'))} | {_fmt(r.get('cuts_per_10s'))} | "
                 f"{_fmt(r.get('views_24h'), 0)} | {_fmt(r.get('views_7d'), 0)} | {_fmt(r.get('views_life'), 0)} | "
                 f"{r.get('error') or ''} |")
    return "\n".join(L) + "\n"


# ---------------- đọc file + chạy ffmpeg ----------------
def ffmpeg_stderr(mp4: Path) -> tuple[int, str]:
    """(mã thoát, stderr) của một lượt ffmpeg: silencedetect trên tiếng + select/showinfo trên hình thu nhỏ."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-threads", "2", "-i", str(mp4),
                        "-af", f"silencedetect=noise={SILENCE_DB}dB:d={SILENCE_D}",
                        "-vf", f"scale=270:-2,select='gt(scene,{SCENE_TH})',showinfo", "-f", "null", "-"],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=600)
    return p.returncode, p.stderr


def ledger_map(root: Path, ch: str) -> dict[str, tuple[str, str | None]]:
    """mã -> (video_id, đường dẫn mp4 trong sổ nếu có)."""
    out = {}
    for d in (root / "output" / "cl_staging" / ch, root / "pipelines" / ch):
        led = SC.read_json(d / "uploaded.json")
        paths = {e.get("id"): e.get("path") for e in led if isinstance(e, dict)} if isinstance(led, list) else {}
        for rid, vid, _ in SC._ledger_entries(led):
            out[rid] = (vid, paths.get(rid))
    return out


def find_videos(root: Path, ch: str, ledger: dict) -> list[tuple[str, Path]]:
    """(mã, mp4) mới nhất trước (cùng mtime thì theo mã): <kênh>/out/*.mp4 + `path` của sổ còn file trên đĩa
    (đường dẫn tương đối tính từ --root)."""
    found = {p.stem: p for p in (root / "output" / "cl_staging" / ch / "out").glob("*.mp4")}
    for rid, (_, path) in ledger.items():
        if not path or rid in found:
            continue
        p = Path(path) if Path(path).is_absolute() else root / path
        if p.is_file():
            found[rid] = p
    return sorted(found.items(), key=lambda kv: (-kv[1].stat().st_mtime, kv[0]))


def manifest_index(root: Path, ch: str, ids: set[str]) -> dict[str, list[Path]]:
    """<id>.json trong output/cl_staging/<kênh>/ và thư mục con, thứ tự cố định (đường dẫn sắp xếp)."""
    idx: dict[str, list[Path]] = {}
    for dirpath, dirs, files in os.walk(root / "output" / "cl_staging" / ch):
        dirs.sort()
        for f in sorted(files):
            if f.endswith(".json") and f[:-5] in ids:
                idx.setdefault(f[:-5], []).append(Path(dirpath) / f)
    return idx


def word_timing(mp4: Path, rid: str, idx: dict[str, list[Path]]) -> tuple[float | None, str | None, float | None]:
    """(chữ/giây 3 s đầu, nguồn, giây bắt đầu câu đầu trong manifest)."""
    cands = [mp4.with_name(f"{rid}.json")] + [p for p in idx.get(rid, []) if p != mp4.with_name(f"{rid}.json")]
    for p in cands:
        d = SC.read_json(p)
        segs = d.get("segments") if isinstance(d, dict) else None
        if isinstance(segs, list) and segs:
            wps, src = words_per_s(segs)
            if wps is not None:
                starts = [float(s["start"]) for s in segs if isinstance(s, dict) and s.get("start") is not None]
                return wps, src, (min(starts) if starts else None)
    srt = mp4.with_suffix(".srt")
    if srt.is_file():
        segs = parse_srt(srt.read_text(encoding="utf-8", errors="replace"))
        wps, src = words_per_s(segs)
        if wps is not None:
            return wps, f"srt-{src}", min(s["start"] for s in segs)
    return None, None, None


def view_sources(root: Path, ch: str, day: date) -> tuple[dict, dict, list[str]]:
    """(views_7d theo video_id, views_life theo video_id, ghi chú nguồn)."""
    notes = ["views_24h: UNKNOWN (không có nguồn số 24 giờ cục bộ)."]
    hf = SC.read_json(root / "chunks_cache" / "brief" / f"metrics_{ch}.json")
    v7 = {k: v.get("views") for k, v in hf.items() if isinstance(v, dict)} if isinstance(hf, dict) else {}
    if not hf:
        notes.append(f"views_7d: UNKNOWN (không có chunks_cache/brief/metrics_{ch}.json).")
    life = {}
    found = SC.find_export(root, ch, day)
    if found:
        for v in SC.read_csv(found[1] / "videos.csv") or []:
            life[v.get("id")] = SC.num(v.get("lifetime_views"))
        notes.append(f"views_life: bản xuất Studio {found[0]}.")
    else:
        notes.append("views_life: UNKNOWN (chưa có bản xuất Studio).")
    return v7, life, notes


def collect(root: Path, ch: str, day: date, limit: int | None) -> tuple[list[dict], list[str]]:
    ledger = ledger_map(root, ch)
    vids = find_videos(root, ch, ledger)
    v7, life, notes = view_sources(root, ch, day)
    rows, skipped = [], 0
    idx = manifest_index(root, ch, {rid for rid, _ in vids})
    for rid, mp4 in vids:
        if limit is not None and len(rows) >= limit:
            break
        code, err = ffmpeg_stderr(mp4)
        size = parse_size(err)
        if size and size[0] >= size[1]:
            skipped += 1                   # không phải khung dọc: không phải Short
            continue
        m = measure_from_stderr(err, code)
        wps, src, tts0 = word_timing(mp4, rid, idx)
        vid = ledger.get(rid, (None, None))[0]
        rows.append({"channel": ch, "id": rid, "video_id": vid, **m, "words_per_s_3s": wps, "words_src": src,
                     "tts_first_s": tts0, "views_24h": None,
                     "views_7d": _num(v7.get(vid)) if vid else None, "views_life": _num(life.get(vid)) if vid else None,
                     "path": str(mp4)})
    errs = sum(1 for r in rows if r.get("error"))
    notes.insert(0, f"{len(vids)} mp4 tìm thấy, đo {len(rows)}" + (f", bỏ {skipped} không phải khung dọc" if skipped else "")
                 + (f", {errs} dòng lỗi / không đo được tiếng (cột Lỗi)" if errs else "")
                 + f", {sum(1 for r in rows if r['video_id'])} có video_id trong sổ đăng.")
    return rows, notes


def write_outputs(rows: list[dict], md: str, out_md: Path) -> Path:
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(md, encoding="utf-8")
    with out_md.with_suffix(".csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows({k: (UNKNOWN if r.get(k) is None and k in VIEW_KEYS else r.get(k)) for k in FIELDS} for r in rows)
    return out_md


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--channels", default=",".join(CHANNELS), help="danh sách kênh, cách nhau dấu phẩy")
    ap.add_argument("--limit", type=int, default=None, help="tối đa N video mới nhất mỗi kênh")
    ap.add_argument("--out", default=None, help="file .md (kèm .csv cùng tên); mặc định output/cl_staging/ops/short_opening/<ngày>.md")
    ap.add_argument("--date", default=date.today().isoformat(), help="YYYY-MM-DD; lấy bản xuất Studio mới nhất <= ngày này")
    ap.add_argument("--root", default=str(ROOT), help="gốc repo chứa output/ và chunks_cache/")
    a = ap.parse_args(argv)
    root, day = Path(a.root), date.fromisoformat(a.date)
    channels = [c.strip().lower() for c in a.channels.split(",") if c.strip()]
    rows, notes = [], {}
    for ch in channels:
        r, n = collect(root, ch, day, a.limit)
        rows += r
        notes[ch] = n
    out = Path(a.out) if a.out else root / "output" / "cl_staging" / "ops" / "short_opening" / f"{day}.md"
    print(write_outputs(rows, render(rows, channels, day, notes), out))
    return 0


if __name__ == "__main__":
    sys.exit(main())

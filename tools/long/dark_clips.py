"""Cổng clip tối trước render cho Long (học từ creator_v2 #685: b-roll Pexels nền đen, YAVG < 20, lọt tới bản final).

Mỗi clip video trong `media` của plan (ảnh/clip AI local, phim tư liệu pdvideo đã cache, Pexels/Pixabay đã đóng băng
`stock_path`) được đo độ sáng trung bình 3 khung (15/50/85%) bằng ffmpeg `signalstats` (YAVG, ép về 8-bit yuv420p trước khi đo nên thang 0–255 cả với clip 10-bit; video
dải hẹp thì đen tuyệt đối = 16). Clip chưa có trên đĩa -> "chưa tải" (không chặn); ffmpeg không đo được -> bỏ qua.

    YAVG < DARK_YAVG (20)            -> CLIP_TOI (chặn)
    tập đêm (Đêm nghe BUD)           -> ngưỡng DARK_YAVG_NIGHT (17 = chỉ chặn clip gần đen tuyệt đối)
    plan `"dark_ok": [{"line": 12, "why": "..."}, {"id": "<id/tên file>", "why": "..."}]` -> miễn (phải có lý do)

Tập đêm: plan có `"kind": "night"` (cùng tên với `long_script_lint --kind night`), hoặc `format` night/dem_nghe, hoặc
tiêu đề có "Đêm nghe".

Đo được cache theo (đường dẫn, kích thước, mtime) ở `chunks_cache/dark_clips.json` -> chạy lại gần như không tốn.
`media_plan.py check` gọi cổng này (render_long.sh chạy check trước render); `hf_batch_render` in cảnh báo cho clip
Pexels mới đóng băng lúc render.
"""
from __future__ import annotations

import json
import re
import subprocess
import unicodedata
from pathlib import Path
from typing import Callable

DARK_YAVG = 20.0          # #685: dưới 20/255 là gần đen (một vệt sáng nhỏ trên nền đen)
DARK_YAVG_NIGHT = 17.0    # tập đêm: cảnh tối là chủ ý; chỉ chặn clip gần đen tuyệt đối (đen dải hẹp = 16)
SAMPLE_POS = (0.15, 0.50, 0.85)
VIDEO_EXT = (".mp4", ".mov", ".webm", ".m4v")
NIGHT_FORMATS = {"night", "dem_nghe", "dem-nghe"}

MEASURE: Callable[[Path], float | None] | None = None   # test thay hàm đo

_YAVG_RE = re.compile(r"lavfi\.signalstats\.YAVG=([0-9.]+)")


def is_night(row: dict) -> bool:
    if str(row.get("kind") or "").lower() == "night" or str(row.get("format") or "").lower() in NIGHT_FORMATS:
        return True
    return "đêm nghe" in unicodedata.normalize("NFC", str(row.get("title") or "")).lower()   # tiêu đề NFD (macOS)


def threshold(row: dict) -> float:
    return DARK_YAVG_NIGHT if is_night(row) else DARK_YAVG


def _duration(path: Path) -> float | None:
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                             capture_output=True, text=True, timeout=60, check=False).stdout.strip()
        return float(out)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def frame_yavg(path: Path, t: float) -> float | None:
    try:
        proc = subprocess.run(["ffmpeg", "-hide_banner", "-v", "info", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1",
                               "-vf", "format=yuv420p,signalstats,metadata=print:key=lavfi.signalstats.YAVG", "-f", "null", "-"],
                              capture_output=True, text=True, timeout=120, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    m = _YAVG_RE.search(proc.stderr)
    return float(m.group(1)) if m else None


def measure_luma(path: Path) -> float | None:
    """YAVG trung bình 3 khung 15/50/85%; không đo được (thiếu ffmpeg, file hỏng) -> None."""
    if MEASURE is not None:
        return MEASURE(Path(path))
    dur = _duration(path)
    if not dur or dur <= 0:
        return None
    vals = [v for v in (frame_yavg(path, dur * p) for p in SAMPLE_POS) if v is not None]
    return round(sum(vals) / len(vals), 2) if vals else None


def _key(path: Path) -> str | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return f"{path.resolve()}|{st.st_size}|{st.st_mtime_ns}"


def _load(cache_file: Path | None) -> dict:
    if cache_file is None or not cache_file.is_file():
        return {}
    try:
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def clip_luma(path: Path, cache: dict) -> float | None:
    """Đo có cache (dict dùng chung trong một lượt; `check` ghi lại file). Không đo được thì không ghi cache."""
    k = _key(path)
    if k is None:
        return None
    if k in cache:
        return cache[k]
    v = measure_luma(path)
    if v is not None:
        cache[k] = v
    return v


def is_video_shot(x: dict) -> bool:
    kind = x.get("kind")
    if kind == "pdvideo":
        return True
    if x.get("provider") == "pexels":
        return kind == "video"
    if kind == "video":
        return True
    p = str(x.get("path") or x.get("src") or x.get("file") or "")
    return p.lower().endswith(VIDEO_EXT)


def shot_id(x: dict) -> str:
    """Id hiển thị/miễn trừ: id stock (Pexels/Pixabay), ref pdvideo, hoặc tên file local."""
    src = x.get("stock_source") or {}
    if isinstance(src, dict) and src.get("id"):
        return str(src["id"])
    if x.get("ref"):
        return str(x["ref"])
    p = str(x.get("path") or x.get("stock_path") or x.get("file") or "")
    return Path(p).name if p else str(x.get("query") or "")


def _num(v) -> bool:
    s = str(v)
    return s.isascii() and s.isdigit()


def dark_ok(row: dict) -> tuple[set[str], list[str]]:
    """(khoá miễn: "line:<n>" hoặc "id:<id>", lỗi khai báo). Mỗi mục phải có lý do (`why`/`reason`).
    Khai báo sai kiểu (vd `"dark_ok": true`) là LỖI chặn, không bao giờ làm cổng bỏ qua (fail-closed)."""
    keys, bad = set(), []
    raw = row.get("dark_ok")
    if raw is None:
        return keys, bad
    if not isinstance(raw, list):
        return keys, [f"dark_ok phải là danh sách [{{\"line\": N, \"why\": \"...\"}}] (nhận {type(raw).__name__})"]
    for e in raw:
        if not isinstance(e, dict):
            bad.append(f"dark_ok {e!r} thiếu lý do -> ghi {{\"line\": N, \"why\": \"...\"}} hoặc {{\"id\": \"...\", \"why\": \"...\"}}")
            continue
        why = str(e.get("why") or e.get("reason") or "").strip()
        ref = f"line:{int(e['line'])}" if _num(e.get("line", "")) else (f"id:{e['id']}" if e.get("id") else None)
        if not ref:
            bad.append(f"dark_ok {e!r} thiếu `line` hoặc `id`")
        elif not why:
            bad.append(f"dark_ok {ref} thiếu lý do (`why`)")
        else:
            keys.add(ref)
    return keys, bad


def scan(row: dict, resolve: Callable[[dict], Path | None], cache: dict) -> dict:
    """{"errors": [...], "missing": [(line, id)], "unmeasured": [(line, id)], "measured": n, "threshold": t}."""
    thr = threshold(row)
    ok, errors = dark_ok(row)
    missing, unmeasured, n = [], [], 0
    media = row.get("media") if isinstance(row.get("media"), dict) else {}
    for k in sorted((k for k in media if _num(k)), key=int):
        spec = media[k]
        if not isinstance(spec, dict):
            continue
        for x in [spec, *[c for c in spec.get("cuts") or [] if isinstance(c, dict)]]:
            if not is_video_shot(x):
                continue
            sid = shot_id(x)
            f = resolve(x)
            if f is None:
                missing.append((int(k), sid))
                continue
            y = clip_luma(f, cache)
            if y is None:
                unmeasured.append((int(k), f.name))
                continue
            n += 1
            if y < thr and f"line:{int(k)}" not in ok and f"id:{sid}" not in ok and f"id:{f.name}" not in ok:
                errors.append(f"CLIP_TOI: câu {k} ({sid or f.name}) YAVG {y:.1f} < {thr:g} -> thay clip, hoặc "
                              f"ghi \"dark_ok\": [{{\"line\": {k}, \"why\": \"...\"}}] nếu cố ý")
    return {"errors": errors, "missing": missing, "unmeasured": unmeasured, "measured": n, "threshold": thr}


def check(row: dict, resolve: Callable[[dict], Path | None], cache_file: Path | None) -> tuple[list[str], list[str]]:
    """(lỗi chặn, dòng ghi chú). Ghi lại cache khi có số đo mới."""
    cache = _load(cache_file)
    before = dict(cache)
    rep = scan(row, resolve, cache)
    if cache_file is not None and cache != before:
        try:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")
        except OSError:
            pass
    notes = []
    if rep["measured"] or rep["missing"] or rep["unmeasured"]:
        notes.append(f"clip tối: đo {rep['measured']} clip, ngưỡng YAVG {rep['threshold']:g}"
                     + (" (tập đêm)" if is_night(row) else ""))
    if rep["missing"]:
        ex = ", ".join(f"câu {n}" for n, _ in rep["missing"][:8])
        notes.append(f"clip tối: {len(rep['missing'])} clip chưa tải (đo lúc render/QA sau): {ex}")
    if rep["unmeasured"]:
        ex = ", ".join(f"câu {n} ({nm})" for n, nm in rep["unmeasured"][:5])
        notes.append(f"clip tối: {len(rep['unmeasured'])} clip không đo được (ffmpeg): {ex}")
    return rep["errors"], notes

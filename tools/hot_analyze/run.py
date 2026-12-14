"""Điều phối một lượt đêm: nghỉ? -> chọn -> (mỗi video) tải -> đo -> ghi JSON -> gộp -> summary + status + sổ.

Đầu ra (chỉ JSON/MD, không media): <out>/<ngày>/videos/<id>.json, summary.json, summary.md, status.json (+ plan.json khi
--dry-run). Media/thumbnail/phụ đề nằm ở thư mục làm việc riêng (--work, mặc định ~/.cache/hot_analyze/work), xoá sau 48 h.
"""
from __future__ import annotations

import json
import time
from datetime import date, datetime, timezone
from pathlib import Path

from . import SCHEMA_VERSION, TOOL_VERSION
from . import audio as A
from . import compare as C
from . import edit as E
from . import report as R
from . import script as S
from . import select as SEL
from . import seo as SEO
from . import thumb as T
from .common import LONG_WINDOW_S, VN_TZ, QuoteBudget, area_failed, tool_versions
from .fetch import BotBlocked, Fetcher, cleanup_media, extract_wav, sanitize

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WORK = Path.home() / ".cache" / "hot_analyze" / "work"
DEFAULT_MAX = 12
DEFAULT_MAX_MEDIA = 8
DEFAULT_DEADLINE_MIN = 140      # không bắt đầu video mới sau ~2 h 20 (cửa sổ đêm 2,5 h)


def _write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=False), encoding="utf-8")
    tmp.replace(path)


def window_for(fmt: str, duration: float | None) -> float | None:
    """Độ dài đoạn phân tích; không biết độ dài -> None (không đoán 300 s)."""
    if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration <= 0:
        return None
    d = float(duration)
    return min(d, LONG_WINDOW_S) if fmt == "long" else d


def transcript_for(paths: dict, wav: str | None) -> tuple[list[dict] | None, str | None, str | None]:
    """(segments, nguồn, lý do null). manual_subs > whisper > auto_subs."""
    notes = []
    if paths.get("subs") and paths.get("sub_kind") == "manual":
        segs, _ = S.parse_vtt(Path(paths["subs"]).read_text(encoding="utf-8", errors="replace"))
        if segs:
            return segs, "manual_subs", None
        notes.append("phụ đề người làm rỗng")
    if wav and S.whisper_available():
        try:
            segs = S.transcribe(wav)
            if segs:
                return segs, "whisper", None
            notes.append("whisper không nghe ra lời")
        except Exception as e:  # noqa: BLE001 — lỗi mô hình không được làm hỏng cả video
            notes.append(f"whisper lỗi: {sanitize(str(e))[:80]}")
    elif not S.whisper_available():
        notes.append("thiếu faster-whisper")
    if paths.get("subs") and paths.get("sub_kind") == "auto":
        segs, _ = S.parse_vtt(Path(paths["subs"]).read_text(encoding="utf-8", errors="replace"))
        if segs:
            return segs, "auto_subs", None
    if not wav:
        notes.append("không có tiếng (không tải media)")
    return None, None, "; ".join(notes) or "không có bản lời"


def analyze_local(info: dict, fmt: str, paths: dict, work: Path, now_ts: float | None = None) -> tuple[dict, dict]:
    """Chạy 5 mảng đo trên file cục bộ. Trả (analysis, timings). Mỗi mảng lỗi riêng -> null cả mảng + lý do."""
    window = window_for(fmt, info.get("duration"))
    if paths.get("media"):     # media ngắn hơn dự kiến (đoạn tải bị cắt) / thiếu độ dài -> lấy độ dài thật của file
        real = (E.probe(paths["media"]) or {}).get("duration")
        if real and (window is None or real < window - 0.5):
            window = min(real, LONG_WINDOW_S) if fmt == "long" else real
    budget = QuoteBudget()
    timings: dict = {}
    analysis: dict = {}

    def timed(name, fn, keys):
        t0 = time.monotonic()
        try:
            analysis[name] = fn()
        except Exception as e:  # noqa: BLE001 — một mảng hỏng không được kéo theo cả video
            analysis[name] = area_failed(name, keys, f"lỗi {type(e).__name__}: {sanitize(str(e))[:120]}")
        timings[f"{name}_s"] = round(time.monotonic() - t0, 2)

    wav = None
    if paths.get("media"):
        t0 = time.monotonic()
        wp = Path(work) / "audio16k.wav"
        wav = str(wp) if window and extract_wav(paths["media"], wp, window) else None
        timings["wav_s"] = round(time.monotonic() - t0, 2)
    timed("seo", lambda: SEO.analyze(info, now_ts), ["views"])
    small = Path(work) / "thumb_168x94.png"
    timed("thumb", lambda: T.analyze(paths.get("thumb"), budget, small_out=small), ["ocr_word_count"])
    t0 = time.monotonic()
    segs, src, why = transcript_for(paths, wav)
    timings["transcript_s"] = round(time.monotonic() - t0, 2)
    timed("script", lambda: S.analyze(segs, src, window, budget, null_reason=why), ["words"])
    timed("audio", lambda: A.analyze(paths.get("media"), wav, window, S.clip_window(segs, window) if segs else None),
          ["lufs_integrated"])
    timed("edit", lambda: E.analyze(paths.get("media"), window, budget, work=Path(work)), ["cuts"])
    analysis["window_s"] = round(window, 2) if window else None
    analysis["quote_chars_left"] = budget.left
    return analysis, timings


def _plan_media(chosen: list[dict], media_mode: str, max_media: int) -> set[str]:
    if media_mode == "never":
        return set()
    order = sorted(range(len(chosen)), key=lambda i: (chosen[i]["format"] != "short", i))
    ids = [chosen[i]["video_id"] for i in order]
    return set(ids if media_mode == "always" else ids[:max_media])


def real_today() -> date:
    """Ngày thật theo giờ VN (đồng hồ máy). Nghỉ sau khi bị chặn tính theo ngày này, KHÔNG theo --date."""
    return datetime.now(VN_TZ).date()


def run(day: date, intel_path: Path | None, out: Path, max_total: int = DEFAULT_MAX, channels=SEL.CHANNELS,
        dry_run: bool = False, media_mode: str = "auto", max_media: int = DEFAULT_MAX_MEDIA, work: Path | None = None,
        state_path: Path | None = None, repo_root: Path = ROOT, fetcher=None, deadline_min: float = DEFAULT_DEADLINE_MIN,
        ignore_cooldown: bool = False, ours_csv: Path | None = None, versions: dict | None = None,
        today: date | None = None) -> dict:
    """`day` = ngày intel/thư mục ra (--date, có thể lùi); `today` = ngày thật (mặc định đồng hồ VN, chỉ test mới truyền)."""
    today = today or real_today()
    t_start = time.monotonic()
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out = Path(out)
    day_dir = out / day.isoformat()
    state_path = Path(state_path) if state_path else out / "state.json"
    state = SEL.load_state(state_path)
    work = Path(work) if work else DEFAULT_WORK
    status: dict = {"schema_version": SCHEMA_VERSION, "tool_version": TOOL_VERSION, "date": day.isoformat(),
                    "started_utc": started, "analyzed": 0, "failed": 0, "ytdlp_requests": 0, "errors": [],
                    "skipped": [], "blocked": None, "deadline_hit": False}

    def finish(st: str, videos=(), comp=None, write_summary=True) -> dict:
        status["status"] = st
        status["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        status["elapsed_s"] = round(time.monotonic() - t_start, 1)
        if fetcher_obj is not None:
            status["ytdlp_requests"] = fetcher_obj.requests
        if st == "blocked_by_bot":
            state["last_blocked"] = max(day, today).isoformat()   # lùi --date không được rút ngắn thời gian nghỉ
        cu = SEL.cooldown_until(state)
        status["cooldown_until"] = cu.isoformat() if cu and cu >= today else None
        if not dry_run:
            state.setdefault("runs", []).append({"date": day.isoformat(), "status": st, "analyzed": status["analyzed"]})
            SEL.save_state(state_path, state, day)
        tv = versions if versions is not None else tool_versions()   # nhánh thoát sớm vẫn ghi đủ phiên bản (docs mục đầu ra)
        status["tool_versions"] = tv
        if dry_run:   # chạy thử không bao giờ ghi đè kết quả thật của ngày (status/summary); chỉ plan.json
            return status
        _write_json(day_dir / "status.json", status)
        if write_summary:
            comp = comp or {"channels": {}, "ours_vs_competitors": {}, "min_n": C.MIN_N}
            _write_json(day_dir / "summary.json", {"schema_version": SCHEMA_VERSION, "tool_version": TOOL_VERSION,
                                                   "date": day.isoformat(), "status": st, "tool_versions": tv,
                                                   "videos": [{"video_id": v["video_id"], "kenh": v["kenh"],
                                                               "format": v["format"], "r": v.get("r"),
                                                               "views": v.get("views"), "flat": C.flatten(v)}
                                                              for v in videos],
                                                   "compare": comp})
            (day_dir / "summary.md").write_text(R.render(day.isoformat(), status, list(videos), comp), encoding="utf-8")
        return status

    fetcher_obj = None
    day_dir.mkdir(parents=True, exist_ok=True)
    if not dry_run:   # luật 48 h giữ cả khi nghỉ / không đầu vào / bị chặn: dọn TRƯỚC mọi nhánh thoát sớm
        status["media_deleted_old"] = cleanup_media(work)
    if not ignore_cooldown and SEL.in_cooldown(state, today):
        status["note"] = f"bị chặn ngày {state.get('last_blocked')} -> nghỉ {SEL.COOLDOWN_NIGHTS} đêm, không gọi mạng"
        return finish("skipped_cooldown")
    try:
        intel = json.loads(Path(intel_path).read_text(encoding="utf-8")) if intel_path else None
    except (OSError, ValueError) as e:
        intel = None
        status["errors"].append(f"không đọc được intel JSON: {type(e).__name__}")
    if not isinstance(intel, dict):
        return finish("no_input")
    cands = SEL.load_candidates(intel, tuple(channels))
    skip = SEL.recently_analyzed(state, day)
    if dry_run:
        plan = {k: [{**c, "skip_recent": c["video_id"] in skip} for c in v] for k, v in cands.items()}
        _write_json(day_dir / "plan.json", {"schema_version": SCHEMA_VERSION, "tool_version": TOOL_VERSION,
                                            "date": day.isoformat(), "max_total": max_total, "candidates": plan})
        status["note"] = "dry-run: chỉ liệt kê ứng viên, không gọi mạng"
        status["candidates"] = {k: len(v) for k, v in cands.items()}
        return finish("ok" if any(cands.values()) else "no_input", write_summary=False)
    if not any(cands.values()):
        return finish("no_input")
    fetcher_obj = fetcher or Fetcher(work)
    if versions is None:
        versions = tool_versions(getattr(fetcher_obj, "cmd", None))
    deadline = t_start + deadline_min * 60
    try:
        chosen, skipped = SEL.select_videos(cands, fetcher_obj.probe, skip, max_total=max_total,
                                            stop=lambda: time.monotonic() > deadline)
    except BotBlocked as e:
        status["blocked"] = {"stage": e.stage, "line": e.line}
        return finish("blocked_by_bot")
    except Exception as e:  # noqa: BLE001 — thiếu yt-dlp, lỗi máy: ghi rõ, không đoán
        status["errors"].append(f"chọn video lỗi: {type(e).__name__}: {sanitize(str(e))[:150]}")
        return finish("error")
    status["skipped"] = skipped[:60]
    status["chosen"] = [{"video_id": c["video_id"], "kenh": c["kenh"], "format": c["format"]} for c in chosen]
    if not chosen:
        return finish("no_input")
    media_ids = _plan_media(chosen, media_mode, max_media)
    videos: list[dict] = []
    blocked = False
    for i, c in enumerate(chosen):
        if time.monotonic() > deadline:
            status["deadline_hit"] = True
            break
        if i > 0:
            fetcher_obj.pause_between_videos()
        vid = c["video_id"]
        t0 = time.monotonic()
        try:
            want_media = vid in media_ids
            paths = fetcher_obj.fetch(vid, c["info"], c["format"], want_media=want_media,
                                      allow_auto_sub=not (want_media and S.whisper_available()))
            analysis, timings = analyze_local(c["info"], c["format"], paths, Path(paths["dir"]))
        except BotBlocked as e:
            status["blocked"] = {"stage": e.stage, "line": e.line, "video_id": vid}
            blocked = True
            break
        except Exception as e:  # noqa: BLE001 — video này hỏng, chạy tiếp video sau
            status["failed"] += 1
            status["errors"].append({"video_id": vid, "error": f"{type(e).__name__}: {sanitize(str(e))[:150]}"})
            continue
        rec = {"schema_version": SCHEMA_VERSION, "tool_version": TOOL_VERSION, "tool_versions": versions,
               "video_id": vid, "url": f"https://youtu.be/{vid}", "kenh": c["kenh"], "format": c["format"],
               "r": c.get("r"), "views": c.get("views"), "age_h_intel": c.get("age_h"), "title": c.get("title"),
               "intel_sources": c.get("sources"), "date": day.isoformat(),
               "analyzed_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "fetch": {"media": bool(paths.get("media")), "thumb": bool(paths.get("thumb")),
                         "subs": paths.get("sub_kind"), "notes": paths.get("notes", [])},
               "timings": {**paths.get("timings", {}), **timings, "total_s": round(time.monotonic() - t0, 2)},
               "analysis": analysis}
        _write_json(day_dir / "videos" / f"{vid}.json", rec)
        videos.append(rec)
        state.setdefault("analyzed", {})[vid] = day.isoformat()
        status["analyzed"] += 1
    comp = C.build(videos, out, day, repo_root, ours_csv=ours_csv)
    if blocked:
        st = "blocked_by_bot"
    elif status["failed"] or status["deadline_hit"] or len(videos) < len(chosen):
        st = "partial"
    else:
        st = "ok"
    return finish(st, videos, comp)

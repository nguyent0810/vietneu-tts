"""Chọn video để phân tích từ intel daily JSON + sổ trạng thái (đã phân tích 14 ngày, nghỉ sau khi bị chặn).

Nguồn: `breakouts[]` (video_id, kenh, r, views) và `channels.<kenh>.candidates[].evidence[]` loại "V" (url youtu.be/<id>).
Mỗi kênh tối đa 2 Short (<= 180 s) + 1 Long, xếp theo r rồi views. Độ dài chỉ biết sau khi hỏi metadata (`probe`),
nên hàm chọn nhận `probe` làm tham số: thử lần lượt theo hạng, dừng khi đủ suất hoặc hết lượt hỏi của kênh.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

from .common import SHORT_MAX_S

CHANNELS = ("fs", "bud", "vsd", "cl", "mim", "ck")
RECENT_DAYS = 14
COOLDOWN_NIGHTS = 2          # bị chặn đêm D -> nghỉ D+1, D+2; D+3 chạy lại
_ID_RE = re.compile(r"(?:youtu\.be/|[?&]v=|/shorts/|/live/)([A-Za-z0-9_-]{11})")


def video_id_from_url(url: str | None) -> str | None:
    m = _ID_RE.search(url or "")
    return m[1] if m else None


def _num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("-inf")


def load_candidates(intel: dict, channels=CHANNELS) -> dict[str, list[dict]]:
    """{kênh: [ứng viên đã gộp trùng, xếp r giảm dần rồi views giảm dần]}. Mỗi ứng viên: video_id, kenh, r, views,
    age_h, title, sources (breakout/candidate)."""
    best: dict[tuple[str, str], dict] = {}

    def add(kenh, vid, r, views, age_h, title, src):
        if kenh not in channels or not vid:
            return
        key = (kenh, vid)
        cur = best.get(key)
        rec = {"video_id": vid, "kenh": kenh, "r": r, "views": views, "age_h": age_h, "title": title, "sources": [src]}
        if cur is None:
            best[key] = rec
            return
        if src not in cur["sources"]:
            cur["sources"].append(src)
        if _num(r) > _num(cur["r"]):
            cur.update(r=r, views=views if views is not None else cur["views"], age_h=age_h if age_h is not None else cur["age_h"])
        cur["title"] = cur["title"] or title

    for b in intel.get("breakouts") or []:
        add(b.get("kenh"), b.get("video_id") or video_id_from_url(b.get("url")), b.get("r"), b.get("views"),
            b.get("age_h"), b.get("title"), "breakout")
    for kenh, ch in (intel.get("channels") or {}).items():
        if not isinstance(ch, dict):
            continue
        for c in ch.get("candidates") or []:
            for ev in c.get("evidence") or []:
                if ev.get("kind") != "V":
                    continue
                add(kenh, video_id_from_url(ev.get("url")), ev.get("r"), ev.get("views"), ev.get("age_h"),
                    ev.get("title"), "candidate")
    out: dict[str, list[dict]] = {k: [] for k in channels}
    for rec in best.values():
        out[rec["kenh"]].append(rec)
    for k in out:
        out[k].sort(key=lambda c: (-_num(c["r"]), -_num(c["views"]), c["video_id"]))
    return out


# ---------------- sổ trạng thái ----------------
def load_state(path: Path) -> dict:
    try:
        st = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(st, dict):
            st.setdefault("analyzed", {})
            st.setdefault("runs", [])
            return st
    except (OSError, ValueError):
        pass
    return {"analyzed": {}, "runs": [], "last_blocked": None}


def save_state(path: Path, state: dict, today: date, keep_days: int = 60) -> None:
    cutoff = (today - timedelta(days=keep_days)).isoformat()
    state["analyzed"] = {k: v for k, v in state.get("analyzed", {}).items() if v >= cutoff}
    state["runs"] = state.get("runs", [])[-30:]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def recently_analyzed(state: dict, today: date, days: int = RECENT_DAYS) -> set[str]:
    cutoff = (today - timedelta(days=days)).isoformat()
    return {vid for vid, d in state.get("analyzed", {}).items() if d > cutoff}


def cooldown_until(state: dict) -> date | None:
    """Ngày cuối cùng còn phải nghỉ (bị chặn ngày D -> nghỉ hết D+COOLDOWN_NIGHTS). None nếu chưa từng bị chặn."""
    lb = state.get("last_blocked")
    if not lb:
        return None
    try:
        return date.fromisoformat(lb) + timedelta(days=COOLDOWN_NIGHTS)
    except ValueError:
        return None


def in_cooldown(state: dict, today: date) -> bool:
    """`today` phải là ngày THẬT (giờ VN), không phải --date: lùi --date không được lách nghỉ. Không chặn dưới."""
    until = cooldown_until(state)
    return until is not None and today <= until


def classify(info: dict | None) -> tuple[str | None, str | None]:
    """('short'|'long'|None, lý do bỏ). Bỏ: live/sắp chiếu, thiếu độ dài."""
    if not info:
        return None, "không lấy được metadata"
    if info.get("is_live") or info.get("live_status") in ("is_live", "is_upcoming", "post_live"):
        return None, f"live_status={info.get('live_status')}"
    dur = info.get("duration")
    if not isinstance(dur, (int, float)) or dur <= 0:
        return None, "metadata không có độ dài"
    return ("short" if dur <= SHORT_MAX_S else "long"), None


def select_videos(cands: dict[str, list[dict]], probe: Callable[[str], dict | None], skip_ids: set[str],
                  shorts_per_channel: int = 2, longs_per_channel: int = 1, max_total: int = 12,
                  max_probes_per_channel: int = 4, stop: Callable[[], bool] = lambda: False) -> tuple[list[dict], list[dict]]:
    """Trả (đã chọn, đã bỏ kèm lý do). `probe(id)` -> info dict (yt-dlp -J) hoặc None; có thể ném BotBlocked (để run
    dừng cả lượt). Thứ tự chọn xen kẽ kênh (vòng 1: video hạng cao nhất mỗi kênh, ...) để trần tổng chia đều."""
    chosen: list[dict] = []
    skipped: list[dict] = []
    need = {k: {"short": shorts_per_channel, "long": longs_per_channel} for k in cands}
    probes = {k: 0 for k in cands}
    seen_ids: set[str] = set()     # cùng video_id ở 2 kênh: chỉ hỏi/chọn 1 lần mỗi lượt
    queues = {k: [c for c in v] for k, v in cands.items()}
    for k, q in queues.items():
        keep = []
        for c in q:
            if c["video_id"] in skip_ids:
                skipped.append({**_brief(c), "reason": f"đã phân tích trong {RECENT_DAYS} ngày"})
            else:
                keep.append(c)
        queues[k] = keep
    progressed = True
    while progressed and len(chosen) < max_total and not stop():
        progressed = False
        for k in cands:
            if len(chosen) >= max_total or stop():
                break
            if need[k]["short"] + need[k]["long"] <= 0 or probes[k] >= max_probes_per_channel:
                continue
            q = queues[k]
            if not q:
                continue
            c = q.pop(0)
            if c["video_id"] in seen_ids:
                skipped.append({**_brief(c), "reason": "trùng video đã xét ở kênh khác trong lượt này"})
                progressed = True
                continue
            seen_ids.add(c["video_id"])
            probes[k] += 1
            progressed = True
            info = probe(c["video_id"])
            fmt, why = classify(info)
            if fmt is None:
                skipped.append({**_brief(c), "reason": why})
                continue
            if need[k][fmt] <= 0:
                skipped.append({**_brief(c), "reason": f"đủ suất {fmt} của kênh"})
                continue
            need[k][fmt] -= 1
            chosen.append({**c, "format": fmt, "duration_s": info.get("duration"), "info": info})
    for k, q in queues.items():
        for c in q:
            skipped.append({**_brief(c), "reason": "chưa tới lượt (đủ suất / hết lượt hỏi / chạm trần tổng)"})
    return chosen, skipped


def _brief(c: dict) -> dict:
    return {"video_id": c["video_id"], "kenh": c["kenh"], "r": c.get("r"), "views": c.get("views")}

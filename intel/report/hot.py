"""Đọc kết quả phân tích video hot của máy nhà (`tools/hot_analyze`, docs/ops/hot_analyze.md) cho bản tin sáng.

Máy nhà đẩy `<ngày>/summary.json` (+ status.json, summary.md, videos/*.json) vào hộp thư `$INTEL_HOME/inbox/hot/` bằng
rsync bị khoá `rrsync -wo` (đổi chỗ bằng `INTEL_HOT_INBOX`). Hộp thư là ĐẦU VÀO KHÔNG TIN CẬY: file thường (không symlink),
<= 2 MB, JSON thuần (NaN/Infinity bị từ chối), đúng `schema_version`, chỉ đọc các khoá đã biết, đúng kiểu, số hữu hạn;
khoá lạ bị bỏ qua; chuỗi chỉ giữ link youtu.be / youtube.com. Không bao giờ eval/exec gì từ file.

Chỉ `summary.json` được đọc; file thô (videos/*.json, summary.md) ở lại trên máy, `intel pr` không chép hộp thư lên repo.
Bảng số ở bản tin do code tính (trung vị từ `videos[].flat`) và chép (`compare.ours_vs_competitors`), không qua mô hình.
"""
from __future__ import annotations

import errno
import json
import math
import os
import re
import stat
from datetime import date, timedelta
from pathlib import Path
from statistics import median

SCHEMA_VERSIONS = frozenset({1})
MAX_BYTES = 2 * 1024 * 1024
MAX_AGE_DAYS = 3
MAX_VIDEOS = 200
MAX_ABS = 1e9                      # số đo thật (LUFS, chữ/phút, ký tự...) không bao giờ gần mức này
ENV_INBOX = "INTEL_HOT_INBOX"
USABLE = frozenset({"ok", "partial"})
STATUSES = frozenset({"ok", "partial", "blocked_by_bot", "no_input", "skipped_cooldown", "error"})
FORMATS = ("short", "long")
HOOKS = ("question", "number", "conflict_paradox", "direct_address", "story_scene")
_VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
_KENH = re.compile(r"[a-z0-9_]{1,16}")
_URL = re.compile(r"(?i)\b(?:https?://|www\.)[^\s)\]>\"']+")
_YT_HOSTS = frozenset({"youtu.be", "youtube.com", "www.youtube.com", "m.youtube.com"})

# (khoá phẳng trong summary.json, nhãn, định dạng) — bảng "Đối thủ hot làm gì"
TABLE = (
    ("first_voice_s_mix", "Vào tiếng (s)", "0.00"),
    ("wpm", "Chữ / phút", "0"),
    ("cuts_per_10s_0_15", "Cắt / 10 s (15 s đầu)", "0.0"),
    ("text_frame_share", "Khung có chữ trên hình (60 s đầu)", "%"),
    ("lufs", "Độ to (LUFS)", "0.0"),
    ("music_under_voice_db", "Nhạc dưới lời (dB)", "0.0"),
    ("title_chars", "Tiêu đề (ký tự)", "0"),
    ("thumb_ocr_words", "Chữ trên thumbnail", "0.0"),
)
FLAT_KEYS = frozenset([k for k, _, _ in TABLE] + [f"hook_{h}" for h in HOOKS])
# Nhãn hàng "mình vs đối thủ" mà tools/hot_analyze/compare.py (OURS_MAP) ghi: chỉ nhận đúng các nhãn này.
OURS_ROWS = {
    "Vào tiếng (s)": ("0.00", ""),
    "Chữ / giây 3 s đầu": ("0.0", ""),
    "Quãng lặng > 0,3 s / phút": ("0.0", ""),
    "Cắt / 10 s": ("0.0", "cột mình chưa tin được (crossfade)"),
}


class HotError(ValueError):
    """File hộp thư hỏng/sai dạng (thông điệp ngắn, không chép nội dung file)."""


def inbox_dir(home: Path, env: dict) -> Path:
    raw = (env.get(ENV_INBOX) or "").strip()
    return Path(raw).expanduser() if raw else home / "inbox" / "hot"


def strip_foreign_urls(text: str) -> str:
    """Bỏ mọi link không phải youtu.be / youtube.com (chuỗi từ hộp thư là dữ liệu không tin cậy)."""
    def keep(match: re.Match) -> str:
        url = match.group(0)
        host = re.sub(r"(?i)^https?://", "", url).split("/", 1)[0].split("?", 1)[0].lower()
        return url if host in _YT_HOSTS and "@" not in url else ""
    return _URL.sub(keep, text)


def _num(value) -> float | None:
    """Số hữu hạn, |x| <= MAX_ABS. Số nguyên JSON khổng lồ (10**400) không ném OverflowError mà thành None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        value = float(value)
    except OverflowError:
        return None
    return value if math.isfinite(value) and abs(value) <= MAX_ABS else None


def _count(value) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 10**6 else 0


def _reject_constant(name: str):
    raise HotError(f"số không hợp lệ ({name})")


def _read(path: Path) -> dict:
    """Mở bằng O_NOFOLLOW rồi fstat trên CHÍNH fd đó (không TOCTOU giữa kiểm và đọc); mọi OSError -> HotError."""
    try:
        if path.is_symlink():
            raise HotError("không phải file thường")
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    except HotError:
        raise
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise HotError("không phải file thường") from None
        raise HotError("không đọc được") from None
    try:
        with os.fdopen(fd, "rb") as handle:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise HotError("không phải file thường")
            if info.st_size > MAX_BYTES:
                raise HotError(f"quá lớn ({info.st_size} byte > {MAX_BYTES})")
            blob = handle.read(MAX_BYTES + 1)
    except OSError:
        raise HotError("không đọc được") from None
    if len(blob) > MAX_BYTES:
        raise HotError("quá lớn")
    try:
        data = json.loads(blob.decode("utf-8"), parse_constant=_reject_constant)
    except HotError:
        raise
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise HotError("JSON hỏng") from None
    if not isinstance(data, dict):
        raise HotError("JSON không phải object")
    return data


def parse(data: dict, day_name: str) -> dict:
    """Kiểm + rút gọn summary.json -> {"date", "status", "videos": [{video_id, kenh, format, flat}], "ours": {kênh: [hàng]}}."""
    version = data.get("schema_version")
    if type(version) is not int or version not in SCHEMA_VERSIONS:      # bool, 1.0, "1" đều bị từ chối
        raise HotError("schema_version không hỗ trợ")
    if data.get("date") != day_name:
        raise HotError("ngày trong file không khớp thư mục")
    status = data.get("status")
    if not isinstance(status, str) or status not in STATUSES:
        raise HotError("status lạ")
    videos, seen = [], set()
    raw_videos = data.get("videos")
    if raw_videos is None:
        raw_videos = []
    if not isinstance(raw_videos, list):                               # {}, "", 0, false: sai kiểu, không coi là rỗng
        raise HotError("videos không phải danh sách")
    for item in raw_videos[:MAX_VIDEOS]:
        if not isinstance(item, dict):
            continue
        vid, kenh, fmt, flat = item.get("video_id"), item.get("kenh"), item.get("format"), item.get("flat")
        if not (isinstance(vid, str) and _VIDEO_ID.fullmatch(vid) and isinstance(kenh, str) and _KENH.fullmatch(kenh)
                and fmt in FORMATS and isinstance(flat, dict)) or vid in seen:
            continue
        seen.add(vid)
        clean = {}
        for key in FLAT_KEYS:
            value = flat.get(key)
            if key.startswith("hook_"):
                clean[key] = value if isinstance(value, bool) else None
            else:
                clean[key] = _num(value)
        videos.append({"video_id": vid, "kenh": kenh, "format": fmt, "flat": clean})
    ours: dict[str, list[dict]] = {}
    compare = data.get("compare")
    table = compare.get("ours_vs_competitors") if isinstance(compare, dict) else None
    if isinstance(table, dict):
        for kenh, rows in table.items():
            if not (isinstance(kenh, str) and _KENH.fullmatch(kenh) and isinstance(rows, list)):
                continue
            kept = []
            for row in rows[:10]:
                if not isinstance(row, dict) or not isinstance(row.get("metric"), str):
                    continue
                label = strip_foreign_urls(row["metric"]).strip()
                if label not in OURS_ROWS:
                    continue
                kept.append({"metric": label, "ours": _num(row.get("ours_median")), "ours_n": _count(row.get("ours_n")),
                             "comp": _num(row.get("comp_median")), "comp_n": _count(row.get("comp_n"))})
            if kept:
                ours[kenh] = kept
    return {"date": day_name, "status": status, "videos": videos, "ours": ours}


def load(inbox: Path, day: date, max_age: int = MAX_AGE_DAYS) -> dict:
    """Kết quả mới nhất có ngày <= `day` và cách `day` tối đa `max_age` ngày.
    Trả {"ok": True, ...parse} hoặc {"ok": False, "reason": "..."} (không bao giờ ném lỗi vì file)."""
    for back in range(max_age + 1):
        name = (day - timedelta(days=back)).isoformat()
        folder = inbox / name
        path = folder / "summary.json"
        try:
            if folder.is_symlink():
                return {"ok": False, "reason": f"thư mục {name} là symlink, bỏ qua"}
            if not (folder.is_dir() and (path.exists() or path.is_symlink())):
                continue
        except OSError:
            continue
        try:
            result = parse(_read(path), name)
        except HotError as exc:
            return {"ok": False, "reason": f"file {name} hỏng ({exc})"}
        except Exception as exc:  # noqa: BLE001 — đầu vào không tin cậy: lỗi lạ cũng chỉ thành một dòng lý do
            return {"ok": False, "reason": f"file {name} hỏng ({type(exc).__name__})"}
        if result["status"] not in USABLE:
            return {"ok": False, "reason": f"{result['status']} (ngày {name})"}
        return {"ok": True, **result}
    return {"ok": False, "reason": f"không có kết quả trong {max_age} ngày tới {day.isoformat()}"}


# ---------------------------------------------------------------- bảng tất định

def fmt(value: float | None, style: str) -> str:
    if value is None or not math.isfinite(value) or abs(value) > MAX_ABS:
        return "—"
    if style == "%":
        text = f"{value * 100:.0f}%"
    elif style == "0":
        text = f"{value:.0f}"
    else:
        text = f"{value:.{len(style.split('.')[1])}f}"
    return text.replace(".", ",")


def channel_table(hot: dict, kenh: str) -> tuple[int, list[str]]:
    """(số video, các dòng bảng markdown) cho một kênh. Mọi số do code tính/chép."""
    vids = [v for v in hot["videos"] if v["kenh"] == kenh]
    by_fmt = {f: [v["flat"] for v in vids if v["format"] == f] for f in FORMATS}
    fmts = [f for f in FORMATS if by_fmt[f]]
    lines: list[str] = []
    if fmts:
        lines += ["| chỉ số | " + " | ".join(f"{f.capitalize()} (trung vị)" for f in fmts) + " |",
                  "|---|" + "---|" * len(fmts)]
        for key, label, style in TABLE:
            cells = []
            for f in fmts:
                values = [x[key] for x in by_fmt[f] if x.get(key) is not None]
                cells.append(f"{fmt(median(values), style)} (n={len(values)})" if values else "— (n=0)")
            lines.append(f"| {label} | " + " | ".join(cells) + " |")
        cells = []
        for f in fmts:
            measured = [x for x in by_fmt[f] if any(x.get(f"hook_{h}") is not None for h in HOOKS)]
            counts = [f"{h} {sum(1 for x in measured if x.get(f'hook_{h}'))}/{len(measured)}" for h in HOOKS
                      if any(x.get(f"hook_{h}") for x in measured)]
            cells.append(", ".join(counts) if counts else f"— (n={len(measured)})")
        lines.append("| Kiểu móc mở đầu (số video) | " + " | ".join(cells) + " |")
    rows = hot["ours"].get(kenh) or []
    if rows:
        if lines:
            lines.append("")
        lines += ["Mình vs đối thủ (Short; đối thủ gộp 14 ngày; chênh = mình − đối thủ):", "",
                  "| chỉ số | mình (trung vị, n) | đối thủ (trung vị, n) | chênh | ghi chú |", "|---|---|---|---|---|"]
        for row in rows:
            style, note = OURS_ROWS[row["metric"]]
            diff = row["ours"] - row["comp"] if row["ours"] is not None and row["comp"] is not None else None
            lines.append(f"| {row['metric']} | {fmt(row['ours'], style)} (n={row['ours_n']}) | "
                         f"{fmt(row['comp'], style)} (n={row['comp_n']}) | {fmt(diff, style)} | {note or '—'} |")
    return len(vids), lines

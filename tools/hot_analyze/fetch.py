"""Tải bằng yt-dlp, lịch sự và dừng ngay khi bị chặn.

Luật (docs/ops/hot_analyze.md):
- KHÔNG cookie, KHÔNG proxy (`--ignore-config --no-cookies --proxy ""`), retries nhỏ, ngủ giữa các yêu cầu.
- Gặp "Sign in to confirm you're not a bot", captcha, HTTP 429 / Too Many Requests / rate-limit ở BẤT KỲ bước nào
  (metadata, phụ đề, thumbnail, media) -> ném BotBlocked; run dừng cả lượt, ghi blocked_by_bot, không thử cách khác.
- "Sign in to confirm your age" (giới hạn tuổi) KHÔNG phải chặn bot: chỉ bỏ video đó.
- Thứ tự: metadata (lúc chọn) -> phụ đề (chỉ khi cần) + thumbnail -> media (chỉ khi còn ngân sách media).
- Media vào thư mục tạm; `cleanup_media` xoá media cũ hơn 48 giờ.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import sys
import time
from pathlib import Path

from .common import LONG_WINDOW_S, optional_import, run_cmd, sanitize  # noqa: F401 — sanitize dùng lại ở run.py

FORMAT_720 = "bv*[height<=720][ext=mp4]+ba[ext=m4a]/b[height<=720][ext=mp4]/bv*[height<=720]+ba/b[height<=720]/b"

_BOT_PATTERNS = [
    r"confirm you(?:'|’)?re not a bot", r"not a bot", r"captcha", r"unusual traffic",
    r"HTTP Error 429", r"\b429\b.*Too Many Requests", r"Too Many Requests", r"rate[- ]limit",
    r"Sign in to confirm(?! your age)",
]
_AGE_PATTERNS = [r"Sign in to confirm your age", r"age[- ]restricted", r"inappropriate for some users"]
_UNAVAILABLE = [r"Video unavailable", r"Private video", r"This video has been removed", r"members-only",
                r"Join this channel"]


class BotBlocked(RuntimeError):
    def __init__(self, stage: str, line: str):
        super().__init__(f"{stage}: {line}")
        self.stage = stage
        self.line = line


class VideoSkipped(RuntimeError):
    pass


def detect_block(text: str) -> str | None:
    """Dòng đầu tiên cho thấy bị chặn bot / rate-limit, hoặc None. Giới hạn tuổi không tính."""
    for ln in (text or "").splitlines():
        if any(re.search(p, ln, re.I) for p in _AGE_PATTERNS):
            continue
        if any(re.search(p, ln, re.I) for p in _BOT_PATTERNS):
            return sanitize(ln)
    return None


def detect_skip(text: str) -> str | None:
    for ln in (text or "").splitlines():
        if any(re.search(p, ln, re.I) for p in _AGE_PATTERNS + _UNAVAILABLE):
            return sanitize(ln)
    return None


def ytdlp_cmd() -> list[str] | None:
    env = os.environ.get("HOT_ANALYZE_YTDLP")
    if env:
        return shlex.split(env)
    if optional_import("yt_dlp") is not None:
        return [sys.executable, "-m", "yt_dlp"]
    from shutil import which
    if which("yt-dlp"):
        return ["yt-dlp"]
    return None


BASE_OPTS = ["--ignore-config", "--no-cookies", "--no-cookies-from-browser", "--proxy", "", "--no-playlist",
             "--retries", "1", "--extractor-retries", "1", "--fragment-retries", "1", "--socket-timeout", "20",
             "--sleep-requests", "1.5", "--no-progress", "--no-color"]


def choose_sub(info: dict, allow_auto: bool) -> tuple[str, str] | None:
    """(mã ngôn ngữ, 'manual'|'auto') hoặc None. Ưu tiên phụ đề người làm tiếng Việt; phụ đề tự động chỉ nhận bản gốc
    tiếng Việt ('vi-orig', hoặc 'vi' khi ngôn ngữ video là vi) — bản dịch máy từ tiếng khác bị loại."""
    manual = [k for k in (info.get("subtitles") or {}) if k.lower().startswith("vi")]
    if manual:
        return sorted(manual, key=lambda k: (k != "vi", k))[0], "manual"
    if not allow_auto:
        return None
    auto = info.get("automatic_captions") or {}
    if "vi-orig" in auto:
        return "vi-orig", "auto"
    lang = (info.get("language") or "").lower()
    if "vi" in auto and lang.startswith("vi"):
        return "vi", "auto"
    return None


class Fetcher:
    """Một phiên tải cho cả lượt chạy. `sleep_range` = ngủ ngẫu nhiên giữa các video (giây)."""

    def __init__(self, work_dir: Path, sleep_range=(20.0, 60.0), probe_sleep=(4.0, 9.0), rng=None, cmd=None):
        import random
        self.work = Path(work_dir)
        self.cmd = cmd if cmd is not None else ytdlp_cmd()
        self.sleep_range = sleep_range
        self.probe_sleep = probe_sleep
        self.rng = rng or random.Random()
        self.requests = 0
        self._probed = False

    # -- nội bộ --
    def _run(self, stage: str, args: list[str], timeout: float) -> tuple[int, str, str]:
        if not self.cmd:
            raise RuntimeError("không có yt-dlp (cài vào venv hoặc đặt HOT_ANALYZE_YTDLP)")
        self.requests += 1
        rc, so, se = run_cmd(self.cmd + BASE_OPTS + args, timeout=timeout)
        if rc in (126, 127):   # HOT_ANALYZE_YTDLP sai / không chạy được -> lỗi cấu hình, không phải 'không có đầu vào'
            raise RuntimeError(f"yt-dlp không chạy được (rc={rc}): {sanitize(se)}")
        blocked = detect_block(se) or (detect_block(so) if rc != 0 else None)
        if blocked:
            raise BotBlocked(stage, blocked)
        return rc, so, se

    def _nap(self, rng_pair):
        lo, hi = rng_pair
        if hi > 0:
            time.sleep(self.rng.uniform(lo, hi))

    # -- công khai --
    def pause_between_videos(self):
        self._nap(self.sleep_range)

    def probe(self, video_id: str) -> dict | None:
        """Metadata (`--skip-download -J`). Video không xem được -> None. Bị chặn -> BotBlocked."""
        if self._probed:
            self._nap(self.probe_sleep)
        self._probed = True
        rc, so, se = self._run("metadata", ["--skip-download", "-J", f"https://www.youtube.com/watch?v={video_id}"], 120)
        if rc != 0 or not so.strip():
            return None
        try:
            info = json.loads(so)
        except ValueError:
            return None
        return info if isinstance(info, dict) else None

    def fetch(self, video_id: str, info: dict, fmt: str, want_media: bool, allow_auto_sub: bool) -> dict:
        """Ghi info.json, thumbnail, phụ đề (nếu có/ cần), media (nếu want_media) vào work/<id>/. Trả đường dẫn + ghi chú."""
        d = self.work / video_id
        d.mkdir(parents=True, exist_ok=True)
        for old in list(d.glob("src*")) + list(d.glob("media*")):   # file lượt trước (< 48 h) không được nhặt nhầm
            if old.is_file():
                old.unlink()
        info_path = d / "info.json"
        info_path.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        res: dict = {"dir": str(d), "info": str(info_path), "thumb": None, "subs": None, "sub_kind": None,
                     "media": None, "notes": [], "timings": {}}
        sub = choose_sub(info, allow_auto_sub)
        t0 = time.monotonic()
        args = ["--load-info-json", str(info_path), "--skip-download", "--write-thumbnail", "--convert-thumbnails", "jpg",
                "-o", str(d / "src.%(ext)s")]
        if sub:
            lang, kind = sub
            args += ["--write-subs" if kind == "manual" else "--write-auto-subs", "--sub-langs", lang, "--sub-format", "vtt"]
        rc, so, se = self._run("thumbnail+phụ đề", args, 180)
        res["timings"]["meta_assets_s"] = round(time.monotonic() - t0, 2)
        thumbs = sorted(d.glob("src*.jpg")) + sorted(d.glob("src*.webp")) + sorted(d.glob("src*.png"))
        res["thumb"] = str(thumbs[0]) if thumbs else None
        if not thumbs:
            res["notes"].append("không tải được thumbnail")
        if sub:
            vtts = sorted(d.glob("src*.vtt"))
            if vtts:
                res["subs"], res["sub_kind"] = str(vtts[0]), sub[1]
            else:
                res["notes"].append(f"phụ đề {sub[0]} có trong metadata nhưng không tải được")
        if not want_media:
            res["notes"].append("không tải media (hết ngân sách media hoặc --media never)")
            return res
        t0 = time.monotonic()
        args = ["--load-info-json", str(info_path), "-f", FORMAT_720, "--merge-output-format", "mp4",
                "-o", str(d / "media.%(ext)s")]
        if fmt == "long":
            args += ["--download-sections", f"*0-{int(LONG_WINDOW_S)}"]
        rc, so, se = self._run("media", args, 900)
        res["timings"]["media_s"] = round(time.monotonic() - t0, 2)
        final = [d / f"media{ext}" for ext in (".mp4", ".mkv", ".webm")]
        final = [p for p in final if p.exists() and p.stat().st_size > 0]
        if rc == 0 and final:       # chỉ nhận file đích đã ghép; media.f136.mp4 (luồng trung gian) hay rc != 0 -> lỗi
            res["media"] = str(final[0])
        else:
            why = detect_skip(se) or sanitize((se.strip().splitlines() or ["?"])[-1])
            res["notes"].append(f"tải media lỗi: {why}")
        return res


def extract_wav(media: str, out_wav: Path, window_s: float | None) -> bool:
    """Tách tiếng 16 kHz mono (cho whisper / đo năng lượng)."""
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-i", media]
    if window_s:
        cmd += ["-t", str(window_s)]
    cmd += ["-vn", "-ac", "1", "-ar", "16000", "-f", "wav", str(out_wav)]
    rc, _, _ = run_cmd(cmd, timeout=600)
    return rc == 0 and out_wav.exists() and out_wav.stat().st_size > 1000


def cleanup_media(root: Path, max_age_h: float = 48.0, now: float | None = None) -> int:
    """Xoá file trong thư mục tạm cũ hơn max_age_h giờ (media, thumbnail, phụ đề, info), rồi xoá thư mục rỗng."""
    root = Path(root)
    if not root.exists():
        return 0
    now = now if now is not None else time.time()
    n = 0
    for p in sorted(root.rglob("*"), key=lambda x: -len(x.parts)):
        try:
            if p.is_file() and now - p.stat().st_mtime > max_age_h * 3600:
                p.unlink()
                n += 1
            elif p.is_dir() and not any(p.iterdir()):
                p.rmdir()
        except OSError:
            pass
    return n

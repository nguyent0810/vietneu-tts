"""Dùng chung: khung kết quả đo (giá trị + method + lý do null), gọi lệnh ngoài an toàn, giờ VN, ngân sách trích dẫn."""
from __future__ import annotations

import importlib
import platform
import re
import shutil
import statistics
import subprocess
from datetime import datetime, timedelta, timezone

VN_TZ = timezone(timedelta(hours=7))
QUOTE_BUDGET_CHARS = 300          # tổng ký tự trích nguyên văn được lưu cho MỘT video (lời + chữ thumbnail + chữ trên hình)
LONG_WINDOW_S = 300.0             # Long chỉ phân tích 300 s đầu
SHORT_MAX_S = 180.0               # <= 180 s là Short


class Metrics:
    """Kết quả một mảng đo: values[k] (số/bool/chuỗi hoặc None), method[k] (cách đo), null_reasons[k] (vì sao None)."""

    def __init__(self, area: str):
        self.area = area
        self.values: dict = {}
        self.method: dict = {}
        self.null_reasons: dict = {}

    def set(self, key: str, value, method: str | None = None, reason: str | None = None):
        if isinstance(value, float):
            value = round(value, 4)
        self.values[key] = value
        if method:
            self.method[key] = method
        if value is None:
            self.null_reasons[key] = reason or "không đo được"
        else:
            self.null_reasons.pop(key, None)
        return value

    def null(self, key: str, reason: str, method: str | None = None):
        return self.set(key, None, method, reason)

    def null_many(self, keys, reason: str, method: str | None = None):
        for k in keys:
            self.null(k, reason, method)

    def to_dict(self) -> dict:
        return {"area": self.area, "values": self.values, "method": self.method, "null_reasons": self.null_reasons}


def area_failed(area: str, keys, reason: str) -> dict:
    m = Metrics(area)
    m.null_many(keys, reason)
    return m.to_dict()


def run_cmd(cmd: list[str], timeout: float = 600, input_bytes: bytes | None = None) -> tuple[int, str, str]:
    """(mã thoát, stdout, stderr). Thiếu chương trình -> 127; quá giờ -> 124. Không bao giờ ném lỗi."""
    if not cmd or (shutil.which(cmd[0]) is None and "/" not in cmd[0]):
        return 127, "", f"không tìm thấy {cmd[0] if cmd else '?'}"
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, input=input_bytes)
    except subprocess.TimeoutExpired:
        return 124, "", f"quá {timeout}s"
    except OSError as e:
        return 126, "", str(e)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def have(binary: str) -> bool:
    return shutil.which(binary) is not None


def optional_import(name: str):
    """Module hoặc None (phụ thuộc tuỳ chọn: cv2, pytesseract, faster_whisper, librosa)."""
    try:
        return importlib.import_module(name)
    except Exception:   # noqa: BLE001 — ImportError hoặc lỗi nạp thư viện nhị phân đều coi là thiếu
        return None


def vn_datetime(ts: float | int | None) -> datetime | None:
    if ts is None:
        return None
    try:
        return datetime.fromtimestamp(float(ts), tz=VN_TZ)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def ratio(a, b) -> float | None:
    if a is None or b in (None, 0):
        return None
    try:
        return float(a) / float(b)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def median(xs) -> float | None:
    xs = [float(x) for x in xs if isinstance(x, (int, float)) and not isinstance(x, bool)]
    return statistics.median(xs) if xs else None


def quartiles(xs) -> tuple[float, float] | None:
    xs = sorted(float(x) for x in xs if isinstance(x, (int, float)) and not isinstance(x, bool))
    if len(xs) < 3:
        return None
    q = statistics.quantiles(xs, n=4, method="inclusive")
    return q[0], q[2]


def redact_pii(line: str) -> str:
    """Thay URL, email, IPv4/IPv6 (cả dạng rút gọn ::) bằng <url>/<email>/<ip>. Không cắt độ dài."""
    line = str(line)
    line = re.sub(r"https?://\S+", "<url>", line)
    line = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "<email>", line)
    line = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", "<ip>", line)
    h = r"[0-9A-Fa-f]{1,4}"
    line = re.sub(rf"(?<![\w:])(?:{h}:){{7}}{h}(?![\w:])", "<ip>", line)                        # IPv6 đủ 8 nhóm
    line = re.sub(rf"(?<![\w:])(?:{h}(?::{h})*)?::(?:{h}(?::{h})*)?(?![\w:])", "<ip>", line)   # IPv6 rút gọn ::
    return line


def sanitize(line: str) -> str:
    """Bỏ URL, IPv4/IPv6 (cả dạng rút gọn ::), email, đường dẫn tuyệt đối khỏi thông điệp lỗi trước khi ghi ra JSON."""
    line = redact_pii(line)
    line = re.sub(r"(?:/Users|/home|/private|/tmp|/var|/root|[A-Za-z]:\\Users)[^\s'\"]*", "<path>", line)
    return line.strip()[:200]


class QuoteBudget:
    """Giới hạn tổng ký tự trích nguyên văn mỗi video (mặc định 300). take() cắt theo ranh giới chữ."""

    def __init__(self, total: int = QUOTE_BUDGET_CHARS):
        self.left = total

    def take(self, text: str | None, cap: int) -> str | None:
        text = re.sub(r"\s+", " ", redact_pii(text or "")).strip()   # trích dẫn đối thủ hay có email/URL liên hệ
        if not text:
            return None
        n = min(cap, self.left)
        if n <= 0:
            return None
        if len(text) > n:
            if n < 2:
                return None
            cut = text[: n - 1].rstrip()          # chừa 1 ký tự cho "…" -> luôn <= n
            sp = cut.rfind(" ")
            if sp > 0:
                cut = cut[:sp].rstrip()
            text = cut + "…"
        assert len(text) <= n
        self.left -= len(text)
        return text


def tool_versions(ytdlp_cmd: list[str] | None = None) -> dict:
    """Phiên bản công cụ (ghi vào mọi JSON). Thiếu -> None."""
    out: dict = {"python": platform.python_version()}
    for mod in ("numpy", "cv2", "pytesseract", "faster_whisper", "librosa", "PIL"):
        m = optional_import(mod)
        out[mod] = getattr(m, "__version__", "có") if m else None
    rc, so, se = run_cmd(["ffmpeg", "-hide_banner", "-version"], timeout=20)
    out["ffmpeg"] = so.splitlines()[0][:80] if rc == 0 and so else None
    rc, so, se = run_cmd(["tesseract", "--version"], timeout=20)
    first = (so or se).splitlines()[0] if (so or se) else ""
    out["tesseract"] = first[:60] if rc == 0 and first else None
    if ytdlp_cmd:
        rc, so, _ = run_cmd(ytdlp_cmd + ["--version"], timeout=60)
        out["yt_dlp"] = so.strip()[:40] if rc == 0 else None
    return out

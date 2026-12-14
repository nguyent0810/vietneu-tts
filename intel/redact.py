"""Che bí mật trước khi ghi ra đĩa, DB hoặc in. Dựa trên `hf_evidence.scrub` (hf_evidence.py:34-41), chép lại để `intel/`
không kéo theo phụ thuộc của pipeline video.

Khác bản gốc một điểm: tên tham số phải bắt đầu ở biên trái (không đứng sau chữ/số). Bản gốc khớp cả đuôi `Token=` của
`pageToken=` (tham số phân trang Data API), mà `intel/http.py` dùng URL đã che làm khoá `http_cache` nên mọi trang 2..N
sẽ đụng khoá nhau. Dấu gạch dưới KHÔNG tính là biên chặn, để `refresh_token=`, `client_key=` vẫn bị che như bản gốc."""
from __future__ import annotations

import re

_SECRET = re.compile(r"(?<![A-Za-z0-9])((?:api_key|apikey|wskey|key|token|access_token)=)[^&\s\"'#]+", re.I)
_BEARER = re.compile(r"(Bearer\s+)[A-Za-z0-9._~+/=-]+", re.I)


def scrub(text: object) -> str:
    """`key=…`, `token=…`, `Bearer …` -> `***`."""
    return _BEARER.sub(r"\1***", _SECRET.sub(r"\1***", str(text or "")))


# ---------------- soát nội dung sắp công khai (cổng tự merge PR intel, bản tin LLM) ----------------
# Chỉ trả TÊN luật trúng, không bao giờ trả đoạn khớp (báo lỗi không được làm lộ chính bí mật).
_SHAPES: tuple[tuple[str, re.Pattern], ...] = (
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{30,}")),
    ("google_api_key", re.compile(r"AIza[A-Za-z0-9_-]{30,}")),
    ("google_oauth", re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}|1//[A-Za-z0-9_-]{30,}|GOCSPX-[A-Za-z0-9_-]{10,}")),
    ("cloudflare_token", re.compile(r"(?i)\b(?:cf|cloudflare)[_-]?(?:ai[_-]?)?(?:api[_-]?)?token\b\s*[:=]\s*\S{20,}")),
    ("pem_block", re.compile(r"-----BEGIN [A-Z ]*-----")),
    ("email", re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")),
)
_IPV4 = re.compile(r"(?<![\w.])(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?![.\w])")
_VERSION_BEFORE = re.compile(r"(?i)(?:\bv|version\s*|phiên bản\s*|bản\s*)$")


def _ipv4_hit(text: str) -> bool:
    """Có địa chỉ IPv4 thật không. Bỏ qua: chuỗi kiểu số hiệu phiên bản (v1.2.3.4, "phiên bản 1.2.3.4"), số có dấu chấm
    hàng nghìn kiểu Việt Nam (1.234.567.890: mọi nhóm sau nhóm đầu đúng 3 chữ số), bộ số có nhóm > 255 hay số 0 đứng đầu."""
    for match in _IPV4.finditer(text):
        groups = match.groups()
        if any(int(g) > 255 or (len(g) > 1 and g.startswith("0")) for g in groups):
            continue
        if all(len(g) == 3 for g in groups[1:]):
            continue
        if _VERSION_BEFORE.search(text[max(0, match.start() - 12):match.start()]):
            continue
        return True
    return False


def findings(text: str, secrets: tuple[str, ...] = ()) -> list[str]:
    """Tên các luật bí mật trúng trong `text` (rỗng = sạch): hình dạng token GitHub/Google/Cloudflare, khối PEM, email,
    IPv4, chuỗi `key=`/`token=`/`Bearer` (như `scrub`), và giá trị thô của bí mật truyền vào (`secrets`, >= 8 ký tự)."""
    found = [name for name, pattern in _SHAPES if pattern.search(text)]
    if _ipv4_hit(text):
        found.append("ipv4")
    if scrub(text) != text:
        found.append("key_param")
    if any(value and len(value) >= 8 and value in text for value in secrets):
        found.append("env_secret")
    return found

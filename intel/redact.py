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

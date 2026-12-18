"""Tóm tắt kết quả `hyperframes check --json` cho check_layout.sh (một dòng đầu cho mỗi mục).

`<id> OK` | `<id> ERR n` + các dòng lỗi thụt 4 ô | `<id> RUNTIME_FAIL <lý do>`.
RUNTIME_FAIL = trình duyệt không mở/không nạp được trang: check KHÔNG đo bố cục nên findings rỗng. Trước 18/12 bản cũ
coi findings rỗng là OK -> cổng trước render mở toang dưới systemd (snap chromium chết vì NoNewPrivileges), lỗi chồng chữ
chỉ lộ ở `studio --strict` SAU khi đã render (3 đề 17/12). Chỉ dùng thư viện chuẩn: script gọi bằng python3 hệ thống.
"""
from __future__ import annotations

import json
import sys


def summarize(item_id: str, raw: str) -> list[str]:
    try:
        d = json.loads(raw[raw.find("{"):])
    except ValueError:
        return [f"{item_id} RUNTIME_FAIL check không in JSON: {raw.strip()[-160:]!r}"]
    rt = d.get("runtime") or {}
    dead = [f for f in rt.get("findings", []) if f.get("code") == "check_runtime_failure"]
    if dead:
        msg = " ".join(str(dead[0].get("message", "")).split())[:200]
        return [f"{item_id} RUNTIME_FAIL {msg}"]
    errs = [(k, f.get("time"), str(f.get("text", ""))[:25], str(f.get("selector", ""))[-45:])
            for k in ("layout", "contrast") for f in (d.get(k) or {}).get("findings", []) if f.get("severity") == "error"]
    if not errs:
        return [f"{item_id} OK"]
    return [f"{item_id} ERR {len(errs)}"] + [f"    {e}" for e in errs]


if __name__ == "__main__":
    with open(sys.argv[2], encoding="utf-8", errors="replace") as fh:
        print("\n".join(summarize(sys.argv[1], fh.read())))

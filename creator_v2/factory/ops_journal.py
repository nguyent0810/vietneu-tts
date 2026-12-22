"""Nhật ký thao tác (#978): ai đổi giờ, ẩn, sửa, đặt lại video nào, lúc nào, trước đó là gì.

Một dòng JSON mỗi thao tác, chỉ GHI THÊM, vào `output/ops/journal.jsonl` (ngoài git, nằm trong
`output/` nên theo bản sao lưu của output). Đổi chỗ bằng biến môi trường `OPS_JOURNAL_PATH`
(test dùng cái này). Người chạy lấy từ `OPS_ACTOR`, mặc định `lead`.

Mỗi dòng: at (UTC, ISO), action (reschedule, hide, edit, retitle, unschedule, reset...), argv,
actor, channel, slug, video_id, before, after. Ghi hỏng chỉ in cảnh báo ra stderr và trả False:
nhật ký không bao giờ làm hỏng thao tác chính.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATH = ROOT / "output" / "ops" / "journal.jsonl"


def journal_path() -> Path:
    env = os.environ.get("OPS_JOURNAL_PATH", "").strip()
    return Path(env) if env else DEFAULT_PATH


def record(action: str, *, video_id: str | None = None, before=None, after=None,
           channel: str | None = None, slug: str | None = None) -> bool:
    try:
        line = json.dumps({
            "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "action": action,
            "argv": list(sys.argv),
            "actor": os.environ.get("OPS_ACTOR", "").strip() or "lead",
            "channel": channel,
            "slug": slug,
            "video_id": video_id,
            "before": before,
            "after": after,
        }, ensure_ascii=False, default=str)
        path = journal_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
        return True
    except Exception as exc:  # nhật ký không được làm hỏng thao tác
        print(f"cảnh báo: không ghi được nhật ký thao tác ({type(exc).__name__}: {exc})", file=sys.stderr)
        return False

"""Dồn lịch Long đã hẹn: mỗi kênh 1 Long/ngày liên tiếp (chủ kênh 21-22/11/2026). Mặc định chạy khô.

    python tools/lead/compress_long.py            # chỉ in giữ/ĐỔI
    python tools/lead/compress_long.py --apply    # sửa publishAt trên YouTube + store + pub/result.json

Chạy từ thư mục creator_v2. Đổi lịch video đã hẹn cần chủ kênh nói rõ (CLAUDE.md): đừng --apply khi chưa có lệnh.
Khung giờ (UTC) mỗi kênh nằm trong SLOT.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLOT = {"CL": "14:00:00", "CK": "13:00:00", "MIM": "13:00:00"}


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    apply_ = "--apply" in args
    sys.path.insert(0, str(ROOT))
    from factory import store
    from factory.channel import Channel
    now = datetime.now(timezone.utc)
    with store.connect() as c:
        for ch in ("CL", "MIM", "CK"):
            rows = [dict(r) for r in c.execute(
                "SELECT id, slug, video_id, publish_at FROM item WHERE channel=? AND kind='long' "
                "AND publish_at>? AND video_id IS NOT NULL ORDER BY publish_at", (ch, now.strftime("%Y-%m-%dT%H:%M:%SZ")))]
            day = now.date()
            if datetime.fromisoformat(f"{day}T{SLOT[ch]}+00:00") < now + timedelta(hours=3):
                day += timedelta(days=1)
            chan = Channel.open(ch, c) if apply_ else None
            for r in rows:
                new = f"{day}T{SLOT[ch]}Z"
                tag = "giữ" if new == r["publish_at"] else "ĐỔI"
                print(f"{ch} {r['slug']:<45} {r['publish_at']} -> {new} {tag}", flush=True)
                if apply_ and new != r["publish_at"]:
                    chan.reschedule(r["video_id"], new)
                    c.execute("UPDATE item SET publish_at=? WHERE id=?", (new, r["id"]))
                    c.commit()
                    pj = ROOT / "output" / "long" / r["slug"].removeprefix("long-") / "pub" / "result.json"
                    if pj.exists():
                        d = json.loads(pj.read_text(encoding="utf-8"))
                        d["publish_at"] = new
                        pj.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
                day += timedelta(days=1)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())

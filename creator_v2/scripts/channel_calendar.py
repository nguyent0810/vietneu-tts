"""Lịch thật của một kênh (#985): Long và Short trên cùng một dòng thời gian, chỉ đọc từ sổ.

    python scripts/channel_calendar.py CK                      # 14 ngày từ hôm nay (giờ VN)
    python scripts/channel_calendar.py MIM --days 7
    python scripts/channel_calendar.py CK --live out.json      # thêm cột lệch từ `post_publish_check.py --json > out.json`
    python scripts/channel_calendar.py CK --json

Mỗi dòng: giờ Việt Nam, giờ UTC, loại, slug (Long: `long-<topic>`), trạng thái trong sổ, video_id và (có `--live`) chỗ lệch.
Giờ lấy từ `upload_log` khi có, `item.publish_at` khi chưa vào sổ (cùng nguồn với `shorts_grid.py`); video đã ẩn hoặc gỡ
lịch không có giờ nên không hiện, chỉ đếm ở dòng cuối. Cuối bảng in ô Short trống kế tiếp (factory/slots.py).
KHÔNG đặt tên file này là calendar.py: sẽ che module chuẩn `calendar` khi chạy script trong cùng thư mục.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from factory import channels, slots, timeutil  # noqa: E402
from factory.console import utf8_console  # noqa: E402


def build(ch: str, days: int, now: datetime, conn, live: dict | None = None) -> dict:
    """{rows, hidden, next_short}. `live` = JSON của post_publish_check --json (khoá findings)."""
    start = datetime.combine((now + timeutil.VN_TZ.utcoffset(None)).date(), datetime.min.time()).replace(tzinfo=timezone.utc) \
        - timeutil.VN_TZ.utcoffset(None)
    end = start + timedelta(days=days)
    flags: dict[str, list[str]] = {}
    for f in (live or {}).get("findings", []):
        if f.get("channel") == ch and f.get("video_id"):
            flags.setdefault(f["video_id"], []).append(f"{f['code']}: {f['message']}")
    rows, hidden = [], 0
    for r in slots.schedule_rows(conn, ch):
        if not r["publish_at"]:
            hidden += 1 if r["source"] == "ledger" else 0
            continue
        t = timeutil.parse_iso(r["publish_at"])[0]
        if not (start <= t < end):
            continue
        rows.append({"vn": timeutil.fmt_vn(t), "utc": r["publish_at"], "kind": r["kind"] or "?", "slug": r["slug"],
                     "state": r["ledger_state"] or r["stage"] or "-", "source": r["source"], "video_id": r["video_id"],
                     "lech": flags.get(r["video_id"] or "", [])})
    rows.sort(key=lambda r: (r["utc"], r["slug"]))
    try:
        nxt = timeutil.both(slots.next_free_slot(ch, "short", now=now, conn=conn))
    except slots.SlotsUnsupported as e:
        nxt = f"không có ({e})"
    return {"channel": ch, "rows": rows, "hidden": hidden, "next_short": nxt,
            "next_long": "chưa có quy tắc giờ Long trong mã hoặc dữ liệu của repo (xem sổ quyết định của chủ kênh)"}


def main(argv=None, *, now: datetime | None = None, db_path: Path | None = None, say=print) -> int:
    ap = argparse.ArgumentParser(description="Lịch thật của một kênh, đọc từ sổ (chỉ đọc).")
    ap.add_argument("channel", help="mã kênh: " + ", ".join(channels.CHANNELS))
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--live", help="file JSON của post_publish_check.py --json")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--db", help="đường dẫn state.sqlite (mặc định của repo)")
    a = ap.parse_args(argv)
    ch = a.channel.upper()
    if ch not in channels.CHANNELS:
        say(f"kênh lạ {a.channel!r} (có: {', '.join(channels.CHANNELS)})")
        return 2
    live = None
    if a.live:
        try:
            live = json.loads(Path(a.live).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            say(f"không đọc được --live ({e}); in lịch không có cột lệch")
    try:
        conn = slots.open_ro(db_path or (Path(a.db) if a.db else None))
    except (FileNotFoundError, OSError) as e:
        say(f"không mở được sổ: {e}")
        return 2
    try:
        cal = build(ch, a.days, (now or datetime.now(timezone.utc)).astimezone(timezone.utc), conn, live)
    finally:
        conn.close()
    if a.json:
        say(json.dumps(cal, ensure_ascii=False, indent=1))
        return 0
    say(f"== lịch {ch}, {a.days} ngày: {len(cal['rows'])} video ==")
    for r in cal["rows"]:
        lech = ("  | LỆCH " + " ; ".join(r["lech"])) if r["lech"] else ""
        say(f"{r['vn']}  {r['utc']}  {r['kind']:<5} {r['slug']}  [{r['state']}] {r['video_id'] or '-'}{lech}")
    if cal["hidden"]:
        say(f"({cal['hidden']} video đã ẩn hoặc gỡ lịch, không có giờ)")
    say(f"Ô Short trống kế tiếp: {cal['next_short']}")
    say(f"Ô Long trống kế tiếp: {cal['next_long']}")
    return 0


if __name__ == "__main__":
    utf8_console()
    sys.exit(main())

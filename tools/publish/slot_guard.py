"""Soát và sửa khung giờ hẹn trùng trên kênh YouTube của mình (BUD, FS, VSD).

    .venv/bin/python tools/publish/slot_guard.py audit fs bud vsd          # liệt kê khung >= 2 video từ hôm nay
    .venv/bin/python tools/publish/slot_guard.py move fs <video_id> 2026-12-17T12:00 [--confirm]

Lý do (13/12/2026): đợt kéo lịch 11 Long FS ngày 02/12 gọi videos.update thẳng,
không dò khung đã có video, nên 5 khung FS phát hai video cùng lúc. Mọi lần đổi
giờ hẹn đi qua `move`: dò khung (hf_coverage.occupied_slots), đọc status đầy đủ
rồi gửi lại (videos.update part=status thay CẢ khối status), kiểm lại bằng ID.
`audit` chỉ đọc. Đổi giờ hẹn vẫn cần PO duyệt trước.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import hf_coverage  # noqa: E402

CREDS = {
    "bud": ".youtube_channels/phat_giao.json",
    "fs": ".youtube_channels/phong_thuy.json",
    "vsd": ".youtube_channels/rock.json",
}
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
MIN_LEAD = timedelta(minutes=30)
VERIFY_WAITS = (0, 3, 10, 30)


def creds_of(channel: str) -> str:
    try:
        return str(ROOT / CREDS[channel])
    except KeyError:
        raise SystemExit(f"Kênh không biết: {channel} (dùng {', '.join(CREDS)})")


def normalize_slot(text: str) -> str:
    """'2026-12-17T12:00' / '...:00Z' -> '2026-12-17T12:00:00Z' (UTC)."""
    t = text.strip().rstrip("Zz")
    try:
        dt = datetime.fromisoformat(t)
    except ValueError:
        raise SystemExit(f"Giờ không hợp lệ: {text!r} (dạng 2026-12-17T12:00, UTC)")
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.strftime("%Y-%m-%dT%H:%M:00Z")


def plan_move(status: dict, new_publish_at: str, taken: set[str], now: datetime) -> dict:
    """Trả status mới để gửi videos.update; SystemExit nếu không được đổi."""
    when = datetime.fromisoformat(new_publish_at.replace("Z", "+00:00"))
    if when - now < MIN_LEAD:
        raise SystemExit(f"Khung {new_publish_at} đã qua hoặc quá sát (< {MIN_LEAD})")
    if new_publish_at[:16] in taken:
        raise SystemExit(f"Khung {new_publish_at[:16]} ĐÃ CÓ video -- chọn khung khác")
    if status.get("privacyStatus") != "private" or not status.get("publishAt"):
        raise SystemExit("Chỉ đổi giờ video riêng tư ĐANG hẹn giờ (video công khai/không hẹn thì không đụng)")
    keep = {k: v for k, v in status.items()
            if k in ("privacyStatus", "embeddable", "license", "publicStatsViewable",
                     "selfDeclaredMadeForKids", "containsSyntheticMedia")}
    keep["publishAt"] = new_publish_at
    return keep


def audit(channels: list[str], since: str) -> int:
    bad = 0
    for ch in channels:
        dups = hf_coverage.duplicate_slots(hf_coverage.channel_rows(creds_of(ch)), since=since)
        print(f"== {ch}: {len(dups)} khung trùng từ {since[:10]}")
        for slot, vids in dups.items():
            for v in vids:
                print(f"   {slot}  {v['id']}  {v['privacy']:<8} {v['title'][:60]}")
        bad += len(dups)
    return 1 if bad else 0


def move(channel: str, video_id: str, slot: str, confirm: bool) -> int:
    from youtube_catalog import _get, _put
    creds = creds_of(channel)
    new_at = normalize_slot(slot)
    items = _get(creds, VIDEOS_URL, {"part": "status,snippet", "id": video_id}).get("items", [])
    if not items:
        raise SystemExit(f"Không thấy video {video_id} trên kênh {channel}")
    v = items[0]
    taken = hf_coverage.occupied_slots(creds)
    body_status = plan_move(v["status"], new_at, taken, datetime.now(timezone.utc))
    old = v["status"].get("publishAt")
    print(f"{video_id} {v['snippet']['title'][:60]}\n  {old} -> {new_at}")
    if not confirm:
        print("  (thử) thêm --confirm để ghi")
        return 0
    _put(creds, VIDEOS_URL + "?part=status", {"id": video_id, "status": body_status})
    ok, got = False, {}
    for wait in VERIFY_WAITS:   # 13/12: đọc ngay sau update còn trả giờ cũ (2/5 video), vài giây sau mới đúng
        time.sleep(wait)
        res = _get(creds, VIDEOS_URL, {"part": "status", "id": video_id}).get("items") or []
        if not res:
            continue
        got = res[0]["status"]
        ok = got.get("publishAt", "").startswith(new_at[:16]) and got.get("privacyStatus") == "private"
        if ok:
            break
    print(f"  kiểm lại: {got.get('privacyStatus')} {got.get('publishAt')} -> {'OK' if ok else 'LỆCH'}")
    return 0 if ok else 2


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("audit")
    a.add_argument("channels", nargs="+", choices=sorted(CREDS))
    a.add_argument("--since", default=None, help="ISO UTC, mặc định bây giờ")
    m = sub.add_parser("move")
    m.add_argument("channel", choices=sorted(CREDS))
    m.add_argument("video_id")
    m.add_argument("slot", help="giờ UTC mới, vd 2026-12-17T12:00")
    m.add_argument("--confirm", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "audit":
        since = args.since or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
        return audit(args.channels, since)
    return move(args.channel, args.video_id, args.slot, args.confirm)


if __name__ == "__main__":
    raise SystemExit(main())

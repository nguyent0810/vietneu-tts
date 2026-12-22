"""Đặt LẠI giờ hẹn gốc cho video v2 đã bị gỡ lịch (unschedule.py). Chỉ sửa status.

    python scripts/reschedule.py --channel FS          # chạy thử: chỉ liệt kê, không gọi YouTube
    python scripts/reschedule.py --channel FS --apply  # đặt lại thật

Lý do tồn tại (30/09/2026): gỡ lịch 183 video FS do hiểu nhầm yêu cầu; người
dùng muốn GIỮ NGUYÊN mọi video đã lên lịch. Khôi phục theo thứ tự lên sóng
sớm nhất trước. Mỗi video 50 đơn vị quota (videos.update part=status); hết
quota thì dừng, chạy lại sau giờ reset (14:00 VN) để làm nốt -- idempotent:
chỉ đụng item còn đánh dấu UNSCHEDULED. Video có giờ gốc đã qua thì để
private và báo lại (YouTube không nhận publishAt trong quá khứ).
"""
from __future__ import annotations
import pathlib, sys  # noqa: E401
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from factory.console import utf8_console  # noqa: E402
utf8_console()  # console Windows cp1252 không in được tiếng Việt (retro 2 mục 7)

import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from factory import channels, publish, store  # noqa: E402
from factory.channel import Channel  # noqa: E402


def _args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--channel", default="FS", choices=channels.CHANNELS)
    parser.add_argument("--apply", action="store_true", help="đặt lại thật; mặc định chỉ chạy thử")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _args(argv)
    CH = args.channel
    now = datetime.now(timezone.utc)
    done, missed = 0, []
    with store.connect() as conn:
        chan = Channel.open(CH, conn) if args.apply else None
        rows = [dict(r) for r in conn.execute(
            "SELECT id, slug, video_id, publish_at FROM item WHERE channel=? AND error LIKE 'UNSCHEDULED%' "
            "ORDER BY publish_at", (CH,))]
        print(f"{len(rows)} video cần đặt lại giờ hẹn")
        for r in rows:
            when = datetime.strptime(r["publish_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            if when <= now + timedelta(minutes=2):
                missed.append(r["slug"])
                continue
            if not args.apply:
                print(f"   {r['publish_at']}  {r['slug']}  SẼ đặt lại (chạy thử)", flush=True)
                continue
            try:
                # Channel đọc status hiện tại rồi chỉ đổi lịch (merge), từ chối
                # video đã public -- không còn phải tự nhớ gửi lại embeddable/license.
                chan.reschedule(r["video_id"], r["publish_at"])
            except publish.QuotaExceeded:
                print(f"HẾT QUOTA sau {done} video — chạy lại sau 14:00 VN để làm nốt {len(rows) - done - len(missed)}.")
                break
            conn.execute("UPDATE item SET stage='published', attempts=0, error=NULL, updated_at=? WHERE id=?",
                         (now.strftime("%Y-%m-%dT%H:%M:%SZ"), r["id"]))
            done += 1
            print(f"   {r['publish_at']}  {r['slug']}  đã đặt lại", flush=True)
    if args.apply:
        print(f"ĐÃ ĐẶT LẠI {done} video.")
    else:
        print("CHẠY THỬ — thêm --apply để đặt lại thật.")
    if missed:
        print(f"Giờ gốc đã qua (để private, cần xử lý tay): {missed}")


if __name__ == "__main__":
    main()

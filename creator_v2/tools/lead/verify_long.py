"""Đọc lại trạng thái video đã upload (chỉ đọc YouTube, videos.list): privacy, publishAt, uploadStatus, thời lượng, tiêu đề.

    python tools/lead/verify_long.py KÊNH:VIDEO_ID [KÊNH:VIDEO_ID ...]      vd. MIM:abc123XYZ

Chạy từ thư mục creator_v2; dùng thông tin xác thực của factory.channels (không in, không ghi). Lead chạy sau mỗi
lần upload để chắc video private + có publishAt đúng.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or any(":" not in a for a in args):
        print(__doc__)
        return 2
    sys.path.insert(0, str(ROOT))
    from factory import channels, publish as P
    for a in args:
        ch, vid = a.split(":", 1)
        tok = P.access_token(json.loads(channels.creds_path(ch.upper()).read_text(encoding="utf-8")))
        req = urllib.request.Request(
            f"https://www.googleapis.com/youtube/v3/videos?part=status,snippet,contentDetails&id={vid}",
            headers={"Authorization": "Bearer " + tok})
        items = json.load(urllib.request.urlopen(req)).get("items") or []
        if not items:
            print(ch, vid, "KHÔNG THẤY VIDEO")
            continue
        it = items[0]
        s = it["status"]
        print(ch, vid, s["privacyStatus"], s.get("publishAt"), s.get("uploadStatus"), it["contentDetails"]["duration"],
              "|", it["snippet"]["title"])
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())

"""CLI: python -m tools.hot_analyze {run,analyze,cleanup} — xem docs/ops/hot_analyze.md."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

from . import run as RUN
from . import select as SEL
from .fetch import cleanup_media


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tools.hot_analyze", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="lượt đêm: chọn từ intel JSON, tải, đo, ghi JSON/MD")
    r.add_argument("--date", required=True, help="YYYY-MM-DD (ngày của intel JSON)")
    r.add_argument("--intel-json", required=True, type=Path)
    r.add_argument("--out", required=True, type=Path, help="thư mục kết quả (chỉ JSON/MD)")
    r.add_argument("--max", type=int, default=RUN.DEFAULT_MAX, help=f"trần tổng video (mặc định {RUN.DEFAULT_MAX})")
    r.add_argument("--channels", nargs="+", default=list(SEL.CHANNELS), choices=SEL.CHANNELS)
    r.add_argument("--dry-run", action="store_true", help="chỉ liệt kê ứng viên, không gọi mạng")
    r.add_argument("--media", choices=("auto", "always", "never"), default="auto",
                   help="auto = tải media cho tối đa --max-media video (Short trước); never = chỉ metadata/phụ đề/thumbnail")
    r.add_argument("--max-media", type=int, default=RUN.DEFAULT_MAX_MEDIA)
    r.add_argument("--work", type=Path, default=None, help=f"thư mục media tạm (mặc định {RUN.DEFAULT_WORK})")
    r.add_argument("--state", type=Path, default=None, help="sổ trạng thái (mặc định <out>/state.json)")
    r.add_argument("--deadline-min", type=float, default=RUN.DEFAULT_DEADLINE_MIN,
                   help="không bắt đầu video mới sau chừng ấy phút")
    r.add_argument("--ours-csv", type=Path, default=None, help="CSV short_opening_measure (mặc định tự tìm 7 ngày)")
    r.add_argument("--ignore-cooldown", action="store_true", help="chạy dù đang nghỉ sau khi bị chặn (chỉ khi PO cho)")
    a = sub.add_parser("analyze", help="đo file cục bộ (không mạng)")
    a.add_argument("--media", type=Path)
    a.add_argument("--info", type=Path, help="info JSON yt-dlp (thiếu thì lấy độ dài từ ffprobe)")
    a.add_argument("--thumb", type=Path)
    a.add_argument("--subs", type=Path)
    a.add_argument("--sub-kind", choices=("manual", "auto"), default="manual")
    a.add_argument("--format", choices=("short", "long"), default=None)
    a.add_argument("--out", type=Path, required=True, help="file JSON kết quả")
    c = sub.add_parser("cleanup", help="xoá media tạm cũ hơn 48 h")
    c.add_argument("--work", type=Path, default=RUN.DEFAULT_WORK)
    c.add_argument("--hours", type=float, default=48)
    args = ap.parse_args(argv)

    if args.cmd == "run":
        st = RUN.run(date.fromisoformat(args.date), args.intel_json, args.out, max_total=args.max,
                     channels=args.channels, dry_run=args.dry_run, media_mode=args.media, max_media=args.max_media,
                     work=args.work, state_path=args.state, deadline_min=args.deadline_min,
                     ignore_cooldown=args.ignore_cooldown, ours_csv=args.ours_csv)
        print(json.dumps({k: st.get(k) for k in ("status", "analyzed", "failed", "ytdlp_requests", "blocked",
                                                  "cooldown_until", "elapsed_s")}, ensure_ascii=False))
        return {"blocked_by_bot": 3, "error": 1}.get(st["status"], 0)
    if args.cmd == "cleanup":
        print(cleanup_media(args.work, args.hours))
        return 0
    from .edit import probe   # analyze: file cục bộ, không mạng
    info = json.loads(args.info.read_text(encoding="utf-8")) if args.info else {}
    d = info.get("duration")
    if not (isinstance(d, (int, float)) and not isinstance(d, bool) and d > 0) and args.media:
        info["duration"] = (probe(str(args.media)) or {}).get("duration")
    fmt = args.format or ("short" if (info.get("duration") or 0) <= SEL.SHORT_MAX_S else "long")
    paths = {"media": str(args.media) if args.media else None, "thumb": str(args.thumb) if args.thumb else None,
             "subs": str(args.subs) if args.subs else None, "sub_kind": args.sub_kind if args.subs else None}
    with tempfile.TemporaryDirectory(prefix="hot_analyze_") as work:   # wav/ảnh nhỏ tạm, xoá ngay, không cạnh --out
        analysis, timings = RUN.analyze_local(info, fmt, paths, Path(work))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"schema_version": RUN.SCHEMA_VERSION, "tool_version": RUN.TOOL_VERSION,
                                    "tool_versions": RUN.tool_versions(), "format": fmt, "timings": timings,
                                    "analysis": analysis}, ensure_ascii=False,
                                   indent=1), encoding="utf-8")
    print(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

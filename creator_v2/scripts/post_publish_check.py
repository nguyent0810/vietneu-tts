"""Lượt quét sau giờ hẹn (#985): video trong sổ có thật sự lên kênh không. Chỉ đọc, không sửa gì trên YouTube.

    python scripts/post_publish_check.py                       # mọi kênh có video hẹn trong 7 ngày trước/sau
    python scripts/post_publish_check.py --channel CK --json
    python scripts/post_publish_check.py --flag                # ghi dòng lệch vào ALERTS.txt (#976), mỗi sự kiện một lần
    python scripts/post_publish_check.py --by-id-vs-playlist   # so số video hẹn giờ đếm theo ID với theo playlist (ADR 0007)

Lấy mọi `video_id` trong `upload_log` có giờ hẹn trong [--days-before, --days-after] ngày quanh bây giờ, hỏi
`videos.list` theo ID (50 ID mỗi lần, 1 đơn vị quota mỗi lần gọi). In MỘT dòng cho mỗi lệch: QUA_GIO (quá giờ hẹn cộng
--grace-min phút mà chưa công khai), TU_CHOI (từ chối hoặc xử lý hỏng, kèm lý do), LECH_GIO (giờ kênh khác sổ),
TRUNG_GIO (hai video cùng kênh trùng giờ), KHONG_THAY (ID trong sổ mà YouTube không trả), KENH_IM (kênh có lịch trong
--silent-hours giờ qua mà không video nào lên). Tiêu đề khác sổ chỉ là thông tin, và bỏ qua nếu video có trong
`output/retitle/applied.jsonl` hoặc nhật ký thao tác (`output/ops/journal.jsonl`).

Mã thoát: 0 không lệch, 1 có lệch, 2 không hỏi được (kênh thiếu credential, mất mạng...). Đọc credential của kênh
qua factory.channels như `tools/lead/verify_long.py`; không in. Công cụ của nhịp cũ là `verify_published.py`.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from factory import channels, ops_journal, post_publish, slots, store, timeutil  # noqa: E402
from factory.console import utf8_console  # noqa: E402

RETITLE_LOG = ROOT / "output" / "retitle" / "applied.jsonl"


def _jobs():
    """Nạp tools/runners/jobs.py theo đường dẫn (như tools/lead/wait_job.py)."""
    p = ROOT / "tools" / "runners" / "jobs.py"
    spec = importlib.util.spec_from_file_location("jobs_runner_for_postpub", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def flag_events(rep: post_publish.Report, now: datetime) -> list[dict]:
    """Mỗi lệch thành một sự kiện có khoá riêng (`watch_new` lọc cái đã báo). KENH_IM tái báo mỗi ngày."""
    out = []
    for f in rep.findings:
        day = now.strftime("%Y%m%d") if f.code == "KENH_IM" else ""
        out.append({"key": f"POSTPUB|{f.channel}|{f.video_id or '-'}|{f.code}|{day}", "kind": f"POSTPUB-{f.code}",
                    "name": f.channel, "text": (f"{f.video_id} " if f.video_id else "") + f.message})
    return out


def playlist_ids_http(ch: str) -> tuple[list[str], int]:
    """(ID trong playlist uploads, số lần gọi API). Test thay hàm này."""
    from factory.youtube_api import HttpYouTube
    creds = channels.creds_path(ch)
    if not creds.is_file():
        raise FileNotFoundError(f"máy này không có credential kênh {ch}")
    api = HttpYouTube(json.loads(creds.read_text(encoding="utf-8")))
    _, ids = api._upload_ids()
    return ids, 1 + (len(ids) + 49) // 50


def by_id_vs_playlist(entries, fetch, playlist_ids, now: datetime, say=print) -> int:
    """Chỉ đọc. Số video hẹn giờ (private + publishAt tương lai) đếm theo ID từ sổ, rồi bao nhiêu trong số đó có trong playlist."""
    calls = rc = 0
    for ch in sorted({e.channel for e in entries}):
        ids = list(dict.fromkeys(e.video_id for e in entries if e.channel == ch and e.publish_at > timeutil.to_utc_z(now)))
        live = []
        try:
            for i in range(0, len(ids), post_publish.BATCH):
                calls += 1
                live += fetch(ch, ids[i:i + post_publish.BATCH])
            pl, n = playlist_ids(ch)
            calls += n
        except Exception as exc:      # noqa: BLE001
            say(f"{ch}: không hỏi được ({post_publish.short_error(exc)})")
            rc = 2
            continue
        sched = {v["id"] for v in live if (v.get("status") or {}).get("privacyStatus") == "private"
                 and (v.get("status") or {}).get("publishAt")}
        miss = sorted(sched - set(pl))
        say(f"{ch}: hẹn giờ theo ID {len(sched)} | thấy trong playlist uploads {len(sched) - len(miss)} "
            f"(playlist có {len(pl)} video) | playlist sót {len(miss)}" + (f": {', '.join(miss[:10])}" if miss else ""))
    say(f"quota ước: {calls} đơn vị")
    return rc


def main(argv=None, *, fetch=None, playlist_ids=None, now: datetime | None = None, db_path: Path | None = None,
         retitle_logs: list[Path] | None = None, say=print) -> int:
    ap = argparse.ArgumentParser(description="Lượt quét sau giờ hẹn: so sổ upload_log với YouTube theo ID (chỉ đọc).")
    ap.add_argument("--channel", action="append", help="chỉ kênh này (có thể lặp); mặc định mọi kênh có video trong khoảng")
    ap.add_argument("--days-before", type=float, default=7)
    ap.add_argument("--days-after", type=float, default=7)
    ap.add_argument("--grace-min", type=float, default=post_publish.GRACE_MIN, help="khoảng chờ sau giờ hẹn trước khi báo (phút)")
    ap.add_argument("--silent-hours", type=float, default=24, help="KENH_IM: số giờ qua phải có ít nhất một video lên")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--flag", action="store_true", help="ghi các dòng lệch vào ALERTS.txt (#976), mỗi sự kiện một lần")
    ap.add_argument("--logdir", help="thư mục log của #976 (mặc định như tools/runners/jobs.py)")
    ap.add_argument("--by-id-vs-playlist", action="store_true")
    ap.add_argument("--db", help="đường dẫn state.sqlite (mặc định của repo)")
    a = ap.parse_args(argv)
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    try:
        conn = slots.open_ro(db_path or (Path(a.db) if a.db else None))
    except (FileNotFoundError, OSError) as e:
        say(f"không mở được sổ: {e}")
        return 2
    try:
        entries = post_publish.read_entries(conn, now, a.days_before, a.days_after)
    finally:
        conn.close()
    if a.channel:
        entries = [e for e in entries if e.channel in set(a.channel)]
    fetch = fetch or post_publish.http_fetch_factory()
    if a.by_id_vs_playlist:
        return by_id_vs_playlist(entries, fetch, playlist_ids or playlist_ids_http, now, say)
    logs = retitle_logs if retitle_logs is not None else [RETITLE_LOG, ops_journal.journal_path()]
    rep = post_publish.check(entries, fetch, now=now, grace_min=a.grace_min, silent_hours=a.silent_hours,
                             retitled=post_publish.retitled_ids(logs))
    if a.json:
        say(json.dumps(rep.to_json(), ensure_ascii=False, indent=1))
    else:
        say(f"== quét sau giờ hẹn {timeutil.to_utc_z(now)} ({timeutil.fmt_vn(now)} giờ VN): {len(entries)} video trong sổ ==")
        for f in rep.findings:
            say(f.line())
        for f in rep.infos:
            say(f"thông tin  {f.channel} {f.video_id}: {f.message}")
        for err in rep.errors:
            say(f"LỖI        {err}")
        per = ", ".join(f"{c} {n}" for c, n in rep.checked.items()) or "không kênh nào"
        say(f"đã hỏi: {per}; {rep.calls} lần gọi videos.list = {rep.quota_units} đơn vị quota")
        say("KHÔNG LỆCH" if rep.exit_code() == 0 else f"{len(rep.findings)} lệch" + (f", {len(rep.errors)} kênh không hỏi được" if rep.errors else ""))
    if a.flag and rep.findings:
        try:
            jobs = _jobs()
            logdir = Path(a.logdir) if a.logdir else jobs.logdir_default()
            new = jobs.watch_new(logdir, flag_events(rep, now))
            if new:
                jobs.write_alerts(logdir, new)
            if not a.json:
                say(f"đã ghi {len(new)} sự kiện mới vào ALERTS.txt")
        except Exception as exc:      # noqa: BLE001  lỗi cờ không được làm hỏng lượt quét
            print(f"cảnh báo: không ghi được file cờ ({post_publish.short_error(exc)})", file=sys.stderr)
    return rep.exit_code()


if __name__ == "__main__":
    utf8_console()
    sys.exit(main())

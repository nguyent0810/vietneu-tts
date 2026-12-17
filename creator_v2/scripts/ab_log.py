"""Sổ A/B (Test & Compare): ghi thử nghiệm, nhập kết quả, in bài đến hạn, chọn bài theo lượt hiển thị (#657).

    python scripts/ab_log.py list [--channel CL] [--open]
    python scripts/ab_log.py due [--today 2026-12-24]
    python scripts/ab_log.py add --video ID --channel CL --topic "..." --mode thumb --start 2026-12-17 [--due-days 14] [--variant "t1 ..."]... [--exp 4] [--angle "số nghịch lý"]
    python scripts/ab_log.py record --video ID --result win|tie|none --winner t2 --share 41.5 [--notes "..."]
    python scripts/ab_log.py patterns [--channel CL] [--write]
    python scripts/ab_log.py pick --impressions imp.json [--week 2026-12-14] [--per-channel 3]

`patterns`: sau mỗi 5 kết luận mới của một kênh thì cảnh báo cần cập nhật docs/pm/title-patterns-<kênh>.md;
`--write` chép bảng kết quả vào mục "Kết quả A/B" của file đó (không commit, Lead xem diff rồi mới commit).
Studio chưa có API đọc kết quả: Lead đọc báo cáo Test & Compare rồi nhập bằng `record`.
`pick`: imp.json là {"CL": {"video_id": lượt_hiển_thị_28_ngày, ...}, "MIM": {...}}; mỗi kênh lấy tối đa 3
video/tuần, nhiều lượt hiển thị trước; bỏ video đã có thử nghiệm hoặc đã được chọn ở tuần trước.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "data" / "ab_log.json"
MODES = ("thumb", "title", "both")
RESULTS = ("win", "tie", "none")  # thắng / như nhau / không kết luận
PER_CHANNEL_PER_WEEK = 3
DEFAULT_DUE_DAYS = 14
FIELDS = ("video_id", "channel", "topic", "mode", "variants", "start", "due", "result", "winner", "share", "notes")


def load(path: Path | None = None) -> dict:
    path = path or LOG
    if not path.exists():
        return {"tests": [], "picks": {}}
    d = json.loads(path.read_text(encoding="utf-8"))
    d.setdefault("tests", [])
    d.setdefault("picks", {})
    return d


def save(data: dict, path: Path | None = None) -> None:
    path = path or LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _d(s) -> date:
    return s if isinstance(s, date) else date.fromisoformat(str(s))


def find(data: dict, video_id: str) -> dict | None:
    return next((t for t in data["tests"] if t["video_id"] == video_id), None)


def add(data: dict, video_id, channel, topic, mode, start, due=None, variants=None, notes="", exp=None, angle=None) -> dict:
    if mode not in MODES:
        raise ValueError(f"mode phải thuộc {MODES}")
    if find(data, video_id):
        raise ValueError(f"{video_id} đã có trong sổ")
    start = _d(start)
    t = {
        "video_id": video_id, "channel": channel.upper(), "topic": topic, "mode": mode,
        "variants": list(variants or []), "start": start.isoformat(),
        "due": (_d(due) if due else start + timedelta(days=DEFAULT_DUE_DAYS)).isoformat(),
        "result": None, "winner": None, "share": None, "notes": notes,
    }
    if exp not in (None, ""):   # tuỳ chọn (v5): nhãn thí nghiệm + góc; sổ cũ không có khoá này vẫn đọc bình thường
        t["exp"] = str(exp)
    if angle:
        t["angle"] = angle
    data["tests"].append(t)
    return t


def record(data: dict, video_id, result, winner=None, share=None, notes=None) -> dict:
    if result not in RESULTS:
        raise ValueError(f"result phải thuộc {RESULTS}")
    t = find(data, video_id)
    if not t:
        raise ValueError(f"{video_id} chưa có trong sổ")
    if result == "win" and not winner:
        raise ValueError("result=win cần --winner")
    if share is not None and not 0 <= float(share) <= 100:
        raise ValueError("share là tỷ trọng thời gian xem, 0-100")
    t["result"] = result
    t["winner"] = winner if result == "win" else None
    t["share"] = float(share) if share is not None else None
    if notes:
        t["notes"] = notes
    return t


def due(data: dict, today=None) -> list[dict]:
    today = _d(today or date.today())
    out = [t for t in data["tests"] if t["result"] is None and _d(t["due"]) <= today]
    return sorted(out, key=lambda t: (t["due"], t["channel"]))


def week_key(day) -> str:
    y, w, _ = _d(day).isocalendar()
    return f"{y}-W{w:02d}"


def pick(data: dict, impressions: dict, week=None, per_channel: int = PER_CHANNEL_PER_WEEK) -> dict:
    """Tối đa per_channel video mỗi kênh trong tuần, theo lượt hiển thị 28 ngày giảm dần."""
    wk = week_key(week or date.today())
    taken = data["picks"].setdefault(wk, {})
    tested = {t["video_id"] for t in data["tests"]}
    tested |= {v for w in data["picks"].values() for vs in w.values() for v in vs}
    chosen: dict[str, list[str]] = {}
    for ch, vids in impressions.items():
        ch = ch.upper()
        already = taken.setdefault(ch, [])
        room = max(0, per_channel - len(already))
        cands = sorted(((int(n), v) for v, n in vids.items() if v not in tested), reverse=True)
        new = [v for _, v in cands[:room]]
        already.extend(new)
        chosen[ch] = new
    return chosen


PATTERN_EVERY = 5
SEC_BEGIN, SEC_END = "<!-- ab-log:begin -->", "<!-- ab-log:end -->"
DOCS = ROOT / "docs" / "pm"


def concluded(data: dict, channel: str) -> list[dict]:
    return [t for t in data["tests"] if t["channel"] == channel.upper() and t["result"]]


def patterns_section(data: dict, channel: str) -> str:
    rows = ["| Video | Chế độ | Kết quả | Thắng | Tỷ trọng | Chủ đề |", "|---|---|---|---|---:|---|"]
    for t in concluded(data, channel):
        rows.append(f"| {t['video_id']} | {t['mode']} | {t['result']} | {t['winner'] or ''} | "
                    f"{'' if t['share'] is None else format(t['share'], 'g') + '%'} | {t['topic']} |")
    return (f"{SEC_BEGIN}\n## Kết quả A/B (sổ data/ab_log.json)\n\n" + "\n".join(rows) +
            f"\n\nTự sinh bởi `scripts/ab_log.py patterns --write`; tỷ trọng là tỷ trọng thời gian xem của bản thắng.\n{SEC_END}\n")


def patterns(data: dict, channel: str, write: bool = False, docs: Path | None = None) -> tuple[bool, str]:
    """(cần_cập_nhật, thông_báo). Cần cập nhật khi có >= 5 kết luận mới kể từ lần --write trước. Không commit."""
    docs = docs or DOCS
    n = len(concluded(data, channel))
    mark = data.setdefault("patterns_marks", {}).get(channel.upper(), 0)
    need = n - mark >= PATTERN_EVERY
    msg = f"{channel.upper()}: {n} kết luận, {n - mark} mới từ lần cập nhật trước"
    if need:
        msg += f"; CẢNH BÁO: đủ {PATTERN_EVERY}, cập nhật title-patterns-{channel.lower()}.md"
    if write:
        f = docs / f"title-patterns-{channel.lower()}.md"
        if not f.exists():
            raise ValueError(f"không có {f.name}")
        text, sec = f.read_text(encoding="utf-8"), patterns_section(data, channel)
        if SEC_BEGIN in text and SEC_END in text:
            a, b = text.index(SEC_BEGIN), text.index(SEC_END) + len(SEC_END)
            text = text[:a] + sec.rstrip("\n") + text[b:]
        else:
            text = text.rstrip("\n") + "\n\n" + sec
        f.write_text(text, encoding="utf-8", newline="\n")
        data["patterns_marks"][channel.upper()] = n
        msg += f"; đã ghi {f.name} (chưa commit)"
    return need, msg


def _row(t: dict) -> str:
    res = t["result"] or "đang chạy"
    if t["winner"]:
        res += f" {t['winner']}"
    if t["share"] is not None:
        res += f" {t['share']:g}%"
    return f"{t['video_id']:<13} {t['channel']:<4} {t['mode']:<5} {t['start']}→{t['due']}  {res:<18} {t['topic']}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="ab_log")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list")
    p.add_argument("--channel")
    p.add_argument("--open", action="store_true")
    p = sub.add_parser("due")
    p.add_argument("--today")
    p = sub.add_parser("add")
    p.add_argument("--video", required=True)
    p.add_argument("--channel", required=True)
    p.add_argument("--topic", required=True)
    p.add_argument("--mode", required=True, choices=MODES)
    p.add_argument("--start", required=True)
    p.add_argument("--due")
    p.add_argument("--due-days", type=int, default=DEFAULT_DUE_DAYS)
    p.add_argument("--variant", action="append", default=[])
    p.add_argument("--notes", default="")
    p.add_argument("--exp", help="số/nhãn thí nghiệm v5 (tuỳ chọn), ví dụ 4")
    p.add_argument("--angle", help="góc của biến thể (tuỳ chọn), ví dụ 'số nghịch lý'")
    p = sub.add_parser("record")
    p.add_argument("--video", required=True)
    p.add_argument("--result", required=True, choices=RESULTS)
    p.add_argument("--winner")
    p.add_argument("--share", type=float)
    p.add_argument("--notes")
    p = sub.add_parser("patterns")
    p.add_argument("--channel")
    p.add_argument("--write", action="store_true")
    p = sub.add_parser("pick")
    p.add_argument("--impressions", required=True)
    p.add_argument("--week")
    p.add_argument("--per-channel", type=int, default=PER_CHANNEL_PER_WEEK)
    a = ap.parse_args(argv)

    data = load()
    try:
        if a.cmd == "list":
            for t in data["tests"]:
                if (a.channel and t["channel"] != a.channel.upper()) or (a.open and t["result"]):
                    continue
                print(_row(t))
        elif a.cmd == "due":
            rows = due(data, a.today)
            print(f"{len(rows)} thử nghiệm đến hạn nhập kết quả")
            for t in rows:
                print(_row(t))
        elif a.cmd == "add":
            due_d = a.due or (_d(a.start) + timedelta(days=a.due_days)).isoformat()
            print(_row(add(data, a.video, a.channel, a.topic, a.mode, a.start, due_d, a.variant, a.notes, a.exp, a.angle)))
            save(data)
        elif a.cmd == "record":
            print(_row(record(data, a.video, a.result, a.winner, a.share, a.notes)))
            save(data)
        elif a.cmd == "patterns":
            for ch in ([a.channel] if a.channel else ["CL", "MIM", "CK"]):
                print(patterns(data, ch, a.write)[1])
            if a.write:
                save(data)
        elif a.cmd == "pick":
            imp = json.loads(Path(a.impressions).read_text(encoding="utf-8"))
            for ch, vids in pick(data, imp, a.week, a.per_channel).items():
                print(f"{ch}: {', '.join(vids) or '(không còn chỗ / không còn video)'}")
            save(data)
    except ValueError as e:
        print(f"lỗi: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()
    sys.exit(main())

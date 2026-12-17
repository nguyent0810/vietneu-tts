"""Trạng thái kế hoạch 30 ngày: chỉ đọc, không gọi YouTube.

    python tools/plan_status.py                 # 7 ngày tới, theo kênh
    python tools/plan_status.py --today 2026-12-20 --days 14
    python tools/plan_status.py --predictions đường/dẫn/predictions.jsonl

Đọc data/plan/calendar.json + output/ops/predictions.jsonl + data/long/<t>/ +
output/long/<t>/ để tự dò giai đoạn của từng Long, rồi in: 7 ngày tới, Long
trễ (quá ngày render xong mà chưa render), ô trống. Chỉ là bảng xem; không sửa gì.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAL = ROOT / "data" / "plan" / "calendar.json"
PRED = ROOT / "output" / "ops" / "predictions.jsonl"
STAGES = ["queued", "plan", "script", "scenes", "voice", "render", "QA", "scheduled", "published"]
RANK = {s: i for i, s in enumerate(STAGES)}
CHANNELS = ("MIM", "CK", "CL")


def load_predictions(path: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("topic"):
            out[row["topic"]] = row
    return out


def detect_stage(topic: str, preds: dict[str, dict], today: date,
                 data_dir: Path | None = None, out_dir: Path | None = None) -> str:
    """Giai đoạn cao nhất mà file chứng minh được."""
    data_dir = data_dir or ROOT / "data" / "long"
    out_dir = out_dir or ROOT / "output" / "long"
    row = preds.get(topic)
    if row:
        pub = row.get("publish") or row.get("publish_at") or ""
        try:
            pd = datetime.fromisoformat(pub.replace("Z", "+00:00"))
            if pd.date() < today:
                return "published"
        except ValueError:
            pass
        return "scheduled"
    d, o = data_dir / topic, out_dir / topic
    if o.is_dir() and any((o / n).exists() for n in ("final.mp4", "final.run.json", "final.commit")):
        return "QA"
    chs = sorted(d.glob("ch[0-9][0-9].json")) if d.is_dir() else []
    if chs:
        done = [(o / c.stem / "timing.json").exists() for c in chs]
        if all(done):
            if any(o.glob("ch[0-9][0-9]/render.log")):
                return "render"
            return "voice"
        return "scenes"
    if d.is_dir() and (d / "script.md").exists():
        return "script"
    if d.is_dir() and (d / "plan.md").exists():
        return "plan"
    return "queued"


def analyse(cal: dict, preds: dict[str, dict], today: date, **kw) -> list[dict]:
    rows = []
    for day in cal["days"]:
        for ch in CHANNELS:
            lg = day["channels"][ch]["long"]
            r = {"date": day["date"], "channel": ch, "topic": lg["topic"], "machine": lg.get("machine"),
                 "target": lg.get("render_done_target"), "cal_stage": lg.get("stage"),
                 "in_capacity": lg.get("in_capacity"), "theme": lg.get("theme"), "stage": None, "late": False}
            if lg["topic"] != "TRỐNG":
                r["stage"] = detect_stage(lg["topic"], preds, today, **kw)
                tgt = date.fromisoformat(lg["render_done_target"])
                r["late"] = tgt < today and RANK[r["stage"]] < RANK["QA"]
            rows.append(r)
    return rows


def render(rows: list[dict], today: date, days: int) -> str:
    end = today + timedelta(days=days)
    out = [f"== Kế hoạch từ {today} (hôm nay), {days} ngày tới =="]
    for ch in CHANNELS:
        out.append(f"\n[{ch}]")
        for r in rows:
            if r["channel"] != ch or not (today <= date.fromisoformat(r["date"]) < end):
                continue
            if r["topic"] == "TRỐNG":
                tag = "trong năng lực" if r["in_capacity"] else "ngoài năng lực"
                out.append(f"  {r['date']}  TRỐNG ({tag}) - {r['theme']}")
            else:
                flag = "  TRỄ" if r["late"] else ""
                out.append(f"  {r['date']}  {r['topic']}  [{r['stage']}] máy={r['machine'] or '-'} "
                           f"render xong trước {r['target']}{flag}")
    late = [r for r in rows if r["late"]]
    out.append("\n== Trễ (quá ngày render xong, chưa render) ==")
    out += [f"  {r['channel']} {r['date']} {r['topic']} [{r['stage']}] hạn {r['target']}" for r in late] or ["  (không)"]
    out.append("\n== Ô trống Long cả tháng ==")
    for ch in CHANNELS:
        e = [r for r in rows if r["channel"] == ch and r["topic"] == "TRỐNG"]
        n_in = sum(1 for r in e if r["in_capacity"])
        out.append(f"  {ch}: {len(e)} ô trống ({n_in} trong năng lực ~1 Long/ngày toàn hệ thống)")
    drift = [r for r in rows if r["stage"] and r["cal_stage"] and r["stage"] != r["cal_stage"]
             and date.fromisoformat(r["date"]) >= today]
    if drift:
        out.append("\n== Calendar ghi khác file (cập nhật stage trong calendar.json) ==")
        out += [f"  {r['topic']}: calendar={r['cal_stage']} file={r['stage']}" for r in drift]
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--today", help="YYYY-MM-DD (mặc định hôm nay)")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--calendar", type=Path, default=CAL)
    ap.add_argument("--predictions", type=Path, default=PRED)
    ap.add_argument("--data-dir", type=Path, default=None, help="mặc định data/long")
    ap.add_argument("--out-dir", type=Path, default=None, help="mặc định output/long")
    a = ap.parse_args(argv)
    today = date.fromisoformat(a.today) if a.today else datetime.now(timezone.utc).astimezone().date()
    cal = json.loads(a.calendar.read_text(encoding="utf-8"))
    rows = analyse(cal, load_predictions(a.predictions), today, data_dir=a.data_dir, out_dir=a.out_dir)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(render(rows, today, a.days))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

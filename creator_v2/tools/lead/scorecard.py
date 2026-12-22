"""Thẻ điểm tuần cho Lead (Markdown). CHỈ ĐỌC file có sẵn trong repo, không gọi API YouTube.

    python tools/lead/scorecard.py [--end 2026-12-18] [--days 7] [--root <creator_v2>] [--db state.sqlite] [--no-jobs]

Nguồn: bảng upload_log (state.sqlite, mở chỉ đọc), output/ops/shorts_lab.jsonl, output/ops/predictions.jsonl +
predictions_scored.jsonl (do scripts/score_predictions.py ghi), data/ab_log.json, data/analytics/<KÊNH>/183/meta.json
(do scripts/analytics_pull_183.py ghi: chỉ để báo số liệu thật đã kéo tới ngày nào), và `tools/runners/jobs.py status`.
Thiếu nguồn thì ghi "chưa có", không bịa số. Số lượt xem thật nằm ở scripts/ops_scorecard.py (cần analytics đã kéo).
Cửa sổ tuần: [end - days + 1, end] theo UTC. "Đã đăng" = dòng upload_log done có publish_at nằm trong cửa sổ và <= bây giờ;
Long = slug long-*, còn lại = Short.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import statistics
import subprocess
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHANNELS = ("MIM", "CK", "CL")
NA = "chưa có"


def _ts(s) -> datetime | None:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)


def read_jsonl(p: Path) -> list[dict] | None:
    if not p.is_file():
        return None
    out = []
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def window(end: date, days: int, now: datetime | None = None) -> tuple[datetime, datetime]:
    start = datetime(end.year, end.month, end.day, tzinfo=timezone.utc) - timedelta(days=days - 1)
    stop = datetime(end.year, end.month, end.day, tzinfo=timezone.utc) + timedelta(days=1)
    return start, stop


def published_counts(db: Path, start: datetime, stop: datetime, now: datetime) -> dict | None:
    """{kênh: {"long": n, "short": n}}; None nếu không đọc được upload_log."""
    if not db.is_file():
        return None
    out = {c: {"long": 0, "short": 0} for c in CHANNELS}
    try:
        c = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=2)
        try:
            rows = c.execute("SELECT channel, slug, publish_at FROM upload_log WHERE state = 'done' AND publish_at IS NOT NULL").fetchall()
        finally:
            c.close()
    except sqlite3.Error:
        return None
    for ch, slug, at in rows:
        d = _ts(at)
        if ch in out and d and start <= d < stop and d <= now:
            out[ch]["long" if slug.startswith("long-") else "short"] += 1
    return out


def shorts_pass(rows: list[dict] | None, start: datetime, stop: datetime) -> dict | None:
    """{kênh: (đạt, đã chấm, chờ chấm)} cho Short đăng trong cửa sổ, từ shorts_lab.jsonl."""
    if rows is None:
        return None
    out = {c: [0, 0, 0] for c in CHANNELS}
    for r in rows:
        d = _ts(r.get("publish_at"))
        ch = r.get("channel")
        if ch not in out or not d or not (start <= d < stop):
            continue
        if r.get("verdict") in ("pass", "fail"):
            out[ch][1] += 1
            out[ch][0] += r["verdict"] == "pass"
        else:
            out[ch][2] += 1
    return {k: tuple(v) for k, v in out.items()}


def prediction_summary(preds: list[dict] | None, scored: list[dict] | None, start: datetime, stop: datetime) -> dict | None:
    """Dự đoán khớp/lệch: lấy dòng đã chấm có scored_at trong cửa sổ; đếm dự đoán còn chờ số thật."""
    if preds is None and scored is None:
        return None
    sc = [x for x in (scored or []) if "actual" in x and (d := _ts(x.get("scored_at"))) and start <= d < stop]
    keys = {(x.get("key"), x.get("topic"), x.get("horizon")) for x in (scored or []) if "actual" in x}
    waiting = 0
    for r in preds or []:
        k = r.get("video_id") or r.get("topic") or r.get("video") or "?"
        if not any(kk[0] == k for kk in keys):
            waiting += 1
    return {"scored": sc, "waiting": waiting, "total": len(preds or []),
            "has_file": scored is not None, "agg": prediction_agg(scored, preds)}


def _ratio(x: dict) -> float | None:
    """Tỉ số thực tế / điểm giữa khoảng dự đoán; tự tính khi dòng điểm cũ chưa có `ratio`."""
    r = x.get("ratio")
    if isinstance(r, (int, float)):
        return float(r)
    try:
        lo, hi = x["range"]
        mid = (float(lo) + float(hi)) / 2
        return float(x["actual"]) / mid if mid else None
    except (KeyError, TypeError, ValueError):
        return None


def prediction_agg(scored: list[dict] | None, preds: list[dict] | None) -> dict | None:
    """Gộp mọi dòng đã chấm (không chỉ trong tuần): theo kênh và theo `khuon`. None nếu chưa có dòng nào."""
    rows = [x for x in (scored or []) if "actual" in x]
    if not rows:
        return None
    khuon_of = {r.get("video_id"): r.get("khuon") for r in preds or [] if r.get("video_id") and r.get("khuon")}
    by_ch: dict[str, list[dict]] = {}
    by_kh: dict[str, list[dict]] = {}
    for x in rows:
        by_ch.setdefault(x.get("channel") or "?", []).append(x)
        by_kh.setdefault(x.get("khuon") or khuon_of.get(x.get("video_id") or x.get("key")) or NA, []).append(x)

    def stat(xs):
        rs = [r for r in map(_ratio, xs) if r is not None]
        return {"n": len(xs), "hit": sum(x.get("status") == "trúng" for x in xs),
                "low": sum(x.get("status") == "thấp hơn" for x in xs), "high": sum(x.get("status") == "cao hơn" for x in xs),
                "median": statistics.median(rs) if rs else None}
    return {"n": len(rows), "by_channel": {k: stat(v) for k, v in sorted(by_ch.items())},
            "by_khuon": {k: stat(v) for k, v in sorted(by_kh.items())}}


def _num(v) -> str:
    """Số trong bảng, không bao giờ ra dạng mũ. `:g` in 1000000 thành '1e+06' và làm tròn 1234567 còn '1.23457e+06'."""
    f = float(v)
    if f != f or f in (float("inf"), float("-inf")):
        return str(f)
    return f"{f:.0f}" if f == int(f) else f"{f:.6f}".rstrip("0").rstrip(".")


def _agg_line(name: str, st: dict) -> str:
    med = f"x{st['median']:.2f}" if st["median"] is not None else NA
    return (f"| {name} | {st['n']} | {st['hit']} ({st['hit'] / st['n']:.0%}) | {st['low']} | {st['high']} | {med} |")


def ab_summary(ab: dict | None, start: datetime, stop: datetime) -> dict | None:
    if not ab:
        return None
    tests = ab.get("tests") or []
    due = [t for t in tests if t.get("result") is None and (d := _ts(t.get("due"))) and d < stop]
    done = [t for t in tests if t.get("result") is not None]
    return {"open": sum(1 for t in tests if t.get("result") is None), "due": due, "done": len(done)}


def analytics_end(root: Path) -> dict[str, str | None]:
    out = {}
    for ch in CHANNELS:
        p = root / "data/analytics" / ch / "183" / "meta.json"
        try:
            out[ch] = json.loads(p.read_text(encoding="utf-8")).get("end")
        except (OSError, ValueError):
            out[ch] = None
    return out


def job_fail_by_step(root: Path, hours: float, timeout: float = 4.0) -> Counter | None:
    script = root / "tools/runners/jobs.py"
    if not script.is_file():
        script = Path(__file__).resolve().parents[1] / "runners/jobs.py"
    try:
        r = subprocess.run([sys.executable, str(script), "status", "--json", "--hours", str(hours)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        jobs = json.loads(r.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    c: Counter = Counter()
    for j in jobs:
        if j.get("state") == "FAIL":
            c[step_label(j.get("step") or "")] += 1
    return c


def step_label(step: str) -> str:
    """build_long.py <topic> <lệnh> -> build_long <lệnh>; script khác -> tên file."""
    m = re.search(r"build_long\.py\s+\S+\s+(\w+)", step)
    if m:
        return f"build_long {m.group(1)}"
    m = re.match(r"-m\s+([\w.]+)", step.strip())
    if m:
        return m.group(1)
    m = re.search(r"([\w.-]+\.(?:py|ps1))", step)
    return m.group(1) if m else (step.split()[0] if step.split() else "?")


def render(a_end: date, days: int, now: datetime, pub, sp, pr, ab, an, fails, root_note: str = "") -> str:
    start, stop = window(a_end, days)
    L = [f"# Thẻ điểm tuần {start.date()} .. {a_end} ({days} ngày, UTC)", ""]
    L += ["## Đã đăng trong tuần (upload_log)", ""]
    if pub is None:
        L.append(f"Long/Short: {NA} (không đọc được upload_log).")
    else:
        L += ["| kênh | Long | Short |", "|---|---|---|"]
        for ch in CHANNELS:
            L.append(f"| {ch} | {pub[ch]['long']} | {pub[ch]['short']} |")
    L += ["", "## Short qua ngưỡng (verdict 24 h, shorts_lab)", ""]
    if sp is None:
        L.append(f"{NA} (không có output/ops/shorts_lab.jsonl).")
    else:
        L += ["| kênh | đạt | đã chấm | tỷ lệ | chờ chấm |", "|---|---|---|---|---|"]
        for ch in CHANNELS:
            ok, n, wait = sp[ch]
            L.append(f"| {ch} | {ok} | {n} | {f'{ok / n:.0%}' if n else NA} | {wait} |")
    L += ["", "## Dự đoán so với số thật", ""]
    if pr is None:
        L.append(f"{NA} (không có output/ops/predictions.jsonl).")
    else:
        sc = pr["scored"]
        hit = sum(x.get("status") == "trúng" for x in sc)
        if sc:
            L.append(f"Chấm trong tuần: {len(sc)} mốc, trúng khoảng {hit} ({hit / len(sc):.0%}); "
                     f"thấp hơn {sum(x.get('status') == 'thấp hơn' for x in sc)}, cao hơn {sum(x.get('status') == 'cao hơn' for x in sc)}.")
            for x in sc:
                lo, hi = x["range"]
                L.append(f"- {x.get('channel') or '?'} {x.get('topic') or x['key']} {x['horizon']}: dự đoán {_num(lo)}-{_num(hi)}, thực {x['actual']} ({x['status']})")
        elif not pr.get("agg"):
            L.append("Chưa có dự đoán nào được chấm trong tuần (cần số thật: scripts/score_predictions.py --write sau khi kéo analytics).")
        else:
            L.append("Không có mốc nào được chấm trong tuần; số gộp từ trước tới nay ở dưới.")
        agg = pr.get("agg")
        if agg:
            head = ["| nhóm | n | trúng | thấp hơn | cao hơn | độ lệch trung vị (thực/điểm giữa) |", "|---|---|---|---|---|---|"]
            L += ["", f"Gộp từ trước tới nay ({agg['n']} mốc đã chấm; độ lệch dưới x1 là đoán cao hơn thực tế). Theo kênh:", ""] + head
            L += [_agg_line(k, v) for k, v in agg["by_channel"].items()]
            L += ["", "Theo `khuon` (n nhỏ thì chỉ để tham khảo):", ""] + head
            L += [_agg_line(k, v) for k, v in agg["by_khuon"].items()]
            L.append("")
        L.append(f"Dự đoán đã ghi: {pr['total']}; chưa có số thật: {pr['waiting']}.")
    L += ["", "## A/B (data/ab_log.json)", ""]
    if ab is None:
        L.append(f"{NA}.")
    else:
        L.append(f"Đang mở {ab['open']}, đã có kết quả {ab['done']}, đến hạn chưa đọc {len(ab['due'])}"
                 + (": " + ", ".join(f"{t.get('channel')} {t.get('video_id')}" for t in ab["due"]) if ab["due"] else "") + ".")
    L += ["", "## Số liệu thật (analytics đã kéo)", ""]
    L.append(", ".join(f"{ch} tới {an[ch] or NA}" for ch in CHANNELS) + ". Lượt xem/giờ xem: scripts/ops_scorecard.py.")
    L += ["", "## Job FAIL theo bước", ""]
    if fails is None:
        L.append(f"{NA} (không đọc được log runner).")
    elif not fails:
        L.append("Không có job FAIL trong cửa sổ log.")
    else:
        L += ["| bước | số FAIL |", "|---|---|"] + [f"| {k} | {v} |" for k, v in fails.most_common()]
    return "\n".join(L) + "\n"


def build(root: Path, db: Path, end: date, days: int = 7, now: datetime | None = None, with_jobs: bool = True) -> str:
    now = now or datetime.now(timezone.utc)
    start, stop = window(end, days)
    ops = root / "output/ops"
    ab = None
    try:
        ab = json.loads((root / "data/ab_log.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return render(end, days, now,
                  published_counts(db, start, stop, now),
                  shorts_pass(read_jsonl(ops / "shorts_lab.jsonl"), start, stop),
                  prediction_summary(read_jsonl(ops / "predictions.jsonl"), read_jsonl(ops / "predictions_scored.jsonl"), start, stop),
                  ab_summary(ab, start, stop), analytics_end(root),
                  job_fail_by_step(root, days * 24) if with_jobs else None)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--end", default=datetime.now(timezone.utc).date().isoformat())
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--db")
    ap.add_argument("--no-jobs", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    print(build(root, Path(a.db) if a.db else root / "state.sqlite", date.fromisoformat(a.end), a.days, with_jobs=not a.no_jobs))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())

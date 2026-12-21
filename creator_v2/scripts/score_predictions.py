"""Chấm dự đoán lượt xem (#672). CHỈ ĐỌC file; không gọi API, không đọc credentials.

    python scripts/score_predictions.py [--today 2026-12-20] [--write]
        [--predictions output/ops/predictions.jsonl] [--analytics-dir data/analytics] [--out output/ops/predictions_scored.jsonl]

Mỗi dòng predictions.jsonl: {"video_id", "channel", "topic", "check"|"check_at", "pred": {"views_7d": [lo, hi], "views_28d": [lo, hi]}, ...}
(views_7d/views_28d cũng được đặt ở cấp cao nhất). Số thực lấy từ data/analytics/<KÊNH>/183/{videos,video_x_day}.json
do analytics_pull_183.py ghi: tổng lượt xem N ngày lịch tính từ ngày đăng. Chỉ chấm khi đã đủ N ngày + 2 ngày trễ của API
và dữ liệu đã được kéo tới ngày đó (meta.end). Dòng chưa tới hạn / thiếu video_id / thiếu số thì báo lý do, không chấm.
--write ghi các dòng đã chấm vào predictions_scored.jsonl (thay thế theo (khoá, topic, mốc)).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

HORIZONS = {"views_7d": 7, "views_28d": 28}
LAG_DAYS = 2   # API chưa đủ số 2 ngày cuối (cùng quy ước ops_scorecard.long_medians)


def read_jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def _load(d: Path, name: str):
    p = d / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _range(row: dict, key: str):
    v = (row.get("pred") or {}).get(key, row.get(key))
    if isinstance(v, (list, tuple)) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v):
        return float(min(v)), float(max(v))
    return None


def actual_views(videos: list[dict], vday: dict, video_id: str, n: int, data_end: date | None) -> tuple[int | None, str]:
    """(tổng lượt xem n ngày lịch từ ngày đăng, lý do nếu None)."""
    v = next((x for x in videos if x.get("id") == video_id), None)
    if not v or not v.get("published_at"):
        return None, "không thấy video trong videos.json"
    pub = datetime.fromisoformat(v["published_at"].replace("Z", "+00:00")).date()
    last = pub + timedelta(days=n - 1)
    if data_end is not None and last > data_end - timedelta(days=LAG_DAYS):
        return None, f"dữ liệu analytics (tới {data_end}) chưa phủ hết {n} ngày; kéo lại bằng analytics_pull_183.py"
    block = vday.get(video_id)
    if not block:
        return None, "chưa có video_x_day cho video này"
    names = [h["name"] for h in block.get("columnHeaders", [])]
    by = {}
    for r in block.get("rows") or []:
        # Hai dạng: dòng là dict {"day", "views", ...} (analytics_pull_183 mới) hoặc list theo columnHeaders (cũ).
        d = r if isinstance(r, dict) else dict(zip(names, r))
        if "day" not in d:
            continue
        by[date.fromisoformat(str(d["day"])[:10])] = d.get("views") or 0
    return int(sum(by.get(pub + timedelta(days=i), 0) for i in range(n))), ""


def score(rows: list[dict], today: date, adir: Path) -> list[dict]:
    cache: dict[str, tuple] = {}

    def data(ch):
        if ch not in cache:
            d = adir / ch / "183"
            meta = _load(d, "meta.json") or {}
            end = date.fromisoformat(meta["end"]) if meta.get("end") else None
            cache[ch] = (_load(d, "videos.json") or [], _load(d, "video_x_day.json") or {}, end)
        return cache[ch]

    out = []
    for r in rows:
        key = r.get("video_id") or r.get("topic") or r.get("video") or "?"
        check = r.get("check") or r.get("check_at")
        for hk, n in HORIZONS.items():
            rng = _range(r, hk)
            if rng is None:
                continue
            res = {"key": key, "topic": r.get("topic"), "video_id": r.get("video_id"), "channel": r.get("channel"),
                   "horizon": hk, "range": list(rng), "scored_at": today.isoformat()}
            due = None
            if hk == "views_7d" and check:
                try:
                    due = date.fromisoformat(str(check)[:10])
                except ValueError:
                    pass
            if due and today < due:
                out.append({**res, "status": "chưa tới hạn", "note": f"hạn {due}"})
                continue
            if not r.get("video_id") or not r.get("channel"):
                out.append({**res, "status": "không chấm được", "note": "thiếu video_id/channel"})
                continue
            videos, vday, end = data(r["channel"])
            a, why = actual_views(videos, vday, r["video_id"], n, end)
            if a is None:
                out.append({**res, "status": "không chấm được", "note": why})
                continue
            hit = rng[0] <= a <= rng[1]
            out.append({**res, "actual": a, "status": "trúng" if hit else ("thấp hơn" if a < rng[0] else "cao hơn")})
    return out


def render(results: list[dict]) -> str:
    L = ["| video/topic | mốc | khoảng dự đoán | thực tế | kết quả |", "|---|---|---|---|---|"]
    for x in results:
        lo, hi = x["range"]
        L.append(f"| {x['key']} | {x['horizon']} | {lo:.0f}-{hi:.0f} | {x.get('actual', '')} | {x['status']}"
                 + (f" ({x['note']})" if x.get("note") else "") + " |")
    scored = [x for x in results if "actual" in x]
    hits = sum(x["status"] == "trúng" for x in scored)
    L.append("")
    L.append(f"Đã chấm {len(scored)}/{len(results)}; trúng khoảng {hits}" + (f" ({hits / len(scored):.0%})" if scored else ""))
    return "\n".join(L)


def write_scored(path: Path, results: list[dict]) -> int:
    new = [x for x in results if "actual" in x]
    old = read_jsonl(path)
    k = lambda x: (x.get("key"), x.get("topic"), x.get("horizon"))   # noqa: E731
    merged = {k(x): x for x in old}
    merged.update({k(x): x for x in new})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in merged.values()), encoding="utf-8")
    return len(new)


def main(argv=None) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from factory.console import utf8_console
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--today", default=date.today().isoformat())
    ap.add_argument("--predictions", default="output/ops/predictions.jsonl")
    ap.add_argument("--analytics-dir", default="data/analytics")
    ap.add_argument("--out", default="output/ops/predictions_scored.jsonl")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    results = score(read_jsonl(Path(a.predictions)), date.fromisoformat(a.today), Path(a.analytics_dir))
    print(render(results) if results else "predictions.jsonl trống hoặc không có dòng views_7d/views_28d")
    if a.write:
        print(f"đã ghi {write_scored(Path(a.out), results)} dòng chấm vào {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

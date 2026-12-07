"""Chấm dự đoán lượt xem (#672) cho FS/BUD. CHỈ ĐỌC file; không gọi API, không đọc credentials.

    python tools/ops/score_predictions.py [--today AAAA-BB-CC] [--write]
        [--predictions output/cl_staging/ops/predictions.jsonl] [--metrics-dir chunks_cache/brief]
        [--ledger output/cl_staging/long/uploaded.json] [--out output/cl_staging/ops/predictions_scored.jsonl]

Số thực: `views` trong chunks_cache/brief/metrics_<kênh>.json do `hf_brief.collect` ghi -- tổng lượt xem 7 ngày (giờ Thái
Bình Dương) tính từ ngày lên sóng, chỉ có khi cửa sổ 7 ngày đã đóng. id plan -> video_id lấy từ `video_id` trong dòng dự
đoán (upload_long ghi sau khi đăng) hoặc sổ uploaded.json.
Chỉ chấm khi hôm nay >= `check` + 2 ngày (trễ của Analytics) VÀ đã có số; nếu không thì ghi lý do, không chấm.
Kết quả: "trong khoảng" / "cao hơn" / "thấp hơn". `views_28d`: nguồn metrics chỉ có cửa sổ 7 ngày -> luôn "không chấm được".
--write ghi các dòng đã chấm vào predictions_scored.jsonl (vùng gitignore; thay thế theo (khoá, mốc)).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.ops import prediction_gate as PG  # noqa: E402

LAG_DAYS = 2
OPS = ROOT / "output" / "cl_staging" / "ops"
NOT_DUE, NO_SCORE = "chưa tới hạn", "không chấm được"
IN, HIGH, LOW = "trong khoảng", "cao hơn", "thấp hơn"


def _json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def actual_views_7d(metrics_dir: Path, channel: str | None, video_id: str) -> tuple[int | None, str]:
    """(lượt xem 7 ngày, lý do nếu None). Có `channel` thì chỉ đọc file kênh đó; không thì dò mọi metrics_*.json."""
    ch = channel.strip().lower() if isinstance(channel, str) else ""
    if ch:
        files = [metrics_dir / f"metrics_{ch}.json"]
        if not files[0].is_file():
            return None, f"không có {files[0].name} (kênh chưa có nguồn số 7 ngày; chạy hf_brief.py)"
    else:
        files = sorted(metrics_dir.glob("metrics_*.json"))
        if not files:
            return None, f"không có metrics_*.json trong {metrics_dir} (chạy hf_brief.py)"
    for f in files:
        m = _json(f, {})
        rec = m.get(video_id) if isinstance(m, dict) else None
        if isinstance(rec, dict) and isinstance(rec.get("views"), (int, float)) and not isinstance(rec.get("views"), bool):
            return int(rec["views"]), ""
    return None, "metrics chưa có số 7 ngày của video (cửa sổ chưa đóng hoặc chưa chạy lại hf_brief.py)"


def score(rows: list[dict], today: date, metrics_dir: Path, ledger: dict | None = None) -> list[dict]:
    ledger = ledger if isinstance(ledger, dict) else {}
    out = []
    for r in rows:
        key = PG.row_key(r) or (r["video_id"] if isinstance(r.get("video_id"), str) and r["video_id"] else "?")
        plain = str(key)[5:] if str(key).startswith("long-") else str(key)
        vid = (r.get("video_id") if isinstance(r.get("video_id"), str) else None) or ledger.get(key) or ledger.get(plain)
        base = {"key": key, "video_id": vid if isinstance(vid, str) else None, "channel": r.get("channel"),
                "scored_at": today.isoformat()}
        rng = PG.view_range(r, "views_7d")
        if rng is None:
            out.append({**base, "horizon": "views_7d", "range": None, "status": NO_SCORE, "note": "dòng không có views_7d hợp lệ"})
        else:
            res = {**base, "horizon": "views_7d", "range": list(rng)}
            check = PG.check_date(r)
            if check is None:
                out.append({**res, "status": NO_SCORE, "note": "thiếu ngày check"})
            elif today < check + timedelta(days=LAG_DAYS):
                out.append({**res, "status": NOT_DUE, "note": f"chấm từ {check + timedelta(days=LAG_DAYS)}"})
            elif not base["video_id"]:
                out.append({**res, "status": NO_SCORE, "note": "chưa có video_id (chưa đăng, hoặc không có trong uploaded.json)"})
            else:
                a, why = actual_views_7d(metrics_dir, r.get("channel") if isinstance(r.get("channel"), str) else None,
                                         base["video_id"])
                if a is None:
                    out.append({**res, "status": NO_SCORE, "note": why})
                else:
                    out.append({**res, "actual": a, "status": IN if rng[0] <= a <= rng[1] else (LOW if a < rng[0] else HIGH)})
        rng28 = PG.view_range(r, "views_28d")
        if rng28 is not None:
            out.append({**base, "horizon": "views_28d", "range": list(rng28), "status": NO_SCORE,
                        "note": "nguồn metrics chỉ có cửa sổ 7 ngày; 28 ngày xem tay trong Studio"})
    return out


def render(results: list[dict]) -> str:
    L = ["| video | mốc | khoảng dự đoán | thực tế | kết quả |", "|---|---|---|---|---|"]
    for x in results:
        rng = f"{x['range'][0]:.0f}-{x['range'][1]:.0f}" if x.get("range") else ""
        L.append(f"| {x['key']} | {x['horizon']} | {rng} | {x.get('actual', '')} | {x['status']}"
                 + (f" ({x['note']})" if x.get("note") else "") + " |")
    scored = [x for x in results if "actual" in x]
    hits = sum(x["status"] == IN for x in scored)
    L += ["", f"Đã chấm {len(scored)}/{len(results)}; trong khoảng {hits}" + (f" ({hits / len(scored):.0%})" if scored else "")]
    return "\n".join(L)


def write_scored(path: Path, results: list[dict]) -> int:
    new = [x for x in results if "actual" in x]
    old = [d for _, d in PG.rows(path)]
    merged = {(x["key"], x["horizon"]): x for x in old
              if isinstance(x.get("key"), str) and isinstance(x.get("horizon"), str)}
    merged.update({(x["key"], x["horizon"]): x for x in new})
    PG.atomic_write_text(path, "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in merged.values()))
    return len(new)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--today", default=date.today().isoformat())
    ap.add_argument("--predictions", default=str(PG.default_path(ROOT)))
    ap.add_argument("--metrics-dir", default=str(ROOT / "chunks_cache" / "brief"))
    ap.add_argument("--ledger", default=str(ROOT / "output" / "cl_staging" / "long" / "uploaded.json"))
    ap.add_argument("--out", default=str(OPS / "predictions_scored.jsonl"))
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    rows = [d for _, d in PG.rows(Path(a.predictions))]
    results = score(rows, date.fromisoformat(a.today), Path(a.metrics_dir), _json(Path(a.ledger), {}))
    print(render(results) if results else f"{a.predictions}: trống hoặc chưa có")
    if a.write:
        print(f"đã ghi {write_scored(Path(a.out), results)} dòng chấm vào {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

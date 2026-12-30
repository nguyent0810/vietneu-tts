"""Khoảng dự đoán NỀN cho lượt xem 7 ngày của một Long, lấy từ chính lịch sử kênh. CHỈ ĐỌC file; không gọi API.

    python scripts/prediction_baseline.py [--channels CL,MIM,CK] [--today 2026-12-30] [--since 2026-09-25]
        [--lo 0.1 --hi 0.9] [--analytics-dir data/analytics] [--backtest] [--predictions output/ops/predictions.jsonl]

Vì sao có file này: đợt chấm 12/2026 cho thấy khoảng do người đặt theo cảm giác về đề tài lệch cao có hệ thống,
còn khoảng lấy từ phân vị các Long cũ của chính kênh thì trúng nhiều hơn hẳn trên dữ liệu chưa dùng để chọn cách làm
(docs/hoc-chung/bai-hoc-tu-so-kenh-minh.md mục 1). Đây là công cụ tham khảo khi ghi dòng dự đoán, KHÔNG phải cổng:
không chặn bước nào, không sửa file nào.

Cách tính: lấy mọi Long công khai của kênh (dài hơn 185 giây) đã đủ 7 ngày lịch cộng 2 ngày trễ của API TRƯỚC ngày
đang xét, rồi lấy phân vị `--lo` và `--hi` của lượt xem 7 ngày (mặc định 10% và 90%, tức kỳ vọng trúng khoảng 8 trên 10).
Dưới 6 Long trong lịch sử thì không đưa khoảng. Số lấy từ data/analytics/<KÊNH>/183/{videos,video_x_day,meta}.json.

--since: bỏ các Long đăng trước ngày đó (dùng khi kênh đổi hướng và video đời cũ không còn đại diện).
--backtest: đi lần lượt từng Long theo ngày đăng, chỉ dùng các Long đã biết kết quả trước ngày đó để đặt khoảng,
            rồi đếm bao nhiêu Long rơi trong khoảng. Con số này cho biết khoảng nền có đáng tin trên kênh đó không.
--predictions: liệt kê các dòng dự đoán chưa có kết quả 7 ngày mà cận dưới cao hơn trung vị kênh (dấu hiệu đặt lệch cao).
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_predictions as sp  # noqa: E402  (dùng lại cách đọc video_x_day và quy ước trễ 2 ngày)

MIN_LONG_SECONDS = 185
MIN_HISTORY = 6


def duration_seconds(iso: str | None) -> int:
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", iso or "")
    if not m:
        return 0
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


def quantile(values: list[float], p: float) -> float:
    """Phân vị nội suy tuyến tính (p trong 0..1)."""
    xs = sorted(values)
    if not xs:
        raise ValueError("không có số nào")
    k = (len(xs) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def long_history(videos: list[dict], vday: dict, data_end: date | None, since: date | None = None) -> list[dict]:
    """Các Long công khai đã đủ 7 ngày: [{"id", "pub", "known", "v7"}], xếp theo ngày đăng.
    `known` là ngày sớm nhất mà kết quả 7 ngày của Long đó đã đọc được (ngày đăng + 6 + 2 ngày trễ)."""
    out, seen = [], set()
    for v in videos:
        vid = v.get("id")
        if not vid or vid in seen or not v.get("published_at"):
            continue
        seen.add(vid)
        if v.get("privacy", "public") != "public" or duration_seconds(v.get("duration")) <= MIN_LONG_SECONDS:
            continue
        views, _ = sp.actual_views(videos, vday, vid, 7, data_end)
        if views is None:
            continue
        pub = datetime.fromisoformat(v["published_at"].replace("Z", "+00:00")).date()
        if since and pub < since:
            continue
        out.append({"id": vid, "pub": pub, "known": pub + timedelta(days=6 + sp.LAG_DAYS), "v7": views})
    return sorted(out, key=lambda r: r["pub"])


def baseline(history: list[dict], as_of: date, lo: float = 0.1, hi: float = 0.9, min_n: int = MIN_HISTORY) -> dict | None:
    """Khoảng nền cho một Long đăng ngày `as_of`: chỉ dùng Long đã biết kết quả trước ngày đó. Thiếu lịch sử thì None."""
    vals = [r["v7"] for r in history if r["known"] < as_of]
    if len(vals) < min_n:
        return None
    return {"n": len(vals), "lo": quantile(vals, lo), "mid": quantile(vals, 0.5), "hi": quantile(vals, hi)}


def backtest(history: list[dict], lo: float = 0.1, hi: float = 0.9, min_n: int = MIN_HISTORY,
             since: date | None = None) -> dict:
    """Đặt khoảng cho từng Long bằng các Long biết trước nó, rồi đếm trúng. `since`: chỉ đếm Long đăng từ ngày đó."""
    res = {"n": 0, "hit": 0, "below": 0, "above": 0}
    for r in history:
        if since and r["pub"] < since:
            continue
        b = baseline(history, r["pub"], lo, hi, min_n)
        if b is None:
            continue
        res["n"] += 1
        res["below" if r["v7"] < b["lo"] else "above" if r["v7"] > b["hi"] else "hit"] += 1
    return res


def high_predictions(rows: list[dict], channel: str, base: dict, scored_ids: set[str] = frozenset()) -> list[tuple[str, float]]:
    """(topic, cận dưới) của các dòng dự đoán thuộc `channel` có cận dưới views_7d cao hơn trung vị nền.
    Bỏ qua video đã có kết quả 7 ngày (`scored_ids`): những dòng đó để bộ chấm lo."""
    out = []
    for r in rows:
        rng = sp._range(r, "views_7d")
        if r.get("channel") == channel and rng and rng[0] > base["mid"] and r.get("video_id") not in scored_ids:
            out.append((r.get("topic") or r.get("video_id") or "?", rng[0]))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Khoảng dự đoán nền theo lịch sử kênh (chỉ đọc).")
    ap.add_argument("--channels", default="CL,MIM,CK")
    ap.add_argument("--analytics-dir", default="data/analytics")
    ap.add_argument("--today")
    ap.add_argument("--since")
    ap.add_argument("--lo", type=float, default=0.1)
    ap.add_argument("--hi", type=float, default=0.9)
    ap.add_argument("--backtest", action="store_true")
    ap.add_argument("--predictions")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from factory.console import utf8_console
    utf8_console()
    today = date.fromisoformat(a.today) if a.today else date.today()
    since = date.fromisoformat(a.since) if a.since else None
    adir = Path(a.analytics_dir)
    preds = sp.read_jsonl(Path(a.predictions)) if a.predictions else []
    for ch in [c.strip() for c in a.channels.split(",") if c.strip()]:
        d = adir / ch / "183"
        meta = sp._load(d, "meta.json") or {}
        end = date.fromisoformat(meta["end"]) if meta.get("end") else None
        hist = long_history(sp._load(d, "videos.json") or [], sp._load(d, "video_x_day.json") or {}, end, since)
        b = baseline(hist, today, a.lo, a.hi)
        if b is None:
            print(f"{ch}: mới có {len(hist)} Long đủ 7 ngày, chưa đủ {MIN_HISTORY} để đặt khoảng nền.")
            continue
        print(f"{ch}: khoảng nền lượt xem 7 ngày = {b['lo']:.0f} đến {b['hi']:.0f} (trung vị {b['mid']:.0f}, từ {b['n']} Long; "
              f"phân vị {a.lo:.0%} và {a.hi:.0%}).")
        if a.backtest:
            t = backtest(hist, a.lo, a.hi)
            if t["n"]:
                print(f"    thử lại trên lịch sử: trúng {t['hit']}/{t['n']}, thấp hơn khoảng {t['below']}, cao hơn khoảng {t['above']}.")
        high = high_predictions(preds, ch, b, {r["id"] for r in hist})
        if high:
            print(f"    {len(high)} dự đoán chưa có kết quả đặt cận dưới cao hơn trung vị kênh (mỗi dòng cần một lý do riêng của đề): "
                  + ", ".join(f"{t} ({v:.0f})" for t, v in high))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

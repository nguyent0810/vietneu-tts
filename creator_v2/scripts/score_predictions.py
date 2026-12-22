"""Chấm dự đoán lượt xem (#672). CHỈ ĐỌC file; không gọi API, không đọc credentials.

    python scripts/score_predictions.py [--today 2026-12-20] [--write]
        [--predictions output/ops/predictions.jsonl] [--analytics-dir data/analytics] [--out output/ops/predictions_scored.jsonl]

Mỗi dòng predictions.jsonl: {"video_id", "channel", "topic", "check"|"check_at", "pred": {"views_7d": [lo, hi], "views_28d": [lo, hi]}, ...}
(views_7d/views_28d cũng được đặt ở cấp cao nhất). Số thực lấy từ data/analytics/<KÊNH>/183/{videos,video_x_day}.json
do analytics_pull_183.py ghi: tổng lượt xem N ngày lịch tính từ ngày đăng. Chỉ chấm khi đã đủ N ngày + 2 ngày trễ của API
và dữ liệu đã được kéo tới ngày đó (meta.end). Dòng chưa tới hạn / thiếu video_id / thiếu số thì báo lý do, không chấm.
--write ghi các dòng đã chấm vào predictions_scored.jsonl (thay thế theo (khoá, topic, mốc)).

Tên trường đọc cả dạng cũ lẫn mới (chuẩn hoá lúc đọc, sổ không bị sửa): check | check_at (hạn mốc 7 ngày),
ctr | ctr_pct, avp | avp_pct. Ngoài lượt xem còn chấm CTR và AVP (đơn vị %) khi sổ video (#975, tools/lead/video_ledger.py,
đọc chỉ đọc; đổi bằng --ledger hoặc biến VIDEO_LEDGER_DB) đã có số thật; chưa có thì ghi "chưa có số", không ghi 0 và không tính trượt.
Mỗi dòng đã chấm kèm `ratio` (thực tế / điểm giữa khoảng dự đoán) và `direction` (trong khoảng | thấp hơn khoảng | cao hơn khoảng).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

HORIZONS = {"views_7d": 7, "views_28d": 28}
# Mốc lấy từ sổ video, không theo ngày lịch: tên mốc -> các tên trường của dòng dự đoán (mới trước hay cũ trước đều được)
LEDGER_HORIZONS = {"ctr": ("ctr", "ctr_pct"), "avp": ("avp", "avp_pct")}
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
    names = LEDGER_HORIZONS.get(key, (key,))
    pred = row.get("pred") or {}
    v = next((x for n in names for x in (pred.get(n), row.get(n)) if x is not None), None)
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


def _ledger_module():
    lead = str(Path(__file__).resolve().parents[1] / "tools" / "lead")
    if lead not in sys.path:
        sys.path.insert(0, lead)
    import video_ledger
    return video_ledger


def open_ledger_ro(path=None):
    """(kết nối chỉ đọc, ghi chú). Chưa có kho hoặc lỗi mở thì (None, lý do): không phải lỗi, chỉ là chưa có số."""
    try:
        vl = _ledger_module()
        return vl.open_ledger(path, readonly=True), ""
    except FileNotFoundError:
        return None, "chưa có sổ video"
    except Exception as e:  # noqa: BLE001
        return None, f"không mở được sổ video ({type(e).__name__})"


def deviation(rng, actual) -> tuple[float | None, str]:
    """(thực tế / điểm giữa khoảng, hướng lệch). Điểm giữa 0 thì không có tỉ số."""
    mid = (rng[0] + rng[1]) / 2
    ratio = round(actual / mid, 3) if mid else None
    direction = "thấp hơn khoảng" if actual < rng[0] else ("cao hơn khoảng" if actual > rng[1] else "trong khoảng")
    return ratio, direction


def score(rows: list[dict], today: date, adir: Path, ledger=None, with_ledger: bool = False,
          ledger_note: str = "chưa có sổ video") -> list[dict]:
    """with_ledger=True: chấm thêm CTR/AVP từ `ledger` (kết nối video_ledger, có thể None = chưa có sổ)."""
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
        horizons = {**HORIZONS, **({k: None for k in LEDGER_HORIZONS} if with_ledger else {})}
        for hk, n in horizons.items():
            rng = _range(r, hk)
            if rng is None:
                continue
            res = {"key": key, "topic": r.get("topic"), "video_id": r.get("video_id"), "channel": r.get("channel"),
                   "horizon": hk, "range": list(rng), "scored_at": today.isoformat()}
            if r.get("khuon"):
                res["khuon"] = r["khuon"]
            due = None
            if hk in ("views_7d", "ctr", "avp") and check:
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
            if hk in LEDGER_HORIZONS:
                a, info = None, None
                if ledger is not None:
                    try:
                        info = _ledger_module().metric_info(ledger, r["video_id"], hk)
                    except Exception:  # noqa: BLE001
                        info = None
                    a = info["value"] if info else None
                if a is not None and due and info.get("day"):
                    try:
                        obs_day = date.fromisoformat(str(info["day"])[:10])
                    except ValueError:
                        obs_day = None
                    if obs_day and obs_day < due:     # số Studio thu trước hạn chấm thì chưa dùng được
                        out.append({**res, "status": "chưa có số",
                                    "note": f"số mới nhất trong sổ là ngày {obs_day}, trước hạn chấm {due}"})
                        continue
                if a is None:
                    out.append({**res, "status": "chưa có số",
                                "note": ledger_note if ledger is None else "sổ video chưa có số của video này"})
                    continue
                res["obs_day"], res["obs_metric"] = info.get("day"), info.get("metric")
            else:
                videos, vday, end = data(r["channel"])
                a, why = actual_views(videos, vday, r["video_id"], n, end)
                if a is None:
                    out.append({**res, "status": "không chấm được", "note": why})
                    continue
            hit = rng[0] <= a <= rng[1]
            ratio, direction = deviation(rng, a)
            out.append({**res, "actual": a, "status": "trúng" if hit else ("thấp hơn" if a < rng[0] else "cao hơn"),
                        "ratio": ratio, "direction": direction})
    return out


def fmt_num(v) -> str:
    """Số trong bảng, không bao giờ ra dạng mũ. `:g` in 1000000 thành '1e+06' và làm tròn 1234567 còn '1.23457e+06'."""
    f = float(v)
    if f != f or f in (float("inf"), float("-inf")):
        return str(f)
    return f"{f:.0f}" if f == int(f) else f"{f:.6f}".rstrip("0").rstrip(".")


def render(results: list[dict]) -> str:
    L = ["| video/topic | mốc | khoảng dự đoán | thực tế | kết quả |", "|---|---|---|---|---|"]
    for x in results:
        lo, hi = x["range"]
        L.append(f"| {x['key']} | {x['horizon']} | {fmt_num(lo)}-{fmt_num(hi)} | {x.get('actual', '')} | {x['status']}"
                 + (f", lệch x{fmt_num(x['ratio'])}" if x.get("ratio") is not None else "")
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
    # CTR/AVP lấy "số mới nhất" nên đã chấm một lần thì đóng (ADR 0015): không ghi đè, để con số không trôi theo mỗi lần kéo
    new = [x for x in new if not (x.get("horizon") in LEDGER_HORIZONS and "actual" in merged.get(k(x), {}))]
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
    ap.add_argument("--ledger", help="đường dẫn kho sổ video (mặc định theo VIDEO_LEDGER_DB hoặc data/analytics/video_ledger.sqlite)")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    conn, note = open_ledger_ro(a.ledger)
    if conn is None:
        print(f"{note}: CTR/AVP chưa chấm được")
    try:
        results = score(read_jsonl(Path(a.predictions)), date.fromisoformat(a.today), Path(a.analytics_dir),
                        ledger=conn, with_ledger=True, ledger_note=note)
    finally:
        if conn is not None:
            conn.close()
    print(render(results) if results else "predictions.jsonl trống hoặc không có dòng views_7d/views_28d")
    if a.write:
        print(f"đã ghi {write_scored(Path(a.out), results)} dòng chấm vào {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

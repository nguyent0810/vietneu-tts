"""Bảng điểm tuần + sổ YPP cho MIM/CK/CL (issue #654). CHỈ ĐỌC, không gọi mạng.

Đọc số API do `scripts/analytics_pull_183.py` ghi (data/analytics/<KÊNH>/183/*.json) và, nếu có, bản tóm tắt
Studio (`webauto studio collect` -> summary.json) rồi ghi output/ops/<ngày --end>/scorecard.md (ngoài git).

    python scripts/analytics_pull_183.py --end 2026-12-06           # Lead chạy, có gọi API
    python scripts/ops_scorecard.py --end 2026-12-06 [--studio-dir output/webauto/studio]

Thư mục Studio: <studio-dir>/<KÊNH>/summary.json (hoặc <studio-dir>/<KÊNH>.json). Không có thì cột Studio để trống.
Con số chính thức của YPP là bộ đếm trong Studio > Kiếm tiền; số ở đây chỉ là ước lượng từ API.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
CHANNELS = ["MIM", "CK", "CL"]
SHORT_MAX_S = 180
LONG_TYPES = {"videoOnDemand", "liveStream"}  # giờ xem Long tính cho YPP
SOURCES = ["END_SCREEN", "PLAYLIST", "SHORTS_CONTENT_LINKS"]
THRESHOLDS = (4000, 8000)
MAX_DAYS = 730


def _load(d: Path, name: str):
    p = d / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def duration_s(iso: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def is_long(v: dict) -> bool:
    return duration_s(v.get("duration", "")) > SHORT_MAX_S


def _rows(block) -> list[dict]:
    return (block or {}).get("rows") or [] if isinstance(block, dict) and block.get("ok", True) else []


def long_daily_hours(by_day_type: list[dict]) -> dict[date, float]:
    out: dict[date, float] = {}
    for r in by_day_type:
        if r.get("creatorContentType") in LONG_TYPES:
            d = date.fromisoformat(r["day"])
            out[d] = out.get(d, 0.0) + (r.get("estimatedMinutesWatched") or 0) / 60
    return out


def ypp_ledger(daily: dict[date, float], end: date, subs: int | None) -> dict:
    """Sổ YPP từ giờ Long theo ngày. Mô phỏng từng ngày: thêm tốc độ 4 tuần, bỏ ngày rơi khỏi cửa sổ 365 ngày."""
    start = end - timedelta(days=364)
    window = [daily.get(start + timedelta(days=i), 0.0) for i in range(365)]
    total = sum(window)
    last28 = sum(daily.get(end - timedelta(days=i), 0.0) for i in range(28))
    rate = last28 / 28
    falling30 = sum(window[:30])
    eta = {}
    for thr in THRESHOLDS:
        if total >= thr:
            eta[thr] = {"days": 0, "date": end.isoformat()}
            continue
        cur, q, found = total, list(window), None
        for k in range(1, MAX_DAYS + 1):
            cur += rate - q.pop(0)
            q.append(rate)
            if cur >= thr:
                found = k
                break
        eta[thr] = ({"days": found, "date": (end + timedelta(days=found)).isoformat()} if found else None)
    return {"subs": subs, "hours_365": round(total, 1), "falling_30d": round(falling30, 1),
            "rate_4w_per_week": round(rate * 7, 1), "eta": eta}


def sum_by_type(rows: list[dict], key: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for r in rows:
        t = r.get("creatorContentType", "?")
        out[t] = out.get(t, 0) + (r.get(key) or 0)
    return out


def source_views(chan_win: dict) -> dict[str, dict[str, int]]:
    """{cửa sổ: {nguồn: lượt xem}} (mọi loại nội dung) và riêng Long/Short."""
    res = {}
    for w in ("d7", "d28"):
        rows = _rows((chan_win.get(w) or {}).get("type_x_source"))
        per = {s: {"all": 0, "long": 0, "short": 0} for s in SOURCES}
        for r in rows:
            s = r.get("insightTrafficSourceType")
            if s in per:
                v = r.get("views") or 0
                per[s]["all"] += v
                per[s]["short" if r.get("creatorContentType") == "shorts" else "long"] += v
        res[w] = per
    return res


def long_medians(videos: list[dict], vday: dict, end: date, horizon_days: int = 90) -> dict:
    """Trung vị lượt xem Long ở mốc 72 giờ (3 ngày lịch từ ngày đăng) và 7 ngày; chỉ video đã đủ tuổi."""
    v72, v7 = [], []
    for v in videos:
        if v.get("privacy") != "public" or not is_long(v) or v["id"] not in vday:
            continue
        pub = datetime.fromisoformat(v["published_at"].replace("Z", "+00:00")).date()
        if (end - pub).days > horizon_days:
            continue
        rows = _rows(vday[v["id"]])
        by = {date.fromisoformat(r["day"]): r.get("views") or 0 for r in rows}
        for n, acc in ((3, v72), (7, v7)):
            if pub + timedelta(days=n - 1) <= end - timedelta(days=2):  # 2 ngày cuối API chưa đủ
                acc.append(sum(by.get(pub + timedelta(days=i), 0) for i in range(n)))
    med = lambda a: statistics.median(a) if a else None  # noqa: E731
    return {"n72": len(v72), "med72": med(v72), "n7": len(v7), "med7": med(v7)}


def studio_totals(studio_dir: Path | None, ch: str) -> dict | None:
    if not studio_dir:
        return None
    for p in (studio_dir / ch / "summary.json", studio_dir / f"{ch}.json"):
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8")).get("channel_totals") or {}
    return None


def channel_report(ch: str, adir: Path, end: date, studio_dir: Path | None) -> dict:
    d = adir / ch / "183"
    if not d.exists():
        return {"channel": ch, "missing": f"chưa có dữ liệu API ở {d.as_posix()}"}
    meta = _load(d, "meta.json") or {}
    win = (_load(d, "channel_windows.json") or {})
    videos = _load(d, "videos.json") or []
    vday = _load(d, "video_x_day.json") or {}
    stats = (_load(d, "channel.json") or {}).get("statistics", {})
    subs = int(stats["subscriberCount"]) if "subscriberCount" in stats else None
    daily = long_daily_hours(_rows((win.get("d365") or {}).get("by_day_type")))
    d28t = sum_by_type(_rows((win.get("d28") or {}).get("by_type")), "subscribersGained")
    d28v = sum_by_type(_rows((win.get("d28") or {}).get("by_type")), "views")
    return {"channel": ch, "api_end": meta.get("end"), "windows": meta.get("windows"),
            "stale": bool(meta.get("end") and meta["end"] != end.isoformat()),
            "ypp": ypp_ledger(daily, end, subs), "sources": source_views(win),
            "medians": long_medians(videos, vday, end), "subs_by_type": d28t, "views_by_type": d28v,
            "studio": studio_totals(studio_dir, ch)}


def _n(x, nd=0):
    return "" if x is None else (f"{x:,.{nd}f}" if nd else f"{x:,.0f}")


def render(reports: list[dict], end: date) -> str:
    L = [f"# Bảng điểm tuần, kết thúc {end.isoformat()}", "",
         "Số API là ước lượng; con số chính thức của YPP là bộ đếm Studio > Kiếm tiền. 2 ngày cuối của API thường chưa đủ. "
         "Ô trống = chưa có dữ liệu (Studio chưa collect hoặc API chưa kéo).", ""]
    for r in reports:
        L += [f"## {r['channel']}", ""]
        if r.get("missing"):
            L += [f"_{r['missing']}_", ""]
            continue
        if r["stale"]:
            L += [f"**Cảnh báo:** dữ liệu API kéo tới {r['api_end']}, khác --end.", ""]
        y = r["ypp"]
        L += ["### Sổ YPP", "", "| Chỉ số | Giá trị |", "|---|---|",
              f"| Sub (API) | {_n(y['subs'])} |", f"| Giờ Long 365 ngày | {_n(y['hours_365'], 1)} |",
              f"| Giờ sắp rơi khỏi cửa sổ (30 ngày tới) | {_n(y['falling_30d'], 1)} |",
              f"| Tốc độ 4 tuần (giờ Long/tuần) | {_n(y['rate_4w_per_week'], 1)} |"]
        for thr in THRESHOLDS:
            e = y["eta"][thr]
            L.append(f"| Ngày dự kiến đạt {thr:,} giờ | " + (f"{e['date']} (sau {e['days']} ngày)" if e else f"không đạt trong {MAX_DAYS} ngày ở tốc độ này") + " |")
        L += ["", "### Nguồn kéo người xem (lượt xem; Long / Short)", "", "| Nguồn | 7 ngày | 28 ngày |", "|---|---|---|"]
        for s in SOURCES:
            c = lambda w: f"{_n(r['sources'][w][s]['all'])} ({_n(r['sources'][w][s]['long'])} / {_n(r['sources'][w][s]['short'])})"  # noqa: E731
            L.append(f"| {s} | {c('d7')} | {c('d28')} |")
        m = r["medians"]
        L += ["", "### Long mới (90 ngày gần nhất, đã đủ tuổi)", "", "| Mốc | Trung vị lượt xem | Số video |", "|---|---|---|",
              f"| 72 giờ | {_n(m['med72'], 1)} | {m['n72']} |", f"| 7 ngày | {_n(m['med7'], 1)} | {m['n7']} |",
              "", "### Sub mới 28 ngày theo loại", "", "| Loại | Sub mới | Lượt xem |", "|---|---|---|"]
        for t in sorted(set(r["subs_by_type"]) | set(r["views_by_type"])):
            L.append(f"| {t} | {_n(r['subs_by_type'].get(t))} | {_n(r['views_by_type'].get(t))} |")
        L += ["", "### Studio (CTR, lượt hiển thị)", ""]
        st = r["studio"]
        if not st:
            L += ["_Chưa có dữ liệu Studio cho kênh này (chạy `webauto studio collect`)._"]
        else:
            L += ["| Kỳ | Lượt xem | Lượt hiển thị | CTR % |", "|---|---|---|---|"]
            for p, t in st.items():
                L.append(f"| {p} | {_n(t.get('views'))} | {_n(t.get('impressions'))} | {_n(t.get('ctr'), 2)} |")
        L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()  # console Windows cp1252 không in được tiếng Việt
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", action="append")
    ap.add_argument("--end", default=(date.today() - timedelta(days=1)).isoformat())
    ap.add_argument("--analytics-dir", default="data/analytics")
    ap.add_argument("--studio-dir", default=None)
    ap.add_argument("--out", default="output/ops")
    a = ap.parse_args(argv)
    end = date.fromisoformat(a.end)
    sd = Path(a.studio_dir) if a.studio_dir else None
    reports = [channel_report(c, Path(a.analytics_dir), end, sd) for c in a.channel or CHANNELS]
    out = Path(a.out) / end.isoformat() / "scorecard.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(reports, end), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

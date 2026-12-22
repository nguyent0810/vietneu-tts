"""Hỏi sổ video (#975): đặc trưng sản xuất nào đi cùng kết quả tốt hơn. Công cụ ĐO, không phải cổng, không chọn đề.

    python tools/lead/learn.py by <đặc trưng> --metric views_7d|views_28d|avp|ctr [--channel CK] [--kind long|short] [--min-n 5]
    python tools/lead/learn.py show <video_id> [--history]
    python tools/lead/learn.py ingest-api [--channel CK]        # bản chụp analytics_pull_183 -> chuỗi theo ngày
    python tools/lead/learn.py ingest-studio <thư mục> --channel CK   # thư mục `webauto studio collect` xuất
    python tools/lead/learn.py features [--channel CK]          # dựng lại bảng đặc trưng từ spec/plan/sổ đa dạng/upload_log
    python tools/lead/learn.py backfill [--studio CK=<thư mục> ...]   # ingest-api + features (+ Studio), bù lịch sử

Chạy từ creator_v2/. Kho: data/analytics/video_ledger.sqlite (ngoài git); đổi bằng --db hoặc biến VIDEO_LEDGER_DB.
`by`, `show` chỉ đọc. Cách tính các số đo: docstring đầu tools/lead/video_ledger.py (ADR 0015).
Đặc trưng gom nhóm: khuon, dang, cum_cau, lang_kinh, look, bgm, hook_type, topic_cluster, publish_hour, ... (cột của bảng features).
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import ledger_ingest as li  # noqa: E402
import video_ledger as vl  # noqa: E402

METRICS = ("views_7d", "views_28d", "avp", "ctr")
METRIC_NOTE = {
    "views_7d": "lượt xem 7 ngày PT đầu tiên (ADR 0015), chỉ video đã đủ số của ngày cuối cửa sổ",
    "views_28d": "lượt xem cửa sổ 28 ngày trượt, lần kéo mới nhất đủ 28 ngày tuổi",
    "avp": "% thời lượng xem trung bình, số đo mới nhất (ưu tiên trọn đời)",
    "ctr": "CTR (%) từ Studio, số đo mới nhất (ưu tiên trọn đời)",
}
NO_VALUE = "(trống)"


def _fmt(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".") if abs(x) >= 100 else f"{x:.2f}".rstrip("0").rstrip(".")


def cmd_by(a, out=print) -> int:
    conn = vl.open_ledger(a.db, readonly=True)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(features)")}
    if a.feature not in cols or a.feature in ("video_id", "built_at"):
        print(f"đặc trưng lạ: {a.feature}. Có: {', '.join(sorted(cols - {'video_id', 'built_at'}))}", file=sys.stderr)
        return 2
    where, args = [], []
    if a.channel:
        where.append("channel=?"); args.append(a.channel.upper())
    if a.kind:
        where.append("kind=?"); args.append(a.kind)
    rows = conn.execute(f"SELECT video_id, {a.feature} AS f FROM features" + (" WHERE " + " AND ".join(where) if where else ""),
                        args).fetchall()
    groups: dict[str, list[float]] = {}
    skipped = 0
    for r in rows:
        val = vl.get_metric(conn, r["video_id"], a.metric)
        if val is None:
            skipped += 1
            continue
        groups.setdefault(NO_VALUE if r["f"] in (None, "") else str(r["f"]), []).append(val)
    scope = ", ".join(x for x in (f"kênh {a.channel.upper()}" if a.channel else "", f"loại {a.kind}" if a.kind else "") if x)
    out(f"Trung vị {a.metric} theo {a.feature}" + (f" ({scope})" if scope else ""))
    out(f"  {a.metric}: {METRIC_NOTE[a.metric]}")
    out("  Khoảng = khoảng tin cậy ~95% của trung vị (theo thứ hạng nhị thức). n nhỏ thì khoảng rất rộng.")
    if not groups:
        out(f"  Chưa có video nào có số {a.metric} (bỏ qua {skipped} video chưa có số).")
        return 0
    ranked = sorted(((g, v) for g, v in groups.items() if len(v) >= a.min_n), key=lambda t: -vl.median_ci(t[1])[0])
    small = sorted(((g, v) for g, v in groups.items() if len(v) < a.min_n), key=lambda t: (-len(t[1]), t[0]))
    out(f"  {'#':>2}  {'giá trị':<40} {'n':>4}  {'trung vị':>10}  khoảng")
    for i, (g, v) in enumerate(ranked, 1):
        med, lo, hi = vl.median_ci(v)
        out(f"  {i:>2}  {g[:40]:<40} {len(v):>4}  {_fmt(med):>10}  {_fmt(lo)} .. {_fmt(hi)}")
    for g, v in small:
        med = vl.median_ci(v)[0]
        out(f"  {'-':>2}  {g[:40]:<40} {len(v):>4}  {_fmt(med):>10}  chưa đủ mẫu (n < {a.min_n}), không xếp hạng")
    out(f"  Bỏ qua {skipped} video chưa có số {a.metric}. Mẫu nhỏ chỉ là gợi ý để đào tiếp, không phải kết luận.")
    return 0


def cmd_show(a, out=print) -> int:
    conn = vl.open_ledger(a.db, readonly=True)
    meta, feat = vl.get_video_meta(conn, a.video_id), vl.get_features(conn, a.video_id)
    ser = vl.get_series(conn, a.video_id, history=a.history)
    if not (meta or feat or ser):
        out(f"{a.video_id}: không có trong sổ.")
        return 1
    if meta:
        out("meta: " + ", ".join(f"{k}={v}" for k, v in meta.items() if v is not None and k != "video_id"))
    if feat:
        out("đặc trưng: " + ", ".join(f"{k}={v}" for k, v in feat.items()
                                      if v is not None and k not in ("video_id", "built_at", "scene_counts") and not k.endswith("_raw")))
    for m in METRICS:
        info = vl.metric_info(conn, a.video_id, m)
        out(f"{m}: " + ("chưa có" if info is None else f"{_fmt(info['value'])}  ({info['basis']}; ngày {info['day']}, nguồn {info['source']})"))
    out("chuỗi theo ngày" + (" (mọi lần quan sát)" if a.history else " (lần quan sát mới nhất)") + ":")
    for r in ser:
        out(f"  {r['day']}  {r['source']:<7} {r['metric']:<16} {_fmt(r['value']):>10}" + (f"  kéo {r['fetched_at']}" if a.history else ""))
    return 0


def _print_rep(name: str, rep: dict, out=print) -> None:
    out(f"{name}: +{rep['added']} dòng mới / {rep['seen']} quan sát")
    for w in rep["warnings"]:
        out(f"  ! {w}")


def cmd_ingest_api(a, out=print) -> int:
    conn = vl.open_ledger(a.db)
    base = Path(a.analytics_dir or Path(a.root) / "data" / "analytics")
    got = 0
    for ch in [a.channel.upper()] if a.channel else li.CHANNELS:
        d = base / ch / "183"
        if not d.is_dir():
            out(f"{ch}: thiếu thư mục {d.as_posix()}")
            continue
        rep = li.ingest_api(conn, d, ch)
        got += rep["seen"]
        _print_rep(f"ingest-api {ch}", rep, out)
    return 0 if got else 1


def cmd_ingest_studio(a, out=print) -> int:
    conn = vl.open_ledger(a.db)
    rep = li.ingest_studio(conn, Path(a.folder), a.channel.upper())
    _print_rep(f"ingest-studio {a.channel.upper()}", rep, out)
    return 0 if rep["seen"] else 1


def cmd_features(a, out=print) -> int:
    conn = vl.open_ledger(a.db)
    chs = (a.channel.upper(),) if a.channel else li.CHANNELS
    rep = li.build_features(conn, Path(a.root), chs, Path(a.state) if a.state else None)
    out(f"features: {rep['added']} dòng (trên {rep['seen']} video upload_log done)")
    for w in rep["warnings"][:30]:
        out(f"  ! {w}")
    if len(rep["warnings"]) > 30:
        out(f"  ... còn {len(rep['warnings']) - 30} cảnh báo")
    return 0 if rep["seen"] else 1


def cmd_backfill(a, out=print) -> int:
    a.channel = None
    code = cmd_ingest_api(a, out)
    for spec in a.studio or []:
        ch, _, folder = spec.partition("=")
        if not folder:
            out(f"--studio cần dạng KÊNH=<thư mục>: {spec}")
            continue
        a.folder, a.channel = folder, ch
        cmd_ingest_studio(a, out)
    a.channel = None
    cmd_features(a, out)
    return code


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Hỏi sổ video (#975). by/show chỉ đọc.")
    ap.add_argument("--db", default=None, help="file kho (mặc định data/analytics/video_ledger.sqlite hoặc $VIDEO_LEDGER_DB)")
    ap.add_argument("--root", default=str(li.ROOT), help="thư mục creator_v2")
    s = ap.add_subparsers(dest="cmd", required=True)
    p = s.add_parser("by", help="trung vị một số đo theo giá trị một đặc trưng")
    p.add_argument("feature")
    p.add_argument("--metric", choices=METRICS, required=True)
    p.add_argument("--channel")
    p.add_argument("--kind", choices=("long", "short"))
    p.add_argument("--min-n", type=int, default=5, dest="min_n")
    p.set_defaults(fn=cmd_by)
    p = s.add_parser("show", help="chuỗi theo ngày của một video")
    p.add_argument("video_id")
    p.add_argument("--history", action="store_true", help="in cả các lần quan sát cũ")
    p.set_defaults(fn=cmd_show)
    p = s.add_parser("ingest-api", help="nạp bản chụp analytics_pull_183")
    p.add_argument("--channel")
    p.add_argument("--analytics-dir", dest="analytics_dir", default=None)
    p.set_defaults(fn=cmd_ingest_api)
    p = s.add_parser("ingest-studio", help="nạp thư mục webauto studio collect")
    p.add_argument("folder")
    p.add_argument("--channel", required=True)
    p.set_defaults(fn=cmd_ingest_studio)
    p = s.add_parser("features", help="dựng bảng đặc trưng")
    p.add_argument("--channel")
    p.add_argument("--state", default=None, help="state.sqlite (mặc định <root>/state.sqlite, mở chỉ đọc)")
    p.set_defaults(fn=cmd_features)
    p = s.add_parser("backfill", help="bù lịch sử một lần: ingest-api + (Studio) + features")
    p.add_argument("--analytics-dir", dest="analytics_dir", default=None)
    p.add_argument("--state", default=None)
    p.add_argument("--studio", action="append", help="KÊNH=<thư mục studio collect>, lặp được")
    p.set_defaults(fn=cmd_backfill)
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    try:
        return a.fn(a)
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        return 1
    except sqlite3.Error as e:
        print(f"lỗi kho: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.path.insert(0, str(li.ROOT))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()
    raise SystemExit(main())

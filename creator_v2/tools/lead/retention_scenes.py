"""Giữ chân theo cảnh và theo câu cho Long MIM/CK/CL (#981). Công cụ ĐO và IN, không phải cổng, không phải hạn ngạch.

    python tools/lead/retention_scenes.py one <topic> --curve <file.json> [--min-views 100] [--json|--csv] [--ghi] [--db ...]
    python tools/lead/retention_scenes.py agg [--channel CK] [--min-views 100] [--min-n 5] [--db ...]
    python tools/lead/retention_scenes.py sheet [--channel CK] [--top 10] [--min-views 100] [--out <file.md>] [--db ...]

Chạy từ creator_v2/. KHÔNG gọi API YouTube, không giải mã video. Mọi lệnh chỉ đọc, trừ `one --ghi`.

Dạng file đường cong (`--curve`), JSON. Hai dạng đều nhận:
  1. Danh sách điểm đo như API trả: [{"elapsedVideoTimeRatio": 0.01, "audienceWatchRatio": 0.93}, ...]
     (khi đó cần `--duration <giây>`, `--video-id`, `--views` nếu muốn ghi sổ và chừa video ít lượt xem).
  2. Đối tượng: {"video_id": "...", "channel": "CK", "duration_s": 600, "views": 250,
                 "curve": [ ...danh sách điểm đo như trên... ]}
     Cờ trên dòng lệnh thắng giá trị trong file. `rows` hoặc `points` cũng được nhận thay cho `curve`.
Hiện chưa công cụ nào của creator_v2 lưu đường cong theo video cho ba kênh (monitor.py chỉ giữ số `ret1`), nên file này
do người chạy kéo bằng công cụ riêng rồi đặt vào. Đường cong API theo phần trăm thời lượng: Long 20 phút, mỗi điểm
đo khoảng 12 giây. Cảnh ngắn hơn một điểm đo được GỘP với cảnh liền kề (nhóm), vì không đo riêng được.

Ghép mốc: thời lượng chương lấy từ `output/long/<topic>/chNN/timing.json` (cộng dồn qua các chương ra mốc cả video);
cảnh và câu lấy từ `data/long/<topic>/chNN.json` (`scenes[].at` là chỉ số dòng, hoặc [chỉ số, từ]) cùng `timing.json`.
Chương thiếu `timing.json`: báo rõ, bỏ qua chương đó, các chương còn lại vẫn xử lý (thời lượng chương thiếu được ước
từ phần dư của cả video nếu biết).

Cách đọc số:
  giữ chân (%) = audienceWatchRatio x 100, nội suy tuyến tính theo giây.
  độ dốc = (giữ chân cuối cảnh - đầu cảnh) tính theo điểm % trên phút. Âm = người xem rời.
  tương đối = độ dốc cảnh - độ dốc trung bình cả video. Cảnh ở cuối video luôn ít người hơn, nên chỉ so tương đối.
  điểm rơi = mất từ 4 điểm % trở lên trong một cảnh/nhóm (ADR 0002: chỉ tin một lần rơi khi mất >= 4 điểm hoặc lặp lại).
`agg` chuẩn hoá thêm theo vị trí (mở bài, giữa, kết): trừ trung bình độ dốc tương đối của mọi cảnh cùng vị trí, rồi mới
gộp theo loại cảnh. Nhóm n nhỏ ghi "chưa đủ mẫu". Tương quan không phải nguyên nhân: đây là tư liệu cho đạo diễn hình
ảnh và người viết lời, không phải hạn ngạch loại cảnh.

Kho kết quả: bảng mở rộng `x_retention_scenes` của sổ video (#975), MỘT dòng mỗi video, cột `rows_json` giữ các dòng cảnh.
`one` chỉ ghi khi có `--ghi` và biết video_id; video dưới ngưỡng lượt xem không bao giờ được ghi. Ghi hỏng chỉ cảnh báo.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

_HERE = Path(__file__).resolve().parent
ROOT = _HERE.parents[1]  # creator_v2/
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import video_ledger as vl  # noqa: E402

try:  # dùng lại lõi của phía FS/BUD, không sửa nó; thiếu thì dùng bản tương đương bên dưới
    sys.path.insert(0, str(_HERE.parents[2]))
    from hf_long_retention import watch_sample as _hf_watch_sample  # type: ignore
except Exception:  # noqa: BLE001
    _hf_watch_sample = None
finally:
    try:
        sys.path.remove(str(_HERE.parents[2]))
    except ValueError:
        pass

EXT = "retention_scenes"
EXT_COLS = {
    "topic": "TEXT", "channel": "TEXT", "views": "INTEGER", "duration_s": "REAL", "n_rows": "INTEGER",
    "mean_slope": "REAL", "ret_30s": "REAL", "ret_60s": "REAL", "worst_drop": "REAL",
    "missing": "TEXT", "measured_on": "TEXT", "rows_json": "TEXT",
}
MIN_VIEWS = 100        # chủ kênh chốt, đổi bằng --min-views
MIN_N = 5              # nhóm nhỏ hơn thì ghi "chưa đủ mẫu"
DROP_MIN = 4.0         # ADR 0002: mất từ 4 điểm % mới tin
LABELS = {"open": "mở bài", "mid": "giữa", "close": "kết"}

_TEXT_TYPES = {"kinetic", "slam", "question", "quote", "title", "date", "brand", "text", "typo", "caption"}
_PHOTO_TYPES = {"photo", "file", "collage", "pin", "frame", "portrait", "scan", "doc", "document"}
_CLIP_TYPES = {"broll", "clip", "video", "footage"}
_VARIANT_KEYS = ("variant", "layout", "style", "mode", "cam", "move")


# ── đọc đường cong ──────────────────────────────────────────────────────────

def load_curve(path: Path) -> dict:
    """Trả {"curve": [(ratio, pct)], "video_id", "channel", "duration_s", "views"} (khoá thiếu = None)."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    meta: dict = {}
    pts = raw
    if isinstance(raw, dict):
        meta = raw
        pts = next((raw[k] for k in ("curve", "rows", "points") if isinstance(raw.get(k), list)), None)
    if not isinstance(pts, list) or not pts:
        raise ValueError("file đường cong không có danh sách điểm đo (curve/rows/points)")
    out = []
    for p in pts:
        try:
            out.append((float(p["elapsedVideoTimeRatio"]), float(p["audienceWatchRatio"]) * 100.0))
        except (KeyError, TypeError, ValueError):
            continue
    out.sort()
    if len(out) < 2:
        raise ValueError("đường cong cần ít nhất 2 điểm đo hợp lệ")

    def num(k):
        try:
            return float(meta[k]) if meta.get(k) is not None else None
        except (TypeError, ValueError):
            return None

    return {"curve": out, "video_id": meta.get("video_id"), "channel": meta.get("channel"),
            "duration_s": num("duration_s") or num("duration"), "views": num("views")}


def pct_at(curve: list[tuple[float, float]], ratio: float) -> float:
    """% còn xem tại tỉ lệ thời lượng, nội suy tuyến tính, kẹp hai đầu."""
    if ratio <= curve[0][0]:
        return curve[0][1]
    if ratio >= curve[-1][0]:
        return curve[-1][1]
    for (x0, y0), (x1, y1) in zip(curve, curve[1:]):
        if x0 <= ratio <= x1:
            return y0 if x1 == x0 else y0 + (y1 - y0) * (ratio - x0) / (x1 - x0)
    return curve[-1][1]


def step_seconds(curve, dur: float) -> float:
    """Khoảng cách điển hình giữa hai điểm đo, tính bằng giây."""
    gaps = [b[0] - a[0] for a, b in zip(curve, curve[1:]) if b[0] > a[0]]
    return statistics.median(gaps) * dur if gaps else 0.0


def mark_sample(curve, dur: float, at_sec: float) -> dict:
    """Mức giữ chân ở một mốc giây. Dùng `watch_sample` của hf_long_retention khi có (điểm đo gần nhất, không nội suy)."""
    pts = [{"elapsedVideoTimeRatio": r, "audienceWatchRatio": p / 100.0} for r, p in curve]
    if _hf_watch_sample is not None:
        return _hf_watch_sample(pts, dur, at_sec)
    if at_sec > dur:  # bản tương đương, nguồn: hf_long_retention.watch_sample
        return {"pct": None, "sample_s": None, "delta_s": None, "reason": "mốc yêu cầu sau hết video"}
    idx = min(range(len(curve)), key=lambda i: abs(curve[i][0] - at_sec / dur))
    return {"pct": round(curve[idx][1], 1), "sample_s": round(curve[idx][0] * dur, 1),
            "delta_s": round(curve[idx][0] * dur - at_sec, 1), "reason": None}


# ── đọc chương ──────────────────────────────────────────────────────────────

def _chapters(root: Path, topic: str) -> list[str]:
    names = set()
    for base in (root / "data" / "long" / topic, root / "output" / "long" / topic):
        if base.is_dir():
            for p in base.iterdir():
                m = re.fullmatch(r"ch(\d+)(?:\.json)?", p.name)
                if m:
                    names.add(f"ch{int(m.group(1)):02d}" if len(m.group(1)) < 3 else f"ch{m.group(1)}")
    return sorted(names)


def _read_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _scene_start_idx(sc: dict):
    at = sc.get("at")
    if isinstance(at, (list, tuple)) and at:
        at = at[0]
    return int(at) if isinstance(at, (int, float)) and not isinstance(at, bool) else None


def scene_source(sc: dict) -> str:
    """ảnh tĩnh | clip | đồ hoạ | chữ, theo loại cảnh và trường nguồn hình."""
    t = str(sc.get("type", ""))
    if t in _CLIP_TYPES:
        return "clip"
    if t in _PHOTO_TYPES or (sc.get("img") and t not in _TEXT_TYPES):
        return "ảnh tĩnh"
    if t in _TEXT_TYPES:
        return "chữ"
    return "đồ hoạ"


def scene_variant(sc: dict) -> str:
    for k in _VARIANT_KEYS:
        v = sc.get(k)
        if isinstance(v, (str, int, float)) and not isinstance(v, bool) and str(v):
            return f"{k}={v}"
    return ""


def _short(text: str, n: int = 70) -> str:
    t = " ".join(str(text or "").replace("**", "").split())
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


def load_topic(root: Path, topic: str, video_dur: float | None) -> tuple[list[dict], float, list[str], list[str]]:
    """-> (cảnh có mốc toàn video, tổng thời lượng, chương thiếu, ghi chú). Mỗi cảnh: ch, kind, variant, src, t0, t1, text."""
    notes: list[str] = []
    missing: list[str] = []
    chs = _chapters(root, topic)
    if not chs:
        raise FileNotFoundError(f"không thấy chương nào của topic (data/long/{topic}, output/long/{topic})")
    durs: dict[str, float | None] = {}
    timings: dict[str, dict] = {}
    for ch in chs:
        tm = _read_json(root / "output" / "long" / topic / ch / "timing.json")
        if not isinstance(tm, dict) or not tm.get("segments"):
            missing.append(ch)
            durs[ch] = None
            continue
        timings[ch] = tm
        durs[ch] = float(tm.get("duration") or tm["segments"][-1].get("end") or 0.0)
    known = sum(d for d in durs.values() if d)
    if missing:
        gap = (video_dur - known) if video_dur else 0.0
        est = max(gap, 0.0) / len(missing) if video_dur else 0.0
        for ch in missing:
            durs[ch] = est
        notes.append(f"thiếu timing.json: {', '.join(missing)}; bỏ qua các chương này"
                     + (f", thời lượng ước {est:.0f}s mỗi chương" if est else ", không ước được thời lượng"))
    total = sum(durs.values())
    if video_dur and abs(total - video_dur) > max(5.0, 0.02 * video_dur):
        notes.append(f"tổng timing.json {total:.0f}s lệch thời lượng video {video_dur:.0f}s: mốc có thể lệch")
    scenes: list[dict] = []
    off = 0.0
    for ch in chs:
        d = durs[ch] or 0.0
        if ch in missing:
            off += d
            continue
        spec = _read_json(root / "data" / "long" / topic / f"{ch}.json")
        if not isinstance(spec, dict) or not isinstance(spec.get("scenes"), list):
            missing.append(ch)
            notes.append(f"thiếu hoặc hỏng {ch}.json: bỏ qua chương này")
            off += d
            continue
        segs = timings[ch]["segments"]
        raw = []
        for sc in spec["scenes"]:
            if not isinstance(sc, dict):
                continue
            i = _scene_start_idx(sc)
            if i is None:
                i = 0 if not raw else raw[-1][0]
            i = max(0, min(i, len(segs) - 1))
            raw.append((i, sc))
        raw.sort(key=lambda x: x[0])
        for k, (i, sc) in enumerate(raw):
            t0 = 0.0 if k == 0 else float(segs[i].get("start", 0.0))
            t1 = float(segs[raw[k + 1][0]].get("start", d)) if k + 1 < len(raw) else d
            seg = segs[i]
            scenes.append({"ch": ch, "kind": str(sc.get("type", "?")), "variant": scene_variant(sc),
                           "src": scene_source(sc), "t0": off + t0, "t1": off + max(t1, t0),
                           "text": _short(seg.get("text", ""))})
        off += d
    return scenes, total, missing, notes


# ── gộp cảnh ngắn và tính độ dốc ───────────────────────────────────────────

def group_short(scenes: list[dict], step: float) -> list[dict]:
    """Cảnh ngắn hơn một điểm đo gộp với cảnh liền kề. Nhóm có `n_scenes` > 1, `kind` nối bằng '+'."""
    groups: list[list[dict]] = []
    cur: list[dict] = []
    for sc in scenes:
        cur.append(sc)
        if cur[-1]["t1"] - cur[0]["t0"] >= step:
            groups.append(cur)
            cur = []
    if cur:
        if groups:
            groups[-1].extend(cur)
        else:
            groups.append(cur)
    out = []
    for g in groups:
        first = g[0]
        kinds = list(dict.fromkeys(s["kind"] for s in g))
        chs = list(dict.fromkeys(s["ch"] for s in g))
        out.append({
            "ch": "+".join(chs) if len(chs) > 1 else chs[0], "kind": "+".join(kinds),
            "variant": first["variant"] if len(g) == 1 else "",
            "src": "+".join(dict.fromkeys(s["src"] for s in g)),
            "t0": first["t0"], "t1": g[-1]["t1"], "text": first["text"], "n_scenes": len(g),
        })
    return out


def analyse(curve, dur: float, scenes: list[dict]) -> dict:
    step = step_seconds(curve, dur)
    rows = group_short(scenes, step)
    mean_slope = (pct_at(curve, 1.0) - pct_at(curve, 0.0)) / (dur / 60.0) if dur > 0 else 0.0
    for i, r in enumerate(rows, 1):
        r["n"] = i
        r["group"] = r["n_scenes"] > 1
        r["r0"] = round(pct_at(curve, r["t0"] / dur), 1)
        r["r1"] = round(pct_at(curve, min(r["t1"], dur) / dur), 1)
        span = max(r["t1"] - r["t0"], 1e-6)
        r["slope"] = round((r["r1"] - r["r0"]) / (span / 60.0), 2)
        r["rel"] = round(r["slope"] - mean_slope, 2)
        r["loss"] = round(r["r0"] - r["r1"], 1)
        r["drop"] = r["loss"] >= DROP_MIN
        mid = (r["t0"] + r["t1"]) / 2 / dur
        r["pos"] = "open" if mid < 0.1 else "close" if mid > 0.9 else "mid"
        for k in ("t0", "t1"):
            r[k] = round(r[k], 2)
    marks = {}
    for sec in (30, 60):
        s = mark_sample(curve, dur, sec)
        hit = next((r for r in rows if r["t0"] <= sec < r["t1"]), None)
        marks[str(sec)] = {**s, "kind": hit["kind"] if hit else None, "text": hit["text"] if hit else None,
                           "n": hit["n"] if hit else None}
    return {"step_s": round(step, 1), "mean_slope": round(mean_slope, 2), "rows": rows, "marks": marks}


# ── sổ video ────────────────────────────────────────────────────────────────

def _open_ro(db):
    try:
        return vl.open_ledger(db, readonly=True)
    except FileNotFoundError:
        print("chưa có sổ video (kho chưa tạo): chạy learn.py ingest-api hoặc one --ghi trước", file=sys.stderr)
        return None


def ledger_views(db, video_id) -> float | None:
    if not video_id:
        return None
    conn = _open_ro(db)
    if conn is None:
        return None
    try:
        for m in ("views_28d", "views_7d"):
            v = vl.get_metric(conn, video_id, m)
            if v is not None:
                return v
    except Exception as e:  # noqa: BLE001
        print(f"cảnh báo: đọc lượt xem từ sổ video lỗi: {type(e).__name__}", file=sys.stderr)
    finally:
        conn.close()
    return None


def save_ledger(db, video_id, topic, channel, views, dur, res, missing) -> bool:
    """Ghi MỘT dòng bảng mở rộng. Lỗi chỉ cảnh báo, trả False."""
    try:
        conn = vl.open_ledger(db)
        try:
            vl.ensure_ext_table(conn, EXT, EXT_COLS)
            rows = res["rows"]
            vl.put_ext(
                conn, EXT, video_id, topic=topic, channel=channel, views=int(views) if views is not None else None,
                duration_s=dur, n_rows=len(rows), mean_slope=res["mean_slope"],
                ret_30s=res["marks"]["30"]["pct"], ret_60s=res["marks"]["60"]["pct"],
                worst_drop=max((r["loss"] for r in rows), default=0.0), missing=",".join(missing),
                measured_on=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                rows_json=json.dumps(rows, ensure_ascii=False),
            )
        finally:
            conn.close()
        return True
    except Exception as e:  # noqa: BLE001
        print(f"cảnh báo: ghi sổ video lỗi ({type(e).__name__}): kết quả vẫn in bình thường", file=sys.stderr)
        return False


def load_saved(db, channel=None, min_views=MIN_VIEWS):
    """-> (danh sách video đạt, số chừa vì ít lượt xem, số chừa vì không rõ lượt xem) hoặc None khi chưa có sổ."""
    conn = _open_ro(db)
    if conn is None:
        return None
    kept, few, unknown = [], 0, 0
    try:
        try:
            recs = conn.execute(f"SELECT * FROM x_{EXT}").fetchall()
        except Exception:  # noqa: BLE001
            print("chưa có dữ liệu giữ chân theo cảnh trong sổ video: chạy one --ghi cho từng Long", file=sys.stderr)
            return [], 0, 0
        for rec in recs:
            r = dict(rec)
            if channel and (r.get("channel") or "").upper() != channel.upper():
                continue
            views = r.get("views")
            if views is None:
                views = ledger_views_conn(conn, r["video_id"])
            if views is None:
                unknown += 1
                continue
            if views < min_views:
                few += 1
                continue
            try:
                r["rows"] = json.loads(r.get("rows_json") or "[]")
            except ValueError:
                continue
            kept.append(r)
    finally:
        conn.close()
    return kept, few, unknown


def ledger_views_conn(conn, video_id):
    try:
        for m in ("views_28d", "views_7d"):
            v = vl.get_metric(conn, video_id, m)
            if v is not None:
                return v
    except Exception:  # noqa: BLE001
        pass
    return None


# ── in kết quả ──────────────────────────────────────────────────────────────

def _clock(s: float) -> str:
    s = int(round(s))
    return f"{s // 60}:{s % 60:02d}"


def _fmt(v, signed=False):
    if v is None:
        return "-"
    return f"{v:+.1f}" if signed else f"{v:.1f}"


def render_table(res: dict, topic: str, dur: float, views, notes) -> str:
    out = [f"# {topic}  ({_clock(dur)}, lượt xem: {int(views) if views is not None else 'không rõ'}, "
           f"điểm đo ~{res['step_s']}s, độ dốc TB {res['mean_slope']:+.2f} điểm %/phút)"]
    out += [f"! {n}" for n in notes]
    out.append(f"{'#':>3} {'chương':<8} {'loại':<14} {'biến thể':<14} {'nguồn':<9} {'bắt đầu':>7} {'kết thúc':>8} "
               f"{'giữ%':>11} {'dốc':>7} {'so TB':>7}  câu đang đọc")
    for r in res["rows"]:
        flag = " <- ĐIỂM RƠI" if r["drop"] else ""
        grp = f" [nhóm {r['n_scenes']} cảnh]" if r["group"] else ""
        out.append(f"{r['n']:>3} {r['ch']:<8} {r['kind'][:14]:<14} {r['variant'][:14]:<14} {r['src'][:9]:<9} "
                   f"{_clock(r['t0']):>7} {_clock(r['t1']):>8} {r['r0']:>5.1f}>{r['r1']:<5.1f} {r['slope']:>7.1f} "
                   f"{r['rel']:>+7.1f}  {r['text']}{grp}{flag}")
    out.append("")
    for sec in ("30", "60"):
        m = res["marks"][sec]
        label = "0:30" if sec == "30" else "1:00"
        if m["pct"] is None:
            out.append(f"Mốc {label}: không có số ({m.get('reason') or 'không rõ'})")
        else:
            out.append(f"Mốc {label}: giữ {m['pct']:.1f}% (điểm đo ở {m['sample_s']:.0f}s), cảnh {m['kind']}, câu: {m['text']}")
    return "\n".join(out)


def agg_report(videos: list[dict], few: int, unknown: int, min_n: int, channel: str | None) -> tuple[str, dict]:
    """Gộp theo vị trí, loại cảnh, kênh. Độ dốc tương đối đã trừ trung bình cùng vị trí."""
    lines = [f"# Gộp giữ chân theo cảnh{f' (kênh {channel.upper()})' if channel else ''}",
             f"Video đưa vào: {len(videos)}. Chừa vì dưới ngưỡng lượt xem: {few}. Chừa vì không rõ lượt xem: {unknown}."]
    allrows = [(v, r) for v in videos for r in v["rows"]]
    base = {}
    for pos in LABELS:
        vals = [r["rel"] for _, r in allrows if r["pos"] == pos]
        base[pos] = statistics.mean(vals) if vals else 0.0
    data: dict = {"videos": len(videos), "excluded_few": few, "excluded_unknown": unknown, "by_pos": {}, "by_kind": {},
                  "by_channel": {}}

    def line(label, items):
        n = len(items)
        nv = len({v["video_id"] for v, _ in items})
        norm = statistics.mean(r["rel"] - base[r["pos"]] for _, r in items)
        drops = sum(1 for _, r in items if r["drop"])
        small = "  chưa đủ mẫu" if n < min_n else ""
        return (f"  {label:<22} n={n:<4} video={nv:<3} dốc chuẩn hoá {norm:+6.2f}  điểm rơi {drops}/{n}{small}",
                {"n": n, "videos": nv, "norm_slope": round(norm, 2), "drops": drops, "small": n < min_n})

    lines += ["", "Theo vị trí (độ dốc tương đối, điểm %/phút, so TB của cả video):"]
    for pos, lab in LABELS.items():
        items = [(v, r) for v, r in allrows if r["pos"] == pos]
        if items:
            s, d = line(lab, items)
            lines.append(s.replace("dốc chuẩn hoá", "dốc tương đối "))
            data["by_pos"][pos] = d
    lines += ["", "Theo loại cảnh (đã trừ trung bình cùng vị trí; nhóm cảnh gộp được tính theo cả cụm loại):"]
    kinds = sorted({r["kind"] for _, r in allrows})
    for k in kinds:
        items = [(v, r) for v, r in allrows if r["kind"] == k]
        s, d = line(k, items)
        lines.append(s)
        data["by_kind"][k] = d
    chans = sorted({(v.get("channel") or "?") for v in videos})
    if len(chans) > 1 or not channel:
        lines += ["", "Theo kênh:"]
        for c in chans:
            items = [(v, r) for v, r in allrows if (v.get("channel") or "?") == c]
            if items:
                s, d = line(c, items)
                lines.append(s)
                data["by_channel"][c] = d
    lines += ["", "Chỉ kết luận ở nhóm đủ mẫu; số âm nghĩa là rời nhanh hơn mức thường của vị trí đó. "
              "Đây là tư liệu, không phải hạn ngạch."]
    return "\n".join(lines), data


def sheet_md(videos: list[dict], few: int, unknown: int, top: int, channel: str | None) -> str:
    items = [(v, r) for v in videos for r in v["rows"] if r.get("drop")]
    items.sort(key=lambda x: -x[1]["loss"])
    out = [f"# {top} điểm rơi lớn nhất{f' ({channel.upper()})' if channel else ''}", "",
           f"Từ {len(videos)} Long (chừa {few} video dưới ngưỡng lượt xem, {unknown} không rõ lượt xem). "
           f"Điểm rơi = mất từ {DROP_MIN:g} điểm % trong một cảnh hoặc nhóm cảnh. Tư liệu cho đạo diễn hình ảnh và "
           "người viết lời, không phải hạn ngạch; cảnh ở cuối video luôn ít người hơn, hãy đọc cùng độ dốc tương đối.", ""]
    if not items:
        out.append("Chưa có điểm rơi nào đạt ngưỡng.")
        return "\n".join(out) + "\n"
    out += ["| # | topic | mốc | loại cảnh | mất (điểm %) | dốc so TB | câu đang đọc |", "|---|---|---|---|---|---|---|"]
    for i, (v, r) in enumerate(items[:top], 1):
        txt = r["text"].replace("|", "/")
        out.append(f"| {i} | {v.get('topic') or v['video_id']} | {_clock(r['t0'])}-{_clock(r['t1'])} | {r['kind']} "
                   f"| {r['loss']:.1f} | {r['rel']:+.1f} | {txt} |")
    return "\n".join(out) + "\n"


# ── CLI ─────────────────────────────────────────────────────────────────────

def cmd_one(a) -> int:
    root = Path(a.root)
    try:
        cur = load_curve(Path(a.curve))
    except (OSError, ValueError) as e:
        print(f"lỗi đường cong: {e}", file=sys.stderr)
        return 2
    video_id = a.video_id or cur["video_id"]
    channel = a.channel or cur["channel"] or (a.topic.split("-")[0].upper() if a.topic[:2].lower() in ("ck", "cl") or a.topic[:3].lower() == "mim" else None)
    views = a.views if a.views is not None else cur["views"]
    if views is None:
        views = ledger_views(a.db, video_id)
    pre: list[str] = []
    video_dur = a.duration or cur["duration_s"]
    try:
        scenes, total, missing, notes = load_topic(root, a.topic, video_dur)
    except FileNotFoundError as e:
        print(f"lỗi: {e}", file=sys.stderr)
        return 2
    dur = video_dur or total
    if dur <= 0:
        print("lỗi: không biết thời lượng video (thêm --duration hoặc duration_s trong file)", file=sys.stderr)
        return 2
    res = analyse(cur["curve"], dur, scenes)
    skip_save = False
    if views is None:
        pre.append("không rõ lượt xem: coi chừng nhiễu, không ghi sổ")
        skip_save = True
    elif views < a.min_views:
        pre.append(f"chỉ {int(views)} lượt xem, dưới ngưỡng {a.min_views}: đường cong rất nhiễu, không ghi sổ, không đưa vào agg")
        skip_save = True
    notes = pre + notes
    if a.json:
        print(json.dumps({"topic": a.topic, "video_id": video_id, "channel": channel, "duration_s": dur, "views": views,
                          "missing_chapters": missing, "notes": notes, **res}, ensure_ascii=False, indent=1))
    elif a.csv:
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        cols = ["n", "ch", "kind", "variant", "src", "t0", "t1", "text", "r0", "r1", "slope", "rel", "loss", "drop",
                "group", "n_scenes", "pos"]
        w.writerow(cols)
        for r in res["rows"]:
            w.writerow([r[c] for c in cols])
        sys.stdout.write(buf.getvalue())
    else:
        print(render_table(res, a.topic, dur, views, notes))
    if a.ghi:
        if skip_save:
            print("không ghi sổ: ít hoặc không rõ lượt xem", file=sys.stderr)
        elif not video_id:
            print("không ghi sổ: thiếu video_id (--video-id hoặc trong file đường cong)", file=sys.stderr)
        elif save_ledger(a.db, video_id, a.topic, channel, views, dur, res, missing):
            print(f"đã ghi {len(res['rows'])} dòng cảnh vào bảng x_{EXT} của sổ video", file=sys.stderr)
    return 0


def _saved(a):
    got = load_saved(a.db, a.channel, a.min_views)
    return got


def cmd_agg(a) -> int:
    got = _saved(a)
    if got is None:
        return 0
    videos, few, unknown = got
    if not videos:
        print(f"Chưa có video nào đủ điều kiện (chừa vì ít lượt xem: {few}, không rõ lượt xem: {unknown}).")
        return 0
    text, data = agg_report(videos, few, unknown, a.min_n, a.channel)
    print(json.dumps(data, ensure_ascii=False, indent=1) if a.json else text)
    return 0


def cmd_sheet(a) -> int:
    got = _saved(a)
    if got is None:
        return 0
    videos, few, unknown = got
    md = sheet_md(videos, few, unknown, a.top, a.channel)
    if a.out:
        p = Path(a.out)
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(md, encoding="utf-8")
            print(f"đã ghi {p}")
        except OSError as e:
            print(f"không ghi được file ({type(e).__name__}); in ra màn hình", file=sys.stderr)
            print(md)
    else:
        print(md)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="retention_scenes.py", description="Giữ chân theo cảnh và câu cho Long MIM/CK/CL (#981). Chỉ đo và in.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--db", default=None, help="đường dẫn sổ video (mặc định theo VIDEO_LEDGER_DB hoặc data/analytics)")
        sp.add_argument("--min-views", type=int, default=MIN_VIEWS, help=f"ngưỡng lượt xem tối thiểu (mặc định {MIN_VIEWS})")

    o = sub.add_parser("one", help="một Long: bảng cảnh, độ dốc, mốc 0:30 và 1:00")
    o.add_argument("topic")
    o.add_argument("--curve", required=True, help="file JSON đường cong giữ chân (xem docstring)")
    o.add_argument("--root", default=str(ROOT), help="thư mục creator_v2 chứa data/long và output/long")
    o.add_argument("--video-id", default=None)
    o.add_argument("--channel", default=None)
    o.add_argument("--views", type=float, default=None)
    o.add_argument("--duration", type=float, default=None, help="thời lượng video (giây) nếu file đường cong không có")
    o.add_argument("--json", action="store_true")
    o.add_argument("--csv", action="store_true")
    o.add_argument("--ghi", action="store_true", help="ghi kết quả vào bảng mở rộng của sổ video (mặc định chỉ in)")
    common(o)
    g = sub.add_parser("agg", help="gộp nhiều Long theo vị trí, loại cảnh, kênh")
    g.add_argument("--channel", default=None)
    g.add_argument("--min-n", type=int, default=MIN_N)
    g.add_argument("--json", action="store_true")
    common(g)
    s = sub.add_parser("sheet", help="tờ markdown các điểm rơi lớn nhất")
    s.add_argument("--channel", default=None)
    s.add_argument("--top", type=int, default=10)
    s.add_argument("--out", default=None, help="ghi ra file (nên đặt dưới output/, ngoài git); mặc định in ra màn hình")
    common(s)
    return p


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    try:
        return {"one": cmd_one, "agg": cmd_agg, "sheet": cmd_sheet}[a.cmd](a)
    except Exception as e:  # noqa: BLE001
        print(f"lỗi không lường trước: {type(e).__name__}: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

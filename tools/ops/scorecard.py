"""Bảng điểm tuần + sổ YPP cho FS/BUD/VSD. CHỈ ĐỌC file cục bộ, không gọi mạng, không gọi YouTube.

Ý từ creator_v2/scripts/ops_scorecard.py (#654, PR #668), viết lại cho nguồn số của repo này:

    .venv/bin/python tools/ops/scorecard.py --channels fs,bud,vsd [--date YYYY-MM-DD] [--out DIR]

Đọc:
  output/cl_staging/analytics/<ngày>/<kênh>/videos.csv   bảng gộp từng video của bản xuất Studio
  .../<kênh>/raw/daily__365d/table.csv                    giờ xem cả kênh theo ngày (mọi loại nội dung)
  .../<kênh>/raw/content_type__365d/table.csv             giờ xem theo loại, 365 ngày (nếu có: số chia Long/Short chính xác)
  .../<kênh>/raw/content_type__lifetime/{table,totals}.csv  giờ xem theo loại trọn đời + sub ròng trọn đời
  chunks_cache/brief/metrics_<kênh>.json                  hf_brief.collect: views/engagedViews cửa sổ 7 ngày
  output/cl_staging/{long,<kênh>}/uploaded.json           mã plan <-> video_id
  output/cl_staging/ops/predictions.jsonl                 dự đoán tới hạn chấm (chỉ liệt kê)
  output/cl_staging/<kênh>/plan_*.json, pipelines/<kênh>/queue   nhãn lô của Short (test_cell, không thì lane) cho mục "Short theo lô"
  library/ypp_status.json                                 kênh nào đã vào YPP; kênh CHƯA vào thì in thêm mục "Soát trước YPP"
  output/cl_staging/{long,<kênh>}/plan_*.json + uploaded.json + <kênh>/hidden_*.json   lời + sổ đăng cho mục soát đó
Lấy bản xuất mới nhất có ngày <= --date, tính riêng từng kênh. Ghi <out>/<date>/scorecard.md (output/ ngoài git).

Thiếu số nào thì ghi UNKNOWN, không đoán. Con số chính thức của YPP là bộ đếm ở Studio > Kiếm tiền:
bản xuất không tách được video công khai với riêng tư, và bảng video bị Studio cắt ở 500 dòng mỗi kỳ.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHANNELS = ("fs", "bud", "vsd")
YPP_HOURS, YPP_SUBS = 4000, 1000
DEADLINES = {"bud": date(2027, 1, 31)}     # hạn tự đặt cho mốc giờ xem
UNKNOWN = "UNKNOWN"
NO_EXPORT = "chưa có bản xuất"
STAGES = ("chưa được phát", "thua gói (CTR)", "thua mở đầu", "thua thân bài", "đạt", UNKNOWN)

# Ngưỡng khởi điểm, chỉnh khi có thêm dữ liệu. "Thua" = dưới RATIO lần trung vị của chính kênh, cùng loại video.
LONG_MIN_IMPRESSIONS = 1000   # Long ít lượt hiển thị hơn mức này: chưa được phát, chưa đủ để chấm CTR
SHORT_MIN_VIEWS = 300         # Short ít lượt hiện/lượt xem hơn mức này: chưa được phát
BASE_MIN_VIEWS = 50           # video dưới mức này không tham gia tính mốc của kênh
BASE_MIN_N = 5                # ít hơn chừng này video thì không có mốc -> UNKNOWN
RATIO = 0.8
# Short chấm theo LÔ (PO 14/12, #772 câu 8): không phán đạt/thua từng Short.
LOT_MIN_N = 5                 # lô ít Short có số hơn mức này: chưa đủ mẫu
LOT_HIT_VIEWS = 1000          # mốc "Short chạm 1.000 view"
PERIODS = ("7d", "28d", "90d", "365d", "lifetime")

# Soát trước YPP (07/12/2026). Luật: YouTube Help answer/1311392 -- reused content: "Content that exclusively features
# readings of other materials you did not originally create"; inauthentic: "Image slideshows, templated storylines, or
# scrolling text with minimal or no narrative, commentary, or educational value". Giấy phép CC không miễn luật này.
# Ngưỡng khởi điểm, chỉnh khi Lead đã soát tay vài chục bài.
YPP_STATUS = ROOT / "library" / "ypp_status.json"
VERBATIM_HIGH = 0.5           # từ mức này: phần lớn lời là đọc nguyên văn
VERBATIM_WARN = 0.3
VERBATIM_RUN = 8              # Long: số câu trích liền nhau từ mức này là "đoạn đọc nguyên văn dài"
VERBATIM_MIN_LINES = 3        # ít câu trích hơn mức này thì không xét tỉ lệ (một câu kệ trong Short là bình thường)
SLIDESHOW_MAX_WORDS = 40      # Short ảnh tĩnh có lời ngắn hơn mức này: ít bình giảng
SLIDESHOW_PRIVATE_WORDS = 25  # ngắn hơn mức này: gợi ý chuyển riêng tư
KINH_ROLES = ("kinh", "trich", "tung")                     # nhãn giọng theo câu (row["voices"]) đánh dấu lời kinh
CHANT_WORDS = ("tụng kinh", "kinh tụng", "nghe kinh", "nghe tụng", "chant", "piritha", "paritta")
CHANT_ID_WORDS = ("kinh", "tung", "chant", "pirit", "parit", "pali")   # id của bài đăng ngoài plan (video kinh Commons 12/2026)
CC_SA = re.compile(r"cc[\s-]*by[\s-]*sa")
MOVING_KINDS = ("video", "pdvideo", "clip")                # `kind` trong media của plan: hình động
STILL_KINDS = ("image", "local", "commons", "museum", "openverse", "ext")   # ảnh tĩnh
A_PRIVATE = "chuyển riêng tư"
A_COMMENT = "thêm bình giảng"
A_KEEP = "giữ"


# ---------------- đọc file ----------------
def num(s) -> float | None:
    if s is None:
        return None
    s = str(s).strip().replace(",", "").replace("%", "")
    try:
        return float(s)
    except ValueError:
        return None


def read_csv(p: Path) -> list[dict] | None:
    if not p.is_file():
        return None
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
    except json.JSONDecodeError:
        return None


def _day(s) -> date | None:
    try:
        return date.fromisoformat(str(s).strip()[:10])
    except ValueError:
        return None


def find_export(root: Path, ch: str, day: date) -> tuple[date, Path] | None:
    """Bản xuất mới nhất của kênh có ngày <= day."""
    base = root / "output" / "cl_staging" / "analytics"
    best = None
    for d in base.iterdir() if base.is_dir() else ():
        dd = _day(d.name) if len(d.name) == 10 else None
        if dd and dd <= day and (d / ch / "videos.csv").is_file() and (best is None or dd > best[0]):
            best = (dd, d / ch)
    return best


def plan_ids(root: Path, ch: str) -> dict[str, str]:
    """video_id -> mã plan."""
    out = {}
    for lane in ("long", ch):
        led = read_json(root / "output" / "cl_staging" / lane / "uploaded.json")
        if isinstance(led, dict):
            out.update({vid: rid for rid, vid in led.items() if isinstance(vid, str)})
    return out


# ---------------- sổ YPP ----------------
def _fmt_of_type(label: str) -> str:
    s = (label or "").lower()
    if "short" in s:
        return "short"
    if "video" in s or "live" in s:      # Long + phát trực tiếp đều tính cho 4.000 giờ
        return "long"
    return "other"


def type_hours(rows: list[dict] | None) -> dict | None:
    """Bảng content_type -> {"long": giờ, "short": giờ, "other": giờ, "subs": sub ròng dòng Total}.
    Bảng không có dòng chi tiết nào mang số giờ (chỉ có dòng Total) thì long/short/other là None, không phải 0."""
    if not rows:
        return None
    hours = {"long": 0.0, "short": 0.0, "other": 0.0}
    subs, seen = None, False
    for r in rows:
        label = r.get("Content type") or ""
        if label.strip().lower() == "total":
            subs = num(r.get("Subscribers"))
            continue
        h = num(r.get("Watch time (hours)"))
        if h is not None:
            hours[_fmt_of_type(label)] += h
            seen = True
    if not seen and subs is None:
        return None
    return {**(hours if seen else dict.fromkeys(hours)), "subs": subs}


def video_hours_365(v: dict, start: date | None) -> tuple[float, bool] | None:
    """Giờ xem 365 ngày của một video: (giờ, chính_xác). Thiếu cột 365d thì lấy chặn dưới từ kỳ khác."""
    h = num(v.get("365d_watch_h"))
    if h is not None:
        return h, True
    pub, life = _day(v.get("published")), num(v.get("lifetime_watch_h"))
    if life is not None and pub and start and pub >= start:    # đăng trong cửa sổ: trọn đời = 365 ngày
        return life, True
    lows = [x for x in (num(v.get(f"{p}_watch_h")) for p in ("90d", "28d", "7d")) if x is not None]
    return (max(lows), False) if lows else None


def deadline_math(hours: float, day: date, deadline: date, target: float = YPP_HOURS) -> dict:
    left = (deadline - day).days
    need = max(0.0, target - hours)
    return {"days_left": left, "need_hours": need, "per_day": (need / left if left > 0 else None)}


def ypp_ledger(videos: list[dict], daily: list[dict] | None, type365: list[dict] | None,
               type_life: list[dict] | None, life_start: date | None, day: date, deadline: date | None) -> dict:
    """Giờ xem 365 ngày chia Long/Short. Giờ Short không tính cho mốc 4.000 giờ.

    Thứ tự tin cậy: content_type__365d (chính xác) > content_type__lifetime khi kênh chưa đủ 365 ngày tuổi (chính xác)
    > cộng từng video trong videos.csv (chặn dưới, vì Studio cắt bảng ở 500 dòng) kèm chặn trên = tổng kênh - Short."""
    dated = [(d, num(r.get("Watch time (hours)"))) for r in daily or [] if (d := _day(r.get("Date")))]
    days = sorted(d for d, _ in dated)
    # Tổng kênh chỉ có khi MỌI ngày đều có số giờ; ô trống là thiếu số, không phải 0.
    total = sum(h for _, h in dated) if dated and all(h is not None for _, h in dated) else None
    start, end = (days[0], days[-1]) if days else (None, None)
    t365, tlife = type_hours(type365), type_hours(type_life)
    life_long = tlife["long"] if tlife else None
    out = {"window": (start, end), "total": total, "subs": (tlife or {}).get("subs"),
           "long": None, "long_hi": None, "long_exact": False, "short": None, "short_exact": False,
           "source": None, "from_videos": False, "missing_videos": 0, "no_format": 0, "inconsistent": False}
    if t365 and t365["long"] is not None:
        out.update(long=t365["long"], long_hi=t365["long"], short=t365["short"], long_exact=True, short_exact=True,
                   source="content_type__365d")
    elif life_long is not None and life_start and start and life_start >= start:
        out.update(long=life_long, long_hi=life_long, short=tlife["short"], long_exact=True, short_exact=True,
                   source="content_type__lifetime (kênh chưa đủ 365 ngày)")
    elif videos:
        lo, got_n = {"long": 0.0, "short": 0.0}, {"long": 0, "short": 0}
        for v in videos:
            got = video_hours_365(v, start)
            if got is None:
                out["missing_videos"] += 1
            if v.get("format") not in lo:
                out["no_format"] += 1
            elif got is not None:
                lo[v["format"]] += got[0]
                got_n[v["format"]] += 1
        gaps = out["missing_videos"] + out["no_format"]
        # Loại không có video nào đọc được giờ mà bảng còn lỗ hổng: UNKNOWN, không phải 0 giờ.
        lo_long, lo_short = (lo[f] if got_n[f] or not gaps else None for f in ("long", "short"))
        out.update(long=lo_long, short=lo_short, from_videos=True, source="cộng từng video trong videos.csv (chặn dưới)")
        hi = None
        if total is not None and lo_long is not None and lo_short is not None:
            if total - lo_short < lo_long - 0.05:
                out["inconsistent"] = True      # hai bảng lệch nhau: không suy ra được chặn trên từ tổng kênh
            else:
                hi = max(lo_long, total - lo_short)
                # Chính xác chỉ khi tổng từng video khớp tổng kênh: không còn giờ nào chưa quy được về Long hay Short.
                out["long_exact"] = out["short_exact"] = hi - lo_long <= 0.05
        if life_long is not None and lo_long is not None and life_long >= lo_long:     # giờ 365 ngày <= giờ trọn đời
            hi = life_long if hi is None else min(hi, life_long)
        out["long_hi"] = hi if lo_long is not None else None
    if deadline:
        out["deadline"] = {"date": deadline, "days_left": (deadline - day).days,
                           "lo": deadline_math(out["long"], day, deadline) if out["long"] is not None else None,
                           "hi": deadline_math(out["long_hi"], day, deadline) if out["long_hi"] is not None else None}
    return out


# ---------------- bảng điểm tuần ----------------
def life_metrics(v: dict, age: int) -> dict:
    """Số của kỳ ngắn nhất phủ trọn đời video (tuổi 0..6 = 7 ngày lịch: kỳ 7d; còn lại từ 28d trở lên)."""
    for p in PERIODS if age < 7 else PERIODS[1:]:
        if num(v.get(f"{p}_views")) is not None:
            return {"period": p, **{k: num(v.get(f"{p}_{k}")) for k in
                                    ("views", "impressions", "ctr", "avp", "shown_in_feed", "stayed_to_watch")}}
    return {"period": None}


def stay_pct(m: dict, hf: dict | None) -> float | None:
    """Tỉ lệ ở lại xem của Short: cột Studio nếu có, không thì engagedViews / views của hf_brief."""
    if m.get("stayed_to_watch") is not None:
        return m["stayed_to_watch"]
    if hf and hf.get("engagedViews") is not None and hf.get("views"):
        return 100.0 * hf["engagedViews"] / hf["views"]
    return None


def _median(xs: list[float]) -> float | None:
    return statistics.median(xs) if len(xs) >= BASE_MIN_N else None


def baselines(videos: list[dict], hf: dict) -> dict:
    """Mốc của chính kênh theo loại video (kỳ 90 ngày): trung vị CTR, % xem, tỉ lệ ở lại xem."""
    acc = {f: {"ctr": [], "avp": [], "stay": []} for f in ("long", "short")}
    for v in videos:
        f = v.get("format")
        if f not in acc:
            continue
        views, imp = num(v.get("90d_views")), num(v.get("90d_impressions"))
        ctr, avp = num(v.get("90d_ctr")), num(v.get("90d_avp"))
        if ctr is not None and imp is not None and imp >= LONG_MIN_IMPRESSIONS:
            acc[f]["ctr"].append(ctr)
        if views is not None and views >= BASE_MIN_VIEWS:
            if avp is not None:
                acc[f]["avp"].append(avp)
            s = stay_pct({"stayed_to_watch": num(v.get("90d_stayed_to_watch"))}, hf.get(v.get("id")))
            if s is not None:
                acc[f]["stay"].append(s)
    return {f: {k: _median(xs) for k, xs in d.items()} for f, d in acc.items()}


def stage(fmt: str, m: dict, base: dict, hf: dict | None = None) -> tuple[str, str]:
    """(giai đoạn thua, ghi chú). Xét lần lượt phát -> gói -> mở đầu -> thân bài, dừng ở chỗ thua đầu tiên.
    Thiếu số ở bước nào thì UNKNOWN ngay tại bước đó, không nhảy qua để đoán."""
    if fmt == "long":
        if m.get("impressions") is None:
            return UNKNOWN, "thiếu lượt hiển thị"
        if m["impressions"] < LONG_MIN_IMPRESSIONS:
            return STAGES[0], f"dưới {LONG_MIN_IMPRESSIONS} lượt hiển thị"
        if m.get("ctr") is None:
            return UNKNOWN, "thiếu CTR"
        if base.get("ctr") is None:
            return UNKNOWN, "thiếu mốc CTR của kênh"
        if m["ctr"] < RATIO * base["ctr"]:
            return STAGES[1], f"CTR {m['ctr']:.1f}% so mốc {base['ctr']:.1f}%"
        if m.get("avp") is None:
            return UNKNOWN, "thiếu % xem"
        if base.get("avp") is None:
            return UNKNOWN, "thiếu mốc % xem của kênh"
        if m["avp"] >= RATIO * base["avp"]:
            return STAGES[4], "giữ chân đầu video: UNKNOWN (bản xuất không có)"
        return UNKNOWN, (f"% xem {m['avp']:.1f} so mốc {base['avp']:.1f}: thua mở đầu hoặc thân bài, "
                         "thiếu số giữ chân đầu video nên chưa tách được")
    if fmt == "short":      # Short không có bước thumbnail: phát -> ở lại xem (mở đầu) -> % xem (thân bài)
        shown = m.get("shown_in_feed") if m.get("shown_in_feed") is not None else m.get("views")
        if shown is None:
            return UNKNOWN, "thiếu lượt xem"
        if shown < SHORT_MIN_VIEWS:
            return STAGES[0], f"dưới {SHORT_MIN_VIEWS} lượt"
        s = stay_pct(m, hf)
        if s is None:
            return UNKNOWN, "thiếu tỉ lệ ở lại xem (chưa đóng cửa sổ 7 ngày của hf_brief)"
        if base.get("stay") is None:
            return UNKNOWN, "thiếu mốc ở lại xem của kênh"
        if s < RATIO * base["stay"]:
            return STAGES[2], f"ở lại xem {s:.0f}% so mốc {base['stay']:.0f}%"
        if m.get("avp") is None:
            return UNKNOWN, "thiếu % xem"
        if base.get("avp") is None:
            return UNKNOWN, "thiếu mốc % xem của kênh"
        if m["avp"] < RATIO * base["avp"]:
            return STAGES[3], f"% xem {m['avp']:.0f} so mốc {base['avp']:.0f}"
        return STAGES[4], ""
    return UNKNOWN, "thiếu độ dài video"


def weekly(videos: list[dict], hf: dict, plans: dict[str, str], day: date) -> dict:
    """Video đăng trong 7 / 28 ngày tính tới `day` = ngày bản xuất (số trong bảng là số tới ngày ấy, không phải --date)."""
    base = baselines(videos, hf)
    rows, undated = [], 0
    for v in videos:
        pub = _day(v.get("published"))
        if pub is None:
            undated += 1
            continue
        age = (day - pub).days
        if not 0 <= age < 28:       # tuổi 0..27 = 28 ngày lịch, vừa khít kỳ 28d của bản xuất
            continue
        fmt = v.get("format") if v.get("format") in ("long", "short") else UNKNOWN
        m = life_metrics(v, age)
        st, note = stage(fmt, m, base.get(fmt, {}), hf.get(v.get("id")))
        rows.append({"id": v.get("id"), "plan": plans.get(v.get("id"), ""), "title": v.get("title", ""), "published": pub,
                     "age": age, "format": fmt, "m": m, "stage": st, "note": note})
    rows.sort(key=lambda r: (r["published"], r["id"] or ""), reverse=True)
    counts = {w: {f: {s: 0 for s in STAGES} for f in ("long", "short")} for w in (7, 28)}
    for r in rows:
        for w in (7, 28):
            if r["age"] < w and r["format"] in counts[w]:
                counts[w][r["format"]][r["stage"]] += 1
    return {"rows": rows, "counts": counts, "base": base, "undated": undated,
            "no_format": sum(r["format"] == UNKNOWN for r in rows)}


# ---------------- Short theo lô ----------------
def lot_label(row: dict | None) -> str:
    """Nhãn lô của một Short: ô thử nghiệm (`test_cell`) nếu có, không thì làn (`lane`)."""
    if row is None:
        return "không còn plan cục bộ"
    for key, name in (("test_cell", "ô thử"), ("lane", "làn")):
        if row.get(key):
            return f"{name} {row[key]}"
    return f"{UNKNOWN} (plan thiếu nhãn)"


def lot_stats(items: list[tuple[str, float | None]]) -> dict:
    """items = [(mã plan, lượt xem | None)] của một lô -> n, trung vị, % >= LOT_HIT_VIEWS, tốt nhất / kém nhất."""
    got = sorted(((v, rid) for rid, v in items if v is not None), key=lambda x: (-x[0], x[1]))
    vals = [v for v, _ in got]
    return {"n": len(vals), "missing": len(items) - len(vals),
            "median": statistics.median(vals) if vals else None,
            "hit_share": (sum(v >= LOT_HIT_VIEWS for v in vals) / len(vals)) if vals else None,
            "best": got[0] if got else None, "worst": got[-1] if got else None,
            "enough": len(vals) >= LOT_MIN_N}


def short_lots(root: Path, ch: str, videos: list[dict], hf: dict | None) -> dict:
    """Short đã đăng (sổ output/cl_staging/<kênh>/uploaded.json + pipelines/<kênh>/uploaded.json) gom theo nhãn lô.
    Số xem: view cửa sổ 7 ngày đầu của hf_brief nếu kênh có file (cùng tuổi, so được giữa các lô); không thì view trọn đời
    trong bản xuất Studio (tuổi khác nhau, chỉ để tham khảo). Không có số 24 giờ cục bộ. Thiếu số thì không đoán."""
    rows, entries = {}, []
    for d in (root / "output" / "cl_staging" / ch, root / "pipelines" / ch):
        rows.update({**_queue_rows(d), **_plan_rows(d)})
        entries += _ledger_entries(read_json(d / "uploaded.json"))
    if hf:
        metric = "view 7 ngày đầu (hf_brief)"
        views = {vid: num(m.get("views")) for vid, m in hf.items() if isinstance(m, dict)}
    elif videos:
        metric = "view trọn đời tới ngày bản xuất (Studio; tuổi video khác nhau)"
        views = {v.get("id"): num(v.get("lifetime_views")) for v in videos}
    else:
        metric, views = None, {}
    groups: dict[str, list] = {}
    seen = set()
    for rid, vid, _ in entries:
        if vid in seen:
            continue
        seen.add(vid)
        groups.setdefault(lot_label(rows.get(rid)), []).append((rid, views.get(vid)))
    lots = [{"label": k, **lot_stats(v)} for k, v in groups.items()]
    lots.sort(key=lambda x: (not x["enough"], -(x["median"] if x["median"] is not None else -1), x["label"]))
    return {"metric": metric, "shorts": len(seen), "lots": lots}


# ---------------- dự đoán ----------------
def due_predictions(path: Path, day: date, channels: list[str]) -> list[dict] | None:
    """Dòng predictions.jsonl đã tới ngày chấm (check / check_at <= day). None nếu không có file."""
    if not path.is_file():
        return None
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(line) if line.strip() else None
        except json.JSONDecodeError:
            continue
        if not isinstance(d, dict):
            continue
        when = _day(d.get("check") or d.get("check_at") or "")
        ch = str(d.get("channel") or "").lower()
        if when and when <= day and (not ch or ch in channels):
            out.append({**d, "_check": when})
    return sorted(out, key=lambda d: d["_check"])


# ---------------- soát trước YPP ----------------
def ypp_status(root: Path) -> dict:
    """{kênh: True / False / None} từ <root>/library/ypp_status.json, không có thì file của repo. None = chưa xác nhận."""
    for p in (root / "library" / "ypp_status.json", YPP_STATUS):
        data = read_json(p)
        if isinstance(data, dict):
            return {k: v.get("in_ypp") for k, v in data.items() if isinstance(v, dict)}
    return {}


def _plain(s) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s or "")).replace("**", "")).strip()


def _quoted(line: str) -> bool:
    """Cả câu nằm trong ngoặc kép (lời trích nguyên văn)."""
    t = _plain(line).rstrip(".,;:!?… ")
    return len(t) > 2 and t[0] in "“\"«「『" and t[-1] in "”\"»」』"


def quote_stats(row: dict) -> dict:
    """Phần lời là ĐỌC NGUYÊN VĂN: câu đọc bằng giọng trích kinh (`tts.alt.lines`, nhãn `voices` kinh/trich), câu có
    cảnh `visuals` kiểu quote, hoặc cả câu nằm trong ngoặc kép. share tính theo số ký tự; run = số câu trích liền nhau dài nhất."""
    script = row.get("script") or row.get("lines")          # plan Long/Short: `script`; mục hàng đợi VSD: `lines`
    lines = [x for x in script if isinstance(x, str)] if isinstance(script, list) else []
    tts = row.get("tts") if isinstance(row.get("tts"), dict) else {}
    alt = tts.get("alt") if isinstance(tts.get("alt"), dict) else {}
    alt_lines = {int(i) for i in alt.get("lines") or [] if str(i).isdigit()}
    voices = row.get("voices") if isinstance(row.get("voices"), list) else []
    visuals = row.get("visuals") if isinstance(row.get("visuals"), dict) else {}
    quote_scenes = {int(k) for k, v in visuals.items() if str(k).isdigit() and isinstance(v, dict) and v.get("type") == "quote"}
    total = quoted = n = run = best = 0
    for i, line in enumerate(lines, 1):
        size = len(_plain(line))
        total += size
        role = voices[i - 1] if i - 1 < len(voices) else None
        if i in alt_lines or i in quote_scenes or role in KINH_ROLES or _quoted(line):
            quoted += size
            n += 1
            run += 1
            best = max(best, run)
        else:
            run = 0
    return {"lines": len(lines), "quote_lines": n, "share": (quoted / total if total else 0.0), "run": best,
            "words": sum(len(_plain(x).split()) for x in lines)}


def _row_blob(row: dict, keys: tuple[str, ...]) -> str:
    return _plain(" ".join(json.dumps(row.get(k), ensure_ascii=False) for k in keys if row.get(k))).lower()


def audit_row(row: dict, kind: str) -> list[dict]:
    """Các dấu hiệu rủi ro của MỘT plan row đã đăng. kind = "long" | "short". Mỗi dấu hiệu: {rank, reason, action}."""
    out = []
    q = quote_stats(row)
    head = _row_blob(row, ("title", "format", "lane", "style", "kind"))
    credit = _row_blob(row, ("source", "source_label", "media_credit", "media_credits", "description", "audio", "audio_credit",
                             "audio_source", "seo"))
    chant = any(w in head for w in CHANT_WORDS)
    if chant and (CC_SA.search(credit) or q["lines"] == 0):
        why = "ghi nguồn CC BY-SA" if CC_SA.search(credit) else "plan không có lời của kênh"
        out.append({"rank": 0, "reason": f"video tụng / nghe kinh dựng từ bản ghi của bên thứ ba ({why}); giấy phép CC không miễn luật reused content",
                    "action": f"{A_PRIVATE} trước khi nộp YPP, hoặc {A_COMMENT} (lời dẫn + giảng của kênh chiếm phần lớn)"})
    if q["quote_lines"] >= VERBATIM_MIN_LINES and q["share"] >= VERBATIM_HIGH:
        out.append({"rank": 1, "reason": f"đọc nguyên văn chiếm {100 * q['share']:.0f}% lời ({q['quote_lines']}/{q['lines']} câu trích)",
                    "action": f"{A_COMMENT} (bản mới có giảng), không thì {A_PRIVATE}"})
    elif q["quote_lines"] >= VERBATIM_MIN_LINES and q["share"] >= VERBATIM_WARN:
        out.append({"rank": 2, "reason": f"đọc nguyên văn chiếm {100 * q['share']:.0f}% lời ({q['quote_lines']}/{q['lines']} câu trích)",
                    "action": A_COMMENT})
    elif kind == "long" and q["run"] >= VERBATIM_RUN:
        out.append({"rank": 2, "reason": f"có đoạn trích liền {q['run']} câu không xen lời giảng", "action": A_COMMENT})
    if kind == "short":
        media = row.get("media") if isinstance(row.get("media"), dict) else {}
        blob = json.dumps(media, ensure_ascii=False)
        moving = any(f'"kind": "{k}"' in blob for k in MOVING_KINDS) or bool(row.get("clips"))
        still = (str(row.get("style") or "").endswith("cards") or bool(row.get("image")) or bool(row.get("scene_img"))
                 or any(f'"kind": "{k}"' in blob for k in STILL_KINDS))
        if still and not moving and q["words"] < SLIDESHOW_MAX_WORDS:
            private = q["words"] < SLIDESHOW_PRIVATE_WORDS
            out.append({"rank": 3, "reason": f"Short ảnh tĩnh nối nhau, lời chỉ {q['words']} chữ (ít bình giảng)",
                        "action": A_PRIVATE if private else f"{A_KEEP}; bài sau cùng khuôn phải có lời giảng dài hơn"})
    return out


def _plan_rows(d: Path) -> dict[str, dict]:
    rows = {}
    for f in sorted(d.glob("plan_*.json")) if d.is_dir() else ():
        data = read_json(f)
        for r in data if isinstance(data, list) else ():
            if isinstance(r, dict) and r.get("id"):
                rows[str(r["id"])] = r
    return rows


def _queue_rows(d: Path) -> dict[str, dict]:
    """Mục hàng đợi kiểu VSD: <d>/specs/*.json rồi <d>/queue/uploaded/*.json (bản đã đăng thắng). id = khoá `id` hoặc tên
    file; tiêu đề lấy từ packaging.title, ngày từ publish_at / packaging.publish_slot_utc khi mục không có `day`."""
    rows = {}
    for sub in (d / "specs", d / "queue" / "uploaded"):
        for f in sorted(sub.glob("*.json")) if sub.is_dir() else ():
            item = read_json(f)
            if not isinstance(item, dict) or f.name.endswith(".log.json"):
                continue
            pk = item.get("packaging") if isinstance(item.get("packaging"), dict) else {}
            rows[str(item.get("id") or f.stem)] = {
                **item, "title": item.get("title") or pk.get("title"),
                "day": item.get("day") or item.get("publish_at") or pk.get("publish_slot_utc")}
    return rows


def _ledger_entries(ledger) -> list[tuple[str, str, str | None]]:
    """[(mã plan, video_id, ngày hẹn | None)] từ sổ kiểu dict {mã: video_id} (Long, Short BUD/FS) hoặc list[dict] với
    id / video_id / publish_at (pipelines/vsd)."""
    if isinstance(ledger, dict):
        return [(str(rid), vid, None) for rid, vid in ledger.items() if isinstance(vid, str)]
    if isinstance(ledger, list):
        return [(str(e["id"]), e["video_id"], e.get("publish_at")) for e in ledger
                if isinstance(e, dict) and e.get("id") and isinstance(e.get("video_id"), str)]
    return []


def reuse_audit(root: Path, ch: str, day: date) -> dict:
    """Video đã lên kênh (có trong uploaded.json: công khai hoặc đang hẹn giờ) có dấu hiệu reused / inauthentic content.
    Chỉ đọc file cục bộ. Bỏ video đã ẩn theo <kênh>/hidden_*.json. Bài trong sổ mà không còn plan cục bộ thì không soát
    được lời: chỉ đếm, trừ khi id gợi ý video tụng / nghe kinh (lane dựng từ bản ghi Commons CC BY-SA).
    Đọc cả sổ + hàng đợi kiểu VSD ở output/cl_staging/<kênh>/ và pipelines/<kênh>/ (VSD_PIPELINE_HOME khác thì không thấy)."""
    base = root / "output" / "cl_staging"
    hidden = set()
    for f in sorted((base / ch).glob("hidden_*.json")) if (base / ch).is_dir() else ():
        data = read_json(f)
        hidden |= {x.get("id") for x in data if isinstance(x, dict)} if isinstance(data, list) else set()
    out = {"items": [], "scanned": {"long": 0, "short": 0}, "no_plan": 0, "hidden": 0,
           "chant_dir": (base / "long" / "research" / f"{ch}_chant").is_dir()}
    # Short: thư mục staging của kênh, và thư mục pipeline kiểu VSD (sổ list[dict] + queue/uploaded, specs).
    for kind, d in (("long", base / "long"), ("short", base / ch), ("short", root / "pipelines" / ch)):
        rows = {**_queue_rows(d), **_plan_rows(d)}
        for rid, vid, pub in _ledger_entries(read_json(d / "uploaded.json")):
            row = rows.get(rid)
            low = rid.lower()
            if kind == "long" and (row.get("series") != ch if row else not re.search(rf"(^|_){ch}(_|$)", low)):
                continue            # sổ Long chung nhiều kênh: chỉ lấy bài của kênh này
            if vid in hidden:
                out["hidden"] += 1
                continue
            if row is None:
                out["no_plan"] += 1
                if any(w in low for w in CHANT_ID_WORDS):
                    out["items"].append({"plan": rid, "video": vid, "kind": kind, "title": UNKNOWN, "status": UNKNOWN, "when": None,
                                         "rank": 0, "reason": "đăng ngoài plan, id gợi ý video tụng / nghe kinh dựng từ bản ghi bên thứ ba "
                                                              "(lane video kinh Commons CC BY-SA); không có lời của kênh để soát",
                                         "action": f"{A_PRIVATE} trước khi nộp YPP, hoặc {A_COMMENT} (lời dẫn + giảng của kênh chiếm phần lớn)"})
                continue
            out["scanned"][kind] += 1
            when = _day(row.get("day")) or _day(pub)
            status = UNKNOWN if when is None else ("công khai" if when <= day else f"hẹn giờ {when}")
            for f in audit_row(row, kind):
                out["items"].append({"plan": rid, "video": vid, "kind": kind, "title": _plain(row.get("title")), "status": status,
                                     "when": when, **f})
    out["items"].sort(key=lambda x: (x["rank"], -(x["when"].toordinal() if x["when"] else 0), x["plan"]))
    return out


# ---------------- gộp + in ----------------
def channel_report(root: Path, ch: str, day: date) -> dict:
    rep = _channel_report(root, ch, day)
    found = find_export(root, ch, day)
    hf = read_json(root / "chunks_cache" / "brief" / f"metrics_{ch}.json")
    lots = short_lots(root, ch, (read_csv(found[1] / "videos.csv") or []) if found else [],
                      hf if isinstance(hf, dict) else None)
    if lots["shorts"]:              # kênh chưa có Short nào trong sổ đăng: không in mục
        rep["lots"] = lots
    in_ypp = ypp_status(root).get(ch)
    if in_ypp is not None:          # kênh chưa khai trạng thái (UNKNOWN): không thêm khoá, bản in nhắc một dòng
        rep["in_ypp"] = bool(in_ypp)
    if in_ypp is False:             # chỉ kênh CHƯA vào YPP mới soát
        rep["audit"] = reuse_audit(root, ch, day)
    return rep


def _channel_report(root: Path, ch: str, day: date) -> dict:
    found = find_export(root, ch, day)
    if not found:
        return {"channel": ch, "missing": NO_EXPORT}
    exp_day, d = found
    videos = read_csv(d / "videos.csv") or []
    raw = d / "raw"
    life_days = [x for x in (_day(r.get("Date")) for r in read_csv(raw / "content_type__lifetime" / "totals.csv") or []) if x]
    hf = read_json(root / "chunks_cache" / "brief" / f"metrics_{ch}.json")
    return {"channel": ch, "export": exp_day, "stale_days": (day - exp_day).days, "videos": len(videos),
            "has_hf": isinstance(hf, dict),
            "ypp": ypp_ledger(videos, read_csv(raw / "daily__365d" / "table.csv"),
                              read_csv(raw / "content_type__365d" / "table.csv"),
                              read_csv(raw / "content_type__lifetime" / "table.csv"),
                              min(life_days) if life_days else None, day, DEADLINES.get(ch)),
            "weekly": weekly(videos, hf if isinstance(hf, dict) else {}, plan_ids(root, ch), exp_day)}


def _n(x, nd: int = 0) -> str:
    return UNKNOWN if x is None else f"{x:,.{nd}f}"


def _cell(s) -> str:
    return str(s).replace("|", "/").replace("\n", " ")


def _ypp_lines(y: dict) -> list[str]:
    a, b = y["window"]
    L = ["### Sổ YPP", "", "| Chỉ số | Giá trị |", "|---|---|",
         f"| Cửa sổ 365 ngày | {f'{a} đến {b}' if a else UNKNOWN} |",
         f"| Giờ xem cả kênh (mọi loại) | {_n(y['total'], 1)} |"]
    lo_h, hi_h = y["long"], y["long_hi"]
    if lo_h is None:
        long_txt = pct = UNKNOWN
    elif y["long_exact"]:
        long_txt, pct = _n(lo_h, 1), f"{100 * lo_h / YPP_HOURS:.1f}%"
    elif hi_h is not None:
        long_txt = f"từ {_n(lo_h, 1)} (chặn dưới) đến {_n(hi_h, 1)} (chặn trên); con số chính xác: UNKNOWN"
        pct = f"từ {100 * lo_h / YPP_HOURS:.1f}% đến {100 * hi_h / YPP_HOURS:.1f}%"
    else:
        long_txt = f">= {_n(lo_h, 1)} (chặn dưới; chặn trên: UNKNOWN)"
        pct = f">= {100 * lo_h / YPP_HOURS:.1f}% (chặn trên: UNKNOWN)"
    L += [f"| Giờ Long (tính cho YPP) | {long_txt} |",
          f"| Giờ Short (KHÔNG tính cho {YPP_HOURS:,} giờ) | {_n(y['short'], 1)}"
          f"{'' if y['short_exact'] or y['short'] is None else ' (chặn dưới)'} |",
          f"| Tiến độ so {YPP_HOURS:,} giờ | {pct} |",
          f"| Sub ròng trọn đời (Studio, gần bằng số sub) | {_n(y['subs'])}"
          + ("" if y["subs"] is None else f" = {100 * y['subs'] / YPP_SUBS:.1f}% của {YPP_SUBS:,}") + " |",
          f"| Nguồn số chia Long/Short | {y['source'] or UNKNOWN} |"]
    dl = y.get("deadline")
    if dl:
        lo, hi, left = dl["lo"], dl["hi"], dl["days_left"]
        L.append(f"| Số ngày còn lại tới {dl['date']} | {left} |")
        if lo is None:
            miss = UNKNOWN
        elif y["long_exact"]:
            miss = f"{_n(lo['need_hours'], 1)} giờ"
        elif hi is not None:
            miss = f"từ {_n(hi['need_hours'], 1)} đến {_n(lo['need_hours'], 1)} giờ"
        else:
            miss = f"tối đa {_n(lo['need_hours'], 1)} giờ (chặn dưới: UNKNOWN)"
        if lo is not None and lo["need_hours"] == 0:
            need = f"đã đạt {YPP_HOURS:,} giờ"
        elif left < 0:
            need = "đã qua hạn"
        elif left == 0:
            need = f"hôm nay là hạn cuối, còn thiếu {miss}"
        elif lo is None:
            need = UNKNOWN
        elif y["long_exact"]:
            need = f"{lo['per_day']:.1f} giờ Long/ngày (còn thiếu {miss})"
        elif hi is not None:
            need = f"từ {hi['per_day']:.1f} đến {lo['per_day']:.1f} giờ Long/ngày (còn thiếu {miss})"
        else:
            need = f"tối đa {lo['per_day']:.1f} giờ Long/ngày (chặn dưới: UNKNOWN; còn thiếu {miss})"
        L.append(f"| Cần thêm mỗi ngày | {need} |")
    L.append("")
    if y["from_videos"] and not (y["long_exact"] and y["short_exact"]):
        L += [f"_Chưa có `raw/content_type__365d`: giờ Long/Short cộng từ bảng video, chỉ là chặn dưới (Studio cắt bảng ở 500 dòng; "
              f"{y['missing_videos']} video không có số giờ ở kỳ nào; {y['no_format']} video thiếu loại video nên không cộng được). "
              "Xuất thêm báo cáo content_type kỳ 365 ngày để có số chính xác._", ""]
    if y["inconsistent"]:
        L += ["_Tổng giờ của `daily__365d` nhỏ hơn tổng cộng từ bảng video (hai bảng lệch ngày hoặc thiếu ngày): chặn trên của giờ Long là UNKNOWN._", ""]
    L += ["_Cửa sổ 365 ngày trượt: giờ của ngày cũ nhất rơi ra mỗi ngày, nên số giờ cần thêm thực tế cao hơn phép chia trên._", ""]
    return L


def _weekly_lines(w: dict, has_hf: bool) -> list[str]:
    L = ["### Bảng điểm tuần (video đăng trong 7 / 28 ngày trước ngày bản xuất)", ""]
    b = w["base"]
    L += ["Mốc của kênh (trung vị kỳ 90 ngày): "
          f"Long CTR {_n(b['long']['ctr'], 1)}%, Long % xem {_n(b['long']['avp'], 1)}, "
          f"Short ở lại xem {_n(b['short']['stay'], 0)}%, Short % xem {_n(b['short']['avp'], 0)}. "
          f"Thua = dưới {RATIO:g} lần mốc.", ""]
    if not has_hf:
        L += ["_Không có `chunks_cache/brief/metrics_<kênh>.json`: tỉ lệ ở lại xem của Short là UNKNOWN trừ khi bản xuất có cột này._", ""]
    L += ["| Giai đoạn thua | Long 7 ngày | Short 7 ngày | Long 28 ngày | Short 28 ngày |", "|---|---|---|---|---|"]
    c = w["counts"]
    for s in STAGES:
        L.append(f"| {s} | {c[7]['long'][s]} | {c[7]['short'][s]} | {c[28]['long'][s]} | {c[28]['short'][s]} |")
    L.append("")
    if w["undated"]:
        L += [f"_{w['undated']} video thiếu ngày đăng trong bản xuất, không xếp được vào 7 / 28 ngày._", ""]
    if w["no_format"]:
        L += [f"_{w['no_format']} video trong 28 ngày thiếu loại video (format) trong bản xuất: không vào bảng đếm trên, "
              "liệt kê riêng bên dưới với giai đoạn UNKNOWN._", ""]
    # Short không liệt kê đạt/thua từng bài: chấm theo lô ở mục "Short theo lô" (PO 14/12).
    for fmt, label in (("long", "Long"), (UNKNOWN, "Thiếu loại video (format)")):
        rows = [r for r in w["rows"] if r["format"] == fmt]
        if not rows:
            continue
        L += [f"**{label}**", "",
              "| Đăng | Tuổi | Plan | Video | Lượt xem | Hiển thị | CTR % | % xem | Giai đoạn thua | Ghi chú |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for r in rows:
            m = r["m"]
            L.append(f"| {r['published']} | {r['age']} | {r['plan']} | {r['id']} {_cell(r['title'])[:50]} | "
                     f"{_n(m.get('views'))} | {_n(m.get('impressions'))} | {_n(m.get('ctr'), 1)} | {_n(m.get('avp'), 1)} | "
                     f"{r['stage']} | {_cell(r['note'])} |")
        L.append("")
    return L


def _lot_lines(lots: dict | None) -> list[str]:
    if lots is None:
        return []
    L = ["### Short theo lô", "",
         f"Short chấm theo lô, không đạt/thua từng bài: trung vị lượt xem + tỉ lệ chạm {LOT_HIT_VIEWS:,} view. "
         f"Nhãn lô = `test_cell` của plan, không có thì `lane`. Lô dưới {LOT_MIN_N} Short có số: chưa đủ mẫu.", ""]
    if lots["metric"] is None:
        return L + [f"_Không có số xem (thiếu `chunks_cache/brief/metrics_<kênh>.json` và bản xuất Studio): UNKNOWN "
                    f"cho {lots['shorts']} Short trong sổ đăng._", ""]
    if not lots["lots"]:
        return L + ["_Sổ đăng Short trống._", ""]
    L += [f"Số xem dùng: {lots['metric']}; views_24h: UNKNOWN (không có nguồn số 24 giờ cục bộ). "
          f"{lots['shorts']} Short trong sổ đăng.", "",
          f"| Lô | n có số | Chưa có số | Trung vị view | % >= {LOT_HIT_VIEWS:,} | Tốt nhất | Kém nhất | Đánh giá |",
          "|---|---|---|---|---|---|---|---|"]
    for g in lots["lots"]:
        best = f"{_cell(g['best'][1])} ({_n(g['best'][0])})" if g["best"] else UNKNOWN
        worst = f"{_cell(g['worst'][1])} ({_n(g['worst'][0])})" if g["worst"] else UNKNOWN
        hit = UNKNOWN if g["hit_share"] is None else f"{100 * g['hit_share']:.0f}%"
        verdict = "đủ mẫu" if g["enough"] else f"chưa đủ mẫu (cần ≥{LOT_MIN_N})"
        L.append(f"| {_cell(g['label'])} | {g['n']} | {g['missing']} | {_n(g['median'])} | {hit} | {best} | {worst} | {verdict} |")
    return L + [""]


def _audit_lines(r: dict) -> list[str]:
    if "in_ypp" not in r:
        return ["_Chưa khai trạng thái YPP của kênh trong `library/ypp_status.json` (UNKNOWN): không in mục soát trước YPP._", ""]
    a = r.get("audit")
    if a is None:
        return []
    L = ["### Soát trước YPP: rủi ro reused / inauthentic content", "",
         "Kênh chưa vào YPP. Luật (YouTube Help answer/1311392): không kiếm tiền với \"Content that exclusively features readings "
         "of other materials you did not originally create\" và \"Image slideshows, templated storylines ... with minimal or no "
         "narrative, commentary, or educational value\"; luật áp cho cả kênh, giấy phép CC không miễn. Bảng dưới là dấu hiệu "
         "dò từ plan cục bộ (ngưỡng khởi điểm), chỉ để Lead soát tay: không gọi YouTube, không đổi gì trên kênh. "
         "Trạng thái suy từ ngày hẹn trong plan; video đã chuyển riêng tư tay ngoài `hidden_*.json` thì bảng không biết.", "",
         f"Đã soát {a['scanned']['long']} Long và {a['scanned']['short']} Short có plan cục bộ; bỏ {a['hidden']} video đã ẩn; "
         f"{a['no_plan']} bài trong sổ đăng không còn plan cục bộ (lời: UNKNOWN, chưa soát được)."
         + (f" Có thư mục `research/{r['channel']}_chant` (bản ghi tụng kinh của bên thứ ba)." if a["chant_dir"] else ""), ""]
    if not a["items"]:
        return L + ["_Không thấy dấu hiệu nào theo ngưỡng hiện tại._", ""]
    L += ["| Plan | Video | Loại | Trạng thái | Tiêu đề | Lý do | Gợi ý |", "|---|---|---|---|---|---|---|"]
    for x in a["items"]:
        L.append(f"| {_cell(x['plan'])} | {_cell(x['video'])} | {'Long' if x['kind'] == 'long' else 'Short'} | {x['status']} | "
                 f"{_cell(x['title'])[:60]} | {_cell(x['reason'])} | {_cell(x['action'])} |")
    return L + [""]


def render(reports: list[dict], preds: list[dict] | None, day: date) -> str:
    L = [f"# Bảng điểm tuần + sổ YPP, ngày {day}", "",
         "Số lấy từ bản xuất Studio cục bộ, không gọi API. Con số chính thức của YPP là bộ đếm ở Studio > Kiếm tiền "
         "(chỉ tính video công khai; bản xuất không tách được). Thiếu số thì ghi UNKNOWN.", ""]
    for r in reports:
        L += [f"## {r['channel'].upper()}", ""]
        if r.get("missing"):
            L += [f"_{r['missing']}_", ""] + _lot_lines(r.get("lots")) + _audit_lines(r)
            continue
        L += [f"Bản xuất {r['export']} (cũ {r['stale_days']} ngày), {r['videos']} video."
              + (" **Cảnh báo:** bản xuất quá 7 ngày, nên xuất lại trước khi đọc bảng." if r["stale_days"] > 7 else ""), ""]
        L += _ypp_lines(r["ypp"]) + _weekly_lines(r["weekly"], r["has_hf"]) + _lot_lines(r.get("lots")) + _audit_lines(r)
    L += ["## Dự đoán tới hạn chấm", ""]
    if preds is None:
        L += ["_Chưa có `output/cl_staging/ops/predictions.jsonl`._"]
    elif not preds:
        L += ["_Không có dự đoán nào tới hạn._"]
    else:
        L += ["| Hạn chấm | Kênh | Video | Dự đoán |", "|---|---|---|---|"]
        for d in preds:
            name = d.get("video_id") or d.get("topic") or d.get("video") or d.get("slug") or UNKNOWN
            pred = d.get("pred") if isinstance(d.get("pred"), dict) else {k: v for k, v in d.items() if k.startswith(("views_", "ctr", "avp"))}
            L.append(f"| {d['_check']} | {_cell(d.get('channel') or UNKNOWN)} | {_cell(name)} | "
                     f"{_cell(json.dumps(pred, ensure_ascii=False))} |")
    return "\n".join(L) + "\n"


def run(root: Path, channels: list[str], day: date, out: Path | None = None) -> Path:
    ops = root / "output" / "cl_staging" / "ops"
    reports = [channel_report(root, c, day) for c in channels]
    preds = due_predictions(ops / "predictions.jsonl", day, channels)
    p = (out or ops) / day.isoformat() / "scorecard.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(render(reports, preds, day), encoding="utf-8")
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--channels", default=",".join(CHANNELS), help="danh sách kênh, cách nhau dấu phẩy")
    ap.add_argument("--date", default=date.today().isoformat(), help="YYYY-MM-DD; lấy bản xuất mới nhất <= ngày này")
    ap.add_argument("--out", default=None, help="thư mục ghi (mặc định output/cl_staging/ops); file là <out>/<date>/scorecard.md")
    ap.add_argument("--root", default=str(ROOT), help="gốc repo chứa output/ và chunks_cache/")
    a = ap.parse_args(argv)
    channels = [c.strip().lower() for c in a.channels.split(",") if c.strip()]
    print(run(Path(a.root), channels, date.fromisoformat(a.date), Path(a.out) if a.out else None))
    return 0


if __name__ == "__main__":
    sys.exit(main())

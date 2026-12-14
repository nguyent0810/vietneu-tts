"""Gộp số theo kênh x dạng (Short/Long): trong ngày + cuốn chiếu 14 ngày; "điểm chung của video thắng" (chỉ khi n >= 3);
bảng "kênh mình vs đối thủ nóng" cho fs/bud/vsd từ CSV của tools/ops/short_opening_measure.py (nếu có)."""
from __future__ import annotations

import csv
import json
from datetime import date, timedelta
from pathlib import Path

from .common import median, quartiles

MIN_N = 3
OURS_CHANNELS = ("fs", "bud", "vsd")
HOOKS = ("question", "number", "conflict_paradox", "direct_address", "story_scene")

# (tên phẳng, mảng, khoá, nhãn tiếng Việt, đơn vị/định dạng)
KEY_METRICS = [
    ("title_chars", "seo", "title_chars", "Tiêu đề (ký tự)", "0"),
    ("title_caps_share", "seo", "title_caps_share", "Tỉ lệ chữ VIẾT HOA trong tiêu đề", "%"),
    ("title_has_number", "seo", "title_has_number", "Tiêu đề có số", "bool"),
    ("title_has_question", "seo", "title_has_question", "Tiêu đề có dấu ?", "bool"),
    ("title_trigger_count", "seo", "title_trigger_count", "Từ cảm xúc trong tiêu đề", "0.0"),
    ("hashtag_count", "seo", "hashtag_count", "Số hashtag", "0.0"),
    ("tag_count", "seo", "tag_count", "Số tag", "0.0"),
    ("upload_hour_vn", "seo", "upload_hour_vn", "Giờ đăng (VN)", "0"),
    ("duration_s", "seo", "duration_s", "Độ dài (s)", "0"),
    ("like_rate", "seo", "like_rate", "Like / view", "%2"),
    ("comment_rate", "seo", "comment_rate", "Bình luận / view", "%2"),
    ("views_per_sub", "seo", "views_per_sub", "View / sub kênh", "0.00"),
    ("thumb_ocr_words", "thumb", "ocr_word_count", "Chữ trên thumbnail (OCR)", "0.0"),
    ("thumb_text_area", "thumb", "text_area_share", "Diện tích chữ thumbnail", "%"),
    ("thumb_legibility_168", "thumb", "legibility_168", "Chữ thumbnail còn đọc ở 168px", "%"),
    ("thumb_faces", "thumb", "face_count", "Mặt người trên thumbnail", "0.0"),
    ("thumb_brightness", "thumb", "brightness", "Độ sáng thumbnail (0-1)", "0.00"),
    ("thumb_contrast", "thumb", "contrast", "Tương phản thumbnail", "0.00"),
    ("thumb_saturation", "thumb", "saturation", "Bão hoà thumbnail (0-1)", "0.00"),
    ("thumb_center", "thumb", "center_edge_share", "Biên dồn vào giữa (0,25 = đều)", "0.00"),
    ("wpm", "script", "wpm", "Chữ / phút", "0"),
    ("words_per_s_3s", "script", "words_per_s_3s", "Chữ / giây 3 s đầu", "0.0"),
    ("first_word_s", "script", "first_word_s", "Chữ đầu tiên (s)", "0.00"),
    ("sentence_len_median", "script", "sentence_len_median", "Câu (chữ, trung vị)", "0.0"),
    ("short_sentence_share", "script", "short_sentence_share", "Câu <= 6 chữ", "%"),
    ("questions_per_min", "script", "questions_per_min", "Câu hỏi / phút", "0.0"),
    ("ban_per_min", "script", "ban_per_min", "'bạn' / phút", "0.0"),
    ("promise_90s", "script", "promise_90s", "Có lời hứa trong 90 s đầu", "bool"),
    ("repeat_trigram_share", "script", "repeat_trigram_share", "Lặp bộ-3-chữ", "%"),
    ("lufs", "audio", "lufs_integrated", "Độ to (LUFS)", "0.0"),
    ("first_voice_s_mix", "audio", "first_voice_s_mix", "Vào tiếng (s, tiếng trộn)", "0.00"),
    ("first_voice_s_transcript", "audio", "first_voice_s_transcript", "Vào lời (s, bản lời)", "0.00"),
    ("pauses_per_min", "audio", "pauses_per_min", "Quãng lặng > 0,3 s / phút", "0.0"),
    ("bgm_present", "audio", "bgm_present", "Có nhạc nền", "bool"),
    ("music_under_voice_db", "audio", "music_under_voice_db", "Nhạc dưới lời (dB)", "0.0"),
    ("onsets_in_gaps", "audio", "onsets_per_min_in_gaps", "Tiếng động trong khe / phút", "0"),
    ("cuts_per_10s_all", "edit", "cuts_per_10s_all", "Cắt / 10 s (cả đoạn)", "0.0"),
    ("cuts_per_10s_0_15", "edit", "cuts_per_10s_0_15", "Cắt / 10 s (0-15 s)", "0.0"),
    ("cuts_per_10s_15_60", "edit", "cuts_per_10s_15_60", "Cắt / 10 s (15-60 s)", "0.0"),
    ("avg_shot_s", "edit", "avg_shot_s", "Độ dài cảnh TB (s)", "0.0"),
    ("motion", "edit", "motion_intensity", "Chuyển động (0-1)", "0.000"),
    ("text_frame_share", "edit", "text_frame_share_60s", "Khung có chữ trên hình (60 s đầu)", "%"),
    ("face_frame_share", "edit", "face_frame_share_60s", "Khung có mặt người (60 s đầu)", "%"),
    ("first_frame_motion", "edit", "first_frame_motion", "Khung đầu đã chuyển động", "bool"),
    ("first_frame_text", "edit", "first_frame_text", "Khung đầu có chữ", "bool"),
] + [(f"hook_{h}", "script", "hook_types", f"Móc mở đầu: {h}", "bool") for h in HOOKS]
LABEL = {k: lab for k, _, _, lab, _ in KEY_METRICS}
FMT = {k: f for k, _, _, _, f in KEY_METRICS}


def flatten(video: dict) -> dict:
    a = video.get("analysis") or {}
    out = {}
    for name, area, key, _, _ in KEY_METRICS:
        v = ((a.get(area) or {}).get("values") or {}).get(key)
        if name.startswith("hook_"):
            out[name] = None if v is None else (name[5:] in v)
        else:
            out[name] = v
    return out


def aggregate(flats: list[dict]) -> dict:
    agg = {}
    for name, _, _, _, fmt in KEY_METRICS:
        vals = [f.get(name) for f in flats if f.get(name) is not None]
        if fmt == "bool":
            agg[name] = {"n": len(vals), "share": (sum(1 for v in vals if v) / len(vals)) if vals else None}
        else:
            nums = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
            q = quartiles(nums)
            agg[name] = {"n": len(nums), "median": median(nums), "q1": q[0] if q else None, "q3": q[1] if q else None}
    return agg


def fmt_num(v, fmt: str) -> str:
    if v is None:
        return "—"
    if fmt == "bool":
        return "có" if v else "không"
    if fmt.startswith("%"):
        nd = int(fmt[1:]) if len(fmt) > 1 else 0
        s = f"{v * 100:.{nd}f}%"
    elif fmt == "0":
        s = f"{v:.0f}"
    else:
        nd = len(fmt.split(".")[1]) if "." in fmt else 0
        s = f"{v:.{nd}f}"
    return s.replace(".", ",")


def winners_share(agg: dict, min_n: int = MIN_N) -> list[dict]:
    """Câu tất định cho chỉ số có n >= min_n: bool chiếm >= 70% hoặc <= 30%; số có IQR hẹp (<= 50% |trung vị|)."""
    out = []
    for name, _, _, label, fmt in KEY_METRICS:
        a = agg.get(name) or {}
        n = a.get("n", 0)
        if n < min_n:
            continue
        if fmt == "bool":
            s = a["share"]
            if s >= 0.7:
                out.append({"metric": name, "n": n, "share": s, "text": f"{label}: {round(s * n)}/{n} video"})
            elif s <= 0.3:
                out.append({"metric": name, "n": n, "share": s, "text": f"{label}: chỉ {round(s * n)}/{n} video"})
        else:
            med, q1, q3 = a["median"], a["q1"], a["q3"]
            if med is None or q1 is None:
                continue
            if abs(q3 - q1) <= 0.5 * abs(med) and med != 0:
                out.append({"metric": name, "n": n, "median": med, "q1": q1, "q3": q3,
                            "text": f"{label}: trung vị {fmt_num(med, fmt)} (IQR {fmt_num(q1, fmt)}–{fmt_num(q3, fmt)}, n={n})"})
    return out


def load_window(out_root: Path, day: date, days: int = 14) -> list[dict]:
    """Mọi video JSON trong out_root/<ngày>/videos/ của `days` ngày tới `day` (gồm cả hôm nay)."""
    vids = []
    for i in range(days):
        d = (day - timedelta(days=i)).isoformat()
        for p in sorted((Path(out_root) / d / "videos").glob("*.json")):
            try:
                v = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(v, dict) and v.get("kenh"):
                vids.append(v)
    seen, uniq = set(), []
    for v in vids:   # cùng video phân tích hai lần trong cửa sổ: giữ bản mới nhất (đọc từ ngày mới về cũ)
        if v.get("video_id") not in seen:
            seen.add(v.get("video_id"))
            uniq.append(v)
    return uniq


def group(videos: list[dict]) -> dict:
    g: dict = {}
    for v in videos:
        g.setdefault(v["kenh"], {}).setdefault(v.get("format") or "?", []).append(flatten(v))
    return g


# ---------------- kênh mình ----------------
def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def find_ours_csv(root: Path, day: date, max_age_days: int = 7) -> Path | None:
    base = Path(root) / "output" / "cl_staging" / "ops" / "short_opening"
    for i in range(max_age_days + 1):
        p = base / f"{(day - timedelta(days=i)).isoformat()}.csv"
        if p.exists():
            return p
    return None


def load_ours(csv_path: Path | None) -> dict:
    """{kênh: {n, first_voice_s, words_per_s_3s, pauses_per_min, cuts_per_10s}} (trung vị, UNKNOWN/trống bỏ qua)."""
    if not csv_path or not Path(csv_path).exists():
        return {}
    rows: dict = {}
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            k = r.get("channel")
            if k not in OURS_CHANNELS:
                continue
            dur = _f(r.get("duration_s"))
            p = _f(r.get("pauses_gt_0_3"))
            rows.setdefault(k, []).append({"first_voice_s": _f(r.get("first_voice_s")),
                                           "words_per_s_3s": _f(r.get("words_per_s_3s")),
                                           "pauses_per_min": (p / (dur / 60)) if p is not None and dur else None,
                                           "cuts_per_10s": _f(r.get("cuts_per_10s"))})
    out = {}
    for k, rs in rows.items():
        out[k] = {"n": len(rs)}
        for key in ("first_voice_s", "words_per_s_3s", "pauses_per_min", "cuts_per_10s"):
            vals = [r[key] for r in rs if r[key] is not None]
            out[k][key] = {"median": median(vals), "n": len(vals)}
    return out


OURS_MAP = [  # (cột của mình, chỉ số đối thủ, nhãn, định dạng, ghi chú)
    ("first_voice_s", "first_voice_s_mix", "Vào tiếng (s)", "0.00", "cùng silencedetect -35 dB / 0,1 s trên tiếng trộn"),
    ("words_per_s_3s", "words_per_s_3s", "Chữ / giây 3 s đầu", "0.0", "của mình từ manifest TTS, đối thủ từ bản lời"),
    ("pauses_per_min", "pauses_per_min", "Quãng lặng > 0,3 s / phút", "0.0", "cùng cách đếm"),
    ("cuts_per_10s", "cuts_per_10s_all", "Cắt / 10 s", "0.0",
     "CỘT CỦA MÌNH CHƯA TIN ĐƯỢC (crossfade, scene 0,3); đối thủ đo bằng bộ dò khác — chỉ tham khảo"),
]


def ours_vs(ours: dict, comp_short_flats: dict[str, list[dict]]) -> dict:
    out = {}
    for k in OURS_CHANNELS:
        if k not in ours:
            continue
        flats = comp_short_flats.get(k) or []
        rows = []
        for ok, ck, label, fmt, note in OURS_MAP:
            cv = [f.get(ck) for f in flats if f.get(ck) is not None]
            rows.append({"metric": label, "ours_median": ours[k][ok]["median"], "ours_n": ours[k][ok]["n"],
                         "comp_median": median(cv), "comp_n": len(cv),
                         "diff": (ours[k][ok]["median"] - median(cv)) if ours[k][ok]["median"] is not None and cv else None,
                         "fmt": fmt, "note": note})
        out[k] = rows
    return out


def build(today_videos: list[dict], out_root: Path, day: date, repo_root: Path, ours_csv: Path | None = None) -> dict:
    window = load_window(out_root, day)
    gd, gw = group(today_videos), group(window)
    channels = sorted(set(gd) | set(gw))
    res = {"channels": {}}
    for k in channels:
        c = {}
        for fmt in ("short", "long"):
            day_f = (gd.get(k) or {}).get(fmt) or []
            win_f = (gw.get(k) or {}).get(fmt) or []
            agg_w = aggregate(win_f)
            c[fmt] = {"day": aggregate(day_f), "day_n": len(day_f), "rolling14": agg_w, "rolling14_n": len(win_f),
                      "winners_share": winners_share(agg_w)}
        res["channels"][k] = c
    csv_path = ours_csv or find_ours_csv(repo_root, day)
    ours = load_ours(csv_path)
    res["ours_csv"] = str(Path(csv_path).name) if csv_path else None
    res["ours_vs_competitors"] = ours_vs(ours, {k: (gw.get(k) or {}).get("short") or [] for k in OURS_CHANNELS})
    res["min_n"] = MIN_N
    return res

"""Gói thống kê gọn cho agent: `agent/<kênh>.{json,md}` (#642, ticket 181, schema_version 1).

Chỉ điều có ý nghĩa thống kê, mỗi khẳng định kèm cỡ mẫu, khoảng tin cậy/q và mã video làm bằng chứng. Tất định, không LLM.

Quần thể: video của đối thủ `status = 'active'` của kênh, đăng trong 28 ngày, khớp `niche_regex`, có r.
  r = view tại tuổi / trung vị cùng tuổi của 20 video cùng định dạng trước đó của chính kênh ấy (`topics.breakout_ratios`);
      lấy r ở mốc 72 giờ (nội suy log), thiếu thì 7 ngày, rồi 24 giờ.
  Nhóm thắng = top 20% r (cần >= 30 video có r, thiếu thì các mục thống kê ghi `missing`).
Mẫu tiêu đề + cụm đề: lift = P(f | thắng) / P(f | tất cả) làm mượt Laplace; Fisher chính xác một phía; BH trong từng họ;
  báo khi support >= 8 và q < 0,1; `ci` = Wilson 90% của P(thắng | f) chia tỉ lệ thắng (trần n/n_f, n/n_thắng).
Định dạng/độ dài/giờ VN/thứ: từng nhóm so với phần còn lại bằng Mann–Whitney (xấp xỉ chuẩn); mỗi bên >= 10; BH q < 0,05.
Kênh mình: chờ T3 (Reporting/Analytics) nên `own` = {"missing": "chờ T3 analytics"}.

Tầng: `outbox/public/agent/<kênh>.{json,md}` (chỉ số công khai, qua `tiers.assert_public`) và
`outbox/private/agent/<kênh>.json` (thêm đề bị loại vì trùng nội dung kênh mình, lỗi chi tiết). PR cuốn chiếu chép
`public/agent/` vào `docs/intel/agent/`.

Lệch schema trong ticket: `actions[].text` đổi thành `actions[].do` vì `text` nằm trong `tiers.PRIVATE_FIELDS`.
"""
from __future__ import annotations

import json
import math
import re
import sqlite3
import statistics
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

from .. import config, deny
from ..score import stats, topics
from ..sources.base import VN
from ..store import iso
from . import tiers

SCHEMA_VERSION = 1
WINDOW_DAYS = 28
WIN_SHARE = 0.20
MIN_VIDEOS = 30
MIN_SUPPORT = 8
Q_FEATURE = 0.10
Q_TIMING = 0.05
MIN_GROUP = 10
MERGE_SHARE = 0.5
CHAIN_SHARE = 0.8              # n-gram nối đuôi nhau, chung >= 80% video -> ghép thành một cụm dài để đọc
MAX_PHRASE = 5
TITLE_CASE_SHARE = 0.75
CI_LEVEL = 0.90
MAX_BYTES = 3072
MAX_MD_LINES = 40
CAPS = {"topics": 5, "title_patterns": 5, "format_timing": 3, "actions": 3, "evidence": 3}
R_AGES = (72.0, 168.0, 24.0)
PROXY_MIN_AGE_H = 48.0        # r_proxy: chỉ video đã >= 48 giờ tuổi ở snapshot mới nhất
PROXY_MIN_PER_CHANNEL = 3     # kênh có < 3 video như vậy thì không có nền trung vị -> bỏ
PROXY_NOTE = "chỉ số tạm: view/ngày so trung vị kênh"
OWN_STUB = {"missing": "chờ T3 analytics"}

# ---------------- đặc trưng tiêu đề ----------------
QUESTION_WORDS = ("vì sao", "tại sao", "có nên", "là gì", "bao nhiêu", "thế nào", "ở đâu")
EMOTION_COMMON = ("sốc", "bất ngờ", "kinh hoàng", "đáng sợ", "bí mật", "sự thật", "cảnh báo", "đừng", "cấm", "nguy hiểm",
                  "ít ai biết", "không ngờ", "đổi đời", "tuyệt đối", "cực kỳ", "may mắn", "rùng mình", "chấn động")
EMOTION_NICHE = {
    "fs": ("đại cát", "phát tài", "tài lộc", "giàu sang", "đại hạn", "xui xẻo", "hưng thịnh", "phú quý"),
    "bud": ("nhân quả", "buông bỏ", "an lạc", "phúc báo", "nghiệp", "giác ngộ", "bình an"),
    "vsd": ("bi tráng", "oai hùng", "bí ẩn", "huyền thoại", "rúng động"),
    "cl": ("ngoài đời thật", "kinh hoàng", "rợn người", "ám ảnh"),
}
LISTICLE_NOUNS = "điều|cách|dấu hiệu|con giáp|tuổi|việc|loại|lý do|bí mật|câu|vật|món|cây|màu|ngày"
_LISTICLE = re.compile(rf"^\s*[1-9]\d?\s|(?<!\w)[1-9]\d?\s+(?:{LISTICLE_NOUNS})(?!\w)", re.IGNORECASE)
_YEAR = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")
_BRACKET = re.compile(r"[\[\](){}【】「」〔〕]")
_SEPARATOR = re.compile(r"\||:|—|–|\s-\s")
_SEGMENT = re.compile(r"[.!?:|—–\[\](){}【】「」,;]|\s-\s")
_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?")

FEATURES = {        # khoá -> (nhãn ngắn, câu việc nên làm)
    "len_short": ("tiêu đề ngắn ≤ 8 tiếng", "Viết tiêu đề ngắn, tối đa 8 tiếng"),
    "len_mid": ("tiêu đề 9–14 tiếng", "Giữ tiêu đề khoảng 9–14 tiếng"),
    "len_long": ("tiêu đề dài ≥ 15 tiếng", "Tiêu đề dài, từ 15 tiếng, nói đủ lời hứa"),
    "digit": ("có chữ số", "Đưa một con số cụ thể vào tiêu đề"),
    "year": ("có năm 19xx/20xx", "Nêu năm (năm sinh hoặc năm mục tiêu) trong tiêu đề"),
    "listicle": ("dạng danh sách (N điều/cách...)", "Dùng khuôn danh sách: 'N điều/cách/dấu hiệu...'"),
    "question": ("câu hỏi (?/vì sao/có nên...)", "Đặt tiêu đề thành câu hỏi người xem đang tự hỏi"),
    "exclaim": ("có dấu chấm than", "Kết tiêu đề bằng dấu chấm than nhấn lời hứa"),
    "bracket": ("có ngoặc", "Thêm cụm trong ngoặc làm nhãn phụ"),
    "separator": ("có dấu | : —", "Tách tiêu đề hai vế bằng | hoặc :"),
    "caps_word": ("có từ VIẾT HOA ≥ 3 chữ", "Viết hoa toàn bộ một từ khoá chính"),
    "title_case": ("viết hoa mọi chữ đầu", "Viết hoa chữ đầu mỗi tiếng"),
    "anchor": ("có tên riêng/mỏ neo", "Gắn tên riêng (người, nơi, nhân vật) làm mỏ neo trong tiêu đề"),
    "real_life": ("có 'ngoài đời thật'", "Dùng khung 'ngoài đời thật'"),
    "second_person": ("gọi 'bạn'", "Nói thẳng với người xem bằng 'bạn'"),
    "emotion": ("có từ cảm xúc của ngách", "Thêm một từ cảm xúc của ngách (tài lộc, bí mật, cảnh báo...)"),
    "emoji": ("có emoji/ký hiệu", "Thêm một emoji/ký hiệu đầu tiêu đề"),
}

# ---------------- cụm đề ----------------
STOPWORDS = frozenset(
    "có là không và của một những các cho được với thì mà vì sao hay này đó kia ấy trong khi người bạn mình phải thật chỉ "
    "lại gì ai nào đi ra vào thế như từ đến tại để lên ở nhé ơi rồi đã sẽ đang cũng rất quá nên còn nữa hơn nhất bị về "
    "theo nếu nhưng thôi luôn ngay hết chưa đâu làm biết xem video phần tập full hd".split())
_TOKEN = re.compile(r"[^\W_]+")
_YEAR_TOKEN = re.compile(r"^(?:19|20)\d\d$")

# ---------------- định dạng / giờ ----------------
WEEKDAYS = ("T2", "T3", "T4", "T5", "T6", "T7", "CN")
HOUR_BUCKETS = ((0, 5, "0–5h"), (6, 10, "6–10h"), (11, 13, "11–13h"), (14, 17, "14–17h"), (18, 21, "18–21h"), (22, 23, "22–23h"))
DIM_NAME = {"format": "định dạng", "duration": "độ dài", "hour_vn": "giờ đăng VN", "weekday": "thứ đăng"}


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text or "")


def _has_phrase(low: str, phrase: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", low) is not None


def _capitalized(word: str) -> bool:
    return word[:1].isupper()


def title_features(title: str, kenh: str) -> frozenset:
    """Tập đặc trưng nhị phân (khoá của FEATURES) của một tiêu đề."""
    text = _nfc(title)
    low = text.lower()
    words = _WORD.findall(text)
    alpha = [w for w in words if any(ch.isalpha() for ch in w)]
    out = set()
    count = len(words)
    out.add("len_short" if count <= 8 else "len_mid" if count <= 14 else "len_long")
    if any(ch.isdigit() for ch in text):
        out.add("digit")
    if _YEAR.search(text):
        out.add("year")
    if _LISTICLE.search(low):
        out.add("listicle")
    if "?" in text or any(_has_phrase(low, q) for q in QUESTION_WORDS):
        out.add("question")
    if "!" in text:
        out.add("exclaim")
    if _BRACKET.search(text):
        out.add("bracket")
    if _SEPARATOR.search(text):
        out.add("separator")
    if any(w.isupper() and sum(ch.isalpha() for ch in w) >= 3 for w in alpha):
        out.add("caps_word")
    title_case = bool(alpha) and sum(_capitalized(w) for w in alpha) / len(alpha) >= TITLE_CASE_SHARE
    if title_case:
        out.add("title_case")
    else:
        # Mỏ neo: >= 2 tiếng viết hoa liền nhau, không tính tiếng đầu mỗi vế (đầu câu ai cũng viết hoa).
        for segment in _SEGMENT.split(text):
            seg_words = _WORD.findall(segment)[1:]
            run = 0
            for word in seg_words:
                # chữ đầu hoa và còn chữ thường: "Ngọc Hoàng" là mỏ neo, "CẢNH BÁO" (viết hoa nhấn mạnh) thì không
                run = run + 1 if _capitalized(word) and any(ch.islower() for ch in word) else 0
                if run >= 2:
                    out.add("anchor")
                    break
            if "anchor" in out:
                break
    if _has_phrase(low, "ngoài đời thật"):
        out.add("real_life")
    if _has_phrase(low, "bạn"):
        out.add("second_person")
    if any(_has_phrase(low, word) for word in EMOTION_COMMON + EMOTION_NICHE.get(kenh, ())):
        out.add("emotion")
    if any(unicodedata.category(ch) == "So" for ch in text):
        out.add("emoji")
    return frozenset(out)


def ngrams(title: str, kenh: str) -> frozenset:
    """Cụm 2–3 tiếng (chữ thường, bỏ dấu câu; số ngắt cụm trừ năm 19xx/20xx; không mở/đóng bằng stopword)."""
    low = topics.normalize(title, kenh).lower()
    tokens = [t if (not any(ch.isdigit() for ch in t) or _YEAR_TOKEN.match(t)) else None for t in _TOKEN.findall(low)]
    out = set()
    for size in (2, 3):
        for i in range(len(tokens) - size + 1):
            gram = tokens[i:i + size]
            if any(t is None for t in gram) or gram[0] in STOPWORDS or gram[-1] in STOPWORDS:
                continue
            out.add(" ".join(gram))
    return frozenset(out)


# ---------------- dữ liệu ----------------
def _moment(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def _pick_r(entry: dict | None) -> float | None:
    if not entry:
        return None
    for age in R_AGES:
        if age in entry["r"]:
            return float(entry["r"][age])
    return None


def population(conn: sqlite3.Connection, cfg: config.IntelConfig, now: datetime, ratios: dict) -> tuple[list[dict], dict]:
    """Video đối thủ active của kênh trong cửa sổ, khớp ngách, có số đo hiệu suất. Trả (video, đếm phụ).

    Số đo: r thật khi >= 30 video có r; thiếu thì `r_proxy` (xem `proxy_ratios`) và `counts["metric"] = "r_proxy"`."""
    rows = conn.execute(
        "SELECT DISTINCT v.video_id, v.channel_id, v.title, v.published_at, v.duration_seconds, v.format FROM ext_video v JOIN competitor c "
        "ON c.channel_id = v.channel_id AND c.kenh = ? AND c.status = 'active' WHERE v.title != '' AND v.published_at >= ? "
        "AND v.published_at <= ? ORDER BY v.video_id",
        (cfg.kenh, iso(now - timedelta(days=WINDOW_DAYS)), iso(now))).fetchall()
    niche = [row for row in rows if cfg.niche_match(topics.normalize(row["title"], cfg.kenh))]
    counts = {"rows": len(rows), "niche": len(niche), "metric": "r"}

    def collect(values: dict) -> list[dict]:
        return [{"video_id": row["video_id"], "title": row["title"], "published_at": row["published_at"],
                 "duration": row["duration_seconds"], "format": row["format"], "r": values[row["video_id"]]}
                for row in niche if values.get(row["video_id"]) is not None]

    real = collect({row["video_id"]: _pick_r(ratios.get(row["video_id"])) for row in niche})
    counts["n_r"] = len(real)
    if len(real) >= MIN_VIDEOS:
        return real, counts
    proxy = collect(proxy_ratios(conn, rows, now))
    counts["n_proxy"] = len(proxy)
    if len(proxy) > len(real):
        counts["metric"] = "r_proxy"
        return proxy, counts
    return real, counts


def proxy_ratios(conn: sqlite3.Connection, rows: list, now: datetime) -> dict[str, float]:
    """r_proxy = view/ngày ở snapshot mới nhất (<= now) ÷ trung vị view/ngày của các video CÙNG kênh đối thủ, CÙNG định dạng
    (short/long, như nền của `breakout_ratios`) trong cửa sổ. Chỉ video có tuổi >= 48 giờ tại snapshot đó; nhóm (kênh, định
    dạng) có < 3 video như vậy (hoặc trung vị 0) bị bỏ. Nền tính trên mọi video
    của kênh trong cửa sổ (kể cả không khớp ngách) để trung vị kênh ổn định."""
    rate: dict[str, float] = {}
    channel_of: dict[str, str] = {}
    for row in rows:
        snap = conn.execute("SELECT captured_at, views FROM ext_video_snapshot WHERE video_id = ? AND captured_at <= ? "
                            "ORDER BY captured_at DESC LIMIT 1", (row["video_id"], iso(now))).fetchone()
        if snap is None:
            continue
        age_h = (_moment(snap["captured_at"]) - _moment(row["published_at"])).total_seconds() / 3600.0
        if age_h < PROXY_MIN_AGE_H:
            continue
        rate[row["video_id"]] = snap["views"] / (age_h / 24.0)
        channel_of[row["video_id"]] = (row["channel_id"], row["format"] if "format" in row.keys() else None)
    by_channel: dict[tuple, list[float]] = {}
    for video_id, value in rate.items():
        by_channel.setdefault(channel_of[video_id], []).append(value)
    base = {cid: statistics.median(values) for cid, values in by_channel.items() if len(values) >= PROXY_MIN_PER_CHANNEL}
    return {video_id: value / base[channel_of[video_id]] for video_id, value in sorted(rate.items())
            if base.get(channel_of[video_id], 0) > 0}


def mark_winners(videos: list[dict]) -> int:
    """Gắn `win` cho top 20% r (hoà thì video_id nhỏ trước, cho tất định). Trả số video thắng."""
    order = sorted(videos, key=lambda v: (-v["r"], v["video_id"]))
    n_win = max(1, math.ceil(len(videos) * WIN_SHARE)) if videos else 0
    for pos, video in enumerate(order):
        video["win"] = pos < n_win
    return n_win


# ---------------- kiểm định ----------------
def _r2(x: float) -> float:
    return round(x, 2)


def _q(x: float) -> float:
    return float(f"{x:.2g}")


def enrichment(videos: list[dict], key: str, n_win: int) -> list[dict]:
    """Fisher một phía + BH cho từng nhãn trong `video[key]` (tập). Chỉ nhãn có support >= 8 được kiểm."""
    n = len(videos)
    members: dict[str, list[dict]] = {}
    for video in videos:
        for label in video[key]:
            members.setdefault(label, []).append(video)
    tested = sorted(label for label, vids in members.items() if MIN_SUPPORT <= len(vids) < n)
    rows = []
    for label in tested:
        vids = members[label]
        k = sum(1 for v in vids if v["win"])
        p = stats.fisher_greater(k, len(vids), n_win, n)
        base = len(vids) / n
        lift = ((k + 1) / (n_win + 2)) / ((len(vids) + 1) / (n + 2))
        # lift = P(f|thắng)/P(f) = P(thắng|f)/P(thắng): Wilson trên P(thắng|f) = k/n_f rồi chia tỉ lệ thắng; trần n/n_f
        # (k <= n_f, mọi video có f đều thắng). Lift điểm làm mượt Laplace nên có thể lệch nhẹ khỏi khoảng ở mẫu nhỏ.
        win_rate = n_win / n
        lo, hi = stats.wilson(k, len(vids), CI_LEVEL)
        rows.append({"label": label, "k": k, "n": len(vids), "p": p, "lift": lift,
                     "ci": (lo / win_rate, min(hi / win_rate, 1.0 / base)),
                     "videos": sorted(vids, key=lambda v: (-v["r"], v["video_id"]))})
    for row, q in zip(rows, stats.bh([row["p"] for row in rows])):
        row["q"] = q
    return [row for row in rows if row["q"] < Q_FEATURE and row["lift"] > 1]


def _rank_key(row: dict) -> tuple:
    return (row["q"], row["p"], -row["lift"], -len(row["label"].split()), row["label"])


def title_patterns(videos: list[dict], n_win: int, cfg: config.IntelConfig) -> list[dict]:
    out = []
    for row in sorted(enrichment(videos, "features", n_win), key=_rank_key)[:CAPS["title_patterns"]]:
        example = next((v["video_id"] for v in row["videos"] if v["win"] and not deny.reason(v["title"], cfg)), None)
        out.append({"feature": row["label"], "lift": _r2(row["lift"]), "ci": [_r2(row["ci"][0]), _r2(row["ci"][1])],
                    "q": _q(row["q"]), "n": row["n"], "k": row["k"], "example_id": example})
    return out


def topic_clusters(videos: list[dict], n_win: int, cfg: config.IntelConfig, on_channel=None) -> tuple[list[dict], list[str]]:
    """Cụm đề: n-gram có ý nghĩa, gộp khi chung >= 50% video (so với cụm nhỏ hơn). Loại deny-list và đề kênh mình đã có
    (`on_channel(title) -> bool`, xét trên video thắng tiêu biểu). Trả (cụm, đề bị loại vì đã có trên kênh)."""
    clusters: list[dict] = []
    for row in sorted(enrichment(videos, "grams", n_win), key=_rank_key):
        ids = {v["video_id"] for v in row["videos"]}
        home = next((c for c in clusters if len(ids & c["ids"]) / min(len(ids), len(c["ids"])) >= MERGE_SHARE), None)
        if home is not None:                            # so với video của n-gram đầu cụm (không so hợp, tránh nối chuỗi)
            home["members"].append((row["label"], ids))
            continue
        clusters.append({"row": row, "ids": ids, "members": [(row["label"], ids)]})
    out, excluded = [], []
    for cluster in clusters:
        row = cluster["row"]
        phrase = _assemble(cluster["members"])
        if deny.reason(phrase, cfg):
            continue
        evidence = [v for v in row["videos"] if v["win"] and not deny.reason(v["title"], cfg)]
        if not evidence:
            continue
        if on_channel is not None and on_channel(evidence[0]["title"]):
            excluded.append(phrase)
            continue
        out.append({"phrase": phrase, "lift": _r2(row["lift"]), "ci": [_r2(row["ci"][0]), _r2(row["ci"][1])],
                    "q": _q(row["q"]), "n": row["n"], "k": row["k"],
                    "evidence": [v["video_id"] for v in evidence[:CAPS["evidence"]]]})
        if len(out) >= CAPS["topics"]:
            break
    return out, excluded


def _assemble(members: list[tuple[str, set]]) -> str:
    """Ghép n-gram nối đuôi nhau của cùng cụm (chung >= 80% video với cụm đầu) thành một cụm dài để đọc:
    "phong thủy hướng" + "thủy hướng bếp" -> "phong thủy hướng bếp". Tất định: thử theo thứ tự xếp hạng."""
    head, head_ids = members[0]
    words = head.split()
    close = [label.split() for label, ids in members[1:] if len(ids & head_ids) / max(len(ids | head_ids), 1) >= CHAIN_SHARE]
    grown = True
    while grown and len(words) < MAX_PHRASE:
        grown = False
        for gram in close:
            k = len(gram) - 1
            if words[-k:] == gram[:-1] and gram[-1] not in words:
                words.append(gram[-1])
            elif words[:k] == gram[1:] and gram[0] not in words:
                words.insert(0, gram[0])
            else:
                continue
            grown = True
            break
    return " ".join(words)


def _groups(video: dict) -> dict:
    out = {}
    if video["format"] in ("short", "long"):
        out["format"] = video["format"]
    secs = video["duration"]
    if secs:
        out["duration"] = "<1'" if secs < 60 else "1–10'" if secs < 600 else "10–30'" if secs < 1800 else "≥30'"
    born = _moment(video["published_at"]).astimezone(VN)
    out["hour_vn"] = next(label for lo, hi, label in HOUR_BUCKETS if lo <= born.hour <= hi)
    out["weekday"] = WEEKDAYS[born.weekday()]
    return out


def format_timing(videos: list[dict]) -> list[dict]:
    """Mann–Whitney trên r (chỉ dùng hạng), mỗi bên >= 10, BH q < 0,05.

    Chiều có đúng 2 nhóm (vd short/long) chỉ kiểm MỘT lần và báo theo nhóm thắng hạng, nên Short thắng Long cũng sinh việc
    nên làm như Long thắng Short. Chiều nhiều nhóm: từng nhóm so với phần còn lại. Hướng lấy theo hạng (U), không theo trung
    vị; trung vị bằng nhau thì ghi rõ "bằng nhau"."""
    tagged = [(_groups(v), v["r"]) for v in videos]
    tests = []
    for dim in ("format", "duration", "hour_vn", "weekday"):
        values = sorted({g[dim] for g, _ in tagged if dim in g})
        for value in values[:1] if len(values) == 2 else values:
            inside = [x for g, x in tagged if g.get(dim) == value]
            rest = [x for g, x in tagged if dim in g and g[dim] != value]
            if len(inside) < MIN_GROUP or len(rest) < MIN_GROUP:
                continue
            shift = stats.rank_shift(inside, rest)
            test = {"dimension": dim, "group": value, "p_raw": stats.mann_whitney(inside, rest), "n": len(inside),
                    "m_in": statistics.median(inside), "m_rest": statistics.median(rest), "n_rest": len(rest), "shift": shift,
                    "rest_label": f"của {len(rest)} video còn lại"}
            if len(values) == 2 and shift < 0:          # đảo về nhóm thắng hạng
                other = values[1]
                test.update(group=other, n=len(rest), n_rest=len(inside), m_in=test["m_rest"], m_rest=test["m_in"],
                            shift=1, rest_label=f"của {value} ({len(inside)} video)")
            elif len(values) == 2:
                test["rest_label"] = f"của {values[1]} ({len(rest)} video)"
            tests.append(test)
    for test, q in zip(tests, stats.bh([t["p_raw"] for t in tests])):
        test["q"] = q
    hits = sorted((t for t in tests if t["q"] < Q_TIMING and t["shift"]), key=lambda t: (t["q"], t["dimension"], t["group"]))
    out = []
    for t in hits[:CAPS["format_timing"]]:
        up = t["shift"] > 0
        if f"{t['m_in']:.2f}" == f"{t['m_rest']:.2f}":
            word = f"trung vị r bằng nhau ({t['m_in']:.2f}) nhưng hạng {'cao' if up else 'thấp'} hơn"
            finding = f"{DIM_NAME[t['dimension']]} {t['group']}: {word} {t['rest_label']}"
        else:
            word = "cao hơn" if t["m_in"] > t["m_rest"] else "thấp hơn"
            finding = (f"{DIM_NAME[t['dimension']]} {t['group']}: trung vị r {t['m_in']:.2f} {word} "
                       f"{t['m_rest']:.2f} {t['rest_label']}")
        out.append({"dimension": t["dimension"], "group": t["group"], "finding": finding, "p": _q(t["q"]), "n": t["n"],
                    "up": up})
    return out


# ---------------- việc nên làm (luật, không LLM) ----------------
def actions(pack: dict) -> list[dict]:
    pool: list[list[dict]] = [[], [], []]
    for i, topic in enumerate(pack["topics"]):
        pool[0].append({"do": f"Ưu tiên đề quanh “{topic['phrase']}”: nhóm thắng đối thủ có cụm này gấp {topic['lift']}× "
                              f"(n={topic['n']}, q={topic['q']}).", "because": [f"topics[{i}]"]})
    for i, pattern in enumerate(pack["title_patterns"]):
        pool[1].append({"do": f"{FEATURES[pattern['feature']][1]}: lift {pattern['lift']} "
                              f"(CI {pattern['ci'][0]}–{pattern['ci'][1]}, n={pattern['n']}).", "because": [f"title_patterns[{i}]"]})
    for i, item in enumerate(pack["format_timing"]):
        if item["up"]:
            pool[2].append({"do": f"Ưu tiên {item['finding']} (p={item['p']}, n={item['n']}).",
                            "because": [f"format_timing[{i}]"]})
    out = [lane[0] for lane in pool if lane]
    extra = [item for lane in pool for item in lane[1:]]
    return (out + extra)[:CAPS["actions"]]


# ---------------- dựng gói ----------------
def _size(pack: dict) -> int:
    return len(dump(pack).encode("utf-8"))


def dump(pack: dict) -> str:
    return json.dumps(pack, ensure_ascii=False, separators=(",", ":")) + "\n"


def fit(pack: dict, limit: int = MAX_BYTES) -> dict:
    """Cắt cho tới khi JSON <= limit byte, theo thứ tự: `excluded_on_channel` (chỉ bản riêng), bằng chứng thừa, mục cuối của
    danh sách phát hiện dài nhất, rồi `missing`. Việc nên làm dựng lại sau mỗi lần cắt (chỉ số `because` luôn đúng)."""
    pack["actions"] = actions(pack)
    while _size(pack) > limit:
        long_evidence = [t for t in pack["topics"] if len(t["evidence"]) > 1]
        lists = [key for key in ("topics", "title_patterns", "format_timing") if pack[key]]
        if pack.get("excluded_on_channel"):
            pack["excluded_on_channel"].pop()
        elif long_evidence:
            long_evidence[-1]["evidence"].pop()
        elif lists:
            key = max(lists, key=lambda name: (len(pack[name]), name))
            pack[key].pop()
        elif pack["missing"]:
            pack["missing"].pop()
        else:
            break
        pack["actions"] = actions(pack)
    return pack


def build(conn: sqlite3.Connection, cfg: config.IntelConfig, now: datetime, *, ratios: dict | None = None,
          on_channel=None, corpus_note: str | None = None) -> dict:
    """Gói của một kênh: {"public": dict, "private": dict}."""
    ratios = topics.breakout_ratios(conn, now) if ratios is None else ratios
    videos, counts = population(conn, cfg, now, ratios)
    n_win = mark_winners(videos)
    missing: list[str] = []
    pack = {"schema_version": SCHEMA_VERSION, "kenh": cfg.kenh, "as_of": iso(now), "window_days": WINDOW_DAYS,
            "metric": counts["metric"], "n_videos": len(videos), "n_winners": n_win, "topics": [], "title_patterns": [], "format_timing": [],
            "own": dict(OWN_STUB), "actions": [], "missing": missing}
    excluded: list[str] = []
    if not counts["rows"]:
        missing.append("doi_thu: chưa có video đối thủ active trong 28 ngày")
    if len(videos) < MIN_VIDEOS:
        missing.append(f"thong_ke: cần ≥ {MIN_VIDEOS} video có số đo, đang r {counts['n_r']}, r_proxy "
                       f"{counts.get('n_proxy', '—')} ({counts['niche']}/{counts['rows']} video khớp ngách)")
    else:
        for video in videos:
            video["features"] = title_features(video["title"], cfg.kenh)
            video["grams"] = ngrams(video["title"], cfg.kenh)
        pack["title_patterns"] = title_patterns(videos, n_win, cfg)
        pack["topics"], excluded = topic_clusters(videos, n_win, cfg, on_channel)
        pack["format_timing"] = format_timing(videos)
    if corpus_note:
        missing.append(corpus_note)
    missing.append("own: chờ T3 analytics")
    private = json.loads(dump(pack))                 # bản riêng dựng từ phát hiện đầy đủ, không từ bản công khai đã cắt
    private["excluded_on_channel"] = excluded[:CAPS["topics"]]
    public = fit(pack)
    tiers.assert_public(public)
    return {"public": public, "private": fit(private)}


def corpus_checker(conn: sqlite3.Connection, cfg: config.IntelConfig, now: datetime, env: dict | None):
    """(hàm 'đề đã có trên kênh mình?', ghi chú thiếu). Corpus rỗng -> (None, None); lỗi nạp -> (None, ghi chú)."""
    from ..score import novelty
    try:
        corpus = novelty.build(conn, cfg, now, env)
    except Exception as exc:  # noqa: BLE001  (thiếu hf_novelty, bảng cũ...): không chặn gói
        return None, f"corpus: không nạp được ({type(exc).__name__}), chưa loại đề trùng kênh mình"
    if not corpus.entries:
        return None, "corpus: kênh mình chưa có tiêu đề (corpus-import), chưa loại đề trùng"
    return (lambda title: novelty.assess(corpus, title).factor == 0.0), None


# ---------------- markdown ----------------
def _yt(video_id: str | None) -> str:
    return f"youtu.be/{video_id}" if video_id else "—"


def markdown(pack: dict) -> str:
    lines = [f"# Gói agent {pack['kenh'].upper()} · {pack['as_of'][:10]} ({pack['window_days']} ngày)",
             f"Đối thủ active: {pack['n_videos']} video có {pack['metric']}, {pack['n_winners']} thắng (top 20%). "
             "Chỉ điều có ý nghĩa thống kê; lift = P(f|thắng)/P(f|tất cả), ci Wilson 90%."]
    if pack["metric"] == "r_proxy":
        lines.append(f"Lưu ý — {PROXY_NOTE} (chưa đủ 30 video có r; r ở dưới là r_proxy).")
    lines += ["", "## Việc nên làm"]
    lines += [f"- {a['do']} [{', '.join(a['because'])}]" for a in pack["actions"]] or ["- chưa có gì đủ ý nghĩa"]
    lines += ["", "## Cụm đề (Fisher một phía, BH q < 0,1, n ≥ 8)"]
    lines += [f"- “{t['phrase']}” lift {t['lift']} [{t['ci'][0]}–{t['ci'][1]}] q={t['q']} n={t['n']} ({t['k']} thắng) · "
              + ", ".join(_yt(v) for v in t["evidence"]) for t in pack["topics"]] or ["- không có"]
    lines += ["", "## Mẫu tiêu đề"]
    lines += [f"- {FEATURES[p['feature']][0]}: lift {p['lift']} [{p['ci'][0]}–{p['ci'][1]}] q={p['q']} n={p['n']} "
              f"({p['k']} thắng) · ví dụ {_yt(p['example_id'])}" for p in pack["title_patterns"]] or ["- không có"]
    lines += ["", "## Định dạng / giờ đăng (Mann–Whitney, BH q < 0,05, mỗi nhóm ≥ 10)"]
    lines += [f"- {f['finding']} (p sau BH={f['p']}, n={f['n']})" for f in pack["format_timing"]] or ["- không có"]
    lines += ["", "## Kênh mình", f"- {pack['own'].get('missing', '—')}"]
    if pack["missing"]:
        lines += ["", "## Thiếu dữ liệu"] + [f"- {m}" for m in pack["missing"]]
    if len(lines) > MAX_MD_LINES:
        lines = lines[:MAX_MD_LINES - 1] + ["(đã cắt cho vừa 40 dòng; đủ ở file JSON)"]
    return "\n".join(lines) + "\n"


# ---------------- chạy + ghi ----------------
def run(conn: sqlite3.Connection, configs: dict, now: datetime, out_dir: Path, env: dict | None = None,
        ratios: dict | None = None) -> dict[str, dict]:
    """Dựng và ghi gói cho mọi kênh. Một kênh lỗi không chặn kênh khác (gói lỗi ghi `missing`, chi tiết ở tầng riêng)."""
    ratios = topics.breakout_ratios(conn, now) if ratios is None else ratios
    written = {}
    for kenh in sorted(configs):
        cfg = configs[kenh]
        try:
            on_channel, note = corpus_checker(conn, cfg, now, env)
            result = build(conn, cfg, now, ratios=ratios, on_channel=on_channel, corpus_note=note)
        except Exception as exc:  # noqa: BLE001
            stub = {"schema_version": SCHEMA_VERSION, "kenh": kenh, "as_of": iso(now), "window_days": WINDOW_DAYS,
                    "metric": "r", "n_videos": 0, "n_winners": 0, "topics": [], "title_patterns": [], "format_timing": [],
                    "own": dict(OWN_STUB), "actions": [], "missing": [f"loi: dựng gói hỏng ({type(exc).__name__})"]}
            result = {"public": stub, "private": dict(stub, error=f"{type(exc).__name__}: {exc}"[:300])}
        written[kenh] = write(result, kenh, out_dir)
    return written


def write(result: dict, kenh: str, out_dir: Path) -> dict[str, Path]:
    public_dir, private_dir = out_dir / "public" / "agent", out_dir / "private" / "agent"
    public_dir.mkdir(parents=True, exist_ok=True)
    private_dir.mkdir(parents=True, exist_ok=True)
    tiers.assert_public(result["public"])
    paths = {"json": public_dir / f"{kenh}.json", "md": public_dir / f"{kenh}.md", "private": private_dir / f"{kenh}.json"}
    paths["json"].write_text(dump(result["public"]), encoding="utf-8")
    paths["md"].write_text(markdown(result["public"]), encoding="utf-8")
    paths["private"].write_text(dump(result["private"]), encoding="utf-8")
    return paths

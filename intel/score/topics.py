"""Radar đề nóng: từ tín hiệu thô tới "đề", rồi chấm điểm (plan 3.1, 3.2).

    Điểm(đề, kênh) = 100 × Khớp × Mới × Σ_i w_i × s_i        (Σ w_i = 1, s_i ∈ [0, 1])

- Gom cụm bằng `hf_novelty.similar()` (gọi nguyên) + union-find; thêm rào thực thể: hai mục mang can chi/tuổi khác nhau
  không bao giờ chung đề ("tử vi Đinh Mùi 2027" ≠ "tử vi Kỷ Mùi 2027" ≠ "tử vi tuổi Mùi 2027").
- Mỗi cụm là một dòng `topic`; mỗi lần chấm ghi `topic_signal` có dấu thời gian và KHÔNG xoá tín hiệu cũ.
- Deny-list chặn trước khi gom cụm; mục bị chặn trả về riêng kèm lý do.
- Máy không viết tiêu đề hay góc kể: nhãn đề là nguyên văn một cụm gợi ý / tên sự kiện / tiêu đề ngoài.

Mọi hằng số x0, bậc, cửa sổ ở đây là GIẢ THUYẾT khởi điểm để chạy bóng 4 tuần (T6 hiệu chỉnh), không phải số đã kiểm chứng.
"""
from __future__ import annotations

import collections
import hashlib
import json
import math
import re
import sqlite3
import statistics
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from .. import config, deny, noise, v2
from ..sources import registry
from ..sources.base import VN
from ..store import iso
from . import novelty

WEIGHTS_VERSION = "plan-1204-v0"
AGES_H = (24.0, 72.0, 168.0)            # tuổi so sánh: 24 giờ, 72 giờ, 7 ngày
MIN_BASELINE = 5                        # cần >= 5 video nền cùng kênh, cùng định dạng mới tính r
BASELINE_SIZE = 20
MAX_BRACKET_H = 36.0                    # không nội suy qua khoảng trống snapshot rộng hơn 36 giờ
X0 = {"V": 3.0, "A": 0.5, "S": 2.0, "W": 1.0}
VIDEO_WINDOW = timedelta(days=30)
SATURATION_MIN_VIDEOS = 8
CLUSTER_TRUST = 60                      # cụm đông hơn thế (vd 981 mục "Phật giáo") là gom chuỗi: nhãn và mã đề không còn nói về video
MONTHLY_EVENT_FACTOR = 0.5              # mùng 1/rằm tháng nào cũng có: nửa điểm so với lễ mỗi năm một lần
PAST_PEAK_SLOPE = -0.35                 # log(view/giờ) giảm nhanh hơn ~nửa sau 2 ngày mới gắn nhãn "qua đỉnh"
NEWS_WINDOW = timedelta(hours=48)
TREND_WINDOW = timedelta(hours=48)
SUGGEST_WINDOW = timedelta(days=7)
WIKI_MIN_VIEWS = 20                     # demand.py MIN_FOR_YOY
WIKI_MIN_HISTORY = 7
CALENDAR_HORIZON = 60
TREND_TIERS = ((100_000, 1.0), (20_000, 0.8), (5_000, 0.6), (1_000, 0.4), (0, 0.2))
RISING_TIERS = ((5_000, 1.0), (1_000, 0.8), (300, 0.6), (100, 0.4), (0, 0.25))     # % tăng của Trends "đang tăng"
NEWS_STEPS = {1: 0.3, 2: 0.7}           # >= 3 nhóm chủ báo độc lập = 1
INDEPENDENT_KINDS = ("V", "S", "W", "T", "N", "C")     # A đi cùng V nên không tính là tín hiệu độc lập
CONFIDENCE = {1: "thấp", 2: "vừa"}

CHI = ("Tý", "Sửu", "Dần", "Mão", "Thìn", "Tỵ", "Ngọ", "Mùi", "Thân", "Dậu", "Tuất", "Hợi")
ANIMAL_TO_CHI = {"chuột": "Tý", "trâu": "Sửu", "hổ": "Dần", "cọp": "Dần", "mèo": "Mão", "rồng": "Thìn", "rắn": "Tỵ",
                 "ngựa": "Ngọ", "dê": "Mùi", "khỉ": "Thân", "gà": "Dậu", "chó": "Tuất", "lợn": "Hợi", "heo": "Hợi"}
_ANIMAL = re.compile(r"(?i)\b(tuổi|năm|cầm tinh|con giáp)(?:\s+con)?\s+(" + "|".join(ANIMAL_TO_CHI) + r")\b")
_CAN = "giáp|ất|bính|đinh|mậu|kỷ|canh|tân|nhâm|quý"
_CHI = "|".join(chi.lower() for chi in CHI)
_CANCHI = re.compile(rf"\b({_CAN})\s+({_CHI})\b")
_TUOI_CHI = re.compile(rf"\btuổi\s+({_CHI})\b")
_TIME_MARK = re.compile(r"(?i)\b(?:20\d\d|tháng\s+\d+|tháng\s+(?:giêng|chạp)|ngày\s+\d+|hôm nay|tuần này|rằm|mùng\s+\d+)\b")
_PERSONAL_KEY = re.compile(rf"(?i)\btuổi\s+(?:{_CHI})\b|\bsinh năm\b|\b(?:{_CAN})\s+(?:{_CHI})\b|\bcon giáp\b|\b(?:19|20)\d\d\b.*\btuổi\b")


# ---------------- chuẩn hoá ----------------
def chi_names(text: str) -> str:
    """FS gọi con giáp bằng tên chi: 'tuổi Lợn' -> 'tuổi Hợi', 'năm con Dê' -> 'năm Mùi' (không dịch ngược)."""
    return _ANIMAL.sub(lambda m: f"{m.group(1)} {ANIMAL_TO_CHI[m.group(2).lower()]}", text)


def normalize(text: str, kenh: str) -> str:
    text = " ".join(unicodedata.normalize("NFC", text or "").split())
    return chi_names(text) if kenh == "fs" else text


def entities(text: str) -> frozenset:
    """Thực thể can chi của một tiêu đề: cặp can chi ('đinh mùi') và 'tuổi <chi>' đứng riêng."""
    low = unicodedata.normalize("NFC", text).lower()
    pairs = {f"{can} {chi}" for can, chi in _CANCHI.findall(low)}
    lone = {chi for chi in _TUOI_CHI.findall(low)}
    return frozenset(pairs | {chi for chi in lone if not any(pair.endswith(" " + chi) for pair in pairs)})


_TARGET_YEAR = re.compile(r"(?<!\d)(20\d\d)(?!\d)")
_LUNAR_DAY = re.compile(r"\b(?:mùng|mồng)\s+(\d{1,2})\b")
_RAM = re.compile(r"\brằm\b")
FENCE_DIMS = ("chi", "year", "day", "lock")


def fence(text: str, lock: object = None) -> dict:
    """Rào thực thể của một tiêu đề. Hai mục xung đột ở bất kỳ chiều nào thì KHÔNG cùng đề:
      chi   can chi / 'tuổi <chi>'          ('tuổi tý' ≠ 'tuổi sửu' ≠ 'đinh mùi' ≠ 'kỷ mùi')
      year  năm mục tiêu 20xx                (năm sinh 19xx không tính: 'Đinh Mùi 1967 năm 2026' ≠ '… năm 2027')
      day   'mùng N' / 'rằm'                 ('Mùng 1 tháng Chạp' ≠ 'Rằm tháng Chạp')
      lock  khoá loại trừ do nơi gọi cấp     (id sự kiện lịch)"""
    low = unicodedata.normalize("NFC", text).lower()
    days = {f"mùng {int(n)}" for n in _LUNAR_DAY.findall(low)} | ({"rằm"} if _RAM.search(low) else set())
    return {"chi": entities(low), "year": frozenset(_TARGET_YEAR.findall(low)), "day": frozenset(days),
            "lock": frozenset() if lock is None else frozenset({lock})}


def fences_conflict(fa: dict, fb: dict) -> bool:
    if fa["chi"] and fb["chi"] and fa["chi"] != fb["chi"]:       # "tuổi Mùi" (cả 5 tuổi Mùi) cũng khác "Đinh Mùi" (một năm sinh)
        return True
    return any(fa[dim] and fb[dim] and not fa[dim] & fb[dim] for dim in ("year", "day", "lock"))


def _merge_fences(fa: dict, fb: dict) -> dict:
    return {dim: fa[dim] | fb[dim] for dim in FENCE_DIMS}


def same_topic(a: str, b: str, generic: frozenset, similar=None) -> bool:
    fa, fb = fence(a), fence(b)
    if fences_conflict(fa, fb):
        return False
    module = novelty.hf_novelty()
    if fa["chi"] and fa["chi"] == fb["chi"]:
        # Cùng can chi/tuổi (và không lệch năm mục tiêu). Cụm chứa chính can chi không nói lên CHỦ ĐỀ, nên:
        #  - chung thêm ít nhất một cụm NGOÀI cụm can chi, kể cả cụm khuôn như "tử vi", là cùng đề:
        #    "tử vi đinh mùi 2027" đi với "Tử Vi Tuổi Đinh Mùi 1967 Nam Mạng 2027";
        #  - còn không thì so như thường nhưng coi cụm can chi là khuôn: "tử vi tuổi đinh mùi 2027" không đi với
        #    "xem hướng nhà tuổi đinh mùi 2027" dù chung hai cụm "tuổi đinh", "đinh mùi".
        words = {word for entity in fa["chi"] for word in entity.split()} | {"tuổi"}
        ba, bb = module.bigrams(a), module.bigrams(b)
        if any(not set(bigram.split()) & words for bigram in ba & bb):
            return True
        generic = generic | {bigram for bigram in ba | bb if set(bigram.split()) & words}
    return (similar or module.similar)(a, b, generic)


def cluster(texts: list[str], generic: frozenset, exclusive: list | None = None) -> list[list[int]]:
    """Gom cụm union-find. Chỉ so những cặp có chung ít nhất một âm tiết không quá phổ biến (để khỏi so n² cặp).

    Mỗi cụm mang rào thực thể gộp của các mục trong nó (`fence`; `exclusive[i]` là khoá loại trừ riêng của mục i, vd id sự
    kiện lịch). Hai cụm có rào xung đột không bao giờ nhập nhau, kể cả qua mục trung gian không mang thực thể:
    "hướng nhà năm 2027" không bắc cầu được "hướng nhà tuổi thìn 2027" với "hướng nhà tuổi ngọ 2027"."""
    module = novelty.hf_novelty()
    parent = list(range(len(texts)))
    keys = exclusive or [None] * len(texts)
    fences = [fence(text, key) for text, key in zip(texts, keys)]

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    index: dict[str, list[int]] = collections.defaultdict(list)
    for i, text in enumerate(texts):
        for syllable in set(module.syllables(text)) - module.STOP:
            index[syllable].append(i)
    cap = max(25, len(texts) // 5)
    for syllable in sorted(index):
        members = index[syllable]
        if len(members) > cap:
            continue
        for pos, i in enumerate(members):
            for j in members[pos + 1:]:
                ri, rj = find(i), find(j)
                if ri == rj or fences_conflict(fences[ri], fences[rj]):
                    continue
                if same_topic(texts[i], texts[j], generic, module.similar):
                    low, high = min(ri, rj), max(ri, rj)
                    parent[high] = low
                    fences[low] = _merge_fences(fences[low], fences[high])
    groups: dict[int, list[int]] = collections.defaultdict(list)
    for i in range(len(texts)):
        groups[find(i)].append(i)
    return [groups[root] for root in sorted(groups)]


# ---------------- V: bứt phá theo tuổi ----------------
def squash(x: float, x0: float) -> float:
    """Ép về [0, 1): s = 1 − exp(−x / x0); x <= 0 -> 0."""
    return 0.0 if x <= 0 else 1.0 - math.exp(-x / x0)


def _moment(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def views_at_age(points: list[tuple[float, int]], age_h: float) -> float | None:
    """View tại tuổi `age_h` (giờ) từ các snapshot (tuổi giờ, view): nội suy tuyến tính trên log(view + 1) giữa hai
    snapshot kề hai bên (cách nhau <= 36 giờ), hoặc lấy snapshot lệch tuổi không quá 10%. Thiếu dữ liệu -> None."""
    pts = sorted((a, v) for a, v in points if a >= 0)
    if not pts:
        return None
    near = min(pts, key=lambda p: abs(p[0] - age_h))
    for (a0, v0), (a1, v1) in zip(pts, pts[1:]):
        if a0 <= age_h <= a1 and a1 > a0 and a1 - a0 <= MAX_BRACKET_H:
            share = (age_h - a0) / (a1 - a0)
            return math.exp(math.log(v0 + 1) + share * (math.log(v1 + 1) - math.log(v0 + 1))) - 1
    return float(near[1]) if abs(near[0] - age_h) <= 0.1 * age_h else None


def breakout_ratios(conn: sqlite3.Connection, now: datetime, window: timedelta = timedelta(days=90)) -> dict[str, dict]:
    """r = view tại tuổi a / trung vị view tại tuổi a của 20 video cùng định dạng gần nhất (đăng trước đó) của chính kênh ấy.

    Trả {video_id: {"at": {a: view}, "r": {a: r}, "best_r", "best_age", "best_views", "views"}}; video thiếu nền thì "r" rỗng."""
    since = iso(now - window)
    videos = conn.execute(
        "SELECT video_id, channel_id, title, format, published_at FROM ext_video WHERE title != '' AND published_at IS NOT NULL "
        "AND published_at >= ? AND published_at <= ? ORDER BY published_at, video_id", (since, iso(now))).fetchall()
    shots: dict[str, list] = collections.defaultdict(list)
    for row in conn.execute("SELECT s.video_id, s.captured_at, s.views FROM ext_video_snapshot s JOIN ext_video v "
                            "ON v.video_id = s.video_id WHERE v.published_at >= ? AND s.captured_at <= ?", (since, iso(now))):
        shots[row["video_id"]].append((row["captured_at"], row["views"]))
    out: dict[str, dict] = {}
    groups: dict[tuple, list] = collections.defaultdict(list)
    for video in videos:
        if noise.reason(video["title"]):           # phát trực tiếp/tổng hợp: không vào nền trung vị, không có r
            continue
        born = _moment(video["published_at"])
        points = [((_moment(at) - born).total_seconds() / 3600.0, views) for at, views in shots.get(video["video_id"], [])]
        at = {age: value for age in AGES_H if (value := views_at_age(points, age)) is not None}
        out[video["video_id"]] = {"at": at, "r": {}, "best_r": None, "best_age": None, "best_views": None,
                                  "views": max((v for _, v in points), default=None)}
        groups[(video["channel_id"], video["format"])].append(video["video_id"])
    for members in groups.values():                     # đã xếp theo ngày đăng tăng dần
        for pos, video_id in enumerate(members):
            entry = out[video_id]
            for age, value in entry["at"].items():
                base = [out[other]["at"][age] for other in members[:pos] if age in out[other]["at"]][-BASELINE_SIZE:]
                if len(base) >= MIN_BASELINE:
                    entry["r"][age] = value / max(statistics.median(base), 1.0)
            if entry["r"]:
                age = max(entry["r"], key=lambda a: entry["r"][a])
                entry["best_r"], entry["best_age"], entry["best_views"] = entry["r"][age], age, entry["at"][age]
    return out


def signal_v(video_ids: list[str], ratios: dict[str, dict], floor: int) -> tuple[float, dict | None]:
    """x = max(r) − 1 trên các video của cụm đạt sàn view tuyệt đối tại tuổi đó; s = 1 − exp(−x / 3)."""
    best = None
    for video_id in video_ids:
        entry = ratios.get(video_id)
        if not entry:
            continue
        for age, r in entry["r"].items():
            if entry["at"][age] >= floor and (best is None or r > best["r"]):
                best = {"video_id": video_id, "r": r, "age_h": age, "views": int(entry["at"][age])}
    return (squash(best["r"] - 1.0, X0["V"]), best) if best else (0.0, None)


A_WINDOW_H, A_BUCKET_H = 72.0, 6.0


def signal_a(conn: sqlite3.Connection, video_ids: list[str], now: datetime) -> tuple[float, float | None]:
    """Hệ số góc (mỗi ngày) của log(tổng view/giờ của cụm) trong 72 giờ. Âm -> s = 0.

    Tốc độ tính THEO TỪNG VIDEO giữa hai snapshot thật liền nhau, chia đúng số giờ chênh lệch; tốc độ của cụm tại giữa mỗi ô
    6 giờ là tổng tốc độ của các video có một đoạn snapshot phủ thời điểm đó. Nhờ vậy snapshot đầu tiên của một video mới
    (vài nghìn view tích luỹ) không tạo đỉnh giả, và một lượt chụp bị lỡ (đoạn 12 giờ) không làm tốc độ gấp đôi."""
    if not video_ids:
        return 0.0, None
    marks = ",".join("?" * len(video_ids))
    start = now - timedelta(hours=A_WINDOW_H)
    shots: dict[str, list] = collections.defaultdict(list)
    for row in conn.execute(f"SELECT video_id, captured_at, views FROM ext_video_snapshot WHERE video_id IN ({marks}) "
                            "AND captured_at <= ? ORDER BY video_id, captured_at", (*video_ids, iso(now))):
        shots[row["video_id"]].append(((_moment(row["captured_at"]) - start).total_seconds() / 3600.0, row["views"]))
    segments = []                                           # (giờ đầu, giờ cuối, view/giờ) tính từ đầu cửa sổ
    for series in shots.values():
        for (t0, v0), (t1, v1) in zip(series, series[1:]):
            if t1 > t0 and t1 > 0 and t1 - t0 <= MAX_BRACKET_H:
                segments.append((t0, t1, max(v1 - v0, 0) / (t1 - t0)))
    points = []
    for step in range(int(A_WINDOW_H / A_BUCKET_H)):
        mid = (step + 0.5) * A_BUCKET_H
        rate = sum(r for t0, t1, r in segments if t0 <= mid < t1)
        if rate > 0:
            points.append((mid / 24.0, math.log(rate)))
    if len(points) < 3:
        return 0.0, None
    mean_x = sum(x for x, _ in points) / len(points)
    mean_y = sum(y for _, y in points) / len(points)
    spread = sum((x - mean_x) ** 2 for x, _ in points)
    slope = sum((x - mean_x) * (y - mean_y) for x, y in points) / spread if spread else 0.0
    return squash(slope, X0["A"]), slope


def signal_c(days_left: int) -> float:
    """Sự kiện tất định: đỉnh khi còn 3–25 ngày (Short 3–10, Long 10–25); quá hạn = 0 (lịch trễ thì huỷ, không dời)."""
    if days_left < 0 or days_left > CALENDAR_HORIZON:
        return 0.0
    if days_left < 3:
        return days_left / 3.0 * 0.6
    if days_left <= 25:
        return 1.0
    return (CALENDAR_HORIZON - days_left) / (CALENDAR_HORIZON - 25.0)


def signal_t(approx_traffic: int | None) -> float:
    return next(score for floor, score in TREND_TIERS if (approx_traffic or 0) >= floor)


def signal_rising(value: int | None, formatted: str = "") -> float:
    """Truy vấn Trends đang tăng (#856): "Breakout"/tăng đột biến (Trends ghi >= 5000%) = 1; còn lại theo % tăng."""
    if value is None and formatted and "%" not in formatted:
        return 1.0                          # nhãn chữ (Breakout / Tăng đột biến) không kèm số
    return next(score for floor, score in RISING_TIERS if (value or 0) >= floor)


def rising_pick_key(observed_at: str, value: int | None, formatted: str | None, seed: str) -> tuple:
    """Chọn bản ghi trend_rising đại diện cho một truy vấn (tất định): mới nhất; hoà `observed_at` (nhiều seed trong cùng lượt)
    thì tín hiệu mạnh nhất, rồi số lớn nhất, rồi seed. Tránh seed yếu đứng sau theo chữ cái ghi đè tín hiệu mạnh."""
    return (observed_at, signal_rising(value, formatted or ""), -1 if value is None else value, seed)


def trend_strength(data: dict) -> float:
    if "rising" in data:
        return signal_rising(data.get("value"), data.get("rising") or "")
    return signal_t(data.get("approx_traffic"))


def signal_n(groups: int) -> float:
    return 0.0 if groups <= 0 else NEWS_STEPS.get(groups, 1.0)


# ---------------- mục tín hiệu ----------------
@dataclass
class Item:
    kind: str                   # V | S | W | T | N | C (A suy ra từ video của V)
    text: str
    ref_table: str
    ref_id: str
    fit: float = 1.0
    data: dict = field(default_factory=dict)


@dataclass
class Candidate:
    topic_id: str
    kenh: str
    label: str
    score: float
    fit: float
    novelty: novelty.Verdict
    components: dict
    confidence: str
    evidence: list
    format_hint: str
    flags: list
    items: int


@dataclass
class ChannelResult:
    kenh: str
    candidates: list = field(default_factory=list)      # mọi đề đã chấm, xếp điểm giảm dần
    blocked: list = field(default_factory=list)         # [{"kind", "text", "reason"}]
    dropped_fit: int = 0
    dropped_noise: int = 0                              # video phát trực tiếp / tổng hợp (noise_filter.json)
    error: str | None = None                            # chấm kênh này lỗi (chi tiết là riêng tư)


def _suggest_items(conn, cfg, now) -> list[Item]:
    """Cụm gợi ý của kênh trong 7 ngày tính tới `now` (không nhìn dữ liệu sau `now`: chấm lại mốc cũ ra cùng kết quả)."""
    since, until = iso(now - SUGGEST_WINDOW), iso(now)
    # Cụm trùng nguyên một truy vấn đã hỏi (seed hoặc cụm expand của #856) không phải đề mới.
    seeds = {" ".join(seed.lower().split()) for seed in tuple(cfg.seeds) + cfg.discovery.expand}
    first_of_seed = dict(conn.execute("SELECT seed, MIN(observed_at) FROM suggest_obs WHERE kenh = ? AND observed_at <= ? GROUP BY seed",
                                      (cfg.kenh, until)).fetchall())
    first_of_phrase = dict(conn.execute("SELECT phrase, MIN(observed_at) FROM suggest_obs WHERE kenh = ? AND observed_at <= ? "
                                        "GROUP BY phrase", (cfg.kenh, until)).fetchall())
    stats: dict[str, dict] = {}
    for row in conn.execute("SELECT phrase, seed, rank, observed_at FROM suggest_obs WHERE kenh = ? AND observed_at >= ? "
                            "AND observed_at <= ? ORDER BY observed_at, phrase, rank, seed", (cfg.kenh, since, until)):
        if row["phrase"] in seeds:
            continue
        entry = stats.setdefault(row["phrase"], {"seeds": set(), "days": set(), "latest": "", "best": None})
        entry["seeds"].add(row["seed"])
        entry["days"].add(row["observed_at"][:10])
        if row["observed_at"] > entry["latest"]:
            entry["latest"], entry["best"] = row["observed_at"], None
        if entry["best"] is None or (row["rank"], row["seed"]) < entry["best"]:
            entry["best"] = (row["rank"], row["seed"])          # hạng TỐT NHẤT ở lần quan sát mới nhất (hoà thì theo tên seed)
    items = []
    for phrase, entry in sorted(stats.items()):
        first = first_of_phrase[phrase]
        # "Mới" = chưa quá 7 ngày và xuất hiện SAU lần quét đầu của ít nhất một seed sinh ra nó (ở lần quét đầu của một seed
        # thì cụm nào cũng lạ; seed thêm về sau không được xoá nhãn mới của cụm đã thấy từ seed cũ).
        new = first >= since and any(first > first_of_seed[seed] for seed in entry["seeds"])
        rank, seed = entry["best"]
        items.append(Item("S", phrase, "suggest_obs", phrase, data={
            "rank": rank, "seed": seed, "n_seeds": len(entry["seeds"]), "days": len(entry["days"]), "new": new}))
    return items


def suggest_strength(data: dict) -> float:
    """x của một cụm gợi ý: hạng cao + mới xuất hiện + đến từ nhiều seed + tồn tại nhiều ngày."""
    rank = (11 - min(max(int(data["rank"]), 1), 10)) / 10.0
    return rank * (1.0 if data["new"] else 0.3) + 0.5 * (data["n_seeds"] - 1) + 0.25 * min(data["days"] - 1, 4)


def _wiki_items(conn, cfg, now) -> list[Item]:
    projects = sorted({s["url"].split("/top/")[1].split("/")[0] for s in registry.channel_feeds({cfg.kenh: cfg}, ("wiki_pageviews",)).values()})
    items = []
    for project in projects:
        latest = conn.execute("SELECT MAX(obs_date) FROM wiki_obs WHERE project = ? AND obs_date <= ?",
                              (project, now.date().isoformat())).fetchone()[0]
        if not latest or latest < (now - timedelta(days=3)).date().isoformat():
            continue
        start = (datetime.fromisoformat(latest) - timedelta(days=28)).date().isoformat()
        for row in conn.execute("SELECT article, views FROM wiki_obs WHERE project = ? AND obs_date = ? AND views >= ? "
                                "ORDER BY article", (project, latest, WIKI_MIN_VIEWS)).fetchall():
            if not cfg.niche_match(row["article"]):
                continue
            history = [r[0] for r in conn.execute("SELECT views FROM wiki_obs WHERE project = ? AND article = ? AND obs_date >= ? "
                                                  "AND obs_date < ?", (project, row["article"], start, latest))]
            if len(history) < WIKI_MIN_HISTORY:
                continue
            ratio = row["views"] / max(statistics.median(history), 1.0)
            if ratio > 1.0:
                items.append(Item("W", row["article"], "wiki_obs", f"{project}:{row['article']}",
                                  data={"project": project, "views": row["views"], "ratio": ratio, "date": latest}))
    return items


def collect_items(conn: sqlite3.Connection, cfg: config.IntelConfig, now: datetime) -> list[Item]:
    """Mọi mục tín hiệu thô của một kênh (chưa lọc deny/ngách). Loại tín hiệu có trọng số 0 thì không lấy."""
    weights, items = cfg.weights, []
    if weights["V"] or weights["A"]:
        for row in conn.execute(
                "SELECT DISTINCT v.video_id, v.title, v.published_at, v.format FROM ext_video v JOIN competitor c "
                "ON c.channel_id = v.channel_id AND c.kenh = ? AND c.status = 'active' WHERE v.title != '' "
                "AND v.published_at >= ? AND v.published_at <= ? ORDER BY v.video_id", (cfg.kenh, iso(now - VIDEO_WINDOW), iso(now))):
            items.append(Item("V", row["title"], "ext_video", row["video_id"], data={"format": row["format"]}))
    if weights["S"]:
        items += _suggest_items(conn, cfg, now)
    if weights["W"]:
        items += _wiki_items(conn, cfg, now)
    if weights["T"] and "google_trends_vn" in cfg.feeds:
        seen = {}
        for row in conn.execute("SELECT title, approx_traffic FROM trend_obs WHERE geo = 'VN' AND observed_at >= ? AND observed_at <= ? "
                                "ORDER BY observed_at", (iso(now - TREND_WINDOW), iso(now))):
            seen[row["title"]] = row["approx_traffic"]
        items += [Item("T", title, "trend_obs", title, data={"approx_traffic": traffic}) for title, traffic in sorted(seen.items())]
    if weights["T"]:
        # #856 v3: truy vấn Google Trends ĐANG TĂNG theo từ hạt giống của chính kênh (không phụ thuộc feed thịnh hành chung).
        latest: dict[str, dict] = {}
        best: dict[str, tuple] = {}
        for row in conn.execute("SELECT seed, query, value, formatted, observed_at FROM trend_rising WHERE kenh = ? "
                                "AND observed_at >= ? AND observed_at <= ? ORDER BY observed_at, seed, query",
                                (cfg.kenh, iso(now - TREND_WINDOW), iso(now))):
            key = rising_pick_key(row["observed_at"], row["value"], row["formatted"], row["seed"])
            if row["query"] not in best or key > best[row["query"]]:
                best[row["query"]] = key
                latest[row["query"]] = {"approx_traffic": None, "rising": row["formatted"] or "", "value": row["value"],
                                        "seed": row["seed"]}
        items += [Item("T", query, "trend_rising", f"{data['seed']}:{query}", data=data) for query, data in sorted(latest.items())]
    if weights["N"]:
        feed_ids = [fid for fid in cfg.feeds]
        marks = ",".join("?" * len(feed_ids))
        for row in conn.execute(
                f"SELECT item_id, source_id, owner_group, url, title, summary FROM news_item WHERE source_id IN ({marks}) "
                "AND COALESCE(published_at, first_seen_at) >= ? AND first_seen_at <= ? ORDER BY item_id",
                (*feed_ids, iso(now - NEWS_WINDOW), iso(now))):
            fit = 1.0 if cfg.niche_match(row["title"]) else (0.5 if cfg.niche_match(row["summary"] or "") else 0.0)
            items.append(Item("N", row["title"], "news_item", row["item_id"], fit=fit,
                              data={"owner_group": row["owner_group"], "url": row["url"], "summary": row["summary"] or ""}))
    if weights["C"]:
        today = now.astimezone(VN).date()
        for row in conn.execute("SELECT event_id, event_date, name, kind FROM calendar_event WHERE kenh = ? AND event_date >= ? "
                                "AND event_date <= ? ORDER BY event_date, event_id",
                                (cfg.kenh, today.isoformat(), (today + timedelta(days=CALENDAR_HORIZON)).isoformat())):
            days_left = (datetime.fromisoformat(row["event_date"]).date() - today).days
            year = row["event_date"][:4]
            label = row["name"] if year in row["name"] else f"{row['name']} {year}"
            items.append(Item("C", label, "calendar_event", row["event_id"],
                              data={"date": row["event_date"], "days_left": days_left, "event_kind": row["kind"]}))
    return items


def _label(items: list[Item], best_video: str | None = None) -> str:
    """Nhãn đề = nguyên văn một mục, ưu tiên cụm ngắn gọn: gợi ý tìm kiếm > sự kiện lịch > Wikipedia > Trends > video > tin.
    Cụm chỉ có video thì lấy tiêu đề của video bứt phá nhất (khớp với bằng chứng in ra)."""
    for kind in ("S", "C", "W", "T", "V", "N"):
        pool = [item for item in items if item.kind == kind]
        if pool:
            if kind == "V" and best_video:
                return next((i.text for i in pool if i.ref_id == best_video), pool[0].text)
            if kind == "S":
                return min(pool, key=lambda i: (i.data["rank"], len(i.text), i.text)).text
            if kind == "C":
                return min(pool, key=lambda i: (i.data["days_left"], i.text)).text
            return min(pool, key=lambda i: (len(i.text), i.text)).text
    return ""


def format_hint(kenh: str, label: str, items: list[Item]) -> str:
    """Định dạng gợi ý theo luật có sẵn (không phải quyết định): FS có mốc thời gian + chìa khoá cá nhân -> Short bảng."""
    if kenh == "fs" and _TIME_MARK.search(label) and _PERSONAL_KEY.search(label):
        return "Short bảng"
    days = [item.data["days_left"] for item in items if item.kind == "C"]
    if days:
        nearest = min(days)
        return "Short" if nearest < 10 else ("Short hoặc Long" if nearest == 10 else ("Long" if nearest <= 25 else "Long (còn xa)"))
    formats = collections.Counter(item.data.get("format") for item in items if item.kind == "V" and item.data.get("format"))
    if formats:
        return {"short": "Short", "long": "Long"}[formats.most_common(1)[0][0]]
    return "chưa rõ"


def wiki_url(project: str, article: str) -> str:
    """Link bài Wikipedia đã mã hoá: tên có ngoặc đơn như "Nhà Lý (Việt Nam)" không làm gãy link Markdown."""
    return f"https://{project}.org/wiki/{quote(article.replace(' ', '_'), safe='')}"


def topic_id_for(kenh: str, key: str) -> str:
    return hashlib.sha1(f"{kenh}\n{key}".encode("utf-8")).hexdigest()[:12]


def _topic_key(label: str) -> str:
    return " ".join(unicodedata.normalize("NFC", label).lower().split())


def score_channel(conn: sqlite3.Connection, cfg: config.IntelConfig, now: datetime, *, ratios: dict | None = None,
                  env: dict | None = None, persist: bool = True) -> ChannelResult:
    result = ChannelResult(cfg.kenh)
    ratios = breakout_ratios(conn, now) if ratios is None else ratios
    kept: list[Item] = []
    raw = collect_items(conn, cfg, now)
    for item in raw:
        item.text = normalize(item.text, cfg.kenh)
    stems = noise.serial_stems(item.text for item in raw if item.kind != "C")
    for item in raw:
        if item.kind == "V" and noise.reason(item.text):
            result.dropped_noise += 1
            continue
        if item.kind != "C" and noise.serial(item.text, stems):     # truyện/phim nối tiếp ("tập 668"), #897
            result.dropped_noise += 1
            continue
        why = deny.reason(item.text + (" " + item.data.get("summary", "") if item.kind == "N" else ""), cfg)
        if why:
            result.blocked.append({"kind": item.kind, "text": item.text, "reason": why})
            continue
        if item.kind not in ("C", "N"):
            item.fit = 1.0 if cfg.niche_match(item.text) else 0.0
        if item.fit <= 0:
            result.dropped_fit += 1
            continue
        kept.append(item)

    known = conn.execute("SELECT topic_id, label, first_seen_at FROM topic WHERE kenh = ? AND status = 'open' AND last_seen_at >= ? "
                         "ORDER BY first_seen_at, topic_id", (cfg.kenh, iso(now - timedelta(days=30)))).fetchall()
    texts = [item.text for item in kept]
    counts = collections.Counter(b for text in texts for b in novelty.hf_novelty().bigrams(text))
    limit = max(3, len(texts) * 0.05)
    generic = frozenset(b for b, n in counts.items() if n > limit)       # cụm khuôn của chính lô này (như luật 5% ở cluster.py của V2)
    corpus = novelty.build(conn, cfg, now, env)
    stamp, day = iso(now), now.astimezone(VN).date().isoformat()

    exclusive = [item.ref_id if item.kind == "C" else None for item in kept]
    groups = []
    for members in cluster(texts, generic, exclusive):
        items = [kept[i] for i in members]
        video_ids = [item.ref_id for item in items if item.kind == "V"]
        score_v, best = signal_v(video_ids, ratios, cfg.floors["ext_min_views"])
        label = _label(items, best["video_id"] if best else None)
        groups.append({"items": items, "video_ids": video_ids, "V": score_v, "best": best, "label": label,
                       "topic_id": topic_id_for(cfg.kenh, _topic_key(label))})
    # Nối đề hôm nay vào đề đã có (giữ topic_id để tín hiệu tích luỹ qua nhiều ngày): trùng khoá trước; còn lại thì nối
    # vào đề cũ cùng chủ đề chưa ai nhận. Sự kiện lịch chỉ nối theo khoá (hai ngày lễ khác nhau chung gần hết chữ).
    by_id = {row["topic_id"]: row for row in known}
    claimed = {group["topic_id"] for group in groups if group["topic_id"] in by_id}
    for group in groups:
        if group["topic_id"] in by_id:
            group["label"] = by_id[group["topic_id"]]["label"]
        elif not any(item.kind == "C" for item in group["items"]):
            old = next((row for row in known if row["topic_id"] not in claimed and same_topic(group["label"], row["label"], generic)), None)
            if old:
                claimed.add(old["topic_id"])
                group["topic_id"], group["label"] = old["topic_id"], old["label"]

    for group in groups:
        items, video_ids, best, label, topic_id = group["items"], group["video_ids"], group["best"], group["label"], group["topic_id"]
        comp, evidence, flags = {kind: 0.0 for kind in config.SIGNALS}, [], []
        comp["V"] = group["V"]
        if best:
            evidence.append({"kind": "V", "url": f"https://youtu.be/{best['video_id']}", "r": round(best["r"], 2),
                             "age_h": int(best["age_h"]), "views": best["views"],
                             "title": next(i.text for i in items if i.ref_id == best["video_id"])})
        comp["A"], slope = signal_a(conn, video_ids, now)
        if slope is not None and slope < PAST_PEAK_SLOPE:
            flags.append("qua đỉnh")
        phrases = [item for item in items if item.kind == "S"]
        if phrases:
            comp["S"] = squash(sum(suggest_strength(p.data) for p in phrases), X0["S"])
            top = min(phrases, key=lambda p: (p.data["rank"], p.text))
            evidence.append({"kind": "S", "phrase": top.text, "rank": top.data["rank"], "seed": top.data["seed"],
                             "new": top.data["new"], "phrases": len(phrases)})
        wikis = [item for item in items if item.kind == "W"]
        if wikis:
            top = max(wikis, key=lambda w: w.data["ratio"])
            comp["W"] = squash(top.data["ratio"] - 1.0, X0["W"])
            evidence.append({"kind": "W", "article": top.text, "project": top.data["project"], "views": top.data["views"],
                             "ratio": round(top.data["ratio"], 2),
                             "url": wiki_url(top.data["project"], top.text)})
        trends = [item for item in items if item.kind == "T"]
        if trends:
            top = max(trends, key=lambda t: (trend_strength(t.data), t.data["approx_traffic"] or 0))
            comp["T"] = trend_strength(top.data)
            entry = {"kind": "T", "title": top.text, "approx_traffic": top.data["approx_traffic"]}
            if "rising" in top.data:
                entry.update(rising=top.data["rising"], seed=top.data["seed"])
            evidence.append(entry)
        news = [item for item in items if item.kind == "N"]
        if news:
            groups = v2.independence().independent_sources([{"title": n.text, "url": n.data["url"], "owner_group": n.data["owner_group"]}
                                                            for n in news])
            comp["N"] = signal_n(groups)
            first = min(news, key=lambda n: n.ref_id)
            evidence.append({"kind": "N", "title": first.text, "url": first.data["url"], "groups": groups, "items": len(news)})
        events = [item for item in items if item.kind == "C"]
        if events:
            top = min(events, key=lambda e: e.data["days_left"])
            comp["C"] = signal_c(top.data["days_left"]) * (MONTHLY_EVENT_FACTOR if top.data["event_kind"] == "soc_vong" else 1.0)
            evidence.append({"kind": "C", "event": top.text, "date": top.data["date"], "days_left": top.data["days_left"]})

        rs = [ratios[v]["best_r"] for v in video_ids if ratios.get(v, {}).get("best_r") is not None]
        saturated = len(video_ids) >= SATURATION_MIN_VIDEOS and bool(rs) and statistics.median(rs) < 1.0
        if saturated:
            flags.append("đã đông, không ai thắng")
        verdict = novelty.assess(corpus, label, topic_id)
        if verdict.status == "nhan_khuon":
            flags.append("nhân khuôn")
        fit = max(item.fit for item in items)
        weighted = sum(cfg.weights[kind] * comp[kind] for kind in config.SIGNALS)
        score = 100.0 * fit * verdict.factor * (0.5 if saturated else 1.0) * weighted
        independent = sum(1 for kind in INDEPENDENT_KINDS if comp[kind] > 0 and cfg.weights[kind] > 0)
        confidence = "chưa có tín hiệu" if not independent else CONFIDENCE.get(independent, "cao")
        order = {"V": 0, "C": 1, "S": 2, "N": 3, "W": 4, "T": 5}
        evidence.sort(key=lambda e: (-cfg.weights[e["kind"]] * comp[e["kind"]], order[e["kind"]]))
        candidate = Candidate(topic_id, cfg.kenh, label, round(score, 2), fit, verdict, {k: round(v, 4) for k, v in comp.items()},
                              confidence, evidence[:3], format_hint(cfg.kenh, label, items), flags, len(items))
        result.candidates.append(candidate)
        if persist:
            _persist(conn, candidate, items, stamp, day)
    result.candidates.sort(key=lambda c: (-c.score, c.label))
    return result


def _persist(conn: sqlite3.Connection, cand: Candidate, items: list[Item], stamp: str, day: str) -> None:
    conn.execute(
        "INSERT INTO topic (topic_id, kenh, key, label, status, first_seen_at, last_seen_at) VALUES (?, ?, ?, ?, 'open', ?, ?) "
        "ON CONFLICT(topic_id) DO UPDATE SET last_seen_at = excluded.last_seen_at",
        (cand.topic_id, cand.kenh, _topic_key(cand.label), cand.label, stamp, stamp))
    refs = {kind: next((i for i in items if i.kind == kind), None) for kind in config.SIGNALS}
    for kind, value in cand.components.items():
        if value <= 0:
            continue
        ref = refs.get(kind) or refs.get("V")
        conn.execute("INSERT OR IGNORE INTO topic_signal (topic_id, kind, observed_at, value, ref_table, ref_id) VALUES (?, ?, ?, ?, ?, ?)",
                     (cand.topic_id, kind, stamp, value, ref.ref_table if ref else "", ref.ref_id if ref else ""))
    conn.execute(
        "INSERT INTO topic_score (topic_id, score_date, kenh, score, fit, novelty, components_json, confidence, weights_version) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(topic_id, score_date) DO UPDATE SET score = excluded.score, fit = excluded.fit, "
        "novelty = excluded.novelty, components_json = excluded.components_json, confidence = excluded.confidence, "
        "weights_version = excluded.weights_version",
        (cand.topic_id, day, cand.kenh, cand.score, cand.fit, cand.novelty.factor,
         json.dumps(cand.components, sort_keys=True), cand.confidence, WEIGHTS_VERSION))


def score_all(conn: sqlite3.Connection, configs: dict, now: datetime, *, env: dict | None = None,
              persist: bool = True) -> dict[str, ChannelResult]:
    """Chấm mọi kênh. Kênh nào lỗi thì kênh đó trả kết quả rỗng kèm lỗi, không kéo kênh khác."""
    ratios = breakout_ratios(conn, now)
    out = {}
    for kenh in sorted(configs):
        try:
            out[kenh] = score_channel(conn, configs[kenh], now, ratios=ratios, env=env, persist=persist)
        except Exception as exc:  # noqa: BLE001
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            out[kenh] = ChannelResult(kenh, error=f"{type(exc).__name__}: {exc}")
    return out


def top_breakouts(conn: sqlite3.Connection, configs: dict, now: datetime, limit: int = 10, ratios: dict | None = None) -> list[dict]:
    """Video đối thủ bứt phá nhất trong 72 giờ qua (mọi ngách), đã qua deny-list của kênh tương ứng và sàn view."""
    ratios = breakout_ratios(conn, now) if ratios is None else ratios
    rows = conn.execute(
        "SELECT v.video_id, v.title, v.published_at, c.kenh, c.name FROM ext_video v JOIN competitor c ON c.channel_id = v.channel_id "
        "AND c.status = 'active' WHERE v.title != '' AND v.published_at >= ? AND v.published_at <= ? ORDER BY v.video_id, c.kenh",
        (iso(now - timedelta(hours=72)), iso(now))).fetchall()
    out, seen = [], set()
    for row in rows:
        entry, cfg = ratios.get(row["video_id"]), configs.get(row["kenh"])
        if row["video_id"] in seen or not entry or entry["best_r"] is None or cfg is None:
            continue
        # Sàn view áp cho TỪNG tuổi rồi mới lấy r lớn nhất (đúng như signal_v): r = 5 lúc 24 giờ với 1.500 view không được
        # che mất r = 4,5 lúc 72 giờ với 4.500 view.
        _, best = signal_v([row["video_id"]], ratios, cfg.floors["ext_min_views"])
        if not best or best["r"] <= 1.0 or deny.reason(row["title"], cfg) or noise.reason(row["title"]):
            continue
        seen.add(row["video_id"])
        out.append({"video_id": row["video_id"], "kenh": row["kenh"], "channel": row["name"], "title": normalize(row["title"], row["kenh"]),
                    "r": round(best["r"], 2), "age_h": int(best["age_h"]), "views": best["views"]})
    return sorted(out, key=lambda item: (-item["r"], item["video_id"]))[:limit]

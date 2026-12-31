"""Chọn đề cho bản tin sáng bằng code, không qua mô hình (PO duyệt 31/12/2026).

Vì sao có file này: 25–31/12 bản tin nêu 61 gợi ý mà chỉ 6 đề dùng được. Đề lặp ngày này sang ngày khác, nhãn là tên kênh
đối thủ, mỗi tuổi một đề, tử vi của ngày đã qua, còn video mạnh nhất nằm dưới một nhãn sai. Các bước ở đây:

1. Đơn vị là VIDEO đối thủ (tiêu đề thật + view + r) lấy từ bằng chứng của đề và từ danh sách bứt phá; không phải nhãn cụm.
2. Bỏ cái không phải đề: ngày đã qua, tên kênh đối thủ, cụm chung chung, mẫu `intel.brief.skip` của kênh, đề Lead đã lấy/loại.
3. Gộp theo nhóm `intel.brief.lanes` của kênh (vd "một năm sinh"), kèm luật dùng nhóm đó.
4. Nhớ 7 ngày: video/cụm đã có trong báo cáo các ngày trước thì chỉ còn một dòng "vẫn còn", trừ khi view đã gấp đôi.

Hàm thuần: vào là báo cáo ngày (JSON công khai) + luật kênh, ra là `Digest`. Báo cáo là đầu vào không tin cậy: mục sai kiểu
thì bỏ mục đó, không ném lỗi.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from .. import config
from ..score import topics

MEMORY_DAYS = 7
DETAIL_MAX = 3                # đề mới viết đủ mỗi kênh
LANE_ROWS = 5                 # video mới mỗi nhóm
LANE_OLD = 2                  # video đã nêu mỗi nhóm, để thấy mức của nhóm
PHRASES_MAX = 8               # cụm tìm kiếm mới mỗi kênh
STILL_MAX = 5
R_MIN = 3.0                   # dưới 3 lần mức kênh thì chưa phải tin đáng dừng lại đọc
GROWTH = 2.0                  # đã nêu mà view gấp đôi thì coi là tin mới
R_CAP = 10.0                  # r quá lớn thường do kênh nhỏ: không cho lấn hết view tuyệt đối
REJECT_DAYS = 30              # như novelty.REJECT_DAYS

_DMY = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(20\d\d)(?!\d)")
_VN_DATE = re.compile(r"(?i)(?<!mùng )(?<!mồng )\b(\d{1,2})\s+tháng\s+(\d{1,2})\b(?!\s+âm)(?:\s+năm\s+(20\d\d)\b)?")
_VIDEO_URL = re.compile(r"https://youtu\.be/([\w-]{11})")
_VIDEO_ID = re.compile(r"[\w-]{11}")


@dataclass
class Entry:
    title: str
    video_id: str
    views: int
    r: float
    age_h: int
    channel: str = ""
    topic_id: str = ""
    phrase: str = ""                    # cụm tìm kiếm cùng đề
    own_links: tuple[str, ...] = ()
    seen_days: int = 0                  # số ngày trong 7 ngày trước đã có video này
    grew: bool = False

    @property
    def new(self) -> bool:
        return not self.seen_days or self.grew

    @property
    def code(self) -> str:
        """Mã Lead dùng để ghi quyết định: mã đề, không có thì mã video."""
        return self.topic_id or self.video_id


@dataclass
class Lane:
    ten: str
    cach_dung: str
    entries: list[Entry] = field(default_factory=list)
    phrases: int = 0


@dataclass
class Digest:
    fresh: list[Entry] = field(default_factory=list)
    lanes: list[Lane] = field(default_factory=list)
    still: list[Entry] = field(default_factory=list)
    phrases: list[str] = field(default_factory=list)
    more_fresh: int = 0
    stale: int = 0
    skipped: int = 0
    decided: int = 0


@dataclass(frozen=True)
class Memory:
    videos: dict                        # video_id -> (số ngày đã thấy, view lớn nhất đã thấy)
    phrases: frozenset


# ---------------- đọc dữ liệu ----------------
def _clean(text: object) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split()) if isinstance(text, str) else ""


def _number(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < 1e12 else None


def _entry(title: object, url_or_id: object, item: dict, **extra) -> Entry | None:
    title, raw = _clean(title), url_or_id if isinstance(url_or_id, str) else ""
    match = _VIDEO_URL.fullmatch(raw) or (_VIDEO_ID.fullmatch(raw) and re.match(r"(.*)", raw))
    views, r, age = (_number(item.get(key)) for key in ("views", "r", "age_h"))
    if not title or not match or views is None or r is None or age is None:
        return None
    return Entry(title, match.group(1), int(views), r, int(age), **extra)


def _dicts(value: object) -> list[dict]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _channel(report: object, kenh: str) -> dict:
    channels = report.get("channels") if isinstance(report, dict) else None
    data = channels.get(kenh) if isinstance(channels, dict) else None
    return data if isinstance(data, dict) else {}


def _candidates(report: object, kenh: str) -> list[dict]:
    return _dicts(_channel(report, kenh).get("candidates"))


def _breakouts(report: object, kenh: str) -> list[dict]:
    return [b for b in _dicts(report.get("breakouts") if isinstance(report, dict) else None) if b.get("kenh") == kenh]


def load_history(day: date, roots: list[Path]) -> list[dict]:
    """Báo cáo của `MEMORY_DAYS` ngày trước, mỗi ngày lấy ở thư mục `daily` đầu tiên có file. Thiếu/hỏng thì bỏ ngày đó."""
    out = []
    for back in range(1, MEMORY_DAYS + 1):
        past = day - timedelta(days=back)
        for root in roots:
            path = root / f"{past:%Y}" / f"{past:%m}" / f"{past.isoformat()}.json"
            try:
                report = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(report, dict):
                out.append(report)
                break
    return out


def remember(history: list[dict], kenh: str) -> Memory:
    videos: dict[str, tuple[int, int]] = {}
    phrases: set[str] = set()
    for report in history:
        today: dict[str, int] = {}
        for cand in _candidates(report, kenh):
            for item in _dicts(cand.get("evidence")):
                if item.get("kind") == "S":
                    phrases.add(_clean(item.get("phrase")).lower())
                entry = _entry(item.get("title"), item.get("url"), item) if item.get("kind") == "V" else None
                if entry:
                    today[entry.video_id] = max(entry.views, today.get(entry.video_id, 0))
        for item in _breakouts(report, kenh):
            entry = _entry(item.get("title"), item.get("video_id"), item)
            if entry:
                today[entry.video_id] = max(entry.views, today.get(entry.video_id, 0))
        phrases |= {_clean(i.get("phrase")).lower() for i in _dicts(_channel(report, kenh).get("rising"))}
        for video_id, views in today.items():
            days, most = videos.get(video_id, (0, 0))
            videos[video_id] = (days + 1, max(most, views))
    return Memory(videos, frozenset(phrases - {""}))


def load_decisions(path: Path, kenh: str, day: date) -> frozenset:
    """Mã đề/mã video Lead đã lấy (mãi mãi) hoặc đã loại (30 ngày) trong `docs/intel/decisions.jsonl`."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return frozenset()
    out = set()
    for line in lines:
        try:
            row = json.loads(line)
            age = (day - date.fromisoformat(row["ngay"])).days
            if row["kenh"] == kenh and (row["quyet"] == "lay" or (row["quyet"] == "loai" and age <= REJECT_DAYS)):
                out.add(str(row["topic_id"]))
        except (ValueError, KeyError, TypeError):
            continue
    return frozenset(out)


# ---------------- luật bỏ ----------------
def past_date(text: str, day: date) -> bool:
    """Chữ nhắc một ngày dương lịch cụ thể và ngày MUỘN NHẤT trong đó đã qua ("từ 28 tháng 12 đến 3 tháng 1" còn hạn tới
    3/1). Không ghi năm thì lấy năm gần `day` nhất. "mùng N tháng M" là âm lịch nên không xét."""
    found = [(int(d), int(m), int(y)) for d, m, y in _DMY.findall(text)]
    found += [(int(d), int(m), int(y or 0)) for d, m, y in _VN_DATE.findall(text)]
    dates = []
    for d, m, y in found:
        for year in ([y] if y else [day.year - 1, day.year, day.year + 1]):
            try:
                dates.append((date(year, m, d), bool(y)))
            except ValueError:
                continue
    if not dates:
        return False
    fixed = [value for value, exact in dates if exact]
    near = [value for value, exact in dates if not exact and abs((value - day).days) <= 183]
    return bool(fixed or near) and max(fixed + near) < day


def _names_rival(phrase: str, cfg: config.IntelConfig) -> bool:
    low = f" {phrase.lower()} "
    return any(f" {_clean(item['name']).lower()} " in low for item in cfg.competitors.fixed if len(item["name"]) >= 5)


def _vague(phrase: str, cfg: config.IntelConfig) -> bool:
    """Cụm chỉ hơn từ hạt giống của kênh chưa tới hai tiếng ("lịch sử việt nam", "lịch sử nhà nguyễn ánh"): không phải đề."""
    words = phrase.lower().split()
    return any(set(seed.split()) <= set(words) and len([w for w in words if w not in seed.split()]) < 2 for seed in cfg.seeds) \
        or len(words) < 3


def _skip(text: str, cfg: config.IntelConfig) -> bool:
    return any(pattern.search(text) for pattern in cfg.brief.skip)


# ---------------- dựng ----------------
def _collect(report: dict, kenh: str) -> list[Entry]:
    """Mọi video trong bằng chứng đề nóng và danh sách bứt phá, không trùng video. Video không cùng can chi với nhãn đề
    (gom cụm nhầm) thì vẫn lấy, nhưng không gắn cụm tìm kiếm và mã đề của nhãn đó."""
    out: dict[str, Entry] = {}
    for cand in _candidates(report, kenh):
        items = _dicts(cand.get("evidence"))
        phrase = next((_clean(i.get("phrase")) for i in items if i.get("kind") == "S"), "")
        label = _clean(cand.get("label"))
        links = tuple(link for link in cand.get("own_links") or [] if isinstance(link, str)) if isinstance(cand.get("own_links"), list) else ()
        for item in items:
            entry = _entry(item.get("title"), item.get("url"), item) if item.get("kind") == "V" else None
            if not entry or entry.video_id in out:
                continue
            named = topics.entities(topics.normalize(label, kenh))
            same = topics.normalize(entry.title, kenh) == label or not named or named & topics.entities(entry.title)
            crowd = _number(cand.get("items")) or 0
            if same and crowd <= topics.CLUSTER_TRUST:
                entry.topic_id, entry.phrase, entry.own_links = _clean(cand.get("topic_id")), phrase, links
            out[entry.video_id] = entry
    for item in _breakouts(report, kenh):
        entry = _entry(item.get("title"), item.get("video_id"), item, channel=_clean(item.get("channel")))
        if entry and entry.video_id in out:
            out[entry.video_id].channel = entry.channel
        elif entry:
            out[entry.video_id] = entry
    return list(out.values())


def _search_phrases(report: dict, kenh: str) -> list[str]:
    data = _channel(report, kenh)
    raw = [_clean(i.get("phrase")) for i in _dicts(data.get("rising"))]
    raw += [_clean(i.get("phrase")) for c in _candidates(report, kenh) for i in _dicts(c.get("evidence")) if i.get("kind") == "S"]
    seen: dict[str, str] = {}
    for phrase in raw:
        if phrase:
            seen.setdefault(phrase.lower(), phrase)
    return list(seen.values())


def digest(report: dict, cfg: config.IntelConfig, day: date, history: list[dict], decided: frozenset = frozenset()) -> Digest:
    out, memory = Digest(), remember(history, cfg.kenh)
    lanes = [Lane(lane.ten, lane.cach_dung) for lane in cfg.brief.lanes]
    rest: list[Entry] = []
    titles: set[str] = set()
    entries = sorted(_collect(report, cfg.kenh), key=lambda e: (-e.views * min(e.r, R_CAP), e.video_id))
    for entry in entries:
        if {entry.topic_id, entry.video_id} & decided:
            out.decided += 1
        elif past_date(entry.title, day):
            out.stale += 1
        elif _skip(entry.title, cfg) or entry.title.lower() in titles:
            out.skipped += 1
        else:
            titles.add(entry.title.lower())
            entry.seen_days, most = memory.videos.get(entry.video_id, (0, 0))
            entry.grew = bool(entry.seen_days) and entry.views >= GROWTH * max(most, 1)
            home = next((lane for lane, rule in zip(lanes, cfg.brief.lanes) if rule.mau.search(entry.title)), None)
            (home.entries if home else rest).append(entry)
    for phrase in _search_phrases(report, cfg.kenh):
        home = next((lane for lane, rule in zip(lanes, cfg.brief.lanes) if rule.mau.search(phrase)), None)
        if past_date(phrase, day):
            out.stale += 1
        elif _skip(phrase, cfg) or _names_rival(phrase, cfg) or _vague(phrase, cfg):
            out.skipped += 1
        elif home:
            home.phrases += 1
        elif phrase.lower() not in memory.phrases:
            out.phrases.append(phrase)
    fresh = [entry for entry in rest if entry.new]
    out.fresh = [entry for entry in fresh if entry.r >= R_MIN][:DETAIL_MAX]
    out.more_fresh = len(fresh) - len(out.fresh)
    out.still = [entry for entry in rest if not entry.new and entry.r >= R_MIN][:STILL_MAX]
    out.phrases = out.phrases[:PHRASES_MAX]
    for lane in lanes:
        lane.entries = [e for e in lane.entries if e.new][:LANE_ROWS] + [e for e in lane.entries if not e.new][:LANE_OLD]
    out.lanes = [lane for lane in lanes if lane.entries]
    return out

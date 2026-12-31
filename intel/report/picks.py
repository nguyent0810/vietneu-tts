"""Chọn đề cho bản tin sáng bằng code, không qua mô hình (PO duyệt 31/12/2026).

Vì sao có file này: 25–31/12 bản tin nêu 61 gợi ý mà chỉ 6 đề dùng được. Đề lặp ngày này sang ngày khác, nhãn là tên kênh
đối thủ, mỗi tuổi một đề, tử vi của ngày đã qua, còn video mạnh nhất nằm dưới một nhãn sai. Các bước ở đây:

1. Đơn vị là VIDEO đối thủ (tiêu đề thật + view + r) lấy từ bằng chứng của đề và từ danh sách bứt phá; không phải nhãn cụm.
2. Bỏ cái không phải đề: ngày đã qua, tên kênh đối thủ, cụm chung chung, mẫu `intel.brief.skip` của kênh, đề Lead đã lấy/loại.
3. Gộp theo nhóm `intel.brief.lanes` của kênh (vd "một năm sinh"), kèm luật dùng nhóm đó.
4. Nhớ 7 ngày: video/cụm đã IN trong bản tin các ngày trước thì chỉ còn một dòng "vẫn còn", trừ khi view đã gấp đôi. Báo cáo
   ngày còn được ghi đè tới tối, nên có mặt trong báo cáo chưa phải là đã tới tay Lead (PR #1110).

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
PHRASE_CHARS = 50             # bản tin cắt cụm dài ở 60 ký tự: so đoạn đầu
R_MIN = 3.0                   # dưới 3 lần mức kênh thì chưa phải tin đáng dừng lại đọc
GROWTH = 2.0                  # đã nêu mà view gấp đôi thì coi là tin mới
R_CAP = 10.0                  # r quá lớn thường do kênh nhỏ: không cho lấn hết view tuyệt đối

_DMY = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(20\d\d)(?!\d)")
_VN_DATE = re.compile(r"(?i)(?<!mùng )(?<!mồng )\b(\d{1,2})\s+tháng\s+(\d{1,2})\b(?!\s+âm)(?:\s+năm\s+(20\d\d)\b)?")
# Đề theo lịch âm: "ngày 23 tháng 12" cúng ông Táo không phải 23/12 dương
_LUNAR = re.compile(r"(?i)\bông (?:táo|công)\b|\btáo quân\b|\bgiao thừa\b|\btất niên\b|\brằm\b|\b(?:âm|nông) lịch\b|\bchạp\b")
_VIDEO_URL = re.compile(r"https://youtu\.be/([\w-]{11})")
_VIDEO_LINK = re.compile(r"https://(?:youtu\.be/|(?:www\.|m\.)?youtube\.com/(?:shorts/|watch\?v=))([\w-]{11})(?![\w-])")
_VIDEO_ID = re.compile(r"[\w-]{11}")


@dataclass
class Entry:
    title: str
    video_id: str
    views: int
    r: float
    age_h: int
    channel: str = ""
    phrase: str = ""                    # cụm tìm kiếm cùng đề
    own_links: tuple[str, ...] = ()
    seen_days: int = 0                  # số ngày trong 7 ngày trước video đủ mạnh, tính từ lần đầu được in trong bản tin
    grew: bool = False

    @property
    def new(self) -> bool:
        return not self.seen_days or self.grew


@dataclass
class Lane:
    ten: str
    cach_dung: str
    entries: list[Entry] = field(default_factory=list)
    more: int = 0                       # video mới bị cắt vì quá chỗ; bản tin sau in tiếp


@dataclass
class Digest:
    fresh: list[Entry] = field(default_factory=list)
    lanes: list[Lane] = field(default_factory=list)
    still: list[Entry] = field(default_factory=list)
    phrases: list[str] = field(default_factory=list)
    more_fresh: int = 0
    weak: int = 0                       # video chưa gấp R_MIN lần mức kênh họ
    stale: int = 0
    skipped: int = 0
    decided: int = 0


@dataclass(frozen=True)
class Memory:
    videos: dict                        # video_id -> (số ngày đủ mạnh kể từ lần đầu được in, view ở lần nêu là "mới" gần nhất)
    phrases: frozenset
    topics: dict                        # video_id -> các mã đề từng dẫn video này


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


def load_shown(day: date, roots: list[Path]) -> dict[str, str]:
    """Bản tin đã gửi của `MEMORY_DAYS` ngày trước: ngày ISO -> nguyên văn. Mỗi ngày lấy ở thư mục `brief` đầu tiên có file."""
    out = {}
    for back in range(1, MEMORY_DAYS + 1):
        name = (day - timedelta(days=back)).isoformat()
        for root in roots:
            try:
                out[name] = (root / f"{name}.md").read_text(encoding="utf-8")
                break
            except (OSError, ValueError):
                continue
    return out


def _videos(report: object, kenh: str) -> list[Entry]:
    """Mọi video của kênh trong một báo cáo (bằng chứng đề nóng rồi tới danh sách bứt phá), mỗi video một lần."""
    out: dict[str, Entry] = {}
    pairs = [(item, item.get("url")) for cand in _candidates(report, kenh) for item in _dicts(cand.get("evidence")) if item.get("kind") == "V"]
    for item, ref in pairs + [(item, item.get("video_id")) for item in _breakouts(report, kenh)]:
        entry = _entry(item.get("title"), ref, item)
        if entry and (entry.video_id not in out or entry.views > out[entry.video_id].views):
            out[entry.video_id] = entry
    return list(out.values())


def _topics_of(report: object, kenh: str, into: dict[str, set]) -> None:
    """Đề Lead đã quyết rời khỏi `candidates` ở báo cáo sau, còn video của nó vẫn nằm trong `breakouts`: nhớ video thuộc đề nào."""
    data = _channel(report, kenh)
    for cand in _dicts(data.get("candidates")) + _dicts(data.get("already_on_channel")):
        for item in _dicts(cand.get("evidence")):
            match = _VIDEO_URL.fullmatch(item["url"]) if isinstance(item.get("url"), str) else None
            if match and isinstance(cand.get("topic_id"), str):
                into.setdefault(match.group(1), set()).add(cand["topic_id"])


def remember(history: list[dict], kenh: str, shown: dict[str, str] | None = None) -> Memory:
    """`history` xếp từ hôm qua lùi về trước. `shown` = bản tin đã gửi (`load_shown`): video/cụm chỉ tính là đã nêu khi có
    trong bản tin; ngày nào không còn bản tin thì coi cả báo cáo ngày đó là đã nêu. Chỉ tính ngày video đủ mạnh để nêu: hôm
    trước r 2,9 (không in), hôm nay 3,1 thì vẫn là đề mới. Mốc view đặt lại mỗi lần tăng gấp đôi, nên 10k -> 21k -> 45k là
    hai lần báo tăng."""
    videos: dict[str, tuple[int, int]] = {}
    phrases: set[str] = set()
    known: dict[str, set] = {}
    for report in reversed(history):
        text = (shown or {}).get(str(report.get("date"))) if isinstance(report, dict) else None
        printed = None if text is None else set(_VIDEO_LINK.findall(text))
        for entry in _videos(report, kenh):
            if entry.r >= R_MIN and (printed is None or entry.video_id in printed or entry.video_id in videos):
                days, mark = videos.get(entry.video_id, (0, entry.views))
                videos[entry.video_id] = (days + 1, entry.views if entry.views >= GROWTH * max(mark, 1) else mark)
        _topics_of(report, kenh, known)
        plain = None if text is None else text.replace("\\", "").lower()
        phrases |= {low for low in map(str.lower, _search_phrases(report, kenh)) if plain is None or low[:PHRASE_CHARS] in plain}
    return Memory(videos, frozenset(phrases), known)


# ---------------- luật bỏ ----------------
def past_date(text: str, day: date) -> bool:
    """Chữ nhắc một ngày dương lịch cụ thể và ngày MUỘN NHẤT trong đó đã qua ("từ 28 tháng 12 đến 3 tháng 1" còn hạn tới
    3/1). Không ghi năm thì lấy năm gần `day` nhất. "mùng N tháng M" là âm lịch nên không xét;
    chữ nói về lễ theo lịch âm (ông Táo, giao thừa, rằm…) thì mọi "N tháng M" cũng vậy."""
    found = [(int(d), int(m), int(y)) for d, m, y in _DMY.findall(text)]
    if not _LUNAR.search(text):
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


def _skip(text: str, patterns: tuple[re.Pattern, ...]) -> bool:
    return any(pattern.search(text) for pattern in patterns)


# ---------------- dựng ----------------
def _collect(report: object, kenh: str) -> list[Entry]:
    """Video của hôm nay, kèm cụm người xem gõ và bài nhà của đề dẫn nó, nhưng chỉ khi tiêu đề đúng là nói về đề đó: cụm gom
    nhầm ("Vía A Di Đà" dẫn một chuyện nhân quả) thì video đứng một mình."""
    out = {entry.video_id: entry for entry in _videos(report, kenh)}
    for cand in _candidates(report, kenh):
        items, label = _dicts(cand.get("evidence")), _clean(cand.get("label"))
        links = cand.get("own_links") if isinstance(cand.get("own_links"), list) else []
        for item in items:
            match = _VIDEO_URL.fullmatch(item["url"]) if isinstance(item.get("url"), str) else None
            entry = out.get(match.group(1)) if match else None
            if entry and not entry.phrase and label and topics.same_topic(
                    topics.normalize(entry.title, kenh), topics.normalize(label, kenh), frozenset()):
                entry.phrase = next((_clean(i.get("phrase")) for i in items if i.get("kind") == "S"), "")
                entry.own_links = tuple(link for link in links if isinstance(link, str) and _VIDEO_URL.fullmatch(link))
    for item in _breakouts(report, kenh):
        if isinstance(item.get("video_id"), str) and item["video_id"] in out:
            out[item["video_id"]].channel = _clean(item.get("channel"))
    return list(out.values())


def _search_phrases(report: object, kenh: str) -> list[str]:
    data = _channel(report, kenh)
    raw = [_clean(i.get("phrase")) for i in _dicts(data.get("rising"))]
    raw += [_clean(i.get("phrase")) for c in _candidates(report, kenh) for i in _dicts(c.get("evidence")) if i.get("kind") == "S"]
    seen: dict[str, str] = {}
    for phrase in raw:
        if phrase:
            seen.setdefault(phrase.lower(), phrase)
    return list(seen.values())


def digest(report: object, cfg: config.IntelConfig, day: date, history: list[dict], decided: frozenset = frozenset(),
           shown: dict[str, str] | None = None) -> Digest:
    out, memory = Digest(), remember(history, cfg.kenh, shown)
    _topics_of(report, cfg.kenh, memory.topics)
    lanes = [Lane(lane.ten, lane.cach_dung) for lane in cfg.brief.lanes]
    rest: list[Entry] = []
    titles: set[str] = set()
    entries = sorted(_collect(report, cfg.kenh), key=lambda e: (-e.views * min(e.r, R_CAP), e.video_id))
    for entry in entries:
        if ({entry.video_id} | memory.topics.get(entry.video_id, set())) & decided:
            out.decided += 1
        elif past_date(entry.title, day):
            out.stale += 1
        elif _skip(entry.title, cfg.brief.skip) or entry.title.lower() in titles:
            out.skipped += 1
        else:
            titles.add(entry.title.lower())
            entry.seen_days, mark = memory.videos.get(entry.video_id, (0, 0))
            entry.grew = bool(entry.seen_days) and entry.views >= GROWTH * max(mark, 1)
            home = next((lane for lane, rule in zip(lanes, cfg.brief.lanes) if rule.mau.search(entry.title)), None)
            if entry.r >= R_MIN:
                (home.entries if home else rest).append(entry)
            else:
                out.weak += 1
    for phrase in _search_phrases(report, cfg.kenh):
        if past_date(phrase, day):
            out.stale += 1
        elif _skip(phrase, cfg.brief.skip + cfg.brief.skip_phrases) or _names_rival(phrase, cfg) or _vague(phrase, cfg):
            out.skipped += 1
        elif phrase.lower() not in memory.phrases and not any(rule.mau.search(phrase) for rule in cfg.brief.lanes):
            out.phrases.append(phrase)          # cụm thuộc nhóm ("tử vi tuổi … 2027") đã có dòng nhóm nói thay
    fresh = [entry for entry in rest if entry.new]
    out.fresh, out.more_fresh = fresh[:DETAIL_MAX], max(0, len(fresh) - DETAIL_MAX)
    out.still = [entry for entry in rest if not entry.new][:STILL_MAX]
    out.phrases = out.phrases[:PHRASES_MAX]
    for lane in lanes:
        lane.more = max(0, sum(e.new for e in lane.entries) - LANE_ROWS)
        lane.entries = [e for e in lane.entries if e.new][:LANE_ROWS] + [e for e in lane.entries if not e.new][:LANE_OLD]
    out.lanes = [lane for lane in lanes if lane.entries]
    return out

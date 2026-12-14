"""SEO + số tương tác, chỉ từ info JSON của yt-dlp (không gọi mạng)."""
from __future__ import annotations

import re
import time
import unicodedata
from functools import lru_cache
from pathlib import Path

from .common import Metrics, ratio, vn_datetime

TRIGGERS_FILE = Path(__file__).with_name("data") / "triggers_vi.txt"
_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)
_HASHTAG = re.compile(r"(?<![\w#])#([^\W_][\w]*)", re.UNICODE)


def nfc(s: str | None) -> str:
    return unicodedata.normalize("NFC", s or "")


@lru_cache(maxsize=4)
def load_triggers(path: str = str(TRIGGERS_FILE)) -> tuple[str, ...]:
    out = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        ln = nfc(ln.strip()).casefold()
        if ln and not ln.startswith("#"):
            out.append(ln)
    return tuple(dict.fromkeys(out))


def words(text: str) -> list[str]:
    return _WORD.findall(nfc(text))


def caps_share(text: str) -> float | None:
    """Tỉ lệ chữ VIẾT HOA TOÀN BỘ trong các chữ có >= 2 chữ cái (bỏ số, bỏ chữ 1 ký tự)."""
    ws = [w for w in words(text) if sum(ch.isalpha() for ch in w) >= 2]
    if not ws:
        return None
    return sum(1 for w in ws if w.isupper()) / len(ws)


def trigger_hits(text: str, triggers=None) -> list[str]:
    t = nfc(text).casefold()
    hits = []
    for trg in triggers if triggers is not None else load_triggers():
        if re.search(rf"(?<!\w){re.escape(trg)}(?!\w)", t):
            hits.append(trg)
    return hits


def hashtags(text: str) -> list[str]:
    return _HASHTAG.findall(nfc(text))


def analyze(info: dict, now_ts: float | None = None) -> dict:
    m = Metrics("seo")
    title = nfc(info.get("title"))
    desc = nfc(info.get("description"))
    M_T = "tiêu đề từ info JSON"
    if title:
        ws = words(title)
        m.set("title_chars", len(title), M_T)
        m.set("title_words", len(ws), M_T + "; chữ = chuỗi chữ/số liền")
        m.set("title_caps_share", caps_share(title), "chữ viết hoa toàn bộ / chữ có >= 2 chữ cái",
              "không có chữ đủ dài")
        m.set("title_has_number", bool(re.search(r"\d", title)), "có chữ số 0-9")
        m.set("title_has_brackets_or_pipe", bool(re.search(r"[\[\]()【】|｜]", title)), "có [ ] ( ) 【】 hoặc |")
        m.set("title_has_question", "?" in title, "có dấu ?")
        hits = trigger_hits(title)
        m.set("title_trigger_words", hits, "khớp danh sách data/triggers_vi.txt theo ranh giới chữ")
        m.set("title_trigger_count", len(hits), "số cụm khớp")
        m.set("title_hashtags", len(hashtags(title)), "#chữ trong tiêu đề")
    else:
        m.null_many(["title_chars", "title_words", "title_caps_share", "title_has_number", "title_has_brackets_or_pipe",
                     "title_has_question", "title_trigger_words", "title_trigger_count", "title_hashtags"],
                    "info JSON không có tiêu đề")
    if info.get("description") is None:
        m.null_many(["desc_chars", "desc_first150_present", "desc_head_title_overlap", "hashtag_count"],
                    "info JSON không có mô tả")
    else:
        head = desc[:150]
        m.set("desc_chars", len(desc), "độ dài mô tả")
        m.set("desc_first150_present", len(re.sub(r"\s+", "", head)) >= 20,
              "150 ký tự đầu có >= 20 ký tự không trắng (phần hiện trên kết quả tìm kiếm)")
        tw = {w.casefold() for w in words(title) if len(w) >= 2}
        hw = {w.casefold() for w in words(head)}
        m.set("desc_head_title_overlap", (len(tw & hw) / len(tw)) if tw else None,
              "tỉ lệ chữ của tiêu đề có trong 150 ký tự đầu mô tả", "tiêu đề rỗng")
        m.set("hashtag_count", len(set(h.casefold() for h in hashtags(title + "\n" + desc))),
              "#chữ khác nhau trong tiêu đề + mô tả")
    tags = info.get("tags")
    m.set("tag_count", len(tags) if isinstance(tags, list) else None, "len(info.tags)", "info không có tags")
    ch = info.get("chapters")
    if isinstance(ch, list):
        m.set("chapters_count", len(ch), "len(info.chapters)")
    elif any(k in info for k in ("id", "title", "chapters")):   # có info JSON thật của yt-dlp: thiếu chapters = 0
        m.set("chapters_count", 0, "len(info.chapters); info JSON không có chapters = 0")
    else:
        m.null("chapters_count", "không có info JSON")
    ts = info.get("timestamp") or info.get("release_timestamp")
    dt = vn_datetime(ts)
    m.set("upload_hour_vn", dt.hour if dt else None, "giờ đăng theo giờ VN (UTC+7) từ info.timestamp",
          "info chỉ có ngày (upload_date), không có mốc giờ")
    m.set("upload_weekday_vn", dt.isoweekday() if dt else None, "thứ trong tuần (1=Thứ Hai) giờ VN",
          "không có mốc giờ")
    now_ts = now_ts if now_ts is not None else time.time()
    age_h = (now_ts - dt.timestamp()) / 3600 if dt else None
    m.set("age_h_at_analysis", age_h, "giờ từ lúc đăng tới lúc phân tích", "không có mốc giờ")
    dur = info.get("duration")
    m.set("duration_s", float(dur) if isinstance(dur, (int, float)) else None, "info.duration", "không có độ dài")
    views, likes, comments = info.get("view_count"), info.get("like_count"), info.get("comment_count")
    subs = info.get("channel_follower_count")
    m.set("views", views, "info.view_count", "YouTube không trả view")
    m.set("likes", likes, "info.like_count", "kênh ẩn like hoặc YouTube không trả")
    m.set("comments", comments, "info.comment_count", "tắt bình luận hoặc YouTube không trả")
    m.set("like_rate", ratio(likes, views), "likes / views", "thiếu likes hoặc views")
    m.set("comment_rate", ratio(comments, views), "comments / views", "thiếu comments hoặc views")
    m.set("channel_followers", subs, "info.channel_follower_count (đã làm tròn bởi YouTube)", "kênh ẩn số sub")
    m.set("views_per_sub", ratio(views, subs), "views / channel_followers", "thiếu views hoặc số sub")
    m.set("views_per_hour", ratio(views, age_h) if age_h and age_h > 0 else None, "views / age_h_at_analysis",
          "không có tuổi video")
    return m.to_dict()

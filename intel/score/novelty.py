"""Chống trùng đề đã làm, cho cả 6 kênh (plan 3.2 bảng "Mới").

So tiêu đề bằng `hf_novelty.similar()` (gọi nguyên, không viết lại). Khác `hf_novelty.corpus()` ở nguồn: corpus lấy từ DB
intel (mọi video của kênh, kể cả chưa công khai) + manifest plan chưa đăng do Mac đẩy lên + đề Lead đã lấy/đã loại.

Riêng tư: tiêu đề video chưa công khai và tiêu đề plan KHÔNG bao giờ rời hàm này; kết quả chỉ mang link của video công khai.
"""
from __future__ import annotations

import collections
import json
import math
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from .. import config
from ..store import iso

GENERIC_TOP = 80                # như hf_novelty.GENERIC_TOP (cho corpus ~3.300 tiêu đề)
GENERIC_PER_TITLES = 40         # corpus nhỏ: 1 cụm khuôn cho mỗi 40 tiêu đề
SMALL_CORPUS_SHARE = 0.2
REJECT_DAYS = 30
FACTOR = {"moi": 1.0, "nhan_khuon": 0.6, "da_co": 0.0, "da_lay": 0.0, "da_loai": 0.0}


def hf_novelty():
    if str(config.REPO) not in sys.path:
        sys.path.insert(0, str(config.REPO))
    import hf_novelty as module
    return module


@dataclass(frozen=True)
class Entry:
    kind: str                   # 'video' | 'plan' | 'lay'
    title: str
    video_id: str | None = None
    public: bool = False
    win: bool = False


@dataclass
class Corpus:
    kenh: str
    entries: list[Entry] = field(default_factory=list)
    generic: frozenset = frozenset()
    rejected: frozenset = frozenset()       # topic_id Lead đã loại trong 30 ngày
    taken: frozenset = frozenset()          # topic_id Lead đã lấy


@dataclass(frozen=True)
class Verdict:
    status: str                 # 'moi' | 'nhan_khuon' | 'da_co' | 'da_lay' | 'da_loai'
    factor: float
    public_links: tuple[str, ...] = ()      # link video CÔNG KHAI trùng đề
    hidden: int = 0                         # số mục trùng không được nêu (video chưa công khai, plan)


def generic_bigrams(titles: list[str]) -> frozenset:
    """Cụm khuôn không tính là chủ đề: chỉ những cụm phổ biến nhất của chính corpus (như hf_novelty.corpus).

    KHÔNG lấy cụm trong seed của kênh: seed kiểu "tử vi tuổi mùi 2027", "giá vàng" mang chính cụm chủ đề, coi chúng là
    khuôn thì bài đã có trên kênh không còn cụm nào để so và bị chấm là đề mới."""
    module = hf_novelty()
    freq = collections.Counter(bigram for title in titles for bigram in module.bigrams(title))
    top = min(GENERIC_TOP, len(titles) // GENERIC_PER_TITLES)
    common = {bigram for bigram, count in freq.most_common(top) if count >= 3}
    # Corpus nhỏ (kênh mới, vài chục video) chưa đủ để có top-N: cụm có mặt ở từ 20% số tiêu đề (và ít nhất 3) cũng là khuôn.
    floor = max(3, math.ceil(len(titles) * SMALL_CORPUS_SHARE))
    return frozenset(common | {bigram for bigram, count in freq.items() if count >= floor})


def manifest_path(env: dict | None = None) -> Path:
    return config.home(env) / "manifest.jsonl"


def _manifest_titles(kenh: str, env: dict | None) -> list[str]:
    path = manifest_path(env)
    if not path.is_file():
        return []
    titles = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and str(row.get("kenh", "")).lower() == kenh and isinstance(row.get("title"), str):
            titles.append(row["title"])
    return titles


def build(conn: sqlite3.Connection, cfg: config.IntelConfig, now: datetime, env: dict | None = None) -> Corpus:
    hit = cfg.floors.get("hit_views")
    entries = []
    for row in conn.execute(
            "SELECT v.video_id, v.title, v.privacy_status, "
            "(SELECT s.views FROM own_video_snapshot s WHERE s.video_id = v.video_id ORDER BY s.captured_at DESC LIMIT 1) AS views "
            "FROM video v JOIN channel c ON c.channel_id = v.channel_id WHERE c.kenh = ? ORDER BY v.video_id", (cfg.kenh,)):
        entries.append(Entry("video", row["title"], row["video_id"], row["privacy_status"] == "public",
                             bool(hit) and row["views"] is not None and row["views"] >= hit))
    entries += [Entry("plan", title) for title in _manifest_titles(cfg.kenh, env)]
    entries += [Entry("lay", row["label"]) for row in conn.execute(
        "SELECT t.label FROM decision d JOIN topic t ON t.topic_id = d.topic_id WHERE d.kenh = ? AND d.quyet = 'lay'", (cfg.kenh,))]
    rejected = frozenset(row[0] for row in conn.execute(
        "SELECT topic_id FROM decision WHERE kenh = ? AND quyet = 'loai' AND ngay >= ?",
        (cfg.kenh, iso(now - timedelta(days=REJECT_DAYS))[:10])))
    taken = frozenset(row[0] for row in conn.execute("SELECT topic_id FROM decision WHERE kenh = ? AND quyet = 'lay'", (cfg.kenh,)))
    return Corpus(cfg.kenh, entries, generic_bigrams([e.title for e in entries]), rejected, taken)


DECISIONS = ("lay", "loai", "de_sau")
_CODE = re.compile(r"[0-9a-f]{12}|[\w-]{11}")       # mã đề hoặc mã video YouTube


def code_ok(code: object) -> bool:
    return isinstance(code, str) and bool(_CODE.fullmatch(code))


def sync_decisions(conn: sqlite3.Connection, path: Path, now: datetime) -> tuple[int, int]:
    """Bảng `decision` = đúng nội dung sổ `docs/intel/decisions.jsonl` (sửa/xoá dòng trong sổ thì bảng theo). Trả (số dòng
    nạp, số dòng hỏng bị bỏ). Chưa có sổ thì giữ nguyên bảng."""
    if not path.is_file():
        return 0, 0
    rows, bad = {}, 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            ngay = date.fromisoformat(row["ngay"]).isoformat()
            if row["quyet"] not in DECISIONS or not code_ok(row["topic_id"]) or not isinstance(row["kenh"], str):
                raise ValueError("sai giá trị")
            rows[(ngay, row["kenh"], row["topic_id"])] = (row["quyet"], str(row.get("ly_do") or ""))
        except (ValueError, KeyError, TypeError):
            bad += 1
    conn.execute("BEGIN IMMEDIATE")             # kết nối tự commit: xoá và nạp phải trọn trong một giao dịch
    try:
        conn.execute("DELETE FROM decision")
        conn.executemany("INSERT INTO decision (ngay, kenh, topic_id, quyet, ly_do, imported_at) VALUES (?, ?, ?, ?, ?, ?)",
                         [(*key, *value, iso(now)) for key, value in rows.items()])
        conn.execute("COMMIT")
    except sqlite3.Error:
        conn.execute("ROLLBACK")
        raise
    return len(rows), bad


def assess(corpus: Corpus, label: str, topic_id: str | None = None) -> Verdict:
    """Hệ số "Mới" của một đề so với corpus của kênh."""
    if topic_id and topic_id in corpus.rejected:
        return Verdict("da_loai", FACTOR["da_loai"])
    if topic_id and topic_id in corpus.taken:       # nhãn cũ có thể không khớp chữ với phim đã làm (gộp hai can chi): theo mã
        return Verdict("da_lay", FACTOR["da_lay"])
    from . import topics                      # nạp trễ: topics nạp novelty ở đầu module
    # Cùng phép so với lúc gom cụm: chuẩn hoá tên chi theo kênh rồi qua rào thực thể (can chi, năm mục tiêu, mùng/rằm).
    # Thiếu rào, "tử vi tuổi tý 2027" bị coi là trùng "Tử vi tuổi Sửu 2027" (Jaccard 0,67) và một bài đăng chặn oan 11 tuổi.
    label = topics.normalize(label, corpus.kenh)
    hits = [entry for entry in corpus.entries
            if topics.same_topic(label, topics.normalize(entry.title, corpus.kenh), corpus.generic)]
    if not hits:
        return Verdict("moi", FACTOR["moi"])
    links = tuple(f"https://youtu.be/{e.video_id}" for e in hits if e.kind == "video" and e.public)[:3]
    hidden = sum(1 for e in hits if e.kind == "plan" or (e.kind == "video" and not e.public))
    if any(e.kind == "lay" for e in hits):
        return Verdict("da_lay", FACTOR["da_lay"], links, hidden)
    # Trùng một bài đã TRÚNG (view >= ngưỡng bài trúng của kênh) và không trùng plan đang chờ: "nhân khuôn" (ADR 0017 qđ 2).
    if any(e.win for e in hits) and not any(e.kind == "plan" for e in hits):
        return Verdict("nhan_khuon", FACTOR["nhan_khuon"], links, hidden)
    return Verdict("da_co", FACTOR["da_co"], links, hidden)


def import_titles(conn: sqlite3.Connection, kenh: str, videos: list[dict], now: datetime, channel_id: str | None = None) -> int:
    """Nạp tiêu đề video của kênh mình từ file `chunks_cache/channel_titles/<kênh>.json` (hf_novelty refresh) để chống trùng
    khi T3 chưa thu số qua API. `privacy_status` để NULL (coi như riêng tư) trừ khi file ghi rõ 'public'."""
    row = conn.execute("SELECT channel_id FROM channel WHERE kenh = ?", (kenh,)).fetchone()
    channel_id = channel_id or (row["channel_id"] if row else None)
    if not channel_id:
        raise ValueError(f"{kenh}: chưa biết channel_id (truyền --channel-id ở lần nạp đầu)")
    conn.execute("INSERT INTO channel (kenh, channel_id, updated_at) VALUES (?, ?, ?) "
                 "ON CONFLICT(kenh) DO UPDATE SET channel_id = excluded.channel_id, updated_at = excluded.updated_at",
                 (kenh, channel_id, iso(now)))
    count = 0
    for video in videos:
        if not isinstance(video, dict) or not video.get("id") or not video.get("title"):
            continue
        privacy = video.get("privacy_status") if video.get("privacy_status") in ("public", "unlisted", "private") else None
        conn.execute(
            "INSERT INTO video (video_id, channel_id, title, duration_seconds, privacy_status) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(video_id) DO UPDATE SET title = excluded.title, "
            "privacy_status = COALESCE(excluded.privacy_status, video.privacy_status)",
            (video["id"], channel_id, video["title"], int(video.get("duration_seconds") or 0), privacy))
        count += 1
    return count

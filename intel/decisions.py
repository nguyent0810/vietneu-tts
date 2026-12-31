"""Sổ quyết định của Lead: `docs/intel/decisions.jsonl`, mỗi dòng {"ngay", "kenh", "topic_id", "quyet", "ly_do"}.

`topic_id` nhận hai loại mã: mã video YouTube (bản tin in ra) hoặc mã đề 12 ký tự (trong báo cáo ngày). Dòng SAU CÙNG của
mỗi (kênh, mã) là quyết định hiện hành, nên đổi ý thì ghi thêm một dòng, không sửa dòng cũ. Bản tin và bộ chấm điểm cùng
đọc qua `read`, không nơi nào tự hiểu sổ theo cách riêng.

Máy Oracle chạy từ một bản clone không tự kéo `main`, nên `refresh` lấy riêng file sổ từ `origin/main` về `$INTEL_HOME`
trước mỗi lượt radar và bản tin; không đụng working tree của clone.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from . import config
from .store import iso

QUYET = ("lay", "loai", "de_sau")
REJECT_DAYS = 30
REL_PATH = "docs/intel/decisions.jsonl"
FETCH_TIMEOUT = 90
_CODE = re.compile(r"[0-9a-f]{12}|[A-Za-z0-9_-]{11}")


@dataclass(frozen=True)
class Book:
    current: dict = field(default_factory=dict)     # (kênh, mã) -> (ngày ISO, quyết, lý do)
    bad: int = 0

    @property
    def newest(self) -> str:
        return max((ngay for ngay, _, _ in self.current.values()), default="")

    def hidden(self, kenh: str, day: date) -> frozenset:
        """Mã không hiện trong bản tin của kênh: đã lấy (mãi mãi), đã loại (trong `REJECT_DAYS` ngày)."""
        limit = (day - timedelta(days=REJECT_DAYS)).isoformat()
        return frozenset(code for (k, code), (ngay, quyet, _) in self.current.items()
                         if k == kenh and (quyet == "lay" or (quyet == "loai" and ngay >= limit)))


def code_ok(code: object) -> bool:
    return isinstance(code, str) and bool(_CODE.fullmatch(code))


def repo_path() -> Path:
    return config.REPO / REL_PATH


def cache_path(env: dict | None = None) -> Path:
    return config.home(env) / "decisions.jsonl"


def refresh(env: dict | None = None, log: Callable[[str], None] = print) -> bool:
    """Lấy sổ mới nhất trên `origin/main`. Chỉ chạy ở máy có clone nằm trong `$INTEL_HOME` (máy research); nơi khác (máy
    Lead, CI) đọc thẳng file trong repo. Mạng hỏng thì giữ bản đang có."""
    if config.home(env).resolve() not in config.REPO.resolve().parents:
        return False
    git = ["git", "-C", str(config.REPO)]
    target = cache_path(env)
    tmp = target.with_name(f"{target.name}.{os.getpid()}.tmp")         # radar và bản tin có thể chạy chồng nhau
    try:
        subprocess.run([*git, "fetch", "--quiet", "origin", "main"], check=True, capture_output=True, timeout=FETCH_TIMEOUT)
        text = subprocess.run([*git, "show", f"FETCH_HEAD:{REL_PATH}"], check=True, capture_output=True, timeout=FETCH_TIMEOUT).stdout
        tmp.write_bytes(text)
        tmp.replace(target)
    except (OSError, subprocess.SubprocessError) as exc:
        log(f"sổ quyết định: không lấy được bản mới ({type(exc).__name__}), dùng bản đang có")
        return False
    return True


def path(env: dict | None = None) -> Path:
    cache = cache_path(env)
    return cache if cache.is_file() else repo_path()


def read(source: Path) -> Book:
    """Không ném lỗi: thiếu file là sổ rỗng, dòng hỏng thì bỏ và đếm."""
    try:
        lines = source.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return Book()
    current, bad = {}, 0
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            ngay = date.fromisoformat(row["ngay"]).isoformat()
            if row["quyet"] not in QUYET or not code_ok(row["topic_id"]) or not isinstance(row["kenh"], str):
                raise ValueError("sai giá trị")
            reason = str(row.get("ly_do") or "").encode("utf-8", "replace").decode("utf-8")      # "\ud800" lẻ làm hỏng SQLite
            current[(row["kenh"], row["topic_id"])] = (ngay, row["quyet"], reason)
        except (ValueError, KeyError, TypeError):
            bad += 1
    return Book(current, bad)


def sync(conn: sqlite3.Connection, book: Book, now: datetime) -> int:
    """Bảng `decision` = đúng các quyết định hiện hành trong sổ. Sổ rỗng thì giữ nguyên bảng."""
    if not book.current:
        return 0
    conn.execute("BEGIN IMMEDIATE")             # kết nối tự commit: xoá và nạp phải trọn trong một giao dịch
    try:
        conn.execute("DELETE FROM decision")
        conn.executemany("INSERT INTO decision (ngay, kenh, topic_id, quyet, ly_do, imported_at) VALUES (?, ?, ?, ?, ?, ?)",
                         [(ngay, kenh, code, quyet, reason, iso(now)) for (kenh, code), (ngay, quyet, reason) in book.current.items()])
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
    return len(book.current)


def append(kenh: str, code: str, quyet: str, reason: str, day: date) -> Path:
    target = repo_path()
    row = {"ngay": day.isoformat(), "kenh": kenh, "topic_id": code, "quyet": quyet, "ly_do": reason}
    glue = "" if not target.is_file() or target.read_bytes()[-1:] in (b"", b"\n") else "\n"     # sổ sửa tay thiếu xuống dòng ở cuối
    with target.open("a", encoding="utf-8") as out:
        out.write(glue + json.dumps(row, ensure_ascii=False) + "\n")
    return target

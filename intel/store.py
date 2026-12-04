"""Kho của intel: một file SQLite (WAL) + thư mục raw bất biến nén gz (plan mục 1.3).

- Migration đánh số, bất biến: 0001 = `intel/schema.sql` (9 bảng weekly_intel của #64, nguyên văn),
  000N = `intel/migrations/000N_*.sql`. Mỗi migration chạy trong một transaction cùng dòng ghi sổ `schema_migrations`;
  chạy lại không làm gì; file đã áp dụng mà bị sửa thì dừng (so sha256).
- Raw: `raw/YYYY/MM/DD/<nguồn>/<sha256>.gz`, định địa chỉ theo nội dung nên nhập lại cùng một file không thêm dữ liệu
  (chỉ thêm một dòng `import_log` trạng thái DUPLICATE_CONTENT, đúng thiết kế #64).
"""
from __future__ import annotations

import gzip
import hashlib
import os
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .redact import scrub

PKG = Path(__file__).resolve().parent
BASE_SCHEMA = PKG / "schema.sql"
MIGRATIONS_DIR = PKG / "migrations"
_MIGRATION_NAME = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")
_SOURCE_NAME = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")


class MigrationError(RuntimeError):
    pass


def iso(moment: datetime) -> str:
    """Thời điểm -> 'YYYY-MM-DDTHH:MM:SSZ' (UTC)."""
    if moment.tzinfo is None:
        raise ValueError("thời điểm phải có múi giờ")
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def connect(path: str | os.PathLike) -> sqlite3.Connection:
    """Mở DB ở chế độ tự quản transaction (autocommit), WAL, bật khoá ngoại."""
    target = str(path)
    if target != ":memory:":
        Path(target).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    if target != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
    return conn


def migrations() -> list[tuple[int, str, str]]:
    """[(số, tên, sql)] theo thứ tự; số phải liền nhau từ 1."""
    found = [(1, "weekly_intel_base", BASE_SCHEMA.read_text(encoding="utf-8"))]
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        match = _MIGRATION_NAME.match(path.name)
        if not match:
            raise MigrationError(f"tên migration không hợp lệ: {path.name}")
        found.append((int(match[1]), match[2], path.read_text(encoding="utf-8")))
    numbers = [number for number, _, _ in found]
    if numbers != list(range(1, len(found) + 1)):
        raise MigrationError(f"số migration phải liền nhau từ 1, đang có {numbers}")
    return found


def _applied(conn: sqlite3.Connection) -> dict[int, str]:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "version INTEGER PRIMARY KEY, name TEXT NOT NULL, sha256 TEXT NOT NULL, applied_at TEXT NOT NULL)"
    )
    return {row["version"]: row["sha256"] for row in conn.execute("SELECT version, sha256 FROM schema_migrations")}


def migrate(conn: sqlite3.Connection, now: datetime | None = None) -> list[int]:
    """Áp dụng các migration còn thiếu; trả danh sách số vừa áp dụng (rỗng nếu đã mới nhất)."""
    stamp = iso(now or utcnow())
    done: list[int] = []
    for number, name, sql in migrations():
        digest = hashlib.sha256(sql.encode("utf-8")).hexdigest()
        applied = _applied(conn)
        if number in applied:
            if applied[number] != digest:
                raise MigrationError(f"migration {number:04d} đã áp dụng nhưng file bị sửa; thêm migration mới thay vì sửa")
            continue
        if any(other > number for other in applied):
            raise MigrationError(f"DB đã có migration mới hơn {number:04d} mà thiếu {number:04d}")
        # name/digest/stamp đều do code sinh (regex + hex + strftime) nên ghép chuỗi an toàn; cần nằm chung transaction.
        script = (
            "BEGIN IMMEDIATE;\n" + sql + "\n"
            f"INSERT INTO schema_migrations (version, name, sha256, applied_at) VALUES ({number}, '{name}', '{digest}', '{stamp}');\n"
            "COMMIT;\n"
        )
        try:
            conn.executescript(script)
        except sqlite3.Error as exc:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            if _applied(conn).get(number) == digest:      # tiến trình khác vừa áp dụng xong
                continue
            raise MigrationError(f"migration {number:04d} ({name}) hỏng: {exc}") from exc
        done.append(number)
    return done


def schema_version(conn: sqlite3.Connection) -> int:
    """Số migration cao nhất đã áp dụng; 0 nếu DB chưa khởi tạo. Chỉ đọc (dùng được với kết nối mode=ro)."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'").fetchone():
        return 0
    return int(conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()[0])


def connect_readonly(path: str | os.PathLike) -> sqlite3.Connection:
    conn = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    return conn


def open_db(path: str | os.PathLike, now: datetime | None = None) -> sqlite3.Connection:
    conn = connect(path)
    migrate(conn, now)
    return conn


@dataclass(frozen=True)
class RawRef:
    sha256: str
    rel_path: str
    is_new: bool


class RawStore:
    """Kho raw bất biến. `put` hai lần cùng nội dung: một file, một dòng `raw_blob`."""

    def __init__(self, conn: sqlite3.Connection, raw_dir: str | os.PathLike):
        self.conn = conn
        self.raw_dir = Path(raw_dir)

    def _write(self, rel_path: str, data: bytes) -> int:
        target = self.raw_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        packed = gzip.compress(data, compresslevel=6, mtime=0)      # mtime=0: cùng nội dung -> cùng byte
        temp = target.with_name(target.name + f".tmp{os.getpid()}")
        temp.write_bytes(packed)
        os.replace(temp, target)
        return len(packed)

    def put(self, source: str, data: bytes, *, now: datetime | None = None, url: str | None = None,
            content_type: str | None = None) -> RawRef:
        if not _SOURCE_NAME.match(source):
            raise ValueError(f"tên nguồn không hợp lệ: {source!r}")
        if not isinstance(data, (bytes, bytearray)):
            raise TypeError("raw phải là bytes")
        data = bytes(data)
        if now is not None and now.tzinfo is None:      # .astimezone() trên datetime naive ngầm lấy múi giờ máy (Mac ≠ Oracle)
            raise ValueError("thời điểm phải có múi giờ")
        moment = (now or utcnow()).astimezone(timezone.utc)
        digest = hashlib.sha256(data).hexdigest()
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            row = self.conn.execute("SELECT rel_path FROM raw_blob WHERE sha256 = ?", (digest,)).fetchone()
            if row:
                rel_path, is_new = row["rel_path"], False
                if not (self.raw_dir / rel_path).is_file():        # đĩa mất file: ghi lại đúng chỗ cũ
                    self._write(rel_path, data)
            else:
                rel_path, is_new = f"{moment:%Y/%m/%d}/{source}/{digest}.gz", True
                gz_size = self._write(rel_path, data)
                self.conn.execute(
                    "INSERT INTO raw_blob (sha256, source, rel_path, byte_size, gz_size, url, content_type, first_seen_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (digest, source, rel_path, len(data), gz_size, scrub(url) if url else None, content_type, iso(moment)),
                )
            self.conn.execute(
                "INSERT INTO import_log (snapshot_id, invoked_at, status, records_read, records_inserted, "
                "records_skipped_duplicate, message) VALUES (?, ?, ?, 1, ?, ?, ?)",
                (f"raw:{source}:{digest}", iso(moment), "SUCCESS" if is_new else "DUPLICATE_CONTENT",
                 int(is_new), int(not is_new), rel_path),
            )
            self.conn.execute("COMMIT")
        except BaseException:
            if self.conn.in_transaction:
                self.conn.execute("ROLLBACK")
            raise
        return RawRef(digest, rel_path, is_new)

    def get(self, sha256: str) -> bytes:
        row = self.conn.execute("SELECT rel_path FROM raw_blob WHERE sha256 = ?", (sha256,)).fetchone()
        if not row:
            raise KeyError(sha256)
        data = gzip.decompress((self.raw_dir / row["rel_path"]).read_bytes())
        if hashlib.sha256(data).hexdigest() != sha256:
            raise ValueError(f"raw hỏng (sha256 không khớp): {row['rel_path']}")
        return data

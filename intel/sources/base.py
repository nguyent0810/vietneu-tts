"""Khung chung cho nguồn: ngữ cảnh chạy, lấy dữ liệu qua PoliteClient + kho raw, sổ `job_run`.

Một nguồn hỏng không được làm hỏng nguồn khác hay báo cáo (plan 2.5): `run_all` bọc từng nguồn và ghi kết quả.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable

from .. import http as polite
from .. import quota
from ..redact import scrub
from ..store import RawStore, iso

# Mã lý do CÔNG KHAI (cột job_run.note). Chi tiết lỗi nằm ở job_run.message (riêng tư).
NOTES = frozenset({"", "tos_blocked", "robots_blocked", "no_api_key", "http_error", "parse_error", "quota", "circuit_open",
                   "not_modified", "partial", "no_contact", "no_config", "error", "rate_limited"})
VN = timezone(timedelta(hours=7))
HALT_STATUS = frozenset({403, 429})     # nguồn không khoá trả mã này: bị chặn/giới hạn -> dừng nguồn trong ngày, không lách


class SourceError(RuntimeError):
    def __init__(self, message: str, note: str = "error", status: int = 0):
        super().__init__(message)
        self.note = note if note in NOTES else "error"
        self.status = int(status or 0)          # mã HTTP nếu có (0 = lỗi mạng/khác)


class Skip(SourceError):
    """Nguồn tự bỏ qua có chủ đích (tắt theo điều khoản, chưa có khoá…)."""


@dataclass
class Result:
    name: str
    status: str                 # 'ok' | 'failed' | 'skipped'
    items: int = 0
    note: str = ""
    message: str = ""


@dataclass
class Ctx:
    conn: sqlite3.Connection
    client: polite.PoliteClient
    raw: RawStore
    now: datetime
    configs: dict
    env: dict = field(default_factory=dict)
    ledger: quota.QuotaLedger | None = None

    def __post_init__(self):
        if self.now.tzinfo is None:
            raise ValueError("thời điểm phải có múi giờ")
        self.now = self.now.astimezone(timezone.utc)
        if self.ledger is None:
            self.ledger = quota.QuotaLedger(self.conn, daily_cap=quota.daily_cap_from_env(self.env))

    @property
    def stamp(self) -> str:
        return iso(self.now)

    def fetch(self, source: str, url: str, *, robots: bool = True, conditional: bool = True,
              min_interval: float | None = None, max_bytes: int | None = None, attempts: int | None = None) -> bytes | None:
        """GET qua PoliteClient, lưu raw, trả thân. None khi 304 (không đổi). Lỗi -> SourceError có mã công khai
        (429 -> note 'rate_limited'; `SourceError.status` giữ mã HTTP để nguồn quyết dừng trong ngày)."""
        try:
            response = self.client.get(url, robots=robots, conditional=conditional, min_interval=min_interval,
                                       max_bytes=max_bytes, attempts=attempts)
        except polite.RobotsDisallowed as exc:
            raise SourceError(str(exc), "robots_blocked") from None
        except polite.CircuitOpen as exc:
            raise SourceError(str(exc), "circuit_open") from None
        except polite.FetchFailed as exc:
            raise SourceError(str(exc), "rate_limited" if exc.status == 429 else "http_error", exc.status) from None
        except polite.HttpError as exc:
            raise SourceError(str(exc), "http_error") from None
        if response.not_modified:
            return None
        if response.status != 200 or response.body is None:
            raise SourceError(f"{scrub(url)}: HTTP {response.status}", "http_error", response.status)
        self.raw.put(source, response.body, now=self.now, url=url, content_type=response.headers.get("content-type"))
        return response.body

    def fetched_within(self, url: str, seconds: float) -> bool:
        """URL này đã lấy thành công trong `seconds` gần đây (giãn nhịp feed: plan 2.5, tối thiểu 3 giờ/lần)."""
        row = self.conn.execute("SELECT fetched_at FROM http_cache WHERE url = ? AND status = 200", (scrub(url),)).fetchone()
        return bool(row) and self.client.clock() - row["fetched_at"] < seconds


class DayBudget:
    """Trần truy vấn/ngày (giờ VN) của một nguồn không khoá + cờ "dừng trong ngày" (#856).

    Mọi lượt hỏi, kể cả lượt hỏng, ghi vào `source_call` TRƯỚC khi coi là đã dùng, nên trần đếm đúng số lần gõ cửa. Nguồn bị
    429/403, đổi khuôn hay hỏng liên tiếp thì `halt`: các lượt radar sau cùng ngày đọc `halted()` và bỏ qua, không gõ lại."""

    def __init__(self, ctx: Ctx, source: str, cap: int):
        self.ctx, self.source, self.cap = ctx, source, int(cap)
        self.day = ctx.now.astimezone(VN).date().isoformat()

    def used(self) -> int:
        return self.ctx.conn.execute("SELECT COUNT(*) FROM source_call WHERE source = ? AND day = ?",
                                     (self.source, self.day)).fetchone()[0]

    def left(self) -> int:
        return max(0, self.cap - self.used())

    def asked_today(self, query: str) -> bool:
        return bool(self.ctx.conn.execute("SELECT 1 FROM source_call WHERE source = ? AND day = ? AND query = ? LIMIT 1",
                                          (self.source, self.day, query)).fetchone())

    def last_asked(self, query: str) -> str:
        """Lần hỏi gần nhất ('' nếu chưa từng): để xoay vòng, truy vấn lâu chưa hỏi được ưu tiên."""
        row = self.ctx.conn.execute("SELECT MAX(called_at) FROM source_call WHERE source = ? AND query = ?",
                                    (self.source, query)).fetchone()
        return row[0] or ""

    def log(self, query: str, status: int) -> None:
        self.ctx.conn.execute("INSERT INTO source_call (source, day, query, called_at, status) VALUES (?, ?, ?, ?, ?)",
                              (self.source, self.day, query, self.ctx.stamp, int(status)))

    def halted(self) -> str | None:
        row = self.ctx.conn.execute("SELECT reason FROM source_halt WHERE source = ? AND day = ?",
                                    (self.source, self.day)).fetchone()
        return row[0] if row else None

    def halt(self, reason: str) -> None:
        self.ctx.conn.execute("INSERT OR IGNORE INTO source_halt (source, day, reason, halted_at) VALUES (?, ?, ?, ?)",
                              (self.source, self.day, reason if reason in NOTES else "error", self.ctx.stamp))

    def skip_if_halted(self) -> None:
        reason = self.halted()
        if reason:
            raise Skip(f"{self.source} đã dừng trong ngày {self.day} ({reason})", reason)


def record(conn: sqlite3.Connection, result: Result, started: str, finished: str) -> None:
    conn.execute(
        "INSERT INTO job_run (job, started_at, finished_at, status, exit_code, message, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (f"source:{result.name}", started, finished, result.status, 0 if result.status != "failed" else 1,
         scrub(result.message)[:500], result.note if result.note in NOTES else "error"))


def run_all(ctx: Ctx, sources: list[tuple[str, Callable[[Ctx], int]]], only: set[str] | None = None) -> list[Result]:
    """Chạy lần lượt từng nguồn; lỗi của nguồn nào ghi cho nguồn đó rồi đi tiếp."""
    results = []
    for name, collect in sources:
        if only and name not in only:
            continue
        try:
            got = collect(ctx)
            items, note = got if isinstance(got, tuple) else (got, "")
            result = Result(name, "ok", int(items or 0), note)
        except Skip as exc:
            result = Result(name, "skipped", 0, exc.note, str(exc))
        except SourceError as exc:
            result = Result(name, "failed", 0, exc.note, str(exc))
        except quota.QuotaExceeded as exc:
            result = Result(name, "failed", 0, "quota", str(exc))
        except Exception as exc:  # noqa: BLE001 - nguồn ngoài hỏng kiểu gì cũng không được chặn báo cáo
            note = "parse_error" if isinstance(exc, (ValueError, KeyError, TypeError, SyntaxError)) else "error"
            result = Result(name, "failed", 0, note, f"{type(exc).__name__}: {exc}")
        if ctx.conn.in_transaction:
            ctx.conn.execute("ROLLBACK")
        record(ctx.conn, result, ctx.stamp, ctx.stamp)
        results.append(result)
    return results

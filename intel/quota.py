"""Sổ quota YouTube Data API: trần cứng theo ngày, ghi sổ TRƯỚC khi gọi (plan mục 2.4).

Quota Data API đặt lại lúc 00:00 giờ Thái Bình Dương nên "ngày" của sổ là ngày PT. Luật giờ mùa hè Mỹ tự tính
(như `creator_v2/factory/scoreboard.py:35`) để không phụ thuộc tzdata của máy.

Dùng:
    ledger = QuotaLedger(conn)
    ledger.reserve("videos.list", job="snapshot")      # vượt trần -> QuotaExceeded, KHÔNG ghi sổ, không được gọi API
"""
from __future__ import annotations

import os
import sqlite3
from datetime import date, datetime, timedelta, timezone

from .store import iso, utcnow

API = "youtube_data"
PROJECT_DAILY_UNITS = 10_000        # mặc định của một project GCP
DEFAULT_DAILY_CAP = 8_000           # trần cứng trong code (plan 2.4), chừa 2.000 đơn vị cho sai số
# Đơn vị mỗi lượt gọi (tài liệu Data API v3). Phương thức ngoài bảng bị từ chối: thêm vào đây có chủ đích.
UNIT_COST = {
    "videos.list": 1,
    "playlistItems.list": 1,
    "channels.list": 1,
    "commentThreads.list": 1,
    "search.list": 100,
}
# Số LƯỢT tối đa mỗi ngày, ngoài quota đơn vị. search.list: hạn mức lượt riêng của project mới là UNKNOWN
# (hf_coverage.py:169 ghi 100 lượt/ngày ở project cũ) nên đếm cả lượt và đặt trần thận trọng.
DEFAULT_CALL_CAPS = {"search.list": 60}


class QuotaExceeded(RuntimeError):
    pass


def daily_cap_from_env(env: dict | None = None) -> int:
    """Trần ngày từ $INTEL_DATA_API_DAILY_CAP (mặc định 8.000); giá trị sai thì dừng, không âm thầm lùi về mặc định."""
    env = os.environ if env is None else env
    text = (env.get("INTEL_DATA_API_DAILY_CAP") or "").strip()
    if not text:
        return DEFAULT_DAILY_CAP
    if not text.isdigit() or not 0 < int(text) <= PROJECT_DAILY_UNITS:
        raise ValueError(f"INTEL_DATA_API_DAILY_CAP phải là số nguyên trong (0, {PROJECT_DAILY_UNITS}]")
    return int(text)


def _nth_sunday(year: int, month: int, n: int) -> date:
    first = date(year, month, 1)
    first += timedelta(days=(6 - first.weekday()) % 7)
    return first + timedelta(weeks=n - 1)


def pacific_date(moment: datetime) -> date:
    """Ngày lịch giờ Thái Bình Dương: PDT (UTC-7) từ 10:00 UTC Chủ nhật thứ hai tháng 3 tới 09:00 UTC Chủ nhật đầu tháng 11."""
    if moment.tzinfo is None:
        raise ValueError("thời điểm phải có múi giờ")
    moment = moment.astimezone(timezone.utc)
    start = datetime.combine(_nth_sunday(moment.year, 3, 2), datetime.min.time(), timezone.utc) + timedelta(hours=10)
    end = datetime.combine(_nth_sunday(moment.year, 11, 1), datetime.min.time(), timezone.utc) + timedelta(hours=9)
    return (moment + timedelta(hours=-7 if start <= moment < end else -8)).date()


class QuotaLedger:
    def __init__(self, conn: sqlite3.Connection, *, daily_cap: int = DEFAULT_DAILY_CAP,
                 call_caps: dict[str, int] | None = None, api: str = API):
        if not 0 < int(daily_cap) <= PROJECT_DAILY_UNITS:
            raise ValueError(f"trần ngày phải trong (0, {PROJECT_DAILY_UNITS}]")
        self.conn, self.api, self.daily_cap = conn, api, int(daily_cap)
        self.call_caps = dict(DEFAULT_CALL_CAPS if call_caps is None else call_caps)

    def used(self, now: datetime | None = None) -> int:
        """Đơn vị đã ghi sổ trong ngày PT hiện tại."""
        day = pacific_date(now or utcnow()).isoformat()
        row = self.conn.execute(
            "SELECT COALESCE(SUM(units), 0) AS n FROM quota_ledger WHERE api = ? AND pt_date = ?", (self.api, day)).fetchone()
        return int(row["n"])

    def calls(self, method: str, now: datetime | None = None) -> int:
        day = pacific_date(now or utcnow()).isoformat()
        row = self.conn.execute(
            "SELECT COALESCE(SUM(calls), 0) AS n FROM quota_ledger WHERE api = ? AND pt_date = ? AND method = ?",
            (self.api, day, method)).fetchone()
        return int(row["n"])

    def remaining(self, now: datetime | None = None) -> int:
        return max(0, self.daily_cap - self.used(now))

    def reserve(self, method: str, calls: int = 1, *, job: str = "", now: datetime | None = None) -> int:
        """Ghi sổ `calls` lượt gọi `method` rồi trả số đơn vị đã trừ. Vượt trần đơn vị hoặc trần lượt -> QuotaExceeded.

        Kiểm tra và ghi nằm trong một transaction BEGIN IMMEDIATE nên hai job chạy song song không cùng lọt qua trần.
        Lượt gọi hỏng vẫn tính (Google vẫn trừ quota cho phần lớn lỗi); không có hàm hoàn lại."""
        if method not in UNIT_COST:
            raise ValueError(f"phương thức chưa khai giá quota: {method!r}")
        if not isinstance(calls, int) or isinstance(calls, bool) or calls < 1:
            raise ValueError("calls phải là số nguyên >= 1")
        moment = now or utcnow()
        units = UNIT_COST[method] * calls
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            used = self.used(moment)
            if used + units > self.daily_cap:
                raise QuotaExceeded(f"{self.api}: {method} cần {units} đơn vị, đã dùng {used}/{self.daily_cap} trong ngày PT")
            cap = self.call_caps.get(method)
            if cap is not None and self.calls(method, moment) + calls > cap:
                raise QuotaExceeded(f"{self.api}: {method} vượt trần {cap} lượt/ngày")
            self.conn.execute(
                "INSERT INTO quota_ledger (api, pt_date, method, units, calls, job, at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (self.api, pacific_date(moment).isoformat(), method, units, calls, job, iso(moment)))
            self.conn.execute("COMMIT")
        except BaseException:
            if self.conn.in_transaction:
                self.conn.execute("ROLLBACK")
            raise
        return units

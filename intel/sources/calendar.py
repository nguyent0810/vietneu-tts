"""Lịch sự kiện tất định 60 ngày tới (plan 2.1, 2.2): âm lịch tính bằng `fs_calendar/amlich.py`, không gọi mạng.

Tên con giáp trong sự kiện luôn là tên chi (Tết Nguyên Đán Đinh Mùi), theo luật FS.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta

from .. import config
from .base import VN, Ctx

HORIZON_DAYS = 60
LUNAR_MONTHS = ("Giêng", "Hai", "Ba", "Tư", "Năm", "Sáu", "Bảy", "Tám", "Chín", "Mười", "Mười Một", "Chạp")


def _fs_calendar():
    if str(config.REPO) not in sys.path:
        sys.path.insert(0, str(config.REPO))
    from fs_calendar import amlich, canchi
    return amlich, canchi


def lunar(day: date) -> tuple[int, int, int, int]:
    """(ngày, tháng, năm, nhuận) âm lịch của một ngày dương."""
    amlich, _ = _fs_calendar()
    return tuple(amlich.solar2lunar(day.day, day.month, day.year))


def events(kenh: str, start: date, days: int = HORIZON_DAYS, data: dict | None = None) -> list[dict]:
    """Sự kiện của một kênh trong [start, start + days]. Mỗi mục: event_id, kenh, event_date, lunar_date, name, kind, source."""
    data = data if data is not None else (config.data_file("calendar_events") or {})
    _, canchi = _fs_calendar()
    out = []
    for offset in range(days + 1):
        day = start + timedelta(days=offset)
        l_day, l_month, l_year, leap = lunar(day)
        matched = [rule for rule in data.get("lunar", []) if kenh in rule["kenh"] and rule["day"] == l_day
                   and (rule["month"] == "*" or (rule["month"] == l_month and not leap))]
        # Ngày đã có lễ riêng (Tết 1/1, Rằm tháng Giêng 15/1, Phật đản 15/4, Vu Lan 15/7, Trung Thu 15/8…) thì bỏ quy tắc
        # mùng 1/rằm hằng tháng của ngày đó, kẻo một ngày lễ thành hai đề và hai dòng lịch.
        if any(rule["month"] != "*" for rule in matched):
            matched = [rule for rule in matched if rule["month"] != "*"]
        for rule in matched:
            name = rule["name"].format(thang=LUNAR_MONTHS[l_month - 1] + (" nhuận" if leap else ""),
                                       canchi=" ".join(canchi.can_chi(l_year)), nam=day.year)
            out.append({"event_id": f"{kenh}:{rule['key']}:{day.isoformat()}", "kenh": kenh, "event_date": day.isoformat(),
                        "lunar_date": f"{l_day}/{l_month}{'N' if leap else ''}/{l_year}", "name": name, "kind": rule["kind"],
                        "source": "fs_calendar"})
        for rule in data.get("solar", []):
            if kenh in rule["kenh"] and (rule["month"], rule["day"]) == (day.month, day.day):
                out.append({"event_id": f"{kenh}:{rule['key']}:{day.isoformat()}", "kenh": kenh, "event_date": day.isoformat(),
                            "lunar_date": None, "name": rule["name"].format(nam=day.year), "kind": rule["kind"],
                            "source": "calendar_events.json"})
    return out


def collect(ctx: Ctx) -> int:
    today = ctx.now.astimezone(VN).date()
    count = 0
    for kenh in sorted(ctx.configs):
        for event in events(kenh, today):
            ctx.conn.execute(
                "INSERT INTO calendar_event (event_id, kenh, event_date, lunar_date, name, kind, source) VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(event_id) DO UPDATE SET name = excluded.name, kind = excluded.kind, lunar_date = excluded.lunar_date",
                tuple(event[key] for key in ("event_id", "kenh", "event_date", "lunar_date", "name", "kind", "source")))
            count += 1
    return count

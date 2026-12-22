"""Lưới Short theo ngày: mỗi kênh đã có mấy Short/ngày, còn trống slot nào (giờ VN).

    python scripts/shorts_grid.py                      # MIM + CK, từ mai tới hết lịch hiện có
    python scripts/shorts_grid.py 2026-10-13 2026-10-20 --channel CK
    python scripts/shorts_grid.py ... --free           # chỉ in "ngày giờ" còn trống, mỗi dòng một slot

Chỉ đọc store (state.sqlite) + data/shorts_slots.json. Short đã có được xếp vào slot GẦN NHẤT còn trống.
Giờ lấy từ `upload_log` khi có (đổi giờ chỉ cập nhật sổ), `item.publish_at` khi chưa vào sổ; video đã ẩn hoặc gỡ lịch không chiếm slot (#985).
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from factory import slots, store  # noqa: E402
from factory.console import utf8_console  # noqa: E402

VN = timedelta(hours=7)
CFG = json.loads((ROOT / "data" / "shorts_slots.json").read_text(encoding="utf-8"))


def mins(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:])


def short_rows(ch: str) -> list[dict]:
    """Hàng Short của kênh, giờ một nguồn (#985): `upload_log` trước, `item` sau; đã ẩn hoặc gỡ lịch thì không có giờ."""
    with store.connect() as conn:
        return slots.schedule_rows(conn, ch, kind="short")


def grid(ch: str, d0: date, d1: date) -> dict[date, dict[str, str | None]]:
    """{ngày: {slot: slug | None}}; Short thừa ngoài 5 slot nằm ở khoá '+HH:MM'."""
    return slots.build_grid(short_rows(ch), CFG[ch], d0, d1)


def main() -> None:
    utf8_console()
    pos = [a for a in sys.argv[1:] if a[:1].isdigit()]
    chs = [sys.argv[sys.argv.index("--channel") + 1]] if "--channel" in sys.argv else ["MIM", "CK"]
    d0 = date.fromisoformat(pos[0]) if pos else date.today() + timedelta(days=1)
    for ch in chs:
        if len(pos) > 1:
            d1 = date.fromisoformat(pos[1])
        else:
            times = [r["publish_at"] for r in short_rows(ch) if r["publish_at"]]
            d1 = max(d0, (datetime.strptime(max(times), "%Y-%m-%dT%H:%M:%SZ") + VN).date()) if times else d0
        g = grid(ch, d0, d1)
        if "--free" in sys.argv:
            for d, day in g.items():
                for s, slug in day.items():
                    if slug is None:
                        print(f"{ch} {d} {s}")
            continue
        have = sum(1 for day in g.values() for v in day.values() if v)
        need = sum(1 for day in g.values() for v in day.values() if v is None)
        print(f"\n{ch}: {d0} -> {d1} · đã có {have} · thiếu {need} (mục tiêu {len(CFG[ch])}/ngày, slot {' '.join(CFG[ch])})")
        for d, day in g.items():
            n = sum(1 for v in day.values() if v)
            cells = "  ".join(f"{s} {'■ ' + v if v else '·'}" for s, v in day.items())
            print(f"  {d:%a %d/%m} {n}/{len(CFG[ch])}  {cells}")


if __name__ == "__main__":
    main()

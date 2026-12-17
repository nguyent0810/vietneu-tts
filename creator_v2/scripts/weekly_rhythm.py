"""Nhịp tuần/tháng của quy trình Long (#672). CHỈ ĐỌC, chỉ cảnh báo, không gọi mạng.

    python scripts/weekly_rhythm.py [--today 2026-12-21]

In danh sách việc theo ngày: thứ Hai = bảng điểm tuần (#654) + chấm dự đoán; ngày 1-7 hằng tháng = radar thị trường, thử mù,
chạy lại tracker 84 kênh; 05/01 = retro tháng. Kèm: dự đoán đến hạn chưa chấm, và các kênh đang lệch khuôn thử (topic_live_check).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


# Nhắc đọc thí nghiệm v5 (docs/pm/2026-12-15-v5-thi-nghiem.md). Chỉ là dòng nhắc, không chặn việc nào.
V5_REMINDERS = {
    date(2026, 12, 17): ["Thí nghiệm 5: hạn đọc CTR theo nguồn 30 Long (Studio) rồi ghi kết luận vào sổ thí nghiệm v5"],
    date(2026, 12, 18): ["Thí nghiệm 8: ghi kết quả đo mở đầu Shorts lab vào sổ thí nghiệm v5"],
    date(2026, 12, 21): ["Thí nghiệm v5: đọc tuần đầu (5, 8; Shorts bản B của thí nghiệm 6 nếu đã đăng)"],
    date(2026, 12, 25): ["Thí nghiệm 4: Long CL Ceausescu lên sóng, bắt đầu Test & Compare 3 góc nếu video đã xử lý xong"],
    date(2026, 12, 28): ["Thí nghiệm 6: đọc trung vị lô A/B của Shorts (n >= 5 mỗi nhánh), ghi vào sổ"],
    date(2027, 1, 4): ["Thí nghiệm v5: đọc 7 ngày của thí nghiệm 1 và 2 (giữ chân 0:30, 3:00, 45-55%), cập nhật cột kết quả"],
    date(2027, 1, 5): ["Retro tháng: rà sổ thí nghiệm v5, chốt cái nào thành know-how"],
    date(2027, 1, 8): ["Thí nghiệm 4: Test & Compare đến hạn đóng; chạy ab_log.py due và record"],
}


def v5_reminders(today: date) -> list[str]:
    """Đúng ngày thì nhắc; thứ Hai thì nhắc luôn các mốc rơi trong 6 ngày tới (kèm ngày)."""
    out = list(V5_REMINDERS.get(today, []))
    if today.weekday() == 0:
        for d, lines in sorted(V5_REMINDERS.items()):
            if 0 < (d - today).days <= 6:
                out += [f"{d:%d/%m} (tuần này): {x}" for x in lines]
    return out


def agenda(today: date) -> list[str]:
    items = []
    if today.weekday() == 0:
        items += ["Thứ Hai: chạy analytics_pull_183.py rồi ops_scorecard.py (bảng điểm tuần, #654)",
                  "Thứ Hai: chạy score_predictions.py --write (chấm dự đoán 7/28 ngày)"]
    if today.day <= 7:
        items += ["Đầu tháng: radar thị trường", "Đầu tháng: thử mù", "Đầu tháng: chạy lại tracker 84 kênh"]
    if (today.month, today.day) == (1, 5):
        items.append("05/01: retro tháng")
    items += v5_reminders(today)
    items.append("Mỗi vòng học: cập nhật sổ luật tạm (docs/pm/youtube-mastery/luat-tam.md)")
    return items


def due_unscored(today: date, root: Path = ROOT) -> list[str]:
    import score_predictions as sp
    rows = sp.read_jsonl(root / "output" / "ops" / "predictions.jsonl")
    scored = {(x.get("key"), x.get("horizon")) for x in sp.read_jsonl(root / "output" / "ops" / "predictions_scored.jsonl")}
    out = []
    for r in sp.score(rows, today, root / "data" / "analytics"):
        if r["status"] != "chưa tới hạn" and (r["key"], r["horizon"]) not in scored:
            out.append(f"{r['key']} {r['horizon']}: {r['status']}" + (f" ({r['note']})" if r.get("note") else ""))
    return out


def drift_warnings(root: Path = ROOT) -> list[str]:
    import topic_live_check as tl
    d = root / "data" / "long"
    if not (d / "_trial_formats.json").is_file():
        return []
    from factory import store
    out = []
    with store.connect() as conn:
        for sp in sorted(d.glob("*/spec.json")):
            t = sp.parent.name
            if (root / "output" / "long" / t / "final.mp4").exists() and not (root / "output" / "long" / t / "pub" / "result.json").exists():
                out += tl.format_drift(t, conn, d)      # Long đã dựng, chưa đăng
    return out


def main(argv=None) -> int:
    from factory.console import utf8_console
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--today", default=date.today().isoformat())
    a = ap.parse_args(argv)
    today = date.fromisoformat(a.today)
    print(f"== Nhịp Long {today} ==")
    for i in agenda(today):
        print("-", i)
    for title, fn in (("Dự đoán đến hạn chưa chấm", lambda: due_unscored(today)), ("Lệch khuôn đang thử", drift_warnings)):
        try:
            rows = fn()
        except Exception as e:      # noqa: BLE001
            rows = [f"không kiểm được ({e})"]
        print(f"\n{title}: {len(rows)}")
        for r in rows:
            print("  WARNING", r)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Đo tỉ lệ câu đạt ngay ở bản 1 và số lượt TTS có thể bớt (#987). CHỈ ĐỌC.

    python scripts/takes_stats.py [<topic> ...] [--root <thư mục creator_v2>] [--early 0.02]

Đọc output/long/<topic>/tts/takes.json và transcripts.json của các topic đã làm bước giọng (không có topic thì quét hết
output/long/*). "Đạt ngay" = lỗi của bản 1 <= ngưỡng dừng sớm của stt_takes.py (STT_EARLY, mặc định 0.02), tức đúng điều
kiện `takes N --weak-only` bỏ qua câu đó. Lượt TTS bớt được = số câu đạt x (số bản đã đọc của câu - 1).
Chấm bằng take_score.py. Không có bộ chuẩn hoá của vieneu trong venv: dùng chuẩn hoá giản lược (số không đổi thành chữ),
con số chỉ gần đúng và có dòng cảnh báo.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motion" / "long"))
from factory.console import utf8_console  # noqa: E402

import take_score  # noqa: E402

DEFAULT_EARLY = 0.02       # cùng giá trị stt_takes.DEFAULT_EARLY (không import stt_takes để khỏi kéo theo phụ thuộc nặng)


class PlainNz:
    """Chuẩn hoá giản lược khi thiếu vieneu: giữ nguyên chữ."""

    @staticmethod
    def normalize(text: str) -> str:
        return text


def load_nz():
    try:
        from vieneu_utils.phonemize_text import PuncNormalizer
        return PuncNormalizer(), True
    except Exception:      # noqa: BLE001
        return PlainNz(), False


def topic_stats(cache: Path, nz, early: float) -> dict | None:
    """None nếu topic chưa có takes.json/transcripts.json. Không ghi gì."""
    try:
        rows = json.loads((cache / "takes.json").read_text(encoding="utf-8"))
        hyp = json.loads((cache / "transcripts.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    scored = passed = saved = tts_total = 0
    for r in rows:
        files = r.get("files") or []
        tts_total += len(files)
        if not files or files[0] not in hyp:
            continue
        scored += 1
        if take_score.line_error(r["text"], hyp[files[0]], nz) <= early:
            passed += 1
            saved += len(files) - 1
    return {"lines": len(rows), "scored": scored, "passed": passed, "saved": saved, "tts": tts_total}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Đo tỉ lệ câu đạt ở bản 1; chỉ đọc.")
    ap.add_argument("topics", nargs="*")
    ap.add_argument("--root", default=str(ROOT), help="thư mục creator_v2 có output/long (mặc định: thư mục này)")
    try:
        env_early = float(os.environ.get("STT_EARLY", DEFAULT_EARLY))
    except ValueError:
        env_early = DEFAULT_EARLY
    ap.add_argument("--early", type=float, default=env_early)
    a = ap.parse_args(argv)
    base = Path(a.root) / "output" / "long"
    if not base.is_dir():
        print(f"không thấy {base}")
        return 2
    names = a.topics or sorted(p.name for p in base.iterdir() if (p / "tts" / "takes.json").exists())
    nz, real = load_nz()
    if not real:
        print("  ! WARNING không có bộ chuẩn hoá vieneu: chuẩn hoá giản lược, con số chỉ gần đúng")
    tot = {"lines": 0, "scored": 0, "passed": 0, "saved": 0, "tts": 0}
    measured = 0
    for n in names:
        s = topic_stats(base / n / "tts", nz, a.early)
        if not s or not s["scored"]:
            print(f"  {n}: chưa đủ số liệu (thiếu takes.json hoặc transcripts.json)")
            continue
        measured += 1
        for k in tot:
            tot[k] += s[k]
        print(f"  {n}: {s['passed']}/{s['scored']} câu đạt ở bản 1 ({s['passed'] / s['scored']:.0%}); "
              f"{s['tts']} lượt TTS, có thể bớt {s['saved']}")
    if not measured:
        print("không có topic nào đo được")
        return 0
    print(f"\nTổng {measured} topic, ngưỡng {a.early}: {tot['passed']}/{tot['scored']} câu đạt ở bản 1 "
          f"({tot['passed'] / tot['scored']:.1%})")
    print(f"Lượt TTS trung bình mỗi topic: {tot['tts'] / measured:.0f}; có thể bớt {tot['saved'] / measured:.0f} "
          f"({tot['saved'] / max(1, tot['tts']):.1%})")
    return 0


if __name__ == "__main__":
    utf8_console()
    raise SystemExit(main())

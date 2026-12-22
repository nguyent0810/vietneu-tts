import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hf_batch_render as hbr  # noqa: E402


def test_frozen_chapter_kbps(tmp_path):
    f = tmp_path / "ch02.mp4"
    f.write_bytes(b"x" * 4_300_000)            # 4,3 MB cho 197,5 s ~ 22 KB/s: chương JS sập (Tam Tai 22/12)
    assert round(hbr.frozen_chapter_kbps(f, 197.5)) == 22
    f.write_bytes(b"x" * 40_000_000)           # 40 MB / 197,5 s ~ 203 KB/s: bình thường
    assert hbr.frozen_chapter_kbps(f, 197.5) is None
    small = tmp_path / "short.mp4"
    small.write_bytes(b"x" * 10_000)
    assert hbr.frozen_chapter_kbps(small, 20.0) is None
    assert hbr.frozen_chapter_kbps(tmp_path / "khong_co.mp4", 100.0) is None


def test_when_word_coerced_to_string():
    js = (Path(__file__).resolve().parents[1] / "hyperframes_short" / "compositions" / "longform.js").read_text(encoding="utf-8")
    assert "String(step.word).toLowerCase()" in js
    assert "step.word.toLowerCase()" not in js


def test_frozen_chapter_boundaries(tmp_path, monkeypatch):
    f = tmp_path / "ch.mp4"
    f.write_bytes(b"x" * 1_800_000)            # 1,8 MB
    assert hbr.frozen_chapter_kbps(f, 30.0) is None            # đúng 60 KB/s: không tính là đứng hình
    assert hbr.frozen_chapter_kbps(f, 29.9) is None            # < 30 s bỏ qua
    f.write_bytes(b"x" * 1_797_000)            # 59,9 KB/s
    assert round(hbr.frozen_chapter_kbps(f, 30.0), 1) == 59.9
    monkeypatch.setattr(hbr, "probe_duration_s", lambda p: 100.0)
    f.write_bytes(b"x" * 2_000_000)            # 20 KB/s qua ffprobe giả
    assert round(hbr.frozen_chapter_kbps(f)) == 20
    called = []
    monkeypatch.setattr(hbr, "probe_duration_s", lambda p: called.append(p) or 100.0)
    assert hbr.frozen_chapter_kbps(tmp_path / "khong_co.mp4") is None and not called   # không gọi ffprobe khi thiếu file


def test_zero_byte_is_frozen(tmp_path):
    f = tmp_path / "ch.mp4"
    f.write_bytes(b"")
    assert hbr.frozen_chapter_kbps(f, 30.0) == 0.0   # 0 KB/s vẫn là "đứng hình" (is not None), không bị coi là falsy

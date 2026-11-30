"""build_long.clean_edges: mép câu TTS (chủ kênh 30/11/2026: âm thanh lạ ở chỗ chuyển câu)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
import build_long as BL  # noqa: E402

SR = 48000


def tone(sec, amp=0.3, f=220):
    t = np.arange(int(sec * SR), dtype="float32") / SR
    return (amp * np.sin(2 * np.pi * f * t + 0.7)).astype("float32")   # pha 0,7: mẫu đầu khác 0 (mép "nóng")


def zeros(sec):
    return np.zeros(int(sec * SR), dtype="float32")


def test_stray_tail_after_long_silence_is_cut():
    a = np.concatenate([tone(2.0), zeros(0.7), tone(0.2)])
    out = BL.clean_edges(a, SR)
    assert abs(len(out) / SR - (2.0 + BL.TAIL_KEEP_S)) < 0.03
    assert np.abs(out[int(2.2 * SR):]).max() < 1e-6 if len(out) > int(2.2 * SR) else True


def test_short_word_after_comma_gap_is_kept():
    # "..., thật." : chunk ngắn sau khoảng nghỉ dấu phẩy 0,3 s là chữ thật, không phải đuôi thừa
    a = np.concatenate([tone(2.0), zeros(0.3), tone(0.25)])
    assert len(BL.clean_edges(a, SR)) == len(a)


def test_long_final_chunk_is_kept():
    a = np.concatenate([tone(2.0), zeros(0.7), tone(0.8)])
    assert len(BL.clean_edges(a, SR)) == len(a)


def test_edges_and_internal_pads_are_faded():
    a = np.concatenate([tone(1.0), zeros(0.3), tone(1.0)])
    out = BL.clean_edges(a, SR)
    assert abs(out[0]) < 1e-3 and abs(out[-1]) < 1e-3
    z0 = int(1.0 * SR)
    assert abs(out[z0 - 1]) < 0.01            # fade-out trước khoảng zeros giữa hai chunk
    assert abs(out[z0 + int(0.3 * SR)]) < 0.01  # fade-in sau khoảng zeros
    mid = int(0.5 * SR)
    assert np.allclose(out[mid:mid + 100], a[mid:mid + 100])   # giữa câu không đổi


def test_short_or_empty_input_untouched():
    a = tone(0.05)
    assert np.array_equal(BL.clean_edges(a, SR), a)

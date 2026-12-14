"""mux_peak_safe: AAC đẩy đỉnh vượt trần thì hạ trần limiter và mux lại (lô 6 BUD 14/12)."""
import sys
import types
from pathlib import Path

from shortbuild.bud_v2 import audio as A


def _setup(monkeypatch, tmp_path, peaks):
    seq = list(peaks)
    calls = {"mux": 0, "ceil": []}
    monkeypatch.setattr(A, "mux", lambda s, w, o: calls.__setitem__("mux", calls["mux"] + 1))
    monkeypatch.setattr(A, "true_peak", lambda p: seq.pop(0))

    def norm(src, dst, target, *, true_peak):
        calls["ceil"].append(true_peak)
        Path(dst).write_bytes(b"x")
        return target, 0.0
    monkeypatch.setitem(sys.modules, "hyperframes_bridge", types.SimpleNamespace(normalize_loudness=norm))
    wav = tmp_path / "m.wav"
    wav.write_bytes(b"w")
    return calls, wav


def test_under_cap_muxes_once(monkeypatch, tmp_path):
    calls, wav = _setup(monkeypatch, tmp_path, [-1.6])
    assert A.mux_peak_safe(tmp_path / "s.mp4", wav, tmp_path / "o.mp4", tp_max=-1.0) == [-1.6]
    assert calls["mux"] == 1 and calls["ceil"] == []


def test_over_cap_lowers_ceiling_and_remuxes(monkeypatch, tmp_path):
    calls, wav = _setup(monkeypatch, tmp_path, [0.0, -1.3])
    peaks = A.mux_peak_safe(tmp_path / "s.mp4", wav, tmp_path / "o.mp4", tp_max=-1.0)
    assert peaks == [0.0, -1.3]
    assert calls["mux"] == 2
    assert calls["ceil"] == [A.TRUE_PEAK - 1.5]
    assert wav.exists() and not (tmp_path / "m_tp.wav").exists()


def test_stops_after_tries(monkeypatch, tmp_path):
    calls, wav = _setup(monkeypatch, tmp_path, [0.0, -0.5, -0.8])
    peaks = A.mux_peak_safe(tmp_path / "s.mp4", wav, tmp_path / "o.mp4", tp_max=-1.0, tries=2)
    assert peaks == [0.0, -0.5, -0.8] and calls["mux"] == 3
    assert calls["ceil"] == [A.TRUE_PEAK - 1.5, A.TRUE_PEAK - 1.5 - 1.0]

"""stt_takes: dừng sớm, tắt bằng STT_EARLY=0, số luồng mặc định; pick bỏ qua take chưa nghe. Không mạng, không Whisper."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))

import stt_takes  # noqa: E402
import take_score  # noqa: E402


class FakeNz:
    def normalize(self, t):
        return t


ROWS = [
    {"key": "a", "ch": "c", "text": "xin chào các bạn", "files": ["a0", "a1", "a2"]},
    {"key": "b", "ch": "c", "text": "năm mươi bảy người", "files": ["b0", "b1", "b2"]},
]
HEARD = {"a0": "xin chào các bạn", "a1": "x", "a2": "x",
         "b0": "hai mươi bảy người", "b1": "năm mươi bảy người", "b2": "năm mươi bảy người"}


def run(early):
    calls = []

    def tr(f):
        calls.append(f)
        return HEARD[f]
    hyp = {}
    stt_takes.transcribe_all(ROWS, hyp, tr, lambda h: None, nz=FakeNz(), early=early, log=lambda s: None)
    return calls, hyp


def test_early_stop_skips_takes():
    calls, hyp = run(0.02)
    assert calls == ["a0", "b0", "b1"]      # a: bản 0 đã sạch -> bỏ a1,a2; b: bản 1 sạch -> bỏ b2
    assert "a1" not in hyp and "b2" not in hyp


def test_early_disabled():
    calls, _ = run(0)
    assert len(calls) == 6


def test_resume_reuses_existing():
    calls = []
    hyp = {"a0": HEARD["a0"]}
    stt_takes.transcribe_all(ROWS, hyp, lambda f: calls.append(f) or HEARD[f], lambda h: None,
                             nz=FakeNz(), early=0.02, log=lambda s: None)
    assert "a0" not in calls and "a1" not in calls


def test_best_error_missing_transcripts():
    assert take_score.best_error(ROWS[0], {}, FakeNz()) is None
    assert take_score.best_error(ROWS[0], {"a1": "x"}, FakeNz()) > 0.5


def test_no_normalizer_means_no_early_stop():
    calls = []
    stt_takes.transcribe_all(ROWS, {}, lambda f: calls.append(f) or HEARD[f], lambda h: None,
                             nz=None, early=0.02, log=lambda s: None)
    assert len(calls) == 6


def test_threads_default_and_override(monkeypatch):
    monkeypatch.delenv("STT_THREADS", raising=False)
    assert stt_takes.get_threads() == 6
    monkeypatch.setenv("STT_THREADS", "3")
    assert stt_takes.get_threads() == 3


def test_early_env(monkeypatch):
    monkeypatch.delenv("STT_EARLY", raising=False)
    assert stt_takes.get_early() == 0.02
    monkeypatch.setenv("STT_EARLY", "0")
    assert stt_takes.get_early() == 0


def test_tune_process_never_raises():
    assert stt_takes.tune_process() in (True, False)


def test_do_pick_handles_missing_transcripts(tmp_path, monkeypatch):
    import json
    import types
    bl = pytest_import_build_long()
    cache = tmp_path / "tts"
    cache.mkdir()
    (cache / "takes.json").write_text(json.dumps(ROWS), encoding="utf-8")
    (cache / "transcripts.json").write_text(json.dumps({"a0": HEARD["a0"], "b0": HEARD["b0"], "b1": HEARD["b1"]}), encoding="utf-8")
    monkeypatch.setitem(sys.modules, "soundfile", types.SimpleNamespace(info=lambda p: types.SimpleNamespace(duration=1.0)))
    pn = types.ModuleType("vieneu_utils.phonemize_text")
    pn.PuncNormalizer = FakeNz
    monkeypatch.setitem(sys.modules, "vieneu_utils", types.ModuleType("vieneu_utils"))
    monkeypatch.setitem(sys.modules, "vieneu_utils.phonemize_text", pn)
    monkeypatch.setattr(bl, "load", lambda topic: (None, None, tmp_path))
    bl.do_pick("x")
    picks = json.loads((cache / "picks.json").read_text(encoding="utf-8"))
    assert picks == {"a": 0, "b": 1}


def pytest_import_build_long():
    import build_long
    return build_long

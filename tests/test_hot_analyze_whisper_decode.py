import shutil
import subprocess
import types

import numpy as np
import pytest

from tools.hot_analyze import script as S


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="cần ffmpeg")
def test_load_pcm16k_ra_mang_float(tmp_path):
    wav = tmp_path / "a.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                    "-ar", "44100", "-ac", "2", str(wav)], check=True)
    a = S.load_pcm16k(str(wav))
    assert a.dtype == np.float32 and abs(len(a) - 16000) < 400 and np.abs(a).max() <= 1.0


def test_transcribe_dua_mang_khong_dua_duong_dan(monkeypatch, tmp_path):
    seen = {}

    class FakeModel:
        def __init__(self, *a, **k):
            pass

        def transcribe(self, audio, **k):
            seen["audio"] = audio
            return iter([types.SimpleNamespace(start=0.0, end=1.0, text=" xin chào ")]), None

    monkeypatch.setattr(S, "optional_import", lambda n: types.SimpleNamespace(WhisperModel=FakeModel) if n == "faster_whisper" else np)
    monkeypatch.setattr(S, "load_pcm16k", lambda p: np.zeros(16000, dtype=np.float32))
    S._MODEL.clear()
    out = S.transcribe(str(tmp_path / "x.wav"))
    assert isinstance(seen["audio"], np.ndarray)
    assert out == [{"start": 0.0, "end": 1.0, "text": "xin chào"}]

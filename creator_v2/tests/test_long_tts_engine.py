"""spec "tts_engine": Long mới đọc bằng engine trong tts_core; vắng khoá = khoá cache và đường đọc y như cũ."""
import hashlib
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT / "motion" / "stier")]
import build_long as BL  # noqa: E402

ENGINE = "vieneu-3.9.1-fp32"


class Fake:
    sample_rate = 48_000

    def __init__(self):
        self.calls = []

    def get_preset_voice(self, name):
        return {"voice": name, "codes": name}

    def infer(self, text, voice, temperature, seed=None):
        self.calls.append((text, voice["voice"], temperature, seed))
        return np.full(4800, 0.1, dtype="float32")


def test_no_engine_keeps_old_key(monkeypatch):
    monkeypatch.setattr(BL, "TTS_ENGINE", None)
    assert BL._key("Xin chào.", 2, "Anh Khôi") == hashlib.sha1("Anh Khôi|Xin chào.|t2".encode()).hexdigest()[:16]


def test_engine_changes_key_and_fingerprint(monkeypatch):
    monkeypatch.setattr(BL, "TTS_ENGINE", None)
    old, fp = BL._key("Xin chào.", 0, "Anh Khôi"), BL.lines_fingerprint(["Xin chào."])
    monkeypatch.setattr(BL, "TTS_ENGINE", ENGINE)
    assert BL._key("Xin chào.", 0, "Anh Khôi") != old and BL.lines_fingerprint(["Xin chào."]) != fp


def test_resolve_engine():
    assert BL._resolve_engine({}) is None
    assert BL._resolve_engine({"tts_engine": "vieneu-3.8.3"}) is None
    assert BL._resolve_engine({"tts_engine": ENGINE}) == ENGINE
    with pytest.raises(ValueError):
        BL._resolve_engine({"tts_engine": "vieneu-9"})
    with pytest.raises(ValueError):
        BL._resolve_engine({"engine_id": ENGINE})       # khoá của plan FS/BUD, viết nhầm chỗ


def test_tts_line_uses_engine_one_seed_per_take(monkeypatch, tmp_path):
    fake = Fake()
    client = BL._tts_core()[0]
    monkeypatch.setattr(client, "get", lambda eid: fake)
    monkeypatch.setattr(BL, "TTS_ENGINE", ENGINE)
    for take in (0, 2):
        BL.tts_line("Xin chào.", tmp_path, take, "Ngọc Huyền")
    BL.tts_line("Xin chào.", tmp_path, 0, "Ngọc Huyền")     # lần hai lấy cache
    assert fake.calls == [("Xin chào.", "Ngọc Huyền", 0.8, 1), ("Xin chào.", "Ngọc Huyền", 0.8, 3)]
    assert len(list(tmp_path.glob("*.wav"))) == 2


def test_wrong_sample_rate_stops(monkeypatch, tmp_path):
    fake = Fake()
    fake.sample_rate = 24_000
    monkeypatch.setattr(BL._tts_core()[0], "get", lambda eid: fake)
    monkeypatch.setattr(BL, "TTS_ENGINE", ENGINE)
    with pytest.raises(SystemExit):
        BL.tts_line("Xin chào.", tmp_path, 0, "Anh Khôi")

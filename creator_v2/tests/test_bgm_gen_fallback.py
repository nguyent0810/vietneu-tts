"""Hết bài hợp lệ trong thư viện -> resolve_bgm / repick_bgm tự soạn nhạc (gen:<mood>:<topic>:<ô>); thư viện còn bài thì vẫn ưu tiên."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion"), str(ROOT)]
import variety as V  # noqa: E402
from bgm import gen  # noqa: E402


@pytest.fixture
def env(tmp_path, monkeypatch):
    lib = tmp_path / "music"          # chưa tạo: giả lập máy dựng không có output/music
    monkeypatch.setattr(V, "LIB", lib)
    monkeypatch.setattr(V, "GEN_SECONDS", 20)
    monkeypatch.setattr(gen, "engine_for", lambda engine="auto": "synth")
    monkeypatch.setattr(V, "ledger", lambda: [])
    monkeypatch.setattr(V, "_picks_path", lambda t: tmp_path / f"picks_{t}.json")
    cat = {"tracks": {}}
    monkeypatch.setattr(V, "catalog", lambda: cat)
    return tmp_path, lib, cat


def chs():
    return [("ch01", {"bgm": {"mood": "tense"}})]


def run(topic, tmp):
    c = chs()
    V.resolve_bgm(topic, {"channel": "MIM"}, c, tmp / f"od_{topic}")
    return c[0][1]["bgm"]["file"]


def test_exhausted_library_composes(env, capsys):
    tmp, lib, _ = env
    f = run("tA", tmp)
    assert V.is_generated(f) and (lib / f).exists() and (tmp / "od_tA" / "bgm" / f).exists()
    assert "soạn nhạc mới" in capsys.readouterr().out
    assert json.loads((tmp / "picks_tA.json").read_text(encoding="utf-8"))["ch01.0"] == f


def test_deterministic_and_distinct(env):
    tmp, _, _ = env
    a = run("tA", tmp)
    (tmp / "picks_tA.json").unlink()
    assert run("tA", tmp) == a
    assert run("tB", tmp) != a


def test_library_preferred_when_valid(env):
    tmp, lib, cat = env
    lib.mkdir()
    (lib / "x.mp3").write_bytes(b"a")
    cat["tracks"]["x"] = {"file": "x.mp3", "mood": ["tense"], "channel": "MIM"}
    assert run("tA", tmp) == "x.mp3"


def test_repick_stuck_becomes_gen(env):
    tmp, lib, cat = env
    lib.mkdir()
    (lib / "x.mp3").write_bytes(b"a")
    cat["tracks"]["x"] = {"file": "x.mp3", "mood": ["tense"], "channel": "MIM"}
    (tmp / "picks_tA.json").write_text(json.dumps({"ch01.0": "x.mp3"}), encoding="utf-8")
    cat["tracks"].clear()          # thư viện cạn sau khi đã chọn
    changes, stuck = V.repick_bgm("tA", {"channel": "MIM"}, chs(), tmp / "od", {"x"})
    assert not stuck and len(changes) == 1 and V.is_generated(changes[0][2])

"""final --check-variety: lặp NHẠC tự chọn lại bài (resolve_bgm) rồi audit lại; lặp look hoặc cạn bài vẫn dừng."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT / "motion" / "stier"), str(ROOT),
                str(ROOT / "scripts")]
import build_long as bl  # noqa: E402
import variety as V  # noqa: E402

NAMES = ["old", "fresh", "fresh2"]


def rows(uses, look="noir"):
    return [{"topic": f"t{i}", "channel": "MIM", "date": f"2026-01-{i + 1:02d}", "bgm": u, "look": look} for i, u in enumerate(uses)]


@pytest.fixture
def env(tmp_path, monkeypatch):
    lib = tmp_path / "music"
    lib.mkdir()
    for n in NAMES:
        (lib / f"{n}.mp3").write_bytes(b"a")
    state = {"hist": rows([[]] * 6 + [["old"]])}
    monkeypatch.setattr(V, "LIB", lib)
    monkeypatch.setattr(V, "ledger", lambda: state["hist"])
    monkeypatch.setattr(V, "catalog", lambda: {"tracks": {n: {"file": f"{n}.mp3", "mood": ["calm"], "channel": "MIM"} for n in NAMES}})
    monkeypatch.setattr(V, "_picks_path", lambda t: tmp_path / "picks.json")
    (tmp_path / "picks.json").write_text(json.dumps({"ch01.0": "old.mp3"}), encoding="utf-8")
    spec = {"channel": "MIM", "theme": "lab"}
    chs = [("ch01", {"bgm": {"mood": "calm"}})]
    monkeypatch.setattr(V, "profile", lambda t: {"topic": t, "channel": "MIM", "theme": "", "look": state.get("look", "classic"),
                                                 "bgm": sorted({Path(v).stem for v in V._picks(t).values()})})
    calls = []
    monkeypatch.setattr(bl, "do_html", lambda t, only=None, **kw: calls.append(only))
    monkeypatch.setattr(bl, "load", lambda t: (spec, [("ch01", {"bgm": {"mood": "calm"}})], tmp_path / "out"))
    return SimpleNamespace_(tmp_path, state, spec, chs, calls)


class SimpleNamespace_:
    def __init__(self, tmp, state, spec, chs, calls):
        self.tmp, self.state, self.spec, self.chs, self.calls = tmp, state, spec, chs, calls

    def picks(self):
        return json.loads((self.tmp / "picks.json").read_text(encoding="utf-8"))


def test_music_repeat_is_repicked_and_passes(env, capsys):
    bl._final_variety_gate("new", env.spec, env.chs, env.tmp / "out")
    assert env.picks()["ch01.0"] in ("fresh.mp3", "fresh2.mp3")
    assert env.calls == [["ch01"]]                       # trộn lại tiếng đúng chương đổi nhạc
    assert "old -> " in capsys.readouterr().out


def test_look_repeat_still_stops(env):
    env.state["hist"] = rows([[]] * 7)
    env.state["hist"][-1]["look"] = "classic"
    with pytest.raises(SystemExit, match="look 'classic'"):
        bl._final_variety_gate("new", env.spec, env.chs, env.tmp / "out")
    assert env.calls == []


def test_music_and_look_together_stops_without_repick(env):
    env.state["hist"][-1]["look"] = "classic"
    with pytest.raises(SystemExit, match="variety audit"):
        bl._final_variety_gate("new", env.spec, env.chs, env.tmp / "out")
    assert env.picks()["ch01.0"] == "old.mp3"


def test_exhausted_library_composes_new_track(env, monkeypatch, capsys):
    monkeypatch.setattr(V, "GEN_SECONDS", 20)
    env.state["hist"] = rows([[]] * 6 + [["old", "fresh", "fresh2"]])
    bl._final_variety_gate("new", env.spec, env.chs, env.tmp / "out")
    assert V.is_generated(env.picks()["ch01.0"])
    assert env.calls == [["ch01"]]
    assert "soạn nhạc mới" in capsys.readouterr().out


def test_allow_repeat_skips_repick(env):
    bl._final_variety_gate("new", env.spec, env.chs, env.tmp / "out", allow_repeat=True)
    assert env.picks()["ch01.0"] == "old.mp3" and env.calls == []

"""#901: `photo` + `draw` (đóng băng rồi vẽ đè) và `question` variant `guess` (đoán trước, lật sau): ghi tay, mặc định tắt."""
import shutil
import subprocess
from pathlib import Path

import pytest

from motion.long import build_long as b
from motion.long import scene_kit as kit
from motion.long import scene_params as sp
import autosplit          # build_long đã thêm motion/long vào sys.path
import cinematic_v3
import floor
import sfx_long

JS = Path(__file__).resolve().parents[1] / "motion" / "hf" / "assets" / "engine" / "casewide.js"
OPTS = ["23 đồng", "10 đồng", "Chưa tới 3"]


def draw_scene(**k):
    s = kit.photo("anh", draw=[kit.mark_circle(0.6, 0.4, 0.07, 2.0, label="Người cầm đầu"), kit.mark_dim(2.0)], **k)
    return {**s, "t0": 0.0, "t1": 8.0}


def guess_scene(**k):
    return {**kit.guess("Lãi ròng mấy đồng?", OPTS, 2, answer_at=6.0), "t0": 0.0, "t1": 8.0, **k}


def errs(scenes):
    return sp.validate_topic([("ch01", scenes)], None, check_unused=False)["errors"]


# ---------- kit + params ----------
def test_kit_builds_valid_scenes():
    d = [kit.mark_circle(0.6, 0.4, 0.07, 1.0), kit.mark_arrow((0.2, 0.8), (0.55, 0.45), 2.0, label="Hướng này"), kit.mark_dim(1.0),
         kit.mark_label(0.3, 0.2, "19 tỷ công tắc", 3.0), kit.mark_ruler((0.1, 0.9), (0.9, 0.9), "300 mm", 4.0), kit.mark_number(1, 0.2, 0.3, 5.0, label="Tiền hàng")]
    assert [x["k"] for x in d] == ["circle", "arrow", "dim", "label", "ruler", "number"]
    assert errs([{**kit.photo("anh", draw=d), "t0": 0.0, "t1": 8.0}]) == []
    g = guess_scene()
    assert g["type"] == "question" and g["variant"] == "guess" and g["answerAt"] == 6.0 and g["count"] == 3
    assert errs([g]) == []


@pytest.mark.parametrize("draw", [
    [], "circle", [{"k": "box", "at": 1}], [{"k": "circle", "x": 1.4, "y": 0.5, "r": 0.1, "at": 1}],
    [{"k": "circle", "x": 0.5, "y": 0.5, "at": 1}], [{"k": "circle", "x": 0.5, "y": 0.5, "r": 0.1}],
    [{"k": "arrow", "from": [0.1], "to": [0.5, 0.5], "at": 1}], [{"k": "label", "x": 0.5, "y": 0.5, "at": 1}],
    [{"k": "ruler", "from": [0.1, 0.5], "to": [0.9, 0.5], "at": 1}], [{"k": "number", "x": 0.5, "y": 0.5, "at": 1}],
    [{"k": "dim", "at": 1}], [{"k": "circle", "x": 0.5, "y": 0.5, "r": 0.1, "at": 9.5}]])
def test_bad_draw_rejected(draw):
    assert errs([{"type": "photo", "img": "a", "draw": draw, "t0": 0.0, "t1": 8.0}])


def test_draw_rejects_incompatible_layouts():
    for extra in ({"layout": "triptych", "imgs": ["a", "b"]}, {"layout": "parallax"}, {"kin": [{"text": "A", "at": 1}]}):
        assert errs([draw_scene(**extra)]), extra


@pytest.mark.parametrize("change", [
    {"options": ["một"]}, {"options": list("abcde")}, {"answer": 3}, {"answer": None}, {"count": 0}, {"answerAt": 7.9},
    {"answerAt": 2.0}])
def test_bad_guess_rejected(change):
    assert errs([guess_scene(**change)])


def test_answer_must_be_revealed():
    held = guess_scene()
    del held["answerAt"]
    assert any("không lật" in e for e in errs([held]))
    later = guess_scene(t0=8.0, t1=16.0, answerAt=14.0)
    assert errs([held, later]) == []
    assert errs([later | {"t0": 0.0, "t1": 8.0, "answerAt": 6.0}, held | {"t0": 8.0, "t1": 16.0}])   # lật trước cảnh hỏi không tính


def test_old_question_keys_stay_clean():
    assert errs([{"type": "question", "text": "Vì sao?", "t0": 0.0, "t1": 5.0}]) == []


def test_long_scene_allowed_as_card():
    assert errs([draw_scene() | {"t1": 11.5}]) == []
    assert errs([guess_scene(t1=11.5)]) == []
    assert errs([{"type": "photo", "img": "a", "t0": 0.0, "t1": 11.5}])


# ---------- không đổi gì khi không khai ----------
def test_not_auto_assigned():
    assert "guess" not in b.QUESTION_VARIANTS
    assert "answerAt" in b.BLD.ANCHORS


def test_autosplit_keeps_draw_and_guess_whole():
    lines = [{"start": 0.0, "end": 12.0, "words": [{"w": f"w{i},", "t": i * 0.5} for i in range(24)]}]
    for s in (draw_scene(), guess_scene()):
        s = {k: v for k, v in s.items() if k not in ("t0", "t1")} | {"at": 0, "vid": "v"}
        out, n = autosplit.apply([s], lines, 11.0, float)
        assert out == [s] and n == {}
    plain = {"type": "photo", "img": "a", "at": 0}
    assert len(autosplit.apply([plain], lines, 11.0, float)[0]) == 2


def test_merge_short_never_drops_marks():
    scenes = [{"type": "photo", "img": "a", "at": 0}, {"type": "photo", "img": "b", "at": 5.0, "draw": [kit.mark_label(0.5, 0.5, "x", 5.2)]},
              {"type": "photo", "img": "c", "at": 6.0}]
    out, _log, unresolved = autosplit.merge_short(scenes, [], 12.0, float)
    assert [s["img"] for s in out] == ["a", "b", "c"] and unresolved


def test_no_depth_layer_under_marks():
    imgs = {"anh": {"w": 1920, "h": 1080}}
    assert cinematic_v3.depth_candidates([draw_scene()], imgs) == []
    assert cinematic_v3.depth_candidates([{"type": "photo", "img": "anh"}], imgs) == [0]


def test_visual_mix_kinds():
    ch = [("ch01", {"lines": ["một hai ba bốn năm sáu bảy tám chín mười " * 3], "scenes": [
        {"type": "question", "variant": "guess", "text": "a", "vid": "v"}, {"type": "question", "text": "b", "at": [0, "ba"], "vid": "v"},
        {"type": "photo", "img": "x", "at": [0, "sáu"], "draw": []}]})]
    kinds = [s["kind"] for s in floor.visual_mix_scenes(ch)]
    assert kinds == ["quiz", "question", "photo"]
    assert "quiz" not in floor.visual_mix.TEXT_KINDS


def test_sfx_events(tmp_path, monkeypatch):
    heard = []
    monkeypatch.setattr(sfx_long.NoirMix, "put", lambda self, t, *a, **k: heard.append(round(float(t), 2)))

    def times(scene):
        heard.clear()
        sfx_long.build({"dur": 8.0, "scenes": [scene]}, tmp_path / "s.wav")
        return set(heard)

    assert {3.0, 4.0, 5.0, 6.0} <= times(guess_scene())
    assert 2.0 in times(draw_scene())
    assert times({"type": "question", "text": "a", "t0": 0.0, "t1": 8.0}) == set()


def test_engine_blocks():
    src = JS.read_text(encoding="utf-8")
    block = src[src.index("/* ---- draw:"):src.index("/* ---- hết draw")] + src[src.index("QV.guess"):src.index("/* ---- hết guess")]
    assert "Math.random" not in block and "Date.now" not in block and "tl.call" not in block


@pytest.mark.skipif(not shutil.which("node"), reason="cần node")
def test_js_syntax():
    assert subprocess.run(["node", "--check", str(JS)], capture_output=True).returncode == 0

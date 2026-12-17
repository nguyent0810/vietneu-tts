"""#876 đợt B: scene_kit sinh cảnh hợp lệ (scene_params) cho từng hàm; 4 cảnh mới compare/doc/stat/list có trong engine."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motion" / "long"))
sys.path.insert(0, str(ROOT))
import scene_kit as K  # noqa: E402
import scene_params as SP  # noqa: E402

IMGS = {"a": {}, "b": {}}

CASES = {
    "photo": lambda: K.photo("a", cam="push_in", kin=[("X", 1.0, "acc")], fx="fog", transition_in="whip"),
    "broll": lambda: K.broll("night", kin=[("X", 1.0)]),
    "pano": lambda: K.pano("a", [(0.1, 1.0), (0.9, 9.0)], cam="push_in"),
    "escape": lambda: K.escape("a", head="X", push={"s": 1.3}, push_at=1.0),
    "zoom": lambda: K.zoom("a", dive=0.8),
    "doc": lambda: K.doc("a", [(0.5, 0.2, 1.8, 1.0), (0.5, 0.6, 1.8, 3.0)], marks=[(0.1, 0.2, 0.5, 0.05, 1.0)]),
    "split": lambda: K.split("T", ("a", "A"), ("b", "B")),
    "kinetic": lambda: K.kinetic([("A", 1.0, "acc"), ("B", 2.0)]),
    "slam": lambda: K.slam("X", sub="y"),
    "question": lambda: K.question("X?"),
    "chapter": lambda: K.chapter(1, "CHƯƠNG 1", "T", "s", pool="night"),
    "quote": lambda: K.quote("X", by="Y"),
    "glass": lambda: K.glass("X *y*", bg="a", k_label="K"),
    "counter": lambda: K.counter(1995, "night", "NĂM"),
    "stat": lambda: K.stat(72, "PHẦN TRĂM", suffix="%", ring=0.72),
    "date": lambda: K.date("X", "01/01/2000", pool="night", group_at=[1, 2, 3]),
    "calendar": lambda: K.calendar([1, 1, 2000], 5, 6.0, label="NGÀY"),
    "timeline": lambda: K.timeline([("1990", "a", 1.0), ("1991", "b", 2.0)], variant="rail"),
    "ledger": lambda: K.ledger("T", [("a", "1", 1.0), ("b", "2")], total=("c", "3", 3.0)),
    "bars": lambda: K.bars("T", "tr", [("a", 1, "x", 1.0), ("b", 2, "y")]),
    "myth": lambda: K.myth("sai", "đúng", variant="split"),
    "source": lambda: K.source("S", "R", "snip", variant="scan"),
    "file": lambda: K.file_card("K", "N", rows=[("a", "b", 1.0)]),
    "org": lambda: K.org(("R", "r"), [("A", "a", 1.0), ("B", "b")]),
    "map": lambda: K.map_("vn", [("A", 1.0), ("B", 2.0)], route=["A", "B"]),
    "compare": lambda: K.compare({"title": "A", "badge": "1"}, {"title": "B"}, title="T"),
    "list": lambda: K.list_([("a", 1.0), ("b", 2.0)], title="T", how="stack"),
    "woodcut": lambda: K.woodcut("A · B", motif="house"),
    "papercut": lambda: K.papercut("pagoda", text="X", time="night"),
    "oneline": lambda: K.oneline([{"motif": "lotus"}, {"motif": "mountain"}]),
    "film16": lambda: K.film16("T", kicker="K", year=1962, leader=True),
    "blueprint": lambda: K.blueprint(scene="house", title="T"),
    "pencil": lambda: K.pencil("pagoda", title="T"),
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_function_makes_valid_scene(name):
    s = CASES[name]()
    assert s["type"] == (name if name not in ("file", "map") else {"file": "file", "map": "map"}[name])
    errs = [e for e in K.check([s], IMGS) if not e.startswith("spec.imgs")]   # ảnh khai thừa không phải lỗi của hàm
    assert errs == [], errs


def test_chart_scenes_have_type_only():
    for s in (K.candles([["2026-01-02", 1, 2, 0.5, 1.5, 10]]), K.race(["a", "b"], [{"label": "x", "vals": [0, 1]}], abs_=True),
              K.waterfall({"k": "a", "v": 10}, [{"k": "b", "v": -3, "at": 1.0}], end={"k": "c", "at": 2.0})):
        assert s["type"] in ("candles", "race", "waterfall")
        assert K.check([s]) == []   # không khoá lạ; chỉ cảnh báo vì thuộc theme chart


def test_transition_in_and_validation():
    assert K.transition_in(K.photo("a"), "dip_black")["transition_in"] == "dip_black"
    assert any("transition_in" in e for e in K.check([K.transition_in(K.photo("a"), "bad")], IMGS))
    with pytest.raises(ValueError):
        K.pano("a", [(0.1, 1.0)])
    with pytest.raises(ValueError):
        K.style("nope")


def test_new_types_validated():
    assert K.check([{"type": "list", "items": [{"text": str(i)} for i in range(7)]}])
    assert K.check([{"type": "list", "items": [{"text": "a"}], "how": "zig"}])
    assert K.check([{"type": "compare", "left": {"title": "a"}}])
    assert K.check([{"type": "stat", "label": "x"}])
    assert K.check([{"type": "doc", "img": "a", "moves": [{"x": 0.5}]}], IMGS)
    assert K.check([{"type": "stat", "value": 5, "label": "x", "colour": 1}])


def test_engine_registers_new_scenes_only_as_named_functions():
    js = (ROOT / "motion" / "hf" / "assets" / "engine" / "casewide.js").read_text(encoding="utf-8")
    for t in ("compare", "stat", "list", "doc"):
        assert f"B.{t} = (s, d)" in js
    css = (ROOT / "motion" / "hf" / "assets" / "engine" / "casewide.css").read_text(encoding="utf-8")
    for c in (".cmpc", ".stt", ".lsti", ".docp"):
        assert c in css


def test_old_gen_scenes_untouched_api():
    import scenekit
    assert scenekit.sc("photo", None, img="a")["type"] == "photo"


def test_ledger_register_tape_uses_theme_ink_not_fixed_dark():
    """Theme tối (MIM/CK) đặt --paper là nền tối: chữ băng máy tính tiền phải theo --ink, không cố định #1f1a15."""
    from pathlib import Path
    js = (Path(__file__).resolve().parents[1] / "motion" / "hf" / "assets" / "engine" / "casewide.js").read_text(encoding="utf-8")
    seg = js[js.index("LGV.register = "):js.index("LGV.notebook = ")]
    tape = next(ln for ln in seg.splitlines() if "const tape = abs(" in ln)
    assert 'color: "var(--ink)"' in tape and "#1f1a15" not in tape
    assert "#1f1a15" not in seg

"""#733: 3 cảnh tuỳ chọn escape / glass / zoom: chỉ bật khi spec ghi type, không đụng cảnh có sẵn."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "stier"), str(ROOT / "motion")]
import build  # noqa: E402

_SPEC = importlib.util.spec_from_file_location("scene_params_fx", ROOT / "motion" / "long" / "scene_params.py")
scene_params = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(scene_params)

NEW = ("escape", "glass", "zoom")


def test_short_schema_requires_cut_for_escape():
    spec = {"imgs": {"a": "local:x.jpg"}, "scenes": [{"type": "escape", "img": "a"}]}
    errs = build.scene_schema_errors(spec)
    assert any("spec.cuts" in e for e in errs)
    spec["cuts"] = {"a": "local:x.png"}
    assert build.scene_schema_errors(spec) == []


def test_short_schema_required_fields():
    spec = {"scenes": [{"type": "glass"}, {"at": 1, "type": "zoom"}]}
    errs = build.scene_schema_errors(spec)
    assert any("glass" in e and "text" in e for e in errs)
    assert any("zoom" in e and "img" in e for e in errs)


def test_new_types_counted_as_media():
    for t in NEW:
        assert build.MODE[t] == "M"


def test_anchor_names_registered():
    assert {"pushAt", "panelAt", "textAt"} <= build.ANCHORS


def test_long_scene_keys_declared_and_validated():
    for t in NEW:
        assert t in scene_params.SCENE_KEYS
    ok = {"type": "escape", "img": "a", "push": {"s": 1.3}, "pushAt": 1.0, "head": "X", "t0": 0, "t1": 5}
    bad = {"type": "glass", "text": "x", "colour": "red", "t0": 0, "t1": 5}
    res = scene_params.validate_topic([("ch00", [ok, bad])], {"a": "f"}, "lab")
    assert any("colour" in e for e in res["errors"])
    assert not any("push" in e or "pushAt" in e for e in res["errors"])


def test_engines_register_new_types_only_as_named_scene_functions():
    for name in ("casefile.js", "casewide.js"):
        js = (ROOT / "motion" / "hf" / "assets" / "engine" / name).read_text(encoding="utf-8")
        for t in NEW:
            assert f"B.{t} = (s, d)" in js

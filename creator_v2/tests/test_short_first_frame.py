"""Short: the first scene (t0 = 0) is the feed frame, so no number there may still be running.
Photo labels written as a plain string must never draw "undefined"."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "stier"), str(ROOT / "motion")]
import build  # noqa: E402

HARNESS = ROOT / "tests" / "fixtures" / "run_casefile.cjs"
ENGINE = ROOT / "motion" / "hf" / "assets" / "engine"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node not installed")


def run_engine(*scenes):
    case = {"slug": "t", "dur": 4.0 * len(scenes), "theme": {}, "look": {}, "lines": [], "acc": [], "kicker": "K",
            "imgs": {"a": {"src": "a.jpg", "w": 800, "h": 1000}},
            "scenes": [{**s, "t0": 4.0 * i, "t1": 4.0 * (i + 1)} for i, s in enumerate(scenes)]}
    res = subprocess.run([NODE, str(HARNESS), str(ENGINE), json.dumps(case)],
                         capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr[-2000:]
    return json.loads(res.stdout)


def counter(t0, **extra):
    return {"type": "counter", "to": 25, "from": 3, "suffix": " MỤC", "at": t0 + 0.1, "until": t0 + 1.7, **extra}


VARIANTS = [None, "stack", "ring", "odometer"]


def moved(out, ids):
    return [t for t in out["tweens"] if t["id"] in ids]


def parts(out, variant, scene):
    """(nodes carrying the digits, their ids) for one counter scene."""
    mine = [n for n in out["nodes"] if n["scene"] == scene]
    if variant in (None, "ring"):
        found = [n for n in mine if "count" in n["cls"].split()]
    elif variant == "stack":
        found = [n for n in mine if n["text"] in ("2", "5")]
    else:   # odometer: one reel per digit, ten cells each
        reels = {n["parent"] for n in mine if n["parent"] is not None}
        found = [n for n in mine if sum(c["parent"] == n["id"] for c in mine) == 10 and n["id"] in reels]
    assert found
    return found, {n["id"] for n in found}


@needs_node
@pytest.mark.parametrize("variant", VARIANTS)
def test_counter_in_first_scene_is_still_at_final_number(variant):
    extra = {"variant": variant} if variant else {}
    out = run_engine(counter(0.0, **extra))
    found, ids = parts(out, variant, 0)
    assert [r for r in out["running"] if r["text"] != "25 MỤC"] == []
    assert moved(out, ids) == []
    if variant in (None, "ring"):
        assert found[0]["text"] == "25 MỤC"
    elif variant == "stack":
        assert [n["text"] for n in found] == ["2", "5"] and all(n["opacity"] == 1 for n in found)
        unit = next(n for n in out["nodes"] if n["text"] == "MỤC")
        assert unit["opacity"] != 0 and moved(out, {unit["id"]}) == []
    else:
        assert len(found) == 2 and all(n["y"] < 0 for n in found)   # rolled to the last cell


@needs_node
@pytest.mark.parametrize("variant", VARIANTS)
def test_counter_in_later_scene_still_animates(variant):
    extra = {"variant": variant} if variant else {}
    out = run_engine({"type": "question", "text": "?"}, counter(4.0, **extra))
    _, ids = parts(out, variant, 1)
    if variant in (None, "ring"):
        assert any(r["text"] == "3 MỤC" for r in out["running"])
    else:
        assert moved(out, ids)


def date(t0, **extra):
    return {"type": "date", "date": "21.08.1911", "groupAt": [t0 + 0.35, t0 + 0.65, t0 + 0.95], **extra}


@needs_node
def test_date_reel_in_first_scene_does_not_roll():
    out = run_engine(date(0.0))
    reels = [n for n in out["nodes"] if n["cls"] == "reel"]
    row = next(n for n in out["nodes"] if n["cls"] == "date")
    assert len(reels) == 8 and all(n["y"] == -9 * 176 for n in reels)
    assert moved(out, {row["id"], *(n["id"] for n in reels)}) == []
    later = run_engine({"type": "question", "text": "?"}, date(4.0))
    assert moved(later, {n["id"] for n in later["nodes"] if n["cls"] == "reel"})


@needs_node
def test_date_tearcal_in_first_scene_shows_only_the_real_date():
    out = run_engine(date(0.0, variant="tearcal"))
    pages = [n["text"] for n in out["nodes"] if n["text"].isdigit()]
    assert pages == ["21", "08", "1911"]
    later = run_engine({"type": "question", "text": "?"}, date(4.0, variant="tearcal"))
    assert len([n for n in later["nodes"] if n["text"].isdigit()]) == 12


@needs_node
def test_date_typed_in_first_scene_is_already_typed():
    out = run_engine(date(0.0, variant="typed"))
    digits = [n for n in out["nodes"] if n["text"].isdigit()]
    assert len(digits) == 8 and all(n["opacity"] == 1 for n in digits)
    assert moved(out, {n["id"] for n in digits}) == []


@needs_node
@pytest.mark.parametrize("variant", [None, "polaroid", "halfsplit", "stampcrop"])
@pytest.mark.parametrize("label", ["PARIS 1911", {"at": 1.0}])
def test_engine_never_draws_undefined_for_photo_label(variant, label):
    out = run_engine({"type": "photo", "img": "a", "label": label, **({"variant": variant} if variant else {})})
    texts = [n["text"] for n in out["nodes"]]
    assert not any("undefined" in t for t in texts)
    if isinstance(label, str):
        assert "PARIS 1911" in texts


@needs_node
def test_engine_crowd_string_label():
    out = run_engine({"type": "crowd", "label": "ĐÁM ĐÔNG"})
    texts = [n["text"] for n in out["nodes"]]
    assert "ĐÁM ĐÔNG" in texts and "undefined" not in texts


@pytest.mark.parametrize("ty", ["photo", "crowd"])
def test_plan_turns_string_label_into_object(ty):
    spec = {"scenes": [{"type": ty, "img": "a", "label": "PARIS 1911"}]}
    scene = build.plan(spec, [], 6.0)[0]
    assert scene["label"]["text"] == "PARIS 1911" and isinstance(scene["label"]["at"], float)


def test_preflight_warns_with_correct_form_and_does_not_block():
    spec = {"scenes": [{"type": "photo", "img": "a", "label": "PARIS 1911"}]}
    assert build.scene_schema_errors(spec) == []
    warnings = build.scene_schema_warnings(spec)
    assert any('{"text"' in w and '"at"' in w for w in warnings)

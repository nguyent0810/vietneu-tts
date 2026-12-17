"""Biến thể hiển thị cảnh Short (#885 đợt 1): motion/stier/variants.py."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "stier"))
import variants as v  # noqa: E402

OLD = {"short-cu"}
SRC = (Path(__file__).resolve().parents[1] / "motion" / "hf" / "assets" / "engine" / "casefile.js").read_text(encoding="utf-8")


def spec(n=4, **kw):
    sc = [{"type": "hero"}]
    for t in ("counter", "date", "slam", "kinetic"):
        sc += [{"type": t, **({"items": [{"text": "a"}]} if t == "kinetic" else {})} for _ in range(n)]
    return {"scenes": sc, **kw}


def variants_of(sp, t):
    return [s.get("variant") for s in sp["scenes"] if s["type"] == t]


def test_old_short_gets_no_variant():
    sp = spec()
    v.apply_short_variants(sp, "short-cu", OLD)
    assert all("variant" not in s for s in sp["scenes"])


def test_missing_legacy_list_means_all_old(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "LEGACY_FILE", tmp_path / "none.json")
    sp = spec()
    v.apply_short_variants(sp, "bat-ky")
    assert all("variant" not in s for s in sp["scenes"])


def test_legacy_list_covers_existing_specs():
    names = json.loads(v.LEGACY_FILE.read_text(encoding="utf-8"))
    specs = {p.stem for p in (v.ROOT / "data" / "stier" / "specs").glob("*.json")}
    assert specs <= set(names)


def test_hand_written_variant_wins():
    sp = spec()
    sp["scenes"][2]["variant"] = "classic"
    sp["scenes"][3]["variant"] = "ring"
    v.apply_short_variants(sp, "short-moi", OLD)
    assert sp["scenes"][2]["variant"] == "classic" and sp["scenes"][3]["variant"] == "ring"
    assert variants_of(sp, "counter")[2] in v.SHORT_VARIANTS["counter"][0]


def test_spec_forced_variant_and_forced_old():
    sp = spec(date_variant="typed", counter_variant="classic")
    v.apply_short_variants(sp, "short-moi", OLD)
    assert variants_of(sp, "date") == ["typed"] * 4
    assert all(x is None for x in variants_of(sp, "counter"))   # ép kiểu cũ: không ghi gì


def test_new_short_deterministic_and_rotates():
    a, b = spec(), spec()
    v.apply_short_variants(a, "chu-de-x", OLD)
    v.apply_short_variants(b, "chu-de-x", OLD)
    assert a == b
    for t in ("counter", "date", "kinetic"):
        got = variants_of(a, t)
        assert len(set(got)) >= 2 and set(got) <= set(v.SHORT_VARIANTS[t][0]) | {None}
    assert len(set(variants_of(a, "slam"))) >= 3
    assert "variant" not in a["scenes"][0]   # hero không thuộc bảng


def test_start_depends_on_slug():
    starts = set()
    for slug in ("a", "b", "c", "d", "e", "f"):
        sp = spec(1)
        v.apply_short_variants(sp, slug, OLD)
        starts.add(tuple(variants_of(sp, "date")))
    assert len(starts) > 1


def test_manual_slam_fx_keeps_fx():
    sp = {"scenes": [{"type": "hero"}, {"type": "slam", "fx": "glitch"}, {"type": "slam"}]}
    v.apply_short_variants(sp, "moi", OLD)
    assert "variant" not in sp["scenes"][1]
    assert "variant" in sp["scenes"][2]


def test_guards_keep_old_look():
    sp = {"scenes": [{"type": "counter"}, {"type": "counter", "img": "x"}, {"type": "kinetic", "win": True, "items": []},
                     {"type": "kinetic", "hypo": True, "items": []}, {"type": "kinetic", "items": [{"text": "x", "fx": "type"}]}]}
    v.apply_short_variants(sp, "moi", OLD)
    assert all("variant" not in s for s in sp["scenes"])   # cảnh mở, ảnh in, cửa sổ video, nhãn phỏng dựng, terminal


def test_cl_does_not_need_mix():
    sp = spec()   # không "mix", không theme = CL
    v.apply_short_variants(sp, "cl-vu-an-moi", OLD)
    assert any("variant" in s for s in sp["scenes"])


def test_every_variant_has_js_builder_and_dispatch():
    for t, (names, _old, _key) in v.SHORT_VARIANTS.items():
        assert f"B.{t} = (s, d) => {{\n    if (s.variant" in SRC.replace("\r\n", "\n"), t
        for n in names:
            assert re.search(rf"SV\.{t}\.{n} = |\"{n}\"", SRC), (t, n)


def test_plan_calls_apply_variants():
    build = (Path(v.__file__).resolve().parent / "build.py").read_text(encoding="utf-8")
    assert "apply_short_variants(spec, slug)" in build


# ---- đợt 2: photo, chart, ledger, cards3d, timeline ----
def spec2():
    return {"scenes": [
        {"type": "hero"},
        {"type": "photo", "img": "a"}, {"type": "photo", "img": "a"}, {"type": "photo", "img": "a"},
        {"type": "chart", "bars": [{"v": 3}, {"v": 5}]}, {"type": "chart", "kind": "line", "points": [{"v": 1}, {"v": 2}]},
        {"type": "ledger", "rows": [{"k": "a", "v": "b"}]},
        {"type": "cards3d", "cards": [{}, {}]},
        {"type": "timeline", "items": [{"year": "1", "text": "x"}, {"year": "2", "text": "y"}]},
    ]}


def test_batch2_old_short_unchanged():
    sp = spec2()
    v.apply_short_variants(sp, "short-cu", OLD)
    assert all("variant" not in s for s in sp["scenes"])


def test_batch2_new_short_assigns_and_is_deterministic():
    a, b = spec2(), spec2()
    v.apply_short_variants(a, "chu-de-y", OLD)
    v.apply_short_variants(b, "chu-de-y", OLD)
    assert a == b
    assert len({s["variant"] for s in a["scenes"] if s["type"] == "photo"}) == 3   # xoay đủ 3 kiểu
    assert [s.get("variant") for s in a["scenes"] if s["type"] in ("ledger", "cards3d")] == ["receipt", "versus"]
    chart = [s["variant"] for s in a["scenes"] if s["type"] == "chart"]
    assert chart[0] in ("race", "lollipop") and chart[1] == "area"   # bars -> race/lollipop, line -> area


def test_batch2_guards():
    sp = {"scenes": [{"type": "hero"},
                     {"type": "photo", "img": "a", "circles": [{}]}, {"type": "photo", "img": "a", "focus": [0.5, 0.5]},
                     {"type": "chart", "bars": [{"v": 3, "ghost": 5}, {"v": 5}]}, {"type": "chart", "bars": [{"v": -1}, {"v": 2}]},
                     {"type": "chart", "bars": [{"v": 3}, {"v": 5}], "badge": {"text": "x"}},
                     {"type": "cards3d", "cards": [{}, {}, {}]}, {"type": "cards3d", "cards": [{}, {}], "hypo": True},
                     {"type": "timeline", "items": [{"year": "1", "text": "x"}]},
                     {"type": "ledger", "rows": []}]}
    v.apply_short_variants(sp, "moi", OLD)
    assert all("variant" not in s for s in sp["scenes"])


def test_batch2_forced_variant_must_fit():
    sp = {"scenes": [{"type": "hero"}, {"type": "chart", "kind": "line", "points": [{"v": 1}, {"v": 2}]}], "chart_variant": "race"}
    v.apply_short_variants(sp, "moi", OLD)
    assert "variant" not in sp["scenes"][1]   # race không hợp đường -> giữ kiểu cũ

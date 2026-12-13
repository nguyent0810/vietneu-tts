"""pipelines/vsd/tools/build_gt_specs.py: 6 spec giai thoại, nhánh card/nocard, mốc `at` phẳng. Không cần ảnh (thiếu ảnh dùng kích thước mặc định)."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_gt_specs", ROOT / "pipelines" / "vsd" / "tools" / "build_gt_specs.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)


def _walk(node):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "at":
                yield v
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def test_root_is_repo_root():
    assert G.ROOT == ROOT and (G.ROOT / "studio.py").exists()


def test_make_six_specs_card_flag():
    specs = {i: G.make(i, d) for i, d in G.J.items()}
    assert len(specs) == 6
    for i, d in G.J.items():
        if d["ab"].endswith("nocard"):
            assert specs[i]["hook_card"] is False
        else:
            assert "hook_card" not in specs[i]
    assert sum(1 for s in specs.values() if s.get("hook_card") is False) == 3


def test_every_at_is_flat_anchor_or_number():
    for i, d in G.J.items():
        for at in _walk(G.make(i, d)["scenes"]):
            if isinstance(at, list) and at and isinstance(at[0], int):
                assert len(at) in (2, 3) and isinstance(at[1], (str, int, float)), (i, at)
                assert not isinstance(at[1], list), (i, at)
            else:
                assert isinstance(at, (int, float)), (i, at)


def test_P_does_not_nest_anchor():
    st = G.P(3, "x", "n", [3, "chơi"])["stops"]
    assert st[1]["at"] == [3, "chơi"]
    assert G.P(3, "x", "n", 0.7)["stops"][1]["at"] == [3, 0.7]


def test_stamp_has_no_kicker():
    assert G.stamp(1, "B", "H", "T", [1, "a"])["kick"] == ""

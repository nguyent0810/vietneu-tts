"""pipelines/vsd/tools/build_gt4_specs.py: 6 spec giai thoại lô 4, A/B card/nocard 3-3, TN6 3 bài không trùng nhóm A/B,
luật đa dạng studio sạch, mốc từ có trong câu. Không cần ảnh (thiếu ảnh dùng kích thước mặc định)."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_gt4_specs", ROOT / "pipelines" / "vsd" / "tools" / "build_gt4_specs.py")
G4 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G4)

ANCHOR_KEYS = ("at", "hlAt", "sealAt", "subAt", "noteAt", "markAt")


def _anchors(node):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ANCHOR_KEYS and isinstance(v, list) and len(v) == 2 and isinstance(v[1], str):
                yield v
            yield from _anchors(v)
    elif isinstance(node, list):
        for v in node:
            yield from _anchors(v)


def test_six_specs_ab_and_tn6_cross():
    specs = {i: G4.make(i, d) for i, d in G4.J.items()}
    assert len(specs) == 6
    nocard = {i for i, s in specs.items() if s.get("hook_card") is False}
    tn6 = {i for i, s in specs.items() if s["packaging"]["experiment"] == "TN6-leothang"}
    assert len(nocard) == 3 and len(tn6) == 3
    assert tn6 != nocard and tn6 != set(specs) - nocard   # TN6 không trùng hoàn toàn một nhánh A/B


def test_slots_titles_and_old_ids_untouched():
    slots = sorted(d["slot"] for d in G4.J.values())
    assert slots == ["2027-01-14", "2027-01-16", "2027-01-18", "2027-01-20", "2027-01-22", "2027-01-24"]
    for d in G4.J.values():
        assert 25 <= len(d["title"]) <= 40, d["title"]
    assert not set(G4.J) & set(G4.G.J)


def test_anchor_words_exist_in_lines():
    for i, d in G4.J.items():
        sp = G4.make(i, d)
        for line, word in _anchors([sp["scenes"], sp["audio"]]):
            words = [w.strip("*.,:;?!").lower() for w in sp["lines"][line].split()]
            assert word.lower() in words, (i, line, word)


def test_variety_rules_clean():
    import sys
    sys.path.insert(0, str(ROOT))
    import studio
    for i, d in G4.J.items():
        sp = G4.make(i, d)
        assert studio.variety(sp["scenes"], "vsd", False, sp.get("hook_card") is False) == [], i

"""pipelines/vsd/tools/build_gt5_specs.py: 12 spec giai thoại lô 5, A/B card/nocard 6-6, TN6 6-6 phối chéo đủ 4 ô (mỗi ô 3),
ngày lẻ 01–23/01/2027, tiêu đề 25–40 ký tự, không trùng id cũ, luật đa dạng studio sạch, mốc từ có trong câu,
bài đối chứng không gọi "bạn" trước câu cuối. Không cần ảnh (thiếu ảnh dùng kích thước mặc định)."""
import importlib.util
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_gt5_specs", ROOT / "pipelines" / "vsd" / "tools" / "build_gt5_specs.py")
G5 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G5)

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


def test_twelve_specs_ab_tn6_cross_3_each():
    specs = {i: G5.make(i, d) for i, d in G5.J.items()}
    assert len(specs) == 12
    cells = Counter((s.get("hook_card") is False, s["packaging"]["experiment"]) for s in specs.values())
    assert set(cells.values()) == {3} and len(cells) == 4, cells
    for s in specs.values():
        nocard = s.get("hook_card") is False
        assert s["packaging"]["ab"] == ("VSD-5-nocard" if nocard else "VSD-5-card")
        assert s["theme"] == ("dossier" if nocard else "son-mai")


def test_slots_titles_and_old_ids_untouched():
    slots = sorted(d["slot"] for d in G5.J.values())
    assert slots == [f"2027-01-{d:02d}" for d in range(1, 24, 2)]
    for d in G5.J.values():
        assert 25 <= len(d["title"]) <= 40, d["title"]
    assert not set(G5.J) & (set(G5.G.J) | set(G5.G4.J))


def test_control_has_no_ban_before_last_line_and_leo_has_it_early():
    for i, d in G5.J.items():
        ban = [n for n, l in enumerate(d["lines"][:-1]) if re.search(r"\bbạn\b", l.replace("*", "").lower())]
        if d["tn6"]:
            assert 1 in ban and len(ban) >= 3, (i, ban)
        else:
            assert ban == [], (i, ban)


def test_anchor_words_exist_in_lines():
    for i, d in G5.J.items():
        sp = G5.make(i, d)
        for line, word in _anchors([sp["scenes"], sp["audio"]]):
            words = [w.strip("*.,:;?!").lower() for w in sp["lines"][line].split()]
            assert word.lower() in words, (i, line, word)


def test_variety_rules_clean():
    import sys
    sys.path.insert(0, str(ROOT))
    import studio
    for i, d in G5.J.items():
        sp = G5.make(i, d)
        assert len(sp["scenes"]) == len(sp["lines"]), i
        assert studio.variety(sp["scenes"], "vsd", False, sp.get("hook_card") is False) == [], i

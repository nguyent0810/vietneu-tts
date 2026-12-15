"""Gợi ý cảnh điểm nhấn #258 (#279): chỉ cảnh báo, không chặn."""
from __future__ import annotations

from motion.long import floor


def _plain(n: int) -> list[dict]:
    return [{"type": "photo", "img": f"p{i}"} for i in range(n)]


def _chapters(*scene_lists):
    return [(f"ch{i:02d}", {"lines": [], "scenes": s}) for i, s in enumerate(scene_lists)]


def test_three_separated_style_scenes_pass() -> None:
    scenes = [{"type": "woodcut"}, *_plain(1), {"type": "film16"}, *_plain(1), {"type": "blueprint"}]
    assert floor.style_warnings(_chapters(scenes)) == []


def test_four_style_scenes_fail_cap() -> None:
    scenes = []
    for kind in ("woodcut", "pencil", "oneline", "papercut"):
        scenes += [{"type": kind}, *_plain(1)]
    problems = floor.style_warnings(_chapters(scenes))
    assert len(problems) == 1 and "4 cảnh style" in problems[0]


def test_adjacent_style_scenes_fail() -> None:
    problems = floor.style_warnings(_chapters([{"type": "woodcut"}, {"type": "pencil"}, *_plain(2)]))
    assert len(problems) == 1 and "liền nhau" in problems[0]


def test_adjacent_across_chapter_boundary_fails() -> None:
    chapters = _chapters([*_plain(1), {"type": "film16"}], [{"type": "oneline"}, *_plain(1)])
    assert any("liền nhau" in p for p in floor.style_warnings(chapters))


def test_style_key_on_other_scene_counts_and_non_style_ignored() -> None:
    scenes = [{"type": "photo", "style": "woodcut"}, {"type": "kinetic"}, {"type": "photo", "style": "sepia"}]
    assert floor.style_warnings(_chapters(scenes)) == []
    adjacent = [{"type": "photo", "style": "woodcut"}, {"type": "pencil"}]
    assert any("liền nhau" in p for p in floor.style_warnings(_chapters(adjacent)))


def test_warnings_never_block_floor_problems() -> None:
    assert floor.style_warnings(_chapters(_plain(10))) == []
    chapters = _chapters([{"type": "woodcut"}, {"type": "woodcut"}, {"type": "pencil"}, {"type": "film16"}])
    assert floor.style_warnings(chapters)
    assert not any("style" in p or "liền nhau" in p for p in floor.problems(chapters))


def test_build_long_style_types_match_floor() -> None:
    from motion.long import build_long
    assert set(build_long.STYLE_VISUAL_TYPES) == floor._STYLE_TYPES

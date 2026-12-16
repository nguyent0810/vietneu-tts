from unittest.mock import patch

import pytest

from motion.long import build_long as b

CASES = [("question", "question_variant", b.QUESTION_VARIANTS, "plain"),
         ("slam", "slam_variant", b.SLAM_VARIANTS, "punch"),
         ("source", "source_variant", b.SOURCE_VARIANTS, "card")]


def scenes(stype, n=3):
    return [{"type": stype} for _ in range(n)] + [{"type": "quote"}]


@pytest.mark.parametrize("stype,key,variants,legacy", CASES)
def test_legacy_topic_keeps_old_style(stype, key, variants, legacy):
    with patch.object(b, "is_legacy_topic", return_value=True):
        sc = scenes(stype)
        b.apply_scene_variants("cu", {}, 0, sc)
    assert all("variant" not in s for s in sc)   # JS dùng kiểu cũ -> khung không đổi


@pytest.mark.parametrize("stype,key,variants,legacy", CASES)
def test_hand_written_wins_and_spec_forces(stype, key, variants, legacy):
    with patch.object(b, "is_legacy_topic", return_value=False):
        sc = scenes(stype)
        sc[1]["variant"] = legacy
        b.apply_scene_variants("moi", {}, 0, sc)
        assert sc[1]["variant"] == legacy and sc[0]["variant"] in variants
        sc = scenes(stype)
        b.apply_scene_variants("moi", {key: variants[-1]}, 2, sc)
    assert [s.get("variant") for s in sc[:3]] == [variants[-1]] * 3


@pytest.mark.parametrize("stype,key,variants,legacy", CASES)
def test_new_topic_deterministic_and_rotates(stype, key, variants, legacy):
    with patch.object(b, "is_legacy_topic", return_value=False):
        a, c = scenes(stype, 3), scenes(stype, 3)
        b.apply_scene_variants("chu-de-x", {}, 1, a)
        b.apply_scene_variants("chu-de-x", {}, 1, c)
    va = [s["variant"] for s in a[:3]]
    assert va == [s["variant"] for s in c[:3]] and len(set(va)) == 3
    assert "variant" not in a[3]


def test_slam_with_explicit_fx_keeps_slam_fx():
    with patch.object(b, "is_legacy_topic", return_value=False):
        sc = [{"type": "slam", "fx": "glitch"}, {"type": "slam"}]
        b.apply_scene_variants("moi", {}, 0, sc)
    assert "variant" not in sc[0] and "variant" in sc[1]

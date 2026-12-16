from unittest.mock import patch

import pytest

from motion.long import build_long as b

CASES = [("counter", b.COUNTER_VARIANTS, "classic", "counter_variant"), ("date", b.DATE_VARIANTS, "reel", "date_variant")]


def scenes(t, n=3):
    return [{"type": t} for _ in range(n)] + [{"type": "quote"}]


@pytest.mark.parametrize("t,pool,legacy,key", CASES)
def test_legacy_topic_keeps_old_style(t, pool, legacy, key):
    with patch.object(b, "is_legacy_topic", return_value=True):
        sc = scenes(t)
        b.apply_scene_variants("cu", {}, 0, sc)
    assert all("variant" not in s for s in sc)   # JS dùng kiểu cũ -> khung không đổi


@pytest.mark.parametrize("t,pool,legacy,key", CASES)
def test_hand_written_variant_wins(t, pool, legacy, key):
    with patch.object(b, "is_legacy_topic", return_value=False):
        sc = scenes(t)
        sc[1]["variant"] = legacy
        b.apply_scene_variants("moi", {}, 0, sc)
    assert sc[1]["variant"] == legacy
    assert sc[0]["variant"] in pool


@pytest.mark.parametrize("t,pool,legacy,key", CASES)
def test_new_topic_deterministic_and_rotates(t, pool, legacy, key):
    with patch.object(b, "is_legacy_topic", return_value=False):
        a, c = scenes(t), scenes(t)
        b.apply_scene_variants("chu-de-moi", {}, 1, a)
        b.apply_scene_variants("chu-de-moi", {}, 1, c)
    va = [s["variant"] for s in a[:3]]
    assert va == [s["variant"] for s in c[:3]]
    assert set(va) == set(pool)
    assert "variant" not in a[3]

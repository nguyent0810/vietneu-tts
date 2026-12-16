from unittest.mock import patch

from motion.long import build_long as b


def scenes(n=3):
    return [{"type": "myth", "myth": "a", "truth": "b"} for _ in range(n)] + [{"type": "quote"}]


def test_legacy_topic_stays_strike():
    with patch.object(b, "is_legacy_topic", return_value=True):
        sc = scenes()
        b.apply_myth_variants("cu", {}, 0, sc)
    assert all("variant" not in s for s in sc)   # JS dùng strike -> khung không đổi


def test_hand_written_variant_wins():
    with patch.object(b, "is_legacy_topic", return_value=False):
        sc = scenes()
        sc[1]["variant"] = "strike"
        b.apply_myth_variants("moi", {}, 0, sc)
    assert sc[1]["variant"] == "strike"
    assert sc[0]["variant"] in b.MYTH_VARIANTS


def test_spec_forced_variant():
    with patch.object(b, "is_legacy_topic", return_value=False):
        sc = scenes()
        b.apply_myth_variants("moi", {"myth_variant": "tear"}, 2, sc)
    assert [s.get("variant") for s in sc[:3]] == ["tear"] * 3


def test_new_topic_deterministic_and_rotates():
    with patch.object(b, "is_legacy_topic", return_value=False):
        a, c = scenes(4), scenes(4)
        b.apply_myth_variants("chu-de-x", {}, 1, a)
        b.apply_myth_variants("chu-de-x", {}, 1, c)
    va = [s["variant"] for s in a[:4]]
    assert va == [s["variant"] for s in c[:4]]
    assert len(set(va)) == 4
    assert "variant" not in a[4]

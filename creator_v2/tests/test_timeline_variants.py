from unittest.mock import patch

from motion.long import build_long as b


def scenes(n=3):
    return [{"type": "timeline", "items": []} for _ in range(n)] + [{"type": "quote"}]


def test_legacy_topic_stays_rail():
    with patch.object(b, "is_legacy_topic", return_value=True):
        sc = scenes()
        b.apply_timeline_variants("cu", {}, 0, sc)
    assert all("variant" not in s for s in sc)   # JS dùng rail -> khung không đổi


def test_hand_written_variant_wins():
    with patch.object(b, "is_legacy_topic", return_value=False):
        sc = scenes()
        sc[1]["variant"] = "rail"
        b.apply_timeline_variants("moi", {}, 0, sc)
    assert sc[1]["variant"] == "rail"
    assert sc[0]["variant"] in b.TIMELINE_VARIANTS


def test_spec_forced_variant():
    with patch.object(b, "is_legacy_topic", return_value=False):
        sc = scenes()
        b.apply_timeline_variants("moi", {"timeline_variant": "film"}, 2, sc)
    assert [s.get("variant") for s in sc[:3]] == ["film"] * 3


def test_new_topic_deterministic_and_rotates():
    with patch.object(b, "is_legacy_topic", return_value=False):
        a, c = scenes(4), scenes(4)
        b.apply_timeline_variants("chu-de-x", {}, 1, a)
        b.apply_timeline_variants("chu-de-x", {}, 1, c)
    va = [s["variant"] for s in a[:4]]
    assert va == [s["variant"] for s in c[:4]]
    assert len(set(va)) == 4          # bốn cảnh liền nhau xoay đủ bốn kiểu
    assert "variant" not in a[4]

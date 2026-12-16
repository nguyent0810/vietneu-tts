from unittest.mock import patch

from motion.long import build_long as b


def scenes():
    led = [{"type": "ledger", "rows": []} for _ in range(3)]
    bar2 = {"type": "bars", "items": [{"v": 1}, {"v": 2}]}
    bar3 = {"type": "bars", "items": [{"v": 1}, {"v": 2}, {"v": 3}]}
    return led + [bar2, bar3, bar2.copy(), {"type": "quote"}]


def run(topic="chu-de-x", spec=None, legacy=False, ci=1, sc=None):
    sc = sc or scenes()
    with patch.object(b, "is_legacy_topic", return_value=legacy):
        b.apply_scene_variants(topic, spec or {}, ci, sc)
    return sc


def test_legacy_unchanged():
    assert all("variant" not in s for s in run(legacy=True))


def test_hand_written_wins():
    sc = scenes()
    sc[0]["variant"] = "book"; sc[3]["variant"] = "pictograph"
    run(sc=sc)
    assert sc[0]["variant"] == "book" and sc[3]["variant"] == "pictograph"
    assert sc[1]["variant"] in b.LEDGER_VARIANTS


def test_new_topic_deterministic_and_rotates():
    a, c = run(), run()
    assert [s.get("variant") for s in a] == [s.get("variant") for s in c]
    assert [s["variant"] for s in a[:3]] == sorted([s["variant"] for s in a[:3]], key=lambda v: 0) and len({s["variant"] for s in a[:3]}) == 3
    assert "variant" not in a[6]


def test_versus_only_for_two_items():
    for t in ("a", "b", "c", "d", "e", "f"):
        sc = run(topic=t)
        assert sc[4].get("variant") != "versus"


def test_spec_forced_and_versus_guard():
    sc = run(spec={"ledger_variant": "receipt", "bars_variant": "versus"})
    assert [s["variant"] for s in sc[:3]] == ["receipt"] * 3
    assert sc[3]["variant"] == "versus" and "variant" not in sc[4]

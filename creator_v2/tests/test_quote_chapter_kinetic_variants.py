from unittest.mock import patch

from motion.long import build_long as b

CASES = {
    "quote": ("type", b.QUOTE_VARIANTS, "quote_variant"),
    "chapter": ("card", b.CHAPTER_VARIANTS, "chapter_variant"),
    "kinetic": ("beat", b.KINETIC_VARIANTS, "kinetic_variant"),
}


def scenes(stype, n=3):
    return [{"type": stype} for _ in range(n)] + [{"type": "org"}]


def test_legacy_topic_unchanged():
    for stype in CASES:
        with patch.object(b, "is_legacy_topic", return_value=True):
            sc = scenes(stype)
            b.apply_scene_variants("cu", {}, 0, sc)
        assert all("variant" not in s for s in sc), stype   # JS dùng kiểu cũ -> khung không đổi


def test_hand_written_wins():
    for stype, (legacy, variants, _) in CASES.items():
        with patch.object(b, "is_legacy_topic", return_value=False):
            sc = scenes(stype)
            sc[1]["variant"] = "radio" if stype == "quote" else legacy
            b.apply_scene_variants("moi", {}, 0, sc)
        assert sc[1]["variant"] == ("radio" if stype == "quote" else legacy)


def test_spec_forced_and_deterministic():
    for stype, (legacy, variants, key) in CASES.items():
        forced = next(v for v in variants if v != legacy)
        with patch.object(b, "is_legacy_topic", return_value=False):
            sc = scenes(stype)
            b.apply_scene_variants("moi", {key: forced}, 2, sc)
            assert [s.get("variant") for s in sc[:3]] == [forced] * 3
            x, y = scenes(stype, 4), scenes(stype, 4)
            b.apply_scene_variants("chu-de-x", {}, 1, x)
            b.apply_scene_variants("chu-de-x", {}, 1, y)
        assert x == y
        assert "variant" not in x[4]


def test_new_topic_rotates_all_variants():
    for stype, (legacy, variants, _) in CASES.items():
        with patch.object(b, "is_legacy_topic", return_value=False):
            got = {b.scene_variant(stype, "chu-de-x", {}, 0, k) for k in range(len(variants))}
        assert got == set(variants)


def test_js_has_every_variant():
    js = (b.HF / "assets" / "engine" / "casewide.js").read_text(encoding="utf-8")
    for name in ("press", "soft", "plain", "radio"):
        assert f"QTV.{name} =" in js
    for name in ("leader", "dossier", "classic"):
        assert f"CHV.{name} =" in js
    for name in ("ink", "cutout"):
        assert f"KNV.{name} =" in js

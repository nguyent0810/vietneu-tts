"""Ảnh tôn giáo khác lọt vào Long BUD Cấp Cô Độc (QA 15/12): thư viện chặn caption phải bắt, ảnh Phật giáo vẫn qua."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "long"))
import media_blocklist as MB  # noqa: E402
import rebalance_config as RC  # noqa: E402

BLOCKED = [
    "Reliquary Cross Cross; Emblems; Emblem; Cross | reliquary",                 # Kitô
    "Reliquary Mary, Blessed Virgin, Saint; Religion; Bible, N.T; Jesus Christ",
    "Reliquary Cats; Animals; St. John; Religion; Saints; Skull; St. Jerome",
    "Design for a Reliquary for a Thorn of the Crown furniture",
    "Designs for Reliquaries metalwork",
    "Relief panel Relief Assyrian | ancient indian relief figures",              # Assyria
    "Palace relief, Assyria",
    "File:Lotus Temple I the 'brochure' shot.jpg",                               # Bahá'í
    "File:Lotus_Temple-IMG_6497-2.jpg",
    "File:The Cosmic Lotus Mahakala and the Ten Sikh Gurus.jpg",                 # Sikh
    "File:Brahma, Vishnu and Shiva seated on lotuses with their consorts.jpg",   # Hindu
    "Krishna Rajagopalaswamy, king of the cowherds Painting",
    "Hindu goddess Durga",
    "Painting of Alamgir Mosque Painting",                                       # Hồi giáo
    "Calligraphy: Preface to the Anvar-i Suhaili Calligraphy",
    "Folio from a Quran",
    "Statue of Non-Buddhists",                                                   # mục có dấu `-` vẫn khớp
    # QA lần 2 (15/12): tranh Mughal/Ba Tư, thần Vệ Đà/Hindu, Jain, Hy-La, rối Java, mẫu cây Lotus (không phải sen)
    "Landscape with a lotus pool, from a Tuti-nama (Tales of a Parrot): Eighth Night Painting",
    "Mughal album page", "Persian miniature, lovers parting",
    "File:Watercolour painting on paper of Gaṅgā, the personification of the sacred river Ganges.jpg",
    "File:Watercolour painting on paper of Bṛhaspati, a Vedic deity holding a lotus flower.jpg",
    "File:India Himachal Pradesh Guler 18th C - Gods revere lotus - watercolour.jpg",
    "Lotus-Headed Fertility Goddess Lajja Gauri Relief India", "Parshva Sculpture", "Jain Tirthankara",
    "Bacchanalian Relief Stone", "Dancers and Musicians from Phrygia Sculpture",
    "Javanese Wayang kulit puppet",
    "Lotus sp. Dicotyledonae; Jones, M. E; Plantae; Fabales; Fabaceae; Lotus sp 18 Nov 2025 1",
    "Painting of the Qutb Minar Painting",
]
ALLOWED = [
    "Reliquary in the Shape of a Stupa Reliquary Sri Lanka (Kandy district) | buddhist reliquary",
    "Standing Bodhisattva Maitreya (Buddha of the Future) Statue Pakistan (ancient region of Gandhara)",
    "Double-Faced Crossbar from a Railing Sculpture | buddhist relief stupa",
    "Seated Buddha, cross-legged, Gandhara",
    "Jataka tale relief, Bharhut",
    "Lotus Sutra Calligraphy, Heian period",
    "Arhat (Buddhist saint), Saint Louis Art Museum",
    "Mary Griggs Burke Collection, Buddhist painting",
    "Flying Angels (Apsaras), Dunhuang",
    "lotus pond painting",
    "Ajanta Cave 1 Mahajanaka Jataka painting",
    "File:Bimbisara with his royal cortege issuing from the city of Rajagriha to visit the Buddha.jpg",
    "File:022 Prasenajit Pillar, Man and Woman.jpg",
    "Hamsa jataka, Ajanta, India",
    "Ushnishavijaya Enthroned in the Womb of a Stupa Thangka Nepal",
]


@pytest.mark.parametrize("cap", BLOCKED)
def test_other_religion_blocked_for_bud(cap):
    assert MB.caption_blocked(cap, "bud", "bud_ancient"), cap
    assert MB.caption_blocked(cap, "bud", None), cap


@pytest.mark.parametrize("cap", ALLOWED)
def test_buddhist_items_pass(cap):
    assert not MB.caption_blocked(cap, "bud", "bud_ancient"), cap


def test_bud_scope_does_not_leak_to_fs():
    assert not MB.caption_blocked("File:Lotus Temple V.jpg", "fs", None)


def test_norm_caption():
    assert MB._norm_caption("File:Lotus_Temple  -  V.jpg") == "File Lotus Temple V jpg"


def test_bud_ancient_insert_query_is_buddhist():
    assert "reliquary" not in RC.PUBLIC_CORE_TERMS["bud_ancient"]["INSERT"]
    assert "Buddhist reliquary" in RC.PUBLIC_CORE_TERMS["bud_ancient"]["INSERT"]


def test_bud_public_queries_are_buddhist():
    """`lotus painting india` / `indian miniature painting` kéo tranh Mughal, Hindu vào Long BUD (QA 15/12)."""
    for world in ("bud_ancient", "bud"):
        for role, qs in RC.PUBLIC_QUERIES[world].items():
            for q in qs:
                ql = q.lower()
                assert "india" not in ql.split() and "miniature" not in ql, (world, role, q)
                assert any(w in ql.split() for w in ("buddhist", "gandhara", "ajanta", "stupa")), (world, role, q)


def test_bud_core_symbol_terms_have_no_bare_lotus():
    """`lotus` trần trên Smithsonian/DPLA kéo mẫu cây chi Lotus (họ Đậu) và đồ Ai Cập vào Long BUD."""
    for world in ("bud_ancient", "bud"):
        assert "lotus" not in RC.PUBLIC_CORE_TERMS[world]["SYMBOL"]
        assert "Buddhist lotus" in RC.PUBLIC_CORE_TERMS[world]["SYMBOL"]


def test_plain_ganga_not_blocked():
    """Chỉ chặn bản IAST `Gaṅgā` (tranh thần sông); `Ganga` trơn là địa danh sông Hằng, vẫn cho qua."""
    assert not MB.caption_blocked("Ganga river at Varanasi, Sarnath region", "bud", "bud_ancient")


@pytest.mark.parametrize("caption", ["Bahá’í House of Worship", "Baha'i temple", "Baha’i faith", "Bahá'í Lotus Temple",
                                     "Saint Jerome in his study", "St. Jerome writing"])
def test_806_bahai_apostrophe_variants_and_saint_jerome_blocked(caption):
    assert MB.caption_blocked(caption, "bud_ancient")


def test_806_bare_jerome_no_longer_blocks_unrelated_captions():
    assert MB.caption_blocked("Jerome Robbins rehearsing", "bud_ancient") is None


def test_806_punctuation_only_entry_does_not_block_everything(monkeypatch):
    monkeypatch.setattr(MB, "_entries", lambda kind, channel, world=None: [{"value": "-", "why": "x"}])
    assert MB.caption_blocked("Bodhi tree at dawn", "bud_ancient") is None

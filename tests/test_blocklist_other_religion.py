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

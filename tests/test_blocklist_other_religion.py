"""Ảnh tôn giáo khác lọt vào Long BUD Cấp Cô Độc (QA 15/12): thư viện chặn caption phải bắt, ảnh Phật giáo vẫn qua."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "long"))
import media_blocklist as MB  # noqa: E402
import rebalance_config as RC  # noqa: E402

BLOCKED = [
    "Reliquary Cross Cross; Emblems; Emblem; Cross | reliquary",
    "Relief panel Relief Assyrian | ancient indian relief figures",
    "File:Lotus Temple I the 'brochure' shot.jpg",
    "File:The Cosmic Lotus Mahakala and the Ten Sikh Gurus.jpg",
    "File:Brahma, Vishnu and Shiva seated on lotuses with their consorts, ca1770.jpg",
    "Krishna Rajagopalaswamy, king of the cowherds Painting",
    "Painting of Alamgir Mosque Painting",
    "Reliquary Mary, Blessed Virgin, Saint; Religion; Bible, N.T; Jesus Christ",
    "Design for a Reliquary for a Thorn of the Crown furniture",
    "Calligraphy: Preface to the Anvar-i Suhaili Calligraphy",
]
ALLOWED = [
    "Reliquary in the Shape of a Stupa Reliquary Sri Lanka (Kandy district) | buddhist reliquary",
    "Standing Bodhisattva Maitreya (Buddha of the Future) Statue Pakistan",
    "Double-Faced Crossbar from a Railing Sculpture | buddhist relief stupa",
    "Scenes from the Buddha's Life from a Prajna-paramita manuscript",
]


def test_other_religion_blocked_for_bud():
    for cap in BLOCKED:
        assert MB.caption_blocked(cap, "bud", "bud_ancient"), cap


def test_buddhist_items_pass():
    for cap in ALLOWED:
        assert not MB.caption_blocked(cap, "bud", "bud_ancient"), cap


def test_bud_ancient_insert_query_is_buddhist():
    assert "reliquary" not in RC.PUBLIC_CORE_TERMS["bud_ancient"]["INSERT"]
    assert "Buddhist reliquary" in RC.PUBLIC_CORE_TERMS["bud_ancient"]["INSERT"]

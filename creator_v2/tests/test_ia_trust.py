import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import hf_pdvideo as hf  # noqa: E402


def test_universal_newsreels_trusted():
    lic, basis = hf.ia_verdict({"identifier": "1937-12-12_Bombing_of_USS_Panay", "collection": ["universal_newsreels", "newsandpublicaffairs"],
                                "licenseurl": "http://creativecommons.org/licenses/publicdomain/"})
    assert lic and "Universal Newsreel" in basis


def test_reseller_rejected_even_if_marked_pd():
    lic, basis = hf.ia_verdict({"identifier": "x", "collection": ["PeriscopeFilm", "prelinger"],
                                "licenseurl": "http://creativecommons.org/licenses/publicdomain/"})
    assert lic == "" and "Content ID" in basis

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
import media_search as ms  # noqa: E402


def test_met_keeps_public_domain_with_image(monkeypatch):
    objs = {1: {"isPublicDomain": True, "primaryImage": "https://img/1.jpg", "primaryImageSmall": "https://img/1s.jpg",
                "title": "Portrait", "artistDisplayName": "", "objectURL": "https://met/1"},
            2: {"isPublicDomain": False, "primaryImage": "https://img/2.jpg"},
            3: {"isPublicDomain": True, "primaryImage": ""}}
    urls = []

    def fake(url, headers=None, **kw):
        urls.append(url)
        if url.endswith("/v1.1/search"):
            return {"objectIDs": [1, 2, 3]}
        return objs[int(url.rsplit("/", 1)[1])]

    monkeypatch.setattr(ms, "jget", fake)
    res = ms.s_met("cixi")
    assert [r["id"] for r in res] == ["1"]
    r = res[0]
    assert r["license"] == "CC0" and r["full"] == "https://img/1.jpg" and r["thumb"] == "https://img/1s.jpg"
    assert r["artist"] == "The Metropolitan Museum of Art" and r["page"] == "https://met/1"
    assert "/v1.1/search" in urls[0]          # /v1/search bị khai tử 01/10/2026
    assert "met" in ms.SRC

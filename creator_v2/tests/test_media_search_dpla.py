import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
import media_search as ms  # noqa: E402


def test_dpla_maps_extmedia_candidates(monkeypatch):
    fake = types.SimpleNamespace(search=lambda q, srcs, limit: [
        {"ref": "dpla:abc", "title": "Stock Exchange", "license": "No Copyright - United States", "artist": "",
         "provider": "Duke University Libraries", "thumb": "https://t", "full": "https://f", "page": "https://p"}])
    monkeypatch.setattr(ms, "_extmedia", lambda: fake)
    r = ms.s_dpla("stock exchange")
    assert r == [{"src": "dpla", "id": "abc", "title": "Stock Exchange", "license": "No Copyright - United States",
                  "artist": "Duke University Libraries", "thumb": "https://t", "full": "https://f", "w": 0, "h": 0,
                  "page": "https://p"}]
    assert "dpla" in ms.SRC

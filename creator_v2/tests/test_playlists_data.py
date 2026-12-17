"""data/playlists.json: cấu trúc hợp lệ (#659) — chạy plan/sync không vỡ vì dữ liệu."""
import json
from pathlib import Path

PL = Path(__file__).resolve().parents[1] / "data" / "playlists.json"


def _items():
    d = json.loads(PL.read_text(encoding="utf-8"))
    for ch, pls in d.items():
        if ch.startswith("_"):
            continue
        for key, p in pls.items():
            yield ch, key, p


def test_playlist_fields():
    for ch, key, p in _items():
        assert p["title"].strip() and len(p["title"]) <= 60, (ch, key)
        assert p["desc"].strip() and "CẦN KIỂM" not in p["desc"], (ch, key)
        assert p["topics"] and len(set(p["topics"])) == len(p["topics"]), (ch, key)
        assert p.get("id") is None or str(p["id"]).startswith("PL"), (ch, key)


def test_unique_keys_ids_titles():
    ids, titles = [], []
    for ch, key, p in _items():
        if p.get("id"):
            ids.append(p["id"])
        titles.append((ch, p["title"]))
    assert len(ids) == len(set(ids))
    assert len(titles) == len(set(titles))

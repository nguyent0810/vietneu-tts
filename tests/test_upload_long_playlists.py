import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "publish"))
sys.path.insert(0, str(ROOT))

import upload_long  # noqa: E402


def test_plan_playlists_wins_and_keeps_id():
    row = {"playlists": [{"title": "12 Con Giáp Năm 2027", "id": "PLx"}, "Khác", {"title": " "}, 5]}
    assert upload_long.plan_playlists(row) == [{"title": "12 Con Giáp Năm 2027", "id": "PLx"}, {"title": "Khác"}]


def test_plan_playlists_empty_falls_back():
    assert upload_long.plan_playlists({}) == []
    assert upload_long.plan_playlists({"playlists": []}) == []


def test_add_playlists_uses_plan_entries(monkeypatch):
    calls = []
    import types
    fake = types.SimpleNamespace(ensure_playlist_and_add=lambda creds, title, vid, **kw: calls.append((title, vid, kw.get("playlist_id_hint"))) or {"action": "added_video"})
    monkeypatch.setitem(sys.modules, "youtube_catalog", fake)
    monkeypatch.setitem(upload_long.CHANNEL, "fs", {"creds": "x.json"})
    upload_long.add_playlists({"series": "fs", "playlists": [{"title": "12 Con Giáp Năm 2027", "id": "PLx"}]}, "vid1")
    assert calls == [("12 Con Giáp Năm 2027", "vid1", "PLx")]


def test_plan_playlists_accepts_single_and_strips():
    assert upload_long.plan_playlists({"playlists": " A "}) == [{"title": "A"}]
    assert upload_long.plan_playlists({"playlists": {"title": "B", "id": " PLy "}}) == [{"title": "B", "id": "PLy"}]
    assert upload_long.plan_playlists({"playlists": 7}) == []
    assert upload_long.plan_playlists({"playlists": [{"title": 3}]}) == []


def _fake_catalog(monkeypatch, calls):
    import types
    fake = types.SimpleNamespace(ensure_playlist_and_add=lambda creds, title, vid, **kw: calls.append((title, kw.get("playlist_id_hint"))) or {"action": "added_video"})
    monkeypatch.setitem(sys.modules, "youtube_catalog", fake)
    monkeypatch.setitem(upload_long.CHANNEL, "fs", {"creds": "x.json"})


def test_add_playlists_multiple(monkeypatch):
    calls = []
    _fake_catalog(monkeypatch, calls)
    upload_long.add_playlists({"series": "fs", "playlists": ["A", {"title": "B", "id": "PLb"}]}, "v")
    assert calls == [("A", None), ("B", "PLb")]


def test_add_playlists_fallback_to_lane_map(monkeypatch):
    import types
    calls = []
    _fake_catalog(monkeypatch, calls)
    monkeypatch.setitem(sys.modules, "playlist_apply", types.SimpleNamespace(playlist_for_row=lambda ch, row: {"title": "Map"}))
    upload_long.add_playlists({"series": "fs", "lane": "long"}, "v")
    assert calls == [("Map", None)]


def test_add_playlists_no_mapping(monkeypatch, capsys):
    import types
    calls = []
    _fake_catalog(monkeypatch, calls)
    monkeypatch.setitem(sys.modules, "playlist_apply", types.SimpleNamespace(playlist_for_row=lambda ch, row: None))
    upload_long.add_playlists({"series": "fs", "lane": "long"}, "v")
    assert calls == [] and "không có ánh xạ" in capsys.readouterr().out

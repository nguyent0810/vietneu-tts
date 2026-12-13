import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hf_coverage as C  # noqa: E402
from tools.publish import slot_guard as G  # noqa: E402

NOW = datetime(2026, 12, 13, 15, 0, tzinfo=timezone.utc)
ST = {"privacyStatus": "private", "publishAt": "2026-12-16T12:00:00Z", "selfDeclaredMadeForKids": False,
      "uploadStatus": "processed", "embeddable": True, "containsSyntheticMedia": True, "madeForKids": False}


def test_duplicate_slots_finds_same_minute_only():
    rows = [
        {"id": "a", "when": "2026-12-16T12:00:00Z", "privacy": "private", "scheduled": True},
        {"id": "b", "when": "2026-12-16T12:00:00Z", "privacy": "private", "scheduled": True},
        {"id": "c", "when": "2026-12-16T13:00:00Z", "privacy": "private", "scheduled": True},
        {"id": "d", "when": "2026-12-16T13:00:00Z", "privacy": "private", "scheduled": False},
        {"id": "e", "when": "2026-12-01T12:00:00Z", "privacy": "public", "scheduled": False},
        {"id": "f", "when": "2026-12-01T12:00:00Z", "privacy": "public", "scheduled": False},
    ]
    d = C.duplicate_slots(rows, since="2026-12-13")
    assert list(d) == ["2026-12-16T12:00"]
    assert {r["id"] for r in d["2026-12-16T12:00"]} == {"a", "b"}


def test_channel_rows_includes_ledger_ids(monkeypatch):
    seen = {}
    monkeypatch.setattr(C, "_api", lambda: (lambda *a, **k: {"items": [{"id": "ME"}]}, "", "", ""))
    monkeypatch.setattr(C, "discover_ids", lambda c: (set(), True, 1))
    monkeypatch.setattr(C, "discover_ids_deep", lambda c, known=None: set())
    monkeypatch.setattr(C, "load_index", lambda channel=None: set())
    monkeypatch.setattr(C, "save_index", lambda ids, channel=None: None)
    monkeypatch.setattr(C, "ledger_ids", lambda: {"fresh1": "fs"})

    def fake_status(creds, ids):
        seen["ids"] = ids
        return [{"id": "fresh1", "channel": "ME", "scheduled": True, "when": "2026-12-20T23:00:00Z",
                 "privacy": "private", "title": "x"}]
    monkeypatch.setattr(C, "fetch_status", fake_status)
    assert C.occupied_slots("creds") == {"2026-12-20T23:00"}
    assert seen["ids"] == ["fresh1"]


def test_normalize_slot():
    assert G.normalize_slot("2026-12-17T12:00") == "2026-12-17T12:00:00Z"
    assert G.normalize_slot("2026-12-17T19:00+07:00") == "2026-12-17T12:00:00Z"


def test_plan_move_refuses_taken_slot():
    with pytest.raises(SystemExit, match="ĐÃ CÓ"):
        G.plan_move(ST, "2026-12-17T12:00:00Z", {"2026-12-17T12:00"}, NOW)


def test_plan_move_refuses_past_and_public():
    with pytest.raises(SystemExit, match="quá sát"):
        G.plan_move(ST, "2026-12-13T15:10:00Z", set(), NOW)
    with pytest.raises(SystemExit, match="riêng tư"):
        G.plan_move({**ST, "privacyStatus": "public"}, "2026-12-17T12:00:00Z", set(), NOW)


def test_plan_move_keeps_writable_status_fields():
    body = G.plan_move(ST, "2026-12-17T12:00:00Z", set(), NOW)
    assert body == {"privacyStatus": "private", "publishAt": "2026-12-17T12:00:00Z",
                    "selfDeclaredMadeForKids": False, "embeddable": True, "containsSyntheticMedia": True}


def test_normalize_slot_rejects_garbage():
    with pytest.raises(SystemExit, match="không hợp lệ"):
        G.normalize_slot("17/12 19h")

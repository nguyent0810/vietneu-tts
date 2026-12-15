import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import shorts_lab as sl  # noqa: E402

T0 = datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)


def mk(rows, vid, ch="MIM", title=None, pub=T0):
    return sl.add_row(rows, video_id=vid, channel=ch, publish=sl.iso(pub), fmt="F1", variable="hook",
                      hypothesis="H", title=title)


def fetcher(views):
    calls = []

    def for_ch(ch):
        def f(ids):
            calls.append((ch, list(ids)))
            return {i: {"views": views[i], "likes": 1, "comments": 0} for i in ids if i in views}
        return f
    for_ch.calls = calls
    return for_ch


def test_add_pending_and_duplicate():
    rows = []
    r = mk(rows, "a")
    assert r["status"] == "pending" and r["publish_at"] == "2026-12-01T03:00:00Z"
    with pytest.raises(SystemExit):
        mk(rows, "a")
    with pytest.raises(SystemExit):
        mk(rows, "b", ch="XX")


def test_24h_boundary():
    rows = []
    mk(rows, "a")
    f = fetcher({"a": 5000})
    assert sl.run_check(rows, T0 + timedelta(hours=24) - timedelta(seconds=1), fetcher_for=f) == 0
    assert "verdict" not in rows[0]
    assert sl.run_check(rows, T0 + timedelta(hours=24), fetcher_for=f) == 1
    assert rows[0]["verdict"] == "pass" and rows[0]["views_24h"] == 5000


def test_threshold_and_idempotent():
    rows = []
    mk(rows, "a")
    mk(rows, "b", ch="CK")
    f = fetcher({"a": 999, "b": 1000})
    now = T0 + timedelta(hours=30)
    assert sl.run_check(rows, now, fetcher_for=f) == 2
    assert [r["verdict"] for r in rows] == ["fail", "pass"]
    snap = json.dumps(rows)
    n_calls = len(f.calls)
    assert sl.run_check(rows, now + timedelta(hours=5), fetcher_for=f) == 0
    assert json.dumps(rows) == snap and len(f.calls) == n_calls
    rows2 = []
    mk(rows2, "c")
    sl.run_check(rows2, now, threshold=100, fetcher_for=fetcher({"c": 150}))
    assert rows2[0]["verdict"] == "pass"


def test_missing_video_stays_pending():
    rows = []
    mk(rows, "a")
    assert sl.run_check(rows, T0 + timedelta(days=2), fetcher_for=fetcher({})) == 0
    assert not rows[0].get("verdict")


def test_report(tmp_path):
    rows = []
    for vid, ch, v in [("a", "MIM", 500), ("b", "MIM", 3000), ("c", "CK", 1200)]:
        mk(rows, vid, ch, title=f"T{vid}")
    mk(rows, "old", pub=T0 - timedelta(days=30))
    now = T0 + timedelta(days=2)
    sl.run_check(rows, now, fetcher_for=fetcher({"a": 500, "b": 3000, "c": 1200, "old": 9}))
    md = sl.make_report(rows, 7, now)
    assert "| MIM | 2 | 1 | 1750 | Tb (3000) | Ta (500) |" in md
    assert "| CK | 1 | 1 | 1200 |" in md
    assert "old" not in md and "Giả thuyết" in md


def test_cli_roundtrip_from_result(tmp_path, monkeypatch):
    monkeypatch.setattr(sl, "LEDGER", tmp_path / "l.jsonl")
    monkeypatch.setattr(sl, "REPORT", tmp_path / "r.md")
    rj = tmp_path / "result.json"
    rj.write_text(json.dumps({"video_id": "zz", "publish_at": "2026-12-01T03:00:00Z", "title": "Tiêu đề"}), encoding="utf-8")
    sl.main(["add", "--from-result", str(rj), "--channel", "CL", "--format", "F", "--variable", "v", "--hypothesis", "h"])
    row = sl.load(tmp_path / "l.jsonl")[0]
    assert row["video_id"] == "zz" and row["title"] == "Tiêu đề"
    sl.main(["report", "--now", "2026-12-02T00:00:00Z"])
    assert (tmp_path / "r.md").exists()


def test_style_sheet_field_is_optional_and_reported(tmp_path, monkeypatch):
    """#734: --style-sheet nối khuôn rút từ scripts/style_sheet.py với kết quả 24 h; không ghi thì sổ và báo cáo như cũ."""
    monkeypatch.setattr(sl, "LEDGER", tmp_path / "l.jsonl")
    monkeypatch.setattr(sl, "REPORT", tmp_path / "r.md")
    base = ["--channel", "MIM", "--publish", "2026-12-01T03:00:00Z", "--format", "F", "--variable", "v", "--hypothesis", "h"]
    sl.main(["add", "v1", *base, "--style-sheet", "gridcard"])
    sl.main(["add", "v2", *base])
    rows = sl.load(tmp_path / "l.jsonl")
    assert rows[0]["style_sheet"] == "gridcard" and "style_sheet" not in rows[1]
    now = sl.parse_ts("2026-12-03T00:00:00Z")
    sl.run_check(rows, now, fetcher_for=lambda ch: (lambda ids: {i: {"views": 1500} for i in ids}))
    md = sl.make_report(rows, 7, now)
    assert "## Theo style sheet" in md and "| MIM | gridcard | 1 | 1 | 1500 |" in md
    for r in rows:
        r.pop("style_sheet", None)
    assert "style sheet" not in sl.make_report(rows, 7, now)


# ── hide (ẩn Short fail khuôn cũ) ────────────────────────────────────────────
def _hide_env(tmp_path, ids_status):
    from factory import store
    from factory.channel import Channel
    from factory.youtube_fake import FakeYouTube
    yt = FakeYouTube()
    for vid, priv in ids_status.items():
        yt.videos[vid] = {"snippet": {"title": vid},
                          "status": {"privacyStatus": priv, "selfDeclaredMadeForKids": False, "embeddable": True}}
    conn_cm = store.connect(tmp_path / "s.sqlite")
    conn = conn_cm.__enter__()
    return yt, (lambda code: Channel(code, yt, conn)), conn_cm


def _rows():
    rows = []
    for vid, verdict, sheet in [("f1", "fail", None), ("f2", "fail", "sheet5"), ("p1", "pass", None),
                                ("f3", "fail", None), ("n1", None, None)]:
        r = mk(rows, vid)
        if verdict:
            r["verdict"] = verdict
        if sheet:
            r["style_sheet"] = sheet
    return rows


def test_hide_selects_only_fail_without_style_sheet():
    rows = _rows()
    assert [r["video_id"] for r in sl.select_hide(rows)] == ["f1", "f3"]
    assert [r["video_id"] for r in sl.select_hide(rows, video_ids=["f3", "p1"])] == ["f3"]
    assert sl.select_hide(rows, channel="CK") == []
    rows[0]["status"] = "hidden"
    assert [r["video_id"] for r in sl.select_hide(rows)] == ["f3"]


def test_hide_dry_run_changes_nothing(tmp_path):
    yt, chf, cm = _hide_env(tmp_path, {"f1": "public", "f3": "public"})
    rows = _rows()
    before = json.dumps(rows)
    out = []
    res = sl.run_hide(rows, sl.select_hide(rows), T0, apply=False, channel_for=chf, out=out.append)
    assert json.dumps(rows) == before and res["hidden"] == 0
    assert yt.videos["f1"]["status"]["privacyStatus"] == "public" and len(out) == 2
    cm.__exit__(None, None, None)


def test_hide_apply_updates_youtube_and_ledger(tmp_path):
    yt, chf, cm = _hide_env(tmp_path, {"f1": "public", "f3": "private", "p1": "public", "f2": "public"})
    rows = _rows()
    saved = []
    res = sl.run_hide(rows, sl.select_hide(rows), T0, apply=True, channel_for=chf,
                      save_fn=lambda r: saved.append(1), out=lambda *_: None)
    by = {r["video_id"]: r for r in rows}
    assert res["hidden"] == 1 and res["already_private"] == 1
    st = yt.videos["f1"]["status"]
    assert st["privacyStatus"] == "private" and st["selfDeclaredMadeForKids"] is False and st["embeddable"] is True
    assert by["f1"]["status"] == "hidden" and by["f1"]["hidden_at"] == sl.iso(T0)
    assert by["f3"]["status"] == "hidden"
    assert yt.videos["p1"]["status"]["privacyStatus"] == "public" and yt.videos["f2"]["status"]["privacyStatus"] == "public"
    assert "hidden_at" not in by["p1"] and "hidden_at" not in by["f2"]
    # chạy lại: không còn gì để chọn
    assert sl.select_hide(rows) == []
    cm.__exit__(None, None, None)


def test_hide_stops_on_quota(tmp_path):
    from factory.publish import QuotaExceeded
    yt, chf, cm = _hide_env(tmp_path, {"f1": "public", "f3": "public"})
    orig = yt.update_video

    def boom(part, body):
        raise QuotaExceeded("quotaExceeded")
    yt.update_video = boom
    rows = _rows()
    res = sl.run_hide(rows, sl.select_hide(rows), T0, apply=True, channel_for=chf, out=lambda *_: None)
    assert res["quota_stop"] and all(r.get("status") != "hidden" for r in rows)
    yt.update_video = orig
    cm.__exit__(None, None, None)

"""Chặn sửa video đã công khai (publish_long) và dựng lại topic đã đăng (topic_live_check). Không mạng."""
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motion" / "long"))
sys.path.insert(0, str(ROOT / "scripts"))
import publish_long as PL  # noqa: E402
import topic_live_check as TL  # noqa: E402

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)


def test_guard_blocks_published_video():
    with pytest.raises(SystemExit, match="đã lên sóng 2026-12-01.*không sửa video đã đăng"):
        PL.live_guard("abc", "2026-12-01T14:00:00Z", "2026-12-08T14:00:00Z", now=NOW)


def test_guard_allows_future_flag_and_unknown():
    PL.live_guard("abc", "2026-12-08T14:00:00Z", "2026-12-08T14:00:00Z", now=NOW)
    PL.live_guard("abc", "2026-12-01T14:00:00Z", "2026-12-08T14:00:00Z", allow=True, now=NOW)
    PL.live_guard("abc", None, "2026-12-08T14:00:00Z", now=NOW)


def test_guard_normalizes_offsets():
    with pytest.raises(SystemExit):
        PL.live_guard("abc", "2026-12-01T21:00:00+07:00", "2026-12-01T14:00:00Z", now=NOW)


def _db():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE upload_log (channel, slug, title, state, video_id, publish_at)")
    return c


def test_logged_publish_at():
    c = _db()
    c.execute("INSERT INTO upload_log VALUES ('CL','long-x','t','done','v1','2026-12-01T14:00:00Z')")
    assert PL.logged_publish_at(c, "CL", "v1") == "2026-12-01T14:00:00Z"
    assert PL.logged_publish_at(c, "CL", "zz") is None


def _spec(tmp, topic, ch, titles):
    d = tmp / "long" / topic
    d.mkdir(parents=True)
    (d / "spec.json").write_text(json.dumps({"channel": ch, "title": "Hồ sơ", "youtube": {"titles": titles}},
                                            ensure_ascii=False), encoding="utf-8")


def test_topic_in_upload_log(tmp_path):
    _spec(tmp_path, "cl-k", "CL", ["Tiêu đề A"])
    c = _db()
    assert TL.check("cl-k", c, tmp_path / "long", tmp_path / "t") == []
    c.execute("INSERT INTO upload_log VALUES ('CL','long-cl-k','t','done','v1','2026-12-01T14:00:00Z')")
    assert "upload_log" in TL.check("cl-k", c, tmp_path / "long", tmp_path / "t")[0]
    c.execute("UPDATE upload_log SET state='started'")
    assert TL.check("cl-k", c, tmp_path / "long", tmp_path / "t") == []


def test_title_match_normalized(tmp_path):
    _spec(tmp_path, "cl-k", "CL", ["Kawashima Yoshiko: Nữ Điệp Viên!"])
    td = tmp_path / "t"
    td.mkdir()
    (td / "CL.json").write_text(json.dumps({"videos": [
        {"id": "v9", "title": "kawashima  yoshiko - nữ điệp viên", "live_at": "2026-12-01T14:00:00+00:00"}]},
        ensure_ascii=False), encoding="utf-8")
    r = TL.check("cl-k", _db(), tmp_path / "long", td)
    assert len(r) == 1 and "v9" in r[0]


def test_main_exit_code(tmp_path, monkeypatch):
    _spec(tmp_path, "cl-k", "CL", ["X"])
    monkeypatch.setattr(TL, "check", lambda t: ["đã đăng"] if t == "bad" else [])
    assert TL.main(["bad"]) == 1
    assert TL.main(["ok"]) == 0

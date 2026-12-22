"""#978: `-h` an toàn + cờ lạ bị từ chối cho script đọc argv thô; nhật ký thao tác.

Không gọi YouTube, không chạm state.sqlite thật: DB tạm, hàm giả, nhật ký ghi ra thư mục tạm
(conftest đặt OPS_JOURNAL_PATH cho mọi test)."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from factory import channels, ops_journal, publish, safe_cli, store  # noqa: E402
from factory.channel import Channel, Upload  # noqa: E402
from factory.youtube_fake import FakeYouTube  # noqa: E402


def load(rel: str):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location("t978_" + path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def journal_lines() -> list[dict]:
    p = ops_journal.journal_path()
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


@pytest.fixture
def db(tmp_path, monkeypatch):
    """store.connect() không đối số trỏ vào DB tạm; mọi script thấy DB này."""
    real = store.connect
    path = tmp_path / "state.sqlite"
    monkeypatch.setattr(store, "connect", lambda db_path=None: real(db_path or path))
    return path


def add_item(conn, slug, channel="CK", stage="assembled", video_id=None, publish_at="2099-01-01T00:00:00Z",
             error=None):
    conn.execute(
        "INSERT INTO item (id, channel, kind, slug, publish_at, stage, video_id, error, attempts, updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,3,'2026-01-01T00:00:00Z')",
        (f"{channel}-{slug}", channel, "short", slug, publish_at, stage, video_id, error))


def no_store(monkeypatch):
    def boom(*a, **k):
        pytest.fail("không được chạm store khi -h hoặc cờ lạ")
    monkeypatch.setattr(store, "connect", boom)


# ------------------------------------------------------------------ safe_cli


def test_guard_help_prints_doc_exit0(capsys):
    for flag in ("-h", "--help"):
        with pytest.raises(SystemExit) as e:
            safe_cli.guard("Dòng hướng dẫn.\n", ("--dry",), ["a", flag])
        assert e.value.code == 0
        assert "Dòng hướng dẫn." in capsys.readouterr().out


def test_guard_unknown_flag_exit2(capsys):
    with pytest.raises(SystemExit) as e:
        safe_cli.guard("doc", ("--dry", "--start"), ["--bogus"])
    assert e.value.code == 2
    assert "--bogus" in capsys.readouterr().err


def test_guard_accepts_valid_and_positional():
    safe_cli.guard("doc", ("--dry", "--start"), ["--start", "2026-01-01", "--dry"])
    safe_cli.guard("doc", ("--start",), ["--start=2026-01-01"])
    safe_cli.guard("doc", (), ["slug", "2026-01-01 10:00", "lich-2026%"])
    safe_cli.guard("doc", (), [])


# ------------------------------------------------------------------ enqueue*


def test_stier_enqueue_help_and_unknown(monkeypatch, capsys):
    mod = load("motion/stier/enqueue.py")
    no_store(monkeypatch)
    monkeypatch.setattr(sys, "argv", ["enqueue.py", "-h"])
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert e.value.code == 0 and "Slug trên kênh" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["enqueue.py", "--bogus"])
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert e.value.code == 2


def test_stier_enqueue_valid_call_unchanged(db, tmp_path, monkeypatch, capsys):
    mod = load("motion/stier/enqueue.py")
    monkeypatch.setattr(mod, "SPECS", tmp_path / "specs")
    monkeypatch.setattr(mod, "OUT", tmp_path / "out")
    (tmp_path / "specs").mkdir()
    monkeypatch.setattr(sys, "argv", ["enqueue.py", "--start", "2026-10-06", "--dry", "--limit", "2"])
    mod.main()
    assert "CHẠY KHÔ — xếp lịch 0 video S-tier" in capsys.readouterr().out


@pytest.mark.parametrize("rel", ["motion/stier/enqueue_ck.py", "motion/stier/enqueue_mim.py"])
def test_enqueue_ck_mim(rel, monkeypatch, capsys):
    mod = load(rel)
    no_store(monkeypatch)
    for argv in (["x", "-h"], ["x", "slug", "--help"]):
        monkeypatch.setattr(sys, "argv", argv)
        with pytest.raises(SystemExit) as e:
            mod.main()
        assert e.value.code == 0
        assert "<slug>" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["x", "--bogus", "2026-01-01 10:00"])
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert e.value.code == 2
    # lời gọi sai kiểu cũ (một đối số) vẫn ra đúng docstring như trước
    monkeypatch.setattr(sys, "argv", ["x", "chi-mot-doi-so"])
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert e.value.code == mod.__doc__


# ------------------------------------------------------------------ reset_items


def test_reset_items_help_unknown_no_pattern(monkeypatch, capsys):
    mod = load("scripts/reset_items.py")
    no_store(monkeypatch)
    monkeypatch.setattr(sys, "argv", ["reset_items.py", "-h"])
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert e.value.code == 0 and "Đưa item về lại pending" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["reset_items.py", "--bogus"])
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert e.value.code == 2
    for bad in ([], ["%"]):
        monkeypatch.setattr(sys, "argv", ["reset_items.py", *bad])
        with pytest.raises(SystemExit) as e:
            mod.main()
        assert "Phải ghi rõ pattern" in str(e.value.code)


def test_reset_items_valid_call_writes_and_journals(db, monkeypatch, capsys):
    mod = load("scripts/reset_items.py")
    with store.connect() as conn:
        add_item(conn, "lich-1", stage="failed", error="x")
        add_item(conn, "lich-2", stage="published", video_id="V2")   # đã có video_id: không đụng
        add_item(conn, "khac-1", stage="failed")
    monkeypatch.setattr(sys, "argv", ["reset_items.py", "lich-%"])
    mod.main()
    assert "reset 1 item khớp 'lich-%'" in capsys.readouterr().out
    with store.connect() as conn:
        st = {r["slug"]: r["stage"] for r in conn.execute("SELECT slug, stage FROM item")}
    assert st == {"lich-1": "pending", "lich-2": "published", "khac-1": "failed"}
    lines = journal_lines()
    assert len(lines) == 1 and lines[0]["action"] == "reset" and lines[0]["slug"] == "lich-1"
    assert lines[0]["before"]["stage"] == "failed" and lines[0]["after"]["stage"] == "pending"


# ------------------------------------------------------------------ reschedule


class FakeChan:
    def __init__(self):
        self.calls = []

    def reschedule(self, video_id, publish_at):
        self.calls.append((video_id, publish_at))


def test_reschedule_help_and_unknown_do_nothing(monkeypatch, capsys):
    mod = load("scripts/reschedule.py")
    no_store(monkeypatch)
    monkeypatch.setattr(mod.Channel, "open", lambda *a, **k: pytest.fail("không mở kênh"))
    with pytest.raises(SystemExit) as e:
        mod.main(["-h"])
    assert e.value.code == 0 and "--apply" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:
        mod.main(["--bogus"])
    assert e.value.code == 2


def test_reschedule_import_has_no_side_effects():
    load("scripts/reschedule.py")  # nếu thân script còn chạy khi nạp thì argv pytest sẽ làm hỏng hoặc ghi


def test_reschedule_dry_run_default_then_apply(db, monkeypatch, capsys):
    mod = load("scripts/reschedule.py")
    soon = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with store.connect() as conn:
        add_item(conn, "a", channel="FS", stage="failed", video_id="VA", error="UNSCHEDULED 2026-09-30: x")
        add_item(conn, "old", channel="FS", stage="failed", video_id="VO", publish_at=soon,
                 error="UNSCHEDULED 2026-09-30: x")
    fake = FakeChan()
    monkeypatch.setattr(mod.Channel, "open", classmethod(lambda cls, code, conn, **k: fake))
    mod.main(["--channel", "FS"])
    out = capsys.readouterr().out
    assert "CHẠY THỬ" in out and "SẼ đặt lại" in out and fake.calls == []
    with store.connect() as conn:
        assert conn.execute("SELECT stage FROM item WHERE slug='a'").fetchone()[0] == "failed"
    mod.main(["--channel", "FS", "--apply"])
    out = capsys.readouterr().out
    assert fake.calls == [("VA", "2099-01-01T00:00:00Z")] and "ĐÃ ĐẶT LẠI 1 video" in out
    assert "old" in out  # giờ gốc đã qua được báo lại
    with store.connect() as conn:
        assert conn.execute("SELECT stage FROM item WHERE slug='a'").fetchone()[0] == "published"


# ------------------------------------------------------------------ repair_titles


class Bundle:
    title = "Tiêu đề mới"


def test_repair_titles_help_unknown_no_creds(monkeypatch, capsys):
    mod = load("scripts/repair_titles.py")
    no_store(monkeypatch)
    with pytest.raises(SystemExit) as e:
        mod.main(["-h"])
    assert e.value.code == 0 and "--apply" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:
        mod.main(["--bogus"])
    assert e.value.code == 2


def test_repair_titles_dry_run_default_no_network_no_write(db, monkeypatch, capsys):
    mod = load("scripts/repair_titles.py")
    monkeypatch.delenv("YT_CREDS_DIR", raising=False)
    monkeypatch.setattr(mod.store, "load_bundle", lambda ch, slug: Bundle())
    monkeypatch.setattr(mod.publish, "_api", lambda *a, **k: pytest.fail("không gọi YouTube khi chạy thử"))
    with store.connect() as conn:
        add_item(conn, "lich-a", channel="FS", stage="published", video_id="V1", publish_at="2026-10-01T00:00:00Z")
        add_item(conn, "lich-b", channel="FS", stage="published", video_id="V1", publish_at="2026-10-02T00:00:00Z")
    mod.main([])
    out = capsys.readouterr().out
    assert "CHẠY THỬ" in out and "1 ngày có video riêng, 1 ngày bị bỏ sót" in out
    with store.connect() as conn:
        assert conn.execute("SELECT video_id FROM item WHERE slug='lich-b'").fetchone()[0] == "V1"
    assert journal_lines() == []


def test_repair_titles_apply_uses_api_and_journals(db, tmp_path, monkeypatch, capsys):
    mod = load("scripts/repair_titles.py")
    creds = tmp_path / "creds"
    creds.mkdir()
    (creds / "phong_thuy.json").write_text("{}", encoding="utf-8")
    monkeypatch.setenv("YT_CREDS_DIR", str(creds))
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)
    monkeypatch.setattr(mod.publish, "access_token", lambda c: "tok")
    monkeypatch.setattr(mod.store, "load_bundle", lambda ch, slug: Bundle())
    calls = []

    def api(tok, method, path, params=None, body=None):
        calls.append(method)
        if method == "GET":
            return {"items": [{"snippet": {"title": "Cũ", "description": "d"}}]}
        return {}
    monkeypatch.setattr(mod.publish, "_api", api)
    with store.connect() as conn:
        add_item(conn, "lich-a", channel="FS", stage="published", video_id="V1", publish_at="2026-10-01T00:00:00Z")
    mod.main(["--apply"])
    assert calls == ["GET", "PUT"]
    assert [x["action"] for x in journal_lines()] == ["retitle"]
    assert journal_lines()[0]["before"] == {"title": "Cũ"} and journal_lines()[0]["after"] == {"title": "Tiêu đề mới"}


# ------------------------------------------------------------------ unschedule, retitle_shorts


def test_unschedule_apply_journals(db, tmp_path, monkeypatch):
    mod = load("scripts/unschedule.py")
    creds = tmp_path / "c.json"
    creds.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(mod.channels, "creds_path", lambda ch: creds)
    monkeypatch.setattr(mod.publish, "access_token", lambda c: "tok")
    monkeypatch.setattr(mod.publish, "_api", lambda *a, **k: {"items": [
        {"id": "VA", "status": {"privacyStatus": "private", "publishAt": "2099-01-01T00:00:00Z"}}]})
    fake = FakeChan()
    monkeypatch.setattr(mod.Channel, "open", classmethod(lambda cls, code, conn, **k: fake))
    with store.connect() as conn:
        add_item(conn, "a", channel="CK", stage="published", video_id="VA")
    mod.main(["--channel", "CK", "--apply"])
    assert fake.calls == [("VA", None)]
    (line,) = journal_lines()
    assert line["action"] == "unschedule" and line["video_id"] == "VA" and line["slug"] == "a"
    assert line["before"] == {"publish_at": "2099-01-01T00:00:00Z"}


def test_retitle_shorts_apply_keeps_applied_log_and_journals(tmp_path, monkeypatch):
    mod = load("scripts/retitle_shorts.py")
    titles = tmp_path / "titles.json"
    titles.write_text(json.dumps({"s1": {"title": "Mới"}}), encoding="utf-8")
    monkeypatch.setattr(mod, "LOG", tmp_path / "applied.jsonl")
    monkeypatch.setattr(mod, "rows", lambda db, slugs: [
        {"channel": "CK", "slug": "s1", "video_id": "V1", "publish_at": "2099-01-01T00:00:00Z"}])
    monkeypatch.setattr(mod.channels, "creds_path", lambda ch: titles)
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)
    state = {"title": "Cũ"}

    class Api:
        def __init__(self, creds):
            pass

        def get_video(self, vid, parts):
            return {"snippet": {"title": state["title"], "description": "d"},
                    "status": {"privacyStatus": "private", "publishAt": "2099-01-01T00:00:00Z"}}

        def update_video(self, part, body):
            state["title"] = body["snippet"]["title"]
    monkeypatch.setattr(mod, "HttpYouTube", Api)
    monkeypatch.setattr(sys, "argv", ["retitle_shorts.py", str(titles), "--apply"])
    assert mod.main() == 0
    assert json.loads((tmp_path / "applied.jsonl").read_text(encoding="utf-8"))["new"] == "Mới"
    (line,) = journal_lines()
    assert line["action"] == "retitle" and line["before"] == {"title": "Cũ"} and line["after"]["title"] == "Mới"


# ------------------------------------------------------------------ Channel + nhật ký


@pytest.fixture
def chan(tmp_path):
    yt = FakeYouTube()
    video = tmp_path / "final.mp4"
    video.write_bytes(b"\0" * 64)
    now = datetime(2026, 10, 5, 3, 0, tzinfo=timezone.utc)
    with store.connect(tmp_path / "s.sqlite") as conn:
        c = Channel("FS", yt, conn, now=lambda: now)
        res = c.upload(Upload(slug="lich-1", video=video, title="Tiêu đề", description="Mô tả.",
                              tags=("a",), kind="short", publish_at="2026-10-10T23:00:00Z"))
        yield c, yt, res.video_id


def test_channel_reschedule_hide_edit_write_journal(chan):
    c, yt, vid = chan
    c.reschedule(vid, "2026-10-12T23:00:00Z")
    c.edit(vid, title="Tiêu đề khác")
    c.reschedule(vid, None)
    c.hide(vid)  # đã private, không lịch: không gọi API, không ghi nhật ký
    lines = journal_lines()
    assert [x["action"] for x in lines] == ["reschedule", "edit", "reschedule"]
    first, edit, third = lines
    assert first["video_id"] == vid and first["channel"] == "FS"
    assert first["before"]["publishAt"] == "2026-10-10T23:00:00Z"
    assert first["after"] == {"privacyStatus": "private", "publishAt": "2026-10-12T23:00:00Z"}
    assert edit["before"] == {"title": "Tiêu đề"} and edit["after"] == {"title": "Tiêu đề khác"}
    assert third["after"]["publishAt"] is None
    assert all(x["actor"] == "lead" and isinstance(x["argv"], list) and x["at"].endswith("Z") for x in lines)


def test_channel_hide_public_video_journals(chan):
    c, yt, vid = chan
    yt.go_live(vid)
    c.hide(vid)
    assert [x["action"] for x in journal_lines()] == ["hide"]
    assert journal_lines()[0]["before"]["privacyStatus"] == "public"


def test_journal_failure_never_breaks_operation(chan, tmp_path, monkeypatch, capsys):
    c, yt, vid = chan
    blocker = tmp_path / "la_mot_thu_muc"
    blocker.mkdir()
    monkeypatch.setenv("OPS_JOURNAL_PATH", str(blocker))  # mở thư mục để ghi: lỗi
    c.reschedule(vid, "2026-10-12T23:00:00Z")
    assert yt.get_video(vid, "status")["status"]["publishAt"] == "2026-10-12T23:00:00Z"
    assert "không ghi được nhật ký" in capsys.readouterr().err


def test_journal_actor_env_and_append(monkeypatch):
    monkeypatch.setenv("OPS_ACTOR", "tho-a")
    assert ops_journal.record("reset", slug="s", before={"a": 1}, after={"a": 2})
    assert ops_journal.record("reset", slug="t")
    lines = journal_lines()
    assert [x["slug"] for x in lines] == ["s", "t"] and lines[0]["actor"] == "tho-a"

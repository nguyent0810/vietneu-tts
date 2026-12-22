"""#985: giờ có múi giờ, lượt quét sau giờ hẹn, lịch một nguồn, lịch kênh, ô trống kế tiếp. Client giả, không mạng, không credential."""
import importlib.util
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))
sys.path.insert(0, str(CODE / "motion" / "long"))

from factory import channel as channel_mod  # noqa: E402
from factory import post_publish as PP  # noqa: E402
from factory import slots, store, timeutil  # noqa: E402

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)


def _script(name):
    spec = importlib.util.spec_from_file_location(name, CODE / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def z(minutes=0, base=NOW):
    return (base + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- timeutil
def test_vn_offset_is_read_as_12z_and_both_forms_printed():
    out = []
    got = timeutil.announce_publish_at("2026-12-25T19:00:00+07:00", say=out.append)
    assert got == "2026-12-25T12:00:00Z"
    text = " ".join(out)
    assert "2026-12-25T12:00:00Z" in text and "19:00 25/12/2026" in text and "+07:00" in text


def test_z_string_is_returned_unchanged():
    out = []
    assert timeutil.announce_publish_at("2026-12-25T12:00:00Z", say=out.append) == "2026-12-25T12:00:00Z"
    assert "19:00 25/12/2026" in out[0]


def test_naive_string_strict_stops_with_example():
    out = []
    with pytest.raises(SystemExit) as e:
        timeutil.announce_publish_at("2026-12-25T12:00:00", say=out.append, strict=True)
    assert e.value.code == 2                                  # lỗi cách gọi, không lẫn với mã 1 "còn thiếu" của --check
    assert "+07:00" in out[0] and "2026-12-25T12:00:00Z" in out[0]


def test_naive_string_lenient_keeps_utc_and_warns():
    out = []
    assert timeutil.announce_publish_at("2026-12-25T12:00:00", say=out.append) == "2026-12-25T12:00:00Z"
    assert any("CẢNH BÁO" in s and "19:00 25/12/2026" in s for s in out)


def test_garbage_time():
    with pytest.raises(SystemExit):
        timeutil.announce_publish_at("mai 8 giờ", strict=True)
    assert timeutil.announce_publish_at("mai 8 giờ", say=lambda s: None) == "mai 8 giờ"
    assert timeutil.has_tz("2026-12-25T12:00:00Z") and not timeutil.has_tz("2026-12-25T12:00:00")
    assert timeutil.has_tz("2026-12-25T19:00:00+07:00") and not timeutil.has_tz("2026-12-25")


# ---------------------------------------------------------------- publish_long: đường đăng thật
def test_publish_long_real_path_keeps_old_steps(monkeypatch, capsys):
    import publish_long as PL
    calls = []

    class Stop(Exception):
        pass

    def refuse(root):
        calls.append("branch_gate.refuse")
        raise Stop

    monkeypatch.setattr(PL.branch_gate, "refuse", refuse)
    monkeypatch.setattr(sys, "argv", ["publish_long.py", "cl-khongco", "CL", "2026-12-25T19:00:00+07:00"])
    with pytest.raises(Stop):
        PL.main()
    assert calls == ["branch_gate.refuse"]
    out = capsys.readouterr().out
    assert "2026-12-25T12:00:00Z" in out and "19:00 25/12/2026" in out


def test_publish_long_check_gets_utc_z(monkeypatch):
    import preflight as PF
    import publish_long as PL
    seen = {}
    monkeypatch.setattr(PF, "publish_check_cli", lambda argv, pl: seen.update(argv=argv) or 0)
    monkeypatch.setattr(sys, "argv", ["publish_long.py", "t", "CK", "2026-12-25T19:00:00+07:00", "--check"])
    with pytest.raises(SystemExit) as e:
        PL.main()
    assert e.value.code == 0 and seen["argv"] == ["t", "CK", "2026-12-25T12:00:00Z"]


def test_publish_long_naive_time_stops_before_any_step(monkeypatch, capsys):
    import publish_long as PL
    monkeypatch.setattr(PL.branch_gate, "refuse", lambda root: pytest.fail("không được chạy tiếp"))
    monkeypatch.setattr(sys, "argv", ["publish_long.py", "t", "CK", "2026-12-25T12:00:00"])
    with pytest.raises(SystemExit) as e:
        PL.main()
    assert e.value.code == 2 and "múi giờ" in capsys.readouterr().out


# ---------------------------------------------------------------- lõi quét
def video(vid, privacy="private", at=None, upload="processed", title="T", **extra):
    st = {"privacyStatus": privacy, "uploadStatus": upload, **extra}
    if at:
        st["publishAt"] = at
    return {"id": vid, "status": st, "snippet": {"title": title}, "processingDetails": extra.get("pd", {})}


def run(entries, videos, **kw):
    calls = []

    def fetch(ch, ids):
        calls.append((ch, list(ids)))
        return [videos[i] for i in ids if i in videos]
    rep = PP.check(entries, fetch, now=NOW, **kw)
    return rep, calls


def codes(rep):
    return [(f.code, f.video_id) for f in rep.findings]


def test_overdue_private_flagged_but_not_in_grace():
    e1 = PP.Entry("CK", "vid001", z(-31), "long-a", "T")
    e2 = PP.Entry("CK", "vid002", z(-10), "long-b", "T")
    rep, _ = run([e1, e2], {"vid001": video("vid001", at=z(-31)), "vid002": video("vid002", at=z(-10))})
    assert ("QUA_GIO", "vid001") in codes(rep) and not any(v == "vid002" for _, v in codes(rep))
    assert rep.exit_code() == 1


def test_rejected_video_reports_reason():
    e = PP.Entry("CK", "vid001", z(-120), "long-a")
    rep, _ = run([e], {"vid001": video("vid001", upload="rejected", rejectionReason="duplicate")})
    assert [f.code for f in rep.findings if f.code == "TU_CHOI"] and "duplicate" in rep.findings[0].message
    assert not any(f.code == "QUA_GIO" for f in rep.findings)
    rep2, _ = run([e], {"vid001": {**video("vid001"), "processingDetails": {"processingStatus": "failed",
                                                                          "processingFailureReason": "transcodeFailed"}}})
    assert "transcodeFailed" in rep2.findings[0].message


def test_same_time_and_not_found():
    a, b = PP.Entry("MIM", "vid001", z(600), "a"), PP.Entry("MIM", "vid002", z(600), "b")
    c = PP.Entry("MIM", "vid003", z(700), "c")
    rep, _ = run([a, b, c], {"vid001": video("vid001", at=z(600)), "vid002": video("vid002", at=z(600))})
    got = codes(rep)
    assert ("TRUNG_GIO", "vid001") in got and ("KHONG_THAY", "vid003") in got


def test_time_differs_between_ledger_and_channel_and_public_early():
    a = PP.Entry("CK", "vid001", z(600), "a")
    b = PP.Entry("CK", "vid002", z(600), "b")
    rep, _ = run([a, b], {"vid001": video("vid001", at=z(660)), "vid002": video("vid002", "public")})
    assert [c for c, _ in codes(rep)].count("LECH_GIO") == 2


def test_120_ids_cost_three_calls_and_quota():
    ents = [PP.Entry("CK", f"vid{i:03d}", z(600 + i), f"s{i}") for i in range(120)]
    vids = {e.video_id: video(e.video_id, at=e.publish_at) for e in ents}
    rep, calls = run(ents, vids)
    assert len(calls) == 3 and [len(c[1]) for c in calls] == [50, 50, 20]
    assert rep.calls == 3 and rep.quota_units == 3 and rep.exit_code() == 0


def test_title_difference_is_info_and_skipped_when_retitled(tmp_path):
    e = PP.Entry("CK", "vid001", z(600), "a", "Tên cũ")
    v = {"vid001": video("vid001", at=z(600), title="Tên mới")}
    rep, _ = run([e], v)
    assert not rep.findings and [f.code for f in rep.infos] == ["LECH_TIEU_DE"] and rep.exit_code() == 0
    applied = tmp_path / "applied.jsonl"
    journal = tmp_path / "journal.jsonl"
    applied.write_text(json.dumps({"video_id": "vid001", "slug": "a"}) + "\nhỏng\n", encoding="utf-8")
    journal.write_text(json.dumps({"action": "edit", "video_id": "vid009", "after": {"description": "x"}}) + "\n"
                       + json.dumps({"action": "edit", "video_id": "vid010", "after": {"title": "y"}}) + "\n", encoding="utf-8")
    ids = PP.retitled_ids([applied, journal, tmp_path / "khong-co.jsonl"])
    assert ids == {"vid001", "vid010"}
    rep, _ = run([e], v, retitled=ids)
    assert rep.infos == []


def test_silent_channel_reported_by_output():
    ents = [PP.Entry("CL", "vid001", z(-90), "a"), PP.Entry("CL", "vid002", z(-200), "b")]
    rep, _ = run(ents, {"vid001": video("vid001", at=z(-90)), "vid002": video("vid002", at=z(-200))})
    assert any(f.code == "KENH_IM" and "24 giờ qua không video nào lên" in f.message for f in rep.findings)
    ok, _ = run(ents, {"vid001": video("vid001", "public"), "vid002": video("vid002", "public")})
    assert not any(f.code == "KENH_IM" for f in ok.findings)


def test_short_error_hides_paths_and_urls():
    msg = PP.short_error(FileNotFoundError("không mở được " + "/" + "kho" + "/creds/ck.json và https://example.invalid/x?y=1"))
    assert msg.startswith("FileNotFoundError: ") and "creds" not in msg and "example.invalid" not in msg and "<...>" in msg
    win = PP.short_error(OSError("lỗi ở " + "Q:" + chr(92) + "thu-muc" + chr(92) + "f.json"))
    assert "thu-muc" not in win and "<...>" in win


def test_fetch_error_gives_exit_2_and_other_channel_still_checked():
    def fetch(ch, ids):
        if ch == "CK":
            raise OSError("mất mạng")
        return [video(i, at=z(600)) for i in ids]
    rep = PP.check([PP.Entry("CK", "vid001", z(600)), PP.Entry("MIM", "vid002", z(600))], fetch, now=NOW)
    assert rep.exit_code() == 2 and "CK" in rep.errors[0] and rep.checked == {"MIM": 1}


# ---------------------------------------------------------------- sổ giả + CLI
@pytest.fixture
def db(tmp_path):
    path = tmp_path / "state.sqlite"
    with store.connect(path) as conn:
        channel_mod._ensure_ledger(conn)
    return path


def add(db, ch, slug, kind, at, vid=None, stage="published", ledger_at="same", state="done", title="T"):
    with store.connect(db) as conn:
        conn.execute("INSERT INTO item (id, channel, kind, slug, publish_at, stage, video_id, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                     (f"{ch}-{slug}", ch, kind, slug, at, stage, vid, "2026-12-01T00:00:00Z"))
        if ledger_at != "none-row":
            conn.execute("INSERT INTO upload_log (channel, slug, title, state, video_id, publish_at, started_at, done_at) "
                         "VALUES (?,?,?,?,?,?,?,?)", (ch, slug, title, state, vid, at if ledger_at == "same" else ledger_at,
                                                      "2026-12-01T00:00:00Z", "2026-12-01T00:00:00Z"))


def test_cli_reports_and_exit_codes(db, capsys):
    cli = _script("post_publish_check")
    add(db, "CK", "long-a", "long", z(-60), "vid001")
    add(db, "CK", "ck-s1", "short", z(600), "vid002")
    add(db, "CK", "ck-old", "short", z(60 * 24 * 30), "vid003")          # ngoài khoảng 7 ngày
    add(db, "CK", "ck-hid", "short", z(100), "vid004", ledger_at=None)    # đã ẩn: sổ NULL
    seen = []

    def fetch(ch, ids):
        seen.append(list(ids))
        return [video("vid001", at=z(-60)), video("vid002", at=z(600))]
    rc = cli.main(["--db", str(db)], fetch=fetch, now=NOW, retitle_logs=[])
    out = capsys.readouterr().out
    assert rc == 1 and seen == [["vid001", "vid002"]]
    assert "QUA_GIO" in out and "vid001" in out and "1 đơn vị quota" in out
    rc = cli.main(["--db", str(db), "--json"], fetch=lambda ch, ids: [video("vid001", "public"), video("vid002", at=z(600))],
                  now=NOW, retitle_logs=[])
    data = json.loads(capsys.readouterr().out)
    assert rc == 0 and data["findings"] == [] and data["quota_units"] == 1 and data["exit_code"] == 0


def test_cli_cannot_query_returns_2(db):
    cli = _script("post_publish_check")
    add(db, "CK", "long-a", "long", z(600), "vid001")

    def boom(ch, ids):
        raise OSError("không có mạng")
    assert cli.main(["--db", str(db)], fetch=boom, now=NOW, retitle_logs=[], say=lambda *a, **k: None) == 2
    assert cli.main(["--db", str(db.with_name("khong-co.sqlite"))], fetch=boom, now=NOW, say=lambda *a, **k: None) == 2


def test_cli_flag_writes_each_event_once(db, tmp_path, capsys):
    cli = _script("post_publish_check")
    add(db, "CK", "long-a", "long", z(-60), "vid001")
    logdir = tmp_path / "logs"
    args = ["--db", str(db), "--flag", "--logdir", str(logdir)]
    for _ in range(2):
        cli.main(args, fetch=lambda ch, ids: [video("vid001", at=z(-60))], now=NOW, retitle_logs=[], say=lambda *a, **k: None)
    lines = (logdir / "ALERTS.txt").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2 and all("POSTPUB-" in ln for ln in lines)     # QUA_GIO + KENH_IM, lượt hai không ghi lại


def test_by_id_vs_playlist(db, capsys):
    cli = _script("post_publish_check")
    add(db, "CK", "ck-a", "short", z(600), "vid001")
    add(db, "CK", "ck-b", "short", z(700), "vid002")
    rc = cli.main(["--db", str(db), "--by-id-vs-playlist"],
                  fetch=lambda ch, ids: [video(i, at=z(600)) for i in ids], playlist_ids=lambda ch: (["vid001", "vidxxx"], 2), now=NOW)
    out = capsys.readouterr().out
    assert rc == 0 and "theo ID 2" in out and "sót 1: vid002" in out and "quota ước: 3" in out


# ---------------------------------------------------------------- lịch một nguồn, lưới, lịch kênh, ô trống
def test_grid_and_calendar_follow_ledger_time_after_reschedule(db, monkeypatch, capsys):
    grid_mod = _script("shorts_grid")
    monkeypatch.setattr(store, "DB_PATH", db)
    # item.publish_at = 11:30 VN (04:30Z) ngày 26/12; sổ đã đổi sang 21:00 VN (14:00Z)
    add(db, "MIM", "mim-s1", "short", "2026-12-26T04:30:00Z", "vid001", ledger_at="2026-12-26T14:00:00Z")
    add(db, "MIM", "mim-hid", "short", "2026-12-26T12:00:00Z", "vid002", ledger_at=None)      # đã ẩn
    add(db, "MIM", "mim-new", "short", "2026-12-26T12:00:00Z", None, ledger_at="none-row", stage="pending")
    g = grid_mod.grid("MIM", datetime(2026, 12, 26).date(), datetime(2026, 12, 26).date())
    day = g[datetime(2026, 12, 26).date()]
    assert day["21:00"] == "mim-s1" and day["11:30"] is None
    assert day["19:00"] == "mim-new"                       # 12:00Z = 19:00 VN, chưa vào sổ: giữ giờ item
    assert "mim-hid" not in day.values()
    cal_mod = _script("channel_calendar")
    cal_mod.main(["MIM", "--days", "3", "--db", str(db)], now=datetime(2026, 12, 26, 1, 0, tzinfo=timezone.utc))
    out = capsys.readouterr().out
    assert "21:00 26/12/2026  2026-12-26T14:00:00Z" in out and not any(ln.startswith("11:30 26/12/2026") for ln in out.splitlines())
    assert "mim-hid" not in out and "1 video đã ẩn" in out and "Ô Short trống kế tiếp" in out


def test_calendar_live_column_and_json(db, tmp_path, capsys):
    cal_mod = _script("channel_calendar")
    add(db, "CK", "long-a", "long", "2026-12-26T13:00:00Z", "vid001")
    add(db, "CK", "ck-s1", "short", "2026-12-26T05:00:00Z", "vid002")
    live = tmp_path / "live.json"
    live.write_text(json.dumps({"findings": [{"channel": "CK", "video_id": "vid001", "code": "LECH_GIO", "message": "x"}]}),
                    encoding="utf-8")
    cal_mod.main(["ck", "--live", str(live), "--db", str(db)], now=datetime(2026, 12, 26, 1, 0, tzinfo=timezone.utc))
    lines = capsys.readouterr().out.splitlines()
    assert any("long-a" in ln and "LỆCH LECH_GIO: x" in ln for ln in lines)
    assert any("ck-s1" in ln and "LỆCH" not in ln for ln in lines)
    assert next(i for i, ln in enumerate(lines) if "ck-s1" in ln) < next(i for i, ln in enumerate(lines) if "long-a" in ln)
    assert cal_mod.main(["KHONG", "--db", str(db)], say=lambda *a: None) == 2


def test_next_free_slot_short_and_unsupported(db):
    cfg = {"CK": ["12:00", "15:00"], "CL": []}
    now = datetime(2026, 12, 26, 0, 0, tzinfo=timezone.utc)         # 07:00 VN
    add(db, "CK", "ck-1", "short", "2026-12-26T05:00:00Z", "vid001")     # 12:00 VN: chiếm ô 12:00
    got = slots.next_free_slot("CK", "short", now=now, db_path=db, config=cfg)
    assert got == datetime(2026, 12, 26, 8, 0, tzinfo=timezone.utc)      # 15:00 VN
    add(db, "CK", "long-x", "long", "2026-12-26T08:00:00Z", "vid002")    # Long chiếm đúng giờ 15:00 VN
    assert slots.next_free_slot("CK", "short", now=now, db_path=db, config=cfg) == datetime(2026, 12, 27, 5, 0, tzinfo=timezone.utc)
    with pytest.raises(slots.SlotsUnsupported):
        slots.next_free_slot("CK", "long", now=now, db_path=db, config=cfg)
    with pytest.raises(slots.SlotsUnsupported):
        slots.next_free_slot("CL", "short", now=now, db_path=db, config=cfg)
    with pytest.raises(FileNotFoundError):
        slots.next_free_slot("CK", "short", now=now, db_path=db.with_name("khong-co.sqlite"), config=cfg)

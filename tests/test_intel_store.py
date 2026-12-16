"""intel/store.py + intel/quota.py: migration đánh số, kho raw bất biến, sổ quota (T1, #642)."""
from __future__ import annotations

import gzip
import hashlib
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import cli, quota, store  # noqa: E402

NOW = datetime(2026, 12, 4, 23, 30, tzinfo=timezone.utc)
BASE_TABLES = {"export_snapshot", "raw_file_catalog", "import_log", "video", "video_metrics_period", "daily_metrics",
               "traffic_source", "retention", "content_metadata"}
NEW_TABLES = {"channel", "competitor", "ext_video", "ext_video_snapshot", "own_video_snapshot", "suggest_obs", "trend_obs",
              "news_item", "wiki_obs", "calendar_event", "topic", "topic_signal", "topic_score", "decision", "quota_ledger",
              "job_run", "comment", "asset_probe"}


def dump(conn: sqlite3.Connection) -> list[str]:
    return list(conn.iterdump())


def tables(conn: sqlite3.Connection) -> set[str]:
    return {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


@pytest.fixture
def conn(tmp_path):
    connection = store.open_db(tmp_path / "db" / "intel.sqlite", NOW)
    yield connection
    connection.close()


def test_migration_creates_plan_tables(conn):
    assert BASE_TABLES | NEW_TABLES <= tables(conn)            # 9 bảng weekly_intel + 18 bảng plan mục 1.3
    assert store.schema_version(conn) == store.migrations()[-1][0] >= 2
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert "privacy_status" in {row[1] for row in conn.execute("PRAGMA table_info(video)")}
    assert conn.execute("SELECT COUNT(*) FROM v_clean_monthly_channel_summary").fetchone()[0] == 0


def test_migration_twice_changes_nothing(conn):
    before = dump(conn)
    assert store.migrate(conn, NOW + timedelta(days=3)) == []
    assert dump(conn) == before


def test_base_schema_is_the_weekly_intel_file_verbatim():
    """Migration 0001 là bản chép nguyên văn schema #64; sửa file đã áp dụng sẽ làm lệch mọi DB đang chạy."""
    digest = hashlib.sha256(store.BASE_SCHEMA.read_bytes()).hexdigest()
    assert digest == "fb521480afb5583de77dc9425be7e4c527fe037dd74d940afaf17e07eaafbd55"


def test_edited_applied_migration_is_refused(conn):
    conn.execute("UPDATE schema_migrations SET sha256 = 'khac' WHERE version = 2")
    with pytest.raises(store.MigrationError, match="bị sửa"):
        store.migrate(conn, NOW)


def test_failed_migration_rolls_back_completely(tmp_path, monkeypatch):
    good = store.migrations()
    broken = good + [(len(good) + 1, "hong", "CREATE TABLE t_moi (a INTEGER);\nCREATE TABLE video (x TEXT);")]
    monkeypatch.setattr(store, "migrations", lambda: broken)
    connection = store.connect(tmp_path / "x.sqlite")
    with pytest.raises(store.MigrationError, match="hong"):
        store.migrate(connection, NOW)
    assert "t_moi" not in tables(connection)                     # nửa đầu của migration hỏng không được ở lại
    assert store.schema_version(connection) == len(good)
    assert not connection.in_transaction
    connection.close()


def test_migration_numbers_must_be_contiguous(tmp_path, monkeypatch):
    (tmp_path / "0004_nhay_coc.sql").write_text("SELECT 1;", encoding="utf-8")
    monkeypatch.setattr(store, "MIGRATIONS_DIR", tmp_path)
    with pytest.raises(store.MigrationError, match="liền nhau"):
        store.migrations()


def test_raw_import_twice_adds_no_data(conn, tmp_path):
    raw = store.RawStore(conn, tmp_path / "raw")
    body = "<feed>tử vi 2027</feed>".encode("utf-8")
    first = raw.put("yt_rss", body, now=NOW, url="https://example.invalid/feed?key=BIMAT123&x=1", content_type="application/xml")
    files_before = sorted(p.relative_to(tmp_path).as_posix() for p in (tmp_path / "raw").rglob("*") if p.is_file())
    blob_before = [tuple(row) for row in conn.execute("SELECT * FROM raw_blob")]
    packed_before = (tmp_path / "raw" / first.rel_path).read_bytes()

    second = raw.put("yt_rss", body, now=NOW + timedelta(days=2))        # ngày khác: vẫn không tạo file mới

    assert first.is_new and not second.is_new and second == store.RawRef(first.sha256, first.rel_path, False)
    assert first.rel_path == f"2026/12/04/yt_rss/{hashlib.sha256(body).hexdigest()}.gz"
    assert sorted(p.relative_to(tmp_path).as_posix() for p in (tmp_path / "raw").rglob("*") if p.is_file()) == files_before
    assert [tuple(row) for row in conn.execute("SELECT * FROM raw_blob")] == blob_before and len(blob_before) == 1
    assert (tmp_path / "raw" / first.rel_path).read_bytes() == packed_before
    assert gzip.decompress(packed_before) == body and raw.get(first.sha256) == body
    assert conn.execute("SELECT url FROM raw_blob").fetchone()[0] == "https://example.invalid/feed?key=***&x=1"
    statuses = [row[0] for row in conn.execute("SELECT status FROM import_log ORDER BY import_id")]
    assert statuses == ["SUCCESS", "DUPLICATE_CONTENT"]                   # sổ nhập ghi nhận lần chạy lại, dữ liệu không nhân đôi


def test_raw_gzip_is_deterministic_and_self_heals(conn, tmp_path):
    raw = store.RawStore(conn, tmp_path / "raw")
    ref = raw.put("news", b"abc" * 100, now=NOW)
    target = tmp_path / "raw" / ref.rel_path
    packed = target.read_bytes()
    target.rename(tmp_path / "mat_file.gz")                               # giả lập đĩa mất file
    raw.put("news", b"abc" * 100, now=NOW + timedelta(hours=5))
    assert target.read_bytes() == packed

    target.write_bytes(gzip.compress(b"noi dung khac", mtime=0))
    with pytest.raises(ValueError, match="sha256"):
        raw.get(ref.sha256)
    with pytest.raises(KeyError):
        raw.get("0" * 64)


def test_raw_put_rejects_naive_datetime(conn, tmp_path):
    """Vòng sửa (review mục 5): datetime naive bị .astimezone() hiểu theo múi giờ máy -> rel_path lệch giữa Mac và Oracle."""
    raw = store.RawStore(conn, tmp_path / "raw")
    with pytest.raises(ValueError, match="múi giờ"):
        raw.put("yt_rss", b"x", now=datetime(2026, 12, 4, 23, 30))
    assert not (tmp_path / "raw").exists()
    assert conn.execute("SELECT COUNT(*) FROM raw_blob").fetchone()[0] == 0 and not conn.in_transaction
    vn = timezone(timedelta(hours=7))
    assert raw.put("yt_rss", b"x", now=datetime(2026, 12, 5, 6, 30, tzinfo=vn)).rel_path.startswith("2026/12/04/")   # quy về UTC


@pytest.mark.parametrize("source", ["", "../x", "A", "a/b", "a b"])
def test_raw_rejects_bad_source_names(conn, tmp_path, source):
    with pytest.raises(ValueError):
        store.RawStore(conn, tmp_path / "raw").put(source, b"x", now=NOW)
    assert not (tmp_path / "raw").exists()


# ---------------- sổ quota ----------------
def test_quota_blocks_at_cap_and_does_not_record_refused_call(conn):
    ledger = quota.QuotaLedger(conn, daily_cap=250)
    assert ledger.reserve("search.list", 2, job="discover", now=NOW) == 200
    assert ledger.reserve("videos.list", 50, job="snapshot", now=NOW) == 50
    with pytest.raises(quota.QuotaExceeded):
        ledger.reserve("videos.list", now=NOW)
    assert ledger.used(NOW) == 250 and ledger.remaining(NOW) == 0
    assert conn.execute("SELECT COUNT(*) FROM quota_ledger").fetchone()[0] == 2
    assert not conn.in_transaction


def test_quota_default_cap_is_the_plan_hard_ceiling(conn):
    ledger = quota.QuotaLedger(conn, call_caps={})
    assert ledger.daily_cap == 8000
    ledger.reserve("search.list", 80, now=NOW)
    with pytest.raises(quota.QuotaExceeded):
        ledger.reserve("search.list", now=NOW)                            # 8.000 + 100 > 8.000
    with pytest.raises(ValueError):
        quota.QuotaLedger(conn, daily_cap=10_001)                         # không cho đặt trần cao hơn quota project


def test_quota_counts_calls_separately_from_units(conn):
    ledger = quota.QuotaLedger(conn, call_caps={"search.list": 3})
    ledger.reserve("search.list", 3, now=NOW)
    with pytest.raises(quota.QuotaExceeded, match="lượt"):
        ledger.reserve("search.list", now=NOW)
    assert ledger.calls("search.list", NOW) == 3
    assert quota.DEFAULT_CALL_CAPS["search.list"] * quota.UNIT_COST["search.list"] <= quota.DEFAULT_DAILY_CAP


def test_quota_resets_at_pacific_midnight(conn):
    ledger = quota.QuotaLedger(conn, daily_cap=100)
    late = datetime(2026, 12, 5, 7, 59, tzinfo=timezone.utc)              # 23:59 PST ngày 04/12
    ledger.reserve("videos.list", 100, now=late)
    with pytest.raises(quota.QuotaExceeded):
        ledger.reserve("videos.list", now=late)
    assert ledger.reserve("videos.list", now=late + timedelta(minutes=2)) == 1   # 00:01 PST ngày 05/12


def test_quota_rejects_unknown_method_and_bad_counts(conn):
    ledger = quota.QuotaLedger(conn)
    for method, calls in (("videos.insert", 1), ("videos.list", 0), ("videos.list", True), ("videos.list", 1.5)):
        with pytest.raises(ValueError):
            ledger.reserve(method, calls, now=NOW)
    assert ledger.used(NOW) == 0


def test_pacific_date_matches_tzdata_when_available():
    zoneinfo = pytest.importorskip("zoneinfo")
    try:
        pacific = zoneinfo.ZoneInfo("America/Los_Angeles")
    except zoneinfo.ZoneInfoNotFoundError:
        pytest.skip("máy không có tzdata")
    moment = datetime(2026, 1, 1, 0, 30, tzinfo=timezone.utc)
    while moment.year < 2028:                                            # qua 4 lần đổi giờ, bước lẻ để chạm mọi giờ trong ngày
        assert quota.pacific_date(moment) == moment.astimezone(pacific).date(), moment
        moment += timedelta(hours=7)
    with pytest.raises(ValueError):
        quota.pacific_date(datetime(2026, 1, 1))


def test_daily_cap_from_env():
    assert quota.daily_cap_from_env({}) == 8000
    assert quota.daily_cap_from_env({"INTEL_DATA_API_DAILY_CAP": "4000"}) == 4000
    for bad in ("0", "10001", "abc", "-5"):
        with pytest.raises(ValueError):
            quota.daily_cap_from_env({"INTEL_DATA_API_DAILY_CAP": bad})


# ---------------- CLI ----------------
def test_cli_migrate_status_and_selftest(tmp_path, capsys):
    db = tmp_path / "home" / "db" / "intel.sqlite"
    assert cli.main(["status", "--db", str(db)]) == 0
    assert "chưa có DB" in capsys.readouterr().out and not db.exists()    # status không tạo gì
    assert cli.main(["migrate", "--db", str(db)]) == 0
    assert cli.main(["migrate", "--db", str(db)]) == 0
    assert "không có gì" in capsys.readouterr().out
    before = db.read_bytes()
    assert cli.main(["status", "--db", str(db), "--json"]) == 0
    import json
    info = json.loads(capsys.readouterr().out)
    assert info["schema_version"] == info["schema_latest"] and info["quota"]["used_today_pt"] == 0
    assert {"fs", "bud", "vsd", "cl", "mim", "ck"} <= set(info["channels"]) and info["circuit_open"] == []
    assert db.read_bytes() == before                                      # status chỉ đọc
    assert cli.main(["selftest"]) == 0
    assert "selftest: 8/8 OK" in capsys.readouterr().out                 # +budget (#856)

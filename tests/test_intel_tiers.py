"""intel/report/tiers.py: danh sách trắng cột công khai; mặc định riêng tư (T1, #642; plan mục 0, 6.3)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import store  # noqa: E402
from intel.report import tiers  # noqa: E402

T = "2026-12-04T00:00:00Z"
# Giá trị mồi: nếu chuỗi nào trong đây xuất hiện ở đầu ra công khai là rò.
PRIVATE_MARKERS = ["TIEU DE HEN GIO CHUA DANG", "TIEU DE CHUA BIET TRANG THAI", "98765", "4321.5", "77.7", "2026-12-25T13:30:00Z",
                   "BINH LUAN RIENG", "oracle-vieneu-worker", "/home/intel/duong-dan", "GIA THUYET NOI BO", "TOM TAT BAI BAO"]


@pytest.fixture
def conn(tmp_path):
    c = store.open_db(tmp_path / "intel.sqlite")
    c.execute("INSERT INTO channel VALUES ('fs', 'UCabOUyNfseJfu-Xy_KXz2rw', 'Phong Thuỷ', '@fs', ?)", (T,))
    c.executemany(
        "INSERT INTO video (video_id, channel_id, title, published_at, duration_seconds, format, privacy_status) VALUES (?, 'UCfs', ?, ?, 30, 'short', ?)",
        [("pubAAAAAAAA", "Tử vi 2027 tuổi Mùi", T, "public"), ("priBBBBBBBB", "TIEU DE HEN GIO CHUA DANG", None, "private"),
         ("unkCCCCCCCC", "TIEU DE CHUA BIET TRANG THAI", None, None)])
    c.executemany(
        "INSERT INTO own_video_snapshot (video_id, captured_at, channel_id, views, likes, comments, privacy_status, scheduled_at, source) "
        "VALUES (?, ?, 'UCfs', ?, 1, 0, ?, ?, 'yt_api')",
        [("pubAAAAAAAA", T, 1200, "public", None), ("priBBBBBBBB", T, 0, "private", "2026-12-25T13:30:00Z"), ("unkCCCCCCCC", T, 0, None, None)])
    c.execute("INSERT INTO export_snapshot (snapshot_id, channel_id, export_date, export_ts, tool_version, period_id, period_start, "
              "period_end, source, manifest_checksum, content_checksum) VALUES ('s1', 'UCfs', '2026-12-04', 't', 'v2', '28d', "
              "'2026-11-06', '2026-12-03', 'reporting', 'm', 'c')")
    c.execute("INSERT INTO video_metrics_period (video_id, snapshot_id, period_id, views, watch_time_hours, subscribers, impressions, "
              "ctr_percent, average_percentage_viewed) VALUES ('pubAAAAAAAA', 's1', '28d', 1200, 4321.5, 12, 98765, 4.2, 77.7)")
    c.execute("INSERT INTO content_metadata (video_id, production_id, channel_id, notes) VALUES ('pubAAAAAAAA', 'b31_a', 'UCfs', 'GIA THUYET NOI BO')")
    c.execute("INSERT INTO comment (comment_id, video_id, channel_id, text, fetched_at) VALUES ('c1', 'pubAAAAAAAA', 'UCfs', 'BINH LUAN RIENG', ?)", (T,))
    c.execute("INSERT INTO job_run (job, started_at, finished_at, status, message, host) VALUES ('snapshot', ?, ?, 'failed', "
              "'/home/intel/duong-dan hỏng', 'oracle-vieneu-worker')", (T, T))
    c.execute("INSERT INTO news_item (item_id, source_id, url, title, summary, first_seen_at) VALUES ('n1', 'genk_tin_ict', "
              "'https://example.invalid/a', 'Tiêu đề báo', 'TOM TAT BAI BAO', ?)", (T,))
    c.execute("INSERT INTO ext_video (video_id, channel_id, title, published_at, source, first_seen_at) VALUES ('extDDDDDDDD', 'UCdt', "
              "'Video đối thủ', ?, 'yt_rss', ?)", (T, T))
    c.execute("INSERT INTO ext_video_snapshot VALUES ('extDDDDDDDD', ?, 5000, 10, 2, 'yt_api')", (T,))
    yield c
    c.close()


def public_dump(conn) -> dict:
    return {table: tiers.public_rows(conn, table) for table in sorted(tiers.PUBLIC)}


def test_whitelist_only_names_real_columns_and_new_columns_default_private(conn):
    levels = tiers.classify(conn)
    for table, columns in tiers.PUBLIC.items():
        assert table in levels, table
        assert columns <= set(levels[table]), (table, columns - set(levels[table]))
    assert not any(set(columns) & tiers.PRIVATE_FIELDS for columns in tiers.PUBLIC.values())
    conn.execute("ALTER TABLE ext_video ADD COLUMN cot_moi TEXT")
    conn.execute("CREATE TABLE bang_moi (a TEXT, views INTEGER)")
    levels = tiers.classify(conn)
    assert levels["ext_video"]["cot_moi"] == "private" and set(levels["bang_moi"].values()) == {"private"}
    assert "cot_moi" not in tiers.public_columns(conn, "ext_video")
    with pytest.raises(tiers.TierError):
        tiers.public_rows(conn, "bang_moi")


def test_private_metric_tables_and_infra_tables_have_no_public_column(conn):
    levels = tiers.classify(conn)
    all_private = {"export_snapshot", "raw_file_catalog", "import_log", "video_metrics_period", "daily_metrics", "traffic_source",
                   "retention", "content_metadata", "comment", "asset_probe", "raw_blob", "http_cache", "http_robots", "http_host", "competitor_pending", "source_call",
                   "schema_migrations"}
    for table in all_private:
        assert set(levels[table].values()) == {"private"}, table
        with pytest.raises(tiers.TierError):
            tiers.public_rows(conn, table)
    assert set(levels) == all_private | set(tiers.PUBLIC)                    # không bảng nào bị bỏ sót phân loại
    for table, column in [("own_video_snapshot", "scheduled_at"), ("own_video_snapshot", "privacy_status"), ("video", "privacy_status"),
                          ("job_run", "message"), ("job_run", "host"), ("news_item", "summary"), ("video", "first_seen_snapshot")]:
        assert not tiers.is_public(table, column), (table, column)


def test_public_export_from_sample_db_leaks_nothing_private(conn):
    dump = public_dump(conn)
    text = json.dumps(dump, ensure_ascii=False)
    for marker in PRIVATE_MARKERS:
        assert marker not in text, marker
    tiers.assert_public(dump)
    assert [row["video_id"] for row in dump["video"]] == ["pubAAAAAAAA"]                 # chỉ video đã công khai
    assert [row["video_id"] for row in dump["own_video_snapshot"]] == ["pubAAAAAAAA"]
    assert dump["own_video_snapshot"][0] == {"video_id": "pubAAAAAAAA", "captured_at": T, "channel_id": "UCfs", "views": 1200,
                                             "likes": 1, "comments": 0}
    assert dump["ext_video_snapshot"] == [{"video_id": "extDDDDDDDD", "captured_at": T, "views": 5000, "likes": 10, "comments": 2}]
    assert dump["job_run"] == [{"job": "snapshot", "started_at": T, "finished_at": T, "status": "failed", "note": None}]   # note: mã lý do công khai (migration 0003)
    assert dump["news_item"][0]["title"] == "Tiêu đề báo" and "summary" not in dump["news_item"][0]
    for table, rows in dump.items():
        for row in rows:
            assert set(row) <= tiers.PUBLIC[table], table


def test_row_filter_cannot_be_bypassed_by_caller_where(conn):
    rows = tiers.public_rows(conn, "video", "1 = 1 OR privacy_status IS NULL", order_by="video_id")
    assert [row["video_id"] for row in rows] == ["pubAAAAAAAA"]
    rows = tiers.public_rows(conn, "own_video_snapshot", "views >= ?", (0,))
    assert [row["video_id"] for row in rows] == ["pubAAAAAAAA"]
    with pytest.raises(tiers.TierError):
        tiers.public_rows(conn, "video; DROP TABLE video")


def test_assert_public_catches_nested_private_fields():
    tiers.assert_public({"fs": [{"video_id": "a", "views": 1, "nhan": "THẮNG"}]})
    for payload in ({"impressions": 1}, {"fs": [{"video_id": "a", "ctr_percent": 4.2}]}, [{"x": {"scheduled_at": "t"}}],
                    {"a": ({"watch_time_hours": 1.0},)}):
        with pytest.raises(tiers.TierError, match="riêng tư"):
            tiers.assert_public(payload)


def test_private_field_blocklist_overrides_a_careless_whitelist(conn, monkeypatch):
    monkeypatch.setitem(tiers.PUBLIC, "own_video_snapshot", tiers.PUBLIC["own_video_snapshot"] | {"scheduled_at"})
    assert not tiers.is_public("own_video_snapshot", "scheduled_at")
    assert "scheduled_at" not in tiers.public_columns(conn, "own_video_snapshot")

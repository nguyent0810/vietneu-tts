"""Phân tầng dữ liệu công khai / riêng tư (plan mục 0, 4, 6.3).

Repo đang công khai nên PR hằng ngày ai cũng đọc được. Luật:

- DANH SÁCH TRẮNG: chỉ cột có trong `PUBLIC` mới được lên PR. Bảng mới, cột mới mặc định RIÊNG TƯ.
- Lọc theo DÒNG: video của mình chỉ công khai khi `privacy_status = 'public'` (tiêu đề video hẹn giờ không được lộ);
  trạng thái chưa biết (NULL) coi như riêng tư.
- Số riêng tư (AVP, CTR, lượt hiển thị, giờ xem, sub, từ khoá tìm kiếm, giờ hẹn, bình luận, tên máy) ở lại máy.

Báo cáo công khai phải lấy dữ liệu qua `public_rows` và soát lần cuối bằng `assert_public`.
"""
from __future__ import annotations

import re
import sqlite3

PUBLIC: dict[str, frozenset[str]] = {
    # kênh và đối thủ: danh tính công khai trên YouTube
    "channel": frozenset({"kenh", "channel_id", "ten_hien_thi", "handle"}),
    "competitor": frozenset({"kenh", "channel_id", "name", "handle", "origin", "status"}),
    # video đối thủ: tiêu đề, ngày đăng, số đếm công khai
    "ext_video": frozenset({"video_id", "channel_id", "title", "published_at", "duration_seconds", "format"}),
    "ext_video_snapshot": frozenset({"video_id", "captured_at", "views", "likes", "comments"}),
    # video của mình: chỉ dòng đã công khai (xem ROW_FILTER)
    "video": frozenset({"video_id", "channel_id", "title", "published_at", "duration_seconds", "format"}),
    "own_video_snapshot": frozenset({"video_id", "captured_at", "channel_id", "views", "likes", "comments"}),
    # tín hiệu ngoài: đều lấy từ nguồn công khai
    "suggest_obs": frozenset({"kenh", "seed", "phrase", "rank", "observed_at"}),
    "trend_obs": frozenset({"geo", "title", "observed_at", "approx_traffic", "pub_at", "link"}),
    "news_item": frozenset({"item_id", "source_id", "owner_group", "url", "title", "published_at"}),
    "wiki_obs": frozenset({"project", "article", "obs_date", "views"}),
    "calendar_event": frozenset({"event_id", "kenh", "event_date", "lunar_date", "name", "kind", "source"}),
    # #856 v3: Trends đang tăng (nguồn công khai) + kênh NGOÀI dò được (danh tính, view, số người đăng ký đều công khai
    # trên YouTube; khác `subscribers` của kênh mình là số riêng tư nên cột mang tên riêng `ext_subs`)
    "trend_rising": frozenset({"kenh", "seed", "query", "value", "formatted", "observed_at"}),
    "niche_hit": frozenset({"scan_date", "kenh", "query", "video_id", "channel_id", "channel_title", "title", "published_at",
                            "views", "ext_subs", "ratio", "known"}),
    "source_halt": frozenset({"source", "day", "reason"}),
    # đề, điểm, quyết định (decisions.jsonl vốn nằm trong git công khai)
    "topic": frozenset({"topic_id", "kenh", "key", "label", "status", "first_seen_at", "last_seen_at"}),
    "topic_signal": frozenset({"topic_id", "kind", "observed_at", "value", "ref_table", "ref_id"}),
    "topic_score": frozenset({"topic_id", "score_date", "kenh", "score", "fit", "novelty", "components_json",
                              "confidence", "weights_version"}),
    "decision": frozenset({"ngay", "kenh", "topic_id", "quyet", "ly_do"}),
    # vận hành: chỉ trạng thái, không thông điệp lỗi hay tên máy
    "job_run": frozenset({"job", "started_at", "finished_at", "status", "note"}),
    "quota_ledger": frozenset({"api", "pt_date", "method", "units", "calls"}),
}

# Điều kiện dòng bắt buộc khi đọc bảng cho tầng công khai.
ROW_FILTER: dict[str, str] = {
    "video": "privacy_status = 'public'",
    "own_video_snapshot": "privacy_status = 'public'",
}

# Tên trường không bao giờ được xuất hiện trong dữ liệu công khai, dù ai đó lỡ thêm vào danh sách trắng.
PRIVATE_FIELDS = frozenset({
    "impressions", "ctr_percent", "watch_time_hours", "subscribers", "subscribers_net", "average_view_duration_seconds",
    "average_percentage_viewed", "engaged_views", "stayed_to_watch_percent", "retention_percent", "scheduled_at",
    "privacy_status", "message", "host", "text", "summary", "hypothesis", "notes", "last_error", "file_path", "rel_path",
})

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class TierError(ValueError):
    pass


def is_public(table: str, column: str) -> bool:
    return column in PUBLIC.get(table, ()) and column not in PRIVATE_FIELDS


def _columns(conn: sqlite3.Connection, table: str) -> list[str]:
    if not _IDENT.match(table):
        raise TierError(f"tên bảng không hợp lệ: {table!r}")
    return [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]


def classify(conn: sqlite3.Connection) -> dict[str, dict[str, str]]:
    """Mọi cột của mọi bảng -> 'public' | 'private'. Cột không có trong danh sách trắng là 'private'."""
    tables = [row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    return {table: {column: "public" if is_public(table, column) else "private" for column in _columns(conn, table)}
            for table in tables}


def public_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    """Cột công khai của bảng theo thứ tự schema; bảng không có cột công khai nào thì TierError."""
    columns = [column for column in _columns(conn, table) if is_public(table, column)]
    if not columns:
        raise TierError(f"bảng {table!r} không có cột công khai")
    return columns


def public_rows(conn: sqlite3.Connection, table: str, where: str = "", params: tuple = (), order_by: str = "") -> list[dict]:
    """Đọc bảng cho tầng công khai: chỉ cột trong danh sách trắng, luôn kèm điều kiện dòng của bảng.

    `where`/`order_by` là mảnh SQL do CODE viết (không nhận chuỗi từ dữ liệu ngoài); giá trị đi qua `params`."""
    columns = public_columns(conn, table)
    clauses = [f"({ROW_FILTER[table]})"] if table in ROW_FILTER else []
    if where:
        clauses.append(f"({where})")
    sql = f"SELECT {', '.join(columns)} FROM {table}"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    if order_by:
        sql += f" ORDER BY {order_by}"
    return [dict(zip(columns, row)) for row in conn.execute(sql, params)]


def assert_public(payload: object, path: str = "$") -> None:
    """Soát lần cuối một cấu trúc JSON sắp lên PR: không khoá nào (ở mọi tầng lồng) thuộc PRIVATE_FIELDS."""
    if isinstance(payload, dict):
        for key, value in payload.items():
            if str(key) in PRIVATE_FIELDS:
                raise TierError(f"trường riêng tư lọt vào dữ liệu công khai: {path}.{key}")
            assert_public(value, f"{path}.{key}")
    elif isinstance(payload, (list, tuple)):
        for index, value in enumerate(payload):
            assert_public(value, f"{path}[{index}]")

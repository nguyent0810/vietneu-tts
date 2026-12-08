-- Migration 0004 (T6, ticket 183): danh sách đối thủ sạch theo ngách.
-- SQLite không sửa được CHECK nên dựng lại bảng `competitor` để thêm hai trạng thái:
--   'muted'    Lead tắt tay (`python -m intel competitor mute`) hoặc bị dọn lần đầu; giữ nguyên dữ liệu, không theo dõi nữa;
--   'rejected' bộ lọc liên quan loại lúc dò (tiêu đề lệch ngách); `note` ghi lý do, giữ dòng để không dò/kiểm lại.
-- Chỉ có 'active' được feeds/radar/top_breakouts đọc. Không bảng nào trỏ khoá ngoại vào `competitor`.
CREATE TABLE competitor_new (
    kenh            TEXT NOT NULL,
    channel_id      TEXT NOT NULL,
    name            TEXT,
    handle          TEXT,
    origin          TEXT NOT NULL CHECK (origin IN ('fixed', 'auto')),
    status          TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused', 'dropped', 'muted', 'rejected')),
    first_seen_at   TEXT NOT NULL,
    last_checked_at TEXT,
    note            TEXT,
    PRIMARY KEY (kenh, channel_id)
);
INSERT INTO competitor_new (kenh, channel_id, name, handle, origin, status, first_seen_at, last_checked_at, note)
    SELECT kenh, channel_id, name, handle, origin, status, first_seen_at, last_checked_at, note FROM competitor;
DROP TABLE competitor;
ALTER TABLE competitor_new RENAME TO competitor;

-- Đối thủ cố định mới chỉ có handle (hồ sơ kênh hoặc `competitor add`): chờ `yt_api.resolve_handles` đổi ra channel_id.
-- Hỏi hụt thì ghi lần thử để không gọi lại quá một lần/ngày. `force_active` = 1 khi Lead `add` tay: resolve xong thì bật
-- 'active' kể cả kênh đang 'muted'; hạt giống hồ sơ (0) không tự bật lại kênh Lead đã mute.
CREATE TABLE competitor_pending (
    kenh          TEXT NOT NULL,
    handle        TEXT NOT NULL COLLATE NOCASE,
    name          TEXT,
    added_at      TEXT NOT NULL,
    last_tried_at TEXT,
    tries         INTEGER NOT NULL DEFAULT 0,
    note          TEXT,
    force_active  INTEGER NOT NULL DEFAULT 0 CHECK (force_active IN (0, 1)),
    PRIMARY KEY (kenh, handle)
);

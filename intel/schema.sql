-- ============================================================================
-- SCHEMA QUY CHUẨN: YOUTUBE WEEKLY INTELLIGENCE ENGINE (DuckDB & SQLite)
-- Ticket #64 / Task 78bf - 28/10/2026 (Bản sửa theo Codex Review 78br)
-- Thiết kế tối ưu cho phân tích tất định (Deterministic Engine), chống nhân đôi
-- và thực thi nghiêm ngặt luật không cộng trùng cửa sổ 28 ngày.
-- ============================================================================

-- Bảng 1: Lịch sử và siêu dữ liệu các lần xuất / thu thập (Snapshot Identity)
-- Khóa snapshot gồm channel + export_date + export_ts + tool_version + period_id
-- Phân biệt được 2 bản thu cùng ngày (vd: FS 17:07 tool v1 và FS 20:04 tool v2), không ghi đè lịch sử.
CREATE TABLE IF NOT EXISTS export_snapshot (
    snapshot_id          TEXT PRIMARY KEY,       -- {channel_id}_{export_date}_{ts}_{tool_version}_{period_id}
    channel_id           TEXT NOT NULL,          -- UCQRsHSC8dBcLvCvrj7CLvKA (BUD) hoặc UCabOUyNfseJfu-Xy_KXz2rw (FS)
    export_date          DATE NOT NULL,          -- Ngày thực hiện thu thập (vd: 2026-10-28)
    export_ts            TEXT NOT NULL,          -- Giờ/thời điểm thu thập (vd: '2026-10-28T17:07:06')
    tool_version         TEXT NOT NULL,          -- Phiên bản công cụ thu thập ('v1', 'v2')
    period_id            TEXT NOT NULL,          -- '7d', '28d', '90d', '365d', 'lifetime'
    period_start         DATE NOT NULL,          -- Ngày đầu tiên của kỳ báo cáo
    period_end           DATE NOT NULL,          -- Ngày cuối cùng của kỳ báo cáo (lùi 1 ngày so với ngày thu do timezone PT)
    timezone             TEXT NOT NULL DEFAULT 'America/Los_Angeles', -- Múi giờ Studio (PT)
    source               TEXT NOT NULL,          -- 'webauto_studio', 'manual_export', 'analytics_api'
    manifest_checksum    TEXT NOT NULL,          -- SHA256 của file manifest.json
    content_checksum     TEXT NOT NULL,          -- SHA256 tổng bộ toàn bộ file raw (băm từng file + băm tổng bộ)
    raw_files_count      INTEGER NOT NULL DEFAULT 0, -- Số lượng file raw trong snapshot
    collected_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_snapshot UNIQUE (channel_id, export_date, export_ts, tool_version, period_id)
);

-- Bảng 2: Danh mục File Raw Bất Biến (Raw Files Immutable Catalog)
-- Lưu vết toàn bộ đường dẫn + checksum SHA256 của MỌI file raw trong từng snapshot (không chỉ 2 file).
CREATE TABLE IF NOT EXISTS raw_file_catalog (
    catalog_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    snapshot_id          TEXT NOT NULL,          -- FK tới export_snapshot
    file_path            TEXT NOT NULL,          -- Đường dẫn tương đối (vd: 'raw/videos__28d/table.csv')
    report_name          TEXT NOT NULL,          -- 'videos', 'daily', 'traffic_source', 'geography', etc.
    period_id            TEXT NOT NULL,          -- '28d', 'lifetime', etc.
    file_type            TEXT NOT NULL,          -- 'table', 'chart', 'totals'
    row_count            INTEGER NOT NULL,       -- Số dòng dữ liệu trong CSV
    byte_size            INTEGER NOT NULL,       -- Kích thước byte
    sha256_checksum      TEXT NOT NULL,          -- Băm SHA256 nội dung file thô
    encoding             TEXT NOT NULL DEFAULT 'utf-8', -- 'utf-8' (0/270 raw CSV có BOM)
    created_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_raw_file UNIQUE (snapshot_id, file_path),
    FOREIGN KEY (snapshot_id) REFERENCES export_snapshot(snapshot_id)
);

-- Bảng 3: Nhật Ký Nhập Liệu (Import Run Log)
-- Lưu vết từng phiên chạy script/engine nạp dữ liệu. Đảm bảo tính Idempotent:
-- Nếu chạy lại trên cùng dữ liệu, snapshot và dữ liệu không bị nhân đôi, nhưng import_log ghi nhận thêm dòng với status DUPLICATE_SKIPPED.
CREATE TABLE IF NOT EXISTS import_log (
    import_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    snapshot_id          TEXT NOT NULL,
    invoked_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status               TEXT NOT NULL,          -- 'SUCCESS', 'DUPLICATE_SKIPPED', 'DUPLICATE_CONTENT', 'FAILED'
    records_read         INTEGER NOT NULL DEFAULT 0,
    records_inserted     INTEGER NOT NULL DEFAULT 0,
    records_skipped_duplicate INTEGER NOT NULL DEFAULT 0,
    message              TEXT
);

-- Bảng 4: Danh mục thực thể Video (Entity Registry)
CREATE TABLE IF NOT EXISTS video (
    video_id             TEXT PRIMARY KEY,       -- 11 ký tự YouTube ID (vd: 'yDli9ABZTPM')
    channel_id           TEXT NOT NULL,          -- Channel ID sở hữu
    title                TEXT NOT NULL,          -- Tiêu đề video
    published_at         TIMESTAMP,              -- Thời điểm công khai
    duration_seconds     INTEGER NOT NULL,       -- Độ dài video tính bằng giây
    format               TEXT CHECK(format IN ('short', 'long')), -- 'short' (<= 180s) hoặc 'long' (> 180s)
    first_seen_snapshot  TEXT,                   -- Snapshot đầu tiên ghi nhận video này
    created_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Bảng 5: Số liệu định kỳ theo Video (Video Period Snapshot Metrics)
CREATE TABLE IF NOT EXISTS video_metrics_period (
    video_id                        TEXT NOT NULL,
    snapshot_id                     TEXT NOT NULL,
    period_id                       TEXT NOT NULL, -- '7d', '28d', '90d', '365d', 'lifetime'
    views                           INTEGER NOT NULL DEFAULT 0,
    watch_time_hours                REAL NOT NULL DEFAULT 0.0,
    subscribers                     INTEGER NOT NULL DEFAULT 0,
    impressions                     INTEGER,       -- Studio có, Analytics API KHÔNG có
    ctr_percent                     REAL,          -- Studio có, Analytics API KHÔNG có
    average_view_duration_seconds   INTEGER NOT NULL DEFAULT 0,
    average_percentage_viewed       REAL NOT NULL DEFAULT 0.0,
    engaged_views                   INTEGER,       -- Shorts engaged views
    stayed_to_watch_percent         REAL,          -- Tỷ lệ ở lại xem (Stayed to watch / Viewed)
    PRIMARY KEY (video_id, snapshot_id, period_id),
    FOREIGN KEY (video_id) REFERENCES video(video_id),
    FOREIGN KEY (snapshot_id) REFERENCES export_snapshot(snapshot_id)
);

-- Bảng 6: Số liệu theo ngày (Daily Metrics - Atomic Time Series)
-- NGUYÊN TẮC VÀNG: MỌI PHÉP TÍNH TỔNG CỘNG / XU HƯỚNG DÀI HẠN BẮT BUỘC PHẢI DÙNG BẢNG NÀY.
-- KHÔNG ĐƯỢC CỘNG CÁC DÒNG 28 NGÀY LẠI VỚI NHAU.
CREATE TABLE IF NOT EXISTS daily_metrics (
    channel_id       TEXT NOT NULL,
    metric_date      DATE NOT NULL,
    video_id         TEXT NOT NULL DEFAULT '__channel__', -- '__channel__': tổng kênh; có YouTube ID: từng video
    snapshot_id      TEXT NOT NULL,
    source           TEXT NOT NULL,          -- 'totals_csv', 'chart_csv', 'analytics_api'
    views            INTEGER NOT NULL DEFAULT 0,
    watch_time_hours REAL NOT NULL DEFAULT 0.0,
    subscribers_net  INTEGER NOT NULL DEFAULT 0,
    impressions      INTEGER,
    PRIMARY KEY (channel_id, metric_date, video_id, snapshot_id, source),
    FOREIGN KEY (snapshot_id) REFERENCES export_snapshot(snapshot_id)
);

-- Bảng 7: Phân rã Nguồn Lưu Lượng (Traffic Source Breakdown)
-- Bắt buộc để đánh giá packaging, SEO (#63) và tách Shorts Feed vs Tìm kiếm vs Đề xuất.
CREATE TABLE IF NOT EXISTS traffic_source (
    channel_id                    TEXT NOT NULL,
    snapshot_id                   TEXT NOT NULL,
    period_id                     TEXT NOT NULL,
    video_id                      TEXT NOT NULL DEFAULT '__channel__', -- '__channel__': toàn kênh
    source_type                   TEXT NOT NULL, -- 'Shorts feed', 'YouTube search', 'Browse features', 'Suggested videos', etc.
    views                         INTEGER NOT NULL DEFAULT 0,
    watch_time_hours              REAL NOT NULL DEFAULT 0.0,
    impressions                   INTEGER,       -- Studio v2 có, v1 thiếu
    ctr_percent                   REAL,          -- Studio v2 có, v1 thiếu
    average_view_duration_seconds INTEGER NOT NULL DEFAULT 0,
    average_percentage_viewed     REAL NOT NULL DEFAULT 0.0,
    PRIMARY KEY (channel_id, snapshot_id, period_id, video_id, source_type),
    FOREIGN KEY (snapshot_id) REFERENCES export_snapshot(snapshot_id)
);

-- Bảng 8: Đường cong giữ chân người xem (Retention Curves)
CREATE TABLE IF NOT EXISTS retention (
    video_id          TEXT NOT NULL,
    snapshot_id       TEXT NOT NULL,
    elapsed_ratio     REAL NOT NULL,          -- 0.02 (cold open/hook), 0.25, 0.50, 0.75, 1.00
    retention_percent REAL NOT NULL,         -- Tỷ lệ % người xem còn giữ lại tại mốc đó
    PRIMARY KEY (video_id, snapshot_id, elapsed_ratio),
    FOREIGN KEY (video_id) REFERENCES video(video_id),
    FOREIGN KEY (snapshot_id) REFERENCES export_snapshot(snapshot_id)
);

-- Bảng 9: Metadata Sản Xuất (Production Content Metadata)
-- Nối trực tiếp từ production plan / manifest thông qua video_id.
CREATE TABLE IF NOT EXISTS content_metadata (
    video_id                 TEXT PRIMARY KEY,
    production_id            TEXT NOT NULL,  -- Mã kế hoạch (vd: 'L_fs_13', 'b31_a')
    channel_id               TEXT NOT NULL,
    series                   TEXT,           -- Dòng nội dung (vd: '2027', 'namsinh_menh', 'nhanqua', 'phapcu')
    lane                     TEXT,           -- Phân làn sản xuất ('long', 'short_lookup', 'short_story')
    style                    TEXT,           -- Visual style (vd: 'dongho_long', 'silence', 'ink_bleed')
    voice                    TEXT,           -- Model giọng đọc / TTS profile
    planned_duration_seconds INTEGER,        -- Thời lượng dự kiến lúc lập kịch bản
    topic_cluster            TEXT,           -- Cụm đề tài phân loại tự động
    hook_type                TEXT,           -- Phân loại mở đầu ('cau_hoi', 'nghich_ly', 'ke_chuyen', 'tieu_de')
    narrative_structure      TEXT,           -- Cấu trúc kể chuyện ('3_hoi', 'danh_sach', 'giai_ma')
    thumbnail_variant        TEXT,           -- Mã variant thumbnail A/B (vd: 'A_tieu_de_to', 'B_can_mat')
    script_word_count        INTEGER,        -- Số chữ trong lời thoại
    pacing_wpm               REAL,           -- Tốc độ nói (Words Per Minute)
    visuals_count            INTEGER,        -- Số phân cảnh visual / đổi khung hình
    tags                     TEXT,           -- Chuỗi từ khoá SEO
    notes                    TEXT,
    FOREIGN KEY (video_id) REFERENCES video(video_id)
);

-- ============================================================================
-- LUẬT KHÔNG CỘNG TRÙNG CỬA SỔ 28 NGÀY (ANTI-OVERLAPPING AGGREGATION RULE)
-- ============================================================================
-- CẢNH BÁO: Bảng `video_metrics_period` lưu các ảnh chụp định kỳ (moving window).
-- Muốn tính tổng tháng/quý/năm, BẮT BUỘC query từ `daily_metrics`.
CREATE VIEW IF NOT EXISTS v_clean_monthly_channel_summary AS
SELECT
    channel_id,
    strftime('%Y-%m', metric_date) AS ym,
    MIN(metric_date) AS start_date,
    MAX(metric_date) AS end_date,
    COUNT(DISTINCT metric_date) AS active_days,
    SUM(views) AS total_views,
    ROUND(SUM(watch_time_hours), 2) AS total_watch_hours,
    SUM(subscribers_net) AS net_subscribers
FROM daily_metrics
WHERE video_id = '__channel__' AND source = 'totals_csv'
GROUP BY channel_id, strftime('%Y-%m', metric_date);

-- Migration 0002: bảng nền của intel/ (plan oracle_intel 04/12, mục 1.3; issue #642, T1).
-- Migration 0001 là intel/schema.sql (9 bảng weekly_intel của #64, giữ nguyên văn).
-- Quy ước: thời điểm là chuỗi ISO-8601 UTC 'YYYY-MM-DDTHH:MM:SSZ' do code truyền vào (không dùng CURRENT_TIMESTAMP
-- để chạy lại ra cùng kết quả). Cột mới mặc định thuộc tầng RIÊNG TƯ; muốn lên PR phải thêm vào intel/report/tiers.py.

-- Bảng `video` (0001) không có trạng thái công khai: thiếu nó thì không thể lọc tiêu đề video hẹn giờ khỏi tầng công khai.
ALTER TABLE video ADD COLUMN privacy_status TEXT;        -- 'public' | 'unlisted' | 'private'; NULL = chưa biết (coi như riêng tư)

-- Kho raw bất biến, định địa chỉ theo nội dung: raw/YYYY/MM/DD/<nguồn>/<sha256>.gz
CREATE TABLE raw_blob (
    sha256        TEXT PRIMARY KEY,           -- băm nội dung CHƯA nén
    source        TEXT NOT NULL,              -- nguồn ghi nhận lần đầu (vd 'yt_rss', 'reporting')
    rel_path      TEXT NOT NULL UNIQUE,       -- đường dẫn tương đối dưới thư mục raw
    byte_size     INTEGER NOT NULL,           -- cỡ chưa nén
    gz_size       INTEGER NOT NULL,
    url           TEXT,                       -- đã che key=/token= (intel.redact.scrub)
    content_type  TEXT,
    first_seen_at TEXT NOT NULL
);

-- Trạng thái HTTP lịch sự (intel/http.py)
CREATE TABLE http_cache (
    url           TEXT PRIMARY KEY,           -- đã che key=/token=
    etag          TEXT,
    last_modified TEXT,
    sha256        TEXT,                       -- băm thân của lần 200 gần nhất
    status        INTEGER NOT NULL,
    fetched_at    REAL NOT NULL               -- epoch giây
);
CREATE TABLE http_robots (
    origin        TEXT PRIMARY KEY,           -- scheme://host[:port]
    status        INTEGER NOT NULL,           -- mã HTTP; 0 = lỗi mạng
    body          TEXT NOT NULL DEFAULT '',
    fetched_at    REAL NOT NULL,
    expires_at    REAL NOT NULL
);
CREATE TABLE http_host (
    host            TEXT PRIMARY KEY,
    last_request_at REAL NOT NULL DEFAULT 0,
    fail_count      INTEGER NOT NULL DEFAULT 0,   -- số lượt hỏng LIÊN TIẾP
    open_until      REAL NOT NULL DEFAULT 0,      -- ngắt mạch tới thời điểm này
    last_error      TEXT
);

-- Kênh của mình và đối thủ
CREATE TABLE channel (
    kenh          TEXT PRIMARY KEY,           -- 'fs', 'bud', 'vsd', 'cl', 'mim', 'ck'
    channel_id    TEXT UNIQUE,                -- UC…; NULL khi chưa biết
    ten_hien_thi  TEXT,
    handle        TEXT,
    updated_at    TEXT NOT NULL
);
CREATE TABLE competitor (
    kenh            TEXT NOT NULL,
    channel_id      TEXT NOT NULL,
    name            TEXT,
    handle          TEXT,
    origin          TEXT NOT NULL CHECK (origin IN ('fixed', 'auto')),
    status          TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused', 'dropped')),
    first_seen_at   TEXT NOT NULL,
    last_checked_at TEXT,
    note            TEXT,
    PRIMARY KEY (kenh, channel_id)
);
CREATE TABLE ext_video (
    video_id         TEXT PRIMARY KEY,
    channel_id       TEXT NOT NULL,
    title            TEXT NOT NULL,
    published_at     TEXT,
    duration_seconds INTEGER,
    format           TEXT CHECK (format IN ('short', 'long')),
    source           TEXT NOT NULL,           -- 'yt_rss' | 'yt_api'
    first_seen_at    TEXT NOT NULL
);
CREATE INDEX ix_ext_video_channel ON ext_video (channel_id, published_at);
CREATE TABLE ext_video_snapshot (
    video_id    TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    views       INTEGER NOT NULL,
    likes       INTEGER,
    comments    INTEGER,
    source      TEXT NOT NULL,
    PRIMARY KEY (video_id, captured_at),
    FOREIGN KEY (video_id) REFERENCES ext_video (video_id)
);
CREATE TABLE own_video_snapshot (
    video_id       TEXT NOT NULL,
    captured_at    TEXT NOT NULL,
    channel_id     TEXT NOT NULL,
    views          INTEGER NOT NULL,          -- view trọn đời tại lúc chụp (Data API), không trộn với Analytics
    likes          INTEGER,
    comments       INTEGER,
    privacy_status TEXT,                      -- NULL = chưa biết (coi như riêng tư)
    scheduled_at   TEXT,                      -- giờ hẹn: riêng tư
    source         TEXT NOT NULL,
    PRIMARY KEY (video_id, captured_at)
);
CREATE INDEX ix_own_snapshot_channel ON own_video_snapshot (channel_id, captured_at);

-- Tín hiệu ngoài
CREATE TABLE suggest_obs (
    kenh        TEXT NOT NULL,
    seed        TEXT NOT NULL,
    phrase      TEXT NOT NULL,
    rank        INTEGER NOT NULL,
    observed_at TEXT NOT NULL,
    PRIMARY KEY (kenh, seed, phrase, observed_at)
);
CREATE TABLE trend_obs (
    geo            TEXT NOT NULL,
    title          TEXT NOT NULL,
    observed_at    TEXT NOT NULL,
    approx_traffic INTEGER,
    pub_at         TEXT,
    link           TEXT,
    PRIMARY KEY (geo, title, observed_at)
);
CREATE TABLE news_item (
    item_id       TEXT PRIMARY KEY,           -- sha256 của URL đã chuẩn hoá
    source_id     TEXT NOT NULL,
    owner_group   TEXT,                       -- nhóm chủ báo (đếm nguồn độc lập)
    url           TEXT NOT NULL UNIQUE,
    title         TEXT NOT NULL,
    summary       TEXT CHECK (summary IS NULL OR length(summary) <= 300),
    published_at  TEXT,
    first_seen_at TEXT NOT NULL
);
CREATE TABLE wiki_obs (
    project   TEXT NOT NULL,                  -- 'vi.wikipedia' | 'en.wikipedia'
    article   TEXT NOT NULL,
    obs_date  TEXT NOT NULL,
    views     INTEGER NOT NULL,
    PRIMARY KEY (project, article, obs_date)
);
CREATE TABLE calendar_event (
    event_id   TEXT PRIMARY KEY,
    kenh       TEXT NOT NULL,
    event_date TEXT NOT NULL,                 -- dương lịch
    lunar_date TEXT,
    name       TEXT NOT NULL,
    kind       TEXT NOT NULL,
    source     TEXT NOT NULL                  -- 'fs_calendar' | 'calendar_events.json'
);
CREATE INDEX ix_calendar_event_date ON calendar_event (kenh, event_date);

-- Đề và điểm (không xoá tín hiệu cũ: cần đo tăng tốc qua nhiều ngày)
CREATE TABLE topic (
    topic_id      TEXT PRIMARY KEY,
    kenh          TEXT NOT NULL,
    key           TEXT NOT NULL,              -- khoá đề đã chuẩn hoá
    label         TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'open',
    first_seen_at TEXT NOT NULL,
    last_seen_at  TEXT NOT NULL,
    UNIQUE (kenh, key)
);
CREATE TABLE topic_signal (
    signal_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id    TEXT NOT NULL,
    kind        TEXT NOT NULL CHECK (kind IN ('V', 'A', 'S', 'W', 'T', 'N', 'C')),
    observed_at TEXT NOT NULL,
    value       REAL NOT NULL,
    ref_table   TEXT NOT NULL DEFAULT '',
    ref_id      TEXT NOT NULL DEFAULT '',
    UNIQUE (topic_id, kind, observed_at, ref_table, ref_id),
    FOREIGN KEY (topic_id) REFERENCES topic (topic_id)
);
CREATE TABLE topic_score (
    topic_id        TEXT NOT NULL,
    score_date      TEXT NOT NULL,
    kenh            TEXT NOT NULL,
    score           REAL NOT NULL,
    fit             REAL NOT NULL,
    novelty         REAL NOT NULL,
    components_json TEXT NOT NULL,            -- {"V":…, "A":…, …}
    confidence      TEXT NOT NULL,
    weights_version TEXT NOT NULL,
    PRIMARY KEY (topic_id, score_date),
    FOREIGN KEY (topic_id) REFERENCES topic (topic_id)
);
CREATE TABLE decision (                       -- đọc từ docs/intel/decisions.jsonl (Lead ghi, máy chỉ đọc)
    ngay        TEXT NOT NULL,
    kenh        TEXT NOT NULL,
    topic_id    TEXT NOT NULL,
    quyet       TEXT NOT NULL CHECK (quyet IN ('lay', 'loai', 'de_sau')),
    ly_do       TEXT,
    imported_at TEXT NOT NULL,
    PRIMARY KEY (ngay, kenh, topic_id)
);

-- Vận hành
CREATE TABLE quota_ledger (
    entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
    api      TEXT NOT NULL,                   -- 'youtube_data'
    pt_date  TEXT NOT NULL,                   -- ngày giờ Thái Bình Dương (quota Data API đặt lại 00:00 PT)
    method   TEXT NOT NULL,                   -- 'videos.list', 'search.list', …
    units    INTEGER NOT NULL,
    calls    INTEGER NOT NULL,
    job      TEXT NOT NULL DEFAULT '',
    at       TEXT NOT NULL
);
CREATE INDEX ix_quota_day ON quota_ledger (api, pt_date);
CREATE TABLE job_run (
    run_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    job         TEXT NOT NULL,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    status      TEXT NOT NULL CHECK (status IN ('running', 'ok', 'failed', 'skipped')),
    exit_code   INTEGER,
    message     TEXT,                         -- riêng tư: có thể chứa đường dẫn máy
    host        TEXT                          -- riêng tư: không đưa tên/IP máy lên PR
);
CREATE INDEX ix_job_run_job ON job_run (job, started_at);

-- Việc nặng (T5)
CREATE TABLE comment (
    comment_id     TEXT PRIMARY KEY,
    video_id       TEXT NOT NULL,
    channel_id     TEXT NOT NULL,
    text           TEXT NOT NULL,
    like_count     INTEGER,
    published_at   TEXT,
    is_own_channel INTEGER NOT NULL DEFAULT 0,
    fetched_at     TEXT NOT NULL
);
CREATE INDEX ix_comment_video ON comment (video_id);
CREATE TABLE asset_probe (
    probe_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    url         TEXT NOT NULL,
    kind        TEXT NOT NULL,                -- 'link' | 'image' | 'video'
    checked_at  TEXT NOT NULL,
    status      TEXT NOT NULL,
    http_status INTEGER,
    byte_size   INTEGER,
    phash       TEXT,
    note        TEXT
);
CREATE INDEX ix_asset_probe_url ON asset_probe (url, checked_at);

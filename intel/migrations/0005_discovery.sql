-- Migration 0005 (#856, intel v3): tìm từ khoá + ngách đang lên, trong free tier.
--
-- source_call : sổ MỌI lượt hỏi nguồn không khoá (gợi ý YouTube, Google Trends), kể cả lượt hỏng, theo ngày giờ VN.
--               Trần truy vấn/ngày đếm trên bảng này (không đếm theo raw: lượt hỏng không để lại raw).
-- source_halt : nguồn đã dừng trong ngày (429, đổi khuôn, hỏng liên tiếp). Lượt radar sau cùng ngày thấy dòng này thì
--               bỏ qua nguồn, không gõ cửa lại.
-- trend_rising: "truy vấn liên quan — đang tăng" của Google Trends cho từ hạt giống của từng kênh (tín hiệu T theo kênh).
-- niche_hit   : kết quả dò kênh/ngách mới mỗi tuần (search.list 7 ngày + videos.list + channels.list). Chỉ để ĐỀ XUẤT
--               trong báo cáo; không bao giờ tự thêm vào `competitor` (Lead duyệt bằng `intel competitor add`).
CREATE TABLE source_call (
    call_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    source    TEXT NOT NULL,                  -- 'suggest' | 'trends_rising'
    day       TEXT NOT NULL,                  -- ngày giờ VN (YYYY-MM-DD)
    query     TEXT NOT NULL,
    called_at TEXT NOT NULL,
    status    INTEGER NOT NULL                -- mã HTTP; 0 = lỗi mạng / không đọc được
);
CREATE INDEX ix_source_call_day ON source_call (source, day);
CREATE INDEX ix_source_call_query ON source_call (source, query, called_at);

CREATE TABLE source_halt (
    source    TEXT NOT NULL,
    day       TEXT NOT NULL,
    reason    TEXT NOT NULL,                  -- mã công khai: 'rate_limited' | 'parse_error' | 'http_error'
    halted_at TEXT NOT NULL,
    PRIMARY KEY (source, day)
);

CREATE TABLE trend_rising (
    kenh        TEXT NOT NULL,
    seed        TEXT NOT NULL,
    query       TEXT NOT NULL,
    value       INTEGER,                      -- % tăng; "Breakout" của Trends ghi theo số Trends trả (thường >= 5000)
    formatted   TEXT,                         -- nguyên văn Trends: "+250%", "Breakout"/"Tăng đột biến"
    observed_at TEXT NOT NULL,
    PRIMARY KEY (kenh, seed, query, observed_at)
);
CREATE INDEX ix_trend_rising_kenh ON trend_rising (kenh, observed_at);

CREATE TABLE niche_hit (
    scan_date     TEXT NOT NULL,              -- ngày giờ VN của lượt dò
    kenh          TEXT NOT NULL,
    query         TEXT NOT NULL,
    video_id      TEXT NOT NULL,
    channel_id    TEXT NOT NULL,
    channel_title TEXT,
    title         TEXT NOT NULL,
    published_at  TEXT,
    views         INTEGER NOT NULL,
    ext_subs      INTEGER,                    -- số người đăng ký CÔNG KHAI của kênh NGOÀI (NULL khi kênh ẩn số)
    ratio         REAL,                       -- views / max(ext_subs, 100)
    known         INTEGER NOT NULL DEFAULT 0, -- 1 = kênh đã có trong `competitor` của kênh này (mọi trạng thái)
    PRIMARY KEY (scan_date, kenh, video_id)
);
CREATE INDEX ix_niche_hit_channel ON niche_hit (kenh, channel_id);

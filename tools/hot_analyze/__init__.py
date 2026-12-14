"""O5 (#778): phân tích video đối thủ đang nóng — VÌ SAO họ thắng, đo bằng số, không đoán.

Chạy đêm trên máy nhà (macserver). Chọn video từ intel daily JSON, tải metadata/phụ đề/thumbnail/media qua yt-dlp
(không cookie, không proxy, dừng ngay khi bị chặn bot / 429), đo SEO, thumbnail, lời, âm thanh, dựng; ghi JSON + MD.
Thiếu số -> null + lý do, không bao giờ đoán. Xem docs/ops/hot_analyze.md.
"""
SCHEMA_VERSION = 1
TOOL_VERSION = "0.1.0"

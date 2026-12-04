-- Migration 0003 (T2, radar đề nóng): mã lý do công khai cho một lượt chạy nguồn.
-- `job_run.message` là riêng tư (có thể chứa đường dẫn máy); `note` chỉ nhận mã ngắn trong bảng cố định ở
-- intel/sources/base.py (vd 'tos_blocked', 'no_api_key', 'http_error') nên được lên báo cáo ("Sức khoẻ nguồn").
ALTER TABLE job_run ADD COLUMN note TEXT;

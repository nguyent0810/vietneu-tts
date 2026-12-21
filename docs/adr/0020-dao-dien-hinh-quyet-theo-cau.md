# Đạo diễn hình quyết theo từng câu; thứ bậc nguồn là gợi ý, không phải tỉ lệ

Trạng thái: chấp nhận (21/12/2026). ADR-0004 (thứ bậc nguồn hình) đã huỷ 29/10; thứ bậc hiện hành là `archival_first` (chủ kênh 18/12, `tools/long/media_plan.py`). ADR này nói ai quyết và quyết thế nào. Lead quyết theo ADR-0021.

## Bối cảnh

Chủ kênh gợi ý cho Long FS: ảnh AI cho cảnh đặc trưng phong thuỷ/tử vi; chòm sao, tinh tượng lấy Commons; bảng biểu đồ bằng cảnh HyperFrames xoay vòng; mục tiêu "hay, hấp dẫn mà giảm AI". Lead chép nguyên thành phân bổ cứng trong brief thợ. Chủ kênh chỉnh: "không phải cách chia cố định, xem lại bộ điều phối và handbook, em là đạo diễn hình ảnh, toàn quyền quyết, anh chỉ tư vấn".

Audit 21/12 (`docs/research/2026-12-21-audit-dieu-phoi.md`): bộ điều phối `media_plan.py` khi chạy tự động trên Tam Tai cho bản kém hơn bản tuyển tay (stock 13,5% dù trần 5%, chữ 29,9%, 30 ảnh khác nhau).

## Quyết định

1. Lead làm đạo diễn: mỗi Long có `director.md` theo `creator_v2/docs/pm/dao-dien-hinh-anh.md` (cảm xúc → câu chuyện → nhịp; hình "làm việc" hơn hình "không khí").
2. Quyết theo câu: câu giải thích cơ chế/số/bảng → cảnh dữ liệu vẽ dần; khoảnh khắc/cảm xúc → ảnh/clip đúng nghĩa; tư liệu thật khi có đúng chủ thể; AI khi không có tư liệu; FS không người.
3. Gợi ý của chủ kênh là thứ bậc ưu tiên mặc định, không phải tỉ lệ. Brief thợ ghi nguyên tắc, không ghi phần trăm.
4. Bộ điều phối vẫn là công cụ chính; khi nó cho bản kém (lỗi đã biết ở runbook mục 7), Lead giữ bản tuyển tay và ghi lý do vào `director.md`.

## Hệ quả

- Tam Tai 21/12: giữ bản tay (HyperFrames ~47%, Commons ~37%, AI ~15%, stock ~0,4%).
- Sửa bộ điều phối theo thứ tự ở audit, để lần sau bản máy dùng được.

# docs/intel: báo cáo của máy research

Thư mục này chứa báo cáo công khai do máy research `intel` (Oracle) sinh ra. Máy chạy `python3 -m intel pr` lúc
06:00 giờ VN, mở hoặc cập nhật **một** PR cuốn chiếu từ nhánh `intel/daily`, mỗi ngày một commit.

- `daily/YYYY/MM/YYYY-MM-DD.md`: báo cáo ngày cho Lead đọc (đề nóng, đã có trên kênh, đã chặn, sức khoẻ nguồn).
- `daily/YYYY/MM/YYYY-MM-DD.json`: cùng dữ liệu dạng máy đọc, có `schema_version`.
- `latest/<kênh>.md`: bản mới nhất của từng kênh, ghi đè mỗi ngày.

Quy ước:

- Máy chỉ ghi vào `docs/intel/`; diff có đường dẫn ngoài thư mục này thì máy tự dừng, không push.
- **Lead merge bằng tay; máy không bao giờ merge**, không approve, không đóng PR.
- PR mở quá 7 ngày chưa merge thì máy ngừng thêm commit và ghi "tạm dừng, chờ Lead" vào thân PR.
- Đừng thêm commit tay lên nhánh `intel/daily` trừ khi sẽ merge ngay: thấy commit không phải của máy, máy dừng
  để không ghi đè.
- Số riêng tư (CTR, AVP, chẩn đoán) không bao giờ vào đây; thân PR chỉ ghi "có bản riêng tư: có/không".
- PR chỉ chạm `docs/intel/**` nên CI nặng bỏ qua (`paths-ignore` trong `.github/workflows/ci.yml`).

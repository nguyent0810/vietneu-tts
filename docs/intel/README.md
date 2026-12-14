# docs/intel: báo cáo của máy research

Thư mục này chứa báo cáo công khai do máy research `intel` (Oracle) sinh ra. Máy chạy `python3 -m intel pr --brief
--merge` lúc 06:00 giờ VN: viết bản tin sáng, mở hoặc cập nhật **một** PR cuốn chiếu từ nhánh `intel/daily` (mỗi ngày
một commit), rồi tự merge sau kiểm thuật toán.

- `daily/YYYY/MM/YYYY-MM-DD.md`: báo cáo ngày cho Lead đọc (đề nóng, đã có trên kênh, đã chặn, sức khoẻ nguồn).
- `daily/YYYY/MM/YYYY-MM-DD.json`: cùng dữ liệu dạng máy đọc, có `schema_version`.
- `latest/<kênh>.md`: bản mới nhất của từng kênh, ghi đè mỗi ngày.
- `brief/YYYY-MM-DD.md`: bản tin sáng TƯ VẤN cho FS, BUD, VSD (2–3 gợi ý/kênh: đề, góc kể, tiêu đề gợi ý, bằng chứng,
  đã có trên kênh?). Góc kể và tiêu đề do mô hình miễn phí của Cloudflare Workers AI viết; đề, điểm, bằng chứng chép
  nguyên từ báo cáo ngày. Không gọi được mô hình thì là bản dự phòng (top 3 theo điểm, không lời bình). Bản tin chỉ để
  tham khảo: Lead đối chiếu plan đã duyệt của từng kênh rồi quyết thêm/đổi/bỏ; không thay plan.

Quy ước:

- Máy chỉ ghi vào `docs/intel/`; diff có đường dẫn ngoài thư mục này thì máy tự dừng, không push.
- **Oracle tự merge sau kiểm thuật toán; Lead vẫn đọc** (PO duyệt 14/12, #778). Cổng merge, không LLM: mọi file GitHub
  báo cho PR nằm trong `docs/intel/`; mỗi file ≤ 512 KB, tổng ≤ 4 MB; file `.json` đọc được; không chuỗi dạng bí mật
  (token GitHub/Google/Cloudflare, khối PEM, địa chỉ IPv4, email, tham số khoá/token, header Bearer); GitHub báo PR
  merge được. Trượt một cổng: PR để mở, gắn nhãn `intel-hold`, một bình luận ghi tên cổng trượt (không chép nội dung).
  Lead xem diff, sửa hoặc merge tay; gỡ nhãn `intel-hold` thì lượt sau máy kiểm và merge lại.
- Máy không approve, không đóng PR, không xoá nhánh; merge kiểu "merge" và ghim sha đỉnh.
- PR mở quá 7 ngày chưa merge thì máy ngừng thêm commit và ghi "tạm dừng, chờ Lead" vào thân PR.
- Đừng thêm commit tay lên nhánh `intel/daily` trừ khi sẽ merge ngay: thấy commit không phải của máy, máy dừng
  để không ghi đè.
- Số riêng tư (CTR, AVP, chẩn đoán) không bao giờ vào đây; thân PR chỉ ghi "có bản riêng tư: có/không".
- PR chỉ chạm `docs/intel/**` nên CI nặng bỏ qua (`paths-ignore` trong `.github/workflows/ci.yml`).

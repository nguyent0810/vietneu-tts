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

## Từ khoá đang lên, kênh/ngách mới (#856, v3)

Báo cáo ngày, `latest/<kênh>.md` và bản tin có thêm hai mục (code chép nguyên, không qua mô hình):

- **Từ khoá đang lên** (mỗi kênh): cụm gợi ý tìm kiếm YouTube (S) mới xuất hiện trong 7 ngày, ghi "28 ngày" nếu cũng
  chưa thấy 28 ngày trước đó ("mới theo dõi N ngày" khi lịch sử còn ngắn hơn); cộng truy vấn Google Trends đang tăng (T,
  kèm "+250%" hay "Tăng đột biến"). Cột "Kênh mình có bài?" dùng đúng bộ chống trùng của đề nóng; cụm trùng video chưa
  công khai hay plan chưa đăng chỉ được đếm. Từ hạt giống nằm ở `library/channels/<kênh>.yaml`, khối `intel`: `seeds`
  (hỏi trơn mỗi ngày) và `discovery` = `{"expand": [cụm bung chữ cái a…y], "trends": [từ hỏi Trends], "scan": [truy vấn
  dò ngách tuần]}` (tối đa 8/5/4 mỗi kênh). Sửa danh sách là sửa yaml, không sửa code.
- **Kênh/ngách mới** (tuần một lần): video tiếng Việt 7 ngày, khớp ngách, của kênh CHƯA có trong danh sách theo dõi, có
  r = view / số người đăng ký ≥ 3. Chỉ là đề xuất: máy không tự thêm; Lead duyệt bằng
  `python3 -m intel competitor add <kênh> <channel_id> --name "…"` trên máy Oracle.

## Free tier: ước lượng dùng tài nguyên mỗi ngày

`python3 -m intel status` in bảng này theo cấu hình kênh hiện tại kèm số đã dùng hôm nay, và báo `CẢNH BÁO free tier`
(mã thoát 1) khi ước lượng vượt giới hạn hoặc hôm nay đã dùng vượt ước lượng; `python3 -m intel selftest` hỏng ở bước
`budget` nếu sửa yaml làm ước lượng vượt giới hạn. Báo cáo ngày có dòng "Free tier hôm nay". Trần cứng không đổi.

| Tài nguyên | Ước lượng/ngày (cấu hình 16/12) | Giới hạn | Trần cứng trong code | Khi chạm trần / bị chặn |
|---|---|---|---|---|
| YouTube Data API | ~3.690 đơn vị (gồm 2.000 dành sẵn search.list theo cầu; dò ngách tuần 12 lượt search ≈ 1.224 đơn vị một ngày/tuần, nằm trong phần dành sẵn) | mục tiêu ≤ 4.000 | 8.000 đơn vị/ngày PT, search.list ≤ 60 lượt (`intel/quota.py`) | ghi sổ TRƯỚC khi gọi; thiếu quota cho trọn lượt dò + 1.000 dự phòng thì bỏ qua, không gọi lượt nào |
| Gợi ý tìm kiếm YouTube | 300 truy vấn (69 hạt giống + 276 bung chữ cái, xoay vòng ~1,2 ngày) | 300 | 300/ngày giờ VN, ≤ 150/lượt radar, ≥ 2,5 giây/truy vấn | 429/403: dừng nguồn tới hết ngày; 3 lượt hỏng liên tiếp (mạng, 5xx, đổi khuôn) cũng dừng trong ngày |
| Google Trends (đang tăng) | 20 request (10 từ × 2) | 30 | 30/ngày giờ VN, ≥ 6 giây/request, không thử lại | 429/403 hay đổi khuôn: bỏ tín hiệu T cả ngày (Skip). Không cookie/proxy nên thường gặp 429 (thử 16/12 từ máy nhà: 429 ngay request đầu) |
| Cloudflare Workers AI | ~3.200 neuron (6 lượt gọi bản tin, tính cả một lần thử mô hình dự phòng) | 10.000 (gói miễn phí) | — | lỗi/hết hạn mức: bản tin dự phòng tất định |

Trends đang tăng vào điểm đề nóng như tín hiệu T chỉ khi kênh có trọng số `T` > 0 (CL/MIM/CK đang 0,05; FS/BUD/VSD
đang 0: chỉ hiện ở mục "Từ khoá đang lên"). Gợi ý tìm kiếm vào điểm như tín hiệu S (trọng số S có sẵn ở mọi kênh).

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

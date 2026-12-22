# Long FS: đề tra cứu theo tuổi/hạn, drama từ tri thức, không nhân vật minh hoạ

Trạng thái: chấp nhận (21/12/2026). **Thu hẹp ADR-0001**: khuôn nhân vật chỉ còn cho Long BUD; Long FS đổi sang đề tra cứu tuổi/hạn. **Thu hẹp ADR-0005** (22/12/2026, mục 6): thumbnail Long FS không có người; BUD giữ nguyên. Nguồn: góp ý chủ kênh 21/12; Lead quyết theo ADR-0021.

Cần đồng bộ theo: `docs/prompts/long-v3/kenh_luat.md` (mục FS: bỏ "người thật có nguồn" cho Long FS, đề Ngũ Hành chỉ là chất liệu), skill `long-script` (ví dụ cold open FS có người).

## Bối cảnh

- Long FS dùng nhân vật ví dụ ("một người tuổi Sửu đứng trước cổng"), phải sinh nhiều ảnh AI có người.
- Studio 21/12 (28 ngày): Long FS thắng đều là con giáp/năm sinh cụ thể có mốc lớn và cụm VIẾT HOA: Sửu 2027 65k view, Mùi 43k, Tuất 21k, Kỷ Mùi 1979 "tuổi 49 gặp NĂM TUỔI" 18k (CTR 9,5%). Loạt theo năm sinh tiêu đề chữ thường (d25) CTR 2–3,5%, 150–350 view/bài. Short đỉnh: sao tốt 180k, Kim Lâu 108k, Tam Tai 77k.
- Lead đề xuất 5 đề kiến thức trường phái (nạp âm, giờ Tý, Lập Xuân, Mèo/Thỏ, Thái Tuế); chủ kênh không duyệt: "kiến thức như vậy không có lưu lượng search".

## Phương án đã loại

- Đề kiến thức/trường phái làm đề chính: không có cầu tìm kiếm.
- Giữ nhân vật minh hoạ: tốn ảnh AI có người, lệch chất kênh.

## Quyết định

1. Đề Long FS là câu người xem gõ tìm theo tuổi/con giáp/hạn (tuổi lên hương, tuổi cần giữ, Tam Tai, Kim Lâu, mốc 49/53/61…). Kiểm trùng plan + uploaded trước khi đề xuất.
2. Không nhân vật giả định, không cảnh có người; ngôi "bạn".
3. Cung bài: nghịch lý của chính tuổi/hạn ở mở bài → giảng như thầy (vì sao, các phái nói khác ở đâu) → việc cụ thể nên làm/tránh theo tháng → phần thưởng (bảng tra nam/nữ, điều tốt ẩn) → kết như người bạn tâm sự, vỗ về.
4. Kiến thức trường phái (`output/cl_staging/fs/research/12chi_nguhanh_truongphai.md`) là chất liệu bên trong, không làm đề.
5. Tiêu đề theo công thức thắng: mốc tuổi/năm sinh, một cụm VIẾT HOA, "Nam Mạng & Nữ Mạng" khi hợp.

6. (Thêm 22/12/2026) Thumbnail Long FS không có người: chủ thể là con giáp của tuổi đang nói, cận mặt, mắt nhìn thẳng (luật L2 của skill `long-packaging`); đề nhiều tuổi hoặc hạn thì dùng nhóm con giáp hoặc biểu tượng của hạn. Lý do: chủ kênh 22/12 thấy các Long mới vẫn dùng ảnh người; lô `d25`/`C27` làm ngày 27/11 theo brief "mặt cận" hiểu là mặt người. Thu hẹp ADR-0005 cho Long FS; BUD giữ nguyên.

## Hệ quả

- Ba Long đầu theo hướng này (21/12): `L_fs_2027_lenhuong`, `L_fs_2027_tamtai`, `L_fs_2027_kimlau`; tiếp theo Ất Mão 1975 tuổi 53, Tân Hợi 1971 tuổi 57.
- Ba Long viết trước (Xông đất, Bính Thân + Đinh Dậu, Tết 2027) giữ lời, thay hình có người.
- Đo: so 28 ngày với Long FS con giáp 2027 cùng kênh.

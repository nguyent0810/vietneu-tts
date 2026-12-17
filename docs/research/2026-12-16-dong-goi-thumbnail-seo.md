# Đóng gói Long nhiều view: thumbnail, tiêu đề, mô tả (16/12/2026)

Mục đích: lấy số đo và ví dụ để thử A/B (Studio Test & Compare) cho FS, BUD, VSD, **bằng ví dụ, không thêm luật** (PO 15–16/12). Chỉ dùng metadata công khai và ảnh thumbnail (không tải video, không cookie). Tiêu đề kênh khác được rút gọn, diễn ý. Phần đưa vào prompt: `docs/prompts/dong_goi/cam_hung.md`. Cùng đợt với nghiên cứu lời Long và lời Short (`2026-12-15-audio-script-long-trieu-view.md`, `2026-12-15-short-dan-dat-trieu-view.md`).

## 1. Mẫu

50 video dài (10–213 phút): 35 "đỉnh" lấy từ tìm kiếm YouTube sắp theo lượt xem (lọc trên 20 phút) cộng các đối thủ cố định trong `library/channels/*.yaml`; 15 "đáy" là video ít view nhất của chính kênh đó trong khoảng 120–150 video gần nhất. Kèm 16 Long của mình (10 FS, 6 BUD) có CTR từ Studio.

| Nhóm | Kênh | Tiêu đề (rút gọn) | View | URL |
|---|---|---|---|---|
| FS đỉnh | Lộc Phát Tử Vi | Tử vi trọn đời một năm sinh, kèm khoảng tuổi | 415 N | youtu.be/Oggyr2aL3_I |
| FS đỉnh | Lộc Phát Tử Vi | Như trên, năm sinh khác | 410 N | youtu.be/hQ1h47A8Yj8 |
| FS đỉnh | Phong thủy Song Hà | Năm nguyên tắc bài trí bếp | 1,11 tr | youtu.be/lFXSGhqBop0 |
| FS đỉnh | Một Đời Bình An | Ba vị trí đặt chổi quét nhà | 1,01 tr | youtu.be/9aHKKegz1sU |
| FS đỉnh | Góc Phong Thủy Nhỏ | Lọ hoa bàn thờ bên trái hay phải | 533 N | youtu.be/xjvIN_xFTys |
| FS đỉnh | Hồ Sơ Nhân Loại | Sự thật về bàn thờ gia tiên | 491 N | youtu.be/Kw79FSOduiM |
| FS đỉnh | Thầy Phong Thủy Tam Nguyên | Điều đại kỵ trong nhà ở (ảnh gần như không chữ) | 382 N | youtu.be/5KdPt82A_aA |
| FS đỉnh | Tuyết Vân Phong Thủy | Những tuổi xông nhà Tết 2027 | 159 N | youtu.be/QwFRI97zE1Y |
| FS đáy | Lộc Phát Tử Vi | Tử vi bốn tháng đầu năm âm của một năm sinh | 250 | youtu.be/mjKLW5DKLJw |
| BUD đỉnh | Audio Thanh Tịnh Tâm | Lời Phật dạy cho nhẹ lòng | 15,4 tr | youtu.be/eO9ongqu2uY |
| BUD đỉnh | Vấn đáp Thầy Thích Pháp Hòa | Mười điều nhân quả người xưa dạy | 16,2 tr | youtu.be/gizK_VoWApk |
| BUD đỉnh | Audio Thanh Tịnh Tâm | Tu cái miệng, mười ba điều không nói | 12,5 tr | youtu.be/eySx0m02poY |
| BUD đỉnh | DIỆU ÂM NHƯ LAI | Hai mươi hai chuyện lời Phật dạy (ảnh một bức tranh, không chữ) | 3,30 tr | youtu.be/6ChW0Lh3VvI |
| BUD đỉnh | Radio Suy Ngẫm | Vì sao dòng tộc Thích Ca bị diệt vong | 2,82 tr | youtu.be/A-Jf4uXjQB4 |
| BUD đỉnh | Truyện Cổ Phật Giáo | Truyện nhân quả cây đa chùa cũ, hứa nghe mà khóc | 157 N | youtu.be/t6yO7i88Cgw |
| BUD đáy | Truyện Cổ Phật Giáo | Ba mươi bảy chuyện làm quan thương dân | 725 | youtu.be/nQt_ecGHrxE |
| VSD đỉnh | EZ Sử | Lịch sử Việt Nam 4000 năm, tóm tắt | 17,4 tr | youtu.be/MjeFdeEBZBo |
| VSD đỉnh | Văn Vở | 4000 năm trong 61 phút | 5,55 tr | youtu.be/8zm03EjUOVo |
| VSD đỉnh | Tóm Tắt Nhanh VN | 54 dân tộc từ đâu tới | 3,23 tr | youtu.be/hGZCPXBgbv4 |
| VSD đỉnh | Dương Địa Lý | Hà Tiên từng kéo dài tới đâu | 1,83 tr | youtu.be/U64iFRFMJPg |
| VSD đỉnh | Sử Việt Dễ Hiểu | Đất phát tích nhà Trần: hai tỉnh, tỉnh nào | 621 N | youtu.be/ozSAD0AhvMw |
| VSD đỉnh | Bản Đồ Sử Việt | Lãnh thổ rộng nhất thời Minh Mạng, giữ được bao lâu | 254 N | youtu.be/zb4HcjlNCFQ |
| VSD đáy | Bản Đồ Sử Việt | Cảng Sài Gòn và cảng nước sâu | 477 | youtu.be/4qY6Evl5Sls |
| VSD đáy | Sử Việt Dễ Hiểu | Mộ giả Cao Biền | 21 N (trung vị kênh ~30 N) | youtu.be/eLAQS4dtNLk |

Kênh mình (CTR từ Studio): FS 1,6–9,8% (Đinh Mùi 1967 9,8%; Kỷ Mùi 1979 9,3%; tuổi Mão tháng 10 9,3%; lăng mộ Tần Thủy Hoàng 1,6%; Tân Mùi 1991 Kim Lâu 1,6%); BUD 1,9–5,0% (Đề Bà Đạt Đa 5,0%; Ương Quật Ma La 1,9%; Từ bi hỷ xả 2,1%).

## 2. Số đo thumbnail

Ảnh 320×180, đo bằng PIL/numpy; trung vị nhóm, tỉ lệ là trung bình.

| Nhóm | Độ sáng (0–255) | Tương phản | Độ rực màu | % điểm tối | % điểm sáng |
|---|---|---|---|---|---|
| FS đỉnh | 119 | 68 | 97 | 19% | 15% |
| BUD đỉnh | 124 | 66 | 86 | 15% | 19% |
| VSD đỉnh | 117 | 55 | 65 | 22% | 14% |
| Mình FS (10 Long) | 56 | 52 | 52 | 56% | 3% |
| Mình BUD (6 Long) | 61 | 59 | 42 | 54% | 5% |
| 9 ảnh sắp lên của mình | 29–49 | 38–55 | 22–52 | 64–85% | 1–5% |

Đếm bằng mắt ở cỡ 168 px: số chữ trên ảnh ngang nhau (đỉnh 5–9, mình 5–7). Có con số hoặc năm: FS đỉnh 7/12, BUD 4/11, VSD 6/12. Tượng/tranh Đức Phật ở 10/11 BUD đỉnh (và 5/5 BUD đáy). Bản đồ là hình chính ở 6/12 VSD đỉnh. Ảnh của mình dùng chung một bố cục: chữ có chân, ba dòng ở nửa trái tối dần, hình ở nửa phải.

## 3. Điều thấy

1. **Khoảng cách lớn nhất là độ sáng, không phải số chữ.** Đỉnh cả ba ngách sáng gấp khoảng hai lần ảnh của mình, kể cả kênh nghe ngủ. Nhưng trong kênh mình sáng không đi cùng CTR: Kỷ Mùi 1979 (độ sáng 48) đạt 9,3%, Tân Mùi 1991 (86) chỉ 1,6%. Là biến để A/B, chưa phải kết luận.
2. **Cùng kênh, cùng khuôn ảnh, khung đề quyết định.** Kênh đối thủ có "trọn đời một năm sinh + khoảng tuổi" khoảng 410 N, còn "bốn tháng đầu năm của một năm sinh" cùng kiểu ảnh chỉ vài trăm view. Kênh mình (bản xuất Studio 01/12): trong các Long ở mẫu này, Long cho đúng một tuổi được 8–10% (Đinh Mùi 1967, Kỷ Mùi 1979, Mão tháng 10), Long gom nhiều tuổi hay ngày tốt trong tháng 5,1–5,5% (3 Con Giáp T10 5,1%, Ngày Tốt T10 5,5%), Long đề chung/nhân vật 1,6–3,0%. Nhận xét "một tuổi 8–10%" chỉ đúng trên mẫu đó: loạt Long một tuổi tháng 11 chỉ 2,2–5,5% (Mão 5,5, Mùi 5,3, Hợi 3,7, Ngọ 3,3, Dần 2,2); một số Long một năm sinh năm 2027 cũng thấp như Ất Sửu 1985 (4,8%) hay Giáp Tý 1984 (2,5%); và Tân Mùi 1991 có năm sinh mà 1,6%. Không khái quát quá mẫu.
3. **FS nhà cửa, thờ cúng: một vật cụ thể ở giữa và một câu trái/phải hoặc một con số.** Có ảnh chỉ một ngôi nhà đang xây với vòng tròn đỏ, không chữ, vẫn gần 400 N.
4. **BUD: Đức Phật là nền chung của ngách** (đỉnh và đáy đều có), nên đó không phải thứ làm thắng; nhưng Long BUD mình dùng mặt nhân vật AI, Đức Phật chỉ nhỏ ở 1/6 ảnh. Đỉnh BUD hứa một trạng thái cho người nghe (nhẹ lòng, bớt nghĩ, nghe mà khóc) hoặc hỏi về chính Đức Phật; Long BUD mình đặt tên nhân vật và chi tiết truyện. Cặp cùng kênh đáng tin: hứa nghe mà khóc 157 N so với ba mươi bảy chuyện đạo đức 725 view.
5. **VSD: bản đồ và phạm vi lớn** (4000 năm, 54 dân tộc, lãnh thổ từng rộng tới đâu), câu hỏi "A hay B", "vì sao". Cùng công thức mà đề hẹp (một cảng) vẫn đứng đáy.
6. **Tiêu đề: từ khoá tìm kiếm đứng đầu, nguyên cụm.** Độ dài trung vị 78–87 ký tự ở cả ba ngách; Long mình 65–98 ký tự, cùng dải. Dấu "!" hiếm trong mẫu triệu view (1/12 FS, 0/11 BUD).
7. **Mô tả không phải đòn bẩy lớn ở FS/BUD:** nhiều mô tả đỉnh chỉ chép lại tiêu đề hoặc dưới 400 ký tự. VSD đỉnh hay có chương, và hai kênh đang lên mở mô tả bằng một cảnh có con số. Mô tả của mình đã đủ hơn (chương, nguồn, hashtag); chỉ hụt ở 150 ký tự đầu.
8. **Đang nóng 7 ngày (Oracle):** FS đặt ngày cụ thể ở đầu câu hỏi kiêng/tránh; BUD một nhân vật kèm một bí mật.

Thống kê Oracle 28 ngày (`docs/intel/agent/*.md`): FS lift "con giáp" 1,97, dạng danh sách 2,1, dấu "!" 2,26; BUD năm 2,89, chữ số 1,67; VSD chưa có gì đủ ý nghĩa. Các lift này gộp cả Short và Long ngắn đang nóng, nên không áp thẳng cho Long dài.

## 4. Khoảng cách với kênh mình

- **FS.** Đã có: Long theo năm sinh, con giáp cận mặt, năm to. Chưa thử: ảnh sáng nhiều màu (Test & Compare cũ chỉ đổi chữ trên cùng bố cục tối); khung trọn đời hoặc khoảng tuổi; với đề nhà cửa, một vật chính kèm câu trái/phải. Đề nhân vật ở 1,6–3,0% dù có tên mỏ neo, khớp L5.
- **BUD.** CTR 1,9–5,0% không phân biệt theo kiểu ảnh. Chưa thử: Đức Phật là hình chính; tiêu đề hứa điều người nghe nhận được. Đề Bà Đạt Đa ("Vì Sao Muốn Thay Đức Phật?", 5,0%) và Ương Quật Ma La ("Vì Sao Kẻ Sát Nhân Không Đuổi Kịp Đức Phật?", 1,9%) đều hỏi về Đức Phật mà CTR chênh lớn.
- **VSD.** Chưa có Long để đo. Hướng gợi ý: bản đồ có vùng tô màu, một con số thời gian hay khoảng cách, câu hỏi "A hay B" hoặc "vì sao", đề phạm vi rộng.
- **Mô tả.** FS nghe đêm mệnh Thủy: năm sinh đầu tiên bắt đầu sau ký tự 170, bị cắt ở tìm kiếm. BUD Ngạ quỷ: mã kinh nằm trong 150 ký tự đầu. Bản viết lại ở gói cảm hứng.
- **Short.** Câu đầu chỉ vào thứ trên hình (bảng năm sinh, vật, người) ở các Short thắng; Short thua mở bằng một ý chung (xem nghiên cứu lời Short 15/12).

## 5. Giới hạn dữ liệu

- Mẫu nhỏ: 50 video ngoài kênh và 16 của mình. Không có CTR của đối thủ, chỉ view; view còn phụ thuộc kênh, tuổi video, thời thuật toán (nhiều đỉnh đăng 2017–2023).
- 6/15 video đáy mới đăng 1–3 ngày, chỉ dùng để so phong cách, không coi là "thua".
- Đếm chữ, mặt, tượng bằng mắt. Độ sáng là trung bình toàn ảnh, không tách vùng chữ.
- CTR kênh mình đo ở các cửa sổ tuổi khác nhau (L6); vài số là sau 3 ngày.
- Mọi điều ở §3 là giả thuyết để kiểm bằng Test & Compare, không dùng làm ngưỡng hay cổng.

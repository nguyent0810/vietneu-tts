# Nghiên cứu: tăng tỉ lệ xem lại (rewatch / loop) cho Shorts CL, MIM, CK

Ngày: 21/12/2026. Chỉ là nghiên cứu, chưa thay đổi mã hay đăng gì. Luật mới nào rút ra từ đây cần hỏi chủ kênh trước khi thành quy định.

## 1. Những gì kiểm chứng được và những gì chỉ là truyền miệng

### Có nguồn chính thức hoặc đã đối chiếu nhiều nguồn
- Từ 31/03/2025, lượt xem Shorts tính cả lúc bắt đầu phát và lúc phát lại, không có ngưỡng thời gian xem tối thiểu. Số lượt xem "chặt hơn" cũ vẫn còn, gọi là "engaged views" (không tính vòng lặp) và dùng cho các chỉ số quan trọng như YPP. Nguồn: TechCrunch 26/03/2025, 9to5Google, Tubefilter, Sprout Social (bản tóm tắt các nguồn này đã thấy qua tìm kiếm, chưa mở trang YouTube Help gốc về thay đổi này).
- Hệ quả: AVP (tỉ lệ phần trăm xem trung bình) vượt 100% khi nhiều người xem lại, vì thời gian xem cộng thêm nhưng số engaged view không tăng. Đây là cách giải thích có trong trợ giúp của YouTube theo các bản tóm tắt tìm kiếm, nhưng trang mở được (support.google.com/youtube/answer/12942217) không chứa đoạn này; bản "Understand your YouTube content performance" (answer/12220281) có, chưa mở nguyên văn.
- "Viewed vs swiped away" là tỉ lệ số lần người xem xem so với số lần vuốt qua. Định nghĩa có trên YouTube Help (answer/12220281). **YouTube không công bố mức "tốt"**. Mức 70 đến 80% xem là con số do bên thứ ba và người sáng tạo nêu, không phải chuẩn chính thức. Nên so với chính các Short cùng độ dài của kênh.
- Xem Shorts trong Shorts Feed không tính vào 4.000 giờ của YPP, nên giờ xem do lặp không giúp điều kiện giờ xem.

### Truyền miệng hoặc nguồn yếu (gắn cờ)
- Kỹ thuật vòng lặp liền mạch (câu cuối nối vào câu đầu, khung cuối giống khung đầu, nhạc nối được hoặc bỏ nhạc): nguồn là bài vidIQ năm 2021 (cập nhật xem lại 2026) và vài blog (opus.pro, dev.to). Bài vidIQ nói thẳng loop không đảm bảo tăng gấp đôi giờ xem. Ví dụ "187% AVP" chỉ là minh hoạ, không có bối cảnh.
- "Loop count làm tăng đề xuất": Hootsuite và vài blog nói có, CapCut nói YouTube chưa xác nhận. **Chưa kiểm chứng được là YouTube dùng số lần xem lại làm tín hiệu xếp hạng.** Các con số như "84% boost" là không kiểm chứng.
- Độ dài: khảo sát Adobe (03/2026) 46% người làm nội dung chọn dưới 30 giây (là ý kiến, không phải dữ liệu đo). Inflow Network (5.400 Short) thấy 50 đến 60 giây nhiều view hơn dưới 10 giây (không đo replay). Toptal: Short dưới 30 giây hay vượt 100% retention. Kết luận: không có nghiên cứu nào so replay giữa 30 và 60 giây trực tiếp.
- Chữ trên màn hình quá nhanh để đọc kích thích xem lại: **không tìm thấy nguồn nào**. Chỉ có blog nói "dữ kiện dày" gây xem lại (thecanary.co) và một số liệu 15 đến 25% retention cao hơn khi có phụ đề cứng (một blog, không xác minh).
- Bình luận ghim/câu hỏi: **không tìm thấy nguồn nào** nói pinned comment tăng xem lại. Chỉ có lập luận chung là bình luận là tín hiệu phụ. Xem như giả thuyết.
- Không có phát biểu của Creator Insider được tìm thấy qua công cụ tìm kiếm; không khẳng định gì từ nguồn đó.
- Vòng mở (câu hỏi chỉ đáp ở cuối): Social Media Examiner mô tả "curiosity loop". Đây là kỹ thuật kể chuyện hợp lý, chưa có số đo riêng cho replay.

Ghi nhận trung thực: nền bằng chứng cho từng kỹ thuật bên dưới là yếu. Cách tin cậy nhất là chạy thử đơn biến trên chính kênh.

## 2. Dữ liệu nội bộ liên quan
- `output/ops/shorts_lab.jsonl` (192 dòng): chỉ có `views_24h`, `likes`, `comments`, `verdict`, không có AVP, viewed/swiped, số lần xem lại. Vì vậy mọi test bên dưới cần thêm trường đo (xem mục 4).
- Khuôn đạt ngưỡng 1.000 view/24h nhiều nhất là CK: "Một con số quen, hai thời điểm" (2/2 đạt trong nhóm hotshot Veo, đỉnh 1.614 với "Gửi 100 triệu 1 năm: 14 triệu so với 6,8 triệu"), "vòng xoáy giá" (1.117), "mổ biên lợi nhuận" (1.068). Hai thời điểm và số người xem tự cảm được làm khung đầu dễ đủ lý do xem hai lần để so hai số.
- CL: 0/26 đạt, đỉnh khoảng 700; MIM: 0 đạt trong các dòng đã ghi, đỉnh khoảng 950. Ghi chú loss_reason của MIM nhiều lần nói "câu đố quen, ai cũng biết đáp án" và "mở bằng đồ hoạ tĩnh, không có vật thật".
- Ghi chú nội bộ trước đây: Short đột phá của kênh chị em là "bảng tra" khoảng 10 giây, AVP trên 100% đến từ xem lại. Không lặp lại ở đây; chỉ dùng làm cơ sở cho giả thuyết ở mục 4.

## 3. Ánh xạ kỹ thuật sang spec của chúng ta

Ký hiệu: W = chỉ cần sửa cách viết spec; R = cần code renderer hoặc preflight.

| Kỹ thuật | CL | MIM | CK | Việc cần |
|---|---|---|---|---|
| Vòng lặp lời nói: câu cuối bỏ dở, câu đầu hoàn thành ("... và đó là lý do. / Vì ba tuần sau, ông ta bị ...") | Kết bằng tên người, câu mở nói tiếp từ tên đó | Kết "và đó là lý do phím F" khớp câu mở "Vì sao..." | Kết "... lỗ thêm" khớp "Quán đó, ngày thứ N..." | W (viết); R nhỏ để lint kiểm cặp câu |
| Khung cuối trùng khung đầu và cắt liền (không end card, không chuyển cảnh kết) | Ảnh/số ở khung 0 quay lại ở khung cuối | Vật thật khung 0 quay lại | Số tiền ở khung 0 quay lại | W nếu spec cho đặt cảnh cuối = cảnh đầu; R nếu cần cờ `loop: true` bỏ fade |
| Khung 0 chứa đáp án nhỏ, giải thích ở sau | Số/điều luật trên ảnh tư liệu | Con số cụ thể (Hz, %) | Con số cuối ("lỗ 1,4 triệu/ngày") đặt nhỏ ở khung 0 | W |
| Bảng/dòng số dày giữ ngắn (2 đến 3 giây), phải xem lại mới đọc hết | "Điều 174: 5 mức hình phạt" dạng bảng | Bảng so sánh thông số | Bảng các lần vá, mỗi lần lỗ thêm bao nhiêu | W cho nội dung; R nếu renderer chưa có cảnh bảng giữ cố định + thời lượng hiển thị chỉ định |
| Vòng mở chỉ đáp ở giây cuối ("còn một chi tiết về ai là người ký") | Chi tiết vụ án đáp ở cuối | Cách tự kiểm tra | Con số cuối cùng của chuỗi | W |
| Bỏ outro/lời kêu gọi/end card | Mọi kênh | | | W + R nhỏ nếu renderer luôn chèn khung cuối |
| Âm thanh lặp: BGM nối được hoặc tắt hẳn ở giây cuối | | | | R nhỏ (cắt BGM tại điểm loop, hoặc bỏ BGM ở khung cuối) |
| Độ dài ngắn hơn (khoảng 18 đến 25 giây) | | | | W (giảm số mốc) |
| Câu hỏi bình luận ghim | | | | Ngoài renderer, quy trình đăng; chỉ làm khi hỏi thật, không câu hỏi giả để kéo bình luận |

Ràng buộc đạo đức: không gài "đoán xem" giả, không giấu đáp án sai để ép xem lại, không tiêu đề/khung đầu sai sự thật. Mọi con số CK vẫn dán nhãn giả định.

## 4. Top 5 test đơn biến để chạy trước

Điều kiện chung: so 3 Short cùng khuôn, cùng chủ đề cùng kiểu, chỉ đổi biến duy nhất; đăng cùng khung giờ. Cần thêm các trường vào sổ lab (hiện chưa có): `avp_24h`, `viewed_pct_24h` (viewed vs swiped away), `avd_s`, `views_48h`, `engaged_views_24h` (nếu đọc được từ Studio), thêm `loop_variant` (a/b). Số này phải đọc tay từ Studio vì API trước đó từ chối impressions/CTR (xem 2026-W52).

1. **Vòng lặp lời nói + khung cuối trùng khung đầu (loop liền mạch)**
   - Giả thuyết: câu cuối nối vào câu đầu và khung cuối quay về khung 0 làm tăng AVP vượt 100%, so với kết thúc đóng bình thường.
   - Kênh: CK trước (khuôn "một con số quen, hai thời điểm" đang đạt, đo sạch), sau đó MIM.
   - Đo: `avp_24h` và `views_24h` so nhánh A (loop) và B (kết đóng); tiêu chí: AVP A cao hơn B ít nhất 15 điểm phần trăm.
   - Việc cần: W cho câu; R nhỏ nếu muốn bỏ fade cuối. Nguồn: vidIQ 2021 và blog, chất lượng yếu đến trung bình; kỹ thuật phổ biến nhưng chưa có số đo độc lập.

2. **Khung 0 hiện đáp án/con số nhỏ, giải thích ở thân bài (đối với "vòng mở" đảo ngược)**
   - Giả thuyết: người xem muốn kiểm lại điều trên khung 0 sau khi nghe giải thích, nên xem lại; thêm vào đó giảm swipe vì có "mỏ neo" rõ ràng.
   - Kênh: CK ("lỗ 1,4 triệu mỗi ngày" hiện nhỏ ở khung 0) rồi CL ("Điều 174" + tên vụ án).
   - Đo: `viewed_pct_24h`, `avp_24h`. So với nhánh khung 0 chỉ hỏi.
   - Việc cần: W. Nguồn: lập luận nội bộ + ghi chú CK; ngoài ra không có nguồn công khai.

3. **Bảng số dày giữ 2 đến 3 giây, cuối bảng có điểm để kiểm lại (kiểu "bảng tra 10 giây")**
   - Giả thuyết: dữ kiện không đọc xong trong một lần tạo xem lại; tái hiện mô hình bảng tra đã đột phá ở kênh chị em.
   - Kênh: CL ("Điều X": các mức hình phạt kèm vụ án thật), MIM (bảng so sánh), đều thử riêng.
   - Đo: `avp_24h`, tỉ lệ views_48h/views_24h (độ kéo dài), `likes`/`comments`.
   - Việc cần: R nếu chưa có cảnh bảng giữ cố định với thời lượng chọn tay; W nếu có. Nguồn nội bộ (ghi chú 22/10), nguồn công khai gần như không có (thecanary.co chỉ nói chung).

4. **Rút ngắn còn 18 đến 25 giây (cùng nội dung, bỏ mốc phụ)**
   - Giả thuyết: Short ngắn dễ vượt 100% AVP hơn (Toptal) và tăng viewed %.
   - Kênh: MIM (hiện 25 đến 35 giây, loss_reason liên tục "ai cũng biết đáp án, ít lý do xem hết").
   - Đo: `avp_24h`, `viewed_pct_24h`, `avd_s`.
   - Việc cần: W. Nguồn: Adobe 2026 (ý kiến), Toptal (kinh nghiệm), Inflow (ngược lại); chất lượng yếu và mâu thuẫn, nên cần test.

5. **Bỏ kết thúc có lời kêu gọi/end card; kết ở đỉnh vòng mở**
   - Giả thuyết: không có khoảng chết cuối làm người xem không vuốt đi ngay và vòng lặp tự nhiên hơn; giữ BGM tắt dần ở giây cuối cho loop âm sạch.
   - Kênh: CL (kết thúc ngay ở chi tiết cuối của vụ án) vì CL có 0/26 đạt, nên đo thấy khác biệt.
   - Đo: `avp_24h`, `avd_s`, retention graph ở 3 giây cuối.
   - Việc cần: W + R nhỏ (kiểm tra renderer có chèn khung cuối chung hay không). Nguồn: vidIQ, blog; yếu.

Ghi chú thứ tự: 1 và 2 rẻ nhất (chỉ viết), gộp vào cùng lô CK để dùng khuôn đã đạt làm chuẩn, nhưng vẫn mỗi biến một lô riêng. Test 3 cần xác nhận renderer trước. Bình luận ghim chưa đưa vào top 5 vì không có bằng chứng nào, chỉ nên thử nếu câu hỏi thật sự có ích cho người xem.

## 5. Không kiểm chứng được
- Phát biểu cụ thể của Creator Insider hay YouTube về trọng số xem lại trong đề xuất Shorts.
- Mức "viewed %" hay AVP "tốt" chính thức.
- Hiệu quả của chữ nhanh/dày, pinned comment đối với xem lại.
- Nội dung nguyên văn các trang YouTube Help ngoài những đoạn trích tóm tắt qua công cụ tìm kiếm.

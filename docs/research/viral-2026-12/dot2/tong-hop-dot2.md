# Tổng hợp chéo đợt 2: yếu tố thành công Long + Short (#763)

Ngày: 13/12/2026. Nối tiếp [#759 đợt 1](../tong-hop.md). Năm báo cáo mảng trong cùng thư mục:
[A+B lời và âm thanh Long](A-B-loi-am-thanh.md) · [C hình và dựng Long](C-hinh-anh-dung.md) · [D đóng gói và SEO Long](D-dong-goi-seo.md) · [E Short hình và âm](E-short.md) · [F Short lời và SEO](F-short-noidung-seo.md).

Nhãn: **[ĐO]** = số đo hoặc câu chữ lấy trực tiếp (metadata, phụ đề, ffmpeg, trang Help, khung hình đã xem). **[SUY LUẬN]** = suy từ dữ liệu gián tiếp, chưa có nhân quả. Tài liệu này mô tả và đề xuất; không có luật hay cổng mới (xem `de-xuat-v5.md`).

## 0. Độ tin cậy: đọc trước

- Mẫu nhỏ, chọn theo "popular" hoặc outlier nên thiên lệch người sống sót. Long: 14 video (A+B), 6 video hình (C), 32 thumbnail (D). Short: 28 outlier, 11 đo kỹ, 20 lời (E, F).
- Mảng hình Long (C) chỉ đo 90 giây đầu của 6 video; phần còn lại là suy luận. 3 video thiếu phụ đề do 429.
- Không có CTR/impression thật của video đối thủ (chỉ chủ kênh thấy), nên "thumbnail tốt" = video có nhiều view so với sub. Không có dữ liệu Search-vs-Browse của kênh ta.
- Tài liệu chính thức của YouTube về xếp hạng Short gần như không có; các con số "swipe-away 30%", "loop 18%" trên blog không có nguồn. Phỏng vấn Beaupré và Sherman chỉ đọc qua bài thứ cấp.
- Lab Short của ta mới 17 Short đã chấm, mỗi biến 1-3 Short.

## 1. LONG

### 1.1 Lời và cấu trúc kể (A)

| Phát hiện | Nhãn | Nguồn |
|---|---|---|
| Cold open 11 video: 6 mở bằng kết quả/hậu quả giật gân, 2 bằng con số lệch, 2 tuyến tính hoặc cách ngôn. 5/5 kênh VN trong mẫu "hậu quả trước, lùi lại sau". | ĐO | A mục 1 |
| Lời hứa nói thẳng trong 30-120 s có ở 6/11 video (Magnates 0:12-0:38, Trạm Cuối ~0:55, Thoughty2 1:20-2:00). | ĐO | A mục 1 |
| Re-hook ở ~50%: Fern lặp lại đúng cảnh cold open giữa video rồi trả lời; Business Casual dùng giai thoại nhân vật; Tra Án và iamhamy dùng chi tiết giác quan (mùi, giày cỡ 14). | ĐO cấu trúc, hiệu quả SUY LUẬN | A mục 2 |
| Vòng mở lớn trả muộn (iamhamy ~97%, Fern 75%, Magnates 74%) vẫn giữ được video 20-70 phút. | ĐO | A mục 1 |
| Kết: VN thiên về lời khuyên đạo đức (Tra Án, Văn Vở) hoặc nghịch lý (Trạm Cuối); EN thiên về callback đầu-cuối (Thoughty2) hoặc teaser video khác. | ĐO | A mục 2 |
| Số trong lời: EN làm tròn và gắn người/so sánh; script ta ("gấp hai phẩy bốn lần") đã cùng hướng. | ĐO | A mục 3 |
| Trong mẫu, chỉ kênh ta (và Fern) nói nguồn ra thành lời; kênh VN lớn hầu như không. | ĐO mẫu nhỏ | A mục 5 |

### 1.2 Âm thanh (B)

| Phát hiện | Nhãn | Nguồn |
|---|---|---|
| 150 s đầu: LUFS -10,6 đến -24,3, không tương quan với lượt xem (Business Casual -22 LUFS có 13,6 lần trung vị; Magnates -11,7 chỉ 1,6 lần). | ĐO | A mục 4 |
| Nhạc thấp hơn giọng khoảng 14-20 dB ở đa số video EN; mức 16 dB của ta nằm trong khoảng. | ĐO (ước từ phổ, không tách stem) | A mục 4 |
| Khoảng lặng ≥0,4 s: 0 đến 18,8 lần/phút (Taca WHY nhiều nhất, iamhamy 0). Không có "nhịp lặng chuẩn": lặng nhiều đi với kể chuyện, ít đi với bí ẩn kỹ thuật. | ĐO; diễn giải SUY LUẬN | A mục 4 |
| Tốc độ EN 125-150 từ/phút là phổ biến; VN auto-sub 166-294 âm tiết/phút. | ĐO (VN kém tin) | A mục 4 |

### 1.3 Hình và dựng (C)

| Phát hiện | Nhãn | Nguồn |
|---|---|---|
| Nhịp cắt không có chuẩn: 0 (LEMMiNO), 1-5 (PolyMatter, Wendover), 11-31 (Magnates thân bài, Harris), 72/phút (Magnates 30 s đầu). Hình đổi bên trong khung ngay cả khi không cắt. | ĐO | C mục 1 |
| Hình "đang làm việc": vật tang dựng lại (LEMMiNO), biểu đồ tự vẽ (PolyMatter), bản đồ/vệ tinh có ghim (Wendover, Harris), tư liệu của chính sự kiện có nhãn nguồn. Không video nào dùng "ảnh nền + chữ chép lời" làm cảnh mặc định. | ĐO/nhìn, 6 video | C mục 3 |
| Một "thế giới màu" ép mọi nguồn (Magnates duotone, PolyMatter đỏ-vàng, LEMMiNO đen-đỏ). | nhìn, 6 video | C mục 3 |
| Cold open dựng từ bằng chứng chính (bài đăng gốc, bản đồ gây tranh cãi, biểu đồ đầu tiên, ảnh vệ tinh nơi xảy ra). | nhìn | C mục 3 |
| Nhãn nguồn nhỏ dưới biểu đồ/ảnh: 3/6 video. | nhìn | C mục 3 |
| Magnates chữ chiếm ~70-80% khung nhưng chữ có chuyển động và tô từ khoá. | nhìn | C mục 2.2 |

### 1.4 Đóng gói và SEO (D)

| Phát hiện | Nhãn | Nguồn |
|---|---|---|
| YouTube: gợi ý "pulled for each viewer", mỗi người một thứ hạng; không có metric đơn lẻ nào "tốt". | ĐO (thứ cấp, Beaupré qua PPC.land) | D 1.2 |
| Một nửa kênh có CTR 2-10%; CTR thấp là tự nhiên khi impression lớn (Home); đọc CTR sau khi có nhiều impression. CTR 1,1-1,6% của ta dưới nửa dưới khoảng này. | ĐO (trang Help) | D 1.3 |
| Test & Compare tối ưu theo watch time share, tối đa 3 phương án, tới 2 tuần. | ĐO (trang Help) | D 1.6 |
| 32 thumbnail: chữ trung vị ~5 từ (thắng lớn trên kênh nhỏ đều ≤6 chữ), 1 tiêu điểm chiếm 40-70% khung, 1 màu rực, 14/32 có mặt người, 5 cái không mặt vẫn thắng (một vật khác thường). Thumbnail hiếm khi lặp tiêu đề. | ĐO (mắt, ±1) | D mục 2.1 |
| Kênh gang VN (thumbnail 8-14 chữ, tiêu đề 18-20 từ, "khét tiếng") chỉ ~2-3 lần sub. | ĐO | D 2.3 |
| Ếch Biết Tuốt 81x sub: mascot + đĩa to + "59k" + tiêu đề nghịch lý, đọc được ở 168 px. | ĐO; nhân quả SUY LUẬN | D 2.3 |
| Tiêu đề: EN 2-9 từ, VN thắng 9-14 từ có chủ đề quen ở nửa đầu. | ĐO | D 2.2 |

### 1.5 Hợp hay lệch với đợt 1 (Long)

- **Xác nhận**: hook nghịch lý/hậu quả trước; số quen ngoài đời; chương danh từ cụ thể; vòng đóng; thay đổi nhìn thấy trong cảnh; độ to không phân biệt thắng thua; thumbnail ≤5-6 chữ + một vật (đợt 1 mục 1.5).
- **Bổ sung** (đợt 1 chưa có): lời hứa nói trong ≤90 s; lặp cold open ở ~50%; "hình làm việc" thay vì không khí; một thế giới màu; nhãn nguồn nhỏ; 3 phương án Test & Compare khác angle.
- **Điều chỉnh**: đợt 1 coi tỉ lệ chữ là tín hiệu phụ; C cho thấy chữ không phải biến đúng (xem mục 3). Đợt 1 nói thumbnail Long có "con số + chữ"; D nói thêm cần một vật trung tâm lớn và phải đọc được ở 168 px.
- **Mâu thuẫn**: không có mâu thuẫn trực tiếp. Chỉ có độ tin khác nhau: nhịp cắt đợt 1 là suy luận từ thumbnail, nay có số đo 6 video nhưng chỉ 90 s đầu.

## 2. SHORT

### 2.1 Lời (F)

| Phát hiện | Nhãn | Nguồn |
|---|---|---|
| 12/16 video mở bằng tuyên bố hoặc nghịch lý 8-14 từ, không chào; câu hỏi thuần chỉ ở video đối chứng thua (Einzelgänger 0,05x sub). | ĐO | F 1.2 |
| 4 hình dạng thắng: leo thang "giải pháp-lỗi-giải pháp tệ hơn-cú phi lý" (Historically 22,5M); giấu chủ ngữ lộ ở ~30% (Infographics 4,5M); chuỗi may rủi nhịp 6-8 s với tên giấu cuối (Hi Story 1,2M); thang x1000 có vật so sánh (yottabyte 2,6M). Cú lật hay rơi ở 65-95% độ dài. | ĐO cấu trúc; hiệu quả SUY LUẬN | F 1.2, mục 2 |
| Mỗi 6-12 s có một nhịp mới; không Short thắng nào đọc quá 3 con số ở 15 s đầu; câu cuối ngắn (bình/đùa/sự thật mạnh nhất), không hedge. | ĐO | F 1.2 |
| 6 Short lời của ta: câu đầu ổn (nghịch lý, 9 từ); nhưng là chuỗi câu khẳng định đồng cấp, người xem biết hết ở giây ~5; 5-6 con số trong 25 s; 3/6 kết bằng caveat; gần như không có "bạn". | ĐO (lời) / SUY LUẬN (nguyên nhân) | F mục 3 |

### 2.2 Âm thanh và hình (E)

| Phát hiện | Nhãn | Nguồn |
|---|---|---|
| Từ đầu tiên bắt đầu ở 0,0-0,2 s ở 8/8 video có phụ đề; 0-1 lặng >0,3 s mỗi Short; khung 0 đã có đối tượng chuyển động hoặc chữ rất lớn. | ĐO | E mục 2 |
| Không có loop thị giác (SSIM khung đầu-cuối 0,15-0,70); không nguồn chính thức nói loop được ưu tiên. | ĐO | E mục 2 |
| LUFS -10 đến -22,6 không phân biệt thắng/thua. Nhịp cắt 0-4,7 cắt/10 s, cả hai cực đều thắng. Độ dài outlier 23-73 s, đỉnh 39-59 s. | ĐO | E mục 2 |
| Lab ta: 17 Short, trung vị 24h MIM 799 / CK 935 / CL 382; dải 300-1100 phẳng ở mọi khuôn đã thử. Kênh khổng lồ cũng chỉ ~1% sub (Einzelgänger ~27k trên 2,39M sub). | ĐO | E mục 3 |
| Lab chưa đo các thước: lời đầu ≤0,2 s, 0 lặng, từ/s ở 3 s đầu trên 17 Short đã đăng. | ĐO (khoảng trống) | E mục 3 |

### 2.3 SEO và khám phá (F)

| Phát hiện | Nhãn | Nguồn |
|---|---|---|
| Short outlier gần như không có metadata (6/9 mô tả rỗng hoặc 1 dòng); Short có SEO đầy đủ nhất (14 tags) lại thua. Viral đến từ feed, không từ tìm kiếm. | ĐO mô tả; kết luận SUY LUẬN | F 4.2 |
| Tìm kiếm: 2/15 Short outlier xuất hiện trong 25 kết quả đầu (khi truy vấn = đúng tiêu đề); 0/7 Short của ta (2 ngày tuổi). Không phân biệt được do ytsearch chưa đăng nhập hay do kênh nhỏ. | ĐO (hạn chế) | F 4.4 |
| Trang Help: tiêu đề ≤100 ký tự, tối đa 3 hashtag hiển thị, nhồi hashtag có thể bị gỡ khỏi tìm kiếm; không nói gì về #shorts. Bên thứ ba (32k Short): tiêu đề số-đầu chỉ 1,19x. | ĐO / thấp | F 4.1, 4.3 |
| Short có thể gắn "Video liên quan" bằng tay (Studio); Short→Long của 3 kênh ta = 0 (#330). | ĐO tài liệu | F 4.1, 4.5 |

### 2.4 Hợp hay lệch với đợt 1 (Short)

- **Xác nhận**: mở thẳng không chào; hook nghịch lý; đảo chiều giữa Short; DKHD và Yakuzapedia là khuôn tham chiếu; không đầu tư loop; giọng người/có tính cách thắng ở VN.
- **Bổ sung**: leo thang là hình dạng chính (đợt 1 chỉ nói "đảo chiều 40-60%", nay thấy cú lật ở 65-95%); thước thời gian 0,2 s; kênh khổng lồ cũng ~1% sub nên "<1k" ở kênh nhỏ là mức nền; metadata gần như không giải thích viral.
- **Điều chỉnh**: đợt 1 đặt ngưỡng 1k/24h cho từng Short; E chỉ ra n=1-3 không phân biệt 800 với 1100.
- **Mâu thuẫn**: đợt 1 gợi ý "khoan đã / nhưng chưa hết" là đảo chiều 40-60%; F thấy Finn Tò Mò dùng đúng cấu trúc này vẫn 1,3k view (8 sub), nên cấu trúc chỉ là điều kiện cần.

## 3. Video của ta còn thiếu gì (so sánh trung thực)

Bằng chứng gốc: C mục 4 (một video: mim-t3-gia-xe-mua, 12 khung), D mục 3 (3 thumbnail cùng video), F mục 3 (6 lời Short). Chỉ một video Long nên đây là bằng chứng mỏng, [SUY LUẬN] khi mở rộng sang các kênh khác.

**Long**
1. Hình kể cơ chế bằng chữ và ảnh stock thay vì vẽ cơ chế: 7/12 khung là ảnh phố đêm/mưa; khung "BẢN ĐỒ NHIỆT" là chữ mô tả bản đồ nhiệt chứ không phải bản đồ nhiệt; khoảng 3/12 khung là cơ chế/số thật. Guide `dao-dien-hinh-anh.md` đúng hướng, khoảng cách là thực thi.
2. Mắt có 3 chỗ để đọc (phụ đề lớn, chữ trong khung, nhãn chương).
3. Thumbnail: chữ chiếm ~60-75% diện tích, ảnh chỉ trang trí, không có vật kể câu chuyện giá; nhãn mono nhỏ không đọc được ở 168 px; ba thumbnail cùng khuôn nên Test & Compare chỉ đổi chữ, không đổi angle; tông tối lạnh, thiếu một mảng màu rực.
4. Lời hứa nói muộn hơn Magnates/Trạm Cuối (khoảng 60-90 s); chưa thấy re-hook ở 50% (mới đọc 60/40 dòng đầu script, chưa đủ để kết luận).
5. Chưa có số liệu âm thanh TTS của ta (chưa chạy cùng script đo).

**Short**
1. Lời là chuỗi dữ kiện đồng cấp, không có nhịp leo thang; giọng bản tin, không "bạn", không hài; 5-6 con số mỗi 25 s; hedge ở câu 2 hoặc câu cuối.
2. Chưa kiểm lời đầu ≤0,2 s, 0 lặng, từ/s ở 3 s đầu trên Short đã đăng.
3. Khung 0 là chữ/số hai chiều, chưa có "đối tượng quen chuyển động".

**Giữ được (điểm mạnh)**: câu đầu nghịch lý và không chào; số nói thành lời và gắn người; nói nguồn thành lời; grade nhất quán và một số cảnh biểu đồ/sơ đồ ngang Wendover/PolyMatter; chương danh từ; dòng đầu mô tả khớp truy vấn.

## 4. Không nên chép (gộp)

Mặt người còn sống hoặc chính khách; máu, vũ khí, tiêu đề "khét tiếng/tàn bạo nhất" 14-20 từ; mascot, hậu tố và khuôn nhận diện của kênh khác; clip có sẵn hoặc cảm xúc dân tộc; hài tự trào Fireship cho đề băng đảng/Phật giáo; đọc 5 từ/s bằng TTS; nhồi 8 hashtag hoặc 14 tags; disclaimer kiểu "để giải trí" của Văn Vở; quảng cáo giữa video; kết đạo đức rập khuôn. Chi tiết: A mục 6(4), C mục 8, D mục 8, E (4), F (4).

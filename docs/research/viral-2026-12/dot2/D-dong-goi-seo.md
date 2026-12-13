# Mảng D: đóng gói và khám phá (thumbnail, tiêu đề, mô tả/chương, Test & Compare, cách YouTube phân phối)

> Ghi chú: các ảnh contact sheet, thumbnail, phụ đề tải về được nhắc trong báo cáo là media cục bộ của lượt nghiên cứu, không đưa vào repo (chỉ giữ số đo và link công khai).

Ngày đo: 13/12/2026. Nhãn: **[ĐO]** = lấy trực tiếp từ trang chính thức, metadata yt-dlp hoặc khung hình đã xem; **[SUY LUẬN]** = suy từ dữ liệu gián tiếp. Mọi mục "Đề xuất" là để chủ kênh duyệt, không phải luật/cổng.

Media: `d_media/` gồm `th/<id>.jpg` (32 thumbnail), `sheet_global_big.png`, `sheet_rest_big.png`, `sheet_all_168.png` (32 cái ở 168 px), `our_row_168.png` (3 thumbnail của ta ở 168 px), `meta.txt`, `pop_global.txt`, `pop_vn.txt`. Thumbnail lấy từ `i.ytimg.com/vi/<id>/maxresdefault.jpg` (cùng ảnh mà `--write-thumbnail` tải), metadata bằng yt-dlp. Chưa xoá media vì chỉ là ảnh nhỏ; xoá thư mục `d_media/th` khi xong việc.

---

## 1. Tài liệu chính thức: YouTube thực sự phân phối video thế nào

### 1.1 Gợi ý (Home, Up Next) [ĐO, trích nguyên văn]
Nguồn: https://www.youtube.com/howyoutubeworks/product-features/recommendations/ (bản tiếng Việt khi fetch)
- Tín hiệu: "hành vi xem, lượt thích, lượt không thích, kênh đăng ký và ý kiến phản hồi của người dùng (bao gồm cả ý kiến phản hồi trong các cuộc khảo sát về mức độ hài lòng)".
- Cá nhân hoá: "Khi người dùng đăng nhập, trang này sẽ hiển thị nội dung đề xuất cho riêng họ".
- Up Next: gợi ý "dựa trên nhật ký xem, xu hướng chung của người xem và các chủ đề video hiện tại".
- Đánh giá chất lượng bằng "các đơn vị đánh giá bên ngoài" (rater).
- Hệ quả [SUY LUẬN]: không có "điểm CTR" riêng; CTR chỉ là một tín hiệu đi cùng thoả mãn sau khi xem.

### 1.2 Phỏng vấn Todd Beaupré (Creator Insider, 01/09/2026), qua trang thứ cấp
Nguồn: https://ppc.land/subscribers-skip-90-of-uploads-in-their-feed-youtube-director-says/ (không truy cập được video gốc Creator Insider; bài báo ghi rõ không có số liệu hậu thuẫn và transcript tự động có lỗi tên). Độ tin: **thứ cấp**.
- "probably all your videos have about maybe a 10% or less click-through rate." / "even your best videos, 90% of the time, your subscribed audience isn't deciding to watch."
- "Most of the recommendations are more pulled for each viewer." / "Each viewer gets a different ranking."
- "it's not only your subscribers who will see it." (hiệu quả đầu được đọc theo từng nhóm khán giả, không là một trung bình)
- "No metric on its own is a good indicator of value." / "We don't want to just assume that all time is valuable."
- "we're not basing decisions just on those initial moments."
- Bài blog chính thức https://blog.youtube/creator-and-artist-stories/chucky-mrbeast-dynamic-thumbnails-video-ab-youtube-algorithm/ có tồn tại nhưng WebFetch lỗi DNS, không trích được. Các bài tóm tắt "satisfaction score / satisfaction debt" trên Skool, gist.ly, opentools.ai KHÔNG phải nguồn chính thức: không dùng.

### 1.3 CTR và số hiển thị (impressions) [ĐO]
Nguồn: https://support.google.com/youtube/answer/7628154 và https://support.google.com/youtube/answer/16767369
- "Half of all channels and videos on YouTube have an impressions CTR that can range between 2% and 10%." => CTR 1,1 đến 1,6% của ta nằm DƯỚI nửa dưới của khoảng này.
- "Impressions click-through rate will vary based on the type of content, audience, and where on YouTube the impression was shown." / "If a video gets a lot of impressions (such as if it appears on the Home Page), it's natural for the CTR to be lower."
- "As your content reaches a wider audience and gains more impressions, it is possible that your CTR will decrease." (trang 16767369)
- Hẹp mà trúng: "come[s] from the entire small pool of interested viewers, which the platform will eventually run out of." Search: "fewer impressions but a higher CTR"; Homepage: "high volume of impressions but often a lower CTR."
- "Early high CTR... often comes from your most loyal core audience."
- Clickbait: "Avoid trying to increase your CTR using thumbnails or titles that are clickbait." Clickbait thường là "CTR cao + thời lượng xem trung bình thấp + ít impression hơn mong đợi".
- Đọc CTR sau khi đã có nhiều impression, không nhìn ngay sau khi đăng.
- Cách đọc cho ta [SUY LUẬN]: ít impression + CTR thấp = hai vấn đề riêng. Ít impression nghĩa là hệ thống chưa tìm được nhóm người xem đáp ứng tốt; CTR thấp ở nhóm nhỏ ban đầu là dấu hiệu bao bì chưa trúng nhóm đó. Hai vấn đề cần hai cách chữa (xem 5).

### 1.4 Tìm kiếm [ĐO]
Nguồn: https://support.google.com/youtube/answer/16090438
- Độ liên quan: "how well the title, tags, description, and video content match your search query"; "Engagement signals are a valuable way to determine relevance" (kèm "the watch time of a particular video for a particular query").
- Chất lượng: "which channels demonstrate expertise, authoritativeness, and trustworthiness on a given topic."
- Cá nhân hoá theo lịch sử tìm/xem nếu người dùng bật.
- Trang không nhắc độ mới (freshness) và không đưa số từ khoá tối ưu.

### 1.5 Mẹo thumbnail và tiêu đề chính thức [ĐO]
Nguồn: https://support.google.com/youtube/answer/12340300
- Thumbnail: "Content targeting casual viewers might focus on actions and emotions that are more universally relatable"; "rule of thirds"; "overlay your images with your branding and descriptive text"; "make sure to use a font that's easy to read"; "Try not to make the design too complex"; "Dynamic use of color and composition can help catch the eye, but too much can overwhelm it"; "Thumbnails show up differently across devices, so make sure your thumbnail image is as large as possible."; "experimenting with updating older thumbnails."
- Tiêu đề: "Be accurate"; "Be succinct. Viewers may only see part of your title."; "put the most important words near the beginning"; "Save episode numbers and branding for the end"; "Limit ALL CAPS and emoji"; hai loại: "Searchable titles" (rõ nội dung, tới người đang tìm) và "Intriguing titles" ("spark curiosity and appeal to viewers who may not be looking for topic-specific content").
- Tự kiểm: "look at the click-through rate (CTR) on Home and Suggested in the first 24 hours after publication" (khác với CTR kênh đăng ký).
- Trang không có hướng dẫn riêng về khuôn mặt, độ tương phản, độ dài chữ trên thumbnail. Các "luật" đó là của nghề, không phải của YouTube.

### 1.6 Test & Compare [ĐO]
Nguồn: https://support.google.com/youtube/answer/13861714
- "the title or combination of title and thumbnail with the highest watch time will be shown to all viewers." / "we optimize tests for overall watch time over other metrics, like click-through-rate."
- Tối đa 3 phương án; "up to 2 weeks"; chọn Title only / Thumbnail only / Title and thumbnail. Kết quả: Winner / Performed Same / Inconclusive, "based on watch time share".
- Không dùng được cho Shorts, Premiere, Live hẹn, video riêng tư, video dành cho trẻ em/nhạy cảm; chỉ trên máy tính qua Studio; cần bật tính năng nâng cao.
- Hệ quả [SUY LUẬN]: (a) thumbnail "gây tò mò nhưng dẫn tới người xem rời sớm" sẽ thua dù CTR cao; (b) vì chọn theo watch time share, ba phương án nên khác nhau về LỜI HỨA (angle), không chỉ đổi vài chữ cùng khung; (c) cần đủ impression, kênh ta nhỏ nên test dễ ra "Performed Same/Inconclusive".

---

## 2. Bộ mẫu 32 video Long (global + VN) [ĐO]

Chọn: video top theo "popular" của kênh (global, 20 video, 12 kênh) và kết quả tìm kiếm VN có view cao (12 video khớp CL/MIM/CK). Số liệu từ yt-dlp 13/12/2026; sub là sub hiện tại (video cũ bị thổi phồng tỉ lệ).

| # | Video (id) | Kênh | View | Sub | Tiêu đề (số từ) | Thumbnail: chữ / hình (đã xem) |
|---|---|---|---|---|---|---|
| 1 | The INSANE Truth About OpenAI (dsDcQmJHwQc) | Magnates | 1,28M | 1,86M | 5 | 0 chữ; 2 mặt cận (Altman/Musk), mắt xanh phát sáng, tiền, biểu tượng cảnh báo |
| 2 | Thomas Edison: The IDIOT Who Changed The World (AafeUIwSLvw) | Magnates | 266k | 1,86M | 8 | 0 chữ; 1 mặt cười hoạt hình hoá, bóng đèn, tiền |
| 3 | The Family That Drugged America (I45qsMJbMQU) | Magnates | 338k | 1,86M | 5 | 0 chữ; mặt cười, viên thuốc, cờ Mỹ, máu |
| 4 | The Unbreakable Kryptos Code (jVpsLMCIB0Y) | LEMMiNO | 9,47M | 5,93M | 4 | Chữ là hình: "KRYPTOS" đỏ giữa lưới mã; không mặt |
| 5 | The Kennedy Assassination (5u7euN1HTuU) | LEMMiNO | 15,66M | 5,93M | 5+ | 0 chữ; bóng người đỏ trên cảnh kho nâu, một vật có nghĩa |
| 6 | How One River Built Egypt (20CgG5pUv9Q) | Johnny Harris | 3,14M | 8,04M | 5 | 3 chữ "THE HUMAN ELEMENT" (tên loạt); mặt người dẫn + người địa phương, Kim tự tháp |
| 7 | Why There Are So Many Different Hotel Brands (Fz9vY4DVCQ8) | Wendover | 1,36M | 4,92M | 8 | 4 chữ "HOW HOTEL FRANCHISES WORK"; logo khách sạn quen thuộc |
| 8 | Waymo vs Tesla (2hx9r7JE6mg) | Wendover | 1,06M | 4,92M | 3 | 6 chữ; hai xe đối đầu, tia sáng chia đôi |
| 9 | The Surprising Problem With Measuring Anything (ICDKH4L6rTo) | New Mind | 2,05M | 762k | 7 | 0 chữ; macro một quả cầu chạm mép kim loại |
| 10 | The NVIDIA Scandal Goes Deeper than You Think (PptRrzYY61w) | ColdFusion | 2,94M | 5,27M | 8 | 3 chữ "It's getting worse."; mặt cận người đàn ông |
| 11 | Why Xbox is Dying (qV-JDd4V41k) | ColdFusion | 1,34M | 5,27M | 4 | 5 chữ trích dẫn "XBOX IS IN FREEFALL"; mặt cận + mũi tên |
| 12 | Why the Average New Car Costs $50,000 (QEVTeJtzJFo) | PolyMatter | 194k | 1,93M | 8 | 5 chữ "THE END OF CHEAP CARS"; xe bán tải trên đường |
| 13 | J.P. Morgan Documentary (5jjdErDkDZE) | Business Casual | 5,32M (2020) | 1,15M | 8 | 3 chữ khổng lồ "THE GREAT FINANCIER"; chân dung cũ |
| 14 | AI Is Speedrunning India's Economic Demise (4hPRHFTY08I) | Economics Explained | 2,40M | 2,9M | 6 | 5 chữ "AI IN THE THIRD WORLD"; người thợ may đội thiết bị, ảnh thật |
| 15 | Japan's $63 Billion Plan to Hide Inflation (T0RtxzsT9j8) | Economics Explained | 555k | 2,9M | 8 | 3 chữ "THEY'RE GETTING DESPERATE"; phố Nhật đêm |
| 16 | The Panama Canal Should Not Be Possible (lx_1hV5he1k) | Thoughty2 | 1,35M | 5,7M | 7 | 0 chữ; ảnh vệ tinh kênh đào |
| 17 | This Computer Predicted the World Will End On... (-_dvmr7FIRg) | Thoughty2 | 751k | 5,7M | 9 | 2 chữ "YEAR 2040"; máy tính retro đồ thị xanh |
| 18 | He was murdered on his job site (sX_9fKJpvG0) | MrBallen | 1,08M | 11,4M | 7 | 5 chữ "Last Day on the Job"; mặt người dẫn biểu cảm + nạn nhân + mũ bảo hộ |
| 19 | He wandered into a killer situation (livxXtZW_lo) | MrBallen | 906k | 11,4M | 6 | 2 chữ "Masked stranger"; mặt người dẫn + mũi tên + mặt nạ |
| 20 | Vancouverism, explained (tFHOzuW8Fio) | Vox | 608k | 12,7M | 2 | 1 chữ "VANCOUVERISM"; toàn cảnh thành phố đêm |
| 21 | Vì Sao Buffet Viên Chiên Có Thể Bán Rẻ Đến Vậy? (sZc9CTtb19M) | Ếch Biết Tuốt (VN) | 1,32M | 16,3k | 11 | 4 chữ "Buffet viên chiên 59k"; mascot ếch + đĩa viên chiên |
| 22 | Tại sao bạn không bao giờ lời khi ăn buffet? (kOAFJKXNt2g) | Lóng (VN) | 1,04M | 487k | 10 | 6 chữ "YÊN TÂM.. KHÔNG THỂ LỖ ĐƯỢC?!"; mascot rồng + đồ ăn |
| 23 | Sự thật lý do về chai pin iPhone/Android (gsZ618gEaMo) | Vật Vờ (VN) | 557k | 2,34M | 11 | 5 chữ "SỰ THẬT VỀ CHAI PIN"; 4 điện thoại 0°C / 35°C chia đôi nóng-lạnh |
| 24 | Pin Natri Trung Quốc Vừa Thay Đổi Toàn Bộ... (-_MdRdiwovw) | Thích Nhiều Thứ (VN) | 85,6k | 32,8k | 14 | 5 chữ "1500KM MỘT LẦN SẠC..."; mặt chính khách còn sống + xe điện |
| 25 | Mọi loại sạc nhanh điện thoại, giải thích trong 12 phút (z_EnPqJyyJg) | Mọt Công Nghệ (VN) | 74,8k | 6,16k | 17 | ~8 chữ "SẠC 120W MỖI NGÀY / PIN CHỊU NỔI?"; củ sạc + biểu đồ |
| 26 | Cách Bán Được Hàng (SmuZYYFHyqc) | Tri Kỷ Cảm Xúc (VN) | 1,40M (2019) | 4,25M | 9 | 4 chữ trên nền vàng phẳng, 0 hình |
| 27 | Tổng Hợp Những Vụ Thanh Toán Băng Đảng ... (jvfSi_t7JwM) | MÊ KỲ ÁN (VN) | 283k | 126k | 18 | ~12 chữ, 2 dòng, 3 khuôn mặt nhỏ trong khung |
| 28 | MS 13 : Sự Hình Thành Và Tội Ác ... (nGBd_tuuWHc) | MÊ KỲ ÁN (VN) | 367k | 126k | 20 | ~14 chữ 3 dòng đỏ/trắng; 3 mặt xăm cận |
| 29 | Thế giới ngầm Yakuza Nhật Bản ... (twrco9E5NPE) | BATTLECRY (VN) | 1,19M | 423k | 14 | ~8 chữ "XÃ HỘI ĐEN VĂN MINH KIỂU NHẬT"; ảnh đám đông xăm mình lễ hội |
| 30 | YAKUZA: Huyền thoại và sự thật (Qv8aDaLR75A) | BLV Anh Quân (VN) | 221k | n/a | ~8 | 3 chữ "YAKUZA"; hai bàn tay xăm cận cảnh |
| 31 | "SOI" 7 băng đảng Mafia ... (RwYz1F_ljyQ) | TOP 1 Khám Phá (VN) | 260k | n/a | ~18 | 3 chữ "CHÍNH PHỦ CŨNG PHẢI SỢ"; 5 người mặc áo khoác/mũ phớt cầm súng |
| 32 | Gamaguchi: Quyền lực ... (YDAgHmRkmE0) | MÊ KỲ ÁN (VN) | 93k | 126k | ~12 | ~9 chữ "ÔNG TRÙM KIẾM SÁT THỦ BĂNG YAMAGUCHI KHÉT TIẾNG NHẬT BẢN"; 3 mặt cận |

### 2.1 Số đếm [ĐO bằng mắt trên 32 thumbnail, có sai số ±1]
- **Chữ trên thumbnail:** trung vị khoảng 5 từ. Nhóm EN: 0 chữ (6 video: 1,2,3,5,9,16), 1-3 chữ (6), 4-6 chữ (8). Nhóm VN gang/mafia (27,28,29,32): 8-14 chữ, nhiều dòng, nhiều màu. Nhóm VN thắng lớn nhất trên kênh nhỏ (21 Ếch 4 chữ; 23 Vật Vờ 5 chữ; 26 Tri Kỷ 4 chữ; 22 Lóng 6 chữ) vẫn ≤6 chữ.
- **Khuôn mặt:** 14/32 có mặt người rõ (1,2,3,6,10,11,14,18,19,24,27,28,29,32); thêm 2 cái có hình người nhỏ (30 bàn tay, 31 năm bóng người). Khi có mặt: cận, biểu cảm, mắt nhìn vào ống kính hoặc nhìn hướng vật (10,11,18,19).
- **Không mặt vẫn thắng:** 4 (KRYPTOS 9,47M), 5 (bóng người đỏ 15,66M), 9 (macro 2,05M), 16 (vệ tinh 1,35M), 20 (cảnh) = một vật/biểu tượng/cảnh khác thường, tương phản cao. LEMMiNO chứng minh: kênh không mặt người có thể có thumbnail nổi nhất bộ.
- **Một tiêu điểm duy nhất:** hầu hết chỉ có MỘT đối tượng chiếm 40-70% khung (mặt, logo, xe, cảnh). Ngoại lệ có 2 đối tượng chủ ý đối đầu: 1 (2 mặt), 8 (2 xe), 23 (nóng/lạnh), 28/27 (3 mặt).
- **Màu và tương phản:** gần như mọi cái có một màu chủ đạo rực (đỏ, vàng, cam, xanh ngọc) đối nghịch nền tối hoặc nền sáng; chữ vàng/trắng có viền tối (7,8,12,14,15,23). Kênh Anh ngữ lớn (ColdFusion, Wendover, EE) giữ một "khuôn" riêng nhất quán (vị trí chữ, màu) nên nhận ra kênh từ xa.
- **Khoảng trống tò mò giữa tiêu đề và thumbnail:** thumbnail hiếm khi lặp tiêu đề. Thumbnail 18/19 hiện CHI TIẾT KHÁC (ngày cuối đi làm, "người lạ đeo mặt nạ") mà tiêu đề chỉ nói "bị sát hại tại công trường"; 11 trích lời CEO; 15 "THEY'RE GETTING DESPERATE" không có trong tiêu đề. Cặp tốt = hai nửa của một câu hỏi. Ngược lại 27/28/32 (VN gang) thumbnail chép gần như nguyên tiêu đề dài, không thêm gì [SUY LUẬN: cùng nửa câu đố, tăng chữ, không tăng tò mò].
- **Số trên thumbnail:** 12 ($ ngầm ở tiêu đề), 21 ("59k"), 23 (0°C/35°C), 24 ("1500KM"), 25 ("120W", "4500mAh"), 17 ("2040"). Số quen thuộc đời thường (59k, 0°C) hay xuất hiện ở VN.

### 2.2 Tiêu đề [ĐO]
- Độ dài: Anh ngữ 2-9 từ (trung vị 6-7); Việt 9-20 từ. Tiêu đề VN thắng trên kênh nhỏ đều có cấu trúc "Vì sao/Tại sao + nghịch lý + một số đời thường" (21: "Vì Sao Buffet Viên Chiên Có Thể Bán Rẻ Đến Vậy?" 11 từ; 22: "Tại sao bạn không bao giờ lời khi ăn buffet?"). Tiêu đề kênh gang tụt dài (18-20 từ) với từ "khét tiếng", "tàn bạo nhất thế giới", và đều ≈2-3 lần sub, không vượt.
- Từ khoá ở đầu: 21 "Vì Sao Buffet...", 22 "Tại sao bạn...buffet", 23 "Sự thật lý do về chai pin", 7 "Why There Are So Many Different Hotel Brands", 12 "Why the Average New Car Costs $50,000". Chủ đề (danh từ quen thuộc: buffet, chai pin, xe, hotel) đứng trong nửa đầu, đúng lời khuyên "put the most important words near the beginning".
- Con số trong tiêu đề: $50,000, $63 Billion, "1500KM"(chỉ trên ảnh), 59k (ảnh), "(12 phút)" ở 25. Con số tuyệt đối trong ví dụ có nguồn chiếm ít (6/32).
- Tên thể loại cố định: "Explained" (20), "Documentary" (13), "Truth About" (1), "Why X is Dying" (11): khung lặp theo kênh.

### 2.3 Tỉ lệ view/sub (độ "bứt" so với tệp sẵn có) [ĐO, sub hiện tại]
Ếch 81x (1,32M / 16,3k); Mọt Công Nghệ 12x; MÊ KỲ ÁN 2,2-2,9x; Thích Nhiều Thứ 2,6x; BATTLECRY 2,8x; Lóng 2,1x; LEMMiNO 1,6-2,6x; Vật Vờ 0,24x; Magnates 0,14-0,7x. Chỉ Ếch (kênh 16k sub) thật sự thoát khỏi tệp sẵn có. Thumbnail Ếch: mascot (nhân vật có tính cách) + đĩa viên chiên to + "59k" + khuôn nhãn nền vàng: đọc được ở 168 px, hình "ngon", giá quen thuộc, tiêu đề là câu hỏi nghịch lý. Cả ba thành phần khớp nhau [ĐO]; nhân quả [SUY LUẬN].

---

## 3. Thumbnail của ta (mim-t3-gia-xe-mua t1/t2/t3), nhận xét thẳng ở 168 px [ĐO bằng mắt, xem `d_media/our_row_168.png`]

Kích thước 1280x720; mỗi cái 3 tầng chữ (nhãn nhỏ mono cách chữ + dòng lớn màu + dòng lớn trắng), nền ảnh mờ ở nửa phải, gradient tối bên trái.
- **t1 "TĂNG GIÁ KHI MƯA / 40K→96K / CHỈ VÌ MƯA?"**: tốt nhất trong ba. Số đỏ trên nền tối là điểm nhìn duy nhất; "40K→96K" đọc được ở 168 px. Yếu: nhãn cyan "TĂNG GIÁ KHI MƯA" mảnh, cách chữ, không đọc được ở 168 px (mờ thành vệt); ảnh nền (nội thất xe đêm, mờ) không kể gì; ~9 từ nhiều hơn trung vị 5.
- **t2 "CÙNG QUÃNG ĐƯỜNG / GIÁ GẤP ĐÔI VÌ MƯA"**: ảnh nền là cảnh phố mưa Việt Nam có xe máy áo mưa: là tài sản thật, quen thuộc, nhưng bị chữ che 55-60% và chỉ còn nửa phải. "GIÁ GẤP ĐÔI VÌ MƯA" đọc rõ; nhãn trên lại mờ. Chữ vàng trên nền xám tối ổn, nhưng không có con số.
- **t3 "APP GỌI XE / CHỜ 5 PHÚT CÓ RẺ HƠN?"**: ảnh nền là kính mưa + bảng điều khiển bị làm mờ gần như không nhận ra; không có tiêu điểm; chữ xanh cyan trên nền xanh đen tương phản thấp hơn; đây là cái yếu nhất. Câu hỏi hay (hứa cách làm), nhưng ảnh không minh hoạ "5 phút".
- **Chung:** (1) không có đối tượng nhìn thấy được kể câu chuyện giá (không có điện thoại hiện hai mức giá, không có người, không có vật lạ); (2) ba cái dùng CÙNG khuôn (nhãn mono + hai dòng chữ khối + gradient trái) và cùng bảng màu tối, nên trong feed trông như một loạt: tốt cho nhận diện kênh nếu có ý đồ, nhưng làm Test & Compare chỉ đổi chữ, không đổi angle; (3) chữ chiếm ~60-75% diện tích, ảnh chỉ trang trí, ngược với mẫu thắng (một vật/mặt chiếm 40-70%, chữ ≤5 từ); (4) màu thấp tương phản với phần lớn video trong feed (tối + tông lạnh), trong khi mẫu thắng dùng một mảng màu rực lớn; (5) không có khuôn mặt hay mascot (hợp với ràng buộc của ta: không quay người thật; nhưng Ếch/Lóng/Vật Vờ cho thấy nhân vật vẽ/mascot hoặc vật thể đồ hoạ thay được); (6) nhãn mono letter-spaced là chi tiết "điện ảnh" nhưng ở kích thước feed là rác thị giác.
- Mô tả mẫu (`description.txt`): có chương dạng danh từ/cụm có tên ("Một nút, hai đầu", "Bảng tự dò: năm việc trước khi bấm") tốt; dòng đầu hứa nội dung cụ thể. Phần nguồn dài ở cuối, không chen vào 2 dòng đầu: ổn. Dòng đầu ("Vì sao ứng dụng gọi xe và giao đồ ăn tăng giá khi trời mưa?") khớp truy vấn tìm kiếm [SUY LUẬN: câu thật người VN gõ, tốt cho search].

---

## 4. Tìm kiếm hay duyệt (browse)? Bao bì khác nhau thế nào [SUY LUẬN từ 1.3, 1.4, 2]

- **Search-driven**: người xem đã có câu hỏi. Thumbnail/tiêu đề cần (a) khớp truy vấn (chủ đề ở nửa đầu tiêu đề, danh từ quen), (b) hứa đúng và rõ ("Giải thích trong 12 phút", "Cách bán được hàng"), (c) chấp nhận chữ nhiều hơn. Ví dụ nhóm 25, 26, 7, 20 (Vox "Vancouverism, explained": tên chủ đề + cảnh, gần như không chữ). CTR Search thường cao nhưng impression ít (trang 16767369).
- **Browse-driven (Home/Suggested)**: người xem chưa nghĩ tới chủ đề; cần dừng cuộn bằng một hình lạ/tương phản và lời hứa tò mò (1, 3, 18, 19, 21, 22, 23). CTR thấp hơn là bình thường khi impression lớn (trang 7628154), nên nhiều kênh lớn có CTR 3-6% và chúng ta ở 1-1,6% là tín hiệu đáng quan tâm nhưng không nói lên nhiều khi chưa tách theo nguồn.
- **Kênh ta**: CTR 1,1-1,6% và impression thấp; Shorts->Long ≈ 0 [số liệu nội bộ trong memory #328-#330, #429]. [SUY LUẬN] Cần lấy CTR tách theo nguồn ở Studio (Home/Suggested vs Search vs Browse) trước khi chữa. Nếu phần lớn impression là Suggested/Home: vấn đề bao bì "dừng cuộn" và khớp với nhóm người xem ban đầu. Nếu Search chiếm đa số mà CTR 1%: vấn đề là tiêu đề/khớp truy vấn. Chưa có dữ liệu này trong tay, nên không kết luận.
- Quan trọng nhất theo trang chính thức: gợi ý là "pulled for each viewer" và đọc hiệu quả "theo từng nhóm", không phải một con số; vì vậy bao bì phải nhắm một nhóm người xem rõ (ví dụ "người đặt xe hay lo bị tăng giá trong mưa"), không phải "mọi người".

---

## 5. Cái chuyển được cho 6 kênh

1. **Một tiêu điểm, chữ ≤5 từ, một mảng màu rực** [ĐO 32 mẫu]. Cách làm với công cụ của ta: thumbnail MIM/CK dựng bằng HyperFrames/PIL: thay ba tầng chữ bằng một cụm 3-5 từ chữ khối + MỘT vật trung tâm (điện thoại hiện hai mức giá thật bằng đồ hoạ tự vẽ, không logo hãng) chiếm 40-60% khung; bỏ nhãn mono nhỏ.
2. **Mascot/nhân vật vẽ thay mặt người** (Ếch 81x, Lóng, Vật Vờ). Với kênh không quay người thật: một nhân vật nhất quán của kênh (vẽ/AI nhất quán), có biểu cảm, đặt cạnh vật. Cần chủ kênh duyệt về nhận diện; không chép mascot của đối thủ (xem 8).
3. **Cặp tiêu đề–thumbnail là hai nửa câu hỏi**: tiêu đề nói nghịch lý + chủ đề ở nửa đầu; thumbnail thêm một chi tiết khác (một con số lạ, một khoảnh khắc). Tránh lặp lại tiêu đề trên hình (mẫu 27/28/32 không vượt 3x sub).
4. **Số quen đời thường trên hình** ("59k", "0°C/35°C", "40K→96K") có ở thắng lớn VN/EN; t1 của ta đã đi hướng này, giữ.
5. **Tiêu đề tách hai kiểu** theo chính YouTube: "searchable" (kênh MIM danh mục: "X giải thích trong N phút") và "intriguing" (CL/CK: nghịch lý). Gán rõ mỗi video thuộc kiểu nào trước khi đặt tên.
6. **Chương bằng danh từ cụ thể và mô tả mở bằng lời hứa đúng truy vấn** (đã làm ở mẫu MIM). Giữ. Có thể thêm 1-2 cụm người VN thật gõ tìm vào dòng đầu và chương (khớp "how well the title, tags, description... match your search query").
7. **Test & Compare đổi LỜI HỨA, không đổi trang trí**: ba phương án = ba angle (ví dụ A: nghịch lý giá "40K→96K"; B: ích lợi "Chờ 5 phút có rẻ hơn?"; C: hình điện thoại trước/sau), mỗi test chạy tới khi đủ impression; đọc "watch time share", không đọc CTR rời.
8. **Kiểm 24h đầu theo CTR Home + Suggested** (không dùng CTR người đăng ký, theo trang 12340300), và đọc CTR theo nguồn.
9. **Làm mới thumbnail video cũ** (chính thức khuyên): kho 100+ Long đã đăng có thể là nơi thử rẻ nhất; nhưng quy tắc ta: không sửa video đã đăng nếu không hỏi chủ kênh (memory "Replace-uploaded threshold"): đây chỉ là đề xuất.

## 6. Khác gì quy trình hiện tại (v4/director/storytelling)
- Hiện tại thumbnail là khâu tách khỏi `director`; khuôn ba tầng chữ + nền mờ lặp. Mẫu thắng coi thumbnail là một "cảnh" đạo diễn theo nội dung từng video và phải sống ở 168 px. Hiện chưa có bước kiểm ở 168 px.
- Test & Compare hiện được dùng như so sánh biến thể cùng khung (3 cái cùng bố cục). Khác: nên đổi angle.
- Chưa có phân loại video là "search" hay "browse" khi chọn tiêu đề/thumbnail; chưa đọc CTR theo nguồn.

## 7. Đề xuất cho v5 (cho chủ kênh duyệt)
1. **Bản thumbnail 168 px làm bước nhìn bắt buộc** khi duyệt (một contact sheet 168 px cùng 6-10 thumbnail video top của kênh cùng ngách), bỏ nhãn mono nhỏ; chữ ≤5 từ; một vật trung tâm 40-60% khung; một màu rực.
2. **Ba thumbnail/video = ba angle khác nhau** (khác hình, khác lời hứa), để Test & Compare có sức phân biệt; đăng ký rõ video nào test để đọc "watch time share".
3. **Thí điểm mascot/nhân vật vẽ nhất quán** cho CK và MIM trên 3-4 video (chủ kênh duyệt nhận diện); đối chứng với thumbnail vật thể.
4. **Đọc CTR theo nguồn** (Home/Suggested/Search) cho 10 Long gần nhất của mỗi kênh trước khi sửa bao bì, để biết vấn đề là bao bì hay phân phối.
5. **Gán nhãn S (search) / B (browse) ở plan** cho mỗi Long; S: tiêu đề khớp truy vấn người Việt thật gõ + "giải thích/cách"; B: nghịch lý + số quen; không trộn.

## 8. Không nên chép
- Mặt người thật còn sống, đặc biệt chính khách (mẫu 24 dùng mặt chủ tịch nước ngoài trên thumbnail xe điện): vi phạm giới hạn của ta và rủi ro hiểu lầm.
- Ảnh có máu, vũ khí, tay xăm sốc, "khét tiếng/tàn bạo nhất" 14-20 từ của kênh gang (27/28/29/31/32): view/sub ≤3x, và rủi ro quảng cáo; không phải mẫu thắng của chính dữ liệu.
- Mascot cụ thể của Ếch/Lóng, nhãn nền vàng "Buffet viên chiên 59k", tiêu đề "Vì Sao Buffet Viên Chiên...": sao chép nhận diện.
- Mặt biểu cảm quá đà/AI phóng đại kiểu Magnates (mắt phát sáng, tiền, máu) cho nội dung giáo dục: gần ranh giới clickbait mà trang 7628154 cảnh báo (CTR cao, xem ngắn).
- Thumbnail không chữ của LEMMiNO/Thoughty2 trong kênh có sẵn hàng triệu sub: chỉ đúng khi kênh đã có thương hiệu; kênh nhỏ cần chữ ngắn.

## 9. Giới hạn dữ liệu
- Không truy cập được video Creator Insider hay bài blog YouTube chính (blog.youtube lỗi DNS); phỏng vấn Beaupré qua bài thứ cấp (PPC.land), không có số liệu kèm. Các câu về "satisfaction" phải coi là thứ cấp. Trang Help trích nguyên văn qua WebFetch (mô hình nhỏ tóm tắt, có thể lệch ở chỗ không phải trích dẫn).
- Chữ/hình trên thumbnail đếm bằng mắt trên ảnh 400 px, sai số ±1 từ; mẫu 32 video chọn theo "popular" (thiên lệch sống sót), không có video thất bại của cùng kênh để đối chứng, nên chỉ mô tả, không chứng minh nhân quả.
- Sub là số hiện tại; video 2019-2020 (13, 26) bị thổi phồng tỉ lệ.
- Chỉ lấy 2 kênh VN gần CK/MIM (Ếch, Lóng, Vật Vờ, Mọt Công Nghệ) và 4-5 kênh gang; không có VN BUD/FS/VSD trong mảng này (đã có ở đợt 1).
- Không có CTR/impression thực của các video mẫu (chỉ chủ kênh thấy), nên "thumbnail tốt" ở đây = "video có nhiều view/sub", không phải CTR.
- Không có dữ liệu Search-vs-Browse của ta; mọi kết luận ở mục 4 về kênh ta là suy luận.

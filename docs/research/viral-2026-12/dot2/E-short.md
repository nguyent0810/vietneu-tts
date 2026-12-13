# E - Short viral (GH-763, đợt 2)

Ngày đo: 13/12/2026. Công cụ: yt-dlp, ffmpeg (scene>0.3, ebur128, silencedetect, ssim khung đầu/cuối), `shorts_lab.py report` (chỉ đọc). Nhãn: [ĐO] / [SUY LUẬN]. Media đã xoá.

## 0. Tài liệu chính thức của YouTube về Shorts (đọc được tới đâu)

Không đọc được trang YouTube Help nào định nghĩa ngưỡng xếp hạng; mọi con số "ngưỡng vuốt đi 25-30%", "loop 18%" trên blog là KHÔNG có nguồn chính thức. Cái có nguồn:

- **Viewed vs swiped away là tín hiệu đầu vào chính của Shorts** (Todd Sherman, trưởng sản phẩm Shorts, Creator Insider 23/8/2023): Shorts là feed vuốt; xem nhiều thì được đẩy nhiều, bị vuốt thì ít xuất hiện hơn. [ĐO nguồn thứ cấp: https://www.mediapost.com/publications/article/388588/youtube-shorts-product-lead-offers-insights-for-cr.html ; video gốc https://x.com/YouTubeInsider/status/1694453024528425357 - không có transcript chính thức đọc được]. YouTube Help nay gọi là "Stayed to watch" = % lần người xem ở lại qua vài giây đầu (qua trích dẫn lại ở https://www.creatoressentials.com/glossary/stayed-to-watch/ ; không truy cập được trang gốc) [SUY LUẬN độ tin: trung bình].
- **Từ 31/3/2025 một "view" Short = mỗi lần bắt đầu hoặc lặp, không cần thời lượng tối thiểu**; "engaged views" là số cũ, vẫn dùng cho YPP và chia doanh thu (https://support.google.com/youtube/answer/12504220 xác nhận "engaged views" dùng để tính tiền; định nghĩa lượt lặp lấy từ https://samproof.tv/2025/03/28/youtube-is-changing-how-shorts-views-are-counted-heres-what-creators-need-to-know/). Hệ quả cho ta: view/24h của lab sau 31/3/2025 gồm cả lượt lặp; số so với "1k" nên cùng định nghĩa. [ĐO nguồn]
- **Hook 1 giây**: Jenny Hoyos (đồng phỏng vấn với Sherman): "you have one second to hook someone, especially on Shorts"; 3 bước shock - intrigue - satisfy; thumbnail ít quan trọng vì 99.9% view từ feed; kể từng "bit" mini-story. [ĐO: https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/] Sherman nói có creator làm "moment" 15 s tạo một tâm trạng/cảnh.
- **Shorts tối đa 3 phút** (từ 10/2024), liên kết "Video liên quan" cần chọn tay khi Short làm ngoài công cụ Studio; chỉ video public/unlisted. [ĐO nguồn thứ cấp: https://clip-forge.io/blog/youtube-shorts-related-video-link-long-form]
- Không tìm được nguồn chính thức nào nói loop/rewatch được ưu tiên hơn; mọi "loop rate chiếm 18% trọng số" là bịa/ước (blog). [SUY LUẬN]

## 1. Outlier Short (28 video; ≥1M view hoặc ≥20x sub)

Nguồn: tab Shorts của kênh -> metadata từng video (yt-dlp). `*` = đã tải đo. Sub là sub hiện tại.

| # | Video (id) | Kênh (sub) | View | Dài | Ngách |
|---|---|---|---|---|---|
| 1* | the untold history of web development (aXcuz6fn8_w) | Fireship (4,35M) | 5,24M | 53 s | tech/lịch sử |
| 2* | how god programmed birds probably (X8LglXSG53A) | Fireship | 3,06M | 39 s | tech |
| 3* | Uh oh... AI-search engine for developers (91IPJ6LFmto) | Fireship | 3,07M | 27 s | AI/tech |
| 4 | how big is a yottabyte? (6V-eRPPLSy0) | Fireship | 2,60M | 33 s | tech |
| 5 | real eyes realize AI lies (Z8omJ59hNfY) | Fireship | 3,04M | 43 s | AI |
| 6 | 5 life-changing Linux tips (fwBIZRq-vzY) | Fireship | 1,78M | 46 s | tech |
| 7 | Big O explained with a deck of cards (WbF2bLbAUik) | Fireship | 1,57M | 59 s | tech |
| 8 | A Day in the Life of a Proompt Engineer (H1sXIUbpRCU) | Fireship | 1,53M | 56 s | AI hài |
| 9* | Why was Napoleon exiled to Elba? (kzrLRExlvkc) | History Matters (1,92M) | 2,37M | 43 s | lịch sử |
| 10* | This Country Has Committed the Most War Crimes (-gFtECEs828) | Infographics Show (15,5M) | 4,51M | 59 s | lịch sử/tin |
| 11* | What Happens When You Are Shot (V15wrmD5VFs) | Infographics Show | 3,04M | 29 s | khoa học |
| 12* | Dr. Satan - WWII's Serial Killer (Dkhm-NmCiCA) | Infographics Show | 1,93M | 56 s | true crime/lịch sử |
| 13 | Shocking Facts About the Civil War (_Rto7whLR9g) | Infographics Show | 1,54M | 59 s | lịch sử |
| 14 | Meet The Infographics Show Voice Over (drPjV8zkYmw) | Infographics Show | 1,20M | 36 s | meta/AI voice |
| 15 | Crazy Richard Branson Airline Story (xxO81tbylKs) | Magnates Media (1,86M) | 273k (0,15x sub; cao nhất mẫu 18) | 42 s | kinh doanh |
| 16* | Why Schopenhauer Hated Life (75SDLEFOKc0) | Einzelgänger (2,39M) | 122k (0,05x; ĐỐI CHỨNG) | 52 s | tâm linh/khắc kỷ |
| 17* | Khi bá khí đi thi (NRRFbA658gY) | Hi Story VN (39k) | 1,20M (31x) | 73 s | sử VN |
| 18* | Nhặt Được Ảnh Bác Hồ Trong Trường Học! (eAcBmAJ_85w) | Hưng Kể Lịch Sử (105k) | 3,37M (32x) | 23 s | sử VN |
| 19* | This Mistake is Killing Your Phone's Battery (NAyDEBYiuZY) | DKHD (51k) | 8,39M (163x) | 56 s | công nghệ |
| 20 | Aura nhân vật chính (BJYDvLADADg) | Hi Story | 1,17M (30x) | 67 s | sử VN |
| 21 | Chú thuật sư mạnh nhất đàng trong (RHW74peT2s8) | Hi Story | 1,17M | 91 s | sử VN |
| 22 | Nam Sinh 2014 Vẽ Bác Hồ Và Bác Giáp (6GmVw7II6Eo) | Hưng Kể Lịch Sử | 2,27M (22x) | 18 s | sử VN |
| 23 | Những Nỗi Đau Đớn Lớn Nhất Của Bác Hồ (T8xqgT3vgrs) | Dòng Máu Việt (346k) | 4,38M | 109 s | sử VN |
| 24 | Your Charging Habit is Killing Your Phone (l2AKqPVj_Kc) | DKHD | 2,50M (49x) | 56 s | công nghệ |
| 25 | Limit charging to 85% Samsung (NO0c1XlaoK0) | Doggo Tech (25k) | 2,33M (93x) | 37 s | công nghệ |
| 26 | What To ACTUALLY Do If You Are Buried Alive (tbwFWiMSWwM) | Infographics Show | 741k | 36 s | khoa học |
| 27 | Pháo xuyên không (Bl5Rk38zM4M) | Hi Story | 681k (17x) | 76 s | sử VN |
| 28 | How KINGS survived POISON (IQSpWEA1BL4) | Historically (1,69M) | 22,5M | 71 s | lịch sử |

Hàng 17-25, 27, 28 lấy từ mẫu đợt 1 (docs/research/viral-2026-12/vsd, mim); ta đo lại hình/âm riêng cho các hàng có `*`. Lưu ý: Fireship 12/18 Short gần nhất lấy ≥1M nhưng chỉ ở các năm 2023-24; Short mới 2026 của kênh lớn (Einzelgänger 15-27k, Johnny Harris 20-340k) thấp hơn nhiều. Magnates Media 18 Short đầu 2025: 18k-273k, 0/18 đạt 1M, mà kênh có 1,86M sub. [ĐO]

**Bài học mẫu (đối chứng kênh lớn)**: Einzelgänger (khắc kỷ, tâm linh, không mặt, 2,39M sub) 18 Short, view 14k-122k, trung vị ~27k = ~1% sub. Magnates (kinh doanh) trung vị ~50k. Short "tiểu luận triết/giải thích có giọng đọc" gần như không bao giờ vượt 1M ngay cả ở kênh khổng lồ. Outlier ≥1M tập trung ở: (a) hài/giải thích hình hoạt hoạ nhanh có "đối tượng" quen (chim, HTML, AI, súng, Napoleon); (b) tin/cảm xúc dân tộc; (c) cảnh/clip có sẵn. [ĐO view; diễn giải SUY LUẬN]

## 2. Đo 11 Short (tải 360p toàn clip)

| Video | Dài | Cắt (scene>0,3) | Cắt/10 s | Cắt trong 3 s đầu | LUFS | Lặng >0,3 s | Từ nói bắt đầu | Từ trong 3 s đầu (ước từ sub tự động) | SSIM khung đầu vs cuối |
|---|---|---|---|---|---|---|---|---|---|
| Fireship aXcuz (HTML timeline) | 53,2 | 1 | 0,2 | 0 | -22,6 | 0 | 0,04 s | 6 (chữ năm + từ khoá; ~2 từ/s, là danh sách) | 0,43 |
| Fireship X8Lg (birds) | 39,4 | 12 | 3,0 | 0 | -22,4 | 0 | 0,08 s | 15 (~5 từ/s) | 0,43 |
| Fireship 91IP (AI search) | 26,6 | 10 | 3,8 | 1 | -16,2 | 0 | 0,0 s | 15 (~5 từ/s) | 0,15 |
| History Matters kzrL (Elba) | 42,8 | 18 | 4,2 | 1 | -18,7 | 1 | 0,0 s | 9 (~3 từ/s) | 0,55 |
| Infographics -gFt (war crimes) | 58,9 | 0 | 0 | 0 | -17,1 | 0 | không có sub | n/a | 0,15 |
| Infographics V15w (shot) | 29,0 | 3 | 1,0 | 0 | -13,7 | 0 | không có sub | n/a | 0,59 |
| Infographics Dkhm (Dr. Satan) | 55,9 | 8 | 1,4 | 0 | -16,5 | 1 | không có sub | n/a | 0,40 |
| Einzelgänger 75SD (đối chứng, 0,05x) | 52,3 | 7 | 1,3 | 0 | -20,0 | 1 | 0,2 s | 6 (~2 từ/s) | 0,35 |
| Hi Story NRRFb (VN) | 73,4 | 17 | 2,3 | 1 | -10,1 | 0 | n/a | n/a (VN) | 0,29 |
| Hưng Kể eAcBm (VN, clip có sẵn) | 22,7 | 2 | 0,9 | 0 | -10,3 | 0 | 0,1 s | 14 (~4,7 từ/s, lời của clip gốc) | 0,70 |
| DKHD NAyD (tech) | 55,5 | 26 | 4,7 | 1 | -14,4 | 0 | 0,0 s | 9 (~3 từ/s) | 0,34 |

Giới hạn: sub tải bị 429 nên 4 video thiếu từ/giây; số từ/3 s là ước từ phụ đề tự động (có thể lệch ±3 từ). [ĐO với ghi chú]

Khung 0 (đã xem): Fireship birds = chuyển động mật độ (đàn chim) ngay khung 0; HTML = chữ pixel "1990" + khối màu; Napoleon = hoạt hoạ phẳng 2 nhân vật có chuyển động; Infographics shot = chữ vàng lớn "WHEN YOU'RE SHOT" + vật cầm súng. Đều có đối tượng chuyển động hoặc chữ cực lớn + đối tượng nhận ra ngay trong khung 0. [ĐO]

**Phát hiện đo được**
1. **Từ đầu tiên bắt đầu trong 0,0-0,2 s ở 8/8 video có sub; không có "tiếng nhạc dạo", không chào.** [ĐO]
2. **Lặng >0,3 s: 0-1 lần/Short.** Không nghỉ thở. [ĐO]
3. **Không video nào có khung cuối giống khung đầu (SSIM 0,15-0,70; cao nhất 0,70 là clip nguồn).** Không loop thị giác. Lời kết cũng không quay về câu đầu: kết là câu bình/hài/CTA (Fireship: "please let me know"; DKHD: "needs less heat. Subscribe for more."; Einzelgänger: "that's why Schopenhauer hated life" - khép lại câu hỏi mở "Why did Schopenhauer hate life?" = vòng khép lời nhưng đối chứng thua). Hi Story đợt 1 có vòng lời (Quốc ca) nhưng là điểm riêng lẻ. Loop không phải đặc điểm chung của outlier trong mẫu. [ĐO; kết luận "loop không cần để thắng" - SUY LUẬN, mẫu nhỏ]
4. **Nhịp cắt**: 0,2-4,7 cắt/10 s (chia hai nhóm: gần 0 cắt có chuyển động liên tục - HTML timeline 1 cắt/53 s, Infographics 0 cắt/59 s; và 3-5 cắt/10 s). Cực nào cũng có "thay đổi nhìn thấy" liên tục (Fireship HTML: mục mới hiện theo từng năm). [ĐO cắt; "luôn có thay đổi" SUY LUẬN]
5. **LUFS -10 đến -22,6**: không phân biệt thắng/thua (đối chứng Einzelgänger -20,0; Fireship thắng ở -22). [ĐO]
6. **Độ dài**: outlier 23-73 s; 9/11 đo được ở 39-59 s; hai Short ngắn nhất (23 s, 27 s) là clip có sẵn hoặc hài. [ĐO] Dữ liệu 35 tỉ view của Nate Black (13 s và 60 s là hai đỉnh) là nguồn thứ cấp của vidIQ, chưa kiểm. [SUY LUẬN]
7. **Giọng**: nhịp nói ~3-5 từ/s ở 3 s đầu (EN), 4,7 từ/s ở clip; đối chứng triết lý ~2 từ/s (chậm, hợp tâm trạng nhưng không viral). [ĐO ước]

## 3. Dữ liệu lab của ta (`shorts_lab.py report`, 7 ngày đến 13/12)

17 Short đã chấm / 28 chờ. Trung vị view 24h: MIM 799 (n=6, 0 đạt), CK 935 (n=6, 2 đạt), CL 382 (n=5, 0 đạt). Tốt nhất CK 1136 (Giảm trừ gia cảnh), tệ nhất MIM 2 (Wi-Fi viết tắt gì). [ĐO]

**Vì sao phần lớn <1k/24h, so với người thắng**
- **Dải 300-1100 là phẳng ở mọi khuôn và mọi biến đổi đã thử** (khung 0 có số vs câu hỏi, Veo 8 s vs đồ hoạ, theme gridcard...). 6 biến đổi khác nhau cho cùng dải 370-950 (trừ 1 ca 2 view). [ĐO] Một yếu tố chung cho mọi khuôn chưa được thử đang quyết định kết quả: các khuôn lab đổi nội dung/khung 0, chưa đổi các yếu tố sau (cả 8/8 outlier đo được đều có): giọng bắt đầu ở 0,0-0,2 s, đối tượng chuyển động hoặc chữ rất lớn ở khung 0 cùng lúc với lời đầu, không lặng, không chào. Ta chưa đo được 17 Short của lab theo các thước này (cần thêm trong v5). [SUY LUẬN]
- **Giọng TTS tiếng Việt kể liền 25-35 s** vs người ở outlier: cảm xúc/hài/giọng mạng (Hi Story) và âm thanh gốc của clip (Hưng Kể). Outlier VN lớn đều có yếu tố cảm xúc dân tộc, hài mạng, hoặc clip có sẵn, không có Short giải thích "giọng máy đọc" nào lọt top trong mẫu. [SUY LUẬN từ đợt 1 + mẫu này]
- **Kênh nhỏ + Short mới = seed audience nhỏ.** Sherman: Short được thử trên nhóm nhỏ; viewed-vs-swiped quyết định có mở rộng không. 300-1100 view là đúng mức "được thử nhưng không được mở rộng". Phân bố kết quả của ta rất hẹp (mọi số trong 1k) trong khi outlier hơn 1M là đuôi dài cách xa; một lô 17 không đủ để có "đuôi". Đối chứng: ngay Einzelgänger 2,39M sub, Short trung vị ~27k = 1% sub; Magnates 1,86M sub trung vị ~50k. Nghĩa là "<1k" ở kênh nhỏ là mức nền, chưa chứng tỏ khuôn tồi. [ĐO đối chứng; kết luận SUY LUẬN]
- **Khuôn chỉ có 2 chiều chữ/số, không có "đối tượng sống".** Hit CK ("Giảm trừ gia cảnh 15,5 triệu", "Bánh mì Berlin 200 tỷ") là con số đời thường với mệnh giá người xem tự nhận ra (khớp L2 của đợt 1), và vẫn chỉ ~1,1k. Hit lớn ngoài ngách (Fireship, Infographics) là hình hoạt hoạ/chuyển động nhận ra ngay + hài/tính chất lạ. [SUY LUẬN]
- **Lab mới 1 biến/1-3 Short, ngưỡng pass 1k.** Cỡ mẫu 1-3 không phân biệt được 800 với 1100. Lab không thể xác nhận hay bác một giả thuyết ở n này. [ĐO cỡ mẫu]
- **Wi-Fi viết tắt gì = 2 view** (dạng câu đố đã chết ở đợt 1; ở đây 2 view có thể do lỗi phân phối/kiểm duyệt chứ không phải hấp dẫn) - cần kiểm tra trước khi coi là bằng chứng khuôn tồi. [SUY LUẬN]

## 4. Nhóm khía cạnh Short (tóm lược theo yêu cầu)

| Khía cạnh | Cái đo/đọc được |
|---|---|
| 1-3 s đầu (hình + lời) | Lời đầu 0,0-0,2 s; chữ vàng lớn/đối tượng chuyển động ở khung 0; câu đầu thường là tuyên bố hoặc câu hỏi lạ ("how god programmed birds", "Being a king is a very hungry job") [ĐO] |
| Loop/xem lại | Không thấy loop thị giác trong 11 video; không nguồn chính thức xếp loop; lượt lặp được tính từ 31/3/2025 nên loop làm tăng view nhưng chưa chứng minh tăng phân phối [ĐO + nguồn] |
| Độ dài | 23-73 s; đỉnh 39-59 s; Short 3 phút cho phép từ 10/2024 nhưng outlier trong mẫu hầu hết <75 s [ĐO] |
| Nhịp | 0-5 cắt/10 s, cả hai cực thắng; luôn có thay đổi nhìn thấy [ĐO] |
| Phụ đề | Phụ đề cứng từng từ tô màu ở VN (Hi Story, Hưng); Fireship/Infographics ít phụ đề, chữ lớn từng từ khoá [ĐO khung hình, ít mẫu] |
| Âm thanh | Giọng bắt đầu ngay, nhạc nền xuyên suốt, không lặng; LUFS không phân biệt [ĐO]. Âm thanh trend: không đo được, không có nguồn chính thức [giới hạn] |
| Kết | Câu hài/bình/CTA 1 từ ("Subscribe"), không loop [ĐO] |
| Short -> Long | Không video mẫu nào có số đo chuyển sang Long; "Video liên quan" cần chọn tay; lab ta đã ghi Short->Long = 0 ở 3 kênh (memory #330). Cần đo lượt bấm liên kết, không có dữ liệu ngoài [giới hạn] |
| Nhịp đăng | Hi Story 4 Short/27 ngày ra 4/4 trên 600k (mẫu nhỏ); lab ta 3/ngày/kênh; Johnny Harris/Einzelgänger đăng theo đợt 2-6 Short cùng ngày [ĐO] |

## (1) Chuyển được cho 6 kênh
- **Đo thang "0,2 s": mọi Short của ta phải có lời đầu ở ≤0,2 s, khung 0 có đối tượng chuyển động hoặc chữ lớn, 0 lặng >0,3 s.** Làm được bằng HyperFrames: bỏ đầu im, cắt đầu TTS, trim silence; kiểm bằng ffmpeg silencedetect (script nhẹ). Áp cho cả MIM/CK/CL.
- **MIM**: giữ khuôn DKHD "một lỗi + so sánh + hành động"; thử lời đầu ở 3 từ/s kể cả TTS nhanh hơn. **CK**: giữ "con số hai thời điểm" (2/2 đạt ~1,1k), thêm chuyển động ở khung 0 (đếm số cuộn) và đối tượng quen (tô phở, tờ tiền). **CL**: Short ngắn 15-25 s "cảnh thật + nghịch lý" (Yakuzapedia) thay "phim ngoài đời thật" (0/5, ~380).
- **BUD/FS**: loại "triết lý giọng đọc chậm" (đối chứng Einzelgänger 0,05x); BUD giữ cảnh liền có chuyển biến; FS lookup 10 s giữ như đợt 1.
- **VSD**: giai thoại sử có nhân vật + hài/tiếng lóng + phụ đề từng từ (Hi Story) - làm được bằng TTS + ảnh tư liệu, nhưng giọng TTS là rủi ro.

## (2) Khác gì quy trình hiện tại
- v4/lab đang đổi nội dung khung 0 (số, câu hỏi, clip Veo); chưa kiểm các thước tín hiệu thời gian (lời 0,0-0,2 s, 0 lặng, tốc độ từ/s ở 3 s đầu). Lab chưa tách "giọng" khỏi "khuôn".
- Lab pass ≥1k ở n=1-3 không đủ để kết luận khuôn; tín hiệu "pass/fail" quá thô khi mọi giá trị đều 300-1100.
- Lab chưa gắn "Short -> Long" (liên kết liên quan) với đo lượt bấm.

## (3) Đề xuất cho v5 (chủ kênh duyệt, không phải luật)
1. **Đo trước khi thử thêm**: chạy 1 lần script đo (lời đầu, lặng, từ/s 3 s đầu, cắt/10 s) trên 17+28 Short lab đã đăng, đối chiếu view 24h. Nếu mọi Short đã có lời đầu <0,3 s và 0 lặng thì loại giả thuyết này; nếu không, sửa một biến này trước.
2. **Thử giọng người/giọng hài thật trên 3 Short** (CK + MIM + VSD) cùng nội dung với bản TTS, để tách "giọng" khỏi "khuôn" (một biến).
3. **Tăng n mỗi nhánh lên ≥5**, bỏ cổng pass 1k cho từng Short; đo trung vị và tỉ lệ ≥1k trên lô.
4. **Short có "đối tượng quen chuyển động"** (tô phở, điện thoại) thay vì chữ trơn ở khung 0 - đã có clip Flow, thử cả bản không Flow có chuyển động.
5. **Gắn "Video liên quan" tay cho 100% Short ra Long**, đo lượt bấm sang Long từ YouTube Studio (đã có kế hoạch #331).
6. **Không đầu tư loop** cho tới khi có bằng chứng; chỉ giữ kết "câu bình/CTA 1 từ".

## (4) Không nên chép
- "Hậu tố kênh khác" (and I respect your time), nhãn [No AI].
- Short triết lý/khắc kỷ giọng chậm (Einzelgänger 0,05x), Short giải thích 50 s thuần chữ.
- Clip có sẵn/cảm xúc dân tộc (Hưng Kể: Bác Hồ 3,37M) - tính chất viral nằm ở nội dung quyền sở hữu/ cảm xúc, không chuyển được bằng khuôn.
- Tiêu chí blog "swipe-away <30% = 4x phân phối", "loop 18%": không nguồn chính thức.

## (5) Giới hạn dữ liệu
- Chưa đọc được Help chính thức về "Stayed to watch" (trang 404/không có); Creator Insider chỉ qua bài tóm lược thứ cấp.
- Sub tải bị 429 nên từ/s 3 s đầu thiếu 4/11 video; Infographics -gFt/V15/Dkhm thiếu số từ. Số từ lấy từ phụ đề tự động (±).
- Không đo được LUFS của "trend sound" hay tách giọng/nhạc; không phân biệt giọng người/AI.
- 4/10 kênh quét không có dữ liệu (OverSimplified, Wendover trả rỗng; "Historically" nhầm kênh nhỏ). 28 outlier đã gộp 8 từ đợt 1; chưa tìm được outlier money/CK, tâm linh hay BUD thật sự (≥1M) trong lần quét này - kênh Magnates/Einzelgänger (kinh doanh/tâm linh) không có Short ≥1M trong cửa sổ quét.
- Lab chỉ 17 Short đã chấm; chưa có dữ liệu rewatch/swiped-away của Studio để so.
- Sự cố: lệnh `pkill -f dl.sh` dùng nhầm khi dọn dẹp (chỉ nên dừng PID của mình); có thể đã dừng một tiến trình dl.sh của agent khác trong cùng thư mục research763. Cần kiểm tra mảng khác nếu thiếu file.

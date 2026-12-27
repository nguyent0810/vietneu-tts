# Explainer cho Short 6 kênh: bài nào nên, bài nào không, dựng thế nào (27/12/2026)

Nối tiếp `2026-12-26-explainer-6-kenh.md` (bản hôm qua đi sâu Long, phần Short còn sơ). Người đọc: Lead và chủ kênh. Bản này chỉ gồm tài liệu và ba cảnh thử khung dọc; không đổi đường dựng nào, không đăng gì.

"Cảnh explainer" ở đây là cảnh vẽ bằng mã, một vật biến đổi đúng theo từng từ của giọng đọc, dựng bằng máy của VSD (`hyperframes_short/explainer/`, điều phối bởi `pipelines/vsd/ex.py`).

Nhãn: **[ĐO]** số có trong file đo của repo hoặc đo trong phiên này; **[SỔ]** số Lead ghi trong sổ việc 26–27/12, phiên này không tìm thấy file gốc để đối chiếu; **[WEB]** đọc trên trang công khai ngày 27/12/2026 (chỉ lượt xem, độ dài, ngày đăng; không xem video); **[SUY]** suy luận.

## 0. Kết luận một trang

Điều quyết định ở Short là người xem **có dừng lại ở giây đầu không**. Ở FS, view đi cùng tỉ lệ xem tiếp (tương quan hạng 0,64) hơn hẳn giữ chân (0,19) [ĐO, 73 bài, 23/12]; ở BUD là 0,57 so với 0,17 [SỔ, 164 bài]. Cảnh explainer bản Long dựng dần từ khung trống, tức là yếu đúng ở giây ấy. Vì vậy câu trả lời không phải "chèn explainer vào Short", mà là: **khung 0 phải đã là thứ kênh ấy đang thắng (bảng, bài kệ, câu hỏi có vật), phần explainer chỉ thêm chuyển động trả lời "vì sao"**.

| Kênh | Quyết | Dạng Short | Số bài thử | Khung nhường chỗ | Đo bằng | Thắng nếu | Dừng nếu |
|---|---|---|---|---|---|---|---|
| **FS** | **THỬ nhỏ** | K1 "bảng sống": bảng tra đủ ngay khung 0, hạt/kim/vành chuyển động giải thích cách tính. Chỉ đề "tự tính" (Kim Lâu chia 9, Tam Tai đủ 12 chi, số cuối năm sinh ra Can) | 4 | Chỉ khung của làn đang thua trong bảng thay bài thua (ứng viên: suất 21:00–22:00 của loạt một năm sinh, trung vị 1.422–2.021 [ĐO]). Không đụng 06:00, không đụng suất bảng nhiều tuổi | xem tiếp = engaged/views; engaged views 7 ngày | ≥ 3/4 bài có xem tiếp ≥ 38% **và** view 7 ngày ≥ 2.778 (trung vị kênh 30 ngày) | ≥ 3/4 bài xem tiếp ≤ 32% (mức của loạt thua) |
| | **KHÔNG LÀM** | Explainer giảng cơ chế dựng dần 25–40 giây; thay bảng nhiều tuổi bằng cảnh vẽ; bài một tuổi | | | | | |
| **BUD** | **THỬ** | K2 "thẻ kệ sống" (bài kệ đủ từ khung 0, vật trong lời kệ tự chuyển động, lặp 10 giây) và K3 "hỏi, thấy, lật" (ví dụ có sẵn trong kinh, có lời, 17–25 giây) | K2: 3; K3: 3 (chính là 3 bài của #1073) | Suất thẻ hỏi đáp cũ (trung vị 186 [SỔ]) và suất v2 đa cảnh (52 [SỔ]). Giữ nguyên suất thẻ kệ tượng lớn | xem tiếp; engaged views 7 ngày, so với thẻ kệ tượng lớn **đăng cùng tuần** | trung vị ≥ trung vị thẻ kệ tượng lớn cùng tuần và xem tiếp ≥ 43% | trung vị dưới thẻ hỏi đáp cùng tuần |
| | **KHÔNG LÀM** | Explainer giáo lý thuần (bốn, tám, mười hai...) dạng Short; vẽ Phật, vẽ thầy bằng nét hoạt hình | | | | | |
| **VSD** | **LÀM tiếp**, sửa cách đọc số | Đang làm. Nghiêng đề "vì sao" có bản đồ, tên đất, và K1 "dày một lúc"; thêm 4 bài K4 30–45 giây để so với bài lặp vòng | theo nhịp 5 bài/ngày | không đổi | **engaged views và xem tiếp**, không dùng view (#1074) | đã có phép thử 8 cặp trong `BRIEF.md` | |
| **MIM** (đề xuất) | **THỬ, bằng chứng ngoài mạnh nhất** | K4 "một cỗ máy, một cơ chế" 30–50 giây | 5 | suất Short "Vì sao..." sẵn có | engaged views 7 ngày so với trung vị Short MIM | phiên phụ trách quyết | |
| **CK** (đề xuất) | **THỬ** | K4 với một vật ẩn dụ (két, bể nước, giỏ hàng); K1 cho bảng so | 3 | như trên | như trên | | |
| **CL** (đề xuất) | **THỬ rất nhỏ** hoặc chưa làm | K3 "một vật chứng phá án" | 3 | suất của nhóm "mở bằng ngày/năm" (engaged/view 0,28 [ĐO]) | sub/1.000 view và xem tiếp | | |
| | **KHÔNG LÀM** | Mặt bằng hiện trường, dòng thời gian đối chiếu ở Short: để cho Long | | | | | |

Mọi ngưỡng trên để quyết làm tiếp hay dừng, không phải cổng chặn. Phần MIM, CK, CL chỉ là đề xuất cho phiên phụ trách.

**Ba điều bản hôm qua nói mà bản này sửa**

1. "Short tra cứu FS: không dùng explainer" là đúng với cảnh dựng dần, nhưng quá tuyệt đối. Bài FS thắng lớn nhất hiện nay (`ZahAN6yggDA`, 81 nghìn view sau 3 ngày [SỔ]) có khung đầu là chữ "Mùi" rất to và **bảng mở dần ba tầng** [ĐO, `thang_thua.md` mục 4]; khuôn vòng 12 chi 10 giây có trung vị 7.310 [ĐO, 21/12]. FS đã thắng bằng hình chuyển động; ranh giới thật là "khung 0 có cho tôi thấy mình không".
2. Trung vị 951 view của 10 bài explainer VSD không dùng được làm bằng chứng. Bài cao nhất, Chuông Quy Điền, có 2.307 view nhưng 87 lượt xem thật [SỔ, 27/12]: phần còn lại là phát lại của bài lặp vòng. Ba bài có số thật: "Nước ta từng có mấy tên" 436 lượt thật, giữ 80%; Cổ Loa 518, 51%; Bạch Đằng 373, 59% [SỔ].
3. Phép thử T4 (cặp A explainer, B bảng tĩnh **cùng đề**) không nên chạy: hai bài cùng đề trên một kênh là tự giẫm nhau và là đúng kiểu "nội dung na ná" mà YouTube nêu tên (mục 6). Thay bằng so với lịch sử của chính khung giờ ấy.

## 1. Bằng chứng

### 1.1 Số của kênh mình

| Kênh | Điều đo được | Nguồn, ngày | Ý nghĩa cho explainer |
|---|---|---|---|
| FS | Bài thắng có xem tiếp 38–43%, bài thua cùng khuôn 29–32%; cả hai đều được xem lại (AVP 128–179%) | [ĐO] `output/cl_staging/ops/nghien_cuu_short_2312/thang_thua.md`, 23/12 | Giữ chân không phải chỗ nghẽn. Thêm "hiểu" không cứu được bài mà người ta đã lướt |
| FS | Đếm nhiều tuổi hoặc cả dải năm sinh: trung vị khoảng 7.700 (n=8). Một năm sinh ở tiêu đề: 1.300–1.566 (n=24) | [ĐO] cùng file | Cảnh explainer phải phủ nhiều tuổi ngay khung 0 |
| FS | Khung đầu "lịch 30 ô số nhỏ" thuộc loạt thua; "bảng 10 dòng", "6 dòng xanh đỏ", "lưới 12 con giáp" thuộc bài thắng | [ĐO] cùng file, mục 4–5 | Chữ trong bảng phải to; 36 năm sinh là sát trần |
| FS | "Dạng cách tính từng yếu khi là giảng 25 giây; giữ 12–15 giây"; bài giảng "Quy luật ghi nhớ 10 Thiên Can" 853 view | [ĐO] `bao_cao.md` đề fs_23, fs_30 | Explainer FS phải ngắn và là bảng, không phải bài giảng |
| FS | Bảng nhiều tuổi: 81 nghìn view/3 ngày (giữ 188%), 41 nghìn (214%), 11 nghìn (181%) | [SỔ] 26/12 | Khung thắng. Không chèn gì vào |
| BUD | View đi theo tỉ lệ ở lại (0,57), không theo giữ chân (0,17). Sau 21/12: thẻ kệ tượng lớn trung vị 496 (5 bài), thẻ hỏi đáp cũ 186 (6), v2 đa cảnh 52 (7) | [SỔ] 26/12 | Khung 0 đủ nghĩa (thẻ kệ) thắng đa cảnh dựng dần |
| BUD | Bài cao nhất kênh là một câu hỏi "vì sao" có vật: "Sao tóc tượng Phật lại xoắn tròn?" 3.118 view, xem tiếp 48% | [ĐO] `thang_thua.md` | Có chỗ cho K3, nhưng 4 bài cùng khuôn còn lại chỉ 110–660 |
| BUD | Mệnh đề khái niệm (Pháp, Kinh chữ, Niệm): trung vị 0–10 view | [ĐO] `2026-12-21-thang-thua-3kenh.md` mục 2.2 | Explainer giáo lý thuần là làn đã thua |
| BUD | Cả kênh rơi từ 3.656 view/ngày (18/12) xuống 367 (20/12), chưa hồi | [ĐO] 23/12 | Mọi so sánh phải cùng tuần đăng |
| VSD | Short ảnh + chữ: AVP trung vị 54%, xem tiếp 43–47% ở 5 bài đứng đầu | [ĐO] 21–23/12 | Mức để so explainer |
| VSD | Explainer: 436 lượt thật/80%; 518/51%; 373/59%; bài lặp vòng 2.307 view/87 lượt thật; bài vòng tự động phần lớn dưới 150 view | [SỔ] 27/12 | Mẫu 3–4 bài. Chiều hướng tốt ở giữ chân, chưa kết luận được |
| CL | 325 Short/28 ngày, 25 nghìn view; nhóm kể chuyện có nhân vật 2,09 sub/1.000, nhóm mở bằng ngày/năm 0,99; loạt 60 bài gần giống nhau gần 0 sub | [ĐO] `cl-short-gap-2026-12/bao-cao.md`, 14/12 | CL thua ở nhân vật và cảm xúc, không ở sơ đồ. Loạt theo khuôn đã bị phạt một lần |
| MIM | Short "Vì sao..." khoảng 900 view/24 giờ, cao hơn mọi Short công nghệ đời thường tiếng Việt tìm được | [ĐO]+[SUY] `viral-2026-12/mim/mim-short.md`, 13/12 | Kênh hợp nhất |
| CK | Không tìm được Short kinh tế nào vượt 10% số sub của kênh đăng | [ĐO] `viral-2026-12/ck/ck-short.md` | Trần thấp; thử ít |

### 1.2 Ngoài kia: Short explainer thắng ở đâu, thua ở đâu

Lượt xem đọc ngày 27/12/2026 [WEB]. Không xem video, nên cách mở và cách dựng của kênh ngoài **không kiểm được**; chỉ dùng lượt xem, độ dài và tiêu đề.

| Ngách | Bài, kênh | View | Dài | Rút ra |
|---|---|---|---|---|
| Cơ chế, quốc tế | [How Stitches Work](https://youtube.com/shorts/ttuKeS5k4Uo), Zack D. Films | 256 triệu | 31 s | Tiêu đề là một câu hỏi cơ chế |
| | [I'm still astounded this is true](https://youtube.com/shorts/P11ykXwx4-k), 3Blue1Brown (hình vẽ bằng mã) | 63,4 triệu | 60 s | Gần cách làm của mình nhất |
| | [Coin-Sized Black Hole](https://youtube.com/shorts/n2sn4kkkGQM), Kurzgesagt | 20,4 triệu | 56 s | |
| Công nghệ (MIM) | [Why do computers suck at math?](https://youtube.com/shorts/s9F8pu5KfyM), Fireship | 8,8 triệu | 54 s | |
| | [Why Can't Robots Check "I'm Not A Robot"?](https://youtube.com/shorts/rme6PT7-CRI), Cleo Abram | 34,3 triệu | 48 s | "How ChatGPT works" dạng Short thì đã no: hàng chục bài dưới 1.500 view |
| Kinh tế (CK) | [Cách ngân hàng từ 1 tỷ tạo ra 9 tỷ](https://youtube.com/shorts/iAQx5B_5C_k), Huy Dao | 2,6 triệu | | Tiếng Việt, đúng dạng cơ chế. "Lãi kép là gì" thì toàn bài dưới 1.000 view |
| | [Do YouTubers still make money if you skip the ads?](https://youtube.com/shorts/lER_aNgS7s0), How Money Works | 4,4 triệu | 50 s | |
| Sử Việt (VSD) | [Vì sao Việt Nam có hình chữ S?](https://youtube.com/shorts/4ZoNK99OOkE), Hóng Lịch Sử | 1,96 triệu | 67 s | Các bài "Vì sao" khác của kênh: 59–175 nghìn. Một bài bứt, còn lại trung bình |
| | Hùng Ca Sử Việt (149 nghìn sub), Short đánh số tập | 24–562 | | Khuôn lặp, đánh số: thua |
| Phong thuỷ (FS) | [Tại sao 12 con giáp Việt Nam là Mèo còn Trung Quốc là Thỏ?](https://youtube.com/shorts/x2T5vjjKa8E) | 728 nghìn | 47 s | Câu hỏi nguồn gốc văn hoá, không phải "cách tính". **Không tìm thấy Short giải thích cách tính Tam Tai, Kim Lâu, ngũ hành nào có view lớn** |
| Phật giáo (BUD) | [She Begged the Buddha for Her Baby](https://youtube.com/shorts/6ln-Jheqzks), Spiritual Stories | 2,13 triệu | 53 s | Truyện tích thắng |
| | Doug's Dharma; các bài "Four Noble Truths in 60 seconds" | cao nhất 26 nghìn; 15–2.300 | | **Explainer giáo lý thua** |
| Vụ án (CL) | [How a Tiny Piece of Plastic Helped Catch a Hit-and-Run Driver](https://youtube.com/shorts/5PBWjScOBQQ), Paper Moon Studio | 27 nghìn/2 ngày | 26 s | Bài gần "cơ chế phá án" nhất. Không tìm thấy Short vụ án có sơ đồ hay bản đồ 3D nào thành công; fern không có Short |

Số trong nước đã có sẵn trong repo (23/12 [ĐO]): Đoàn Chí Công, "Bảng tra hợp xung 12 con giáp" 224 nghìn, 16 giây; "8 tên nước Việt Nam" 484 nghìn, 98 giây; "Nam Kỳ lục tỉnh là 6 tỉnh nào" 346 nghìn, 61 giây; thẻ 9 giây về buông bỏ 439 nghìn.

Đọc chung [SUY]: Short explainer thắng rõ ở khoa học, công nghệ, tiền bạc; ở sử Việt khi là câu "vì sao" về thứ ai cũng biết; **ở phong thuỷ và Phật giáo, thứ thắng là bảng tra và truyện/kệ, không phải giải thích**. Danh sách chỉ gồm bài thắng nên không chứng minh nhân quả.

### 1.3 Giây 0–3

- YouTube gọi chỉ số là **"Stayed to watch"**: tỉ lệ lần xem ở lại qua mấy giây đầu. "Engaged views" không tính lượt lặp ([YouTube Help](https://support.google.com/youtube/answer/12220281), [blog YouTube 19/08/2026](https://blog.youtube/inside-youtube/engaged-views-youtube-explained/)) [WEB]. YouTube không công bố mốc nào. Mốc "bài tốt thường 70–90%, dưới 60% hiếm khi chạy" là của một nhà phân tích (Paddy Galloway, 2023, 33 kênh, 5.400 Short), mẫu cũ và nhỏ.
- Số "xem tiếp" của mình là engaged/views lấy từ API, **không cùng thang** với "Stayed to watch" trong Studio (bài thắng của FS chỉ 38–43%). Chỉ so trong nội bộ kênh.
- Bài thắng của mình mở thế nào [ĐO, `thang_thua.md` mục 4]: FS, bảng đủ dòng hoặc một chữ rất to ngay giây 0, câu đầu chứa chìa khoá ("Ba tuổi đi lên, ba tuổi chững lại"); BUD, cận mặt tượng với nhãn "Tóc hay ốc?" hoặc cả bài kệ hiện sẵn; VSD, ảnh thật với một cụm chữ to. Không bài nào mở bằng khung dựng dần.
- Máy dựng VSD đã có luật đúng cho việc này: "vật chính đã chuyển động ở giây 0", "chuyển cảnh hay cú máy rõ trước giây 4", "nhịp mới ở giây 6–9" (`pipelines/vsd/lead/BRIEF.md`). Đo 14/12 [ĐO]: 79% Short VSD vào lời trong 0,3 giây và không có quãng lặng; FS 10%, BUD 13% (FS cố ý lặng ở khung dừng hình).
- Hệ quả cho khuôn: giây 0 phải có đủ ba thứ, **(a) thứ để người xem tìm thấy mình hoặc nhận ra vật quen, (b) một câu hỏi bằng chữ to dưới 24 ký tự, (c) một vật đang chuyển động**. Bản Long của cảnh Tam Tai hôm qua chỉ có (c).

### 1.4 Lặp vòng và độ dài

Không tìm thấy đo đạc nào cho thấy explainer lặp vòng làm tăng lượt xem thật; các câu kiểu "dưới 30 giây giữ chân trên 100% nhờ lặp" là ý kiến của blog công cụ [WEB]. Từ 31/03/2025 view Short đếm cả lượt phát lại, còn điều kiện kiếm tiền và doanh thu tính theo engaged views. Mọi explainer cơ chế đứng đầu ở bảng 1.2 đều dài 30–60 giây. Số của mình khớp: bài lặp vòng 2.307 view chỉ có 87 lượt thật.

Kết luận dùng được: **lặp vòng làm đẹp số view, không làm đẹp số dùng để bật kiếm tiền**. Giữ lặp vòng ở nơi nó là bản chất của khuôn (bảng 10 giây của FS, thẻ kệ của BUD); với bài giải thích cơ chế thật (VSD, MIM, CK) nên thử 30–45 giây có kết.

## 2. Bốn khuôn Short explainer

Khác bản Long ở năm chỗ: khung 0 đã đủ nghĩa, không dựng từ trống; một bài một cơ chế; phụ đề bật (Long tắt phụ đề của cảnh); chữ lớn tối đa 24 ký tự và nằm trong vùng an toàn dọc (x 24–1056, y 84–1574, tránh cột nút x > 960 dưới y 1000); có lý do xem lại.

### K1. Bảng sống (FS; VSD dạng "dày một lúc"; CK bảng so)

Dài 13–18 giây, lặp vòng, 45–62 tiếng. Khung 0: bảng tra đủ dòng, chữ ≥ 43 px, nhóm "trúng" đã tô sẵn, một hạt đang chạy.

| Giây | Việc |
|---|---|
| 0–2,5 | Câu hỏi chìa khoá ("năm sinh của bạn nằm ở ô nào?"). Bảng đã đủ. Hạt nhảy qua các ô |
| 2,5–6 | Gọi tên nhóm trúng, từng ô nháy theo đúng từ |
| 6–11 | Cơ chế: hạt đếm thong thả, hết vòng thì quay về ô đầu |
| 11–16 | Một ví dụ chạy trọn: phép tính hiện ở dòng phụ, hạt dừng, ô kết quả sáng |
| nửa giây cuối | Lớp phủ tắt, hạt về chỗ cũ, khung cuối bằng khung 0 |

Lý do xem lại: lần đầu tìm năm sinh của mình, lần hai mới theo hạt. Cảnh mẫu: `explainer-short/fs_kimlau.js`.

### K2. Thẻ kệ sống (BUD)

Dài 9–12 giây, lặp vòng, không lời đọc (hoặc một giọng chậm), chuông bát và khoảng lặng. Khung 0: đủ bốn dòng kệ, số kệ, vật trong lời kệ nằm yên.

| Giây | Việc |
|---|---|
| 0–1,3 | Bài kệ đã đủ. Giọt nước rơi xuống lá |
| 1,3–3 | Giọt đậu, lá lún nhẹ. Dòng kệ thứ ba sáng lên |
| 3–6 | Giọt lăn ra mép, không thấm. Dòng cuối sáng lên |
| 6–9 | Giọt rời lá, vòng nước lan, lá bật lại |
| 9–10,4 | Lặng. Khung cuối bằng khung 0 |

Khác thẻ kệ hiện có: hình không phải nền, hình **là** phép ví của bài kệ. Chuyển động chậm, một lần, không nảy. Cảnh mẫu: `explainer-short/bud_lasen.js`.

### K3. Hỏi, thấy, lật (BUD ví dụ trong kinh; VSD giai thoại; CL một vật chứng)

Dài 17–25 giây, có lời, 50–75 tiếng, không lặp vòng. Khung 0: một vật ở trạng thái căng nhất, câu hỏi là chữ lớn.

| Giây | Việc |
|---|---|
| 0–2,5 | Câu hỏi có vật ("Dây đàn căng quá, gảy có ra tiếng không?"). Trục đang vặn, dây rung gắt |
| 2,5–4 | Hậu quả thứ nhất, thấy được: dây đứt |
| 4–6 | Vế đối: chùng, gảy không ra tiếng |
| 6–11 | Ai hỏi, hỏi ai, nguồn nào. Vật vẫn làm việc (trục vặn lại) |
| 11–15 | Lật: vừa đủ, dây ngân, vòng âm toả ra |
| 15–17 | Câu hỏi về người xem, kim trên thước lắc giữa hai đầu |

Cảnh mẫu: `explainer-short/bud_daydan.js`.

### K4. Một cỗ máy, một cơ chế (MIM, CK; VSD bài "vì sao" dài)

Dài 30–50 giây, có lời, 90–130 tiếng (đúng giới hạn bài explainer thường của `build.py`), có kết. Giây 0: kết quả lạ kèm một con số người xem đã gặp ngoài đời; giây 2–4: cắt lớp hoặc mở nắp; ba bước của cơ chế, mỗi bước 6–9 giây, mỗi bước một con số có vật mang; câu chốt đối lại câu mở. Đây là khuôn của ba bài mẫu VSD (Bạch Đằng, Cổ Loa, Một Cột) và là khuôn duy nhất có bằng chứng ngoài mạnh (mục 1.2). Không dựng mẫu trong bản này vì máy VSD đã có ba bài chuẩn.

| Khuôn | FS | BUD | VSD | CL | MIM | CK |
|---|---|---|---|---|---|---|
| K1 bảng sống | thử | | có (dày một lúc) | | | được |
| K2 thẻ kệ sống | | thử | | | | |
| K3 hỏi, thấy, lật | | thử | có | thử | được | |
| K4 một cỗ máy | không | không | thử thêm | không | thử | thử |

## 3. Từng kênh

Bảng màu và chất liệu của FS, BUD giữ như mục 3 bản hôm qua; dưới đây chỉ ghi phần riêng cho Short.

### 3.1 FS

**Chất liệu**: sơn mài. Nền then `#150807` loang cánh gián `#5a1a10`; ô thường màu cánh gián, viền vàng mảnh; **ô trúng dát vàng quỳ** `#E8C36A` chữ then; kết quả tốt màu ngọc `#7FD3A6`; chữ ngà `#F1E6CF`. Vật chuyển động: hạt vàng, kim, vành xoay, ánh bóng lướt mặt vàng. Âm: mõ gỗ, tick khi hạt vào lỗ.

![FS Kim Lâu](explainer-short/khung/fs_kimlau.jpg)

**Năm đề mẫu** (dữ kiện phải lấy từ `fs_calendar` và gói dữ kiện của bài, không lấy từ bản này)

| # | Tiêu đề | Câu mở | Ý hình |
|---|---|---|---|
| 1 | Kim Lâu 2027: năm sinh của bạn nằm ở ô nào? (đề fs_23) | "Năm hai không hai bảy, năm sinh của bạn nằm ở ô nào?" | Chín ô, 36 năm sinh, bốn ô dát vàng. Hạt đếm hết chín ô rồi quay về ô một; ví dụ 1990, tuổi mụ 38, bốn vòng dư hai (đã dựng mẫu) |
| 2 | Tam Tai của bạn rơi vào ba năm nào? Đủ 12 chi (đề fs_18) | "Tìm chi của bạn trên vòng này: ba năm Tam Tai nằm ngay đối diện." | Vòng 12 chi đủ từ khung 0. Tam giác tam hợp xoay tới đâu, cung ba năm khảm lên vành ngoài tới đó; bốn cung ghép kín vòng |
| 3 | Số cuối năm sinh cho biết bạn là Can gì (đề fs_30) | "Nhìn số cuối năm sinh. Số không là Canh, số một là Tân." | Mười ô 0–9 đủ từ đầu. Bánh răng mười Can quay một nấc mỗi năm, vì thế mười năm lặp lại một lần |
| 4 | Vì sao 60 năm mới gặp lại đúng tuổi mình? | "Mười Can, mười hai Chi. Vậy sao không phải một trăm hai mươi năm?" | Hai vành 10 và 12 răng ăn khớp; đếm số vòng cho tới khi hai vạch đỏ gặp lại: 60. Khung 0 có bảng "sinh 1967 gặp lại 2027", "1968 gặp 2028"... cho sáu năm sinh |
| 5 | Bảng hợp xung 12 chi: lục hợp nằm ngang, lục xung nằm đối đỉnh (đề fs_15) | "Chi của bạn hợp với chi nằm ngang hàng, xung với chi đối diện." | Vòng 12 chi; sáu sợi chỉ vàng nằm ngang nối các cặp lục hợp, rồi sáu đường kính nối các cặp lục xung. Cặp hợp và cặp xung phải lấy đúng từ `fs_calendar` |

**Cấm**: người, mặt, tay; bài cho một tuổi; gọi con giáp bằng tên con vật thay tên chi (Mão là mèo khi buộc phải nhắc); màu đỏ doạ cho ô phạm; hứa tiền; chữ "tham khảo" quá một lần; đẩy bảng ra sau giây 0; chữ bảng dưới 43 px; chèn vào suất 06:00 hay suất bảng nhiều tuổi.

Đề 4 là đề duy nhất thuần "vì sao". Nó đúng dạng đã thắng ngoài kia (câu hỏi nguồn gốc 12 con giáp, 728 nghìn) và cũng đúng dạng "kiến thức" FS từng thua; chỉ làm sau khi 1–3 có số.

### 3.2 BUD

**Chất liệu**: nâu trầm `#170d07`, ánh đèn dầu rọi từ trên, vàng nghệ `#F0B24A`, ngà `#F6EAD0`, mặt ao xanh rêu tối; than hồng `#D9623A` chỉ cho điều quá mức. Vật: lá sen, giọt nước, dây đàn, mâm, bè, ngọn đèn, lá bồ đề. Chuyển động vào ra 0,8–1,4 giây, không nảy. Âm: chuông bát, khoảng lặng.

![BUD lá sen](explainer-short/khung/bud_lasen.jpg)

![BUD dây đàn](explainer-short/khung/bud_daydan.jpg)

**Năm đề mẫu** (số hiệu kinh và lời kệ ghi theo trí nhớ: phải soát theo luật nguồn của kênh)

| # | Khuôn | Tiêu đề | Câu mở hoặc dòng kệ | Ý hình |
|---|---|---|---|---|
| 1 | K2 | Sầu rơi như giọt nước lá sen (Pháp Cú 336) | bốn dòng kệ, không lời đọc | Giọt nước rơi, đậu, lăn, rời lá; lá bật lại (đã dựng mẫu) |
| 2 | K3 | Dây đàn căng quá, gảy có ra tiếng không? (kinh Sona, Tăng Chi Bộ 6.55) | "Dây đàn căng quá, gảy có ra tiếng hay không?" | Một sợi dây: căng thì đứt, chùng thì câm, vừa đủ thì ngân (đã dựng mẫu) |
| 3 | K2 | Như đá tảng, gió không lay (Pháp Cú 81) | bốn dòng kệ | Gió thổi nghiêng cỏ, lá, khói hương; tảng đá giữa khung không nhúc nhích. Lời khen bay tới bên trái, lời chê bên phải, đều rẽ qua |
| 4 | K3 | Bị mắng, mâm cơm ấy về ai? (Tương Ưng Bộ 7.2) | "Dọn cơm đãi khách, khách không ăn, mâm cơm ấy về ai?" | Bản dọc của cảnh mâm cơm hôm qua: mâm đi tới toà trống, dừng, quay về bậc cửa |
| 5 | K3 | Mũi tên thứ hai (Tương Ưng Bộ 36.6) | "Trúng một mũi tên, đau một lần. Vì sao ta thường đau hai lần?" | Mũi tên thứ nhất cắm vào thân cây; mũi thứ hai đang giương thì tan thành lá bồ đề. Không vẽ người bị thương |

**Cấm**: vẽ Đức Phật hay một vị thầy bằng nét hoạt hình (dùng toà trống, cội bồ đề, hoặc không vẽ); biểu tượng tôn giáo khác; lời gán cho Phật mà không có kinh; nhân vật giả định; trống, whoosh; chuyển động nhanh, nảy; dùng cho bài vỗ về không có vật để ví.

**Chỗ lệch với góp ý của chủ kênh**: thẻ kệ đang nhỉnh là thẻ có **tượng lớn một bên**; cảnh vẽ bằng mã không có tượng. Hai cách: (a) thử K2 thuần như mẫu, coi là một kiểu thẻ kệ mới; (b) ghép ảnh tượng từ kho vào nửa khung, vật ví chuyển động ở nửa còn lại, cần máy chụp đọc được ảnh kho (mục 4). Nên thử (a) trước vì không tốn mã; nếu thua thẻ tượng thì mới làm (b).

### 3.3 VSD

Không đổi cách làm. Ba việc nên chỉnh từ số liệu:

- Đọc số theo lượt xem thật và tỉ lệ ở lại (#1074). Không lấy view của bài lặp vòng làm bằng chứng.
- Bài giữ chân tốt nhất trong mẫu nhỏ là "Nước ta từng có mấy tên" (80%): một danh sách để dò, tức K1. Ngoài kia cùng đề được 484 nghìn. Nên nghiêng kho đề về phía có danh sách hoặc bản đồ để dò.
- Thêm 4 bài K4 có kết, 30–45 giây, trong các suất không tính cặp của phép thử lặp vòng.

Chất liệu và bảng màu: theo `ex_styles.json`, mỗi bài một kiểu dân gian.

| # | Khuôn | Tiêu đề | Câu mở | Ý hình |
|---|---|---|---|---|
| 1 | K1 | Kinh đô nước ta từng dời mấy lần? (đề vsd_03) | "Tìm quê bạn trên bản đồ này: kinh đô từng ở rất gần." | Bản đồ đủ các kinh đô từ khung 0; một con dấu son nhảy theo năm, kéo sợi chỉ đỏ nối các điểm |
| 2 | K4 | Vì sao nước mình cong hình chữ S? | "Một nghìn năm trước, nước mình chỉ dài tới đèo Ngang." | Dải đất dài dần về phía nam theo từng mốc trước 1858; núi bên trái, biển bên phải ép dải đất thành chữ S. Chỉ dùng mốc đất liền đã rõ trong sử, không vẽ biển đảo |
| 3 | K3 | Qua Đèo Ngang: hai tiếng chim giấu hai chữ (đề vsd_09) | "Con quốc quốc, cái gia gia: hai tiếng chim, hay hai chữ?" | Hai con chim trên cành; tiếng kêu rơi xuống thành hai tấm chữ "quốc", "gia" |
| 4 | K4 | Vì sao gọi là Hà Nội? (đề vsd_06) | "Hà Nội nghĩa là bên trong sông. Sông nào?" | Bản đồ tỉnh Hà Nội năm 1831 giữa hai dòng sông; hai nét sông vẽ tới đâu chữ "Hà", "Nội" hiện tới đó |
| 5 | K1 | Nam Kỳ lục tỉnh là sáu tỉnh nào? (đề vsd_01, đã hẹn 27/12) | "Sáu tỉnh. Bạn kể được mấy?" | Đã làm; ghi ở đây làm mốc so cho K1 |

**Cấm**: sự kiện sau 1858, lãnh thổ tranh chấp, chi tiết sử không chép mà không ghi "minh hoạ".

### 3.4 CL, MIM, CK (đề xuất cho phiên phụ trách)

| Kênh | Chất liệu, màu | Năm đề mẫu (câu mở; ý hình) | Việc cấm |
|---|---|---|---|
| **MIM** | bản vẽ kỹ thuật trên nền xanh than `#0c1620`, nét lưới, một màu nhấn xanh lơ, khối trong suốt | 1. "Pin điện thoại chai vì nóng, không phải vì sạc nhiều": lát cắt viên pin, các hạt đi qua lại, nhiệt làm lớp màng dày lên. 2. "Vì sao gõ một chữ, máy đoán được chữ kế?": một chữ rơi qua các lớp, bảng xác suất hiện đủ từ khung 0. 3. "Wi-Fi xuyên tường, sao tới phòng ngủ lại yếu?": sóng qua từng bức tường, mỗi bức lấy đi một phần, con số còn lại ghi trên tường. 4. "Con chip 2 nm: 2 nm là đo cái gì?": phóng dần tới khi đếm được từng nguyên tử. 5. "Vì sao robot không tick được ô Tôi không phải robot?": đường chuột của người run, đường của máy thẳng | tin tức, giá cổ phiếu, logo hãng; đề "ChatGPT hoạt động thế nào" (đã no) |
| **CK** | giấy kẻ ô ngà, mực xanh đen, đồng xu, két, bể nước | 1. "Gửi 1 đồng, ngân hàng cho vay ra mấy đồng?": một đồng xu vào két, chín phần đi ra, vòng lại. 2. "Lãi kép: vì sao 10 năm đầu gần như không thấy gì?": hai chồng xu lớn song song, một chồng bỗng vượt lên ở năm thứ 15. 3. "Giỏ hàng 100 nghìn của năm 2016 nay còn gì?": giỏ hàng vơi dần, tờ tiền giữ nguyên. 4. "Bắp rạp phim 85 nghìn, vốn bao nhiêu?": ly bắp tách lớp chi phí. 5. "Giá lên, vì sao người ta lại mua nhiều hơn?": hàng người kéo dài theo đường giá | mã cổ phiếu, tên công ty, khuyến nghị mua bán, hứa lãi |
| **CL** | hồ sơ giấy, nền tối, một ghim đỏ, nét bút chì; người là khối không mặt | 1. "Một mẩu nhựa bằng móng tay chỉ ra đúng chiếc xe": mảnh vỡ ghép về chỗ khuyết. 2. "Két không bị cạy mà viên ngọc biến mất: chìa thứ hai ở đâu?": ổ khoá cắt lớp. 3. "Vì sao dấu vân tay để lại trên giấy sau 40 năm?": vệt mồ hôi dưới bột. 4. "Lá thư tống tiền bị lộ vì một chữ gõ lệch": búa chữ của máy đánh chữ lệch nửa li. 5. "Codex Gigas nặng 74,8 ký: ai ném nó qua cửa sổ?": vật và hành động, dạng CL từng được AVP 101% | tái hiện bạo lực, thân thể nạn nhân; người còn sống hoặc chưa bị kết án; loạt đánh số tập |

Ba kênh này dựng bằng kho cảnh của `creator_v2` theo #901, không bê máy VSD sang; thứ mượn là bốn khuôn nhịp ở mục 2.

## 4. Kỹ thuật và công sức

### 4.1 Dùng lại được ngay

| Thứ | Ở đâu | Ghi chú |
|---|---|---|
| Sân khấu khung dọc, phụ đề theo từng từ, mốc `st.cue`, hàm khép vòng `p`, `vong`, `ve`, `khep` | `hyperframes_short/explainer/lib/stage.js:2-5`, `:33-43`, `:57-79` | Ba cảnh mẫu của bản này chạy trên đúng file ấy, không sửa dòng nào |
| Giọng theo kênh | `hyperframes_short/explainer/build.py:237-247` gọi `studio.short_tts_config` (`studio.py:102-120`), đọc `spec.channel` | Đổi `channel` là đổi giọng; không cần mã mới |
| Chụp khung, sổ chữ đo vùng an toàn | `hyperframes_short/explainer/capture.py` (`snap`, `render`), sổ `texts.json` | Đã dùng trong bản này |
| Trộn nhạc, tiếng động theo từ, nhạc khép vòng | `build.py:324-340`, `studio.py:338-348` | `audio.pool` nhận `"fs"`, `"bud"` |
| Soát hình: đứng yên tối đa 2,6 giây, chỗ nối vòng, tờ khung | `pipelines/vsd/ex.py:57-61`, `seam_check`, `picture_checks`, `review_sheets` | Là cảnh báo của VSD; FS, BUD gọi lại được |
| Cảnh explainer trong Long FS, BUD | `tools/long/scene_clip.py` (#1070) | Bộ vẽ kênh viết cho Long (#1072, #1073) dùng chung được cho Short nếu viết theo `W`, `H` thay số cứng |

### 4.2 Còn thiếu cho FS và BUD

| # | Thiếu | Chỗ đang gắn cứng | Công [ƯỚC] |
|---|---|---|---|
| 1 | Thư mục ra theo kênh | `build.py:54` ghi thẳng `output/cl_staging/vsd/explainer` (hàm `render` đã nhận `out`, `build.py:324`) | 1 giờ |
| 2 | Giới hạn lời theo khuôn | `build.py:56-57`: chỉ có 90–130 tiếng/30–45 giây và 45–62 tiếng/15–21 giây. K2 (bài kệ, 10 giây, có thể không lời) và K3 (50–75 tiếng, 17–25 giây) không lọt khung nào; `build.py:137-150` còn buộc câu cuối là câu hỏi | 2–3 giờ, thêm hai giá trị `loai`; bài VSD cũ không đổi |
| 3 | Bài không lời đọc (K2) | `build.tts` luôn đọc lời để lấy mốc | 2–3 giờ: cho phép `lines` chỉ dùng làm chữ, mốc theo phần trăm độ dài như cảnh mẫu |
| 4 | Nhạc theo kênh ở khâu soát | `pipelines/vsd/ex.py:284-285` buộc nhạc thuộc bộ VSD; `studio.py:348` chỉ tự chọn bộ cho VSD | 1 giờ |
| 5 | Đường nộp và đăng | `pipelines/vsd/ex.py:652-653` ghi `channel: "vsd"` vào hàng đợi của VSD. FS, BUD đăng bằng `tools/publish/upload_fs.py`, `upload_bud.py`, đọc `plan_*.json` (`upload_fs.py:149`) và đối chiếu `render.json` qua `tools/short/frozen_plan` (`upload_fs.py:107-110`) | nửa ngày: một lệnh nhỏ ghi hàng plan + `render.json` cho mp4 explainer. Không đi qua `ex.submit` |
| 6 | Soát nội dung theo kênh | `ex.content_errors` (`ex.py:205`) mang luật VSD (kiểu hình, nguồn sử). FS cần đối chiếu `fs_calendar`, BUD cần nguồn kinh | dùng khâu soát sẵn có của Short FS, BUD; không viết cổng mới |
| 7 | Ảnh kho trong cảnh (BUD phương án tượng một bên) | `capture.py:58-78` chỉ cho trang đọc file của job, font và thư mục của máy chụp | nửa ngày; chỉ làm nếu K2 thuần thua thẻ tượng |
| 8 | Bộ vẽ kênh | chưa có `lib/fs2d.js`, `lib/bud2d.js` (thuộc #1072, #1073). Ba cảnh mẫu đang tự vẽ nền sơn mài, lá vàng quỳ, lá sen, giọt nước, cần đàn trong file cảnh | gom vào hai ticket ấy, không mở ticket riêng |

### 4.3 Giờ máy và công

| Số | Giá trị | Loại |
|---|---|---|
| Cảnh mẫu FS 17,1 giây, khung dọc 2D, Mac, **một** tiến trình | 24,4 giây chụp (1,4 giây máy cho mỗi giây phim), cả lệnh 32 giây | [ĐO] phiên này |
| Short VSD 36 giây 2D, Mac, 4 tiến trình, có giọng và trộn tiếng | 82 giây | [ĐO] bản hôm qua, `vsd_ex_coloa.render.json` |
| Máy dựng VSD không GPU | 2D khoảng 7 phút, 3D khoảng 30 phút một bài | ghi trong `BRIEF.md` |
| Một Short K1, K2, K3 trên Mac, trọn bài | dưới 2 phút máy | [ƯỚC] từ hai dòng đầu |
| Công viết ba cảnh mẫu | 101, 66, 77 dòng mã (dòng dài); mỗi cảnh 2–4 vòng chụp rồi sửa | [ĐO] phiên này |
| Công một bài khi đã có bộ vẽ kênh | 45–90 phút agent (trần 90 phút của `BRIEF.md`) | [ƯỚC] |

Giờ máy không đáng kể. Chỗ đắt là mỗi bài một lần nghĩ và viết; K1 rẻ nhất vì bảng sinh từ dữ liệu, chỉ đoạn cơ chế là viết tay.

## 5. Phép thử

| # | Kênh | Bài | So với | Đọc lúc | Chỉ số |
|---|---|---|---|---|---|
| S1 | FS | 4 bài K1 (đề 1, 2, 3, 5 mục 3.1), mỗi bài một suất của làn thua, cách nhau ít nhất 2 ngày | trung vị và xem tiếp của chính suất ấy trong 14 ngày trước; trung vị kênh 2.778 | 72 giờ và 7 ngày | xem tiếp; engaged views; AVP chỉ để biết có giữ trên 130% không |
| S2 | BUD | 3 bài K2 + 3 bài K3, rải trong hai tuần | thẻ kệ tượng lớn và thẻ hỏi đáp đăng cùng tuần | 7 ngày | xem tiếp; engaged views; sub/1.000 view |
| S3 | VSD | 4 bài K4 30–45 giây có kết | bài lặp vòng và bài explainer thường cùng tuần | 72 giờ và 7 ngày | engaged views, giây xem trung bình |
| S4 | MIM, CK, CL | theo bảng mục 0 | trung vị Short của kênh | do phiên phụ trách quyết | |

Giới hạn: 3–4 bài mỗi nhánh chỉ cho biết chiều hướng. Với phương sai của FS (771 tới 33.770 trong cùng một nhóm), 4 bài không phân biệt được "khuôn kém" với "đề kém"; vì vậy bốn đề S1 đều lấy từ danh sách đề đã có cầu, và ngưỡng đặt trên xem tiếp (ít dao động hơn view).

## 6. Lý do phản đối và rủi ro

1. **Giải thích không phải thứ hai kênh đang thiếu.** FS thua ở chỗ người xem không thấy mình, BUD thua ở chỗ người xem không dừng lại. Ngoài kia cũng không có Short giải thích cách tính tử vi hay giáo lý nào thắng lớn (mục 1.2). Khả năng cao nhất của S1 và S2 là "ngang bảng tĩnh, ngang thẻ kệ, tốn công hơn".
2. **YouTube nêu đích danh nội dung theo khuôn.** Chính sách kiếm tiền (cập nhật 15/07/2025, mục nay tên "Generic or Repetitive Content"; [trang chính sách](https://support.google.com/youtube/answer/1311392)) loại nội dung "trông như làm bằng template", khiến người xem thấy lặp sau vài video liền nhau, và nội dung AI theo khuôn chung chung; bản làm rõ tháng 7/2026 nhắc cả CGI và template ít khác biệt (qua báo, chưa đọc trang gốc). Cho phép: mở và kết giống nhau nếu phần lớn mỗi video khác nhau, và mỗi tập có ý riêng [WEB, nên mở trang đối chiếu trước khi dẫn lại]. Ba kênh chung một `stage.js`, cùng kiểu phụ đề, cùng cách đặt chữ lớn là đúng vùng rủi ro. BUD đang nhắm bật kiếm tiền nên là kênh phải cẩn thận nhất. Giảm rủi ro: mỗi bài một cơ chế và một vật riêng; không đánh số tập; không ra hai bài cùng đề khác hình; K1 của FS không quá 1–2 bài mỗi tuần.
3. **Làm loãng khung thắng.** FS đang có một khuôn 81 nghìn view/3 ngày. Mỗi suất dành cho thử nghiệm là một suất không dành cho nhân khuôn ấy. Vì thế chỉ lấy suất của làn thua, và dừng sớm.
4. **Trùng khuôn giữa các bài.** Chín ô, vòng 12 chi, bánh răng: tới bài thứ năm người xem đã thấy "lại cái bảng vàng ấy". Luật xoay kiểu của VSD (`ex_styles.json`) chưa có bản cho FS, BUD.
5. **BUD là chỗ dễ lỡ tay.** Hình vẽ bằng mã dễ thành hoạt hình. Hai cảnh mẫu tránh bằng cách không vẽ ai cả; nhưng cảnh dây đàn có chữ "ĐỨT.", "CÂM." màu than hồng, cần chủ kênh xem có quá mạnh so với giọng kênh không.
6. **Sai dữ kiện ở dạng "tự tính".** Bảng do mã sinh (năm sinh ra số dư) trông rất chắc nhưng ranh giới năm âm, cách tính của từng phái đều có thể lệch. Bài đính chính Tý–Mão hôm 26/12 là lời nhắc. Mọi bảng phải lấy từ `fs_calendar`, không tính trong cảnh như file mẫu.
7. **Số đo dễ đánh lừa.** Bài lặp vòng có view đẹp và lượt thật thấp. Nếu chấm theo view, K1 và K2 sẽ luôn "thắng".

Nói thẳng chỗ không nên làm: Short explainer giảng cơ chế cho FS; Short explainer giáo lý cho BUD; sơ đồ hiện trường cho Short CL; và không kênh nào nên chuyển quá một phần năm số Short sang explainer trước khi có số engaged của ít nhất 10 bài (trừ VSD đang làm).

## 7. Ticket con đề xuất

Không trùng #1072 (FS Long), #1073 (BUD bộ vẽ + 3 Short), #1074 (số liệu VSD). Chưa mở ticket nào; Lead quyết.

| Ưu tiên | Ticket | Xong khi |
|---|---|---|
| P1 | **Máy dựng explainer nhận kênh và khuôn Short**: thư mục ra theo `channel`; thêm `loai` cho K2 (bài kệ, không bắt lời đọc) và K3 (50–75 tiếng, 17–25 giây); nhạc theo bộ của kênh (mục 4.2, dòng 1–4) | `build.py check` và `render` chạy được với `channel: fs` và `channel: bud` cho ba cảnh mẫu của bản này, ra mp4 có tiếng ở thư mục của kênh; ba spec mẫu của VSD trong `specs/` vẫn qua `check` như cũ; test xanh |
| P1 | **Đường đăng Short explainer cho FS, BUD**: lệnh ghi hàng plan + `render.json` để `upload_fs.py`, `upload_bud.py` nhận (mục 4.2, dòng 5) | Một mp4 thử đi qua chế độ in kế hoạch (không `--confirm`) của hai lệnh đăng, không bị khâu đối chiếu nội dung báo lệch |
| P1 | **Ghi vào #1073**: 3 Short BUD dùng khuôn K3; thêm 3 bài K2; so với thẻ kệ tượng lớn cùng tuần theo xem tiếp | #1073 có bảng 6 bài, khuôn, suất nhường chỗ, ngưỡng của mục 0 |
| P2 | **FS: 4 Short K1 ở suất làn thua** (S1); bảng lấy từ `fs_calendar` | 4 bài qua soát dữ kiện và soát hình, hẹn vào đúng suất trong bảng thay bài thua; sau 7 ngày có bảng xem tiếp và engaged views cạnh số 14 ngày trước của suất |
| P2 | **VSD: 4 bài K4 có kết 30–45 giây** (S3), ghi `loai` để #1074 tách được | 4 bài đã hẹn; bảng của #1074 có dòng riêng cho nhóm này |
| P2 | **Xoay kiểu cho FS, BUD**: danh sách 6–8 cách nhìn mỗi kênh (chín ô, vòng, bánh răng, thước...; lá sen, dây đàn, đá, mâm...) và một lệnh in tờ 6 bài gần nhất cạnh nhau. Là thẻ nhắc, không phải cổng | Có file kiểu cho hai kênh; tờ 6 bài in được từ plan |
| P3 | **Chuyển mục 2 và 3.4 vào #901** cho phiên CL, MIM, CK | Phiên phụ trách nhận hoặc từ chối, có lý do |
| P3 | **BUD: ảnh tượng trong cảnh** (mục 4.2, dòng 7), chỉ khi K2 thuần thua thẻ tượng ở S2 | Một cảnh K2 có tượng lớn một bên, chụp được bằng `capture.py` |
| P3 | **Sửa `BRIEF.md` của VSD**: thêm một đoạn "view của bài lặp vòng gồm lượt phát lại; so bằng engaged views" và gợi ý đề có danh sách hoặc bản đồ để dò | `BRIEF.md` cập nhật qua PR, cài lên máy dựng |

## 8. Cảnh mẫu

```
docs/research/explainer-short/
  chup.py                 chụp thử khung dọc 1080×1920 (bản dọc của explainer-6-kenh/chup.py)
  fs_kimlau.js/.json      FS · K1 · Kim Lâu 2027, chín ô (17,1 giây, lặp vòng)
  bud_lasen.js/.json      BUD · K2 · Pháp Cú 336, giọt nước lá sen (10,4 giây, lặp vòng, không lời)
  bud_daydan.js/.json     BUD · K3 · dây đàn, kinh Sona (17,2 giây)
  khung/*.jpg             ba tờ sáu khung, tổng khoảng 0,26 MB
```

Chạy từ gốc repo bằng python của môi trường dựng: `python docs/research/explainer-short/chup.py fs_kimlau --at 0,3.4,7.6,10.6,14.2,16.3`. Thêm `--keep <thư mục> --mp4` để lấy khung gốc và mp4 câm.

Đã kiểm: mở từng tờ khung và khung phóng to; dấu tiếng Việt đúng; sổ chữ của máy chụp không báo chữ nào ra ngoài vùng an toàn dọc, vào cột nút, hay nhỏ hơn 24 px (chữ nằm trong bảng vẽ sẵn của cảnh FS không vào sổ, đã soi bằng mắt); cảnh FS dựng được mp4 câm, khung cuối lệch khung 0 ở 0,7% số điểm ảnh (chụp cách điểm cuối 0,02 giây).

Chưa làm và điểm còn yếu: mốc giây là ước lượng 0,24 giây mỗi tiếng, chưa có giọng và tiếng động; chưa xem bản chuyển động bằng mắt; cây đàn và lá bồ đề trong cảnh dây đàn còn đơn sơ, cần một vòng vẽ nữa trước khi dùng thật; bảng năm sinh của cảnh FS do mã tự tính; lời kệ và số hiệu kinh ghi theo trí nhớ; chưa ai ngoài phiên này duyệt.

## 9. Điều chưa chắc

- Các số nhãn [SỔ] (FS 81 nghìn/188%, tương quan 0,57 của BUD, lượt xem thật của VSD ngày 27/12) lấy từ sổ việc của Lead; phiên này không tìm thấy file gốc nên không tự kiểm được.
- "Xem tiếp" (engaged/views) có phải là thứ thuật toán dùng không: chỉ là tương quan trên 73 và 164 bài.
- K1 có giữ được tỉ lệ xem tiếp của bảng tĩnh không khi thêm hạt chuyển động và 16 giây thay vì 10–12: chưa có bài nào.
- 36 năm sinh cỡ chữ 43 px có đủ to trên điện thoại không: mới xem trên màn hình máy tính.
- Người xem BUD có nhận K2 là "thẻ kệ" khi không có tượng không: chưa thử.
- Cách mở 0–3 giây của mọi kênh ngoài ở mục 1.2: không xem video, không kiểm được.
- Câu chữ của chính sách YouTube ở mục 6 đọc qua công cụ tóm tắt; bản làm rõ tháng 7/2026 chỉ đọc qua báo.
- Lợi ích của lặp vòng đối với lượt xem thật: không có bằng chứng theo hướng nào.

## Nguồn trong repo

`pipelines/vsd/ex.py`, `pipelines/vsd/lead/BRIEF.md`, `hyperframes_short/explainer/{build,capture}.py`, `lib/stage.js`; `studio.py`, `hf_music.py`; `tools/long/scene_clip.py`; `tools/publish/upload_fs.py`, `upload_bud.py`; `docs/research/2026-12-26-explainer-6-kenh.md`, `2026-12-21-thang-thua-3kenh.md`, `viral-2026-12/` (tổng hợp, `mim-short`, `ck-short`), `cl-short-gap-2026-12/bao-cao.md`; `docs/intel/agent/*.md` (26/12); issue #901, #1072, #1073, #1074. Ngoài git (chỉ đọc): `output/cl_staging/ops/nghien_cuu_short_2312/{thang_thua,bao_cao}.md` (đo 23/12), `output/cl_staging/ops/short_opening/2026-12-14.md`.

## Lead duyệt (27/12/2026)

- Duyệt hướng: khung 0 phải đủ nghĩa, explainer chỉ thêm chuyển động trả lời "vì sao". FS và BUD thử nhỏ ở suất đang thua; CL, MIM, CK là đề xuất.
- Đã đối chiếu SuttaCentral: Pháp Cú 336 có ví giọt nước rơi khỏi lá sen; Tăng Chi Bộ 6.55 có ví dây đàn căng, chùng, vừa. Bản dịch tiếng Việt dùng trên hình vẫn phải ghi đúng nguồn trước khi đăng.
- Sửa trước khi dùng cảnh mẫu: phụ đề hai dòng của `fs_kimlau` đè lên hàng ô cuối; cây đàn của `bud_daydan` vẽ lại; bảng năm sinh lấy từ `fs_calendar`.
- Đề VSD "Vì sao nước mình cong hình chữ S?" để lại: chạm chuyện mở đất, dễ kéo sang tranh cãi lãnh thổ. Chọn đề khác cho phép thử K4.
- Đã làm (#1077): bản chạy được của ba cảnh mẫu nằm ở `hyperframes_short/explainer/scenes/{kimlau,lasen,daydan}.js` và `specs/{fs_ex_kimlau,bud_ex_lasen,bud_ex_daydan}.json`, ba chỗ trên đã sửa. Hàng plan: `python -m tools.short.explainer_row <id> --day --slot`. File trong `explainer-short/` giữ làm bản nghiên cứu.

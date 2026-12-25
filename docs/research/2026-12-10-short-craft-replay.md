# Viết lời Short để người ta xem hết và xem lại (FS, BUD, VSD)

Ngày 10/12/2026. Chỉ nghiên cứu: chỉ đọc YouTube, không đăng, không sửa lịch, không commit.

Tài liệu này nói về **tay nghề kể chuyện**, không phải bộ luật. Mỗi kỹ thuật kèm ví dụ viết lại cho kênh mình và bằng chứng đứng sau nó. Nhãn bằng chứng:

- **[ĐO]**: đo trên số liệu kênh mình trong phiên này. Vẫn là tương quan, chưa phải nhân quả.
- **[ĐT]**: quan sát đối thủ, suy từ tiêu đề, mô tả và số view (không xem video).
- **[NG]**: nguồn ngoài, có URL.
- **[GT]**: giả thuyết, chưa đo.

## 0. Nguồn và giới hạn

- **Kênh mình.** YouTube Analytics (có scope, lấy được cả `engagedViews`) và videos.list cho FS và BUD, cửa sổ 11/10–09/12/2026, chỉ tính Short (≤180 s) đăng trong cửa sổ, có ≥150 view: BUD 193 bài, FS 192 bài. Lời đọc lấy từ trường `script` trong `output/cl_staging/{bud,fs}/plan_*.json`, khớp qua `uploaded.json`. Script và dữ liệu thô nằm ở scratchpad: `own.py`, `own.json`. Không ghi gì vào repo ngoài file này.
- **VSD.** Credential của kênh không có trên máy Mac này. Theo memory, `rock.json` đã hỏng. Vì vậy không có số liệu riêng của VSD, và mọi điều nói về VSD dưới đây dựa trên đối thủ cộng với giả thuyết.
- **Đối thủ.** Chạy 8 lệnh search.list (`videoDuration=short`, `order=viewCount`, `regionCode=VN`, `relevanceLanguage=vi`, đăng từ 11/09/2026) với các từ khoá: "lịch sử việt nam", "sự thật lịch sử", "quang trung", "truyện kiều", "địa lý việt nam", "bí ẩn lịch sử", "nhà nguyễn", "văn học việt nam". Sau đó gọi videos.list. Tốn **804 đơn vị quota**. Được 195 video. Trong đó khoảng 30 bài đúng ngách được dùng ở §1. Không truy cập được phụ đề, vì captions.download chỉ dành cho chủ kênh. Câu mở đầu được suy từ tiêu đề và mô tả (nhiều kênh chép lời mở vào mô tả).
- **Cách đọc "xem lại".** Từ 31/03/2025, YouTube đếm view Short mỗi lần video bắt đầu phát hoặc phát lại. Số đếm cũ được giữ dưới tên "engaged views": lượt người xem ở lại quá vài giây đầu, không tính vòng lặp. Trang trợ giúp ghi "Average percentage viewed" được tính từ engaged views, nhưng API Analytics vẫn trả AVP >100% cho Short lặp. Tài liệu này coi AVP >100% là dấu hiệu có người xem lại, không coi đó là số đo chính xác. [NG] https://support.google.com/youtube/answer/12220281 ; https://techcrunch.com/2025/03/26/youtube-is-changing-how-youtube-shorts-views-are-counted
- **Phát hiện phải nói trước.** Xem lại **không phải** đòn bẩy view mạnh nhất ở BUD. Ở BUD, tương quan hạng giữa AVP và view chỉ 0,27, còn giữa tỉ lệ ở lại (engagedViews/views) và view là **0,61**. Ở FS, AVP và view đi cùng nhau rõ hơn (0,47; dải 17–23 s là 0,66). [ĐO] Nghĩa là: với BUD, giữ được người ở mấy giây đầu quan trọng hơn ép vòng lặp. Với FS dạng bảng, việc dừng hình và xem lại chính là hành vi tạo giá trị.

## 1. Số liệu đã xem

### 1.1 BUD: top và đáy theo AVP (17–36 s, cùng lane `tuong` là chính)

| Nhóm | Ví dụ (AVP) | Câu đầu | Câu cuối | Cấu trúc |
|---|---|---|---|---|
| Top | Đêm bố-tát, Đức Phật im vì sao? (348%) | Nhắc lại câu hỏi | "Chỗ bạn ngồi, điều gì cần được mở ra?" (vang lại hình ảnh cài chốt cổng) | 5 câu: cảnh, im lặng, một lời nói, hành động, câu hỏi soi |
| Top | Người cầm gươm đuổi theo, Đức Phật làm gì? (195%) | Nhắc lại câu hỏi | "Điều gì trong bạn hôm nay vẫn chưa chịu dừng?" (vang lời "Ta đã dừng") | 5 câu, xoay quanh 1 câu thoại |
| Top | Đêm đông giá rét, Đức Phật làm gì? (240%) | Nhắc lại câu hỏi | "Đêm nay, điều gì đang khiến bạn không yên giấc?" | 6 câu, 1 câu thoại "Ta ngủ rất yên" |
| Top | Bánh xe Pháp có tám nan, vì sao? (240%) | "Biểu tượng bánh xe Pháp thường có tám nan hoa." | "Thiếu một nan, bánh xe không lăn đều." (khép lại bằng chính hình ảnh) | 5 câu, không câu hỏi cuối |
| Top | Tam thế Phật là gì? (283%) | "Nhiều chùa Việt thờ một hàng ba pho tượng giống nhau…" (mở bằng thứ người xem đã thấy) | "…điều ta làm hôm nay nối cả ba." | 5 câu |
| Đáy | Thế tay Chuyển Pháp Luân… (52%) | Nhắc câu hỏi | "Bạn đã chọn con đường chân chánh nào cho mình?" (câu hỏi chung chung) | Câu 3 là trích dẫn "Kinh Tương Ưng năm mươi sáu chấm mười một" |
| Đáy | Thập Bát La Hán là gì? (49%) | Nhắc câu hỏi | "Ở ngôi chùa bạn từng thấy tượng La Hán nào?" | 7 câu định nghĩa, 2 câu rào ("có thể khác nhau", "theo cách giải thích phổ biến") |
| Đáy | Kinh kể bốn chỗ quán… (49%) | Nhắc câu hỏi | Câu hỏi chung | Liệt kê "Một, Hai, Ba, Bốn" |
| Đáy | Nai chúa kê đầu lên thớt thay nai mẹ (43%) | **Tiêu đề và câu 1 nói luôn đáp án** | "Bạn từng gánh thay cho ai chưa?" | 9 câu, kể trọn truyện, đuôi "Theo truyện kể…" |
| Đáy | Con thỏ trên mặt trăng là ai? (38%) | Nói luôn đáp án ("Con thỏ tự nhảy vào lửa") | "Tối nay, bạn thử nhìn trăng xem?" | 9 câu, 36 s |
| Đáy | Meghiya xin đi thiền ba lần… (45%) | Nhắc câu hỏi | Câu hỏi chung | 7 câu, truyện bị cắt trước khi trả lời câu "Đức Phật làm gì?" |

Đo trên toàn bộ 193 bài BUD [ĐO]:

| Đặc điểm lời | n | AVP trung vị |
|---|---|---|
| ≤5 câu / 6 câu / ≥7 câu | 75 / 98 / 20 | 88 / 82 / **63** |
| Có liệt kê "Một, Hai, Ba…" / không | 11 / 182 | **63** / 82 |
| Có trích số hiệu kinh trong lời / không | 51 / 142 | **72** / 87 |
| Có câu thoại (nói/đáp/bảo/hỏi:) / không | 51 / 142 | 90 / 81 |
| Câu cuối là câu hỏi / không | 137 / 56 | **80 / 93** |

Câu cuối là câu hỏi **không** tự động tốt. Bài top kết bằng câu hỏi thì câu hỏi ấy luôn vang lại hình ảnh hay câu thoại trong truyện. Bài đáy kết bằng câu hỏi chung, đặt vào bài nào cũng được.

### 1.2 FS: cùng độ dài 10–17 s, bảng tra (`yeartable`)

Bài top: "Năm 2027, những năm sinh này gặp sao La Hầu, Kế Đô hoặc Thái Bạch. Bảng có đủ nam và nữ. Dừng hình tìm năm sinh của bạn." Lời **không đọc đáp án**, đáp án nằm trên bảng.

Bài đáy cùng dải: "Năm 2027, ba tuổi Hợi, Mão, Mùi thuộc thế Tam Hợp…", "Ngày mười bảy và hai mươi chín…", "Tuổi Sửu rơi vào thế trực xung…". Lời **đọc luôn đáp án**, hoặc rào "Theo truyền thống…".

| FS ≤17 s (n=119) | n | AVP | View trung vị |
|---|---|---|---|
| Lời nêu đích danh chi/ngày | 71 | 148 | 10.386 |
| Lời chỉ vào bảng, để người xem tự tìm | 48 | **170** | **24.948** |
| Có "Theo truyền thống" | 6 | 129 | 8.948 |

[ĐO] Theo độ dài: AVP FS lần lượt ≤12 s 175, 13–16 s 148, 17–22 s 121, 23–29 s 96. Tỉ lệ ở lại lại tăng nhẹ khi bài dài hơn (0,37 lên 0,47), vì bài dài kén người hơn ngay từ đầu. Bảng nằm yên trên màn hình làm AVP phồng lên một phần cơ học (người dừng hình).

### 1.3 Đối thủ: lịch sử, địa lý, văn học Việt (khoảng 30 bài đúng ngách) [ĐT]

| View | Dài | Kênh | Tiêu đề / lời mở (từ mô tả) | Kỹ thuật |
|---|---|---|---|---|
| 1,96 tr | 67 s | Hóng Lịch Sử | "Vì sao Việt Nam có hình chữ S?" Mô tả mở: "dài hơn một nghìn rưỡi cây số mà có chỗ hẹp chỉ chừng 50 cây số?" | Câu hỏi về thứ ai cũng thấy, kèm nghịch lý số |
| 1,61 tr | 65 s | Tôi Yêu Việt Nam | "Huỳnh Văn Trí – Từ tướng cướp khét tiếng đến sĩ quan" | Đảo vai trong một dòng |
| 0,91 tr | 60 s | Đạt Hiểu Biết | "Kẻ cướp được yêu quý nhất…"; mở: "Giữa căn cứ địch, một chiếc UH-1 bất ngờ biến mất…" | Nghịch lý, mở giữa cảnh |
| 1,12 tr | 156 s | Tọa Độ Xưa | "Cả thế giới bảo không thể, sao Việt Nam làm xong…" | Thách thức rồi lật |
| 0,87 tr | 78 s | Vary Khám Phá | "Nơi hẹp nhất Việt Nam: đi bộ 1 ngày là xuyên quốc gia?" | Con số đo bằng cơ thể người xem |
| 0,50 tr | 76 s | Atlas Tí Hon | "Việt Nam to hơn bạn nghĩ"; mở: "Trên bản đồ, nước Đức trông to gấp 2,5 lần…" | Phá một niềm tin sẵn có |
| 0,45 tr | 83 s | Vary Khám Phá | "Vì sao gió mùa Đông Bắc gần như dừng lại ở đèo Hải Vân?"; "Xem tới cuối để biết…" | Vì sao + hứa trả ở cuối |
| 0,30 tr | 63 s | Atlas Tí Hon | "Bão vào Việt Nam mỗi năm, sao né Nam Bộ?" | Nghịch lý quen tai |
| 0,62 tr | 21 s | Haster Kể Chuyện | "Giai thoại tình yêu sét đánh của vị vua nhà Nguyễn" | Một giai thoại, ngắn |
| 0,58 tr | 36 s | AM Lịch Sử Việt | "Lào Cai 1979 – vượt sông Hồng, vì sao vẫn chưa thắng?" | Vì sao kèm cảnh mở có ngày tháng |
| 0,59 tr | 89 s | Những Điều Bí Ẩn | "Bí ẩn năm 1794: vì sao phải dùng xích sắt khoá quan tài" | Một vật lạ, một câu hỏi |
| 0,17 tr | 103 s | Dấu Người | "Câu đối nổi tiếng nhất lịch sử Việt Nam" (Ngô Thì Nhậm) | Một câu thoại đắt |
| 0,11 tr | 79 s | Bạn hiểu biết | "Chiến dịch thần tốc 1788: vì sao Quang Trung hành quân 650 km…" | Vì sao + con số |
| 0,13 tr | 144 s | Sử Ký Hoạt Hình | "Gia Long quật mộ Quang Trung… mộ giả?!" | Lật một điều ai cũng tin |
| 11 n | 80 s | Hyper Secrets | "Tiên Điền 1800 – cuốn sách sống nhờ người không biết chữ" | Nghịch lý hay nhưng tiêu đề khó hiểu |
| 1,9 n | 9 s | Việt Sử Hào Khí | "Nguyễn Du (1766–1820): Đại thi hào, tác giả Truyện Kiều" | **Thẻ tiểu sử: thua** |
| 4,4 n | 10 s | Sống Vui Nghĩ Tốt | "Kiều – Giác Duyên cứu Kiều" | Tóm tắt cảnh: thua |

Rút ra [ĐT]:

1. Bài lịch sử, địa lý Việt thắng **đều là một câu hỏi "vì sao", một nghịch lý, hoặc một cú đảo vai**. Bài thua là thẻ tiểu sử hay tóm tắt.
2. Đa số bài thắng ở ngách này **dài 60–90 s**. Bài ≤30 s nhiều view nhất trong kết quả tìm kiếm là trò hình ảnh không lời (vẽ Bác Hồ bằng Rubik), không phải lời kể. Vì vậy chuyện "Short ≤16–20 s thắng" đã được đo cho FS/BUD nhưng **chưa được chứng minh cho VSD** [GT]. Ngoại lệ đáng chú ý là giai thoại 21 s của Haster Kể Chuyện (617 n).
3. Mảng văn học ("truyện kiều") gần như không có Short thắng. Muốn thắng phải đi qua lịch sử hoặc giai thoại quanh tác phẩm, không đi qua tóm tắt tác phẩm.

## 2. Bảy kỹ thuật

### Kỹ thuật 1. Mở giữa một khoảnh khắc, không mở bằng định nghĩa

Câu đầu đặt người xem vào một lúc, một nơi, một hành động. "Đó là cách gọi…", "Kinh Tương Ưng số…" là lời của người giảng bài. "Canh một và canh hai, Ngài im lặng" là lời của người kể chuyện.

- **Bằng chứng.** [ĐO] Các bài BUD top mở bằng cảnh ("Đêm bố-tát…", "Đêm đông giá rét…") hoặc bằng thứ người xem đã từng thấy ("Nhiều chùa Việt thờ một hàng ba pho tượng…"). Bài đáy mở bằng định nghĩa hoặc trích số hiệu kinh (AVP 72 khi có trích dẫn, so với 87). [ĐT] "Giữa căn cứ địch, một chiếc UH-1 bất ngờ biến mất…" (0,91 tr). [NG] YouTube: trên Shorts, người ta "lướt mà không biết sắp tới là gì", nên chỉ số "đã xem hay lướt qua" quyết định bài có được đẩy hay không. https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/
- **BUD.** Cũ: "Kinh Tương Ưng 56.31 kể về lá simsapā." Mới: "Trong rừng simsapā, Đức Phật cúi xuống, nhặt một nắm lá."
- **FS.** Cũ: "Năm 2027, hạn Kim Lâu chia làm bốn dạng." Mới, mở bằng lúc người xem cần đến nó: "Định cưới năm 2027? Trước khi xem ngày, xem năm sinh mình ở đây đã."
- **VSD.** Cũ: "Nguyễn Du (1766–1820) là đại thi hào…" Mới: "Khoảng năm 1800, ở làng Tiên Điền, một người ít nói ngồi chép từng câu lục bát bằng chữ Nôm."

### Kỹ thuật 2. Một câu hỏi, trả lời muộn

Mỗi Short chỉ mang **một** câu hỏi (đúng như nghiên cứu 14/11: "một bí ẩn" thắng danh sách). Câu hỏi đặt ở giây đầu, đáp án rơi ở khoảng 70–85% thời lượng, sau đó chỉ còn một câu để lắng. Đừng để tiêu đề hay câu 1 trả lời luôn.

- **Bằng chứng.** [ĐO] "Nai chúa kê đầu lên thớt thay nai mẹ" và "Con thỏ tự nhảy vào lửa" nói đáp án ngay câu đầu: AVP 43% và 38%. "Đêm bố-tát… Đức Phật im vì sao?" giữ câu trả lời tới câu 3–4: AVP 348%. [ĐT] "Vì sao Việt Nam có hình chữ S?" 1,96 tr; "Vì sao gió mùa… dừng ở Hải Vân?" kèm lời hứa "xem tới cuối". [NG] Thuyết khoảng trống thông tin (Loewenstein 1994): tò mò sinh ra khi người ta thấy một lỗ hổng giữa điều mình biết và điều muốn biết, và mạnh nhất khi người xem tin là sắp lấp được. https://www.pbs.org/wgbh/nova/article/how-to-stimulate-curiosity/ ; https://pmc.ncbi.nlm.nih.gov/articles/PMC10243256
- **BUD.** "Ngài hỏi: lá trong tay Ta nhiều, hay lá trong rừng nhiều?" Giữ đáp án tới gần cuối: "Điều Ta biết như lá trong rừng. Điều Ta dạy chỉ là nắm lá này, vì nó dẫn tới chấm dứt khổ."
- **FS.** "Mùng Một Tết 2027 rơi vào thứ mấy?" Nhịp đầu cho người xem đoán, bảng lịch hiện ra sau. Lời chốt: "Thứ Bảy, sáu tháng Hai."
- **VSD.** "Câu thơ ai cũng thuộc, nhưng Nguyễn Du chưa từng đặt tên nó là Truyện Kiều." Đáp ở cuối: "Tên ông đặt là Đoạn trường tân thanh."

### Kỹ thuật 3. Nghịch lý gói trong một dòng

Hai vế đáng lẽ không đi chung, đặt cạnh nhau: tướng cướp thành sĩ quan, ngủ giữa tuyết mà yên, lên ngôi mà không mở tiệc. Người xem ở lại để thấy hai vế ấy nối với nhau thế nào.

- **Bằng chứng.** [ĐT] "Từ tướng cướp khét tiếng đến sĩ quan" (1,61 tr), "Kẻ cướp được yêu quý nhất" (0,91 tr), "Việt Nam to hơn bạn nghĩ" (0,50 tr), "Bão… sao né Nam Bộ?" (0,30 tr). [ĐO] "Đêm đông giá rét" (Ngài ngủ trên lá giữa gió bấc, "Ta ngủ rất yên"): AVP 240%, 1.317 view. "Mất mười bốn con bò, vì sao ông vẫn thấy nhẹ nhõm?" có nghịch lý ở tiêu đề nhưng lời lại kể lan man và ghi chú "đoạn kinh không nói đàn bò được tìm lại", nên AVP chỉ 41%. Nghịch lý chỉ có tác dụng khi lời giữ được nó tới lúc gỡ.
- **BUD.** "Đức Phật dạy một chiếc bè, rồi dặn: qua sông rồi thì đừng vác nó theo." (MN 22)
- **FS.** "Năm Đinh Mùi 2027 là năm của tuổi Mùi, nhưng chính tuổi Mùi lại phải dè chừng." (năm tuổi, phạm Thái Tuế; đối chiếu bảng Thái Tuế của kênh trước khi dùng.)
- **VSD.** "Đi bộ một ngày là xuyên ngang đất nước, mà vẫn là một tỉnh có hang động lớn nhất thế giới." (Quảng Bình cũ, nay thuộc Quảng Trị. Kiểm lại cách gọi địa danh hành chính trước khi đăng.)

### Kỹ thuật 4. Lời giữ chìa khoá, màn hình giữ đáp án (FS, VSD bản đồ)

Với Short tra cứu, giọng đọc chỉ trao cho người xem chiếc chìa ("tìm năm sinh của bạn"). Đáp án nằm trên bảng hoặc bản đồ. Người xem dừng hình, tìm dòng của mình, lướt lại để soát. Đó là xem lại có lý do. Đọc luôn đáp án bằng lời thì người xem nghe xong là đi.

- **Bằng chứng.** [ĐO] FS ≤17 s: lời không nêu chi/ngày cụ thể có AVP 170 và view trung vị 24.948. Lời nêu đích danh có AVP 148 và 10.386 view (n = 48 và 71). Các bài FS AVP cao nhất (Kim Lâu 289%, ngày cưới tháng 2 288%) đều có đúng 2 câu và chỉ vào bảng. [GT] Với VSD, bản đồ đóng vai bảng: "Tìm tỉnh bạn trên bản đồ: đất ấy vào Đại Việt năm nào?" (Hóng Lịch Sử dùng đúng câu này ở mô tả: "Bạn ở tỉnh nào? Đất ấy vào bản đồ năm nào?")
- **FS.** Cũ: "Năm 2027, ba tuổi Hợi, Mão, Mùi thuộc thế Tam Hợp Mộc cục." Mới: "Năm 2027, ba con giáp này đứng chung một thế Tam Hợp. Dừng hình xem tuổi bạn có ở đây không."
- **VSD.** "Bảy trăm năm mở đất, gói trong một tấm bản đồ. Dừng hình, tìm quê bạn: năm nào nó thành đất Việt?"
- **BUD.** Ít hợp với BUD (bảng chữ không hình của BUD có stay 4–8%). Chỉ dùng khi có một hình để nhìn, như tượng hay bích hoạ: "Nhìn tay trái pho tượng này. Ngón nào chạm đất?"

### Kỹ thuật 5. Một câu thoại làm bản lề

Cả bài xoay quanh **một** câu nói ngắn, đủ sức đứng một mình: "Ta đã dừng, giờ ông hãy dừng." "Ta ngủ rất yên." Câu ấy là cú lật. Mọi câu trước dẫn tới nó, câu sau chỉ để nó vang.

- **Bằng chứng.** [ĐO] BUD có câu thoại AVP 90, không có câu thoại 81 (khác biệt nhỏ). Nhưng 6/6 bài truyện trong top 12 có đúng một câu thoại làm bản lề. Bài đáy kể bằng giọng thuật nhiều câu thoại vụn (Meghiya) hoặc không có câu nào. [ĐT] "Câu đối nổi tiếng nhất lịch sử Việt Nam" (0,17 tr): cả bài là một vế đối và vế đáp.
- **BUD.** Chú sa-di ôm bát và y của thầy Xá-lợi-phất về báo tin. Đức Phật chỉ hỏi: "Thầy có mang theo giới, định, tuệ không?"
- **FS.** Câu bản lề là lời thầy, không phải lời rào: "Hạn không đáng sợ bằng việc lớn làm vội." Theo luật kênh, chữ "tham khảo" chỉ được nói một lần, ở cuối.
- **VSD.** "Ai công hầu, ai khanh tướng, trong trần ai, ai dễ biết ai." Rồi im một nhịp, để vế đáp của Ngô Thì Nhậm tới. (Giai thoại: nói nhẹ là "tương truyền".)

### Kỹ thuật 6. Kết vòng: câu cuối soi lại câu đầu

Câu cuối không thêm ý mới. Nó cầm lại hình ảnh hay chữ của câu đầu, nên khi Short tự lặp, câu đầu nghe như lời đáp. Câu hỏi soi cho người xem chỉ tốt khi nó đứng trên đúng hình ảnh của truyện ("điều gì trong bạn vẫn chưa chịu dừng"). Câu hỏi chung chung ("bạn chọn con đường nào") làm bài yếu đi.

- **Bằng chứng.** [ĐO] Câu cuối là câu hỏi: AVP 80. Câu cuối khép bằng hình ảnh: AVP 93. Hai bài top không có câu hỏi (Bánh xe tám nan, Tam thế Phật) đều khép bằng chính vật đã mở bài. [NG] Các hướng dẫn về vòng lặp khuyên viết câu kết trước rồi viết ngược, để lời cuối chảy vào lời đầu. YouTube có khoảng trễ chừng 1 giây trước khi lặp. Đây là nguồn của nhà cung cấp công cụ, nên coi là [GT]. https://vidiq.com/blog/post/double-youtube-watch-time-looping-shorts ; https://www.capcut.com/create/looping-narrative-hooks-watch-time . CapCut tự ghi rằng nền tảng chưa từng nói số vòng lặp tự thân làm tăng đề xuất: https://www.capcut.com/create/short-form-video-loop-count
- **BUD.** Mở: "Đức Phật nhặt một nắm lá." Kết: "Nắm lá ấy, giờ đang trong tay bạn." Khi lặp, nó nối vào "Đức Phật nhặt một nắm lá".
- **FS.** Mở: "Định cưới năm 2027?" Kết: "…rồi hãy chọn ngày cưới." Câu kết dẫn về câu mở.
- **VSD.** Xem bản Quang Trung B ở §5: mở "Mùng năm…", kết "sớm hơn lời hẹn hai ngày".

### Kỹ thuật 7. Ít nhịp, mỗi nhịp một hình, nguồn để nhẹ

Bốn đến năm câu, mỗi câu gắn với một hình. Cái gì không đẩy câu hỏi tới đáp án thì bỏ: số hiệu kinh, chuỗi "Một, Hai, Ba", rào đón "theo cách giải thích phổ biến". Nguồn vẫn cần cho sự thật, nhưng nằm trong mô tả hoặc gói gọn trong hai chữ "sách chép", "kinh kể".

- **Bằng chứng.** [ĐO] BUD ≥7 câu: AVP 63, ≤5 câu: 88. Có liệt kê: 63. Có trích số hiệu kinh: 72. FS dải 13–16 s view gấp đôi dải 23–29 s (13.878 so với 5.824), khớp nghiên cứu 28/11. [ĐT] Ở mảng sử Việt, đối thủ dài 60–90 s vẫn thắng. Vì vậy với VSD, độ dài là **câu hỏi mở**. Điều mang theo được là sự tiết kiệm: mỗi câu phải có việc của nó. Đây là [GT] cho VSD.
- **BUD.** Cũ (Thập Bát La Hán, 7 câu): định nghĩa, giáo lý, rào, tượng, rào, câu hỏi. Mới, 4 câu: "Mười tám pho tượng, không pho nào giống pho nào. Có vị cười, có vị gãi tai, có vị ôm hổ. La Hán là người đã hết phiền não, mà vẫn mang nguyên nét người. Ở chùa bạn, vị nào giống bạn nhất?" (Mô tả tượng là truyền thống Đông Á, không phải kinh Pāli. Nếu cần, ghi ở mô tả.)
- **FS.** Cũ: "Năm 2027, bảy năm sinh này gặp cả Tam Tai lẫn Kim Lâu. Theo truyền thống, việc lớn như làm nhà, cưới hỏi nên cân nhắc kỹ. Dừng hình…" Mới: "Năm 2027, bảy năm sinh gánh cả Tam Tai lẫn Kim Lâu. Dừng hình: năm của bạn có ở đây không?"
- **VSD.** "Sử chép" đặt một lần ở chỗ sự kiện cần nguồn, không đặt ở đầu bài.

## 3. Nên tránh

- **Trả lời ngay ở tiêu đề hoặc câu 1.** Người xem đã có điều mình cần thì lướt đi.
- **Mở bằng định nghĩa, số hiệu kinh, năm sinh năm mất.** Đó là thẻ tiểu sử. Ở VSD, thẻ "Nguyễn Du (1766–1820)" có 1,9 nghìn view.
- **Liệt kê nhiều mục** trong 20–30 s, và mỗi bài mang nhiều hơn một câu hỏi.
- **Rào đón rải khắp bài** ("theo cách hiểu phổ biến", "có thể khác nhau", "theo truyền thống"). Một chữ nguồn nhẹ, đặt đúng chỗ là đủ. Phần chi tiết để ở mô tả.
- **Câu hỏi kết chung chung**, gắn vào bài nào cũng được.
- **Kể trọn một truyện dài** (Jataka 9 câu, 31–36 s) rồi thêm đuôi "theo truyện kể…".
- **Cắt truyện trước khi trả lời đúng câu hỏi tiêu đề** (Meghiya: tiêu đề hỏi "Đức Phật làm gì?" mà truyện chưa tới).
- **Ép vòng lặp bằng mẹo** ("đáp án ở giây đầu đấy"). Chưa có bằng chứng YouTube thưởng số vòng lặp. Với BUD, giữ người ở giây đầu mới là đòn bẩy (§0).

## 4. Brief sáng tạo cho thợ viết (agy), Short

> Bạn viết cho tai, trong mười mấy giây, cho một người đang lướt và chưa hề định dừng lại. Hãy chọn một khoảnh khắc thay cho một chủ đề: một đêm, một cổng thành, một câu nói. Đặt người xem vào giữa khoảnh khắc ấy ngay câu đầu. Gieo đúng một câu hỏi họ muốn biết lời đáp, rồi giữ lời đáp đến gần cuối. Để một câu nói hoặc một nghịch lý làm bản lề. Mọi câu khác chỉ dẫn tới đó, câu nào không dẫn tới thì bỏ. Khi có bảng hay bản đồ, đừng đọc hộ đáp án: hãy trao cho người xem chiếc chìa để họ tự tìm. Câu cuối hãy cầm lại hình ảnh của câu đầu, để lúc video lặp lại, câu mở nghe như một lời đáp. Giữ giọng của kênh: FS là thầy nói chắc, BUD là người hiền kể chậm, VSD là người kể sử có duyên. Nguồn chỉ cần một chữ nhẹ như "sách chép", "kinh kể". Phần còn lại để ở mô tả.

(khoảng 145 từ)

## 5. Mẫu: Quang Trung lên ngôi rồi ra Bắc (VSD, khoảng 16–20 s)

Sự thật dùng:

- Nguyễn Huệ lên ngôi ở núi Bân (Phú Xuân) ngày 22/12/1788, tức 25 tháng Một năm Mậu Thân, rồi kéo quân ra Bắc ngay.
- Quân Tây Sơn vào Thăng Long trưa mùng 5 Tết Kỷ Dậu (30/01/1789). Từ ngày lên ngôi tới đó là 39 ngày.
- Chuyện "cho quân ăn Tết trước" và "hẹn mùng 7 vào Thăng Long" là lời trong tiểu thuyết lịch sử *Hoàng Lê nhất thống chí*, nên nói nhẹ là "sách chép".
- Ngày tháng cụ thể đặt trên màn hình, lời giữ nhịp. Tốc độ tính theo giọng VSD (Thục Đoan, 175 tiếng/phút, khoảng 2,9 tiếng/giây).

**Bản A: nghịch lý + kết vòng** (khoảng 44 tiếng, 16–17 s)

> Lên ngôi ở núi Bân, Quang Trung không mở tiệc.
> Nhà vua kéo quân ra Bắc ngay.
> Sách chép, quân được ăn Tết sớm, hẹn mùng bảy vào Thăng Long.
> Mùng năm, quân đã vào thành.
> Bữa tiệc lên ngôi ấy, nhà vua để dành cho Thăng Long.

Hình: chữ "22/12/1788" trên nền núi Bân. Bản đồ Phú Xuân – Tam Điệp – Thăng Long, mũi tên chạy. Chữ "mùng 7" bị gạch, thay bằng "mùng 5". Câu cuối nối về câu đầu ("không mở tiệc", rồi "bữa tiệc… để dành"). Khi lặp, nó thành vòng.

**Bản B: mở từ kết cục, lùi lại** (khoảng 46 tiếng, 17–18 s)

> Mùng năm Tết Kỷ Dậu, quân Tây Sơn đã đứng trong Thăng Long.
> Chưa đầy bốn mươi ngày trước, Nguyễn Huệ mới lên ngôi ở núi Bân.
> Sách chép, ông cho quân ăn Tết sớm, hẹn mùng bảy vào thành.
> Ông đến sớm hơn lời hẹn hai ngày.

Hình: mở bằng cổng thành và cờ, chữ "30/01/1789". Tua ngược về núi Bân, chữ "22/12/1788". Lịch Tết với ô mùng 7 khoanh đỏ, rồi chữ chuyển sang mùng 5. Câu cuối trả lời câu hỏi ngầm ("đến kịp không?") và móc vào chữ "Mùng năm" ở câu đầu khi video lặp.

Gợi ý tiêu đề, dạng câu hỏi trả lời muộn: A: "Lên ngôi xong, Quang Trung đi đâu thay vì mở tiệc?" B: "Hẹn mùng 7 vào Thăng Long, Quang Trung đến ngày nào?"

## 6. Còn chưa biết

- Số liệu riêng của VSD (credential không có trên Mac). Cần đo lại khi VSD có đủ 20–30 Short: có phải 16–20 s cũng thắng ở mảng sử, hay mảng này cần 45–75 s như đối thủ?
- Đường giữ chân theo giây của từng bài (`audienceWatchRatio`) chưa kéo trong phiên này. Nên kéo cho 10 bài top và 10 bài đáy BUD để xác nhận "đáp án rơi muộn" đúng là chỗ người ở lại.
- Mọi so sánh ở §1 là tương quan, lẫn với lane, style hình và tuổi bài. Muốn biết nhân quả cần ô thử A/B: cùng đề, hai lời (ví dụ hai bản Quang Trung ở trên).

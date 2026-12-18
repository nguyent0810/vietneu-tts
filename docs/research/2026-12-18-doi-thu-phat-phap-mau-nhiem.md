# Đối thủ BUD: kênh "Phật Pháp Màu Nhiệm" (bóc tách Long + Short)

Ngày đo: 18/12/2026, khoảng 12:00 giờ VN. Chỉ dùng metadata, phụ đề tự động và thumbnail (`yt-dlp --skip-download`),
không tải video (luật PO 12/12). Không đụng YouTube kênh mình. Tờ thumbnail (không commit):
`output/cl_staging/research_packaging/phatphapmaunhiem/`.

## 0. Nguồn và giới hạn

- Kênh đúng: **Phật Pháp Màu Nhiệm**, `UCWLF_LULRrseHg25W3kHWaw`, handle `@vaphatphapmaunhiem`. Tìm ra bằng tìm video
  có cụm chính xác, lọc theo tháng này: 16/40 kết quả là của kênh này, gồm 168k, 141k, 66k view. Có ít nhất 12 kênh
  trùng tên hoặc gần trùng tên. Đã loại các kênh sau vì không có video đang lên: `UCO_V2HLzsyOh1akQBc47N3w` (13,5k sub,
  không đăng từ 08/11), "Phật Pháp Nhiệm Màu TV" `UClcs-idu9GgML6q-1zt4oAQ` (55,7k sub, không đăng từ 05/10) và
  "Phật Pháp Nhiệm Màu" `UCjy0D6SCTaKq6SOHZZjofkg` (1,02 triệu sub, kênh cũ, mỗi video mới chỉ khoảng 1k view).
- Sub: **8.260** (`channel_follower_count`). Ngày lập kênh: yt-dlp không trả về, nên **chưa rõ**. Video sớm nhất còn
  công khai là ngày **18/11/2026**, tức kênh mới hoạt động khoảng 30 ngày.
- Tổng: 42 Long và 39 Short. Lấy được metadata đầy đủ cho 70/81 video. Phụ đề bị **HTTP 429 ở 11 video** (2 Long
  tụng chú dưới 250 view, 9 Short). Theo `docs/ops/hot_analyze.md` gặp 429 thì dừng, nên không thử lại. Mọi số bên
  dưới tính trên 40 Long và 30 Short đã có metadata.
- Tổng view của 70 video: **613.547** (Long 502.080, Short 111.467). Tỉ lệ sub trên view khoảng 13 sub/1k view (con
  số thô, vì gồm cả view của 11 video thiếu metadata).
- View/ngày = view ÷ số ngày từ lúc đăng tới 18/12 12:00. Video mới đăng chưa tới 3 ngày có view/ngày cao giả do mới.
- Phần đo lời dùng lại `tools/hot_analyze/script.py` (`parse_vtt` + `analyze`, cửa sổ 300 s đầu) trên phụ đề tự động
  `vi-orig`. Số chữ/phút là số âm tiết theo phụ đề tự động, chỉ dùng để so tương đối.
- Cụm "phật pháp nhiệm mầu 31" trong bản tin Oracle 18/12 **không liên quan** tới kênh này. Đó là kỳ 31 của talkshow
  "Phật Pháp Nhiệm Mầu" do Chùa Hoằng Pháp làm, Phật tử Nhật Trung kể chuyện thật của mình. Bản đăng lại có 249k, 187k
  và 81k view. Đây là dạng nhân chứng người thật nên mình không làm được; chỉ nên ghi nhận là có nhu cầu tìm
  "chuyện chuyển hoá có thật".

## 1. Cái gì kéo kênh lên

| Giai đoạn | Long | Tổng view | View trung vị | View/ngày trung vị | Dạng |
|---|---|---|---|---|---|
| 18–20/11 | 9 | 144.343 | 246 | 9 | Thử nhiều dạng: Lời Phật dạy 80–90', giảng chú Đại Bi/Dược Sư 11–16', tóm tắt cuộc đời Phật 64'. **Chỉ 1 bài thắng**: "4 Vị Bồ Tát Vĩ Đại" 96', 141k view |
| 21/11–07/12 | 21 | 324.683 | 2.259 | 154 | Chuyển sang loạt **"Thế Giới Quan Phật Giáo"** (các cõi) và chủ đề "Sự thật về…/Bí mật…": Cõi Trời 168k, 18 La Hán 66k, Đâu Suất 25k, Cõi Người 24k |
| 08–17/12 | 10 | 33.054 | 1.155 | 404 | Loạt mới **"… Bồ Tát Đến Từ Đâu?"**, nối từ bài thắng 4 Bồ Tát: Văn Thù 10,3k trong 2,7 ngày (3.820 view/ngày), Phổ Hiền 1.683 view/ngày ở ngày đầu |

- **Ba Long đầu (Cõi Trời, 4 Bồ Tát, 18 La Hán) chiếm 376k/502k view Long (75%)**, cả ba đăng trong 20–21/11. Kênh
  không có cỗ máy ra hit đều: các bài trong cùng loạt Cõi chỉ được A Tu La 1.182 view, Ngạ Quỷ 109, Súc Sinh 905, 6
  Cõi 634. Kênh thắng nhờ vài **đề mỏ neo rất to**, phần còn lại giữ ở mức 1–5k.
- Đà gần đây đang lên lại nhờ loạt Bồ Tát đến từ đâu (view/ngày trung vị giai đoạn 3 là 404, cao gấp 2,6 lần giai
  đoạn 2).
- **Nhịp đăng:** 1 Long/ngày, phần lớn lúc **19:00** (19/40 bài, thêm 4 bài lúc 18:42–18:45). 1–2 Short/ngày, giờ
  quen dùng là 12:30 (10 bài) và 16:30–17:30 (11 bài).
- Short **không phải động cơ**: view trung vị 1.079, chỉ có 1 bài vượt mốc (80k).

## 2. Long

**Dạng:** giảng giải theo kiểu bách khoa có kể chuyện, xoay quanh **các nơi và các vị trong Phật giáo Bắc tông mà
người Việt quen ở chùa**: cõi trời, tầng trời, Tịnh độ, La Hán, Tứ Thiên Vương, Bồ Tát. Không làm đêm nghe, không
tụng trọn kinh. Các bài "Lời Phật dạy" tâm lý đời sống của kênh đều thua (2 bài, trung vị 265 view).

**Độ dài:** trung vị 35'. Nhóm 20–50' có trung vị **2.040 view** (n=22), nhóm ≤20' có 679 (n=10), nhóm >50' có 376
(n=8). Bài 96' thắng là ngoại lệ. Từ 21/11 kênh gần như chỉ làm bài 30–45'.

**Chương:** 38/40 bài có chương (thường 11 chương, khoảng 2,5–3' mỗi chương). Tên chương là câu hỏi hoặc chi tiết cụ
thể, ví dụ "Ngũ suy tướng hiện", "Thầy của vị thầy của Phật Thích Ca, và người học trò hay quên".

**60 giây mở đầu** (đọc phụ đề của 5 bài top):
- Chữ đầu tiên ở giây 3,3–5,4 (trước đó là nhạc). Tốc độ khoảng 170–195 chữ/phút. Câu dài: trung vị 19–29 chữ/câu,
  chỉ 2–7% câu ≤ 6 chữ.
- Có ba khuôn mở:
  1. **Cảnh mời gọi ngôi "quý vị":** "Nếu một ngày quý vị nhắm mắt lại rồi mở ra ở một nơi không có đêm tối…" (Cõi
     Trời).
  2. **Gợi điều quen ở chùa Việt rồi lật lại:** "mỗi khi bước vào chánh điện… hai dãy tượng… 18 vị La Hán… nhưng nếu
     lật giở những bộ kinh xưa nhất…".
  3. **Cảnh đời thường có nhân vật dựng:** bà nội thắp hương trước kỳ thi lớp 10 của cháu (Văn Thù).
- Sau đó, trước giây 60–90, là chuỗi 3–4 câu hỏi mà bài sẽ trả lời: "Vậy cõi trời thật sự là gì? Có bao nhiêu tầng? Ai
  được sanh lên đó? Và vì sao…".
- Xưng hô "**quý vị**" 0,4–1,6 lần/phút, gần như không dùng "bạn". Lời mời đăng ký nằm trong khoảng 60 s đầu.
- Phụ đề có nhạc nền suốt bài (186–605 nhãn "[âm nhạc]" mỗi bài).

**Giọng:** mô tả của kênh ghi rõ "**giọng đọc là giọng tổng hợp**" (TTS), "hình minh hoạ được tạo bằng công cụ AI",
"nhạc nền do kênh tự thực hiện, có dùng AI". Không đoán được giọng nam hay nữ từ metadata và phụ đề, nên mục này **chưa
rõ**. Điểm đáng chú ý là kênh này cùng hạ tầng với mình (ảnh AI + TTS) mà vẫn thắng.

**Tiêu đề:** trung vị 84 ký tự, dạng "Đề chính: câu hỏi hoặc lời hứa | Tên loạt".

| Từ trong tiêu đề | Số bài | View trung vị khi có | Khi không có |
|---|---|---|---|
| "Bí Mật" | 4 | 5.960 | 1.150 |
| "Sự Thật" | 6 | 2.813 | 1.187 |
| "Cõi" | 10 | 2.450 | 1.325 |
| "Vì Sao" | 9 | 1.938 | 1.182 |
| có dấu "?" | 22 | 1.840 | 706 |
| "Ít Ai Biết" | 5 | 1.784 | 1.192 |
| "Lời Phật Dạy" | 2 | 265 | 1.621 |

Mẫu nhỏ và các bài đăng cùng ngày lẫn hiệu ứng của nhau, nên bảng trên chỉ để thấy chiều hướng. Công thức chung: **tên
riêng của một nơi hoặc một vị** + **con số hoặc chi tiết lạ** + **câu hỏi có/không**. Ví dụ: "28 Tầng Trời", "Đức Phật Có
Thật Sự Chỉ Định?", "Từng Là Cha Con?".

**Thumbnail** (tờ `long_top20_theo_view.jpg`):
- Chữ ba tầng: (1) dòng nhỏ dẫn ý, ví dụ "THẾ GIỚI QUAN PHẬT GIÁO", "SỰ THẬT VỀ", "BÍ MẬT CUNG TRỜI", "NGUỒN GỐC";
  (2) **tên riêng 1–3 chữ, rất to, chữ cọ vàng có viền** (CÕI TRỜI, ĐÂU SUẤT, 18 VỊ LA HÁN, VĂN THÙ); (3) một câu hỏi
  ngắn màu xanh lá hoặc vàng ("28 TẦNG TRỜI CÓ THẬT?").
- Ảnh AI sử thi, rực rỡ: cung điện vàng, hào quang, Bồ Tát hoặc Phật ở giữa, lửa hoặc thiên hà. Độ sáng trung vị 92/255,
  độ bão hoà trung vị 126/255. Không có người thật.
- Thumbnail Long BUD của mình đang theo hướng ngược lại: tranh sơn dầu dịu, chữ serif kem và vàng, ít tương phản (xem
  `thumb_sheet_L_bud_thanhdao.jpg`).

**Mô tả:**
- Mở bằng 2–4 câu tóm nội dung giàu từ khoá (tên kinh, tên núi, tên vị), tiếp theo là câu niệm danh hiệu hợp đề ("Nam
  Mô Đại Trí Văn Thù Sư Lợi Bồ Tát 🙏") và mục lục chương.
- Có mục "🌸 Xem thêm" với 3 link Long khác. Bài Văn Thù có thêm lời kêu gọi bình luận: "viết tên các cháu… để cùng hồi
  hướng".
- Có khai báo AI/TTS, kèm câu "các truyền thuyết được ghi rõ là tương truyền".
- Có **link tiếp thị Shopee** (kinh, chuỗi hạt).
- Không có tag. Có 3 playlist theo loạt (Thế Giới Quan, Chư Phật và Bồ Tát, Kinh và Thần Chú).

**Tương tác:** Cõi Trời có like 0,96% và 1,7 bình luận/1k view. Đâu Suất có like 1,5% và 5,5 bình luận/1k view.

## 3. Short

- **24/30 Short không có lời đọc.** Đó là **thẻ chữ dọc** có viền vàng hoặc nền giấy cổ, ảnh Phật hoặc Bồ Tát tròn ở
  đầu, danh sách đánh số 5–7 ý, câu kết màu đỏ, nhạc nền (tờ `short_top12_theo_view.jpg`). 6 bài có lời là bài lời
  nguyện hoặc khấn đọc thành tiếng (38–124 s).
- **Độ dài:** 14/30 bài dài 20 s, 8 bài dài 28–30 s. Bài thắng duy nhất (**80.150 view, 10 s**, "Niệm Quán Thế Âm, Cầu
  Điều Gì Là Đủ?") là một **thẻ thơ dày chữ trong 10 s**: người xem không kịp đọc nên phải dừng hình hoặc xem lại (cùng
  cơ chế với bảng dừng hình FS). Bài hạng hai (6.798 view, 24 s) là "Bài Khấn Xin Công Việc Như Ý", dạng các bước khấn
  có ô điền "Con họ tên…".
- **Hook 3 s đầu:** không có lời. Cái giữ người xem là **tiêu đề trên thẻ**, dạng "Đề + câu hỏi" hoặc "Số + danh từ +
  lời hứa": "7 Dấu Hiệu Người Có Phước Báu Đang Tăng Lên", "5 Việc Làm Giúp Sinh Lên Cõi Trời". Bài có lời mở bằng
  câu khấn ("Nam mô A Di Đà Phật. Con xin chắp tay…") hoặc bằng nỗi lo của cha mẹ ("Cha mẹ nào cũng xót lòng khi con ốm
  đau…").
- **Công thức tiêu đề:** "Số + điều/dấu hiệu/bài học + lời hứa + 🙏 #shorts", hoặc "Khi [nỗi khổ], hãy niệm [danh hiệu]".
  **Mô tả luôn có lời kêu gọi bình luận có cấu trúc**: "viết số vào bình luận", "viết 'Nam mô Quán Thế Âm Bồ Tát' để
  cùng hồi hướng", "viết tên con cháu".
- **Có dẫn sang Long:** 20/30 Short có link Long trong mô tả ("Xem video đầy đủ về Cõi Trời: …"). Mỗi Short ghép với
  một Long cùng chủ đề (5 Việc Lên Cõi Trời dẫn sang Cõi Trời; 5 Bài Học Di Lặc dẫn sang Đâu Suất).
- **So với Short BUD của mình:** view trung vị của họ là 1.079, của mình là 845 (`videos.csv` 01/12) hoặc 662 (pipeline
  tuần sạch). Hai bên tương đương. **Short không phải chỗ họ hơn mình**, chỉ trừ cơ chế thẻ dừng hình 10 s.

## 4. Nội dung: họ thắng bằng gì, cái gì không nên học

Họ thắng bằng **đề "cõi và vị" có tên riêng mà người đi chùa nghe mãi nhưng chưa ai giải thích**, cộng với cách đóng gói
sử thi. Về độ chính xác thì nhìn chung khá cẩn thận:
- Nêu tên kinh trong lời: Văn Thù 23 lần, Pháp Hoa 22, Đao Lợi 19 (ví dụ Pháp Hoa phẩm Tựa, Văn Thù Sư Lợi Bát Niết
  Bàn, Chuyển Luân Thánh Vương, Di Lặc Hạ Sanh).
- Nói chữ "tương truyền" 3–11 lần mỗi bài.
- Bài Vũ Trụ (83') có nói thẳng rằng "nói kinh Phật đã mô tả đúng thiên hà như khoa học lại là chuyện khác".

Những chỗ mình **không học**:
1. **Gần như toàn bộ là nguồn Bắc tông** (Pháp Hoa, Hoa Nghiêm, Địa Tạng, Bi Hoa, Pháp Diệt Tận). `hf_sutta.py` của
   mình chỉ soát được SuttaCentral (Pāli), nên đề Bồ Tát đến từ đâu **chưa qua được cổng "lời Phật phải có kinh"** nếu
   không có đường soát Đại tạng (CBETA hoặc bản dịch công khai). Riêng "Pháp Diệt Tận" là kinh bị nghi ngụy tác.
2. **Tiêu đề phóng đại:** "Đức Phật Tiên Tri Về Tương Lai Thế Giới: Lời Kinh Khiến Người Nghe Lặng Người", "Đức Phật Đã
   Nhìn Thấy Điều Gì Về Vũ Trụ Mà 2500 Năm Sau Nhân Loại Vẫn Kinh Ngạc?". Nội dung có rào lại, nhưng tiêu đề thì không.
3. **Short gán lời không nguồn:** "7 Lời Phật Dạy…", "7 Điều Nhân Quả Không Bao Giờ Sai" là câu châm ngôn đời sống ghi
   chung là "lời Phật dạy". Có hứa hẹn kiểu cầu xin: "Người còn sống niệm Phật, người đã khuất được siêu độ… con cháu
   được che chở", "Bài Khấn Xin Công Việc Như Ý… (Bắt buộc phải có bước này)". Đây là nghi lễ dân gian mang tính đổi
   chác.
4. **Nhân vật dựng ở mở đầu** (bà nội trước kỳ thi của cháu): trái quyết định PO 07/12 (bỏ nhân vật giả định, kể ngôi
   "bạn", ca thật phải có nguồn).
5. **Link tiếp thị Shopee** và bình luận "viết tên con cháu để hồi hướng": không hợp giọng BUD, nên không học.

## 5. So với BUD của mình: chênh lệch lớn nhất

| | Phật Pháp Màu Nhiệm | BUD |
|---|---|---|
| Long gần đây | 30–45', 1/ngày lúc 19:00, trung vị 1.155–2.259 view sau 1–4 tuần | 8 Long gần nhất: trung vị **82 view sau 7 ngày**, xem 12%, TB 3,7' (`briefs/bud.md` 15/12) |
| Đề Long | Cõi và vị có tên riêng (Bắc tông, quen ở chùa Việt) | Truyện Tiền Thân, đệ tử (A Nan, Đề Bà Đạt Đa…), "Lời Phật Dạy Về [tâm lý đời sống]" |
| Tiêu đề | Tên riêng + con số + câu hỏi có/không; "Bí Mật", "Sự Thật" | Thường mở bằng "Lời Phật Dạy Về…", đây là dạng thua ở kênh họ (265 view) |
| Thumbnail | Rực, vàng và lửa, chữ cọ 3 tầng, tên riêng rất to | Sơn dầu dịu, serif, câu cảm |
| Short dẫn sang Long | 20/30 có link Long trong mô tả, ghép theo chủ đề | Short và Long chạy hai làn riêng |
| Short | Thẻ chữ không lời, danh sách 5–7 ý, 20 s; bài thắng là thẻ dày chữ 10 s | Có lời đọc, câu hỏi về Đức Phật, 27–32 s là tốt nhất |

**Bằng chứng mạnh nhất là chính kênh mình.** Mình đã làm đúng loạt này: "Lục Đạo Luân Hồi" tháng 1–2/2026 có Cõi Trời,
Cõi Người, A-tu-la, Súc Sinh, Ngạ Quỷ, Địa Ngục, và năm 2025 có "6 Nẻo Luân Hồi". Nhóm này có 3/10 Long nhiều
view nhất lịch sử BUD: 6 Nẻo Luân Hồi 2.117 view (CTR 3,97%), Quan Thế Âm 1.220 view (CTR 5,38%), Cõi Súc Sinh 1.171
view (CTR 5,48%). Trong khi đó Long trung vị của BUD gần 0 view. Tuy vậy, các tập Lục đạo khác năm 2026 không lọt top
500 của Studio (view rất thấp), nên đề đúng là chưa đủ.

Họ lấy cùng đề, đóng gói khác, và ra 168k view. Tiêu đề cũ của mình là "CÕI TRỜI TRONG PHẬT GIÁO – Thiên Đường Hay Cạm
Bẫy Luân Hồi?" (trừu tượng). Tiêu đề của họ là "Cõi Trời Trong Phật Giáo: Sự Thật Ít Ai Biết Về **28 Tầng Trời**" (có
con số cụ thể, câu hỏi có/không). **Khác biệt nằm ở cách đóng gói (tiêu đề và thumbnail cụ thể) và ở việc họ bám đề ở thời điểm kênh mới, chứ không ở đề. Mình đã bỏ làn này từ tháng 2.**

## 6. Đề xuất, xếp theo ưu tiên

### Long BUD

1. **P0: Mở lại làn "Thế giới quan Phật giáo", chọn trước các đề có kinh Pāli để qua cổng `hf_sutta.py`.**
   - Đề và nguồn: Cõi Trời 28 tầng (Nikāya liệt kê chư thiên, MN 41; năm tướng suy của chư thiên, It 83), Tứ Đại Thiên
     Vương (DN 32), Đao Lợi và Đế Thích (SN 11), "Được làm người là quý nhất" (con rùa mù, SN 56.48; MN 129), Đức Phật
     nhập Niết Bàn (DN 16), Đức Phật Di Lặc tương lai (DN 26).
   - Bằng chứng: họ có 168k / 24k / 25k / 13k view. Bên mình, Súc Sinh và Quan Âm có CTR 5,4–5,5%, cao hơn trung vị CTR
     Long của BUD (4,1%; bài có trên 100 lượt hiển thị, `videos.csv` 01/12).
   - Luật kênh: có đụng luật "lời Phật phải có kinh". Truyện kể ngôi ba; truyền thuyết thời Phật (lên Đao Lợi giảng cho
     mẹ) thì gắn nhãn "chú giải kể".
2. **P0: Đổi khuôn tiêu đề Long.**
   - Khuôn: tên riêng (nơi hoặc vị) + con số hoặc chi tiết lạ + câu hỏi có/không. Bỏ mở đầu "Lời Phật Dạy Về…".
   - Ví dụ: "Cõi Trời Có 28 Tầng? Điều Kinh Ghi Ít Ai Biết", "Đức Phật Có Thật Lên Cung Trời Đao Lợi Giảng Cho Mẹ?".
   - Bằng chứng: bảng từ khoá ở mục 2; "Lời Phật Dạy" có 265 view so với 1.621.
   - Luật kênh: không đụng luật. Chỉ tránh kiểu phóng đại "tiên tri", "nhân loại kinh ngạc".
3. **P1: Làm thumbnail A/B, thêm bản "sử thi 3 tầng chữ".**
   - Bản thử: dòng dẫn nhỏ + tên riêng 1–3 chữ rất to bằng chữ cọ vàng viền đậm + câu hỏi 3–5 chữ màu tương phản, nền
     AI rực có hào quang.
   - Thử trên 2 Long tới bằng Test & Compare (skill `long-packaging`), so với bản sơn dầu hiện tại.
   - Bằng chứng: top 20 Long của họ đều theo khuôn này (tờ `long_top20_theo_view.jpg`).
   - Luật kênh: có đụng luật hình. Hình Phật theo luật 17, chỉ hình Phật giáo, không tôn giáo khác. Soát `look_hint`
     như bài học Cấp Cô Độc 15/12.
4. **P1: Độ dài 30–45', khoảng 11 chương có tên cụ thể, đăng lúc 19:00.**
   - Bằng chứng: nhóm 20–50' có trung vị 2.040 view, nhóm >50' chỉ 376, nhóm ≤20' 679. Mô tả có mục lục chương và mục
     "Xem thêm" 3 Long cùng loạt. Tạo playlist theo loạt.
   - Luật kênh: không đụng luật, hợp với luật Long ≥ 30' hiện có.
5. **P2: Mở đầu 60 s.**
   - Bố cục: một cảnh gợi điều quen ở chùa Việt (dãy tượng La Hán, tượng Di Lặc bụng to), rồi lật lại ("kinh xưa nhất
     ghi khác"), rồi 3–4 câu hỏi mà bài sẽ trả lời trước giây 60.
   - Dùng ngôi "bạn" như luật 07/12, **không** dựng nhân vật như bà nội.
   - Giọng: giữ giọng hiện tại. Không có bằng chứng giọng nào thắng, vì họ cũng dùng TTS và không rõ nam hay nữ.
   - Bằng chứng: 4/5 bài top mở theo khuôn "gợi điều quen rồi lật lại / chuỗi câu hỏi". Dù vậy chữ đầu tiên của họ ở giây
     3,3–5,4, chậm hơn cổng mở đầu của mình, nên **không** học phần nhạc chờ.
   - Luật kênh: có đụng luật nhân vật giả định 07/12.

**Đề Bồ Tát đến từ đâu (Văn Thù, Phổ Hiền, Địa Tạng) đang lên ở họ, nhưng mình chưa soát được nguồn Bắc tông.** Chỉ
làm khi Lead hoặc PO chấp nhận một đường soát kinh Đại thừa. Nếu có thì đề nên làm trước là "Quan Âm / Địa Tạng là ai
theo kinh", vì Địa Tạng đã có trên kênh mình (Giải Mã Kinh Địa Tạng).

### Short BUD

1. **P0: Thử làn thẻ dừng hình 10–15 s.**
   - Một thẻ thơ hoặc lời dạy dày chữ, nhạc nền, không lời đọc. Người xem phải dừng hình hoặc xem lại.
   - Bằng chứng: bài 10 s của họ được 80.150 view, gấp 74 lần trung vị kênh họ. Bên mình, nhóm Short <20 s có AVP 95%
     nhưng chưa có thẻ dày chữ. Khuôn bảng dừng hình đã thắng ở FS.
   - Luật kênh: có đụng luật. Câu trên thẻ phải là kệ có số kinh (Pháp Cú, Tương Ưng…) và ghi nguồn ngay trên thẻ.
     Không dùng câu châm ngôn không nguồn như họ.
2. **P1: Ghép mỗi Long với 2–3 Short cùng chủ đề và dẫn link Long trong mô tả.**
   - Ví dụ: "5 việc được sinh cõi trời theo kinh" dẫn sang Long Cõi Trời.
   - Bằng chứng: 20/30 Short của họ dẫn sang Long; BUD hiện không làm.
   - Luật kênh: không đụng luật.
3. **P1: Khuôn danh sách số cho làn thua.**
   - "N + điều/dấu hiệu + lời hứa", 20–28 s, thẻ có đánh số.
   - Bằng chứng: các bài danh sách của họ ổn định 1.061–1.547 view. Chỉ áp cho làn thua, theo luật thư viện 26/10.
   - Luật kênh: có đụng luật. Mỗi ý phải có kinh; tiêu đề tránh "Lời Phật dạy" nếu ý không phải lời Phật.
4. **P2: Lời kêu gọi bình luận có cấu trúc trong mô tả.**
   - Ví dụ: "Bạn thấm điều số mấy? Viết số vào bình luận" hoặc "viết 'Nam mô A Di Đà Phật'".
   - Bằng chứng: Đâu Suất có 5,5 bình luận/1k view.
   - Luật kênh: không đụng luật. Hợp giọng Phật tử hiền (memory 26/10).

**Không học:** bài khấn xin việc hoặc xin tiền, hứa siêu độ hay che chở, link Shopee, tiêu đề "tiên tri", nhân vật dựng.

## Phụ lục A. Toàn bộ Long (40/42 có metadata), xếp theo view/ngày

| # | Ngày (VN) | Giờ | Dài | View | View/ngày | Like | Cmt | Chương | Tiêu đề |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 21/11 | 08:34 | 31' | 168.659 | 6214 | 1626 | 291 | 11 | Cõi Trời Trong Phật Giáo: Sự Thật Ít Ai Biết Về 28 Tầng Trời / Thế Giới Quan Phật Giáo |
| 2 | 20/11 | 06:55 | 96' | 141.472 | 5015 | 1354 | 291 | 11 | Vì Sao Phật Giáo Có 4 Vị Bồ Tát Vĩ Đại? Văn Thù, Phổ Hiền, Quan Âm, Địa Tạng |
| 3 | 15/12 | 19:00 | 42' | 10.345 | 3820 | 92 | 22 | 11 | Văn Thù Sư Lợi Bồ Tát Đến Từ Đâu? Vị Thầy Của Chư Phật Và Người Học Trò Hay Quên |
| 4 | 21/11 | 06:19 | 28' | 66.086 | 2426 | 297 | 32 | 11 | Sự Thật Về 18 Vị La Hán: Đức Phật Có Thật Sự Chỉ Định? |
| 5 | 17/12 | 19:00 | 45' | 1.192 | 1683 | 24 | - | 11 | Phổ Hiền Bồ Tát Đến Từ Đâu? Vị Bồ Tát Hứa Đến Dạy Lại Người Tụng Kinh Hay Quên |
| 6 | 08/12 | 19:00 | 34' | 13.123 | 1352 | 72 | 7 | 12 | Nhập Niết Bàn Rồi, Phật Đi Về Đâu? Đêm Cuối Cùng Ở Rừng Sala Và Lời Dạy Sau Cùng |
| 7 | 23/11 | 19:00 | 19' | 25.493 | 1032 | 386 | 140 | 9 | Bí Mật Cung Trời Đâu Suất: Nơi Phật Di Lặc Đang Chờ Ngày Hạ Sinh |
| 8 | 22/11 | 19:00 | 31' | 24.309 | 946 | 271 | 41 | 11 | Cõi Người: Vì Sao Được Làm Người Là Điều Quý Nhất Trong Tam Giới? / Thế Giới Quan Phật Giáo |
| 9 | 16/12 | 19:00 | 39' | 905 | 530 | 15 | - | 11 | Cõi Súc Sinh: Vì Sao Sinh Làm Loài Vật? Chó Mèo Mất Rồi Về Đâu? / Thế Giới Quan Phật Giáo |
| 10 | 14/12 | 19:00 | 39' | 1.784 | 481 | 29 | 6 | 11 | Địa Tạng Vương Bồ Tát Đến Từ Đâu? Bốn Tiền Thân Và Lời Phó Chúc Ít Ai Biết |
| 11 | 11/12 | 21:00 | 39' | 2.170 | 328 | 30 | 10 | 11 | Vì Sao Chú Lăng Nghiêm Là Vua Của Các Thần Chú? Câu Chuyện Ít Ai Biết Về Kinh Lăng Nghiêm |
| 12 | 02/12 | 18:45 | 34' | 4.942 | 314 | 83 | 7 | 11 | Bí Mật Cõi Tịnh Lưu Ly Của Phật Dược Sư: Thế Giới Lưu Ly Ở Phương Đông / Thế Giới Quan Phật Giáo |
| 13 | 30/11 | 18:42 | 29' | 5.533 | 312 | 68 | 22 | 0 | Vì Sao Kinh Pháp Hoa Là Vua Của Các Kinh? / Diệu Pháp Liên Hoa Giảng Dễ Hiểu |
| 14 | 24/11 | 19:00 | 14' | 6.977 | 294 | 93 | 47 | 8 | Bí Mật Cõi Tây Phương Cực Lạc: Nơi Ai Cũng Mong Về Có Thật Không? |
| 15 | 13/12 | 06:21 | 42' | 1.005 | 192 | 12 | 2 | 11 | Quan Thế Âm Bồ Tát Đến Từ Đâu? Danh Hiệu Và Đại Nguyện Ít Ai Biết |
| 16 | 02/12 | 02:18 | 83' | 3.014 | 184 | 64 | 11 | 16 | Đức Phật Đã Nhìn Thấy Điều Gì Về Vũ Trụ Mà 2500 Năm Sau Nhân Loại Vẫn Kinh Ngạc? |
| 17 | 27/11 | 18:45 | 31' | 3.717 | 179 | 54 | 8 | 11 | Cõi Địa Ngục Trong Phật Giáo: Sự Thật Về Những Ai Sẽ Phải Vào / Thế Giới Quan Phật Giáo |
| 18 | 26/11 | 18:45 | 41' | 3.565 | 164 | 69 | 18 | 14 | Đức Phật Tiên Tri Về Tương Lai Thế Giới: Lời Kinh Khiến Người Nghe Lặng Người |
| 19 | 03/12 | 19:00 | 35' | 2.259 | 154 | 37 | 10 | 11 | Bí Mật Cung Trời Đao Lợi: Nơi Đức Phật Lên Thuyết Pháp Cho Mẹ / Thế Giới Quan Phật Giáo |
| 20 | 05/12 | 19:00 | 38' | 1.896 | 149 | 22 | 10 | 11 | Nguồn Gốc Tây Phương Tam Thánh: A Di Đà, Quan Âm, Thế Chí Từng Là Cha Con? / Chư Vị Bồ Tát |
| 21 | 10/12 | 19:00 | 37' | 1.118 | 145 | 17 | 2 | 11 | Núi Tu Di Và Bốn Châu Thiên Hạ: Chúng Ta Đang Sống Ở Đâu? / Thế Giới Quan Phật Giáo |
| 22 | 04/12 | 19:00 | 37' | 1.909 | 139 | 17 | 5 | 11 | Sự Thật Về Tứ Đại Thiên Vương: 4 Vị Hộ Pháp Canh Giữ 4 Phương / Thế Giới Quan Phật Giáo |
| 23 | 11/12 | 19:00 | 39' | 699 | 104 | 15 | 1 | 11 | Long Cung Dưới Đáy Biển: Thế Giới Loài Rồng Trong Kinh Phật / Thế Giới Quan Phật Giáo |
| 24 | 09/12 | 19:00 | 13' | 713 | 82 | 9 | - | 12 | Thập Đại Đệ Tử Của Đức Phật: 10 Vị Thánh Tăng Và Những Câu Chuyện Ít Ai Biết |
| 25 | 21/11 | 11:20 | 15' | 1.938 | 72 | 22 | 10 | 7 | Vì Sao Trì Chú Đại Bi Lại Linh Nghiệm Đến Kỳ Lạ? Điều Ít Ai Hiểu Đúng |
| 26 | 29/11 | 19:00 | 34' | 1.182 | 63 | 23 | 8 | 11 | Cõi A Tu La Trong Phật Giáo: Có Phước Của Trời Mà Không Có Đức Của Trời / Thế Giới Quan Phật Giáo |
| 27 | 07/12 | 19:00 | 33' | 634 | 59 | 9 | 2 | 12 | 6 Cõi Luân Hồi: Ta Đang Ở Đâu? Giải Mã Bức Tranh Bánh Xe Luân Hồi / Thế Giới Quan Phật Giáo |
| 28 | 06/12 | 19:00 | 12' | 644 | 55 | 10 | 1 | 7 | Phật Thích Ca Và Phật A Di Đà Khác Nhau Thế Nào? Hiểu Đúng Để Thờ Kính Cho Đúng |
| 29 | 20/11 | 14:51 | 87' | 1.457 | 52 | 37 | 6 | 11 | Vì Sao Bát Nhã Tâm Kinh Chỉ 260 Chữ Lại Chứa Cả Vũ Trụ? Giải Nghĩa Từng Câu Dễ Hiểu |
| 30 | 25/11 | 19:00 | 13' | 1.066 | 47 | 10 | 3 | 8 | Sự Thật Về Cõi Âm: 49 Ngày Sau Khi Mất, Người Thân Đi Về Đâu? |
| 31 | 06/12 | 04:36 | 64' | 383 | 31 | 3 | 2 | 11 | Cuộc Đời Đức Phật Thích Ca: Từ Đản Sinh Đến Niết Bàn / Tóm Tắt Trọn Vẹn Theo Kinh Điển |
| 32 | 22/11 | 05:12 | 10' | 368 | 14 | 9 | 2 | 7 | Kinh Từ Bi Sám Hối – Thành Tâm Sám Hối, Tiêu Trừ Nghiệp Chướng, Lòng Nhẹ Nhõm Bình An |
| 33 | 20/11 | 13:24 | 86' | 369 | 13 | 10 | 3 | 11 | Khi Bị Nói Xấu, Hãm Hại – Đừng Đáp Trả! Phật Dạy Cách Xử Lý Khôn Ngoan / Lời Phật Dạy |
| 34 | 19/11 | 20:56 | 89' | 269 | 9 | 6 | 7 | 11 | Địa Tạng Vương Bồ Tát Dạy 3 Câu Niệm Phật Trước Khi Ngủ – Nghiệp Nhẹ, Bệnh Lui, Tâm An |
| 35 | 19/11 | 15:25 | 64' | 246 | 9 | 3 | 2 | 11 | TÓM TẮT CUỘC ĐỜI ĐỨC PHẬT Thích Ca – Trọn Vẹn Từ Đản Sinh Đến Niết Bàn / Phật Pháp Màu Nhiệm |
| 36 | 19/11 | 20:40 | 82' | 161 | 6 | 7 | 2 | 11 | Miệng Bớt Nói, Tâm Bớt Khổ – Bớt Lời Sẽ Bớt Nghiệp / Lời Phật Dạy / Phật Pháp Màu Nhiệm |
| 37 | 28/11 | 19:00 | 31' | 109 | 6 | 1 | 1 | 11 | Vì Sao Rằm Tháng 7 Phải Cúng Cô Hồn? Sự Thật Về Cõi Ngạ Quỷ / Thế Giới Quan Phật Giáo |
| 38 | 18/11 | 07:31 | 11' | 159 | 5 | 4 | 4 | 8 | Ý Nghĩa Chú Đại Bi – Giải Thích Từng Câu Đơn Giản, Dễ Hiểu / Phật Pháp Màu Nhiệm |
| 39 | 18/11 | 09:44 | 11' | 109 | 4 | 2 | 3 | 8 | VÌ SAO Trì Tụng CHÚ ĐẠI BI Lại LINH NGHIỆM Đến Kỳ Lạ? / Phật Pháp Màu Nhiệm |
| 40 | 18/11 | 13:40 | 16' | 101 | 3 | 3 | 3 | 10 | CHÚ DƯỢC SƯ – Ý Nghĩa Trọn Vẹn & 12 Đại Nguyện Của Phật Dược Sư / Phật Pháp Màu Nhiệm |

## Phụ lục B. Short (30/39 có metadata), xếp theo view

| # | Ngày | Giờ | Dài | View | View/ngày | Có lời đọc | Tiêu đề |
|---|---|---|---|---|---|---|---|
| 1 | 10/12 | 20:00 | 10s | 80.150 | 10455 | không | Niệm Quán Thế Âm, Cầu Điều Gì Là Đủ? |
| 2 | 15/12 | 16:30 | 24s | 6.798 | 2417 | không | Bài Khấn Xin Công Việc Như Ý – Đọc Chú Đại Bi Với Tâm Thành |
| 3 | 25/11 | 12:04 | 124s | 1.549 | 67 | có | Lời Nguyện Bình An Cho Tất Cả Chúng Sinh |
| 4 | 22/11 | 04:13 | 28s | 1.547 | 59 | không | 5 Việc Làm Giúp Sinh Lên Cõi Trời |
| 5 | 21/11 | 16:46 | 30s | 1.277 | 48 | không | 7 Dấu Hiệu Người Có Phước Báu Đang Tăng Lên |
| 6 | 23/11 | 09:27 | 28s | 1.275 | 51 | không | 5 Bài Học Từ Nụ Cười Phật Di Lặc |
| 7 | 22/11 | 04:15 | 28s | 1.270 | 48 | không | 6 Bài Học Nhân Sinh Càng Sống Càng Thấm |
| 8 | 22/11 | 04:14 | 28s | 1.183 | 45 | không | 7 Điều Nhân Quả Không Bao Giờ Sai |
| 9 | 08/12 | 17:30 | 20s | 1.165 | 119 | không | Nhớ Ông Bà Cha Mẹ Đã Khuất – Niệm Phật Hồi Hướng |
| 10 | 16/12 | 12:30 | 42s | 1.165 | 589 | có | Niệm Phật Mỗi Ngày, Cả Nhà An Lành – Công Đức Không Thể Nghĩ Bàn |
| 11 | 15/12 | 12:30 | 38s | 1.163 | 390 | có | Vì Sao Chú Đại Bi Có Thần Lực? Linh Nghiệm Nằm Ở Tâm Người Trì Tụng |
| 12 | 11/12 | 16:00 | 29s | 1.160 | 170 | có | Đại Nguyện Địa Tạng Vương Bồ Tát: Địa Ngục Chưa Trống, Thề Không Thành Phật |
| 13 | 28/11 | 15:30 | 102s | 1.146 | 58 | có | Lời Nguyện Bình An Cho Cha Mẹ 🙏 Nam Mô Quán Thế Âm Bồ Tát #shorts |
| 14 | 16/12 | 16:30 | 78s | 1.146 | 632 | có | Phát Nguyện Đọc Chú Đại Bi Khi Con Ốm Đau, Gặp Khó Khăn |
| 15 | 23/11 | 15:30 | 28s | 1.097 | 44 | không | 7 Câu Nhân Sinh Nghe Một Lần Nhớ Cả Đời |
| 16 | 25/11 | 17:30 | 28s | 1.061 | 47 | không | 7 Lời Phật Dạy Giữ Lòng Luôn Bình An |
| 17 | 01/12 | 12:30 | 20s | 1.035 | 61 | không | Gặp Lúc Khó Khăn, Hãy Niệm Nam Mô Quán Thế Âm Bồ Tát |
| 18 | 30/11 | 17:30 | 20s | 988 | 56 | không | Khi Lòng Mỏi Mệt, Hãy Niệm Nam Mô Dược Sư Phật |
| 19 | 17/12 | 12:30 | 15s | 972 | 993 | không | 20 Tuổi Cầu Tình, 30 Tuổi Cầu Tiền, Sau 40 Chỉ Cầu Bình Yên |
| 20 | 28/11 | 17:30 | 20s | 905 | 46 | không | Thương Cha Mẹ Khi Còn Bên Mình Là Phước Lớn Nhất |
| 21 | 29/11 | 12:30 | 20s | 681 | 36 | không | Nói Lời Hiền Hoà, Giữ Lòng Tha Thứ Là Đang Tu Mỗi Ngày |
| 22 | 09/12 | 12:30 | 20s | 607 | 68 | không | Bụng Rộng Bao Dung, Chuyện Lớn Hoá Nhỏ, Nhà Luôn Ấm Êm |
| 23 | 30/11 | 12:30 | 19s | 595 | 33 | không | Mỉm Cười Mỗi Sáng, Buông Bớt Hơn Thua, An Vui Tự Đến |
| 24 | 08/12 | 12:30 | 20s | 511 | 51 | không | Việc Gì Đến Hãy Nhẹ Nhàng Đón Nhận – Vạn Pháp Vô Thường |
| 25 | 25/11 | 15:30 | 28s | 343 | 15 | không | 6 Điều Nhân Quả Hiểu Rồi Sẽ Bớt Khổ |
| 26 | 29/11 | 17:30 | 20s | 281 | 15 | không | Trí Tuệ Sáng Soi, Phiền Não Tự Tan 🙏 Nam Mô Văn Thù Sư Lợi Bồ Tát #shorts |
| 27 | 07/12 | 12:30 | 20s | 176 | 16 | không | Đêm Khó Ngủ, Lòng Nhiều Lo Âu – Hãy Niệm Quán Thế Âm Bồ Tát |
| 28 | 07/12 | 17:30 | 20s | 149 | 14 | không | Trước Khi Ngủ, Nhẹ Niệm Mười Câu A Di Đà Phật |
| 29 | 09/12 | 17:30 | 20s | 40 | 5 | không | Con Cháu Học Hành – Niệm Văn Thù Bồ Tát Mong Trí Sáng Lòng Hiền |
| 30 | 04/12 | 08:04 | 39s | 32 | 2 | không | 💝💚SÁM THAI NHI |

Thiếu metadata do HTTP 429 (không thử lại): 2 Long tụng chú (`0c8pRgK9Re0` 241 view, `YC3Ajsn-2TE` 49 view) và 9 Short.

## Bóc tách sâu Long (7 bài) và so với BUD

Đo ngày 18/12. PO và Lead tải media về máy; mọi phân tích chạy **cục bộ** (ffmpeg, numpy/scipy, tesseract), không gửi gì
ra ngoài, không dùng lại media của họ.

- **Hình:** Phổ Hiền (`Kfz2yBsulKQ`) là bản 720p duy nhất, dùng cho mọi kết luận về chữ trên hình, bố cục và màu. 5 Long
  còn lại là 144p, chỉ dùng để đo tiếng, lời và nhịp đổi ảnh. Bài 4 Bồ Tát (96') chỉ đo tiếng ở 1.500 s đầu cộng LUFS cả
  bài, không đo hình.
- **Số đo:** `output/cl_staging/research_packaging/phatphapmaunhiem/<id>_analyze.json` (không commit). BUD được lưu thành
  `BUD_L_bud_tyluuly_analyze.json`, kèm bản `_vadotsu` đo cùng thước với đối thủ.
- **Tờ khung:** `<id>_sheet_30s.jpg` (1 khung/30 s; Phổ Hiền 480×270 lấy từ 720p), `<id>_sheet_chapters.jpg` (khung ở
  −3/−1/+0,5/+2/+5 s quanh mỗi mốc chương), `<id>_sheet_open_0_90s.jpg` (1 khung/3 s). Short: `<id>_1080p_sheet_1s.jpg`.
- **Script tái dùng:** `deep_analyze.py`, `run_all.sh`, `summarize.py` trong thư mục scratchpad `ppmn_media/` (ngoài repo).
  Cách chạy ghi ở đầu file.
- **Long BUD để so:** `L_bud_tyluuly` (render 18/12 08:06, dài 45,2'). Tiếng đo từ mp4; nhịp hình lấy từ `render.log`.

**Giới hạn đo:**
- Chữ/phút đối thủ là số âm tiết theo phụ đề tự động; YouTube có thể sót vài chữ ở chỗ ngắt cue. Bên BUD đếm theo lời TTS.
  Dấu câu phụ đề do YouTube tự thêm, nên số chữ/câu chỉ dùng để so tương đối.
- Quãng nghỉ đo bằng VAD năng lượng dải 300–3.400 Hz, ngưỡng Otsu. BUD được đo lại bằng đúng cách này.
- "Nhạc dưới lời" = mức tiếng trong các khe lời dài ≥ 0,4 s (chừa 0,1 s mỗi bên), trừ đi mức tiếng lúc có lời.
- Nhạc cụ và engine TTS là **ước đoán từ phổ**. Phiên này không nghe bằng tai.

### Bảng chỉ số (7 Long đối thủ và BUD)

| chỉ số | Cõi Trời | 4 Bồ Tát | 18 La Hán | Đâu Suất | Văn Thù | Phổ Hiền | Ngạ Quỷ (thua) | BUD Tỳ Lưu Ly |
|---|---|---|---|---|---|---|---|---|
| đăng (VN) | 21/11 08:34 | 20/11 06:55 | 21/11 06:19 | 23/11 19:00 | 15/12 19:00 | 17/12 19:00 | 28/11 19:00 | (hẹn 06/01 13:30) |
| dài / view | 31' / 168.659 | 96' / 141.472 | 29' / 66.086 | 19' / 25.493 | 42' / 10.345 | 46' / 1.192 (1 ngày) | 32' / 109 | 45' / – |
| chữ đầu tiên (s) | 5,4 | 5,3 | 5,3 | 3,3 | 5,4 | 5,4 | 3,3 | 0,0 |
| chữ/phút cả bài | 167 | 174 | 182 | 167 | 159 | 158 | 175 | **199** |
| chữ/phút 90 s đầu | 169 | 173 | 173 | 177 | 149 | 147 | 180 | 191 |
| câu ≤ 6 chữ | 2% | 1% | 0% | 2% | 6% | 5% | 1% | 13% |
| câu hỏi/phút | 0,32 | 0,22 | 0,21 | 0,41 | 0,33 | 0,39 | 0,19 | 0,53 |
| "quý vị" / "bạn" mỗi phút | 0,61 / 0,06 | 0,79 / 0,05 | 1,46 / 0,07 | 0,41 / 0 | 0,80 / 0,05 | 0,94 / 0,04 | 1,16 / 0,03 | 0 / 0,51 |
| nhắc "kinh/luận"/phút | 2,1 | 0,9 | 1,2 | 1,5 | 2,1 | 2,9 | 2,1 | 0,9 |
| số lần "tương truyền" | 8 | 7 | 8 | 6 | 4 | 1 | 2 | 0 |
| câu kể/giảng/liệt kê (%)¹ | 7/83/10 | 8/83/9 | 15/68/17 | 11/77/11 | 10/85/5 | 6/88/6 | 8/79/13 | 7/89/3 |
| LUFS / LRA / true peak | −14,8 / 3,6 / −4,0 | −14,7 / 3,7 / −3,8 | −14,8 / 3,8 / −4,0 | −14,8 / 3,6 / −4,2 | −14,8 / 3,2 / −4,1 | −14,7 / 3,1 / −4,1 | −14,7 / 3,2 / −4,1 | **−16,0 / 2,1 / −1,4** |
| kênh tiếng | mono | mono | mono | mono | mono | mono | mono | stereo |
| F0 trung vị (giọng) | 143 Hz nam | 142 nam | 140 nam | 142 nam | 143 nam | 141 nam | 142 nam | 241 Hz nữ (Thục Đoan) |
| nhạc dưới lời | −18,5 dB | −18,4 | −18,4 | −18,3 | −18,7 | −18,8 | −18,6 | **−27,2** (cùng thước)² |
| nhạc chạy trước chữ đầu | 5,3 s | 5,2 | 5,2 | 3,2 | 5,3 | 5,3 | 3,3 | 0 |
| nghỉ cuối câu (trung vị) | 1,46 s | 1,86 | 1,94 | 1,52 | 1,38 | 1,40 | 1,40 | **0,50** (TTS đặt 0,42) |
| nghỉ ở dấu phẩy | 0,52 s | 0,52 | 0,52 | 0,52 | 0,50 | 0,52 | 0,50 | 0,44 |
| nghỉ dài nhất quanh mốc chương (trung vị) | 2,78 s | 2,76 | 2,53 | 2,78 | 1,74 | 2,82 | 2,81 | chưa đo³ |
| số ảnh cả bài | 20 | chưa đo | 19 | 16 | 21 | 21 | 18 | **549 cảnh** |
| ảnh/phút | 0,64 | – | 0,66 | 0,83 | 0,49 | 0,46 | 0,57 | 12,1 |
| cảnh trong 2 phút đầu | 16,0 s × 8 ảnh | – | 16,0 × 7 | 15,2 × 8 | 16,0 × 8 | 16,0 × 8 | 16,0 × 8 | p50 4,1 s (phút đầu TB 4,0) |
| độ dài cảnh trung vị cả bài | 109 s | – | 125 | 67 | 53 | 92 | 162 | 4,1 s (p90 8,8) |
| chuyển cảnh | 19/19 cắt cứng | – | 18/18 | 15/15 | 20/20 | 20/20 | 17/17 | push, pushup, crossfade |
| đổi ảnh đúng mốc chương | 10/10 | – | 10/10 | 8/8 | 10/10 | 10/10 | 10/10 | có thẻ chương (15 cảnh) |
| chuyển động | zoom vào/ra xen kẽ 0,05%/s | – | 0,05%/s | 0,20%/s | 0,12%/s | 0,07%/s | 0,04%/s | push/pull/pan/rack/parallax, 31% là clip |

¹ Phân loại câu bằng từ khoá (kể chuyện: "thuở, khi ấy, tương truyền…"; liệt kê: "thứ nhất…" hoặc ≥ 4 dấu phẩy). Chỉ
để so tương đối.
² Đo theo mốc TTS thật thì BUD là −24,6 dB. Cột đối thủ đo bằng VAD; BUD đo lại bằng VAD thì ra −27,2 dB.
³ Long BUD không có info.json chương. Chương được chèn bằng thẻ chương 1,6% thời lượng.

### Công thức chung của kênh (lặp lại ở cả 7 bài, kể cả bài thua)

**Cấu trúc lời (Cõi Trời làm mẫu, mốc theo phụ đề):**

| mốc | phần | nội dung |
|---|---|---|
| 0–5,4 s | nhạc chờ | Chỉ có nhạc, khung đầu là ảnh cung trời |
| 5–22 s | cảnh mời gọi ngôi "quý vị" | "Nếu một ngày quý vị nhắm mắt lại rồi mở ra ở một nơi không có đêm tối…" và câu hỏi có/không ở 22 s |
| 22–40 s | khẳng định có nguồn, rồi lật lại | "Theo kinh điển… nơi ấy có thật… Nhưng điều ít ai biết là… những bông hoa trên đầu chư thiên cũng sẽ héo" |
| 40–46 s | **chuỗi 4 câu hỏi lộ trình** | Mốc câu hỏi: 40,1 / 42,2 / 43,6 / 45,1 s |
| 49–62 s | lời hứa và CTA đăng ký | "Hôm nay chúng ta cùng nhau tìm hiểu từng điều một thật chậm rãi", rồi lời mời đăng ký ở 62 s ("xin quý vị nhẹ nhàng nhấn đăng ký kênh…") |
| 65–197 s | giới thiệu loạt và lộ trình bài | Nguồn (Trường A Hàm phẩm Thế Ký, Câu Xá Luận), con số "28 tầng = 6 + 18 + 4", lộ trình từng chặng; lời mời "pha một chén trà, ngồi thật thoải mái, thở chậm lại"; câu rào "chỗ nào là truyền thuyết, chúng tôi sẽ nói rõ là tương truyền" |
| 197–1.734 s | 9 chương thân bài, mỗi chương 160–185 s | Mỗi chương mở bằng "**Kính thưa quý vị,**" (10/10 chương; La Hán 11/11, Ngạ Quỷ 10/10). Mỗi chương **kết bằng một câu cầu nối** báo trước chương sau ("Bây giờ chúng ta hãy bước lên tầng trời đầu tiên… đó là trời Tứ Thiên Vương") |
| 1.548 s | móc lại trước chương "đinh" | Cuối chương Ngũ suy: "Vậy thì đâu mới là nơi thật sự an ổn? Câu trả lời của Đức Phật có lẽ sẽ khiến quý vị bất ngờ." |
| 1.734–1.868 s | kết | Tóm tắt, rồi "cõi trời ngay trong tâm mình", CTA đăng ký + chia sẻ (1.832 s), hẹn tập sau trong loạt (1.821 s), mời chắp tay hồi hướng, câu "Nguyện đem công đức này…", niệm danh hiệu |

- **Chép nguyên văn 90 s đầu Cõi Trời** (phụ đề tự động; đã sửa chỗ ngắt cue sót chữ "tàn", "tập"):
  > Nếu một ngày quý vị nhắm mắt lại rồi mở ra ở một nơi không có đêm tối, cung điện bằng vàng ngọc tỏa sáng, hoa trời rơi
  > nhẹ như mưa, không đói, không lạnh, không bệnh tật thì quý vị có muốn ở lại nơi đó mãi mãi không? Theo kinh điển Phật
  > giáo, nơi ấy có thật và được gọi là cõi trời. Nhưng điều ít ai biết là ngay cả ở nơi sung sướng nhất ấy, một ngày kia
  > những bông hoa trên đầu chư thiên cũng sẽ héo và niềm vui cũng sẽ đến lúc tàn. Vậy cõi trời thật sự là gì? Có bao nhiêu
  > tầng? Ai được sanh lên đó? Và vì sao Đức Phật lại dạy rằng được làm người còn quý hơn được làm trời? Hôm nay chúng ta
  > cùng nhau tìm hiểu từng điều một thật chậm rãi. Trước khi bắt đầu, nếu quý vị thấy những bài giảng như thế này có ích
  > cho mình, xin quý vị nhẹ nhàng nhấn đăng ký kênh Phật Pháp Màu Nhiệm để mỗi ngày chúng ta lại có thêm một chút thời gian
  > cùng nhau nghe pháp và tu tập. Kính thưa quý vị, đây là tập đầu tiên trong loạt bài Thế Giới Quan Phật Giáo, nơi chúng
  > ta sẽ lần lượt đi qua các cõi trong vòng luân hồi theo lời Phật dạy và cõi đầu tiên chúng ta tìm hiểu chính là cõi trời.
  > Nhiều người nghe đến chữ trời thường nghĩ ngay đến một vị thần tối cao ngồi trên mây, ban phước giáng họa cho muôn loài.
  > Nhưng trong Phật giáo, trời không phải là đấng tạo hóa…
- **Chép nguyên văn đoạn kết** (từ 1.734 s):
  > Kính thưa quý vị, chúng ta vừa cùng nhau đi qua 28 tầng trời, từ cung trời Tứ Thiên Vương đến Phi Tưởng Phi Phi Tưởng
  > Xứ. Mỗi tầng trời đều đẹp, đều an vui nhưng không có tầng nào là thường còn. Đức Phật không bảo chúng ta xem thường cõi
  > trời. Phước báo sanh thiên là quả lành của những việc thiện, rất đáng tán thán. Nhưng Ngài nhắc rằng đó chỉ là một trạm
  > dừng chân trên đường dài chứ chưa phải là ngôi nhà thật sự. […] Thật ra cõi trời cũng có ngay trong tâm mình. Khi ta biết
  > đủ, đó là Đâu Suất. Khi ta hiền hòa nói lời chân thật như chàng Ma Già, đó là Đao Lợi. Khi tâm lặng yên trong từng hơi
  > thở, đó là cõi thiền. […] Xin cảm ơn quý vị đã dành thời gian lắng nghe. Trong tập tiếp theo của loạt bài Thế Giới Quan
  > Phật Giáo, chúng ta sẽ tiếp tục tìm hiểu một cõi khác trong vòng luân hồi. Nếu quý vị thấy bài giảng có ích, xin nhẹ nhàng
  > đăng ký kênh và chia sẻ đến người thân. Bây giờ xin quý vị chắp tay, thở nhẹ một hơi thật sâu và cùng hồi hướng công đức
  > nghe pháp hôm nay đến cha mẹ, người thân và tất cả chúng sanh trong ba cõi. Nguyện đem công đức này hướng về khắp tất cả,
  > đệ tử và chúng sanh đều trọn thành Phật đạo. Nam mô Bổn Sư Thích Ca Mâu Ni Phật. Nam mô Đương Lai Hạ Sanh Di Lặc Tôn Phật.

**Kỹ thuật kể:**
- Tốc độ rất đều: 150–182 chữ/phút ở mọi phút. Cõi Trời chậm dần về cuối, khoảng 158 chữ/phút ở 2 chương cuối.
- Câu dài, gần như không có câu cụt (câu ≤ 6 chữ chỉ 0–6%).
- Câu hỏi tập trung ở 60 s đầu và ở cuối vài chương (Cõi Trời: 5/10 câu hỏi nằm trong 46 s đầu).
- Nêu tên kinh hoặc luận rõ ràng: Trường A Hàm ×4, Tạp A Hàm, Đế Thích Sở Vấn, Di Lặc Thượng Sanh/Hạ Sanh, Phạm Võng.
- Con số được đặt ở chỗ đáng nhớ: 28 tầng = 6 + 18 + 4; "Đao Lợi nghĩa là 33"; thọ mạng chư thiên.
- Đề Đâu Suất và La Hán kết bằng **CTA bình luận có cấu trúc**: "xin hãy viết Nam Mô Đương Lai Hạ Sanh Di Lặc Tôn Phật
  vào phần bình luận". Đâu Suất có 5,5 bình luận/1k view, cao nhất kênh.
- Ba bài mới nhất (Văn Thù, Phổ Hiền, Ngạ Quỷ) mở bằng **cảnh có nhân vật dựng**: bà nội, bà cụ đi chùa rằm tháng Giêng,
  ký ức bà và mẹ cúng cô hồn. Hai bài này chậm hơn hẳn ở 90 s đầu (147–149 chữ/phút). Cách này vẫn vướng quyết định PO
  07/12, nên mình không học.

**Giọng (ước từ tín hiệu):**
- **Cùng một giọng nam** ở cả 7 bài: F0 trung vị 140–143 Hz, dải p10–p90 là 111–191 Hz (khoảng 9,3 cung).
- Tiếng **mono** hoàn toàn (kênh side bằng 0), giọng **khô**: đuôi tiếng sau câu chỉ cao hơn nền nhạc 1,9 dB trong 60 ms
  đầu. Không có dấu hiệu vang.
- Phổ lời tắt nhanh ở tần số cao: so với 1 kHz là −16 dB ở 4 kHz và −31 dB ở 6,3 kHz. Đây là đặc trưng của TTS lấy mẫu
  16–24 kHz hoặc có lọc thấp. **Chưa nhận ra engine.**
- LUFS rất đều, −14,7 đến −14,8 (cả 7 bài), LRA 3,1–3,8, true peak khoảng −4 dB. Họ chuẩn hoá cố định, chừa headroom.
- Nhịp nghỉ là khác biệt lớn nhất với BUD: cuối câu 1,4–1,9 s, dấu phẩy 0,5 s, quanh mốc chương 2,5–2,8 s. Đó là giọng
  "giảng chậm có thở". Bên BUD là 0,42 s đều mọi câu (`tts.pause`).

**BGM:**
- **Nhạc suốt bài, đúng một khuôn âm sắc ở cả 7 Long và cả 2 Short.** 7 Long có chung các đỉnh phổ 495, 587, 662, 743, 883,
  990, 1.179, 1.319, 1.480 Hz, tức gam ngũ cung Rê (D–E–F♯–A–B) ở quãng 8 thứ 5–6. Short Quán Thế Âm cũng có đúng các
  đỉnh này.
- Đây là nhạc kênh tự làm bằng AI (mô tả ghi rõ), một "chữ ký nhạc" của kênh.
- Năng lượng nhạc: 68% ở 150–500 Hz, 21% ở 500–2.000 Hz, gần như không có gì trên 2 kHz. Nhạc mềm, ấm, không có chuông,
  không có tiếng sáo sáng hay nhạc cụ bộ gõ. Ước đoán là pad hoặc dây kèm giai điệu ngũ cung ở dải sáo trúc hay đàn tranh
  trầm.
- Nhạc dưới lời đều **−18,3 đến −18,8 dB** ở cả 7 bài, đo trong khe lời. Mức nhạc theo từng 30 s giữ ở −31 đến −35 dBFS,
  **không dâng lên ở mốc chương** (chênh 0 dB).
- **Đổi đoạn nhạc khoảng 120 s một lần:**
  - Cõi Trời, La Hán và Phổ Hiền lặp rõ theo chu kỳ 120 s. Văn Thù và 4 Bồ Tát lặp theo chu kỳ 240 s (gấp đôi 120).
  - Độ giống chroma ở độ trễ đó là 0,59–0,66, trong khi trung vị các độ trễ khác là 0,29–0,31.
  - Văn Thù có 19 điểm đổi, cách nhau 118–122 s. Các điểm đổi không bám mốc chương.
  - Đâu Suất và Ngạ Quỷ không có chu kỳ rõ.
- Nhạc mở 3,2–5,3 s trước chữ đầu tiên. Sau chữ cuối còn đúng khoảng 2,7 s nhạc rồi hết.

**SFX:**
- Gần như **không có**: chỉ 1,8–3,5 tiếng gõ/khởi âm mỗi phút trong khe lời, mà phần này có thể chính là nốt nhạc.
- Ở 0/19 lần đổi ảnh có tiếng động (whoosh, chuông). Không có ambience.

**Hình (Phổ Hiền 720p, nhịp đổi ảnh đo trên cả 6 bài có hình):**
- **Mỗi bài chỉ 16–21 ảnh AI cho 19–46 phút** (0,46–0,83 ảnh/phút).
  - Trong 2 phút đầu: 7–10 ảnh, **mỗi ảnh đúng 16,0 s** (Đâu Suất 15,2 s).
  - Từ chương 2 trở đi: **1 ảnh cho mỗi chương** (khoảng 2,5–4'). Ảnh đổi ngay ở mốc chương (58/58 mốc).
- Chuyển cảnh: 100% cắt cứng. Không mờ chồng, không fade đen.
- Chuyển động: chỉ có zoom rất chậm, xen kẽ vào rồi ra (0,04–0,2%/s, khoảng 6% cho mỗi ảnh). Không lia, không clip
  (phần dư sau khi bù zoom ≤ 0,01), không hạt bụi rõ.
- Phổ Hiền 720p: **không có chữ trên hình, không thẻ chương, không phụ đề cứng, không logo.**
  - OCR 460 khung (1 khung/6 s) không ra một cụm chữ đọc được nào. Các "chữ" OCR bắt được đều là vân ảnh.
  - Xem tờ 92 khung cũng xác nhận điều này.
- Kiểu ảnh: tranh Phật giáo Á Đông sáng và mềm (tông kem, vàng, xanh trời; mây xoáy, hào quang vàng, voi trắng); người
  già Việt trong nhà cho cảnh mở. Cõi Trời 144p cùng tông vàng kim rực.
- Heatmap "phát lại nhiều" của Cõi Trời: 8/10 đỉnh nằm trong vòng ≤ 17 s quanh mốc chương (1 ô heatmap rộng 18,7 s). Người
  xem **nhảy theo mục lục chương**. Đỉnh cao nhất là chương "Cung trời Tứ Thiên Vương".

**SEO (khuôn chung):**
- Tiêu đề dạng "Đề: lời hứa | Thế Giới Quan Phật Giáo". Mục "Danh mục" là Education. **Không có tag.**
- Mô tả theo thứ tự:
  1. 2–3 câu tóm tắt dày từ khoá.
  2. Câu niệm danh hiệu hợp đề.
  3. "📿 Nội dung video" gồm 9–11 mốc chương.
  4. "🌸 Xem thêm" với 3–5 link cùng loạt (Ngạ Quỷ dẫn 5 link, có link sang Cõi Trời).
  5. Một câu giới thiệu kênh.
  6. Khai báo "hình AI, giọng tổng hợp, nhạc kênh tự làm".
  7. Shopee.
  8. Câu hồi hướng.
  9. 5 hashtag.

### Thắng và thua trong cùng một loạt: Cõi Trời (168.659 view) với Ngạ Quỷ (109 view)

| | Cõi Trời | Ngạ Quỷ |
|---|---|---|
| Cold open 90 s | Cảnh mời gọi "quý vị", 4 câu hỏi ở 40–45 s, CTA đăng ký ở 62 s | Ký ức "bà, mẹ bưng mâm cúng trước ngõ", câu hỏi ở 3–29 s, CTA ở 66 s, lộ trình ở 90 s |
| Tốc độ, câu, xưng hô | 167 chữ/phút; câu ≤ 6 chữ 2%; "quý vị" 0,6/phút | 175 chữ/phút; câu ≤ 6 chữ 1%; "quý vị" 1,2/phút |
| Mở chương, nối chương, kết | "Kính thưa quý vị" 10/10, câu cầu nối, hồi hướng | Giống hệt (10/10) |
| Giọng, LUFS, nhạc, nghỉ | 143 Hz, −14,8 LUFS, nhạc −18,5 dB, nghỉ cuối câu 1,46 s, ở mốc chương 2,78 s | 142 Hz, −14,7, −18,6 dB, 1,40 s, 2,81 s |
| Hình | 20 ảnh, 16 s × 8 rồi 1 ảnh/chương, cắt cứng, zoom 0,05%/s | 18 ảnh, cùng khuôn, zoom 0,04%/s |
| Mô tả, chương | 11 chương, Xem thêm 3 link | 11 chương, Xem thêm 5 link (nhiều hơn) |
| **Tiêu đề** | Tên nơi + **con số "28 Tầng Trời"** + "Sự Thật Ít Ai Biết" | "Vì Sao **Rằm Tháng 7** Phải Cúng Cô Hồn? Sự Thật Về Cõi Ngạ Quỷ" |
| **Thumbnail** | Cùng khuôn 3 tầng chữ; nền cung trời vàng rực, sáng 80/255, **ấm +42** | Cùng khuôn; nền **đêm xanh, hồn ma**, sáng 72, ấm **+9** |
| **Thời điểm** | 21/11 08:34, **tập 1 của loạt**, một ngày sau bài 4 Bồ Tát 141k (kênh đang có đà) | 28/11 19:00, tập thứ 8 của loạt, **trái mùa**: Rằm tháng 7 âm lịch đã qua khoảng 3 tháng |

**Kết luận:** về **cách làm** (lời, giọng, nhạc, nghỉ, hình, mô tả), hai bài gần như trùng khít, mọi chỉ số chênh ≤ 10%.
Khác biệt nằm ở **đề và đóng gói theo đề**:
- Ngạ Quỷ gắn vào một dịp đã qua (nhu cầu tìm "cúng cô hồn" theo mùa).
- Thumbnail tối và đáng sợ, lệch khỏi gu "vàng rực" của các bài thắng.
- Bài đăng khi đà của kênh đã nguội.

Không thể tách riêng tác động của từng yếu tố (n = 1 cặp), nhưng **không có chỉ số tay nghề nào giải thích được mức chênh
1.500 lần**. Kênh này thắng nhờ đề và đóng gói. Phần tay nghề của họ là một khuôn rẻ, đều, chỉ cần đạt mức "đủ nghe".

### So với BUD Long (Tỳ Lưu Ly): chênh lệch đo được

| | Họ (7 bài) | BUD | Chỗ trong pipeline |
|---|---|---|---|
| Nghỉ cuối câu / ở mốc chương | 1,4–1,9 s / 2,5–2,8 s | 0,42 s đều (đo VAD: 0,50) / không có nghỉ dài riêng | `tts.pause`, `tts.pauses` trong plan |
| Chữ/phút | 158–182 | 199 | `tts.tempo` 0,961; lời |
| Giọng | 1 giọng nam trầm, F0 142 Hz, mono, khô | Nữ Thục Đoan, F0 241 Hz | `tts.voice` (Quang Sơn đang là giọng phụ) |
| LUFS / true peak | −14,8 / −4 dB | −16,0 / **−1,4 dB** | khâu chuẩn hoá cuối (sound) |
| Nhạc dưới lời | −18,5 dB | −24,6 (mốc TTS) / −27,2 (VAD) | `sound.music_gap_db` 18, `ducking_db` 6 |
| Phổ nhạc | 68% ở 150–500 Hz, có giai điệu ngũ cung | **88% dưới 150 Hz** (gen warm/melancholy orch), 4 bài trong 45' | `hf_music` (gen_bud_*) |
| SFX | gần như 0 | foley-v1, mật độ 2/phút | `sound.sfx_density_per_min` |
| Hình | 16–21 ảnh, 16 s rồi 1 ảnh/chương, cắt cứng, zoom chậm, không chữ | 549 cảnh, p50 4,1 s, 31% clip, 7 loại cảnh, thẻ chương | layout, media_mix |
| Mở chương / kết | Câu chào mở chương; câu nối cuối chương; hồi hướng | Cảnh kể nhân vật, câu hỏi hẹn (q1–q3) | `long-script` (agy) |
| Mô tả | Mục lục chương + Xem thêm 3–5 link cùng loạt + niệm danh hiệu | Đã có mục lục chương và link xem tiếp (`chapters()`); chưa có câu niệm danh hiệu, link chưa chọn theo loạt | `tools/publish/upload_long.py` |

## Bóc tách Short (2 bài, bản 1080p)

| | Niệm Quán Thế Âm (`iW40eJ7AO6c`) | Bài Khấn Công Việc (`zwv7JsYrMVs`) |
|---|---|---|
| View / like / bình luận | 80.150 / 778 / 119 | 6.798 / 71 / 4 |
| Đăng | 10/12 20:00 | 15/12 16:30 |
| Độ dài | 10,1 s | 24,1 s |
| Lời đọc | không (phổ chỉ có nhạc) | không |
| Số chữ trên thẻ | **86 chữ** trong 15 dòng | 93 chữ trong 14 dòng |
| Thời gian đọc hết (4 / 3 chữ/s) | 21,5 s / 28,7 s, tức **2,1–2,8 lần độ dài video** | 23,2 s / 31,0 s, tức 1,0–1,3 lần |
| Chữ hiện thế nào | **Cả thẻ hiện ngay từ khung đầu**, không hiện dần (OCR khung 0,5 s và khung cuối ra cùng một văn bản) | Cả thẻ hiện ngay từ đầu; chữ "BÀI KHẤN" có một vệt sáng lướt qua |
| Bố cục | Tượng Quán Âm vẽ ở 1/5 trên, hào quang vàng; tiêu đề serif đậm đen, dòng 2 đỏ có gạch chân; 3 khổ chữ đen, câu điệp "**Đó là Ngài đang ở bên ta.**" in đỏ (2 lần); câu kết niệm danh hiệu; nền sen và nước màu kem pastel | Viền dây lá xanh ở đỉnh; tiêu đề "BÀI KHẤN" đen + "XIN CÔNG VIỆC NHƯ Ý" cam; "BƯỚC 1/2" cam; "(Bắt buộc phải có bước này)" cam; 2/3 trên là chữ, 1/3 dưới là ảnh |
| Chuyển động | Zoom rất chậm cả thẻ (chữ dịch khoảng 3 px trên 480 px trong 10 s), hào quang lấp lánh; 0 cắt cảnh | 1/3 dưới đổi 4 ảnh (Quán Âm, chùa, bàn thờ, đèn dầu) bằng mờ chồng ở 4,4 / 11,4 / 18,4 s (cách 7 s), rồi về lại ảnh Quán Âm đầu để vòng lặp liền; 89% chênh khung nằm ở 3/8 dưới |
| Khung cuối | Giống khung đầu, nên lặp vòng không thấy ngắt | Ảnh Quán Âm giống khung đầu, cũng lặp vòng liền |
| Nhạc | −13,6 LUFS, true peak −1,4 dB, stereo; **cùng các đỉnh ngũ cung Rê như Long** (495, 587, 662, 743, 883, 990, 1.179, 1.324, 1.480 Hz); khoảng 1,6 nốt/s; nhạc nhỏ dần từ giây 8 (−20 rồi −30 dBFS) và tắt hẳn ở giây 10 | −16,3 LUFS, stereo, cùng khuôn ngũ cung; tắt ở giây 21 rồi còn 3 s im |
| SFX | không có | không có |
| Mô tả, CTA | 3 câu dẫn, niệm danh hiệu, khai báo nhạc AI, 3 link Shopee, 5 hashtag; **không có CTA bình luận, không dẫn sang Long** | CTA "Quý vị đang mong công việc thuận lợi điều gì? Viết xuống đây để cùng hồi hướng", dẫn sang Long Văn Thù, 2 link Shopee |

**Giả thuyết "không kịp đọc nên dừng hình hoặc xem lại" được số đo ủng hộ**, nhưng chưa chứng minh được (không có số
lượt lặp):
- Bài thắng cần 2,1–2,8 lần độ dài video mới đọc hết chữ. Đó là 86 chữ đứng yên suốt 10 s, nhạc tắt đúng lúc hết, và khung
  cuối trùng khung đầu nên vòng lặp không lộ chỗ nối.
- Bài thường có lượng chữ đọc vừa đủ trong 24 s, nên không có lực ép xem lại.

Nội dung thẻ thắng là lời an ủi đời thường, không có nguồn kinh. Nếu BUD học khuôn này thì dùng kệ có số kinh (xem đề xuất
Short P0 ở mục 6).

### Việc BUD nên thử (xếp ưu tiên)

1. **P0: Giọng giảng chậm, có thở (bản B của 1 Long).** Nghỉ cuối câu khoảng 1,2–1,5 s, dấu phẩy 0,5 s, quanh mốc chương
   khoảng 2,5 s; nhắm 160–170 chữ/phút (hiện 199).
   - Chỗ sửa: `tts.pause` và `tts.pauses` (theo dấu câu, theo mốc chương), `tts.tempo`.
   - Đo bằng `deep_analyze.py --segments --vad-otsu`: nghỉ cuối câu ≥ 1,2 s, chữ/phút ≤ 175. Thắng/thua xem tỉ lệ còn xem ở
     phút 1 và phút 5 cùng AVD trong Studio, so với 2 Long gần nhất cùng dạng.
   - Không đụng luật kênh. Lưu ý phần này kéo Long dài thêm khoảng 15%.
2. **P0: Chuẩn tiếng: LUFS −14,5 đến −15, true peak ≤ −2 dB, nhạc dưới lời khoảng −18 dB (hiện −24,6 / −27,2).**
   - Chỗ sửa: khâu chuẩn hoá cuối, `sound.music_gap_db` 18 → khoảng 12, `ducking_db`.
   - Đo bằng `deep_analyze`: `ebur128_full` và `music_under_voice_db`. Sau đó soát tai 3 đoạn (mở bài, giữa, mốc chương)
     để lời vẫn rõ.
3. **P1: Nhạc nền có giai điệu, ở dải trung, không dồn bass.**
   - Bên mình 88% năng lượng nhạc nằm dưới 150 Hz; bên họ 68% ở 150–500 Hz, có giai điệu ngũ cung. Làm một "chữ ký nhạc"
     BUD dùng chung cho Long và Short, đổi đoạn khoảng 2 phút một lần.
   - Chỗ sửa: prompt `hf_music` cho `gen_bud_*` (thêm "pentatonic, soft flute/zither melody, no heavy low strings") và bộ
     lọc phổ (tỉ lệ năng lượng 150–2.000 Hz ≥ 0,6).
   - Đo bằng `music_band_share` của `deep_analyze`; giữ hoặc bỏ theo AVD của 2 Long.
4. **P1: A/B giọng nam trầm cho Long dạng giảng.**
   - Cả 7 Long thắng đều dùng một giọng nam F0 khoảng 142 Hz. BUD có sẵn Quang Sơn (đang làm giọng phụ).
   - Thử 1 Long đề "thế giới quan" (P0 mục 6) bằng giọng nam, so tỉ lệ còn xem phút 1 với bản giọng Thục Đoan gần nhất.
   - Chỗ sửa: `tts.voice`. Chưa có bằng chứng giọng nữ thua, nên đây chỉ là thử nghiệm, chưa phải cổng.
5. **P1: Khung lời "giảng có lộ trình" cho đề thế giới quan.**
   - Bố cục: 3–4 câu hỏi lộ trình ở khoảng 40–55 s, CTA nhẹ khoảng 60 s, mỗi chương kết bằng một câu nối báo chương sau,
     một câu móc lại trước chương "đinh", kết bằng tóm tắt, "ngay trong tâm mình" và lời hồi hướng.
   - Giữ ngôi "bạn" theo luật 07/12, không dựng nhân vật.
   - Chỗ sửa: đưa vào **brief** cho agy (skill `long-script`) như gợi ý cách kể, không thành lint (PO 15/12: nghệ thuật hơn
     luật).
   - Đo bằng `script.question_times`, `cta_times`, câu mở và đóng mỗi chương trong `deep_analyze`, kèm heatmap khi có.
6. **P2: Mô tả gom theo loạt.**
   - Thêm câu niệm danh hiệu hợp đề sau đoạn tóm tắt, mục "Xem thêm" 3–5 Long cùng loạt (thay cho link chung), và CTA bình
     luận có cấu trúc ở cuối lời ("viết Nam mô … vào phần bình luận"). Đâu Suất có 5,5 bình luận/1k view so với 1,7 ở Cõi
     Trời.
   - Chỗ sửa: `tools/publish/upload_long.py` (mô tả) và câu cuối lời.
   - Đo: bình luận/1k view và tỉ lệ view từ "video được đề xuất" của các Long cùng loạt.
7. **P2: Thử một bản "nghe là chính" tối giản hình.**
   - Họ thắng với 0,5–0,8 ảnh/phút, cắt cứng, zoom chậm, không chữ, không SFX. BUD dùng 12 cảnh/phút với 31% là clip.
   - Thử 1 Long đêm hoặc giảng: 16 s mỗi ảnh trong 2 phút đầu, sau đó 1 ảnh mỗi 30–60 s, SFX = 0.
   - Chỗ sửa: layout/media_mix (preset mới, thuộc làn thử theo luật thư viện 26/10), `sound.sfx_density_per_min` = 0.
   - Đo: AVD và tỉ lệ còn xem so với bản đầy đủ. Nếu không thua thì đây là cách làm rẻ hơn nhiều để tăng số Long.
8. **P2: Short thẻ dày chữ 10–12 s (nhắc lại đề xuất Short P0, nay có số đo).**
   - Khoảng 80–90 chữ (thời gian đọc gấp 2–3 lần độ dài video), cả thẻ hiện ngay, câu điệp màu đỏ, nhạc tắt đúng giây cuối,
     khung cuối trùng khung đầu, không lời.
   - Kệ có số kinh, nguồn ghi trên thẻ.
   - Chỗ sửa: thiết bị thẻ trong `shorts-studio`.
   - Đo: view sau 72 giờ và APV (> 100% nghĩa là có xem lại) so với Short BUD có lời.

**Không học:** nhân vật dựng ở mở bài (Văn Thù, Phổ Hiền), đề trái mùa, thumbnail tối và đáng sợ, Shopee, bài khấn xin
"bắt buộc phải có bước này".

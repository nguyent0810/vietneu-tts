# CL Long: nghiên cứu viral GH-759 (bổ sung audio, nhịp dựng, lời) – 13/12/2026

Kênh: CL "Into The Killer's Mind" (ngách băng đảng / hội kín "ngoài đời thật", Long 25–40 phút, TTS).
Nền: báo cáo đợt trước (bản nháp cục bộ, không đưa vào repo) (34 video, 12 outlier, 5 video phân tích phong cách). File này CHỈ bổ sung: số đo audio, nhịp/độ dài câu/cách xưng hô đo từ phụ đề, hook nguyên văn đầy đủ, cách kết, và đề xuất thử nghiệm. Nhãn: [ĐO] = đo trực tiếp từ audio/phụ đề/metadata; [SUY LUẬN] = suy ra, chưa thấy trực tiếp.

## 1. Outlier (rút gọn từ báo cáo trước, số liệu metadata đo 13/12/2026) [ĐO]

| # | Video | Kênh (sub) | Views | Tuổi (ngày) | Views/ngày | Views/sub | Dài |
|---|---|---|---|---|---|---|---|
| 1 | QbO6BY0t3xQ "The Real Irish Gang Was Worse Than Gangs of New York" | Mob Files (1,9k) | 304,8k | 122 | 2.498 | 158,7x | 32' |
| 2 | 6xQznAh0RRc "Nhà tù An ninh Nghiêm ngặt nhất Thế giới: CECOT" | Ruhi Cenet VI (39,4k) | 5,35M | 209 | 25.588 | 135,7x | 20' |
| 3 | x-fne9G7CoQ "LÊ THỊ PHƯƠNG MAI..." | Badge Unsealed (5,3k) | 520k | 133 | 3.910 | 98,3x | 53' |
| 4 | 7uhvahwTwYY "Dhurandhar Missed This: The Untold Crimes of Lyari" | Thynk Crime (79,2k) | 2,26M | 365 | 6.196 | 28,6x | 19' |
| 5 | 54kOUl6boPE "How Gen Z Killed the Yakuza" | Louis Zhao (106k) | 1,56M | 608 | 2.563 | 14,7x | 17' |
| 6 | p8Z1obwK5h4 / mk-wG9oZOkw Bích Ngọc | Giang Hồ Ký Sự (15,5k) | 257k / 226k | 304 | 845 / 738 | 16,6x / 14,6x | 109' / 135' |
| 7 | DVU_u68wFCY / 4wHJWlDRVN8 O'Block, Chicago Gang War | Uncovering (401k) | 4,59M / 4,17M | 561 / 409 | 8.187 / 10.185 | 11,5x / 10,4x | 18' / 19' |
| 8 | _6A5i9MTpns "How Al Capone Took Over Chicago at 26 [No AI]" | Explorist (298k) | 1,49M | 80 | 18.571 | 5,0x | 37' |
| 9 | bQzqljjvrQM Trùm XHĐ khử đại ca | MÊ KỲ ÁN (126k) | 1,04M | 824 | 1.258 | 8,2x | 26' |
| 10 | w2zd5C0hnug "Những hội kín bí ẩn và quyền lực nhất thế giới" | Vui Vẻ (1,28M) | 1,11M | 32 | 34.759 | 0,9x (nóng nhất bảng) | 40' |

Danh sách đầy đủ 34 video là dữ liệu thô cục bộ, không đưa vào repo. 6 video đầu có tỉ lệ view/sub ≥14x: kênh bé, tức là thuật toán đẩy theo chủ đề/CTR, không theo uy tín.

## 2. Kịch bản (lời) của top 5 – phân tích từ phụ đề

Chỉ số đo trên toàn phụ đề tự động (câu tách theo dấu câu; phụ đề tự động Việt/Anh có dấu câu hợp lý) [ĐO]:

| Video | Độ dài câu TB (từ) | Trung vị | P90 | Con số / phút | Câu hỏi / 10 phút | Xưng hô |
|---|---|---|---|---|---|---|
| Mob Files (EN, 32') | 12,2 | 10 | 23 | 2,3 | 1,9 | "you" 46 lần / 32 phút; kể ngôi 3; hiếm "I/we" (2/3) |
| Explorist Capone (EN, 37') | 15,7 | 15 | 26 | 1,1 | 0,3 | "you" 16; ngôi 3 gần như thuần; có chèn lời trích/phỏng vấn nhiều giọng (">>") |
| Ruhi Cenet CECOT (VI, 21') | 15,0 | 14 | 26 | 3,3 | 15,8 (nhiều lời phỏng vấn) | "tôi" nhiều (người dẫn hiện trường), "bạn" 19 |
| Badge Unsealed Phương Mai (VI, 53') | 20,4 | 19 | 32 | 2,3 | 0,7 | "ả" xuyên suốt (miệt thị, văn tiểu thuyết); "các bạn" chỉ ở lời cảm ơn cuối |
| Vui Vẻ hội kín (VI, 40') | 27,8 | 25 | 48 | 2,7 | 1,2 | "anh em" 20, "chúng ta", "tôi"; giọng nói chuyện, câu rất dài, nhiều "thì", "ấy", "nhưng mà" |

Nhận xét [SUY LUẬN từ số đo]: không có độ dài câu "chuẩn" chung. Kênh viral bé nhất (Mob Files) có câu ngắn nhất (trung vị 10 từ) và dày chi tiết cảm giác; kênh lớn Vui Vẻ câu dài 2,5 lần nhưng nhờ giọng nói chuyện. Hướng dẫn nội bộ của ta cấm giới hạn độ dài câu (memory feedback-no-sentence-length-cap), nên coi bảng này là mô tả, không phải luật.

### Hook nguyên văn 0–35 giây
- Mob Files [ĐO]: "July 4th, 1857. Independence Day. The rest of America is lighting fireworks, singing songs, celebrating 81 years of freedom. But in Lower Manhattan, on a stretch of cobblestone between Bayard Street and the Bowery, 800 men are trying to kill each other. Brick bats fly from rooftop windows. Paving stones crack skulls open on the street. Knives flash in the gaslight. Pistol shots echo off tenement walls. A man staggers out of the crowd on Chatham Street, his face split open from temple to jaw, and collapses into the mud. Nobody stops to help him." Rồi trích nguyên báo New York Times ("Brick bats, stones, and clubs were flying thickly around from windows in all directions. Wounded men lay on the sidewalks and were trampled about."), rồi con số (8–30 chết, 1.000 bị thương). Nhịp: câu 1–2 từ (ngày), tương phản (pháo hoa vs 800 người giết nhau), 5 câu giác quan ngắn dạng "đạn bắn", 1 trích nguồn.
- Explorist Capone [ĐO]: "Al Capone was one of the most vicious criminals in history. In the roaring 20s, his bootlegging empire generated hundreds of millions of dollars... He owned the city's politicians, its police, and its press... [lời trích phim tài liệu: 'kill and then worry about the consequences'] ... But here's the part of the story most people don't know. Al Capone wasn't hiding." Cấu trúc: xác nhận điều khán giả đã biết (tàn bạo) rồi "phần ít ai biết" = lật.
- CECOT [ĐO]: "Phía sau tôi là nhà tù lớn nhất và nghiêm ngặt nhất thế giới. Nhà tù khổng lồ này có sức chứa lên đến 40.000 người... Anh đã lấy đi mạng sống của bao nhiêu người? Là 5 hay 10? Bao nhiêu? Hơn 50 người... Chào mừng đến với CECOT..." Mở bằng đối thoại hỏi cung thật, con số, rồi "Chào mừng".
- Phương Mai [ĐO]: "Ngày 31 tháng 3 năm 2004 thủ đô Ottawa của Canada chìm trong cái lạnh buốt giá cuối đông. Một chiếc taxi dừng bánh trước căn biệt thự sang trọng khuất sau hàng phong trụi lá. Người phụ nữ vội vã bước xuống, kéo lê chiếc vali vào nhà. Chuyến bay dài hơn 20 tiếng từ Việt Nam khiến mắt ả trũng sâu vì mệt mỏi, tay run lên vì bất an... Chưa đầy 15 phút sau khi ả khóa cửa, tiếng chuông vang lên dồn dập, rồi tiếng đập cửa rầm rầm." Mở thẳng vào khoảnh khắc bị bắt, văn tả cảnh kiểu tiểu thuyết, đặt câu hỏi "sao họ biết ả về?".
- Vui Vẻ [ĐO]: 117 giây đầu KHÔNG có lời (phụ đề chỉ "[âm nhạc]", "[khịt mũi]"); lời bắt đầu ở 117 s: "Nhìn vào title với thumbnail thì chắc là anh em đều biết video này nói về gì rồi. Cơ mà trước khi vào nội dung ý thì chúng ta cần phải làm rõ trước một số điều, đấy là bí ẩn thì nó không đồng nghĩa với quyền lực và ngược lại." (xem mục 3: đây là intro nhạc 2 phút, chỉ kênh 1,28M sub mới đủ khán giả chịu).

### Lời hứa, cấu trúc, nhịp chương
- Mob Files [ĐO từ phụ đề, không chapter]: cold open 60 s → "đây không phải cảnh phim" → hứa "sự thật tệ hơn phim". Thân video đi theo từng băng/chủ đề (Mulberry Boys, quan hệ với chính trị bầu cử), giải thích cơ chế chính trị ("You have to understand how democracy worked in 19th century New York. It did not work the way your civics teacher told you."), mốc "200 trận trong 10 năm". 
- Explorist [ĐO chapter]: 8 chương ở 0:00, 2:37, 6:13, 9:01, 13:33, 21:28, 28:42, 32:44 → mỗi chương 2,6–8 phút, chương dài nhất (Chicago Rise 7:55) là cao trào.
- Vui Vẻ [ĐO chapter]: 10 chương, Illuminati 8'40" (chương dài nhất, mở ngay sau intro), các chương sau 3–5 phút; chương cuối P2 (36'17'') dài ~4 phút có vụ án cụ thể (danh sách 962 người, Roberto Calvi "God Banker" chết dưới cầu Blackfriars).
- Phương Mai [ĐO]: không chapter, 53'; kể ngược sau hook: cô gái vượt biên → trồng cần sa → đế chế → chuyên án 3 nước; con số dày (124 con số trong 53' = 2,3/phút; "190.000 đô la mỗi ngày... 190.000 đô la. Ròng rã mỗi ngày" = nhắc lại con số làm điểm nhấn).

### Cách đưa con số, chuyển cảnh, vòng mở/đóng
- Số: hay gặp nhất là NGÀY CHÍNH XÁC ("Ngày 31 tháng 3 năm 2004", "July 4th, 1857"), rồi con số tiền ("5,9 triệu đô la tiền mặt, 531 kg cần sa, 12 khẩu súng" liệt kê tịch thu), rồi lặp lại con số để nhấn ("190.000 đô la. Ròng rã mỗi ngày") [ĐO].
- Chuyển cảnh: Mob Files dùng "But ..." (34 câu mở bằng But/Then/Now/So); Explorist "So,..."/"But ..." (66); Phương Mai "Nhưng có một chi tiết trớ trêu mà ít ai ngờ tới", "Nhưng có một ranh giới đỏ ..." (cụm "Nhưng + chi tiết ít ai ngờ"); Vui Vẻ "Thế là..." (61 lần) [ĐO].
- Vòng mở: Phương Mai mở bằng "tại sao họ biết?" và đóng ở tiếng còng số 8 ("Câu chuyện kết thúc không bằng những tiếng súng chát chúa hay màn rượt đuổi nghẹt thở. Nó khép lại bằng tiếng còng số 8 lạnh lùng trong một chiều cuối đông tại Ottawa") = đóng đúng cảnh mở (mở: Ottawa cuối đông; đóng: Ottawa chiều cuối đông) [ĐO]. Mob Files đóng bằng luận đề ("In the end, the story always outlives the truth. And the truth is always more dangerous than the story.") rồi CTA + câu hỏi cho comment ("what part of this story surprised you the most?") [ĐO]. Vui Vẻ đóng bằng tổng kết ("mỗi hội một kiểu... Thôi, thật là vui vẻ") + "đăng ký" [ĐO]. CECOT đóng bằng 3 câu hỏi để ngỏ ("Đây có phải là công lý thực sự hay chỉ là cách để kiểm soát sự hỗn loạn?") [ĐO]. Explorist đóng bằng câu "biểu tượng của thời đại" không CTA [ĐO].
- CTA: Mob Files kêu gọi cuối + hỏi comment; Phương Mai cảm ơn + "Hãy nhấn đăng ký"; Vui Vẻ "Đừng quên đăng ký"; CECOT "đăng ký kênh nhé"; Explorist không CTA trong lời (có quảng cáo trong mô tả) [ĐO].

## 3. Audio (đo trên 90 s đầu, 5 video; file đã xoá)

Số đo bằng ffmpeg: ebur128 (LUFS tích hợp, LRA, true peak), silencedetect (ngưỡng −30/−40 dB, ≥0,25 s), volumedetect theo dải tần. Không có stem riêng nên không tách được giọng/nhạc; mô tả "nhạc nền" là [SUY LUẬN] từ dải tần và sàn tiếng ồn.

| Video | LUFS (I) | LRA | True peak | Lặng ≥0,25s @−30dB (tỉ lệ / số lần) | Lặng @−40dB | Tốc độ nói | Dải: thấp(<250Hz) / giữa / cao(>4k) mean dB |
|---|---|---|---|---|---|---|---|
| Mob Files (0–90 s) | −17,5 | 3,7 | −3,5 | 20,8% / 33 | 16% / 29 | ~153 từ/phút (≈210 âm tiết/phút ước) | −25,8 / −22,7 / −35,7 |
| Explorist Capone (0–90 s) | −16,7 | 4,6 | 0,0 | 0% | 0% | ~138 từ/phút | −20,9 / −23,7 / −31,0 |
| CECOT (0–90 s) | −13,7 | 3,2 | +0,1 | 0% | 0% | ~227 âm tiết/phút (kể cả quãng hỏi cung) | −21,6 / −17,9 / −34,1 |
| Phương Mai (0–90 s) | −16,0 | 2,5 | −2,7 | 16,4% / 18 | 0% | ~205 âm tiết/phút (≈210–225 ở 10 phút đầu) | −23,0 / −23,0 / −29,9 |
| Vui Vẻ (0–90 s, chỉ nhạc) | −11,6 | 5,1 | +0,2 | 0,4% | 0% | không lời | −13,1 / −20,4 / −32,7 |
| Vui Vẻ (120–210 s, có lời) | −11,6 | 2,0 | −2,6 | 9,9% / 8 | 9,6% / 8 | ~288–300 âm tiết/phút (phụ đề: 243–333 trong 10 phút đầu) | −17,3 / −17,2 / −34,4 |

Đọc kết quả:
1. Độ to [ĐO]: cả 5 video nằm −11,6 đến −17,5 LUFS, to hơn chuẩn phát YouTube (−14): Vui Vẻ −11,6 (rất to, LRA 2,0 = nén mạnh), CECOT −13,7 (true peak vượt 0), Mob Files −17,5 (êm nhất). Không video nào cho thấy "êm hơn thì thắng".
2. Nhạc nền [SUY LUẬN]: Mob Files có 16% thời gian tắt hẳn dưới −40 dB (29 quãng lặng ≥0,25 s) = nhạc không trải liên tục dưới giọng, nhạc chỉ vào ở các điểm nhấn, giọng nói có quãng ngưng sạch; ngược lại Explorist, CECOT, Vui Vẻ không có quãng tắt hẳn dưới −30 dB = nền nhạc/ambience liên tục. Explorist: mean volume giữ −17,5…−17,6 dB ở 0–30 s (có nhạc + trích dẫn) rồi giảm xuống −20,2…−20,9 dB từ 40 s trở đi cho thấy nhạc rút xuống khi phần giọng dẫn bắt đầu.
3. Dải tần [ĐO → SUY LUẬN]: CECOT dải thấp −21,6 dB so với giữa −17,9 (giọng chiếm, ít bass; hợp ambience nhà tù/vlog); Vui Vẻ phần nhạc thuần có dải thấp −13,1 dB mạnh hơn giữa −20,4 → nhạc dày bass; khi có lời, dải thấp giảm còn −17,3 (nhạc lùi 4 dB so với phần nhạc thuần, cùng độ to tổng −11,6 LUFS do nén).
4. Giọng [SUY LUẬN, không nghe được bằng phổ]: Mob Files/Explorist giọng người thật hoặc TTS rõ chữ tốc độ vừa (138–153 từ/phút, vùng điển hình của documentary); CECOT bản lồng tiếng Việt kèm giọng người dẫn "tôi" (hiện trường); Phương Mai kể chậm, ngắt chặt (nhiều quãng lặng −30 dB) kiểu podcast; Vui Vẻ nói nhanh, giọng "anh em" thân mật. Không có số đo cảm xúc.
5. Vui Vẻ intro 117 s không lời [ĐO: phụ đề trống; đo −11,6 LUFS 90 s đầu nhạc thuần]: kênh 1,28M sub chịu được; với kênh nhỏ (Mob Files, Phương Mai, CECOT) lời bắt đầu ngay giây 0–1 [ĐO].
6. SFX [SUY LUẬN từ phụ đề]: phụ đề không gắn nhãn whoosh/hit trong 4 video; chỉ có nhãn "[music]" (Explorist), "[khịt mũi]" (Vui Vẻ). Không có dữ liệu chắc về SFX.

## 4. Hình và dựng (nhịp cắt)

Không tải video Long (thử tải 30 s 360p: lỗi định dạng ở cả hai video, bỏ qua). Mọi số dưới là [SUY LUẬN] từ phụ đề + chapter + thumbnail đã xem ở đợt trước:
- Mob Files: câu TB 12 từ ≈ 4,7 s mỗi câu; nếu mỗi câu đổi một ảnh tư liệu/hiệu ứng, nhịp cắt ≈ 3–6 s/shot (suy từ nhịp câu, chưa đếm). Nội dung hình: ảnh sepia thật, bản khắc báo (suy từ mô tả và thumbnail).
- Explorist: 8 chương mỗi 2,6–8 phút, câu TB 6,8 s; thumbnail 3D (đã xem) → khả năng cao dựng 3D/đồ hoạ + tư liệu; nhãn "[No AI]" trong tiêu đề.
- Vui Vẻ: 10 chương, hoạt hình 2D + biểu tượng tròn (thumbnail), câu dài 27,8 từ ≈ 9,3 s; intro 2 phút nhạc.
- CECOT/Phương Mai: CECOT = video quay hiện trường thật (người dẫn thật), Phương Mai = ảnh AI/ảnh tư liệu minh hoạ (mô tả báo cáo trước).
- Không thu được: tỉ lệ b-roll/ảnh/đồ hoạ/chữ trên hình, kiểu chuyển cảnh, màu. Nên cần bước xem trực tiếp 2–3 phút giữa video bằng tay (ngoài phạm vi công cụ yt-dlp).

## 5. Đóng gói (bổ sung)
- Tiêu đề [ĐO]: "The Real Irish Gang Was Worse Than Gangs of New York" (so sánh với phim, không có số); "LÊ THỊ PHƯƠNG MAI: Bà trùm gốc Việt cung cấp 16% ma túy Bắc Mỹ... FBI, DEA, Interpol" (tên + số + liên minh cơ quan); "Nhà tù An ninh Nghiêm ngặt nhất Thế giới: CECOT" (so sánh cực: "nhất thế giới"); "How Al Capone Took Over Chicago at 26 [No AI]" (tuổi + nhãn); "Những hội kín bí ẩn và quyền lực nhất thế giới" (danh mục + 2 từ trái nghĩa).
- Mô tả [ĐO]: Mob Files dùng boilerplate chung "Welcome to Mob Files..." (không chi tiết, không chương); Phương Mai có mô tả có cấu trúc ("📖 TỔNG QUAN: ...") kể hành trình, chuyên án, 3 nước; Explorist và Vui Vẻ mở mô tả bằng quảng cáo/đường dẫn tài trợ; Explorist và Vui Vẻ có chapter (YouTube chapters), Mob Files, Phương Mai, CECOT không có.
- Thumbnail: đã mô tả đợt trước (chữ ≤5 từ, vòng khoanh đỏ, lưới biểu tượng; CECOT không chữ).

## 6. Cơ chế chuyển cho CL (đề xuất thử nghiệm để chủ kênh chọn, không phải luật mới)

1. Thử A/B mở đầu: (a) "ngày + giác quan + con số + trích báo" kiểu Mob Files trong 35 s đầu; (b) "kết cục trước" kiểu Phương Mai (mở ở khoảnh khắc bị bắt). Đo AVP 30 s đầu và giữ chân 0:30. [cơ chế từ ĐO, hiệu quả SUY LUẬN]
2. Thử vòng đóng: cuối Long quay lại ĐÚNG khung cảnh/giờ của hook (Ottawa cuối đông; Mob Files đóng bằng luận đề đối lập "câu chuyện sống lâu hơn sự thật"). Đo AVP cuối và comment.
3. Thử nhịp nhạc: quãng tắt nhạc hẳn 0,3–1 s trước con số/chi tiết nặng (Mob Files 16% thời gian < −40 dB) so với nhạc trải liên tục. Cần thử trên 2 Long cùng chủ đề, một biến.
4. Thử xưng hô: Mob Files dùng "you" ≈1,4 lần/phút để kéo người xem vào cơ chế ("You have to understand how democracy worked...") thay vì chỉ kể ngôi 3. Phù hợp memory "Viewer angle" (xưng "bạn").
5. Thử độ to: nhóm viral nằm −11,6…−17,5 LUFS; chọn 2 mức (−14 và −16) cho hai Long cùng chủ đề để xem retention, không đổi cả kênh.

Không nên chép [ĐO/SUY LUẬN]:
- Giọng "ả" miệt thị của Phương Mai và hình AI nhân vật còn sống/đã bị kết án.
- Intro nhạc 117 s của Vui Vẻ (kênh 1,28M sub, không áp dụng được cho kênh nhỏ; kênh bé đều mở lời ở giây 0–1).
- Độ to −11,6 LUFS với LRA 2,0 (nén quá mạnh, true peak vượt 0) và true peak > 0 dBFS của CECOT/Vui Vẻ.
- Nhãn "[No AI]" khi ta dùng ảnh AI.
- Mô tả chứa quảng cáo ở đầu (Explorist, Vui Vẻ) vì đẩy nội dung xuống.

## Giới hạn
- 429 trên phụ đề (chỉ khi xin thêm ngôn ngữ dịch 'vi' cho video EN); không gặp 429 ở metadata/audio.
- Không tải video Long (định dạng 360p theo đoạn lỗi) nên nhịp cắt Long và tỉ lệ b-roll chỉ là suy luận.
- Giọng người thật/TTS và cảm xúc không đo được bằng ffmpeg; SFX chỉ suy từ nhãn phụ đề.
- Số liệu audio là 90 s đầu mỗi video, không đại diện cho toàn bộ video (nhạc có thể đổi theo chương).

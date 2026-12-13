# CK, Short: nghiên cứu video viral (GH-759, 13/12/2026)

Kết luận ngắn: trong ngách "tiền bạc đời thường / cách một nghề kiếm tiền" bằng Short, **không tìm được outlier thật** bằng yt-dlp (không có video Short ngách này vượt 2% sub kênh trừ trường hợp Lóng clip từ Long). Đây là phát hiện cần ghi nhận, không phải thiếu sót: tỉ lệ view/sub của mọi Short đo được đều ≤0,10 (Lóng) hoặc ≤0,02 (UpFlip). Hai điểm tham chiếu dùng được: UpFlip (Short breakdown 7–65 s, số tiền trong tiêu đề) và Finn Tò Mò (kênh 8 sub, làm đúng khuôn "bóc giá vốn" y như CK nhưng 300–1.500 view).
Gắn [ĐO] = số đo trực tiếp; [SUY LUẬN] = suy ra từ dữ liệu gián tiếp. Dữ liệu: metadata từng video (`-j`/`--print`), phụ đề tự động, audio đoạn đầu (đã xoá), 30 s video 144x256 của 2 Short để đếm cắt (đã xoá).

## 1. Danh sách outlier / mẫu tham chiếu (10 video có đủ số)

Tuổi tính đến 13/12/2026. Tab Shorts của Ếch Biết Tuốt, Mr. Finance, Modern MBA, FinanceVero không tồn tại (kênh không làm Short) [ĐO]. Tìm kiếm `#shorts` bằng yt-dlp với 20 truy vấn (tiếng Việt và Anh) chỉ trả kênh bán xe cà phê, nhạc, tin vụn; không có Short nào ngách kiếm tiền >30k view [ĐO].

| # | Video | Kênh (sub) | View | Tuổi (ngày) | View/ngày | View/sub | Dài |
|---|---|---|---|---|---|---|---|
| 1 | Vinfast có thực sự đang làm ăn được không? (ksWH5_b4o0s) | Lóng (487k) | 47.290 | 51 | 927 | 0,097 | 153 s |
| 2 | $1.25M/Month in Sales. Only $125K in Profit. WHY?! (MdKDV2HGmeE) | UpFlip (1,78M) | 31.403 | 8 | 3.925 | 0,018 | 65 s |
| 3 | $55,000 a Month Through Instagram DMs?! (4tQqVrgXWNY) | UpFlip | 27.407 | 28 | 979 | 0,015 | 24 s |
| 4 | A Living vs. a Fortune: The Difference Explained (Obw-fDllpUA) | UpFlip | 26.880 | 7 | 3.840 | 0,015 | 23 s |
| 5 | Người giàu lách thuế như thế nào?? (KwWLg9V4hX0) | Lóng | 25.338 | 456 | 56 | 0,052 | 86 s |
| 6 | Tại sao Vin bị ghét đến vậy?? (Q1urvzspKjA) | Lóng | 23.007 | 466 | 49 | 0,047 | 130 s |
| 7 | Earn $300K a Month From the Most Boring Business on Earth?! (rTlQHFmgADA) | UpFlip | 19.489 | 14 | 1.392 | 0,011 | 26 s |
| 8 | Tiền chảy chỗ trũng?? (X5EOvv1fOSI) | Lóng | 15.285 | 455 | 34 | 0,031 | 80 s |
| 9 | Bắp Rạp Phim 85K Vốn Chỉ 14K?! (eaUYnCtkB6A) | Finn Tò Mò (8) | 1.487 | 3 | 496 | 186 (sub quá nhỏ, vô nghĩa) | 41 s |
| 10 | Buffet 199K Ăn Thả Ga Sao Chủ Quán Vẫn Lãi 100K/Suất?! (euqmTlSAS28) | Finn Tò Mò (8) | 1.286 | 3 | 429 | 161 (vô nghĩa) | 46 s |

Còn trong dữ liệu: Finn Tò Mò Nước ngọt rạp phim (1.340 view, 2 ngày), Ly cà phê 50K vốn 4K (312 view, 5 ngày), Bẫy freeship (323), Labubu (932). Lóng có thêm 20+ Short 3k–25k (dữ liệu thô cục bộ).
[ĐO] toàn bộ cột số. Quan sát [ĐO]: Short có view/sub cao nhất (≥0,03) đều là Lóng, dài 80–153 s (clip đoạn nói từ Long); UpFlip (7–65 s, số tiền lớn trong tiêu đề) chỉ 0,006–0,018 sub nhưng view/ngày cao nhất ở bảng (3.9k/ngày với Short 8 ngày).
Quan sát [SUY LUẬN]: kết quả "mọi Short chỉ 1–10% sub" khớp với ghi chú nội bộ trước đó (Shorts của MIM/CK/CL đứng ở mức ~1k), tức Short trong ngách này thường không vượt được tệp đã đăng ký.

## 2. Lời của top 5 (có phụ đề)

Phụ đề tự động. UpFlip: xin phụ đề tiếng Anh bị 429 nên không có lời UpFlip (chỉ có audio + metadata + đếm cắt); lấy lời của Lóng ×2 và Finn Tò Mò ×3.

### 2.1 Finn Tò Mò, Buffet 199K (hook 0–33 s, 46 s)
Nguyên văn: "Hội bạn thân rủ nhau nhịn đói từ sáng, quyết tâm tối nay đi ăn buffet 199.000đ cho chủ quán lỗ sặc máu. Nhưng khoan đã, bạn có biết tại sao cả trăm người ăn căng bụng mỗi tối mà chuỗi buffet vẫn mở rộng ầm ầm không? Đưa một suất buffet 199.000đ vào máy quét X-quang nhé. Thực tế, khách ăn trung bình chỉ hết khoảng 65.000đ tiền thịt nhập sỉ, 15.000đ tiền tinh bột và rau củ, 20.000đ chi phí điện lạnh và nhân viên tự phục vụ, quán vẫn bỏ túi gọn gần 100.000đ. Nhưng chưa hết đâu ... Soi ngay ba chiếc bẫy kinh điển ở quầy line. Thứ nhất, món rẻ giàu tinh bột ... đặt ngay đầu hàng. Thứ hai, thịt xịn và hải sản luôn giấu tuốt cuối hàng, lại cắt lát mỏng. Thứ ba, kẹp gắp thịt rất nhỏ nhưng muôi múc cơm thì siêu to." [ĐO]
- Cấu trúc [ĐO]: tình huống chung (0–4 s) -> "nhưng khoan đã" -> câu hỏi nghịch lý -> bóc giá vốn bằng 3 con số (65k+15k+20k) -> lãi ~100k -> "nhưng chưa hết" -> 3 bẫy đánh số.
- Xưng "bạn", số đọc nguyên con ("65.000đ"), 215 chữ / 46 s ≈ 269 âm tiết/phút [ĐO]. Chữ "khoan đã" và "máy quét X-quang" lặp ở 2 Short khác của cùng kênh (xem 2.2): [SUY LUẬN] kịch bản khuôn mẫu, có thể do mô hình ngôn ngữ viết.

### 2.2 Finn Tò Mò, Bắp rạp phim 85K (41 s)
Nguyên văn: "Có bao giờ bạn đi xem phim, mua vé hết 75.000đ nhưng ra quầy gọi thêm combo bắp nước thì nhân viên báo giá 149.000đ chưa? Khoan đã, tại sao một hộp bắp rang lại đắt hơn cả tiền xem bom tấn? Cho mình đưa hộp bắp 85.000đ vào máy quét X-quang của phim nhá. Hạt ngô Mỹ cộng dầu bơ và đường chỉ tốn khoảng 6.000đ. Chiếc hộp giấy in đẹp tốn 3.000đ. Tiền điện và nhân công chia ra khoảng 5.000đ. Còn lại tới 71.000đ là lãi gộp. Nghe tới đây, chắc bạn nghĩ rạp chiếu phim đang hút máu khách hàng đúng không? Nhưng khoan đã, sự thật đằng sau sẽ khiến bạn bất ngờ. Nếu chỉ bán mỗi vé xem phim thôi, hầu hết các rạp ... sẽ phá sản ngay lập tức. Chủ rạp cười mỉm nói thật, tôi không kinh doanh chiếu phim đâu, tôi mở tiệm bán bắp nước có gắn thêm cái màn hình siêu to để kéo khách tới đấy." [ĐO]
- Vòng mở/đóng [ĐO]: mở bằng câu hỏi trải nghiệm quen (vé 75k, combo 149k) -> bóc 6k+3k+5k -> đảo chiều bằng câu của "chủ rạp" (câu chốt nghịch lý "tôi mở tiệm bán bắp nước").
- Có hình tượng nhân vật hư cấu "chủ rạp cười mỉm nói thật" [ĐO]; lưu ý luật mình (không persona hư cấu trong Long mới) là luật Long, không áp Short ở đây.

### 2.3 Finn Tò Mò, Nước ngọt rạp phim (29 s)
Nguyên văn đầu: "Vì mỗi khi bạn mua một tờ vé xem phim 100.000đ, hơn một nửa số tiền đó phải chia ngay cho hãng phim và nhà phát hành ... Tiền siro pha máy cộng nước lọc và đá viên chỉ tốn khoảng 3.000đ, bán ra 40.000đ, đạt mức đội giá chạm đỉnh 1.200%." [ĐO] Video này mở thẳng bằng "Vì ..." (không có câu hỏi), là phần 2 của video bắp (nối tiếp): [SUY LUẬN] mở nửa chừng khiến người mới vào không hiểu, 1.340 view chỉ gấp rưỡi video đầu.

### 2.4 Lóng, Người giàu lách thuế (86 s, 25,3k view)
Nguyên văn hook (0–9 s): "Có số liệu chỉ ra là 25 người giàu nhất của nước Mỹ chỉ đóng thuế có 3,4% trong khi người bình thường lại phải đóng thuế cao gấp sáu lần. Và điều hay ho là việc này hoàn toàn hợp pháp." Rồi giải thích bằng chuỗi nguyên nhân: tài sản chỉ bị đánh thuế khi bán -> vay thế chấp tài sản để tiêu -> vay thêm để trả nợ [ĐO]. Câu đổi cảnh: "Thế thì họ làm thế nào để kiếm tiền?" "Nhưng mà đến lúc họ phải trả nợ thì sao?" (hai câu hỏi nối từng bước) [ĐO]. 411 chữ / 86 s ≈ 283 âm tiết/phút [ĐO].

### 2.5 Lóng, Tại sao Vin bị ghét (130 s, 23k view)
Nguyên văn hook (0–14 s): "Người ta hay hỏi là ôi sao Vin to thế, giàu thế, xịn thế mà lại nhiều người ghét thế? Thì tôi nghĩ đây là cái phần mà các bạn hỏng nhất này. Nhưng mà nhớ là bàn cho vui, phân tích cho tỉnh chứ đừng có biến phần comment thành chỗ so găng đấm nhau." [ĐO] Mở bằng câu hỏi gây tranh cãi + disclaimer ngay 14 s đầu, rồi so sánh ("cây to thì hứng gió, nhà to thì cả xóm buôn") [ĐO]. Video dài 130 s đủ để là mini-Long, nên không so được với Short 30–45 s của Finn.

### Điểm chung lời [SUY LUẬN]
1. Hai nhóm: (a) con số quen + "bóc giá vốn" (Finn) dạng 3 khoản + lãi; (b) nghịch lý + chuỗi nguyên nhân (Lóng).
2. Số đầu tiên là con số người xem đã gặp (vé 75k, combo 149k, buffet 199k), không phải số ngành.
3. Có điểm "đảo chiều" ở 40–60% thời lượng ("khoan đã", "nhưng chưa hết").
4. Short không có CTA bằng lời ngoài dòng text trên hình (Finn: "Xem bản full 3 phút trên kênh").

## 3. Audio (đo trên cả đoạn tải được; file đã xoá)

| Video | Dài đo | LUFS | LRA | Lặng ≥0,3 s dưới -30/-50 dB | Tốc độ (âm tiết/phút từ phụ đề) |
|---|---|---|---|---|---|
| Finn buffet (euqm) | 46 s | -15,1 | 1,5 | 0,5 s/1 ; 0 | 269 |
| Finn bắp (eaUY) | 41 s | -15,0 | 1,4 | 0,3 s/1 ; 0 | 269 |
| Finn nước ngọt (uJjm) | 34 s | -14,9 | 1,5 | 1,8 s/1 ; 1,8 s/1 (đoạn cuối) | 285 |
| UpFlip $1.25M (MdKDV) | 65 s | -14,8 | 3,4 | 4,5 s/12 ; 0,7 s/2 | chưa có phụ đề (429) |
| UpFlip Living vs Fortune (Obw) | 23 s | -14,1 | 2,1 | 0 | chưa có phụ đề |
| Lóng thuế (KwWL) | 86 s | -15,0 | 3,8 | 0 | 283 |
| Lóng Vin (Q1ur) | 130 s | -11,2 | 3,5 | 1,5 s/4 ; 0 | 285 |

Diễn giải:
- Độ to [ĐO]: cả 7 video nằm -11 đến -15 LUFS; Short thường đẩy to hơn Long cùng kênh (Lóng Long -19 so với Short -11 đến -15). Finn LRA 1,4–1,5 = nén rất mạnh, âm đều như quảng cáo [ĐO].
- Lặng [ĐO]: gần như không có khoảng lặng; nền (nhạc/ambience) liên tục, nhịp đọc dày không chừa hơi. Chỉ UpFlip có nhịp nghỉ rõ (4,5 s/12 khoảng nghỉ dưới -30 dB trong 65 s ≈ 7%): [SUY LUẬN] có nghỉ giữa các ý khi có người nói và cảnh quay thực.
- Giọng [SUY LUẬN]: Finn có cách đọc đều, không "ờ/ừm", câu mẫu lặp giữa các Short, rất khả năng giọng AI; Lóng người thật nói tự nhiên (có "nhỉ", "nhá", lặp). UpFlip: không xác định được giọng (chưa nghe, chưa có phụ đề); coi là chưa biết.
- Nhạc nền/SFX: không tách được từ file đo; [SUY LUẬN] Short Finn có nền nhạc liên tục (không lặng <-40 dB trong 46 s) và có tiếng "ting" chuyển cảnh nhưng không xác nhận được.

## 4. Hình và dựng

Đếm cắt bằng `ffmpeg scene>0,3` trên 30 s đầu, video 144x256 (chất lượng thấp nhất có sẵn, nên có thể bỏ sót cắt mềm) [ĐO]:
- UpFlip $1.25M: 21 điểm cắt / 30 s ≈ 1,4 s mỗi cảnh; hình toàn cảnh quay thực tế (bếp chiên gà, nhân viên làm việc), không thấy chữ lớn trên khung mẫu 5 giây [ĐO trên 6 khung].
- Finn buffet: 0–3 điểm cắt / 30 s (ngưỡng 0,1 thấy 3 điểm ở 21,8 s và 28,2 s) [ĐO]. Khung lặp 4 vùng cố định [ĐO trên 6 khung]: thanh tiêu đề trên cùng ("BUFFET 199K ĂN THẢ GA?! CHỦ QUÁN VẪN LÃI 100K!" vàng/trắng), khung giữa có nhân vật mèo/cáo hoạt hình + hộp sơ đồ ("GIẢI PHẪU SUẤT BUFFET 199K" với 3 ô giá vốn), phụ đề từng cụm 2–3 từ ngay dưới, thanh CTA xanh dưới cùng "XEM BẢN FULL 3 PHÚT TRÊN KÊNH".
- Khung đầu (giây 0–1) Finn: tiêu đề kèm số đã hiển thị trên đầu video, mascot và câu "ĂN SẬP BUFFET 199K?!" [ĐO].
- Tỉ lệ hình: UpFlip ~100% b-roll thực; Finn ~100% đồ hoạ/mascot, 0% ảnh thật [ĐO trên khung mẫu]. Chữ trên hình: Finn lớn nhất (tiêu đề cố định + phụ đề + CTA, ~25–30% diện tích khung [ƯỚC LƯỢNG]); UpFlip rất ít [ĐO mẫu].
- So với tiêu chí kênh mình: CK Short hiện "so giá 2 mốc" khác hẳn khuôn Finn (bóc giá vốn), và khuôn UpFlip (quay thực) không áp được vì CK không có cảnh quay.

## 5. Đóng gói

Tiêu đề [ĐO]:
- Finn Tò Mò: "<Món quen + giá> <vốn chỉ X>?! <câu hỏi/sốc>! #Shorts #FinnToMo" (Bắp rạp phim 85K vốn chỉ 14K?!; Ly cà phê 50K vốn chỉ 4K?!; Buffet 199K ăn thả ga sao chủ quán vẫn lãi 100K/suất?!). Nhiều dấu ?! và hashtag cuối. Hai video giá thấp hơn đề tài rạp cho 1,3–1,5k view, cà phê chỉ 312: [SUY LUẬN] chủ đề "rạp phim" hợp hơn cà phê vì chưa bão hoà; chưa đủ dữ liệu.
- UpFlip: "$<doanh thu>/month ... Only $<lợi nhuận>. WHY?!" (31k), "$55,000 a Month Through Instagram DMs?!" (27k): luôn một số tiền lớn + dấu ?!.
- Lóng: câu hỏi ngắn kết "??" ("Người giàu lách thuế như thế nào??").
Thumbnail Short: YouTube hiển thị frame; Finn dùng khung 4 vùng có tiêu đề cố định nên frame nào cũng đọc được [SUY LUẬN]. Mô tả: ngắn; Finn gắn hashtag; không có chương.

## 6. Cơ chế chuyển cho CK và điều không nên chép

Đề xuất thử nghiệm, không phải luật [chủ kênh chọn]:
1. Cắt Short từ Long của chính CK (khuôn Lóng Vinfast 47k = 0,097 sub là mức cao nhất đo được): chọn đoạn 80–150 s có nghịch lý + chuỗi nguyên nhân từ video Long đang chạy (ví dụ chiết khấu app giao đồ ăn). Giả thuyết: Short kéo về Long tốt hơn Short rời; chưa có bằng chứng, cần A/B.
2. Một biến thể thử "bóc giá vốn" 3 khoản trong 30–45 s (khuôn Finn: giá bán, giá vốn từng khoản, lãi) với hộp sơ đồ đồ hoạ CK (CK có lợi thế đồ hoạ): đo 24 h vs ngưỡng 1k, chạy 5–6 video một biến số. Lưu ý Finn 8 sub không chứng minh khuôn thắng.
3. Số đầu là con số người xem đã thấy ngoài đời (vé 75k, combo 149k, buffet 199k), không phải số ngành; cùng tinh thần "một con số quen" của dạng "hai thời điểm".
4. Điểm đảo chiều ở 40–60% thời lượng (cụm "nhưng chưa hết", câu chốt từ "chủ rạp") để giữ người xem tới giây 30.
5. Mix: các Short đo được nằm -14 đến -15 LUFS (một Short Lóng -11); đặt -14 và nén nhẹ (LRA ~1,5–3,5) làm mức tham chiếu khi so, không phải ngưỡng.

Không nên chép:
- Khuôn "đưa X vào máy quét X-quang" / "khoan đã" lặp ở nhiều Short của một kênh (Finn): 300–1.500 view/Short, tức khuôn chưa chứng minh được.
- Chữ chiếm khoảng 25–30% khung (Finn) so với trần nội bộ ≤22% chữ trần (CK/MIM floor): không dùng làm mẫu.
- Mở nửa chừng (Finn nước ngọt: "Vì mỗi khi...").
- Disclaimer dài ở 14 s đầu (Lóng Vin).
- Số liệu thương hiệu không nguồn (Finn nêu giá vốn "6.000đ", "65.000đ thịt nhập sỉ" không dẫn nguồn).

## Giới hạn gặp phải
- yt-dlp tìm Short rất kém: 20 truy vấn chỉ ra video không liên quan; `--flat-playlist` trên tab Shorts không trả view nên phải lấy metadata từng video (35 video Lóng/Finn + 12 UpFlip). Tab Shorts của 4/9 kênh thử không tồn tại.
- Phụ đề tiếng Anh bị 429 (UpFlip ×2, Mr. Finance gym, HinExp); đã nghỉ 75 s giữa các lượt như brief, vẫn 429 với tiếng Anh; tiếng Việt không bị chặn. Không có lời của UpFlip.
- Đếm cắt trên video 144x256 chỉ 2 video; Finn chỉ 0–3 cắt/30 s là số tối thiểu.
- Không có kênh Short tiếng Việt về "giá 2 mốc" (khuôn "một con số quen, hai thời điểm" của chính CK) để so; truy vấn "giá 10 năm trước và bây giờ" chỉ ra video giải trí không liên quan.
- Không thể chứng minh nhân quả giữa audio/hình và view; mọi gợi ý là giả thuyết cần A/B.

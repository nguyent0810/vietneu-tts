# Tổng hợp chéo kênh: nghiên cứu viral 6 kênh, Long + Short (#759)

Ngày đo: 13/12/2026. Nguồn: 12 file theo kênh trong cùng thư mục (`cl/`, `mim/`, `ck/`, `bud/`, `fs/`, `vsd/`, mỗi kênh một file `-long` và một file `-short`). Dữ liệu lấy bằng yt-dlp (metadata, phụ đề tự động, đoạn audio ngắn đã xoá sau khi đo) và ffmpeg. Chỉ đọc, không đăng nhập, không đăng.

Nhãn dùng xuyên suốt:
- **[ĐO]**: số đo hoặc câu chữ lấy trực tiếp từ metadata, phụ đề, ffmpeg, khung hình đã xem.
- **[SUY LUẬN]**: suy từ dữ liệu gián tiếp, chưa kiểm chứng nhân quả.

Tài liệu này mô tả và đề xuất. Mọi mục trong phần "Đề xuất thử A/B" là **đề xuất để chủ kênh duyệt**, không phải luật hay cổng mới.

---

## 0. Giới hạn dữ liệu (đọc trước)

1. **MIM thấp hơn tiêu chí của issue.** Phụ đề bị YouTube trả 429 sau khoảng 6 lượt: MIM Long chỉ có lời của 4/6 video đã chọn (thiếu Think Stream, Exploded Works), MIM Short thiếu lời của Doggo Tech. Không tìm được Long hay Short tiếng Việt về everyday tech đạt tỉ lệ view/sub cao trong 12-18 tháng; có thể là khoảng trống thị trường, có thể là hạn chế công cụ tìm kiếm. Chỉ ~20 Short có metadata đầy đủ.
2. **FS Short: "Astro Việt Insights" có thể là kênh của ta.** Khuôn "dừng hình, tra mốc, kiến thức truyền thống để tham khảo" trùng playbook shorts-lookup. Chưa xác minh. Nếu đúng, 75k/41k/32k view của kênh này là dữ liệu kênh mình, không phải bằng chứng đối thủ. Cần chủ kênh xác nhận trước khi dùng làm dẫn chứng.
3. **VSD: sub là sub hiện tại.** Kênh đang lên nhanh nên tỉ lệ view/sub bị thổi phồng (ví dụ 100x+ ở Hồn Thiêng Sử Việt, Sử Việt 360, The Entire War). Nên đọc view/ngày song song với tỉ lệ. Một kênh (CD Media) bị loại vì là kênh đồng sở hữu/reup.
4. **Short rất khó tìm bằng yt-dlp**: tab Shorts không trả view khi liệt kê phẳng, `ytsearch "#shorts"` bị lẫn fan edit, nhạc, quảng cáo. Phải lấy metadata từng video. Hệ quả: CL Short và CK Short không có đủ 8 outlier cùng tiêu chí 12-18 tháng; nhiều outlier tìm được là cũ (tới 8,5 năm), BUD Short và FS Short chỉ có dữ liệu vài tuần.
5. **Hình và dựng đo rất ít**: phần lớn Long không tải được (timeout, 403), nên nhịp cắt Long, tỉ lệ b-roll/đồ hoạ/chữ chủ yếu là [SUY LUẬN] từ thumbnail, chương, nhịp câu. Chỉ một số Short được đếm cắt ở độ phân giải thấp.
6. **Audio**: chỉ đo 90 s đầu (Long) hoặc cả file (Short). Không tách được stem nên tỉ lệ giọng/nhạc, thể loại nhạc, SFX, giọng người hay AI đều là [SUY LUẬN].
7. **Cỡ mẫu nhỏ, không có nhân quả.** Mọi quan sát là tương quan trên vài video mỗi kênh. Một Short lớn trong cùng khuôn đi kèm nhiều Short thất bại (BUD: 3/14 chiếm gần hết view).

---

## 1. Cơ chế dùng chung giữa các kênh

### 1.1 Lời và hook

| # | Cơ chế | Mức | Bằng chứng chính |
|---|---|---|---|
| L1 | **Nghịch lý hoặc "kết cục trước" trong 30-40 s đầu**, rồi hứa rõ sẽ trả lời. Biến thể: "không phải X mà là Y" (FS), "bị gán nhiều nhất, hiểu đúng ít nhất" (VSD), mở từ cái kết rồi hỏi "vì sao" (VSD The Entire War, CL Phương Mai), "chẳng lẽ chủ quán bán rẻ như cho không" (CK). | [ĐO] cấu trúc lặp ở 5/6 kênh; hiệu quả [SUY LUẬN] | CL Mob Files/Phương Mai, CK Ếch (hook ≤43 s, lời hứa trước 0:59), VSD Sử Việt 360/Dấu Ấn, BUD 3c9Z/VeLW (cặp tương phản "người A..., người B..."), FS An Nhiên |
| L2 | **Con số đầu tiên là con số người xem đã gặp ngoài đời** (59k buffet, vé 75k/combo 149k, "40% lúc trưa", năm/ngày chính xác), không phải số ngành. Ngày chính xác mở bài hiệu quả ở CL ("July 4th, 1857", "31/3/2004") và Short tin tức. | [ĐO] mẫu xuất hiện lặp; hiệu quả [SUY LUẬN] | CK Ếch/Finn, MIM Passive Explainer, CL Mob Files, Tuổi Trẻ Short |
| L3 | **Mở thẳng, không chào, không giới thiệu kênh, không CTA sớm** ở kênh nhỏ. Mọi Short top (FS lookup, DKHD, Yakuzapedia) vào ngay năm/lỗi/nghịch lý ở câu 1. Ngoại lệ: kênh rất lớn chịu được intro 117 s (Vui Vẻ) hoặc chào dài (Cát Tường) vì kéo bằng tiêu đề/thumbnail. | [ĐO] | CL, MIM, FS, VSD |
| L4 | **Đảo chiều ở 40-60% thời lượng Short** ("khoan đã", "nhưng chưa hết", "Nhưng đừng lo", câu chốt từ nhân vật) và ở Long là mỗi 40-120 s một "cơ chế/chi phí có tên" (4 trụ cột, 30-30-30-10, buffet = bảo hiểm). | [ĐO] cấu trúc; giữ chân [SUY LUẬN] | CK Finn/Lóng/Ếch, FS amohLoe, MIM DKHD |
| L5 | **Vòng đóng đúng hình/cảnh của hook**: cái thang sân thượng Sài Gòn (VSD), "Ottawa chiều cuối đông" (CL), "Heat" -> "needs less heat" (MIM), "mistake" -> đáp án một từ. | [ĐO] | VSD The Entire War, CL Phương Mai, MIM DKHD |
| L6 | **Kết bằng câu hỏi gắn đời người xem thay vì xin đăng ký**: "Ở quê bạn có tin... không?", "Tell me your percentage by noon", "Which fact blew your mind?", "Bạn nghĩ sao?" (13k bình luận trên 2,27M view). Nhiều Long lớn vẫn kết "đăng ký" ngắn, nên không phải điều kiện thắng. | [ĐO] mẫu; hiệu quả [SUY LUẬN] | FS NzAv, MIM Passive, VSD Hưng Kể/The Entire War |
| L7 | **Độ dài câu và tốc độ đọc KHÔNG có chuẩn chung.** Câu trung vị từ 10 từ (Mob Files) đến 25 từ (Vui Vẻ); tốc độ Long 138-330 âm tiết/phút. Kênh thắng có cả câu ngắn dày chi tiết lẫn câu rất dài giọng nói chuyện. | [ĐO] | CL, CK, VSD, MIM |

### 1.2 Cấu trúc Long

- **Chương rõ, đều, đặt tên bằng danh từ cụ thể** (tên đồ vật, tên cài đặt, tên chi phí), không "Phần 1/2". Có ở MIM (6-9 chương 50-120 s), CK Lóng (13-18 chương 30-90 s), FS NzAv (mỗi chương một đồ vật), CL Explorist (8 chương), VSD kênh EN. [ĐO] chương; giữ chân [SUY LUẬN]. Ngược lại, đối thủ Việt của BUD và VSD thường **không đặt chương** (0 chương ở 4/4 video BUD tiếng Việt) [ĐO], nên đây là khác biệt rẻ để thử.
- **Thời lượng không phải biến quyết định**: outlier nằm ở 8-12 phút (MIM, CK Ếch 9-13 phút), 17-25 phút (VSD EN), 25-50 phút (CL), 45-135 phút (BUD nghe thư giãn), 52-82 phút (VSD Võ Nguyên Giáp). [ĐO]. Chủ đề một-vật-một-cơ-chế hợp 8-13 phút; chuyện dài hợp 25+ phút. [SUY LUẬN].
- **Tiêu đề là truy vấn/lời hứa đã đủ** ở kênh danh mục ("Every Wi-Fi Generation Explained in 8 Minutes" vào thẳng danh sách không hook). Chỉ chạy tốt khi tiêu đề + thumbnail đủ mạnh. [ĐO]/[SUY LUẬN].

### 1.3 Audio

- **Không có mức to "thắng".** Long: -9,6 đến -24,7 LUFS đều có outlier (MIM Byte Sized -21; FS An Nhiên -24,3 vẫn 281k view; VSD Sử Việt 360 -24,7; CL Vui Vẻ -11,6). Short: -9,4 đến -22,1. Hit và flop cùng khuôn BUD cùng -15 LUFS. [ĐO]. Kết luận: độ to không phải biến phân biệt; không nên giải thích view bằng LUFS. [SUY LUẬN từ cỡ mẫu nhỏ, không phải bằng chứng "to hay nhỏ đều được" tuyệt đối].
- **Nền liên tục là phổ biến, quãng im có chủ đích là ngoại lệ.** Đa số video không có quãng <-40 dB (nhạc/ambience phủ liên tục) [ĐO]. Ngoại lệ có thể đáng thử: CL Mob Files tắt hẳn 16% thời gian ở 90 s đầu; FS lookup 10 s có 26-34% lặng ở khung cuối dừng hình (có chủ đích để người xem tự dò bảng). [ĐO] số liệu, [SUY LUẬN] về ý đồ.
- **Peak vượt 0 dBFS khá phổ biến** (DKHD +1,0; CECOT, Vui Vẻ, Capone +0,1 đến +0,3) [ĐO]. Đây là điểm kỹ thuật không nên bắt chước.
- **Giọng**: không đo được người/AI bằng phổ. Suy từ phụ đề: Ếch, Finn, Byte Sized, Astro, Sử Việt 360/Dấu Ấn nhiều khả năng giọng AI hoặc đọc từ script; Lóng, Hi Story, Vật Vờ, Mob Files nói tự nhiên có ngắt ngập, chữ đệm. [SUY LUẬN]. Cả hai nhóm đều có outlier nên giọng AI không phải rào cản [SUY LUẬN].
- **SFX**: gần như không đo được (phụ đề không gắn nhãn whoosh/hit). Không có dữ liệu để kết luận.

### 1.4 Hình và dựng

- **Short: tiêu đề/ý hook có mặt ngay khung 0 bằng chữ lớn** (Hi Story "BÁ KHÍ MẠNH NHẤT LỊCH SỬ", Finn thanh tiêu đề cố định, FS lookup "TAM TAI 2027, VÀO NĂM CUỐI", Tuổi Trẻ "ĐÒI NỢ / ĐÁNH NHẦM CẢ NHÀ HÀNG XÓM"). [ĐO khung hình].
- **Hai cực nhịp cắt Short đều thắng**: gần như không cắt (FS lookup 0 cắt/10 s, BUD một cảnh liền 14 s, Capone một ảnh 21 s) và 3-6 s/cảnh dày (Hi Story 3,4-4,3 s, DKHD 2,7-3,3 s, Yakuzapedia ~2 s). Điểm chung: **trong cả hai cực luôn có một thay đổi nhìn thấy được** (đất khô -> cỏ xanh; ô bảng sáng lần lượt; đồ hoạ số liệu hiện từng phần). Cảnh tĩnh không đổi gì thì thua (BUD UrJM2). [ĐO] cực nhịp; "luôn có thay đổi" [SUY LUẬN từ 3-5 clip].
- **Long**: ảnh/đồ hoạ minh hoạ + mascot hoặc nhân vật (Ếch, Lóng), hoạt hình 2D (Vui Vẻ, NzAv), phim tái hiện AI (HTSV), đồ hoạ phẳng + bản đồ (The Entire War), 3D cắt lớp (Exploded Works). Tỉ lệ định lượng không đo được. [SUY LUẬN].
- **Chữ trên hình Short** dao động từ rất ít (Yakuzapedia, UpFlip) tới 25-60% khung (Finn, FS lookup, Hi Story). Cả hai đều có outlier trong mẫu, nhưng khác thể loại (tra cứu cần chữ). [ĐO ước lượng].

### 1.5 Đóng gói

- **Công thức tiêu đề lặp ở nhiều kênh**: (a) nghịch lý hoặc "vì sao X vẫn Y" + một con số quen (CK "Vì Sao Buffet Viên Chiên Có Thể Bán Rẻ Đến Vậy?" 80,7x; CL "Worse Than Gangs of New York" 158,7x); (b) "chìa khoá người xem + vấn đề" (FS "Năm 2027: tra cứu tuổi phạm Tam Tai"); (c) hứa hành động đo được (MIM "The iPhone Battery Setting Apple Doesn't Tell You About"); (d) "trọn bộ có thứ tự + thời lượng" (MIM Byte Sized "Every X Explained in 8 Minutes", VSD "The ENTIRE History ... in 17 Minutes"); (e) "N sự thật" (VSD GeoMap). [ĐO].
- **Hậu tố cố định tạo nhận diện loạt**: DKHD "(and I respect your time)" xuất hiện ở cả 5 Short trong 25 ngày, 4/5 đạt >400k view. [ĐO]; vai trò nhận diện là [SUY LUẬN].
- **Thumbnail Long**: chữ ≤5-6 từ + một vật/nhân vật + một con số (CK, CL, FS), hoặc lưới danh mục (Byte Sized), hoặc trước-sau (Passive "DO THIS NOW"). BUD đối thủ dùng chữ 8-14 từ nhiều màu; ngoại lệ lớn nhất (Tịnh Quân 185x) không chữ. [ĐO].
- **Mô tả/chương**: kênh nhỏ outlier có chương là chủ yếu ở EN và MIM/CK; mô tả bắt đầu bằng quảng cáo (Explorist, Vui Vẻ, KTTV) khác với mô tả tóm lược lời hứa (Passive, Ếch). [ĐO].

---

## 2. Cái nào chung, cái nào riêng theo kênh

**Chung (xuất hiện ở ≥3 kênh, [ĐO] cấu trúc):** hook nghịch lý/kết cục trước; số quen ở câu đầu; vào thẳng nội dung; đảo chiều giữa chừng; chương danh từ cụ thể; vòng đóng; thay đổi nhìn thấy được trong cảnh; chữ ý hook ở khung đầu của Short; độ to không phân biệt thắng thua.

**Riêng theo kênh:**

| Kênh | Đặc thù thấy trong dữ liệu | Ghi chú |
|---|---|---|
| CL | Ngày chính xác + giác quan + trích báo ở Long; Short thắng là "nghịch lý + cảnh thật của nơi đó" (Yakuzapedia 40,6x) hoặc "nghe giọng thật" (Capone 853x, video cũ 8,5 năm) hoặc tin ngày/cơ quan/con số (Tuổi Trẻ ~1M, kênh 3,2M sub). Dạng "tên + khét tiếng" dài thua (MÊ KỲ ÁN trung vị 5,2k/126k sub). | Short viral trong ngách này rất ít và cũ. |
| MIM | Khuôn "một lỗi + một con số so sánh + một hành động" ở Short (DKHD); Long là "trọn bộ có thứ tự" hoặc "hứa hành động tự kiểm" (Passive). Short How-to (TechSimplify) ổn định 400-800 view/ngày sau 1,5 năm, không đột biến. | Dữ liệu mỏng vì 429. Không có Short/Long tiếng Việt cao tỉ lệ trong 12-18 tháng. |
| CK | Long: giá nhỏ + vốn lớn + "chẳng lẽ"; mỗi chương một "chi phí có tên". Short: không tìm được outlier thật (mọi Short ≤10% sub); cao nhất là clip từ Long (Lóng Vinfast 47k = 0,097 sub). | Kênh Short ngách này gần như không có outlier. Finn Tò Mò (8 sub) chỉ 300-1.500 view dù đúng khuôn "bóc giá vốn". |
| BUD | Long: chuỗi cách ngôn/lời dạy 45-135 phút, hứa thời điểm nghe (sáng, trước ngủ), không chương, không nhân vật; kể truyện nhân quả có cú lật thắng ở kênh nhỏ (Tịnh Quân, Buddhist Insights Journey). Short: cảnh AI không lời 14 s có "chuyển biến thấy được" (PHÁP AN 2,79M) và Short kể nhân quả/đền ơn 30-60 s (1-9M ở kênh 2-90k sub). | Hit/flop cùng khuôn cách nhau 5000 lần: cần lô lớn. |
| FS | Long: nghịch lý "yếu tố âm thầm" + giải khái niệm gốc dài (An Nhiên 60,8x; Kinh Dịch 70,8x); truyện kể ngôi thứ nhất theo mỗi chương một đồ vật (NzAv 9,6x). Short: bảng tra cứu 10 s, 0 cắt, 2 câu (xem mục 0.2). Lô tam tai 2027 đã bão hoà sau tháng 11 (lô tháng 12 chỉ 1-4k). | Mùa vụ mạnh. |
| VSD | Long: neo một nhân vật/sự kiện + câu hỏi nghịch lý, không tóm tắt triều đại; hứa cái kết trước. Short: giai thoại 60-90 s có nhân vật quen + đảo chiều + câu bình chốt (Hi Story 1,2M/39k sub); địa lý và văn học thuần không có đột phá trong mẫu. | Nhiều video thắng dựa vào nhân vật lịch sử nhạy cảm hoặc dựng lại; xem mục 3. |

---

## 3. Không nên chép (tổng hợp, chỉ là khuyến nghị tham khảo)

Danh sách này là điều quan sát được ở đối thủ nhưng chuyển sang kênh mình có rủi ro rõ trong chính dữ liệu hoặc không áp dụng được. Không phải luật mới.

- **Nhân vật còn sống, hoặc tin thời sự về người chưa bị kết án**, và hình AI người còn sống/đã bị kết án (CL Phương Mai, CL Tuổi Trẻ). Chỉ mượn cơ chế câu đầu.
- **Giọng miệt thị/giễu** ("ả", "thiên tài mẽo", từ thô của Hi Story) và tiếng lóng áp lên chiến tranh, người đã khuất.
- **Hình diễn viên phim đóng Phật/nhân vật tôn giáo**, clip tái đăng, video đồng sở hữu/reup (BUD Tịnh Quân, VSD Hưng Kể, CD Media), fan edit phim.
- **Hứa hẹn/doạ**: "giàu nứt vách", "nghiệp chướng tiêu tan/phước báu vô lượng", "tuổi xui nhất/đại nạn", "Lá số miễn phí", "Dương huynh" (FS/BUD).
- **Số liệu thương hiệu hoặc khoa học không nguồn** (Finn, DKHD nếu không dẫn), "sự thật ít người biết" không nguồn, chủ đề "camera đang theo dõi bạn" nếu không có hướng dẫn thật.
- **Persona hư cấu kể như người thật** (FS NzAv: má, ba, nhẫn cưới): chỉ lấy cơ chế "mỗi chương một vật".
- **Mở bằng chào dài, disclaimer dài ở 14-55 s đầu, CTA đăng ký ngay sau lời hứa, quảng cáo/affiliate ở đầu hoặc cuối** (Lóng, Ếch, KTTV, Explorist, Vui Vẻ). Intro nhạc 117 s của Vui Vẻ.
- **Mix kỹ thuật**: -5 đến -10 LUFS ép chặt, true peak >0 dBFS (Capone, Hi Story, DKHD). Không chọn -9,7 hay -24,7 làm mốc.
- **Sao chép nhận diện kênh khác**: tiêu đề y hệt "Cách Một Quán X Kiếm Tiền" (Ếch), hậu tố "and I respect your time" (DKHD), nhãn "[No AI]" khi mình dùng ảnh AI, mascot/khuôn "X-quang... khoan đã" lặp (Finn, 300-1.500 view/Short).
- **Dạng đã thua trong chính dữ liệu**: "tên nhân vật + khét tiếng" dài (CL), đố "X viết tắt của gì" (MIM), Short giảng 50 s (FS), cảnh tĩnh không biến đổi (BUD), Long 49 phút pizza (CK, 0,8x).
- **Suy diễn từ một video lớn**: DKHD 8,4M (4 video còn lại 270k-2,5M), Daniel Brooks 2,89M trên kênh 262 sub (chủ đề scam bắt trend), kênh 2,7M sub (KTTV) thắng nhờ sẵn tệp.

---

## 4. Đề xuất thử A/B (PROPOSALS cho chủ kênh duyệt)

Mỗi đề xuất đổi **một biến**, giữ nguyên chủ đề/giọng/thumbnail ngoài biến đó khi có thể. Ngưỡng nêu dưới đây là gợi ý để chủ kênh chỉnh, không phải cổng. Chỉ chạy khi chủ kênh chọn. Với Short, "24h" nghĩa là số view sau 24 giờ; ngưỡng tham chiếu 1k lấy từ Shorts lab 10/12. Với Long, đo CTR, AVP (tỉ lệ xem trung bình) và giữ chân tại 0:30; cần cùng chủ đề/khung giờ đăng giữa hai nhánh.

### CL (băng đảng, hội kín)

| ID | Biến duy nhất | Nhánh A / B | Chỉ số | Ngưỡng gợi ý |
|---|---|---|---|---|
| CL-1 | Kiểu mở Long 35 s đầu | A: "ngày chính xác + 5 câu giác quan ngắn + trích báo" (Mob Files); B: "mở khoảnh khắc kết cục rồi hỏi vì sao" (Phương Mai) | Giữ chân 0:30 và AVP 30 s đầu | Chênh ≥5 điểm % giữ chân mới coi là khác |
| CL-2 | Vòng đóng Long | Có / không quay lại đúng cảnh-giờ của hook ở phút cuối (2 Long cùng chủ đề) | AVP 2 phút cuối, số bình luận | Chênh AVP ≥3 điểm % |
| CL-3 | Độ dài Short "nghịch lý + cảnh thật" | 3 Short 15-25 s vs 3 Short 45-60 s cùng chủ đề (ví dụ nghịch lý có thật của một địa điểm công khai, dùng ảnh/clip Commons/stock) | View 24h, rewatch | Trung vị 24h ≥1k |

### MIM (everyday tech)

| ID | Biến duy nhất | Nhánh A / B | Chỉ số | Ngưỡng gợi ý |
|---|---|---|---|---|
| MIM-1 | Khuôn lời Short | A: khuôn hiện tại "Vì sao [đồ quen]..." (~900 view/24h); B: "một lỗi + đáp án một từ ở giây ~4 + 2 cặp số so sánh có nguồn + một hành động" (DKHD), 5 Short mỗi nhánh cùng chủ đề pin/nhiệt/wifi/OTP | View 24h | B trung vị ≥1,5x A |
| MIM-2 | Khuôn Long | "Mọi đời [Wi-Fi/USB/cổng sạc/mạng di động] trong N phút", 8-12 phút, 6-9 chương, 3 video, so với Long 15-20 phút hiện tại (CTR 1,2%) | CTR, AVP | CTR ≥ mức hiện tại và AVP không thấp hơn |
| MIM-3 | Thumbnail Long | Chữ vs "con số vô lý" (kiểu "FAKE 100 vs REAL 107") cùng video (Test & Compare) | CTR | Chênh CTR ≥0,3 điểm % |

### CK (cách X kiếm tiền)

| ID | Biến duy nhất | Nhánh A / B | Chỉ số | Ngưỡng gợi ý |
|---|---|---|---|---|
| CK-1 | Tiêu đề Long (cùng video, cùng thumbnail giá) | A: tiêu đề hiện tại; B: "Vì sao <món/dịch vụ quen> bán được giá <số> mà vẫn lời?" | CTR (Test & Compare) | B ≥ A +0,3 điểm % trên đủ lượt hiển thị |
| CK-2 | Cấu trúc 40 s đầu Long | A: hook hiện tại; B: "giá nhỏ + vốn lớn + câu hoà vốn + lời hứa trước 0:50" | Giữ chân 0:30, AVP | Chênh ≥5 điểm % giữ chân |
| CK-3 | Nguồn Short | A: Short 80-150 s cắt từ Long của ta (đoạn nghịch lý + chuỗi nguyên nhân, ví dụ chiết khấu app giao đồ ăn); B: Short rời "bóc giá vốn 3 khoản" 30-45 s (đồ hoạ CK); 5 video mỗi nhánh | View 24h, lượt bấm sang Long qua liên kết liên quan | Trung vị 24h ≥1k hoặc ≥0,05 sub; chuyển sang Long >0 |

### BUD (Phật giáo)

| ID | Biến duy nhất | Nhánh A / B | Chỉ số | Ngưỡng gợi ý |
|---|---|---|---|---|
| BUD-1 | Chương | Long hiện hành có / không chương YouTube (chủ đề tương đương, tên chương danh từ) | AVP, thời gian xem | Chênh AVP ≥3 điểm % |
| BUD-2 | Hook Long | A: giới thiệu chủ đề; B: cặp tương phản về người xem ("người A thấy..., người B lại...") trả lời trong ≤20 s | Giữ chân 0:30 | Chênh ≥5 điểm % |
| BUD-3 | Thời điểm trong tiêu đề | "...nghe vào buổi sáng" / "trước khi ngủ" vs tiêu đề thường, cùng nội dung | CTR, view 7 ngày | Chênh CTR ≥0,3 điểm % |
| BUD-4 | Dạng Short | Một cảnh liền 12-15 s có chuyển biến nhìn thấy (khô -> xanh) không lời vs Short lookup hiện tại; lô ≥10 clip (hit/flop cách nhau rất xa), công khai AI trong mô tả, đối chiếu nguồn kinh | View 24h, rewatch | Tỉ lệ clip ≥1k/24h; dự kiến thấp (~20%), đo trên cả lô |

### FS (phong thuỷ, tử vi)

| ID | Biến duy nhất | Nhánh A / B | Chỉ số | Ngưỡng gợi ý |
|---|---|---|---|---|
| FS-1 | Dạng tiêu đề + câu mở Long | A: "con số + tuổi/ngày"; B: nghịch lý "không phải X mà là Y" (ví dụ năm cuối Tam Tai lại nhẹ nhất) | CTR, giữ chân 0:30 | Chênh CTR ≥0,3 điểm % |
| FS-2 | Kết Long | Câu hỏi gắn đời người xem vs "đăng ký" ngắn | Số bình luận/1k view, AVP cuối | Chênh số bình luận ≥2x |
| FS-3 | Short lookup: đổi mốc, giữ khuôn | "Cùng bảng, đổi chìa khoá": Kim Lâu/Hoang Ốc, tuổi hợp làm nhà tháng Chạp, ngày 23 tháng Chạp, vs chủ đề Tam Tai đã bão hoà | View 24h | Trung vị 24h ≥1k |
| FS-4 | Hook Short | Thêm cú lật trấn an "Nhưng đừng lo" và 3 mốc có tên (khởi/trọng/phục tai) cho bản 30-40 s so bản 10 s hiện tại | View 24h, rewatch | B trung vị ≥1,5x A |

Lưu ý chung cho FS-3/FS-4: trước khi dùng số liệu Astro Việt Insights làm "cơ sở ngoài", cần chủ kênh xác nhận kênh này có phải của mình hay không (mục 0.2).

### VSD (Văn Sử Địa)

| ID | Biến duy nhất | Nhánh A / B | Chỉ số | Ngưỡng gợi ý |
|---|---|---|---|---|
| VSD-1 | Cách mở Long (2 Long cùng chủ đề) | A: tóm tắt/giới thiệu; B: nghịch lý "bị gán nhiều nhất, hiểu đúng ít nhất" hoặc mở từ kết thúc rồi hỏi vì sao | Giữ chân 0:30, AVP | Chênh ≥5 điểm % giữ chân |
| VSD-2 | Hứa cái kết + vòng đóng | Có / không hứa cái kết ở 40-60 s và quay lại hình ảnh mở ở phút cuối | AVP nửa sau video | Chênh ≥3 điểm % |
| VSD-3 | Title card ở khung 0 của Short | Cùng nội dung giai thoại 60-90 s có gắn nguồn: có vs không có chữ hook lớn ở khung 0 (2 Short) | View 24h, tỉ lệ vuốt đi trong 3 s đầu nếu có | B trung vị ≥1,5x A |
| VSD-4 | Khoảng thở sau mốc đảo chiều | Short có vs không quãng ngắt 0,3-0,5 s sau điểm đảo chiều (mọi video đo được đều 0 quãng lặng >0,3 s) | Rewatch, AVP | Chênh AVP ≥3 điểm % |

### Gợi ý xếp thứ tự để chủ kênh chọn (không bắt buộc)

1. Thử rẻ, không cần dựng mới, đo được qua Test & Compare hoặc tiêu đề: CK-1, MIM-3, BUD-3, FS-1.
2. Thử cần dựng một-hai video: CL-1, VSD-1, BUD-2, CK-2.
3. Thử Short cần lô 5-10 clip: MIM-1, CK-3, BUD-4, FS-3, VSD-3.

---

## 5. Việc còn thiếu nếu muốn kết luận chắc hơn

- Xem tay 2-3 phút giữa một số Long để đo nhịp cắt, tỉ lệ b-roll/đồ hoạ/chữ (công cụ không tải được).
- Lấy lại phụ đề MIM Long còn thiếu và Doggo Tech khi hết giới hạn 429, rồi bổ sung MIM Short tiếng Việt nếu tìm được.
- Lấy phụ đề tiếng Việt của 5 Short BUD lớn (phụ lục BUD Short) và phân tích lời/audio.
- Xác minh "Astro Việt Insights" có phải kênh của mình.
- Với VSD, lặp lại đo tỉ lệ view/sub theo sub tại thời điểm đăng nếu có nguồn.

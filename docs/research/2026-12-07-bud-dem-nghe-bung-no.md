# BUD · Đêm nghe có thể bùng nổ: bản đồ đối thủ, cách YouTube đề xuất, 4 khuôn đột phá, kế hoạch thử tới 31/01/2027

Ngày: 07/12/2026 · Loại: nghiên cứu chỉ đọc · Kênh: BUD (Phật giáo)

> Repo công khai. Số của đối thủ là số công khai (YouTube Data API, ngày 07/12/2026). Số riêng của kênh mình chỉ ghi định tính hoặc tỷ lệ.
> Cái gì chưa kiểm được thì ghi **UNKNOWN**.

## 0. Tóm tắt

- PO đã thấy ở FS: kênh vào được YPP khi có vài video nổ. Dữ liệu ngách nghe ngủ Phật giáo cho thấy điều tương tự. **Kênh nhỏ vẫn nổ được.**
  Các kênh chỉ có 4, 7 hay 13 video vẫn có video 0,5–1,2 triệu view (tỷ lệ view/sub 40–130).
  Một video nổ 200 nghìn view, mỗi view nghe trung bình 20 phút, đã cho khoảng 66 nghìn giờ. Con số đó gấp nhiều lần mốc 4.000 giờ.
  Muốn đạt mốc trước 31/01, cần **một vài cú nổ**. Mười sáu video trung bình thì không đủ.
- Có ba nhóm thắng. Một là **mốc giờ trong đêm** ("thức giấc lúc 2h–3h sáng", "4 giờ sáng"). Hai là **nỗi khổ nói thành một câu** ("Miệng bớt nói, tâm bớt khổ"). Ba là **nghi thức mỗi tối** ("Nằm nghe pháp mỗi tối", "Mỗi đêm nghe pháp").
  Độ dài 80–150 phút. Thumbnail gần như đồng phục: tượng Phật vàng phát sáng và 2–3 dòng chữ to.
- Mình không nên chép cách hứa "10 phút ngủ ngon", "hết bệnh hết khổ" của đối thủ. Video dài 2–5 giờ mà ghi 10 phút là gây hiểu lầm, còn "hết bệnh" là lời hứa y khoa. Mình thắng bằng câu chuyện kinh có số hiệu, kể cho tai.
- Ba khuôn nên làm, theo thứ tự: **(F2) Thức giấc giữa đêm**, **(F3) Nằm nghe mỗi tối · Đêm thứ N**, **(F1) Một truyện kinh kể trọn đêm**. Khuôn thứ tư (F4, dẫn thiền rồi lặng dần) chỉ làm bổ sung.
- Video nên làm đầu tiên: **"Thức Giấc Lúc 2–3 Giờ Sáng? Nằm Yên Nghe Chuyện Đức Phật Ngủ Ngon Giữa Đêm Đông Giá Rét"**. Neo kinh là AN 3.35 Hatthaka (đã đối chiếu `hf_sutta.py an3.35`), cộng SN 36.6 Mũi Tên và AN 11.15 Lợi ích của tâm từ. Dài 120 phút.

## 1. Bản đồ bùng nổ

Nguồn: `hf_trends.py bud` (chạy 07/12, bản báo cáo ở `output/cl_staging/briefs/bud_trends.md`). Thêm 8 lần `search.list` riêng cho nghe ngủ, mỗi lần 50 kết quả, video "long", 365 ngày, xếp theo view, vùng VN, tiếng Việt.
Các từ khoá: "phật pháp nghe để ngủ", "lời phật dạy nghe trước khi ngủ", "nghe kinh dễ ngủ", "truyện phật giáo nghe để ngủ", "lời phật dạy mỗi đêm", "nghe pháp ngủ ngon buông bỏ phiền não", "kể chuyện phật giáo nghe ban đêm", "thiền ngủ sâu phật".
Được 234 video và 135 kênh. Tốn khoảng 850 đơn vị API (hf_trends khoảng 40, tìm kiếm 800, videos/channels khoảng 10).

Cách đọc bảng:
- **Tỷ lệ** = view ÷ số sub *hiện tại*. Sub hiện tại đã gồm số sub mà chính video nổ kéo về, nên tỷ lệ thật lúc nổ còn cao hơn.
- **Giờ VN** là giờ đăng (UTC+7).
- Cột thumbnail ghi tóm tắt sau khi xem ảnh `mqdefault` của từng video.

| # | Tiêu đề | Kênh (sub, số video) | Phút | Tuổi (ngày) | View | View/ngày | Tỷ lệ | Giờ VN | id |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Miệng Bớt Nói, Tâm Bớt Khổ - BỚT LỜI SẼ BỚT NGHIỆP \| PHẬT DẠY HAY MỖI NGÀY | Phật Pháp Bình An (12k, 128) | 90 | 124 | 1,22M | 9.817 | 106 | 11h | `MRv1QAT9_o8` |
| 2 | Chỉ Một Câu Niệm Phật Lúc 4 Giờ Sáng – Giúp Tâm An, Thoát Khổ, Đời Thêm Bình Yên | Tịnh Tâm Nghe Pháp (24k, 202) | 101 | 147 | 1,19M | 8.091 | 49 | 19h | `Q4rCltUPbP4` |
| 3 | Vì Sao Bạn Hay Thức Giấc Lúc 2h-3h Sáng? \| Niệm Phật | Niệm Phật Bình An (22k, **7**) | 80 | 157 | 908k | 5.786 | 41 | 11h | `zv6frXpoc-w` |
| 4 | Nằm Nghe Pháp Mỗi Tối – Thói Quen Nhỏ Giúp Tâm An, Hướng Về Điều Thiện Lành | Bước Chân Tỉnh Thức (5k, **13**) | 114 | 76 | 507k | 6.695 | 112 | 19h | `2NTCpoRWWUw` |
| 5 | Khó Ngủ Hãy Nghe Phật Dạy – 10 Phút Giúp Tâm An, Ngủ Ngon Cả Đêm | Tỉnh Thức Giữa Nhân Gian (0,9k, kênh mở 10/2026) | 136 | **8** | 57k | 7.381 | 65 | 18h | `emLdlk69Tsw` |
| 6 | NGHE PHÁP TRƯỚC KHI NGỦ, CÀNG NGHE CÀNG THẤU BUÔNG GÁNH NẶNG TRONG LÒNG NGỦ NGON | Tịnh Tâm Nghe Pháp - Mỗi Ngày (12k, 186) | 105 | **7** | 55k | 8.277 | 4 | 19h | `a487CXuUMV0` |
| 7 | Nghe Trước Khi Ngủ Để Tâm An, Hết Mất Ngủ & Chữa Lành Phiền Não \| Lời Phật Dạy | Gieo Mầm Phước Báu (9k, 31) | 151 | 218 | 1,15M | 5.265 | 131 | 19h | `_GQ_89EqBcs` |
| 8 | Nghe 15 Phút Trước Khi Ngủ – Lời Phật Dạy Xoa Dịu Lo Âu, Đưa Bạn Vào Giấc Ngủ | Tinh Hoa Phật Pháp (8k, **4**) | 113 | 97 | 479k | 4.924 | 61 | 05h | `oapLvP2ZU18` |
| 9 | LỜI PHẬT DẠY Đừng Bận Lòng Với Những Gì Không Như Ý... | Tịnh Tâm Nghe Pháp (24k, 202) | 86 | 126 | 891k | 7.075 | 37 | 11h | `MAUTcJMEroE` |
| 10 | LỜI PHẬT DẠY: SỐ PHẬN LÀ DO NGHIỆP TẠO RA – Nghe 1 Lần Để Thức Tỉnh Cả Đời | Phật Pháp Linh Ứng (156k, 408) | 124 | 208 | 1,26M | 6.089 | 8 | 19h | `prIAtynu7tk` |
| 11 | Mỗi Đêm Nghe 15 Phút Lời Phật Dạy – Ngủ Ngon, Tâm An Lạc, Hết Bệnh Hết Khổ | Audio Lời Phật Dạy (53k, 24) | 302 | 321 | 1,51M | 4.706 | 28 | 00h | `jbNAhRulWSU` |
| 12 | Đêm Khó Ngủ Nghe Thầy Giảng "TẦM 10 PHÚT" Thân Tâm AN LẠC HẾT KHỔ NGỦ NGON NGAY | Audio Lời Phật Dạy (53k, 24) | 302 | 364 | 1,69M | 4.646 | 32 | 00h | `xiNW3mYusT4` |
| 13 | PHẬT DẠY: Mỗi Đêm Nghe Pháp - Niệm Phật Trước Khi Ngủ, Đón Phước Lành Mỗi Ngày... | Tịnh Tâm Nghe Pháp - Mỗi Ngày (12k, 186) | 126 | 78 | 355k | 4.568 | 29 | 19h | `bzBtPsMG388` |
| 14 | Sau Một Ngày Mệt Mỏi, Nghe Phật Pháp 10 Phút – Buông Bỏ Lo Nghĩ, Ngủ Ngon Hơn | Minh Triết Phật Đà (31k, 465) | 74 | 91 | 412k | 4.546 | 13 | 19h | `WPIEHePTyjg` |
| 15 | Phật Dạy: Nghe 15 Phút Trước Khi Ngủ \| Bao Nhiêu Phiền Não Tự Tan Biến | Pháp Âm Diệu Kỳ (6k, 109) | 135 | 360 | 1,02M | 2.832 | 173 | 19h | `BLhfYJ8gsVQ` |
| 16 | Đêm Khó Ngủ Nghe Kinh Cầu An Phật Bồ Tát Đến Gia Hộ Tài Lộc Ào Ào Tới... | Sống an lạc và tỉnh thức (3k, 24) | 211 | 110 | 507k | 4.627 | 161 | 20h | `47EizhWK2QE` |
| 17 | Ở ĐỜI NGƯỜI CÓ TÂM, SẼ CÓ TẤT CẢ - CỨ SỐNG THIỆN LÀNH PHƯỚC TỰ TÌM ĐẾN | Chánh Niệm Mỗi Ngày (40k, 48) | 170 | 210 | 958k | 4.570 | 24 | 19h | `Q-5UhzglY5g` |
| 18 | Dù Người Đời Không Thương… Nhưng Trời Thương! 10 CÂU CHUYỆN NHÂN QUẢ BÁO ỨNG RỢN NGƯỜI | Kể Chuyện Báo Ứng (4k, 71) | 91 | 356 | 1,04M | 2.932 | 264 | 19h | `Mvy-8OdoZ5A` |
| 19 | 10 Câu Chuyện Nhân Quả: Kiếp Trước Nợ Gì, Kiếp Này Trả Đó – Không Nghe Uổng Một Kiếp Người! | Báo Ứng Hiện Đời (24k, 970) | 244 | 252 | 908k | 3.605 | 38 | 15h | `K7LILlf3lIs` |
| 20 | 8 Chuyện Nhân Quả Phật Giáo Có Thật 100% Tại Việt Nam... | Nhân Quả Ba Đời (6k, 285) | 133 | 324 | 781k | 2.406 | 138 | 01h | `Vii3D23qX_g` |
| 21 | CUỘC ĐỜI ĐỨC PHẬT FULL - Audio Diệu Pháp Âm | Giai Thoại Việt (1k, 169) | 129 | 284 | 203k | 717 | 152 | 13h | `FUE6C7EU-AU` |
| 22 | 1.080 LẦN NAM MÔ A DI ĐÀ PHẬT (150 PHÚT) Buông Hết Muộn Phiền... | Cõi Sen An Lành (3k, 184) | 147 | 64 | 313k | 4.920 | 99 | 21h | `MwghPSqQb7w` |
| 23 | Mẹ Bầu Nghe Kinh Địa Tạng Mỗi Ngày \| Cầu Bình An Cho Mẹ Và Bé | Pháp Âm Tịnh Độ (1k, 261) | 116 | 175 | 299k | 1.703 | 206 | 00h | `9T3Oj79EmT0` |
| 24 | Nhạc Thiền Buông Bỏ Phiền Muộn – Tâm An, Lòng Nhẹ, Ngủ Bình Yên | Tâm An giữa đời thường (3k, 68) | 148 | 153 | 1,16M | 7.549 | 332 | 04h | `NxkkykOfGvI` |
| 25 | Nhạc Thiền Tĩnh Tâm \| An Tĩnh Giữa Dòng Đời, Giúp Bạn Buông Bỏ Muộn Phiền | Phật Pháp Nhiệm Màu Audio (7k, 159) | 50 | 284 | 3,75M | 13.233 | 512 | 18h | `lmYlOxyOESw` |
| 26 | [TUYỆT PHẨM] Vô Ưu Tịnh Độ – Nhạc Thiền Không Lời Thanh Tịnh | ZenMusics (11k, 109) | 86 | 117 | 1,18M | 10.156 | 111 | 19h | `bvDTD0YAxOY` |

Thêm hai video từ `hf_trends.py bud`, thuộc nhóm đối thủ chung. Cả hai không phải nghe ngủ thuần.
- "Lời Phật Dạy Sâu Sắc: Đừng Tranh Cãi Với Người Chẳng Đáng – Hãy Im Lặng Để Trời Xanh…" (An Nhiên Phật Pháp, 95 phút, 134k, 6.675/ngày, tỷ lệ 11).
- "Người không thuộc nổi bài kệ ngắn, sau thành bậc thông tuệ | Phim truyện tiền thân" (Quang Vô Sắc TV, 56 phút, 165k, tỷ lệ 31). Đây là truyện Tiền Thân, khuôn gần với F1.

**Thumbnail (đã xem ảnh của #1–20 và #22–26):**
- Phần lớn video nhóm lời dạy (#1, 2, 4–17) dùng tượng hay tranh Đức Phật vàng phát sáng ở một bên khung, nền ấm có sen hoặc đèn. Chữ chiếm 50–70% khung, 2–4 dòng, 6–14 chữ, màu đỏ, vàng, xanh có viền trắng, kiểu poster.
  Riêng #13 có thêm người đang ngủ trên giường. Hình ảnh đó báo ngay công dụng của video.
- Nhóm truyện nhân quả (#18–20) dùng tranh minh hoạ hoạt hình có người già hoặc nhà sư trong làng quê. Chữ là con số kèm cụm "chuyện nhân quả".
- #21 là tranh sơn dầu Đức Phật dưới cội, chữ "Cuộc đời Đức Phật Thích Ca".
- Nhóm nhạc thiền nổ tỷ lệ cao nhất lại **ít chữ, tông tối, êm**. #26 nền rừng xanh đen, chữ thư pháp "Vô Ưu Tịnh Độ". #24 vườn thiền đá, tượng nhỏ, chữ thư pháp. Kiểu này gần với tông của BUD.

**Công thức tiêu đề (đếm trên 60 video nghe ngủ có view/ngày cao nhất):**
- Có chữ "ngủ": 24/60. Trong đó "trước khi ngủ" 10/60.
- Có "đêm", "mỗi tối", "mỗi đêm": 9/60. Có "tâm an": 16/60. Có "buông": 14/60. Có "Phật dạy" hay "lời Phật": 13/60.
- Có "10 phút" hay "15 phút" dù video dài 74–302 phút: 7/60.
- 28/60 tiêu đề dùng dấu "|" để nối tên kênh hay tên series.

## 2. Cái gì thắng

**Loại nội dung (trung vị trên 177 video ≥ 50 phút có từ khoá Phật giáo):**

| Loại | Số video | View/ngày trung vị | Phút trung vị | Tỷ lệ view/sub trung vị |
|---|---|---|---|---|
| Lời dạy đọc liền (pháp thoại, "lời Phật dạy") | 93 | 1.387 | 125 | 8 |
| Nhạc thiền, thần chú, niệm danh hiệu | 55 | 2.050 | 82 | 50 |
| Kinh hoặc tụng | 8 | 1.336 | 110 | 64 |
| Truyện (nhân quả, cuộc đời Đức Phật) | 21 | 503 | 117 | 6 |

Đọc bảng:
- Nhạc và tụng nổ nhiều nhất so với cỡ kênh. Nhưng mình không tụng được (giọng TTS mất chữ, PO 01/12), và nhạc không lời không phải thế mạnh của mình. Làm nhạc không lời còn có rủi ro reused/inauthentic (mục 3).
- Lời dạy là bãi đông nhất. Người thắng ở đó thắng nhờ **câu hứa đúng nỗi khổ**.
- Truyện có trung vị thấp, nhưng có những cú nổ tỷ lệ rất cao: #18 tỷ lệ 264, #20 138, #21 152. Các truyện nhân quả ấy thắng nhờ doạ ("rợn người", "báo ứng"), điều kênh mình cấm. Truyện kinh kể êm thì **chưa ai chiếm** trong mẫu này (#21 là gần nhất).

**Độ dài:**
- Lời dạy dài 50–89, 90–149 hay 150+ phút có view/ngày trung vị gần như nhau: 1.271, 1.429, 1.306. **Dài hơn không bị phạt.** Video 300 phút (#11, #12) vẫn hơn 1,5 triệu view.
- Khoảng 90–150 phút cân được giữa thời gian render và giờ xem trên mỗi view. Thời lượng nghe trung bình (AVD) của đối thủ: **UNKNOWN**, API công khai không cho số này.

**Giờ đăng:**
- Trong top 60, 32 video đăng 18h–20h giờ VN, riêng 19h có 18 video. Có lẽ để video kịp lấy lượt hiển thị đầu tiên trước giờ đi ngủ 21–23h.
- YouTube nói giờ đăng ít quan trọng hơn bối cảnh người xem (mục 3). Xem đây là thói quen của ngách, không phải luật.
- Plan đêm của mình đang ghi `day` "…14:00/14:30". Mốc đó là UTC hay giờ VN: **UNKNOWN**, cần kiểm trong `upload_long.py`.

**Giọng và nhịp:**
- Mình chưa nghe từng video, nên giọng là **UNKNOWN chi tiết**.
- Mô tả video cho thấy kiểu "pháp thoại chữa lành" đọc liền, không có chương. Không video nào trong #1–20 có mốc thời gian trong mô tả.
- Theo `formats.md` §5, nhịp nghe ngủ là tempo 0,85–0,88, nghỉ 1,2–2,0 giây. Plan A1, A2 đang chạy tempo 0,86 nhưng `pause` 0,7. Như vậy ngắn hơn mức khuyên.

**Nhạc và tiếng nền:**
- Các video nổ nhất trộn lời đọc với nhạc thiền nền đều, gồm đàn tranh, sáo, chuông. Từ khoá "432Hz" và "không quảng cáo" có xuất hiện (thấy trong tiêu đề, gợi ý tìm kiếm có "nghe truyện phật giáo không quảng cáo").

**Truyện, lời dạy hay kinh:**
- Video nổ lớn nhất là lời dạy hứa đúng một nỗi khổ (#1, #9, #17).
- Truyện thắng khi có **con số** ("10 chuyện", "8 chuyện") và **cam kết trọn vẹn** ("FULL", "trọn bộ"). hf_trends còn cho thấy "KINH DỊCH trọn bộ 12 tiếng" và "Đạo Đức Kinh 81 chương" của Đặng Thái Cường có view/ngày rất cao. Lời hứa "trọn bộ, nghe hết một mạch" là một kiểu thắng riêng.

**Series:**
- "PHẬT DẠY HAY MỖI NGÀY", "Mỗi đêm nghe pháp", "Nằm nghe pháp mỗi tối": cả ba là tên một **nghi thức**, không phải tên một chủ đề.
- #2 có 2.577 bình luận. Người xem để lại "Nam mô A Di Đà Phật" như một việc làm hằng đêm. Đó là tín hiệu tương tác và người xem quay lại.

**Hai phút đầu (suy từ mô tả và thumbnail; lời thật của từng video: UNKNOWN):**
- Mở bằng chính nỗi khổ ("Bạn có từng trằn trọc giữa đêm…?") rồi mời nằm xuống, thả lỏng.
- Không cold open gắt. Đúng với hồ sơ `night.md` của mình: mở êm, một câu lộ trình.

**Chương:** người thắng **không dùng chương**. Chương của mình (10–12 chương, 7–9 phút) chỉ có ích với người nghe chủ động. Với người nằm ngủ thì không hại gì, nên giữ.

**Kênh mình, định tính:**
- Long BUD gần đây có CTR quanh mốc kênh.
- Truyện hay nhân vật giữ % xem cao hơn rõ so với bài "Lời Phật dạy về X".
- Phần lớn Long chưa được phát rộng (lượt hiển thị thấp).
- Giờ Long trọn đời tập trung ở một nhóm nhỏ Long đầu tiên. Đây là cùng một bài học "vài video nổ" như FS.
- Loạt đêm A1, A2, C1, C2 mới lên hoặc sắp lên (04–10/12), chưa có số.

## 3. YouTube đề xuất nội dung nghe dài thế nào

**Nguồn sơ cấp:**
1. **Mục tiêu là sự hài lòng lâu dài.** Trang Help "YouTube's recommendation system" ghi mục tiêu "Maximize long-term viewer satisfaction". Hệ thống xét "device, time of day, and past habits", và đo "how long and how much of a video they watch" cùng "likes, shares, comments, 'not interested' feedback, and survey responses". Nguồn: [support.google.com/youtube/answer/16533387](https://support.google.com/youtube/answer/16533387?hl=en).
2. **Giờ xem chỉ được tính là "có giá trị" khi người xem hài lòng.** Blog YouTube viết: "Only videos that you rate highly with four or five stars are counted as valued watchtime" và "We don't want viewers regretting the videos they spend time watching". Nguồn: [blog.youtube, On YouTube's recommendation system](https://blog.youtube/inside-youtube/on-youtubes-recommendation-system/).
   Hệ quả cho mình: video hứa "10 phút ngủ ngay" mà không giữ được lời hứa có thể ăn khảo sát xấu.
3. **Người xem quay lại.** Trang Help "Understand returning & new viewers" nói kênh có người xem quay lại đều đặn thì có nhiều khả năng được đề xuất thêm video. Nguồn: [support.google.com/youtube/answer/10246996](https://support.google.com/youtube/answer/10246996). Lời trích nguyên văn chỉ thấy qua bài thứ cấp [IBTimes](https://www.ibtimes.sg/A000Nka). Câu chữ chính xác trên trang Help: **UNKNOWN**.
   Nghi thức mỗi tối và series có số thứ tự khớp trực tiếp với tín hiệu này.
4. **Series.** Cùng trang 16533387 khuyên "develop content series to encourage continued viewing", "regularly delivering valuable content they can rely on", và "Prioritize consistent quality content over a high frequency of uploads".
5. **Bối cảnh ban đêm.** Hệ thống xét "time of day", nên video nghe ngủ có cơ hội được đẩy lên trang chủ vào khung tối của người hay nghe loại này. Cơ chế cụ thể: **UNKNOWN**.
   Bài [YouTube Culture & Trends về ambient](https://blog.youtube/culture-and-trends/ambient-music/) xác nhận các kênh ambient sống bằng "long runtimes with looped visuals, perfect for background use". Bài này không có số liệu theo giờ trong ngày.
6. **Playlist và tự phát tiếp:** chưa thấy nguồn sơ cấp riêng về nội dung ngủ (**UNKNOWN**).
   YouTube Premium có hẹn giờ tắt ([Tubefilter 08/2024](https://www.tubefilter.com/2024/08/09/youtube-premium-sleep-timer-experimental-feature-long-form-videos/amp/)). Vậy một phần người nghe sẽ tự dừng.
   Có báo cáo quảng cáo cuối video làm người đang ngủ thức giấc ([SBS](https://www.sbs.com.au/news/article/sleep-videos-are-hugely-popular-but-youtube-adverts-are-disrupting-peoples-dreaming/edc0h3p1r)). Việc này liên quan sau khi BUD vào YPP. Xem `2026-12-07-sau-bat-kiem-tien.md`.

**Những điều không được làm (trang [chính sách kiếm tiền 1311392](https://support.google.com/youtube/answer/1311392?hl=en)):**
- Reused: "Content that exclusively features readings of other materials you did not originally create". Đọc nguyên văn kinh, hay phát lại bản tụng CC BY-SA không bình giảng, là trúng mục này. Luật áp cho **cả kênh**.
- Inauthentic: "Image slideshows, templated storylines, or scrolling text with minimal or no narrative, commentary, or educational value". Còn có "AI-generated content made with generic or unoriginal templates giving the impression of mass production".
  Video đêm nào cũng cùng khung, cùng ảnh, cùng câu mở là rủi ro. Phải đổi neo kinh, đổi cách kể, đổi hình theo từng tập (`cach_ledger.py`, `hf_music.py audit`).
- Y khoa và lời hứa sai: không ghi "chữa mất ngủ", "hết bệnh", "ngủ ngay sau 10 phút", không hứa tài lộc. "Hứa chữa bệnh bằng tụng niệm" thuộc nhóm "unproven remedies" (đã ghi trong `sau-bat-kiem-tien.md`).
  Chuyên gia giấc ngủ nói bằng chứng chỉ ủng hộ việc nghe để thư giãn *trước* khi ngủ, không phải để chữa mất ngủ ([SBS](https://www.sbs.com.au/news/article/sleep-videos-are-hugely-popular-but-youtube-adverts-are-disrupting-peoples-dreaming/edc0h3p1r)). Lời hứa của mình nên là "nằm yên nghe, để tâm lắng xuống".
- Không ghi thời lượng sai: video 120 phút thì không đặt "10 phút" vào tiêu đề.

## 4. Bốn khuôn đột phá cho BUD

Luật chung cho cả bốn khuôn:
- Luật kênh BUD từ 07/12 (`kenh_luat.md`): người trong chuyện chỉ là người có trong kinh hoặc Jātaka, kèm số hiệu. Cảnh hôm nay nói với "bạn". Không doạ nhân quả, không hứa phép màu.
- Lint `--kind night`. Tempo 0,85–0,88, `pause` 1,2–2,0.
- Lời mời đăng ký nhẹ ở phút 2. Mười phút cuối chậm dần, rải tâm từ.

### F2 · "Thức giấc giữa đêm" (ưu tiên 1)
- **Lời hứa:** nếu bạn đang thức lúc 2–3 giờ sáng, video này nằm cùng bạn. Không chữa gì, chỉ giúp tâm lắng lại để ngủ tiếp.
- **Xương sống (120 phút, 11 chương):**

| Phút | Nội dung |
|---|---|
| 0–2 | Mở êm, ngôi "bạn": "Bây giờ là giữa đêm, và bạn vừa mở mắt…". Một câu lộ trình. Lời mời đăng ký nhẹ. |
| 2–12 | AN 3.35 Hatthaka: đêm đông, sương giá, Đức Phật nằm trên lớp lá bên lối bò đi mà vẫn nói mình ngủ ngon. Kể cho tai, rồi soi vào cái giường ấm mà bạn vẫn không ngủ được. |
| 12–25 | SN 36.6 Mũi Tên: mũi tên thứ nhất là việc đã xảy ra, mũi tên thứ hai là cái tâm nghĩ đi nghĩ lại lúc nửa đêm. |
| 25–40 | Nhịp thở theo MN 118 (Quán niệm hơi thở). Dẫn ngắn, khoảng lặng dài. |
| 40–60 | Một truyện Jātaka êm, ví dụ người giữ lời hay con vật nhẫn nại. Kể trọn, không treo. |
| 60–80 | AN 11.15 (mười một lợi ích của tâm từ, có "ngủ an lạc, thức dậy an lạc"). Rải tâm từ cho người nhà bạn đang ngủ. |
| 80–100 | Pháp Cú, vài kệ về tâm, diễn ý ≤ 2 câu mỗi kệ, mỗi kệ có một khoảng lặng. |
| 100–120 | Chậm dần. Lặp câu tâm từ, câu thưa dần. Nhạc và tiếng nền giữ tới hết. |

- **Hình:** ít kích thích, tông `ember_long`/đêm. Trăng, lá, đèn dầu, mái chùa, hiên đêm. Ảnh đổi chậm (≥ 8–12 giây), lia một chiều, không chữ nhảy. Đoạn thở dùng ảnh kho hoặc cộng đồng với vai BREATH (`media_plan.py rebalance`, kho `library`).
- **Âm thanh:** giọng Thục Đoan (đã duyệt cho Long BUD). Tiếng nền `ambience` rừng hay mưa, đổi theo chương. BGM theo pool `hf_music` (ví dụ white_lotus, at_rest, peace_of_mind, gymnopedie). Chương cuối hạ nhạc nhỏ dần, không tắt hẳn.
- **Ba tiêu đề mẫu, kèm chữ thumbnail:**
  1. "Thức Giấc Lúc 2–3 Giờ Sáng? Nằm Yên Nghe Chuyện Đức Phật Ngủ Ngon Giữa Đêm Đông Giá Rét". Thumb: "THỨC GIẤC 3 GIỜ SÁNG?"
  2. "Nửa Đêm Không Ngủ Được: Lời Phật Dạy Về Mũi Tên Thứ Hai Trong Đầu Bạn | Đêm Nghe". Thumb: "MŨI TÊN THỨ HAI"
  3. "Nếu Bạn Đang Thức Lúc Này – Nằm Nghe Phật Dạy Cho Tâm Lắng Xuống (2 Giờ)". Thumb: "ĐANG THỨC LÚC NÀY?"
- **Vì sao có thể nổ:**
  - #3 "Thức Giấc Lúc 2h–3h Sáng" (908k, kênh chỉ 7 video) và #2 "4 Giờ Sáng" (1,19M, 2.577 bình luận). Mốc giờ đêm là móc mạnh nhất trong ngách.
  - Gợi ý tìm kiếm có "nghe kinh phật để ngủ", "phật pháp trước khi ngủ", "nằm nghe pháp mỗi tối".
  - Neo kinh có thật (AN 3.35) là điều đối thủ không có. Câu chuyện "Đức Phật ngủ ngon giữa đêm đông" là hình ảnh lạ, dễ nhớ.
- **Rủi ro:**
  - Đối thủ #3 giải thích *vì sao* thức giấc. Nói sang nguyên nhân y khoa hay tâm linh là vướng lời khẳng định sức khoẻ, nên mình không giải thích nguyên nhân.
  - Gần nghĩa với A1 "Khó ngủ nửa đêm" đã lên 04/12. Phải khác thumbnail và khác neo kinh. Xem số A1 sau 7 ngày trước khi chốt.

### F3 · "Nằm nghe mỗi tối · Đêm thứ N" (series nghi thức, ưu tiên 2)
- **Lời hứa:** mỗi tối một nỗi khổ đời thường, một bài kinh, một truyện, nghe xong thì nằm yên.
  Tên series cố định, ví dụ "Đêm Nghe" hoặc "Nằm Nghe Mỗi Tối", đánh số Đêm 1, 2, 3…
- **Xương sống (90–120 phút):**
  - 0–2: mở êm, gọi nỗi khổ của đêm nay.
  - 2–30: HAI_CAU_CHUYEN_SOI_NHAU. Truyện kinh, rồi cảnh của bạn.
  - 30–60: neo kinh thứ hai, có nhịp thở xen.
  - 60–90: truyện Jātaka liên quan.
  - 90–120: chậm dần, tâm từ.
  - Hẹn đêm sau bằng một câu, không treo.
- **Nỗi khổ theo từng đêm:** lời nói (Kinh Lời Nói, MN 21 Ví dụ cái cưa), giận (Pháp Cú phẩm Phẫn nộ), lo cho con, thương nhà nhưng khổ nhau (A3 đã có), so bì, người đã mất, tiền nợ (AN 4.62 bốn hạnh phúc của người tại gia), tuổi già (AN 5.57 năm điều nên quán).
  Số hiệu phải đối chiếu `hf_sutta.py` trước khi viết. Chưa đối chiếu thì xem là **UNKNOWN**.
- **Hình:** cùng một khung nhận diện cho cả series: ảnh mở và thẻ chương cùng phong cách, có số đêm. Từng beat thì đổi ảnh theo nghĩa của lời, để tránh "templated".
- **Âm thanh:** giống F2. Mỗi đêm một tiếng nền chủ đạo (mưa, côn trùng, suối) để người nghe nhận ra series.
- **Ba tiêu đề mẫu, kèm chữ thumbnail:**
  1. "Miệng Nói Ra Rồi Tiếc Cả Đêm – Nằm Nghe Phật Dạy Về Lời Nói | Đêm Nghe 1". Thumb: "LỠ LỜI RỒI…"
  2. "Thương Nhau Mà Vẫn Làm Khổ Nhau – Nằm Nghe Mỗi Tối | Đêm Nghe 2". Thumb: "THƯƠNG MÀ KHỔ"
  3. "Giận Ai Đó Không Ngủ Được? Nghe Phật Dạy Ví Dụ Cái Cưa | Đêm Nghe 3". Thumb: "CÒN GIẬN?"
- **Vì sao có thể nổ:**
  - #1 "Miệng Bớt Nói, Tâm Bớt Khổ" (1,22M, tỷ lệ 106) cho thấy nỗi khổ nói gọn trong một câu thắng lớn nhất.
  - #4 "Nằm Nghe Pháp Mỗi Tối" (tỷ lệ 112, kênh 13 video), #13 "Mỗi Đêm Nghe Pháp", và #6 vừa lên đã 55k/7 ngày.
  - Series nghi thức kéo người xem quay lại, khớp với returning viewers và series trong mục 3.
- **Rủi ro:** dễ thành khuôn lặp. Phải xoay cách kể qua `cach_ledger.py` và giữ bộ bài nhạc khác nhau (`hf_music.py audit`, ngưỡng Jaccard 35%).

### F1 · "Một truyện kinh kể trọn đêm" (ưu tiên 3)
- **Lời hứa:** một câu chuyện trọn vẹn trong kinh, kể chậm từ đầu tới cuối. Không cần nghe kỹ, chỉ cần theo giọng kể.
- **Xương sống (120–150 phút, 12 chương):**
  - Truyện dài có cốt: Vessantara (Ja 547), Temiya (Ja 538, đã làm bản 30 phút nên chuyển sang bản đêm), Mahājanaka (Ja 539, người bơi bảy ngày giữa biển), cuộc đời Đức Phật từ thái tử tới Niết bàn.
  - Mỗi chương là một chặng. Kệ là kinh, diễn ý ≤ 2 câu, đặt `alt=True` theo luật.
  - Không treo cuối chương: chương nào cũng khép êm.
  - 20 phút cuối kể chậm phần kết, rồi tâm từ.
- **Hình:** tranh kiểu sơn mài hay lụa (thấy hiệu quả ở #21). Ảnh AI của truyện tái dùng theo `reuse/hold_move` để giữ khung lâu, dùng kho ảnh BREATH cho đoạn lặng.
- **Âm thanh:** giọng chính kể, giọng `alt` cho kệ. Nhạc giai điệu chậm. Tiếng nền theo bối cảnh truyện (biển cho Mahājanaka, rừng cho Vessantara).
- **Ba tiêu đề mẫu, kèm chữ thumbnail:**
  1. "Cuộc Đời Đức Phật Trọn Vẹn – Kể Chậm Cho Đêm Dài (2 Giờ 30 Phút) | Đêm Nghe". Thumb: "TRỌN MỘT ĐỜI"
  2. "Truyện Tiền Thân Trọn Bộ: Hoàng Tử Bơi Bảy Ngày Giữa Biển – Nghe Kể Để Ngủ". Thumb: "BẢY NGÀY GIỮA BIỂN"
  3. "Vessantara – Truyện Tiền Thân Dài Nhất, Kể Trọn Một Đêm". Thumb: "CHO ĐI TẤT CẢ"
- **Vì sao có thể nổ:**
  - #21 "Cuộc Đời Đức Phật FULL" đạt tỷ lệ 152 trên kênh 1k sub.
  - Truyện Tiền Thân của Quang Vô Sắc đạt tỷ lệ 31.
  - Lời hứa "trọn bộ, nghe hết một mạch" thắng ở hf_trends (Kinh Dịch 12 tiếng, Đạo Đức Kinh 81 chương).
  - Ngách truyện êm chưa ai chiếm, vì người thắng nhóm truyện đều dùng doạ.
  - Kênh mình đã giữ % xem tốt hơn ở truyện và nhân vật.
- **Rủi ro:**
  - Trung vị view/ngày của nhóm truyện thấp nhất, nên khả năng nổ thấp hơn F2.
  - Truyện kịch tính có thể làm người nghe tỉnh, cần nhịp đêm thật chậm.
  - Phải kể lại bằng lời của mình. Đọc nguyên bản dịch là reused.

### F4 · "Dẫn thiền rồi lặng dần" (bổ sung, không ưu tiên)
- **Lời hứa:** 30 phút dẫn buông thư và tâm từ, rồi 60 phút chỉ còn tiếng nền và chuông thưa để ngủ tiếp.
- **Xương sống:** 0–30 dẫn (MN 118, Sn 1.8 Kinh Từ, diễn ý). 30–60 lời thưa dần (một câu mỗi 1–2 phút). 60–90 chỉ tiếng nền và nhạc.
- **Hình:** gần như tĩnh: một cảnh đêm lia rất chậm, sương.
- **Âm thanh:** cần tiếng nền dài không lặp lộ. Kho `ambience` hiện có rừng. Có đủ file dài cho 60 phút hay không: **UNKNOWN**.
- **Ba tiêu đề mẫu:**
  1. "Thiền Buông Thư Rồi Ngủ – 30 Phút Dẫn, 60 Phút Tĩnh Lặng" (A2 đã gần dạng này).
  2. "Rải Tâm Từ Trước Khi Ngủ Theo Kinh Từ Bi".
  3. "Nằm Yên Nghe Mưa Và Lời Kinh Từ".
- **Vì sao:** nhóm nhạc thiền có tỷ lệ trung vị 50, #24–26 tỷ lệ 111–512, và thumbnail ít chữ thắng ở nhóm này.
- **Rủi ro:** cao nhất về inauthentic và reused nếu phần không lời quá dài. Mình yếu ở nhạc. Lời hứa giờ xem cao nhưng phần lặng có thể bị xem là "minimal narrative". Chỉ làm khi F2 hoặc F3 đã chạy.

## 5. Kế hoạch thử tới 31/01/2027 (khoảng 2 Long đêm mỗi tuần)

**Đã có:** A1 (04/12), C1 (06/12), A2 (08/12), C2 (10/12). A3 và C3 viết trước 07/12, giữ nguyên.
Đọc số A1 và A2 ngày 11–15/12 làm mốc nội bộ cho làn đêm.

| Tuần | Video đêm 1 | Video đêm 2 | Giả thuyết |
|---|---|---|---|
| 14–20/12 | **F2-1 Thức giấc 3 giờ (AN 3.35)** | F3 Đêm 1 (lời nói) | H1: mốc giờ đêm có CTR cao hơn "khó ngủ" chung (so với A1). H2: nỗi khổ một câu có CTR ≥ mốc kênh. |
| 21–27/12 | A3 (đã có) | F1-1 Cuộc đời Đức Phật trọn vẹn 150 phút | H3: truyện trọn bộ có % xem và giờ/view cao nhất. |
| 28/12–03/01 | F2-2 (biến thể thắng của F2-1) hoặc F3 Đêm 2 | F3 Đêm 2 hoặc 3 | H4: series có số Đêm N tăng tỷ lệ người quay lại. |
| 04–31/01 | Nhân đôi khuôn thắng (2/tuần) | Khuôn thứ hai giữ 1/tuần | F4 chỉ thêm khi F2 hoặc F3 đạt. |

**Dòng dự đoán (`output/cl_staging/ops/predictions.jsonl`, cổng #672).** Mỗi video có `views_7d`, `views_28d`, `ctr_pct`, `avp_pct`, `check` = ngày đăng + 7, `why` một câu.
- Đề xuất khoảng: F2-1 `views_7d` [300, 3000]. F3 Đêm 1 [150, 1500]. F1-1 [100, 1200].
- Các khoảng này dựa trên mặt bằng Long gần đây của kênh (vài trăm view mỗi tuần) cộng biên nổ. Mức chính xác thì Lead đặt theo bảng điểm riêng.
- `why` ví dụ: "mốc giờ đêm + neo AN 3.35 thắng CTR so với A1".

**Giữ hay bỏ sau 7 ngày:**
- **Thua gói:** lượt hiển thị đủ (≥ 1.000) mà CTR < 0,8 lần mốc kênh. Giữ khuôn, đổi thumbnail và tiêu đề bằng A/B Test & Compare (`long-packaging`, `ab_ledger.py`). Thử lại một lần.
- **Chưa được phát:** lượt hiển thị < 1.000 sau 7 ngày. Chưa kết luận. Gắn vào playlist "Nghe Trước Khi Ngủ – Lời Phật Dạy", cho Short cắt từ video trỏ về video, chờ thêm 7 ngày.
- **Thua thân bài:** CTR đạt nhưng % xem < 0,8 lần mốc Long đêm. Đổi nhịp (pause dài hơn, bớt căng) và đổi hai phút đầu.
- **Giữ và nhân đôi:** view/ngày ngày 7 ≥ 3 lần trung vị Long BUD 28 ngày, *hoặc* giờ xem/view vượt mọi Long trước. Làm ngay biến thể cùng khuôn: cùng móc, đổi neo kinh.
- **Bỏ:** hai video cùng khuôn đều thua gói *và* thua thân bài.

**A/B thumbnail (Test & Compare; Studio qua Playwright, hồ sơ `studio_bud`, nhớ bấm Save):** mỗi video đêm thử 3 bản.
- (a) Kiểu ngách: tượng Phật sáng cộng 3 dòng chữ to.
- (b) Kiểu tông BUD: cảnh đêm tối cộng chữ thư pháp 2–4 từ, giống #24 và #26.
- (c) Có người đang ngủ trên giường (#13) cộng 2–4 từ.
- Giả thuyết: (a) thắng CTR, (b) thắng giờ xem. YouTube chọn theo giờ xem.

## 6. Pipeline làm được gì

| Khuôn | Làm được ngay | Cần đổi |
|---|---|---|
| F2 | Viết lời khuôn v3 + `--kind night` (lint nới đoạn không ngắt tới 120 giây). Neo kinh đã đối chiếu: `hf_sutta.py an3.35 / sn36.6 / an11.15`. `media_plan.py rebalance` (cộng đồng trước, kho `library` cho BREATH). Render theo chương `hf_batch_render.py` (khoảng 1,7 lần thời lượng: 120 phút mất khoảng 3,4 giờ). BGM pool `hf_music.py`. | Đặt `tts.pause` 1,2–2,0 theo `formats.md` §5 (plan A1 và A2 đang 0,7). Lint đêm chưa có luật "10 phút cuối chậm dần" (**UNKNOWN**, cần kiểm `long_script_lint.py`). Chưa có cảnh báo khi tiêu đề ghi thời lượng sai hay hứa y khoa ("hết bệnh", "chữa mất ngủ"). Nên thêm vào lint đóng gói. |
| F3 | Như F2. Có sẵn playlist "Nghe Trước Khi Ngủ – Lời Phật Dạy". Có `cach_ledger.py` để xoay cách kể. | Chưa có trường series hay số tập trong plan để tự đánh "Đêm N" trên thẻ chương và tiêu đề. Cần khung thumbnail series cố định trong `thumb_cb.py`. Chưa có kế hoạch tiếng nền riêng mỗi đêm (kho `ambience` có rừng, các loại khác là **UNKNOWN**). |
| F1 | Khuôn truyện Tiền Thân (`formats.md` §2 A1), `alt=True` cho kệ, `hf_sutta.py ja<N>`. Ảnh AI và `reuse/hold_move` giữ khung lâu. | Bản 150 phút cần khoảng 1.000 dòng lời. Viết bằng agy theo từng chặng (nhiều lượt). Render khoảng 4,3 giờ. Lint giới hạn đoạn không ngắt 120 giây cho đêm là đủ. Tempo kể truyện C1/C2 đang 0,96, cần hạ về 0,86–0,88 cho bản đêm. |
| F4 | Dẫn thiền viết được. TTS đọc được các câu thưa. | Thiếu tiếng nền dài không lặp lộ. Engine chưa có chế độ "phần không lời" dài với hình gần tĩnh. Rủi ro chính sách cao nhất. Chỉ làm khi đã có số của F2 và F3. |

Ràng buộc chung:
- Giọng TTS không tụng được kinh (PO 01/12), nên không làm khuôn tụng.
- Video kinh CC BY-SA đọc hay phát lại nguyên văn vướng reused (mục 3). Không dùng làm làn chính.
- Kinh Đại thừa (Địa Tạng, Dược Sư, A Di Đà) có nhu cầu lớn trong gợi ý tìm kiếm. `hf_sutta.py` có tra được số hiệu Taishō hay không: **UNKNOWN**. Chưa đưa vào khuôn.

## 7. Còn UNKNOWN

- AVD và giữ chân của các video đối thủ (API công khai không có).
- Giờ trong `day` của plan là UTC hay giờ VN.
- Cơ chế "time of day" và tự phát tiếp với nội dung ngủ: chưa có nguồn sơ cấp riêng.
- Câu chữ chính xác về người xem quay lại trên trang Help 10246996 (chỉ thấy qua bài thứ cấp).
- Số hiệu kinh cho các đêm F3 ngoài ba bài đã đối chiếu (AN 3.35, SN 36.6, AN 11.15). MN 21, AN 4.62, AN 5.57 cần chạy `hf_sutta.py` trước khi viết.
- Giọng và nhịp đọc thật của từng video đối thủ (chưa nghe).

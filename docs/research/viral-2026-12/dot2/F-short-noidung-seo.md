# F - Short: NỘI DUNG LỜI và SEO/khám phá (GH-763, đợt 2)

> Ghi chú: các ảnh contact sheet, thumbnail, phụ đề tải về được nhắc trong báo cáo là media cục bộ của lượt nghiên cứu, không đưa vào repo (chỉ giữ số đo và link công khai).

Ngày đo: 13/12/2026. Công cụ: yt-dlp (phụ đề tự động, metadata, ytsearch), WebFetch tài liệu YouTube. Nhãn: [ĐO] / [SUY LUẬN]. Phần dựng/kỹ thuật hình-âm đã có ở E-short.md, KHÔNG lặp ở đây. Media/phụ đề trong f_media/ sẽ xoá sau khi viết.

Giới hạn công cụ cần biết trước: (1) phụ đề tự động tiếng Anh có sai chính tả tên riêng ("loock mates", "chat EBT"), không ảnh hưởng cấu trúc; (2) bị 429 một lần khi xin phụ đề tiếng Việt DKHD, nên lời DKHD không có (chỉ biết câu kết từ E-short); (3) mẫu Short tiếng Việt thuộc ngách faceless lớn rất ít, nên phần VN dựa vào 2 Short mới tải + lời đã có sẵn ở docs/research/viral-2026-12 (GH-759: ck-short, cl-short, fs-short, bud-short).

---------------------------------------------------------------------
## 1. LỜI (kịch bản) CỦA 20 SHORT

### 1.1 Bảng mẫu (giây = mốc từ phụ đề tự động, sai số ±1 s)

| # | Video (view, dài) | Câu đầu (loại) | Cấu trúc thời gian | Cú lật / payoff ở | Câu cuối | Giọng |
|---|---|---|---|---|---|---|
| 1 | Historically, How KINGS survived POISON ([IQSpWEA1BL4](https://www.youtube.com/shorts/IQSpWEA1BL4), 22,5M, 71 s) | Tuyên bố lạ + rào hài: "Being a king is a very hungry job. I know sounds weird, but hear me out." (0-4 s) | Vấn đề 0-16 -> giải pháp "taster" 18-26 -> lỗi 30-42 ("this plan wasn't foolproof": chất độc chậm) -> giải pháp thứ hai 49-62 (khoá bếp, bắt gia đình đầu bếp chịu tội) -> cú lật phi lý 65-69 (vua tự uống độc mỗi ngày) | 3 nhịp leo thang, cú cuối ở 65 s (92% độ dài) | "Subscribe." (1 từ CTA) | Người kể thân mật, "hear me out", hài khô |
| 2 | Fireship, untold history of web dev ([aXcuz6fn8_w](https://www.youtube.com/shorts/aXcuz6fn8_w), 5,24M, 53 s) | Con số năm + tuyên bố: "1990 HTML is invented" | Cùng một công thức lặp 17 lần: "[năm] [X] invented to fix [Y trước]" | Cú lật 48 s: "jQuery is still used on 75% of websites" | Thống kê trả lại nút thắt đầu | Giọng nam đều, mỉa |
| 3 | Fireship, birds ([X8LglXSG53A](https://www.youtube.com/shorts/X8LglXSG53A), 3,06M, 39 s) | Quan sát + câu hỏi: "just look at this block of birds... how do they all fly together?" | 0-5 câu đố -> 3 luật có tên (separation 16-22, alignment 22-28, cohesion 28-35), mỗi luật ~6 s, hình minh hoạ từng luật | 37 s "congratulations you just implemented boids algorithm" | Câu hài nhỏ | Hài khô, "imagine we work for the top secret bird program" |
| 4 | Fireship, AI search ([91IPJ6LFmto](https://www.youtube.com/shorts/91IPJ6LFmto), 3,07M, 27 s) | "just as I predicted a few weeks ago..." (tuyên bố của người trong nghề) | 0-9 vấn đề (ChatGPT mù bản mới) -> 10-20 công cụ làm được -> 22-26 tự trào | 22 s "that's not good news for me" | "any coal mines hiring... let me know" (câu đùa tự trào) | Người dùng nghề, tự trào |
| 5 | Fireship, yottabyte ([6V-eRPPLSy0](https://www.youtube.com/shorts/6V-eRPPLSy0), 2,6M, 33 s) | Sự kiện có năm: "in the year 1956 IBM 350 could store 3.5 MB or one photo" | Thang x1000: terabyte (8-12) -> petabyte (12-16) -> exabyte (16-20) -> zettabyte (22-27) -> yottabyte (28-31); mỗi nấc có vật so sánh (ảnh iPhone, ngăn tủ server, trung tâm dữ liệu) | Cuối: "store all info ever produced by humans" | Cú lớn nhất ở nấc cuối | Giải thích, nhịp đều |
| 6 | Fireship, real eyes realize AI lies ([Z8omJ59hNfY](https://www.youtube.com/shorts/Z8omJ59hNfY), 3,04M, 43 s) | Cảnh đời thường gây khó chịu: "this dude would not stop making eye contact..." | Nhật ký một ngày, mỗi câu 1 "fake" khác | 37-42 s "Tom Cruise died 42 years ago and we keep deepfaking him" | Câu hài chốt | Hài kịch |
| 7 | History Matters, Elba ([kzrLRExlvkc](https://www.youtube.com/shorts/kzrLRExlvkc), 2,37M, 43 s) | Sự kiện + câu hỏi ngay: "...exiled to Elba. But why there instead of literally anywhere else on Earth?" (0-7 s) | Đáp án nằm sớm (7-9: do Sa hoàng Alexander), 9-39 chuỗi nguyên nhân (đảo nào bị loại, vì sao), không có cú lật | Không có cú lật, trả lời dần | "and so off to Elba Napoleon went" (khép vòng) | Giọng đọc phẳng, hoạt hình |
| 8 | Infographics, most war crimes ([-gFtECEs828](https://www.youtube.com/shorts/-gFtECEs828), 4,51M, 59 s) | Tuyên bố giấu chủ ngữ: "This country has committed the most war crimes in history." (0-2) | 4-7 đánh lạc hướng ("not the one you think", loại Đức Quốc xã), 7-17 giải thích, TÊN chỉ lộ ở 17-19 s (Imperial Japan), 22-50 ba bằng chứng (Nam Kinh 200.000; Unit 731 3.000) | Lộ tên ở 18 s (30% độ dài) rồi bằng chứng | "many hung just like the Nazi leadership" | Giọng tin tức TTS nam |
| 9 | Infographics, Dr. Satan ([Dkhm-NmCiCA](https://www.youtube.com/shorts/Dkhm-NmCiCA), 1,93M, 56 s) | Câu hỏi tính từ cực đoan: "What kind of monster was so evil that even the Nazis wanted them dead?" | 4-22 tiểu sử, 22-30 mặt nạ ("claimed to be in resistance"), 30-40 "it was all a lie... cyanide" | Cú lật 34-38 s (~65%) | Chung cuộc: bị chém đầu | TTS nam |
| 10 | Infographics, Civil War facts ([_Rto7whLR9g](https://www.youtube.com/shorts/_Rto7whLR9g), 1,54M, 59 s) | "these are some of the strangest facts about X" | 4 mẩu chuyện lạ x ~12 s, mỗi mẩu có chi tiết nhỏ + số ("$9 to build", "10,000") | Mỗi mẩu có mini-lật (vết thương phát sáng, tàu giả) | Mẩu cuối là chuyện lạ nhất (kỷ niệm Liên minh ở Brazil) | TTS nam, nhanh |
| 11 | Infographics, buried alive ([tbwFWiMSWwM](https://www.youtube.com/shorts/tbwFWiMSWwM), 741k, 36 s) | Chỉ dẫn mệnh lệnh: "what to actually do if you're buried alive" | Từng bước ra lệnh (bình tĩnh -> che mặt -> đẩy nắp -> gom đất xuống chân) | Không có lật; hữu ích | "...and hope for rescue" | TTS nam |
| 12 | Magnates, Branson ([xxO81tbylKs](https://www.youtube.com/shorts/xxO81tbylKs), 273k = 0,15x sub, 42 s) | "So, you're Richard Branson in the 1980s" (ngôi "bạn" nhập vai) | 3-23 chuyện chuyến bay bị huỷ, bạn thuê máy bay, bán vé $39 -> 28-33 "gives you an idea" -> 36-41 gọi Boeing | Cú lật = lời đáp ở giây 39-41 ("that's how Virgin Atlantic is born") 95% độ dài | Kết bằng tên hãng | Người kể thân thiện |
| 13 | Einzelgänger, Schopenhauer ([75SDLEFOKc0](https://www.youtube.com/shorts/75SDLEFOKc0), 122k = 0,05x sub, 52 s, ĐỐI CHỨNG thua) | Câu hỏi + "five reasons" (0-3) | Liệt kê 5 lý do trừu tượng ("suffering is life", "will", "desires", "pain is real", "eating or being eaten"), ~7 s/lý do, không có người, không có cảnh, không có lật | Không có | Lặp lại câu hỏi đầu | Chậm (2 từ/s), trang nghiêm |
| 14 | ColdFusion, Australia banks ([HwFT0SF_dZc](https://www.youtube.com/shorts/HwFT0SF_dZc), 95k, 72 s) | Thái độ + tuyên bố: "Australia turns into an absolute clown show when you look at our banking system" | Con số 72%/75% (9-17 s) -> 70% cho vay mua nhà (42-48) -> "less complex than Botswana", hạng 105 (59-65) | Lật bằng so sánh nực cười (Botswana, Zambia, Pakistan) ở 59-66 s | "something I learned when I first arrived here" | Người dẫn có chính kiến, mỉa |
| 15 | Hi Story VN, Nguyễn Trật ([NRRFbA658gY](https://www.youtube.com/shorts/NRRFbA658gY), 1,2M = 31x sub, 73 s) | Tuyên bố cực đoan kiểu mạng: "Đây là thí sinh có bá khí mạnh nhất lịch sử khoa cử Việt Nam." | Nhịp mới mỗi 6-8 s: thầy địa lý bảo sẽ đỗ (10) -> quay cóp 2 vòng (20) -> bạn tạch hết (28) -> mơ chữ "gừng" (33-37) -> cứu thí sinh đau bụng (43) -> bài văn dở (46) -> đỗ hội (50) -> bỏ giấy trắng (56) -> gặp vua chạy loạn (62) -> phong tiến sĩ (65-69) | Chuỗi may mắn, cú lật 56 và 65 s; TÊN người chỉ lộ ở 69 s (95%) | "vị tiến sĩ được khắc tên trong Văn Miếu" | Giọng người kể mạng, từ lóng ("quay cóp", "tạch", "tự lực cánh sinh", "nuôi cá trồng rau") |
| 16 | Hưng Kể, ảnh Bác Hồ ([eAcBmAJ_85w](https://www.youtube.com/shorts/eAcBmAJ_85w), 3,37M = 32x, 23 s) | Cảnh có sẵn: "Một trường học bị bỏ lại, một nhóm YouTuber làm video trốn tìm" | 0-9 bối cảnh, 9-15 phát hiện ảnh, 16-23 lời gốc của người trong clip (âm thanh thật) | Cảm xúc ở 9-15 s (nhặt ảnh mang về) | Lời gốc của clip | Người kể + âm thanh thật |
| 17 | Yakuzapedia ([vHD0DM7rbE4](https://www.youtube.com/shorts/vHD0DM7rbE4), 719k = 41x, 13 s; [KZid33zTOok](https://www.youtube.com/shorts/KZid33zTOok), 256k, 26 s) | Nghịch lý + chỉ dẫn hành động: "Yakuza are on decline however you can still stumble across their headquarters by walking" / "Did you know Japan allows organized crime groups?" | 36 từ / 13 s (148 từ/phút) / 84 từ / 26 s, mỗi câu 1 chi tiết nhìn thấy được (văn phòng giữa phố, danh thiếp, cảnh sát đăng ký) | Nghịch lý ngay câu 1 | Không CTA, kết bằng luật | Đọc thẳng, không biểu cảm |
| 18 | Astro Việt Insights, tam tai ([QnvlHMyIxWs](https://www.youtube.com/shorts/QnvlHMyIxWs), 75k = 15,6x, 10 s) | Năm + chìa khoá + vấn đề: "Năm 2027, người sinh các năm này vào năm cuối tam tai." | 2 câu: nêu + CTA "Dừng hình, tìm năm sinh của bạn rồi lưu lại nhé." | Không có cú lật; giá trị = bảng tự dò | CTA hành động (dừng hình, lưu) | Phẳng, không doạ |
| 19 | PHÁP AN, BUD ([4W0dqNS448Y](https://www.youtube.com/shorts/4W0dqNS448Y), 2,79M = 193x, 14 s) | KHÔNG CÓ LỜI | Một cảnh AI liền: đất nứt -> nước chảy -> cỏ xanh; tiêu đề kể "Chỉ còn một quả chuối, ông vẫn dâng Đức Phật..." | Cú lật = khung cuối (hồi sinh) | Không | Nhạc thiền + tiếng nền |
| 20 | Finn Tò Mò, buffet 199K ([euqmTlSAS28](https://www.youtube.com/shorts/euqmTlSAS28), 1,3k view / 8 sub, 46 s; mẫu CK đo ở GH-759) | Tình huống quen + "bạn" | 0-4 tình huống -> "Nhưng khoan đã" -> "đưa vào máy quét X-quang" -> bóc 65k + 15k + 20k -> lãi ~100k -> "nhưng chưa hết" -> 3 bẫy | Cú lật 12-33 s | Liệt kê 3 bẫy (không chốt) | Giọng người kể, lặp công thức giữa các Short (nghi viết bằng mô hình) |

(#19-20 và nhiều dòng VN lấy từ các file GH-759 đã đo; #1-16 đo mới ở đợt này trừ #15-16 đã đo hình ở E-short, lời đo mới.)

### 1.2 Phát hiện về LỜI [ĐO trừ khi ghi khác]

1. **Câu đầu: 12/16 video có lời mở bằng TUYÊN BỐ hoặc NGHỊCH LÝ (không phải câu hỏi thuần).** Phân loại: tuyên bố/nghịch lý 8 (#1, #2, #4, #8, #14, #15, #17, #18), tuyên bố + câu hỏi liền 3 (#3 birds, #7 Elba, #9 Dr. Satan), vai "bạn/you" 1 (#12), sự kiện có năm 2 (#5, #2). Câu hỏi thuần chỉ ở #13 (đối chứng thua) và #9. Không video nào mở bằng chào/giới thiệu kênh. Câu đầu 8-14 từ.
2. **Hook chứa MỘT điều lạ khó tin + một chi tiết định lượng hoặc cực đoan**: "most war crimes in history", "bá khí mạnh nhất lịch sử", "very hungry job". Hook không giải thích; việc giải thích đến sau 2-9 s.
3. **Mật độ thông tin**: 2,3 từ/s (Fireship HTML, lặp công thức) đến 5 từ/s (birds, AI search); trung vị ~3,5 từ/s EN; VN Hi Story ~5 âm tiết/s/(200+ từ/73 s). Short thắng không loãng: mỗi 6-12 s có một NHỊP MỚI (người mới, vật mới, con số mới, bước mới). Short thua (#13) có 5 nhịp nhưng cùng một kiểu "luận điểm trừu tượng", không có người/vật.
4. **Hình dạng chuyện: có 4 hình thắng.**
   - (A) Leo thang bằng "giải pháp -> lỗi -> giải pháp tệ hơn -> cú phi lý" (Historically 22,5M; Fireship HTML 5,2M). Cú lật nằm 90-95% độ dài.
   - (B) Giấu chủ ngữ rồi lộ ở 25-35% độ dài, theo sau bằng bằng chứng (Infographics 4,5M).
   - (C) Chuỗi may rủi/hài với mốc 6-8 s (Hi Story 1,2M); tên nhân vật chỉ lộ ở câu gần cuối.
   - (D) Thang đo/liệt kê có vật so sánh (yottabyte 2,6M, Fireship HTML 5,2M).
   Mô hình "một lời hứa -> N lý do trừu tượng -> lặp lời hứa" (Einzelgänger) thua dù cùng tầm kênh.
5. **Cú lật rơi muộn: 65-95% độ dài** ở #1, #9, #12, #14, #15; ở #3 birds cú lật = lời trả lời cuối (37 s/39 s). Ngoại lệ: hook chứa luôn cú lật (Yakuzapedia, Astro: giá trị ngay câu 1).
6. **Cách nói số**: số tròn, ít, có vật so sánh quen thuộc: "3.5 MB or one photo from your iPhone", "75% of websites", "72%... 75%" (nhắc 2 lần, gắn 1 từ cảm xúc "absurd"); không Short thắng nào đọc quá 3 con số ở 15 s đầu. Ở lời của ta: CK trả góp có 6 con số trong 25 s (đếm: 14,6; 20 triệu; 1,5; 18,5; 1,667; 12 tháng) [ĐO từ spec].
7. **Từ cảm xúc/giọng**: người kể dùng "rào" thân mật ("hear me out", "ew", "of all places") hoặc từ lóng mạng VN ("bá khí", "tạch", "quay cóp", "nuôi cá trồng rau") ở 15-30% câu; kênh tin tức (Infographics, Yakuzapedia) không rào mà thắng nhờ chủ đề cực đoan (war crimes, monster). Hài tự trào Fireship ở câu cuối (3/4 video).
8. **Câu cuối**: (a) CTA 1 từ ("Subscribe.") sau cú lật: Historically; DKHD "Subscribe for more"; (b) cú đùa tự trào (Fireship #4, #6); (c) khép vòng đáp án đầu ("and so off to Elba Napoleon went", "that's why Schopenhauer hated life"); (d) kết bằng sự thật mạnh nhất (Infographics #8, #10). Không có CTA dài, không "hãy theo dõi kênh để...". Không video nào kết bằng caveat/miễn trừ.
9. **Giọng**: 5 loại: người kể thân mật có tính cách (Historically, Hi Story, Magnates, ColdFusion), người trong nghề tự trào (Fireship), giọng đọc TTS tin tức (Infographics: tên kênh tự nhận "Meet The Infographics Show Voice Over" là AI, 1,2M view - [ĐO tiêu đề E-short]), giọng người + âm thanh thật (Hưng Kể), và không lời (PHÁP AN). Giọng TTS không phải rào cản trong ngách tin/lịch sử ở tiếng Anh (Infographics 4,5M bằng TTS nam), nhưng ở VN mọi outlier VN đo được đều là người thật hoặc không lời [SUY LUẬN từ mẫu nhỏ].
10. **Nhạc dưới giọng**: Historically/Infographics có nhạc nền nhẹ (phụ đề ghi `[music]` ở 13, 57 s của Historically); không nhạc mạnh tranh với lời; PHÁP AN không có lời nên nhạc thiền là chính. Không đo được BGM trend sound [giới hạn].

---------------------------------------------------------------------
## 2. TÁM "KHUNG KỊCH BẢN" ĐÃ THẮNG (thời gian theo 40-55 s; lời viết cho TTS tiếng Việt)

Nguyên tắc chung rút từ mục 1: câu đầu 8-14 từ, có 1 điều lạ; nhịp mới mỗi 6-10 s; chỉ 1-3 con số ở 15 s đầu; cú lật ở 65-90% độ dài; câu cuối ngắn là bình/đùa/sự thật mạnh nhất, không hedge.

**K1. Leo thang giải pháp-lỗi (Historically 22,5M, Fireship HTML 5,2M)**
- 0-3 s: tuyên bố lạ về một vai ("Làm trùm băng đảng là nghề hay bị bỏ đói nhất.")
- 3-12: vấn đề (ai cũng muốn giết ông; cách phổ biến nhất)
- 12-22: giải pháp 1 (người nếm thử; đây là việc có thật)
- 22-34: lỗi của giải pháp 1 (độc chậm, nếm xong vẫn chết sau vài giờ)
- 34-46: giải pháp 2 còn tàn hơn (bắt cả nhà đầu bếp chịu)
- 46-52: cú phi lý cuối (có kẻ tự uống độc mỗi ngày)
- Kết: một từ hoặc câu đùa.
- Dùng cho: CL (các trùm tự bảo vệ bản thân: xe bọc thép, nhà tắm, thử đồ ăn), VSD (vua chúa), BUD (không hợp), MIM ("sửa X thì sinh Y": Wi-Fi 2.4 -> 5 -> 6 GHz), CK (cách các quán chống gian lận).
- Làm với công cụ ta: 6-7 câu, mỗi nhịp một cảnh ảnh tư liệu/đồ hoạ; cần giọng có chút tính cách (agy Gemini viết, theo feedback-artist-stance).

**K2. Giấu chủ ngữ, lộ ở 30% (Infographics 4,5M)**
- 0-3: "Nhóm này giết nhiều người nhất lịch sử băng đảng." (chưa tên)
- 3-9: "Không phải nhóm bạn đang nghĩ" (loại câu trả lời hiển nhiên)
- 9-16: gợi 2 đặc điểm (nơi, năm)
- 16-20: LỘ TÊN
- 20-45: 3 bằng chứng có số nhỏ (<=3 số) + 1 chi tiết gây rùng mình
- Kết: sự thật mạnh nhất, không caveat.
- Dùng: CL (Sinaloa vs Gulf, Triều Tiên?), VSD, FS ("tuổi nào nặng tam tai nhất" giấu tuổi đến 30%).

**K3. Chuỗi "để sửa X nên có Y" (Fireship HTML 5,2M)**
- 0-3: năm/mốc + "ra đời" (tuyên bố có năm)
- 3-40: công thức lặp "[Mốc]: [Y] ra đời để sửa [X]" 8-10 lần, cùng ngữ pháp, nhịp 3-4 s mỗi dòng, hình cùng khung đổi nội dung (dòng thời gian)
- 40-50: cú lật thống kê ("vậy mà X vẫn dùng ở 75%")
- Kết: 1 câu đùa.
- Dùng: MIM (lịch sử phím số, Wi-Fi, USB), CK (lịch sử "trả góp 0%"), VSD (sử Việt: mỗi triều đại sửa triều trước).

**K4. Thang x10/x1000 có vật so sánh (yottabyte 2,6M)**
- 0-4: mốc lịch sử quen + số nhỏ so với vật đời thường
- 4-30: 5 nấc nhân lên, mỗi nấc 5 s, mỗi nấc có vật quen (tô phở, lương tháng, vé xe)
- 30-35: nấc cuối đặt cạnh điều người xem biết
- Dùng: CK (lãi 14,6% qua 10 năm, "giảm trừ gia cảnh x 12 tháng x 10 năm"), MIM.

**K5. Vai "bạn là X" (Magnates 273k; còn thấp so sub nhưng cao nhất mẫu 18 của kênh)**
- 0-3: "Bạn là [tên người] năm [năm]" + sự cố
- 3-25: bạn hành động (3 hành động, mỗi 6 s, ngôi hai)
- 25-33: "ý tưởng này đến với bạn"
- 33-40: kết quả = tên sản phẩm/băng đảng
- Dùng: CL ("Bạn là cớm Chicago 1929 và có người đưa phong bì"), CK ("Bạn là chủ quán phở"), VSD.
- Lưu ý: theo feedback-viewer-angle-not-fictional, "bạn" là người xem thật, không phải nhân vật bịa; nếu dùng vai lịch sử thật thì OK.

**K6. Giai thoại chuỗi may rủi + tên giấu cuối (Hi Story 1,2M)**
- 0-3: tuyên bố cực đoan kiểu mạng ("thí sinh bá khí nhất")
- 3-60: nhịp mới mỗi 6-8 s (ai đến, việc gì xảy ra, gỡ rối bằng may), từ lóng
- 55-65: cú lật gần cuối (nộp giấy trắng nhưng vẫn đỗ)
- 65-72: lộ TÊN + "khắc tên trong Văn Miếu" (sự thật có thể kiểm)
- Dùng: VSD (giai thoại sử Việt), BUD kể tích (Phật gánh củi...), FS (giai thoại phong thuỷ danh nhân), CL (tội phạm hề: "trộm lấy bát...").
- Điều kiện: giọng người; TTS Thanh Bình/Ngọc Huyền hiện tại là rủi ro (xem 5).

**K7. Con số nghịch + so sánh nực cười (ColdFusion 95k, Lóng 25k)**
- 0-3: tuyên bố thái độ + đối tượng quen ("Ngân hàng nào cũng nói 'lãi 0%' mà...")
- 3-18: số 1 + số 2 (tối đa 3 số)
- 18-40: so sánh đời thường vì sao nghịch ("ít phức tạp hơn Botswana")
- Kết: câu đúng/sai gây tranh cãi nhẹ.
- Dùng: CK (kinh tế đời thường), MIM (giá điện thoại), CL (tiền rửa).

**K8. Tra cứu 10-15 s (Astro Việt 75k = 15,6x sub)**
- 0-4: năm + chìa khoá + vấn đề ("Năm 2027, ba tuổi này vào năm cuối tam tai")
- 4-9: "Dừng hình, tìm năm sinh của bạn rồi lưu lại nhé." Hình = bảng tự dò.
- Dùng: FS (đã có playbook shorts-lookup), BUD (ngày vía Phật tháng này), VSD (sinh năm nào có sự kiện), MIM (kích thước ảnh theo nền tảng).
- Chỉ hiệu quả ở kênh FS có nhu cầu theo mùa; 10-15 s không cần giọng người.

(Khung phụ: Yakuzapedia "nghịch lý + 3 chi tiết nhìn thấy được" 13-26 s cho CL, không CTA, đọc thẳng.)

---------------------------------------------------------------------
## 3. SO VỚI 6 SHORT LỜI CỦA TA (3 mới chờ đăng ngày 15/12 + 3 đã chấm)

Nguồn: `data/stier/specs/*-lab-20261215-{2,3}*` (chờ), `*-lab-20261211-{1,3}*` (đã chấm), field `lines` (đọc, không sửa).

| Spec | Số lời / số câu | Câu đầu | Có nhịp leo thang? | Số con số | Cú lật ở | Câu cuối | "bạn" | Kết quả |
|---|---|---|---|---|---|---|---|---|
| CK trả góp 0% (15/12) | 116 / 8 | "Trả góp không lãi, tốn mười bốn phẩy sáu." (nghịch lý, 9 từ) | Không: 7 câu số liệu đồng cấp | 6 | Câu 1 (hook = kết quả), phần còn lại giải thích | "Số không trên tấm biển không có nghĩa là không mất gì." (bình/aphorism) | 0 | Chờ |
| MIM dấu @ (15/12) | 106 / 7 | "Dấu a còng được chọn vì không ai dùng." (nghịch lý) | Gần: có "thư thử đầu tiên không được lưu" | 2 (1971, MoMA) | Hook; không có cú lật thứ hai | "Bảo tàng MoMA gọi a còng là biểu tượng..." (sự kiện, không bình) | 0 | Chờ |
| CL Culiacán (15/12) | 116 / 8 | "Bắt được rồi lại thả, trong cùng một ngày." (nghịch lý) | Có, nhưng bằng cấp số: 35 người -> 350 vs 700-800 -> 70 vụ -> 56 tù nhân | 6+ | Câu 7 "ra lệnh dừng chiến dịch và thả anh" (cú lật = đúng lời hứa câu 1) | "Số người chết là từ tám đến mười bốn, tuỳ nguồn." (hedge/caveat) | 0 | Chờ |
| CK giảm trừ (11/12) | 114 / 8 | "Giảm trừ gia cảnh lên mười lăm triệu rưỡi." (số trần, không nghịch lý) | Không | 5 | Câu 3 "trước đây mười một triệu" | "Đây là mức giảm trừ cho kỳ tính thuế 2026." (ghi chú) | 1 | 1136 view/24h (tốt nhất lab) |
| CL Titanic (11/12) | 101 / 9 | "Phim Titanic kể một đằng, đời thật một nẻo." (khuôn "phim ngoài đời thật") | Có: 3 cặp phim/đời | 3 | Cuối "Jack và Rose hư cấu" | "Phim mượn tên người thật, nhưng không phải cảnh nào cũng thật." (bình, nhẹ) | 0 | 577 |
| MIM 1-2-3 (11/12) | 100 / 7 | "Điện thoại một hai ba, máy tính ngược lại." | Có: Bell thử -> 1960 -> 1963 | 4 mốc | Cuối "mỗi lần bấm số bạn đang dùng kết quả cuộc thử" | Chốt cảm xúc nhẹ | 1 | 948 |

### 3.1 So sánh [SUY LUẬN từ so sánh, không có thí nghiệm]
1. **Câu đầu của ta ổn** (6/6 là nghịch lý hoặc con số, 9 từ, không chào) và ngang outlier: không phải điểm yếu.
2. **Khoảng trống lớn nhất: ta KHÔNG có "nhịp leo thang"**. Outlier có cú lật ở 65-95% độ dài và nhịp mới mỗi 6-10 s; kịch bản của ta là chuỗi câu khẳng định đồng cấp (một dữ kiện = một câu), cú lật chính nằm ở câu 1 (hook) hoặc là phép tính cuối. Người xem biết hết ở giây 5, phần còn lại là chứng minh (Finn Tò Mò, "bắp rạp phim", cũng có đúng cấu trúc "khoan đã/nhưng chưa hết" mà vẫn 1,3k view ở kênh 8 sub; nên cấu trúc này một mình không đủ, chỉ là điều kiện cần).
3. **Giọng**: không "bạn" (0-1/8 câu), không rào, không hài, không ý kiến; đúng giọng bản tin. Outlier thắng bằng người kể có tính cách (Historically, Hi Story, Fireship) hoặc chủ đề cực đoan (Infographics). Ta thiếu cả hai. Kênh nhỏ + chủ đề trung tính + giọng bản tin là tổ hợp ít khả năng vượt 1k [SUY LUẬN].
4. **Câu cuối**: 3/6 kết bằng caveat/ghi chú ("tuỳ nguồn", "kỳ tính thuế", "nhãn giả định" trong câu 2 ở CK trả góp); outlier không kết bằng hedge. Hedge/miễn trừ ở giây 4 (CK trả góp câu 2: "theo ví dụ giả định của kênh") làm gãy nhịp [SUY LUẬN]; có thể dời vào mô tả + dòng chữ nhỏ thay vì lời.
5. **Số**: CK/CL dùng 5-6 con số trong 25 s; outlier 1-3 và gắn vật so sánh. Số của ta chính xác (đúng nguồn) nhưng không có vật so sánh quen (chiếc điện thoại 20 triệu OK; "1,667 triệu mỗi tháng" thì không).
6. **Giữ được**: nguồn, độ chính xác, kết bằng aphorism ở CK ("Số không trên tấm biển...") giống kiểu câu kết "bình" của outlier.

---------------------------------------------------------------------
## 4. SEO / KHÁM PHÁ CỦA SHORT

### 4.1 Tài liệu chính thức YouTube (đọc được)
- **Tiêu đề tối đa 100 ký tự; Shorts hiện ở Shorts feed, trang chủ, kênh, Subscriptions, thông báo VÀ "In search results across YouTube" (kể cả TV, console)**: https://support.google.com/youtube/answer/10059070 [ĐO, đọc trực tiếp]. Trang không nói gì về #Shorts, mô tả, thứ hạng tìm kiếm.
- **Hashtag**: tối đa 3 hashtag "được xem là hấp dẫn nhất" hiện cạnh tiêu đề; >60 hashtag trong 1 video thì YouTube BỎ QUA TOÀN BỘ; hashtag sai chủ đề/nhồi nhét "may result in the removal of your video from your uploads or from search"; hashtag có thể đặt ở tiêu đề hoặc mô tả: https://support.google.com/youtube/answer/6390658 [ĐO]. Trang KHÔNG nhắc #shorts; không có văn bản chính thức nào bắt buộc/thưởng #shorts (nguồn E-short cũng không tìm thấy).
- **Liên kết "Video liên quan" trong Short**: sau khi đăng, vào Studio > Content > chọn Short > Related video; chỉ video public/unlisted đạt Community Guidelines; "only available with advanced feature access": https://support.google.com/youtube/answer/14075157 [ĐO qua WebSearch tóm lược trang Help; trang trả 404 khi truy cập trực tiếp]. Short tạo bằng công cụ Clips và Shorts của Studio tự gắn video gốc (nguồn thứ cấp).
- **"Viewed vs swiped away"** là tín hiệu chính của Shorts (Todd Sherman, Creator Insider 8/2023; qua tóm lược https://www.mediapost.com/publications/article/388588/youtube-shorts-product-lead-offers-insights-for-cr.html; từ E-short). 99,9% view Short đến từ feed, thumbnail ít quan trọng (blog YouTube: https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/).
- **Không tìm được** văn bản chính thức nào về: độ dài tiêu đề tối ưu, có nên thêm #shorts, thẻ (tags) có trọng số bao nhiêu, mô tả có được dùng để xếp hạng Short hay không. Mọi con số "21-40 ký tự tốt nhất", "3-5 hashtag" đều từ blog SEO (xem 4.3), không nên coi là quy tắc. [ĐO: WebSearch chỉ trả blog bên thứ ba]

### 4.2 Đo thực tế trên outlier [ĐO]
| Video (view) | Độ dài tiêu đề | Hashtag trong tiêu đề/mô tả | Tags | Mô tả |
|---|---|---|---|---|
| Fireship web dev (5,24M) | 37 | `#humor #webdevelopment #shorts` ở mô tả | 4 | 1 câu + hashtag |
| Infographics war crimes (4,51M) | 46 | không | 0 | RỖNG |
| History Matters Elba (2,37M) | 32 | `#shorts` ở mô tả | 0 | 2 câu + "to find out watch..." (dẫn tới video dài) |
| DKHD battery (8,41M) | 70 ("...(and I respect your time)") | không | 0 | RỖNG |
| Historically poison (22,5M) | 39 (`#4k #history` trong tiêu đề) | trong tiêu đề | 0 | "Narration: Youri / Animation:..." |
| Magnates Branson (273k) | 35 | `#shorts #facts #history ...` 8 hashtag ở mô tả | 0 | nhiều link thương mại + hashtag |
| Hi Story Nguyễn Trật (1,2M) | 19 ("Khi bá khí đi thi") | không | 0 | 1 dòng miễn trừ |
| Hưng Kể (3,43M) | 54 (`#shorts #lichsu` trong tiêu đề) | 5 hashtag | 4 | đoạn giới thiệu kênh |
| Einzelgänger Schopenhauer (122k, ĐỐI CHỨNG) | 27 | không | 14 tags | mô tả đầy đủ kèm 5 lý do |
Tiêu đề: trung vị 37 ký tự (khoảng 19-70), 3 trong 9 có #shorts hoặc hashtag khác; 6/9 mô tả rỗng hoặc 1 dòng; Short có SEO "đầy đủ nhất" (Einzelgänger: 14 tags + mô tả chi tiết) lại thua; Short thắng lớn nhất (Historically, DKHD, Infographics) gần như không có metadata. => **Metadata KHÔNG giải thích viral ở Short; viral đến từ feed, không từ tìm kiếm.** [ĐO mô tả; kết luận SUY LUẬN]
Tiêu đề của ta (lab 15/12): 47-56 ký tự, nhiều dấu "," và ":" ("Culiacán 2019: bắt Ovidio Guzmán rồi thả ngay trong đêm" = 55), dài hơn trung vị outlier. Tiêu đề outlier ngắn, một mệnh đề, tính từ cực đoan ("Most", "Killing", "Crazy", "Shocking"), không dấu hai chấm. Ta đã bỏ `#Shorts` trong tags (có "Shorts" trong tags). [SUY LUẬN: tiêu đề chỉ hiển thị 1 dòng ở feed; không có dữ liệu A/B]

### 4.3 Dữ liệu bên thứ ba (nhãn thấp: observational, chưa kiểm)
- 32.203 Short, 1.733 kênh, 7-9/2026 (overseeros.com): tiêu đề dạng số-đầu 1,19x trung vị kênh so với tiêu đề khác (75/125 kênh); câu hỏi "Why" 1,08x, yes/no 0,96x; nghiên cứu khác của họ trên 18.436 Short: tiêu đề 21-40 ký tự dẫn ở view gộp nhưng so trong từng kênh cho kết quả khác; không tách riêng hashtag: https://www.overseeros.com/blog/best-youtube-shorts-title-formulas [SUY LUẬN: tương quan, không nhân quả; chỉ ra không có công thức tiêu đề mạnh]. Chênh 1,19x << 20-1000x giữa Short thắng/thua của ta, nên tiêu đề không phải đòn bẩy chính.

### 4.4 Short có xếp hạng tìm kiếm không? [ĐO với yt-dlp ytsearch, chưa đăng nhập, ngày 13/12]
Thử 15 Short outlier bằng truy vấn tự nhiên (từ khoá, không chép tiêu đề) lấy 25 kết quả đầu:
- **Chỉ 2/15 xuất hiện**, cả hai khi truy vấn = đúng tiêu đề (DKHD battery, Doggo Tech 85% Samsung: vị trí 1). 13/15 (Napoleon-Elba, buried alive, Petiot, Branson, Schopenhauer, boids, "kings poison", war crimes, Hưng Kể, Hi Story, bánh mì Berlin, giảm trừ gia cảnh, phím F-J...) KHÔNG nằm trong 25 kết quả đầu dù đã 1-3 năm tuổi và 1-22 triệu view.
- Kết quả tìm kiếm "napoleon elba" 12 dòng: 1 Short của History Matters (T9VqAjLhT4Y, 176 s "Why was Napoleon exiled instead of being executed?" 898k) ở vị trí 9; còn lại là phim, tài liệu dài. Bộ lọc "Under 4 minutes": 3/12 dòng là clip ngắn thật, Short của History Matters ở vị trí 4. Truy vấn "phím F J bàn phím gờ": vị trí 1 là Short 65 s của kênh nhỏ "Vì Sao Thế Nhỉ" (32 view) tiêu đề "Vì sao phím F và J trên bàn phím có gờ nổi?". "giảm trừ gia cảnh": Short 91 s của Tuấn Blogger (21 view) ở vị trí 8.
- **Các Short của ta đã đăng (2 ngày tuổi, 24-34 s)**: 0/7 xuất hiện trong 25 kết quả đầu kể cả khi truy vấn đúng tiêu đề (phím F-J, 1-2-3, bánh mì Berlin, giảm trừ gia cảnh, chấm cam micro, mặt bằng phở, Titanic). Short của kênh khác (32 view) lại hạng 1 cho truy vấn tương tự. [ĐO] Khả năng: ytsearch không phản ánh kết quả cá nhân hoá; kênh ta mới/nhỏ; chỉ mục 2 ngày; hoặc tìm kiếm Short chia khu riêng (Shorts shelf). Không phân biệt được trong dữ liệu này [GIỚI HẠN].
- **Kết luận [SUY LUẬN]**: với từ khoá chung ("napoleon elba") video dài thống trị 25 kết quả đầu; Short có thể lên hạng cao với truy vấn rất cụ thể ("vì sao phím F và J có gờ") ở tiếng Việt, nơi có ít đối thủ, nhưng dữ liệu của ta chưa cho thấy điều đó. Tìm kiếm không phải nguồn view chính của Short outlier (feed 99,9% theo YouTube). Đặt từ khoá vào tiêu đề là rẻ và không hại, nhưng đừng kỳ vọng nó đẩy view lên.

### 4.5 Bình luận ghim / video liên quan / mô tả (chỉ đề xuất)
- Đo trực tiếp: Short outlier không có link rõ ràng; mô tả Napoleon có câu dẫn "To find out watch..." (video dài) [ĐO]. Dữ liệu GH-759 và memory: Short -> Long ở 3 kênh của ta bằng 0 (#330). Related-video link phải đặt tay (Studio) [ĐO tài liệu]; chưa có dữ liệu chuyển Long.
- Đề xuất cho 1 Short mỗi kênh có Long cùng chủ đề: đặt "Video liên quan" tay (đã có kế hoạch #331); ghim bình luận có tên Long thay vì URL (URL ở bình luận bị lọc nhiều); dòng đầu mô tả có từ khoá tìm kiếm của Short (để Short có thể xuất hiện ở tìm kiếm), dòng 2 tên Long.

---------------------------------------------------------------------
## (1) Chuyển được cho 6 kênh
- **CL**: K1 (leo thang) và K2 (giấu chủ ngữ đến 30%) cho Short 40-55 s về băng đảng (ví dụ: "trùm nào sợ bị độc"; "băng nào giết nhiều nhất không phải băng bạn nghĩ"); K5 "Bạn là cớm/kẻ được mời vào băng". Giữ khuôn Yakuzapedia 13-26 s "nghịch lý + chi tiết nhìn thấy được" (719k = 41x sub).
- **MIM**: K3 chuỗi "để sửa X nên có Y" (lịch sử Wi-Fi, USB, phím) và K1 leo thang; giữ DKHD "một lỗi + so sánh + hành động".
- **CK**: K4 thang số có vật quen (tô phở, lương tháng) và K7 so sánh nực cười; thêm "bạn" từ câu 2; giảm số con số còn 3 trong 15 s đầu.
- **BUD**: không lời + cảnh AI liền có chuyển biến (PHÁP AN 2,79M = 193x) là khuôn đã thắng, nhưng 14 Short cùng khuôn: 3/14 chiếm hầu hết view [ĐO GH-759]; K6 (giai thoại tích) nếu dùng giọng người; không dùng khuôn Einzelgänger.
- **FS**: K8 tra cứu 10 s đúng mùa (tam tai 2027); không dùng lời "bói doạ".
- **VSD**: K6 (Hi Story) và K1 trên nhân vật/sự kiện Việt Nam; cần giọng người hoặc TTS có tính cách (chưa đo).

## (2) Khác gì quy trình hiện tại (v4/director/storytelling)
- Lời Short hiện = chuỗi dữ kiện + hedge cuối; chưa có "nhịp leo thang" và chưa có quy ước vị trí cú lật (65-90% độ dài).
- Giọng ở Short là bản tin (không "bạn", không hài); outlier là người kể có tính cách. Storytelling guide đã có 5 dạng mở đầu cho Long nhưng không có hình dạng nhịp cho Short.
- Metadata Short hiện dài/nhiều dấu; đã có hashtag "Shorts" trong tags. Chưa có bước kiểm "Video liên quan" cho Short từng video (kế hoạch #331 đã có).

## (3) Đề xuất cho v5 (để chủ kênh duyệt, không phải luật)
1. **Thử A/B giữa 2 bản lời cùng một nội dung** trên 3 chủ đề (1 CK, 1 MIM, 1 CL): bản A = lời hiện tại; bản B = một trong K1/K4/K5 có nhịp leo thang, "bạn" từ câu 2, cú lật ở 70-85% độ dài, câu cuối ngắn không hedge; hedge đưa xuống mô tả và chữ nhỏ trong hình. Dùng cùng giọng/khung 0; n>=3 bản B mỗi kênh.
2. **Thử một Short VSD K6 bằng giọng người** (chủ kênh đọc 40 s, hoặc cộng tác viên) cùng chủ đề với bản TTS để tách "giọng" khỏi "khuôn" (khớp đề xuất 2 của E-short).
3. **Tiêu đề Short: một mệnh đề 25-40 ký tự, không dấu ":", có từ cực đoan hoặc con số tròn**, kèm từ khoá chính ở đầu; không cần #Shorts (YouTube nhận diện theo tỉ lệ khung/độ dài; tài liệu chính thức không đề cập). Thử 3 Short như vậy ở mỗi kênh so với tiêu đề hiện tại.
4. **Đo vị trí tìm kiếm** của 10 Short của ta sau 7 và 28 ngày (ytsearch + Studio: Traffic source > YouTube search) để biết tìm kiếm có mang view không; nếu < 3% view từ search thì bỏ công đầu tư SEO Short.
5. **Related video bằng tay cho 100% Short có Long cùng chủ đề** và đo lượt bấm trong Studio (đã #331).

## (4) Không nên chép
- "Subscribe." nguyên văn hoặc "(and I respect your time)" của DKHD; nhãn kênh khác.
- Giọng mỉa/hài tự trào kiểu Fireship khi chủ đề là băng đảng/Phật giáo (sai ngữ cảnh).
- Chủ đề cực đoan của Infographics ("most war crimes", "monster") khi không có nguồn; chỉ chép CẤU TRÚC giấu chủ ngữ.
- Việc đọc nhanh/hết hơi 5 từ/s của Fireship bằng TTS (hỏng nghe).
- Nhồi 8 hashtag (Magnates, 273k) hoặc 14 tags (Einzelgänger, thua): không có dấu hiệu giúp; trang chính thức cảnh báo nhồi nhét.
- Khuôn PHÁP AN "AI Phật" nếu không gắn nhãn AI; 11/14 Short cùng khuôn chỉ 466-12k.

## (5) Giới hạn dữ liệu
- Phụ đề tự động sai tên riêng; mốc giây theo dòng phụ đề (±1 s), không phải khung hình.
- Không lấy được lời DKHD/Hưng Kể gốc, Doggo Tech; mẫu VN faceless chỉ 2 mới + GH-759.
- ytsearch không đăng nhập, theo máy/ngôn ngữ của tôi, không phải kết quả cá nhân hoá; 25 kết quả đầu; không có Short filter chính thức; Short của ta mới 2 ngày. Kết luận "Short hiếm khi xếp hạng tìm kiếm" cần kiểm lại bằng Studio Traffic source.
- Mẫu nhỏ (20 Short), chọn theo outlier (thiên lệch người sống sót); không có bằng chứng nhân quả cho từng yếu tố lời; Magnates/Einzelgänger/ColdFusion là đối chứng "kênh lớn Short thấp".
- Không đọc được trang Help trực tiếp cho Related video (404), phải qua tóm lược; Creator Insider/YouTube không có tài liệu chính thức về xếp hạng tìm kiếm Short.
- Mẫu hình ảnh/âm thanh ở E-short; không đo lại.

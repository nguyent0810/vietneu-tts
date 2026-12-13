# MIM Short: nghiên cứu viral (GH-759), 13/12/2026

Nhãn: [ĐO] = lấy từ yt-dlp metadata, phụ đề, ffmpeg. [SUY LUẬN] = tôi suy ra.
Dữ liệu thô và phụ đề là file cục bộ, không đưa vào repo.

## 0. Giới hạn (đọc trước)
- Tìm Short bằng ytsearch/trang kết quả rất nhiễu (kết quả lẫn video thường và nhạc thiếu nhi), tab Shorts của kênh không trả view khi --flat-playlist; phải lấy metadata từng video. Số Short everyday-tech được kiểm có metadata đầy đủ chỉ ~20. Danh sách này KHÔNG phải toàn bộ thị trường.
- KHÔNG tìm được Short tiếng Việt về everyday tech thắng trong 12–18 tháng: mọi Short VI tìm thấy (7 video) có 41k–110k views nhưng tuổi 630–2.600 ngày, v/ngày 31–117, ratio ≤1,7 (kênh nhỏ 666–1180 sub có 70–85k nhưng cũng rất cũ). Kết luận: lỗ trống hoặc công cụ không thấy [SUY LUẬN].
- Phụ đề bị 429 với Doggo Tech (NO0c1XlaoK0) và vài video khác; không có lời trích của Doggo.
- Số đo audio là cả Short (37–58 s), không phải 90 s đầu.

## 1. Outlier Short
Ratio = views/subs. "Tuổi" đến 13/12/2026. Dưới 12 tháng là chủ yếu: format DKHD mới 4–25 ngày.
| # | Video (id) | Kênh | Subs | Views | Tuổi (ngày) | v/ngày | Ratio | Dài (s) | Ngôn ngữ |
|---|---|---|---|---|---|---|---|---|---|
| 1 | This Mistake is Killing Your Phone's Battery (and I respect your time) (NAyDEBYiuZY) | DKHD | 51,4k | 8,39M | 25 | 335.483 | 163 | 56 | EN |
| 2 | Your Charging Habit is Killing Your Phone (and I respect your time) (l2AKqPVj_Kc) | DKHD | 51,4k | 2,50M | 17 | 147.228 | 48,7 | 56 | EN |
| 3 | Your Phone's Camera is Spying on You & Please Stop it (and I respect your time) (JPU77V5IpbM) | DKHD | 51,4k | 1,39M | 4 | 346.725 | 27,0 | 44 | EN |
| 4 | This Is the Cost of Making an iPhone (and I respect your time) (Ynaqy4m6jAw) | DKHD | 51,4k | 423k | 12 | 35.285 | 8,2 | 56 | EN |
| 5 | These Myths are Killing Your Phone (and I respect your time) (c2aG7ENtcIY) | DKHD | 51,4k | 270k | 8 | 33.759 | 5,3 | 55 | EN |
| 6 | Limit charging to 85%, Samsung "Protect Battery" (NO0c1XlaoK0) | Doggo Tech | 25,1k | 2,33M | 1763 | 1.324 | 93 (video cũ 4,8 năm) | 37 | EN |
| 7 | How To Limit iPhone Charging to 80%? (TiRiaWNl3Ro) | TechSimplify | 274k | 504k | 613 | 822 | 1,84 | 22 | EN |
| 8 | How to Clear System Storage on Android Phone? (vgxEwvQGT9I) | TechSimplify | 274k | 443k | 531 | 834 | 1,62 | 58 | EN |
| 9 | How To Find Hidden Apps On Android? (mFBdv25JJ88) | Technomentary | 314k | 251k | 613 | 410 | 0,80 | 57 | EN |
| 10 | Mã OTP là gì và vì sao không được chia sẻ cho bất kì ai (xduVSh3U9Mg) | Duy Luân Dễ Thương | 505k | 88k | 1563 | 57 | 0,18 | 83 | VI |
| 11 | Mạng chậm, lag? Wifi yếu phải làm sao? (wSWcHpxc2hk) | GiaoHeo | 857k | 110k | 1669 | 66 | 0,13 | 115 | VI |
| 12 | Cách Tự Động Điền mã Xác Minh OTP trên Android (H6DR4UuUAVA) | LE HOE CHANNEL | 44,1k | 76k | 860 | 88 | 1,71 | 47 | VI |
| ref | Why iPhones Get So Hot (3Yt5Aa2-Z9E) | Apple Explained | 1,54M | 571k | 1657 | 344 | 0,37 | 149 | EN (không phải Short ≤60 s) |
[ĐO] toàn bộ số trên.
Nhận xét:
1. [ĐO] Chuỗi DKHD đột biến: 5 Short cùng tên "(and I respect your time)" trong 25 ngày, kênh 51k sub, view 270k–8,39M. 4/5 video >400k. Đây là outlier Short rõ nhất tìm được; kênh gần đây chủ yếu đăng review/tin Samsung dạng Short và video thường, nên chuỗi này là hướng mới của kênh (tab Shorts: phần lớn là tin Samsung; chuỗi everyday-tech là số ít) [ĐO tab].
2. [ĐO] Short "How to + cài đặt" kiểu TechSimplify đạt 180k–500k nhưng sau 1,5–2,5 năm (v/ngày 250–830): ổn định nhưng không đột biến; nguồn là search.
3. [ĐO] Short VI everyday tech: v/ngày ≤117. Tức Short "Vì sao ..." của MIM ~900 view/24h đã cao hơn mọi Short VI mà công cụ thấy [SUY LUẬN, vì mẫu nhỏ].

## 2. Kịch bản (lời) top 5
Lấy từ phụ đề tự động (EN). Thiếu: Doggo Tech.
### 2.1 DKHD NAyDEBYiuZY, 56 s, 185 từ (~209 từ/phút) [ĐO]
- Hook 0–8 s nguyên văn: "There's one mistake that is slowly destroying your phone's battery and you're doing it every single day. Heat. And the numbers are quite shocking."
- Cấu trúc: (1) 0:00 hứa "một sai lầm", 0:04 trả đáp án một từ "Heat." ngay giây 4, (2) 0:08–0:24 số liệu: "lithium ion batteries stored at 45° Celsius lost 13.3% of their capacity in just 300 days. At 25° Celsius, that number was only 6.5%. That's almost twice the battery degradation", (3) 0:24–0:34 hệ quả đời thường: "you'll find yourself charging it more often", (4) 0:34–0:51 hành động: "Avoid gaming while charging... Don't leave it under direct sunlight and never leave it inside a hot car", (5) kết: "Your phone doesn't need more charging tricks. It needs less heat. Subscribe for more."
- Vòng mở/đóng: tiêu đề "mistake" -> "Heat" -> câu kết đối lập "needs less heat".
- Xưng hô "you" (số ít); không có "I" trong lời dù tiêu đề có "(and I respect your time)".
- Con số: 2 cặp số so sánh trong 12 giây (45°C vs 25°C, 13,3% vs 6,5%), kèm câu chốt "almost twice".
### 2.2 DKHD l2AKqPVj_Kc, 56 s, 160 từ (~181 từ/phút)
- Hook nguyên văn: "Your charging habits are destroying your phone's battery. Fast, keeping your phone at 100%." Rồi "Research on lithium ion batteries found cells stored at 100% charge retain only 80% of their capacity after one year at 25°C... compared to 96% when stored at 40%. That's a massive difference."
- Cấu trúc danh sách 3 ("Second, letting your battery reach zero... Third, using your phone while charging"), mỗi mục: thói quen + một con số nghiên cứu ("20% capacity loss after 120 cycles ... 287 cycles ... approximately 58% fewer cycles").
- Kết: "Stay away from these habits and subscribe for more." CTA subscribe rõ.
### 2.3 DKHD JPU77V5IpbM, 44 s, 160 từ (~234 từ/phút)
- Hook: "Your phone camera could spy on you, and here's how to catch it." Lời hứa kép trong 1 câu (nguy hiểm + cách phát hiện).
- Hành động theo bước: "green dot appears when an app uses your camera... tap on it or check your privacy settings", "revoke access from apps that don't need it", "never install apps from unknown sources".
- Kết bằng đảo ngược quan niệm: "your camera doesn't need to be physically covered. You need to be more aware. Subscribe for more."
- 1,39M view trong 4 ngày [ĐO]. Chủ đề riêng tư/lo ngại, không phải kỹ thuật pin.
### 2.4 TechSimplify TiRiaWNl3Ro (22 s) và vgxEwvQGT9I (58 s)
- Hook = tiêu đề đọc lại: "How to limit iPhone charging to 80%." (giây 0) rồi các bước bấm: "open the settings app... tap on the battery option... charging... set the limit to 80%... That's it." Không số liệu, không lý do, không CTA.
- vgx: "Running out of space. Clear system storage now. For this, open the settings app..." tám bước, 169 từ [ĐO].
- Lời hứa nằm hoàn toàn ở tiêu đề (câu hỏi tìm kiếm) [ĐO]; đây là Short phục vụ search, không phải khám phá.
### 2.5 Doggo Tech NO0c1XlaoK0
- Chỉ có tiêu đề "Limit charging to 85% 🔥 Samsung 'Protect Battery'" và audio; không có lời [KHÔNG LẤY ĐƯỢC].

## 3. Audio (cả Short, ffmpeg)
| Video | Dài | LUFS tích hợp | LRA | True peak | Im lặng >0,4 s @-40 dB |
|---|---|---|---|---|---|
| DKHD NAyD | 55,5 s | -14,4 | 4,2 | +0,2 | 0% |
| DKHD l2AK | 55,0 s | -15,3 | 4,4 | +0,3 | 0% |
| DKHD JPU7 | 43,6 s | -13,1 | 4,1 | +1,0 | 0% |
| Doggo Tech | 37,0 s | -9,4 | 6,8 | +0,5 | 0% |
| TechSimplify vgx | 58,0 s | -22,3 | 2,9 | -2,9 | 15,5% (12 khoảng) |
| TechSimplify TiRia | 22,0 s | -21,9 | 2,8 | -2,6 | 13,5% (4 khoảng) |
- [ĐO] DKHD mix to và đều (-13 đến -15 LUFS, LRA ~4) và liền mạch (0% lặng). Peak vượt 0 dBFS (+0,2 đến +1,0) nghĩa là chưa limit chặt. TechSimplify nhỏ hơn 7–8 LU và có khoảng lặng 13–15% (đọc từng bước). Doggo Tech to nhất (-9,4).
- Phụ đề DKHD có thẻ [music]: có nhạc nền dưới giọng [ĐO từ phụ đề]; tỉ lệ giọng/nhạc, SFX: [KHÔNG ĐO ĐƯỢC bằng ffmpeg không tách stem].
- Giọng (người/AI, nam/nữ) và cảm xúc: [SUY LUẬN] ngữ pháp và chọn từ trong phụ đề DKHD đều, nhưng không đủ để khẳng định giọng AI.
- Tốc độ [ĐO ước từ phụ đề]: DKHD 181–234 từ/phút (≈ 260–330 âm tiết/phút), nhanh hơn Long.

## 4. Hình và dựng
- Nhịp cắt [ĐO, scene>0,3 trong 30 s đầu, video 360p]: DKHD NAyD 11 cắt (~2,7 s/cảnh), DKHD l2AK 9 cắt (~3,3 s/cảnh). Tham chiếu Long Byte Sized 6 cắt/30 s.
- Khung hình DKHD NAyD [ĐO nhìn 6 khung, mỗi 5 s]: khung 1 = ảnh điện thoại cong trên bàn gỗ, từ "Destroying" trắng lớn phủ lên; sau đó nền TRẮNG sạch, đồ hoạ pin lithium-ion có nhãn đỏ ("Lithium-ion", "At 45C", "300 Days", "13.3%", "6.5%") hiện từng phần, rồi thanh đỏ "Remaining Battery". Tức đồ hoạ số liệu động chiếm hầu hết thời lượng, ít ảnh thật.
- Chữ trên hình [ĐO]: nhãn ngắn (1–3 từ) + số lớn, màu đỏ/đen trên nền trắng; có chữ chạy từng từ (word-by-word caption) ở khung đầu.
- Chuyển cảnh/màu: [SUY LUẬN từ khung] cắt cứng/nhấp nhô nhẹ, bảng màu đơn giản (trắng, đỏ, đen).
- Khung đầu: một từ khoá phủ ảnh thật gây tò mò (điện thoại cong).

## 5. Đóng gói
- Công thức tiêu đề DKHD [ĐO]: "[This Mistake | Your Charging Habit | These Myths] is Killing Your Phone('s Battery) (and I respect your time)". Ba mảnh: (1) đại từ "this/your" chỉ về người xem, (2) động từ cực đoan "killing/spying", (3) hậu tố cố định "(and I respect your time)" = cam kết ngắn, tạo nhận diện chuỗi. [SUY LUẬN] hậu tố đã thành thương hiệu series; 5 video đều dùng.
- Công thức TechSimplify [ĐO]: "How to [hành động] on [thiết bị]?" = câu hỏi tìm kiếm.
- Mô tả/chương: DKHD không có mô tả, không chương [ĐO]. Like/comment: NAyD 245k like, 6,9k comment (tỷ lệ comment 0,08%), JPU7 47k like, 1,1k comment [ĐO].
- Thumbnail: Short hiển thị khung video; không có thumbnail tuỳ biến [SUY LUẬN, chưa kiểm].

## 6. Cơ chế chuyển cho MIM và điều không nên chép
Đề xuất thử nghiệm A/B cho chủ kênh chọn (không phải luật):
1. **Khuôn "một lỗi + một con số + một hành động" trong 45–56 s** (DKHD): đáp án lộ ở giây 4 ("Heat."), số liệu so sánh 2 cặp ở giây 8–24, hành động ở giây 34–51, câu kết đối lập. So với khuôn hiện tại "Vì sao [đồ quen]..." (~900 view/24h): thử 5 Short "Đừng ...: lỗi nhỏ đang làm hỏng [thiết bị]" trên chủ đề pin/nhiệt/wifi/OTP, so view 24h.
2. **Hậu tố cam kết cố định cho cả loạt** (kiểu "(và tôi tiết kiệm thời gian của bạn)"). Thử một series 5 Short với hậu tố ngắn thống nhất để tạo nhận diện suggested; đo xem Short sau có tăng không.
3. **Mọi Short có ≥1 cặp số so sánh có nguồn** (45°C vs 25°C, 13,3% vs 6,5%) kèm câu "gần gấp đôi". Tốt cho TTS và đồ hoạ số liệu MIM đã có. Phải ghi nguồn thật trong mô tả, tránh số bịa.
4. **Nền trắng + nhãn đỏ/đen + chữ chạy từng từ ở khung đầu**: đồ hoạ số liệu MIM dựng được rẻ; thử một nhánh "nền sáng" khác phong cách tối hiện tại để A/B.
5. **Mix:** thử nâng lên -14 LUFS, limiter chặn peak ≤ -1 dBTP (DKHD vượt 0 dBFS, đừng chép phần đó); không im lặng dài. Không dùng mốc -22 LUFS của TechSimplify cho Short khám phá.
6. **Short "How to chỉnh cài đặt" (TechSimplify)** chỉ làm nếu muốn kênh search dài hạn: ổn định 400–800 view/ngày sau 1,5 năm [ĐO] nhưng không đột biến; hợp làm "Short chỉ đường tới Long" (loại L).
Không nên chép:
- Dạng đố "X viết tắt của gì?": MIM đã thua nặng, không có bằng chứng ngược ở dữ liệu này.
- Chủ đề "spying camera" nếu không có nguồn: dễ thành tin đồn; chỉ làm khi có hướng dẫn thật (chấm xanh) và nguồn hệ điều hành.
- Giữ nguyên hậu tố "and I respect your time" tiếng Anh (DKHD): nên tự đặt câu tiếng Việt riêng, không sao chép nhận diện kênh khác.
- Đừng suy diễn từ view 8,4M của một video (ratio 163): 4 video còn lại 270k–2,5M; kỳ vọng thực tế thấp hơn nhiều.

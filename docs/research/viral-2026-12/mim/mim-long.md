# MIM Long: nghiên cứu viral (GH-759), 13/12/2026

Nhãn: [ĐO] = lấy từ yt-dlp metadata, phụ đề, ffmpeg. [SUY LUẬN] = tôi suy ra, chưa kiểm.
Dữ liệu thô, phụ đề đã làm sạch và thumbnail là file cục bộ, không đưa vào repo.

## 0. Giới hạn
- Phụ đề bị 429 sau ~6 lượt: THIẾU phụ đề của Think Stream (j-rtdTicDPk), Exploded Works (Lv8aTcYV_MI). Chỉ có 4 Long có lời trích (hx_zms-ShEU, D_7OuxvKYLQ, gsZ618gEaMo, GBTiXjtc21s); chưa đủ 5. Hai video thiếu chỉ có chương + mô tả + số đo audio.
- Không tìm được Long tiếng Việt về everyday tech đạt ratio view/sub cao trong 12–18 tháng. Hit VI mạnh đều từ kênh khổng lồ (ratio <0,3) hoặc quá cũ (Hiếu WiFi 2431 ngày, Soi Sáng 2000–2600 ngày). Đây là khoảng trống thị trường, nhưng cũng có thể là hạn chế của công cụ tìm kiếm [SUY LUẬN].
- "Tuổi" tính đến 13/12/2026. Ratio = views/subs hiện tại của kênh.

## 1. Outlier (12–18 tháng gần đây, trừ chỗ ghi chú)
| # | Video (id) | Kênh | Subs | Views | Tuổi (ngày) | v/ngày | Ratio | Dài | Ngôn ngữ |
|---|---|---|---|---|---|---|---|---|---|
| 1 | The iPhone Battery Setting Apple Doesn't Tell You About (hx_zms-ShEU) | The Passive Explainer | 53k | 1,20M | 180 | 6.673 | 22,7 | 10:38, 8 chương | EN |
| 2 | Daniel Brooks: Why Scammers Wait 3 Seconds Before Speaking (9CdH2qfi0MU) | Daniel Brooks | 262 | 2,89M | 95 | 30.430 | 11.034 (kênh gần như mới; chủ đề scam) | 22:11 | EN |
| 3 | Elon Musk Just Killed Your Internet Bill, Starlink Mini (WP26cTmoAh0) | Volt Front | 2,2k | 458k | 162 | 2.825 | 206 | 9:12, 6 chương | EN |
| 4 | Every Wi-Fi Generation Explained in 8 Minutes (D_7OuxvKYLQ) | Byte Sized Explainer | 195k | 1,38M | 367 | 3.756 | 7,1 | 8:22, 8 chương | EN |
| 5 | Every Mobile Network Explained in 8 Minutes (4BZg9YQy5WY) | Byte Sized Explainer | 195k | 1,34M | 302 | 4.427 | 6,9 | 8:12, 6 chương | EN |
| 6 | Why Phone Battery Stops at 100% (j-rtdTicDPk) | Think Stream | 232k | 1,32M | 210 | 6.267 | 5,7 | 12:07 | EN |
| 7 | ВСЕ поколения WIFI: объясняю за 9 минут (694bqG1n5LE) | Vik Bil | 63,9k | 511k | 358 | 1.427 | 8,0 | 9:12, 9 chương | RU (bản "Every X in N minutes" của Byte Sized) |
| 8 | Your iPhone Keeps Saying "Storage Full" (1tpuyjbE9zQ) | Laura Smith | 112k | 408k | 214 | 1.907 | 3,6 | 10:07, 7 chương | EN |
| 9 | How WiFi Actually Works, 3D Animation (Lv8aTcYV_MI) | Exploded Works | 35,7k | 726k | 12 | 60.502 | 20,3 (mới 12 ngày, chưa ổn định) | 25:24, 12 chương | EN |
| 10 | Tại sao Wifi 7 sẽ thay đổi cuộc sống tương lai? (GBTiXjtc21s) | Kiến Thức Thú Vị | 2,74M | 500k | 298 | 1.680 | 0,18 | 11:31 | VI |
| 11 | Sự thật lý do về chai pin trên iPhone/Android (gsZ618gEaMo) | Vật Vờ Studio | 2,34M | 557k | 564 | 988 | 0,24 | 10:13, 7 chương | VI |
| 12 | TẠI SAO SỰ SỤP ĐỔ CỦA BPHONE LÀ ĐIỀU HIỂN NHIÊN? (tK3Nnm91sjc) | Bee Khám Phá | 259k | 946k | 171 | 5.533 | 3,65 | 14:36 | VI (kinh doanh công nghệ, không phải everyday tech) |
| ref | Does Fast Charging ACTUALLY Ruin Your Battery? (UpqaQR4ikig); The Problem with these Smartphone Batteries (zPAY2VxfFBk) | MKBHD | 21,5M | 9,48M; 2,40M | 1724; 310 | 5.501; 7.739 | 0,44; 0,11 | 12:46; 8:31 | EN, kênh khổng lồ, chỉ mẫu cấu trúc |
| ref | Is Fast Charging Killing the Battery? A 2-Year Test (kLS5Cg_yNdM) | HTX Studio | 3,34M | 5,58M | 401 | 13.922 | 1,67 | 7:41, 7 chương | EN |

[ĐO] mọi số trên (yt-dlp -j). Quan sát chung:
1. [ĐO] 9/12 outlier dài 8–12 phút (trừ Daniel Brooks 22', Exploded 25', Bee 14'). Bằng chứng nhỏ nhưng nhất quán với báo cáo trước: MIM nên thử 10–13 phút cho chủ đề một-vật-một-cơ-chế.
2. [ĐO] 4 outlier ratio cao nhất kênh thật (Passive, Byte Sized ×3, Vik Bil) đều là một khuôn: chương đều ~50–80 s, 6–9 chương, tiêu đề hứa hành động hoặc "trọn bộ N phút".
3. [ĐO] VI everyday tech: gần như không có Long VI mới nào >500k trong 12 tháng ngoài KTTV (Wifi 7, kênh 2,7M sub, thuộc loại thời sự công nghệ) và Vật Vờ (pin, test 2000 giờ của kênh TQ). Hầu hết hit VI về pin/wifi nằm ở 2019–2022.

## 2. Kịch bản (lời) của 4 video có phụ đề
### 2.1 The Passive Explainer, iPhone battery setting (hx_zms-ShEU)
- Hook 0–30 s (nguyên văn, [ĐO]): "You unplug your iPhone at 7:00 a.m. fully charged. By noon, it's at 40%. By 3:00 p.m., you're hunting for a charger. And you haven't even done anything. A few texts, some scrolling, maybe a phone call. Sound familiar? Here's what nobody tells you. Your iPhone is not dying because the battery is bad. It's dying because there are settings running in the background right now, draining your battery constantly, that you never turned on intentionally, and probably don't even know exist."
- Lời hứa (0:30–0:52): "In the next few minutes, I'm going to show you exactly which ones they are, where to find them, and how to turn them off... Six battery killers hiding in your iPhone settings right now. Each one takes under a minute to fix. Together, they can add hours to your battery life every single day."
- Cấu trúc [ĐO từ chương]: 8 chương (0, 0:55, 2:13, 4:00, 5:00, 6:10, 7:20, 8:55), tức chương mở 55 s rồi 70–120 s/chương. Mỗi chương: tên cài đặt, cơ chế 1–2 câu, đường dẫn bấm ("Go to settings. Tap general. Tap background app refresh.").
- Câu ngắn dạng khẩu lệnh (ví dụ "Go to settings. Tap general."): [ĐO] nhiều câu 2–4 từ xen câu dài ~20 từ. Xưng hô "you" thẳng người xem, "I" cho tác giả.
- Con số: ít, kể bằng tình huống giờ giấc (7 a.m., 40% lúc trưa) hơn thống kê.
- Chuyển cảnh: "Let's start with the biggest one." "This is the number one battery killer."
- Kết/CTA [ĐO]: "Do all six right now and check your battery at the end of today... Subscribe if you want more of this. Every week I find the settings on your devices that are working against you... drop a comment. How was your battery before? Tell me your percentage by noon."
- Tốc độ: ~181 từ/phút cả video, 171 từ/phút 90 s đầu [ĐO ước từ phụ đề].
### 2.2 Byte Sized Explainer, Every Wi-Fi Generation (D_7OuxvKYLQ)
- Hook [ĐO]: KHÔNG có hook. Giây đầu: "Wi-Fi 1. Wi-Fi 1 came out in 1999, and this was the first time people could connect to the internet wirelessly. It operated in the 2.4 GHz frequency band and delivered speeds up to 11 megabits per second..." Lời hứa nằm hoàn toàn ở tiêu đề + thumbnail (lưới 8 router). Video chạy ngay vào danh sách.
- Mỗi chương (6–9 câu): năm ra đời, băng tần, tốc độ, "However..." nêu hạn chế, rồi "That's why..." dẫn sang thế hệ sau. Chuyển cảnh bằng chính hạn chế của chương trước, nên nghe như một chuỗi nhân quả, không phải danh sách rời.
- Con số: nhiều, nói đủ đơn vị ("11 megabits per second", "2.4 GHz"), nhưng gắn ngay hệ quả đời thường ("enough for simple things like browsing the web and sending emails").
- Kết/CTA [ĐO]: lời khuyên mua hàng ("For most people, Wi-Fi 5 or Wi-Fi 6 is more than enough"), rồi "By the way, I made other cool videos, too, so don't forget to watch it later, okay?" Không kêu gọi subscribe/comment.
- Tốc độ ~218 từ/phút (đã trừ nhiễu tag [music], ước 190–200 thực) [ĐO ước]. Ratio 7,1 với kết cấu cực đơn giản: nội dung đã đủ khi tiêu đề là truy vấn tìm kiếm.
### 2.3 Vật Vờ Studio, Chai pin (gsZ618gEaMo), VI
- Hook [ĐO]: "Từ trước đến nay thì có quá nhiều những thông tin cho rằng là bạn vừa sạc vừa dùng điện thoại này sẽ gây chai pin hơn. Hay là sử dụng điện thoại theo cái kiểu là để cạn 0% sau đó sạc đầy lên 100% mới rút ra dùng thì nó mới đỡ chai pin hơn. Nhưng thực hư câu chuyện này có đúng hay không thì hôm nay bọn mình sẽ mang đến đây những cái lời giải thích nó thỏa đáng nhất... làm rõ được rất nhiều những yếu tố mà anh em đang cãi nhau về vấn đề pin..."
- Cơ chế neo: niềm tin gây tranh cãi trên diễn đàn ("anh em đang cãi nhau") + nguồn: "bài test của một kênh Trung Quốc... 2000 giờ, mô phỏng 250 ngày, 2–3 nhóm, mỗi nhóm 4 điện thoại". Sức nặng nằm ở dữ liệu thử nghiệm, không ở giọng người nói.
- Xưng hô "anh em", "bọn mình". Kết [ĐO]: hỏi ý kiến, "có muốn vật vờ đầu tư để test một bài test khủng khiếp như thế này không", like + sub, link ủng hộ kênh Trung Quốc.
- Tốc độ ~330 từ/phút (cao; từ tiếng Việt = âm tiết) [ĐO ước]. Dùng nhiều chữ đệm "cái", "những" [ĐO].
### 2.4 Kiến Thức Thú Vị, Wifi 7 (GBTiXjtc21s), VI
- Mở bằng quảng cáo nhà tài trợ ~15 s (0:00–0:15) rồi hook [ĐO]: "Chào các bạn. Gần đây giới công nghệ hay nhắc đến một thứ có tên là Wi-Fi 7. Vậy đó là gì? Và tại sao nó được cho là một cuộc cách mạng thay đổi cuộc sống? Chúng ta hãy cùng tìm hiểu các bạn nhé."
- Phép ẩn dụ gia đình xuyên suốt [ĐO]: "bố nó là Wi-Fi 6, ông nó là Wi-Fi 5, cụ nó là Wi-Fi 4... thằng cháu Wi-Fi 7 xịn sò... phải đào mộ xem các cụ ngày xưa sống khổ sở ra sao"; đùa "tải mấy cái phim Nhật chắc phải chờ đến Tết Công Gô". Dựng theo lịch sử thế hệ (cùng khuôn Byte Sized) nhưng có giọng hài.
- Kết [ĐO]: chèn bán bộ ấm trà (affiliate) rồi "Cảm ơn các bạn đã xem video". Không CTA kiểu hỏi lại.
- Tốc độ ~239 từ/phút gồm cả quảng cáo [ĐO ước].

## 3. Audio (đoạn 90 s đầu, ffmpeg ebur128 + silencedetect -40 dB/0,4 s)
| Video | LUFS tích hợp | LRA | True peak | Im lặng >0,4 s @-40 dB |
|---|---|---|---|---|
| Byte Sized Wi-Fi (D_7Ox) | -21,0 | 1,8 | -3,7 dBFS | 0% (không có khoảng lặng thực) |
| Think Stream battery 100% | -11,7 | 2,4 | -0,1 | 0% |
| Vật Vờ pin | -17,0 | 8,1 | 0,0 | 0,8% |
| KTTV Wifi 7 | -9,6 | 9,6 | +0,2 | 0% (gồm quảng cáo to đầu video) |
| Exploded Works WiFi | -14,3 | 2,4 | -1,7 | 0% |
(hx_zms-ShEU tải audio bị 403, không có số đo.)
- [ĐO] Mức to rất khác nhau: -9,6 đến -21 LUFS. Video nhỏ tiếng nhất (Byte Sized, -21) vẫn là outlier ratio cao: loudness không phải yếu tố thắng.
- [ĐO] Không video nào có im lặng thực (nền nhạc liên tục), nên không tách được "chỗ im lặng chiến thuật". Phụ đề Byte Sized có thẻ [music] dày: nhạc nền liên tục dưới giọng [ĐO từ phụ đề].
- [SUY LUẬN] Tỉ lệ giọng/nhạc, thể loại nhạc, SFX: không tách được stem bằng ffmpeg; nghe phổ không đủ kết luận. Giọng Byte Sized, Volt Front, Think Stream nghe qua phụ đề (tên riêng, ngắt câu đều) nhiều khả năng là TTS hoặc giọng AI nhưng chưa xác nhận [SUY LUẬN]. Vật Vờ và KTTV là giọng người thật (có chữ đệm, đùa) [ĐO từ phụ đề].
- Tốc độ đọc [ĐO ước từ phụ đề]: EN 171–218 từ/phút (≈ 250–310 âm tiết/phút); VI 239–330 âm tiết/phút. Mốc cho TTS: MIM nên đo lại tốc độ thực của TTS mình so với 180–220 từ/phút EN.

## 4. Hình và dựng
- Nhịp cắt: [ĐO] 30 s đầu Byte Sized Wi-Fi có 6 cắt cảnh (scene>0,3), ≈ 5 giây/cảnh. Hình của Byte Sized: ảnh router theo thế hệ + sơ đồ [SUY LUẬN từ khung hình tile, không xem hết]. Chương đều ~50–80 s.
- Chương: [ĐO] 6–9 chương cho video 8–12 phút; Exploded Works 12 chương/25 phút (~125 s/chương).
- Hình: Passive Explainer, Byte Sized, Exploded Works = đồ hoạ/hoạt hình 3D/ảnh thiết bị, ít mặt người [SUY LUẬN từ thumbnail và mô tả]. Không có phân tích tỉ lệ b-roll/ảnh/chữ định lượng (không tải video dài).

## 5. Đóng gói
Công thức tiêu đề [ĐO từ danh sách]:
1. "Every [X] Explained in [N] Minutes" (Byte Sized, ratio 7,1 / 6,9 / 3,8; Vik Bil sao chép sang tiếng Nga, ratio 8,0).
2. "[Vật quen] + [cài đặt/thứ ... không nói cho bạn]" (Passive Explainer 22,7).
3. "Why [triệu chứng quen]?" (Think Stream "Why Phone Battery Stops at 100%", 5,7).
4. "Does X ACTUALLY ...?" (MKBHD; chỉ làm mẫu cấu trúc).
Thumbnail [ĐO nhìn ảnh]:
- Passive Explainer: chữ rất lớn "DO THIS NOW" (đỏ/đen/trắng) + pin đỏ thành pin xanh + dòng chữ "Battery lasts ALL day". Một ý, trước-sau.
- Byte Sized: lưới 8 ảnh router có nhãn "Wi-Fi 1…7", không câu hỏi. Đóng gói như tra cứu/danh mục.
- Think Stream: "FAKE 100 vs REAL 107" trên ảnh iPhone, hai nửa so sánh, nền ngọc lam + vàng.
- Vật Vờ (VI): "SỰ THẬT VỀ CHAI PIN" + hai nửa 0°C xanh vs 35°C lửa đỏ + biểu tượng nhiệt kế.
- KTTV (VI): chữ vàng "Wifi 7 là gì mà ai cũng nói?" trên nền đen, không hình, kênh 2,7M; thắng nhờ kênh lớn nên không chép [SUY LUẬN].
- Exploded Works: chữ lớn "HOW IT WORKS" + ảnh router mổ cắt (AI) có viền sáng.
Mô tả/chương [ĐO]: tất cả outlier ratio cao đều có chương (Passive, Byte Sized, Exploded, Laura Smith, Vik Bil) với tên chương = tên đồ vật hoặc hành động ("Background App Refresh", "Wi-Fi 6E"). Mô tả của Passive Explainer lặp lời hứa "six settings ... same day". Laura Smith và KTTV gắn bán hàng/workshop trong mô tả hoặc cuối video (nguồn thu, không ảnh hưởng lan truyền, [SUY LUẬN]).

## 6. Cơ chế chuyển cho MIM Long và điều không nên chép
Cơ chế (đề xuất thử, không phải luật):
1. **Khuôn "trọn bộ có thứ tự" cho vật quen** ([ĐO] ratio 6,9–8,0 ×3): "Mọi đời [Wi-Fi/USB/cổng sạc/mạng di động] trong 9 phút". Mỗi chương một đời + hạn chế dẫn sang chương sau. Hợp TTS + ảnh sản phẩm + bảng số, rẻ dựng. Hiện chưa có bản VI chất lượng cao trong 12 tháng [ĐO yếu].
2. **Lời hứa bằng hành động đo được + cho người xem tự kiểm** ([ĐO] Passive 22,7): thêm đoạn "mở Cài đặt, tìm X, bạn thấy số mấy?" và CTA bình luận con số của chính họ (Passive kết bằng "Tell me your percentage by noon").
3. **Chủ đề "triệu chứng + số lạ"** (Think Stream "FAKE 100 vs REAL 107"): thumbnail có một con số gây vô lý (107%). Thử A/B thumbnail số-vô-lý vs thumbnail chữ.
4. **Bằng chứng thử nghiệm làm trục** (Vật Vờ, HTX 2-year test): MIM không tự test nhưng có thể kể lại test của bên thứ ba có nguồn (kênh TQ 2000 giờ), ghi nguồn rõ.
5. **Độ dài 8–12 phút, 6–9 chương đều**, thử 3 video; so CTR/AVP với Long 15–20 phút hiện tại (CTR 1,2%).
Không nên chép:
- Chương "affiliate" cuối video như KTTV (ấm trà) và quảng cáo đầu video: không liên quan, làm giảm tin cậy [SUY LUẬN].
- Không hook nào như Byte Sized (vào thẳng danh sách) nếu không có tiêu đề/thumbnail truy vấn mạnh: kênh nhỏ khó có lượt tìm kiếm tương đương [SUY LUẬN].
- Giọng uy tín cá nhân (MKBHD) và tiêu đề "Apple không nói cho bạn" khi cơ chế không chứng minh được (cổng sự thật tiêu đề).
- Kênh 262 sub có 2,89M (Daniel Brooks): ngoại lệ do chủ đề scam bắt trend + có thể đẩy từ nguồn khác; không có cơ sở chuyển [SUY LUẬN].
- Không đưa lời khuyên sức khoẻ/tài chính (giữ ranh giới hiện có).

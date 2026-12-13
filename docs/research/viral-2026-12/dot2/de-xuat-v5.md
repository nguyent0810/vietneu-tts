# Đề xuất quy trình v5 (ĐỀ XUẤT, chờ chủ kênh duyệt)

Ngày: 13/12/2026. Refs #763. Kế tiếp `creator_v2/docs/pm/2026-12-11-quy-trinh-render-v4-de-xuat.md`. Bằng chứng: [tong-hop-dot2.md](tong-hop-dot2.md) và các báo cáo A-B, C, D, E, F cùng thư mục.

Mọi mục dưới đây là **đề xuất** để chủ kênh chọn. Không mục nào là luật hay cổng mới; không thay công cụ nào đang có, chỉ cắm thêm hoặc dùng khác đi. Chưa đổi dòng code nào.

## (a) Luận điểm

Đợt 2 cho thấy khoảng cách giữa ta và video thắng không nằm ở nguyên lý (guide đạo diễn và storytelling đã đúng hướng) mà ở **thực thi ở ba chỗ người xem cảm nhận ngay**: (1) hình có "làm việc" không (vẽ ra cơ chế, bằng chứng, số) hay chỉ là không khí và chữ; (2) lời có nhịp leo thang và lời hứa đến sớm không, hay là chuỗi dữ kiện đồng cấp rồi hedge; (3) bao bì (thumbnail, tiêu đề) có một tiêu điểm đọc được ở 168 px và mỗi phương án Test & Compare có một lời hứa khác nhau không. Với Short, trước khi đoán thêm khuôn, cần đo những thước chưa từng đo trên 17 Short đã đăng và tăng cỡ mẫu, vì dải 300-1100 view phẳng ở mọi khuôn và kênh khổng lồ cũng chỉ ~1% sub. Vì mẫu nhỏ, v5 nên là một loạt thí nghiệm một biến, không phải một bộ quy tắc.

## (b) Thay đổi theo bước quy trình

Ký hiệu chi phí: **0** = sửa cách làm/cách viết brief; **thấp** = dưới 1 giờ công cụ hoặc đọc số Studio; **vừa** = vài giờ dựng hoặc một cảnh mới; **cao** = nhiều video hoặc code mới.

### LONG

| Bước | Thay đổi (đề xuất) | Vì sao (bằng chứng) | Làm thế nào với công cụ sẵn có | Chi phí |
|---|---|---|---|---|
| Chọn đề | Mỗi Long ghi nhãn **S** (search: tiêu đề khớp câu người Việt gõ) hoặc **B** (browse: nghịch lý + số quen); không trộn. | YouTube phân biệt Search (ít impression, CTR cao) và Home/Suggested (nhiều impression, CTR thấp) - D 1.3, mục 4. | Thêm một dòng trong `plan.md`. | 0 |
| Chọn đề | Trước khi sửa bao bì, **kéo CTR theo nguồn** (Home/Suggested/Search) cho 10 Long gần nhất mỗi kênh. | Chưa có dữ liệu để biết vấn đề là bao bì hay phân phối - D mục 4, 9. | Studio > Analytics, xuất bảng; không đụng video đã đăng. | thấp |
| Lời | Một **câu lời hứa** (người xem sẽ biết điều gì) trong ≤90 s sau cold open, viết thành câu thật, không phải bản tin. | 6/11 video có lời hứa 30-120 s; script ta ~60-90 s, chậm hơn Magnates/Trạm Cuối - A mục 1, 5. | Một câu cuối CH00 trong brief cho agy Gemini; giữ giọng "artist" đã chốt. | 0 |
| Lời | **Gọi lại cold open ở ~50%** (CL trước) rồi trả lời bằng thông tin mới; kết callback cảnh mở bằng thông tin mới. | Fern lặp cold open ở 50% rồi "bingo" ở 75%; Thoughty2 callback cuối - A mục 2. | Clip/ảnh mở dùng lại trong `scenes`; không cần render thêm nguồn. | thấp |
| Lời | Chi tiết giác quan hoặc giai thoại ở 50-75% (CL, BUD, VSD); MIM/CK dùng con số hoặc màn hình. | Tra Án (mùi, bùn), iamhamy (giày cỡ 14) - A mục 2. | Ghi vào brief ý "một chi tiết kéo" mỗi chặng, không quy định vị trí cứng. | 0 |
| Lời | Giữ: số nói thành lời, nguồn nói ra thành lời, kết bằng nghịch lý hoặc hình địa điểm thay vì lời khuyên đạo đức. | Nét riêng của ta so với kênh VN lớn; Trạm Cuối, iamhamy - A mục 2, 5. | Giữ như hiện nay. | 0 |
| Đạo diễn hình | Thêm **một câu hỏi** ở lượt 3a: "cảnh này là vật làm việc (cơ chế, bằng chứng, số) hay không khí + chữ?" và ghi **một dòng "grade chung của video"**. | 3/12 khung của ta là cơ chế/số thật; mẫu ngoài ép mọi nguồn vào một grade - C mục 3, 4. | Ghi vào `director.md`; `variety.py next-look` vẫn dùng như cũ để chọn look. | 0 |
| Đạo diễn hình | Cold open dựng từ **bằng chứng chính của đề** (tài liệu gốc, bản đồ, biểu đồ đầu tiên), không từ ảnh chung. | 4/4 video mẫu mở bằng bằng chứng - C mục 3. | Tư liệu từ `media_search.py`, Commons/OSM; không dùng nguồn bản quyền không rõ (C mục 8). | thấp |
| Dựng cảnh | **Vẽ cơ chế thay vì mô tả**: bản đồ nhiệt thật, sơ đồ luồng, lưới điểm; MIM/CK "một biểu đồ = một ý, vẽ dần theo lời, giữ đủ lâu". | "BẢN ĐỒ NHIỆT" của ta là chữ; PolyMatter vẽ chính cái đó - C mục 4. | Kho sẵn có: `map`, `heat`, `bars`, `ledger`, `candles`, `counter`; chỉ đổi cách dùng (vẽ dần). | vừa |
| Dựng cảnh | Thử **một cảnh "vật tang chuyển động"** (tờ giấy/cửa sổ nằm trong không gian nhẹ, camera lia, chữ nhấn đúng chỗ nói) cho MIM và CL. | LEMMiNO 43,6M, chữ luôn là vật thể - C 2.1. | Thử trên một chương, theo tiền lệ `escape`, `zoom`, `desk`; không thay cảnh hiện có. | vừa |
| Dựng cảnh | **Nhãn nguồn nhỏ** dưới biểu đồ/ảnh tư liệu. | 3/6 video mẫu; ta có nguồn thật nên rẻ - C mục 7. | Một dòng chữ nhỏ trong cảnh. | thấp |
| Dựng cảnh | Nhịp dày hơn ở 30-40 s đầu rồi hạ (thử, chưa chắc). | Chỉ 1 video (Magnates 72 → 11 cắt/phút) - C mục 3.5. | Chỉ thử trong thí nghiệm có đối chứng. | thấp |
| Âm thanh | Không đổi mức to (-14 LUFS), nhạc 16 dB dưới giọng. Thêm **đồng hồ tham chiếu** (không phải cổng): chạy cùng script đo 150 s đầu trên bản render của ta để so bảng B. | Mức to không tương quan view; 16 dB nằm trong 14-20 dB - A mục 4, 6. | Dùng `aud.py` của mảng A (ffmpeg ebur128, silencedetect), chạy tay khi muốn. | thấp |
| Đóng gói | Thumbnail dựng như **một cảnh đạo diễn riêng**: chữ ≤5 từ, **một vật trung tâm** 40-60% khung, một mảng màu rực; bỏ nhãn mono nhỏ. | 32 mẫu - D 2.1, 3, 5. | Dựng bằng HyperFrames/PIL như hiện nay, đổi bố cục; vật là đồ hoạ tự vẽ (điện thoại hiện hai mức giá), không logo hãng. | vừa |
| Đóng gói | Duyệt thumbnail bằng **contact sheet 168 px** cạnh 6-10 thumbnail top cùng ngách. | Nhãn nhỏ thành vệt ở 168 px - D mục 3. | Một lệnh PIL ghép lưới; bước nhìn của người duyệt. | thấp |
| Đóng gói | Test & Compare: **3 phương án = 3 angle** (nghịch lý số / ích lợi / hình trước-sau), không đổi vài chữ cùng khung. | Test tối ưu theo watch time share; ba thumbnail của ta cùng khuôn - D 1.6, mục 3. | Tạo ba thumbnail khác angle; đăng ký video nào đang test. | vừa |
| Đóng gói | Tiêu đề + thumbnail là **hai nửa của một câu hỏi** (thumbnail thêm chi tiết khác, không lặp tiêu đề); từ khoá chủ đề ở nửa đầu. | Magnates 18/19, ColdFusion 11; kênh gang lặp tiêu đề không vượt ~3x - D 2.1. | Khi đặt tên ở bước đóng gói. | 0 |
| Đóng gói | Dòng đầu mô tả và chương có 1-2 cụm người VN thật gõ tìm. | Độ liên quan = tiêu đề, mô tả, nội dung khớp truy vấn - D 1.4. | Sửa mẫu mô tả hiện có. | 0 |
| Đăng/đo | Ghi **dự đoán trước** và đọc CTR theo nguồn ở 24h (Home + Suggested) rồi 7 ngày; thumbnail video cũ chỉ thử sau khi chủ kênh cho phép. | Help 12340300; luật hiện hành không sửa video đã đăng nếu chưa hỏi - D 1.5, 5.9. | Bảng ghi trong issue thí nghiệm. | thấp |

### SHORT

| Bước | Thay đổi (đề xuất) | Vì sao | Làm thế nào với công cụ sẵn có | Chi phí |
|---|---|---|---|---|
| Chọn đề | Chọn ngách nơi có "đối tượng quen" nhìn thấy được (tô phở, điện thoại, tờ tiền). | Hit lớn là hình chuyển động nhận ra ngay + hài/lạ - E mục 3. | Trong spec, ghi đối tượng của khung 0. | 0 |
| Lời | Thử khung **"leo thang"** (K1 giải pháp-lỗi-tệ hơn-phi lý) hoặc K2 (giấu chủ ngữ tới ~30%); cú lật ở 65-85%; nhịp mới mỗi 6-10 s; ≤3 con số ở 15 s đầu; câu cuối ngắn không hedge. | 4 hình dạng thắng - F 1.2, mục 2. | Brief cho agy Gemini từ một câu chuyện ngắn + mẫu giọng (stance nghệ sĩ), không danh sách luật. | 0 |
| Lời | Hedge/"giả định" chuyển xuống mô tả và chữ nhỏ trong hình. | Hedge ở câu 2 làm gãy nhịp; outlier không kết bằng caveat - F 3.1. | Spec: trường mô tả và dòng chữ nhỏ. | 0 |
| Lời | "Bạn" từ câu 2 khi hợp (người xem thật, không persona bịa). | 0-1/8 câu "bạn" trong lời ta - F 3.1; ràng buộc `feedback-viewer-angle-not-fictional`. | Trong brief. | 0 |
| Âm thanh | **Đo trước** trên 17 + 28 Short lab: thời điểm từ đầu tiên, số lặng >0,3 s, từ/s ở 3 s đầu, cắt/10 s. Đây là đo, không phải cổng. | 8/8 outlier có lời ở 0,0-0,2 s; ta chưa đo - E mục 2, 3. | `ffmpeg silencedetect` + phụ đề; script nhẹ như `e_measure.py` của mảng E. | thấp |
| Âm thanh | Thử **giọng người** (hoặc giọng có tính cách) so với TTS trên cùng nội dung. | Outlier VN đo được đều là người thật hoặc không lời - F 1.2 (9), E mục 3. | Một Short thu giọng người, bản TTS làm đối chứng. | vừa |
| Hình/dựng | Khung 0 có đối tượng chuyển động hoặc chữ rất lớn cùng lúc với lời đầu. | 8/8 đo được - E mục 2. | Clip Flow đã có ngân sách, hoặc đồ hoạ đếm số cuộn; bỏ đầu im. | thấp |
| Hình/dựng | Không đầu tư loop thị giác; không thêm quãng lặng cưỡng ép. | SSIM đầu-cuối 0,15-0,70; không nguồn chính thức - E mục 2, 4. | Giữ như hiện nay. | 0 |
| SEO/khám phá | Tiêu đề một mệnh đề ngắn (khoảng 25-40 ký tự), từ khoá chính ở đầu, ít dấu ":"; không nhồi hashtag/tags. | Outlier trung vị 37 ký tự, metadata gần như trống; tiêu đề số-đầu chỉ 1,19x - F 4.2, 4.3. | Chỉ là thử, không phải luật (xem thí nghiệm 9). | 0 |
| SEO/khám phá | Gắn "Video liên quan" bằng tay cho Short có Long cùng chủ đề; đo lượt bấm. | Short→Long = 0 (#330); liên kết phải đặt tay - F 4.1, 4.5. | Studio > Content (kế hoạch #331 sẵn có). | thấp |
| Đăng/đo | **Tăng n lên ≥5 mỗi nhánh**; đọc trung vị và tỉ lệ ≥1k của lô, không chấm pass/fail từng Short. | n=1-3 không phân biệt 800 với 1100 - E mục 3. | Ghi sổ qua `shorts_lab.py`. | 0 |
| Đăng/đo | Sau 7 và 28 ngày đo Traffic source > YouTube search của 10 Short; nếu search <3% view thì không đầu tư SEO Short. | ytsearch chưa đăng nhập, kết luận chưa chắc - F 4.4. | Studio. | thấp |

## (c) Thí nghiệm nên chạy trước (mỗi thí nghiệm một biến)

Ngưỡng là gợi ý để chủ kênh chỉnh. Với Long, cỡ mẫu 1-3 video chỉ cho hướng, không cho kết luận; ghi dự đoán trước khi đăng.

| # | Biến duy nhất | Nhánh A / B | Cỡ mẫu | Chỉ số | Ngưỡng gợi ý | Kênh |
|---|---|---|---|---|---|---|
| 1 | Câu lời hứa ≤90 s sau cold open | A: như hiện nay / B: thêm một câu lời hứa; cùng chủ đề, cùng thumbnail | 2 cặp Long | Giữ chân 0:30 và 3:00 | Chênh ≥5 điểm % | CL, CK |
| 2 | Cold open gọi lại ở ~50% | A: không / B: ảnh/clip mở xuất hiện lại cùng câu kể mới; kết callback | 2-3 Long CL, so với Long CL trước đó | AVP quanh mốc 45-55% và 2 phút cuối | Chênh ≥3 điểm % | CL |
| 3 | Long CK dựng "kiểu PolyMatter" | Toàn bộ cơ chế là biểu đồ/sơ đồ vẽ dần trong một palette, ảnh stock ≤5 cảnh; đối chứng = Long CK cùng đề đời trước | 1 video (ghi dự đoán) | AVP, giữ chân giữa video | AVP không thấp hơn đối chứng; chỉ là hướng | CK |
| 4 | Thumbnail 3 angle khác | Test & Compare 3 phương án: (i) nghịch lý số, (ii) ích lợi/câu hỏi, (iii) hình trước-sau; mỗi cái ≤5 chữ, một vật trung tâm | 3 Long (mỗi kênh một) | Watch time share, CTR Home+Suggested | "Winner" hoặc chênh CTR ≥0,3 điểm %; chấp nhận kết quả "Inconclusive" | MIM, CK, CL |
| 5 | **Trước mọi thí nghiệm bao bì**: CTR theo nguồn của 10 Long gần nhất | Không có nhánh; chỉ đọc số | 10 Long mỗi kênh | CTR + impression theo Home/Suggested/Search | Quyết định có cần sửa bao bì hay phân phối | cả 3 |
| 6 | Short khung "leo thang" (K1/K2/K4) | A: lời hiện tại / B: leo thang, "bạn" từ câu 2, cú lật 70-85%, hedge xuống mô tả; cùng giọng, cùng khung 0 | tối thiểu 3, tốt nhất ≥5 mỗi kênh | View 24h (trung vị) và tỉ lệ ≥1k | B trung vị ≥1,5x A | CK, MIM, CL |
| 7 | Short giọng người vs TTS | Cùng nội dung, cùng khung; chỉ đổi giọng | 3 cặp (CK, MIM, VSD) | View 24h, rewatch nếu có | B ≥1,5x A trên ≥2/3 cặp | CK, MIM, VSD |
| 8 | Đo lại Short đã đăng: thời điểm từ đầu tiên | Không có nhánh; script đo trên 17 + 28 Short | 45 Short | Từ đầu (s), lặng >0,3 s, từ/s 3 s đầu, đối chiếu view 24h | Nếu đa số đã ≤0,3 s và 0 lặng thì bỏ giả thuyết này; nếu không, sửa riêng biến đó trước | cả 3 |
| 9 | Tiêu đề Short ngắn một mệnh đề | A: tiêu đề hiện (47-56 ký tự, có ":") / B: 25-40 ký tự, từ khoá đầu | 3 mỗi kênh | View 24h; lượt từ search sau 7 ngày | Chỉ quan sát; không kỳ vọng đòn bẩy lớn | cả 3 |

Thứ tự gợi ý: 5 và 8 trước (chỉ đọc số, không dựng); rồi 1, 4, 6 (rẻ); sau đó 2, 7; cuối cùng 3 (cần dựng một video).

## (d) Không làm

- Không chép nhận diện kênh khác: mascot Ếch/Lóng, hậu tố "and I respect your time", khuôn "X-quang... khoan đã", tiêu đề "Cách Một Quán X Kiếm Tiền".
- Không dùng mặt người còn sống hoặc chính khách trên thumbnail; không máu, vũ khí, tay xăm sốc; không tiêu đề "khét tiếng/tàn bạo nhất" dài 14-20 từ.
- Không chạy theo glitch/whip 72 cắt/phút và chữ khổng lồ chồng phụ đề cho giọng TTS tiếng Việt; chỉ lấy "grade chung" và icon phẳng của Magnates.
- Không dùng tư liệu có bản quyền không rõ (CCTV, AP, Google Earth, mặt tiền thương hiệu); thay bằng Commons/OSM/kho đã có.
- Không đầu tư loop thị giác cho Short và không ép quãng lặng, cho tới khi có bằng chứng.
- Không dựa vào "swipe-away <30%", "loop 18%" hay công thức SEO từ blog không có nguồn chính thức.
- Không dùng hài tự trào kiểu Fireship cho băng đảng/Phật giáo; không đọc 5 từ/s bằng TTS.
- Không sửa video đã đăng nếu chưa hỏi chủ kênh (thumbnail cũ chỉ là gợi ý của Help, không tự làm).
- Không biến bất kỳ mục nào ở trên thành cổng tự động trước khi chủ kênh duyệt và có số đo của chính ta.

## (e) Câu hỏi cho chủ kênh

1. Duyệt nhóm thí nghiệm nào trước (gợi ý 5, 8, 1, 4, 6)? Ngưỡng ở mục (c) có cần chỉnh?
2. Cho phép lấy CTR theo nguồn từ Studio của 10 Long gần nhất mỗi kênh (thí nghiệm 5)? Ai xuất bảng, vì ta không có quyền đọc Studio trong repo?
3. Thí điểm nhân vật vẽ/mascot nhất quán cho CK và MIM (D 5.2): có muốn thử không? Nếu có, ai duyệt nhận diện?
4. Giọng người cho thí nghiệm 7: chủ kênh đọc, cộng tác viên, hay bỏ vì khó vận hành?
5. Cho thử "gọi lại cold open ở ~50%" trên Long CL kế tiếp (có thể đụng đến plan đã duyệt)?
6. Cho phép thử thumbnail video cũ trong kho 100+ Long sau khi có kết quả thí nghiệm 4, hay giữ nguyên luật không sửa video đã đăng?
7. "Astro Việt Insights" có phải kênh của mình không (còn mở từ #759)? Quyết định có dùng 75k/41k/32k làm dẫn chứng nội bộ hay đối thủ.
8. Short: tiếp tục 3 Short/ngày/kênh trong lab hay giảm lượng để tăng n mỗi nhánh (thí nghiệm 6, ≥5)? Lab còn dùng ngưỡng pass 1k cho từng Short hay chuyển sang trung vị lô?

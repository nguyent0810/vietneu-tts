# Sổ luật chọn đề (bản công khai, 30/12/2026)

Bản lọc của sổ luật tạm mà nhóm MIM/CK/CL đọc trước khi chọn đề Long. Bằng chứng và cách đo: [bai-hoc-tu-so-kenh-minh.md](bai-hoc-tu-so-kenh-minh.md).

**Đây là tri thức tham khảo cho người chọn đề, không phải cổng và không phải hạn mức.** Không dòng nào ở đây chặn một đề. Chỗ nào lệch với `docs/ops/quyet-dinh-chu-kenh.md` thì sổ quyết định thắng. Khi số của kênh trái với một dòng thì tin số và sửa dòng đó. Đây không phải skill.

Bản này không chứa số riêng của kênh; mọi so sánh viết bằng tỷ lệ. Ký hiệu bằng chứng: **KT** = đo trên số kênh ta, kèm n (số video); **TT** = thị trường (kênh khác, công khai, thường chỉ thấy bài thắng); **SL** = suy luận; **QĐ** = quyết định của chủ kênh, kèm ngày. Dòng nào chỉ có TT hoặc SL thì coi là giả thuyết.

Phạm vi: phần chung và ba kênh CL, MIM, CK. Đợt này không có số mới của FS, BUD, VSD; ba kênh đó dùng phần chung như một danh sách câu hỏi và tự đo lại trên kênh mình.

## Sáu điều đo được (CL, MIM, CK)

1. **Mốc xuất phát của mọi dự đoán là lịch sử kênh, không phải cảm giác về đề.** Khoảng do người đặt trúng 9 trên 36; khoảng lấy từ phân vị các Long cũ của kênh trúng 26 trên 36, cùng độ rộng vẫn trúng 23 trên 36 [KT, n = 36; cách làm được chọn trên Long cũ và thử trên Long mới]. Lấy khoảng nền bằng `python scripts/prediction_baseline.py`.
2. **Khoảng một trên sáu Long đạt từ ba lần trung vị kênh** [KT, n = 141]. Kênh nhỏ đang thắng ngoài thị trường cũng chỉ trúng một trên ba đến một trên mười [TT]. Một đề hay vẫn thường ra mức thường; đừng đọc một bài trượt là đề sai.
3. **Giữ chân phút đầu không đi cùng lượt xem** (tương quan 0,02; n = 49) [KT]. Đề và bìa quyết định video có được đưa ra hay không; phần mở quyết định giờ xem.
4. **Hai chỗ người xem rời nhiều nhất:** giây 10 đến 35, và 30 giây ngay sau khi cảnh mở kết thúc, lúc bài lùi về tiểu sử hoặc bối cảnh (35 trên 45 Long mất nhiều hơn nhóm đối chứng) [KT]. Thẻ chương ở giữa bài không gây rơi (n = 88).
5. **Đăng dày không thêm lượt xem.** Long có từ 4 Long khác cùng kênh trong ba ngày trước sau hiếm khi trúng lớn (1 trên 22, 1 trên 27, 3 trên 27, so với 6 trên 19, 6 trên 22, 8 trên 24) [KT; lẫn yếu tố thời gian]. Nhịp hiện hành: mỗi kênh tối đa 3 Long mỗi tuần, một bài đầu tư lớn [QĐ 30/12].
6. **Không đặc trưng chữ nào của tiêu đề thắng ổn định** (độ dài, dấu hỏi), và **thời lượng không đi cùng lượt xem** [KT]. Độ dài theo câu chuyện [QĐ 18/11, 23/12].

## Câu hỏi nên tự trả lời khi chọn đề (không phải biểu mẫu bắt buộc)

Năm dòng của `plan.md` (dạng, khuôn, cụm cầu, lăng kính, bằng chứng cầu) vẫn do cổng `plan_fields.py` kiểm là có chữ; sổ này không thêm dòng nào. Các câu dưới đây giúp nghĩ, không câu nào là điều kiện để làm.

1. **Đề này thuộc cụm nào của kênh, và cụm đó đã trúng mấy trên mấy?** Đề ngoài mọi cụm vẫn làm được; khi đó coi là cược và đặt dự đoán ở khoảng nền.
2. **Một người Việt bình thường nhận ra thứ gì trong tiêu đề?** Tên phim họ đã xem, món đồ họ đang cầm, số tiền họ vừa trả.
3. **Bằng chứng cầu:** có video công khai nào cùng góc, ở kênh cỡ nhỏ, vượt xa mức thường của kênh đó không? Không có thì ghi "không có, coi là cược"; thiếu bằng chứng không phải lý do dừng đề [QĐ 11/12].
4. **Tiêu đề và bìa nói hai ý khác nhau chưa?**
5. **Thứ ghi trên tiêu đề được nói ở giây thứ mấy, và câu đầu sau cảnh mở có trả một phần câu hỏi vừa đặt không?**
6. **Rủi ro chính sách:** người còn sống, hình AI tả sự kiện thật, lời khuyên đầu tư, hứa chữa bệnh.
7. **Dự đoán:** lấy khoảng nền của kênh, chỉ dời khi viết được lý do vào trường `why`.

## CL (thế giới ngầm, kỳ án)

| Mục | Điều đang biết | Bằng chứng |
|---|---|---|
| Hướng đề | Thế giới ngầm và kỳ án châu Á gắn phim người Việt biết, kể theo số phận nhân vật; ngừng thêm mafia Mỹ sau các bài đã dựng | QĐ 30/12 |
| Cụm đã trúng | Đề châu Á: 7 trên 25 Long đạt từ ba lần trung vị kênh; phương Tây 0 trên 16. Hẹp hơn: châu Á có tên phim Hoa ngữ quen trên tiêu đề trúng 5 trên 8; châu Á không gắn phim 2 trên 17 | KT, n = 41; nhóm phân tay sau khi biết số |
| Điều cần dè chừng | Tháng gần nhất chưa bài nào trúng, kể cả đề đúng cụm. Tên phim Mỹ không giúp (0 trên 3). Cung đình, lịch sử châu Á gần đây 0 trên 10 | KT, n nhỏ |
| Người Việt có tên | Trên kênh ta 0 trên 4. Ngoài thị trường có cầu, với góc "một khoảnh khắc" thay cho tiểu sử. Không làm chuỗi đánh số [QĐ 18/12] | KT n = 4; TT |
| Tiêu đề | Tối đa 60 ký tự; mở bằng bi kịch hoặc nghịch lý [QĐ 15/11]; tên phim Hoa ngữ quen đứng đầu khi đề cho phép [KT]. Long đã công khai giữ tiêu đề [QĐ 13/11]; Long đã hẹn chưa công khai được đổi tiêu đề và bìa [QĐ 30/12] | QĐ + KT |
| Bìa | Mặt nhân vật theo tư liệu + chữ là một ý thứ hai, không lặp tiêu đề. Thử qua cặp A/B tiêu đề và bìa [QĐ 17/12, 22/12] | TT, chưa đo trên kênh ta |
| Phần mở | Dẫn bằng bi kịch, cú móc, nghịch lý [QĐ 15/11]. Nói tên nhân vật trên tiêu đề sớm (giả thuyết G1). "Cảnh có ngày và nơi" không tạo khác biệt (n = 34 và 13) | QĐ; KT |
| Ngay sau cảnh mở | Câu đầu chương 1 trả một phần câu hỏi của cảnh mở trước khi lùi về ngày sinh, quê quán. Không trái với "kể theo số phận nhân vật": đây là chuyện thứ tự | KT (35 trên 45) |
| Độ dài, nhịp | Theo câu chuyện [QĐ 18/11, 23/12]. Tối đa 3 Long/tuần, một bài đầu tư lớn [QĐ 30/12] | QĐ |
| Dự đoán | Trên kênh này người đặt dự đoán chưa xếp hạng được đề (tương quan 0,0; n = 11): đừng dời xa khoảng nền | KT |

## MIM (công nghệ)

| Mục | Điều đang biết | Bằng chứng |
|---|---|---|
| Hướng đề | Công nghệ đời thường [QĐ 11/12]; mở lại mạch chuyện lớn của AI và chip, đầu tư lớn hơn [QĐ 30/12] | QĐ |
| Cụm đã trúng | Ngách đời thường: 2 trên 8 đạt ba lần trung vị kênh, đúng ngưỡng viết trước. Long cùng tháng ngoài ngách: 0 trên 11. Trung vị trong ngách vẫn ngang mức thường: ngách nâng trần, chưa nâng sàn | KT, n = 8 và 11 |
| Bài lên chậm | Kênh duy nhất có Long tăng nhiều sau tuần đầu. Đừng kết luận một Long MIM ở ngày thứ 7 | KT |
| Đề AI | Tránh tin về công ty AI. Đề AI trúng ngoài thị trường là lời cảnh báo hoặc cơ chế chạm tới người dùng | TT; QĐ 30/12 |
| Đề chip | Có cầu ở kênh lớn; ở kênh nhỏ chưa có bằng chứng | TT |
| Mốc kỳ vọng | Kênh giải thích công nghệ cỡ 4 nghìn sub gần MIM nhất có mức thường khoảng 1 nghìn lượt xem, bài cao nhất 7 nghìn | TT |
| Tiêu đề | Tối đa 60 ký tự [QĐ 15/11], như câu người ta hỏi nhau. Thử đổi thứ xa lạ ra giá tiền Việt (G5) | QĐ; TT |
| Bìa | Ảnh thật của đúng món đồ + chữ là ý thứ hai. Không nhân vật vẽ, không linh vật [QĐ 15/12] | QĐ; TT |
| Phần mở | Xưng "bạn", góc người xem, không nhân vật hư cấu [QĐ 06/12]. Tới thứ ghi trên tiêu đề trong 15–20 giây (G1): hai phần mở kém nhất đều bắt đầu bằng một chuyện khác với tiêu đề | QĐ; KT yếu (n = 16) |
| Ngay sau cảnh mở | Như CL | KT |
| Dự đoán | Lượt xem chia hai cụm (phần lớn rất thấp, vài bài rất cao) nên khoảng nền trúng kém nhất ở kênh này (9 trên 15). Người đặt dự đoán có xếp hạng được (tương quan 0,57; n = 12) | KT |

## CK (tiền của người xem)

| Mục | Điều đang biết | Bằng chứng |
|---|---|---|
| Hướng đề | "Cách X kiếm tiền", tiền của chính người xem [QĐ 11/12]; thôi Long lý thuyết chứng khoán [QĐ 21/12] | QĐ |
| Cụm đã trúng | Ngách mới: 3 trên 8 đạt ba lần trung vị kênh, đúng ngưỡng viết trước. Long cùng tháng ngoài ngách: 0 trên 12. Trung vị trong ngách vẫn ngang mức thường | KT, n = 8 và 12 |
| Trong ngách | Bài trúng lẫn bài trượt đều có số tiền trên tiêu đề, nên riêng số tiền không phân biệt được. Chưa có lời giải thích đứng được; cần lượt hiển thị và CTR | KT, n = 8 |
| Khuôn gốc đang nguội dần | Kênh gốc của khuôn "cách một quán kiếm tiền" tăng 5% sub trong 24 ngày; trung vị video ba tuần qua 5 nghìn so với 26 nghìn trước đó, dù còn bài 158 nghìn | TT, lẫn hiệu ứng tuổi video |
| Cửa vào đang thắng ngoài thị trường | Một quy định mới vừa chạm túi tiền; cảnh kinh tế ai cũng thấy (chợ vắng, sạp rao bán); "vì sao [hãng quen] bán rẻ mà vẫn lãi" | TT, chỉ thấy bài thắng |
| Tiêu đề | Thứ quen + số tiền cụ thể + nghịch lý. Tối đa 60 ký tự [QĐ 15/11] | QĐ |
| Bìa | Ảnh thật ngoài đời Việt Nam + một con số; chữ là ý thứ hai. Không linh vật [QĐ 15/12] | QĐ; TT |
| Phần mở | Hai phần mở giữ tốt nhất của cả ba kênh thuộc kênh này. Cả hai đặt người xem vào một cảnh quen của chính họ rồi tới đề trong khoảng 15 giây; chúng không mở bằng con số. Phần mở tả không khí hơn nửa phút mới tới con số đầu tiên giữ kém | KT, n = 3, giả thuyết |
| Không lời khuyên mua bán | Giữ | Chính sách YouTube |
| Dự đoán | Người đặt dự đoán có xếp hạng được (tương quan 0,59; n = 13) | KT |

## Giả thuyết (chưa đủ bằng chứng, đừng coi là luật)

| Mã | Giả thuyết | Bằng chứng hiện có | Phép thử rẻ nhất |
|---|---|---|---|
| G1 | Nói thứ ghi trên tiêu đề trong 15 giây đầu thì giữ giây 60 tốt hơn | Chênh nhỏ (n = 29 và 18); hết chênh ở phút thứ 2 | Gộp vào G2 |
| G2 | Câu đầu chương 1 trả một phần câu hỏi của cảnh mở thì bớt rời | Có rơi ở chỗ đó (35 trên 45); chưa thử cách sửa | 3 Long sửa, 3 Long giữ |
| G3 | Giãn lịch làm tăng lượt xem mỗi Long | Điều 5 phần đo; lẫn yếu tố thời gian | Trung vị tháng sau so với khoảng nền |
| G4 | Chữ trên bìa là "tiêu đề thứ hai" thì hơn bìa lặp tiêu đề | 20 bìa của bài thắng ở 10 kênh nhỏ; không có bìa của bài thua | A/B của Studio |
| G5 | Đổi thứ xa lạ ra giá tiền Việt trên tiêu đề giúp bấm | Vài bài thắng ngoài thị trường | Một cặp A/B |
| G6 | Đề phương Tây kể theo một vụ án có nạn nhân và bí ẩn, gọi tên vụ bằng tiếng Việt, không thua đề châu Á | Một kênh 3,3 nghìn sub lấy đều 17–83 nghìn bằng đề phương Tây cũ; kênh đó có người dẫn lộ mặt | Chỉ thử khi chủ kênh đồng ý |

## Đã bỏ hoặc hạ cấp so với bản 06/12

| Dòng cũ | Xử lý | Vì sao |
|---|---|---|
| "Không thuộc khuôn nào thì dừng, không làm"; "trong lúc thử một khuôn, không làm Long ngoài khuôn" | Bỏ | Chủ kênh không rào luật (10/12, 23/12); đề ngoài cụm là cược, không phải điều cấm |
| "Bằng chứng cầu" như một điều kiện | Thành câu hỏi tham khảo | QĐ 11/12 |
| CL "mở bằng cảnh có ngày, nơi" | Hạ xuống "không tạo khác biệt" | Đo trên 47 Long |
| MIM, CK "câu đầu là một con số" | Bỏ | Các phần mở giữ tốt nhất đều không mở bằng con số |
| Độ dài theo khoảng phút | Bỏ | Không liên hệ với lượt xem; QĐ 18/11, 23/12 |
| Nhịp "3–5 Long/tuần", "CL 1 Long/ngày" | Bỏ | QĐ 30/12; điều 5 phần đo |
| MIM tránh "tin AI" | Thu hẹp: chỉ tránh tin về công ty AI | QĐ 30/12 |
| CL "người Việt có tên" là khuôn đang thử | Hạ xuống "chưa kết luận" | 0 trên 4 trên kênh ta |
| CL tiêu đề 60–85 ký tự | Sửa: tối đa 60 | QĐ 15/11 |
| Bìa "2–4 chữ", "3–7 chữ", "linh vật" | Bỏ số chữ; bỏ linh vật | Mẫu bìa thắng nhiều chữ hơn; QĐ 15/12 |
| Tốc độ đọc theo tiếng mỗi phút; thử giọng | Bỏ khỏi sổ | Không có số mới; chủ kênh không thử giọng (15/12) |

## Điều chưa biết

- Bài trượt là không được đưa ra hay đưa ra mà không ai bấm: chưa có lượt hiển thị và CTR theo video.
- Loại cảnh nào giữ người xem.
- Long dưới mức thường rời ở đâu: không có đường giữ chân cho các Long đó.
- Dự đoán 28 ngày: chưa dòng nào tới hạn.
- Kênh nhỏ đang lên có giữ được sau ba tháng không: ở mốc 24 ngày thì cả 11 kênh đọc lại được đều còn bài trúng.
- Giọng máy có phải rào cản không: hai kênh nhỏ gần ta nhất về dạng đều đưa mặt người dẫn lên bìa, nên chưa tách được.

## Đề xuất chờ chủ kênh

Các dòng dưới đây chưa có hiệu lực.

1. **Lấy khoảng nền của kênh làm mốc xuất phát khi ghi dự đoán**, chỉ dời khi ghi lý do vào `why`. Không thêm cổng: công cụ chỉ in số tham khảo.
2. **Thử một Long CL phương Tây kể theo một vụ án có nạn nhân và bí ẩn** (không phải mafia Mỹ), để biết đề phương Tây thua vì vùng hay vì cách kể. Việc này chạm vào hướng 30/12 nên chỉ làm khi chủ kênh đồng ý. Bỏ cũng được.
3. **Ghi mã khuôn thống nhất trong trường `khuon` của dòng dự đoán** (hiện là chữ tự do) để lần chấm sau tách được theo khuôn.
4. **Bật phần quét kênh nhỏ của intel cho CL, MIM, CK**; hiện chỉ có FS, BUD, VSD.
5. **Kéo lượt hiển thị và CTR theo video** (cần quyền kênh), để trả lời câu hỏi đầu tiên của mục "Điều chưa biết".

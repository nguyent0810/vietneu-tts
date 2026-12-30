# Bài học từ số của chính kênh mình (đợt 4, 30/12/2026)

Tài liệu cho Lead và agent của cả sáu kênh. Đợt học trước (06/12) kết luận rằng đọc thêm tài liệu gần như hết tác dụng; phần còn lại phải học từ số của chính kênh. Bài này ghi lại những gì nhóm MIM/CK/CL học được khi làm việc đó, cách đo để nhóm khác tự làm lại trên kênh mình, và những điều còn là giả thuyết.

**Bản công khai: không chứa lượt xem, CTR, giờ xem, sub của kênh ta.** Mọi so sánh viết bằng tỷ lệ ("gấp ba lần trung vị kênh"). Số của kênh khác là số công khai trên YouTube, đọc ngày 30/12/2026. Bản đầy đủ có số nằm ở tài liệu nội bộ của nhóm (bài 23 trong `docs/pm/youtube-mastery/`, không commit).

Sổ luật chọn đề đi kèm: [luat-chon-de.md](luat-chon-de.md).

## Cách đọc

- **[ĐO]** là điều đếm được từ dữ liệu, chạy lại sẽ ra như vậy. **[SUY]** là điều suy ra từ số, có thể sai nếu có nguyên nhân khác. **[ĐOÁN]** là phỏng đoán chưa có phép thử.
- Mỗi so sánh ghi **n**, tức số video trong mỗi nhóm. Nhóm dưới khoảng 10 video thì coi là chưa kết luận được.
- "Trung vị" là số đứng giữa khi xếp các video từ thấp lên cao. Dùng trung vị thay cho trung bình vì một video trúng lớn kéo trung bình đi rất xa.
- "Tương quan hạng" là một số từ −1 đến 1: 0 nghĩa là hai thứ không liên quan, 1 nghĩa là cái này cao thì cái kia luôn cao.
- Hai thứ đi cùng nhau chưa chắc cái này gây ra cái kia.

Dữ liệu: mọi Long công khai của ba kênh từ cuối tháng 9 (41, 49 và 51 Long đã đủ 7 ngày), 49 đường giữ chân của các Long khá nhất, 80 dòng dự đoán đã ghi trước khi đăng, kịch bản và mốc giờ của từng Long, báo cáo intel tháng 12, và trang công khai của 27 kênh khác.

## 1. Dự đoán: lấy lịch sử kênh làm mốc xuất phát

**Kết luận [ĐO, n = 36].** Trên 36 Long đã tới hạn chấm, khoảng lượt xem 7 ngày do Lead tự đặt trúng 9, thấp hơn khoảng 26, cao hơn khoảng 1. Lệch về phía cao, cả ba kênh như nhau: thực tế chỉ bằng khoảng một phần tư điểm giữa của khoảng đã đặt. Tỷ lệ xem trung bình cũng bị đặt cao như vậy (trúng 10 trên 39). Đây không phải vài đề đoán sai; mốc xuất phát đã đặt sai.

Một cách đặt khoảng không cần phán đoán gì cho kết quả tốt hơn hẳn: **lấy mọi Long cũ của chính kênh đó đã biết kết quả 7 ngày, rồi lấy phân vị 10% và 90% làm khoảng.**

| Cách đặt khoảng, trên cùng 36 Long | Trúng | Khoảng rộng gấp mấy lần (cận trên chia cận dưới) |
|---|---|---|
| Lead tự đặt theo cảm giác về đề | 9 | khoảng 5 |
| Phân vị 10% đến 90% của lịch sử kênh | 26 | khoảng 11 |
| Phân vị 20% đến 80% (rộng tương đương khoảng của Lead) | 23 | khoảng 6 |

**Cách đo, để không tự khớp.** Dữ liệu được chia tại ngày 06/12. Long đăng trước ngày đó dùng để chọn cách làm (lấy bao nhiêu Long gần nhất, phân vị nào). Sau đó đem đúng cách ấy thử trên Long đăng sau ngày đó, là phần chưa hề dùng để chọn. Trên phần thử, khoảng 10–90 trúng 31 trên 43 (72%); lý thuyết là 80%, hụt vì tháng 12 cả ba kênh đi xuống so với lịch sử.

**Ba điều học thêm:**

- Người đặt dự đoán vẫn có giá trị ở việc **xếp hạng**: trên hai kênh, đề được đặt khoảng cao hơn thì thực tế cũng thường cao hơn (tương quan 0,57 và 0,59; n = 12 và 13). Trên kênh thứ ba con số là 0 (n = 11): ở kênh đó chưa ai phân biệt được đề nào sẽ hơn đề nào. n nhỏ, coi là gợi ý.
- Khoảng đặt càng về sau càng cao trong khi thực tế không tăng. Không có ai chấm thì lạc quan tự lớn dần.
- Lượt xem 3 ngày đầu bằng khoảng 82–86% lượt xem 7 ngày. Sau ba ngày đã biết gần hết kết quả tuần đầu. Một kênh có bài lên chậm (có Long tăng hơn mười lần sau tuần đầu), hai kênh kia thì không.

**Cách áp dụng.** Trước khi ghi một dòng dự đoán, lấy khoảng nền của kênh:

```
python scripts/prediction_baseline.py --channels <KÊNH> [--since AAAA-BB-CC] [--backtest] [--predictions output/ops/predictions.jsonl]
```

Công cụ chỉ đọc file analytics, không gọi API, không chặn bước nào. `--backtest` cho biết khoảng nền trúng bao nhiêu trên chính lịch sử kênh đó; `--predictions` liệt kê các dòng đang chờ có cận dưới cao hơn trung vị kênh. Rồi chỉ dời khoảng khi viết được lý do vào trường `why` ("đề thuộc cụm đã trúng 5 trên 8"). Khoảng nền không biết gì về đề tài; nó là mốc xuất phát, không thay phán đoán.

Một mốc nên nhớ: trên cả ba kênh, **khoảng một trên sáu Long đạt từ ba lần trung vị kênh**. Một dòng dự đoán đặt cận dưới ở mức ba lần trung vị là đang nói "bài này chắc chắn vào nhóm một phần sáu cao nhất".

## 2. Giữ chân: người xem rời ở đâu

**Dữ liệu và giới hạn.** 49 đường giữ chân, chỉ có ở các Long khá hơn mức thường của kênh. Mỗi đường có 100 điểm, mỗi điểm là 1% thời lượng, tức 15–40 giây với Long dài; nói "rời ở giây thứ mấy" chỉ chính xác tới một bước như vậy. Khoảng một phần ba số đường có từ 10% giờ xem đến từ đường link ngoài; lượt xem kiểu này xem rất lâu và làm phần đuôi cao giả, nên phải trừ ra trước khi so. Ghép được 47 đường với kịch bản; mốc giờ thật có ở 11 Long, còn lại ước theo số ký tự.

**Kết luận 1 [ĐO, n = 49]: khoảng bốn phần mười người xem rời trước giây 60, một nửa rời trước phút thứ 2.** Mười giây đầu gần như phẳng, đoạn rơi dốc nhất là giây 10 đến 35, sau đó thoải dần. Ba kênh gần như nhau. So với video YouTube cùng độ dài (chỉ số so sánh của YouTube, 0,5 là mức giữa), Long của ta đứng dưới mức giữa suốt bài, không riêng phần mở.

**Kết luận 2 [ĐO, n = 49]: giữ chân phút đầu không đi cùng lượt xem.** Tương quan hạng giữa "còn lại ở giây 60" và lượt xem là 0,02. Các Long trúng lớn có phần mở bình thường. Ba lát cắt khác (từng kênh, chỉ Long không dính link ngoài, mốc 2 phút) không lát nào cho ra liên hệ rõ. [SUY] Thứ quyết định lượt xem nằm trước khi người ta bấm: đề tài và bìa. Sửa phần mở có lợi cho giờ xem, đừng mong nó kéo lượt hiển thị.

**Kết luận 3 [ĐO, n = 45]: chỗ chuyển từ cảnh mở sang chương 1 là điểm rời thứ hai.** Cách đo: lấy 30 giây ngay sau khi chương 1 bắt đầu, đếm bao nhiêu phần trăm người đang xem rời đi, rồi so với các Long khác tại đúng giây đó nhưng không có chuyển chương ở đó. Kết quả: mất nhiều hơn khoảng một lần rưỡi so với nhóm đối chứng, và **35 trên 45 Long mất nhiều hơn đối chứng** (nếu không có ảnh hưởng thì chờ khoảng 22 trên 45). Làm lại với câu "lùi về tiểu sử" ("sinh năm…", "thuở nhỏ…") cho kết quả giống: 22 trên 33. Ở giữa bài thì không: tại 88 ranh giới chương có mốc giờ thật, mức rời thêm gần bằng 0. Thẻ chương không làm người xem rời; việc gác câu hỏi của cảnh mở để lùi về điểm xuất phát thì có.

**Những thứ không tạo khác biệt [ĐO, n = 47].** Ghi lại để khỏi tốn công sửa:

| Đặc điểm phần mở | Kết quả |
|---|---|
| Mở bằng cảnh có ngày giờ và nơi chốn | Không khác (n = 34 có, 13 không) |
| Tỷ lệ thẻ chữ trong 60 giây đầu | Không liên hệ |
| Mở bằng một con số | Bốn phần mở giữ tốt nhất của hai kênh giải thích đều **không** mở bằng con số |
| Độ dài tiêu đề; có dấu hỏi hay không | Không khác trên cả ba kênh |
| Thời lượng video | Không đi cùng lượt xem (tương quan −0,24 đến 0,03) |

**Giả thuyết yếu [ĐO nhưng nhỏ].** Nói thứ ghi trên tiêu đề trong 15 giây đầu đi cùng với giữ chân giây 60 cao hơn khoảng năm điểm phần trăm (n = 29 và 18); tới phút thứ 2 thì hết chênh. Đọc bằng mắt, các phần mở kém nhất hay bắt đầu bằng một chuyện khác với thứ tiêu đề hứa; các phần mở tốt nhất đặt người xem vào một cảnh quen của chính họ rồi tới đề trong 15–20 giây. Người đọc đã biết số trước khi đọc nên dễ thấy điều mình muốn thấy: coi là giả thuyết.

**Cách áp dụng.** Khi duyệt kịch bản: (1) thứ ghi trên tiêu đề được nói ở giây thứ mấy; (2) câu đầu tiên sau cảnh mở có trả một phần câu hỏi vừa đặt không, hay lùi ngay về ngày sinh, quê quán, bối cảnh. Điều thứ hai không trái với cách kể theo số phận nhân vật; nó là chuyện thứ tự.

**Nhóm khác tự đo lại thế nào.** Cần đường giữ chân từng video (100 điểm), tỷ lệ lượt xem theo nguồn để trừ link ngoài, và mốc giờ của chương. Với mỗi video tính mức rời trong 30 giây sau mốc cần xét, rồi so với trung vị các video khác tại cùng giây. Đếm số video "mất nhiều hơn đối chứng" dễ hiểu và khó bị một video lạ kéo lệch hơn là so trung bình.

## 3. Đăng dày hơn không đem thêm lượt xem

**[ĐO; lẫn yếu tố thời gian nên chưa nói được là nguyên nhân.]** Với mỗi Long, đếm số Long khác của cùng kênh đăng trong vòng ba ngày trước sau. Long có từ 4 Long lân cận hiếm khi đạt ba lần trung vị kênh:

| Kênh | Ít Long lân cận (0–3) | Nhiều Long lân cận (từ 4) |
|---|---|---|
| CL | 6 trên 19 | 1 trên 22 |
| MIM | 6 trên 22 | 1 trên 27 |
| CK | 8 trên 24 | 3 trên 27 |

Tổng lượt xem của cả tuần cũng không tăng khi số Long trong tuần tăng. Giai đoạn đăng dày cũng là giai đoạn sau và đề tài có đổi, nên hai nguyên nhân chưa tách được. Chủ kênh đã quyết ngày 30/12: mỗi kênh tối đa 3 Long mỗi tuần, một bài đầu tư lớn; số tháng 01 sẽ là phép thử.

Điều ngược chiều phải ghi: gần như mọi kênh nhỏ đang thắng ngoài thị trường (mục 5) đều đăng 20–30 video trong ba tuần. Khác biệt có thể nằm ở chỗ họ đã có khán giả quay lại, và mẫu đó chỉ gồm kênh thắng.

## 4. Cụm đề: hẹp hơn ta tưởng, và nâng trần chứ chưa nâng sàn

**CL [ĐO, n = 41; nhóm phân tay sau khi đã biết số].** Cả 7 Long đạt từ ba lần trung vị kênh đều là đề châu Á (7 trên 25); đề phương Tây 0 trên 16. Nếu đề tài không ảnh hưởng thì khả năng cả 7 rơi vào một phía chỉ khoảng 2%. Nhưng trong nhóm châu Á:

- Đề **có tên phim Hoa ngữ người Việt đã xem trên tiêu đề** trúng 5 trên 8; đề châu Á không gắn phim trúng 2 trên 17.
- Tên phim Mỹ không giúp (0 trên 3).
- Trong tháng gần nhất cụm này chưa trúng lần nào, kể cả đề đúng cụm; cùng lúc kênh đăng gần như mỗi ngày.

Vậy "châu Á" là nhãn quá rộng. Thứ lặp lại ở bài trúng là một cái tên người xem đã mang sẵn trong đầu.

**MIM và CK [ĐO, n = 8 mỗi kênh].** Ngách mới chọn ngày 11/12 (công nghệ đời thường; cách một nghề quen kiếm tiền) cho 2 trên 8 và 3 trên 8 Long đạt ba lần trung vị kênh, đúng ngưỡng đã viết trước khi thử. Long cùng tháng ngoài ngách: 0 trên 11 và 0 trên 12. Nhưng trung vị trong ngách vẫn ngang mức thường của kênh: **ngách nâng trần, chưa nâng sàn.** Trong ngách, bài trúng và bài trượt có cùng khuôn tiêu đề (thứ quen, số tiền, nghịch lý); chưa có lời giải thích nào đứng được với 8 bài. Muốn biết bài trượt là không được đưa ra hay đưa ra mà không ai bấm thì cần lượt hiển thị và CTR theo video, hiện chưa có.

**Cách áp dụng.** Khi một cụm "trúng", hỏi tiếp: trúng mấy trên mấy, và trong cụm thì bài trúng khác bài trượt ở đâu. Một cụm trúng một trên ba là rất tốt; nó vẫn có nghĩa hai trên ba bài ra mức thường.

## 5. Kênh nhỏ cùng ngách đang lên (số công khai, đọc 30/12/2026)

Nguồn: báo cáo intel tháng 12 (video dài của kênh khác đạt từ 3 lần mức thường của chính kênh đó) và trang công khai của từng kênh. **Mẫu chỉ có kênh thắng**: không biết bao nhiêu kênh làm y như vậy mà thất bại. Lượt xem là số tới ngày đọc, tuổi video khác nhau. Không kiểm được kênh nào dùng giọng máy, và chuyện trong các video "kỳ án" có thật không. Phần quét kênh nhỏ của intel hiện chỉ chạy cho FS, BUD, VSD.

### 5.1 Ngách kỳ án, thế giới ngầm

| Kênh | Cỡ | Video vượt mức thường | Đề | Tiêu đề và bìa | Điều có thể thử |
|---|---|---|---|---|---|
| Hà My Old Files | 3,3 nghìn sub, 35 video | Cả kênh cao đều: trung vị 28 nghìn; cao nhất 83 nghìn (Black Dahlia), 75 nghìn (Hall-Mills 1922) | Kỳ án phương Tây cũ, kể theo vụ: nạn nhân, bí ẩn, hung thủ | Tiêu đề: câu tả bí ẩn + tên vụ + năm. Bìa: mặt người dẫn + ảnh tư liệu nạn nhân + hai dòng chữ, dòng lớn là tên Việt hoá của vụ | Đề phương Tây không tự nó là đề chết: khác biệt có thể ở cách kể theo một vụ án thay vì lịch sử một tổ chức |
| Giang Hồ Mật Lục 1975 | 29 nghìn sub, 152 video | Trung vị 6,6 nghìn; "Đêm cuối của Năm Cam và 4 tử tù" 125 nghìn; David Thái 93 nghìn; Nam Rồng 91 nghìn | Giang hồ Sài Gòn, người Việt có tên | Tên người + một khoảnh khắc ("đêm cuối"). Bìa: mặt nhân vật rõ, tên to, ba dòng chữ | Góc "một khoảnh khắc" thay cho tiểu sử trọn đời |
| ÁN KHÉT TIẾNG | 81 nghìn sub, 665 video | Trung vị 4,2 nghìn; "Đây Có Lẽ Là Người Phụ Nữ Độc Ác Nhất Nhật Bản" 40 nghìn | Vụ án Nhật, Úc, Bắc Âu | Tiêu đề không có tên riêng, dùng so sánh nhất. Bìa: ảnh tư liệu + hai dòng 5–8 chữ | Với nhân vật người Việt không biết tên, tả sự việc thay cho tên riêng |
| Giang Hồ Ký | 36 nghìn sub (06/12: 28 nghìn) | 30 video trong ba tuần, trung vị 25 nghìn; cao nhất 218 nghìn | Thảm án theo tỉnh Việt Nam | Sự việc + địa danh viết hoa | Án đời nay, có người còn sống: rủi ro chính sách cao, ghi để biết có cầu |
| Hồ Sơ Vụ Án | 17 nghìn sub, 125 video | Trung vị 4,6 nghìn; 10 trên 30 video đạt 3 lần trung vị | "Kỳ án" ở địa danh Việt Nam | Bìa tranh AI giật gân | Không theo: không kiểm được chuyện có thật không |

### 5.2 Ngách giải thích công nghệ

| Kênh | Cỡ | Video vượt mức thường | Đề | Tiêu đề và bìa | Điều có thể thử |
|---|---|---|---|---|---|
| XB Giải Thích | 9,7 nghìn sub (06/12: 7 nghìn) | Trung vị 88 nghìn; cao nhất 326 nghìn | Một khuôn duy nhất: "Tại sao ở [nước] [con vật, món ăn] tràn ngập mà không ai ăn?" | Một ảnh thật + câu hỏi hai dòng | Khuôn còn sống sau gần một tháng. Là đề đời sống, không phải công nghệ |
| Kiều Anh Tuấn / AI & Công nghệ | 3,8 nghìn sub, 88 video | Trung vị khoảng 1 nghìn; cao nhất 6,9 nghìn (Starlink truyền bằng laser); "AGI là gì?" 4,4 nghìn | Giải thích cơ chế công nghệ | "X hoạt động thế nào?". Bìa: mặt người dẫn + vật + 2–3 chữ | Mức thật của dạng giải thích công nghệ ở kênh nhỏ là vài nghìn: dùng làm mốc kỳ vọng |
| Nhật Kí Công Nghệ | 2,3 nghìn sub, 37 video | Trung vị 1,2 nghìn; "robot nữ giá khoảng 37 triệu đồng" 310 nghìn | Robot hình người | Giá bằng tiền Việt trên tiêu đề. Bìa gợi cảm | Không theo bìa. Phần dùng được: đổi thứ xa lạ ra giá tiền Việt |
| Mật Mã Tinh Hoa | 44 nghìn sub, 110 video | "Đừng tâm sự với trí tuệ nhân tạo" 71 nghìn (mức thường 3,8 nghìn) | Địa chính trị lẫn AI | | Đề AI trúng khi là lời cảnh báo cho chính người dùng, không phải tin về công ty AI |

Đề chip: có cầu ở kênh lớn ("Vì sao chip 2nm khó đến mức gần như bất khả thi?" 142 nghìn trên kênh 515 nghìn sub; một video về máy in chip 195 nghìn trên kênh 145 nghìn sub). Ở kênh nhỏ: không có bằng chứng.

### 5.3 Ngách tiền của người xem

| Kênh | Cỡ | Video vượt mức thường | Đề | Tiêu đề và bìa | Điều có thể thử |
|---|---|---|---|---|---|
| VỰA TIN | 82 nghìn sub, 1,3 nghìn video | Trung vị 25 nghìn; "118.000 xe thành sắt vụn sau 2 năm Nghị định 168" 203 nghìn; "Xe tải 450 triệu: nuôi xe hay xe nuôi mình?" 51 nghìn | Đời sống kinh tế Việt Nam đang diễn ra | Con số + cảnh ai cũng thấy + câu hỏi. Bìa: ảnh thật ngoài đường + hai dòng chữ | Lấy một quy định mới vừa chạm túi tiền người xem làm cửa vào |
| Giao Lộ Chính Sách | 11 nghìn sub, 120 video | Trung vị 1,3 nghìn; "Luật Đất Đai 2026 chính thức thông qua: 6 điểm mới…" 30 nghìn | Chính sách mới, nhà đất | Tiêu đề dài nhiều con số | Chỉ 1 trên 30 video vượt, nhờ đúng lúc luật vừa thông qua: bài học là thời điểm |
| Kiến Thức Quanh Ta | 46 nghìn sub, 326 video | Trung vị 1 nghìn; "Vì sao xe Hổ Vồ bị cắt thùng?" 17 nghìn; "Vì sao Xiaomi bán điện thoại giá rẻ đến khó tin?" 9 nghìn | Nghịch lý đời thường | Ảnh thật của món đồ + câu hỏi 3–4 chữ | "Vì sao [hãng quen] bán rẻ mà vẫn lãi" đã có người trúng |
| Ếch Biết Tuốt | 16,8 nghìn sub (06/12: 16 nghìn) | Trung vị ba tuần qua 5 nghìn (06/12: 26 nghìn trên 90 ngày); "Cách một căn tin trường học kiếm tiền" 158 nghìn | "Cách một quán kiếm tiền" | | Khuôn còn bài trúng nhưng nguội hơn lúc 06/12 |
| Lăng Kính Đất Đai | 14 nghìn sub, 99 video | Không có video vượt xa mức thường | | | Không có gì để học |

### 5.4 Danh sách theo dõi 06/12, đọc lại sau 24 ngày

| Kênh | Sub 06/12 → 30/12 | Ghi chú |
|---|---|---|
| GIẢI THÍCH TV | 8,5 → 20,9 nghìn | Tin thời sự "Toàn cảnh vụ việc…", hơn một video mỗi ngày; bài cao nhất 1,7 triệu |
| XB Giải Thích | 7 → 9,7 nghìn | Như trên |
| Hà Chưa Biết | 5,5 → 7,6 nghìn | "Vì sao cá voi sát thủ…" 320 nghìn |
| Tò Mò 1 | 4,7 → 6,3 nghìn | Cao nhất 175 nghìn |
| Bí Ẩn Lịch Sử Cổ Đại | 37,3 → 42,8 nghìn | Trung vị ba tuần 237 nghìn |
| Dr. Bít Tuốt | 6,2 → 6,8 nghìn | Chỉ 2 video, cả hai cao (249 nghìn) |
| Kỳ Án Audio2 | 3,5 → 3,8 nghìn | Trung vị 5,8 nghìn |
| Cuộc Đời Doanh Nhân | 12,4 → 13,7 nghìn | 30 video, một bài 224 nghìn, trung vị rất thấp |
| Giải Thích Kinh Tế 1% | 1,97 → 2,02 nghìn | |

### 5.5 Điều rút ra

1. **Cả 11 kênh theo dõi vẫn còn bài trúng sau 24 ngày.** Mốc ba tháng thì chưa biết.
2. **Sub tăng chậm hơn lượt xem rất nhiều.** Một kênh có trung vị 88 nghìn lượt xem mỗi video chỉ thêm 2,7 nghìn sub trong 24 ngày, tức cỡ một sub trên một nghìn lượt xem [SUY từ hai lần đọc]. Kênh nào đang đi tới mốc 1.000 sub nên tính theo tỷ lệ này, không theo lượt xem.
3. **Kênh thắng ở cỡ nhỏ vẫn chỉ trúng một trên ba đến một trên mười bài.** Tỷ lệ trúng của họ không khác ta nhiều; khác ở chỗ mức thường của họ cao hơn hàng chục lần.
4. **Bìa của bài thắng nói thêm một ý, không lặp lại tiêu đề** [ĐO trên 20 bìa của 10 kênh; không có bìa của bài thua để so]. Hầu hết có 5–10 chữ chia hai dòng, đặt cạnh một ảnh thật của đúng người hoặc vật trong bài. Chữ trên bìa là một tiêu đề thứ hai: tiêu đề "Cái chết bí ẩn của mỹ nhân Hollywood", bìa "Gần 80 năm truy tìm hung thủ – Kỳ án Thược Dược Đen".
5. **Ba thứ lặp lại ở bài vượt mức thường:** con số bằng tiền Việt, luật hoặc quy định vừa ban hành, địa danh Việt Nam.
6. **Ngách tiền của người xem nguội nhất** trong ba ngách: sub của các kênh theo dõi chỉ tăng 3–10% trong 24 ngày, so với 36–146% ở ngách giải thích.

## 6. Giả thuyết còn mở, kèm phép thử rẻ nhất

| Giả thuyết | Bằng chứng hiện có | Phép thử |
|---|---|---|
| Câu đầu chương 1 trả một phần câu hỏi của cảnh mở thì bớt rời | Có rơi ở chỗ đó (35 trên 45); chưa thử cách sửa | 3 Long sửa, 3 Long giữ; so mức rời 30 giây sau khi vào chương 1 với nhóm đối chứng |
| Nói thứ ghi trên tiêu đề trong 15 giây đầu thì giữ giây 60 tốt hơn | Chênh nhỏ, hết ở phút thứ 2 | Gộp vào phép thử trên |
| Giãn lịch làm tăng lượt xem mỗi Long | Mục 3; lẫn yếu tố thời gian | Trung vị tháng sau so với khoảng nền |
| Bìa "tiêu đề thứ hai" hơn bìa lặp tiêu đề | Chỉ thấy bìa của bài thắng | A/B tiêu đề và bìa trong Studio |
| Đề phương Tây kể theo một vụ án có nạn nhân và bí ẩn không thua đề châu Á | Một kênh nhỏ làm được, có người dẫn lộ mặt | Chỉ thử khi chủ kênh đồng ý |
| Đổi thứ xa lạ ra giá tiền Việt trên tiêu đề giúp bấm | Vài bài thắng ngoài thị trường | Một cặp A/B |

## 7. Chưa làm được

- **CTR và lượt hiển thị theo video:** chưa có trong dữ liệu đã kéo, nên chưa tách được "ít người thấy" với "thấy mà không bấm". Đây là lỗ hổng lớn nhất.
- **Dự đoán 28 ngày:** chưa dòng nào tới hạn.
- **Giữ chân theo loại cảnh:** một điểm trên đường dài hơn một cảnh nhiều lần, khó tách.
- **Long dưới mức thường:** không có đường giữ chân; mọi kết luận ở mục 2 là về các Long khá.
- **Ba dòng dự đoán đã tới hạn không chấm được** vì video không có số trong dữ liệu; cần người có quyền kênh xem lại.
- **FS, BUD, VSD:** đợt này không có số của ba kênh đó. Các phép đo ở mục 1 và 2 làm lại được trên kênh nào có dữ liệu cùng cấu trúc.

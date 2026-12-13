# C. Hình ảnh và dựng cho Long (kênh tài liệu/giải thích không mặt) - GH-763 đợt 2

> Ghi chú: các ảnh contact sheet, thumbnail, phụ đề tải về được nhắc trong báo cáo là media cục bộ của lượt nghiên cứu, không đưa vào repo (chỉ giữ số đo và link công khai).

Ngày đo: 13/12/2026. Công cụ: yt-dlp (360p, đoạn 60-90 s), ffmpeg scene detect, contact sheet 8 khung, nhìn bằng mắt. Contact sheet giữ ở `c_media/*_sheet.jpg`, lưới 12 khung của ta ở `c_media/ours/grid.jpg`. File video đã xoá.

## 0. Mẫu và giới hạn đo (nói thật)

Đã đo (tải đoạn, đếm cắt, nhìn khung): 6 video, 5 kênh.
1. LEMMiNO - Cicada 3301 (43,6 triệu lượt): https://youtu.be/I2O7blSSzpI (0-90 s và 483-543 s)
2. MagnatesMedia - Why Subway Is Dying (1,24 triệu): https://youtu.be/lsIe2Tq2niA (0-90 s và 465-525 s)
3. MagnatesMedia - MySpace (1,0 triệu): https://youtu.be/jb1gWuzczSQ (0-90 s)
4. PolyMatter - China's Fundamental Economic Problem (1,5 triệu): https://youtu.be/d7SVsqg4Jzk (0-90 s)
5. Johnny Harris - Why everyone's mad about China's new map (4,3 triệu): https://youtu.be/WpQQOQ__1ok (0-90 s)
6. Wendover - Why There Are So Many Different Hotel Brands: https://youtu.be/Fz9vY4DVCQ8 (0-90 s)

Đã chọn nhưng KHÔNG đo được (tải đoạn giữa bị treo nhiều lần, hết thời gian; Lessons from the Screenplay Dark Knight pFUKeD3FJm8, Vox Why all world maps are wrong kIID5FDi2JQ chưa tải): coi là chưa nghiên cứu. Chưa chạm: JCS, Bright Sun Films, Fern, kênh VN faceless (tìm được ID Bright Sun/JCS nhưng không tải).
Giới hạn kỹ thuật: (a) chỉ 3 video có đoạn giữa (LEMMiNO, Subway) hoặc không có (còn lại): kết luận về "cả video" là SUY LUẬN từ 90 s đầu; (b) ngưỡng scene detect bỏ sót hoà tan/chuyển động liên tục (LEMMiNO báo 0 cắt dù hình đổi liên tục), nên "cắt/phút" chỉ là nhịp đổi khung cứng; (c) tỷ lệ chữ là mắt thường trên 8 khung/đoạn, không phải đo từng giây.

## 1. Số đo nhịp cắt (ffmpeg scene, đoạn 90 s trừ khi ghi khác) [ĐO]

| Video | cắt/phút (ngưỡng 0,3) | (ngưỡng 0,1 / 0,2) | Ghi chú |
|---|---|---|---|
| LEMMiNO Cicada 0-90 s | 0 | 0 / 0 | không có cắt cứng; toàn bộ là một "không gian" chuyển động liên tục |
| LEMMiNO 483-543 s | 0 | - | như trên |
| Magnates Subway 0-90 s | 28,7 | 108 cắt (ngưỡng 0,1) = 72/phút | mở đầu cực dày |
| Magnates Subway 465-525 s | 11,0 | 20/phút (0,2) | thân bài chậm lại còn khoảng 1/3 so với mở đầu |
| Magnates MySpace 0-90 s | 24,7 | 44,7/phút (0,2) | |
| PolyMatter 0-90 s | 1,3 | 2 cắt | biểu đồ tự vẽ trong khung, không cắt |
| Johnny Harris 0-90 s | 31,3 | 39,3/phút (0,2) | tin tức thật + người dẫn |
| Wendover 0-90 s | 4,7 | 6,7/phút (0,2) | cảnh dài, camera trôi |
| Ta: mim-t3-gia-xe-mua 0-90 s | 0 | 3 cắt (0,1) = 2/phút | |
| Ta: cùng video 600-690 s | 3,3 | 8 cắt (0,1) = 5,3/phút | |

Đọc: "nhịp cắt" của các kênh không có chuẩn chung: 0 (LEMMiNO), 1-5 (PolyMatter, Wendover), 11-30 (Magnates thân bài, Harris), tới 72/phút (Magnates mở đầu). Nhịp là hệ quả của phong cách + nội dung, phù hợp nguyên lý N3 trong `dao-dien-hinh-anh.md`. Quan trọng hơn con số: **trong mọi kênh ngoài, hình đổi liên tục bên trong khung ngay cả khi không cắt** (biểu đồ vẽ dần, camera không gian ba chiều, chữ chạy, icon bật ra). Ta đo được 0 cắt ở 90 s đầu nhưng nhìn lưới thì khung của ta là ảnh nền + một dòng chữ/phụ đề, và [SUY LUẬN, chưa đo chuyển động trong cảnh] nhiều cảnh ít đổi bên trong.

## 2. Mổ từng video (từ contact sheet, nhìn tận mắt)

### 2.1 LEMMiNO - Cicada 3301 (hình: `c_media/lemmino_cicada_a_sheet.jpg`, `_b_sheet.jpg`)
- [ĐO/nhìn] Toàn bộ hình là **đồ hoạ dựng lại đúng vật tang**: bài đăng 4chan dựng lại thành các tấm giấy/cửa sổ nằm trong không gian 3D, camera trôi và lia qua; sơ đồ cách dò dấu (INPUT -> OUTGUESS -> OUTPUT) vẽ ngay khi lời nói tới; số điện thoại cỡ lớn đồng hiện với giọng đọc từng số; phần Liber Primus là những trang sách bay, xếp, lật, chữ rune đỏ nhấn đúng chỗ đang nói; tiêu đề chương là thẻ chữ lớn + thanh sóng âm nhỏ.
- Một bảng màu: đen than/trắng ngà + đỏ làm nhấn. Chữ trên hình luôn **là vật thể** (bài đăng, tờ giấy, bản dịch), không phải chữ chép lời; không có phụ đề đè lên.
- Cảnh trừu tượng (cuộc truy tìm, mật mã) được biến thành **vật thể có thể chạm**: phiên bản "màn hình + con trỏ chuột" cho thấy người xem đang cùng giải đố.
- Cold open (90 s đầu): [ĐO] đi thẳng vào chính tấm ảnh gốc "We are looking for highly intelligent individuals" + quá trình giải mã từng bước; không có b-roll, không có hình minh hoạ chung.
- Không có người, không archival photo, không stock: faceless thuần, tất cả là dựng đồ hoạ cơ chế.

### 2.2 MagnatesMedia - Subway, MySpace (hình: `magnates_subway_a_sheet.jpg`, `_b_sheet.jpg`, `magnates_myspace_a_sheet.jpg`)
- [nhìn] **Một grade duy nhất cho cả video**: Subway = xanh lá + vàng (màu thương hiệu) phủ lên mọi ảnh stock/archival thành duotone; MySpace = xanh đêm + vàng cam. Ảnh tư liệu, stock, logo, icon đều bị ép vào palette đó nên nhìn như cùng một thế giới dù nguồn khác nhau.
- Chữ chiếm phần lớn khung: tiêu đề chữ khổng lồ ("LIES", "200", "THE $1000 THAT STARTED AN EMPIRE"), chữ chạy từng cụm có tô vàng từ khoá; khoảng 6/8 khung có chữ (ước tính bằng mắt, 70-80%). Khác ta: chữ ở đây có **chuyển động, kích thước thay đổi, tô từ khoá**, và thường **thay cho hình** khi chưa có hình.
- Ý trừu tượng ("người ký hợp đồng không đọc kỹ", "nhượng quyền bị bóc lột") = **silhouette vàng + dấu X + tờ hợp đồng có chữ nhoè**; ý "chuỗi cung ứng" = icon xe đẩy + lịch. Biểu tượng phẳng đơn giản thay cho ảnh stock.
- Ảnh archival (nhà máy cũ, đám đông đen trắng) có khung phim cũ + phủ màu; gương mặt nhân vật cắt khỏi nền, ghép lên nền duotone.
- Chuyển cảnh: whip/glitch/xoay, rất dày ở mở đầu (72 cắt/phút), bớt còn 11/phút ở thân bài [ĐO]. Chuyển động trong khung gần như mọi cảnh (zoom, parallax).
- Cold open: [ĐO+nhìn] ném ngay hình sốc + tiêu đề chương dạng "bí mật hoá" trong 3 giây; nhịp nhanh nhất ở đúng 30 s đầu rồi hạ.

### 2.3 PolyMatter - China economy (hình: `polymatter_chinaecon_a_sheet.jpg`)
- [ĐO] 1,3 cắt/phút. Hình là **biểu đồ tự vẽ trong chỗ**: đường thất nghiệp thanh niên tăng dần có nhãn "STOPPED PUBLISHING DATA" kèm cảnh báo, cột bán đất dựng dần rồi thêm cột mới ở màu nhấn; nhãn nguồn nhỏ ("Chinese government data") dưới mỗi biểu đồ.
- Một thế giới màu: nền đỏ sẫm + vàng nhấn + trắng; kèm 1 ảnh stock thật (hội chợ việc làm) và 1 ảnh toà nhà sàn chứng khoán ở đầu/cuối biểu đồ. Tức: biểu đồ là chính, ảnh chỉ là dấu chấm cảm.
- Cách trực quan hoá số: **một biểu đồ = một ý, giữ đủ lâu để đọc, dùng màu nhấn đánh dấu đúng điểm lời nhắc**. Không có chữ chép lời.
- Cold open: [nhìn] khung 1 là ảnh người thật, khung 2 gần như trống (nghỉ), rồi vào chuỗi biểu đồ chứng minh luận điểm. Mở bằng bằng chứng số, không bằng cảnh minh hoạ.

### 2.4 Johnny Harris - China map (hình: `harris_chinamap_a_sheet.jpg`)
- [ĐO] 31 cắt/phút. Không phải faceless: có người dẫn ngồi bàn làm việc, nhưng phần lớn hình là **tư liệu thật của chính sự kiện** (bản tin CCTV, phỏng vấn Kamala Harris tại ASEAN, bản đồ chuẩn 2023 của Trung Quốc) trong khung CRT/viền đen có nhãn nguồn, cộng bản đồ 3D (lia camera, vạch đỏ đường biên chạy dần). Chữ trích dẫn đặt ngay trên đúng khung tin tức ("Great harm to society").
- Bản đồ ở đây "đang làm việc": đường biên được tô khi lời nói về nó. Cold open: bản đồ gốc (tấm bản đồ gây tranh cãi) hiện đầu tiên, rồi bằng chứng tin tức.

### 2.5 Wendover - khách sạn (hình: `wendover_hotel_a_sheet.jpg`)
- [ĐO] 4,7 cắt/phút. Hình = **bằng chứng của đúng địa điểm**: ảnh vệ tinh Google Earth của khu Chicago, ghim đỏ hạ xuống đúng ba khách sạn, mặt tiền từng thương hiệu, rồi **ảnh nội thất trong khung laptop** kèm nhãn nguồn nhỏ ("Home2 Suites... by Hilton"). Camera trôi chậm ở mọi cảnh.
- Cơ chế "ba thương hiệu khác nhau trong cùng một toà nhà" được kể bằng ảnh vệ tinh + ghim + so sánh nội thất, không bằng chữ.
- Ít chữ hơn hẳn Magnates (chỉ nhãn nhỏ).

## 3. Mẫu số chung rút ra [SUY LUẬN từ 6 video, cỡ mẫu nhỏ]

1. **Hình luôn đang làm việc**: không video nào dùng ảnh nền + chữ chép lời như cảnh mặc định. Cái thay thế là (a) vật tang dựng lại (LEMMiNO), (b) biểu đồ tự vẽ (PolyMatter), (c) bản đồ/ảnh vệ tinh có ghim (Wendover, Harris), (d) tư liệu của chính sự kiện có nhãn nguồn (Harris, Wendover), (e) icon/silhouette phẳng cho khái niệm (Magnates).
2. **Một thế giới màu cho cả video**, ép mọi nguồn vào một grade (Magnates duotone, PolyMatter đỏ, LEMMiNO đen+đỏ). Nhìn lưới 8 khung của bất kỳ video nào là nhận ra ngay kênh/video.
3. **Số được vẽ, không đọc**: biểu đồ kèm nhãn nguồn nhỏ + điểm nhấn màu (PolyMatter); số điện thoại hiện từng chữ số theo lời (LEMMiNO).
4. **Chữ có hai dạng khác nhau**: chữ là vật thể/bằng chứng (LEMMiNO, Harris, PolyMatter nhãn) và chữ là giọng nhấn có chuyển động (Magnates). Chữ tĩnh chép lời là dạng ta hay dùng, ít thấy trong mẫu.
5. **Nhịp cao ở 30 s đầu, hạ ở thân bài** (Magnates 72 -> 11/phút) [ĐO, chỉ 1 video]; các kênh chậm (PolyMatter, LEMMiNO) giữ bằng chuyển động liên tục.
6. **Cold open dựng từ bằng chứng chính**: bài đăng gốc (LEMMiNO), tấm bản đồ gây tranh cãi (Harris), biểu đồ đầu tiên (PolyMatter), ảnh vệ tinh nơi xảy ra (Wendover). Không ai mở bằng ảnh stock chung chung.
7. Nhãn nguồn nhỏ xuất hiện ở 3/6 video (PolyMatter, Wendover, Harris) [nhìn].

## 4. So với video của ta: mim-t3-gia-xe-mua (lưới 12 khung: `c_media/ours/grid.jpg`)

Nhìn thẳng lưới (12 khung đều theo thời gian, video 25 phút 49 s):
- **Điểm mạnh [nhìn]:** một grade nhất quán (xanh than + cyan), ảnh stock đêm/mưa điện ảnh đẹp, có biểu đồ cột (khung 5: thời gian chờ 3 vs 10-15 phút, đọc ngay), có sơ đồ 4 bước (khung 11), ảnh polaroid so sánh (khung 2), đồng hồ lớn làm motif (khung 6, 9). Đây là chất lượng ngang tầm Wendover/PolyMatter ở một số cảnh.
- **Điểm yếu [nhìn, SUY LUẬN]:**
  1. 7/12 khung là **ảnh stock cảnh phố đêm/mưa** không kể cơ chế cụ thể (khung 3, 7, 8, 12). Với đề "giá xe" (cơ chế định giá), hình là không khí, không phải cơ chế. Các kênh ngoài thay chỗ này bằng bản đồ nhiệt/sơ đồ/vật tang.
  2. Phụ đề cỡ lớn + chữ trong khung + dòng nhãn chương trên cùng: mắt có 3 chỗ để đọc (đúng điểm Murch "hướng mắt" trong guide mục 1.1).
  3. Khung 1 "43 góc phố giả lập ở Mỹ": con số lớn có chữ, nhưng hình nền là ảnh thành phố đêm chung chung, không cho thấy "43 góc phố" (không có bản đồ/lưới điểm).
  4. Khung 4 "BẢN ĐỒ NHIỆT - VÙNG SÁNG = THIẾU XE": là **chữ mô tả một bản đồ nhiệt chứ không phải bản đồ nhiệt**. Đây là khoảng cách lớn nhất so với PolyMatter/Wendover (họ vẽ ra chính cái đó).
  5. Nhịp bên trong cảnh: đo cắt chỉ 2-5/phút, nghĩa là cảnh dài (~12-30 s). Để giữ mắt cần chuyển động đổi nghĩa trong cảnh (như LEMMiNO/PolyMatter), mà từ khung tĩnh không biết ta có làm không (cần xem video thật).
- Kết luận trung thực: video của ta **không tệ về bề ngoài**, nhưng tỷ lệ "hình làm việc" thấp hơn mẫu ngoài; trên lưới, khoảng 3/12 khung là cơ chế/số thật (khung 5, 11, 2), phần còn lại là không khí hoặc chữ. Cổ điển điểm yếu: ta kể cơ chế bằng chữ + ảnh stock thay vì vẽ cơ chế.
- So với `dao-dien-hinh-anh.md`: N1, N2, N4, N5 trong guide mô tả đúng thứ các kênh ngoài làm. Guide đúng hướng; khoảng cách là **thực thi**, không phải thiếu nguyên lý. Guide chưa có: (a) **"một thế giới màu ép mọi nguồn"** (duotone/grade chung; guide chỉ nói look là giọng video), (b) **vật tang dựng lại thành vật thể có chuyển động trong không gian** (LEMMiNO), (c) **nhãn nguồn nhỏ dưới biểu đồ/ảnh**, (d) nhịp theo giai đoạn (rất dày 30 s đầu rồi hạ).

## 5. Chuyển được cho 6 kênh

- **MIM (công nghệ đời thường)**: sơ đồ/bản đồ thật thay ảnh stock cho cơ chế (bản đồ nhiệt thật vẽ bằng `map`/`heat` dữ liệu giả lập có nhãn, sơ đồ luồng 3 bước); vật tang dựng lại kiểu LEMMiNO cho đề có giao diện (màn hình điện thoại, bài đăng, thông báo) - dùng `ucard`/`file`/`print`. Nhãn nguồn nhỏ trên số liệu.
- **CK (cách X kiếm tiền)**: PolyMatter là mẫu gần nhất: một biểu đồ = một ý, nền một màu, điểm nhấn vàng, nhãn nguồn nhỏ; dùng `bars/ledger/candles` nhưng đặt "vẽ dần" theo lời và giữ đủ lâu.
- **CL (băng đảng, hội kín)**: vật tang (hồ sơ, tờ báo, ảnh cảnh sát) dựng thành không gian 3D nhẹ + camera lia (LEMMiNO/Harris); ảnh vệ tinh/bản đồ có ghim cho địa điểm (Wendover); grade duotone đồng nhất để biến ảnh archival rời rạc thành một thế giới (Magnates).
- **BUD/FS/VSD**: [SUY LUẬN, không có mẫu đo] ảnh tĩnh mạnh nên để yên; áp dụng "một thế giới màu" và nhãn nguồn nhỏ; icon/silhouette phẳng cho khái niệm trừu tượng chỉ hợp VSD/MIM.

## 6. Khác gì quy trình hiện tại (v4/director/storytelling)

- Guide hiện có là **bộ câu hỏi**, tốt; nhưng **chưa có bộ đồ nghề tương ứng** cho "vật tang chuyển động" và "biểu đồ tự vẽ theo lời" như cảnh chuẩn; `counter/bars/map` có sẵn nhưng nhìn khung ta, cơ chế vẫn hay là chữ + stock.
- Cổng `visual_mix` đo **tỷ lệ chữ** (≤15%), trong khi mẫu ngoài cho thấy vấn đề không phải lượng chữ mà là **chữ có làm việc không** (Magnates ~70% chữ nhưng chữ chuyển động/nhấn từ khoá và vẫn được 1-6 triệu lượt). [SUY LUẬN]: số chữ không phải biến đúng để quản; "cảnh có hình làm việc" mới là biến.
- Chưa có bước **chọn một grade ép mọi nguồn** trước khi render (hiện chỉ chọn look khác 3 video gần nhất để chống lặp kênh, không phải để làm một video thành một thế giới).

## 7. Đề xuất cho v5 (chủ kênh duyệt, không phải luật)

1. Thí nghiệm 1 Long CK theo kiểu PolyMatter: toàn bộ cơ chế là biểu đồ/sơ đồ tự vẽ trong một palette, ảnh stock ≤ 5 cảnh; so giữ chân với Long CK cùng đề cũ (cỡ mẫu 1, ghi dự đoán trước).
2. Một cảnh "vật tang chuyển động" mới trong kho (`desk`/không gian: các tờ giấy/cửa sổ nằm trong 3D, camera lia, chữ nhấn đúng chỗ nói) cho MIM/CL, thử trên một chương (tiền lệ: `escape`, `zoom`).
3. Lượt đạo diễn 3a thêm một câu hỏi: "cảnh này có là **vật làm việc** hay chỉ là không khí + chữ?" và ghi một dòng "grade chung của video này".
4. Nhãn nguồn nhỏ dưới mọi biểu đồ/ảnh tư liệu (ta có thật nguồn, nên rẻ; vừa tăng độ tin vừa giống 3/6 video mẫu).
5. Thử nhịp theo giai đoạn ở 30-40 s đầu (dày hơn) rồi hạ, ghi đối chứng với phút đầu hiện tại; đây là bằng chứng 1 video (Magnates), cần thêm mẫu.

## 8. Không nên chép

- Magnates: chữ khổng lồ mọi khung + glitch/whip dày 72 cắt/phút cho giọng TTS tiếng Việt (giọng ta chậm hơn; chữ chồng phụ đề sẽ vỡ). Chỉ lấy "grade chung" và icon phẳng.
- Harris: cấu trúc dựa vào người dẫn; hình tin tức thật (CCTV, AP) là tư liệu có bản quyền, không thuộc nguồn tự do của ta.
- LEMMiNO: cần dựng 3D chuyên sâu cho từng vật; chỉ chép nguyên lý vật tang, không chép độ phức tạp.
- Wendover: ảnh mặt tiền thương hiệu và Google Earth không dùng lại được khi giấy phép không rõ (dùng Commons/OSM thay).

## 9. Giới hạn dữ liệu

6 video, 90 s đầu (hai video có thêm 60 s giữa); không đo được chữ trên hình bằng máy; không có số giữ chân của họ ngoài số lượt xem; "outlier" chỉ xét theo lượt xem công khai; chưa kiểm LFTS, Vox, Fern, JCS, Bright Sun và kênh VN; kết luận về ta dựa trên một video (mim-t3-gia-xe-mua) và 12 khung, không xem cả video. Tải đoạn giữa bị treo nhiều lần nên bỏ.

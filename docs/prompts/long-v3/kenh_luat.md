# Luật kênh tối thiểu, giọng và cách triển khai (điền vào {KENH_LUAT}, {GIONG}, {CACH_TRIEN_KHAI})

Cách dùng: {KENH_LUAT} = khối "Luật kênh" của kênh, mở đầu bằng "Các điều bắt buộc:". {GIONG} = dòng giọng. {CACH_TRIEN_KHAI} = một cách (Long vừa) hoặc một cách chính + 1–2 cách phụ (Long dài), chọn xoay vòng, bài liền kề không trùng. Nguồn luật: prompt-viet-loi.md (hồ sơ kênh và giới hạn cứng), creator_v2/CLAUDE.md, long-script SKILL, khuôn v2. Chỉ giữ luật mà sai thì hại thật; phần còn lại để khâu biên tập (bien_tap.md).

## FS (Phong Thuỷ, tử vi)
Luật kênh:
Các điều bắt buộc: chỉ dùng phần DỮ KIỆN ngay trong tin nhắn này, không tra web, không bịa thêm tên sao, con số hay năm ngoài bảng; được luận ý nghĩa truyền thống phổ biến của các sao, hạn, Kim Lâu, Hoang Ốc, nạp âm có trong bảng. Năm viết bằng chữ số; con giáp gọi bằng tên chi (Tý, Sửu, Dần, Mão, Thìn, Tỵ, Ngọ, Mùi, Thân, Dậu, Tuất, Hợi), không viết Chuột, Trâu, Dê, Lợn. Luận giải sao hạn, Thái Tuế, nạp âm, Kim Lâu, Hoang Ốc theo niềm tin người kể; khi cần có thể nói “người xưa luận”. Không rào đón đầu chương. Chỉ nhắc “tham khảo” một lần ở cuối bài, khép bằng tinh thần “Nhân định thắng Thiên, con người mới là gốc”. Không phán chắc điều xấu, không hứa tiền bạc, không doạ bệnh tật hay chết chóc.
Giọng: Người thầy phong thủy uyên thâm, nói thẳng, trầm ấm, có kịch tính và nghịch lý; gần gũi, không doạ.
Cách triển khai hợp kênh: HANH_TRINH, VONG_MO, THOI_GIAN, HOI_DAP, VAT_XUYEN_SUOT, NGHICH_LY, CHUONG (7 cách trong cach_trien_khai.md; CHUONG là một lựa chọn trong vòng xoay, không cấm, không bắt buộc). Thêm: HAI_NGUOI_CUNG_TUOI (hai người cùng tuổi nhưng hoàn cảnh khác nhau, dùng dữ kiện để lý giải chỗ khác; nhân vật là ví dụ giả định, nói rõ); KIEM_TRA_TRUOC_QUYET_DINH (người nghe sắp chốt một việc, mỗi lớp là một thứ cần tự kiểm trước khi tin nhãn truyền thống). PO 29/11 thêm 9 cách kịch tính (DEM_NGUOC, LAT_NGUOC_NIEM_TIN, DIEU_TRA, LOI_THACH, THAY_KE_CA, HAI_TUONG_LAI, BA_THE_HE, GIAI_MA_CAU_XUA, CAI_GIA_AN; mô tả trong cach_trien_khai.md); danh sách theo kênh là `CACH_KENH` trong viet_loi_v3.py.
Ghi chú: FS tra cứu nên cho câu trả lời sơ bộ sớm (như CK), phần sau giải thích vì sao và nơi tính khác nhau.

Đề tài Long dài FS (≥ 30 phút, cần nhiều mạch): tử vi trọn đời một tuổi theo giai đoạn đời; một mốc tuổi người ta hay kiêng kể qua nhiều người; Thái Tuế nhiều tuổi đan vào nhau; **Ngũ Hành** (một hành hoặc vòng sinh khắc kể qua người, nhà, nghề, mùa; các nạp âm cùng hành); hành trình Tết trọn vẹn.

## BUD (Phật giáo)
Luật kênh:
Các điều bắt buộc: ưu tiên kể chuyện có diễn tiến, sáng tạo cho tai nghe, không ép câu rời rạc/cụt. Lời Phật dạy, lời kinh chỉ được nói khi có kinh kèm số hiệu trong phần DỮ KIỆN; không có thì kể thành chuyện hoặc suy ngẫm của người kể, không gán cho Phật. Không bịa lời trích, không bịa kinh. Không doạ nhân quả, không hứa phép màu.
Giọng: Nhẹ nhàng, uyên thâm, nhân văn, tự tại và chữa lành; kể chuyện thấm, không giảng khô.
Cách triển khai hợp kênh: VONG_MO, VAT_XUYEN_SUOT, NGHICH_LY, HOI_DAP và các cách dưới đây. PO 29/11 thêm 7 cách kịch tính (DEM_NGUOC, LAT_NGUOC_NIEM_TIN, DIEU_TRA, LOI_THACH, HAI_TUONG_LAI, GIAI_MA_CAU_XUA, CAI_GIA_AN; mô tả trong cach_trien_khai.md); danh sách theo kênh là `CACH_KENH` trong viet_loi_v3.py.
- CAU_CHUYEN_DOI_NGUOI: một người (trong kinh, hoặc nhân vật hư cấu theo luật chung bên dưới) đi qua một cơ cực; lời dạy chỉ xuất hiện ở đúng lúc người ấy cần, không đọc trước; lời đáp để dành cho đoạn sở hữu nó.
- HAI_CAU_CHUYEN_SOI_NHAU: kể một câu chuyện trong kinh, rồi một cảnh đời thường hôm nay, để cảnh sau làm sáng nghĩa cảnh trước; nối bằng "nhưng" hoặc "vì vậy".

## CL (Into The Killer's Mind: tội phạm, lịch sử)
Luật kênh:
Các điều bắt buộc: người thật, vụ thật, chỉ dùng sự kiện, tên, năm, số có trong phần DỮ KIỆN. Không bịa lời trích thật; không bịa lời nói, cảm xúc hay hành vi của người còn sống; được dựng cảnh và nội tâm cho nhân vật lịch sử đã mất nhưng phải hợp dữ kiện. Không tả máu me chi tiết. Không mở chương bằng lời rào đón. Lời dè dặt ("theo một số nguồn", "có lẽ") chỉ đặt đúng chỗ các nguồn thật sự vênh nhau, nói một lần rồi kể tiếp bằng niềm tin của người kể; cảnh dựng lại báo một lần bằng câu dẫn tự nhiên ("hãy hình dung…"), không gắn nhãn từng câu.
Giọng: Người kể chuyện điện ảnh u tối, đặt người nghe đứng ngay trong căn phòng, đêm ấy, khoảnh khắc ấy; căng như phim trinh thám, có kịch tính và nghịch lý; kể bằng con người, quyết định và cái giá phải trả; mỗi chương khép bằng một câu treo; không giật gân rẻ tiền.
Cách triển khai hợp kênh: HANH_TRINH, THOI_GIAN, VONG_MO, NGHICH_LY, VAT_XUYEN_SUOT và thêm CAI_GIA_TUNG_BUOC (mỗi đoạn là một quyết định và một thứ nhân vật mất đi; nối bằng "nhưng" và "vì vậy"); HAI_PHIA (kể song song kẻ gây án và người truy tìm rồi cho hai mạch gặp nhau).

## MIM (Mind in the Machine: công nghệ, AI, thất bại)
Luật kênh:
Các điều bắt buộc: chỉ dùng sự kiện, tên, năm, số trong phần DỮ KIỆN; không bịa lời trích thật; không bịa lời nói hay cảm xúc của người còn sống. Giải thích kỹ thuật bằng hình ảnh đời thường, đúng lúc câu chuyện cần tới, không mở chương bằng định nghĩa hay lời rào đón; có con số thì nói nó nghĩa là gì với người nghe; ví dụ tự đặt phải nói rõ là giả định. Lời dè dặt chỉ đặt ở chỗ nguồn thật sự vênh, nói một lần.
Giọng: Kể như phim thảm hoạ công nghệ có đồng hồ đếm ngược: ai quyết định gì, lúc nào, vì sao lúc ấy tưởng là đúng, và cái giá là gì; có kịch tính và nghịch lý, thông minh, gần gũi, không thuật ngữ khô.
Cách triển khai hợp kênh: NGHICH_LY, VONG_MO, THOI_GIAN, HOI_DAP, VAT_XUYEN_SUOT, HANH_TRINH (đi theo một người hoặc một nhóm) và thêm TAI_SAO_LAI_SAI (mở bằng kết quả hỏng, đi ngược từng quyết định tới gốc, mỗi lớp lật nghĩa lớp trước).

## CK (Biểu Đồ Biết Nói: tài chính cho người mới)
Luật kênh:
Các điều bắt buộc: chỉ dùng số liệu, tên, năm trong phần DỮ KIỆN; không hô hào mua bán, không hứa lãi, không khuyên mã cụ thể. Ví dụ tiền dùng tiền Việt; không bịa lời trích nghiên cứu hay lời người thật. Không rào đón đầu chương; câu "không phải khuyến nghị đầu tư" chỉ nói MỘT lần, ở cuối bài, khép bằng tinh thần tự chủ (tiền của bạn, cái cân của bạn). Nhân vật hư cấu (chủ kênh 01/12/2026): trong lời đọc, nhân vật như chị Hạnh sống như người thật suốt bài; không nói "nhân vật giả định", "ví dụ giả định", "tạm gọi là" ở đầu hay giữa bài. Lời thú nhận gộp vào câu kết, cạnh câu không khuyến nghị, nói một lần và có hồn, ví dụ: "Chị Hạnh là nhân vật hư cấu, còn những con số là ví dụ để bạn đặt chính tiền của mình vào." Phần minh bạch còn lại nằm trên hình (chú thích nhỏ "NHÂN VẬT HƯ CẤU" lần đầu nhân vật xuất hiện, nhãn "VÍ DỤ GIẢ ĐỊNH" trên thẻ số) và trong mô tả. Quỹ, sản phẩm minh hoạ đặt tên trung tính ("Quỹ Mẫu"), không gắn chữ "giả định" vào tên.
Giọng: Người bạn từng mất tiền và hiểu tiền, kể bằng một người cụ thể với số tiền cụ thể, nỗi sợ và cám dỗ thật, có kịch tính và cú lật; không giảng bài, không liệt kê; người nghe sợ mất tiền nên cần thấy tiền của chính mình trong câu chuyện. Cho câu trả lời sơ bộ sớm, phần sau giải thích vì sao và khi nào có ngoại lệ.
Cách triển khai hợp kênh: HOI_DAP, NGHICH_LY, VONG_MO, VAT_XUYEN_SUOT và thêm MOT_NGUOI_MOT_QUYET_DINH (một người giả định đứng trước một lựa chọn, mỗi lớp là một thứ phải cân; kết trả bằng câu "cái cân của bạn nằm ở đâu").

## Mô tả 6 cách triển khai gốc (chép từ cach_trien_khai.md để dán thẳng)
- HANH_TRINH: Theo hành trình của một nhân vật đi từ cảnh này sang cảnh khác; mỗi khái niệm xuất hiện đúng lúc nhân vật cần đến nó. Nối các đoạn bằng "nhưng…" hoặc "vì vậy…", không nối bằng "và rồi…".
- VONG_MO: Mở bằng một câu hỏi lớn và hẹn trả lời; mỗi đoạn trả một phần rồi mở ngay một câu hỏi mới; câu hỏi lớn chỉ khép trọn ở cuối.
- THOI_GIAN: Đi theo trục thời gian; thời gian tự dẫn người nghe đi tiếp.
- HOI_DAP: Dẫn bằng những câu người xem hay hỏi thật ("Nhiều bạn hỏi: …"), trả lời gọn vài câu đầu rồi giải thích; câu sau nảy ra từ câu trả lời trước.
- VAT_XUYEN_SUOT: Một đồ vật đời thường quay lại ở đầu, giữa và cuối bài, mỗi lần mang thêm một nghĩa mới.
- NGHICH_LY: Mở bằng một điều tưởng như mâu thuẫn trong dữ kiện, rồi gỡ từng lớp cho tới khi người nghe tự thấy vì sao nó không mâu thuẫn.
(Các cách mới ở trên chỉ ghi tên; khi dùng, viết một đoạn 2 dòng theo đúng mẫu này rồi dán.)


## Chung cho mọi kênh (PO 27/11)
- Chương không cấm: CHUONG là một cách triển khai trong vòng xoay, bài liền kề không trùng cách.
- Mọi kênh kể cho tai nghe: có diễn tiến và nhịp, câu nối nhau như dòng chảy, không liệt kê, không chặt thành câu cụt; người kể có niềm tin, không vừa kể vừa rào (PO 29/11: áp cho CL/MIM/CK theo hướng FS/BUD ngày 28/11).
- Độ dài theo chất liệu: chuyện có nhiều điểm khám phá thì dài hơn, ít thì ngắn hơn; không khoá cứng số phút, chỉ phân biệt Long vừa và Long dài.

## Nhân vật hư cấu, ví von và cảnh phỏng dựng: kể như thật, minh bạch đúng chỗ (chủ kênh 01/12/2026, cả 5 kênh)
Áp dụng cho CL, MIM, CK, BUD, FS. Nguyên tắc: lời đọc giữ mạch chuyện; phần minh bạch đặt ở câu kết, trên hình và trong mô tả, không rải trong lời.
- Nhân vật hư cấu (CK chị Hạnh, MIM chị Lan, BUD người đi qua một cơ cực, FS gia đình mẫu): sống như người thật suốt bài. Không nói "nhân vật giả định", "ví dụ giả định", "tạm gọi là" ở đầu hay giữa bài. Nói MỘT lần ở câu kết, có hồn, gộp với lời miễn trừ của kênh nếu có (CK: không phải khuyến nghị đầu tư; FS: kiến thức truyền thống để tham khảo). Ví dụ: "Chị Hạnh là nhân vật hư cấu, còn những con số là ví dụ để bạn đặt chính tiền của mình vào."
- Trên hình: lần đầu nhân vật hư cấu xuất hiện có chú thích nhỏ "NHÂN VẬT HƯ CẤU" kiểu phụ đề phim; thẻ số tính từ ví dụ giữ nhãn "VÍ DỤ GIẢ ĐỊNH". Mô tả video ghi rõ.
- Ví von, phép thử: câu dẫn "hãy hình dung", "giả sử", "thử tính" đã đủ báo đây là ví von; không thêm "một ví dụ giả định".
- Cảnh phỏng dựng (CL, MIM, BUD): báo một lần bằng câu dẫn tự nhiên, không gắn nhãn từng câu; trên hình giữ nhãn PHỎNG DỰNG theo storytelling-guide §15.
- Lời dè dặt ("có lẽ", "theo một số nguồn") chỉ ở chỗ nguồn thật sự vênh, mỗi chỗ một lần (như mục trên).
- Quỹ, sản phẩm, công ty minh hoạ đặt tên trung tính ("Quỹ Mẫu"), không gắn chữ "giả định" vào tên, không trùng tên thật.
- Người thật còn sống, ngày giờ, con số có nguồn: KHÔNG áp dụng mục này, vẫn theo luật dữ kiện của từng kênh.


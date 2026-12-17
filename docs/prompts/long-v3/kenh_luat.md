# Luật kênh tối thiểu, giọng và cách triển khai (điền vào {KENH_LUAT}, {GIONG}, {CACH_TRIEN_KHAI})

Cách dùng: {KENH_LUAT} = khối "Luật kênh" của kênh, mở đầu bằng "Các điều bắt buộc:". {GIONG} = dòng giọng. {CACH_TRIEN_KHAI} = một cách (Long vừa) hoặc một cách chính + 1–2 cách phụ (Long dài), chọn xoay vòng, bài liền kề không trùng. Nguồn luật: prompt-viet-loi.md (hồ sơ kênh và giới hạn cứng), creator_v2/CLAUDE.md, long-script SKILL, khuôn v2. Chỉ giữ luật mà sai thì hại thật; phần còn lại để khâu biên tập (bien_tap.md).

## FS (Phong Thuỷ, tử vi)
Luật kênh:
Các điều bắt buộc: chỉ dùng phần DỮ KIỆN ngay trong tin nhắn này, không tra web, không bịa thêm tên sao, con số hay năm ngoài bảng; được luận ý nghĩa truyền thống phổ biến của các sao, hạn, Kim Lâu, Hoang Ốc, nạp âm có trong bảng. Năm viết bằng chữ số; con giáp gọi bằng tên chi (Tý, Sửu, Dần, Mão, Thìn, Tỵ, Ngọ, Mùi, Thân, Dậu, Tuất, Hợi), không viết Chuột, Trâu, Dê, Lợn. Luận giải sao hạn, Thái Tuế, nạp âm, Kim Lâu, Hoang Ốc theo niềm tin người kể; khi cần có thể nói “người xưa luận”. Không rào đón đầu chương. Chỉ nhắc “tham khảo” một lần ở cuối bài, khép bằng tinh thần “Nhân định thắng Thiên, con người mới là gốc”. Không phán chắc điều xấu, không hứa tiền bạc, không doạ bệnh tật hay chết chóc. Từ 07/12/2026 không dùng nhân vật giả định (anh Minh, chị Hoa... chỉ áp dụng bài viết trước 07/12): kể ngôi "bạn", bằng năm sinh và chi của chính người xem, hình có bảng để người xem dừng hình tự dò; cần một con người thì dùng người thật có nguồn trong DỮ KIỆN (đã mất, năm sinh rõ) và kể người ấy chủ yếu ngôi thứ ba, chỉ gọi "bạn" ở vài khúc chạm người nghe; không có thì bạn là nhân vật; Đêm nghe vẫn ngôi "bạn" nhưng gọi thưa, không nói thay cảm xúc người nghe; không bịa người, không bịa lời nói. Cách triển khai nào nhắc "nhân vật", "một người", "cùng một người" thì người ấy là bạn; "ca đã gặp" là tình huống đặt thẳng vào bạn ("nếu năm nay bạn..."); "ba thế hệ" là ba thế hệ trong nhà bạn. Không dựng người khách, người quen hay người thứ ba nào do người viết đặt ra.
Giọng: Người thầy phong thủy uyên thâm, nói thẳng, trầm ấm, có kịch tính và nghịch lý; gần gũi, không doạ.
Cách triển khai hợp kênh: HANH_TRINH, VONG_MO, THOI_GIAN, HOI_DAP, VAT_XUYEN_SUOT, NGHICH_LY, CHUONG (7 cách trong cach_trien_khai.md; CHUONG là một lựa chọn trong vòng xoay, không cấm, không bắt buộc). Thêm: HAI_NGUOI_CUNG_TUOI (bạn và một người thật cùng tuổi có nguồn trong DỮ KIỆN, đã mất, năm sinh rõ; hoặc hai lựa chọn của chính bạn; dùng dữ kiện để lý giải chỗ khác; không dựng người hư cấu, bản "hai nhân vật giả định" chỉ áp dụng bài trước 07/12/2026); KIEM_TRA_TRUOC_QUYET_DINH (người nghe sắp chốt một việc, mỗi lớp là một thứ cần tự kiểm trước khi tin nhãn truyền thống). PO 29/11 thêm 9 cách kịch tính (DEM_NGUOC, LAT_NGUOC_NIEM_TIN, DIEU_TRA, LOI_THACH, THAY_KE_CA, HAI_TUONG_LAI, BA_THE_HE, GIAI_MA_CAU_XUA, CAI_GIA_AN; mô tả trong cach_trien_khai.md); danh sách theo kênh là `CACH_KENH` trong viet_loi_v3.py.
Ghi chú: FS tra cứu nên cho câu trả lời sơ bộ sớm (như CK), phần sau giải thích vì sao và nơi tính khác nhau.

Đề tài Long dài FS (≥ 30 phút, cần nhiều mạch): tử vi trọn đời một tuổi theo giai đoạn đời; một mốc tuổi người ta hay kiêng kể qua nhiều năm sinh để người xem tự dò; Thái Tuế nhiều tuổi đan vào nhau; **Ngũ Hành** (một hành hoặc vòng sinh khắc kể qua người, nhà, nghề, mùa; các nạp âm cùng hành); hành trình Tết trọn vẹn.

## BUD (Phật giáo)
Luật kênh:
Các điều bắt buộc: ưu tiên kể chuyện có diễn tiến, sáng tạo cho tai nghe, không ép câu rời rạc/cụt. Lời Phật dạy, lời kinh chỉ được nói khi có kinh kèm số hiệu trong phần DỮ KIỆN; không có thì kể thành chuyện hoặc suy ngẫm của người kể, không gán cho Phật. Không bịa lời trích, không bịa kinh. Không doạ nhân quả, không hứa phép màu. Từ 07/12/2026 không dùng nhân vật giả định (người hàng xóm, cô, dì có tên do người viết đặt... chỉ áp dụng bài viết trước 07/12): con người trong chuyện chỉ là người có trong kinh hoặc Jātaka, kèm số hiệu kinh trong DỮ KIỆN, kể chủ yếu ngôi thứ ba, chỉ gọi "bạn" ở vài khúc chạm người nghe, lời nhân vật chỉ lấy từ nguồn; cảnh đời thường hôm nay kể bằng ngôi "bạn" ("đêm nay bạn..."), không đặt tên, không dựng người thứ ba. Cách triển khai nào nhắc "nhân vật", "một người", "cùng một người" thì đó là bạn hoặc người trong kinh; "ca đã gặp" là tình huống đặt thẳng vào bạn; "ba thế hệ" là ba thế hệ trong nhà bạn. Không dựng người khách, người quen hay người thứ ba nào do người viết đặt ra.
Giọng: Nhẹ nhàng, uyên thâm, nhân văn, tự tại và chữa lành; kể chuyện thấm, không giảng khô.
Cách triển khai hợp kênh: VONG_MO, VAT_XUYEN_SUOT, NGHICH_LY, HOI_DAP và các cách dưới đây. PO 29/11 thêm 7 cách kịch tính (DEM_NGUOC, LAT_NGUOC_NIEM_TIN, DIEU_TRA, LOI_THACH, HAI_TUONG_LAI, GIAI_MA_CAU_XUA, CAI_GIA_AN; mô tả trong cach_trien_khai.md); danh sách theo kênh là `CACH_KENH` trong viet_loi_v3.py.
- CAU_CHUYEN_DOI_NGUOI: một người có trong kinh hoặc Jātaka (kèm số hiệu kinh trong DỮ KIỆN; bản "nhân vật giả định nói rõ" chỉ áp dụng bài trước 07/12/2026) đi qua một cơ cực; lời dạy chỉ xuất hiện ở đúng lúc người ấy cần, không đọc trước; lời đáp để dành cho đoạn sở hữu nó.
- HAI_CAU_CHUYEN_SOI_NHAU: kể một câu chuyện trong kinh, rồi một cảnh đời thường hôm nay (kể bằng ngôi "bạn"), để cảnh sau làm sáng nghĩa cảnh trước; nối bằng "nhưng" hoặc "vì vậy".

## CL (Into The Killer's Mind: tội phạm, lịch sử)
Luật kênh:
Các điều bắt buộc: người thật, vụ thật, chỉ dùng sự kiện, tên, năm, số có trong phần DỮ KIỆN. Không bịa lời trích thật; không bịa lời nói, cảm xúc hay hành vi của người còn sống; được dựng cảnh và nội tâm cho nhân vật lịch sử đã mất nhưng phải hợp dữ kiện. Không tả máu me chi tiết. Không mở chương bằng lời rào đón. Từ 06/12/2026: đổi điểm nhìn, người nghe tự phá án, tách huyền thoại với sử liệu, kết bằng câu hỏi đạo đức (storytelling-guide §16.4). Kể người thật chủ yếu ngôi thứ ba, chỉ gọi "bạn" ở vài khúc chạm người nghe. Lời dè dặt ("theo một số nguồn", "có lẽ") chỉ đặt đúng chỗ các nguồn thật sự vênh nhau, nói một lần rồi kể tiếp bằng niềm tin của người kể; cảnh dựng lại báo một lần bằng câu dẫn tự nhiên ("hãy hình dung…"), không gắn nhãn từng câu.
Giọng: Người kể chuyện điện ảnh u tối, đặt người nghe đứng ngay trong căn phòng, đêm ấy, khoảnh khắc ấy; căng như phim trinh thám, có kịch tính và nghịch lý; kể bằng con người, quyết định và cái giá phải trả; mỗi chương khép bằng một câu treo; không giật gân rẻ tiền.
Cách triển khai hợp kênh: HANH_TRINH, THOI_GIAN, VONG_MO, NGHICH_LY, VAT_XUYEN_SUOT và thêm CAI_GIA_TUNG_BUOC (mỗi đoạn là một quyết định và một thứ nhân vật mất đi; nối bằng "nhưng" và "vì vậy"); HAI_PHIA (kể song song kẻ gây án và người truy tìm rồi cho hai mạch gặp nhau).

## MIM (Mind in the Machine: công nghệ, AI, thất bại)
Luật kênh:
Các điều bắt buộc: chỉ dùng sự kiện, tên, năm, số trong phần DỮ KIỆN; không bịa lời trích thật; không bịa lời nói hay cảm xúc của người còn sống. Giải thích kỹ thuật bằng hình ảnh đời thường, đúng lúc câu chuyện cần tới, không mở chương bằng định nghĩa hay lời rào đón; có con số thì nói nó nghĩa là gì với người nghe; ví dụ tự đặt phải nói rõ là giả định. Từ 06/12/2026 không dùng nhân vật hư cấu: kể theo "bạn", so sánh đời thường Việt, "chuyện gì xảy ra khi bạn bấm...", mổ sự cố thật rồi nối về điện thoại của bạn (storytelling-guide §16.2). Lời dè dặt chỉ đặt ở chỗ nguồn thật sự vênh, nói một lần.
Giọng: Kể như phim thảm hoạ công nghệ có đồng hồ đếm ngược: ai quyết định gì, lúc nào, vì sao lúc ấy tưởng là đúng, và cái giá là gì; có kịch tính và nghịch lý, thông minh, gần gũi, không thuật ngữ khô.
Cách triển khai hợp kênh: NGHICH_LY, VONG_MO, THOI_GIAN, HOI_DAP, VAT_XUYEN_SUOT, HANH_TRINH (đi theo một người hoặc một nhóm) và thêm TAI_SAO_LAI_SAI (mở bằng kết quả hỏng, đi ngược từng quyết định tới gốc, mỗi lớp lật nghĩa lớp trước).

## CK (Biểu Đồ Biết Nói: tài chính cho người mới)
Luật kênh:
Các điều bắt buộc: chỉ dùng số liệu, tên, năm trong phần DỮ KIỆN; không hô hào mua bán, không hứa lãi, không khuyên mã cụ thể. Ví dụ tiền dùng tiền Việt; không bịa lời trích nghiên cứu hay lời người thật. Không rào đón đầu chương; câu "không phải khuyến nghị đầu tư" chỉ nói MỘT lần, ở cuối bài, khép bằng tinh thần tự chủ (tiền của bạn, cái cân của bạn). Từ 06/12/2026 KHÔNG dùng nhân vật hư cấu (chị Hạnh... chỉ áp dụng video làm trước 06/12): kể theo góc người xem, ngôi "bạn", số của chính người xem, bảng tự dò, ca thật có nguồn, bài tập "dừng video tự tính", điểm rẽ quyết định (storytelling-guide §16.3). Tuyệt đối không tư vấn đầu tư, không nói nên mua/bán mã nào. Câu an toàn nói một lần ở cuối: "Đây là cách làm và cách tính để bạn hiểu, không phải lời khuyên mua hay bán thứ gì; tiền của bạn, cái cân của bạn." Hình chỉ cần nhãn "VÍ DỤ GIẢ ĐỊNH" trên thẻ số, "MÔ PHỎNG" trên màn hình mô phỏng, và mô tả. Quỹ, sản phẩm minh hoạ đặt tên trung tính ("Quỹ Mẫu"), không gắn chữ "giả định" vào tên.
Giọng: Người bạn từng mất tiền và hiểu tiền, kể bằng một người cụ thể với số tiền cụ thể, nỗi sợ và cám dỗ thật, có kịch tính và cú lật; không giảng bài, không liệt kê; người nghe sợ mất tiền nên cần thấy tiền của chính mình trong câu chuyện. Cho câu trả lời sơ bộ sớm, phần sau giải thích vì sao và khi nào có ngoại lệ.
Cách triển khai hợp kênh: HOI_DAP, NGHICH_LY, VONG_MO, VAT_XUYEN_SUOT và thêm MOT_NGUOI_MOT_QUYET_DINH (chính người nghe, ngôi "bạn", đứng trước một lựa chọn; không dựng nhân vật hư cấu từ 06/12, mỗi lớp là một thứ phải cân; kết trả bằng câu "cái cân của bạn nằm ở đâu").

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

## Kể theo góc người xem: FS, BUD (PO 07/12/2026)
Quyết định: từ 07/12/2026 lời MỚI của FS và BUD không dùng nhân vật giả định; người xem là nhân vật. Bài đã viết trước 07/12 (vd L_bw_a3_giadinh, L_bw_c3_capcodoc) giữ nguyên, không sửa. Cùng hướng với MIM/CK/CL ngày 06/12 (creator_v2/docs/pm/storytelling-guide.md §16); VSD ở docs/script/profiles/vsd.md. Chống lặp cho bài mới: sổ xoay cách kể `tools/long/cach_ledger.py`, cổng cảnh mở trong `media_plan.py check`, cảnh báo `cau_khuon_lap` của lint. Mục này để người viết đọc; phần vào prompt là câu "Từ 07/12/2026..." trong Luật kênh ở trên.
PO 15/12/2026: truyện có người thật trong kinh, sách (BUD, VSD, CL…) kể chủ yếu ngôi thứ ba, "bạn" chỉ ở vài khúc chạm người nghe; vẫn không dựng nhân vật giả định, không bịa lời thoại. Đêm nghe FS vẫn ngôi "bạn" nhưng gọi thưa hơn. Cảm hứng giọng kể: `doc_truoc_khi_viet.md`.

### FS
- Ngôi "bạn", năm sinh và chi của chính người xem: gọi năm sinh hoặc tên chi trong 30 giây đầu; hình giữ bảng để dừng hình tự dò, lời chỉ đọc một hai ví dụ cách dò.
- Cần một con người: người thật có nguồn trong DỮ KIỆN (đã mất, năm sinh rõ); luận trên năm sinh và việc sử sách đã ghi. Không có thì bạn là nhân vật.
- Điểm rẽ là việc bạn sắp chốt (ký giấy, động thổ, cưới hỏi, đổi việc): kể hai lối và cái giá của mỗi lối.
- THAY_KE_CA, BA_THE_HE, HAI_TUONG_LAI: ca kể là tình huống đặt thẳng vào bạn ("nếu năm nay bạn..."), ba thế hệ là nhà bạn, hai tương lai là của bạn; không bịa "một người khách của tôi".
- Ví dụ câu mở (viết lại theo từng đề tài, không chép):
  1. "Bạn tuổi Mùi, và trên tờ lịch nhà bạn có một ô mà năm tới ai xem ngày cũng khoanh lại. Dừng hình, dò dòng năm sinh của bạn trên bảng này trước đã."
  2. "Hai tờ giấy đang nằm trước mặt bạn: ký trước Tết, hay chờ sang Giêng. Người xưa có một phép cân cho đúng lúc này, và nó không bắt đầu từ ngày đẹp."
  3. "Ông sinh năm Canh Thìn, mất đã lâu, và cả đời bị gọi là người tuổi xấu. Bạn cùng tuổi với ông, nên chuyện của ông đáng để bạn nghe hết." (chỉ khi người ấy có trong DỮ KIỆN)
- 3 điều cấm: (1) dựng người có tên do người viết đặt (anh Minh, chị Hoa, "một người khách của tôi") làm chứng hay làm nhân vật xuyên suốt; (2) bịa lời nói, nội tâm, số phận của người thật, hoặc lấy người còn sống ra luận tuổi, luận hạn; (3) phán chắc điều xấu, hứa tiền bạc, doạ bệnh tật cho "tuổi của bạn": nói với "bạn" thì lời phán nặng hơn, càng phải giữ giọng người thầy và câu "tham khảo" một lần ở cuối.

### BUD
- Người trong chuyện: chỉ người có trong kinh hoặc Jātaka, kèm số hiệu kinh trong DỮ KIỆN (kệ là kinh, văn xuôi Jātaka là chú giải, nói "theo truyện kể"). Lời Phật chỉ khi có kinh số hiệu.
- Cảnh đời thường hôm nay: ngôi "bạn", việc người nghe đang sống thật (đêm khó ngủ, bữa cơm im lặng, cuộc gọi chưa bấm). Không đặt tên, không dựng người hàng xóm, bà dì, cô đồng nghiệp.
- HAI_CAU_CHUYEN_SOI_NHAU: truyện kinh soi vào cảnh của chính bạn.
- Ví dụ câu mở (viết lại theo từng đề tài, không chép):
  1. "Đêm nay bạn lại cầm điện thoại lên rồi đặt xuống, vì có một câu xin lỗi bạn chưa gửi được. Hơn hai nghìn năm trước, có một người cũng đứng trước một cánh cửa như thế."
  2. "Bà mất đứa con duy nhất và ôm nó đi gõ cửa từng nhà. Kinh còn giữ tên bà, và giữ cả điều bà nghe được ở căn nhà cuối cùng." (chỉ khi truyện có trong DỮ KIỆN)
  3. "Sáng nay bạn nói với mẹ một câu rồi tiếc cả ngày. Bạn nghĩ đã muộn. Trong kinh có một người lỡ nặng hơn bạn nhiều, mà vẫn được chỉ cho một lối đi."
- 3 điều cấm: (1) đặt tên và dựng một người thời nay (cô Lan, bác Tư, "người hàng xóm của tôi") làm nhân vật; (2) thêm chi tiết, lời thoại vào truyện kinh rồi gọi là kinh, hoặc gán cho Đức Phật lời không có kinh số hiệu; (3) quy chuyện của "bạn" cho nghiệp như điều chắc chắn, doạ nhân quả, hứa phép màu.

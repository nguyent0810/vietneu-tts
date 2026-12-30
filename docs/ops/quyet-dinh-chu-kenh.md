# Sổ quyết định của chủ kênh (MIM, CK, CL)

Cập nhật 31/12/2026. Tổng hợp từ memory của Lead, `creator_v2/CLAUDE.md`, `creator_v2/AGENTS.md` và các issue. Đây là bản đã lọc cho repo public: không tài khoản, đường dẫn máy, IP, khoá, số doanh thu.

Cách đọc:
- Mỗi dòng: ngày, quyết định, lý do ngắn. Ngày là ngày chủ kênh quyết định (dd/mm/2026).
- Hai quyết định mâu thuẫn thì chỉ giữ bản mới. Bản cũ nằm ở mục "Đã thay thế" cuối file.
- Đây là sổ ghi, không phải luật mới. Muốn thêm hay đổi một dòng thì hỏi chủ kênh trước (10/12).
- Chỗ nào `creator_v2/CLAUDE.md` hay `creator_v2/AGENTS.md` lệch với sổ này thì sổ thắng (chủ kênh duyệt 22/12); hai file đó ghi câu này ở đầu.
- Lead sửa file này bằng PR. Khi chủ kênh quyết điều mới, thêm dòng có ngày; khi nó đè điều cũ, chuyển dòng cũ xuống mục "Đã thay thế".
- Cách dùng: `docs/ops/lead-runbook.md` (việc theo nhịp) và skill `lead-ops`.

## 1. Nhịp đăng: Long, Short, lịch

- 30/12: chủ kênh duyệt năm đề xuất từ bản phân tích ba kênh (`creator_v2/docs/pm/tickets/2026-12-30-fable-phan-tich-sau-3kenh.md`). Nhịp: mỗi kênh tối đa 3 Long mỗi tuần, trong đó một bài đầu tư lớn (đề, tiêu đề, bìa, 60 giây đầu); Long đã dựng thì giãn lịch, không bỏ. Thay "CL 1 Long mỗi ngày" (04/12) và "phủ kín mọi ô" (28/11). Lý do: ở CL giờ xem mỗi Long giảm từ khoảng 70 (lứa tháng 10) xuống dưới 6 (lứa tháng 12) khi số bài tăng từ 9 lên 25. Xét lại sau 4 tuần.
- 30/12: hai Long Tết của CK (tiền lì xì mới, lon bia) dời từ 08 và 11/01 sang sau 20/01/2027.
- 22/12: hướng Short từ lô 03/01/2027, dựa trên số của 766 Short. CL mỗi ngày: một bài luật Việt Nam hỏi người xem, một bài lừa đảo hoặc vượt ngục, một chuyện ma; không làm mafia/băng đảng ở Short. MIM: hai bài "Vì sao [đồ quen]" và một mẹo đối chứng. CK: chỉ tiền của chính người xem. Tránh khung 13:30 (sáu Short CK đã dời sang 21:00). Đo lại khoảng 10/01/2027.
- 18/12 (D1-D4 của #929): repo giữ public; Lead tự merge PR chỉ sửa skill/runbook khi CI xanh; thay đổi có tính luật hỏi chủ kênh. Lý do: bất kỳ agent nào cũng phải nối việc được chỉ từ repo.
- 22/11, giữ nguyên tới nay: Long render xong, qua đủ cổng và QA khung hình thì Lead tự chọn giờ và hẹn lịch ngay, không chờ chủ kênh xem. Luôn upload private kèm `publishAt`, không bao giờ public ngay. Lý do: chủ kênh muốn tốc độ (13/11 và 22/11).
- 13/11: khung giờ đăng quanh 20:00-21:00 giờ VN. MIM và CK 20:00 VN (13:00Z), CL 21:00 VN (14:00Z). Lý do: giờ cao điểm khán giả.
- 04/12: CL giữ 1 Long mỗi ngày.
- 10/12: MIM và CK 3 Long mỗi tuần, một khuôn trong 3 tuần (CK "cách một quán/nghề quen kiếm tiền", MIM "tại sao [thứ quen]"). Lý do: tập trung chất lượng và học theo khuôn. Chốt nhịp cuối bằng số liệu ngày 20/12 (06/12).
- 10/12: Short 3 mỗi ngày mỗi kênh; xét lại sau 24 giờ; dưới 1.000 view là thua, ghi lý do và thử biến thể khác; tìm ra tiêu chí thắng thì mở rộng. Lý do: chủ kênh phán từng Short ở 24 giờ, không đợi 2 tuần.
- 15/12: giữ 3 Short mỗi kênh mỗi ngày; một Short đạt khi quá 1.000 view trong 24 giờ.
- 15/12: Short thua theo khuôn cũ thì ẩn (private) và làm lại theo khuôn v5 (`*-remake-*`, ghi `remake_of`). Short CK đã đạt thì giữ công khai.
- 10/12: 5 clip Flow miễn phí mỗi ngày dành cho Short: 3 CL, 1 MIM, 1 CK (clip điểm nhấn trong Short).
- 13/11: gắn "Video liên quan" về một Long cho mọi Short CL/CK/MIM, kể cả Short đã đăng (#333). Lý do: Short sang Long đang bằng 0.
- 12/10, giữ nguyên: sổ khung giờ Short ở `data/shorts_slots.json`, xem chỗ trống bằng `scripts/shorts_grid.py`.
- 20/10 và 13/11: đừng tự đặt trần số upload; chỉ YouTube hạn chế (CK từng bị chặn sau khoảng 10 upload/ngày). Long upload trước Short. Một kênh một chuỗi upload.
- 06/12 (D3): gắn end screen cho Long đã đăng được phép (không đổi tiêu đề, mô tả, thumbnail).
- 15/12: được ghi playlist theo cụm lên kênh (#659); thương hiệu kênh nằm ở end screen (#655), bỏ brand sting (#56).
- 27/10: đo mỗi Long ở 24 giờ, 72 giờ, 7 ngày: impressions và CTR theo nguồn, giữ chân 30 giây, AVD, watch time trên 1.000 impressions, người xem quay lại, lượt xem từ Short. Impressions thấp thì xem lại đề; CTR thấp thì xem lại đóng gói; rời sớm thì xem lại mở đầu.
- 06/12: ghi một dòng dự đoán vào `output/ops/predictions.jsonl` trước MỖI lần đăng (cổng ở `publish_long.py`), chấm ở 7 và 28 ngày. Thẻ điểm mỗi thứ Hai (#654). Đầu tháng: radar, thử mù, chạy lại tracker. Retro 05/01/2027; quyết đường đi 15/01/2027 (#669, #671).
- 15/10: mục tiêu YPP theo ngưỡng mới từ 01/02/2027 (1.000 sub + 8.000 giờ xem dài); mốc giữa là 500 sub. Đo mỗi 4 tuần; giờ xem không gấp đôi thì đổi cách chọn đề, không tăng sản lượng.
- 22/10: CL là kênh dẫn đầu YPP; MIM và CK ở chế độ bảo trì rồi tăng dần theo số liệu.
- 15/12: #100 bước 5-7 chờ sau Tết; việc bỏ dần #159 chờ sau 17/01/2027.

## 2. Nội dung, ngách, kênh

- 31/12, CK: được nêu tên công ty thật khi có nguồn báo chí hoặc tòa án; vẫn không logo, không mã cổ phiếu, không khuyên mua bán. Lý do: chuyện thương hiệu Việt cần tên thật.
- 31/12, CL: án dân gian thời Thanh không tự động được làm như kỳ án châu Á khác; chủ kênh chọn từng bài. Đề cung đình nhà Thanh vẫn tạm dừng. Trùm ma túy Mỹ tính là mafia Mỹ, không làm.
- 30/12, CL: Long quay về thế giới ngầm và kỳ án châu Á gắn phim người Việt biết, kể theo số phận nhân vật; ngừng làm thêm mafia Mỹ sau các bài đã dựng. Thu hẹp hướng 11/12.
- 30/12, MIM: mở lại mạch chuyện lớn của AI và chip ("đầu tư lớn hơn"); hai bài kế là Siri AI tiếng Việt và phần nối của bài chip. Thay phần "bỏ người đấu máy" của 11/12.
- 30/12: "nghiên cứu repo explainer video xem 133 cách dựng áp dụng vào 3 kênh ntn để hiệu quả, k thay workflow cũ nhưng cải thiện": mượn cách dựng thành biến thể cảnh trong engine hiện có, không đổi quy trình.
- 11/12 (CL): ngách băng đảng, hội kín, xã hội đen (YouTube xếp CL cạnh nhóm này; từ khoá tìm: ms13, cartel, mafia, Tam Hoàng, Illuminati...). Tạm dừng đề cung đình nhà Thanh. Lý do: dữ liệu nguồn truy cập 90 ngày.
- 04/12 (CL): đề ưu tiên nhân vật Trung/Hoa ngữ, phim ảnh. Đóng gói mới cho video CL mới: TÊN IN HOA + "Ngoài Đời Thật" + câu hỏi trong 40 ký tự đầu. Không đụng video cũ; tên kênh giữ nguyên.
- 18/12 (CL): CL Năm Cam đã đăng và thất bại, không đề xuất lại chuỗi Năm Cam đánh số. Thử Bonnie và Clyde làm Long thử (sửa theo tai nghe, nhân vật đi trước, câu "giá như", chuỗi phân cảnh). "Chuỗi Tam Hoàng" chưa bao giờ là chuỗi đánh số: chỉ 2 Long và 4 Short.
- 15/12: "Astro Việt Insights" là kênh của chủ kênh, không coi là đối thủ. Không dùng nhân vật vẽ hay linh vật cho CK và MIM.
- 11/12 (CK): đào sâu "Cách một [quán/nghề] kiếm tiền" (kênh lân cận trong khuyến nghị: Rõ Chuyện, Dom Tài Chính, Ếch Biết Tuốt). Short: biểu đồ giá vàng, lãi kép.
- 06/12 (CK): chuỗi "Chứng khoán từ số 0" ngừng làm tập mới (tập đã làm hay đã hẹn vẫn đăng); xét lại ở retro 05/01. Thử 2-3 Long "kinh tế học của thứ quen thuộc".
- 15/12 (CK): định vị "giải thích cơ chế kiếm tiền, không khuyên đầu tư". Ghi vào phần Giới thiệu kênh và mọi brief kịch bản CK.
- 06/12: CK không dùng nhân vật hư cấu cho video mới; kể với "bạn", số của chính người xem, ca thật có nguồn, bài tập tự làm, danh mục mô phỏng công khai có nhãn. MIM = giải thích công nghệ dễ hiểu; CL = góc kể sâu.
- 11/12 (MIM): bỏ "người đấu máy" (Lee Sedol, AlphaGo đã làm, dữ liệu cũng không ủng hộ); dùng "Tại sao [đồ quen]" (QR, cờ đam từng top). Thử 6 Long MIM theo hướng "trọn bộ / công nghệ người Việt dùng"; không đạt trên 1.000 view ở 28 ngày thì định vị lại thành giải thích rộng (06/12).
- 11/12: tiêu đề mở bằng từ khoá khán giả gõ, rồi nghịch lý hoặc cái giá. Mỗi video có thử nghiệm A/B tiêu đề + thumbnail (mục 5).
- 15/11: tiêu đề, cold open, hình mở đầu dẫn bằng bi kịch, nghịch lý hoặc đồng hồ đếm; 3 giây đầu của Short và 40 giây đầu của Long phải dồn cú sốc. 17/11: tiêu đề và chữ thumbnail phải có từ khoá tìm kiếm (sự kiện, người, chất).
- 15/11: 10 giây đầu của Long mở bằng hình chuyển động, không thẻ chữ, câu gây sốc trong 3 câu đầu.
- 28/11: hết hàng đợi đề thì Lead tự nghiên cứu đề nóng kế tiếp, viết plan và làm tiếp, không chờ duyệt; vẫn giữ cổng chất lượng.
- 15/12: báo cáo Oracle chỉ để tham khảo; quyết định đề luôn do Lead. 14/12: không kéo video đối thủ bằng yt-dlp (YouTube chặn); đọc phân tích hằng ngày Oracle + máy Mac.
- 11/12: không thêm cổng kiểm nội dung dòng `bằng chứng cầu`. Dòng này vẫn phải có trong plan của Long mới (cổng 5 dòng ở #672 chỉ kiểm có chữ), viết gì cũng được; chưa có bằng chứng thì ghi "không có, coi là cược" (câu chữ làm rõ 23/12). Học cách YouTube khám phá kênh thay vì thêm ràng buộc.
- 18/12: trước khi đề một đề, kiểm `upload_log` và các kết luận cũ của chủ kênh. Đổi đề đã duyệt (như Bugsy sang Bonnie) thì hỏi chủ kênh.
- 24/12: Lead tự viết plan và làm Long, không hỏi từng đề; mỗi đề phải qua nghiên cứu niche, hot search và keyword. Đổi một đề chủ kênh đã duyệt thì vẫn hỏi (18/12). PR #769 giữ lại tới khi Flow chạy bình thường. Chủ kênh: "1000: e tự viết và làm luôn, theo đúng quy trình nghiên cứu niche, hot search, keywork là đc, 769 ok theo đề xuất, còn lại ok e".
- 21/12: Short không còn mốc thời lượng hay số từ cứng (bỏ 25–40 giây và 55–135 từ); Lead điều phối độ dài theo nội dung, chỉ giữ giới hạn 3 phút của YouTube Shorts. Long không rút ngắn: tăng tỷ lệ xem bằng chất lượng truyền tải và nội dung. CK dừng Long chứng khoán lý thuyết, dồn vào "cách một nghề kiếm tiền". CL thử Short "Điều X + vụ án có tên". Thử cả 5 cách tăng xem lại Short (`creator_v2/docs/pm/shorts-rewatch-research.md`), mỗi kênh một biến mỗi ngày. Số Studio lấy bằng `webauto studio collect`.
- 18/11: độ dài Long theo câu chuyện, không cố định phút hay số chương (Vidocq 43 phút được duyệt); chỉ giữ sàn tối thiểu `floor.py`.
- 23/12: bỏ sàn số chương của CL trong `floor.py` (trước là 10); các sàn âm tiết, ảnh, b-roll, loại cảnh giữ nguyên. Chủ kênh: "cái tôi cần là 1 câu chuyện đào sâu, nhiều lớp lang ý nghĩa, cách kể chuyện hay, lôi cuốn khán giả, bao nhiêu chương hay hồi k quan trọng".
- 29/10 và 17/11: sàn kỹ thuật (giọng, nhịp, tài sản, cắt, chữ cụt, nguồn, lỗi render) áp mọi kênh. Không hạ ngưỡng để một video qua.
- 25/12: chủ kênh nghe mẫu VieNeu 3.9.1 của Anh Khôi (CL) và Ngọc Huyền (CK), nói "ok các giọng mới ổn đó"; cùng ngày nghe mẫu Thanh Bình (MIM), nói "2 file Thanh Bình ổn nhé". Long mới của CL, CK và MIM đọc bằng 3.9.1; Long đã thu giọng giữ bản cũ.
- 05/11: một workflow cho cả ba kênh; luật riêng từng kênh là dữ liệu (ví dụ MIM chỉ nhận ảnh PD/CC0/CC BY).

## 3. Lời và kể chuyện

- 12/12: chủ kênh là nhà sáng tạo nghệ thuật; lời Long do agy Gemini viết từ một brief NGẮN (câu chuyện, mạch cảm xúc, người xem là ai, mẫu giọng của Long hay nhất). Không đưa danh sách luật, tên cổng, giới hạn chữ vào brief người viết. Dữ kiện nằm ở hồ sơ riêng. Soát sự thật là lượt nhẹ riêng, không chạm giọng. Lead duyệt như một người đọc: đọc to, so với Long hay nhất.
- 16/12: thứ tự người viết lời: agy máy chính, rồi agy node Mint (tài khoản thứ hai), rồi Claude Sonnet (mẫu `claude_viet_loi.md`, văn xuôi nghệ thuật), rồi GPT qua `codex exec` chế độ chỉ đọc (`-m gpt-6-luna`). agy hết hạn thì chuyển ngay, không chờ. Chủ kênh chọn bản Sonnet cho Long ASML. Lý do: không để sản xuất chờ hạn mức.
- 17/11: lời hay như bản Gemini web; hai lượt (dữ kiện, rồi văn phong từ prompt ngắn + mẫu giọng). Cho phép phóng tác phỏng dựng; chỉ giữ giới hạn cứng: không bịa lời trích thật, không bịa nội dung về người còn sống, không chi tiết máu me, đúng định dạng file.
- 16/11 và 18/11: soát sự thật chỉ trên chỗ nói tư liệu (tên, nơi, ngày, số, ai làm gì, trích dẫn). Không khống chế "hedge"; không đòi nhãn `{pd}` cho khí quyển điện ảnh.
- 12/11: mọi dòng gọi tên người, biệt danh, chức danh, vai phim/truyện phải có dòng riêng trong `factcheck.md` (storytelling-guide mục 10). Lý do: Hòa Thân từng bị gọi nhầm "Lưu gù".
- 11/11: 6 lỗi nhịp kể (nhiều câu đều nhau như hồ sơ vụ án; giới hạn nguồn nói một lần ngay cạnh khẳng định; kể liền mạch, bối cảnh nói trước; mất mát lớn có một nhịp dừng bằng một chi tiết thật; giữ trình tự thời gian; không kể động cơ người thật). Chuẩn duyệt kể chuyện ở #286.
- 17/11: không đặt giới hạn số từ mỗi câu trong brief (đã gỡ cả cổng `craft.py` ở #480). Lý do: ép độ dài làm văn cụt.
- 20/11: số trong lời đọc nói như người thật ("hơn mười tám triệu", "ba triệu rưỡi"); số chính xác lên hình.
- 07/10: không mở bằng "trả lời ba câu hỏi"; mỗi video một dạng lộ trình khác video trước của kênh.
- 10/11: mọi brief viết lời trỏ tới `docs/pm/storytelling-guide.md` (năm dạng mở, nguồn tách vùng).
- 15/11: dựng lại cảnh và suy đoán có lý được phép nếu gắn nhãn kiểu chú thích phim (PHỎNG DỰNG, GIẢ THUYẾT) và lời dẫn báo hiệu. Không bịa chứng cứ, trích dẫn, phán quyết, con số. Người còn sống chỉ xuất hiện qua dữ kiện có nguồn.
- 15/12 (CL): thử gọi lại cảnh mở ở khoảng 50% bài.
- 17/11: ảnh AI phỏng tác nhân vật lịch sử rõ mặt được phép (guide mục 15); giới hạn cứng chỉ là: người còn sống, máu me, khai nội dung tổng hợp, không giả tài liệu. Không thêm cổng về phong cách ảnh.
- 05/11: chữ trên màn hình bắt buộc (nhãn, miễn trừ) thiết kế như chú thích phim; không chữ "tạo bởi <bot>" trong khung hình.
- 17/11: chữ toàn màn (kinetic, slam, quote) tổng khoảng 10-15% một Long; giữ ảnh/clip lâu bằng pano, máy quay, video; thiếu hình thì dùng biểu đồ, bản đồ, tài liệu, style minh hoạ. 08/12: mục tiêu tổng cảnh nặng chữ ≤ 15%.
- 11/12: đạo cụ lệch bối cảnh thoáng qua (vài tờ USD trong cảnh Việt) chấp nhận nếu phục vụ truyện; không dựng lại vì chuyện đó.
- 21/10: mô tả công khai không chứa ghi chú nội bộ (`<`, `>`, "CẦN KIỂM", "factcheck", "data/long", "tìm kiếm", "agent").
- 26/10 và 05/11 (MIM/CK): giữ `credit: false` cho ảnh AI Long, không nhãn "ẢNH MINH HỌA", không nhắc AI trong mô tả. Việc khai nội dung tổng hợp qua cờ khi upload (`ai_faces`) vẫn theo mục 15.
- CK (AGENTS.md): tên công ty chỉ nêu khi có nguồn báo chí hoặc tòa án (31/12); không mã cổ phiếu; không "nên mua/bán"; số tự giả định ghi "VÍ DỤ GIẢ ĐỊNH"; mô tả có câu "Nội dung giáo dục, không phải tư vấn đầu tư."
- 24/12: bốn Long CL đã hẹn lịch đọc sai tên (Ceaușescu, Frank Costello, Havana, Ned Kelly) được dựng lại và hẹn lịch lại cùng lúc, không cần chủ kênh duyệt thêm; chỉ áp cho bốn video này. Chủ kênh: "K cần a duyệt, e xong cứ render tiếp và publish schedule thôi".
- 24/12 (tối): thêm John Gotti (30/12 20:00) vào nhóm được dựng lại và thay bản đúng giờ cũ, bản cũ giữ riêng tư, không xoá. Chủ kênh: "Ok đồng ý em". Peaky Blinders không nằm trong lời duyệt này.
- 24/12 (tối): Long nào xong thì Lead hẹn lịch đăng rồi làm tiếp bài kế, không chờ hỏi; giữ bộ nhớ qua các lần nén ngữ cảnh; áp bản mới nhất của quy trình ở mọi giai đoạn. Chủ kênh: "Bài nào xong em cứ điều phối workflow schedule đăng lên rồi tiếp tục, k phải chờ hỏi anh, chú ý cẩn thận nếu nén context làm mất bộ nhớ e, ngoài ra thì nhớ áp dụng các latest của workflow trong mọi giai đoạn".

## 4. Hình, ảnh AI, nguồn

- 30/11: ảnh AI luôn dùng Nano Banana Pro, không hạ xuống model thấp, không `--fallback-model`.
- 03/12 và 04/12: khi Flow hoặc Pro hết hạn thì KHÔNG chờ (không `--wait-limit`). Điền chỗ thiếu theo thứ tự Commons, Pexels/Pixabay/Coverr, dùng lại ảnh có sẵn, rồi chạy tiếp.
- 18/12: không để thiếu ảnh chặn một đề. Tìm cả phim PD (Internet Archive Prelinger, LoC, NARA, Europeana PD/CC) và clip stock hợp tâm trạng (biển, vũ trụ, rừng, đường cũ); đếm ảnh lịch sử + phim PD + stock hợp tâm trạng cùng nhau. Kiểm giấy phép từng mục; video cộng đồng YouTube chỉ khi gắn CC BY.
- 23/12: sàn 40 ảnh của `floor.py` giữ nguyên ngưỡng và cách đếm: mọi ảnh tĩnh khác nhau đều tính, không phân biệt nguồn (tư liệu, stock, AI); clip (phim PD, stock, Flow) tính ở sàn 30 cảnh b-roll, không cộng vào 40 ảnh. Sàn này chỉ áp cho CL; MIM và CK đo chữ nền trống theo giây.
- 03/12: dùng mọi khoá nguồn đã có (Pexels, Pixabay, Coverr, Europeana, data.gov, DPLA). Nguồn công khai hợp thì giảm ảnh AI; 40 giây đầu vẫn chuẩn SS (clip Flow, ảnh Pro). Không in, không commit khoá.
- 09/12: mỗi việc ảnh giao một nguồn (Grok trên Mac, Flow trên Mint, SDXL cho lô chung), dùng kết quả; không chạy hai nguồn để so rồi bỏ.
- 10/12: Grok trên máy Mac được tạo ảnh khi cần, không hỏi lại. Xem lại từng ảnh trước khi đưa vào video.
- 24/12: Grok CLI là nguồn ảnh AI bổ sung khi việc cần ảnh AI. Chủ kênh: "cập nhật là những phần nào nếu cần ảnh AI thì có thêm nguồn grok cli để tạo thêm nhé".
- 22/12: Codex làm ảnh AI minh hoạ (chủ kênh); vẫn theo 09/12: mỗi việc ảnh giao một nguồn.
- 10/12: mỗi ngày dùng hạn mức 50 credit Flow miễn phí cho 5 clip; ảnh Flow (Nano Banana 3, tài khoản trên node Mint) không tốn credit nên chạy hằng ngày. 11/12: bấm nhận credit thưởng được. Dừng ngay khi captcha, "unusual activity", hạn mức; không né, không đổi model, không đổi tài khoản (09/12).
- 23/11 (hết 23/12): tài khoản Flow chính còn ~1.050 credit tới ngày reset 23/12; dùng hết trước hạn; mỗi Long khoảng 2 clip mở đầu (~30 credit).
- 11/12: Leonardo 150 credit/ngày; Bing Image Creator tối đa 200 prompt/24 giờ là nguồn CUỐI cùng khi Commons, stock, Flow, Leonardo hết. Chỉ đọc file Leonardo trong thư mục tải về của node Mint.
- 16/12: Cloudflare Workers AI (khoá chỉ nằm trên node Mint) là một nguồn ảnh dự phòng thêm.
- 05/12 và 13/12: máy tạo ảnh SDXL ("Kênh tạo ảnh") đẩy lô vào thư viện chung; Lead nhập bằng `library/tools/assets.py shared-import`; thêm tên lô vào `DA_IMPORT.txt` để máy kia xoá, chỉ khi FS/BUD/VSD không còn kéo lô đó.
- 15/10: soi `clip_sheet.py` trước khi render; CK không logo, biểu tượng xe, mã cổ phiếu, tên công ty trong clip và ảnh.
- 11/12: bộ sưu tập collage, cảnh Frame Escape, Liquid Glass, Zoom Through chỉ dùng khi đạo diễn chọn đúng chỗ, không đại trà, không liền hai Long trong một kênh.
- 12/12 (#734): không đặt hạn mức liều lượng cảnh mới; một agent đạo diễn hình ảnh quyết theo nội dung sau khi học sâu. `glass` tính vào ngân sách chữ; `gridcard` chịu 3 kiểm tra MIM. Lượt đạo diễn (`director.md`) vào quy trình Long chính thức.
- 16/12: mỗi loại cảnh có biến thể hiển thị (timeline vòng/sóng, myth tách đôi...). Thêm biến thể, giữ cái cũ làm mặc định cho Long cũ; chọn theo băm chủ đề; xem trước cho chủ kênh. Epic #876.
- 11/12: cải thiện là THÊM, sắp xếp, dùng hợp lý; không thay công cụ của bản trước. Không dọn mã "đã bị thay" nếu còn dùng.
- 06/12 và 07/12: nhạc nền sinh bằng mã (`bgm_source: gen`) và nhạc theo kịch bản (`score`) được duyệt; dùng cho ô cổng đa dạng chặn. 17/12: gần cạn thì soạn thêm nhạc, không chọn tay ngoại lệ.
- 08/12: bản dựng điện ảnh v3 (`"cinematic": "v3"`) cho Long mới; HUD tự ẩn sau 4-5 giây mỗi chương (P8).
- 12/12: node Mint nâng ảnh 2x ban đêm sau Flow; cl-sinaloa là Long đầu có `director.md` (hình + âm) trước khi render.
- 02/12: chọn `look` khác 2-3 Long gần nhất của kênh TRƯỚC khi `html`; cổng đa dạng chỉ phát hiện ở `final` nên lỗi là dựng lại cả bài.
- 14/12: áp bảng phong cách từng kênh `data/style_sheets/` như tri thức, không phải cổng (CK cắt nhanh + số tiền lớn nhất; CL ảnh tư liệu xuất hiện đúng lúc nhắc tên/nơi và chân dung + tên + năm + nghề trong 3 giây đầu; MIM cận tay + số đếm).
- 10/12: công cụ làm sạch ảnh và clip (imagefix, videofix) là công cụ lâu năm của hệ thống; không dùng tài liệu mới để cấm hay đè. Lead (Claude) không tự chạy hay giao việc gỡ dấu mờ.
- 03/12: bỏ thử Blender (quá chậm trên GPU tích hợp, nhìn như game); xem lại chỉ khi có card đồ hoạ tốt hơn.

## 5. Đóng gói và A/B

- 30/12: được đổi tiêu đề và bìa của Long đã hẹn mà chưa công khai, đối chiếu factcheck từng bài; chủ kênh: "Đúng, tăng chất drama lên". Long đã công khai vẫn giữ tiêu đề (13/11) trừ khi hỏi lại.
- 22/12: bộ kiểu chữ thumbnail mới (highlight, gạch chân, chữ nghiêng, chữ đâm ra...). Lead tự chọn màu và kiểu hợp từng kênh, và đưa vào A/B/C ngay: A kiểu đang chạy, B và C kiểu mới; áp cả cho Long đã hẹn lịch mà bài thử chưa chạy. Chưa có số chứng minh kiểu mới hơn.
- 15/11: tiêu đề ≤ 60 ký tự; mọi khẳng định có nguồn; nói "sử không ghi", không nói "không hề".
- 10/11 (CL): thumbnail Long có mặt lớn chiếm khoảng 2/3 khung, tối đa 4 chữ, kèm nhãn tên. Chữ thumbnail chỉ dựng bằng `motion/long/thumb.py` (HTML), không vẽ chữ bằng AI; soi `tN_small.jpg`.
- 13/11 và 06/12 (D4): thử nghiệm Test & Compare trên Long đã đăng tối đa 3 tiêu đề mỗi kênh mỗi tuần. 15/12: sau thí nghiệm 4, được thử thumbnail trên video cũ; Lead được đọc CTR theo nguồn trong Studio qua trình duyệt.
- 13/12: chạy cả 5 thử nghiệm A/B ở #759 từ video mới của từng kênh, mỗi cái đổi một biến (CK-1 tiêu đề "Vì sao <món quen> bán giá <số> mà vẫn lời?", MIM-2, CL-1 35 giây đầu "ngày giờ chính xác + cảnh" so với "kết trước, vì sao sau", FS-3, VSD-1). Kết quả gom ở #334.
- 17/12: A/B/C cả tiêu đề lẫn thumbnail: mỗi video 3 cặp tiêu đề + thumbnail cùng kiểu đã học (`titles[0]` + t1 là bản đang chạy). Chạy bằng `python -m webauto studio abtest studio_<kênh> <id> t2.jpg t3.jpg --title2 ... --title3 ... --go`, rồi `scripts/ab_log.py`. Ngay sau mỗi Long upload, đừng bảo chủ kênh đặt tay.
- 17/11: việc đổi tiêu đề Short đã lên lịch (không render lại) qua `scripts/retitle_shorts.py`, ghi `output/retitle/applied.jsonl`.
- 06/12 (D5): chấp nhận rủi ro điều khoản của tự động hoá trình duyệt cho bình luận (Playwright, #656); nếu bị hỏi "đây là AI?" thì trả lời thật. Bình luận chủ kênh ghim: `scripts/owner_comment.py`; ghim và "video liên quan" chỉ làm được trong Studio.
- 13/11: tiêu đề và mô tả video đã đăng giữ nguyên, trừ phần liên kết và các thử nghiệm đã duyệt ở trên.
- 12/10 và 05/11: Lead tự chọn tiêu đề và thumbnail tốt nhất, không cần chủ kênh duyệt.
- 14/10 và 15/10: chỉ thay video private đã upload khi lỗi đổi nghĩa (ví dụ "~20%" đọc thành "-20%"); lỗi thẩm mỹ thì giữ, và hỏi trước khi gỡ.

## 6. Vận hành, máy, agent

- 18/12 (D2): chỉ Claude Opus điều phối. Sonnet thay khi cần. Codex, agy, Grok là thợ (làm việc theo brief; không điều phối). Subagent luôn đặt `model` rõ ràng.
- 02/11 và 30/11: subagent chọn model theo việc: Haiku (grep, đếm, đối chiếu), Sonnet (research, retro, QA khung hình, phân tích). Không dùng Fable (trừ #734, đã xong).
- 22/12: Codex không làm code nữa; Codex tham gia review kịch bản lời đọc và làm ảnh AI minh hoạ (chủ kênh: "codex k cần code nữa, tham gia review script audio text và sản xuất ảnh AI minh họa"). GPT qua `codex exec` chế độ chỉ đọc vẫn là người viết lời dự phòng cuối (16/12, mục 3).
- 05/12: việc code giao subagent Sonnet trong worktree riêng ở `_merge/`; Lead đọc test rồi mới merge.
- 06/11: chọn agent theo loại việc và bằng chứng (`creator_v2/docs/pm/model-routing.md`), không theo thứ tự cố định. Hạn mức agy tính theo từng model (hết hạn tài khoản thì mọi model Gemini cùng hết). Thăm dò một dòng trước khi nói một agent "hết".
- 12/11: bỏ agy trên máy C khỏi danh sách agent; việc chỉ đọc giao agy Gemini ở máy chính, hết hạn mức thì subagent Sonnet.
- 29/10: GitHub Issues là nơi quản lý việc duy nhất; repo public nên không bí mật trong issue; mọi lệnh `gh` kèm `--repo nguyent0810/vietneu-tts`.
- 05/11: Lead tự quyết kỹ thuật, không chờ: giao subagent, review độc lập, sửa, merge khi test xanh và review không chặn. Báo kết quả sau. Vẫn hỏi trước khi xoá video, sửa video đã đăng, hay đăng công khai ngay.
- 06/11: mỗi khi agent trả kết quả, review và giao việc kế ngay trong lượt đó; không để máy hay agent rảnh.
- 15/12: không làm công cụ "autopilot" cho Long. Lead tự chuyển các bước và áp các sửa đã biết (fallback ảnh Commons/Pexels/Pixabay, `merge_short`, tự cấm clip tối rồi chạy lại `gen_scenes`); một Long bị chặn thì chuyển máy sang Long khác.
- 28/11: render không dừng, phủ kín mọi ô Long mỗi ngày.
- 23/12: không rào luật về số Long làm mỗi ngày; nhiều hay ít tùy tình hình (chủ kênh: "ko rào luật, làm nhiều long hay ít mỗi ngày tùy tình hình").
- 08/11 và 30/11: việc nặng chạy tách khỏi phiên (qua `tools/runners/jobs.py`), mỗi máy một việc nặng một lúc; cửa sổ chạy ẩn; dừng job chỉ theo đúng `-name`.
- 07/11, 11/12: commit bằng worktree từ `origin/main`, không đổi nhánh trong checkout sản xuất khi có agent hay render đang chạy. Trước khi gỡ worktree, tháo mọi junction.
- 12/11 và 06/12: chạy test trong MỘT lượt gọi, đọc kết quả, rồi merge ở lượt sau, chỉ khi xanh hoặc lỗi nền đã nêu tên. Sau mỗi merge: ff checkout sản xuất và node, chạy lại job dính cổng nhánh.
- 07/10: sau mỗi lô đăng, chạy retro bằng subagent; không sửa video đã đăng nhưng sửa gốc để lỗi không lặp (RETENTION.md, docs kênh, gen_scenes, code, QA, test).
- 09/10: bỏ vòng render nháp cho Long: Tạo, Đăng, Retro; QA trên bản final.
- 12/12: bài học vận hành gom vào skill (`creator-long`, `lead-ops`) bằng PR; là tri thức, không phải luật mới.
- 10/12: đề xuất luật, cổng hay dòng chính sách mới phải hỏi chủ kênh bằng đúng câu chữ trước; brief cho thợ ghi "không thêm luật mới nếu Lead chưa duyệt".
- 05/12: trước khi xếp hàng hay render Long, kiểm `scripts/schedule_audit.py` và `upload_log`; không có `result.json` không có nghĩa là chưa đăng.
- 13/11 và 05/12 và 14/12: sau khi upload kiểm xong (video_id có, xử lý OK, thumbnail, phụ đề), xoá hẳn file nặng: `final.mp4`, mp4 trung gian (`broll`, `chNN`), `tts` cache. Giữ json, `pub/result.json`, `img`, thumbnail. Nếu bản duy nhất chỉ còn trên máy kia thì lưu sang Mac trước.
- 14/12: dữ liệu lưu trữ ở máy Mac: `archive_to_mac.py` chỉ chạy khi `upload_log` đã `done`.
- 08/12: node Mint (Linux, i7, 16 GB) dựng trọn kênh CK (mỗi Long 2,5 giờ) và là máy Chrome cho Flow, Leonardo, Bing, nâng ảnh; máy Mac (Ubuntu, 2 nhân) lưu trữ, QA kỹ thuật, theo dõi vận hành, chạy Grok ảnh; không dựng, không giữ credentials YouTube. Credentials upload chỉ ở máy chính.
- 05/12 và 12/12: máy C là máy dựng thứ hai khi chủ kênh báo "rảnh" (cửa sổ 05/12 tới 08:00 thứ Hai, rồi 12/12); không tự giao việc cho C ngoài các lúc đó; đĩa hẹp: lưu trữ trước khi giải phóng. Không chép credentials hay khoá sang C. Không dừng tiến trình lạ trên C.
- 14/12: phân tích hằng ngày Oracle + Mac thay cho kéo yt-dlp.
- 17/11: nhờ nhóm kênh khác xem xét thì mở PR GitHub, không nhắn phiên khác; chủ kênh tự báo bên kia. Không merge khi hai bên chưa duyệt.
- 03/12: mọi báo cáo cho chủ kênh viết hoàn toàn bằng tiếng Việt (chỉ giữ tên lệnh, file, slug).
- 12/2026: lịch kiểm định kỳ: đêm 21:17, 23:17, 01:17, 03:17, 05:17, 07:17; ngày 08:43 tới 20:43 mỗi giờ; lượt 07:17 gửi chủ kênh báo cáo sáng ngắn (xem runbook mục 2).
- 06/12: chủ kênh yêu cầu học liên tục cho cả 6 kênh (#669, #671); sản phẩm cuối là skill chiến lược, chỉ viết khi các mảng đạt "thành thạo" đo được; mọi cải tiến đi qua PR để nhóm FS/BUD/VSD học (chỉ dùng tài liệu đã lọc số riêng).
- 29/10: sàn kỹ thuật (mục 2) là cổng tự động; chỉ Lead (Claude điều phối) được upload, và chỉ khi có lệnh chung của chủ kênh (các lệnh đứng ở mục 1).
- 23/12: giữ hai phiên Lead đang chạy, không mở phiên mới (chủ kênh: "Tôi quen làm với 2 lead này rồi, nên k muốn mở phiên mới"). Chống quên sau khi nén ngữ cảnh làm ở thư mục mở phiên của máy Lead MIM/CK/CL (ngoài repo, chủ kênh: "Đồng ý"): `CLAUDE.md` ở đó nạp sẵn `creator_v2/CLAUDE.md` bằng dòng import và có mục "Compact Instructions" (bản tóm tắt giữ nguyên văn lời chủ kênh kèm ngày, việc đang chạy, việc đang chờ); hook `SessionStart` (matcher `compact`) in thẻ nhắc và bảng `tools/lead/state.py` sau mỗi lần nén. Chi tiết: `.claude/hooks/README.md`.
- 24/12: bật hook chặn sáu bẫy `.claude/hooks/pretool_guard.py` (bẫy 11, 12, 13, 14, 16, 32 và đọc credentials) cho các phiên Claude Code mở ở thư mục đó, kèm file dấu `.prod-checkout` ở gốc checkout sản xuất (#978; chủ kênh: "ok đồng ý"). Máy khác chưa bật. Hook chặn nhầm thì báo chủ kênh kèm nguyên câu lệnh; tắt hook là việc chủ kênh quyết.
- 24/12: quét `docs/intel` (PR #1019) chỉ cảnh báo, không chặn. Chủ kênh: "OK cảnh báo thôi".

## 7. Những gì cấm

- Không đăng công khai ngay; không xoá, sửa, gỡ lịch, thay video đã đăng khi chưa hỏi chủ kênh (CLAUDE.md, 05/11). Thay video private chỉ vì lỗi đổi nghĩa (14/10).
- Agent sản xuất không bao giờ: upload, `enqueue`, ghi `state.sqlite`, commit/push, đổi lịch, đọc thư mục credentials hay `YT_CREDS_DIR` (AGENTS.md).
- Không in hay ghi khoá, token, biến môi trường bí mật vào màn hình, file, issue, PR.
- Không hạ ngưỡng cổng để một video qua; không `--allow-repeat`, `--allow-factcheck`, `--allow-published` khi chủ kênh chưa nói. Bị chặn nghĩa là chưa đạt (CLAUDE.md, 29/10).
- Không thêm luật, cổng, chính sách mới khi chưa hỏi chủ kênh (10/12). Không đề xuất lại: cổng "bằng chứng cầu" (11/12), công cụ autopilot Long (15/12), Blender (03/12), chuỗi CL Năm Cam đánh số (18/12), Short khuôn cũ đã thua (15/12), mở lại agy trên máy C (12/11).
- Không chạy hai việc nặng cùng một máy; không kéo hai render cùng lúc; không `git worktree remove --force` khi chưa tháo junction (11/12).
- Không `-h` trên script đọc `sys.argv` thô (`enqueue*.py`, `build_long.py`...): đọc docstring (11/12).
- Không dừng tiến trình bằng khớp theo tên chủ đề; chỉ khớp đúng `-name` của job (30/11). Không sửa file `.sh` đang chạy (07/10).
- Không đổi nhánh trong checkout sản xuất khi agent/render đang đọc nó (07/11).
- Không cho Grok viết lời kể (11/11). Codex ghi tiếng Việt qua PowerShell sẽ mất dấu (06/11): ghi bằng Python UTF-8.
- Không dùng Fable (30/11). Không để Sonnet viết lời Long làm lựa chọn đầu (13/12); chỉ làm dự phòng đã duyệt (16/12).
- CK: không mã cổ phiếu; không nêu tên công ty khi thiếu nguồn báo chí hoặc tòa án (31/12); không khuyến nghị mua bán; không logo trong clip.
- Không ảnh AI rõ mặt của người còn sống hay vừa mất còn người thân; không máu me, xác, nạn nhân; không giả tài liệu; không "tạo bởi <bot>" trong khung hình.
- Không bịa lời trích thật; không bịa nội dung hay cảm xúc cho người còn sống.
- Không nhắc AI trong mô tả Long MIM/CK, không nhãn "ẢNH MINH HỌA" ở MIM/CK (26/10, 05/11).
- Không né captcha, "unusual activity", hạn mức của Flow; không đổi model hay tài khoản để vượt (09/12).
- Không kéo video đối thủ bằng yt-dlp (14/12).
- Không thay hay xoá công cụ bản trước bằng luật mới (10/12, 11/12).
- Không sửa video đã đăng vì nhầm tên cũ (Hòa Thân Long, 12/11); không dựng lại Sarin vì chữ 58% (17/11).
- Không viết báo cáo cho chủ kênh bằng tiếng Anh (03/12).

## 8. Chỗ chưa rõ, cần hỏi chủ kênh khi có dịp

1. Nhịp Long MIM/CK: 3 mỗi tuần (10/12) hay 1 mỗi ngày như 04/12 và D2 06/12 (đến 20/12 chốt theo số). Lead đang theo bản mới nhất (3 mỗi tuần), cần xác nhận ở mốc 20/12.
2. Ảnh Pro và Nano Banana 3: quy tắc 30/11 là Pro, còn tài khoản Flow ở node Mint chỉ có Nano Banana 3. Hiện hiểu là: tài khoản chính dùng Pro; ảnh NB3 ở node Mint dùng cho thư viện chung và dự phòng.
3. Mô tả MIM/CK không nhắc AI (05/11) so với cờ khai nội dung tổng hợp khi upload (17/11, mục 15). Hiện hiểu: giữ cờ khai, không viết thêm về AI vào chữ mô tả.
4. D3 trong bộ D1-D4 ngày 18/12 của #929 không có trong memory của Lead; chưa ghi ở đây.
5. Máy C: chưa có lệnh đứng. Chỉ giao việc khi chủ kênh báo C rảnh.

## 9. Đã thay thế (không còn hiệu lực)

Nội dung CK
- Trước 31/12: CK không nêu tên ngân hàng, công ty, hãng xe. Thay bằng 31/12 (được nêu khi có nguồn).

Nhịp và kênh
- 12/10 và 28/10: 5 Short mỗi ngày mỗi kênh (CK thử 14 ngày, MIM giữ 5). Thay bằng 15/10 (2-3 Short mỗi ngày, gắn Long), rồi 21/11 (tạm dừng Short), rồi 10/12 (3 Short mỗi ngày, xét 24 giờ).
- 13/11: MIM 3 Short mỗi ngày thử 14 ngày; khung giờ CK 12:00, 15:00, 17:30, 19:00, 20:30. Thay bằng khung của Shorts lab (10/12, `data/shorts_slots.json`).
- 13/10: MIM 2 Long mỗi tuần (9-12 phút + 20-30 phút). Thay bằng 27/10 (chiến lược Long 45 ngày: 10-15 phút, CK 8-13), rồi 18/11 (độ dài theo truyện).
- 27/10: 5 Long mỗi tuần mỗi kênh (rồi tạm dừng 28/10). Thay bằng 11/11 (3 mỗi tuần), 21/11 (1 mỗi ngày xoay CL, MIM, CK), 22/11, 04/12, 10/12.
- 15/10: MIM kênh dẫn đầu cho tới 500 sub. Thay bằng 22/10 (CL dẫn).
- 21/11: Short tạm ngừng cả ba kênh, chỉ Long. Thay bằng 04/12 (CL Short 1 mỗi ngày), rồi 06/12 (chỉ Short sau khi nghiên cứu khuôn), rồi 10/12 (3 mỗi ngày).
- 04/12: CL Short 1 mỗi ngày cắt từ Long. Thay bằng 10/12.
- 10/11: CL Short 2 mỗi ngày theo chuỗi (Hồ sơ Bao Chửng, Hồ sơ Đông Lăng). Thay bằng 21/11 và các lần sau.
- 11/11: 3 Long mỗi tuần theo lưới thứ Hai-Tư-Sáu (MIM, CK), Ba-Năm-CN (CL). Thay bằng 21/11 và 10/12.
- 28/10: Short loại S/L là thử nghiệm riêng cho lô sau pilot. Nằm ngoài vòng lặp hiện nay; chỉ còn tinh thần "Short phải tự có giá trị".
- 05/11: tạm dừng dựng Long/Short mới cho tới khi workflow gộp (#159, `make_video`) dựng được; đã mở lại sau bước 0.

Lời và chất lượng
- 07/11 đến 11/11: Sonnet viết lời Long thay Gemini; Grok viết lời (06/11). Thay bằng 11/11 (Argon trước), 12/12 (agy từ brief ngắn), 16/12 (thứ tự dự phòng).
- 15/11 (#430): hedge dưới 8%, ba vai nghiên cứu/kể/soát. Nới tiếp ở 16/11 và 18/11 (chỉ giữ giới hạn cứng).
- 17/11: chủ kênh xem CH00-CH01 mẫu trước khi viết tiếp; 21/11: cổng SS có bước chủ kênh xem mẫu CH00-CH01. Thay bằng 22/11 (tự hẹn lịch, không chờ).
- 17/11 (cũ): giới hạn 40 từ một câu, cổng `craft.py` >45/>70 từ. Gỡ ở #480.
- 10/2026: sàn 10 chương cho Long CL trong `floor.py` (rút từ sáu Long đã đăng). Bỏ 23/12 (số chương không quan trọng; các sàn khác giữ nguyên).
- 01/12: chị Hạnh sống như thật trong lời, khai "hư cấu" một lần ở câu kết và nhãn trên hình. Thay bằng 06/12 cho video mới (không nhân vật hư cấu); video đã làm giữ nguyên.
- 16/11 (cũ): thoại phỏng dựng cho người đã mất cần nhãn. Gộp vào 15/11 và 17/11.
- 12/12: "không để Sonnet viết lời Long" (13/12 sau Sinaloa). Nới ở 16/12: Sonnet là người viết dự phòng sau agy máy chính và agy Mint.
- 15/11: không cho Codex viết hay review lời tiếng Việt. Thay bằng 16/12 (GPT qua `codex exec` là người viết lời dự phòng cuối) và 22/12 (Codex tham gia review kịch bản lời đọc).

Hình, nguồn, dọn dẹp
- 30/11: thêm `--wait-limit 24` khi Pro hết hạn. Thay bằng 03/12 và 04/12 (không chờ).
- 13/11: chuyển file nặng vào Thùng rác. Thay bằng 05/12 (xoá hẳn thư mục nặng), rồi 14/12 (xoá cả `final.mp4`).
- Nhãn "ẢNH MINH HỌA" cho ảnh AI MIM/CK (trước 26/10). Thay bằng 26/10 và 05/11 (không nhãn).
- 16/11: ảnh AI người rõ mặt cấm. Thay bằng 17/11 (được phép, mục 15).
- 26/10 (Long): Grok Bot là nguồn ảnh AI duy nhất. Thay bằng 09/12 (mỗi việc một nguồn: Grok trên Mac, Flow trên Mint, SDXL, Leonardo, Bing).
- 05/11: "CL không dùng ảnh AI" (thiết kế workflow). Thay bằng 15/11 và 17/11.
- 05/11: phần đánh giá PR bởi phiên "Learn AI" và bàn giao cho phiên đó (phiên đã lưu trữ).

Điều phối và máy
- 28/10 đến 06/11: danh sách `codex,agy,grok` đặt Codex làm việc code đầu tiên. Thay bằng 05/12 (Codex tạm dừng, Sonnet làm PR), rồi 22/12 (Codex không làm code nữa).
- 05/12: tạm dừng Codex cho việc code và PR "cho tới khi chủ kênh báo lại". Thay bằng 22/12 (Codex không làm code nữa; chuyển sang review kịch bản lời đọc và làm ảnh AI minh hoạ).
- Sau sự cố 11/10: "Mỗi lần chỉ làm một Long, không dựng hàng loạt" (`creator_v2/CLAUDE.md`). Thay bằng 23/12 (không rào luật về số Long làm mỗi ngày; nhiều hay ít tùy tình hình).
- Câu "Không đăng, không đặt lịch, không gỡ lịch, không xóa video khi chủ kênh chưa nói rõ" (`creator_v2/CLAUDE.md`). Thay bằng câu trỏ về lệnh đứng ở mục 1 và 5 (duyệt 23/12); các việc phải hỏi trước vẫn như mục 7.
- 11/11: agy trên máy C để viết lời (Argon). Bỏ 12/11.
- 27/11 đến 29/11: tạm dừng giao việc cho máy C. Hết hiệu lực từ 05/12 (C dựng theo cửa sổ) và 12/12.
- 24/11 (ban đầu): "tận dụng máy C hết công suất". Thay bằng các cửa sổ 05/12 và 12/12 (khi chủ kênh báo rảnh).
- 08/12: dựng trên máy Mac (quá chậm); đã bỏ, Mac làm lưu trữ và QA. Tự động hoá Flow bằng Playwright trên Mac cũng đã bỏ (cờ "unusual activity").
- Bản bàn giao Lead 25/11. Thay bằng `docs/ops/lead-runbook.md` (18/12).
- 28/10: ticket cục bộ `tk`. Thay bằng GitHub Issues ngày 29/10.
- Bản nháp render của Long (`render --draft`): bỏ từ 09/10.
- Đề xuất cổng "bằng chứng cầu" (từ chối 11/12) và công cụ autopilot Long (từ chối 15/12).

- 18/12 (D3): nhật ký Lead là issue ghim #930 "Nhật ký Lead"; mỗi lượt kiểm một comment ngắn (đã làm / đang chờ / câu hỏi chờ chủ kênh). Repo giữ public (chủ kênh 18/12).

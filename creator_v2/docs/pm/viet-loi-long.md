# Viết lời Long: đứng trên cương vị người sáng tạo (MIM, CK, CL)

Chủ kênh đã nói nhiều lần rằng người viết lời phải đứng ở vị trí một nhà sáng tạo, không phải người đi qua checklist. Lời Long MS-13 bị chê là "giọng máy, không truyền cảm" vì người viết nhận một lời giao nhồi luật, tên cổng và số liệu, rồi đọc tài liệu kỹ thuật trước khi viết, nên viết để qua kiểm tra. Từ 12/12/2026, lời giao cho người viết chỉ còn câu chuyện, chất liệu và một giọng mẫu. Mọi cổng vẫn chạy, nhưng chạy sau, trên bản đã viết xong. Bản cũ của các luật viết lời nằm ở [archive/luat-viet-loi-cu-2026-12.md](archive/luat-viet-loi-cu-2026-12.md), không còn áp dụng cho người viết.

## Ba lượt

Lượt một là gói dữ kiện: người nghiên cứu gom `factcheck.md` và hồ sơ truyện, mỗi dữ kiện có nhãn nguồn, làm xong trước khi ai viết chữ nào. Lượt hai là viết: agy Gemini viết văn xuôi liền mạch, hai đến ba bản, rồi chọn một bản; người viết chỉ kể lại từ gói, không tự lo chuyện dữ kiện đúng sai, vì việc đó đã xong ở lượt một. agy hết lượt thì Sonnet viết dự phòng bằng `tools/long/sonnet_v3.py` ở gốc repo. Script nhận prompt theo khuôn v3 Long vừa (`docs/prompts/long-v3/khuon_long_vua.md`), không nhận lời giao dạng CHỈ DẪN / CHI TIẾT ĐƯỢC DÙNG của mục dưới (kèm giọng mẫu, chạy ngoài repo, viết rồi tự đọc lại một lượt; cách làm và số đo ở [docs/prompts/long-v3/sonnet_du_phong.md](../../../docs/prompts/long-v3/sonnet_du_phong.md), chủ kênh duyệt 12/12/2026). Không giao Sonnet biên tập bản agy: thử 12/12 nó cắt 40% bài và mất câu khép. Lượt ba là biên tập nhẹ của Lead: chỉ sửa dữ kiện sai, câu làm TTS hụt hơi, tên đọc sai; không cắt chất kể.

## Thứ tự người viết khi hết hạn mức

Chủ kênh duyệt 16/12/2026, sau thử nghiệm Camorra và MIM chip ASML (bản Claude thắng ở ASML nhờ hình ảnh, nhịp và chất thơ hơn bản agy). Thứ tự: agy máy chính, rồi agy máy render thứ hai (tài khoản thứ hai, model Gemini Hydrogen), rồi Claude Sonnet qua subagent theo mẫu [docs/prompts/viet_loi/claude_viet_loi.md](../../../docs/prompts/viet_loi/claude_viet_loi.md) (dùng chung MIM, CK, CL, FS, BUD, VSD; luật kênh và gói đọc trước lấy từ `docs/prompts/long-v3/` bằng `.venv/bin/python scripts/claude_viet_loi_goi.py <KÊNH>` (chạy trong `creator_v2/`), cùng nguồn với `viet_loi_v3.py`; Opus chỉ điều phối và duyệt), rồi GPT qua codex. Lead vẫn đọc to duyệt, máy soát sau như cũ. Đây là đường dự phòng để agy hết usage không làm gián đoạn workflow, không thêm cổng.

## Mẫu lời giao cho người viết

Lời giao chia thành các khối, mỗi khối nói một việc.

Khối CHỈ DẪN cho biết kênh nào, câu chuyện nào, người nghe là ai, và điều muốn họ mang theo sau khi nghe. Khối này không bao giờ được đọc thành lời. Khối CHI TIẾT ĐƯỢC DÙNG liệt kê dữ kiện lấy từ gói, người viết kể lại bằng lời của mình, không chép nguyên. Câu bắt buộc phải có (một lời trích thật, một tên, một con số phải nguyên vẹn) ghi riêng, kèm chữ "được diễn đạt lại" khi cho phép đổi cách nói. Khối GIỌNG MẪU trỏ tới file của kênh trong [giong-mau/](giong-mau/) (`MIM.md`, `CK.md`, `CL.md`): đọc để học nhịp và cách gọi người nghe, không chép câu.

Cuối lời giao có vài dòng "kể cho tai", là cách viết chứ không phải cổng. Chi tiết cụ thể thay cho tính từ. Câu để người nghe tự hiểu hay hơn câu giải thích hộ. Sau một câu trừu tượng thì cho một câu cảnh. Gặp một con số thì nói nó nghĩa gì với người nghe. Thêm vài ý tuỳ chọn từ quy trình v5 (15/12/2026), vẫn là cách kể chứ không phải cổng. Sau cold open, có một câu nói thật cho người nghe biết họ sẽ hiểu ra điều gì (viết như người kể, không như tiêu đề; không ghi số giây vào lời giao). Với MIM và CK, chi tiết kéo mỗi chặng là một con số hoặc một màn hình người nghe nhìn thấy trên máy mình; với CL là một chi tiết giác quan hay giai thoại. Riêng CL, nếu truyện có cảnh mở mạnh, có thể quay lại đúng cảnh đó giữa bài với một dữ kiện mới, rồi gọi lại lần nữa để khép; không có cảnh đáng quay lại thì thôi. Riêng CK, lời giao ghi một câu: kể cơ chế kiếm tiền để người xem tự tính, không khuyên đầu tư. Ngoài những dòng này, lời giao không có số chữ, số phút, ngưỡng lint hay tên cổng QA.

Người viết làm ở một thư mục riêng chỉ chứa câu chuyện, chất liệu và giọng mẫu. Họ không đọc `CLAUDE.md` hay `AGENTS.md` trước khi viết.

## Năm bài học kể chuyện từ video đối thủ (18/12/2026)

Đây là kinh nghiệm nghề để người viết tham khảo, không phải luật và không có ngưỡng nào đi kèm.

1. **Kể người trước, kể tội sau.** Phim "Until Death: The Barrow Gang" dành một đoạn cho đời thường trước khi Bonnie phạm pháp: học giỏi, thắng thi đánh vần, làm thơ, bênh em gái; Clyde là "cậu nhóc tai to thích ca cao". Người xem thương nhân vật trước, nên đoạn sau mới đau.
2. **Nguồn để làm chỗ dựa, không để rào.** How Money Works dẫn nguồn chắc và gắn ngay vào con số: "Theo National Civic League, chỉ 15-27% người Mỹ đi bầu địa phương". Câu "có nguồn cho rằng..." làm câu chuyện yếu đi. Dữ kiện tranh cãi thật thì nói gọn một lần.
3. **Kéo về người xem.** How Money Works nói thẳng với khán giả rằng hầu hết họ không biết ai ngồi hội đồng thành phố mình. Kỳ Án Người Việt kết vụ án bằng hệ quả với cộng đồng người Việt. CK và MIM dùng được ngay; CL dùng ở đoạn kết.
4. **Câu "giá như".** Một câu ngắn cuối chương, giọng người kể. Ví dụ với Barrow Gang: nếu hai đứa trẻ ấy dồn tài vào việc lương thiện...
5. **Điều không nên học.** Tính từ sáo ("khổng lồ", "đanh thép", "nghiêm trọng vượt bậc") và kể lan man thủ tục pháp lý: đó là chỗ người xem bỏ đi.

Nguồn: phân tích đối thủ ngày 18/12/2026 (các video "Until Death: The Barrow Gang – Chapter 2", How Money Works "How Old People Took Over The World", Kỳ Án Người Việt "2 Giờ Tổng Hợp Kỳ Án Người Việt Có Thật (Tập 127)").

## Duyệt và soát

Lead đọc to bản viết như một người nghe, trước mọi việc khác; nghe có hay không là câu hỏi đầu tiên. Máy chỉ chặn lỗi cứng: sai số liệu so với `factcheck.md`, câu mà TTS không đọc nổi. Lint, `floor.py` và các cổng khác chạy sau trên bản đã viết, và kết quả của chúng không được đẩy ngược vào lời giao để người viết sửa theo checklist.

## Giới hạn cứng

Chỉ còn mấy điều sau. Không bịa lời, cảm xúc hay chuyện của người còn sống. Không bịa lời trích thật; thoại phỏng dựng cho người đã mất từ lâu thì được, có nhãn PHỎNG DỰNG trên hình (đánh `{pd}` cuối câu). Không tả máu me chi tiết. Nội dung có hình hay giọng tổng hợp thì khai khi đăng. Phần còn lại là phán đoán của người sáng tạo.

## Định dạng cho TTS

Người viết ra `prose.md`: văn xuôi, mỗi chương mở bằng dòng `## CH00 · Tên chương`. Chỗ phỏng dựng bọc trong `[PD]…[/PD]`. Lời trích thật đặt trên một dòng riêng bắt đầu bằng `»`, kèm nhãn [TRÍCH DỊCH] hoặc [DIỄN Ý]. Chỗ cần nghỉ lâu thì thêm `‖` ở cuối câu. Rồi chạy `python scripts/prose_to_script.py prose.md script.md`: script chỉ tách ở cuối câu, không đổi chữ. Viết và đọc thử CH00 và CH01 trước (`python scripts/tts_sample.py <topic> script.md CH00 CH01`), chủ kênh nghe duyệt rồi mới viết các chương còn lại (như trước). Độ dài do câu chuyện quyết định; chỉ `floor.py` còn giữ sàn tối thiểu, và việc đó thuộc khâu máy soát.

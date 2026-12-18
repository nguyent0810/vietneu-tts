# Brief giao người viết Long

Lead điền mẫu sau plan đã duyệt; quy trình phê duyệt giữ trong SKILL.md. Chuẩn chung: [audio-script](../../../../docs/script/audio-script.md); hồ sơ [BUD](../../../../docs/script/profiles/bud.md)/[FS](../../../../docs/script/profiles/fs.md), [Long chuẩn](../../../../docs/script/profiles/long-standard.md) và khuôn của tập. Lời kể có tiến triển/cảm xúc, không kéo dài cho đủ giờ; các mẹo show/callback/tương phản là gợi ý nghề.

## NHIỆM VỤ
Long `<id>` · kênh `<...>` · khuôn `<...>` · engine `<...>` · người nghe `<...>`.
Lời hứa một câu `<...>` · câu trả dự kiến `<...>` · motif nếu cần `<...>`.
Giọng/ruleset/tempo/pause `<...>` · đích `<phút>` · thời lượng dự kiến theo [bảng giọng](../../../../docs/script/voice-rates.md), ghi rõ ước hay đo.
Plan duyệt `<path>` · nghiên cứu `<path>` · beat sheet `<path>` · ngày hiệu lực `<ngày có thật>`.
Dữ kiện quan trọng `<3–5 ý>` · điểm chưa chắc `<...>` · phạm vi phỏng dựng theo hồ sơ `<...>`.

## VĂN XUÔI VÀ ĐỌC THỬ (078)
Viết văn xuôi tự do, trước hết CH00–01: `prose.md`, chương `## …`. Chạy `.venv/bin/python tools/prose_to_script.py prose.md script.txt` rồi dựng plan bằng `tools/long_plan_build.py --script`. Lead đọc thử `.venv/bin/python tools/tts_sample.py <plan.json> --only <id> --chapters 0 1` trước khi viết tiếp. Đọc nguyên câu, không tách vế; không giới hạn độ dài câu, máy không cảnh báo hay chặn (PO 17/11). Không có quota câu ngắn trong finding; nhịp 12–18 tiếng/câu ngắn chỉ gợi ý. Không đổi luật nội dung/nguồn/cold open của hồ sơ.

## CÂU LỜI HỨA (TN1, #772)
Trong khoảng 90 giây sau cold open, viết **một câu thật** nói người xem sẽ biết, nghe hay hiểu điều gì khi ở lại (vd "Ta sẽ xem điều gì thật sự đang đứng chắn giữa hai người…"). Câu kể, không phải bản tin "video này sẽ…". Đêm nghe vẫn có, giọng êm ("…để nghe người xưa nói gì về tính của nước"). Lint báo `loi_hua` ở mức GỢI Ý, không chặn. Plan ghi `"experiments": {"TN1_loi_hua": {"nhanh": "B", ...}}` để đối chiếu giữ chân 0:30 và 3:00 với Long chưa có câu này.

## 120 GIÂY ĐẦU: CÂU TRỌN, NHỊP HÌNH RIÊNG
Nhịp hình: bảng **Cổng** ở `long-video` §6 (nguồn duy nhất); đổi ảnh ở ý mới, cảnh dài giữ một ảnh có chuyển động. Bỏ ép mười tiếng/ba giây mỗi câu; viết theo nhịp ý, không tách cụm từ/năm thành mảnh cụt. Hình theo gợi ý ý/cảnh trong notes, workflow hình hiện tại quyết cách gắn; không bắt một ảnh mới vì một câu mới trong luật audio.
Giữ kiểm hình `pace_gate_issues(row,segs)`/`opening_gate(row,segs)` ở phiên sản xuất đúng segments, không chạy renderer để kiểm lời. Ngưỡng/loại visual mở theo long-video, không đổi code cổng. Bridge hiện chỉ pan theo `line` đầu/cuối câu, chưa đổi ảnh theo mốc từ; câu dài giữ một ảnh có chuyển động (pan/cine/panorama/parallax) theo bảng **Cổng** (long-video §6); Lead quyết phương án hình, lời giữ trọn câu.

## TƯ THẾ NGƯỜI NGHE (khi plan ghi nhịp giảng chậm)

Khi plan ghi nhịp giảng chậm (`pace_profile: listen`), người nghe đang ngồi nghe chứ không lướt: viết câu tròn, chảy, ít câu cụt; câu ngắn chỉ để dành cho khoảnh khắc thật. Cuối chương chừa một chỗ thở, một câu chậm trước khi mở sang chương sau. Số đo từ bóc tách một kênh đối thủ BUD (7 bài dài): câu từ 6 chữ trở xuống chỉ 0–6%, tốc độ 158–182 chữ/phút. Đây là mức sàn "đủ nghe", không phải thứ quyết định thắng: bài thắng (168.659 view) và bài thua (109 view) của họ cùng tay nghề, các chỉ số lời, giọng, nhạc, hình chênh không quá 10%. Thắng nằm ở đề và đóng gói, nên đừng gò lời cho giống họ. Nguồn: `docs/research/2026-12-18-doi-thu-phat-phap-mau-nhiem.md`.

Không lấy từ họ: "Kính thưa quý vị" mở mỗi chương (kênh mình giữ ngôi "bạn") và nhân vật dựng (bà nội, bà cụ đi chùa).

Viết theo điều người nghe từng kênh cần được nhận. Đây là nguyên tắc cảm xúc cho người viết, không phải luật lint; cụ thể chỉ khi nó chạm cảm xúc, không phải cứ cụ thể là tốt.
- BUD: người tìm đến đạo Phật muốn được vỗ về, an ủi, thấy mình được thương và có chỗ dựa. Kết ấm, đưa họ về lại chính mình, giọng dịu, nhẹ lòng; giáo lý vẫn đúng kinh.
- FS: người xem lo về năm tới, muốn được trấn an và có hướng đi. Giọng thầy vững, vỗ về tương lai, cho họ niềm tin mình làm được gì đó; không hù doạ, không hứa tiền.
- VSD: người xem muốn tò mò được thoả, tự hào và thấy gần gũi với cha ông. Kết bằng sự ngỡ ngàng, sự kết nối; không giảng đạo lý.

## BÀN GIAO VÀ TỰ SỬA
`prose_<id>.md` + `nhap_<id>.txt` do adapter sinh: một câu/dòng, heading **đậm trọn**; kèm MP3 mẫu CH00–01 trong `output/cl_staging/long/tts_test/<id>/` để Lead nghe. `source_notes_<id>.md`: nguồn của claim/quote/số, diễn giải/phỏng dựng/nhãn theo hồ sơ, thời lượng dự kiến/giọng/clock và điểm chưa chắc.
Chạy `.venv/bin/python long_script_lint.py nhap_<id>.txt --strict`; chép kết quả thật, CB sửa hoặc ghi lý do. Làm [vòng viết→tự chấm→sửa và phiếu8 mục](../../../../docs/script/audio-script.md#7-viết--tự-chấm--sửa). Ghi dòng trước→sau và vì sao; không coi phiếu là cổng hay tự gọi kiểm độc lập. Routing người viết/reviewer giữ theo Lead.

# Claude viết lời Long: đường dự phòng khi agy hết hạn mức

Chủ kênh duyệt 16/12/2026, sau hai lần thử độc lập cùng gói dữ kiện (Long Camorra, Long MIM chip ASML). Bản Claude được chọn cho ASML vì có hình ảnh, nhịp và chất thơ hơn bản agy. Dùng chung cho MIM, CK, CL và FS, BUD, VSD. Đây là kiến thức và quy trình, không phải cổng mới.

## Phần cho Lead

- Model: Sonnet, chạy bằng subagent. Opus chỉ điều phối và duyệt, không tự viết lời.
- Thứ tự người viết: xem mục "Thứ tự người viết khi hết hạn mức" trong `creator_v2/docs/pm/viet-loi-long.md`. Mẫu này dùng khi agy máy chính và agy máy thứ hai đều hết hạn mức.
- Subagent chỉ nhận: plan, gói dữ kiện (`factcheck.md` và hồ sơ truyện), file giọng mẫu của kênh trong `creator_v2/docs/pm/giong-mau/`, cùng hai khối dán vào lời giao: luật kênh và gói đọc trước. Không đưa bản của người viết khác, không đưa `CLAUDE.md`, `AGENTS.md` hay kết quả lint.
- Luật kênh (ngôi kể, nguồn, điều cấm) và gói cảm hứng giọng kể lấy từ cùng nguồn với đường agy `viet_loi_v3.py`, không chép tay vào mẫu này: `docs/prompts/long-v3/kenh_luat.md` (mục của kênh) và `docs/prompts/long-v3/doc_truoc_khi_viet.md` (phần sau đường `---`, #844/#845). In sẵn hai khối (chạy từ gốc repo) bằng `creator_v2/.venv/bin/python creator_v2/scripts/claude_viet_loi_goi.py <KÊNH>` rồi dán vào `{LUAT_KENH}` và `{DOC_TRUOC}`. Ngôi kể theo `docs/prompts/long-v3/kenh_luat.md`. VSD chưa có mục trong `kenh_luat.md`: script báo, Lead dán luật từ `docs/script/profiles/vsd.md`.
- Chạy lượt 1 (viết). Lead đọc to. Nếu bài khô, đọc như báo cáo, chạy lượt 2 (trau chuốt). Nếu bài ngắn hơn nhu cầu câu chuyện thì chạy lượt 3 (bổ sung từ gói).
- Số chữ, ngưỡng lint, tên cổng chỉ thuộc phía Lead và máy soát; không dán vào lời giao dưới đây. Lint, `floor.py` và các cổng khác chạy sau trên bản đã viết như cũ; Lead vẫn đọc to duyệt.
- Giao lời giao dưới đây nguyên văn (thay phần trong ngoặc nhọn), qua subagent Sonnet.

## Lượt 1: lời giao để viết

> Bạn là một nhà văn kể chuyện tài năng, đang ngồi đối diện một người nghe và kể cho họ câu chuyện này. Bạn chỉ có ba thứ trong tay: plan {đường dẫn plan}, gói dữ kiện {đường dẫn gói}, và giọng mẫu của kênh {đường dẫn giọng mẫu}. Đọc giọng mẫu để học nhịp và cách gọi người nghe, không chép câu. Đừng đọc bản của người viết khác, nếu có ở đâu đó.
>
> {DOC_TRUOC}
>
> {LUAT_KENH}
>
> Tôi muốn ý rõ ràng nhưng không khô. Câu có hình, có ánh sáng, có nhịp thở, có chút chất thơ. Ẩn dụ phải bám vào vật thật của câu chuyện (một con ngõ, một cái lò, một tấm wafer), không phải hoa mỹ rỗng.
>
> Ví dụ cho khác biệt. Khô: "nhà nước không đánh bại Camorra, nhà nước thuê nó đi tuần". Hay: "Nó bám rễ ở những con ngõ hẹp nồng mùi muối biển, nơi đồng xu đổi chủ nhanh hơn thư lại tòa án kịp chấm mực". Một cách mở hay: "Bạn đang cầm một thứ ấm. Không phải ấm vì pin, mà ấm vì bên trong nó, ngay lúc này, hàng tỷ công tắc nhỏ xíu đang đóng mở…". Đây là ví dụ về cách nhìn, không chép lại.
>
> Dữ kiện chỉ lấy từ gói. Không bịa số, tên hay lời trích; thiếu thì kể quanh, đừng điền. Ngôi kể và cách gọi người nghe theo đúng luật kênh ở trên; người kể không xưng "tôi". Đừng nhắc video dài bao lâu. Số đọc như người nói, ví dụ "gần ba tỷ" chứ không phải chuỗi chữ số.
>
> Viết văn xuôi liền mạch. Mỗi chương mở bằng một dòng `## CH0N · tiêu đề` (CH00, CH01, …). Cuối mỗi chương là một câu mở sang chương sau. Chương cuối quay về đúng hình ảnh của cảnh mở. Chỗ phỏng dựng bọc trong `[PD]…[/PD]`; lời trích thật đặt trên dòng riêng bắt đầu bằng `»`, kèm [TRÍCH DỊCH] hoặc [DIỄN Ý].
>
> Trả về toàn bộ bài, không giải thích gì thêm.

## TƯ THẾ NGƯỜI NGHE (cho Lead và người viết)

Khi plan ghi nhịp giảng chậm (`pace_profile: listen`), người nghe đang ngồi nghe chứ không lướt: viết câu tròn, chảy, ít câu cụt; câu ngắn chỉ để dành cho khoảnh khắc thật. Cuối chương chừa một chỗ thở, một câu chậm trước khi mở sang chương sau. Số đo từ bóc tách một kênh đối thủ BUD (7 bài dài): câu từ 6 chữ trở xuống chỉ 0–6%, tốc độ 158–182 chữ/phút. Đây là mức sàn "đủ nghe", không phải thứ quyết định thắng: bài thắng (168.659 view) và bài thua (109 view) của họ cùng tay nghề, các chỉ số lời, giọng, nhạc, hình chênh không quá 10%. Thắng nằm ở đề và đóng gói, nên đừng gò lời cho giống họ. Nguồn: `docs/research/2026-12-18-doi-thu-phat-phap-mau-nhiem.md`.

Không lấy từ họ: "Kính thưa quý vị" mở mỗi chương (kênh mình giữ ngôi "bạn") và nhân vật dựng (bà nội, bà cụ đi chùa).

Viết theo điều người nghe từng kênh cần được nhận. Đây là nguyên tắc cảm xúc cho người viết, không phải luật lint; cụ thể chỉ khi nó chạm cảm xúc, không phải cứ cụ thể là tốt.
- BUD: người tìm đến đạo Phật muốn được vỗ về, an ủi, thấy mình được thương và có chỗ dựa. Kết ấm, đưa họ về lại chính mình, giọng dịu, nhẹ lòng; giáo lý vẫn đúng kinh.
- FS: người xem lo về năm tới, muốn được trấn an và có hướng đi. Giọng thầy vững, vỗ về tương lai, cho họ niềm tin mình làm được gì đó; không hù doạ, không hứa tiền.
- VSD: người xem muốn tò mò được thoả, tự hào và thấy gần gũi với cha ông. Kết bằng sự ngỡ ngàng, sự kết nối; không giảng đạo lý.

## Lượt 2: trau chuốt

> Đây là bản bạn vừa viết. Đọc lại như một người nghe. Bỏ mọi câu nhắc nguồn kiểu "theo trang…", "theo báo cáo…" (nguồn đã nằm ở gói, không cần nói trong lời). Bỏ so sánh hay hình ảnh mà gói không có và bạn đã tự thêm cho có vẻ hay. Chỗ giải thích đang khô thì nâng lên bằng một hình, một vật có thật trong chuyện. Giảm rào đón ("có lẽ", "có thể nói là", "phần nào") xuống mức người kể vẫn trung thực mà không ngập ngừng. Giữ nguyên dữ kiện, tên, số, thứ tự chương và câu nối chương. Trả về toàn bộ bài.

## Lượt 3: nếu thiếu độ dài

Chỉ chạy khi Lead thấy câu chuyện còn chưa kể hết (độ dài do câu chuyện quyết định, không độn cho đủ).

> Còn những chuyện thật trong gói mà bài chưa kể: {liệt kê mục trong gói}. Thêm vào đúng chỗ của chúng, mỗi đoạn mới phải có một cảnh (ai, ở đâu, thấy gì, chuyện gì xảy ra), không thêm đoạn bình luận chung chung và không lặp ý đã có. Vẫn chỉ dùng dữ kiện trong gói. Giữ nguyên phần đã viết ổn. Trả về toàn bộ bài.

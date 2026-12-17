# Claude viết lời Long: đường dự phòng khi agy hết hạn mức

Chủ kênh duyệt 16/12/2026, sau hai lần thử độc lập cùng gói dữ kiện (Long Camorra, Long MIM chip ASML). Bản Claude được chọn cho ASML vì có hình ảnh, nhịp và chất thơ hơn bản agy. Dùng chung cho MIM, CK, CL và FS, BUD, VSD. Đây là kiến thức và quy trình, không phải cổng mới.

## Phần cho Lead

- Model: Sonnet, chạy bằng subagent. Opus chỉ điều phối và duyệt, không tự viết lời.
- Thứ tự người viết: xem mục "Thứ tự người viết khi hết hạn mức" trong `creator_v2/docs/pm/viet-loi-long.md`. Mẫu này dùng khi agy máy chính và agy máy thứ hai đều hết hạn mức.
- Subagent chỉ nhận: plan, gói dữ kiện (`factcheck.md` và hồ sơ truyện), file giọng mẫu của kênh trong `creator_v2/docs/pm/giong-mau/`, cùng hai khối dán vào lời giao: luật kênh và gói đọc trước. Không đưa bản của người viết khác, không đưa `CLAUDE.md`, `AGENTS.md` hay kết quả lint.
- Luật kênh (ngôi kể, nguồn, điều cấm) và gói cảm hứng giọng kể lấy từ cùng nguồn với đường agy `viet_loi_v3.py`, không chép tay vào mẫu này: `docs/prompts/long-v3/kenh_luat.md` (mục của kênh) và `docs/prompts/long-v3/doc_truoc_khi_viet.md` (phần sau đường `---`, #844/#845). In sẵn hai khối bằng `cd creator_v2 && python scripts/claude_viet_loi_goi.py <KÊNH>` rồi dán vào `{LUAT_KENH}` và `{DOC_TRUOC}`. Ngôi kể vì vậy theo kênh và dạng bài, đúng như `kenh_luat.md` ghi (ví dụ BUD truyện kinh kể người trong kinh chủ yếu ngôi thứ ba, "bạn" chỉ ở câu nối và câu kết chạm người nghe; FS kể ngôi "bạn"); mẫu này không ghi luật riêng. VSD chưa có mục trong `kenh_luat.md`: script báo, Lead dán luật từ `docs/script/profiles/vsd.md`.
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

## Lượt 2: trau chuốt

> Đây là bản bạn vừa viết. Đọc lại như một người nghe. Bỏ mọi câu nhắc nguồn kiểu "theo trang…", "theo báo cáo…" (nguồn đã nằm ở gói, không cần nói trong lời). Bỏ so sánh hay hình ảnh mà gói không có và bạn đã tự thêm cho có vẻ hay. Chỗ giải thích đang khô thì nâng lên bằng một hình, một vật có thật trong chuyện. Giảm rào đón ("có lẽ", "có thể nói là", "phần nào") xuống mức người kể vẫn trung thực mà không ngập ngừng. Giữ nguyên dữ kiện, tên, số, thứ tự chương và câu nối chương. Trả về toàn bộ bài.

## Lượt 3: nếu thiếu độ dài

Chỉ chạy khi Lead thấy câu chuyện còn chưa kể hết (độ dài do câu chuyện quyết định, không độn cho đủ).

> Còn những chuyện thật trong gói mà bài chưa kể: {liệt kê mục trong gói}. Thêm vào đúng chỗ của chúng, mỗi đoạn mới phải có một cảnh (ai, ở đâu, thấy gì, chuyện gì xảy ra), không thêm đoạn bình luận chung chung và không lặp ý đã có. Vẫn chỉ dùng dữ kiện trong gói. Giữ nguyên phần đã viết ổn. Trả về toàn bộ bài.

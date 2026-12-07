# VSD — phần khác lõi
**Chưa có hồ sơ lời riêng, dùng lõi.** Đã grep `vsd` trong `.claude/skills/` và `pipelines/vsd/`: skill chỉ có cổng hình studio cho VSD; pipeline có ba lane `vsd_su`, `vsd_dia`, `vsd_van`, không có brief văn phong/ngân sách riêng. Không lấy số FS/BUD hoặc giọng CL áp sang VSD. Chọn khuôn theo brief PO khi có; đây không phải kết luận toàn repo không có tài liệu khác.

## Kể theo góc người xem (PO 07/12/2026)
Từ 07/12/2026 Short VSD mới không dùng nhân vật giả định (cậu học trò, ông lão kể chuyện... do người viết đặt). Kể từ chỗ bạn đứng hôm nay: con đường bạn đi, cây cầu bạn qua, tên phố trên tấm biển là dấu tích của sự kiện gì; rồi lùi về ngày ấy bằng dữ kiện có nguồn. Con người trong bài chỉ là người thật trong sử (lane Văn: tác giả và nhân vật của chính tác phẩm, trích đúng văn bản). Không bịa lời nói, không bịa nội tâm. Short làm trước 07/12 giữ nguyên. Cách kể xoay chung sổ với FS/BUD: `.venv/bin/python tools/long/cach_ledger.py pick VSD [--record <id> <CÁCH>]`.

Ví dụ câu mở (viết lại theo từng đề tài, không chép):
1. "Sáng nay bạn dừng đèn đỏ trên một con phố mang tên một vị tướng. Ngày ông ngã xuống, chỗ bạn đang đứng còn là bờ thành."
2. "Bạn qua cây cầu này mỗi ngày. Dưới chân bạn là khúc sông từng bị chặn lại chỉ trong một đêm, và người ra lệnh có tên trong sách sử."
3. "Câu thơ bạn thuộc từ lớp chín được viết trong một đêm rất cụ thể. Đêm ấy tác giả đang ở đâu, bạn đoán được không?"

3 điều cấm: (1) dựng người kể hay nhân chứng giả định rồi đặt tên cho họ; (2) bịa lời nói, nội tâm của người trong sử, hoặc kể giai thoại như sử liệu mà không nói "tương truyền"; (3) gắn một con đường, cây cầu, tên phố với sự kiện khi nguồn không ghi (đoán vị trí, đoán gốc tên).

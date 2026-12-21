# Góp ý của chủ kênh là ADR để Lead cân và quyết, không phá hệ thống đã xây

Trạng thái: chấp nhận (21/12/2026).

## Bối cảnh

Chủ kênh 21/12: "anh cần một bộ runbook để em điều phối lâu dài, những gì anh góp ý là những ADR để em quyết chứ không phải tuân theo hoàn toàn mà phá bỏ hệ thống mình đã xây dựng". Cùng ngày Lead đã chép một góp ý về nguồn hình thành tỉ lệ cứng, đè lên bộ điều phối và sổ tay đạo diễn.

## Quyết định

1. Mỗi góp ý của chủ kênh → một ADR trong `docs/adr/`: bối cảnh có số đo, phương án, quyết định của Lead, hệ quả, cách đo.
2. Lead cân góp ý với hệ thống đang có (cổng, bộ điều phối, sổ tay, ADR cũ) và tích hợp; không thay thế phần đã chạy được chỉ để làm theo một góp ý.
3. Luật bảo vệ không cân: bí mật, không trả phí, hỏi trước khi xoá/gỡ video, luật nội dung tôn giáo và an toàn, không `rm`.
4. Chủ kênh duyệt đề, duyệt hướng; Lead quyết cách làm và duyệt `plan.md`. Điểm này thay "chủ kênh duyệt plan.md" của ADR-0002 và skill `long-script` §1 bước 3.
5. Sổ ADR từ góp ý nằm ở `docs/ops/lead-runbook-fs-bud-vsd.md` mục 8.

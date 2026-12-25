# vietneu-tts

Cần tài liệu mà chưa biết nằm đâu: mở `docs/README.md`.

## Agent skills

### Issue tracker

Issue, map và ticket của wayfinder nằm ở GitHub Issues của nguyent0810/vietneu-tts. See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context: `GLOSSARY.md` ở gốc, ADR ở `docs/adr/` (ADR riêng của HF Director vẫn ở `docs/hf-director/adr/`). See `docs/agents/domain.md`.

### creator_v2 (MIM, CK, CL)

Code xưởng video MIM/CK/CL nằm ở `creator_v2/`, chuyển từ `Youtube_Creator_V2` (#100). Làm việc trong thư mục đó thì đọc `creator_v2/CLAUDE.md` (luật Long, các cổng floor/variety, điều phối agent) và `creator_v2/AGENTS.md`. Tài liệu thiết kế và PM của kênh nằm ở `creator_v2/docs/`.

### Lead FS / BUD / VSD

Nhận vai Lead ba kênh này thì đọc `docs/ops/lead-runbook-fs-bud-vsd.md` trước: quyền, nhịp việc, các bước một Long, định tuyến thợ, sổ hỏng đã biết, sổ ADR. Góp ý của chủ kênh ghi thành ADR để Lead cân và quyết (`docs/adr/0021`).

### Research intel (Oracle, mọi kênh)

Báo cáo đề nóng, đối thủ bứt phá và gói thống kê cho agent của cả 6 kênh nằm ở `docs/intel/` (máy Oracle mở PR mỗi sáng). Chọn đề thì đọc `docs/ops/intel.md` trước.

### Công cụ Google Flow (ảnh/clip, mọi kênh)

Tạo ảnh Nano Banana 3 và clip Veo 3.1 Lite trong Flow bằng `tools/flow/flowloop.py`, hạn mức 50 credit/ngày, luật dừng và cách nhập kho: `docs/ops/flow.md`.

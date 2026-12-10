# vietneu-tts

## Agent skills

### Issue tracker

Issue, map và ticket của wayfinder nằm ở GitHub Issues của nguyent0810/vietneu-tts. See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context: `GLOSSARY.md` ở gốc, ADR ở `docs/adr/` (ADR riêng của HF Director vẫn ở `docs/hf-director/adr/`). See `docs/agents/domain.md`.

### creator_v2 (MIM, CK, CL)

Code xưởng video MIM/CK/CL nằm ở `creator_v2/`, chuyển từ `Youtube_Creator_V2` (#100). Làm việc trong thư mục đó thì đọc `creator_v2/CLAUDE.md` (luật Long, các cổng floor/variety, điều phối agent) và `creator_v2/AGENTS.md`. Tài liệu thiết kế và PM của kênh nằm ở `creator_v2/docs/`.

### Máy phụ dùng chung

Dựng nặng/QA/lưu/ảnh Grok trên mint và mac qua `tools/node/node.py` (hàng đợi, một job nặng một lúc, không credentials, upload chỉ ở máy chính): `docs/ops/may-phu.md`.

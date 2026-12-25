# Bản đồ tài liệu

Tìm tài liệu theo việc đang làm. Cách dựng Long, Short, đóng gói nằm ở skill trong `.claude/skills/`.

## Đang dùng

| Cần gì | Đọc |
|---|---|
| Nhận vai Lead FS/BUD/VSD | [ops/lead-runbook-fs-bud-vsd.md](ops/lead-runbook-fs-bud-vsd.md) |
| Nhận vai Lead MIM/CK/CL | [ops/lead-runbook.md](ops/lead-runbook.md); mã và tài liệu kênh ở `creator_v2/` |
| Chủ kênh đã quyết gì | MIM/CK/CL và việc chung: [ops/quyet-dinh-chu-kenh.md](ops/quyet-dinh-chu-kenh.md). FS/BUD/VSD: runbook mục 8 và `adr/` |
| Vì sao hệ thống làm như vậy | [adr/README.md](adr/README.md): mỗi file một quyết định; dòng "Trạng thái" cho biết còn hiệu lực hay đã thu hẹp, huỷ |
| Chuẩn lời đọc, hồ sơ từng kênh | [script/audio-script.md](script/audio-script.md), `script/profiles/` |
| Khuôn prompt viết lời, đóng gói | `prompts/` (Long: `long-v3/`, Sonnet: `viet_loi/`, Short: `short/`, tiêu đề và thumbnail: `dong_goi/`) |
| Đề nóng, đối thủ | [ops/intel.md](ops/intel.md) nói cách đọc; báo cáo ở `intel/`, do máy ghi, không sửa tay |
| Công cụ ảnh, clip | [ops/flow.md](ops/flow.md), [ops/leonardo.md](ops/leonardo.md), [ops/bing.md](ops/bing.md) |
| Giọng đọc Long | [TTS_LONG_QA.md](TTS_LONG_QA.md) |
| Issue, từ vựng, ADR cho agent | `agents/`, `GLOSSARY.md` ở gốc repo |
| Short pháp luật dựng bằng HF Director | `hf-director/` |

## Lịch sử

`research/`, `pm/`, `archive/` là ảnh chụp tại ngày ghi trong file: dùng làm bằng chứng, không làm hướng dẫn. Lệch với phần trên thì phần trên đúng.

Tài liệu của dự án TTS gốc cũng nằm rời ở thư mục này (`CUSTOM_MODEL_USAGE.md`, `makefile_usage.md`).

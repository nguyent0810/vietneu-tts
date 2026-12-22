# Kho ảnh AI chung (#650)

- `<lô>.jsonl`: danh mục một lô ảnh AI (chỉ metadata: asset_id, sha256, kind, w/h, pham_vi, tags, source, license, `file` = `<kênh>/<tên file>`). Không có ảnh, không đường dẫn máy.
- `used/<kênh>.jsonl`: sổ đã dùng. Mỗi kênh chỉ ghi file của mình (`mark-used` tự ghi), nên PR không xung đột.
- Từ 22/12/2026 ảnh nằm ở máy lưu trữ chung, cấu trúc `~/media/library/img/<lô>/<kênh>/<file>` (chi tiết: `docs/ops/lead-runbook.md` mục 3.3); lấy bằng `python library/tools/assets.py shared-pull --batch <lô>` với biến môi trường `AIGEN_SRC`.

Xem `library/CHO_KENH_KHAC.md`, mục "Lấy ảnh AI chung".

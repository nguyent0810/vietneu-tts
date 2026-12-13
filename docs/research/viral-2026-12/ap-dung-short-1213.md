# Đã áp dụng ngày 13/12/2026 từ tong-hop.md (Short)

Nguồn ý: [tong-hop.md](tong-hop.md), mục 1 và phần đề xuất A/B (#759, #761). Đây là ghi lại việc đã làm và bài học, không phải luật mới.

## Đã làm gì

**FS Tết (lô tra cứu).** Giữ nguyên khuôn tra cứu 10 s, chỉ đổi chìa khoá (năm sinh, ngày, giờ, tuổi gắn mốc Tết). 19 Short hẹn từ 17/01 đến 04/02/2027. Builder: `builders/short/build_fs_tet_0117.py`.

**FS-4 (thử một bài).** Một Short 34 s có bước ngoặt "Nhưng đừng lo" và 3 mốc có tên, so với lô tra cứu 10 s cùng mùa Tết.

**BUD-4 (một cảnh liền).** 10 clip AI một cảnh, 13 s, không chữ, có nhạc nền. So hai nguồn: Gemini xuất 9:16 gốc và Grok phóng lên (Grok mềm hơn). Bài học:
- Lời dặn tạo clip phải giữ đúng nhân vật chính của truyện (có một truyện phải làm lại: Sumana).
- Tránh kiến trúc phương Tây lọt vào cảnh Ấn Độ cổ.
- Không thêm vầng hào quang mà nguồn kinh không có.
Builder: `builders/short/build_bud_clip_scene.py` (dùng lại cho FS bằng `--channel fs`; clip ngang thì dừng, trừ khi chủ động `--allow-crop`).

**VSD-3 (giai thoại).** 6 Short giai thoại nhân vật, xen kẽ có thẻ chữ khung 0 (card) và không thẻ (nocard, spec `"hook_card": false`). Dài 37 đến 48 s vì pipeline VSD chặn ở 60 s. Bài học: chữ khổng lồ bị cắt mép phải, và bước kiểm bố cục không bắt được lỗi này, nên phải xem khung thật.

**Độ to.** Cả 19 bài FS Tết ra -18 đến -23 LUFS phải sửa tay. Lý do: lời tra cứu có đuôi lặng dài (dừng hình cho người xem tự dò bảng) nên đo thấp, cổng đăng chặn. Nay builder tự chuẩn hoá về -14 LUFS sau mỗi lần render (`normalize_loudness`, gọi `tools/publish/short_loudness.py`, giữ nguyên hình).

**Chốt an toàn.** `upload_bud` và `upload_fs` bỏ qua hàng có `"hold": true` (ở plan hoặc ở `packaging/<id>.json`) và in dòng "GIỮ", giống `upload_long`.

## Kênh kia áp dụng được gì

- **Bước ngoặt "Nhưng đừng lo" (FS) cho Short lời Phật (BUD).** Nêu nỗi lo ở nửa đầu, đảo chiều ở 40 đến 60% thời lượng bằng một mốc cụ thể từ lời dạy.
- **Cảnh biến đổi nhìn thấy được (BUD) cho cảnh mở của FS.** Một cảnh liền có đổi thay rõ (tối sang sáng, khô sang xanh) thay cho ảnh tĩnh; dùng `build_bud_clip_scene.py --channel fs`.
- **Thẻ chữ khung 0 (VSD) cho FS và BUD.** Thử A/B card và nocard như VSD, đo giữ chân ở 3 s đầu.
- **Tự chuẩn hoá độ to cho mọi builder Short.** Gọi `short_loudness.fix` ngay sau render, đừng đợi cổng đăng chặn.
- **Soi khung thật cho chữ lớn.** Mép phải bị cắt là lỗi chung của mọi kênh dùng chữ cỡ lớn.

## Đo sau 7 ngày

Dự đoán nằm ở `output/cl_staging/ops/predictions.jsonl` (ngày làm 2026-12-13). Đến hạn, đọc số liệu từng id rồi so với khoảng dự đoán.

| Id | Kênh | Ngày kiểm | Ghi chú |
|---|---|---|---|
| gt_nguyenhien | VSD | 09/01/2027 | so card và nocard theo trung vị |
| gt_macdinhchi | VSD | 11/01/2027 | |
| gt_luongthevinh | VSD | 13/01/2027 | |
| gt_chuvanan | VSD | 15/01/2027 | |
| gt_lequydon | VSD | 17/01/2027 | |
| gt_hungdao | VSD | 19/01/2027 | |
| fs_tet_0204_donglo | FS | 11/02/2027 | thắng nếu từ 1,5 lần trung vị lô fs_tet_* |

Với VSD, so view 7 ngày và tỉ lệ giữ chân giữa hai nhánh card và nocard (3 bài mỗi nhánh, cỡ mẫu nhỏ: chỉ là gợi ý). Các bài BUD-4 và lô FS Tết đo theo ngày đăng của từng bài.

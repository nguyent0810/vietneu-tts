# Lỗi tìm thấy khi đọc bản tin sáng và mô tả Short BUD (31/12/2026)

Phạm vi: `46e64993..e7702a9c`, tức các PR 1105 đến 1109. Đọc bằng PR Test Lab, sau đó kiểm lại từng lỗi trên mã và trên báo cáo thật trong `docs/intel/daily/`. Bản báo cáo đầu chỉ là tài liệu; Lead đã kiểm và sửa cả 6 mục trong cùng PR #1110, xem mục cuối.

| # | Mức | Chỗ | Lỗi | Kiểm bằng |
|---|---|---|---|---|
| 1 | Cao | `intel/report/brief.py:393` | Đề mới xuất hiện sau bản tin sáng hôm trước bị coi là "đã nêu" | dữ liệu thật |
| 2 | Vừa | `intel/report/brief.py:335` | Mục "Kênh/ngách mới" không bao giờ lên bản tin | dữ liệu thật |
| 3 | Vừa | `intel/report/picks.py:37` | "23 tháng 12" âm lịch viết trần bị hiểu là ngày dương đã qua | chạy thử |
| 4 | Thấp | `intel/report/picks.py:280` | Video mới bị cắt vì quá chỗ, hôm sau bị tính là "đã nêu" | chạy thử |
| 5 | Thấp | `intel/cli.py:367` | Mã video bắt đầu bằng `-` không ghi được theo lệnh hướng dẫn | chạy thử |
| 6 | Thấp | `intel/decisions.py:125` | Sổ thiếu xuống dòng ở cuối thì mất hai quyết định, lệnh vẫn báo đã ghi | chạy thử |

## 1. Bản tin sáng bỏ sót đề mới
Bản tin viết khoảng 06:00 từ báo cáo khoảng 03:20. Sau đó radar ghi đè báo cáo cùng ngày, bản cuối khoảng 21:15. Hôm sau `load_history` đọc bản **cuối ngày**, nên video chỉ xuất hiện từ trưa hoặc tối hôm trước bị coi là đã nêu, dù chưa bản tin nào nhắc.

Chạy `picks.digest` cho 31/12 với hai loại lịch sử, đều lấy từ git:

| Kênh | Đề mới, lịch sử hiện tại | Đề mới, lịch sử là bản sáng | Bị sót |
|---|---|---|---|
| FS | 1 | 1 | |
| BUD | **0** | 1 | `bF-FrkUW67k` |
| VSD | **0** | 1 | `bOdp6MXy0Rc` |

Gợi ý: lưu danh sách video đã thật sự in trong mỗi bản tin và dùng nó làm lịch sử. Cách này sửa luôn mục 4.

## 2. "Kênh/ngách mới" không bao giờ được in
`niche_section` chỉ in khi `scan_date` bằng ngày của bản tin. Nhưng lượt dò chạy **sau** 06:00:

| Báo cáo | Bản sáng có `scan_date` | Bản tối có `scan_date` |
|---|---|---|
| 23/12 | 16/12 | 23/12 |
| 24/12 | 23/12 | 23/12 |
| 30/12 | 23/12 | 30/12 |
| 31/12 | 30/12 | |

Sáng ngày dò thì kết quả đã 7 ngày tuổi, sáng hôm sau thì 1 ngày tuổi; cả hai đều bị bỏ.

Gợi ý: in khi lượt dò mới hơn bản tin trước, hoặc cho phép cách 1 ngày.

## 3. Ngày âm lịch viết trần
`past_date("Văn khấn cúng ông Công ông Táo ngày 23 tháng 12", 31/12/2026)` trả `True`, nên đề bị bỏ đúng lúc vào mùa. Luật hiện chỉ nhận âm lịch khi có "mùng" đứng trước hoặc "âm" đứng sau. "23 tháng Chạp" không bị ảnh hưởng.

Gợi ý: không áp luật ngày đã qua khi tiêu đề có từ như "ông Táo", "ông Công", "giao thừa", "rằm".

## 4. Video bị cắt không quay lại
Mỗi nhóm in tối đa 5 video mới, còn `remember` nhớ **mọi** video đủ mạnh trong báo cáo. Thử với báo cáo FS 31/12 và lịch sử trống: 7 video bị cắt, hôm sau không video nào trong số đó được coi là mới. Dòng "5 video mới" cũng không nói là còn nữa.

Chạy lại các ngày 25 đến 31/12 với lịch sử thật thì **chưa ngày nào** bị cắt, nên đây là lỗi tiềm ẩn cho ngày có nhiều tin.

## 5. Mã video bắt đầu bằng `-`
```
$ python -m intel decide loai bud -abcdefghij
error: the following arguments are required: ma
```
Dùng `--` trước mã thì được, nhưng hướng dẫn trong bản tin không nói.

## 6. Sổ quyết định thiếu xuống dòng
Ghi một dòng, xoá ký tự xuống dòng ở cuối (như khi sửa tay), rồi ghi dòng thứ hai: đọc lại còn **0** quyết định, 1 dòng hỏng. File hiện tại không bị.

Gợi ý: trước khi ghi, thêm xuống dòng nếu ký tự cuối không phải là nó.

## Đã loại sau khi kiểm
*`upload_bud` dừng vì KeyError với Short kekelap lô 2 và 3*: **sai**. `render.json` của hai builder này ghi khoá `music`, không ghi `bgm`; `bgm` chỉ có trong bảng kế hoạch. Đường nhạc tự soạn vẫn chạy đúng.

## Test
Chạy `tests/test_intel_*.py` trên Windows: 609 đạt, 9 trượt, 2 lỗi. Các lỗi xem được đều do Windows (không tạo được symlink, quyền file, kiểu xuống dòng, biến môi trường quá dài); CI trên Linux của `main` đang xanh. `test_synthetic_media.py` và `test_long_loudness_bud_desc.py` không nạp được trên Windows vì `final_mix_lock.py` dùng `fcntl`. Chưa chạy radar thật, chưa gọi YouTube.

## Lead trả lời (31/12/2026): cả 6 mục ĐÚNG, không mục nào cố ý, đã sửa
| # | Đánh giá | Cách sửa |
|---|---|---|
| 1 | Đúng | Lịch sử nay dựa vào bản tin đã gửi (`picks.load_shown`): video và cụm gõ chỉ là "đã nêu" khi có trong bản tin. Ngày mất bản tin thì về cách cũ. Cụm "Người xem mới gõ" bị cùng lỗi, sửa luôn. |
| 2 | Đúng | In ở bản tin đầu tiên sau lượt dò; bản tin trước đã in lượt đó thì thôi; quá 7 ngày thì bỏ. |
| 3 | Đúng | Tiêu đề có ông Táo, ông Công, giao thừa, tất niên, rằm, Chạp, âm lịch thì không xét "N tháng M". Ngày viết `dd/mm/yyyy` vẫn xét. |
| 4 | Đúng | Hết nhờ mục 1. Bản tin ghi thêm "còn N nữa". |
| 5 | Đúng | `intel decide loai bud -abcdefghij` chạy thẳng, không cần `--`. |
| 6 | Đúng | Thêm xuống dòng trước khi ghi nếu sổ thiếu. |

Chạy lại dữ liệu thật 31/12: BUD từ 0 lên 2 đề mới (có `bF-FrkUW67k`), VSD từ 0 lên 2 (có `bOdp6MXy0Rc`), FS giữ 1; mục kênh mới của lượt dò 30/12 hiện ra.

Còn lại, cố ý để: mốc "view gấp đôi" vẫn tính từ báo cáo cuối ngày hôm trước, không phải từ số in lúc 06:00. Vài bản tin đầu có thể nhiều "đề mới" hơn thường lệ, vì các bản trước 01/01 viết theo khuôn cũ và in ít video.

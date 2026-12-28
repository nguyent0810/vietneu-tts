# Công cụ Google Flow dùng chung (ảnh Nano Banana 3, clip Veo 3.1 Lite)

Dành cho agent các kênh (MIM/CK/CL, FS, BUD, Văn Sử Địa) chạy trên máy và Chrome của chính đội mình.

## 1. Đây là gì

`tools/flow/flowloop.py` điều khiển Google Flow trong **Chrome thật, đã đăng nhập** của đội, thông qua extension Browsentic và lệnh `browsentic mcp` (JSON-RPC qua stdio). Thao tác dựa trên selector và chữ trên nút nên không phụ thuộc kích thước cửa sổ.

- Chế độ ảnh: lấy prompt từ file markdown, tạo ảnh bằng Nano Banana 3 (0 credit), tải bản Original size.
- Chế độ clip: lấy prompt từ hàng đợi markdown, tạo clip Veo 3.1 Lite 720p 8 giây (10 credit/clip), có sổ credit và trần 50 credit/ngày.
- `tools/flow/daily_clips.sh`: chạy hàng đợi clip của hôm nay (dùng cho cron).

Chọn công cụ clip: Long FS/BUD cần clip có khung đầu là ảnh của tập thì dùng `tools/long/flow_clips.sh` (Flow model Omni 1.2 qua `webauto`, có sẵn chuỗi dự phòng). `flowloop.py` cho clip chỉ có prompt chữ.

## 2. Điều kiện cần

1. Chrome đăng nhập tài khoản Google **của đội mình**, tài khoản có Flow, đã tạo sẵn một project Flow.
2. Extension Browsentic cài trong Chrome đó, lệnh `browsentic mcp` chạy được:
   - cùng máy: `FLOW_MCP_CMD="browsentic mcp"` (mặc định);
   - máy khác chạy script, Chrome ở máy kia: `FLOW_MCP_CMD="ssh <host> browsentic mcp"`. Lưu ý file tải về nằm ở máy có Chrome, nên `FLOW_DOWNLOADS` phải trỏ tới thư mục thấy được từ máy chạy script (ổ chia sẻ hoặc chạy script ngay trên máy Chrome).
3. Python 3 (chỉ dùng thư viện chuẩn).
4. Biến môi trường (không ghi vào repo, đặt trong profile shell hoặc crontab):

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `FLOW_PROJECT_URL` | bắt buộc (trừ khi `--new-project`) | URL project Flow của đội, dạng `https://flow.google.com/project/<id>` |
| `FLOW_NEW_PROJECT` | không | `1` = như cờ `--new-project`: tạo project mới mỗi lượt (xem mục 5b); `daily_clips.sh` đặt mặc định `1` |
| `FLOW_LIB` | `~/flowlib` | thư mục làm việc: hàng đợi, `clips/`, sổ credit, `status.txt`, `run.log`, ảnh chụp lúc dừng |
| `FLOW_MCP_CMD` | `browsentic mcp` | lệnh MCP, cục bộ hoặc qua ssh |
| `FLOW_MODEL` | `nano banana 3` | tên mô hình ảnh mà chip cài đặt phải hiển thị |
| `FLOW_DAILY_CREDITS` | `50` | trần credit mỗi ngày (chế độ clip) |
| `FLOW_CLIP_CREDITS` | `10` | trần credit mỗi clip |
| `FLOW_BATCH` | không | file prompt ảnh (hoặc `--batch`) |
| `FLOW_OUT` | `$FLOW_LIB/<ngày>` | thư mục ảnh ra (hoặc `--out`) |
| `FLOW_DOWNLOADS` | `~/Downloads` | thư mục Tải xuống của Chrome |

## 3. Mô hình hạn mức mỗi ngày

- Gói miễn phí: **50 credit/ngày**, clip Veo 3.1 Lite 10 credit, nên tối đa **5 clip/ngày**. Sổ `credits_<ngày>.jsonl` ghi từng clip; script dừng nếu clip kế tiếp làm tổng vượt trần.
- Ảnh Nano Banana 3: 0 credit nhưng có hạn mức dùng riêng, khoảng 20 ảnh/ngày. Chạm hạn mức thì dừng, để ngày mai.
- Hết hạn mức thì **dừng hẳn**. Không đổi mô hình để lách, không thử lại, không mở tài khoản khác. Lý do: lách hạn mức vi phạm điều khoản Flow, dễ làm khoá tài khoản của đội, và hai lần tạo cùng prompt chỉ đốt hạn mức vô ích.

## 4. Viết hàng đợi hằng ngày

Hàng đợi clip: `$FLOW_LIB/clips_queue_YYYY-MM-DD.md`, tối đa 5 clip, mỗi clip phục vụ một Long cụ thể.

```
## clip01 — cảnh mở đầu cảng sương
- Prompt (tiếng Anh): Slow push-in on a foggy harbor at dawn, cinematic, no text, no logos.
- Dùng cho: <slug-long>
```

Luật viết:
- Mỗi clip một mục đích trong một Long (cảnh mở, cảnh chuyển). Ghi `Dùng cho` để sau còn truy được.
- Một nguồn cho một việc: không tạo cùng một prompt hai lần để so sánh, không gửi cùng prompt sang nhiều nguồn rồi chọn.
- Prompt tiếng Anh, không chữ, không logo, không người sống có thật.

Lô ảnh: file markdown cùng khuôn, mỗi mục:

```
## chung011 — tiêu đề
- Prompt (tiếng Anh): ...
- Tags: ...
- Khung: 16:9
```

Tên mục (`chung011`) thành tên file `chung011.png`; file đã có thì bỏ qua nên chạy lại an toàn.

## 5. Chạy

```
export FLOW_PROJECT_URL="https://flow.google.com/project/<id>"   # không commit
python3 tools/flow/flowloop.py --batch lo_anh.md --out out/anh 11 12 13   # ảnh; bỏ số = chạy cả lô
python3 tools/flow/flowloop.py --video --queue "$FLOW_LIB/clips_queue_$(date +%F).md"
python3 tools/flow/flowloop.py --probe                                     # chẩn đoán trang
```

Cron mỗi sáng (chỉ clip):

```
30 7 * * * FLOW_PROJECT_URL="https://flow.google.com/project/<id>" /path/to/repo/tools/flow/daily_clips.sh
```

`daily_clips.sh` thoát êm nếu hôm nay không có hàng đợi, ghi log vào `$FLOW_LIB/run.log`, trạng thái ở `$FLOW_LIB/status.txt` (dòng `STOP:` kèm lý do khi dừng, kèm ảnh `stop_*.png`). Mã thoát 2 = dừng vì an toàn.

Lượt tạo hỏng (không có ô mới sau khi bấm tạo, file tải về thiếu/rỗng, hoặc md5 trùng bất kỳ clip/ảnh nào trong kho, không riêng thư mục hôm nay) không còn ghi `OK`: log ghi `FAIL <tên> <lý do>`, `status.txt` ghi `last fail ...`, rồi chạy tiếp prompt sau; 3 lần hỏng liên tiếp thì dừng. Cuối lượt `status.txt` là `DONE video (N FAIL: clip01 ...)` nếu có hỏng. Thêm thư mục kho để so trùng bằng `FLOW_LIBRARY_DIRS`.

### 5b. Mỗi lượt một project mới (`--new-project`)

Ô cũ lỗi trong thư viện project ("Failed – The video failed to load") làm lớp quét an toàn dừng ở chữ `failed`. Quyết định của chủ kênh (14/12): không nới lớp quét (danh sách `BAD` giữ nguyên), mà dùng project rỗng mỗi lượt.

- Bật bằng `--new-project` hoặc `FLOW_NEW_PROJECT=1`; khi đó không cần `FLOW_PROJECT_URL`.
- Cách chạy: mở trang chủ Flow, bấm `New project`, chờ vào project, dùng URL đó cho cả lượt và ghi một dòng `<giờ> <url>` vào `$FLOW_LIB/projects.log`. Chế độ clip tự bấm tab `Video` (project mới mở ở chế độ ảnh); mô hình, 16:9, x1, số credit vẫn do bước kiểm cài đặt cũ kiểm, sai thì dừng.
- `daily_clips.sh` bật chế độ này mặc định; muốn dùng project cố định thì `FLOW_NEW_PROJECT=0 FLOW_PROJECT_URL=... daily_clips.sh`.
- Mỗi lượt sinh thêm một project trên trang chủ Flow; xoá project cũ bằng tay khi cần (công cụ không xoá gì).

## 6. Kết quả và nhập kho

- Clip: `$FLOW_LIB/clips/<ngày>/clipNN.mp4`. Ảnh: thư mục `--out`.
- Nhập vào `library/` bằng `library/tools/assets.py add`:

```
python library/tools/assets.py add <file> --pham-vi <kênh|chung> --ai --prompt "<prompt gốc>" --tags "flow,<chủ đề>"
python library/tools/assets.py check
```

Dùng đúng cách khai báo AI/nhãn của kênh mình. Công cụ này lưu file đúng như Flow tải về, không xử lý watermark; xử lý hậu kỳ (nếu có) theo quy trình sẵn có của từng kênh.

## 7. Luật cứng

- Gặp captcha, "unusual activity", hạn mức/quota, "failed", yêu cầu đăng nhập lại: **dừng ngay**, ghi `status.txt`, chụp màn hình. Không giải captcha, không thử lại, không đổi mô hình, không đổi tài khoản. Công cụ cố ý không có tuỳ chọn nào để tắt các điểm dừng này.
- Không đụng vào file profile Chrome của chủ máy (cookie, Login Data, thư mục User Data). Công cụ chỉ điều khiển qua extension.
- Sau khi chạy, công cụ trả về tab người dùng đang mở trước đó (best effort). Đừng thao tác tay trong Chrome khi lô đang chạy.
- Không ghi URL project, đường dẫn thư mục home, tên máy, IP hay khoá vào repo, issue hay PR.

## 8. Xử lý sự cố

| Triệu chứng | Cách xử |
|---|---|
| `FLOW_PROJECT_URL thiếu hoặc sai` | đặt biến đúng dạng `https://flow.google.com/project/<id>` |
| `settings chip lost` / `settings check failed` / `settings panel did not open` | trong Flow chọn lại mô hình (Nano Banana 3, x1, "will use 0 credits"); clip: Veo 3.1 - Lite, 16:9, x1. Công cụ không tự đổi mô hình |
| `click selector failed` | Flow đổi giao diện: chạy `--probe`, so selector ở đầu `flowloop.py`; thu nhỏ/phóng to cửa sổ không phải nguyên nhân (không dựa toạ độ), nhưng cửa sổ quá hẹp có thể ẩn nút, nên mở rộng ra |
| Ô lỗi (tile "failed") trong lưới | chỉ ô lỗi **mới sinh trong lượt** làm dừng (công cụ đếm chữ "failed" trước khi bấm tạo và so lại; ô lỗi cũ của project không làm dừng); xem ảnh `stop_*.png`, xoá ô lỗi bằng tay, sửa prompt rồi chạy lại ngày hôm sau nếu là hạn mức |
| `download missing` | kiểm tra `FLOW_DOWNLOADS` đúng thư mục Chrome tải về, Chrome không hỏi nơi lưu |
| `mcp closed` / thiếu tool | `browsentic mcp` không chạy hoặc ssh không vào được; kiểm tra extension đang bật |
| Trả sai tab | tab trước đó đã đóng; tự chuyển tay |

## 9. Giao diện Flow mới (dò 18/12/2026, #922)

Giao diện có sidebar Library/Tools; ô prompt `flow-base-prompt-box` có chip "Video · 720p · 8s · crop_16_9 x1".

- Mở bảng cài đặt: `page_trustedClick` với `target={"text": "Settings trigger"}` (nút nằm trong `flow-base-prompt-box`, trên trang hiện nhãn chip). Selector cũ `flow-prompt-box-settings` không còn, nên đọc chữ cả trang: bảng hiện các mục `Image`/`Video`, `Frames`/`Ingredients`, `16:9`/`9:16`, tên mô hình (`Veo 3.1 - Lite`), `x1`..`x4`, "Generating will use N credits". `parse_video_settings` khớp đúng chuỗi này.
- Ô prompt `flow-base-prompt-box [contenteditable]`, nút tạo `flow-generate-icon-button > button` (nhãn "Start generation").
- Đóng bảng bằng Escape. Dự án trống mới tạo mặc định Video, 720p, 8s, 16:9, x1.
- Luật dừng "failed": xem mục 8 (mốc đếm trước khi tạo).
- Flow có thể trả ô lỗi "We noticed some unusual activity... You will be refunded for this generation" ngay sau khi bấm tạo. Đó là phản ứng chống tự động của Google: công cụ dừng theo luật cứng (không thử lại, không đổi cách bấm để lách), credit được hoàn sau vài phút. Ngày 18/12 gặp đúng trường hợp này ở lần thử đầu tiên trong project trống.

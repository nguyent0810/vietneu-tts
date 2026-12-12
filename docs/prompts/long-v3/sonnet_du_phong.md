# Sonnet viết lời Long dự phòng (mọi kênh)

Chủ kênh duyệt ngày 12/12/2026: agy viết chính; Sonnet là dự phòng khi agy (và Gemini web) hết lượt, làm theo đúng cách dưới đây.

## Lệnh

```bash
python tools/long/sonnet_v3.py --prompt prompt.txt --sample giong_mau.txt --out <thư mục>
```

- `prompt.txt` là prompt v3 Long vừa đã điền đủ, đúng bản gửi agy (`khuon_long_vua.md`). Long dài (`khuon_long_dai.md`) viết nhiều lượt trong một chat nên script chưa hỗ trợ và sẽ từ chối; Long dài khi agy hết lượt thì chờ agy hoặc dùng Gemini web.
- `giong_mau.txt` là một đoạn khoảng 200 chữ, cắt từ một bài cùng kênh mà chủ kênh khen là nghe hay. Nếu chưa có thì chép **một đoạn ví dụ** trong `creator_v2/docs/pm/giong-mau/<KÊNH>.md`, bỏ tiêu đề và dòng nguồn (số ticket, tên file không được vào prompt).
- Kết quả có hai bản: `draft.txt` là lượt một, `prose.txt` là lượt hai. Lead biên tập cuối như với bản agy.

## Script làm gì, và vì sao

| Bước | Lý do (đo ngày 12/12, cùng prompt, đề FS xông đất 2027) |
|---|---|
| Thay khối "Nhịp điệu và Hơi thở" của v3 bằng khối "dòng chảy liền", và chỉ đọc tối đa 3 mục khi liệt kê | Sonnet làm theo chữ luật "ưu tiên câu ngắn": câu trung bình 8 chữ, 28% số câu ≤ 4 chữ, 13 năm sinh thành 13 câu một chữ. Đổi khối này thì câu trung bình 15 chữ, câu cụt còn 9–10% |
| Chèn giọng mẫu | Lead Windows thử trên CL và MIM: có giọng mẫu thì văn ấm, có câu lặng |
| Chạy trong thư mục tạm ngoài repo | Agent con chạy trong repo sẽ đọc CLAUDE.md và tài liệu kỹ thuật, rồi viết như thợ làm ticket (Long MS-13 bị chê "giọng máy") |
| Lượt hai: Sonnet tự đọc lại bản nháp như người nghe, nối câu cụt, soát dữ kiện, bỏ câu nói về chính bài | Lượt một còn 1 câu nói về chính bài; lượt hai còn 0 câu, 0 lỗi dữ kiện, chỉ đọc 1 năm sinh |

Kết quả chấm của chủ kênh:
- Bản Sonnet lần đầu (prompt gốc) thua bản agy, vì nghe cụt và sai một ngày.
- Bản hai lượt "có cải thiện", đủ dùng làm dự phòng.
- agy vẫn hơn về độ giàu hình ảnh, nên vẫn là người viết chính.

## Không dùng

- **Sonnet biên tập bản agy.** Đã thử: dù được dặn chỉ sửa chỗ cần, nó vẫn cắt bài từ 1.800 xuống 1.040 chữ và làm mất câu khép bắt buộc "Nhân định thắng Thiên". Như vậy trái luật biên tập giữ giọng (`bien_tap.md`). Bản agy do Lead biên tập.
- **Lời giao nhồi luật.** Không dán luật dòng, ngưỡng lint, tên cổng QA hay số chữ vào lời giao. Lint và các cổng chạy sau, trên `prose.txt`.

## Điểm mạnh của Sonnet

Sonnet ít thêm thắt ngoài dữ kiện hơn agy (agy từng gán tính cách cho từng năm sinh), giữ nhịp kịch tốt ("tưởng thế là xong… cho tới khi") và viết câu kết đắt. Khi dùng bản Sonnet, Lead soát dữ kiện nhẹ hơn nhưng nên đọc to để thêm hình ảnh ở chỗ còn khô.

# Công cụ Bing Image Creator (ảnh 3:2, 4 ảnh mỗi lần tạo, miễn phí)

Nguồn ảnh web thứ ba cạnh Flow (`docs/ops/flow.md`) và Leonardo (`docs/ops/leonardo.md`). Dùng chung cách điều khiển Chrome qua Browsentic và cách lấy file về qua ssh/scp của Leonardo (đọc mục 4 của `leonardo.md`: biến `LEONARDO_SSH_HOST`, `LEONARDO_REMOTE_DOWNLOADS`, file gốc để nguyên trên máy Chrome; Browsentic phải đặt Allow cho tải xuống).

## 1. Đây là gì

`creator_v2/webauto/bing.py`, lệnh `python -m webauto bing images ...` (chạy từ `creator_v2/`). Với mỗi prompt: mở bing.com/images/create, khung hình **3:2** (Bing chỉ có 1:1, 3:2, 2:3), mô hình MAI-Image-2.6-Flash, bấm Generate, chờ 4 ảnh, tải cả 4 về `<out>/<ngày>/<tên>_1..4.jpg` (gốc 1248x832) và tạo thêm bản cắt giữa 16:9 `<tên>_N_16x9.jpg` (1248x702, cần Pillow; không có Pillow thì chỉ giữ bản gốc). Kèm `manifest.json` (prompt, mô hình, tên file, số giây tạo).

## 2. Hạn mức (theo FAQ của Bing, đọc ngày 11/12/2026)

- 15 lần tạo "nhanh" miễn phí mỗi ngày. Hết thì Bing tự chuyển sang tốc độ chuẩn (chậm hơn), tối đa 200 prompt mỗi 24 giờ (mỗi lần bấm "Edit image" cũng tính).
- Một lần bấm Generate = một lần tạo = 4 ảnh. Đo thực tế: 20 đến 35 giây từ lúc bấm đến lúc có đủ 4 ảnh; tải 4 file thêm khoảng 15 đến 30 giây. Hơn 8 lần tạo trong ngày vẫn chưa thấy thông báo giới hạn nào.
- Số "100" nằm ẩn trong nút Generate không hiện ra màn hình; chưa xác định nghĩa (không phải số lần tạo còn lại). Điểm Microsoft Rewards tăng theo mỗi lần tạo (3 lên 17 sau vài lần). Công cụ không bật "dùng điểm Rewards" và không đụng cài đặt watermark.
- Mặc định `--per-day 15` (đúng số lần nhanh miễn phí). Tăng chỉ khi biết rõ; chưa thử hành vi sau lần thứ 15.

## 3. Thử nghiệm 4 ảnh khác nhau (11/12/2026)

| Cách viết | Kết quả | Kích thước |
|---|---|---|
| A. Prompt thường (quán cơm tấm) | 4 ảnh **gần như trùng bố cục** (cùng cảnh, khác chi tiết nhỏ) | mỗi ảnh 1248x832 |
| B. "2x2 storyboard grid, four different shots..." | Mỗi ảnh là một lưới 2x2 gồm 4 cảnh thật sự khác nhau (toàn cảnh, cận thịt nướng, tay xới cơm, khách ngồi ghế nhựa), khe trắng gần như không có | ảnh 1248x832, mỗi ô 624x416 |
| C. Liệt kê "variations: 1) ... \| 2) ..." | Bing cũng dựng thành lưới 2x2 trong **mỗi** trong 4 ảnh (bốn ảnh gần như lặp lại cùng bốn cảnh) | như B |

Kết luận: muốn 4 cảnh khác nhau thì phải viết 4 prompt riêng (mỗi prompt lấy 1 đến 2 ảnh, `--max-images`). Cắt ô lưới chỉ ra 624x416, dưới mức 1280 px nên **không có cờ `--grid`**. Bản cắt 16:9 của ảnh gốc 1248 px chỉ phù hợp phóng nhẹ lên 1080p.

## 4. Chạy

```
cd creator_v2
python -m webauto bing images --prompts-file lo.txt --dry-run
python -m webauto bing images --prompts-file lo.txt --out out/bing --per-day 15
python -m webauto bing images --prompts-file lo.json --max-images 2   # chỉ tải 2 ảnh đầu mỗi prompt
```

File `.txt`: mỗi dòng một prompt, `#` là chú thích, `ten | prompt` đặt tên file; `.json`: danh sách chuỗi hoặc `{"prompt","name"}`. Chạy lại cùng lô trong ngày thì bỏ qua prompt đã xong. `WEBAUTO_BROWSENTIC_CMD="ssh <alias> browsentic mcp"` khi Chrome ở máy khác.

## 5. Luật dừng

Dừng ngay, không thử lại, không đổi cài đặt hay tài khoản khi trang hiện: captcha / "verify you are human", "unusual activity", cảnh báo nội dung ("content warning", prompt bị chặn), hoặc bất kỳ thông báo giới hạn / tốc độ chuẩn ("daily limit", "reached the limit", "standard speed"...). Không có kết quả sau 180 giây cũng dừng. Một ảnh không về kịp (đợi tối đa khoảng 100 giây) thì giữ các ảnh trước đó và cảnh báo.

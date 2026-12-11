# Công cụ Bing Image Creator (ảnh 3:2, 4 ảnh mỗi lần tạo, miễn phí)

Nguồn ảnh web thứ ba cạnh Flow (`docs/ops/flow.md`) và Leonardo (`docs/ops/leonardo.md`). Hai engine như Leonardo (đọc mục 4 của `leonardo.md`): mặc định Playwright không cửa sổ trên hồ sơ `~/.webauto_profiles/bing` (đăng nhập một lần bằng `python -m webauto bing login`, `--headed` để xem cửa sổ), dự phòng `--engine browsentic` lấy file qua ssh (cần `LEONARDO_SSH_HOST`).

## 1. Đây là gì

`creator_v2/webauto/bing.py`, lệnh `python -m webauto bing images ...` (chạy từ `creator_v2/`). Với mỗi prompt: mở bing.com/images/create, khung hình **3:2** (Bing chỉ có 1:1, 3:2, 2:3), mô hình MAI-Image-2.6-Flash, bấm Generate, chờ 4 ảnh, tải cả 4 về `<out>/<ngày>/<tên>_1..4.jpg` (gốc 1248x832) và tạo thêm bản cắt giữa 16:9 `<tên>_N_16x9.jpg` (1248x702, cần Pillow; không có Pillow thì chỉ giữ bản gốc). Kèm `manifest.json` (prompt, mô hình, tên file, số giây tạo).

## 2. Hạn mức (theo FAQ của Bing, đọc ngày 11/12/2026)

- 15 lần tạo "nhanh" miễn phí mỗi ngày; hết thì Bing tự chuyển sang tốc độ chuẩn (chậm hơn), tối đa **200 prompt mỗi 24 giờ** (mỗi lần "Edit image" cũng tính).
- Công cụ dùng tối đa: `--per-day` mặc định **200**, tính theo cửa sổ 24 giờ trượt (đọc manifest của hôm nay và hôm qua). **Tốc độ chuẩn không làm công cụ dừng**: mỗi prompt chờ tối đa `--wait` giây (mặc định 600, tức 10 phút); số giây mỗi prompt ghi trong manifest (`seconds`) để biết tốc độ chuẩn thật sự chậm bao nhiêu.
- Một lần bấm Generate = một lần tạo = 4 ảnh. Tốc độ nhanh đo được: 20 đến 35 giây đến khi có đủ 4 ảnh, tải thêm 15 đến 30 giây. Chưa đo được tốc độ chuẩn (chưa chạm 15 lần trong lần thử).
- Số "100" ẩn trong nút Generate chưa xác định nghĩa (không hiện ra màn hình, không phải số lần còn lại). Công cụ không bật "dùng điểm Rewards" và không đụng cài đặt watermark.
- Chạy lại là tiếp tục: prompt đã có trong manifest 24 giờ qua (đã tải xong, hoặc bị chặn nội dung) thì bỏ qua; mọi lần thử trong cửa sổ đó đều tính vào 200.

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
python -m webauto bing images --prompts-file lo.txt --out out/bing                  # 200 prompt/24 h, giữ cả 4 ảnh
python -m webauto bing images --prompts-file lo.json --wait 900 --per-day 50
python -m webauto bing import --out <thư mục trong repo> --date 2026-12-11 --tags ck --dry-run
```

File `.txt`: mỗi dòng một prompt, `#` là chú thích, `ten | prompt` đặt tên file (tên không trùng, không chứa `/`, `\`, `..`); `.json`: danh sách chuỗi hoặc `{"prompt","name","tags":[...]}`. Engine browsentic: `WEBAUTO_BROWSENTIC_CMD="ssh <alias> browsentic mcp"` khi Chrome ở máy khác.

## 5. Nhập kho ảnh (`--import-library` hoặc lệnh `bing import`)

Với mỗi **ảnh gốc** (không phải bản `_16x9`) trong manifest, công cụ chạy `library/tools/assets.py add <file> --pham-vi chung --ai --prompt "<prompt>" --tags minh_hoa_chung,bing,<--tags>,<tags của prompt trong file .json> --allow-near`. `--allow-near` vì 4 ảnh của một prompt gần giống nhau, nếu không `add` từ chối ảnh thứ 2 trở đi. Đã thử `add` trên một ảnh Bing với manifest tạm: chạy được. Hai điều kiện:
- `assets.py add` chỉ nhận file **nằm trong repo**, nên `--out` phải trỏ vào một thư mục trong checkout (ví dụ `library/incoming/bing_<ngày>/`); nếu không, `add` báo lỗi và công cụ ghi lại từng file lỗi.
- Việc này ghi vào `library/assets/manifest.jsonl` thật: lệnh `import` chạy thủ công sau khi soát ảnh (xem `--dry-run` trước). Chưa chạy nhập thật trong lần thử; nhãn AI/khai nội dung tổng hợp khi đăng theo cách khai của từng kênh.

## 6. Luật dừng

- Dừng ngay, không thử lại, không đổi cài đặt hay tài khoản khi trang hiện: captcha / "verify you are human", "unusual activity", hoặc thông báo hết hạn mức ("daily limit", "reached the limit", "come back later", "try again tomorrow", "too many requests").
- Prompt bị chặn nội dung ("content warning", "prompt has been blocked"): bỏ qua prompt đó, ghi `blocked` vào manifest, chạy tiếp.
- Hết thời gian chờ một prompt (`--wait`): thử prompt kế tiếp; **3 lần hết giờ liên tiếp** thì dừng cả lượt. Prompt hết giờ được ghi là một lần thử (tính vào 200) nhưng không ghi là xong, nên lần chạy sau sẽ làm lại.
- Một ảnh không về kịp (đợi tối đa khoảng 100 giây) thì giữ các ảnh trước đó và cảnh báo.

## 7. Phóng 2x (`--upscale`, issue #723)

`python -m webauto bing import --out <thư mục> --date <ngày> --upscale` (hoặc `bing images --import-library --upscale`): mỗi ảnh gốc 1248x832 được phóng đúng 2x (2496x1664) bằng `hf_upscale.py` (Real-ESRGAN x2plus qua spandrel, kiểm nhoè Laplace) thành `<tên>_N_up2x.jpg` + `.json` cạnh ảnh gốc. Kho đăng ký **bản `_up2x` thay cho bản gốc** (`assets.py add` đăng ký tại chỗ, không chép; gốc vẫn nằm trên đĩa), thêm tag `up2x`; phóng lỗi/thiếu mô hình thì in một dòng `upscale skipped` và đăng ký bản gốc như cũ. Bản `_16x9` không phóng.

- Ảnh kho không có vai (CHAR/REACT) nên luật "không phóng ảnh có mặt người" theo vai của hf_upscale không áp dụng: mọi ảnh đều được phóng. Ảnh AI có mặt người muốn bỏ thì loại khỏi thư mục trước.
- Chạy riêng: `python -m webauto upscale <file|thư mục> [--force] [--dry-run]` (bỏ qua `_up2x`, `_16x9`; có cache theo sha256).
- Cần `torch` + `spandrel` và trọng số: `python tools/long/upscale_still.py --fetch-weights` (một lần, về `chunks_cache/models/`, ngoài git).
- Tách nền thumbnail (tuỳ chọn): `python motion/long/cutout.py <vào.jpg> <ra.png>` (rembg offline, cần `pip install "rembg[cpu]"`, mô hình tải một lần về `~/.u2net/`). Mẫu thumbnail chèn PNG bằng `<img>` như ảnh chủ thể (xem docstring của file). Không đổi `thumb.py` hay mẫu cũ.

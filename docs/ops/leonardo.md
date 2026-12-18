# Công cụ Leonardo.ai dùng chung (ảnh 16:9, gói miễn phí 150 credit/ngày)

Nguồn ảnh web thứ hai cạnh Google Flow (`docs/ops/flow.md`); nguồn thứ ba, Bing Image Creator, ở `docs/ops/bing.md`. Dành cho agent các kênh.

## 1. Đây là gì

`creator_v2/webauto/leonardo.py` (lệnh `python -m webauto leonardo ...`, chạy từ `creator_v2/`) điều khiển app.leonardo.ai: đọc danh sách prompt, chọn mô hình, khung 16:9, tạo ảnh, tải về thư mục theo ngày kèm `manifest.json` (prompt, mô hình, credit, tên file). Mặc định chạy **Playwright không cửa sổ** (`--engine pw`) trên hồ sơ `~/.webauto_profiles/leonardo`, không chiếm Chrome của chủ máy. Phần thuần (đọc prompt, tính ngân sách, manifest) và vòng chạy với phiên giả có test trong `tests/test_leonardo.py`; bộ chọn phần tử trên trang chỉ kiểm được trên trang thật.

Gói free: **150 credit/ngày** ("150 Fast Tokens daily"), số dư hiện ở đầu trang. Banner "You're out of tokens... resets in N hours" có thể hiện cũ dù số dư còn 150: tin số dư và giá trên nút Generate.

## 2. Bảng giá (đo ngày 11/12/2026, 16:9, gói free)

Giá của **một lần tạo** đọc trên nút Generate. Cột "ảnh" là số ảnh mỗi lần tạo.

| Khoá `--model` | Mô hình | Small | Medium | Ảnh | Credit/ảnh (Small) |
|---|---|---|---|---|---|
| `auto` | Auto Image (ghi "Included in Free") | 20 (1344x768, kích thước duy nhất; đo 18/12, trước đó 8) | - | 1 | 20 |
| `flux-schnell` | FLUX Schnell | 6 (1184x672) | 8 (1376x768) | 4 | 1,5 |
| `phoenix` | Phoenix 1.0 | 16 (1184x672) | 21 (1376x768) | 4 | 4 |
| `lucid-origin` | Lucid Origin (Fast) | 34 (1376x768) | 46 (1600x896); Large 67 | 4 | 8,5 |
| `lucid-realism` | Lucid Realism | 34 (1376x768) | 46 (1600x896) | 4 | 8,5 |
| `flux-3.1` | FLUX 3.1 Image (Standard) | 19 (1360x768) | 51 (2736x1536) | 1 | 19 |
| `seedream-flash` | Seedream 5.0 Flash | 20 (1824x1024) | 20 (1936x1088) | 1 | 20 |
| `minimax-h3` | MiniMax H3 Image | 30 (1376x768) | 30 (2720x1536) | 1 | 30 |
| `nb2-lite` | Nano Banana 2 Lite | 35 (1376x768, chỉ Small) | - | 1 | 35 |
| `nb3` | Gemini Nano Banana 3 | 43 (1344x756) | 64 (2720x1530) | 1 | 43 |
| `nb2` | Nano Banana 2 | 80 (1376x768) | 120 (2752x1536) | 1 | 80 |
| `nb-pro` | Nano Banana Pro | 140 (1376x768) | 140 (2752x1536) | 1 | 140 |
| `gpt-flare` | GPT Image 2.6 Flare (High) | 71 (1376x768) | 155 (2048x1136) | 1 | 71 |

Ghi chú:
- Thẻ "Unlimited" (Lucid, Phoenix, FLUX Schnell/Dev, Cinematic Kino...) trên gói free vẫn hiện giá trên nút Generate (như bảng), nên coi là **có trừ credit**; chỉ Auto Image được thử thật. Thử thật ngày 11/12: bấm Generate với FLUX Schnell hiện bảng "Unlock FLUX Schnell on a plan" và không trừ credit, nên công cụ dừng ở đó và không ghi credit; các mô hình khác chưa thử. Trên gói free các mô hình này chỉ cho tạo 4 ảnh một lần (số lượng 1-3 là "Premium option", bấm vào hiện bảng nâng cấp; công cụ không bấm).
- Auto Image: nút Generate không hiện số; 1 ảnh trừ **8 credit** ngày 11/12 nhưng **20 credit** ngày 18/12 (150 xuống 130, đo thực tế qua engine browsentic). Giá Auto thay đổi, nên nhìn số dư trước/sau (manifest ghi số tụt thật) thay vì tin bảng.
- Giá nhiều ảnh cho mô hình 1 ảnh chưa đo, công cụ giả định tuyến tính; giá trên nút luôn thắng bảng.
- Chất lượng thực chỉ mới xem trên Auto Image (cảnh quán ăn đêm Sài Gòn, đạt). Các mô hình khác chưa tạo thử để khỏi tốn credit: chạy lô nhỏ so cảnh trước khi dồn cả ngày.

## 3. Cách chia 150 credit mỗi ngày (đề xuất)

Mục tiêu: ảnh minh hoạ điện ảnh 16:9 cho Long (dựng lại lịch sử, cảnh đời thường Việt Nam, đồ hoạ công nghệ). Video 1080p nên ưu tiên mô hình cho ảnh gần Full HD với giá thấp.

| Việc | Mô hình | Số lượng | Credit |
|---|---|---|---|
| Ảnh chính (mặt nhân vật, cảnh mở đầu, ảnh thumbnail nền) | `seedream-flash` Medium 1936x1088 | 4 | 80 |
| Ảnh phủ cảnh thường | `auto` 1344x768 | 8 | 64 |
| Lô lấp chỗ trống (kết cấu, cảnh phụ, 4 biến thể một lần) | `flux-schnell` Small | 1 lô (4 ảnh) | 6 |
| **Tổng** | | **16 ảnh** | **150** |

Lý do: Seedream 5.0 Flash là mô hình duy nhất giá thấp (20) mà ra thẳng 1936x1088, không cần phóng; Auto Image 8 credit cho 1344x768 đẹp, rẻ nhất trong nhóm 1 ảnh; FLUX Schnell gần như miễn phí (1,5/ảnh) dùng để lấp. Mô hình đắt (Nano Banana Pro 140, GPT Flare 71 đến 155, Nano Banana 2 80 đến 120) ăn gần hết ngày cho 1 ảnh nên không dùng thường xuyên; Nano Banana 3 (43) chỉ khi Flow hết hạn mức. Lucid/Phoenix cho 4 ảnh một lần, hợp khi cần nhiều biến thể cùng một cảnh.

Leonardo và Flow chạy song song, mỗi việc một nguồn: không gửi cùng prompt sang cả hai để so (xem `docs/ops/flow.md` mục 4).

## 4. Chạy

```
cd creator_v2
python -m webauto leonardo costs                                   # in bảng giá
python -m webauto leonardo images --prompts-file lo.txt --dry-run  # chỉ in kế hoạch ngân sách
python -m webauto leonardo images --prompts-file lo.txt --model seedream-flash --size medium --cap 80
python -m webauto leonardo images --prompts-file lo.json           # .json cho phép đổi mô hình từng mục
```

File `.txt`: mỗi dòng một prompt tiếng Anh, `#` là chú thích, `ten | prompt` đặt tên file. File `.json`: danh sách chuỗi hoặc đối tượng `{"prompt", "name", "model", "size", "count"}`.

Đăng nhập một lần cho hồ sơ Playwright: `python -m webauto leonardo login` mở cửa sổ tại Leonardo, chủ máy tự đăng nhập rồi đóng cửa sổ (`--profile` để đổi tên hồ sơ). Sau đó lệnh `images` chạy nền không cửa sổ; thêm `--headed` để xem trình duyệt khi cần soát. Hồ sơ chưa đăng nhập thì công cụ dừng và nhắc chạy `login`. Ảnh tải về qua sự kiện download của Playwright, lưu thẳng vào `<out>/<ngày>/`.

Dự phòng `--engine browsentic`: điều khiển Chrome thật đã đăng nhập qua Browsentic, file tải về nằm ở thư mục Tải xuống của máy chạy Chrome và được đọc qua ssh (chỉ đọc, file gốc để nguyên). Cần biến môi trường (không ghi vào repo): `LEONARDO_SSH_HOST` (bí danh ssh của máy chạy Chrome, **bắt buộc**, thiếu thì công cụ dừng trước khi mở trình duyệt), `LEONARDO_REMOTE_DOWNLOADS` (thư mục Tải xuống tính từ home, mặc định `Downloads`), `WEBAUTO_BROWSENTIC_CMD` (ví dụ `ssh <host> browsentic mcp`).

Ảnh ra ở `<out>/<ngày>/<tên>.<đuôi>` (nhiều ảnh: `<tên>_2`...), cùng `manifest.json`; credit ghi vào manifest là số dư tụt thật (đọc trước và sau khi bấm Generate). Chạy lại cùng lô trong ngày thì bỏ qua mục đã xong; tổng credit trong ngày cộng từ manifest nên `--cap` giữ đúng qua nhiều lần chạy.

Nhập kho như Flow: `library/tools/assets.py add <file> --pham-vi <kênh|chung> --ai --prompt "<prompt gốc>" --tags "leonardo,<chủ đề>"` rồi `assets.py check`.

## 5. Luật dừng

- Dừng ngay, không thử lại, không đổi mô hình, không đổi tài khoản khi trang hiện: captcha, "unusual activity", "verify you are human", bảng "Unlock the power of Leonardo" (nâng cấp), "usage limit", "not enough tokens", "Something went wrong".
- Dừng khi giá lần tạo kế tiếp lớn hơn phần còn lại của `--cap` hoặc lớn hơn số dư hiện trên trang; giá thật trên nút Generate được so trước khi bấm. Đã bấm Generate thì credit coi như đã tiêu: manifest vẫn ghi lần đó (kể cả khi chờ hoặc tải hỏng) để `--cap` tính đúng. Việc kế tiếp không vừa thì dừng luôn, không nhảy sang việc rẻ hơn (giữ thứ tự ưu tiên của người viết lô).
- Không bấm Upgrade, Add Tokens, không mua gì, không đổi cài đặt tài khoản, không đăng xuất.
- Số ảnh mỗi lần tạo không chọn được (nút thiếu hoặc khoá "Premium option") thì dừng, không chạy tiếp với số khác.
- Engine browsentic: Browsentic hỏi trước khi tải file. Nếu từ chối ("download refused") thì chủ máy đặt luật tải về là Allow trong Browsentic > Guardrails; công cụ không lách. Công cụ mở tab riêng của Leonardo và đóng lại khi xong, không đụng tab khác (Flow...).
- Không ghi URL ảnh riêng tư, tên máy, IP, khoá vào repo, issue hay PR.

## 6. Chọn mô hình và tải file (sửa 14/12/2026)

- Chọn mô hình: thẻ trong bảng Models là nút `<tên><mô tả>` dính liền (vd "Seedream 5.5Edit one image..."), nên không còn bấm "kết quả đầu tiên" (trước đó tìm "Seedream 5.0 Flash" lại bấm nhầm Seedream 5.5). Công cụ đọc tên đúng từ nút sao kế bên ("Add <tên> to favorites"), so khớp nguyên tên rồi bấm thẻ cùng hàng; không có tên khớp thì dừng.
- Trước khi bấm Generate: đọc lại chip "Model" và so với mô hình đã chọn; giá thật trên nút Generate mà **đắt hơn** bảng (mô hình 1 ảnh hoặc số ảnh cố định) thì dừng, không bấm. Không bao giờ tự đổi sang mô hình khác.
- Auto Image tự chọn mô hình thật phía sau (14/12 ra tên file `lucid-origin_...-0.jpg`); chip vẫn ghi "Auto Image" và giá 8, đó là bình thường.
- Tải (engine browsentic): sau khi đủ nút Download mới, chờ gallery ổn định rồi bấm; nếu không có file thì bấm Download lại (tối đa 3 lần, mỗi lần chờ 45 giây, đợi cả file `.crdownload`). File tìm trên máy chạy Chrome theo thời gian sửa (mtime) sau lúc bấm, nên tên lạ như `... (1).webp` vẫn nhận; tên trùng nhưng ghi lại sau cũng nhận; file đã nhận cho ảnh trước không bị nhận lại.
- Nếu vẫn thiếu file: ảnh đã tạo và đã tính credit; công cụ dừng và nhắc tải tay từ gallery, **không tạo lại để bù**.

## 7. Kiểm ngày 18/12/2026 (#922)

Engine browsentic trên Chrome của node Mint còn chạy: đăng nhập còn, 1 ảnh Auto 16:9 ra đúng (`.jpg`, manifest ghi credit thật). Không phải sửa selector. Giá Auto đã sửa trong bảng và `CATALOG` (8 thành 20), nên `--cap` nhỏ hơn 20 sẽ không còn chạy lố một lần tạo.

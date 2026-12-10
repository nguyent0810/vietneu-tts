# Máy dựng phụ (render node) cho kênh CK

Một máy Linux (bí danh ssh `mint` hoặc biến `RENDER_NODE_HOST`) dựng nguyên một Long CK: `html` -> `render` -> `final`. Máy chính (Windows) viết kịch bản và cảnh, đọc TTS, QA bằng mắt và upload. **Credentials YouTube không bao giờ lên máy phụ**: không có `YT_CREDS_DIR`, không `.env`, không token, không `rclone.conf`; `state.sqlite` chỉ là bản chụp đã xoá `session_uri`.

Máy phụ có thể dùng chung cho việc khác (ví dụ Chrome của chủ máy). Không đóng, không khởi động lại Chrome và các dịch vụ khác; mọi bước nặng chạy `nice -n 10`.

## Cài một lần trên máy phụ

- Gói: `git ffmpeg python3-venv python3-dev fonts-noto fonts-noto-core fonts-noto-cjk` (apt), Node 22.
- Clone repo về `~/vietneu-main` (cùng bố cục với máy chính, mã nằm ở `creator_v2/`). Cổng nhánh `branch_gate.py` yêu cầu HEAD chứa `origin/main`: trước mỗi lượt `git pull`.
- Python: `cd creator_v2 && python3 -m venv .venv && .venv/bin/pip install httpx "vnlunar==1.0.4" numpy scipy "pillow>=10" requests soundfile pytest` (danh sách như job `creator-v2-tests` trong CI).
- Renderer: `npx -y -p node@22 -p hyperframes@0.8.75 hyperframes browser ensure --force` tải `chrome-headless-shell` đúng phiên bản máy chính vào `~/.cache/hyperframes` (không đụng Chrome cài sẵn). `hyperframes doctor` phải báo FFmpeg, Chrome, /dev/shm đạt.
- Phông Việt (Noto, Inter tải từ Google Fonts khi render) cần mạng ra ngoài.
- `output/long` là liên kết tới `motion/hf/assets/long` (như máy chính), do `sync_topic_to_node.py` tự tạo.

## Cấm ssh chạy thẳng, mọi dựng đi qua hàng đợi

Mint dùng chung với team FS/BUD/Văn Sử Địa nên chỉ một job nặng một lúc. **Không** `ssh mint '... build_long.py ... render'` trực tiếp, không script riêng ngoài hàng đợi. Dùng:

```
python tools/ops/render_on_node.py <topic> [--steps render,final] [--priority N]
```

Lệnh này đồng bộ (`sync_topic_to_node.py`), xếp job vào hàng đợi chung (`tools/node/node.py render`, team `mim-ck-cl`), đợi xong, rồi kéo kết quả (`sync_topic_to_node.py --pull`). Kiểm tra trước bằng `python ../tools/node/node.py busy` / `status`. Các lệnh `ssh mint` thủ công bên dưới chỉ là mô tả từng bước mà `render_on_node.py` đã gói.

## Quy trình một Long

```
# trên máy chính, sau khi kịch bản, cảnh, TTS (voice.wav, timing.json) và duyệt asset (clip_sheet/img_sheet --ok) xong
python tools/ops/sync_topic_to_node.py <topic>            # đẩy đúng tập file cần, bỏ file cùng kích thước
ssh mint 'cd vietneu-main/creator_v2 && git pull && nice -n 10 .venv/bin/python motion/long/build_long.py <topic> html'
ssh mint 'cd vietneu-main/creator_v2 && nice -n 10 .venv/bin/python motion/long/build_long.py <topic> render'
ssh mint 'cd vietneu-main/creator_v2 && nice -n 10 .venv/bin/python motion/long/build_long.py <topic> final'
python tools/ops/sync_topic_to_node.py <topic> --pull     # kéo final.mp4 + mp4/key từng chương về output/long/<topic>/
```

Render nền dài thì chạy bằng `nohup ... &` trên máy phụ và theo dõi log. Cổng `render` cần `html` chạy cả topic (không `html chNN`: cổng `spec.imgs` coi ảnh của chương khác là "không cảnh nào dùng").

## Tập file được đồng bộ

`--stage full` (mặc định): `data/long/<topic>/`, `data/channel_titles/`, html của topic, thư mục `output/long/<topic>/` (img, depth, tts, bgm, broll được html tham chiếu, `data.js`, `timing.json`, `voice.wav` từng chương, dấu soát asset `qa_*.ok` và `*.sheet.json`) và bản chụp `state.sqlite` (backup API, `session_uri` đặt NULL). `--stage render` chỉ gửi phần `render` cần. Không gửi: `final.mp4`, `silent.mp4`, `draft*`, ảnh QA, mix/sfx wav của chương (máy phụ tự dựng lại; `--derived` để chép), file tên khớp `.env`, `*token*`, `*client_secret*`, `*credentials*`, `rclone.conf`. `--all-broll` chép cả broll không được tham chiếu.

`--pull` chỉ kéo `final.*`, `chNN/silent.*`, `chNN/draft*.mp4`; file cục bộ đã có thì bỏ qua trừ khi thêm `--overwrite`. Upload vẫn chỉ làm trên máy chính.

## Cổng cần biết

- `render` từ chối topic đã có trong `upload_log`/tiêu đề đã lên kênh (`topic_live_check`). Dựng lại topic đã đăng chỉ khi chủ kênh duyệt (`--allow-published`).
- Cổng "html cũ so với chNN.json/spec.json" và cổng soát asset chạy y như máy chính; không tắt cổng nào trên máy phụ.
- Mã dựng đã sửa để chạy trên Linux: `ffmpeg`/`ffprobe` không đuôi `.exe`, `npx` thay `npx.cmd`, `pagecheck.py` tìm Chrome và puppeteer-core theo HĐH.

## Số đo (09/12/2026, máy i7-3720QM 4 nhân/8 luồng, 15 GB, `nice -n 10`)

- Đồng bộ `ck-bong-bong-nha-nhat-1990` lần đầu: 2,57 GB, 1.979 file, khoảng 9,5 phút (khoảng 4,5 MB/s); lần chạy lại chỉ gửi phần đổi.
- `html` cả topic (11 chương, gồm mix): khoảng 10 phút.
- `render ch01` (162,5 s video): 877 s, tức khoảng 5,4 s dựng cho 1 s video (máy chính đã dựng cùng chương trong 771 s, 4,7 s/s). Trong lúc dựng tải máy lên đến 50, phải để máy rảnh việc khác.
- Ước một Long CK khoảng 24 phút video: khoảng 2,2 giờ render + 10 phút html + bước `final`, tổng khoảng 2,5 giờ.
- Đối chiếu: chương dựng trên máy phụ cùng thời lượng (162,5 s, 4.875 khung), cùng khoá `silent.key` với bản máy chính, 6 khung cùng mốc giống nhau bằng mắt (chữ có dấu hiển thị đúng).

Máy phụ dùng chung cho mọi kênh (hàng đợi `tools/node/node.py`): xem `docs/ops/may-phu.md` ở gốc repo.

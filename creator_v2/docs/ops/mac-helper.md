# Máy phụ (Ubuntu, LAN) làm trợ thủ cho máy chính

Máy phụ chạy Ubuntu 24.04, truy cập bằng alias ssh `MAC_HOST` (mặc định `mac`, cấu hình trong `~/.ssh/config` của người
chạy, không ghi IP/tài khoản vào repo). Máy chính vẫn làm việc nặng của kênh (render, đăng); máy phụ nhận lưu trữ,
soát kỹ thuật, theo dõi, tìm media và chạy test.

Mọi script ở `creator_v2/tools/ops/`, chạy từ `creator_v2/` trên máy chính. Biến môi trường dùng chung: `MAC_HOST`
(alias ssh), `MAC_ARCHIVE_ROOT` (mặc định `/srv/archive`), `CREATOR_V2_ROOT` (mặc định thư mục chứa script).

## 1. Lưu trữ (`archive_to_mac.py`, `backup_to_mac.py`)

- `python tools/ops/archive_to_mac.py <topic>`: chỉ chạy khi `upload_log` (state.sqlite, mở chỉ-đọc) có dòng
  `state='done'` + `video_id` cho `<topic>` (hoặc `long-<topic>`). Chép `final.mp4`, `broll/`, `chNN/*.mp4`, `*.json`,
  `t*.jpg`, `description.txt` sang `<MAC_ARCHIVE_ROOT>/long/<topic>/`, kiểm kích thước từng file và sha256 của
  `final.mp4`, ghi `manifest.json` bên máy phụ, rồi in "đã lưu, có thể xoá bản trên máy chính". Script KHÔNG xoá gì;
  xoá là quyết định của Lead.
  Từ #973 chép thêm nội dung của topic (`data/long/<topic>/` và `motion/long/thumbs/<topic>_t*.html`) vào
  `<MAC_ARCHIVE_ROOT>/long/<topic>/content/`, kiểm sha256 từng file. Phần này chỉ cảnh báo: hỏng thì in CẢNH BÁO, ghi
  `content.ok = false` vào `manifest.json`, mã thoát không đổi; chạy lại lệnh để chép bù.
- `python tools/ops/backup_to_mac.py`: ảnh chụp nhất quán `state.sqlite` (API backup của sqlite), `predictions.jsonl`,
  danh mục `sfx_lib` -> `backups/<YYYY-MM-DD>/`, giữ 30 ngày (xoá bản cũ chỉ ở máy phụ). Từ #973 kèm gói
  `extras.tar.gz` + `extras_manifest.json`: `data/long`, `data/stier`, `data/variety`, sổ A/B, `playlists.json`,
  thumbnail HTML, phần chưa track của `docs/pm`, sổ video, nhật ký thao tác, điểm dự đoán (đo 22/12: khoảng 80 MB
  trước khi nén); sha256 của gói được kiểm ở máy phụ, lệch thì thoát mã 6 và không xoá bản cũ. `--list` in trước những
  gì sẽ chép, không gọi ssh. Chạy hằng ngày, ví dụ Task
  Scheduler: `schtasks /Create /SC DAILY /ST 03:30 /TN MacBackup /TR "python <repo>\creator_v2\tools\ops\backup_to_mac.py"`.
- Windows không có rsync nên dùng `scp`; nếu máy chính có rsync (không phải Windows) script tự dùng rsync.

## 2. Soát kỹ thuật (`qa_on_mac.py`)

`python tools/ops/qa_on_mac.py <topic>`: dùng bản trong kho lưu nếu có (không thì gửi lên `~/qa/<topic>/`), chạy trên máy
phụ một lượt giải mã với `-threads 2`: `blackdetect` (d=2, pix_th=0.08), `ebur128` (tích hợp, LRA, true peak),
`silencedetect` (-50 dB, 2 s), cộng lưới khung hình 4x4. Mang về `output/long/<topic>/qa_mac/report.json` + `grid.jpg`.
Máy phụ yếu (Core 2 Duo): Long 49 phút mất khoảng 25-30 phút (một lượt giải mã + 16 lần tua lấy khung); không tranh CPU với máy chính. `--collect` chỉ lấy lại kết quả của lượt đã xong. Đối chiếu trên cl-sorge-ozaki-tokyo: blackdetect ra đúng 435.3-438.2 s và 2951.7-2960.5 s (thẻ kết); tích hợp -14.3 LUFS, true peak -1.7 dBFS.

## 3. Theo dõi (`mac/ops_watch.py`, cron 15 phút)

Đọc `tailscale status --json` và đánh dấu máy chính / máy C / máy ảnh online hay không; nếu offline quá
`OFFLINE_MIN` (60) phút hoặc ổ D: máy chính dưới `MIN_FREE_GB` (10) thì ghi `~/ops/alerts.txt` (một dòng/giờ/sự cố). Cấu hình
ở `~/ops/watch.conf` trên máy phụ (tên máy trong tailscale, không để trong repo). Đo ổ D: cần `MAIN_PC_SSH`
(alias ssh từ máy phụ tới máy chính), tuỳ chọn, chưa bật. Log: `~/ops/logs/watch.log`. Chưa có thông báo ra ngoài.
Mẫu crontab: `mac/cron.txt`.

## 4. Tìm media (`mac/fetch_media.sh`)

`~/ops/fetch_media.sh <topic> "từ khoá" ...` chạy `motion/long/commons_find.py` (Wikimedia Commons, không cần khoá) từ bản
clone công khai `~/vietneu-tts` (cron `git pull` 04:17 hằng ngày, chỉ đọc), kết quả ở `~/media/<topic>/`. Pexels: đặt
`PEXELS_API_KEY=...` trong `~/ops/env` trên máy phụ (người chủ tự điền; không chép khoá, không đưa vào repo). rclone đã cài
nhưng CHƯA cấu hình remote nào.

## Giao việc code (`mac_run.py`)

Agent vẫn ở máy chính; việc nặng (pytest, lint, script dài) chạy trên máy phụ:

```
python tools/ops/mac_run.py <thư_mục_worktree> [--with-state] [--keep] [-- <lệnh...>]
```

- Máy phụ giữ bản clone công khai `~/work/repo`. Script lấy `git diff --binary` của worktree so với merge-base với
  `origin/main` (gồm file mới, theo .gitignore), dựng worktree sạch `~/work/<tên-worktree>` ở commit gốc, áp patch, chạy lệnh trong
  `creator_v2/` với venv `~/ops/venv` (gói lấy theo job `creator-v2-tests` của CI), stream output và trả mã thoát.
  Xong thì dọn worktree (trừ khi `--keep`).
- Mặc định chạy `python -m pytest -q tests -x --tb=short`.
- Không gửi: `.env*`, credentials, `rclone.conf`, token/oauth/khoá, `*.sqlite`, `output/`, media (mp4/wav/...). `state.sqlite`
  chỉ gửi khi có `--with-state` (copy riêng).
- Đổi danh sách gói ở CI thì sửa `CI_DEPS` trong script. Máy phụ có CPU Core 2 (thiếu X86_V2) nên numpy/scipy/pillow/soundfile
  lấy từ apt (numpy 1.26, scipy 1.11), venv dùng `--system-site-packages`; wheel numpy 2.x không import được trên máy này.
- Cần `nodejs` trên máy phụ (đã cài, apt): thiếu node thì 20 test stier/idcards đỏ.
- Thời gian đo 08/12/2026 (Core 2 Duo): toàn bộ `creator_v2/tests` = 1829 passed, 70 skipped (skip vì thiếu powershell, mcp, playwright, mạng) trong khoảng 17 phút, so với ~2 phút của CI. Dùng cho việc chạy lại có chọn lọc (`-- python -m pytest -q tests/test_x.py`), không thay CI.

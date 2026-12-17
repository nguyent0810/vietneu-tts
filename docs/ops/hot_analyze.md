# O5: phân tích video đối thủ đang nóng (`tools/hot_analyze/`, #778)

Mục đích: hiểu **vì sao** video đối thủ thắng, bằng số đo được, không đoán. Mỗi đêm máy nhà (macserver) lấy các video
bứt phá trong báo cáo intel của ngày, đo SEO, thumbnail, lời văn, âm thanh và cách dựng, rồi ghi JSON + MD. Máy research
nhận các file đó; một LLM ở đó đọc `summary.md` và viết thành lời khuyên. Công cụ này **không** dùng LLM: mọi câu trong
`summary.md` được sinh tất định từ số.

Thiếu số thì để `null`, kèm lý do trong `null_reasons`. Không bao giờ điền số ước đoán.

## 1. Luật đạo đức và điều khoản (bắt buộc)

- Chỉ dùng **nội bộ** để học cách làm. Không đăng lại, không cắt ghép, không dùng media của đối thủ trong video mình.
- Tối đa khoảng 12 video mỗi đêm (mặc định `--max 12`, trần cứng do PO đặt là khoảng 18). Mỗi kênh tối đa 2 Short + 1 Long.
- yt-dlp chạy **không cookie, không proxy** (`--ignore-config --no-cookies --no-cookies-from-browser --proxy ""`),
  `--retries 1`, ngủ 1,5 s giữa các yêu cầu, ngủ ngẫu nhiên 4–9 s giữa các lần hỏi metadata và 20–60 s giữa các video.
- **Gặp chặn bot thì dừng cả lượt.** Các dấu hiệu: "Sign in to confirm you're not a bot", captcha, "unusual traffic",
  HTTP 429 / Too Many Requests / rate-limit, ở **bất kỳ bước nào** (metadata, phụ đề, thumbnail, media). Khi đó:
  ném `BotBlocked`, không thử lại, không đổi cách (không cookie, không proxy, không đổi client),
  ghi `status.json` = `blocked_by_bot` kèm bước và dòng lỗi (đã xoá IP/URL), lệnh thoát với mã 3.
- **Nghỉ sau khi bị chặn:** sổ `state.json` ghi `last_blocked`. Bị chặn đêm D thì mọi lần chạy lại trong ngày D, đêm D+1
  và D+2 đều tự thoát ngay với `skipped_cooldown`, không gửi yêu cầu nào. Đêm D+3 chạy lại. `--ignore-cooldown` chỉ dùng khi PO cho phép.
  D là ngày THẬT theo giờ VN (đồng hồ máy), không phải `--date`: chạy intel lùi ngày không lách được thời gian nghỉ.
- "Sign in to confirm your age" (video giới hạn tuổi) không phải chặn bot: chỉ bỏ video đó.
- Media (video, tiếng, thumbnail, phụ đề, info JSON) nằm trong thư mục làm việc riêng (`--work`, mặc định
  `~/.cache/hot_analyze/work`), **không** nằm trong `--out`. Đầu mỗi lượt (kể cả lượt nghỉ, không đầu vào), file nào cũ hơn 48 giờ bị xoá
  (`python -m tools.hot_analyze cleanup` làm việc tương tự).
- Thứ được rời máy: chỉ số đo, cùng tối đa **300 ký tự trích nguyên văn mỗi video**. Phần trích gồm câu mở đầu
  (≤ 150 ký tự), cụm lời hứa (≤ 60), chữ trên thumbnail (≤ 80) và chữ trên hình (≤ 60).
  Không lưu bản lời đầy đủ, không lưu media, IP, email hay khoá.

## 2. Lệnh

```bash
# lượt đêm
python -m tools.hot_analyze run --date 2026-12-14 \
  --intel-json docs/intel/daily/2026/12/2026-12-14.json --out ~/hot_out
# chỉ xem sẽ chọn gì (không gọi mạng)
python -m tools.hot_analyze run --date 2026-12-14 --intel-json ... --out ~/hot_out --dry-run
# đo file cục bộ (không mạng), ví dụ Short của mình
python -m tools.hot_analyze analyze --media x.mp4 [--thumb t.jpg] [--subs s.vtt] --out /tmp/x.json
python -m tools.hot_analyze cleanup [--work DIR] [--hours 48]
```

Các cờ của `run`: `--max N` (mặc định 12), `--channels fs bud ...`, `--media auto|always|never`, `--max-media N` (mặc định 8),
`--work DIR`, `--state FILE` (mặc định `<out>/state.json`), `--deadline-min 140`, `--ours-csv FILE`, `--ignore-cooldown`.

`--media auto` chỉ tải media cho tối đa `--max-media` video, ưu tiên Short. Các video còn lại chỉ có metadata,
thumbnail và phụ đề, nên phần âm thanh và dựng của chúng là `null`.

## 3. Đầu ra

```
<out>/state.json                       sổ: video đã phân tích (14 ngày không làm lại), last_blocked, 30 lượt gần nhất
<out>/<ngày>/status.json               ok | partial | blocked_by_bot | no_input | skipped_cooldown, số yêu cầu, lỗi
<out>/<ngày>/videos/<video_id>.json    mọi chỉ số của 1 video: analysis.<mảng>.{values, method, null_reasons}
<out>/<ngày>/summary.json              bản phẳng từng video + gộp ngày / 14 ngày + so với kênh mình
<out>/<ngày>/summary.md                báo cáo tiếng Việt cho LLM ở máy research
<out>/<ngày>/plan.json                 chỉ có khi chạy --dry-run
```

Mọi JSON đều có `schema_version`, `tool_version` và `tool_versions` (phiên bản python, ffmpeg, tesseract, yt-dlp...).
Mỗi chỉ số có `method` riêng. File video có thêm `timings` (giây cho từng bước).

`status`: `ok` là đo đủ các video đã chọn. `partial` là có video lỗi hoặc hết giờ. `blocked_by_bot` là đã dừng
(các video đo xong trước đó vẫn được giữ). `no_input` là không có intel JSON, không có ứng viên, hoặc mọi ứng viên
đã phân tích trong 14 ngày qua. `skipped_cooldown` là đang nghỉ. `error` là lỗi công cụ (ví dụ thiếu yt-dlp),
xem `errors` trong `status.json`.

## 4. Chọn video

Nguồn là `docs/intel/daily/YYYY/MM/YYYY-MM-DD.json`: `breakouts[]` và `channels.<kênh>.candidates[].evidence[]` loại `V`.
Các ứng viên trùng nhau được gộp, giữ r cao nhất, rồi xếp theo r và sau đó theo view. Độ dài chỉ biết sau khi hỏi
metadata (`yt-dlp --skip-download -J`), nên mỗi kênh hỏi tối đa 4 video. Video ≤ 180 s là Short, dài hơn là Long.
Video đang live hoặc sắp chiếu bị bỏ. Thứ tự chọn xen kẽ giữa các kênh để trần tổng chia đều. Một `video_id` có mặt ở
hai kênh chỉ được hỏi và phân tích một lần (theo kênh tới lượt trước).

## 5. Đo gì và đọc thế nào

Short được đo cả video. Long chỉ tải và đo 300 s đầu (`--download-sections "*0-300"`). Không biết độ dài (info thiếu
`duration` và không có media đọc được) thì mọi chỉ số theo phút/độ dài là `null`, không lấy 300 s làm mặc định.

### SEO (`seo`, từ info JSON)
| chỉ số | cách đọc |
|---|---|
| `title_chars`, `title_words` | độ dài tiêu đề |
| `title_caps_share` | tỉ lệ chữ VIẾT HOA (trong các chữ ≥ 2 chữ cái) |
| `title_has_number`, `title_has_brackets_or_pipe`, `title_has_question` | có số / có `[ ] ( ) |` / có dấu ? |
| `title_trigger_words`, `title_trigger_count` | từ cảm xúc khớp `tools/hot_analyze/data/triggers_vi.txt` (sửa qua PR) |
| `desc_first150_present`, `desc_head_title_overlap` | 150 ký tự đầu của mô tả có nội dung không, và trùng bao nhiêu chữ với tiêu đề |
| `hashtag_count`, `tag_count`, `chapters_count` | |
| `upload_hour_vn`, `upload_weekday_vn` | giờ đăng theo giờ VN; `null` nếu info chỉ có ngày |
| `views`, `likes`, `comments`, `like_rate`, `comment_rate` | số tại lúc đo |
| `channel_followers`, `views_per_sub`, `views_per_hour` | số sub đã bị YouTube làm tròn |

### Thumbnail (`thumb`)
| chỉ số | cách đọc |
|---|---|
| `ocr_word_count`, `ocr_words`, `text_area_share` | đọc bằng tesseract vie+eng (psm 11, conf ≥ 60). Chữ cách điệu hoặc viền dày có thể bị sót |
| `legible_words_168`, `legibility_168` | thu ảnh về 168×94 (cỡ trong danh sách gợi ý), phóng ×4 rồi OCR lại: tỉ lệ chữ còn đọc được. Đây là số **gần đúng** cho mắt người |
| `face_count`, `largest_face_share` | Haar của opencv, chỉ bắt mặt nhìn thẳng. Hay sót mặt nghiêng, mặt vẽ, tượng Phật |
| `brightness`, `contrast`, `saturation`, `colorfulness`, `warmth` | 0..1. Colorfulness > 60 là rất rực; warmth > 0 là tông ấm |
| `dominant_colors` | 3 màu chủ đạo (k-means, kết quả tất định) |
| `center_edge_share` | phần năng lượng biên rơi vào ô giữa (25% diện tích). 0,25 là đều khắp ảnh, càng cao càng giống "một chủ thể ở giữa" |

### Lời văn (`script`)
Nguồn bản lời, theo thứ tự ưu tiên: phụ đề do người làm (vi) > faster-whisper (small, int8, CPU, VAD) > phụ đề tự động
gốc tiếng Việt (`vi-orig`). Bản dịch máy từ tiếng khác bị loại. Phụ đề tự động chỉ được tải khi không chạy được whisper.
| chỉ số | cách đọc |
|---|---|
| `wpm`, `words_per_s_speech` | chữ/phút tính trên cả đoạn; chữ/giây tính trong lúc có lời |
| `first_word_s`, `words_per_s_3s` | lúc vào lời, và số chữ trong 3 s đầu (cùng định nghĩa với `short_opening_measure`) |
| `sentence_len_mean/median`, `short_sentence_share` | chỉ có khi bản lời có dấu câu (thường là whisper hoặc phụ đề người làm) |
| `questions_per_min` | đếm câu kết thúc bằng `?`. Nếu không có dấu câu thì đếm dòng có từ để hỏi (heuristic, `method` ghi rõ) |
| `ban_per_min`, `cac_ban_per_min`, `quy_vi_per_min`, `other_group_per_min` | cách xưng hô |
| `first15_quote`, `hook_types` | tối đa 2 câu đầu trong 15 s đầu; kiểu móc: question / number / conflict_paradox / direct_address / story_scene (từ khoá, heuristic) |
| `promise_90s`, `promise_t`, `promise_quote` | có lời hứa trong 90 s đầu không ("sẽ … biết/hiểu/thấy", "câu trả lời", "cuối video"...) |
| `cta_counts`, `cta_first_t` | đăng ký / like / chuông / chia sẻ / bình luận: số lần nhắc, và giây của lần đầu |
| `list_markers`, `repeat_trigram_share` | dấu liệt kê; tỉ lệ cụm 3 chữ bị lặp lại |

### Âm thanh (`audio`)
| chỉ số | cách đọc |
|---|---|
| `lufs_integrated`, `loudness_range_lu`, `true_peak_dbfs` | ffmpeg ebur128. YouTube đưa về khoảng −14 LUFS; LRA nhỏ là tiếng bị nén đều |
| `first_voice_s_mix` | silencedetect −35 dB / 0,1 s trên tiếng đã trộn, **giống hệt** cách đo Short của mình. Nhạc mở đầu cũng tính là "có tiếng" |
| `first_voice_s_speechband` | như trên nhưng đo trên bản đã lọc 300–3400 Hz. Nhạc ở dải giữa vẫn lọt qua |
| `first_voice_s_transcript` | giây của câu đầu trong bản lời. Đây là số tách được nhạc mở đầu khỏi lời |
| `pauses_gt_0_3`, `pauses_per_min`, `speech_share_mix` | số quãng lặng > 0,3 s sau lúc vào tiếng; phần thời gian có tiếng |
| `bgm_present`, `bgm_confidence`, `music_under_voice_db`, `gap_dbfs`, `speech_dbfs`, `gap_s` | so mức tiếng ở các khe không có lời (theo mốc bản lời, chừa lề 0,25 s) với mức tiếng lúc có lời. Có nhạc nền nếu trung vị của khe > −50 dBFS. `music_under_voice_db` = khe − lời (số âm nghĩa là nhạc nhỏ hơn lời). Nếu lời liền mạch (khe < 1 s) thì `null` |
| `onsets_per_min`, `onsets_per_min_in_gaps` | onset (librosa, hoặc spectral flux bằng numpy). Số tổng có lẫn âm tiết của lời đọc nên chỉ dùng để so tương đối. Số trong khe là proxy cho SFX/whoosh |

### Dựng (`edit`)
| chỉ số | cách đọc |
|---|---|
| `cuts`, `cuts_per_10s_all/0_15/15_60/rest`, `avg_shot_s` | giải mã ảnh xám 144×144 @15 fps, so histogram và chênh điểm ảnh với ngưỡng thích nghi. Bắt tốt cắt cứng. **Crossfade hoặc mờ dần chậm không được tính** |
| `motion_intensity` | trung vị chênh điểm ảnh giữa các khung liền nhau (0..1), bỏ khung cắt |
| `first_frame_motion`, `first_frame_text` | trong 0,5 s đầu đã có chuyển động chưa; khung t=0 có chữ không |
| `text_frame_share_60s`, `text_words_mean_60s`, `onscreen_text_sample` | OCR 1 khung mỗi 2 s trong 60 s đầu (rộng 480 px, trần 90 s OCR mỗi video). Nền nhiễu có thể sinh chữ rác |
| `face_frame_share_60s` | tỉ lệ khung mẫu có mặt người (Haar) |
| `saturation_mean`, `warmth_mean` | màu trung bình (thô, không phải đo nhiệt độ màu thật) |
| `width`, `height`, `aspect`, `fps` | ffprobe |

### Gộp và so sánh (`compare`)
- Gộp theo kênh × dạng (Short/Long), trong ngày và cuốn chiếu 14 ngày (đọc lại `<out>/<ngày>/videos/*.json`).
- "Điểm chung của video thắng" chỉ nêu chỉ số có **n ≥ 3**, và luôn ghi kèm n. Với chỉ số có/không: nêu khi ≥ 70% có,
  hoặc ≤ 30% có. Với chỉ số là số: nêu khi IQR ≤ 50% |trung vị| (tức là đồng đều).
- "So với kênh mình" (fs/bud/vsd): đọc `output/cl_staging/ops/short_opening/<ngày>.csv` (lấy file mới nhất trong 7 ngày,
  hoặc `--ours-csv`), so trung vị với Short đối thủ trong 14 ngày: vào tiếng, chữ/giây 3 s đầu, quãng lặng/phút, cắt/10 s.
  Cột cắt cảnh của mình **chưa tin được**, vì Short của mình chuyển cảnh bằng crossfade.

## 6. Giới hạn

- Mọi số chỉ là heuristic. n mỗi ngày rất nhỏ (≤ 3 mỗi kênh), nên chỉ đọc gộp 14 ngày và luôn xem n.
  Tương quan không phải nhân quả: video thắng có thể thắng vì đề tài hoặc giờ đăng, không phải vì nhịp cắt.
- OCR tiếng Việt hay mất dấu ("MẬT" thành "MAT"). Chữ cách điệu và chữ 3D thường bị sót.
- Whisper small có thể nghe sai tên riêng. Câu và dấu câu do mô hình tự đặt.
- Ước lượng nhạc nền dựa vào mốc của bản lời: mốc lệch thì số lệch theo. Không tách được nhạc ẩn dưới lời liền mạch.
- Long chỉ đo 300 s đầu, nên đây không phải đặc điểm của cả video.
- Số liệu (view, like, sub) là ảnh chụp tại lúc đo. r lấy từ intel.

## 7. Cài trên máy chạy đêm (Ubuntu 24.04, 2 lõi, 7 GB)

```bash
sudo apt update
sudo apt install -y ffmpeg tesseract-ocr tesseract-ocr-vie tesseract-ocr-eng python3.12-venv git
cd ~ && git clone <repo> vietneu-tts && cd vietneu-tts          # hoặc sparse checkout: tools/hot_analyze, docs/intel
mkdir -p ~/hot && python3.12 -m venv ~/hot/venv
~/hot/venv/bin/pip install -r tools/hot_analyze/requirements.txt
# tải trước mô hình whisper small (~480 MB) vào chỗ cố định, để lượt đêm không phải tải
export HOT_ANALYZE_WHISPER_DIR=~/.cache/hot_analyze/whisper
~/hot/venv/bin/python -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8', download_root='$HOT_ANALYZE_WHISPER_DIR')"
tesseract --list-langs | grep -E '^(vie|eng)$'                 # phải có cả hai dòng
~/hot/venv/bin/python -m tools.hot_analyze run --date "$(date +%F)" --intel-json docs/intel/daily/... --out ~/hot_out --dry-run
```

Biến môi trường (tuỳ chọn): `HOT_ANALYZE_WHISPER_DIR` (thư mục mô hình), `HOT_ANALYZE_WHISPER_MODEL` (mặc định `small`),
`HOT_ANALYZE_THREADS` (mặc định 2), `HOT_ANALYZE_YTDLP` (lệnh yt-dlp nếu không dùng bản trong venv).
Nếu thiếu thư viện tuỳ chọn (cv2, librosa, faster-whisper, pytesseract), công cụ vẫn chạy: chỉ số tương ứng là `null` kèm lý do.
Mỗi tuần cập nhật yt-dlp một lần: `~/hot/venv/bin/pip install -U yt-dlp`.

## 8. Trình tự mỗi đêm (~03:00 giờ VN, xong trong 2,5 giờ)

1. `git pull --ff-only`, rồi lấy intel JSON MỚI NHẤT có trong `docs/intel/daily/` (03:00 thường chưa có file hôm nay).
2. `~/hot/venv/bin/python -m tools.hot_analyze run --date <ngày> --intel-json <file> --out ~/hot_out`.
   Lệnh tự xoá media cũ hơn 48 giờ, kiểm xem đang nghỉ không, hỏi metadata, chọn video, rồi tải và đo từng video
   (nghỉ 20–60 s giữa các video). Sau 140 phút thì không bắt đầu video mới.
   Mã thoát: 0 = ok / partial / no_input / skipped_cooldown, 1 = error (lỗi công cụ), 3 = blocked_by_bot.
3. Bước đẩy (`deploy/macserver/hot_nightly.sh`, mục 9): chỉ đẩy `~/hot_out/<ngày>/` (gồm `*.json` và `*.md`) sang hộp thư của máy research. Không đẩy
   thư mục `--work`.
4. Nếu mã thoát là 3 thì báo Lead. Hai đêm sau lệnh tự nghỉ, không cần sửa cron.

Thời gian ước tính trên máy 2 lõi: metadata cùng thumbnail và phụ đề mất vài giây mỗi video. Short khoảng 60 s
(media + whisper + OCR). Long 300 s đầu khoảng 3–6 phút (whisper chiếm phần lớn). Cộng thêm nghỉ 20–60 s giữa video.
12 video (8 có media) thường xong trong 30–60 phút, nằm trong cửa sổ 2,5 giờ.

## 9. Script đêm và đường đẩy sang máy research (`deploy/macserver/hot_nightly.sh`)

Script làm đủ mục 8: khoá một bản chạy (`flock`), `git pull --ff-only` (hỏng thì chạy với bản đang có), chọn
`docs/intel/daily/YYYY/MM/YYYY-MM-DD.json` mới nhất, chạy `~/hot/venv/bin/python -m tools.hot_analyze run` với
`PATH=$HOME/hot/venv/bin:$PATH` (deno nằm trong venv) và `HOT_ANALYZE_WHISPER_DIR=$HOME/.cache/hot_analyze/whisper`, rồi
rsync CHỈ `~/hot_out/<ngày>/` (`*.json`, `*.md`) sang hộp thư. Log: `~/hot_out/logs/<ngày>.log`.
Script đọc file cấu hình theo dòng `KEY=VALUE` (không `source`, nên file không chạy được lệnh).
Nếu `~/hot_out/<ngày>/summary.json` đã có `ok` / `partial` / `blocked_by_bot` (git pull hỏng nên vẫn là ngày cũ, hoặc chạy
lại sau khi đẩy hỏng) thì KHÔNG phân tích lại (lượt lại sẽ chọn 0 video và ghi đè thành `no_input`), chỉ đẩy lại.

Mã thoát: mã của `hot_analyze` (0 / 1 / 3); bị chặn bot (3) thì để lại `~/hot_out/logs/<ngày>.blocked_by_bot` và vẫn
đẩy `status.json` để bản tin ghi "bị chặn". Phân tích 0 mà đẩy hỏng: 4. Không có intel JSON hoặc thiếu venv: 5.
Thiếu `HOT_INBOX_HOST`: 6 (không đẩy). Đang có bản khác chạy: thoát 0, ghi `~/hot_out/logs/lock.log`.

Máy nhà (một lần):

```bash
mkdir -p ~/.config/hot && chmod 700 ~/.config/hot
printf 'HOT_INBOX_HOST=<tên máy research trong ~/.ssh/config hoặc tailnet>\n' > ~/.config/hot/env   # không vào git
chmod 600 ~/.config/hot/env
ssh-keygen -t ed25519 -N '' -f ~/.ssh/hot_to_oracle -C hot-inbox     # khoá riêng chỉ cho việc đẩy
ssh -i ~/.ssh/hot_to_oracle intel@<máy research> true               # lần đầu: nhận host key (BatchMode không hỏi)
crontab -e   # máy để giờ UTC: 20:00 UTC = 03:00 Asia/Ho_Chi_Minh, thêm dòng:
0 20 * * * /bin/bash "$HOME/vietneu-tts/deploy/macserver/hot_nightly.sh"
```

Máy research (user `intel`): hộp thư mặc định `$INTEL_HOME/inbox/hot` (đổi bằng `INTEL_HOT_INBOX`). Khoá công khai ở
trên chỉ được ghi vào hộp thư, không shell, không đọc:

```
# ~intel/.ssh/authorized_keys (một dòng; <INTEL_HOME> thay bằng đường dẫn thật)
command="rrsync -wo <INTEL_HOME>/inbox/hot",restrict ssh-ed25519 AAAA... hot-inbox
```

Đích rsync là đường dẫn TƯƠNG ĐỐI trong hộp thư (`<ngày>/`). Bản tin sáng (`intel brief`) chỉ đọc `<ngày>/summary.json`
mới nhất (ngày <= ngày bản tin, cũ tối đa 3 ngày), kiểm như đầu vào không tin cậy (<= 2 MB, đúng `schema_version`, đúng
kiểu, số hữu hạn, bỏ khoá lạ, chỉ giữ link YouTube) rồi chép bảng trung vị vào mục "Đối thủ hot làm gì" của từng kênh.
Mô hình chỉ viết tối đa 3 dòng "điều có thể học", dòng nào có số không có trong bảng của kênh đó thì bị bỏ. File thô
(`videos/*.json`, `summary.md`) ở lại máy research: `intel pr` không bao giờ chép hộp thư lên `docs/intel/`.

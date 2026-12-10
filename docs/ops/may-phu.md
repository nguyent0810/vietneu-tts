# Hai máy phụ dùng chung (mint, mac)

Mọi kênh (FS, BUD, Văn Sử Địa, MIM, CK, CL) dùng chung hai máy phụ qua một công cụ: `tools/node/node.py` (chỉ thư viện chuẩn, chạy trên máy chính Windows/Linux). Bí danh ssh nằm trong `~/.ssh/config` của người chạy; repo không chứa IP, tên người dùng hay đường dẫn riêng. Đổi máy bằng biến `NODE_HOST` (mặc định `mint`) và `MAC_HOST` (mặc định `mac`).

## Mỗi máy làm gì

| Máy | Việc | Không làm |
|---|---|---|
| `mint` (Linux Mint, i7 8 luồng, 15 GB) | dựng nặng: `hf_batch_render.py`, `hyperframes_bridge.py`, `build_long.py`, ffmpeg | Chrome/Browsentic/`~/flowlib`/`~/Downloads` là của chủ máy: không đóng, không sửa, không xoá |
| `mac` (Ubuntu Core2Duo 8 GB) | lưu trữ `/srv/archive`, QA ffmpeg (đen, loudness, im lặng, lưới khung), ảnh Grok (`~/grokimg/run.sh`), cron theo dõi | không dựng video |

Trên mint có sẵn: `~/vietneu-main` (clone, nhánh main), `.venv` ở GỐC repo (cho `hf_batch_render.py`, `hyperframes_bridge.py`, `hf_voice.py` nhập được; gói: httpx, vnlunar, numpy, scipy, pillow, requests, soundfile, pytest, pyyaml, fonttools), `creator_v2/.venv` (cho MIM/CK/CL), Node 22, ffmpeg, `chrome-headless-shell` của hyperframes, phông Việt. `hyperframes@0.8.75` chạy qua `npx` (đã có cache). Trước khi dựng nhớ `git pull` trên mint (hoặc đặt lệnh đầu của `--cmd`) để mã khớp máy chính.

Chưa có trên mint: model TTS (torch). **Đọc lời (TTS) làm ở máy chính**, rồi gửi `.wav` + `.json` sang. Dựng chương/final thì chạy trên mint.

## Luật dùng chung (hai team, một mint)

Mint chỉ dựng MỘT job nặng một lúc cho cả hai team: MIM/CK/CL (máy chính Windows) và FS/BUD/Văn Sử Địa (Mac cùng mạng LAN).

1. Mọi việc nặng trên mint (dựng, ffmpeg dài, hyperframes) đi qua `node.py render`. **Cấm ssh chạy thẳng** `hf_batch_render.py`, `build_long.py`, `hyperframes render`, script riêng kiểu `~/cmp/*.sh`. Việc của creator_v2: `creator_v2/tools/ops/render_on_node.py <topic>`.
2. Trước khi làm: `python tools/node/node.py busy` (thoát 0 = bận, in team, job, thời điểm bắt đầu, ETA) và `status`. Bận thì vẫn xếp hàng, đừng tự chạy.
3. Một khoá duy nhất `~/nodeq/lock`; runner giữ nó suốt job. Trước khi bắt đầu job tiếp theo, runner dò render NGOÀI hàng đợi (hyperframes render, chrome-headless-shell, build_long.py render/final, hf_batch_render.py, ffmpeg chạy trên 2 phút). Có thì ghi "đang có render ngoài hàng đợi: <pid lệnh>" và chờ, kiểm lại mỗi 60 giây. Runner không bao giờ giết tiến trình lạ.
4. Mỗi job có `--team` (`mim-ck-cl` hoặc `fsbud`; mặc định biến `NODE_TEAM`, rồi tên máy). `cancel` chỉ huỷ job của team mình; job team khác bị từ chối, trừ `--force-owner-approved` (chỉ khi chủ kênh đồng ý).
5. Không giết, không sửa job hay tiến trình của team kia; có vấn đề thì báo qua Lead/chủ kênh.

## Luật cứng

1. **Một job nặng tại một thời điểm** trên mint (flock `~/nodeq/lock`). Job vào hàng đợi, không tự chạy song song. Muốn việc gấp chạy trước: `--priority` lớn hơn.
2. **Không credentials.** Không chép `.env`, `client_secret*`, `token*`, `rclone.conf`, thư mục credentials, `~/.grok`, `~/.flowbot`, `state.sqlite` (kể cả session_uri). `node.py` tự loại các tên này khỏi đồng bộ; đừng lách bằng `--cmd`.
3. **Upload YouTube chỉ ở máy chính.** Máy phụ không có biến `YT_CREDS_DIR`, không đăng, không hẹn giờ.
4. Không in/ghi giá trị `YT_CREDS_DIR`, `CREATOR_MEDIA_ROOT`, khoá API vào log, issue, PR.
5. Chrome và dịch vụ của chủ máy trên mint: không `pkill chrome`, không chạm `~/.config/google-chrome`, `~/.browsentic`. Dừng job chỉ bằng `node.py cancel <tên đúng>` (khớp đúng tên, không tiền tố).
6. Job chạy dưới `nice -n 10`; trong lúc dựng tải máy tăng cao, đừng mở thêm việc nặng khác.
7. `node.py archive` không xoá gì ở máy chính. Xoá hay đưa vào Recycle Bin là việc riêng của kênh, sau khi đã kiểm sha.

## Lệnh

```
# dựng: đồng bộ đúng thư mục cần, xếp hàng, đợi xong, kéo kết quả về
python tools/node/node.py render --name fs-ep12-ch03 --team fs \
  --dir output/cl_staging/long/out/ep12_chapters --exclude "*.mp4" \
  --cmd ".venv/bin/python hf_batch_render.py output/cl_staging/long --only ep12 --quality looks" \
  --pull "output/cl_staging/long/out/ep12_chapters/*.mp4" --priority 0
#   --dry-run: chỉ in số file sẽ gửi   --no-wait: không đợi, kéo sau bằng `fetch <tên>`
python tools/node/node.py status            # đang chạy, hàng đợi, 5 job xong gần nhất (rc, thời lượng)
python tools/node/node.py log <tên> -n 80
python tools/node/node.py cancel <tên>      # chờ -> gỡ; đang chạy -> SIGTERM cả nhóm tiến trình (8 s sau SIGKILL)
python tools/node/node.py fetch <tên>       # kéo --pull của job đã xong

python tools/node/node.py qa video.mp4                 # mac: ghi video_qa/{report.json,grid.jpg,pass.log} cạnh file
python tools/node/node.py archive <thư mục> --team fs  # mac: /srv/archive/fs/<tên thư mục>/, kiểm sha256 từng file
python tools/node/node.py img prompts.md --out fs-ep12 # mac: Grok tạo ảnh (ai_NN trong md), kéo về output/node_img/<out>
```

`--dir`/`--pull` là đường dẫn tương đối so với GỐC repo, trùng bố cục trên mint (`~/vietneu-main/...`). Đồng bộ chỉ gửi file chưa có, khác kích thước, hoặc (file < 1 MB) khác sha256. Chỉ chọn đúng cái chương cần (ví dụ một chương: plan json, wav/json của chương, ảnh được tham chiếu), đừng gửi cả `output/`.

Ảnh Grok: hạn mức có hạn, một nguồn cho một job ảnh; md dùng khuôn `## ai_01` + `- Prompt: ...`.

## Tối ưu và giới hạn

- Số đo thực tế của mint: dựng khoảng 5,4 s cho 1 s video (máy chính 4,7 s/s). Một Long 24 phút khoảng 2,2 giờ. Chạy ban đêm, đặt `--no-wait`.
- Dựng theo chương (`"chapters": true`, `HF_CAPTURE_PARALLEL_STREAM` do `hf_batch_render.py` tự bật) chạy lại được từng chương: gửi kèm các `*_chapters/*.render.json` để khóa chương không dựng lại phần đã xong.
- Mac chỉ 2 nhân: QA một video dài mất vài phút; không dùng cho việc nặng khác.
- Runner trên mint là `~/nodeq/runner.py` (do `node.py` tự đẩy lên); log ở `~/nodeq/logs/<tên>.log`, job xong ở `~/nodeq/done/`.

## Với MIM/CK/CL

Quy trình riêng vẫn dùng `creator_v2/tools/ops/sync_topic_to_node.py`, `qa_on_mac.py`, `archive_to_mac.py` (xem `creator_v2/docs/ops/render-node.md`); các lệnh đó không đổi. Muốn dựng topic CK qua hàng đợi chung thì đặt lệnh `ssh`/`build_long.py` vào `--cmd` của `node.py render` để không đụng job của kênh khác.

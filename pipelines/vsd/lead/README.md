# Agent điều phối VSD trên Oracle

Chủ kênh 22/12/2026: agent này làm chủ sản xuất Short VSD từ A đến Z và chỉ báo cáo cho Lead trên Mac.

`tick.py` chạy 30 phút/lần bằng systemd user timer, đo trạng thái bằng code và chỉ gọi Claude (mặc định `claude-opus-5-6`, đổi bằng `VSD_LEAD_MODEL`) khi có việc: tối đa 12 lượt trông kênh và làm Short mỗi ngày (thiếu Short thì gọi liền nhau, đủ rồi thì cách nhau ít nhất 2 giờ), cộng tối đa 16 lượt vẽ Long chạy liền nhau khi còn chương Lead giao. Bản giao việc: `BRIEF.md`. Quyền: `settings.json` + chế độ `dontAsk`; lệnh duy nhất được chạy là `tool.py`.

Agent còn tự làm bài **explainer** (hình vẽ bằng mã, mục tiêu 5 bài/ngày): viết cảnh ở `~/vsd-lead/work/ex/<id>/`, đi qua `tool.py ex-*` → `pipelines/vsd/ex.py` → `hyperframes_short/explainer/`. Kiểu hình ở `ex_styles.json`; sổ kiểu đã dùng ở `pipelines/vsd/ex_so_kieu.json` (ngoài git, agent chỉ đọc; ba bài mẫu ghi sẵn ở `da_dung` trong `ex_styles.json`). Long ngang (đề do Lead giao) đi qua `tool.py long-*` → `pipelines/vsd/long_ex.py`; agent chỉ nộp phiếu ở `pipelines/vsd/long_cho/<id>.json`, Lead soát rồi tải lên ở trạng thái riêng tư bằng `python youtube_upload.py --credentials <file> --jobs-json <phiếu>` và tự hẹn giờ. Một lượt tối đa 150 phút; ngoài báo động, tick gọi khi có bài explainer vừa render xong/hỏng, chưa đủ 5 bài trong 24 giờ, hoặc còn chương Long Lead giao mà chưa xong (`work/long/<id>/GIAO.txt`; xong = có `scene.js` và mục `## chNN` trong `soat.md`).

`scene.js` là mã không tin cậy. Rào: lint (`explainer/ngoai.py`), CSP + máy chủ chỉ đưa vài file + chặn mọi mạng ngoài, môi trường không token, bản chạy là bản đóng băng agent không sửa được. Chromium chạy có sandbox nếu máy cho; Ubuntu 24.04 mặc định chặn, khi đó `ex-status` ghi `sandbox: false`. Bật sandbox cho Chromium của Playwright (cần sudo, một lần):

```bash
printf 'abi <abi/4.0>,\ninclude <tunables/global>\nprofile vsx-chromium /home/ubuntu/.cache/ms-playwright/chromium-*/chrome-*/chrome flags=(unconfined) {\n  userns,\n}\n' | sudo tee /etc/apparmor.d/vsx-chromium
sudo apparmor_parser -r /etc/apparmor.d/vsx-chromium
```

Cài hoặc cập nhật (trên Oracle, sau `git pull`):

```bash
mkdir -p ~/vsd-lead/work/{drafts,ex,long,patches} ~/.config/systemd/user
cd ~/vietneu-tts/pipelines/vsd/lead && install -m 555 tool.py tick.py ~/vsd-lead/ && install -m 444 BRIEF.md settings.json ~/vsd-lead/
cp ~/vietneu-tts/pipelines/vsd/lead/vsd-lead.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now vsd-lead.timer
```

Chạy từ bản sao ngoài repo để agent không sửa được code đang chạy và `git pull` không đổi quyền của nó.

Lead đọc mỗi ngày: `~/vsd-lead/work/BAO_CAO.md` (agent viết) và `~/vsd-lead/BAO_DONG.md` (code viết, vẫn cập nhật khi Claude hết lượt). Tắt: `systemctl --user disable --now vsd-lead.timer`.

File đề agent nạp (`pipelines/vsd/topics/lead_*.json`) nằm ngoài git trên Oracle; Lead gom vào repo khi cần. Agent rút đề nạp trùng bằng `tool.py withdraw`: đề thành `failed`, bị gỡ khỏi file; bản file trước đó ở `pipelines/vsd/autoloop/topics_withdrawn/`.

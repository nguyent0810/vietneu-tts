# Agent điều phối VSD trên Oracle

Chủ kênh 22/12/2026: agent này làm chủ sản xuất Short VSD từ A đến Z và chỉ báo cáo cho Lead trên Mac.

`tick.py` chạy 30 phút/lần bằng systemd user timer, đo trạng thái bằng code và chỉ gọi Claude (mặc định `claude-opus-5-6`, đổi bằng `VSD_LEAD_MODEL`) khi có việc: tối đa 8 lượt/ngày, cách nhau ít nhất 2 giờ. Bản giao việc: `BRIEF.md`. Quyền: `settings.json` + chế độ `dontAsk`; lệnh duy nhất được chạy là `tool.py`.

Cài hoặc cập nhật (trên Oracle, sau `git pull`):

```bash
mkdir -p ~/vsd-lead/work/drafts ~/.config/systemd/user
cd ~/vietneu-tts/pipelines/vsd/lead && install -m 555 tool.py tick.py ~/vsd-lead/ && install -m 444 BRIEF.md settings.json ~/vsd-lead/
cp ~/vietneu-tts/pipelines/vsd/lead/vsd-lead.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now vsd-lead.timer
```

Chạy từ bản sao ngoài repo để agent không sửa được code đang chạy và `git pull` không đổi quyền của nó.

Lead đọc mỗi ngày: `~/vsd-lead/work/BAO_CAO.md` (agent viết) và `~/vsd-lead/BAO_DONG.md` (code viết, vẫn cập nhật khi Claude hết lượt). Tắt: `systemctl --user disable --now vsd-lead.timer`.

File đề agent nạp (`pipelines/vsd/topics/lead_*.json`) nằm ngoài git trên Oracle; Lead gom vào repo khi cần.

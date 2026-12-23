# Công cụ giữ trí nhớ cho Lead FS/BUD/VSD

Hai script Python, chỉ dùng thư viện chuẩn, chỉ đọc và ghi file cục bộ, không gọi mạng.

- `po_log.py`: chép nguyên văn lời chủ kênh từ transcript Claude Code vào `memory/po_log/YYYY-MM.md`. Lệnh: `update`, `search "<từ khoá>"`, `recent --days 2`, `add "<nguyên văn>"`.
- `nhac_lead.py`: hook, in thẻ nhắc vào ngữ cảnh sau khi hội thoại bị nén: sổ việc `memory/so_viec.md` (Lead tự ghi), luật hay quên, lời chủ kênh hai ngày gần nhất.

Hai sổ ấy là nội dung riêng, nằm trong thư mục dự án của Claude Code. **Không chép vào repo** (repo công khai).

## Cài

1. Chạy thẳng từ repo, hoặc chép cả hai file vào cùng một thư mục (`nhac_lead.py` gọi `po_log.py` nằm cạnh nó).
2. Thêm vào `.claude/settings.local.json` của dự án (không commit), sửa đường dẫn nếu đã chép đi nơi khác:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "matcher": "compact|resume",
        "hooks": [
          {"type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/tools/lead3/nhac_lead.py\"", "timeout": 60}
        ]
      }
    ]
  }
}
```

3. Thử: `python3 tools/lead3/po_log.py update`, rồi `python3 tools/lead3/nhac_lead.py`.

## Thư mục dự án

Dò từ `CLAUDE_PROJECT_DIR` hoặc thư mục đang đứng, theo cách Claude Code đặt tên (ký tự ngoài chữ và số thành `-`), rồi ngược lên thư mục cha (dừng trước thư mục nhà). Worktree nằm ngoài thư mục dự án thì phải chỉ rõ:

| Biến | Ý nghĩa |
|---|---|
| `LEAD_PROJECT_DIR` | ghi đè thẳng thư mục dự án (nơi có `*.jsonl` và `memory/`) |
| `CLAUDE_CONFIG_DIR` | thư mục cấu hình Claude Code, mặc định `~/.claude` |

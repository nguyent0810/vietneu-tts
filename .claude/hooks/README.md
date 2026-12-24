# Hook chốt máy `pretool_guard.py` (#978)

**TRẠNG THÁI: ĐÃ BẬT từ 24/12/2026 trên máy Lead MIM/CK/CL** (chủ kênh duyệt: "ok đồng ý"; sổ quyết định mục 6). Hook được nối ở file settings của thư mục mở phiên trên máy đó, nằm ngoài repo, nên repo vẫn chỉ chứa mã hook và test. Máy khác chưa bật. Sáu mẫu dưới đây đã là luật trong runbook; từ khi nối thì máy chặn chứ không chỉ nhắc.

## Hook làm gì

Là hook `PreToolUse` của Claude Code cho công cụ Bash và PowerShell. Đọc JSON trên stdin (`tool_name`, `tool_input.command`, `cwd`...). Cho qua: thoát 0, không in gì ra stdout. Chặn: thoát 2, lý do ở stderr (số bẫy, một câu lý do, lệnh làm đúng). Mọi lỗi của hook (JSON hỏng, thiếu trường, ngoại lệ) thì MỞ: thoát 0 kèm một dòng cảnh báo ở stderr. Chỉ dùng thư viện chuẩn. Hook đọc stdin dạng byte UTF-8 và đặt stderr UTF-8, nên chạy đúng lệnh nối bên dưới (`python <đường dẫn>`, không `-X utf8`) trên Windows vẫn ra chữ Việt đúng.

## Sáu mẫu (khớp hẹp)

| # | Chặn | Bẫy | Vẫn cho qua |
|---|---|---|---|
| 1 | `git worktree remove` có `--force` hoặc `-f` | 11, 32 | `git worktree remove <đường dẫn>` không ép |
| 2 | `-h` hoặc `--help` đứng SAU một script có trong `raw_argv_scripts.json`, khi đoạn lệnh CHẠY script đó: `python`/`python3.11`/`py`/`pythonw` (có hoặc không `.exe`) `x.py`, `uv\|poetry\|pipenv\|pdm\|hatch\|rye run [python] x.py`, hoặc chính `x.py` là lệnh | 12 | `-h` trên script dùng argparse, hoặc script không có trong danh sách; `ls -h x.py`, `du -h x.py`, `grep -h x x.py`; `python -h x.py` (trợ giúp của python); `python -c`, `python -m`, `python - x.py`; `uv run pytest x.py -h` |
| 3 | `git checkout <nhánh>`, `git checkout -b`, `git switch` trong checkout sản xuất | 13 | `git checkout -- <file>`, `git checkout <commit> -- <file>`; mọi `git checkout` ở nơi không có dấu |
| 4 | `gh pr merge` cùng một chuỗi lệnh (`&&`, `;`, `\|`) với `pytest` | 14 | `pytest` một mình, `gh pr merge` một mình |
| 5 | Dừng tiến trình theo tên rộng: `taskkill /IM` (cả dạng `//IM` gõ trong Git Bash), `taskkill /FI "<bộ lọc không phải PID>"`, `Stop-Process -Name`, `pkill`, `killall` (kể cả sau `xargs`), `pgrep`/`pidof ... \| xargs kill`, `kill $(pgrep ...)`, `Get-Process ... \| [Where-Object, Sort-Object...] \| Stop-Process` không lọc Id | 16 | `kill <pid>`, `taskkill /PID <số>`, `taskkill /FI "PID eq <số>"`, `Stop-Process -Id <số>`, `cat pidfile \| xargs kill`, `kill $(cat x.pid)`, `Get-Process -Id <số> \| ... \| Stop-Process` |
| 6 | Đọc nội dung credential: lệnh đọc (`cat type Get-Content head tail tac nl od xxd hexdump strings base64 cut sort uniq diff cmp Import-Csv Format-Hex bat less more`), lệnh chép ra ngoài (`cp copy Copy-Item scp rsync xcopy robocopy` soát nguồn, không soát đích và không soát giá trị của tuỳ chọn; `tar zip 7z` soát file đưa vào gói, không soát mẫu loại trừ), lệnh có mẫu/bộ lọc đứng đầu (`grep rg findstr Select-String sed awk jq yq`, chỉ soát đối số là FILE), `python -c`/heredoc python có `open(`/`read_text`/`read_bytes`, `node -e` có `readFile` (xét từng câu lệnh: lời gọi đọc và đường dẫn credential nằm trong cùng một câu), `[IO.File]::ReadAll*` của PowerShell. Nhắm `.youtube_channels`, `.tiktok_channels`, `client_secret`, `token*.json` trong thư mục credentials, và tên file `.env`, `.env.*`, `*.env`, `id_rsa`/`id_dsa`/`id_ecdsa`/`id_ed25519`, `.netrc`, `credentials.json`. In biến bí mật (`echo $YT_CREDS_DIR`, `${TÊN:-x}`, `${#TÊN}`, `$env:YT_CREDS_DIR`, `printenv`/`env`/`set` đứng một mình, `Get-ChildItem env:`) | runbook mục 4 | Truyền đường dẫn làm đối số cho script (`python x.py --creds .youtube_channels/fs.json`); `python -c "...bool(os.environ.get('KEY'))"`; tên file kết thúc `.example`, `.sample`, `.template`, `.dist` (`cat .env.example`, `cp .env.example .env`); mẫu của grep/sed/jq (`grep -rn client_secret creator_v2/`, `jq '.client_secret' x.json`); kiểm có hay không: `${TÊN:+co}`, `[bool]$env:TÊN`, `[string]::IsNullOrEmpty($env:TÊN)`, `if ($env:TÊN) {...}`, `grep -q KHOÁ .env`, `Select-String -Quiet`; loại trừ khi chép hoặc đóng gói: `rsync --exclude .env`, `tar --exclude=.env`, `zip ... -x .env`; khoá ssh làm tuỳ chọn: `scp -i ~/.ssh/id_rsa` |

Hook còn tìm đúng lệnh thật trước khi soát: bỏ tiền tố (`sudo`, `nohup`, `time`, `command`, `exec`, `env`, `timeout`, `nice`, `stdbuf`, `setsid`, `uv run`, `poetry run`), từ khoá và dấu nhóm (`if`, `then`, `do`, `(`, `$(`, `{`), rồi soát cả lệnh nằm trong `bash -lc "..."`, `ssh <máy> "..."` (coi là sh, thư mục hiện tại không biết), `eval`, `Invoke-Expression`/`iex`, `cmd /c`, `xargs`. Thân heredoc (`<<EOF`) và here-string PowerShell (`@' '@`) là dữ liệu, chỉ soát khi được đưa cho shell (`bash <<EOF`, `cat <<EOF \| bash`) hoặc python; phần sau `#` là chú thích; dấu nháy đã thoát (`\"` của sh, dấu huyền của PowerShell) không đóng chuỗi.

Danh sách mẫu 2 (`raw_argv_scripts.json`) SINH TỰ ĐỘNG, không gõ tay: `python scripts/ci/gen_raw_argv_list.py --write` (từ gốc repo; chỉ đọc mã). Test `tests/test_pretool_guard.py` so file đang commit với kết quả sinh lại; lệch thì test chỉ nhắc (skip kèm lý do), không làm đỏ CI. Danh sách cũ nghĩa là script mới thêm chưa được mẫu 2 che. Script nào đã có lớp chặn `factory/safe_cli.py` hoặc dùng argparse thì tự rời khỏi danh sách.

Mẫu 3 nhận ra checkout sản xuất bằng file dấu `.prod-checkout` ở gốc repo (file của máy, đã có trong `.gitignore`, tạo tay bằng `New-Item .prod-checkout`), hoặc biến môi trường `CLAUDE_GUARD_PROD_CHECKOUTS` (danh sách đường dẫn). Không có dấu thì mẫu 3 không bao giờ chặn. Worktree nằm lồng bên trong checkout sản xuất không bị tính nhầm (hook dừng ở thư mục có `.git` gần nhất).

## Giới hạn (đọc trước khi nối)

Hook này là dây báo cho các dạng viết quen thuộc, KHÔNG phải lớp bảo vệ credential đủ. Nó chỉ đọc chuỗi lệnh, không hiểu shell đầy đủ, và ưu tiên không chặn nhầm việc hợp lệ hơn bắt thêm dạng lọt. Ai cố tình hay vô tình viết khác đi là qua được. Hook KHÔNG soát:

- lệnh nằm trong file script (`bash x.sh`, `python x.py` tự đọc file credential bên trong);
- liệt kê tên file trong thư mục credentials (`ls`, `Get-ChildItem`, `find`) và lệnh di chuyển, đổi tên (`mv`, `Move-Item`);
- trình soạn thảo và trình thông dịch khác (`vim`, `perl`, `ruby`, `php`, `awk` chạy chương trình tự mở file...);
- công cụ mạng gửi file đi (`curl -F @.env`, `gh ... --body-file .env`);
- `python -c` in `os.environ` hay biến môi trường bằng cách khác;
- mã python hoặc node để đường dẫn credential trong một biến ở câu lệnh khác với câu đọc file (`p = '.env'` rồi `open(p)`);
- dừng theo tên qua vòng lặp kết thúc bằng PID (`ForEach-Object { Stop-Process -Id ... }`, `for p in $(...); do kill $p; done`);
- `-EncodedCommand` của PowerShell;
- lệnh ssh do công cụ của repo tự gọi bên trong (hook chỉ thấy lệnh Claude gõ, không thấy lệnh con).

Bảo vệ thật nằm ở quyền file, ở việc để thư mục credentials ngoài tầm phiên làm việc, và ở luật `permissions.deny` trong settings. Cả ba là việc chủ kênh quyết, PR này không làm.

## Thử tay (không cần nối vào đâu)

Đưa JSON vào stdin của hook rồi đọc mã thoát. Dùng lệnh giả, không dùng file thật:

```
echo '{"tool_name":"Bash","tool_input":{"command":"git worktree remove --force ../wt-x"},"cwd":"."}' | python .claude/hooks/pretool_guard.py; echo "mã thoát $?"
```

Thoát 2 và lý do ở stderr là bị chặn; thoát 0 và không in gì là cho qua. Hook chỉ phân tích chuỗi lệnh, không chạy lệnh đó.

## Cấu hình nối

File settings không nằm trong repo (xem điều 1). Ba điều phải đúng khi nối (theo tài liệu hook và settings của Claude Code, tra ngày 22/12 và 23/12/2026; đọc lại tài liệu lúc nối vì hợp đồng có thể đổi):

1. **Nối ở đúng file settings.** Claude Code nạp `.claude/settings.json` của thư mục MỞ PHIÊN. Phiên mở ở thư mục cha của repo thì file settings nằm trong repo không được nạp; khi đó nối ở settings của thư mục mở phiên (hoặc settings của user). Kiểm bằng `/status`, dòng nguồn settings.
2. **Đường dẫn tới hook đi từ `${CLAUDE_PROJECT_DIR}`** (thư mục mở phiên). Lệnh hook chạy ở thư mục hiện tại của phiên, không phải gốc repo, nên đường dẫn tương đối sẽ hỏng ngay khi phiên `cd` đi chỗ khác.
3. **Sai đường dẫn không được thành chặn.** `python` không mở được file hook sẽ thoát mã 2, mà mã 2 nghĩa là CHẶN: mọi lệnh Bash và PowerShell sẽ bị chặn. Hai mẫu dưới đều kiểm file hook có tồn tại trước khi chạy, để sai đường dẫn chỉ thành lỗi không chặn (mã 1).

Mẫu đang dùng trên máy Lead MIM/CK/CL, dạng không qua shell: `command` là chương trình, `args` là từng đối số. Dấu cách trong đường dẫn không cần trích dẫn và mỗi lệnh không phải mở thêm một shell (đo ngày 24/12/2026: khoảng 0,2 giây mỗi lệnh). Đoạn `-c` chỉ kiểm file hook có tồn tại rồi chạy nó; thiếu file thì thoát mã 1 kèm một dòng báo và lệnh vẫn chạy:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|PowerShell",
        "hooks": [
          {
            "type": "command",
            "command": "py",
            "args": [
              "-X", "utf8", "-c",
              "import os, runpy, sys; p = sys.argv[1]; os.path.isfile(p) or sys.exit('pretool_guard: không thấy file hook, lệnh vẫn chạy: ' + p); sys.argv = [p]; runpy.run_path(p, run_name='__main__')",
              "${CLAUDE_PROJECT_DIR}/<repo>/.claude/hooks/pretool_guard.py"
            ],
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

Mẫu dạng lệnh shell, cho máy không có `py` (trên Windows Claude Code chạy lệnh hook bằng Git Bash khi máy có Git). Ở cả hai mẫu, thay `<repo>` bằng đường dẫn từ thư mục mở phiên tới gốc repo; phiên mở ngay ở gốc repo thì bỏ `<repo>/`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|PowerShell",
        "hooks": [
          {
            "type": "command",
            "command": "test -f \"${CLAUDE_PROJECT_DIR}/<repo>/.claude/hooks/pretool_guard.py\" && python \"${CLAUDE_PROJECT_DIR}/<repo>/.claude/hooks/pretool_guard.py\"",
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

Phiên đang chạy tự nhận file settings mới hoặc vừa sửa sau khoảng một phút, không cần mở lại phiên (đã thấy ngày 23/12 và 24/12/2026). Nối xong, thử ngay trong phiên đó: một lệnh vô hại (`git status`) phải chạy, và chuỗi `pytest --version && gh pr merge --help` phải bị chặn kèm lý do của bẫy 14 (nếu hook chưa nhận thì chuỗi này chỉ in phiên bản và trợ giúp, không làm gì khác). Hook chạy quá 10 giây thì Claude Code bỏ kết quả của nó và lệnh vẫn chạy (không chặn). Dòng cảnh báo hook in ra stderr khi thoát 0 không tới Claude; chỉ thấy ở chế độ gỡ lỗi.

Gỡ một mẫu gây phiền: sửa hàm tương ứng trong `pretool_guard.py`. Tắt cả hook: xoá khối trên khỏi settings.

## Hook sau khi nén ngữ cảnh (máy Lead MIM/CK/CL, ngoài repo)

Bật từ 23/12/2026 (chủ kênh duyệt; sổ quyết định mục 6). Không file nào của nó nằm trong repo; ghi ở đây để phiên sau biết nó có và nằm ở đâu.

- **Vì sao:** sau mỗi lần nén ngữ cảnh, Claude Code chỉ nạp lại `CLAUDE.md` của thư mục mở phiên. `CLAUDE.md` ở thư mục con (như `creator_v2/CLAUDE.md` khi phiên mở ở thư mục cha của repo) chỉ vào ngữ cảnh khi phiên mở một file trong thư mục con đó.
- **`CLAUDE.md` của thư mục mở phiên** có dòng import `@<repo>/creator_v2/CLAUDE.md` (đứng riêng một dòng, ngoài dấu backtick) và mục "Compact Instructions": bản tóm tắt khi nén giữ nguyên văn lời chủ kênh kèm ngày, việc đang chạy, việc đang chờ.
- **`.claude/settings.json` của thư mục mở phiên** có hook `SessionStart` với matcher `compact`, chạy script `.claude/hooks/sau_nen.py` ở cùng thư mục. Script in một thẻ bắt đầu bằng "[Thẻ sau khi nén ngữ cảnh" kèm kết quả `python tools/lead/state.py`, khối Job đứng đầu, tổng dưới 9.000 ký tự (trần của Claude Code là 10.000). Script chỉ đọc và luôn thoát 0.
- **Thấy thẻ trong ngữ cảnh** nghĩa là ngữ cảnh vừa bị nén: bước 1 của checklist trong skill `lead-ops` đã nằm trong thẻ, các bước còn lại vẫn làm.
- **Tắt:** xoá khối `SessionStart` trong file settings đó.

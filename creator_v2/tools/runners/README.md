# Runners: chạy job nền tách khỏi phiên Claude Code

Claude Code giết shell nền khi RAM trống xuống thấp (08/11/2026), nên render, TTS và upload dài chạy bằng một tiến trình PowerShell tách hẳn. Ba script ở đây ghi cùng một dạng log để job sau chờ được job trước.

| Script | Việc |
| --- | --- |
| `run_seq.ps1` | Chạy lần lượt các bước python, dừng ở bước đầu tiên lỗi. |
| `run_after.ps1` | Chờ một job khác xong (theo log và/hoặc PID) rồi gọi `run_seq.ps1`. |
| `run_agy.ps1` | Chạy một ticket agy (`agy -p … --sandbox --dangerously-skip-permissions`). |

Thư mục làm việc mặc định là `creator_v2/` (tính từ vị trí script), python mặc định là `.venv\Scripts\python.exe` trong đó. Log mặc định ở `$env:TEMP\lead\job_<name>.log`; đổi bằng `-logdir`.

## Chạy tách (detached)

`Start-Process` vẫn là con của shell gọi nó. Dùng WMI để tiến trình không thuộc cây tiến trình của phiên:

```powershell
$ps1 = "D:\...\creator_v2\tools\runners\run_seq.ps1"
$cmd = 'powershell -NoProfile -ExecutionPolicy Bypass -File "{0}" -name render-abc -stepstr "motion/long/build_long.py abc render;motion/long/build_long.py abc final"' -f $ps1
Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd }
```

Lệnh trả về `ProcessId`; ghi lại để dùng với `-waitpid` hoặc để dừng đúng job.

Job nối tiếp:

```powershell
$cmd = 'powershell -NoProfile -ExecutionPolicy Bypass -File "{0}" -waitlog "{1}\lead\job_render-abc.log" -name tts-xyz -stepstr "motion/long/build_long.py xyz tts"' -f "D:\...\tools\runners\run_after.ps1", $env:TEMP
Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd }
```

- `-waitlog`: chờ tới khi file log **có tồn tại** và có dòng bắt đầu bằng `DONE` hoặc `FAIL`. Log chưa có nghĩa là job trước chưa bắt đầu, không phải đã xong (lỗi 30/11/2026: job sau chạy ngay vì log chưa được tạo).
- `-waitpid <pid>`: chờ tiến trình đó thoát. Dùng được một mình hoặc cùng `-waitlog`.
- `-poll <giây>`: khoảng cách giữa hai lần kiểm tra, mặc định 60.
- Job sau chạy cả khi job trước `FAIL`; cần chặn thì đọc log trước khi xếp hàng.

Tiền tố của một bước (đặt trước tham số python, dùng chung được):

- `retry<N>:` chạy lại bước lỗi tối đa N lần nữa, nghỉ 60, 120, 240, 240... giây (log ghi `RETRY k/N in <s>s`).
- `?` bước mềm: lỗi hết lượt thì ghi `SOFTFAIL` và chuỗi đi tiếp (job vẫn `DONE`; `status` ghi số softfail).
- Ví dụ: `-stepstr "retry2:? tools/x.py a;tools/y.py b"`. `resume` giữ nguyên tiền tố.

Mỗi bước trong `-stepstr` là chuỗi tham số đưa nguyên cho python, ngăn nhau bằng `;`. Đường dẫn có dấu cách phải tự bọc nháy kép bên trong chuỗi.

## Dạng log

```
START 2026-11-30T21:04:11
== motion/long/build_long.py abc render  2026-11-30T21:04:11
<15 dòng cuối của stdout + stderr của bước>
exit 0
== motion/long/build_long.py abc final  2026-11-30T21:40:02
...
exit 1
FAIL 2026-11-30T21:41:10
```

- `START <giờ>`: dòng đầu, job đã bắt đầu.
- `== <bước>  <giờ>`: bắt đầu một bước.
- `exit <mã>`: mã thoát của bước vừa xong.
- Dòng cuối là `DONE <giờ>` (mọi bước thoát 0) hoặc `FAIL <giờ>` (dừng ở bước lỗi, các bước sau không chạy). Chưa có hai dòng này thì job còn chạy, hoặc đã bị giết.
- Đầu ra đầy đủ của bước thứ i (đếm từ 1) nằm ở `job_<name>.<i>.out` (stdout) và `.<i>.err` (stderr); lần chạy lại thứ k của bước `retry` ghi `job_<name>.<i>.a<k>.out/.err`. Log chính chỉ có 15 dòng cuối mỗi lần chạy. `jobs.py status` in đường dẫn `.out` của bước lỗi. Metadata thêm `FIRST <n>` (chỉ số bước đầu, `resume` dùng để không ghi đè file cũ).
- Từ 30/11/2026 log ghi thêm metadata cho `jobs.py`: `STEPS <chuỗi bước>`, `PID <pid runner>`, `KIND seq|after|agy`; run_agy ghi `BRIEF`, `MODEL`. Job `run_after` đang chờ có log riêng bắt đầu bằng `WAITING <log chờ>` (không có START, DONE hay FAIL, nên job khác chờ nó vẫn chờ đúng).

## jobs.py: xem trạng thái, chạy lại, mở job ẩn

- `python tools/runners/jobs.py status [--json] [--hours 24]`: mỗi job một dòng RUNNING / WAITING / DONE / FAIL / DEAD, bước hiện tại, lỗi cuối. Dùng lệnh này thay cho đọc tail từng log.
- `python tools/runners/jobs.py resume [--dry-run] [--name JOB]`: chạy lại job DEAD (log chưa xong mà runner đã mất). Mặc định chỉ job bắt đầu trước lần khởi động máy gần nhất. run_seq làm tiếp từ bước chưa `exit 0`, run_after chờ lại, agy chạy lại brief. Log cũ được đổi tên thành `.prev-<giờ>`.
- `python tools/runners/jobs.py launch --name JOB --steps "a;b" [--waitlog LOG]` hoặc `--brief FILE`: mở job qua `conhost --headless`, không bật cửa sổ. Gọi từ PowerShell: Git Bash đổi chuỗi có `C:/` và `;` thành danh sách đường dẫn.
- `python tools/runners/jobs.py install-logon-task`: tạo task Windows chạy `resume` mỗi lần đăng nhập.
- `python tools/runners/jobs.py watch [--stall-min 45] [--hours 48] [--no-notify]`: quét log 48 giờ gần nhất, báo một lần mỗi sự kiện mới: FAIL, DEAD (runner mất, chưa DONE/FAIL), STALLED (RUNNING mà log và đầu ra của bước hiện tại không đổi quá N phút; bước nào im lặng lâu hợp lệ thì tăng `--stall-min`). Chống báo lặp bằng `<logdir>\watch_state.json`. Kênh: toast Windows (API .NET có sẵn, dự phòng balloon rồi `msg`), thêm dòng vào `<logdir>\ALERTS.txt`, và ntfy.sh nếu biến môi trường `JOBS_NTFY_TOPIC` được đặt (không bao giờ in ra).
- `python tools/runners/jobs.py install-watch-task [--dry-run] [--every 10] [--stall-min 45]`: tạo task Windows chạy `watch` mỗi N phút, ẩn (`conhost --headless`). Chạy `--dry-run` trước để xem lệnh `schtasks`.

## Luật dùng

- Mỗi lúc một job nặng (render, TTS); xếp hàng bằng `run_after.ps1`.
- Dừng job theo đúng `-name` hoặc PID, không dò theo slug đề tài (30/11/2026: dò theo slug đã giết nhầm chuỗi giọng).
- Không sửa `.ps1` khi đang có job chạy bằng nó.
- Giữ ba file `.ps1` thuần ASCII: PowerShell 5.1 đọc file không có BOM theo ANSI.

Test: `python -m pytest tests/test_runners_ps1.py tests/test_runner_robustness.py` (tự bỏ qua khi máy không có `powershell`).

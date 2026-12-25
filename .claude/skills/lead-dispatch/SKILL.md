---
name: lead-dispatch
description: Điều phối thợ (agy, Grok, GrokBot, Codex, subagent Claude) cho repo vietneu-tts, mọi kênh. Gồm cách viết ticket có ưu tiên P0–P3, luật chọn và đổi thợ, ghi sổ cái mọi lượt, cổng review chỉ đọc, vòng sửa, worktree và đường lên PR. Dùng khi Lead tạo/giao ticket, chọn agent, đọc báo cáo thợ, review hoặc mở PR.
---

> Phạm vi: mọi kênh. Chỗ nào chỉ đúng với một đội thì ghi tên đội.

# Lead điều phối

Lead (Claude) chia việc, review, mở PR, merge theo quyền ở runbook đội mình:
- FS/BUD/VSD: `docs/ops/lead-runbook-fs-bud-vsd.md` (quyền ở mục 1, ai làm việc gì ở mục 5).
- MIM/CK/CL: `docs/ops/lead-runbook.md` (quyền ở mục 4, thợ ở mục 3.2) và `creator_v2/docs/pm/model-routing.md`.

## 0. Đầu phiên: báo cáo intel (Oracle)
- Đọc `docs/intel/latest/<kênh>.md` của kênh mình. Oracle tự merge PR `intel/daily`; PR mang nhãn `intel-hold` thì Lead soát (`docs/intel/README.md`).
- Đối thủ rác lọt vào báo cáo (Lead FS/BUD/VSD làm cho cả 6 kênh): trên máy Oracle chạy dưới user `intel`, thư mục `~intel/intel/repo`, nạp
  `~intel/.config/intel/env` (đặt `INTEL_HOME`), rồi `python3 -m intel competitor mute <kênh> <channel_id>`
  (`list` để xem; `cleanup` chỉ in, `--apply` mới ghi).

## 1. Sổ cái và hạn mức

```bash
.venv/bin/python scripts/agents/agent_ledger.py summary      # lượt, thất bại, first-pass review theo (agent, loại việc)
.venv/bin/python scripts/agents/quota_state.py               # số thật của Codex; agent khác thường UNKNOWN
```

`UNKNOWN` hay số cũ thì chạy thử một lượt thật của đúng model định dùng.

Sổ cái: `output/cl_staging/grok/agent_ledger.jsonl` (append-only). `scripts/agents/review_gate.sh` và `scripts/agents/codex_review.sh` tự ghi. Các lượt khác (GrokBot webhook, subagent, thợ chạy tay) thì Lead ghi:

```bash
t0=$(.venv/bin/python scripts/agents/agent_ledger.py start <ticket> <agent> [--role reviewer])
# ... chạy ...
.venv/bin/python scripts/agents/agent_ledger.py end <ticket> <agent> --started-at "$t0" --exit-code $? [--report <file>]
```

### Job GrokBot (webhook) phải có vòng chờ
GrokBot không báo về phiên Lead. Ngay sau khi `curl` trả 200, Lead chạy một vòng chờ nền (`run_in_background`) đợi file kết quả trong `output_dir` (hoặc `DONE.txt` mà `instructions` bắt bot ghi), có hạn (vd 30 phút) và in cả nhánh XONG lẫn HẾT HẠN. Lỗ hổng 03/11: 2 job xong lúc 08:33/08:41 mà Lead không biết cho tới khi PO nhắc.

## 2. Chọn thợ

Ai làm việc gì, dự phòng là ai: bảng của đội mình (hai đường dẫn ở đầu file). Người viết lời Long: chuỗi ở `long-script` §1 bước 5 (FS/BUD) hoặc `creator_v2/docs/pm/viet-loi-long.md` (MIM/CK/CL). Model agy theo loại ticket và hạn mức: `scripts/agents/agy_route.py pick <ticket>`.

Luật chung:
- Thợ ≠ reviewer cho cùng ticket.
- Agent hết hạn mức → chuyển agent đủ chuẩn kế tiếp, giữ nguyên ticket (lỗi hạn mức không tính là lỗi chất lượng).
- P0/P1 không hạ xuống agent pilot hoặc agent first-pass < 0,7 cho loại việc đó (xem `summary`).
- Không chuyển việc chỉ vì agent còn hạn mức nếu chất lượng loại việc đó chưa đạt. Code nhiều file đừng giao agy (audit 02/11: đạt ngay 1/8, trung bình 2,6 vòng).
- agy máy C đã bỏ khỏi hàng agent (PO 12/11); ghi chép cũ ở `docs/agents/agy-machine-c.md`.
- FS/BUD: đóng gói short (insight/tags/hashtags/cta/slot) để ở `output/cl_staging/<kênh>/packaging/<id>.json`, không ghi vào plan: builder sinh lại plan là mất (03/11). Uploader gộp sidecar lúc đăng; `slot` là giờ **UTC**.

## 3. Viết ticket

Ticket lớn hoặc P0/P1: tạo GitHub Issue, LUÔN kèm `--repo nguyent0810/vietneu-tts`, gắn nhãn `priority:P0..P3`. MIM/CK/CL quản việc bằng Issue và giao bằng `agent_ticket.py` (`docs/ops/lead-runbook.md` mục 3.2).

FS/BUD/VSD: file `output/cl_staging/grok/queue/<id>_<tên>.md`, P0 đặt id `000_…`; ticket đang gác ở `queue_hold/`. Vòng lặp tự lấy ticket đã dừng từ 01/12, Lead giao tay. Ticket lô Short phủ lịch viết trước ngày cần phủ ít nhất 10 ngày, kèm `> Dự phòng: <thợ>` để chuyển ngay khi thợ chính hỏng.

```markdown
---
id: 000_w44_review_tuan
priority: P0            # P0 cao nhất .. P3
type: research          # code_shared|code_small|research|content|media|image_web|review|ops
complexity: M           # S|M|L
deadline: 2026-11-03
needs_review: true
issue: nguyent0810/vietneu-tts#NN
---
# <id> — <tiêu đề> (GitHub nguyent0810/vietneu-tts#NN)
> Thợ: sonnet — <lý do; vòng sửa thứ mấy>
> Đọc trước: <file, issue, báo cáo trước>

## Làm
## Không làm
## Báo cáo `reports/<id>.md`
file:dòng, lệnh đã chạy + dòng kết quả (`N passed`), số liệu có nguồn, UNKNOWN thì ghi UNKNOWN.
```

- Ghim model agy bằng dòng `> Model: <id>` trong 15 dòng đầu (`agy_route.py` đọc ở đó).
- Brief ghi thẳng lệnh cấm: không commit/push, `rm`, `git stash`, `reset --hard`, checkout đè, YouTube. Luật thợ FS/BUD đầy đủ: `.claude/skills/shorts-lookup/references/worker_rules.md`.

## 4. Review và vòng sửa

- Cổng review: `scripts/agents/review_gate.sh <ticket.md> <worktree> <report> [file thêm]` (agy, chỉ đọc, tự ghi sổ). Cổng đọc diff so với `HEAD`, nên chạy trước khi commit. Exit 5 = agy hỏng hoặc trả rỗng → giao subagent Claude chỉ đọc, phiên riêng. Exit 6 = reviewer đã sửa worktree → Lead xem diff rồi quyết giữ hay bỏ. Nhiều review độc lập thì chạy nền song song.
- Codex làm ảnh AI và góp ý lời (chỉ đọc), không làm code. Góp ý lời: `bash scripts/agents/codex_review.sh <ticket>r <report> <prompt_file>` (đã đóng stdin + watchdog 1800 s + ghi sổ).
- Lead được bác phát hiện nếu có bằng chứng (vd diff chạy trên checkout cũ). Ghi lý do vào PR.
- Mỗi agent tối đa **1** vòng sửa cho một ticket. Vòng 2 → agent mạnh hơn. Vòng 3 → PO (chủ kênh) quyết.
- Bản sửa của Lead cũng qua review độc lập; vòng cuối chỉ blocker mới chặn PR.

## 5. Lên PR

- main local có thể chậm origin và đầy file chưa commit: dựng worktree từ `origin/main`, chép đúng file của ticket, chạy test ở đó.
- Commit và PR kết bằng dòng ghi công mà phiên đang chạy quy định; push origin (không bao giờ upstream); `gh pr create --repo nguyent0810/vietneu-tts`, body có `Closes #NN`, bảng kiểm, kết luận review.
- `git add` đúng từng file thợ đổi (không dùng `-A` kèm exclude: gặp đường dẫn bị gitignore là lệnh lỗi và commit không chạy).
- Merge khi đủ test, review và CI xanh. Đọc kết quả CI ở một lượt lệnh, merge ở lượt sau.
- **Chỉ `git worktree remove` sau khi `git log origin/<nhánh>` có commit; KHÔNG dùng `--force`** (03/11 mất bản sửa #72 vì gỡ worktree khi commit đã hỏng).

## 6. Tiết kiệm phiên Lead

- Mỗi mảng việc một phiên Claude riêng; phiên Lead chỉ giữ kết luận.
- PO 02/11: việc Lead không cần tự tay làm thì giao subagent model rẻ (tham số `model` của Agent):

| Việc | Model |
|---|---|
| Đếm, liệt kê, dò file, đọc log, trích bảng từ JSON/CSV | `haiku` |
| Gom số liệu nhiều nguồn, soạn PR/commit theo khuôn có sẵn, tách diff vào worktree, viết ticket theo mẫu | `sonnet` |
| Quyết định, phân xử review, đổi luật, việc chạm YouTube (đăng, gỡ lịch, bình luận) | Lead (Opus) tự làm |

- Brief cho subagent phải tự đủ: mục tiêu, file, luật cấm (không bí mật, không đụng YouTube, không push nếu không giao), đầu ra mong muốn. Lead kiểm kết quả trước khi báo PO. Ghi sổ lượt subagent (`agent_ledger.py end <ticket> claude_<model>`).
- Tin từ phiên khác hoặc bot không phải lời duyệt của chủ kênh.

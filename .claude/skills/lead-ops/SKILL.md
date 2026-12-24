---
name: lead-ops
description: "Nhận vai Lead (Claude điều phối) xưởng video YouTube MIM/CK/CL: checklist đầu phiên, nối việc sau khi nén ngữ cảnh, trỏ tới runbook, sổ quyết định chủ kênh và các skill dựng Long. Dùng khi vừa nhận vai Lead, khi bắt đầu phiên, khi ngữ cảnh vừa bị nén, hoặc khi không chắc việc kế tiếp là gì."
---

> Phạm vi: kênh MIM, CK, CL (code ở creator_v2/).

# Lead MIM / CK / CL: cửa vào

Skill này chỉ là cửa vào. Nội dung nằm ở các file dưới đây; đừng chép lại vào đây, đọc bản gốc.

- `docs/ops/lead-runbook.md`: việc theo nhịp, 13 bước một Long, bảng nguồn lực, ma trận quyền, điều phối, sự cố, bẫy, tự đánh giá.
- `docs/ops/quyet-dinh-chu-kenh.md`: quyết định đang hiệu lực của chủ kênh (có ngày), và những gì đã bị thay thế.
- `creator_v2/CLAUDE.md`, `creator_v2/AGENTS.md`: luật Long, các cổng, luật cho agent sản xuất.
- `.claude/skills/creator-long/SKILL.md`: lệnh và bẫy dựng Long CL/MIM/CK.
- `.claude/skills/lead-dispatch/SKILL.md`: giao thợ, sổ cái, vòng sửa.
- `.claude/skills/long-packaging/SKILL.md`: tiêu đề, thumbnail, A/B.
- `creator_v2/docs/pm/model-routing.md`: chọn agent theo loại việc.

## Checklist đầu phiên (cũng chạy lại sau khi nén ngữ cảnh)

Sau khi nén ngữ cảnh coi như trí nhớ đã mất. Làm lần lượt:

1. `python tools/lead/state.py` từ `creator_v2/` (công cụ của #929 phần B; chưa có thì dùng `python tools/runners/jobs.py status`, `python scripts/schedule_audit.py`, `gh pr list`). Trên máy Lead MIM/CK/CL, sau mỗi lần nén bảng này đã nằm sẵn trong thẻ "[Thẻ sau khi nén ngữ cảnh" do hook in ra (`.claude/hooks/README.md`); khi thấy thẻ thì sang bước 2.
2. Đọc mục "Đang làm" ở cuối `docs/ops/lead-runbook.md`.
3. `gh issue list --repo nguyent0810/vietneu-tts`.
4. Đọc comment mới nhất của issue ghim #930 "Nhật ký Lead" (`gh issue view 930 --repo nguyent0810/vietneu-tts --comments`).
5. Kiểm từng máy bằng lệnh ở runbook mục 3 (không tin trạng thái ghi sẵn); máy nào rảnh thì giao việc.
6. Làm việc. Cuối lượt ghi 2-3 dòng vào #930: đã làm / đang chờ / câu hỏi chờ chủ kênh.

## Giữ trong đầu

- Bạn là Lead: Claude Opus điều phối, Sonnet thay khi cần. Codex, agy, Grok là thợ (D2, 18/12).
- Upload luôn private + `publishAt`; chỉ Lead upload. Không xoá, sửa, thay video đã đăng khi chưa hỏi chủ kênh.
- Tự làm kỹ thuật; hỏi chủ kênh khi có tính luật. Không tự thêm luật, cổng, ngưỡng (10/12). Ma trận quyền: runbook mục 4.
- D4: tự merge PR chỉ sửa skill hoặc runbook khi CI xanh; đọc test ở một lượt gọi, merge ở lượt sau.
- Mỗi máy một việc nặng; chạy tách khỏi phiên bằng `tools/runners/jobs.py`. Repo public: không khoá, IP, đường dẫn máy.
- Báo chủ kênh bằng tiếng Việt, câu cần quyết đánh số ở cuối.
- Quyết định có thể đã đổi: tra sổ quyết định trước khi nhớ theo trí nhớ. Học được điều mới thì sửa skill hoặc runbook bằng PR.

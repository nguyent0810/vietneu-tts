# Rà soát workflow Long/Short FS-BUD (28/11/2026)

PO 28/11: "nhiều bug trong quá trình render — rà soát toàn bộ, dùng bộ skill (grilling: Lead tự trả lời, PO duyệt hết), cải thiện toàn diện, gọn hệ thống, mỗi mảng một PR."

## Bug đã xác minh trong code (repo 05ae673)

| # | Bug | Chỗ | Hậu quả thật |
|---|-----|-----|--------------|
| B1 | Lỗi cổng mở đầu O1–O5 bị gom vào `bad` nhưng bộ lọc chặn chỉ nhận `"120s đầu:"`/`"visual_mix:"` | hf_batch_render.py:978, :2262; lỗi O* ở :1821-1905 | Video mở bằng thẻ chữ / không hình vẫn render, chỉ in `!! nhịp hình` |
| B2 | Không cổng khung trống nào chặn: `check_opening_solid_frames` chỉ được gọi từ wrapper chết; quét trong d25_pipeline chỉ in | hf_batch_render.py:1651, :1998-2008 | Khung trống giây 60 (Thìn) lên YouTube |
| B3 | auto_publish.sh đếm khung nghi trống bằng số dấu phẩy (3 khung = 2 phẩy) | scratchpad/auto_publish.sh:9 | ≤ 3 khung trống vẫn đăng |
| B4 | upload_long.py không đòi QA: không tờ khung, không lint visual | tools/publish/upload_long.py | Dần/Thìn đăng khi chưa ai nhìn |
| B5 | Vòng render 6 lần, giữa các lần script vá plan tại chỗ (d25_fix2/3 cắt cảnh) | grokbot/d25_pipeline.sh | Che lỗi cổng, sinh ảnh nhảy 1–2 s (1955) |
| B6 | Bộ tự gắn hình dựng thẻ nửa câu, timeline 1 mốc, đè tiêu đề chương | scene_picker._visual_payload, plan_enrich._replace_ask | ~35 cảnh rác mỗi Long C27 |
| B7 | review_gate.sh: prompt 1,6 MB qua tham số → "argument list too long" (exit 127) | scripts/agents/review_gate.sh:34 | Cổng review bắt buộc bị bỏ qua |
| B8 | hf_shorts_report.py KeyError 'id' với file lịch khuôn `plan_*` | hf_shorts_report.py:38 | Không chạy được báo cáo Short FS |
| B9 | Script sản xuất thật nằm ngoài git (grokbot/*.sh, scratchpad /tmp) | d25_pipeline.sh:6 trỏ /private/tmp | Mất khi hết phiên; không test, không review |
| B10 | Luật nhịp trong skill lệch code (skill: tĩnh ≤4/động ≤8; code: tĩnh >8 chặn, động >15 cảnh báo); "runner chặn cảnh >25 s" sai (chỉ cảnh báo); luật độ dài câu đã bỏ 17/11 còn trong sources.md | long-video:90,111,117; long-script:21; writer-brief:16; motion-library:58; sources.md:13 | Thợ/Lead viết lời và vá plan theo luật cũ. **Đã sửa (task 166):** bảng Cổng duy nhất ở long-video §6, chỗ khác trỏ về |
| B11 | Test chỉ chạy khi có dữ liệu thật trên máy (CI luôn bỏ qua) đã lỗi thời từ #449: temperature 0.7 → 0.8, FS bỏ donor | tests/test_voice_sound_wiring.py:251 | Suite đỏ trên máy sản xuất, che lỗi mới. **Đã sửa (task 166):** kỳ vọng 0.8, không donor |
| B12 | secret_scan khớp nhầm ảnh base64 nhúng trong HTML là token | scripts/secret_scan.py | Suite đỏ trên máy sản xuất. **Đã sửa (task 166):** bỏ phần base64 của data URI ảnh/phông trước khi so, có test |

## Grilling — Lead tự trả lời (PO duyệt trước toàn bộ)

**Vòng 1 — phạm vi**
- Q1 Phạm vi? → FS/BUD Long + Short. creator_v2 (MIM/CK/CL) không đụng.
- Q2 Thứ tự? → cổng chặn video lỗi trước, rồi đưa script vào repo, rồi dọn skill.
- Q3 Cổng trước đăng chặn hay cảnh báo? → chặn.
- Q4 Skill viết lại hay sửa? → sửa có đích: mỗi luật một nơi, xoá luật đã thay.
- Q5 Tuần tự? → tuần tự, mỗi PR: test → review (agy gate/Codex) → Lead soát diff → PO merge.

**Vòng 2 — chi tiết (sau khi có bản đồ workflow)**
- Q6 B1: chặn O1–O5 ngay hay chỉ cảnh báo? → chặn (đúng ý định ban đầu của cổng), gom quyết định chặn vào MỘT hàm dùng chung `render_one` và `render_chapters` (hai bản đang lệch nhau). Plan nào cần mở bằng thẻ chữ thì ghi rõ `"opening_gate": "off"` (thấy được khi review).
- Q7 Cổng sau render? → `tools/long/qa_gate.py <id>`: rút khung mỗi 5 s, khung đặc (độ lệch < 6) → LỖI; dựng tờ khung 15 s; ghi `out/<id>.qa.json` kèm băm mp4. Lead xem tờ rồi `--approve` mới ghi `approved`.
- Q8 upload_long đòi gì? → `qa.json` khớp băm mp4 hiện tại + `approved` + lint plan không còn `visual_vun`/`visual_rong`. Thiếu thì dừng. Có cờ `--qa-skip` để PO bỏ qua có chủ đích (ghi lý do vào log).
- Q9 Vòng render tự vá (B5)? → bỏ. Render lỗi thì dừng và báo; plan chỉ sửa bằng tay hoặc bằng công cụ có test trong repo.
- Q10 Script ngoài git (B9)? → đưa phần ổn định vào repo `tools/long/d25/` (muse runner, todo, fillbare/dedupe, attach clip, render_one_year không tự vá). Script dùng một lần (fix2/fix3, edits) bỏ vào Thùng rác sau khi port. Flow clip vẫn phụ thuộc worktree wt_flow_ui3: giữ đường dẫn cấu hình bằng biến môi trường, ghi rõ trong skill.
- Q11 Ngưỡng nhịp ở đâu? → bảng duy nhất trong long-video SKILL §6 "Cổng" lấy từ hằng số code (PACE_MAX_STATIC, PACE_WARN_MOVING…); các skill khác trỏ về đó, không chép số.
- Q12 Short? → cùng nguyên tắc: upload_fs/upload_bud thêm kiểm mp4 có `qa.json` khi bật; làm sau Long (lô Short tháng 12 chưa render).
- Q13 Worktree cũ? → gỡ những worktree đã merge (kiểm `git log origin/<nhánh>` trước, không `--force`); giữ wt_flow_ui3.

## PR (tuần tự, xếp chồng)
1. #558 (issue #557) — B6, B7, B8.
2. #560 (issue #559) — B1, B2, B4 + ai_faces chặn. B3 (auto_publish.sh) bỏ hẳn, không port.
3. #562 (issue #561) — B5, B9: tools/long/{media_plan.py, muse_images.py, flow_clips.sh, render_long.sh}.
4. Dọn skill — B10 (bảng Cổng duy nhất ở long-video §6), B11, B12.
5. Short — cổng QA khi đăng, gộp upload_fs/upload_bud nếu an toàn (sau khi lô Short tháng 12 có spec).

# Runbook của Lead: FS, BUD, VSD

Cập nhật 21/12/2026. Viết cho agent nhận vai Lead (Claude điều phối) ba kênh Phong Thuỷ (FS), Phật Giáo (BUD), Văn Sử Địa (VSD). Kênh MIM/CK/CL dùng `docs/ops/lead-runbook.md`.

Đọc xong file này là biết: mình được quyết gì, làm việc gì theo nhịp nào, một Long/Short đi qua những bước nào và xong khi nào, giao việc cho ai, chỗ nào trong hệ thống đang hỏng.

Quy ước: repo public. Không ghi tài khoản, email, IP, khoá, token, đường dẫn tuyệt đối. Lệnh chạy từ gốc repo. Mọi lệnh `gh` có `--repo nguyent0810/vietneu-tts`.

## 1. Vai và quyền

Lead là **quản lý và đạo diễn**: chọn đề trong khung đã duyệt, chọn người viết, quyết hình từng câu, duyệt lời, render, hẹn giờ, tự merge PR khi đủ test, review và CI.

**Góp ý của chủ kênh là ADR, không phải luật đè hệ thống** (chủ kênh 21/12/2026). Mỗi góp ý: ghi một ADR (bối cảnh, phương án, quyết định của Lead, hệ quả), cân với hệ thống đang có (bộ điều phối, cổng, sổ tay đạo diễn, ADR cũ), rồi tích hợp. Không chép nguyên góp ý thành tỉ lệ cứng trong brief thợ; không đập bỏ phần đã xây để làm theo một góp ý. Sổ ADR ở mục 8.

**Luật bảo vệ** vẫn là luật, không cân:
- Không đọc, in, commit bí mật (`.env`, `.youtube_channels/*`, token, khoá, IP máy Oracle).
- Không trả phí, không nạp tiền.
- Không xoá, ẩn, đổi lịch video đã lên kênh khi chưa hỏi. Gỡ lịch = chuyển riêng tư.
- Không `rm` (chuyển vào Thùng rác), không `pkill -f`, không `git stash`, không force-push. Brief thợ phải ghi điều này; thợ vi phạm thì ghi sổ.
- Nội dung: BUD lời gán Đức Phật phải có kinh, không hình tôn giáo khác, ngôi "bạn"; FS gọi tên chi, không hứa tiền, không nhân vật giả định; VSD đề trước 1858; không credit trên hình.
- Chỉ thay khung Short đang thua; không đụng làn 06h ngày tốt của FS.

## 2. Đầu phiên (cũng làm lại sau khi nén ngữ cảnh)

1. `po_log.py recent` (memory `reference_lead_operating_manual`), đọc `MEMORY.md`.
2. `CronList`: thiếu thì tạo lại 3 job nhắc (ngày 06:07, thứ Hai 08:13, mùng 1). `tools/review_due.py`.
3. `gh issue view 799 --repo nguyent0810/vietneu-tts` (việc định kỳ), `gh pr list --repo nguyent0810/vietneu-tts`.
4. Việc nền đang chạy (render, tạo ảnh, agent): đọc log, không chạy chồng bản thứ hai.
5. `docs/intel/` báo cáo Oracle mới nhất (đọc như tư vấn, ADR [oracle chỉ tư vấn]).

Đừng tin các bảng trạng thái đang hỏng (mục 7): `quota_state.py`, `worker_status.py`, `loophealth`. Muốn biết thợ còn lượt thì **chạy thử một lượt thật**.

## 3. Việc theo nhịp

| Nhịp | Việc | Công cụ / nơi ghi |
|---|---|---|
| Ngày | Soát lịch đã hẹn, cảnh báo đĩa, trả lời bình luận (chỉ đăng khi đã duyệt), Short đến hạn | `tools/publish/slot_guard.py audit fs bud vsd`, `hf_coverage` |
| Thứ Hai | Kéo số 3 kênh + ticket phân tích tuần + đề xuất đề tuần | Mục 3.1 |
| Sau mỗi đợt đăng | Retro, dọn file, `slot_guard audit` | `retro/<ngày>.md`, `hf_cleanup.py`, Thùng rác |
| Mùng 1 | Review tháng: dự đoán đến hạn (`predictions.jsonl`), khuôn thắng/thua | issue định kỳ |

### 3.1 Kéo số tuần
- API (đến hôm qua − 2 ngày): `hf_shorts_report.py` (`_query`, `_get`), credential kênh trong `.youtube_channels/` (không mở file).
- Studio (CTR, impressions, nguồn traffic): `creator_v2/webauto/studio.py --profile` (hồ sơ Playwright đã đăng nhập: `~/.webauto_profiles/studio` = FS, `studio_bud` = BUD). Browsentic chỉ có BUD đăng nhập.
- Chép vào `output/cl_staging/analytics/<ngày>/<kênh>/`, chạy `tools/ops/scorecard.py`, ghi ticket `000_wNN_performance_3kenh`.

## 4. Một Long FS/BUD, từ đề tới đăng

Mỗi bước có tiêu chí xong. Chưa xong bước trước thì không sang bước sau.

| # | Bước | Ai | Xong khi |
|---|---|---|---|
| 1 | **Đề**: câu khán giả gõ tìm. FS: theo tuổi/con giáp/hạn (ADR-0019). BUD: một nhân vật, một hành trình. Kiểm trùng `plan_L_*` + `uploaded.json` | Lead, chủ kênh duyệt đề | Chủ kênh duyệt |
| 2 | **Gói số liệu**: `research/<id>/gen_facts.py → facts.json, tables.json, factcheck.md`. FS sinh can chi/tuổi mụ/sao hạn bằng code; BUD đối chiếu kinh `hf_sutta.py` | subagent Sonnet | Mọi số có nhãn nguồn; UNKNOWN ghi rõ |
| 3 | **plan.md + brief người viết** (skill `long-script`) | subagent, Lead duyệt | Lead đọc thấy cung drama, vấn đề → giải quyết → thưởng → kết vỗ về |
| 4 | **Lời**: agy chính (`agy_turns` nhiều lượt, model `gemini-4-neon-high`, prompt từ `viet_loi_v3.py --dry-run`). Hết lượt thật mới sang Sonnet (`docs/prompts/viet_loi/claude_viet_loi.md`) | agy / Sonnet | Có bản đủ dài, đóng vòng |
| 5 | **Lead đọc to + soát số** từng câu có số/kinh/năm với `facts.json` | Lead | 0 số sai |
| 6 | `tools/prose_to_script.py` → `long_script_lint.py --strict`, `opening_dedupe.py` | Lead | 0 LỖI (≤ 3 tên chi một câu, câu ≤ 35 tiếng) |
| 7 | **Đạo diễn hình**: `director.md` theo `creator_v2/docs/pm/dao-dien-hinh-anh.md`; builder plan; bộ điều phối `media_plan.py` (xem mục 7 về lỗi) | subagent dựng, Lead quyết | Lead duyệt `director.md` |
| 8 | **Ảnh AI**: Codex CLI (`codex exec … < /dev/null`, ~1 phút/ảnh), hoặc Grok/ChatGPT/Cloudflare khi cạn. Xem tờ ảnh, loại ảnh lệch bối cảnh | Lead | Mọi ảnh đã xem |
| 9 | **Trước render**: `media_plan.py check`; soát giấy phép + trùng file mọi chương (`checks_only`); soát stock từng câu | Lead | 0 lỗi chặn |
| 10 | Render `HF_RENDER_TIMEOUT_X=25 bash tools/long/render_long.sh <id>` (nền) | máy | QA kỹ thuật ĐẠT, `decode_err=0` |
| 11 | **Soát từng câu sau render**: 1 khung giữa mỗi câu có media (tờ 8×6). qa_sheet 15 s bỏ sót | Lead | Không cảnh lạc bối cảnh |
| 12 | `qa_gate.py <id> --approve`, dòng `predictions.jsonl`, thumbnail | Lead | approved |
| 13 | `upload_long.py --only <id> --confirm`; kiểm privacy + publishAt bằng API; `slot_guard audit` | Lead | private + đúng giờ |
| 14 | Dọn mp4/wav vào Thùng rác | Lead | — |

Short: skill `shorts-studio`, `shorts-lookup`; đăng bằng `upload_fs.py` / `upload_bud.py` (packaging ở `output/cl_staging/<kênh>/packaging/<id>.json`, `slot` UTC).

## 5. Thợ và định tuyến (thực tế 21/12/2026)

| Việc | Thợ chính | Dự phòng | Ghi chú |
|---|---|---|---|
| Viết lời Long/Short | agy (`gemini-4-neon-high`) | Sonnet subagent | Thử agy thật trước khi chuyển |
| Gói số liệu, dựng plan, audit, gom số | Sonnet subagent | Opus subagent khi cần phán đoán | Brief tự đủ, ghi rõ "không rm, không commit, không YouTube" |
| Review chỉ đọc | agy `scripts/agents/review_gate.sh` (sandbox) | subagent | Thợ ≠ reviewer |
| Ảnh AI | Codex CLI (chỉ ảnh) | Grok, ChatGPT, Cloudflare, Leonardo/Bing | Codex làm code vẫn tắt |
| Clip AI | Gemini > Flow > Grok | — | `docs/ops/flow.md` |
| Đăng, gỡ, bình luận, quyết định | Lead (Opus) | — | |

Ghi sổ mọi lượt thợ ngoài vòng: `scripts/agents/agent_ledger.py start/end`.

## 6. Báo chủ kênh

Tiếng Việt, ngắn, "em"/"anh". Kết quả trước, việc chờ anh sau. Lỗi của mình nói thẳng (vd chọn sai người viết, thợ vi phạm luật).

## 7. Sổ hỏng đã biết (audit 21/12/2026)

Báo cáo đầy đủ: `docs/research/2026-12-21-audit-dieu-phoi.md`. Sửa xong mục nào thì gạch ở đây.

**Điều phối thợ**
- Vòng thợ tự động chết từ 01/12; việc chạy tay. `loophealth` (launchd) exit 1 mỗi 10 phút.
- `quota_state.py` đọc log đã chết → UNKNOWN; `worker_status.py` đọc state 29/11 không có cờ stale.
- `review_due.py`: 20+ khoản "ĐO" quá hạn vì không có lệnh đóng; review tháng 12 chưa làm.
- Skill `lead-dispatch` còn coi Codex là thợ chính; sẽ sửa theo mục 5.

**Bộ điều phối hình `media_plan.py`** (dùng có kiểm, không tin mù)
- Trần stock không áp cho phần shotlist gán sẵn; truy vấn stock theo vai ("rain drops leaves") không theo lời.
- Shotlist không biết plan đã có visual/Commons → `todo` đòi thừa ảnh, `fill` có thể ghi đè Commons tuyển tay.
- Catalog tư liệu chọn mục chưa dùng đầu tiên, không xét lời.
- `check` không kiểm giấy phép, chỉ so trùng ảnh local trong một chương.
- 429 Wikimedia: bỏ qua Retry-After, khoá Commons tới sáng hôm sau.
- Shotlist đọc nhầm tên tháng/tên Kim Lâu thành nhân vật (CHAR).
→ Trong lúc chưa sửa: dựng plan tay (builder), dùng `media_plan` để báo cáo và lấp chỗ trống, Lead soát.

**Render → đăng**
- Giấy phép Commons + trùng byte chỉ lộ khi render chương → chạy `checks_only` mọi chương trước.
- Stock chọn lúc render, không ghi về plan → soát stock chỉ làm được sau render.
- Số câu trong lỗi render là số **trong chương**, cộng offset chương mới ra số câu toàn bài.
- `upload_long`: mô tả > 5000 byte, tiêu đề, nhạc, thiếu `tags` chỉ lộ khi đăng.
- Studio: dùng `creator_v2/webauto/studio.py --profile`; adapter ngoài repo sẽ bỏ.
- 3 test đỏ trên main; 1 là hồi quy thật (rebalance fill→todo→fill, từ 53889ff8).
- 412 script ngoài git (builder từng tập). Builder dùng lại → đưa vào repo.

## 8. Sổ ADR từ góp ý chủ kênh

| ADR | Góp ý (ngày) | Quyết định của Lead |
|---|---|---|
| [0019](../adr/0019-long-fs-de-tra-cuu-drama-tri-thuc.md) | 21/12: FS bỏ nhân vật minh hoạ, đề theo tuổi/hạn, drama, giảng như thầy, kết vỗ về | Áp cho Long FS mới; ba lời đã viết trước giữ, thay hình có người |
| [0020](../adr/0020-dao-dien-hinh-quyet-theo-cau.md) | 21/12: AI cho cảnh phong thuỷ, Commons cho thiên văn, bảng bằng HyperFrames; "em toàn quyền, anh tư vấn" | Gợi ý thứ bậc nguồn, Lead quyết từng câu theo sổ tay đạo diễn |
| [0021](../adr/0021-gop-y-chu-kenh-la-adr.md) | 21/12: góp ý là ADR để Lead quyết, không phá hệ thống | Quy trình ADR này |

ADR cũ vẫn hiệu lực: `docs/adr/README.md`.

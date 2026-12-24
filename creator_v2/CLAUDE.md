# creator_v2 (yt-factory)

Xưởng dựng video YouTube cho kênh CL ("Into The Killer's Mind"), MIM (Mind in the Machine) và CK (Biểu Đồ Biết Nói). Chủ kênh đọc tiếng Việt.

> Chỗ nào lệch với `docs/ops/quyet-dinh-chu-kenh.md` thì sổ quyết định thắng.

Code này chuyển từ repo `Youtube_Creator_V2` sang ngày 03/11/2026 (issue #100). Mọi đường dẫn trong file này tính từ thư mục `creator_v2/`: chạy lệnh từ đây.

## Luật không được phá

- **Cải thiện là thêm vào hệ thống đang chạy tốt, không thay nó.** Sáu Long đã đăng (yakuza, mafia, shanghai, ripper, kowloon, golden) là chuẩn. Trước khi đổi cách làm, dựng thử một chương và so với chương tương ứng của `golden`.
- **Đăng và hẹn lịch chỉ theo lệnh đứng của chủ kênh** (sổ quyết định mục 1 và 5; bảng quyền ở `docs/ops/lead-runbook.md` mục 4). Ngoài các lệnh đó thì hỏi trước: đăng công khai ngay, xoá video, sửa hay thay video đã đăng, gỡ lịch. Luôn upload private kèm `publishAt`. Chỉ Lead (Claude điều phối) được upload; agent sản xuất không bao giờ upload (`AGENTS.md`).
- **Số Long làm mỗi ngày không rào bằng luật:** nhiều hay ít tùy tình hình (chủ kênh 23/12/2026: "ko rào luật, làm nhiều long hay ít mỗi ngày tùy tình hình"). Tri thức để cân nhắc, không phải hạn mức: YouTube coi nội dung sản xuất hàng loạt theo khuôn là spam (`motion/long/RESEARCH-million-views.md`). Long dựng xong, qua cổng và QA khung hình thì Lead tự chọn giờ và hẹn lịch, không chờ chủ kênh duyệt (22/11/2026). Hết đề thì Lead tự nghiên cứu đề kế tiếp và làm tiếp, không chờ duyệt (28/11/2026). Chi tiết ở mục 1 của sổ quyết định. Kịch bản do Lead duyệt (chủ kênh 11/11/2026: "OK đổi để nhanh hơn").
- Chỉ dùng tư liệu tự do (`motion/long/SOURCES.md`). Không clip phim, không bịa lời trích THẬT (thoại phỏng dựng có nhãn cho nhân vật lịch sử đã mất được phép từ 16/11, storytelling-guide §14 mục 7).
- **Ảnh AI phỏng tác nhân vật rõ mặt được phép từ 17/11/2026** (chủ kênh: "cho phép phỏng tác hình ảnh nhân vật rõ mặt dựa theo tư liệu để làm cho video sinh động, nghệ thuật hơn, bỏ rule không rõ mặt người"). Làm theo storytelling-guide **§15**: mặt và cảnh dựa trên tư liệu có nguồn, phong cách tranh rõ ràng, nhãn PHỎNG DỰNG trên hình, khai nội dung tổng hợp khi đăng. Người còn sống vẫn không có ảnh AI rõ mặt. Ảnh/clip AI minh họa chung (tag `minh_hoa_chung`, kho `library/tools/assets.py`, #198) dùng như cũ.
- Không in bí mật (token, khóa API) ra màn hình hay vào file.

## Quy trình một Long (đủ cả 8 bước, không bước nào tự bỏ)

Lệnh chính xác từ cảnh đến hẹn giờ, bẫy đã gặp và mẫu brief cho agent: skill `.claude/skills/creator-long/SKILL.md` (kiến thức tra cứu, không thêm luật).

> Bước 1 (chọn đề): đọc thêm báo cáo intel chung của 6 kênh — `docs/intel/latest/<cl|mim|ck>.md` và `docs/intel/agent/<kênh>.md` (khi có) ở gốc repo (cách đọc: `docs/ops/intel.md`).

1. **Chọn đề tài**: viết `data/long/<topic>/plan.md` (vì sao đề tài này, cold open, các vòng lặp mở). Trước khi dựng, chạy `python scripts/plan_sources.py <topic> --write`; plan chỉ do model mạnh viết (không giao Gemini Flash), số ảnh đếm bằng API Commons (#291). Lead tự viết plan và làm tiếp, không chờ chủ kênh duyệt (22/11 và 28/11/2026, mục 1 của sổ quyết định); đổi một đề chủ kênh đã duyệt thì hỏi (18/12/2026, mục 2).
2. **Tư liệu trước, chữ sau**: `motion/long/research_long.py` và `media_search.py` → `output/long/<topic>/research.json`, soi contact sheet. Không để thiếu ảnh chặn một đề: tìm cả phim PD và clip stock hợp tâm trạng, đếm ảnh lịch sử, phim PD và stock cùng nhau (18/12/2026, mục 4 của sổ quyết định).
3. **Kịch bản** `script.md`: viết lời theo [docs/pm/viet-loi-long.md](docs/pm/viet-loi-long.md) (từ 12/12/2026): gói dữ kiện trước, agy Gemini viết văn xuôi từ giọng mẫu kênh ở thư mục riêng, Lead đọc to duyệt, máy soát sau; lời giao không chứa số chữ, ngưỡng hay tên cổng. Độ dài theo câu chuyện, `floor.py` chỉ giữ sàn tối thiểu ở khâu máy soát. Luật cũ: `docs/pm/archive/luat-viet-loi-cu-2026-12.md` (không còn áp dụng cho người viết).
   - **Lượt đạo diễn hình ảnh (3a, chủ kênh duyệt ở #734):** sau khi Lead duyệt kịch bản và trước khi viết cảnh, một lượt đạo diễn theo `docs/pm/dao-dien-hinh-anh.md` đọc cả bài và ghi `data/long/<topic>/director.md` (ghi chú từng chương); người viết cảnh áp dụng, được phản biện bằng lý do. Đây là phán đoán theo nội dung, không phải hạn mức.
4. **Cảnh viết tay** trong `gen_scenes.py` (+ `gen_scenes2.py`), theo mẫu `data/long/golden/`: mỗi câu gắn với ảnh, bản đồ, hồ sơ, biểu đồ, sketch hoặc b-roll. `scenes_from.py` chỉ cho ra bộ khung nháp (`"auto": true`), không phải cảnh.
5. **Giọng**: `build_long.py <topic> takes 3` → `stt_takes.py` → `pick` → `tts`.
6. **`html`**, rồi `render`, rồi `final`. Không có vòng render nháp: QA trên bản final (09/10/2026, mục 6 của sổ quyết định).
7. **QA bằng mắt** trên contact sheet từng chương. Sửa, render lại chương hỏng.
8. **Hẹn lịch**: Long qua cổng và QA khung hình thì Lead tự chọn giờ và hẹn lịch ngay, không chờ chủ kênh xem (22/11/2026, mục 1 của sổ quyết định). Ghi `"approved": "<ngày> — <lời duyệt>"` vào spec (lời duyệt: quyết định đứng 22/11 của chủ kênh) rồi mới chạy `publish_long.py`. Luôn upload private kèm `publishAt`.

## Các cổng tự động (đừng tắt, đừng lách)

- `motion/long/floor.py`: sàn sản xuất. Từ chối `render`, `final`, `publish` khi kịch bản dưới 5.000 âm tiết, dưới 40 ảnh (đếm mọi ảnh tĩnh khác nhau, không phân biệt nguồn: tư liệu, stock, AI), dưới 30 cảnh b-roll (clip phim PD, stock, Flow; không cộng vào 40 ảnh), dưới 14 loại cảnh, kinetic trên 38% / chữ nền trống trên 12% cho Long legacy, hoặc còn cảnh `auto`. Sàn âm tiết, ảnh, b-roll và loại cảnh chỉ áp cho CL; MIM và CK đo chữ nền trống theo giây. Ngưỡng lấy từ sáu Long đã đăng. **Bị chặn nghĩa là video chưa đạt, không phải cổng sai**: bổ sung tư liệu và kịch bản, đừng hạ ngưỡng.
- **Ngân sách chữ & lặp ảnh (076):** Long mới theo `_legacy_topics.json` (#275) dùng `tools/visual_mix.py`: chữ >12% giây cảnh báo, >15% lỗi; `spec.text_budget_reason` hạ lỗi chữ thành cảnh báo. Kinetic/slam/quote/question/glass là thẻ chữ toàn màn hình kể cả có ảnh/clip nền; date/counter chỉ tính khi nền trống. Chữ khoá overlay trên cảnh ảnh/clip, thẻ chương, bảng tra và đồ hoạ dữ liệu không tính. Ảnh tĩnh >4 lượt cảnh báo, >6 lỗi, crop/camera/layout không đổi danh tính; style #258 tách danh tính. <4 file ảnh khác nhau/phút chỉ cảnh báo. Long cũ/Short chỉ in số của cổng mới; bước `html` in bảng phân bố, ghi rõ khi ước thời lượng. Không đổi cổng 120s đầu.
- Thiếu hình: tham khảo 8 bậc **clip có phép/PD → AI phỏng tác (§15) → ảnh pano/camera/parallax → đồ hoạ dữ liệu → map/timeline/org → vật thể tư liệu → style #258 → minh hoạ chung**; kiểm kê tư liệu trước khi viết cảnh. Xem `docs/pm/storytelling-guide.md`, mục Ngân sách chữ & lặp ảnh.
- `motion/variety.py audit`: nhạc nền và look phải khác ba video gần nhất.
- `motion/long/lint_html.py`, `craft.py`: lỗi con dấu, tiêu đề thẻ, clip HDR.

## Sự cố 11/10/2026 (lý do có file này)

Một phiên được nhờ "cải thiện" đã dựng bốn Long (escobar, capone, bulger, namcam) trong 100 phút: bỏ bước tư liệu, kịch bản 1.300–2.100 âm tiết (7–11 phút), 94% cảnh là bốn từ đầu câu trên nền đen, rồi đặt lịch public cả bốn. Chủ kênh phải gỡ lịch và làm lại. Tự động hóa việc viết cảnh là mục tiêu đúng, nhưng đầu ra phải qua được `floor.py` và QA khung hình của Lead trước khi thành video.

## Quản lý việc: GitHub Issues (từ 29/10/2026)

GitHub Issues của `nguyent0810/vietneu-tts` là nơi quản lý việc duy nhất (chủ kênh quyết định 29/10; từ 03/11 dùng chung repo này). Không dựng hệ thống song song. Issue cũ của V2 được chuyển dần sang đây (#100 bước 6).
- **Repo PUBLIC:** issue và comment không được chứa khóa, token, đường dẫn credentials hay ghi chú nội bộ nhạy cảm.
- **Mọi lệnh `gh` luôn kèm `--repo nguyent0810/vietneu-tts`**: `gh` mặc định trỏ repo upstream (25/10 từng tạo nhầm issue ở đó).
- **Đầu phiên:** `gh issue list --repo nguyent0810/vietneu-tts`.
- **Việc kéo dài hơn một phiên hoặc có mốc ngày:** `gh issue create --repo nguyent0810/vietneu-tts --title "[P<0-4>] …" --body-file …`. Ghi mục tiêu, các bước dạng checklist và tiêu chí đạt.
- **Tiến độ:** `gh issue comment <số> --repo nguyent0810/vietneu-tts`. Xong việc: `gh issue close <số> --repo nguyent0810/vietneu-tts`.

## Điều phối agent (từ 28/10/2026)

Nhận vai Lead hoặc bắt đầu phiên: đọc skill `.claude/skills/lead-ops/SKILL.md` (checklist đầu phiên), `docs/ops/lead-runbook.md` (việc theo nhịp, nguồn lực, quyền, sự cố, bẫy) và `docs/ops/quyet-dinh-chu-kenh.md` (quyết định đang hiệu lực của chủ kênh) ở gốc repo.

Claude điều phối, review và duyệt. Các agent CLI trên máy làm việc theo issue: Codex (`codex exec`), agy (`agy -p`), Grok (`grok -p`). Từ 22/12/2026 Codex không làm code nữa: Codex tham gia review kịch bản lời đọc và làm ảnh AI minh hoạ (mục 6 của sổ quyết định). Với Long, agy QA và render, Claude review rồi duyệt (chủ kênh, 29/10).

- **Giao việc:**
  1. Viết brief `docs/pm/tickets/GH-<số>-<agent>.md`, ghi rõ phạm vi, file được ghi và file báo cáo.
  2. Chạy `python scripts/agent_ticket.py GH-<số> --brief <brief> --expect <báo cáo> --agents <danh sách thợ đang dùng>`. Script tự comment tiến độ vào issue.
- **Fallback:** agent hết quota, lỗi hoặc không ghi báo cáo thì script tự chuyển agent kế tiếp. Hỏng cả danh sách thì có cờ `docs/pm/tickets/<id>.FALLBACK_CLAUDE` và thoát mã 3; khi đó Claude giao cho subagent của mình. `scripts/codex_ticket.py` (giao ticket Long cho Codex, có snapshot và rollback) không còn dùng cho việc sửa cảnh từ khi Codex thôi làm code (22/12/2026).
- **Chọn agent (18/12/2026, D2; mục 6 của sổ quyết định):** chỉ Claude Opus điều phối, Sonnet thay khi cần. Codex, agy, Grok là thợ làm theo brief, không điều phối. Subagent luôn đặt `model` rõ ràng, chọn theo việc (02/11 và 30/11/2026): Haiku cho grep, đếm, đối chiếu; Sonnet cho research, retro, QA khung hình, phân tích. Chọn agent theo loại việc và bằng chứng ở `docs/pm/model-routing.md`, không theo thứ tự cố định (06/11/2026). Quota agy tính theo từng model: dùng `--agents …,agy:<model>`.
- **Máy C:** máy dựng thứ hai khi chủ kênh báo "rảnh" (cửa sổ 05/12/2026, rồi 12/12/2026); không tự giao việc cho C ngoài các lúc đó (mục 6 của sổ quyết định). Chủ kênh 12/11/2026: "Bỏ agy trên máy C khỏi list agent": agy trên máy C hay mất đăng nhập qua SSH. Việc chỉ đọc (review, viết lời, soát sự thật) giao agy Gemini trên máy này, hết hạn mức thì subagent Sonnet.
- **Chọn agent:** code, spec và test giao subagent Sonnet trong worktree riêng ở `_merge/`, Lead đọc test rồi mới merge (05/12/2026). Codex không làm code nữa; Codex tham gia review kịch bản lời đọc và làm ảnh AI minh hoạ (chủ kênh 22/12/2026, mục 6 của sổ quyết định). Codex **không render** (chủ kênh chọn 28/10): sandbox Windows của Codex chặn npm cache và `spawn` (Node 22, Chrome, ffmpeg), nên render và các lệnh `npx hyperframes` giao agy hoặc Grok. Phân tích giao agy hoặc Grok. agy chạy không người trông bằng `--sandbox --dangerously-skip-permissions` (chủ kênh cho phép 28/10, AI Learning cũng dùng vậy), nên brief phải ghi rõ file nào được ghi.
- **Tự sinh issue:** đọc báo cáo của agent, thấy việc cần làm thì Claude tạo issue mới, gắn label `auto` và ghi issue nguồn trong mô tả.
  - Được tự giao: phân tích, sửa code hoặc công cụ, viết spec, dựng nháp.
  - Phải chờ chủ kênh duyệt: đăng công khai ngay, gỡ hay thay video đã đăng, đổi kế hoạch nội dung, mọi thứ ra ngoài.
- **Agent không bao giờ:** đăng, enqueue, commit, đổi lịch, hoặc thấy `YT_CREDS_DIR`.
- **Quyền tự duyệt:** agy chạy với `--sandbox --dangerously-skip-permissions`, Grok chạy với `--always-approve`. Chủ kênh cho phép cả hai từ 28/10.
- **Chốt chặn** (theo review ChatGPT 28/10, `docs/pm/2026-10-28-huong-lam-mim-ck.chatgpt-review.md`):
  - tối đa 5 issue label `auto` đang mở; vượt thì gộp hoặc chờ;
  - mỗi brief có input, output, tiêu chí đạt và file báo cáo cố định;
  - agent không tự xác nhận "đạt": Claude kiểm số hoặc khung hình bằng chứng trước khi đóng issue;
  - việc đổi trạng thái đăng (upload, lịch, thay video) không bao giờ đi qua fallback tự động.

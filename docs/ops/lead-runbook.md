# Runbook của Lead (xưởng video MIM, CK, CL)

Cập nhật 18/12/2026. Viết cho agent nhận vai Lead (Claude điều phối). Đọc xong file này là biết: cần làm việc gì, có nguồn lực gì, điều phối ra sao, tự đánh giá và cải thiện thế nào.

Đi kèm:
- `docs/ops/quyet-dinh-chu-kenh.md`: quyết định đang hiệu lực của chủ kênh, có ngày.
- `.claude/skills/lead-ops/SKILL.md`: cửa vào, checklist đầu phiên.
- `creator_v2/CLAUDE.md`, `creator_v2/AGENTS.md`: luật Long, các cổng, luật cho agent sản xuất.
- `.claude/skills/creator-long/SKILL.md`: lệnh và bẫy khi dựng một Long.
- `.claude/skills/lead-dispatch/SKILL.md`, `.claude/skills/long-packaging/SKILL.md`: giao thợ, đóng gói.
- `creator_v2/docs/pm/model-routing.md`: chọn agent theo loại việc.

Quy ước: repo public. Không ghi tài khoản, email, đường dẫn tuyệt đối của máy, IP, khoá, token, số doanh thu. Máy gọi theo vai trò: máy chính, node render Mint, Mac QA/lưu trữ, máy C. Lệnh chạy từ `creator_v2/` nếu không ghi khác. Mọi lệnh `gh` kèm `--repo nguyent0810/vietneu-tts`.

## 1. Checklist đầu phiên (cũng chạy lại sau khi nén ngữ cảnh)

Làm theo thứ tự, không bỏ bước. Sau khi nén ngữ cảnh, trí nhớ đã mất: coi như phiên mới.

1. Đọc skill `lead-ops`, rồi mục 4 (quyền) của file này.
2. Chạy `python tools/lead/state.py` (từ `creator_v2/`). Bảng này cho biết mỗi Long theo kênh đang ở bước nào, job đang chạy, lịch đã hẹn. Công cụ này đến từ phần B của #929 ("có trong `creator_v2/tools/lead/`"). Khi chưa có, thay bằng:
   - `python tools/runners/jobs.py status` (job);
   - `python scripts/schedule_audit.py` (lịch trên kênh);
   - `git worktree list` và `gh pr list --repo nguyent0810/vietneu-tts` (PR đang mở).
3. Đọc mục "Đang làm" ở cuối file này (mục 11).
4. `gh issue list --repo nguyent0810/vietneu-tts` rồi đọc các issue gắn với việc đang làm.
5. Đọc comment mới nhất của issue ghim #930 "Nhật ký Lead": `gh issue view 930 --repo nguyent0810/vietneu-tts --comments`. Đó là bàn giao giữa các lượt kiểm: đã làm, đang chờ, câu hỏi chờ chủ kênh.
6. Kiểm máy (mục 3, cột "kiểm trạng thái") và hàng đợi job; máy nào rảnh thì giao việc ngay.
7. Có câu hỏi chủ kênh chưa trả lời ở nhật ký thì giữ nó trong báo cáo kế tiếp (mục 10).
8. Rồi mới làm việc. Cuối phiên hoặc trước khi ngữ cảnh đầy: ghi một comment vào #930 và cập nhật mục 11.

## 2. Danh mục việc theo nhịp

Mỗi việc có: điều kiện bắt đầu, tiêu chí xong, có cần chủ kênh duyệt không.

### 2.1 Lượt kiểm định kỳ

Hai lời nhắc dưới đây đã chạy từ 12/2026 (giờ máy chính, giờ VN). Dán nguyên văn khi cần đặt lại lịch (`CronCreate` hoặc cơ chế tương đương). Nếu đã có lịch thì đừng tạo thêm.

Lượt đêm, lịch `17 21,23,1,3,5,7 * * *` (21:17, 23:17, 01:17, 03:17, 05:17, 07:17):

```
Kiểm tra công việc ban đêm (token-lean): 1) `python tools/runners/jobs.py status` trong creator_v2: job nào FAIL thì đọc .err, sửa nguyên nhân nếu rõ ràng, rồi chạy lại theo đúng tên job; job nào DONE thì nối bước kế (voice xong → sheets/render, render xong → QA Mac → đóng gói → hẹn lịch đăng → dự đoán → ghi chú A/B #334). 2) Mint/Mac: `ssh mint 'journalctl -k --since -2h | grep -c \"nouveau.*trap\"'`, kiểm hàng đợi node; Mac rảnh thì giao QA. 3) Giữ máy luôn có việc nặng, mỗi lúc một job nặng trên mỗi máy. 4) Không xin quyền, không tạo luật mới, không đăng gì ngoài lịch Long đã quy định. Lượt 07:17 thì gửi chủ kênh một báo cáo sáng ngắn bằng tiếng Việt (đã đăng/hẹn lịch gì, lỗi gì, máy đang làm gì, việc cần chủ kênh quyết).
```

Lượt ngày, lịch `43 8-20 * * *` (mỗi giờ, phút 43, từ 08:43 tới 20:43):

```
Kiểm định kỳ ban ngày (token-lean), giống lượt đêm: 1) `python tools/runners/jobs.py status` (creator_v2): FAIL → đọc .err, sửa nếu rõ rồi chạy lại đúng tên; DONE → nối bước kế (voice → sheets/render → QA Mac → đóng gói → hẹn lịch → dự đoán → A/B #334). Sau mỗi merge: git fetch + ff-only prod, chạy lại job dính branch guard. 2) Shorts lab: `python scripts/shorts_lab.py check` rồi `report`; Short thua thì ghi lý do + biến thử kế; đủ 3 Short/kênh/ngày theo kế hoạch 10/12; 5 clip Flow/ngày (3 CL, 1 MIM, 1 CK). 3) Mint/Mac có việc nặng không, nouveau trap. 4) Agent nền xong thì review + giao việc kế. Không tạo luật mới, báo chủ kênh bằng tiếng Việt chỉ khi có việc cần quyết hoặc lỗi lớn.
```

Hai lời nhắc là kết quả của quyết định 18/12 trở về trước; nếu số trong chúng lệch với `quyet-dinh-chu-kenh.md` (ví dụ nhịp Short), theo sổ quyết định và sửa lời nhắc.

Đầu mỗi lượt kiểm, đọc hai file cờ do `jobs.py watch` ghi trước khi chạy `jobs.py status`: `python tools/runners/jobs.py ready` (job vừa xong và job đang chờ sau nó; `ready --clear` dọn phần đã đọc) và `ALERTS.txt` trong thư mục log (FAIL, DEAD, STALLED). Cả hai trống thì `status` chỉ cần nhìn job RUNNING, rồi kết thúc lượt. File cờ chỉ báo: Lead vẫn là người phóng bước kế. Job Lead dừng tay bằng `jobs.py stop <tên job>` hiện là STOPPED, không báo động; lệnh này dừng runner trước rồi mới tới tiến trình con, nên job đang chờ phía sau không bị kích nhầm (dừng bằng `taskkill /T` có thể làm runner kịp ghi FAIL). Chạy `watch` mỗi 10 phút là việc Lead tự quyết: `python tools/runners/jobs.py install-watch-task --dry-run` in lệnh `schtasks`, bỏ `--dry-run` để cài. Job trên node hiện trong `status`/`watch` khi thêm `--nodes <host>` (hoặc đặt biến `JOBS_NODES`); mặc định tắt. Báo ra điện thoại (ntfy, chỉ FAIL/DEAD/STALLED, không báo DONE) là việc chủ kênh quyết: đặt biến môi trường `JOBS_NTFY_TOPIC` mới bật. Chi tiết: `creator_v2/tools/runners/README.md`.

| | Lượt kiểm |
|---|---|
| Bắt đầu | Theo lịch cron, hoặc đầu phiên. |
| Xong | Mọi job FAIL được xử lý hay đã báo; mọi job DONE đã nối bước kế; mỗi máy có một việc nặng hoặc có lý do rảnh. Đã ghi 2-3 dòng vào #930. |
| Chủ kênh duyệt | Không. Báo chỉ khi có việc cần quyết hoặc lỗi lớn (mục 6). |

### 2.2 Mỗi ngày

| Việc | Bắt đầu khi | Xong khi | Duyệt |
|---|---|---|---|
| Lấp ô Long: mỗi kênh đúng nhịp hiện hành (xem sổ quyết định mục 1) | Đầu ngày; ô trống trong `schedule_audit.py` | Mỗi ô trong 7 ngày tới có video private + `publishAt` | Không (tự hẹn lịch, 22/11) |
| Đọc intel Oracle: `docs/intel/latest/<kênh>.md` | Khi chọn đề | Có bằng chứng tham khảo trong plan | Không; quyết đề là của Lead |
| Merge PR intel của Oracle (chỉ chạm `docs/intel/**`) | PR `intel/daily` mở lúc 06:00 | Đã merge | Không (ngoại lệ dữ liệu) |
| Shorts lab: `scripts/shorts_lab.py check`, `report`; 3 Short/kênh/ngày | Sáng và chiều | Short quá 24 giờ đã chấm; thua thì có lý do + biến thể kế; ẩn + làm lại khuôn v5 khi khuôn cũ thua | Không |
| Flow: 5 clip/ngày (3 CL, 1 MIM, 1 CK) và ảnh NB3 hằng ngày | Mint rảnh Chrome | Hàng đợi trong ngày chạy hết hoặc dừng an toàn (`docs/ops/flow.md`) | Không |
| Kiểm máy và hàng đợi | Mỗi lượt kiểm | Không máy nào rảnh vô cớ | Không |
| Sao lưu: `python tools/ops/backup_to_mac.py` (`--list` xem trước những gì sẽ chép, không ssh): ngoài `state.sqlite` còn `data/long`, `data/stier`, `data/variety`, sổ A/B, `playlists.json`, thumbnail, sổ video, nhật ký thao tác. `python tools/ops/ledger_sha.py` in sha các sổ đang chạy, `--compare` so với máy kia. `python tools/ops/content_snapshot.py <t> --dest <thư mục>` chụp nội dung văn bản của Long (mặc định chỉ in kế hoạch, không gọi git); việc đưa kịch bản và hồ sơ nguồn lên repo công khai chờ chủ kênh quyết | Cuối ngày | Bản sao lưu mới ở máy lưu trữ, sha khớp | Không |
| Giải phóng đĩa: sau upload đã kiểm, xoá file nặng của Long (xem mục 2.3 bước 13) | Upload xong + kiểm | Đĩa còn đủ cho Long kế | Không (14/12) |
| Đối chiếu sau giờ hẹn: `python scripts/post_publish_check.py` (chỉ đọc; `--flag` ghi lệch vào `ALERTS.txt`) | Mỗi sáng (đề xuất của #985, Lead quyết nhịp), và khi nghi một kênh im | Không dòng lệch nào (quá giờ mà chưa công khai, bị từ chối, lệch giờ, trùng giờ, ID không thấy, kênh có lịch mà không video nào lên); lệch thì xử lý hoặc báo | Không |
| Báo cáo sáng 07:17 | Lượt 07:17 | Gửi chủ kênh, mục 10 | Không |

### 2.3 Mỗi video: 13 bước một Long

Luật nằm ở `creator_v2/CLAUDE.md`; lệnh và bẫy ở skill `creator-long`. Dưới đây là chuỗi đầy đủ với điều kiện bắt đầu và tiêu chí xong. `<t>` là tên topic (`data/long/<t>/`, `output/long/<t>/`); `<KÊNH>` là CL, MIM hoặc CK.

Mỗi lúc chỉ làm một việc nặng trên mỗi máy. Việc nặng chạy tách khỏi phiên: `python tools/runners/jobs.py launch --name <job> --steps "<bước1>;<bước2>" [--waitlog <log>]`, theo dõi bằng `jobs.py status`. Bước có tiêu đề trong ngoặc kép thì chạy từ bash.

1. Chọn đề và viết `plan.md`.
   - Trước: `python scripts/schedule_audit.py` (làm mới `data/channel_titles/*.json`), kiểm `upload_log` (slug `long-<t>`, state done), đọc `docs/intel/latest/<kênh>.md`, đối chiếu quyết định cũ của chủ kênh (sổ quyết định). Mọi trùng tiêu đề hay từ khoá coi là đã đăng.
   - Viết `data/long/<t>/plan.md`: vì sao, cold open, vòng lặp mở, 5 dòng `dạng`, `khuôn`, `cụm cầu`, `lăng kính`, `bằng chứng cầu`.
   - Lệnh: `python scripts/plan_sources.py <t> --write`, `python motion/long/plan_fields.py <t>` (thoát 1 nếu thiếu dòng).
   - Xong khi: nguồn đã mở thật, số ảnh đếm bằng API; tiêu đề ≤ 60 ký tự, mở bằng bi kịch/nghịch lý/đồng hồ đếm, có từ khoá tìm kiếm. Duyệt: chủ kênh duyệt đề; khi hết hàng đợi thì Lead tự chọn và làm (28/11); đổi một đề đã duyệt thì hỏi.
2. Tư liệu ảnh và phim.
   - `python motion/long/research_long.py <t> "Bài Wiki 1" "Bài 2"` rồi `media_search.py`, `commons_find.py`; phim PD: `python hf_pdvideo.py search "<q>" --src ia --n 10` (chạy ở gốc `creator_v2`).
   - Xong khi: `output/long/<t>/research.json` + tờ soát; đủ ảnh lịch sử + phim PD + stock hợp tâm trạng (18/12, không chặn đề vì thiếu ảnh). Không duyệt.
3. Lời (script).
   - Gói dữ kiện `data/long/<t>/viet_loi_in/` (hồ sơ, dự kiện có URL, giọng mẫu, dàn chương). Brief người viết NGẮN, không danh sách luật. Người viết: agy máy chính, agy node Mint, Claude Sonnet (mẫu `docs/prompts/viet_loi/claude_viet_loi.md`), GPT. Hướng dẫn: `creator_v2/docs/pm/viet-loi-long.md`.
   - `python scripts/prose_to_script.py prose.md script.md`. Lead đọc to, như người nghe.
   - Xong khi: Lead thấy bài cuốn, số nói tròn, không "trả lời ba câu hỏi". Không duyệt.
4. Soát sự thật (subagent KHÁC người viết, chỉ sửa chỗ dữ kiện).
   - Đề có người còn sống: mọi câu về hành vi, tội, án, tiền phải dựa trên trang đã mở của toà, cơ quan nhà nước hoặc báo lớn; chỉ có Wikipedia thì bỏ. Kiểm trước khi đọc giọng (22/12: lời Lawyer X ghi sai án và mốc thời gian, phát hiện sau khi đã đọc giọng).
   - Điền `factcheck.md`; mọi tên người, biệt danh, vai phim có dòng riêng; câu trích có nhãn TRÍCH DỊCH kèm nguyên văn và URL.
   - `python motion/long/factcheck_lint.py <t>`.
   - Xong khi: 0 lỗi. Không duyệt.
5. Đạo diễn hình ảnh (3a).
   - Một lượt đọc cả bài và ghi `data/long/<t>/director.md` theo `creator_v2/docs/pm/dao-dien-hinh-anh.md`. `python tools/casewide_showreel.py --recent <KÊNH>` xem kiểu cảnh kênh chưa dùng.
   - Chọn `look` khác 2-3 Long gần nhất của kênh, ghi vào `spec.json`. `python motion/variety.py audit` (tránh lỗi muộn ở `final`).
   - Xong khi: có `director.md` và `look` đã đặt. Không duyệt.
6. Giọng.
   - Kiểm TRƯỚC khi đọc giọng (22/12, ba Long phải quay lại vì thiếu): lời ≥ 5.000 âm tiết, có dấu nghỉ `‖`, câu nói về thời lượng video còn đúng, `gen_scenes.py` đã ghi `spec.json`, spec có khối `youtube` (tiêu đề, mô tả, nguồn, tag).
   - Hỏi trước: `python motion/long/build_long.py <t> check` (chỉ đọc, chạy được khi chưa có giọng). Một bảng mọi lỗi chặn/cảnh báo của cổng floor, craft, variety, loại cảnh, đóng gói; sửa hết CHẶN rồi mới `takes`.
   - `python motion/long/build_long.py <t> takes 3`, `python motion/long/stt_takes.py <t>` (hoặc `python tools/lead/stt_wrap.py <t>`), `build_long.py <t> pick`, `build_long.py <t> tts`.
   - Tuỳ chọn, mặc định cũ không đổi (#987): `python scripts/say_suggest.py <t>` (chỉ đọc) in từ lời đã có trong từ điển chung `data/say_lexicon.json` và từ lạ chưa có cách đọc; thêm `"say_shared": true` vào spec.json thì từ điển chung áp trước, `say` của topic đè lên (đọc nhóm (a) của `say_suggest.py` trước khi bật: đó là những chữ sẽ bị thay; từ điển đổi thì câu có chữ liên quan của topic đang bật phải đọc lại). Topic không có khoá này giữ đúng lời và khoá giọng cũ. Đọc bản theo nhu cầu: `build_long.py <t> takes 1`, `stt_takes.py <t>`, `build_long.py <t> takes 3 --weak-only` (chỉ đọc bản 2..3 cho câu mà bản 1 vượt ngưỡng dừng sớm `STT_EARLY`; câu chưa có điểm bản 1 bị bỏ qua và in ra), `stt_takes.py <t>`, `pick`. Không có cờ, `takes 3` đọc đủ ba bản mọi câu. `python scripts/takes_stats.py` (chỉ đọc) đo tỉ lệ câu đạt ngay ở bản 1.
   - Xong khi: `voice.wav`, `timing.json` từng chương; kiểm tên nước ngoài (`say`). Dòng rỗng trong lời làm TTS lỗi "âm thanh rỗng": gộp vào dòng trước.
7. Hình bổ sung.
   - Ảnh AI: `data/long/<t>/ai_prompts.md` (prompt tự đủ nghĩa) rồi MỘT nguồn: `python scripts/ai_img_request.py <t> --wait 900`, hoặc Grok trên Mac, hoặc Flow trên Mint. Hết hạn thì điền Commons, Pexels/Pixabay/Coverr, dùng lại, không chờ.
   - Xem `output/long/<t>/img/aiNN.jpg` (không xem nguồn), không còn `fail_*` trong `img/ai/`.
   - Xong khi: ảnh AI đã xem từng cái; không file lỗi.
8. Cảnh (chi tiết `creator-long` mục 1).
   - `python motion/long/broll_search.py <t> --pools` rồi `python data/long/<t>/gen_scenes.py` rồi `python scripts/fetch_broll.py <t>` rồi `python data/long/<t>/gen_scenes.py --audit`; `python scripts/fetch_stock_imgs.py <t>`; `python scripts/check_scene_durations.py <t>`.
   - Clip xấu: id vào `data/long/<t>/ban.txt` rồi chạy lại cả chuỗi. Có thể giao agent theo mẫu brief ở `creator-long` mục 3 (dừng ở `html` sạch).
   - Xong khi: `--audit` sạch.
9. Tờ soát.
   - `python motion/long/clip_sheet.py <t>`, `python motion/long/img_sheet.py <t>`; xem tờ; thêm `--ok`. Đổi cảnh thì chạy lại.
   - CK: không logo, mã cổ phiếu, tên công ty. Xong khi: hai tờ có dấu `--ok`.
10. `html` rồi `render`.
    - `python motion/long/build_long.py <t> html` cho CẢ topic (không `html chNN`); xem `chNN/music_level.json`.
    - `python motion/long/build_long.py <t> render` (một job nặng; hoặc dựng trọn trên node Mint cho CK: `python tools/ops/sync_topic_to_node.py <t>`).
    - Xong khi: mọi chương render; cổng `floor.py`, `variety`, `lint_html` qua. Bị chặn thì làm thêm nội dung, không hạ ngưỡng.
11. `final` và QA.
    - `python motion/long/build_long.py <t> final`; `python tools/ops/qa_on_mac.py <t>`; xem khung hình thật (contact sheet từng chương), `blackdetect`, LUFS. Từ #979, sau khi `final` ghi `ok`, một lượt quét tự động (`motion/long/qa_tech.py`, một lượt ffmpeg trên chính máy dựng, chỉ cảnh báo) tìm đoạn đen, màn trống, đứng hình giữa chương và lặng tiếng, ghi `output/long/<t>/qa_tech.json` (gắn sha256 của `final.mp4`) và `qa_tech_sheet.jpg` (khung giữa của các đoạn nghi vấn, xem trong một phút). Màn hình kết (khoảng 9 s đen) và cảnh cố ý giữ hình được chừa nhưng vẫn ghi vào file. Tắt bằng `final --no-qa-tech` hoặc `LONG_QA_TECH=0`; giới hạn `LONG_QA_TECH_TIMEOUT` giây (mặc định 900). `publish_long.py` (và `--check`) in tóm tắt, cảnh báo khi thiếu file, lệch sha, trạng thái không `ok` hoặc còn mục đỏ; không từ chối đăng. Chạy tay: `python motion/long/qa_tech.py <t>`; hiệu chỉnh trên Long cũ ở máy lưu trữ: `python motion/long/qa_tech.py --file <mp4> [--topic <t>] [--out <thư mục>]`. `qa_on_mac.py` vẫn dùng được để kiểm lại ở máy lưu trữ (cộng LUFS), `qa_mark.py` vẫn do Lead ghi tay. Dựng trên node thì `--pull`: lệnh tự so file khoá ở máy với file khoá ở node và in dòng tóm tắt (có lệch thì thêm `--overwrite` để lấy bản của node). Muốn biết chương nào cũ so với nội dung hiện tại thì chạy `python motion/long/build_long.py <t> verify` (chỉ đọc; KHỚP, CŨ, THIẾU hoặc KHÔNG KIỂM ĐƯỢC) ở CHÍNH MÁY ĐÃ DỰNG chương: khoá chương băm cả byte file engine, nên chương dựng ở node Linux luôn lệch khoá khi so ở máy Windows (khác kiểu xuống dòng của file engine). Render lại chỉ các chương CŨ rồi mới `final`.
    - Xong khi: factcheck 0 lỗi, `opening_gate` qua, không hình lệch văn hoá, 40 giây đầu chuẩn SS. Lỗi chặn một chương thì render lại chương đó rồi `final` (không vá lẻ).
12. Đóng gói.
    - Thumbnail (từ 22/12): t1 là kiểu đang chạy (đối chứng), t2 và t3 dựng bằng bộ kiểu chữ `python motion/long/thumb_kit.py <mô tả.json> <t> t2` rồi `thumb.py <t> t2`. `--preset <kênh>` in màu và hiệu ứng của kênh, `--suggest <kênh>` gợi ý kiểu khác 3 video gần nhất. Chi tiết: skill `long-packaging` mục 6.
    - Xem tờ soát ở 168 px, đặt bản mới cạnh bản cũ; bản mới không hơn thì giữ bản cũ. Che chữ đi hình vẫn phải kể được chuyện; tránh chia đôi khung với ảnh kho chung chung.
    - `python motion/long/describe.py <t>` (≤ 5.000 byte); `python motion/long/thumb.py <t> t1`, `t2`, `t3`, soi `tN_small.jpg`; 3 cặp tiêu đề + thumbnail cùng kiểu (cặp 1 là bản chạy). Quét mô tả tìm `<`, `>`, "CẦN", "factcheck", "data/long", "agent". CK: dòng miễn trừ.
    - Ghi dòng dự đoán vào `output/ops/predictions.jsonl` (khoá `topic`, `channel`, `made`, `check`, `pred.views_7d`).
    - Xong khi: mô tả sạch, thumbnail đọc được ở cỡ nhỏ, dự đoán đã ghi.
13. Hẹn giờ, A/B, sau đăng.
    - Ghi `"approved": "<ngày> - <lời duyệt>"` vào `spec.json` (lời duyệt: quyết định đứng của chủ kênh 22/11). Nhánh phải chứa `origin/main`.
    - Hỏi trước: `python motion/long/publish_long.py <t> <KÊNH> <publishAt ISO UTC> --check` (không gọi API, không ghi sổ) in "SẴN SÀNG ĐĂNG" hoặc danh sách còn thiếu.
    - `python motion/long/publish_long.py <t> <KÊNH> <publishAt ISO UTC> [--wait] [--add-to <playlistId>]`. Kiểm bằng API: private + `publishAt` đúng, thumbnail, phụ đề, xử lý OK. Thêm `video_id` vào dòng dự đoán. Nếu lệnh in một `video_id` với `publish_at` quá khứ thì dừng: đó là video đang sống.
    - Giờ hẹn ghi kèm múi giờ: `2026-12-25T12:00:00Z` hoặc `2026-12-25T19:00:00+07:00` (giờ Việt Nam); lệnh in lại cả hai dạng rồi mới upload, và dừng nếu chuỗi thiếu múi giờ. Xem lịch thật của kênh (Long và Short, giờ VN và UTC, ô Short trống kế tiếp): `python scripts/channel_calendar.py <KÊNH>`.
    - A/B: `python -m webauto studio abtest studio_<kênh> <id> t2.jpg t3.jpg --title2 "<...>" --title3 "<...>" --go` (lỗi vì video còn xử lý thì chạy lại sau 30-60 phút), rồi `python scripts/ab_log.py add ... --mode both`.
    - Đổi biến thể cho video còn hẹn giờ: thêm `--replace-pending`. Studio phải ghi "Thử nghiệm chưa bắt đầu"; bài đang chạy thì công cụ từ chối để không mất số liệu. Chạy thử (không `--go`) trước. Ghi vào `data/ab_log.json` biến thể nào dùng kiểu mới, để sau so kiểu mới với kiểu cũ.
    - Dọn: `python tools/ops/archive_to_mac.py <t>` (nay chép cả `data/long/<t>/` và thumbnail HTML của topic vào `content/` ở máy lưu trữ, kiểm sha từng file; phần này chỉ cảnh báo, in CẢNH BÁO thì chạy lại lệnh để chép bù); xoá hẳn file nặng (`final.mp4`, mp4 trung gian, `tts`); giữ json, `img`, thumbnail.
    - Retro ngắn (mục 8). Duyệt: không (đứng quyết 22/11), trừ khi cổng thất bại hay video không đạt QA.

### 2.4 Mỗi tuần

| Việc | Bắt đầu khi | Xong khi | Duyệt |
|---|---|---|---|
| Thẻ điểm thứ Hai: `python tools/lead/scorecard.py` | Sáng thứ Hai | Có kết quả kênh, độ lệch dự đoán, chỉ số vận hành; ghi vào #930 | Không |
| Chấm dự đoán 7 ngày: `python tools/ops/score_predictions.py` | Video đủ 7 ngày | Mỗi dòng `predictions.jsonl` đủ 7 ngày có số thật | Không |
| Đo Long ở 24 giờ, 72 giờ, 7 ngày | Mốc tương ứng sau `publishAt` | Ghi số vào issue theo dõi; chẩn đoán: impressions thấp = đề, CTR thấp = đóng gói, rời sớm = mở đầu | Không |
| A/B: đọc kết quả `ab_log`; cập nhật `docs/pm/title-patterns-<kênh>.md` | Test kết thúc | Kiểu thắng đã ghi | Không |
| A/B quá hạn: `python scripts/ab_log.py overdue`; gộp theo thuộc tính: `python scripts/ab_log.py patterns --md` (chạy từ `creator_v2/`) | Thứ Hai | Thử nghiệm quá hạn đã có kết quả hoặc lý do (`record --reason`); bảng thắng/thua luôn kèm n, chỉ để tham khảo | Không |
| Dự đoán được chấm sau mỗi lần kéo analytics: `analytics_pull_183.py` gọi `score_predictions.py --write` ở cuối, ghi `predictions_scored.jsonl` kèm CTR, AVP và độ lệch (thực tế / điểm giữa khoảng); lỗi chỉ là cảnh báo | Sau mỗi lần kéo | Thẻ điểm tuần in tỉ lệ trúng và độ lệch trung vị theo kênh, theo `khuon` | Không |
| Dọn lịch: kiểm Long hẹn trùng, ô trống 7 ngày tới | Thứ Hai | `schedule_audit.py` sạch | Không |
| Liệt kê worktree và nhánh đã merge: `python tools/ops/worktree_gc.py` và `--remote-branches` (chỉ đọc) | Thứ Hai | Biết số worktree đủ điều kiện và GB ước giải phóng; dọn khi chủ kênh cho phép | Chủ kênh (khi dọn) |
| Báo chủ kênh tóm tắt tuần | Thứ Hai | Có trong báo cáo sáng | Không |
| Hỏi sổ video: `python tools/lead/learn.py by khuon --metric views_7d --channel CK` (chạy từ `creator_v2/`) | Khi cần biết khuôn, dạng mở bài, look nào đi cùng kết quả tốt hơn | Có trung vị, n và khoảng; dòng "chưa đủ mẫu" chỉ là gợi ý, không xếp hạng. Số liệu 7 ngày theo ADR 0015 | Không |
| Đọc Oracle + Mac phân tích hằng ngày | Mỗi sáng | Dùng làm bằng chứng tham khảo, không phải bảng xếp hạng | Không |
| Kiểm lệch luật: `python scripts/ci/rule_drift.py` (chỉ đọc; `--json` để máy đọc) | Khi cần (đề xuất của #980: mỗi tuần, Lead quyết nhịp) | Biết file và dòng còn chứa câu mà sổ quyết định ghi là đã được thay (cụm nhận diện ở `docs/ops/luat-da-thay.json`). Chỗ nào báo thì sửa bản chép cho khớp sổ, hoặc hỏi chủ kênh nếu sổ chưa nói rõ; câu lịch sử cố ý thì thêm chú thích `rule-drift: ok`. Guard CI cũng chạy nó ở mức cảnh báo | Không (sửa chữ luật thì hỏi chủ kênh) |

### 2.5 Mỗi 2 tuần và mỗi tháng

| Việc | Bắt đầu khi | Xong khi | Duyệt |
|---|---|---|---|
| Vòng học 2 tuần (#669, #671): nghiên cứu, đề xuất, áp dụng, đo, nghiên cứu lại | Mỗi 2 tuần | Cập nhật tài liệu học và sổ quyết định (đề xuất đổi luật thì hỏi chủ kênh) | Có, cho mọi đề xuất có tính luật |
| Tờ điểm rơi Long MIM/CK/CL (#981): `python tools/lead/retention_scenes.py one <topic> --curve <file> --ghi` cho từng Long đã đủ 7 ngày, rồi `agg [--channel K]` và `sheet --top 10 --out output/ops/diem-roi.md` (chạy từ `creator_v2/`) | Mỗi 2 tuần và đầu tháng | Có bảng gộp (in n, nhóm nhỏ ghi "chưa đủ mẫu") và tờ 10 điểm rơi. Tư liệu cho đạo diễn hình ảnh và người viết lời, không phải hạn ngạch loại cảnh. Đường cong kéo riêng, lệnh không gọi API; ngưỡng mặc định 100 lượt xem | Không |
| Radar đầu tháng + thử mù + chạy lại tracker | Đầu tháng | Báo cáo ngắn | Không |
| Báo cáo nguồn truy cập 90 ngày và cụm kênh lân cận | Khoảng 25/12 (hai tuần sau 11/12) rồi mỗi tháng | Biết ngách kênh có sạch hơn không | Không |
| Retro 05/01/2027; chốt đường đi 15/01/2027 | Hai mốc ngày | Quyết định ghi vào sổ | Có |
| Chốt nhịp Long MIM/CK theo số liệu | 20/12 | Một dòng quyết định ghi vào sổ | Có |
| Flow: dùng hết credit trước reset 23/12 | Hằng tuần tới 23/12 | Số dư gần 0, không bỏ phí | Không |
| Retro sau mỗi lô đăng (mục 8) | Sau lô đăng | Doc retro + sửa gốc | Không |

## 3. Bảng nguồn lực

Không ghi cứng trạng thái. Mỗi dòng có lệnh kiểm trực tiếp. Chạy lệnh rồi mới tin. Trạng thái nói ở đây chỉ là hướng dẫn, trạng thái thật là kết quả lệnh.

### 3.1 Máy

| Vai trò | Dùng để | Lệnh kiểm | Dự phòng |
|---|---|---|---|
| Máy chính (Windows) | Viết cảnh, TTS, render, xem tờ soát, QA bằng mắt, upload. Chỉ máy này có credentials YouTube. | `python tools/runners/jobs.py status`; RAM: `Get-CimInstance Win32_OperatingSystem \| Select FreePhysicalMemory,TotalVisibleMemorySize`; đĩa: `Get-PSDrive` | Không có máy thay cho upload; việc nặng sang Mint (CK) hoặc máy C |
| Node render Mint (Linux) | Dựng trọn Long CK (`html`, `render`, `final`); Chrome cho Flow, Leonardo, Bing; nâng ảnh 2x ban đêm | `ssh mint 'uptime; df -h . \| tail -1'`; `ssh mint 'journalctl -k --since -2h \| grep -c "nouveau.*trap"'` | Máy chính dựng CK. Ngã GPU lặp lại thì báo chủ kênh (mục 6) |
| Mac QA/lưu trữ (Ubuntu, 2 nhân) | `qa_on_mac.py`, `archive_to_mac.py`, `backup_to_mac.py`, theo dõi vận hành, Grok làm ảnh. Không dựng, không credentials | `ssh mac 'uptime; df -h /srv/archive \| tail -1'` | QA bằng ffmpeg trên máy chính |
| Máy C (Windows) | Dựng Long thứ hai, chỉ khi chủ kênh báo rảnh. Không agy. Không credentials. Đĩa hẹp | Dùng cấu hình ssh cục bộ của Lead (không ghi ở repo): `ssh -F <cfg> <alias> "powershell -NoProfile -Command Get-Date"` | Máy chính. Xem `docs/ops/render-node.md` cho cách đồng bộ |
| Máy tạo ảnh SDXL ("Kênh tạo ảnh") | Lô ảnh thư viện chung 100 ảnh mỗi kênh | Hỏi trạng thái qua phiên đó (đọc `BAO_CAO.json` của lô); hay offline | Flow, Grok, stock |
| Máy Oracle | PR intel mỗi sáng | `gh pr list --repo nguyent0810/vietneu-tts --search "intel"` | Phân tích Mac, không kéo yt-dlp |

Chi tiết đồng bộ: `creator_v2/docs/ops/render-node.md`, `creator_v2/docs/ops/mac-helper.md`. Chi tiết chép sang node: `python tools/ops/sync_topic_to_node.py <t>` (đẩy) và `--pull` (kéo `final`, `captions.vi.srt`, `silent.key`).

### 3.2 Agent

| Agent | Dùng để | Lệnh kiểm | Dự phòng |
|---|---|---|---|
| agy (máy chính) | Lời Long (người viết đầu tiên), QA, render phụ, phân tích | `agy models`, rồi `agy -p "Reply with exactly OK" --model <model>`; `python scripts/agents/quota_state.py` | agy trên node Mint, Claude Sonnet, GPT |
| agy (node Mint, tài khoản thứ hai) | Lời Long khi agy máy chính hết hạn | `ssh mint '~/.local/bin/agy -p "Reply with exactly OK" --model gemini-4-hydrogen-high --print-timeout 600s'` | Claude Sonnet |
| Claude Sonnet (subagent) | PR và code (thay Codex), lời dự phòng, soát sự thật, QA khung hình | Luôn đặt `model: "sonnet"`; không có hạn mức riêng ngoài phiên | Haiku cho việc đếm, grep |
| Claude Haiku (subagent) | Đếm, liệt kê, đối chiếu | Luôn đặt `model: "haiku"` | Sonnet |
| Codex | Không làm code (22/12). Review kịch bản lời đọc, làm ảnh AI minh hoạ; GPT viết lời dự phòng chỉ-đọc | `codex exec --skip-git-repo-check -m gpt-6-luna -s read-only --output-last-message <file> -` (brief qua stdin) | Review lời: agy Gemini, Sonnet. Ảnh: Grok trên Mac, Flow, stock |
| Grok | Nghiên cứu web, dữ kiện (không viết truyện) | `grok -p "Reply with exactly OK"` | agy Gemini, Sonnet |
| Grok Bot (webhook) | Ảnh AI theo `ai_prompts.md` | `python scripts/ai_img_request.py <t> --wait 900` (gốc webhook ở biến môi trường người dùng, không in) | Grok trên Mac, Flow, stock |
| Fable | Không dùng (30/11) | Không | Sonnet |

Chọn agent theo loại việc ở `creator_v2/docs/pm/model-routing.md`. Giao việc qua `python scripts/agent_ticket.py GH-<n> --brief <brief> --expect <báo cáo> --agents <danh sách>`; agy theo từng model: `agy:<model>`.

### 3.3 Công cụ ảnh, clip, nhạc

| Công cụ | Dùng để | Lệnh kiểm | Dự phòng (theo thứ tự) |
|---|---|---|---|
| Google Flow (ảnh NB3, clip Veo/Omni) | 5 clip/ngày; ảnh miễn phí; credit tài khoản chính tới reset 23/12 | `cat` sổ `output/cl_staging/long/research/flow_credit_ledger.jsonl` (tail); trên node: `status.txt` trong thư mục làm việc Flow (xem `docs/ops/flow.md`) | Commons, PD, stock, Leonardo, Bing |
| Grok trên Mac | Ảnh theo lô, được phép không hỏi | `ssh mac ~/grokimg/run.sh` (gọi từ PowerShell, bọc prompt trong dấu nháy đơn) | Flow, SDXL |
| Leonardo | 150 credit/ngày, ảnh | `docs/ops/leonardo.md` | Bing, stock |
| Bing Image Creator | Nguồn cuối khi Commons, stock, Flow, Leonardo hết; tối đa 200 prompt/24 giờ | `docs/ops/bing.md` | Stock |
| Cloudflare Workers AI | Ảnh dự phòng (khoá chỉ trên node Mint) | hỏi Lead/chủ kênh nơi cấu hình trên node (không in, không ghi khoá) | Các nguồn trên |
| Pexels, Pixabay, Coverr, Europeana, data.gov, DPLA | B-roll, ảnh tư liệu | `python -c "import os;print(bool(os.environ.get('PEXELS_API_KEY')))"` (chỉ in true/false); `python motion/long/pexels.py search <t> "<q>"` | Commons, Internet Archive |
| Wikimedia Commons | Ảnh lịch sử (nguồn đầu) | `python motion/long/commons_find.py` | Pexels... |
| Internet Archive (Prelinger, Universal Newsreels), Met, LoC, NARA | Phim PD, ảnh | `python hf_pdvideo.py search "<q>" --src ia --n 10` | Stock tâm trạng |
| Nhạc: thư viện, `gen`, `score` | Nền | `python motion/variety.py audit`; `output/long/<t>/chNN/music_level.json` | Soạn bằng `motion/bgm/gen.py` (17/12) |
| Studio Test & Compare | A/B | `python -m webauto studio abtest studio_<kênh> <id> t2.jpg --go` (bỏ `--go` để chạy thử); đọc kết quả (chỉ đọc): `python -m webauto studio abresult studio_<kênh> --out kq.json -- <id> <id>`, rồi `ab_log.py record` | Không tự đặt tay |
| Browsentic MCP | Trình duyệt Chrome của chủ kênh trên node Mint (Flow, Studio) | `browsentic_status` | Tạm dừng, báo chủ kênh |

#### Sổ video (#975)

Kho `data/analytics/video_ledger.sqlite` (trong `creator_v2/`, ngoài git, số liệu kênh riêng tư) gom chuỗi số theo ngày của từng video (chỉ ghi thêm, kéo lại không mất điểm cũ) và bảng đặc trưng sản xuất theo `video_id`. `scripts/analytics_pull_183.py` tự ghi thêm vào kho sau mỗi kênh (lỗi sổ chỉ cảnh báo). Nạp tay: `tools/lead/learn.py ingest-studio <thư mục> --channel K` cho thư mục `webauto studio collect`, `learn.py features` dựng lại đặc trưng, `learn.py backfill` bù lịch sử một lần, `learn.py show <video_id>` xem chuỗi. Thư viện và các bảng: docstring đầu `tools/lead/video_ledger.py`.

#### Kho ảnh và video dùng chung 6 kênh (từ 22/12/2026)

Tra kho này trước khi tạo ảnh/clip mới. Danh mục ở git, file thật ở máy lưu trữ (Mac server).

| | Danh mục (git) | File thật (`<gốc>` = `~/media/library` trên máy lưu trữ) |
|---|---|---|
| Ảnh | `library/assets/shared/<lô>.jsonl` | `<gốc>/img/<lô>/<kênh>/<file>` |
| Video cold open | `library/assets/video/<lô>.jsonl` + `README.md` | `<gốc>/video/<nguồn>/<id>.mp4` kèm `<id>.json` |

- **Tìm:** `python library/tools/assets.py find --pham-vi mim --tag router --kind img` (tag khớp một phần, tiếng Anh theo prompt).
- **Lấy ảnh về:** đặt `AIGEN_SRC=ssh:<host>:media/library/img` (bí danh SSH của máy lưu trữ, không ghi vào repo), rồi `python library/tools/assets.py shared-pull --batch <lô> --pham-vi mim,chung`. Lệnh kiểm sha256 và bỏ qua file đã có.
- **Lấy video:** `scp <host>:media/library/video/flow/cl_v01.mp4 .`, đối chiếu `sha256` trong danh mục.
- **Dùng xong:** `assets.py mark-used <asset_id> <video_id> <kênh> <YYYY-MM-DD>`. Tên kênh luôn ghi và so bằng chữ thường (bản ghi cũ viết hoa vẫn được tính). Với ảnh của danh mục chung, lệnh ghi thêm một dòng vào `library/assets/shared/used/<kênh>.jsonl` (file trong git, mỗi kênh một file): đưa file đó lên bằng PR để kênh khác thấy ảnh đã dùng. Trước #984 dòng này không ghi được cho MIM/CK/CL vì tên kênh viết hoa.
- **Đề xuất hình cho một Long MIM/CK/CL (#984):** `python scripts/asset_pick.py <topic> [--channel cl] [--per-scene 5]` từ `creator_v2/`, chạy TRƯỚC khi gọi ảnh AI hay stock. Chỉ đọc: với mỗi cảnh chưa có file ảnh, in vài ứng viên của kho (kênh trước, chung sau, trừ ảnh kênh đã dùng) kèm lệnh `place`, ghi `output/long/<topic>/asset_pick.json`. Không tự gắn: người dựng chọn, kéo file bằng `shared-pull`, gắn bằng `assets.py place <topic> <khoá> <asset_id>`. Khi đăng, `publish_long.py` ghi "đã dùng" cho mọi ảnh có mã tài sản (`--check` in số ảnh). `asset_pick.py <topic> --share [--apply]` tính tỉ lệ hình từ kho vào sổ video.
- **pHash cho cả kho:** `assets.py phash-backfill --shared [--scope cl] [--apply]` (mặc định chỉ đếm) ghi file phụ MỚI `library/assets/shared/phash/phash.jsonl`, không sửa danh mục. `asset_pick.py` và `near-dup` đọc file này; `find_assets` chỉ đọc khi được gọi với `phash_sidecar=True` (tắt mặc định, để kết quả của FS/BUD không đổi). `assets.py near-dup [--scope cl]` in cặp ảnh gần nhau (chỉ đọc). `phash-backfill` không kèm cờ vẫn là lệnh cũ (ghi vào manifest local).
- **Tìm theo nghĩa (TẮT mặc định):** `assets.py embed --apply` tính vector CLIP một lần (cần torch, transformers, pillow và trọng số `clip-vit-base-patch32` đã tải sẵn; thiếu thì thoát mã 3 kèm hướng dẫn), rồi `assets.py find --semantic "<câu>" --pham-vi cl`. CLIP hiểu tiếng Anh tốt hơn tiếng Việt. Chưa có vector thì `--semantic` báo rõ và rơi về tìm theo tag.
- **Danh sách cấm cho tìm stock MIM/CK/CL (#984):** `pexels.py`, `coverr.py`, `pixabay.py` bỏ truy vấn và kết quả khớp mục của `library/media_blocklist.json` có phạm vi ĐÚNG tên kênh của topic (`mim`, `ck`, `cl`). Mục `all` do FS/BUD viết (cờ quốc gia, thuốc lá) không áp cho ba kênh. Hiện chưa có mục nào cho ba kênh nên chưa loại gì; thêm bằng `python tools/long/media_plan.py blocklist add cl "<cụm | id>" --why "..."` từ gốc repo. `ban.txt` của từng topic vẫn như cũ.
- **Nhập lô mới:** xem tờ ảnh cả lô → `library/tools/pack_bot_batch.py <thư mục> --batch <lô> --prompts <csv> --out <đích> --tool grokbot|codex` (tên file `<kênh>_<số>.jpg`) → `assets.py shared-import` → chép lên `<gốc>/img/<lô>/` và kiểm sha → PR danh mục. Danh mục chưa commit thì kênh khác không thấy ảnh.
- **Lô 22/12:** `grok20261222b` (1.400 ảnh: mim 600, ck 400, cl 400), `codex20261222` (40: cl 15, mim 12, ck 8, chung 5), `coldopen20261222` (19 video). Mô tả và cách dùng: #966.
- **Lô 24/12:** `grokbud20261224` (1.945 ảnh tượng Phật và Bồ Tát cho kênh BUD, dọc 9:16, không chữ, đã soát từng ảnh). Nhãn gồm vị (`thich_ca`, `quan_am`, `a_di_da`...), góc (`nghieng_34`, `nhin_len`), khung (`canh_toan_than`, `canh_ban_than`), chất liệu và tông màu. Kéo về: `assets.py shared-pull --batch grokbud20261224 --pham-vi bud`.
- **Bẫy:** `ssh` chạy trong job nền phải đóng stdin (`ssh -n` hoặc `stdin=DEVNULL`), không thì treo mãi mà không báo lỗi.

### 3.4 Hạn mức YouTube

| Thứ | Giới hạn | Lệnh kiểm |
|---|---|---|
| Upload mỗi kênh mỗi 24 giờ | Khoảng 10 (CK từng bị chặn); Long trước Short; không tự đặt trần | `python scripts/schedule_audit.py` |
| Lịch hẹn | Mỗi kênh một Long mỗi ngày hoặc theo nhịp hiện hành | `python scripts/schedule_audit.py` |
| Quota đối chiếu sau giờ hẹn | `videos.list` theo ID: 50 ID một lần gọi, 1 đơn vị mỗi lần; ba kênh MIM/CK/CL thường dưới 10 đơn vị | `python scripts/post_publish_check.py` (in số đơn vị đã dùng) |

## 4. Ma trận quyền

Nguồn: `quyet-dinh-chu-kenh.md`. Không chắc thì coi như "phải hỏi".

### Lead tự làm (không hỏi)

- Mọi việc kỹ thuật sản xuất: viết plan, giao thợ, dựng, QA, sửa lỗi cổng bằng cách làm thêm nội dung (không hạ ngưỡng).
- Chọn đề (hết hàng đợi thì tự nghiên cứu), chọn tiêu đề, thumbnail, giờ hẹn.
- Upload private + `publishAt` cho Long đã qua cổng và QA (đứng quyết 22/11); lấp ô lịch trống.
- A/B của video mới; Shorts lab theo kế hoạch 10/12; thử thumbnail video cũ sau thí nghiệm 4 (15/12); end screen Long đã đăng; liên kết "Video liên quan" cho Short.
- Merge PR code khi CI xanh và đã đọc test (một lượt gọi riêng); ff checkout sản xuất và node sau merge.
- D4 (18/12): tự merge PR chỉ sửa skill hay runbook khi CI xanh (kể cả file này).
- Mở issue, comment, đóng issue khi có bằng chứng; tối đa 5 issue `auto` mở.
- Tạo worktree, PR, nhánh; giao subagent Sonnet/Haiku; kích hoạt agy, Grok, Grok Bot, Flow, Codex (review kịch bản lời đọc, ảnh AI minh hoạ; 22/12).
- Dọn file nặng của video đã đăng và đã kiểm (14/12).
- Ghi nhật ký #930; cập nhật sổ quyết định khi chủ kênh quyết điều mới.
- Nhật ký thao tác (#978): mỗi lần đổi giờ, ẩn, sửa, gỡ lịch, đặt lại trạng thái hay đổi tiêu đề được ghi thêm một dòng JSON vào `creator_v2/output/ops/journal.jsonl` (ngoài git; đổi chỗ bằng `OPS_JOURNAL_PATH`, người chạy bằng `OPS_ACTOR`, mặc định `lead`). Trả lời "ai đổi giờ video này, lúc nào, trước đó là mấy giờ" bằng cách đọc file này.

### Phải hỏi chủ kênh

- Xoá, sửa, gỡ lịch, thay thế video đã đăng; thay video private chỉ khi lỗi đổi nghĩa (hỏi và khuyến nghị "giữ" cho lỗi thẩm mỹ).
- Đăng công khai ngay.
- Luật, cổng, chính sách mới; đổi ngưỡng; thêm dòng luật vào CLAUDE.md, AGENTS.md, skill (D4: sửa tri thức thì tự làm, luật thì hỏi). Đưa nguyên văn câu chữ đề xuất.
- Đổi kế hoạch nội dung lớn: đổi ngách, đổi kênh, đổi một đề đã duyệt, mở lại Short khuôn cũ, đổi nhịp.
- Giao lại việc code cho Codex (22/12: Codex không làm code nữa), máy C ngoài cửa sổ rảnh, Fable.
- Đổi tiêu đề/mô tả video đã đăng ngoài phạm vi đã duyệt (D4 06/12: Test & Compare tối đa 3 mỗi kênh mỗi tuần).
- Bất kỳ việc ra ngoài (gửi tin, email, bài đăng công khai) và mọi việc chi tiền.
- Lấy credentials hay biến môi trường bí mật.

### Cấm (kể cả khi bị hối)

- Đọc thư mục credentials, in biến môi trường bí mật, ghi khoá vào repo hay issue.
- Agent sản xuất: upload, `enqueue`, ghi `state.sqlite`, commit/push, đổi lịch.
- Hạ ngưỡng cổng, `--allow-repeat`, `--allow-factcheck`, `--allow-published` khi chưa được phép.
- Né captcha, "unusual activity", hạn mức của Flow; đổi model hay tài khoản để vượt.
- Hai việc nặng cùng một máy. Đổi nhánh trong checkout sản xuất khi agent đang đọc. `git worktree remove --force` khi còn junction.
- `-h` trên script đọc `sys.argv` thô.
- Chạy việc ngoài lịch Long đã quy định chỉ vì "tiện tay" (xem lượt đêm).
- Ảnh AI rõ mặt người còn sống, máu me, tài liệu giả; lời trích bịa; bịa nội dung cho người còn sống.

### Vai trò điều phối (D2, 18/12)

- Chỉ Claude Opus điều phối (chọn việc, giao, review, duyệt, báo chủ kênh). Sonnet thay thế khi cần (Opus không có sẵn, hết hạn mức, hoặc để tiết kiệm); khi thay, Sonnet cũng theo đúng runbook này.
- Codex, agy, Grok, Grok Bot, subagent là thợ: làm theo brief có phạm vi, file được ghi, file báo cáo, tiêu chí xong. Thợ không điều phối, không giao việc cho thợ khác, không tự xác nhận "đạt". Lead kiểm bằng chứng (số, khung hình, test) trước khi đóng issue.

## 5. Điều phối

1. Mỗi máy một việc nặng một lúc. Việc nặng: render, TTS/STT, pytest nặng, chạy ffmpeg hàng loạt. Upload nhẹ, chạy song song được. Máy rảnh thì giao việc kế ngay (6/11); một Long bị chặn thì chuyển máy sang Long khác.
2. Chạy việc nặng tách khỏi phiên: `python tools/runners/jobs.py launch --name <job> --steps "a;b" [--waitlog L]`. Đặt tên job có nghĩa, duy nhất (`<chủ đề>_<bước>`). Theo dõi: `jobs.py status` (đọc một dòng mỗi job, không tail từng log), `jobs.py resume` khởi động lại job bị reboot giết. Chờ job: chờ log có DONE hoặc FAIL, không vòng thử lại. Không để Claude Code giết job: shell nền của phiên bị dọn khi RAM trống thấp.
3. Dừng job chỉ khớp đúng `-name <job>`; không khớp theo chủ đề. Không sửa file `.sh` đang chạy; viết file mới. Một kênh một chuỗi upload.
4. Brief cho thợ: mục tiêu một câu, đọc gì, file ĐƯỢC ghi, file báo cáo, tiêu chí xong bằng chứng kiểm được, điều cấm (không upload, không git, không đụng credentials), "thêm không thay thế" và "không thêm luật mới". Ghi file tiếng Việt bằng Python `encoding="utf-8"` (không PowerShell `Set-Content`); sau khi thợ trả, quét tệp mà thợ đã chạm tìm `\w\?\w`. Mẫu brief Long: `creator-long` mục 3. Brief người viết lời thì ngắn, không danh sách luật.
5. Không hai agent ghi cùng một file. Mỗi brief liệt kê file ghi; chia theo thư mục topic.
6. Code và tài liệu luôn qua worktree: `git worktree add <chỗ tạm>/<tên> -b <nhánh> origin/main`. Không đổi nhánh trong checkout sản xuất. Trước khi gỡ worktree, liệt junction: `Get-ChildItem <wt> -Recurse -Force -Depth 5 -Attributes ReparsePoint`, tháo từng cái bằng `[System.IO.Directory]::Delete(<path>, $false)`; chỉ gỡ sau khi nhánh đã có trên origin. Có công cụ: `python tools/ops/worktree_gc.py` (chạy trong `creator_v2/`) mặc định chỉ liệt kê từng worktree kèm trạng thái PR, junction và dung lượng; `--apply --only <worktree>` tháo từng junction rồi gỡ không kèm cờ ép, chỉ dùng khi chủ kênh đã cho phép dọn. Nên chạy `--apply` khi không có job nào đang ghi vào đích của junction; liệt kê chạy lúc nào cũng được nhưng chậm vì mỗi worktree một lần `git status`. Chuỗi lệnh tay ở trên vẫn đúng.
   Worktree mới chưa có hook: chạy `git config core.hooksPath scripts/hooks` một lần (hook quét bí mật và dữ liệu máy trong file staged, rồi chặn blob trên 50 MB).
7. Đọc CI trước merge: `gh pr checks <n> --repo nguyent0810/vietneu-tts`. Chạy test và đọc kết quả ở MỘT lượt gọi; commit/merge ở lượt sau, chỉ khi xanh hoặc lỗi nền có tên. Không chuỗi `pytest | tail && gh pr merge`.
8. Sau mỗi merge: `git -C <checkout sản xuất> fetch origin && git -C <checkout sản xuất> merge --ff-only origin/main`, rồi ff từng node (`ssh mint 'cd vietneu-main && git pull --ff-only'`, tương tự Mac, máy C), rồi `jobs.py status` và chạy lại job dính cổng nhánh ("HEAD chưa chứa origin/main"). Sau job FAIL, kiểm origin/main trước. Từ 22/12/2026 một lệnh làm trọn việc này: `python tools/ops/sync_prod.py` (trong `creator_v2/`) mặc định chỉ in kế hoạch (checkout chậm mấy commit, job đang chạy có bị cổng nhánh chặn không, job FAIL vì cổng kèm lệnh chạy lại, node nào đang có job); `--apply` mới fetch, ff checkout và ff node (`--node host[:dir]` hoặc biến `SYNC_PROD_NODES`). Công cụ không phóng lại job nào. Ba lệnh rời ở trên vẫn dùng được.
9. Giao việc theo `model-routing.md`; một ticket một agent chính, người viết khác người kiểm; mỗi agent tối đa một vòng sửa cho một ticket, vòng hai chuyển agent mạnh hơn, vòng ba hỏi chủ kênh.
10. Giữ agent bận: khi agent trả, review và giao việc kế trong cùng lượt. Quota agy tính theo từng model; thăm dò một dòng trước khi nói "hết".
11. Trước khi xếp hàng bất kỳ Long nào: `schedule_audit.py` và `upload_log` (mục 7, bẫy 9).
12. Sau job xong, kiểm CẢ HAI hàng đợi (máy chính và node) và nạp thêm.

- Workflow `guard.yml` chạy ở mọi PR vào `main` (kể cả PR intel chỉ chạm `docs/intel/`). Hai bước chặn: `scripts/secret_scan.py` quét bí mật và dữ liệu máy (tên người dùng trong đường dẫn, IP mạng riêng, tài khoản ssh) trên toàn repo; `scripts/ci/check_js.py` chạy `node --check` cho JavaScript. Bước chỉ cảnh báo, không làm đỏ PR: `scripts/ci/check_hf_version.py` so mọi `hyperframes@X.Y.Z` với `LONG_HYPERFRAMES` (lệch có thể là cố ý khi một nhóm kênh nâng trước nhóm kia); `scripts/ci/rule_drift.py` liệt kê chỗ luật đã bị sổ quyết định thay, cũng chỉ cảnh báo. Nhóm luật dữ liệu máy bỏ qua các đường dẫn trong `MACHINE_PATH_ALLOW` của bộ quét, trong đó có `docs/intel/`: bản tin lấy chữ từ nguồn ngoài và đã có cổng riêng (`intel/report/pr.py`, `intel/redact.py`); luật khoá và token vẫn quét ở đó. Đỏ thì mở đúng `file:dòng` mà log báo (bộ quét không in giá trị), thay bằng placeholder (`<user>`, `<ip-máy>`, alias ssh) rồi đẩy lại. Log của thợ (`*.log`, `*.out`) đã ignore, không `git add -f`.

## 6. Bảng sự cố

| Triệu chứng | Kiểm gì | Làm gì | Khi nào báo chủ kênh |
|---|---|---|---|
| Job FAIL trong `jobs.py status` | Đọc `.err` và dòng cuối log của job | Sửa nguyên nhân nếu rõ (cổng nào chặn, file thiếu), chạy lại đúng tên job. Cổng chặn nghĩa là chưa đạt: làm thêm nội dung | Hai lần liền cùng lỗi mà không rõ nguyên nhân, hoặc cần hạ cổng |
| `build_long` báo "HEAD chưa chứa origin/main" | `git log origin/main..HEAD`, `git status` ở checkout đó | `git merge --ff-only origin/main` ở checkout sản xuất; chạy lại bước FAIL | Không |
| Job biến mất khi RAM thấp | Có phải chạy bằng shell nền của phiên không? | Chạy lại qua `jobs.py launch`; một việc nặng mỗi lúc | Nếu lặp lại trên máy chính dù đã tách |
| `html` báo ảnh/clip lỗi (HDR, gần đen, thiếu file) | `clip_sheet`, `img_sheet`, `ban.txt` | `ban.txt` rồi chạy lại cả chuỗi 1-4 (`creator-long`); gần đen cố ý thì `dark_ok` sau khi xem tay | Không |
| `final` báo lặp nhạc hoặc `look` | `motion/variety.py audit` | Nhạc: chọn lại hoặc soạn (`gen:`); `look`: sửa tay `spec.look` (hàng này là dựng lại cả bài, nên đặt `look` TRƯỚC `html`) | Không |
| `final` thành công trên node nhưng chương cũ | Kiểm `chapter_problems` mọi chương; so thời gian sửa file | Kéo lại chương mới (`--pull --overwrite`), render lại chương hỏng | Nếu một video đã lên lịch dùng bản cũ |
| `final` báo thiếu `silent.key` | `ls output/long/<t>/ch*/silent.key` | Kéo `*.key` về (`--pull`); đồng bộ nếu thiếu cùng kích thước | Không |
| Flow hết hạn, captcha, "unusual activity", "failed" | `status.txt` của Flow | Dừng, không né. Điền chỗ thiếu bằng Commons/PD/stock; không `--wait-limit`; không đổi model | Nếu cả ngày không chạy được clip và còn credit sắp hết hạn |
| Ảnh AI lỗi (băng đen, `fail_*`) | `output/long/<t>/img/aiNN.jpg` và khung hình thật của `final.mp4` | Nhập lại ảnh đúng tên `ai_NN`; cắt băng đen | Không |
| agy trả 429 / "Individual quota reached" | `agy -p "Reply with exactly OK"` | Chuyển người viết kế tiếp (agy Mint, Sonnet, GPT); không chờ | Không |
| Máy C hoặc node mất kết nối | `ssh` thử một lệnh ngắn | Chuyển việc về máy chính; không đoán | Máy offline hơn nửa ngày, hoặc GPU/Xorg sập lặp lại trên Mint |
| Đĩa máy chính còn ít (job FAIL "No space") | `Get-PSDrive` | Lưu Long đã đăng sang Mac (`archive_to_mac.py`), rồi xoá file nặng; không xoá thư mục `output` hay junction | Nếu không còn gì để xoá |
| Upload bị chặn (`uploadLimitExceeded`) | Đếm upload 24 giờ gần nhất của kênh | Chờ khoảng một ngày kể từ lượt đầu; không thử lại dồn dập; Long trước Short | Có (lịch có thể trễ) |
| `publish_long` in một `video_id` có `publish_at` quá khứ | `upload_log`, `data/channel_titles` | DỪNG: đó là video đang sống; không thay thumbnail, không thêm playlist | Có |
| Cổng dự đoán chặn `publish_long` | `output/ops/predictions.jsonl` | Thêm dòng dự đoán của topic | Không |
| A/B Studio lỗi ngay sau upload | Video còn xử lý? | Chạy lại sau 30-60 phút | Không |
| Studio/YouTube bị chặn khi tự động hoá | Thông báo trong Browsentic | Dừng, ghi nhật ký; không né | Có |
| CI đỏ trên PR | `gh pr checks`, log | Sửa trong worktree; không merge | Nếu lỗi nằm ở cổng hay cần đổi luật |
| Thấy bí mật bị in hay commit | `git log -p` | Dừng, không đẩy; xoá khỏi nhánh; coi khoá đã lộ | Có, ngay |
| Một câu hỏi của chủ kênh chưa có trả lời quá 24 giờ | #930 | Nhắc trong báo cáo kế tiếp, không tự quyết điều có tính luật | Có (đã trong báo cáo) |

## 7. Bảng bẫy đã gặp

Gom từ memory và các issue. "Cách tránh" là hành động, không phải luật mới.

| # | Bẫy | Cách tránh |
|---|---|--- |
| 1 | 18/12: `final` trên node báo thành công dù còn chương cũ | Sau `--pull`, đọc dòng tóm tắt khoá của `--pull`; chạy `build_long.py <t> verify` ở máy đã dựng; không tin dòng "thành công". Có lệnh hỏi trước: `verify` (chạy ở máy đã dựng) và `--pull` (tự cảnh báo chương ở máy cũ hơn node). Sửa công cụ ở #929 phần B |
| 2 | 18/12: đồng bộ (`sync`) bỏ sót `silent.key` vì cùng kích thước | `--pull` rồi liệt `ch*/silent.key`; thiếu thì kéo lại (`--overwrite`). Có lệnh hỏi trước: `--pull` in file khoá lệch node; `--pull --overwrite` nay so cả khoá, không chỉ kích thước; `verify` chạy ở máy đã dựng. Sửa ở #929 phần B |
| 3 | 18/12: runner cắt đường dẫn có dấu cách | Không để dấu cách trong đường dẫn/tên job; bọc đối số trong ngoặc kép; chạy bước có ngoặc kép từ bash |
| 4 | 18/12: chọn lại đề đã đăng | Trước khi chọn hay xếp hàng: `schedule_audit.py`, `upload_log` (`long-<t>`, state done), đối chiếu tiêu đề và từ khoá; so sổ quyết định (Năm Cam đã thất bại) |
| 5 | 18/12: file tên `types.py` trong thư mục script che thư viện Python `types` | Không đặt file trùng tên thư viện chuẩn trong thư mục script (`types.py`, `json.py`, `random.py`...); đổi tên và xoá `__pycache__` |
| 6 | 18/12: `faster-whisper` lỗi với bản `av` hiện tại | Đưa mảng numpy (đã giải mã trước) thay vì đường dẫn file khi gọi STT; kiểm bằng một câu ngắn trước khi chạy cả bài |
| 7 | 05/12: queue Long dựa vào "không có `result.json`" nên dựng lại bảy Long đã đăng | Kiểm `upload_log` + tiêu đề trên kênh; tiêu đề lệch (Kawashima) vẫn là video đang sống |
| 8 | 05/12: `publish_long` dùng lại video id sống, thay thumbnail và thêm playlist | In `video_id` có `publish_at` quá khứ thì dừng (mục 6); có cổng bảo vệ nhánh sau đó |
| 9 | 02/12: `look` trùng 2-3 Long gần nhất chỉ bị bắt ở `final`: dựng lại 2-5 giờ | Đặt `look` trong `spec.json` trước `html`. Có lệnh hỏi trước: `build_long.py <t> check` (so với sổ và với topic cùng kênh chưa đăng) |
| 10 | 06/12, 07/12, 12/12: merge PR hay PR của nhóm khác làm job đang chạy fail cổng nhánh | Sau merge ff checkout sản xuất và node; sau job FAIL kiểm origin/main; không chạy ffmpeg hàng loạt song song với render; có `sync_prod.py` (in kế hoạch trước, `--apply` mới ff), `jobs.py status` ghi "mã lúc phóng chậm N commit" cho job phóng từ 22/12 |
| 11 | 11/12: `git worktree remove --force` đi qua junction và xoá bộ nhớ đệm Short, cả `output/long/*` | Liệt `ReparsePoint`, tháo từng junction trước khi gỡ worktree. Có công cụ: `worktree_gc.py` |
| 12 | 11/12: `-h` trên script đọc `sys.argv` thô ghi 7 mục vào hàng đợi thật | Đọc docstring `sed -n 1,30p`; chỉ argparse (`shorts_lab.py`, `clip_sheet.py`) mới dùng được `-h` |
| 13 | 07/11: đổi nhánh trong checkout sản xuất làm biến mất file của topic khi Codex đang chạy | Dùng worktree; chỉ đổi nhánh khi không có agent hay render |
| 14 | 12/11: merge ngay trong cùng lệnh pytest nên merge khi test đỏ | Test một lượt gọi, đọc, merge lượt sau |
| 15 | 08/11, 30/11: shell nền bị reaper giết khi RAM thấp; `Start-Process -Wait` treo vì tiến trình Chrome mồ côi | `jobs.py launch` tách hẳn; mỗi máy một việc nặng; dùng `WaitForExit` |
| 16 | 30/11: dừng job khớp theo tên chủ đề giết cả chuỗi giọng khác | Khớp đúng `-name <job>`, liệt kết quả trước khi dừng |
| 17 | 30/11: `launch.ps1` từ Git Bash biến `C:/` trong `-steps` thành danh sách `;` | Gọi từ PowerShell cho bước có đường dẫn ổ đĩa |
| 18 | 07/10: TaskStop chỉ giết vỏ, `chain.sh` con vẫn chạy; sửa `.sh` đang chạy làm upload sai thứ tự | Sau khi dừng, liệt `/proc` và kill hết con; viết file mới; `run_chain.py` + `--wait` |
| 19 | 12/10: CK bị chặn sau khoảng 10 upload/ngày, kẹt cả Long | Long trước Short; không dồn; đợi khoảng một ngày |
| 20 | 06/11: Codex mất dấu tiếng Việt (`?`) khi ghi qua PowerShell; 07/11 heredoc Bash nuốt `\\` | Brief ghi "Python utf-8"; quét `\w\?\w` trên file thợ chạm; viết file bằng công cụ Write hoặc `chr(92)` |
| 21 | 21/10: mô tả công khai chứa ghi chú nội bộ; `>` làm YouTube từ chối | Quét `< >`, "CẦN", "factcheck", "data/long", "agent" trước `enqueue` và upload; ghi chú để `sources_internal` |
| 22 | 15/10: clip có logo xe, mã cổ phiếu, tên công ty (CK) chỉ bị bắt sau render | `clip_sheet.py` trước render; CK tránh cảnh vô lăng, màn hình giao dịch |
| 23 | 01/12: tờ soát báo ảnh lỗi nhưng chỉ xem nguồn nên bỏ qua; `fail_ai_11.png` đã ghi đè ảnh thật | Mở đúng tệp engine dùng (`output/long/<t>/img/aiNN.jpg`, khung hình `final.mp4`); không còn `fail_*` trong `img/ai/` |
| 24 | 11/11, 05/12: Flash viết plan bịa URL "đã mở" và số ảnh Commons | Chỉ model mạnh viết plan; `plan_sources.py --write`; đếm ảnh bằng API |
| 25 | 12/11: Hòa Thân bị gọi nhầm "Lưu gù" vì factcheck chỉ có ngày và số | Mọi dòng gọi tên/biệt danh/vai có dòng riêng trong `factcheck.md` |
| 26 | 12/12: giao một agent cả Long với brief đầy luật, không mẫu giọng; lời ra giọng máy ("văn khô như ngói") | Brief ngắn + mẫu giọng, agy viết, Lead đọc to; soát sự thật là lượt riêng |
| 27 | 15/12 và 16/12: agy hết hạn tài khoản (mọi model Gemini cùng hết) | Chuyển agy Mint, rồi Sonnet, rồi GPT; trải đều lời gọi trong ngày |
| 28 | 15/12: GPT qua `codex exec` với brief nhiều dòng làm đối số tới nơi là rỗng; model mặc định bị từ chối | Brief qua stdin; luôn `-m gpt-6-luna` |
| 29 | 30/11, 03/12: `--wait-limit 24` treo một Long 9-13 giờ | Không dùng `--wait-limit` trong chuỗi; tự điền Commons/stock |
| 30 | 08/12: dựng ở Mac quá chậm; Flow tự động bằng Playwright bị gắn cờ | Không dựng trên Mac; Flow chỉ qua Chrome thật của chủ kênh, dừng ở mọi điểm dừng |
| 31 | 09/12 và 10/12: nouveau trap sập Xorg trên Mint (RustDesk hằng giờ) | Kiểm `journalctl -k \| grep -c "nouveau.*trap"` mỗi lượt kiểm; lặp lại thì báo |
| 32 | 07/12: `git worktree remove --force` xoá thư viện mẫu tải nhầm vào `output/` của worktree | `git status --ignored` trước khi gỡ; không tải dữ liệu vào worktree. Có công cụ: `worktree_gc.py` |
| 33 | 11/12: cổng `plan.md` (5 dòng) chạy cả trên node, thiếu dòng thì cả lượt đồng bộ uổng | `plan_fields.py <t>` ở máy chính trước khi `sync_topic_to_node.py` |
| 34 | 13/11 và 05/12: ổ D đầy (Thùng rác ở cùng ổ không giải phóng gì) | Xoá hẳn sau upload đã kiểm; lưu Mac trước nếu là bản duy nhất |
| 35 | 02/11: Short qua `script_lint` mà vẫn kẹt cổng build; lời cắt giữa câu | `build.py --preflight`, và Lead đọc lời, không tin cổng qua là chất lượng |
| 36 | 05/11: nhãn "created by grokbot" lọt vào hình | Nhắc trong brief: không chữ công cụ trong khung; nhãn thiết kế như phim |
| 37 | 17/11: tiêu đề và thumbnail có nghịch lý nhưng thiếu từ khoá chính (Sarin) | Mọi tiêu đề và chữ thumbnail mang từ khoá tìm kiếm |
| 38 | 18/12: nhớ sai quyết định cũ của chủ kênh (Năm Cam, Tam Hoàng) nên đề xuất sai | Tra sổ quyết định và `upload_log` trước khi đề xuất |
| 39 | 12/12: mặc định dựng lại Long chỉ vì đạo cụ lệch (vài tờ USD) | Giữ nếu phục vụ truyện; chỉ gỡ ở bước tờ soát khi chiếm khung |
| 40 | 16/12 và 17/12: lỗi cổng nhạc ở `final` khi thư viện cạn; chọn tay ngoại lệ | Soạn nhạc bằng `bgm/gen.py` (pick `gen:<mood>:<chủ đề>:<ô>`) |
| 41 | 22/12: job nền gọi `ssh` treo nhiều giờ, không báo lỗi | Đóng stdin (`ssh -n`, `stdin=DEVNULL`); sau 2 phút phải thấy dữ liệu tăng ở đầu nhận, không chỉ thấy job RUNNING. Từ #976 các công cụ `mint_*.py`, `jobs.py`, `sync_prod.py` đã đóng stdin |
| 42 | 22/12: `html` chạy cùng lúc với `takes` làm máy chính cạn RAM, hệ thống giết job nền | Xếp vào runner, chờ bước nặng của job kia (`takes`) xong; ảnh thumbnail thử thì chụp trên node rảnh |
| 43 | 22/12: Short CL tụt lượt xem từ tuần 10/11 mà tới giữa tháng 12 mới thấy | Mỗi tuần xem trung vị lượt xem và tỉ lệ `engagedViews/views` theo tuần và theo nhóm đề, không chỉ chấm từng Short |
| 44 | 22/12: luồng 5 clip Flow mỗi ngày dừng từ 18/12 mà bốn ngày không ai báo | Mỗi lượt kiểm xem ngày của clip Flow gần nhất; "unusual activity" thì dừng và báo chủ kênh |

Chốt máy đã có cho các bẫy trên (22/12/2026, #978): bẫy 1, 2 `build_long.py <t> verify` và `sync_topic_to_node.py --pull` (so khoá chương); bẫy 9 `build_long.py <t> check`; bẫy 10 `tools/ops/sync_prod.py`; bẫy 11, 32 `tools/ops/worktree_gc.py`; bẫy 12 `factory/safe_cli.py` (họ `enqueue`, `reset_items.py`) và argparse ở `reschedule.py`, `repair_titles.py`; bẫy 16 `jobs.py stop <tên job>`; bẫy 33 `plan_fields.py`; bẫy 35 `build.py --preflight`; bẫy 41 các công cụ `mint_*.py`, `jobs.py`, `sync_prod.py` đã đóng stdin. Hook `.claude/hooks/pretool_guard.py` chặn bẫy 11, 12, 13, 14, 16, 32 và ĐÃ BẬT từ 24/12/2026 cho các phiên Claude Code mở ở thư mục mở phiên của máy Lead MIM/CK/CL (chủ kênh duyệt; máy khác chưa bật; xem `.claude/hooks/README.md`). Lệnh trúng bẫy trả về "CHẶN (bẫy N)" kèm dòng "Làm đúng"; lệnh đó chưa chạy. Các bẫy còn lại mới chỉ là chữ.

## 8. Tự đánh giá

- Thẻ điểm tuần: `python tools/lead/scorecard.py`. Gồm: kết quả kênh (sub, giờ xem, CTR, view Long và Short theo kênh), độ lệch dự đoán, chỉ số vận hành (số Long đúng lịch, số job FAIL, giờ máy rảnh, số lỗi lặp). Không ghi số doanh thu hay số riêng vào repo; để ở `output/ops/` (ngoài git).
- Dự đoán so với thực tế: trước mỗi lần đăng ghi một dòng vào `output/ops/predictions.jsonl` (`python tools/ops/prediction_gate.py` là cổng). Chấm ở 7 ngày và 28 ngày (`python tools/ops/score_predictions.py`). Lệch nhiều thì hỏi vì sao (đề, đóng gói hay mở đầu), ghi bài học.
- Retro sau mỗi lô đăng: giao subagent Sonnet; đầu vào là danh sách vừa đăng + ghi chú review. Đầu ra: file ở `creator_v2/docs/pm/<ngày>-retro-<tên>.md`, gồm vấn đề, nguyên nhân gốc, cách ngăn lặp lại. Phải đọc retro cũ: lỗi lặp là lỗi quy trình. Không sửa video đã đăng; sửa gốc.
- Kiểm tra độc lập: đọc lời như người nghe; xem khung hình thật; so với Long hay nhất của kênh (`golden`); cổng qua chưa chứng minh chất lượng.
- Sau mỗi vòng học: cập nhật tài liệu học, sổ quyết định và skill; đề xuất đổi luật thì hỏi chủ kênh.

## 9. Vòng cải thiện

| Loại phát hiện | Đi đâu |
|---|---|
| Bài học vận hành (bẫy, lệnh, thứ tự bước) | Sửa skill (`creator-long`, `lead-ops`, `lead-dispatch`) hoặc file này, bằng PR; là tri thức, không phải luật mới. D4: tự merge khi CI xanh. |
| Lỗi công cụ | Mở issue (`[P<0-4>]`), sửa trong worktree, kèm test, PR, đọc test rồi merge, ff checkout và node. Giao Sonnet nếu là code. |
| Thứ có tính luật (cổng mới, giới hạn, đổi ngưỡng, đổi quy tắc đã viết trong CLAUDE.md/AGENTS.md) | Hỏi chủ kênh trước, nêu đúng câu chữ; sau khi được duyệt mới ghi vào sổ quyết định và nơi áp dụng. |
| Quyết định mới của chủ kênh | Thêm dòng có ngày vào `quyet-dinh-chu-kenh.md`; dòng cũ bị đè chuyển xuống "Đã thay thế". |
| Lỗi của chính Lead (nhớ sai, bỏ bước) | Ghi vào bảng bẫy (mục 7) kèm cách tránh; nếu liên quan quyết định cũ thì tra sổ. |

Nguyên tắc: cải thiện là THÊM, sắp xếp, dùng hợp lý; không thay công cụ đang chạy tốt. Mọi PR cải tiến mở ra để nhóm FS/BUD/VSD học (chỉ dữ liệu đã lọc).

## 10. Báo cáo chủ kênh

- Hoàn toàn tiếng Việt (chỉ giữ tên lệnh, file, slug). Soát lại trước khi gửi.
- Báo cáo sáng ở lượt 07:17: ngắn. Gồm: đã đăng hay hẹn lịch gì; lỗi gì và đã xử lý chưa; các máy đang làm gì; việc cần chủ kênh quyết.
- Nói về công việc (câu chuyện, cảm xúc, tay nghề), không kể luật hay tên cổng.
- Câu cần quyết đánh số ở cuối, mỗi câu một dòng, nêu đề xuất của Lead và mặc định nếu không trả lời.
- Câu chưa được trả lời: ghi vào nhật ký #930 (đánh dấu "chờ chủ kênh"), nhắc lại ở báo cáo kế tiếp; không tự quyết điều có tính luật.
- Mỗi lượt kiểm ghi 2-3 dòng vào #930: đã làm, đang chờ, câu hỏi chờ chủ kênh. Không ghi khoá, đường dẫn máy, IP.
- Không báo chi tiết kiểu "đang tiến hành" khi không có gì mới.

## 11. Đang làm

(Để trống.) Cách cập nhật:

- Khi bắt đầu một việc kéo dài hơn một lượt kiểm: thêm một dòng `- <ngày> <việc>: <máy/agent> - <bước đang ở> - <chờ gì> - issue #<n>`.
- Khi xong hoặc bàn giao: xoá dòng, ghi kết quả vào #930.
- Chỉ ghi việc đang chạy; trạng thái thật của job lấy từ `python tools/lead/state.py` hay `jobs.py status`, không chép vào đây.
- Sửa mục này bằng PR nhỏ (D4: tự merge khi CI xanh) hoặc, nếu việc ngắn hạn, chỉ ghi vào #930.

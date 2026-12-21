# Audit skill dựng video FS / BUD / VSD (21/12/2026, chỉ đọc)

Phạm vi: 10 skill `.claude/skills/*/SKILL.md` (+ references), skill toàn cục liên quan (`~/.claude/skills/writing-for-agents`, `faceless-explainer`, họ `hyperframes*`), đối chiếu code trên `main` (55ff647b) và nhánh `origin/docs/runbook-fs-bud-vsd` (PR #958: ADR-0019/0020/0021, `docs/ops/lead-runbook-fs-bud-vsd.md`, `docs/research/2026-12-21-audit-dieu-phoi.md`).
Không sửa file nào ngoài báo cáo này. Số dòng là số dòng trong SKILL.md hiện tại.

Không lặp lại phần audit điều phối 21/12 đã nêu (lead-dispatch Codex/merge, bảng Cổng thiếu O9, media_plan); chỉ trỏ tới và bổ sung chỗ mới.

---

## 1. Bản đồ

### 1.1 Bước → skill/tài liệu

| Bước | Long FS | Long BUD | Short FS | Short BUD | VSD (chỉ Short) |
|---|---|---|---|---|---|
| Vào vai Lead, đầu phiên | **không có skill**; `lead-ops` chỉ MIM/CK/CL (mô tả dòng 3). Runbook FS/BUD/VSD chỉ ở nhánh PR #958 | như FS | như FS | như FS | như FS |
| Chọn đề | long-video §1 (intel, hf_trends, hf_brief) + ADR-0019 (nhánh) | long-video §1 + ADR-0001 | shorts-lookup §2/§7, shorts-studio §4 | như FS | `pipelines/vsd/AUTOLOOP.md` (không skill nào trỏ tới) |
| Gói số liệu (`gen_facts.py → facts.json`) | **không có** (chỉ runbook bước 2) | **không có** | shorts-studio §6.1 (một dòng) | như FS | AUTOLOOP |
| plan.md + brief người viết | long-script §1 b1–3 + references/formats.md, writer-brief.md | như FS | — | — | — |
| Viết lời | long-script §1 b5 (+ dòng 15, 83), lead-dispatch §2 (trái), creator-long dòng 12 (trùng) | như FS | **không có** (chỉ memory PO 10/12 "giao agy") | như FS | AUTOLOOP (agy → `claude -p sonnet` → Gemini API) |
| Lint, chống lặp mở bài | long-script b6 | như FS | shorts-studio §6 (hook_lint) | như FS | AUTOLOOP |
| Đạo diễn hình (`director.md`, ADR-0020) | **không có trong skill BUD/FS**; chỉ `creator_v2/docs/pm/dao-dien-hinh-anh.md` + motion-library dòng 277 (phần CL) | như FS | — | — | — |
| Plan cảnh / kho hiệu ứng | long-video §4, motion-library | như FS | shorts-studio, motion-library §Short (lẫn vào) | như FS + motion-library 66-91 | studio.py |
| Ảnh/clip, tra kho, rebalance | long-video §4b, §5, §5b, §5c (~150 dòng) | như FS | shorts-studio "Tra kho" | như FS + hero_ledger | AUTOLOOP |
| Render + QA | long-video §6, `render_long.sh`, `qa_gate.py` | như FS | shorts-studio §6, `studio.py --qa` | như FS | pipeline.py |
| Soát từng câu sau render | **không có** (runbook bước 11; công cụ `perline.py` ở scratch) | như FS | — | — | — |
| Đóng gói, thumbnail, A/B | long-packaging + long-video §7 + long-script 95-101 (ba chỗ) | như FS | shorts-studio (cam_hung) | như FS | AUTOLOOP (SEO #854) |
| Đăng, hẹn giờ | long-video §8 | như FS | shorts-studio "Đăng" (chỉ nhãn AI), lead-dispatch dòng 60 (sidecar) | như FS | pipeline |
| Đo sau đăng | long-packaging §3 b6–7 | như FS | shorts-studio §"Sau khi đăng" | như FS | — |
| Kéo số tuần (API + Studio Playwright) | **không có** (runbook 3.1 ở nhánh) | như FS | như Long | như Long | — |
| Dọn | long-video §9 | như FS | — | — | — |

### 1.2 Skill trùng nhau

- **shorts-studio §1–§4 ≈ shorts-lookup §2–§6**: vibe kênh, bố cục 1080×1920, âm thanh BUD/FS, 6 dạng thắng + 4 dạng thua gần như chép nguyên văn (so shorts-studio:17-67 với shorts-lookup:31-115). Hai mô tả cùng kích hoạt khi "làm short FS/BUD".
- **Giọng FS/BUD (PO 28/11)** viết 3 lần: long-video:56-57, long-script:90-93, shorts-lookup:171-172; trong khi `docs/script/profiles/fs.md`, `bud.md` là nguồn chuẩn (chính shorts-lookup:139 nói thế).
- **Chuỗi người viết lời** viết 5 chỗ, 3 phiên bản: long-script:15, :52, :83; creator-long:12; lead-dispatch:45, :53 (trái hẳn); shorts-studio:198.
- **Thumbnail Long**: long-video:354-359 (thumb_cb.py, ADR-0005), long-script:95-101 (`hf_long_thumbnail.make_v2`, A/B/C cũ 21/10), long-packaging §2-§3. Công cụ chính khác nhau giữa hai skill.
- **A/B Test & Compare**: long-packaging:72-95 và :108-120 + creator-long:119-120.
- **Tra kho trước khi tạo ảnh**: long-video:154-159 và shorts-studio:136-145.
- **Không in credit / ai_faces / ai_realistic**: long-video:181, :362-368; shorts-studio:23, :120-126; long-video:121 nhắc lại lần ba.
- **Nội dung CL/MIM/CK nằm trong skill BUD/FS**: shorts-studio:177-200, motion-library:275-295, long-packaging:108-120 (thuộc creator-long).
- **Nội dung Short nằm trong motion-library** (skill kho cảnh Long): 66-91 (Short BUD 5 câu, Phase D), 125-158 (công thức Short v2/v3, nhạc, upload, novelty).

### 1.3 Skill ít/không ai gọi

- `lead-ops`, `lead-dispatch`: mỗi skill chỉ 3 tài liệu trỏ tới. Với Lead FS/BUD/VSD, `lead-ops` không đúng phạm vi, nên thực tế không có cửa vào.
- `long-script/references/gemini-prompt.md` (85 dòng): Gemini web đã rời chuỗi người viết (long-script:52), nhưng vẫn liệt kê ở :81 như tài liệu đang dùng.
- `long-script/references/evidence.md:73-81` (câu > 35 tiếng rơi nhanh): số liệu cũ, luật đã bỏ 17/11, không đánh dấu "lịch sử".
- `shorts-lookup/references/retro_2026-10-19.md`: retro một lần, không skill nào dùng.
- Skill toàn cục: `faceless-explainer/references/story-design.md` còn tồn tại (long-video:54 trỏ đúng). Không skill toàn cục nào riêng cho dự án.

---

## 2. Lệch với code và luật hiện hành

| # | file:dòng | Skill ghi | Thực tế (bằng chứng) |
|---|---|---|---|
| L1 | long-video:289-292, :298-299 | Trần Pexels FS .28 / BUD .25…; "`CAPS_SET = "current"` tới khi PO duyệt" | `tools/long/rebalance_config.py:155` `CAPS_SET = "community_1204"` (PO 04/12): FS pexels .45, video .35, public .25; BUD .40/.30/.30. Skill sai số và sai trạng thái |
| L2 | long-video:120 (+ docstring `tools/long/media_map.py:6`) | "40 giây đầu ≥ 8 hình" | `hf_batch_render.py:1932` `OPENING_GATE_MIN_IMAGES = 6` (PO 28/11); bảng Cổng của chính skill (:341) ghi 6 |
| L3 | long-video:177-179 | Clip: "chỉ model Omni 1.2 Flash" qua `webauto flow generate` | `tools/long/flow_clips.sh:6-18` chuỗi Gemini → Flow → Grok; `docs/ops/flow.md` Flow = Veo 3.1 Lite qua `tools/flow/flowloop.py`; memory 02/12 "Gemini>Flow>Grok". Ba nguồn ba câu |
| L4 | long-video:157, :224-226 | Thiếu ảnh: GrokBot (ChatGPT/Flow), `muse_images.py` | Runbook nhánh §5: ảnh AI = Codex CLI, dự phòng Grok/ChatGPT/Cloudflare/Leonardo/Bing; memory 26/11 "Flow CHỈ video" |
| L5 | long-video:37-38; lead-dispatch:11-13 | "merge PR intel/daily trước"; "Oracle không bao giờ tự merge" | `docs/intel/README.md:5, :48` Oracle tự merge sau kiểm thuật toán (PO 14/12, #778); commit 55ff647b |
| L6 | long-video:12-13, long-script:77, references/formats.md:110, long-packaging:35-36 | Long ≥30' khuôn nhân vật; cold open FS "một người tuổi X (nhân vật minh hoạ)"; khuôn tiêu đề "Ngoài Đời Thật" chung | ADR-0019 (nhánh): Long FS đề tra cứu tuổi/hạn, không nhân vật, không cảnh có người, tiêu đề mốc tuổi + cụm VIẾT HOA; PO 07/12 bỏ nhân vật giả định |
| L7 | long-script:36, :47 | "plan.md cho người dùng duyệt… Cổng: người dùng đã duyệt plan" | ADR-0021 điểm 4: chủ kênh duyệt đề/hướng, **Lead duyệt plan.md** |
| L8 | long-script:15; lead-dispatch:45, :53; creator-long:12; shorts-studio:198 | Lệnh agy một lượt `agy -p`; lead-dispatch "Gemini web… không giao Agy/Claude/Codex"; shorts-studio "không Claude" | Runbook nhánh bước 4: prompt bằng `creator_v2/scripts/viet_loi_v3.py … --dry-run`, chạy **nhiều lượt agy stream-json** (script ngoài repo), `gemini-4-neon-high` không còn nhận ở stream-json; Sonnet dự phòng (PR #862, 16/12); VSD AUTOLOOP dùng `claude -p --model sonnet` |
| L9 | long-script:64-67 | Bàn giao `build_X.py` với `say()/chap()/vis()` theo mẫu `build_B20.py` | Long hiện tại: `creator_v2/data/long/<slug>/{plan.md,brief_writer.md,prose.md,script.txt,director.md}` → `output/cl_staging/long/research/<id>/build_plan.py` gọi `tools/long_plan_build.py` (vd fs_2027_tamtai/build_plan.py:5, :787). long-video:146 cũng nói builder tập cũ không chạy lại |
| L10 | long-video:14-15 | "Mẫu: build_B1.py, build_F1.py" | Trái long-video:146 cùng file |
| L11 | long-script:95-101 | Thumbnail A/B/C bằng `hf_long_thumbnail.make_v2` | long-video:356-358 + ADR-0005: `tools/long/thumb_cb.py` là chính, `hf_long_thumbnail` chỉ dự phòng |
| L12 | motion-library:154 | "trần 24 upload/24 giờ/kênh → UploadPacingHold" | `youtube_upload.py:92` `GUARDED = {…: None}` (PR #749, bỏ trần 12/12) |
| L13 | motion-library:70-76, :131-136; shorts-studio:56-57; shorts-lookup:36 | Short BUD "công thức 5 câu", 80–102 tiếng ≈ 21–27 s, "Lời Phật 9 giây" là dạng thắng | PO 12/12 Short BUD v2: đa cảnh chuyển động, 30–45 s, bỏ luật ≤5 câu, tiêu đề ≤35 (memory project_bud_short_v2_1212). Không skill nào có v2 |
| L14 | shorts-studio:22; shorts-lookup:65 | "(docs/adr/0004)" làm căn cứ ảnh AI mặt Phật | ADR-0004 **đã huỷ 29/10** (dòng trạng thái của chính file). `docs/adr/README.md` bảng danh mục vẫn ghi 0004 "chấp nhận" |
| L15 | lead-dispatch:27 | "`loop_v4_ledger.sh` … tự ghi" | Không có trong `scripts/agents/`; vòng thợ chết từ 01/12 (audit điều phối) |
| L16 | lead-dispatch:3, :8, :42-49, :95-98, :103, :106 | Codex thợ chính + reviewer; "chủ kênh tự merge", "không tự merge"; attribution cố định | Đã nêu ở audit điều phối 21/12 mục "Lệch tài liệu" + đề xuất 5; Codex bỏ 08/12; PO 29/11 Lead tự merge |
| L17 | long-video:333-350 | Bảng Cổng "nguồn duy nhất" | Thiếu O8/O9 (`hf_batch_render.py:1927, :2104, :2261`), các cổng `media_plan check` (audit B10). Phần ngưỡng còn khớp (`PACE_MAX_STATIC=8`, `PACE_WARN_MOVING=15`, `PACING_BLOCK_PREFIXES`, `LOUD_TARGET`) |
| L18 | long-video:45-46 | `hf_brief.py` "tự chạy thứ Hai trong daily batch" | Batch tự động tắt từ 20/10 (memory project_auto_batch_disabled). Cần kiểm launchd trước khi sửa |
| L19 | shorts-studio:108 | "`hook_lint.py` trên plan" | File ở `library/tools/hook_lint.py`, không ở gốc repo |
| L20 | long-video:3 (mô tả) | "bản chuẩn 8–10 phút"; chỉ BUD/FS | Long hiện chia ngắn/dài theo chất liệu (memory 25/11), không mốc 8–10'. Mô tả cũng là nơi kích hoạt skill |
| L21 | long-packaging:71 | "Chọn 2 bản vào chung kết để PO duyệt" | ADR-0021: Lead quyết cách làm; packaging tự động (03/11). Cần chủ kênh xác nhận tiêu đề có còn qua PO |

Kiểm tồn tại: mọi đường dẫn còn lại mà 10 skill nêu (khoảng 120 file/lệnh) đều có trên đĩa, trừ: `scripts/agents/loop_v4_ledger.sh`, `hook_lint.py` ở gốc, `tools/long/opening_gate.py` (memory nhắc; thật ra ở `creator_v2/motion/long/opening_gate.py` cho CL, còn BUD/FS là `opening_gate` trong `hf_batch_render.py`), `tools/long/perline.py` / `stock_sheet.py` (chỉ ở scratch / research ngoài git). Luật độ dài câu: skill và code khớp (long-script:52, line-rules.md:8, `hf_batch_render.retention_issues` docstring dòng 977 "không đo độ dài câu").

---

## 3. Sediment và độ dài

| Skill | Dòng | Byte | Dòng dài nhất | Nhận xét |
|---|---|---|---|---|
| long-video | 388 | 54 331 | 1 056 | Sprawl. §4b–§5c (154-303, ~150 dòng) là tra cứu nguồn hình; §5 nhạc/âm (184-207); §8 đăng (361-384) |
| motion-library | 295 | 35 144 | 875 | ~90 dòng là Short (66-91, 125-158) và CL (275-295) |
| shorts-studio | 216 | 26 603 | 695 | ~45 dòng MIM/CK/CL (177-200); §1-4 trùng shorts-lookup |
| creator-long | 149 | 22 734 | 1 106 | Bốn dòng > 950 ký tự (12, 52, 80, 88) |
| shorts-lookup | 174 | 15 828 | 662 | Gần như bản sao shorts-studio + bằng chứng 10/2026 |
| long-packaging | 121 | 13 755 | 691 | §5 CL nên sang creator-long |
| long-script | 101 | 17 640 | **1 514** | Dòng 52 gộp chuỗi người viết + công cụ + luật dòng + quy trình prose |
| lead-dispatch | 120 | 9 773 | 442 | Lệch thực tế nhiều hơn sediment |
| motion-scene-dev | 112 | 15 688 | 475 | Sạch nhất |
| lead-ops | 37 | 3 087 | 380 | Gọn, sai phạm vi |

Lớp chồng cụ thể:
- long-video:11-13: tiêu đề "§0 (từ 01/10)… đọc trước" rồi khung "Mới hơn mục này (thắng khi lệch)": người đọc phải tự hoà hai lớp. :16 "Khung chương 3–6 phút/câu 34 tiếng cũ đã thay": chỉ nhắc luật đã chết. :19-24 "Preset C… CŨ, chỉ còn đúng cho plan đã render": nên xoá. :51-52 retention đo 01/10 "(đã thay)".
- long-video:251-254: tiêu đề in đậm "Nguồn cộng đồng TRƯỚC (PO 02/12)" ngay sau mặc định `archival_first` (PO 18/12): đọc lướt dễ hiểu ngược thứ tự. :255-263 reuse-first 04/12 cũng là chế độ phụ.
- long-script:10 dòng chú thích "mới hơn câu… trong long-video §0", :15/:17/:19 ba khung ngày (27/11, 07/12, 15/12) chồng trên quy trình §1; :15 tự tuyên bố "các mục dưới… là tham khảo cũ" nhưng §1 b3 (:36-38) và bảng §2 (:73-77) vẫn ghi 12–14 chương như luật.
- long-script:52 và :83 nói cùng một chuỗi người viết hai lần, kèm `sonnet_v3.py` "công cụ cũ giữ nguyên" và Gemini web "công cụ cũ": ba câu chỉ để nói cái không dùng.
- creator-long:12 kinh nghiệm 15/12 + 16/12 gộp trong một dòng 989 ký tự, trùng long-script.
- shorts-lookup:174 và shorts-studio:216 cùng một câu "Bài học gần đây (13/12/2026)".
- motion-library:125-158 "Công thức short v2/v3" (10–11/2026) chồng dưới quyết định Short BUD v2 (12/12) và viral #761 (13/12) mà không đánh dấu thay thế.
- No-op/ngôn ngữ cấm (theo writing-for-agents): "Tuyệt đối", "nghiêm ngặt", "KHÔNG làm lại" ở shorts-lookup:46, shorts-studio:29-36; long-video:388 đưa lệnh `rm -rf ~/.Trash/...` cho người dùng (memory 14/12 đã cho Lead tự đổ Thùng rác).

---

## 4. Thiếu

1. **Cửa vào Lead FS/BUD/VSD**: không skill nào; `lead-ops` mô tả "MIM/CK/CL". Runbook `docs/ops/lead-runbook-fs-bud-vsd.md` chỉ ở nhánh PR #958.
2. **Đạo diễn hình theo câu (ADR-0020)**: long-video không nhắc `director.md` hay `creator_v2/docs/pm/dao-dien-hinh-anh.md`; §5b vẫn coi `media_plan` là đường chính, trong khi runbook nhánh mục 7 nói "dùng có kiểm, không tin mù".
3. **Soát từng câu sau render**: runbook bước 11 (khung giữa mỗi câu có media, tờ 8×6), memory "Soát từng câu stock Long BUD"; công cụ `perline.py` ở scratch, hardcode offset. long-video §6 chỉ có tờ 15 s.
4. **Kiểm trước render**: `checks_only` mọi chương, giấy phép Commons (`by`), trùng file giữa chương, freeze stock. Chỉ có ở audit; skill chưa có bước.
5. **agy nhiều lượt**: lệnh stream-json, tên model hiện hành, nơi để script (đang ngoài repo). long-script chỉ có lệnh một lượt.
6. **Codex CLI tạo ảnh** (PO 21/12, ~1 phút/ảnh, `< /dev/null`, ngoài sandbox): chỉ có trong memory và một dòng runbook nhánh.
7. **Kéo số tuần + Studio qua Playwright** (`python -m webauto studio collect --profile studio|studio_bud`, `hf_shorts_report.py`, `tools/ops/scorecard.py`): chỉ runbook nhánh 3.1. long-packaging chỉ có `studio abtest`.
8. **VSD**: không skill nào trỏ `pipelines/vsd/AUTOLOOP.md`; Lead "soạn chủ đề" (`topics/*.json` qua PR) không có hướng dẫn; `docs/script/profiles/vsd.md` tự nói "chưa có hồ sơ lời riêng".
9. **Lời Short FS/BUD**: người viết (agy, PO 10/12) và Short BUD v2 (12/12) không có trong skill.
10. **Gói số liệu Long** (`research/<id>/gen_facts.py → facts.json, tables.json, factcheck.md`): bước có thật, chưa có khuôn.
11. **Builder từng tập** (`research/<id>/build_plan.py`): mẫu đang dùng thật không được mô tả; skill còn trỏ `build_B1/F1/B20`.
12. **Quy trình ADR từ góp ý chủ kênh** (ADR-0021): chưa skill nào trỏ.
13. Sau đăng: `hf_cleanup.py` chạy tay (memory), `slot_guard audit` có, retro `output/cl_staging/retro/<ngày>.md` không có trong long-video §9.

---

## 5. Đề xuất sửa

Nguyên tắc (writing-for-agents): mỗi ý một nguồn sự thật, các chỗ khác trỏ tới; số/ngưỡng lấy từ code thì trỏ hằng số, không chép; xoá cả câu khi nó chỉ nói về thứ đã bỏ; mô tả skill là con trỏ, sửa trước.

### P0 (sai, dẫn agent làm sai ngay)

1. **long-video:289-292, :298-299** (L1): xoá bảng số trần; thay bằng một câu "Trần theo loại: `tools/long/rebalance_config.py` (`CAPS_SET`, `_CAPS`); đổi ở đó". Không chép số.
2. **Chuỗi người viết lời một nguồn** (L8): đặt một mục "Người viết" duy nhất ở `long-script` (hoặc `creator_v2/docs/pm/viet-loi-long.md` nếu muốn chung 6 kênh) gồm: agy nhiều lượt (lệnh stream-json, model hiện hành, nơi để script sau khi đưa vào repo), agy máy hai, Sonnet theo `claude_viet_loi.md`, GPT `codex exec -m gpt-6-luna` qua stdin. Rồi:
   - long-script:15 → bỏ lệnh và chuỗi, giữ một câu trỏ;
   - long-script:52 → chỉ trỏ; xoá câu `sonnet_v3.py`, Gemini web, "không dùng Auto/Browsentic/Flow";
   - long-script:83 → xoá (trùng);
   - lead-dispatch:45, :53 → sửa hàng "Lời đọc" thành trỏ tới mục trên; bỏ "không giao Agy/Claude";
   - creator-long:12 → một câu trỏ, giữ riêng bẫy 429 "Individual quota" nếu chưa có ở nguồn;
   - shorts-studio:198 → trỏ; bỏ "không Claude".
3. **ADR-0019** (L6): long-script references/formats.md:110 đổi cold open FS sang "nghịch lý của chính tuổi/hạn, ngôi bạn, không người"; long-script:74 hàng (b) theo cung bài ADR-0019 mục 3; :77 hàng (e) ghi "chỉ BUD"; long-video:12-13 ghi "khuôn nhân vật chỉ còn BUD (ADR-0019)"; long-packaging:35-36 ghi phạm vi BUD/CL, FS theo L1 + ADR-0019 mục 5.
4. **ADR-0021** (L7): long-script:36 và :47 "Lead duyệt plan.md; chủ kênh duyệt đề". Thêm một dòng trỏ quy trình ADR vào cửa vào Lead (mục 6 dưới).
5. **lead-dispatch** (L5, L15, L16): làm đúng đề xuất 5 của audit điều phối, cộng: xoá :11-13 (Oracle tự merge, đọc `docs/intel/README.md`), xoá câu `loop_v4_ledger.sh` ở :27, sửa mô tả :3 bỏ Codex. Bảng định tuyến lấy theo runbook nhánh §5 (một nguồn), skill chỉ giữ luật ticket/vòng sửa.
6. **Cửa vào Lead FS/BUD/VSD**: sau khi PR #958 merge, sửa mô tả `lead-ops` thành router hai nhánh: "Lead MIM/CK/CL → `docs/ops/lead-runbook.md`; Lead FS/BUD/VSD → `docs/ops/lead-runbook-fs-bud-vsd.md`", mỗi nhánh một checklist đầu phiên ngắn. Không chép runbook vào skill.
7. **Nguồn ảnh/clip** (L3, L4): long-video:157, :177-179, :224-226 thay bằng con trỏ: clip → header `tools/long/flow_clips.sh` + `docs/ops/flow.md`; ảnh → runbook nhánh §5 (Codex CLI chính). Bỏ "chỉ Omni 1.2".
8. **long-video:120** (L2): "≥ 8 hình" → bỏ số, trỏ `OPENING_GATE_MIN_IMAGES`; sửa docstring `tools/long/media_map.py:6` cùng PR.

### P1 (lệch, trùng gây chọn nhầm)

9. **Gộp shorts-lookup vào shorts-studio**: chuyển §2 (6 dạng), §7 (ma trận 4D), §9 (bộ kiểm) sang `shorts-studio/references/lookup.md`; xoá §1, §3-§6, §8 vì trùng shorts-studio §1-§4; xoá skill shorts-lookup hoặc để mô tả trỏ sang. Một skill Short cho FS/BUD.
10. **Short BUD v2 + ADR-0004** (L13, L14): thêm vào shorts-studio §4 một mục "BUD Short v2 (PO 12/12)" làm nguồn; đánh dấu "Lời Phật 9 giây" theo số liệu thật hoặc bỏ; sửa shorts-studio:22, shorts-lookup:65 bỏ "(docs/adr/0004)", ghi "PO 23/10, luật 17". Cập nhật `docs/adr/README.md` dòng 0004 thành "đã huỷ".
11. **Đẩy nội dung sai skill**: motion-library:66-91 + :125-158 → `shorts-studio/references/legacy-short-v2.md` (đánh dấu lịch sử) hoặc xoá phần đã thay; motion-library:275-295, shorts-studio:177-200, long-packaging:108-120 → `creator-long/references/`. motion-library còn lại thuần kho cảnh Long.
12. **long-script:95-101** (L11): xoá cả mục, một dòng trỏ `long-packaging`.
13. **long-script:64-67, long-video:14-15** (L9, L10): thay `build_X.py/say()` bằng luồng thật: `creator_v2/data/long/<slug>/` (plan.md, brief_writer.md, prose.md, script.txt, director.md) → `research/<id>/gen_facts.py`, `build_plan.py` → `long_plan_build.py`. Hoàn tất bước có tiêu chí xong, như runbook bước 2-7.
14. **Đạo diễn + kiểm trước/sau render** (thiếu 2-4): thêm vào long-video §5b ba bước có tiêu chí xong: (a) `director.md` đã Lead duyệt (ADR-0020); (b) kiểm trước render: `media_plan check` + giấy phép + trùng file mọi chương (khi audit P0-1 có lệnh); (c) soát từng câu sau render (khi `perline` vào repo, audit P0-2). Trước khi có công cụ, ghi lệnh tạm trong runbook, không trong skill.
15. **Bảng Cổng** (L17): long-video:333-350 thêm O8/O9 và một dòng "cổng `media_plan check`: xem `media_plan.py check --help`", hoặc đổi tiêu đề thành "các cổng chặn hay gặp; nguồn: `PACING_BLOCK_PREFIXES`, `qa_gate.py`, `media_plan.check`" để không tự nhận "nguồn duy nhất".
16. **long-video:37-38** (L5): "Đọc `docs/intel/latest/<kênh>.md` (Oracle tự merge, xem `docs/ops/intel.md`)".
17. **VSD**: thêm một dòng trỏ `pipelines/vsd/AUTOLOOP.md` (Short VSD tự động, Lead soạn `topics/*.json` qua PR) vào cửa vào Lead và vào shorts-studio §"Đăng".
18. **Codex CLI ảnh, Studio collect, agy nhiều lượt** (thiếu 5-7): ghi một nguồn mỗi thứ (đề xuất: `docs/ops/codex-images.md`, runbook 3.1 cho Studio, mục "Người viết" ở P0-2 cho agy), skill chỉ trỏ.
19. **motion-library:154** (L12): xoá câu trần 24 upload/24 giờ.

### P2 (sediment, độ dài, nhỏ)

20. **long-video còn ≤ ~150 dòng**: tách `references/media-sources.md` (§4b, §5c, phần nguồn ở §5: dòng 154-170, 232-303), `references/audio.md` (184-207), `references/publish.md` (§8: 361-384). SKILL giữ các bước §1→§9 + tiêu chí xong mỗi bước.
21. Xoá long-video:16 (luật đã thay), :19-24 (preset C cũ), :51-52 (retention 01/10); viết lại :11-13 thành một câu hiện hành; :251-263 gộp thành "chế độ phụ: `--priority community_first | ai_first`, reuse-first khi thiếu lượt AI" dưới mặc định `archival_first`.
22. long-script: gộp ba khung ngày :15/:17/:19 vào quy trình §1 (mỗi ý vào đúng bước), xoá :10; tách dòng 52 thành các ý ngắn theo bước; :81 và `references/gemini-prompt.md` chuyển xuống "lưu trữ" hoặc xoá; `references/evidence.md:73-81` thêm một dòng "số đo 10/2026, luật độ dài câu đã bỏ 17/11".
23. Giọng FS/BUD: xoá long-video:56-57, long-script:90-93, shorts-lookup:171-172; một con trỏ tới `docs/script/profiles/fs.md` / `bud.md` (bổ sung vào đó nếu thiếu ý).
24. Tra kho + credit + ai_faces: giữ một bản (đề xuất long-video `references/publish.md` và `library/tools/assets.py --help`), shorts-studio trỏ tới.
25. creator-long: tách bốn dòng > 950 ký tự (12, 52, 80, 88); :126-129 ghi rõ máy C còn dùng cho CL hay đã bỏ (lead-dispatch:54 nói bỏ 12/11).
26. long-video:3 mô tả: bỏ "bản chuẩn 8–10 phút", nêu nhánh kích hoạt (làm Long BUD/FS: chọn đề, hình, render, đăng); long-video:388 thay `rm -rf` bằng quy ước memory 14/12 (Lead tự đổ Thùng rác khi thiếu đĩa) + `hf_cleanup.py`; :352 "chờ duyệt hold" xác nhận còn áp dụng không (C27 đăng không chờ).
27. long-video:45-46 (L18): kiểm launchd/cron rồi sửa "tự chạy thứ Hai". shorts-studio:108 (L19): ghi đường `library/tools/hook_lint.py`. long-packaging:71 (L21): hỏi chủ kênh tiêu đề có còn qua PO.
28. Ngôn ngữ cấm/tuyệt đối (shorts-lookup:46, shorts-studio:29-36): viết lại theo đích dương (vd "Phụ đề nằm dưới y = 1490").

Thứ tự làm gợi ý: chờ PR #958 merge → một PR P0 (1-8, chỉ sửa skill + docstring media_map) → một PR P1 gộp Short (9-11, 19) → một PR P1 luồng Long (12-18) → P2 khi rảnh. Mỗi PR chạy `grep` lại các đường dẫn đã trỏ.

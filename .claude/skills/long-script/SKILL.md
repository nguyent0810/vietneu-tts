---
name: long-script
description: "Viết hoặc sửa kịch bản lời đọc Long BUD (Phật giáo) và FS (Phong Thuỷ / tử vi) cho TTS VieNeu: khuôn v3 (agy chính, agy máy thứ hai, Claude Sonnet dự phòng, rồi GPT), giọng kể cho tai, plan.md, luật dòng TTS, long_script_lint.py, soát sự thật, khuôn nhân vật, Đêm nghe (--kind night). Không dùng cho Short."
---

> Phạm vi: kênh FS, BUD (và VSD khi skill ghi rõ).

# Kịch bản video dài BUD / FS

Skill này lo **chữ**: từ ý tưởng đến `script[]` của plan. Phần hình, render, đăng là skill `long-video`
(đọc §3 Soát sự thật, §4 Plan của nó). Luật dòng chi tiết hoá checklist giữ chân của `long-video` §2.
Khung chương của bản trụ ~30 phút lấy quyết định 21/10 (mục 0), mới hơn câu "chương 3–6 phút" trong `long-video` §0.
Mỗi luật có nguồn: `references/sources.md` hoặc `references/evidence.md` (B3, B5, F1, F3, F4, F6) và
`output/cl_staging/long/phan_tich_long_2026-10-21.md`.


> **27/11/2026 (PO):** lời Long viết theo khuôn v3 `docs/prompts/long-v3/` bằng agy (`agy -p "<prompt>" --disable-slash-commands --sandbox --print-timeout 1200s < /dev/null`); agy hết hạn mức thì theo thứ tự dự phòng ở bước 5 (agy máy thứ hai → Claude Sonnet → GPT; cập nhật 16/12) (ít luật, xoay cách triển khai, có kịch tính; Long vừa thay Long ngắn, Long dài nhiều hồi). Biên tập nhẹ tay, chỉ sửa thông tin cần chính xác. Độ dài theo chất liệu. Các mục dưới về ngân sách tiếng (nay là thời lượng dự kiến), khung 12–14 chương là tham khảo cũ, không bắt buộc.

> **07/12/2026 (PO):** lời MỚI của BUD/FS không dùng nhân vật giả định, kể theo góc người xem. FS: ngôi "bạn", năm sinh/chi của chính người xem + bảng tự dò, cần người thì người thật có nguồn. BUD: chỉ người trong kinh/Jātaka kèm số hiệu, cảnh đời thường nói với "bạn". Luật, ví dụ câu mở, ba điều cấm: `docs/prompts/long-v3/kenh_luat.md` mục "Kể theo góc người xem". Bài viết trước 07/12 giữ nguyên; chỗ nào bên dưới nhắc nhân vật phỏng dựng/hư cấu chỉ còn áp dụng các bài ấy.

> **15/12/2026 (PO):** trước khi viết, đọc gói cảm hứng giọng kể `docs/prompts/long-v3/doc_truoc_khi_viet.md` (ví dụ, không phải luật; `viet_loi_v3.py` tự chèn vào prompt); nền nghiên cứu: `docs/research/2026-12-15-audio-script-long-trieu-view.md`.

## 0. Chuẩn lời đọc và hồ sơ

Đọc [lõi audio-script §1–10](../../../docs/script/audio-script.md); thời lượng dự kiến theo [giọng đo](../../../docs/script/voice-rates.md). Chọn [Long chuẩn](../../../docs/script/profiles/long-standard.md) hoặc [nhân vật](../../../docs/script/profiles/long-nhan-vat.md)/[đêm nghe](../../../docs/script/profiles/night.md), cộng [BUD](../../../docs/script/profiles/bud.md)/[FS](../../../docs/script/profiles/fs.md); tra cứu/tuyển tập/Q&A có delta riêng trong mục hồ sơ. Các heuristic nghề kể là CB/gợi ý, không bắt đệm câu hay sửa chữ để chiều regex.

Mở bằng hình (PO15/11) giữ ở long-video §4: 10 giây đầu clip/pano/ảnh camera, không chữ khoá/thẻ chữ. Câu trọn đi theo ý; nhịp hình 120 giây đầu theo bảng **Cổng** ở `long-video` §6, không ép thời lượng câu. Cổng hình không đổi.

## 1. Quy trình — làm theo thứ tự, mỗi bước có cổng
1. **Brief** (5 dòng, ghi đầu `plan.md`): format (a/b/c/d/e ở §2) + thời lượng dự kiến (không ép số tiếng);
   câu chiến lược **"Video này nói với [ai] rằng [thông điệp]"**; neo tìm kiếm (`hf_trends.py`, `briefs/<kênh>.md`,
   `hf_novelty.py check`); câu khán giả gõ tìm (dùng làm tiêu đề chương); motif. Đóng gói tiêu đề & kiểm lời hứa: xem skill `long-packaging`. *Cổng*: nói được thông điệp trong 1 câu.
2. **Gói nghiên cứu** (phương pháp skill `research`: nguồn gốc, mỗi khẳng định một nguồn). Liệt kê sự kiện kèm nhãn
   `[kinh số…] [chú giải] [truyền thống] [truyền thuyết] [sử: sách] [dân gian] [code]`. BUD: mọi lời Phật đối chiếu
   `.venv/bin/python hf_sutta.py <uid> "<cụm>"` (kệ Tiền Thân: `hf_sutta.py ja<N>`); FS: can chi / nạp âm / tuổi âm / sao hạn
   **sinh bằng code** (`canchi`, `amlich`, `batrach`, `saohan`, `tuvi_year` trong `fs_calendar/`), lời quẻ chỉ từ
   `hf_kinhdich.py`. *Cổng*: sự thật cứng/lời trích có trong gói; phỏng dựng/giọng kể theo hồ sơ BUD, không bắt nguồn cho mọi câu không khí.
3. **plan.md cho Lead duyệt, trước khi viết một dòng lời** (docs/adr/0021; chủ kênh duyệt đề). Khuôn `references/formats.md` §1 (vì sao chọn đề,
   đóng gói, cung A→B, cold open, bảng vòng, mô-típ, 12–14 chương, hình thức lộ trình, mốc 50% và 75%).
   Khuôn nhân vật (BUD) dùng §7 (12–16 chương, ≥ 30 phút), không dùng dàn 12–14 của §1.
   Chép bảng vòng vào plan JSON: `"vong": [{"mo": "câu hỏi mở", "dong": "cụm chữ nằm ở chương đóng"}]`.
   Long mới ghi thêm 5 dòng trong `output/cl_staging/long/research/<id>/plan.md` (#672), mỗi dòng không rỗng:
   `dạng:` (kể chuyện / giải thích / tra cứu / nghe nền / tin tức), `khuôn:` (khuôn tiêu đề-nội dung, có thể kèm mã thử
   `H<số>`), `cụm cầu:` (cụm đề có người xem sẵn), `lăng kính:` (một câu: vì sao người Việt bình thường bấm vào),
   `bằng chứng cầu:` (video công khai cùng khuôn; ưu tiên dẫn báo cáo intel `intel <YYYY-MM-DD> <kênh> đề#<n>` hoặc
   video đối thủ bứt phá `<video_id> ×r` (feed FreshRSS / `docs/intel/daily/…`, long-video §1); không có thì ghi "không có" và coi là cược). Hoặc khoá
   `"plan_fields": {"dang","khuon","cum_cau","lang_kinh","bang_chung_cau"}` trên phần tử plan JSON. Thiếu thì
   `hf_batch_render.py` không render (`tools/ops/plan_fields.py <id>` để tự kiểm; `--skip-plan-fields "<lý do>"` chỉ khi PO cho).
   *Cổng*: Lead đã duyệt plan. Chưa duyệt thì chưa viết lời.
4. **Beat sheet** (`references/formats.md` §6 mẫu), bám plan đã duyệt: mỗi chương một dòng — phút, vai (móc / căng /
   bước ngoặt / trả / bài học / cầu nối), kỹ thuật có tên, cảm xúc, vòng mở/trả, chi tiết giác quan, câu kết là câu móc.
   Dòng nhịp: `cảnh-HỎI-trả-chương-chuyện-ĐỈNH-lặng-cầu nối…`. *Cổng*: xoá hết dòng bằng chứng mà thông điệp vẫn đứng;
   xoá dòng thông điệp mà video vẫn "chạy" nghĩa là nó chỉ là bản liệt kê (story-spine §2).
5. **Viết văn xuôi tự do, đọc thử rồi mới viết tiếp.** Người viết nháp mặc định (PO 27/11): **agy** theo khuôn v3 (lệnh ở khung 27/11 đầu file). Dự phòng khi agy hết hạn mức (chủ kênh 16/12/2026, PR #862), theo thứ tự: **agy máy thứ hai** (tài khoản thứ hai) → **Claude Sonnet qua subagent** theo `docs/prompts/viet_loi/claude_viet_loi.md` (3 lượt: viết, trau chuốt, bổ sung; luật kênh + gói đọc trước in bằng `creator_v2/.venv/bin/python creator_v2/scripts/claude_viet_loi_goi.py <KÊNH>` từ gốc repo) → **GPT** qua `codex exec` (`creator_v2/docs/pm/viet-loi-long.md`). Opus chỉ điều phối và duyệt, không tự viết lời. Gemini web (`gemini_chat.py`, `references/gemini-prompt.md`, PR #500) không còn trong thứ tự dự phòng, chỉ giữ làm công cụ cũ. Không dùng Auto (bỏ ý bắt buộc), không gửi qua Browsentic, không dùng tool Flow "Viết lời đọc" cho FS/BUD. Lead biên tập cuối mọi bản nháp (câu ngầm, cắt sáo ngữ và tính từ dồn, mô-típ, soát từng con số): chất lượng ra ở khâu này. `tools/long/sonnet_v3.py` (PO 12/12, `docs/prompts/long-v3/sonnet_du_phong.md`) là công cụ Sonnet cũ, giữ nguyên; đường chính cho Sonnet nay là mẫu `claude_viet_loi.md`. Không giao Sonnet biên tập bản agy. Luật dòng theo `references/line-rules.md` (độ dài, số, nhịp, chữ khoá, thoại, giác quan, ngôi thứ hai,
   bẫy TTS). Viết trước CH00–01 trong `prose.md`, tiêu đề `## …`; chạy `.venv/bin/python tools/prose_to_script.py prose.md script.txt` → dựng plan qua `tools/long_plan_build.py --script` → Lead đọc thử `.venv/bin/python tools/tts_sample.py <plan.json> --only <id> --chapters 0 1` → viết tiếp. TTS nguyên câu, không tách vế; Long BUD/FS/VSD không giới hạn độ dài câu, máy không cảnh báo, không chặn (PO 17/11); câu dài thì nghe thử bằng tai. Bỏ quota câu ngắn khỏi lint/retention, chỉ còn gợi ý nhịp. Cổng hình giữ nguyên; bridge chưa có đổi ảnh ở mốc từ giữa dòng (xem lõi §5).
   Truyện: `references/story.md` (mẫu kể trung thành nguồn, nhãn truyền thuyết).
6. **Tự soát bằng lint** — 0 LỖI, mỗi CẢNH BÁO sửa hoặc ghi lý do trong docstring của builder. Trước lint, chống lặp với 8 Long gần nhất cùng kênh: `python tools/long/opening_dedupe.py <id>` (hoặc `--script nhap.txt --series fs|bud`); `MO_DAU_TRUNG` / `TEN_TRUNG` thì viết lại cảnh mở, đổi tên trước khi làm hình. Cách triển khai xoay trong `docs/prompts/long-v3/cach_trien_khai.md`, không lặp 5 bài gần nhất; bài viết bằng agy, Sonnet hay GPT lấy và ghi cách ở sổ xoay chung: `.venv/bin/python tools/long/cach_ledger.py pick FS|BUD|VSD [--record <id> <CÁCH>]`. Từ 07/12 lint thêm CẢNH BÁO `cau_khuon_lap` (câu lặp gần nguyên văn so với 5 plan gần nhất cùng kênh) và `media_plan.py check` chặn Long mới mở trùng chữ ký cảnh mở (`"opening_repeat_ok": "<lý do>"` trong plan để cho qua):
   ```bash
   .venv/bin/python long_script_lint.py nhap.txt                       # bản nháp: mỗi dòng một câu đọc, **tiêu đề chương**
   .venv/bin/python long_script_lint.py output/cl_staging/long/plan_long_wNN.json --only <id> --strict
   .venv/bin/python long_script_lint.py <plan> --only <id> --kind night   # Đêm nghe lời Phật dạy
   ```
   Danh mục mức kiểm ở [lõi §9](../../../docs/script/audio-script.md#9-adapter-và-mức-kiểm); runner retention vẫn CB. Clock thật chỉ khi kiểm manifest khớp bản lời/giọng; cùng số dòng chưa đủ.
7. **Soát sự thật** (long-video §3, bắt buộc): đọc lại từng câu có "kinh", "Phật dạy", "Ngài nói", con số, năm sinh;
   sự thật/lời trích thiếu căn cứ thì sửa; diễn giải/phỏng dựng theo hồ sơ, không đồng nhất với claim thật. FS: chạy lại code sinh số, so từng con số trong lời đọc.
8. **Bàn giao** `script.txt` (mỗi dòng một câu, thẻ chương là dòng in đậm trọn) cho builder `output/cl_staging/long/research/<id>/build_plan.py`:
   nó gọi `tools/long_plan_build.py --script … --id … --series bud|fs --base … --out …` rồi gắn `visuals`/`media` theo câu (skill `motion-library`).
   Ngắt nghỉ, giọng hai, tốc độ khai trong `tts` của plan, SAU khi `long_plan_build.py` chạy (nó đặt lại `pauses`, bỏ `tempos`); số câu tính từ 1:
   - `tts.pauses` `{"12": 1.4}`: giây nghỉ sau câu 12. Không khai thì `hf_voice.default_pause` tự nghỉ theo thẻ chương, câu hỏi, dấu câu.
   - `tts.alt` `{"voice", "engine", "style", "tempo", "lines": [17, 18]}`: giọng hai cho các câu trích kinh. `alt` chép từ plan mẫu còn mang số câu cũ: ghi lại `lines`.
   - `tts.tempo` là tốc độ cả bài, `tts.tempos` `{"30": 0.84}` cho từng câu. Sửa lời một câu thì `pauses`/`tempos` của câu đó bị bỏ kèm cảnh báo, đặt lại.
   - Dòng `[im]` / `[hit]` trong `script.txt`: nhịp lặng / nhấn ngay trước câu kế (`beats`).
   Plan Long mới đi qua `save_plan_rows` nhận thêm 1–3 cảnh style #258 trong `visuals` (skill `long-video` §4): sau giây 40, tối đa 3, không liền nhau, đúng bảng kênh. Viết tay thì cùng dạng, hoặc `"style_suggest": false`. Ví dụ FS: `"41": {"type": "woodcut", "text": "Cổng thành · còn đứng", "motif": "gate", "tone": "dark", "steps": [{"at": 41, "word": "cổng"}]}`. Field từng style: skill `motion-library` mục #258.
   Chạy builder -> lint lại trên plan -> long-video §4 trở đi.
   Render ≈ 1,7× thời lượng (60 phút ≈ 1 giờ 40), TTS cache theo câu: sửa chữ sau render chỉ tốn câu đã sửa.

## 2. Năm format (chi tiết, khung thời gian, beat sheet mẫu: `references/formats.md`)
| Format | Dài | Xương sống | Nguồn mẫu |
|--------|-----|-----------|-----------|
| (a) BUD Truyện Tiền Thân | ~30' | 1 truyện sâu, 12-14 chương khoảng 2 phút, vẫn đủ 5 phần Tiền Thân (hiện tại, quá khứ, kệ, nhận diện, bài học). Cold open = khoảnh khắc căng nhất | Quang Vô Sắc TV tập 1 (45', 180 nghìn view/27 ngày); bản mình giữ ~30 phút (21/10) |
| (b) FS Tử vi trọn đời tuổi X + 2027 | ~30' | cold open là nghịch lý của chính tuổi/hạn, ngôi "bạn" (docs/adr/0019), gọi năm sinh/chi trong 30 giây, rồi 12-14 chương khoảng 2 phút (bản mệnh, sao hạn nam/nữ, giai đoạn đời, tháng, quý nhân) | đối thủ "Quý Hợi 1983" 30-58'; FS 30 phút của kênh rơi 75–92% trong 90 giây đầu |
| (c) FS Hỏi-đáp | ~30' | mỗi câu hỏi tìm kiếm = một chương khoảng 2 phút, **trả trong 2 câu đầu chương**, 12-14 câu | "Lọ hoa bàn thờ đặt bên trái hay phải" 36-47' (425 nghìn view) |
| (d) BUD Đêm nghe | 90' | ngoại lệ: êm, không móc gắt, 10-12 chương 7-9'; lint `--kind night` | "Đêm nghe lời Phật dạy" 63-143' (5-7 triệu view) |
| (e) BUD Khuôn nhân vật | ≥ 30' | một người thật, một hành trình; cold open có thời điểm hoặc địa điểm; 2–3 câu hỏi hẹn chương; 12–16 chương. Plan `format: "nhan_vat"` | Kênh Hình Sự, Long 27–32 phút (formats.md §7) |

## 3. Tài liệu
- `references/evidence.md` — đường giữ chân B3, B5, F1, F3, F4, F6 khớp với câu đang đọc: chỗ rơi, chỗ giữ, số liệu, giới hạn mẫu.
- `references/gemini-prompt.md` — khuôn prompt gửi Gemini (`gemini_chat.py`), tách chỉ dẫn khỏi chữ đọc.
- `references/writer-brief.md` — mẫu brief giao người viết lời (#266): cách kể, ba lớp nội dung, bàn giao, tự kiểm.
- Người viết dự phòng (chủ kênh 16/12/2026): khi agy hết hạn mức, thứ tự agy máy chính, agy máy thứ hai, Claude Sonnet theo `docs/prompts/viet_loi/claude_viet_loi.md` (mẫu chung ba lượt: viết, trau chuốt, bổ sung), rồi GPT qua codex; xem `creator_v2/docs/pm/viet-loi-long.md`. Mẫu này dùng thêm bên cạnh `sonnet_v3.py` (công cụ cũ giữ nguyên) khi muốn chất văn như bản ASML.
- `references/line-rules.md` — luật từng dòng cho TTS VieNeu (bảng cách đọc đo bằng `phonemize_text`).
- `references/formats.md` — khuôn plan.md, khung 30 phút (Đêm nghe 90 phút), 4 format, khuôn nhân vật §7, beat sheet mẫu.
- `references/story.md` — mẫu kể chuyện trung thành nguồn (Tiền Thân, sử, truyện minh hoạ), nhãn truyền thuyết.
- `references/sources.md` — luật nào lấy từ đâu (hyperframes-creative, faceless-explainer, research, long-video, số liệu kênh).
- `long_script_lint.py` (gốc repo) + `tests/test_long_script_lint.py`.

### Giọng FS và BUD (#161)
- FS nói thẳng như người thầy phong thuỷ uyên thâm: có luận giải, kịch tính và nghịch lý; được diễn giải sao hạn, Thái Tuế, nạp âm, Kim Lâu, Hoang Ốc theo truyền thống bằng niềm tin người kể. Không mở chương bằng lời rào; “tham khảo” chỉ một lần ở cuối bài, gắn với ý con người làm chủ lựa chọn. Không doạ bệnh/chết cụ thể, không hứa tiền/trúng thưởng; gọi con giáp bằng tên chi.
- BUD nhẹ nhàng, uyên thâm, nhân văn, tự tại và chữa lành; kể chuyện thấm thay vì giảng khô. Lời Phật phải đối chiếu `hf_sutta.py`.
- Kể cho tai: ưu tiên cảnh, nghịch lý và cảm xúc có căn cứ; không ép câu ngắn, liệt kê hay ý rời rạc để chạy nhịp hình.

## Thumbnail Long V2 (quyết định 21/10; ticket 54b)
> Chi tiết luật đóng gói tiêu đề + thumbnail theo số liệu thực nghiệm kênh: xem skill `long-packaging` (`.claude/skills/long-packaging/SKILL.md`). Kiểm tra lời hứa bằng `.venv/bin/python tools/long_packaging/promise_check.py <plan>`.
- Mỗi Long chuẩn bị ba bản A/B/C để Lead chọn; thumbnail ưu tiên 2–5 từ, tối đa 8 từ khi cần để nói rõ nghịch lý (PO 03/11: không xét bằng số từ đơn thuần) — đọc hiểu trong 1–2 giây trên điện thoại, dễ đọc, bổ sung cho hình và title, không lặp nguyên title, mọi tuyên bố đúng nguồn; từ khóa viết HOA, bám chi tiết trong cold open.
- Mỗi bản có một chủ thể lớn, rõ: BUD dùng ảnh chụp tượng/phù điêu/tranh cổ có nguồn công cộng hoặc giấy phép tự do; FS dùng con giáp cận mặt hoặc biểu tượng của hạn, không có người (docs/adr/0019 mục 6). BUD cũng được dùng nền AI không chữ rồi đặt chữ tự dựng (docs/adr/0005). Không vẽ mặt Đức Phật bằng code, hoạt hình, biếm hoạ.
- Không thêm nhãn series, dòng hứa hẹn hay chữ phụ. Bản xuất 1280×720 và bản xem 168×94; ghép tờ so sánh cả ba bản ở hai cỡ để Lead duyệt.
- Kiểm tra thủ công ở 168 px: chữ đọc rõ, chủ thể nhận diện được, với ảnh tượng thì không cắt đầu hay đặt chữ lên mặt. Lead chọn và tự cập nhật ảnh đã đăng.
- Công cụ: `tools/long/thumb_cb.py` (cách gọi ở long-video §7) và bộ kiểu chữ `creator_v2/motion/long/thumb_kit.py` (skill `long-packaging` mục 6).

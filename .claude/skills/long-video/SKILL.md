---
name: long-video
description: "Sản xuất video dài (16:9; bản chuẩn 8–10 phút, bản trụ 30+ phút render theo chương) cho kênh Phật giáo (BUD) và Phong Thuỷ (FS) bằng HyperFrames: nghiên cứu → kịch bản có hook/reward → soát sự thật → plan cảnh (sơ đồ, bản đồ, ảnh 2.5D, chữ theo nghĩa) → xem trước ảnh → render → soát khung hình → đăng hẹn giờ + playlist → dọn file. Dùng khi người dùng muốn làm/đăng một long mới cho BUD hoặc FS. Không dùng cho Short (output/cl_staging/bud|fs) hay kênh CL."
---

> Phạm vi: kênh FS, BUD (và VSD khi skill ghi rõ).

# Video dài BUD / FS

Dữ liệu nằm ở `output/cl_staging/long/` (gitignored): `plan_*.json`, `out/`, `thumbs/`, `uploaded.json`.
Code trong repo: `hf_batch_render.py`, `tools/long/`, `tools/publish/upload_long.py`. Kho hiệu ứng: skill `motion-library`.

## 0. Bản trụ 30+ phút (từ 01/10/2026) — đọc trước
> Mới hơn mục này (thắng khi lệch): Long BUD ≥ 30 phút theo **khuôn nhân vật** "X Ngoài Đời Thật", 12–16 chương ~2 phút,
> 2–3 câu hỏi hẹn chương (docs/adr/0001, skill long-script §0 và formats.md §7). Long FS: đề tra cứu theo tuổi/hạn, không
> nhân vật, không cảnh có người (docs/adr/0019). Luật giữ chân 21/10 (docs/adr/0002).
- Builder mỗi tập: `output/cl_staging/long/research/<id>/build_plan.py` gọi `tools/long_plan_build.py` (§4), mẫu là tập gần nhất
  cùng kênh. Can chi / nạp âm / tuổi âm SINH bằng code trong `fs_calendar/`.
- Lời đọc theo [chuẩn chung](../../../docs/script/audio-script.md), [Long chuẩn](../../../docs/script/profiles/long-standard.md)/[nhân vật](../../../docs/script/profiles/long-nhan-vat.md). Khung chương3–6 phút/câu34 tiếng cũ đã thay theo PO21–22/10; xem phụ lục075b. Bảng≥4 dòng nhiều cột dùng `ledger`; bảng2–3 dòng dùng `list`/`compare` để đọc rõ.
- Plan: `"chapters": true` → `hf_batch_render` render từng chương (chạy lại được), nối hình, trộn tiếng
  một lần. `"tts"` (hf_voice, TTS từng câu) + `"sound"` (hf_foley, 4 lớp).
  **Giọng kể Long MỚI (PO 25/12/2026): BUD Thiền Tâm Đức, FS Thái Sơn** (VieNeu 3.9.1, `engine_id`; tiếng thở dài: `tts.cues`, xem `docs/TTS_LONG_QA.md`) —
  `tts_ruleset.json` → `_long_narrator`, `tools/long_plan_build.py` tự đè lên tts của plan mẫu (bỏ `tempos`/`donor` của mẫu, giữ `alt` giọng trích kinh).
  Đoạn dưới là thiết lập CŨ, chỉ còn đúng cho plan đã render. **Preset C** (người dùng duyệt):
  BUD giọng `Binh` standard tempo 0.91, câu đỉnh 0.85–0.88 (`tempos`), câu kinh `Quang Sơn` v3 (`alt`),
  vang 0.045 / 0.16 s, `voice_eq`, `music_gap` 18, `sfx_peak` .32, amb/drone gap 27. FS giọng `Thái Sơn`
  v3 doc_truyen tempo .96, không vang. Không tăng vang/nhạc/tiếng động nếu chưa hỏi.
- Cảnh vẽ thay tư liệu: `shadow` (bodhi, departure, forest, lamp, turtle — luôn nhãn MINH HOẠ, không vẽ
  mặt Đức Phật), `hexagram`, `luoshu`, `ledger`, `breath`, `map` + `footsteps`.
- Tư liệu: Commons PD/CC0 (`hf_commons.search` rồi **lấy tên file đầy đủ từ kết quả, không tự điền
  phần đuôi bị cắt**; kiểm bằng `hf_commons.fetch` trước render), soát bằng tờ ảnh xem trước. Ảnh stock:
  loại tôn giáo khác, rượu, người phương Tây trong cảnh gia đình Việt, vật sai (táo ≠ mận hồng).
- Thời gian render theo log lô D25 (28/11, 19 video dài 8–29 phút; dòng `[1/1]` trong `research/d25/*/render_final.log`): 235–1766 s (~4–29 phút) trên Mac này. Đó là lần render cuối, chương đã cache từ lần trước có thể làm số nhỏ đi; dự trù ~30 phút/video. TTS chạy trước, cache theo câu.

## 0b. Skin studio_long (15/10/2026)
`"style": "studio_long", "theme": "saffron"|"tet-poster"|"son-mai"|"archive"|"blueprint"` -> màu/chữ/nhịp từ theme Shorts Studio,
thêm visual `{"type": "studio", "device": ...}` (18 thiết bị khổ ngang). Xem skill `shorts-studio` -> `references/long.md`.

## 1. Chủ đề + nghiên cứu
- **Bắt đầu từ báo cáo intel (Oracle tự merge mỗi sáng, `docs/ops/intel.md`)**: đọc `docs/intel/latest/<kênh>.md`
  ("Đề nóng" có cột #, "Đã có trên kênh", lịch 21 ngày) và mục "Đối thủ: 10 video bứt phá nhất 72 giờ" trong
  `docs/intel/daily/<YYYY>/<MM>/<YYYY-MM-DD>.md`. Thumbnail/tiêu đề đối thủ: FreshRSS, feed "Đối thủ <KÊNH> — 7 ngày"
  (thẻ `[×r]` = số lần vượt trung vị kênh đó). Đề chọn ngoài báo cáo vẫn được, nhưng `bằng chứng cầu` (long-script §1
  bước 3) phải ghi nguồn: `intel <YYYY-MM-DD> <kênh> đề#<n>` hoặc video đối thủ `<video_id> ×r`.
- **Chủ đề "neo" (06/10/2026)**: `python hf_trends.py bud fs` -> `briefs/<kênh>_trends.md` (Long đối thủ xếp theo view/ngày +
  gợi ý tìm kiếm cho nhân vật, địa danh, phim khán giả đã biết). Bài học CL: "Bến Thượng Hải ngoài đời thật" gấp 5 lần Long thường.
  Tránh mảng drama tin tức, tiên tri, hứa tiền bạc dù view cao: không hợp hồn kênh.
- **Đọc bản tóm tắt tuần trước khi chọn chủ đề**: `output/cl_staging/briefs/<bud|fs>.md` (chạy tay mỗi thứ Hai:
  `python hf_brief.py`). Gồm: Long so trung vị 8 tập trước + giữ chân 2% đầu; short xếp hạng engagedViews trong
  tuần (cửa sổ 7 ngày PT, tuần sạch từ 05/10/2026); gợi ý tìm kiếm YouTube + video nhiều view/ngày trong ngách 30 ngày
  (đánh dấu "kênh đã có"). Chọn chủ đề có cầu ngoài + chưa trùng (`hf_novelty.py check`), ghi lý do chọn vào build.
- BUD: chuỗi "Lời Phật dạy" (chữa lành) kéo sub; hành hương/giáo lý vào playlist
  "Hành Trình Tâm Linh…". FS: chuỗi "12 Con Giáp Năm 2027" (con giáp + lịch kéo view).
- Retention thật của kênh: ~50% rời trong 30–60s đầu, đường cong phẳng sau phút 2–3
  → (đo 01/10, đã thay) dồn sức vào 30–90 giây đầu; độ dài giữ ≥ 30 phút theo quyết định 22/10 (docs/adr/0001).

## 2. Kịch bản (skill faceless-explainer `references/story-design.md`)

### Giọng FS/BUD (PO 28/11/2026)
FS kể bằng giọng thầy phong thủy uyên thâm, nói thẳng, có kịch tính và nghịch lý; được luận sao hạn, Thái Tuế, nạp âm, Kim Lâu, Hoang Ốc theo niềm tin người kể, có thể dẫn “người xưa luận”. Không mở chương bằng lời rào; “tham khảo” xuất hiện một lần ở cuối bài, nhấn “Nhân định thắng Thiên, con người mới là gốc”. Không hứa tiền, không doạ bệnh tật/chết chóc; gọi con giáp bằng tên chi. BUD kể nhẹ nhàng, nhân văn, tự tại và chữa lành; kể chuyện thấm thay vì giảng khô, lời Phật vẫn phải đối chiếu kinh. Cả hai viết cho tai: câu chuyện có diễn tiến, không ép ý rời rạc hay câu cụt.

- **Viết kịch bản 30-90 phút: skill `long-script`** (quy trình brief -> nghiên cứu -> khung -> beat sheet -> dòng,
  4 format, 10 luật rút từ đường giữ chân B3/B5/F1/F3/F4/F6). Soát trước TTS:
  `python long_script_lint.py output/cl_staging/long/plan_long_wNN.json --only <id>` (gọi lại `retention_issues`).
- DSL dòng/heading/chữ khoá ở [line-rules](../long-script/references/line-rules.md). Luật nguồn, nhịp, payoff, cách đọc tên/số ở chuẩn chung và hồ sơ; `retention_issues` chỉ cảnh báo. Không lấy checklist cũ làm cổng văn phong thứ hai.

## 3. Soát sự thật (bắt buộc, trước khi plan)
- Can chi, nạp âm, quan hệ (xung/hình/hại/phá/tam hợp/lục hợp) tra tay theo bảng chuẩn,
  **không dùng vnlunar** cho thần/trực/nạp âm (sai). Tuổi âm = năm xem − năm sinh + 1.
- Tự đọc lại từng câu tìm khẳng định kinh không nói ("ít nhất một lần", "Phật chưa từng…").
- **BUD: đối chiếu mọi câu dẫn kinh với nguyên văn** — `python hf_sutta.py <uid> "<cụm từ>"` (SuttaCentral,
  bản Sujato CC0 + Pali; `hf_sutta.py cite "Tăng Chi Bộ 11.15"` -> an11.15; Pháp Cú tự đổi khoảng kệ). Soát 04/10
  bắt được b45_b viết "tự bắn mũi tên thứ hai" trong khi SN 36.6 là "bị trúng mũi tên thứ hai".
- **FS mảng Kinh Dịch: lời quẻ/hào/Tượng chỉ trích từ** `python hf_kinhdich.py <tên quẻ>` (Ngô Tất Tố, phạm vi
  công cộng, Wikisource — mới 9/64 quẻ: Kiền, Khôn, Truân, Mông, Nhu, Tụng, Sư, Hàm, Hằng; chạy `hf_kinhdich.py`
  định kỳ để lấy quẻ mới). Quẻ chưa có: dùng nguyên văn chữ Hán có nguồn, nói rõ là diễn ý.

## 4. Plan (một phần tử trong `plan_long_w40.json`)

**Đổi ảnh/clip giữa câu (`media.cuts`, 079):** một dòng lời kể có thể mang nhiều shot;
không cần cắt câu để qua cổng hình. Ảnh đầu dùng spec ngoài, mỗi cut là media độc lập:
```json
"media": {"12": {"kind": "local", "path": "output/cl_staging/long/research/ai_media/flow/citadel.jpg",
  "cuts": [
    {"at": "bên kia", "kind": "image", "query": "Vietnam ancient river", "layout": "full"},
    {"at": "trở về", "kind": "video", "query": "Vietnam mountain landscape"}
  ]}}
```
`at` là từ/cụm từ trong **chính câu 12**, bỏ khác biệt hoa/thường/dấu câu, tìm lần đầu
sau mốc trước (giữ dấu tiếng Việt). Mốc phải tăng, ở trong câu; sai mốc thì dừng.
Cut không kế thừa path/query/layout/cine của ảnh đầu. Mỗi shot đi qua crop, chặn trùng byte
trong chương và layout v2 như media thường; chỉ shot cuối giữ qua câu kế. Không dùng cuts
trên thẻ chương, không lồng cuts; `pan.stops` trong dòng có cuts chỉ trỏ chính dòng đó.
Timing ưu tiên `segments[].words` (`w/t/d` hoặc `word/start/end`, giây tuyệt đối), rồi
`hf_align` từ audio như karaoke. Thiếu timing/audio: **ƯỚC theo tiếng đọc**, có tính số
đọc thành nhiều tiếng; không nội suy theo độ dài ký tự. Runner và bridge dùng cùng mốc;
tách chương trừ cùng offset cho segment và từng từ. Phụ đề vẫn nguyên câu.
Cổng nhịp đo từng shot bằng timing TTS thật; ngưỡng ở bảng **Cổng**, `long-video` §6.
Preview kỹ thuật: `hyperframes_bridge.render(..., opts={"prepare_only": True})` chỉ sinh
HTML/variables, không gọi renderer; dùng ảnh local đã duyệt và so khung trước/sau cut.

**Cảnh explainer vẽ bằng mã (#1069):** một vật biến đổi đúng theo lời, cho câu giảng cơ chế hoặc cách tính. Khai trong
`media`: khoá là câu đầu, `until` là câu cuối (trong cùng chương; các câu ấy không khai ảnh hay sơ đồ khác):
```json
"media": {"36": {"kind": "explainer", "scene": "creator_v2/data/long/<bài>/canh/tamtai.js", "until": 47,
  "sfx": [{"at": 46, "word": "Mùi", "s": "chime", "gain": 0.4}]}}
```
- `scene` (đường dẫn từ gốc repo) cùng khuôn `hyperframes_short/explainer/scenes/*.js`, khung 1920x1080, xuất `init(st)`.
  Câu 0 trong cảnh là câu đầu của dải: `st.cue(0, "từ")`. Đổi dải câu thì sửa lại số câu trong cảnh.
- Runner tự dựng sau khi có giọng (`tools/long/scene_clip.py`): mốc từ lấy từ wav thật, mp4 câm ở
  `out/<id>_chapters/canh_<khoá>/`, chỉ dựng lại khi cảnh, lời hoặc giọng đổi. Phụ đề của cảnh tự tắt, chỉ còn phụ đề Long.
- Chừa đáy (y > 885, x 300–1620) cho phụ đề và góc trái trên (tới x 620, y 130) cho nhãn kênh; chữ từ 26 px. Runner in
  `!! cảnh câu N` khi chữ phạm, không chặn.
- Nửa dưới khung bị lớp tối của bố cục `full` phủ (đậm dần từ y ~585): chữ chính đặt phía trên. Clip mờ vào 0,55 s,
  nên đặt ngay sau thẻ chương thì có khoảng 0,3 s nền tối; muốn liền thì để một ảnh ở câu trước.
- `sfx` ghi như `sound.fx` (`at` là số câu của cả bài); đi qua lớp trộn của Long nên chịu cùng giới hạn mật độ tiếng.

- Dựng plan Long mới từ script/base: `python tools/long_plan_build.py --script <txt> --id <id> --series bud|fs --base <plan.json> --out <plan.json>`.
- Có thể truyền `--tables <marker_visuals.json>` để gắn bảng/list theo đúng ghi chú marker trong kịch bản.
- Bộ số liệu series `tuổi × tháng âm`: `.venv/bin/python tools/fs_month_tuoi.py <chi> --year <năm âm> --month <tháng âm> --out-dir <dir>` tạo `t<tháng>_<chi>_facts.json` và `t<tháng>_<chi>_tables.json`.
- Truyền `--tables <tệp tables.json>` cho `long_plan_build.py` để gắn 4 bảng/list theo marker trong script.
`id, day, slot (UTC, "13:00" = 20:00 VN), style (laban_long | inkwash_long), series (bud|fs),
lane: "long", title, tags, script[], media{}, visuals{}, figures{} (mọi câu type none),
thumbnail, playlists[{title, description?}], hold?, layout_policy?` — cú pháp `visuals`/`media`: skill
`motion-library`. Plan Long mới ghi `"layout_policy": "v2"` (`hf_batch_render.save_plan_rows` gọi `wire_plan_row` và ghi sẵn lúc tạo plan mới). Ảnh/clip không ghi `layout` hay `cine` thì `hyperframes_bridge.assign_layouts_v2` gán: full kèm cine khoảng 55–65%, depth khoảng 10%, nhóm có khung (frame, card3d, polaroid, pinned, split, split_r) khoảng 25–35%; 120 giây đầu chỉ full+cine hoặc depth. Plan thiếu khoá này giữ `auto_layouts` (chia đều 8 kiểu). Ghi tay `layout` hoặc `cine` thì giữ đúng giá trị đó. Biến thể kho hiệu ứng (thẻ chương, chuyển cảnh, lối vào sơ đồ…) do `pick()` của `longform.js` chọn: ít dùng trong video trước, hoà thì ít dùng ở 6 Long gần nhất cùng kênh (sổ riêng `variant_ledger.json`, ghi khi `qa_gate.py --approve`; đóng băng ở `out/<id>.vhist.json` lần render đầu và nằm trong khoá chương, xoá file thì mọi chương render lại theo lịch sử mới). `variant` ghi tay trong plan giữ nguyên.
Long có cấu trúc dọc (cõi, tầng, bậc thiền) bật được trục tầng + chuyển chương `tower` + nhịp nghe `"pace_profile": "listen"` + nền âm theo nhóm (`realm_axis`, `realm_beds`; opt-in, cần motion v2): xem skill `motion-library`, mục realm_axis.
Plan Long mới cũng được ghi `"motion_policy": "v2"` (cùng chỗ, `_stamp_motion_policy`; `hf_motion_v2.py`): cắt thẳng là mặc định (chữ cảnh cũ thoát 0,13 s), push/zoom/wipe/iris hoặc dip_black/whip chỉ khi cách hiệu ứng trước ≥ 30 s; flash_white chỉ ngay sau thẻ hỏi `ask` hoặc media `"shock": true`, tối đa 1 lần/180 s; light_leak khi năm được nhắc đổi; match_dissolve khi hai ảnh cine liền nhau cùng bố cục + cùng chiều; HUD (kicker + badge) ẩn sau 4,5 s mỗi chương, hiện lại ở thẻ chương; media `label`/`tag` chứa "PHỎNG DỰNG" (hoặc `"letterbox": true`) → letterbox 2.39:1 dùng chung cho chuỗi cảnh, nhãn dưới thanh trên, phụ đề trên thanh dưới. `transition_in` ghi tay giữ nguyên. Plan thiếu khoá (Long đã đăng/đang dựng) render y như cũ; Long cũ chưa render muốn bật thì ghi tay khoá này. Thử: `python hf_showreel.py draft v2`.
- Bộ style bổ sung (#258): `save_plan_rows` ghi 1–3 cảnh vào `visuals` của id Long mới (`lane: "long"` hoặc `style` kết thúc `_long`), kênh đã biết. Id đã có trên đĩa giữ nguyên `visuals`. Người viết xoá hoặc viết lại được. `"style_suggest": false` thì không đề xuất.
  Kênh được dùng: BUD `papercut` / `oneline` / `woodcut` (`tone: "paper"`); FS `woodcut` (`tone: "dark"`) / `blueprint` / `papercut`; Văn Sử Địa `film16` / `blueprint` / `papercut` / `pencil`; CL `film16` / `pencil` / `woodcut`. Field từng type nằm ở skill `motion-library`, mục #258.
  Chỗ đặt, sau giây 40 (chưa có TTS thì ước theo bảng giọng trong docs/script/voice-rates.md): thẻ chương (câu `**...**` trọn), mặt bằng hoặc bản đồ, năm 3–4 chữ số, dòng tư liệu. Tối đa 3 cảnh, giữa hai cảnh style có ít nhất một câu thường. Máy đánh dấu `"suggested": true` và `"role"`. Chữ trên thẻ là cụt của câu — viết lại thành tiêu đề.
  Ví dụ FS, người viết giữ hoặc sửa:
  ```json
  "41": {"type": "woodcut", "text": "Cổng thành · còn đứng", "motif": "gate", "tone": "dark", "steps": [{"at": 41, "word": "cổng"}], "suggested": true, "role": "thẻ chương"}
  ```
  Long mới còn 0 cảnh style: lúc render in `CẢNH BÁO style` kèm câu nên đặt, rồi vẫn render. Xem gợi ý, không ghi đĩa: `.venv/bin/python hf_style_suggest.py <plan.json> --dry-run`.
  CL/MIM/CK dựng bằng casewide: cùng sáu `type`, script chỉ được nhét vào HTML chương nào có cảnh ấy. `steps[].at` là số câu 1-based trong `lines` của chương. Một cảnh casewide vẫn 2,5–9 giây.
- Cảnh giữ hình > 25 giây: runner CẢNH BÁO (chặn khi `"pacing": "strict"`); ghi lý do để tắt: `"slow_hold": {"<câu đầu cảnh>": "đọc nguyên văn bia"}`
  (ticket 65). Runner in p50/p90 giây/cảnh và nhịp phút đầu/phút cuối để tham chiếu.
- **Gắn ảnh từng câu (từ 16/11): `tools/long/media_map.py`** thay cho script gắn ảnh riêng từng tập. Bước 1 `prompt` xuất danh mục ảnh + kịch bản đánh dấu `[ẢNH]` -> giao agent (Sonnet) chọn ảnh theo NGHĨA từng câu, ghi `pick_<id>.json` {"dòng": "ảnh"}. Bước 2 `apply` ghi `media` + làm sạch `visuals` theo 7 luật cổng render (dòng 1 cine object; mọi câu 135 giây đầu có ảnh; 40 giây đầu đủ hình theo cổng O3 (§6); không trùng ảnh+khung cắt trong chương; câu trong sơ đồ không ảnh, câu sau sơ đồ có ảnh; 120 giây đầu không `quote`/`word`; ảnh `layout: full` + cine). Gắn theo từ khoá (regex) cho ra ảnh lệch nghĩa ở truyện dài (pilot A Xà Thế 15/11), chỉ dùng làm dự phòng `--kw`.
- Ảnh local chỉ được nằm trong `output/cl_staging/long/research/ai_media/` hoặc `output/cl_staging/grokbot/`. Ảnh ở chỗ khác, ví dụ `plans_*/<id>/assets/img/`, thì bước dựng chương báo lỗi "media local phải là file trong…". Vì vậy ticket ảnh Long phải ghi thẳng ảnh vào `output/cl_staging/long/research/ai_media/<id>/` (Lead 12/11).
- **Overlay ảnh (PO 16/11, ticket 072):** ảnh full không tự phủ chữ khoá, kể cả câu có `**cụm đánh dấu**`; cụm này chỉ tô màu trong phụ đề. Muốn nhấn ý, thêm cảnh beat text/kinetic riêng bằng visual có sẵn trong `motion-library`. Plan ghi `media[n].tag` mới hiện nhãn lower-third (tên + tuổi/chức danh), tối đa khoảng 2,5 giây; bỏ trống thì không có nhãn. `split`/`split_r` chỉ hiện cụm đánh dấu thật; câu không có cụm tự về `full` + camera. Ảnh `full` không có `cine`/`pan` tự nhận chuyển động xác định theo id ảnh; ảnh ngang ≥ 2:1 dùng `pan`, camera tự gán không lặp ở ảnh kế.
- **10 giây đầu (PO 15/11):** dòng 1 dùng clip `.mp4` (Flow/stock), `pan` (pano), `cine` hoặc `layout: "depth"`; không chữ khoá, không thẻ chữ. Lint `mo_*` cảnh báo.
- Nhịp hình 120 giây đầu: bảng **Cổng** ở `long-video` §6. Đổi ảnh ở ý mới; cảnh dài giữ một ảnh có chuyển động (pan/panorama/parallax/push), viết câu trọn theo nhịp ý.
- Ảnh/clip AI đã tải về: `{"kind": "local", "path": "output/cl_staging/long/research/ai_media/..."}`. Ảnh
  dọc (chân dung) bridge tự đặt vào khung 16:9 (chân dung giữa, nền mờ hai bên). Một ảnh không dùng hai lần trong
  cùng chương (bridge chặn trùng byte): lần hai thêm `"crop": [fx, fy]` (khung cắt cận 72%, chân dung để fy = 0).
  Thay nội dung ảnh local mà giữ tên thì chương có ảnh ấy tự render lại (khoá chương băm nội dung file).


### Ngân sách chữ & lặp ảnh (076, 18/11/2026)
- Kiểm kê ảnh trước khi viết cảnh; thiếu thì tra kho/tạo ảnh thay vì cắt lặp một ảnh.
- `tools/visual_mix.py` đo **theo giây**, in thêm số cảnh. Long mới: chữ >10% vừa cảnh báo vừa lỗi (cổng giữ cơ chế chặn cũ, hạ ngưỡng từ 15%); `text_budget_reason` có nội dung hạ lỗi chữ thành cảnh báo. `word`, `quote`, `ask`, chữ khoá nền trống và `list` tính là chữ; thẻ chương, `lookup`/`ledger`, đồ hoạ dữ liệu và chữ phủ ảnh không tính.
- Cùng file ảnh tĩnh >4 lượt cảnh báo, >6 lỗi; crop/cine/layout không đổi danh tính. Style #258 tách danh tính lặp; ảnh khác nhau/phút vẫn đếm file gốc. <4 ảnh/phút chỉ cảnh báo. Short/bảng tra và Long cũ chỉ in số.
- Long mới FS/BUD/VSD: `layout_policy: v2` và `day >= 2026-11-18`; thiếu `day` dùng `pause_ctx` ở plan hoặc `tts`. Chưa TTS: ghi rõ **ước** theo runner 185 tiếng/phút, tối thiểu 1s/câu và nghỉ .5s. Cổng 120s đầu giữ nguyên, cổng này không thêm độ dài cảnh cứng.
- Gợi ý lấp chỗ thiếu hình theo 8 bậc: (1) clip thật/phim PD có giấy phép; (2) ảnh AI phỏng tác theo luật kênh; (3) ảnh tư liệu với pano/camera/parallax; (4) đồ hoạ dữ liệu; (5) bản đồ/timeline/quan hệ; (6) vật thể tư liệu như file/print/book/source/ledger; (7) style woodcut/pencil/film16/blueprint/papercut/oneline; (8) minh hoạ chung. Đây là gợi ý, không phải luật chặn; BUD vẫn theo luật kinh và hình Đức Phật.

### Làn Pexels và xoay chữ (151/151b, PO 25/11)
- `enrich_long_plan` chọn stock TRƯỚC bộ chọn visual: mặc định khoảng 15% thời lượng video Pexels + 15% ảnh Pexels; mục tiêu mềm. Cấu hình `"media_mix": {"enabled": true, "stock_video_share": 0.15, "stock_image_share": 0.15, "character_names": []}`; tắt bằng `false` hoặc `enabled: false`. Builder giữ cấu hình từ base.
- 151b: được thay ảnh `local` tên `ai_NN.png` khi mô tả cảnh không có nhân vật, tay/mặt hoặc người ở nền; đọc `prompt.md` của job (cả khuôn 1977) hoặc mô tả trong `150_media_map.json`. Query lấy danh từ cảnh, qua sanitizer kênh; phố/chợ/nhà thêm Vietnam. Không thay cảnh có người, clip, 40 giây đầu, media `lock: true` hoặc ảnh khung đầu Flow; giữ timing cut và các shot khác. BUD chỉ thiên nhiên/chùa/đồ thờ, không người. Thiếu cảnh phù hợp thì báo tỉ lệ thực đạt. Câu stock mới dùng `hold: false`; ảnh thay thế giữ phạm vi hold gốc.
- Bước enrich không gọi API. Runner đóng băng Pexels trước khi tách chương; chặn trùng hash toàn Long, kể cả hai query khác nhau. Không tự đổi qua Pixabay khi hết file phù hợp. Stock chưa duyệt bằng mắt: Lead dựng/mở tờ ảnh theo §5 trước khi dùng.
- `replaced_ai` ghi tên ảnh, `replaced_media` giữ spec gốc để hoàn tác; `media_mix_report.ai_removed` chỉ liệt kê ảnh không còn tham chiếu và không là khung đầu Flow. Đo share bằng adapter hold/cut/visual của runner. `.venv/bin/python -m tools.long_media_mix --data-root <repo dữ liệu>` xuất 5 plan D25 `.mix.json` cạnh bản gốc, không gọi API/render. `visual_mix` in stock video/ảnh riêng; giữ cảnh báo `video_share <10%`. Ngân sách beat text ≤10%; `text_budget_reason` vẫn hạ lỗi thành cảnh báo cho ngoại lệ có lý do.
- `text_effects` lưu lựa chọn xuyên chương: không cùng hiệu ứng ở hai beat chữ kế nhau, mỗi hiệu ứng ≤25% khi có ít nhất 4 beat. 1–3 beat không thể đạt toán học 25%, chỉ cảnh báo. Lựa chọn `fx`/`preset` ghi tay giữ nguyên và lint/runner báo `!! chữ lặp hiệu ứng` nếu vi phạm. Không tự bật preset catalog khóa QA; xem motion-library.

### 4c. Làm giàu cảnh cho plan mới (038)
Builder gọi `library.tools.plan_enrich.enrich_long_plan(plan, "bud"|"fs")`, sau đó `hf_batch_render.save_plan_rows(out, [plan], channel=..., legacy=False)` để wire giọng/âm, đóng dấu layout v2 và áp gợi ý style. Builder tập cũ (`build_B*`, `build_F*`, `build_p2/p3/p4`) không chạy lại.

- Plan Long FS: sau `relink`/`clean`, chạy `media_plan.py mix <id> [--write]` trước `fill`/`todo` để gắn cảnh dữ liệu từ factpack, chọn query Pexels ngoại tuyến và rải chữ khoá; `check` cảnh báo `ANH_GAN_GIONG`, `reshoot <id> [--write]` đưa ảnh thứ hai sang Thùng rác để `todo` tạo lại.

- Trần `ask`: 1 thẻ / 2 phút (`giây // 120`) và ≤ 25% số visual. Thẻ bộ chọn dư đổi sang loại kho đã có (`stat`, `quote`, `list`, `timeline`, `map`, `compare`, `illus`, `word`) khi câu đủ dữ liệu. Thẻ ghi tay vượt trần chỉ in `!! ask trần`.
- `kinetic_suggest`: 3–6 gợi ý opt-in, seed theo `id`. Không liền nhau, không đè dòng đã có visual ghi tay, không vào 40 giây đầu của cold open. Cold open là các dòng trước thẻ chương nội dung (thẻ ở dòng 1 là tiêu đề mở, mốc chặn là thẻ kế; không có thẻ kế thì tới hết kịch bản). Không có thẻ thì từ dòng 1 tới clip kế; một clip trơ thì cả kịch bản. Trần 40 giây cắt lúc gợi ý. Renderer không đọc khoá này. Bật bằng cách chép `"preset"` vào visual đúng `host`, rồi xoá mục. Tên preset vẫn khóa QA — không ghi vào `type`.
- Build in một dòng `visuals <id>: ...`. Bảng preset: skill `motion-library`, mục chữ theo nhịp.

## 4b. Tra kho trước khi tạo ảnh
Ảnh AI thiếu ảnh thật phải lưu vào kho và lần sau tra trước khi tạo mới (`library/tools/assets.py`):
1. `.venv/bin/python library/tools/assets.py find --pham-vi <bud|fs|chung> --tag "<chủ thể>" --kind img` — ảnh kênh trước, `chung` fallback.
2. Không có mới tạo bằng Codex CLI; dự phòng: `docs/ops/lead-runbook-fs-bud-vsd.md` mục 5 (hình Đức Phật theo luật 17).
3. Ảnh đã soát (`LEAD_DA_XEM`) → `.venv/bin/python library/tools/assets.py add <file> --pham-vi <kênh|chung> --prompt "..." --tags ...`
4. Dùng xong → `mark-used <asset_id> <video_id> <kênh> <YYYY-MM-DD>`; `find --exclude-used-days 7 --channel <kênh>` loại ảnh đã dùng 7 ngày trên kênh đó.

**Kho đã nối vào pipeline Long (PO 04/12, `tools/long/asset_library.py`) — ba bước trên chạy tự động, bước tay chỉ còn cho lô ảnh rời:**
- **Kho chung 6 kênh (#650) — kéo trước khi rebalance:** máy mới / có lô mới trong `library/assets/shared/<lô>.jsonl` thì chạy
  `AIGEN_SRC=<thư mục lô | ssh:<host>:<path>> .venv/bin/python library/tools/assets.py shared-pull --batch <lô> --pham-vi bud,fs,chung`
  (mỗi lô một lệnh; kiểm sha, bỏ ảnh đã có) — chưa kéo thì rebalance không thấy ảnh chung. Sau khi đăng, `mark_plan_used` tự ghi
  `library/assets/shared/used/<kênh>.jsonl` cho ảnh thuộc danh mục chung; commit file này để kênh khác không lấy trùng trong 30 ngày.
- **Nguồn `library` của rebalance:** `media_plan.py rebalance <id>` khi THIẾU lượt AI thử ảnh AI đã soát trong kho cho vai INSERT/SYMBOL/PLACE/BREATH — sau reuse ảnh của chính tập, trước nguồn cộng đồng (và trong bảng thay thế của vai). Kênh trước rồi `chung`; khớp lời câu (từ điển `LIBRARY_GLOSS` + chủ đề `PUBLIC_THEMES`) với chủ thể/tag/lời trong prompt của ảnh kho; loại ảnh đã lên kênh trong 60 ngày, ảnh của chính tập, ảnh gần trùng pHash với ảnh của tập, tôn giáo khác, ảnh thế giới cổ cho tập hiện đại, id `library:<asset_id>` trong `media_blocklist`. Trần riêng `library` (15% giây; `--cap library=.2`), không vào 0–40 s, mỗi ảnh một lần/tập. `--samples N` in câu + ảnh được chọn để soát nghĩa; `--no-library` tắt theo lượt; cờ + số ở `rebalance_config.py` (`LIBRARY_*`).
- **fill:** beat nguồn `library` nhận media `{"kind": "local", "path": "…/ai_media/<key>/lib_<asset_id>.png", "asset_id": …}` (file kho được hardlink vào thư mục ảnh của tập); ảnh không còn hợp lệ / gần giống ảnh ±3 câu thì đi tiếp bảng thay thế của vai.
- **Tự nạp (sau khi đăng, không phải sau render):** `upload_long.py --confirm` đăng xong gọi `media_plan.py ingest <id> --write` — chỉ nạp ảnh/clip AI mà plan vừa đăng đang dùng (đã qua QA): `pham_vi` theo kênh, `ai_generated`, tag `long`/`tap_<key>`/`vai_<vai>` + từ cụ thể, prompt = phần riêng của prompt ảnh có lời câu; trùng sha/pHash thì bỏ. Chạy tay: `media_plan.py ingest <id>` (thử) / `--write`; `--disk` thêm ảnh `ai_bNNN` trên đĩa mà plan không trỏ tới (chưa qua QA); `--backfill-phash --write` ghi `phash` cho bản ghi kho cũ (một lần, ~5 phút) — chưa chạy thì bản ghi thiếu `phash` không tham gia so gần trùng.
- **Ghi lần dùng:** `upload_long.py --confirm` đăng xong tự ghi `video_da_dung` (id plan, kênh, ngày, `ngay_public`) cho ảnh kho (`asset_id`) và ảnh AI của tập. Ảnh thấy lệch nghĩa: `media_plan.py blocklist add <bud|fs|all> "library:<asset_id>" --kind id --why "..."`.

## 5. Xem trước ảnh TRƯỚC khi render

- **Hình động thật (PO 20/11, 090):** chọn 4–6 cảnh quan trọng (mở đầu, quanh 50%, quanh 75%) làm clip/pano.
  Câu 1 nên là clip hoặc pano; 40 giây đầu cần ít nhất một clip/pano hoặc visual có chuyển động riêng.
  Hiệu ứng chiều sâu (parallax 2.5D: `layout: depth`, `cine.depth`, `cine.cam: dolly_parallax`, `preset: parallax`, `layers`) đạt như pano (PO 21/11, miễn có chất nghệ thuật); ảnh tĩnh chỉ có push_in/zoom không đạt `mo_40s_an_tuong`.
- Nguồn clip: tìm nguồn công cộng trước (`hf_pdvideo.py`, `hf_extmedia.py`, Commons) nếu đúng nội dung.
  Không có thì dựng clip từ ảnh AI làm khung đầu: `tools/long/flow_clips.sh` (Gemini → Flow → Grok). Làn Flow của nó chạy
  `webauto flow generate --mode video --model "Omni 1.2"` (PO 20/11). `tools/flow/flowloop.py` (Veo 3.1 Lite) là công cụ khác,
  chỉ nhận prompt chữ: xem `docs/ops/flow.md` §1.
  Chọn độ dài 3–15 giây bằng thanh kéo trong Flow, theo nội dung; pano ảnh lia cũng đạt, không bắt buộc video.

> **Không in credit lên hình (PO 04/11/2026):** không ghi "ảnh minh hoạ AI", tên công cụ/bot, tên tác giả ảnh, giấy phép lên video. Credit chỉ ở mô tả. Dòng nguồn kinh/sử ngắn là nội dung thì được giữ.
- Tìm ứng viên đúng chủ đề: `python hf_media_sheet.py find "wiki:vi:Chùa Bút Tháp" --by` lấy ảnh nằm trong một bài
  Wikipedia (vi/en, chỉ file Commons giấy phép tự do) — chùa, di tích, phong tục Việt ra sát hơn tìm từ khoá.
- Nhạc nền: **sổ nhạc `hf_music.py`** (04/10/2026, ý từ V2 `motion/variety.py`) — chính sách Spam của YouTube nêu đích
  danh "cùng nhạc nền trên nhiều video". Mỗi video được 4 bài chọn một lần (ít dùng nhất trong 3 video cùng kênh gần
  ngày đăng nhất; bộ Meditation/Deliberate/Thinking/Mystery cũ xếp sau), ghi `output/cl_staging/long/bgm_ledger.json`;
  `music_bed` phát lần lượt, chỉ đổi bài ở thẻ chương, chồng mờ 3 giây, san đều độ to (dynaudnorm). Bài thực sự phát vào
  `render.json` `bgm_used` → upload_long ghi nguồn đủ mọi bài. Long CHƯA đăng trùng > 35% với video đăng TRƯỚC nó (lúc chọn bộ
  bài, hoặc audit sau trộn in `!! nhạc nền:`) hoặc kho hết bài hợp lệ → TỰ chuyển nhạc tự soạn (gen, dưới) và trộn lại một
  lần; sổ ghi `auto_gen` = lý do, `render.json` ghi `bgm_source: gen` + `bgm_auto_gen`. Video đã đăng (`uploaded.json`) và
  video cũ bị video sau trùng giữ nguyên nhạc.
  `python hf_music.py library` xem kho; bài mới: tải từ incompetech (CC BY), đo RMS 5 giây dao động ≤ ~14 dB, thêm vào
  `CATALOG` + `bgm/LICENSE.txt`. `"bgm"` trong plan ghim một bài; `"bgm_rotate": false` tắt đổi bài.
  Đổi âm thanh video đã render: `hf_batch_render.py ... --only <id> --remix-audio` (video dài trộn lại 4 lớp, ~2 phút).
- Âm thật tuỳ chọn (mặc định TẮT; plan không khai thì mix y như cũ). Hai khoá cấp row, cạnh `ambience`:
  - `"sfx_source": "ytal"`: nền `ambience` (rain, wind, river, forest, night_insects…) lấy bed tiếng thật từ thư viện SFX
    chung (`library/SFX_DUNG_CHUNG.md`, chỉ `kind="bed"`, không hit), cùng mức đích với nền tổng hợp. Loại không có bed
    (temple_bell_far, fire, cave) hoặc chưa kéo file → giữ tiếng tổng hợp, runner in một cảnh báo. Id bed vào
    `render.json` `sfx_used` → upload_long thêm dòng "Tiếng động nền: YouTube Audio Library" (+ dòng bắt buộc nếu catalog đòi).
  - `"bgm_source": "gen"`: 4 bài nhạc cụ tự tạo (creator_v2 `motion/bgm/gen.py`; BUD warm/melancholy, FS wonder/warm, không
    bộ gõ, seed = id plan), cache `chunks_cache/bgm_gen/`, đổi bài ở thẻ chương như `music_bed`, ghi sổ `bgm_ledger.json`
    (`source: "gen"`), ghi nguồn "Nhạc nền: tự tạo (mẫu nhạc cụ VSCO2 CC0)". Nhạc sinh bằng code, không phải nhạc AI.
  - Ghi tay khi muốn ngay từ đầu (BUD Đêm nghe: nền đêm/mưa/suối thật, nhạc êm không trùng kho); trùng kho thì runner tự
    chuyển, không cần ghi. Không có chế độ `score` (riser/stinger) cho BUD/FS.
  - Chuẩn bị (từ `creator_v2/`): `python motion/sfxlib/remote.py pull --group <n>` (mưa/dế nhóm 1, gió/suối/chim nhóm 6;
    cảnh báo runner ghi đúng nhóm; `status` xem thiếu gì; cần biến môi trường `ASSET_REMOTE`, không ghi giá trị) và
    `python motion/bgm/fetch_samples.py` (mẫu VSCO2; thiếu thì gen dùng engine tổng hợp và ghi nguồn "Nhạc nền: tự tạo").

Tải ảnh ngang (`stock_image.get_or_fetch_stock_image(sanitize_query(q, "BUD"|"FS"), "landscape")`)
và dựng contact sheet. Loại: tôn giáo khác (Hindu, Hồi giáo…) trên kênh Phật giáo, người
nước ngoài khi câu nói về người Việt, chữ/logo/năm sai ("2024", "SALE"), trâu bò Ấn/Phi
cho tuổi Sửu (dùng trâu nước), cây "sala" là cây đầu lân (không phải Shorea). Hai query có
thể về cùng một ảnh → bridge chặn trùng.
Tập bật look (`media_plan.py look <id> --on --write`, thống nhất tông, thiết kế 04/12): chạy
`.venv/bin/python tools/long/look_sheet.py <id>` xem tờ trước/sau tone TRƯỚC render.

## 5b. Dây chuyền ảnh → render → QA (28/11, thay script vá ngoài git)
Id `L_<key>`: ảnh ở `research/ai_media/<key>/`, prompt `output/cl_staging/grokbot/<key>/prompt.md`
(`## ai_NN.png — câu N` + `- Prompt (EN): ...`), clip `grokbot/<key>/clips.md`. Làm TỪNG BÀI, tuần tự:
1. `.venv/bin/python tools/long/media_plan.py check <id>` — lỗi phần hình chặn render (visual rác, câu trống,
   thiếu file, ảnh trùng hệt cùng chương).
2. Sửa: `relink` (media trỏ sai thư mục) → `clean` (bỏ visual rác) → `clips` (gắn clip đã có) → `fill`
   (câu trống chỉ nhận ẢNH VẼ RIÊNG cho câu đó; không mượn ảnh câu khác). Thêm `--write` để ghi (giữ `.bak<giờ>`).
3. Thiếu ảnh: `media_plan.py todo <id>` ghi `output/cl_staging/grokbot/grok_fill/todo_<key>.txt`, mỗi dòng `<key>/ai_NN | prompt EN`.
   Giao Codex CLI (dự phòng: runbook mục 5), lưu ảnh đúng tên vào `output/cl_staging/long/research/ai_media/<key>/ai_NN.png`.
   Muse là dự phòng thêm: `MUSE_THREAD_FILE=<thread> .venv/bin/python tools/long/muse_images.py <file todo>`. Clip:
   `IDS="<id>" tools/long/flow_clips.sh`.
4. `tools/long/render_long.sh <id>`: kiểm đĩa → `check` → render → lỗi là DỪNG (chỉ lỗi thoáng qua mới render lại
   1 lần, KHÔNG vá plan giữa các lần) → `qa_gate.py`.
5. Lead mở `out/<id>.qa_sheet.jpg`, duyệt `qa_gate.py <id> --approve`, rồi mới `upload_long.py --only <id> --confirm`.
Không dùng lại `grokbot/d25_*.sh`, `d25_fix*.py`, `auto_publish.sh` (vá cắt cảnh, mượn ảnh, đăng không QA).

### 5c. AI cạn: cân lại nguồn, không dừng (02/12, `docs/research/2026-12-02-director-rebalance-design.md`)
- Sổ hạn mức: `tools/long/source_capacity.py status --channel fs|bud` (file `output/cl_staging/long/source_capacity.json`).
  `flow_clips.sh` tự ghi; công cụ ảnh bọc bằng `source_capacity.py run gemini_image:fs -- <lệnh>` (đếm dòng ` OK`,
  exit 5 = hết lượt, 402/balance = hết tiền). Chặn/hết tiền xoá tay bằng `clear <khoá>`.
- Thứ tự: relink → clean → **`media_plan.py rebalance <id> [--ai-images N] [--clips N] --write`** → mix → fill → todo
  → clips → check. Không thiếu ảnh/clip thì shotlist giữ nguyên; không chạy `rebalance` thì mọi bước như cũ.
- **Thứ tự lấp hình (PO 18/12, mặc định `PRIORITY = "archival_first"`) — không phụ thuộc ảnh AI.** Câu thiếu media đi:
  (1) tư liệu thật đúng chủ thể: Commons, bảo tàng, LoC, Internet Archive (collection bảo tàng hoặc có subject, không
  tiêu đề kiểu tên file), NASA (chỉ khi lời nói trời/sao/trăng, chỉ ảnh thiên văn thuần — không tàu/tên lửa/bản đồ/minh
  hoạ/sự kiện; không cho BUD cổ); chỉ PD/CC0/CC BY/CC BY-SA, bỏ ảnh có người/biển chữ theo thẻ, BUD vẫn qua blocklist tôn
  giáo khác (`blocklist add ... loc:<id>|archive:<id>|nasa:<id>`); credit vào sổ bằng chứng -> mô tả, không in lên hình.
  Fill: tư liệu trượt thì kho -> b-roll -> tái dùng, không thử lại tư liệu. (2) Ảnh AI còn lượt, rồi ảnh kho `library`. (3) B-roll chung hợp cảm xúc câu
  (`long_media_mix.BROLL_MOOD`: trời/mây/sao, mưa, lửa, gió, sông, rừng, sinh vật, làng/phố; Pexels/Pixabay/Coverr,
  video Commons). (4) Tái dùng ảnh của tập: crop CHỈ cho beat gọi lại mô-típ (CALLBACK / `motif`), còn lại chỉ giữ ảnh
  beat trước; trần 10% giây (`REUSE_FILL_CAP`). `media_plan.py check` in dòng "lấp hình: tư liệu · AI · b-roll chung ·
  tái dùng · khác" và `!! TAI_DUNG_VUOT_TRAN` khi tái dùng > 10% (`REUSE_FILL_GATE = "block"` để chặn). Câu giữ ảnh của beat khác tính là tái dùng; render
  hết clip stock (`pexels_long._degrade`) cũng không crop ngoài mô-típ. Shotlist đã cân lại giữ thứ tự của nó
  (`rebalance.priority`) khi không có `--priority`; muốn thứ tự mới: `rebalance <id> --priority archival_first --write`.
  `--priority community_first` = thứ tự PO 02/12 dưới đây.
- **Nguồn cộng đồng TRƯỚC (PO 02/12, `--priority community_first`):** beat chưa có ảnh thử Pexels ảnh/video,
  ảnh bảo tàng/Commons (BUD cổ: CHAR được dùng tranh/phù điêu Ajanta, Gandhara), pdvideo trong trần loại; 0–40 s chỉ
  nguồn có chuyển động thật. Chỉ beat còn thiếu mới cần AI (`todo`). `fill` không tìm được asset hợp thì trả beat về AI
  (nếu còn lượt) và ghi `community_miss`. `--priority ai_first` = thứ tự cũ.
- **Reuse trước cộng đồng cho vai cụ thể (PO 04/12) — CHỈ khi thiếu lượt AI** (capacity ảnh < số beat thiếu ảnh; còn
  lượt thì vẽ mới như cũ, lượt AI trống được trả lại cho beat reuse-trước): CHAR / REACT / INSERT / CALLBACK (và
  SYMBOL/PLACE/BREATH có cast, mô-típ, lời nhắc đạo cụ của bible; SYMBOL có từ trong `CONCRETE_TERMS[profile]` ở lời hoặc
  prompt ảnh — hiện chỉ `bud`; gắn tay `concrete: true|false` trên beat thắng từ điển) thử ảnh AI của CHÍNH tập trước Pexels/bảo tàng;
  khung cắt theo hộp chủ thể (`tools/subject_box.py`, cache), không có hộp thì bảng `REUSE_CROPS`. Cổng cũ giữ nguyên
  (trần reuse .20, ≤ 3 lần/ảnh, cách ≥ 8 câu, dHash, cấm 0–40 s, ≤ 3 beat liền cùng nguồn). Tắt: `REUSE_FIRST_ROLES = ()`.
- **Giữ + đổi tư thế máy (`reuse/hold_move`):** beat thiếu ảnh ngay sau một beat có ảnh AI gốc giữ ảnh đó, máy đẩy qua
  các nấc zoom có dừng theo câu (`pan.stops`); tổng ≤ 14 s (`HOLD_MOVE_MAX_S`, 0 = tắt), không nối hai lần giữ, không 0–40 s.
  Báo cáo đếm ở dòng "giữ + đổi tư thế máy" và `rebalance.hold_move`.
- **Trần riêng một tập:** `rebalance <id> --cap pexels=.5 --cap public=.4 --write` lưu `caps_override` trong shotlist (các
  lần rebalance/fill sau tự dùng; `--cap reset` bỏ). Không đổi `CAPS_SET`. Chạm trần thì thử nâng cho tập đó, xem
  `look_sheet`/QA: đạt thì giữ, xấu đi thì `--cap reset`. Báo cáo in "trần đang dùng" + nguồn.
- Bài AI thấp vẫn tự render + đăng. Vòng học thay cho duyệt: thấy asset cộng đồng xấu (cờ, thuốc lá, phố hiện đại trong
  truyện cổ, chữ giả) thì `media_plan.py blocklist add <all|fs|bud|bud_ancient> "<query | pexels:id>" --why "..."`
  (`library/media_blocklist.json`, đọc bởi chọn Pexels/Commons/pdvideo).
- Giữ AI theo hạng: 0–40 s + khung đầu clip → ESTAB đầu chương → REACT → CHAR lần đầu → CHAR dài → INSERT → SYMBOL/CALLBACK.
  Beat còn lại đi bảng thay theo vai (reuse crop mới của ảnh chính bài, Pexels, công cộng, cảnh HF chỉ câu có dữ liệu),
  chốt cuối reuse ESTAB gần nhất. Vai không đổi; không hạ sang chữ.
- Nguồn thay: Pexels/ reuse/ pano/ parallax chạy ngoại tuyến; ảnh/video công cộng chỉ từ
  `output/cl_staging/long/public_catalog.json` hoặc `fill --online` (không có thì lùi về reuse).
- `fill --online` (03/12): ảnh tĩnh công cộng đi nhiều nguồn theo `PUBLIC_STILL_ORDER[profile][vai]` — Smithsonian (CC0,
  đơn vị nghệ thuật, khoá `SMITHSONIAN_API_KEY`), Japan Search/ColBase (từ khoá Nhật từ bảng `PUBLIC_THEMES`; FS chỉ vật
  thể INSERT/SYMBOL, BUD tranh/tượng CHAR/SYMBOL, BUD cổ chỉ Gandhara/tháp), Rijksmuseum, Met, Cleveland, Commons,
  Europeana (khoá `EUROPEANA_KEY`), Wellcome, Openverse (cuối, không CHAR/INSERT). Mỗi ứng viên được **tải thử** (ghi cache
  + khối `evidence` giấy phép vào sidecar), loại khi cạnh dài < 1600 px, trùng dHash ảnh công cộng khác trong bài, hoặc ảnh
  dọc ở beat cần chuyển động (ảnh dọc nhận thì để bridge tự `pinned`). Nguồn 429/Cloudflare/401 ghi sổ hạn mức
  (`source_capacity.py status --channel fs` liệt kê) và nhường nguồn kế; hết nguồn thì beat về AI như #617. Asset cộng đồng
  đã dùng trong 40 tập cùng kênh (`visual_ledger`, ghi khi QA duyệt) không lặp lại. Khoá đọc từ `video_tool_clone/.env`
  (worktree tự trỏ về bản checkout chính; `VIETNEU_ENV_FILE` để đổi). Thử tay: `hf_museum.py search --src si|jps|rijks "…"`.
- Clip hết lượt (CHỈ id đã cân lại; id chưa cân lại chạy y như cũ): `flow_clips.sh` bỏ nguồn sổ báo cạn/hết cap, Flow
  bất thường/Grok ZDR chỉ bỏ nguồn đó (không dừng lô), rồi in `CLIP_FALLBACK <id> <clip>` → `clips --write` gắn Pexels video (beat ≤ 7,5 s; BUD chỉ
  thiên nhiên) → pdvideo → pano ghép 2 ảnh cùng cảnh → parallax (chỉ khi tách lớp được). Câu 1 chỉ pano/parallax ảnh mở bài.
  `check` (plan đã cân lại) chặn mp4 trong ai_media mà `<clip>.src.json` không xác minh được (engine gemini/flow/grok +
  sha256 mp4 + khung đầu), mp4 đứng hình, mp4 chỉ phóng/lia cứng một ảnh (zoompan/Ken Burns).
- Trần theo loại và kênh (đọc và chỉnh MỘT chỗ: `tools/long/rebalance_config.py`): bộ đang dùng ở `CAPS_SET`, số ở `_CAPS`;
  tái dùng `REUSE_MAX_USES`, `REUSE_MIN_GAP_LINES`; sàn mềm AI `AI_SOFT_FLOOR` (dưới sàn vẫn render + đăng, chỉ ghi `degraded`). Cùng file: registry nguồn AI + cap/ngày (chưa đo), giờ đặt lại 07:00,
  `PRIORITY`, `COMMUNITY_FIRST`, `BUD_CHAR_MAY_USE_MUSEUM`.
- Sổ đóng băng stock (24/12): clip đã chọn ghi ngay vào `out/<id>.stock_frozen.json`; chạy lại dùng lại, không hỏi mạng, nên các chương đã
  xong không render lại. Đổi query thì chỉ câu đó chọn mới. Bài cũ chưa có sổ thì tự dựng từ hồ sơ lần render trước. Runner in số shot giữ,
  số shot đổi và các câu CẦN SOÁT LẠI. Xem trước: `tools/long/stock_freeze.py <id>`. Chủ động đổi clip:
  `hf_batch_render.py … --only <id> --chon-lai-stock 12,40` (hoặc `het`); chạy lại lần sau thì bỏ cờ này.
- Video stock nhiều nhà (03/12, PR 2): plan vẫn ghi `provider: "pexels"` (= làn stock); lúc render `pexels_long.prepare`
  xoay nhà theo `rebalance.stock_order` của shotlist (ghi khi `rebalance --write`; FS/BUD: Pixabay → Pexels → Coverr, BUD cổ:
  Pixabay → Coverr → Pexels). Shotlist cũ không có khoá này → chỉ Pexels, y như trước. Nhà 429/Cloudflare/401 nhường nhà kế;
  nhà thật ghi ở `stock_source.provider` và `<id>.stock.json`. Pixabay lọc AI, dọc, < 1920×1080, tag tôn giáo khác
  (`STOCK_TAG_REJECT`), cache phản hồi 24 h. **Coverr đang tắt** (`enabled: False`, chờ Coverr xác nhận dùng thương mại).
  Thử tay: `python hf_stockvideo.py pixabay "misty mountain"` (chỉ in số đếm).
- Phim Lumière/Veyre Đông Dương: catalog tuyển tay `library/public_catalog/pd_films_indochine.json` (chỉ FS ESTAB/PLACE,
  đoạn ≤ 10 s, bản quét gốc); bản trích phim 2025 có `risk` được liệt kê nhưng không tự dùng. IA bộ `universal_newsreels` là PD.
- Mô tả: render có `media_evidence` (bằng chứng giấy phép từ sidecar) in khối "Tư liệu hình ảnh:" mỗi dòng
  `• Nguồn — tiêu đề/tác giả (giấy phép): URL`, BY-SA đã cắt ghi thêm câu bản chỉnh sửa; render cũ in như trước.

## 6. Render + soát

- Trước render, xem bảng `visual_mix`: `video_share` = giây clip + pano + parallax / tổng giây; in riêng số clip, pano và parallax.
  Chỉ Long mới theo `visual_mix_is_new`, dài ≥10 phút: cảnh báo khi dưới 10% hoặc dưới 1 cảnh clip/pano/parallax mỗi 3 phút.
  Hai cảnh báo này không chặn render; nguồn công cộng và AI được đo như nhau. Không đổi ngưỡng chữ/lặp ảnh hay độ dài câu.
```
.venv/bin/python hf_batch_render.py output/cl_staging/long --only <id> --quality looks
```
- Mặc định KHÔNG chạy `HF_QA` (check đầy đủ, ưu tiên render nhanh); chỉ thêm `HF_QA=1` khi viết cảnh/style mới hoặc
  người dùng yêu cầu. Riêng đo tràn chữ LUÔN chạy (cổng QA sau render, dưới).
- Độ to đầu ra (ticket 68, 24/10/2026): trộn → đo → tăng tới đích → limiter đỉnh thật −1 dBTP → đo lại.
  Long −16 LUFS, Short −14 LUFS (`hyperframes_bridge.LOUD_TARGET`). Nhạc nén theo giọng `"duck_db"` (mặc định 6),
  đỉnh tiếng động `"sfx_peak"` mặc định .25 (−12 dB so giọng). Bài dễ lấn giọng (`hf_music.MASKS_VOICE`) không vào Long.
- Nhạc nền tự đặt dưới giọng 21 dB, xoay pool track; video dài tự render luồng
  (`HF_CAPTURE_PARALLEL_STREAM`) — không tốn đĩa, ~4–5 phút.
- `HF_QA=1` chạy `hyperframes check` trước render (WCAG, bố cục) → `<id>.qa.json`; tốn thêm
  ~2 phút. Sửa nhỏ thì chạy lại riêng mốc lỗi: sửa `chunks_cache/qa/<id>/index.html`, rồi
  `npx hyperframes@0.8.75 check . --json --at <t1>,<t2>` trong thư mục đó (Node 26, hoặc 22).
- **Cổng QA sau render (bắt buộc, 28/11)**: `.venv/bin/python tools/long/qa_gate.py <id>` quét khung trống cả video
  (≥ 1 s khung đặc → LỖI), lint plan (`visual_vun`, `visual_rong` → LỖI), tràn chữ (17/12: bridge đo trước render, giữa
  mỗi cảnh có chữ + 85% sơ đồ nhiều câu + mỗi 30 s, cùng bộ đo Short #887 `hf_qa.overflow_errors`; kết quả ở `render.json`
  `overflow`; chữ đứng yên tràn khung/tràn hộp > 2 px, chưa đo hoặc không đo được → LỖI, in `phút:giây` + câu + loại cảnh;
  chương cache chưa có kết quả hợp lệ thì runner chỉ đo lại, không render hình; ~12–25 s/chương, Long 30' thêm ~5–10 phút.
  Tràn cố ý: plan `"overflow_allow": {"87": "lý do", "754.2s": "lý do"}` (câu cả video / mốc giây ±1 s, lý do bắt
  buộc) → qa_gate in dòng "bỏ qua có lý do", không chặn) và dựng tờ khung 15 s
  `out/<id>.qa_sheet.jpg`. Lead MỞ tờ khung, NHÌN: chữ đọc được, ảnh đúng nghĩa, sơ đồ đúng dữ liệu, không ảnh lặp liền kề,
  không thẻ nửa câu. Đạt thì `qa_gate.py <id> --approve`. Kết quả ở `out/<id>.qa_gate.json` kèm băm mp4: render lại
  thì phải quét và duyệt lại. Sửa → render lại (TTS được cache).
- **Cổng** (nguồn duy nhất; số lấy từ hằng số `hf_batch_render.py`, đổi ở code thì sửa bảng này):

  | Cổng | Ngưỡng | Mức |
  |---|---|---|
  | Ảnh/chữ tĩnh trơn (không cine/hiệu ứng), 120 s đầu | > 8 s (`PACE_MAX_STATIC`) | CHẶN |
  | Cảnh có chuyển động (clip, pan, cine, parallax, panorama), 120 s đầu | > 15 s (`PACE_WARN_MOVING`) | cảnh báo |
  | Bảng cần đọc (`ledger`, `list`, `compare`, `timeline`, `map`, `stat`) | miễn trần | — |
  | Chữ trên nền trống liên tục, 120 s đầu / 40 s đầu (O2) | > 1,5 s | CHẶN |
  | O1 câu 1 có hình; O3 ≥ 6 hình khác nhau trong 40 s đầu; O5 cấm ảnh ref | — | CHẶN |
  | O4 từ khoá title trước giây 15; O6 lời meta; O7 lộ trình trong 40 s đầu | — | cảnh báo |
  | `cuts` tạo đoạn < 3 s; ảnh gần giống liền kề (`anh_lap_ke`); thẻ rác (`visual_vun`) | — | cảnh báo lint; `visual_vun` CHẶN ở `qa_gate`/đăng |
  | Chữ khoá trong 120 s đầu (kể cả `kinetic`) | > 15% | CHẶN |
  | Lỗi ERROR của `visual_mix` (Long `layout_policy: v2` mới) | — | CHẶN |
  | Cảnh giữ > 25 s (trừ `slow_hold`); một loại cảnh > 25%; chữ khoá cả video > 15% khi không `kinetic` | — | cảnh báo (`"pacing": "strict"` thì chặn) |
  | Khung đặc ≥ 1 s trong mp4 (`tools/long/qa_gate.py`) | std < 6 | CHẶN đăng |
  | Chữ đứng yên tràn khung/hộp (`render.json` `overflow`, `tools/long/qa_gate.py`) | > 2 px | CHẶN duyệt |

  Tiền tố chặn: `hf_batch_render.PACING_BLOCK_PREFIXES`. Plan tắt cổng mở đầu bằng `"opening_gate": "off"` (ghi lý do).
- Độ to Long: mặc định −16 LUFS / đỉnh thật −1 dBTP. Plan khai `"loudness": {"lufs": -15.0, "tp": -2.0}` để đổi (lufs −24..−10, tp −6..−0.5; sai thì cảnh báo + dùng mặc định). Không có khoá thì y như cũ.
- Gửi người dùng bản nén 720p + thumbnail khi là thiết kế mới; chờ duyệt (`hold`).

## 7. Thumbnail & Đóng gói
Xem toàn bộ quy chuẩn đóng gói theo số liệu thực nghiệm, luật L1–L6 và công cụ kiểm lời hứa trong skill `long-packaging` (`.claude/skills/long-packaging/SKILL.md`).
Từ 23/10 (docs/adr/0005): nền AI không chữ (ChatGPT/Codex, chủ thể cận mặt, chừa mảng trống; **Long FS: chủ thể là con giáp hoặc biểu tượng của hạn, không có người**, ADR-0019 mục 6) + chữ tự đặt
(`tools/long/thumb_cb.py <nền> <ra> full q=175 "t=DÒNG1|DÒNG2|CÂU HỎI" pal=BUD|FS`): tên mỏ neo + chữ ưu tiên 2–5 từ (tối đa 8 khi cần nói rõ nghịch lý; PO 03/11: hiểu trong 1–2 giây trên điện thoại, không lặp title, đúng nguồn),
soát bản 168 px, so tờ đối thủ. Cũ: `hf_long_thumbnail.make(...)` (2 chữ lớn, 1 câu hứa, nhãn series) chỉ còn dự phòng.
Không trùng ảnh hero trong cùng series. Kiểm lời hứa bằng `python tools/long_packaging/promise_check.py <plan>`.

## 8. Đăng
Video có ảnh AI phỏng dựng người/nhân vật rõ mặt: đặt `"ai_faces": true` trên phần tử plan Long
(`output/cl_staging/long/plan_long_*.json`). Uploader khai `status.containsSyntheticMedia: true`
và thêm đúng một dòng cuối mô tả: "Một số hình là phỏng dựng bằng AI dựa trên tư liệu."
Không có khoá thì giữ hành vi cũ; không in credit/AI lên hình.
Từ 07/12 (YouTube answer/14328491): cảnh AI trông như thật về sự kiện/nơi có thật, cảnh như thật nhưng không có thật,
hoặc nhạc AI chủ đạo → `"ai_realistic": true` (cũng bật nhãn). Plan dùng ảnh/clip kho AI phải khai CẢ `ai_faces` lẫn
`ai_realistic` bằng true/false. Khai nhãn không giảm tiền; không khai nhiều lần có thể bị đình chỉ YPP.

`tools/publish/upload_long.py --only <id> --confirm`: riêng tư + hẹn giờ, dò sâu khung giờ (search.list
cộng dồn), mục lục chương có mốc, ghi nguồn ảnh + nhạc đúng track đã trộn, gắn thumbnail,
thêm playlist (công khai, idempotent). Mỗi kênh một API project, quota riêng; hết quota
search thì chờ reset 14:00 VN, không đăng mù. Kiểm lại bằng video ID (privacy, publishAt).
**Đổi giờ hẹn chỉ qua `tools/publish/slot_guard.py move <kênh> <video_id> <giờ UTC> --confirm`** (dò khung đã có video, gửi đủ status, kiểm lại). Không gọi videos.update tay: 02/12 kéo lịch 11 Long FS tay -> 5 khung phát hai video cùng lúc. Soát trùng: `slot_guard.py audit fs bud vsd` (chỉ đọc).
Mô tả Long BUD có 3 khoá plan tuỳ chọn (FS không đổi): `"desc_niem"` (một dòng niệm sau đoạn mở), `"desc_xem_them": [{"title","video_id"}]` (≤3, mục "🌸 Xem thêm"; thiếu mà có `series_key` thì tự lấy ≤3 Long cùng `series_key` đã đăng trong uploaded.json), `"desc_cta"` (một dòng kêu gọi bình luận, trước phần nguồn/credit).
`upload_long` gọi `seo_check.check_row` (ticket 69) trước mỗi lần đăng: ERROR thì dừng (bỏ qua bằng `--seo-ok`).
`seo_check` còn soát thân thiện quảng cáo (`library/ad_friendly_terms.json`: hứa chữa bệnh, xổ số/lô đề, tục, máu me = ERROR; dọa chết/bệnh = WARN). Sau khi đăng, uploader tự ghi hồ sơ dấu vết sáng tạo `output/cl_staging/ops/creative/<id>.json`.
`upload_long` DỪNG khi (28/11): chưa có cổng QA duyệt đúng bản mp4 (`tools/long/qa_gate.py`, bỏ qua bằng
`--qa-skip "<lý do>"` chỉ khi PO cho); plan có ảnh/clip kho AI mà chưa khai `ai_faces` và `ai_realistic`.
Trước khi đăng, thêm một dòng dự đoán vào `output/cl_staging/ops/predictions.jsonl` (#672: `topic` = id plan, `check`,
`pred.views_7d [lo,hi]`, `why`); thiếu thì `upload_long` dừng và in dòng mẫu (`--no-prediction "<lý do>"` chỉ khi PO cho).
Chấm sau hạn: `tools/ops/score_predictions.py`.
Plan khai `"seo": {"keyword": "..."}` + tag đầu trùng keyword; keyword nằm trong 4 từ đầu tiêu đề, 150 ký tự đầu
mô tả và 3 câu đầu lời đọc. Tiêu đề > 60 ký tự, < 8 tag, > 5 hashtag chỉ cảnh báo.

## 9. Dọn
Sau khi đăng: `python hf_cleanup.py` (xem trước) rồi `--apply` chuyển mp4/wav của video đã đăng vào Thùng rác. Đĩa thiếu thì
Lead tự đổ Thùng rác: `docs/ops/lead-runbook-fs-bud-vsd.md` mục 1.

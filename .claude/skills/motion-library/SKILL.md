---
name: motion-library
description: "Danh mục cảnh của kho hiệu ứng video dài (longform.js, style laban_long / inkwash_long): sơ đồ vòng 12 con giáp, ngũ hành, bản đồ, dòng thời gian, so sánh, số đếm, trích dẫn, chữ theo nghĩa, minh hoạ SVG, thẻ kết shader; bố cục ảnh (2.5D, ghim bảng, tràn khung...). Dùng khi viết `visuals`/`media` cho plan video dài, hoặc cần biết kho có hiệu ứng nào."
---

# Kho hiệu ứng video dài

Mã: `hyperframes_short/compositions/longform.js` + `longform.css`. Bộ chọn `pick()` lấy biến
thể ÍT DÙNG NHẤT trong video, không lặp lần ngay trước, rng hạt giống theo nội dung (render
lại y hệt). Ghi `"variant"` trong spec để ép. Xem cả kho: `python hf_showreel.py looks`
(Phase C riêng: thêm `c`).

## Sơ đồ — `visuals: {"<câu>": spec}`
Sơ đồ chiếm từ câu gốc tới `until` (mặc định = `at` lớn nhất trong steps/items/pins).
Không được đè ảnh/figure/sơ đồ khác (bridge chặn). Bước hiện đúng lúc đọc: `at` = số câu,
`word` = từ trong câu đó (mốc từ bám âm thanh thật, hf_align).

| type | spec | biến thể |
|---|---|---|
| `wheel` | `title, steps:[{at, rel: focus/xung/tamhinh/tamhop/luchop/hai/pha, chi:[...], label, word}]` | tilt, assemble, spin |
| `elements` | `title, year:{element, label}, steps:[{at, from, to, kind: sinh/khac/hoa, card:{yr,sub,note}, pill}]` | swing, rise |
| `years` | `items:[{yr, sub, note, at, word, mark}]` (mark = vòng tròn vẽ tay) | flip, deal, count |
| `list` | `title, items:[{at, text, word}]` (+ dạ quang mục đang đọc) | cascade, stack, spotlight |
| `timeline` | `title, items:[{yr, label, at, word, now}]` | — |
| `compare` | `title, left/right:{eyebrow, title, body, badge, at, word}` | — |
| `stat` | `value, suffix, label, at` (đừng đặt `word` ở cuối câu → vòng trống). QA 06/10: số + `suffix` dài ("260 chữ", "24 lá thư") hoặc số ≥ 5 chữ số TRÀN vòng → bỏ suffix, đưa đơn vị vào `label` ("CHỮ · ..."); số lớn dùng thẻ `word` | — |
| `doc` | `file` (+ `page` cho PDF Commons), `tag`, `tone`, `moves:[{x,y,z,at,word,d}]` — trang sách quét: phủ kín khung, lia tới dòng đang kể. Đừng dùng `photo` cho trang dọc (thu nhỏ không đọc được, nhãn đè phụ đề) | — |
| `quote` | `source?` — chữ = chính câu đang đọc, cụm `**...**` được tô | page (Vox), kinetic, glass |
| `map` | `countries, context, labels:{Tên: nhãn}, bbox:[lon0,lat0,lon1,lat1], route, pins:[{name, sub, lon, lat, at, word, side}]` | — (hf_geo nướng sẵn biên giới) |
| `word` | `text?, fx?` — mặc định cụm đánh dấu; fx theo nghĩa: dissolve, rays, split, crack, ripple, wave, flicker, grow, slam | — |
| `illus` | `scene: road/sunrise/lotus/moon/house, title?` | — |
| `endcard` | `text, sub` — nền shader WebGL | — |

Thẻ chương tự động cho câu in đậm trọn câu: zoom, slam, split, roll, depth, ink.
Chuyển cảnh tự chọn: push, pushup, zoom, wipe, iris, blurfade (vào thẻ chương = zoom/iris).

## Ảnh / clip — `media: {"<câu>": {kind: image|video, query, reveal?, layout?, tag?}}`
Plan Long mới (`"layout_policy": "v2"`, skill long-video) bỏ trống `layout`/`cine` thì `hyperframes_bridge.assign_layouts_v2` gán. Plan có `"motion_policy": "v2"` (Long mới) thì `hf_motion_v2` tự chọn `cine.transition_in` (cut mặc định; flash_white / light_leak / match_dissolve / dip_black / whip có lý do + giãn cách) và letterbox cho media nhãn PHỎNG DỰNG; `cine.transition_in` nhận thêm `light_leak`. Plan thiếu khoá này giữ `auto_layouts` (chia đều). Tên layout: frame (ô của style), full, card3d, split, split_r, polaroid, pinned, **depth** (2.5D: tách chủ thể bằng Vision; không tách được → card3d). Clip video: full / card3d / frame, không gắn cine. `reveal`
(ink chỉ nền giấy, wipe, iris, rise) — depth bỏ reveal. Ảnh giữ qua các câu sau tới ảnh
kế / tiêu đề chương / sơ đồ / 22 giây.

**Đổi media theo từ ngay trong một câu (079):** thêm `cuts` vào media gốc:
```json
{"kind": "image", "query": "Vietnam old citadel", "cuts": [
  {"at": "bên sông", "kind": "image", "query": "Vietnam river", "layout": "full", "cine": {"cam": "pan_left"}},
  {"at": "trở về", "kind": "video", "query": "Vietnam village landscape"}
]}
```
Mỗi cut khai báo media đầy đủ (mọi kind/path/query/crop/layout/cine thông thường), không
kế thừa ảnh trước. `at` khớp từ/cụm từ có dấu, không phân biệt hoa/thường/dấu câu, lấy lần
đầu sau mốc trước; mốc thiếu/trùng/đảo bị chặn. Không lồng cuts hoặc gắn lên thẻ chương.
Bridge lấy đúng timestamp karaoke/manifest, chuyển bằng transition mặc định, giữ phụ đề
nguyên câu; thiếu timing thì ghi **ƯỚC theo số tiếng đọc**, kể cả số viết bằng chữ số.
Các shot có phần tử media riêng, camera dừng tại biên shot, không chồng tween trên cùng
thuộc tính. Chỉ shot cuối được giữ qua dòng sau. Layout v2 gán từng shot, layout/cine ghi
tay giữ nguyên; kiểm trùng byte và crop giống ảnh thường. `pan.stops` của shot chỉ trỏ
chính dòng gốc, không kéo pan xuyên shot kế. `hf_media_sheet.py plan` hiện cả các cut.
Cổng hình 120s đầu đo từng shot; ngưỡng ở bảng **Cổng**, `long-video` §6.

**Luật overlay ảnh (PO 16/11, ticket 072):** `full` không tự đè chữ khoá, dù câu có cụm `**đánh dấu**`; cụm chỉ được tô màu trong phụ đề. `split`/`split_r` và thẻ `kc-*` chỉ lấy cụm đánh dấu thật, không lấy 4 chữ đầu. Nếu không có cụm, `split`/`split_r` về `full` + camera; với ảnh khác cũng dùng visual chữ riêng (`word`, `quote`, `stat`…) để làm beat text. Nhãn nhận diện chỉ theo `tag` tường minh trong media, ví dụ `"tag": "Tê-mi-ya · 16 tuổi"`; nhãn lower-third gọn hiện khoảng 2,5 giây rồi mờ, không tự sinh nhãn loại ảnh hay nguồn. Ảnh `layout: "full"` không có `cine`/`pan` tự nhận camera theo id ảnh; không lặp kiểu camera tự gán ở ảnh full kế tiếp. Ảnh rộng ≥ 2:1 dùng `pan`. Camera/pan ghi tay được giữ.

## Không khí (tự động)
Hạt bay (bụi vàng nền chàm / cánh hoa nền giấy), vệt sáng ấm mỗi lần sang chương, chùm hạt
bung ở thẻ chương, vệt sáng kính lướt qua panel.

## Short dọc BUD (silence, oilpaint, lightfield, inkwash, dustbeam)
Khuôn cũ: Short BUD mới dựng theo skill `shorts-studio` §4 mục 2 (v2 đa cảnh, thẻ kệ tượng lớn). Phần dưới cho plan đang dùng các style này.
Các style này nạp `longform.js` + `shortform.css` (đặt lại vị trí cho 1080x1920). Plan short
(`output/cl_staging/bud/plan_b*.json`) thêm `visuals` như video dài, NHƯNG chỉ 5 loại:
`word`, `quote`, `illus`, `stat`, `list` (bridge chặn loại khác). Chuyển cảnh + không khí
vẫn là của style short. Câu 1 hook = `word` (fx theo nghĩa) hoặc `stat`
(số đếm chạm đích đúng lúc đọc); 2–3 ảnh; câu có lời kinh = `quote` + `source` (thẻ chỉ mang
phần sau dấu hai chấm); câu kết = `illus` hoặc ảnh. `list` ≤ 4 mục, `until` nếu mục nằm ở
câu sau. Không đặt `title` cho illus (đè dòng kicker).
Câu 1 (hook) không dùng `reveal: ink`: vệt mực loang ~1 giây đầu là tờ giấy trống.
Mốc `word` phải là từ ở ĐẦU câu (vd "vòng", "nối"), không phải từ cuối câu -- nếu không
bước sơ đồ chỉ kịp hiện nửa giây trước khi chuyển cảnh.

## Phase D cho short (mặc định từ 30/09/2026, người dùng đã duyệt demo)
Mượn từ hồ sơ S-tier của Youtube_Creator_V2. Mỗi row short thêm:
`"caps": "chunk", "loop": true, "sfx": true, "silence": [<câu ask>]`.
- `sfx` (hf_sfx): tiếng động bám mốc cảnh -- BUD chuông/chuông xoay/mõ, FS cồng/tích tắc;
  mức mặc định `sfx_gain` 0.42 (người dùng xin nhỏ hơn bản demo 0.55).
- `caps: chunk`: phụ đề 2–4 chữ, chữ nhấn tô màu. `loop`: khung cuối về cảnh mở màn.
- `silence`: câu hỏi lặng (visual `ask`) -- không phụ đề, không tiếng, nhạc nền tắt.
- Cảnh mới: `doc` {file|query, moves[{at,word,x,y,z,d}], tone, tag} lia máy trên ảnh tư liệu;
  `photo` {file|query, circles[{x,y,r,at,word}], label} ảnh in + vòng khoanh đỏ;
  `clock` {title, until, steps[{at,word,chi}]} 12 canh giờ; `ask` {text?}; quote `variant: "type"`
  (máy chữ); `timeline` dọc ở khung dọc.
- Ảnh tư liệu: `hf_commons.py search "<từ khoá>"` (chỉ PD/CC0) -> `"file": "File:..."` trong
  visual doc/photo hoặc media `{"kind": "commons", "file": ...}`. Toạ độ khoanh: kẻ lưới ảnh rồi đọc.

## Thư viện tham khảo ngoài + quy ước dạng cảnh — `references/prompt_motion/`
234 mẫu prompt-motion.com phân loại cho FS/BUD (25/10/2026). Đọc `quy_uoc.md` trước khi chọn cảnh hay viết cảnh mới:
12 luật chung (một cảnh một ý, chuyển động bám lời, cấm crossfade / hạt bung / lens flare / glow / HUD góc, mọi khung là hàm
thuần của t, soát khung tĩnh trước render), 12 dạng cảnh D1–D12 kèm spec và mẫu, hàng đợi cảnh MỚI (ưu tiên `shadow_theatre`,
`paint_over`), và các thành phần engine đang vướng danh sách cấm (`blurfade`, hạt bung thẻ chương; `lens-flare` đã gỡ 13/12).
Giao thợ viết cảnh mới bằng `prompt_mau.md`.

## Xoay chữ toàn Long (151, PO 25/11)
Beat text ≤10% thời lượng. `tools/long_text_rotation.py` chọn có trí nhớ trên toàn Long trước khi tách chương, lưu `text_effects`: không lặp hiệu ứng ở hai beat chữ kế nhau; mỗi hiệu ứng ≤25% khi ≥4 beat. Chọn hiệu ứng hợp nghĩa trước trong phần quota còn lại; không tự ép mọi câu phủ định sang gạch bỏ. Dưới 4 beat hoặc ghi tay làm bất khả thi thì lint/runner cảnh báo `!! chữ lặp hiệu ứng`.
Kho có sẵn: word rise/drop/type/sync/flip/wipe/zoom/slam; dissolve/rays/ripple/grow theo nghĩa; strike chỉ câu phá ngộ nhận và vẫn theo quota. Keycard dùng stamp/cascade/placard/lens + brush (giấy) hoặc gold (tối); nếu quota cần kiểu thứ sáu thì dùng word có sẵn. Quote xoay 5 variant, list xoay 3 variant có sẵn và giữ nội dung; nếu trần 25% không thể thỏa trong cùng host thì cảnh báo để Lead chọn lại cảnh. Không thêm hiệu ứng mới. `fx`/`preset`/`variant` ghi tay giữ nguyên; preset khóa QA tiếp tục opt-in. `kinetic_suggest` chỉ là gợi ý, không tính thành hiệu ứng đã chạy; keycard auto của plan cũ chưa render thì không suy ra tần suất biến thể.

**Bảng `ledger` cỡ lớn (BUD/FS):** ghi `"size": "xl"` khi bảng ít dòng hoặc người xem lớn tuổi. Dòng tới 132 px, chữ tới 60 px, tự lùi cho vừa ô dài nhất, cả khối căn giữa khung. Hợp nhất tới 8 dòng; `media_plan check` nhắc ô kéo chữ xuống dưới 34 px.

## Chữ theo nhịp — 8 preset opt-in (`longform.js`, khóa `preset`)
Renderer chỉ chạy khi visual **đúng host** có `"preset"`. Không có preset thì word/stat/quote/compare/ask đi đường cũ. Catalog vẫn `qa: khoa` — `scene_picker` không chọn các tên này làm `type`. `plan_enrich` ghi `kinetic_suggest` (opt-in, người viết xoá được), không tự chép `preset` vào visual.

| preset | host | khi nào |
|---|---|---|
| `number_impact` | `stat` | câu có số liệu — enrich tự gợi ý |
| `quote_reveal` | `quote` | câu trích — enrich tự gợi ý |
| `contrast_split` | `compare` | câu đối lập — enrich tự gợi ý |
| `question_answer` | `ask` | câu hỏi — enrich tự gợi ý |
| `keyword_spotlight` | `word` | câu có cụm `**...**` — enrich tự gợi ý |
| `kinetic_punch` | `word` | câu nhấn (`chính là` / `mới là`) — enrich tự gợi ý |
| `decode_reveal` | `word` | gõ tay; BUD hồ sơ chữ tắt decode gắt |
| `image_text_fusion` | `word` | gõ tay; cần `src`, thiếu ảnh thì lùi về chữ |

Mỗi Long mới: 3–6 gợi ý, không hai dòng liền nhau, không dòng đã có visual ghi tay, không 40 giây đầu nếu dòng thuộc cold open. Ví dụ bật: `{"type":"stat","preset":"number_impact","value":16}`.

## Chọn cảnh cho kịch bản
Mỗi 3–5 giây một thứ mới trên màn hình. Con số/năm → years/timeline/stat. Quan hệ con giáp
→ wheel. Mệnh → elements. Địa danh → map. Hai vế đối lập → compare. Lời kinh / câu đáng
nhớ → quote. Một khái niệm mạnh (vô thường, tỉnh thức) → word. Mở chương cảm xúc → illus.
Lời chào cuối → endcard. Còn lại để ảnh/video theo `layout_policy` của plan (skill long-video).

## Công thức short v2 (BUD + FS truyện, khuyến nghị biên tập từ lịch 14/11/2026 — `hf_batch_render.short_v2_issues` không chặn render)
Rút từ đánh giá 28 ngày tới 03/10/2026 (`python hf_shorts_report.py <từ> <đến> --curves`): short nào cũng dừng ở
~900–1.000 view (vòng thử feed Shorts), chỉ bài xem hết > 90% mới bứt lên. Bài yếu rơi người xem ở 20–50% thời
lượng = câu 2, khi câu 2 là định nghĩa/thuật ngữ. Bài < 20 giây bị feed đẩy kém (FS trung vị 122 view).
- Câu 1 (<= 22 tiếng): tình huống cụ thể có người xem trong đó ("Sếp khen đồng nghiệp trước cả phòng...").
- Câu 2: LẬT — đối lập bằng hình ảnh cụ thể ("người kia đã ngủ yên, còn mình nằm thức"). KHÔNG "gọi là / nghĩa là / Nhà Phật gọi đó là".
- Câu 3–4: nội dung, thuật ngữ, lời kinh (quote `variant: "type"` + số kinh), mẹo thực tế.
- Câu 5: trả lời đúng câu hỏi của tiêu đề, nối ý về câu 1 (vòng lặp `loop`).
- Câu 6: hỏi lặng (`ask`, `silence: [6]`) mời bình luận.
- Short BUD mới không theo khuôn câu này (skill `shorts-studio` §4 mục 2). FS dạng truyện dùng ngân sách v2 nếu phù hợp; FS tra cứu/lịch dùng profile `short_win_9_18`, đích thời lượng 10–16 giây, không áp floor tiếng. Căn cứ thử nghiệm FS trong brief 093: nhóm ≤16s median 2d 10.413 view (n=46), nhóm ≥23s 2.284 (n=16). Năm sinh dùng `word`, không dùng `stat` (stat in "1.990").
- Row thêm `insight` (câu trả lời một câu → dòng đầu mô tả + hashtag có dấu), `tags_vi` (tag có dấu),
  tuỳ chọn `hashtags`, `cta`. Uploader (tools/publish/upload_bud.py / tools/publish/upload_fs.py) tự dựng mô tả mới khi có `insight`.
- Chủ đề: BUD ưu tiên lane `niem`/`doi` (đời thường, cảm xúc — xem hết 78%), `phap` thuần lý thuyết yếu nhất (58%,
  0,3 đăng ký/1k) → giáo lý phải đi qua một tình huống. FS ưu tiên chuyện của chính người xem (năm sinh/mệnh/tuổi,
  mẹo nhà ở); Kinh Dịch lý thuyết chuỗi khái niệm (f29_c "Thái cực sinh lưỡng nghi" 34%) tránh, hoặc buộc vào đời sống.
- **Short v3 (lịch từ 18/11/2026): "neo" + hồn riêng.** Bài học kênh CL (V2, 05/10/2026): short neo vào vụ án có tên riêng
  hồi từ 0 lên ~1.000 view trong vài giờ; mô tả mở bằng một đoạn kể ngắn + link nguồn; tag là tên riêng có dấu.
  KHÔNG chép nguyên xi: mỗi short ghi `"anchor"` (tên riêng / con số / chi tiết cụ thể) có mặt trong tiêu đề hoặc câu đầu.
  - BUD: neo = nhân vật, nơi chốn, vật trong kinh và Phật giáo Việt (Angulimāla, Kisā Gotamī, Anāthapiṇḍika, Kỳ Viên,
    Trần Nhân Tông, Yên Tử, chuông chùa, chiếc mõ). Giọng hiền, chữa lành; lời Phật kèm số kinh, `source` có link SuttaCentral
    (`hf_sutta.link("Trung Bộ 86")`). Ví dụ: "Angulimāla bị ném đá, Đức Phật chỉ nói một câu" thay cho "Lỡ làm sai có sửa được không?".
  - FS: neo = năm sinh, ngày cụ thể, địa danh/nhân vật Việt (Tả Ao, kinh thành Huế, Văn Miếu, Tết 6/2/2027), vật trong nhà
    (lọ hoa bàn thờ, hũ gạo muối nước). Giọng "truyền thống để tham khảo", có phần thực tế. Ví dụ: "Lọ hoa bàn thờ: trái hay phải,
    người xưa xếp theo nguyên tắc nào?" thay cho "Bàn thờ đặt hoa thế nào cho đúng?".
  - Runner CHẶN lời giật gân (`short_tone_issues`: chấn động, rợn người, tiền về ồ ạt, tiên tri, đổi đời...) và NHẮC thiếu
    neo / thiếu link kinh (`short_hook_hints`). Giờ đăng: `hf_slots.current(kênh)` (tự đổi giờ yếu, xem `hf_slots.py`).
- Nhạc nền short (lịch từ 18/11/2026): mỗi short một bài, `hf_music.short_pick` (ít dùng nhất trong 8 short gần nhất,
  sổ `output/cl_staging/<kênh>/bgm_shorts.json`, bản cắt cùng độ to bài chuẩn trong `chunks_cache/bgm_short/`); uploader
  ghi nguồn đúng bài từ render.json. Trước đó cả 240 short BUD / 113 short FS chung một bài.
- Chọn chủ đề/góc: đọc `output/cl_staging/briefs/<kênh>.md` (hf_brief: short cao/thấp nhất kèm câu mở, giờ, độ dài; cầu ngoài).
- Upload BUD/FS: `youtube_upload` giữ sổ `output/upload_log.json` (session trước byte đầu, đứt thì hỏi lại phiên; trần 24 giờ
  đang tắt, hằng số `GUARDED`); "đã upload" / `UploadInDoubt` -> kiểm kênh rồi `python youtube_upload.py --forget <file>`.
- Trùng chủ đề: `python hf_novelty.py check <bud|fs> "Tiêu đề"` (so với ~1.700 video mỗi kênh, cả nguồn ngoài; làm mới bằng `hf_novelty.py refresh`). Guard v2 chặn; đã soát tay thấy khác thì ghi lý do vào `novelty_ok`.
- Mẫu: `output/cl_staging/build_shorts_v2_1.py` (b44, f40), `build_shorts_v2_2.py` (b45, f41).

## Kiểu chữ thẻ chữ `word` — plan `"wordts": true` (04/10/2026, mặc định cho long/short mới)
Trước đó mọi thẻ chữ cùng Be Vietnam Pro 800 màu kem. Giờ `pick()` xoay kiểu ÍT DÙNG NHẤT, không lặp liền kề
(ép bằng `"ts"` trong spec). Phông nạp ở bridge (WORDTS_FONTS, đều có bộ tiếng Việt), kèm Lora cho thẻ trích kinh.
- BUD: solid · duo (2 cỡ, từ nhấn màu) · editorial (Playfair nghiêng + 2 vạch) · serene (Cormorant) · script (Charm nét bút)
  · marker (chữ sẫm trên vệt dạ quang) · outline (Oswald rỗng, từ nhấn tô đặc).
- FS: solid · duo · editorial · gold (Fraunces mạ vàng, chỉ nền tối) · poster (League Gothic + vạch) · outline · marker (nền tối).
- `"A · B"` → vế A nhỏ, xuống dòng, vế B to màu nhấn. Một vế: nhấn 1–2 tiếng cuối.
- Chuyển động mượn beat.js của Youtube_Creator_V2: thẻ không có `fx` theo nghĩa thì xoay slam/rise/drop/type;
  `"KHÔNG PHẢI X · Y"` (cả ĐỪNG/SAI/CHẲNG PHẢI) tự `strike`: gạch vế X rồi làm mờ — hợp phá ngộ nhận.
- split/crack chỉ dùng kiểu một dòng (không duo/marker/outline).
- Chuyển động thêm (04/10 tối): `sync` — mỗi từ hiện ĐÚNG lúc giọng đọc tới (mốc hf_align), từ nhấn nảy khi được
  đọc; cụm nằm cuối câu thì hiện mờ trước (luật dead-air của V2) · `flip` lật 3D từng từ · `wipe` vệt quét + gạch chân
  · `zoom` lao từ xa tới rồi trôi · `breathe` giãn chữ + nhoè khép lại (chỉ xoay vào khi kiểu serene/script).
  Các chuyển động mới cho cả khung chữ trôi chậm (scale 1→1.035) để thẻ không đứng im. Ép bằng `"fx"` trong spec.

## Kho ảnh ngoài Commons — `hf_extmedia.py` (media `{"kind": "ext", "ref": "<nguồn>:<id>", "tagged": true}`)
Wellcome (tranh Ấn/Hoa xưa, Phật bằng màu bột PD), Art Institute of Chicago (CC0; IIIF tối đa 843px + header
AIC-User-Agent — đây là lý do `aic:` từng 403), Europeana (ảnh Đông Dương: Rijksmuseum, Deutsche Fotothek…; từ khoá
"Hanoi", "Tonkin" chứ không "Indochine pagode"). `hf_media_sheet.py find` hiện các ứng viên này với mã X.

## Phim tư liệu PD/CC — `hf_pdvideo.py` (media `{"kind": "pdvideo", "ref": "...", "start": 12, "dur": 15, "fit": "cover", "label": "TƯ LIỆU 1921"}`)
Clip động thật thay cho Pexels: Wikimedia Commons (Lumière/Veyre 1896-1900, Albert-Kahn/Léon Busy 1913-1921 ở Hà Nội,
chùa Hương, Phù Đổng, Angkor — CC0), Internet Archive (chỉ Prelinger / FedFlix-NARA / cơ quan liên bang Mỹ / phim
≤1930 có PDM; giấy phép người tải tự khai bị loại), NASA (trăng, sao). `ref`: `commons:File:X.webm` | `ia:<id>[/<file>]` |
`nasa:<id>`. Cắt tối đa 20 s → mp4 1920x1080 không tiếng (`fit`: cover · pad · blur — phim 4:3 nên dùng `blur`).
Chọn đoạn bằng `python hf_pdvideo.py strip <ref>` (dải khung hình kèm mốc giây). Danh mục đã kiểm:
`output/cl_staging/long/research/pdvideo_refs.json`. Giữ file .json cạnh mp4 (bằng chứng giấy phép).

## Bộ style bổ sung (#258) — dùng tiết chế, CHỈ khi plan gọi tên
Sáu cảnh "điểm nhấn" lấy ý tưởng thị giác từ catalog animation ngoài (viết lại clean-room trong
`longform_styles.js` + `longform_styles.css`, nạp sau `longform.js` ở 7 style Long). Chúng KHÔNG phải nền chính:
không bộ chọn nào (pick, LAYOUT_POOL, studio, builder) tự chèn; không đổi mặc định của cảnh nào ở trên. Luật PO:
mỗi video Long **tối đa 3 cảnh style**, **không hai cảnh style liền nhau** (bridge chặn mỗi lần render,
`hf_batch_render.style_scene_issues` chặn cả plan). Mọi cảnh bám mốc câu như thường (`at`/`word`, `until`); tất định
(hạt phim, bút, mực sôi tính từ t); chữ tiếng Việt có dấu (Anton, Yeseva One, Cormorant, Dancing Script, Itim, IBM Plex Mono —
cố ý KHÔNG trùng họ font kho đã nạp, vì @font-face kép làm lệch raster chữ của cảnh cũ).
Xem mẫu: `python hf_style_demo.py stills` (PNG) hoặc `python hf_showreel.py looks s1|s2|s3` (video).

| type | khi nào | kênh | spec |
|---|---|---|---|
| `woodcut` | một thông điệp mạnh, châm ngôn, con số, mở/kết chương kiểu mộc bản (mực đen + son đỏ trên giấy dó) | BUD (kinh mộc bản), FS (sấm ký, ấn), Văn Sử Địa, CL (poster tuyên ngôn) | `text` ("A · B": A nhỏ, B to), `motif`: lotus/bagua/enso/pagoda/house/mountain/incense/meditator/gate/tower, hoặc `value` (số lớn thay motif), `tone`: paper/dark (mặc định theo theme), `steps[0]` = lúc băng chữ hiện |
| `papercut` | mở cảnh kể chuyện, không khí nơi chốn (diorama giấy cắt nhiều lớp, thị sai, nguồn sáng đổi) | BUD (tích Phật, chùa), FS (long mạch, làng), Văn Sử Địa (thành cổ) | `scene`: pagoda/mountain/citadel/village, `time`: night/dawn/day/dusk, `text`, `sub`, `steps[0]` = thẻ chữ, `steps[1]` = cửa sáng đèn |
| `oneline` | nối 2–4 ý bằng một nét liền (thiền, khí mạch, chuỗi khái niệm tối giản) | BUD, FS, MIM (ý tưởng nối ý tưởng) | `items:[{motif, label, at, word}]` (≤4; motif như woodcut), `title`, `tone` |
| `film16` | tư liệu lịch sử, mở hồ sơ vụ án, "năm ấy…" (đen trắng, hạt, xước, thẻ tiêu đề khung kép, đếm ngược) | Văn Sử Địa, CL, BUD/FS khi kể sử | `kicker`, `title`, `sub`, `year` (→ số La Mã), `leader: true` (đếm ngược 2 s), `caption` (gõ máy, góc trên trái), ảnh nền tuỳ chọn `file`/`query`/`museum` (bridge tải như `doc`); `steps[0]` = thẻ (khi có ảnh), `steps[1]` = caption |
| `blueprint` | mặt bằng, mặt cắt, hướng nhà, sơ đồ hệ thống, biểu đồ cột có kích thước | FS (bát trạch, mặt bằng), Văn Sử Địa (thành luỹ, địa lý), MIM (sơ đồ máy), CK (biểu đồ) | `scene`: house/wall, hoặc `items:[{kind: rect/circle/line/poly/dim/label/hatch, …, at, word}]` (toạ độ 1920×1080), hoặc `bars:[{label, value, at, word}]` + `unit`; khung tên: `title`, `sub`, `scale`, `code`, `sheet` |
| `pencil` | ký hoạ di tích/vật chứng, "hình dung lại" không lộ mặt (dựng hình → nét → tô bóng) | Văn Sử Địa, CL (ký hoạ hiện trường), BUD (ký hoạ chùa), MIM | `scene`: pagoda/gate/boat/tower/bust/lotus/house/mountain, `title`, `sub`, `notes:[{text, x, y, at, word}]` (≤4, x/y = điểm mũi tên trỏ), `steps[0]` = tiêu đề |

Ví dụ (Long Văn Sử Địa, 3 cảnh cách nhau):
```json
"visuals": {
  "4":  {"type": "film16", "kicker": "Phim tư liệu", "title": "Lũy Thầy", "sub": "Đào Duy Từ", "year": 1631, "leader": true, "caption": "Đồng Hới, 1631"},
  "19": {"type": "blueprint", "scene": "wall", "title": "Luỹ Thầy · mặt cắt", "scale": "1 : 500", "code": "LT-01"},
  "41": {"type": "woodcut", "text": "Một luỹ · chặn cả đàng ngoài", "motif": "gate", "steps": [{"at": 41, "word": "chặn"}]}
}
```
Không hợp: BUD không dùng `film16` cho hình Đức Phật (ảnh phải nguyên vẹn, trang nghiêm — chỉ thẻ tiêu đề/ảnh chùa);
FS giữ `tone: dark` cho woodcut/oneline/pencil trên nền chàm (mặc định theo theme: night → tối, paper → giấy).
Short dọc chưa mở (bridge chặn như các cảnh Long khác). CL/MIM/CK (creator_v2): Long của họ dựng bằng
`motion/hf/assets/engine/casewide.js` (HyperFrames, không nạp longform.js) → muốn dùng thì đồng bộ hai file
`longform_styles.*` sang `creator_v2/motion/hf/compositions/` (bản sao của `hyperframes_short/`) và thêm một loại cảnh
casewide gọi `HF_LONG.visuals.<style>.build/enter` với `ln`/`ctx` cùng khuôn (`start`, `end`, `words`, `until`).

## Trục cõi `realm_axis` + chuyển chương `tower` + nhịp `pace_profile: "listen"` (Long BUD theo tầng, 18/12)

Thiết bị cho Long có cấu trúc DỌC (đầu tiên: 31 cõi, 27/01/2027; chẩn đoán ở `docs/research/2026-12-18-bud-render-dot-pha.md`).
Opt-in hoàn toàn, chỉ chạy khi plan có `"motion_policy": "v2"`; plan không có khoá thì không nạp script, không đổi opts hay
băm chương. Mã: `hf_realm.py` (parse, cắt theo chương, gắn `ln.realm`), `hyperframes_short/compositions/realm/realm_axis.js`
(thư mục con, NGOÀI băm engine: sửa nó không làm Long cũ render lại; bọc `HF_LONG.motion2` + `chapter`/`signatureChapter`,
không sửa longform.js/engine.js), `hf_pace_profile.py`, `hf_foley.realm_layer`.

```json
"motion_policy": "v2",
"pace_profile": "listen",
"realm_axis": {
  "levels": 31,
  "bands": [{"id": "kho", "from": 1, "to": 4, "name": "Bốn đường khổ", "color": "#c0603a"},
            {"id": "duc", "from": 5, "to": 11, "name": "Người & trời Dục giới", "color": "#e6b65a"},
            {"id": "sac", "from": 12, "to": 22, "name": "Sắc giới", "color": "#a9d0e8"},
            {"id": "tinhcu", "from": 23, "to": 27, "name": "Tịnh Cư", "color": "#cfe9e4"},
            {"id": "vo", "from": 28, "to": 31, "name": "Vô sắc giới", "color": "#f4efe2"}],
  "open": {"level": 5},
  "chapter_variant": "axis",
  "chapters": {"<số câu **tiêu đề chương**>": {"level": 6, "dir": "up", "via": "cloud", "sub": "tầng trời thấp nhất",
                                              "from": "<ảnh local>", "to": "<ảnh local>"}}
},
"realm_beds": {"gap": 26, "xfade": 2.5, "bell": false, "bell_gap": 16,
               "bands": {"kho": "ember"}, "chapters": {"<số câu>": "earth"}, "open": "earth"}
```
- `bands` vắng = 5 dải mặc định ở trên (Abhidhammattha Saṅgaha). Dải phải phủ đủ 1..levels, không chồng.
- `level`: một tầng hoặc `[thấp, cao]` (chương gom tầng: dải sáng cả khoảng, chip "8–11 / 31"). `dir` vắng -> so với tầng
  trước. `via`: `cloud` (lên, mặc định), `light` (lên Sắc/Vô sắc), `mist` (xuống), `ember` (xuống khổ cảnh: than hồng xa,
  bóng tối dịu, KHÔNG lửa dữ / hình doạ), hoặc đường dẫn ảnh lớp chuyển. `from`/`to` vắng -> ảnh liền trước thẻ / ảnh đầu
  tiên sau thẻ (render theo chương: `hf_realm.chapter_slice` lấy ảnh local cuối của chương trước). Cảnh đầu chương sau thẻ
  nên là `layout: full` cùng ảnh `to` để nối liền.
- Hình: trục 31 vạch mép trái (y 170..860, dưới HUD, trên phụ đề). Thẻ chương: trục MỞ thành mục lục (nền tối mép trái,
  nhãn nhóm 30 px), máy quay đi lên/xuống tháp ảnh (ảnh cũ -> lớp chuyển -> ảnh mới, mây/khói tiền cảnh trôi 1,8x thị sai),
  chấm sáng leo đúng nhịp máy, thẻ "CHƯƠNG n / tiêu đề / Tầng thứ n trên 31" hiện ở 62% quãng đi. Quãng đi = 60% khoảng thẻ
  chương, kẹp 2,4–5 s (cần nghỉ chương ~2,5 s, `TN_giang_cham`). Thân chương: trục THU GỌN trên viên thuốc tối 52% + chip
  "6 / 31" nền tối 80% (đọc được trên trời sáng lẫn khổ cảnh tối; đã sửa lỗi mờ + nhãn đè vật sáng của prototype).
- `chapter_variant: ""` giữ thẻ chương cũ, chỉ dùng lớp phủ trục.
- `pace_profile: "listen"`: 90 s đầu và cổng mở đầu/120 s như cũ; từ phút 5 ảnh giữ tới 45 s (bridge `media_holds`
  `listen_from`; ảnh có `pan`/hold_move vẫn kẹp 20 s; cổng "cảnh đứng > 25 s", visual_mix, pace gate, `bare_lines` và
  `media_plan.hold_owner` cùng tính listen), `media_plan.py fill` bỏ b-roll chung (stock/truy vấn,
  `mix_auto`; giữ `lock`/`hero`) sau phút 5 và CẢNH BÁO hero giữ > 45 s hoặc câu không có hero (thêm ảnh, không lấp).
- `realm_beds` (cần `realm_axis` để biết nhóm cõi): nền tổng hợp tất định, lọc 120 Hz, 26 dB dưới giọng, crossfade ở
  tiêu đề chương; `earth` (người: gió đất + Rê trầm), `pad` (Dục giới: ngũ cung Rê 290–740 Hz), `bowl` (Sắc), `clear`
  (Tịnh Cư), `still` (Vô sắc: một nốt treo), `ember` (khổ cảnh: gió khô + nhịp trầm, không la hét). Chương không khai
  báo giữ nền chương trước. Chuông bát ở thẻ chương MẶC ĐỊNH TẮT (`"bell": false`): events()/preset C đã gõ
  temple_bell (BUD) / gong (FS) ở mọi tiêu đề chương, hai chuông chồng nhau nghe rối; chỉ bật `"bell": true` khi đã tắt
  chuông chương của kênh. Nền sinh theo khối 30 s float32 (RAM nhỏ). Chạy cả mix_long cũ lẫn preset C.
- Thử: `python hf_showreel.py draft realm` (lên Tứ Thiên Vương, xuống khổ cảnh; worktree cần chép 3 ảnh AI vào
  `output/cl_staging/long/research/ai_media/` vì REPO_ROOT của worktree là chính nó). Test: `tests/test_realm_axis.py`.
- Chưa làm (PR sau): nhạc chữ ký ngũ cung soạn bằng `creator_v2/motion/bgm/orch.py` (`"bgm_compose"`), khoá
  `loudness` của PR mix.

## Vẽ cơ chế: cảnh nào vẽ dần theo lời (CL / MIM / CK, ghi chú 15/12/2026)

Ghi chú tra cứu từ đợt nghiên cứu v5, không phải luật. Ý: khi lời đang giải thích một cơ chế, hình tốt thường là chính cơ chế ấy hiện ra theo từng chữ (xem `creator_v2/docs/pm/dao-dien-hinh-anh.md` 2.6), thay vì một thẻ chữ mô tả nó. Phần trên của file này nói về kho `longform.js` (BUD/FS); Long CL/MIM/CK dựng bằng `creator_v2/motion/hf/assets/engine/casewide.js` (+ `chart.js`, `lab.js`), cảnh khai trong `data/long/<t>/gen_scenes.py`, khoá hợp lệ ở `creator_v2/motion/long/scene_params.py`. Bảng dưới đọc từ mã (không đoán), theo cái mỗi cảnh làm theo mốc `at` của lời:

| Cảnh | Vẽ dần theo lời thế nào | Dữ liệu thật đưa vào được không |
|---|---|---|
| `map` | Biên giới tự vẽ, tuyến (`routes`, `route`) vẽ dần giữa các ghim, ghim rơi xuống đúng `pins[].at`, `zoom` trôi theo thời gian cảnh | Ghim và tuyến theo toạ độ; nền là bản đồ nướng sẵn (`geo`) |
| `bars` | (`variant`: columns/race/pictograph/versus, #876) Từng cột mọc (`scaleY`) đúng `items[].at`, nhãn số hiện sau 0,35 s, cột `acc` nhấn một lần | Có: `items:[{k, v, lbl, at}]`, `max`, `unit` |
| `counter` | Số đếm từ `from` đến `to` giữa `at` và `until`, đáp sớm rồi trôi nhẹ | Có |
| `ledger` | (`variant`: book/receipt/register/notebook, #876) Từng dòng hiện đúng `rows[].at`, giá trị cắt cứng sau 2 khung, dòng tổng bật lò xo một lần | Có |
| `timeline` | Trục chạy ngang, mỗi mốc hiện đúng `items[].at` | Có |
| `units` | Lưới ô, các ô sáng lần lượt từ `litAt` ("k trên N") | Chỉ số ô sáng và tổng |
| `dots` | Mỗi chấm một người, các nhóm đổi màu theo `groups[].at` | Có (`total`, `groups`) |
| `calendar` | Lật trang theo ngày đến `endAt` | Có |
| `candles`, `race`, `waterfall`, `heat`, `stack`, `book` | Nến vẽ từ trái sang phải, đường chạy, thác tiền, lưới ô nóng dần kèm bộ đếm cộng dồn, cột chồng; mỗi bước đúng `at` | `heat` nhận `cells:[{k, v, at}]` (số tiền thật từng ô), `candles` nhận dữ liệu nến từ `chartdata.py` |

Cần biết thêm:
- `chart.js` thoát ngay khi `C.theme` không phải `chart` (đầu file: `if (C.theme !== "chart") return`). Nghĩa là các cảnh hàng cuối của bảng có sẵn cho kênh theme chart; trên theme MIM/CK chúng **chưa được kiểm là bật được**. `scene_params.py` cũng không liệt kê khoá của chúng, chỉ cảnh báo "loại cảnh do theme/engine ngoài casewide.js". Muốn dùng một lưới ô nóng dần hay thác tiền trên MIM/CK thì đó là việc cho skill `motion-scene-dev` (thử bằng showreel và `hf_qa`), không phải thứ ghi tay vào spec rồi hy vọng.
- Từng cảnh chạy một lần theo mốc `at` rồi giữ khung để đọc. "Giữ đủ lâu" là phán đoán của người viết cảnh: hỏi mình người xem đọc xong con số trước khi cảnh đổi chưa (câu 13 ở mục 6 của sổ tay đạo diễn).
- Một video cũ từng dựng "bản đồ nhiệt" thành thẻ chữ: đó là lỗi cách dùng, kho không thiếu cảnh. Nếu một cơ chế cần vẽ mà không cảnh nào ở trên làm nổi, ghi rõ chỗ thiếu vào `director.md` để người quyết có mở ticket `motion-scene-dev` hay không; đừng thay cảnh đang có. Bảng chưa đo độ mượt hay độ đọc được của từng cảnh, chỉ ghi cái mã làm.
- Nhãn nguồn nhỏ: `srcnote` (dòng góc dưới phải), `credit`, `caption` có sẵn trên nhiều cảnh. Dùng cho biểu đồ và ảnh tư liệu.

# Chuỗi phân cảnh, hạ nhạc, nhịp cắt nhanh CK, và xử lý khi thiếu ảnh AI

Ngày: 18/12/2026. Chỉ nghiên cứu, không sửa code, không gọi bot ảnh, không render. Mọi tên cảnh, tham số, hằng số dưới đây đọc trực tiếp từ code ở `creator_v2/` (có ghi file). Chỗ nào là suy luận hoặc chưa kiểm được thì ghi **[chưa kiểm]**. Đây là đề xuất để Lead và chủ kênh quyết, không phải luật hay cổng mới.

Nguồn đã đọc: `CLAUDE.md`, `.claude/skills/creator-long/SKILL.md` (nằm ở `vietneu-main/.claude/skills/`, không ở `creator_v2/`), `docs/pm/dao-dien-hinh-anh.md` (mục 9), `docs/pm/storytelling-guide.md` (§15, mục Ngân sách chữ & lặp ảnh), `motion/hf/assets/engine/casewide.js`, `chart.js`, `cine_v3.js`, `motion/long/{scene_kit,scene_params,cine_auto,cinematic_v3,build_long,ai_fallback,ai_remap,pdvideo,collage,cutout}.py`, `tools/visual_mix.py`, `webauto/{flow,leonardo,bing,muse,chatgpt,gemini_video,upscale}.py`, `scripts/{ai_img_request,ai_images,muse_img_request}.py`, `docs/ops/{flow,leonardo,bing}.md`, `data/long/cl-bonnie-clyde/`, và thống kê độ dài cảnh của hơn 30 Long đã dựng trong `motion/hf/assets/long/*/ch*/data.js`.

## 0. Tóm tắt một đoạn

1. **(a) chuỗi phân cảnh làm được ngay bằng cảnh `photo` có sẵn**: 4 đến 6 cảnh `photo` liền nhau, mỗi cảnh một `cam` (`push_in`, `pull_out`, `dolly`, `pan`, `tilt_up`) và `focus` riêng, `illus: "PHỎNG DỰNG"`. Cảnh có nhãn này **tự được letterbox 2.39:1** (`cinematic_v3.is_reenactment`), nên chuỗi đã có dáng phim mà không cần code. Thiếu là một hàm dựng gọn (`scene_kit.sequence`), một mẫu prompt chuỗi, một cách ghi "cùng danh tính" cho cổng `visual_mix`, và (quan trọng nhất) nguồn ảnh giữ nhân vật nhất quán.
2. **(b) hạ nhạc: engine có `question`, `slam`, `brand` hạ nhạc; không có cách khai "im" theo câu hay theo cảnh bất kỳ**, và mức hạ cố định 0,12 (khoảng -18 dB) bằng bước nhảy cứng, không có đường vào/ra mềm; tiếng động và không khí (`sfx.wav`) không bị hạ. Phần thêm nhỏ nhất: khoá `hush` trên cảnh, một nhánh trong `mix_chapter`, và bỏ tiếng động trong cửa sổ đó. Khoảng lặng của giọng 1 đến 2 giây **đã có**: `{"t": "...", "p": 1.5}` hay dấu `‖` trong dòng lời.
3. **(c) nhịp 3 đến 4 giây cho CK**: cổng cho phép (`MIN_SHOT_S = 2.5`), nhưng CK hiện đang ở **trung vị 5,0 đến 6,1 giây mỗi cảnh** (10 Long CK). Biểu đồ (`candles`, `race`, `waterfall`, `bars`, `heat`, `stack`, `breadth`, `basket`, `ledger`, `counter`) và cắt nền (`escape` + `cutout.py`) có sẵn. **Chưa có cảnh ghép tít báo nhiều dòng** (`paper` hiện là một trang nhất mô phỏng kiểu Ý, một tít). Phần thêm: cảnh `headlines` mới, và một hàm chia nhịp trong `scene_kit`.
4. **Thiếu ảnh AI**: một Long dùng chuỗi ở 2 đến 3 khoảnh khắc cần **6 đến 9 ảnh AI gốc** (không phải 12 đến 18), nếu mỗi khoảnh khắc chỉ có 2 đến 3 ảnh gốc khác khung và còn lại là cận cắt, tư liệu thật, hay b-roll chen. Thứ tự dự phòng ở mục 2.3. Điểm mấu chốt: **trong một chuỗi chỉ dùng một nguồn ảnh AI** (trộn nguồn thì mặt nhân vật đổi), và **chuỗi thiết kế để không cần mặt rõ ở mọi ảnh** (vai, tay, bóng, lưng, vật), vì mặt nhất quán là thứ khó nhất mà không nguồn nào hôm nay bảo đảm.

---

## 1. Hiện trạng engine và phần thêm nhỏ nhất

### 1.A Chuỗi phân cảnh (4 đến 6 ảnh liên tục, cùng nhân vật và bối cảnh, mỗi ảnh có chuyển động chậm)

**Đã có, dùng ngay**

| Cái cần | Có sẵn ở đâu | Tham số |
|---|---|---|
| Ảnh có máy chạy chậm | `B.photo` (`casewide.js`, `CAM`), `scene_kit.photo()` | `cam`: `push_in` (1,0 đến 1,16), `pull_out`, `dolly` (1,03 đến 1,15 kèm trượt 36 px), `pan` (1,12, trượt 90 px), `tilt_up`; `move`: in/out/pan; `focus: (x, y)`; `zmax` (mặc định 0,12) |
| Hạt, sương, bụi, mưa, lửa nến | `CINE_FX` | `fx`: `fog`, `dust`, `rain`, `god_rays`, `candle_flicker`, `embers`, `mist_drift`, `snow_ash` (tối đa 3 lớp mỗi cảnh) |
| Chuyển cảnh | `cineTrans`, `hf_transitions.js`, `scene_params.CINE_TRANSITIONS` | `transition_in`: `dip_black`, `flash_white`, `whip`, `light_leak`, `match_dissolve` (hoà tan hai ảnh cùng bố cục: hợp chuỗi cùng một phòng) |
| Dáng phim | `cinematic_v3.is_reenactment`, `LETTERBOX_BAR = 138 px` | Cảnh `photo`/`pano`/`broll` có `illus` chứa "PHỎNG DỰNG" tự letterbox 2.39:1; `letterbox: false` để tắt |
| Nhãn khai AI | `illus` | chip trên khung, mỗi cảnh một chip (storytelling-guide §15 mục 4) |
| 2.5D | `cine_v3.js`, `scene.depth` | chỉ 10 đến 20% cảnh ảnh (`DEFAULT_RATIO = 0.15`), cần cắt nền; không nên đặt hết vào chuỗi |
| Ảnh tách chủ thể bước ra | `escape` + `collage.py cut --keys` + `cutout.py` (rembg, ~20 s mỗi ảnh CPU) | dùng làm "cú đẩy" ở cuối chuỗi, chỉ một lần |
| Ba ảnh dọc cạnh nhau | `layout: "triptych"` (`photo_layout.py`) | tối đa 3 ảnh dọc, không hợp chuỗi nhưng hợp "ba khuôn mặt" |
| Ảnh rộng lia | `pano` | 8 đến 20 s, tối đa ~180 px/s |
| Từ ảnh sang clip | `webauto flow generate --mode video --image <khung đầu>` (Omni 1.2, 3 credit/giây tới 10 s) và `webauto gemini-video` (~3 clip/ngày, gói Pro) | biến một ảnh gốc đẹp thành chuyển động thật, 15 credit cho 5 giây |
| Độ dài cảnh | `scene_params.MIN_SHOT_S = 2.5`, `MAX_SHOT_S = 9.0` | chuỗi 3 đến 4 giây mỗi ảnh nằm trong cổng |

Ví dụ làm tay ngay hôm nay (không code): trong `gen_scenes.py` viết năm lần `P(...)`/`A(...)` liền nhau, ví dụ ch00 của `cl-bonnie-clyde` đang đi `_AI(c, "ai01", "dust1", cam="push_in", ...)`: mỗi chỗ một khoá `aiNN`. Chuỗi chỉ là năm khoá liền nhau với `cam` xen kẽ và `focus` khác.

**Thiếu**

1. Không có hàm "dựng chuỗi một phát": người viết phải nhớ xen `cam`, không để hai cảnh liền cùng `cam` (`cine_auto` làm việc này cho cảnh không ghi `cam`, nhưng cảnh ghi tay thì bỏ qua), và lặp `illus` + `fx` giống nhau.
2. Cổng `visual_mix` (`tools/visual_mix.py`) đếm lặp theo `(ảnh, style)`. Cận cắt từ một ảnh gốc **nếu lưu thành file riêng thì tính là ảnh khác**; nếu dùng cùng khoá với `focus`/`zoom` khác thì tính cùng ảnh (ngưỡng cảnh báo >4, lỗi >6). Chưa có cách khai "đây là cận của ảnh gốc X" để cổng và người đọc phân biệt hợp lệ với lách.
3. Không có mẫu prompt chuỗi: `ai_prompts.md` (ví dụ Bonnie) là bảng 12 ảnh lẻ, mỗi ảnh một khoảnh khắc, mỗi prompt tự mô tả lại nhân vật. Không có "khối neo" dùng chung (tuổi, áo, mặt, ánh sáng) dán vào đầu mọi prompt của chuỗi.
4. Không có tờ soát chuỗi (contact sheet theo hàng) để xem năm ảnh có cùng một người, cùng một phòng không. `img_sheet.py` soát từng ảnh.
5. Công cụ ảnh **không có ảnh tham chiếu** ở chế độ ảnh: `webauto flow generate --mode image` không có `--ref`; `--image` chỉ dùng cho video (khung đầu); `flow shots --ref` chỉ cho video. Leonardo, Bing: không có tham số tham chiếu trong `webauto/leonardo.py`, `bing.py` **[chưa kiểm giao diện web có tính năng này không]**. Đây là lý do mặt nhất quán chưa bảo đảm được bằng công cụ.

**Phần thêm nhỏ nhất (thêm vào, không thay)**

- `motion/long/scene_kit.py`: hàm mới `sequence(keys, at_list, *, cams=None, focuses=None, illus="PHỎNG DỰNG", fx=None, transition_first="dip_black", tone=None, identity=None)` trả **list** cảnh `photo`. Xen `cam` theo vòng `push_in, dolly, pull_out, pan, tilt_up` mà không lặp liền nhau; `illus` có ở mọi cảnh (để letterbox đều); `fx` chung; chuyển cảnh chỉ ở cảnh đầu; ghi `seq: "<tên>"` và `identity: "<khoá gốc>"` vào mỗi cảnh. Khoảng 40 dòng + test trong `tests/test_scene_kit.py` theo mẫu có sẵn. Dùng: `scenes += sequence(["ai02a", "ai02b", ...], [t0, t1, ...])`.
- `motion/long/scene_params.py`: cho phép hai khoá mới `seq` và `identity` (engine đã bỏ qua khoá lạ, nhưng `scene_params` là chỗ báo lỗi chính tả; thêm vào danh sách khoá hợp lệ).
- `tools/visual_mix.py`, hàm `measure`: nếu cảnh có `identity`, đếm lặp theo `identity` thay vì tên file. Nhờ vậy năm cận cắt từ một ảnh gốc được cổng nhìn là **một danh tính dùng 5 lượt**: không lách được bằng cách lưu thành file khác, và người dựng thấy cảnh báo >4 đúng chỗ. Ở chuỗi thiết kế tốt thì ảnh gốc xuất hiện tối đa 3 lần (xem mục 3). Đổi này chỉ chạy với cảnh có `identity`, các Long cũ không đổi.
- `motion/long/ai_prompt.py` (hoặc file mới `ai_seq.py` cạnh nó): sinh khối `ai_prompts.md` cho chuỗi từ một "khối neo" + danh sách góc máy (`wide / medium / over-shoulder / detail / low-angle / silhouette`), kèm dòng "KHÔNG có mặt rõ" cho các góc không cần mặt. Chỉ ghi file mẫu, không gọi bot.
- `motion/long/img_sheet.py`: thêm chế độ in một hàng theo `seq`.
- `motion/long/crop_variants.py` (mới, tuỳ chọn): từ một ảnh gốc ≥2560 px (cổng `lowres_camera` đã soát ngưỡng này) cắt N khung 16:9 theo danh sách `(x, y, w)` ghi tay hoặc theo mặt, lưu `img/<khoá>_c1.jpg ...` kèm `.json` ghi `source`/`identity`. Dùng cho "1 ảnh gốc + cận" ở mục 2.3.

### 1.B Hạ sâu hoặc tắt nhạc ở khoảnh khắc nặng, kèm 1 đến 2 giây lặng

**Đã có**

- `build_long.py` dòng ~2000: `quiet` = cảnh `question` (cả cảnh), `slam` (từ `at-1,0` đến `at+0,4` nếu `spec.slamDrop`), `brand` (`t0-0,2` đến `t1`). Trong `mix_chapter` mỗi cửa sổ thành `volume=enable='between(t,a-0.1,z)':volume=0.12` trên đường nhạc (khoảng -18 dB, **bước nhảy cứng**, không rampe).
- `music_lift` (chỉ Long mới): ở thẻ chương nhạc thoát khỏi nén theo giọng. Ngược hướng với im.
- Đoạn nhạc theo chương: `chNN.json` `bgm` là danh sách ô `{file, at, gain, start, end, fin, fout}` (neo theo câu; `fin` mặc định 1,5 s, `fout` 2,0 s). **Khoảng trống giữa hai ô = nhạc im**, nhưng muốn nhạc quay lại thì phải chép tay file và đặt `at`. Dùng được ngay cho một khoảnh khắc lớn (cách hiện nay, phải chọn hai `file`).
- `gain` của ô chỉ hạ được (tối đa 1, mốc 0,12), `check_mix_level` buộc nhạc nhỏ hơn giọng 12 đến 21 dB, đo trung bình cả chương nên một đoạn im ngắn không làm hỏng cổng.
- Không khí `spec.ambience` ({chapter, from, to, kind, gain_db}) và tiếng động `sfx_long.build` nằm trong `sfx.wav` (đường `[1:a]volume=0.42`), **không bị `quiet` hạ**.
- Giọng nghỉ: dòng lời `{"t": "...", "p": giây_nghỉ_sau}` (`line_pause`, mặc định 0,32 s, sau câu hỏi 0,6 s) hoặc dấu `‖` (`script_lines.py`). Muốn "1 đến 2 giây lặng" của giọng thì người viết lời đặt `p: 1.5` ở câu nặng. Đây là quyết định của người viết lời (viet-loi-long.md), hình và nhạc chỉ đi theo.
- `docs/pm/dao-dien-hinh-anh.md` §9.2, 9.7 đã nêu đúng khoảng thiếu này (mục "Cái còn thiếu" 1, 2, 5, 7) và cảnh báo **không biến im lặng thành công thức** (mọi chương rút nhạc ở cùng một chỗ thì người nghe học được mẫu trong hai chương).

**Thiếu**

1. Không có cách khai im theo cảnh hay theo câu, và không về 0 thật: `0.12` là sàn (khoảng -18 dB, vẫn nghe).
2. Không có rampe: bước nhảy cứng có thể nghe như cái cắt, không như "nhạc rút dần rồi tắt".
3. `sfx.wav` và `ambience` không im theo; whoosh/thud/màn trập ở đúng khoảnh khắc nặng sẽ phá lặng.
4. Không có tờ nhìn đường nhạc theo giây (`audio_sheet`); `music_level.json` chỉ ghi trung bình.
5. Kho nhạc CL mỏng ở mood tối (dao-dien-hinh-anh 9.7 mục 3); không liên quan trực tiếp tới hạ nhạc nhưng ảnh hưởng nếu phải tách ô nhạc.

**Phần thêm nhỏ nhất**

- Khoá cảnh `hush` (hợp lệ trên mọi loại cảnh; khai trong `scene_params.py`): `true` (mặc định: nhạc về 0 trong cả cảnh, rampe xuống 0,6 s trước cảnh và lên 1,2 s sau) hoặc `{"depth": 0.0..0.12, "pre": 0.6, "post": 1.2, "sfx": true}`; `depth: 0` = tắt hẳn; `sfx: true` bỏ luôn tiếng động và không khí trong cửa sổ.
- `build_long.py` (cạnh dòng ~2000): `hush = [(s["t0"], s["t1"], opts) for s in scenes if s.get("hush")]` rồi chuyển vào `mix_chapter(..., hush=hush)` và `calibrated_bgm_gain(..., hush=hush)` (để phép đo gain không bị lệch; hàm này nhận `quiet` đúng như vậy).
- `mix_chapter`: cạnh biểu thức `duck`, thêm một filter `volume=eval=frame:volume='<hàm tuyến tính theo t>'` có rampe; không đổi `quiet` hiện có.
- `sfx_long.build(case, dst)`: bỏ sự kiện rơi trong cửa sổ `hush` có `sfx: true` (đọc `case["scenes"]`, đã có sẵn trong tay). Không khí: hạ `gain_db` cùng cửa sổ hoặc cũng bỏ.
- Lời: người viết lời chèn `p` 1,0 đến 2,0 ở câu nặng; Lead quyết (không là việc của bộ dựng).
- Test: `tests/test_bgm_*.py` mẫu; thêm một test dựng `mix.wav` từ voice + nhạc giả 3 giây có `hush`, đo RMS trong cửa sổ so với ngoài cửa sổ.
- Chỗ dùng gợi ý, không phải luật: khoảng 2 đến 3 lần mỗi Long (đúng với bản đồ 9.2 đã ghi), mỗi chỗ một lý do trong `director.md`. Không thêm cổng.

### 1.C Nhịp cắt nhanh 3 đến 4 giây mỗi cảnh cho CK (biểu đồ thật, ghép tít báo, ảnh người cắt nền)

**Đo hiện trạng** (từ `data.js` của các Long đã dựng): CK trung vị 5,0 (`ck-ty-gia-ky-luc-2026`) đến 6,1 giây (`ck-k7-the-gym`); CL 5,1 đến 5,6; MIM 4,9 đến 5,6. Một Long CK hiện có 192 đến 335 cảnh. Nhịp 3,5 giây nghĩa là khoảng **1,5 lần số cảnh** (300 đến 500 cảnh một Long 25 đến 30 phút). Cảnh `photo` chiếm 40 đến 50% (76 đến 165 cảnh), phần còn lại `broll`, `ledger`, `counter`, `bars`.

**Đã có**

- Cảnh dữ liệu vẽ dần, không cần ảnh: `bars` (variant `columns`/`race`/`pictograph`/`versus`), `candles`, `race`, `waterfall`, `heat`, `stack`, `breadth`, `basket`, `book` (`chart.js`, theme `chart`), `ledger` (book/receipt/register/notebook), `counter` (classic/flap/gauge/receipt), `stat`, `compare`, `list_`, `timeline` (rail/circle/wave/...), `calendar`. Dữ liệu thật: `motion/long/chartdata.py`, `finance_data.py` **[chưa đọc nội dung, chỉ thấy tên và vị trí]**.
- `chartcam` (P5, `cinematic_v3.plan_chartcam`): máy bám đầu vẽ biểu đồ CK/MIM, phóng vào rồi lùi ra. Sẵn sức cho nhịp nhanh.
- Cắt nền: `escape` (người bước ra khỏi khung), `look: collage` (hình cắt giấy xé), `depth` 2.5D; công cụ `cutout.py` (rembg) và `cutout_clean.drop_fragments`.
- Cảnh `paper` (`casewide.js` ~dòng 2144): trang nhất báo xoáy vào; tham số `{mast, date, ed, head, vi, img}`. Hiện **chỉ một tít, mặc định mặt báo "LA CRONACA" (kiểu Ý, hợp CL camorra)**.
- `sticker` (items rơi dán, `{it, vi, at, x, y, rot, sm}`), `board` (ghim ảnh + dây nối): có thể làm "bàn tít" nhưng không phải cắt nhanh từng tít.
- `scenes_from.py`/`autosplit.py` tách cảnh >9 s; nhưng không có "đích 3,5 s".

**Thiếu**

1. **Cảnh ghép tít báo nhiều dòng** (3 đến 6 tít nhanh, đóng dấu/ khoanh đỏ số liệu). `paper` chỉ một tít.
2. **Không có cách đặt nhịp theo kênh**: người viết `gen_scenes` phải tự chia mốc `sp`; `check_scene_durations` báo lỗi cảnh <2,5 s sau khi có TTS thật. Không có hàm "chia câu dài thành 3 đến 4 nhịp xen biểu đồ / ảnh / b-roll".
3. **Nguồn hình cho 1,5 lần số cảnh.** Cổng `visual_mix`: <4 ảnh khác nhau mỗi phút chỉ cảnh báo, ảnh tĩnh >4 lượt cảnh báo, >6 lỗi; chữ toàn màn hình >10% cảnh báo/lỗi theo `TEXT_WARN/TEXT_ERROR = 0.10`. Nhịp nhanh mà dùng ảnh lặp hoặc thẻ chữ sẽ vỡ cổng. Phải thêm **cảnh dữ liệu và b-roll**, không thêm thẻ chữ.
4. Quy ước CK: không logo, biển hiệu, tên công ty trong clip và ảnh (skill creator-long, mục 2). Tít báo thật có tên báo (là thương hiệu) và có thể là ảnh bản quyền; tít chỉ dùng chữ đặt lại (mô phỏng), tên báo hư cấu hoặc không có.

**Phần thêm nhỏ nhất**

- `casewide.js`: `B.headlines = (s, d) => {...}` cảnh mới (khung `B.paper` làm mẫu): `{heads: [{text, at, tag?, hit?}], mast?, tone?, bg|vid?}`. Mỗi tít trượt/đóng dấu vào đúng mốc `at` (0,6 đến 1,0 s), tít chứa số liệu có vạch đỏ `hit`. Tối đa 6 tít. Không nằm trong `TEXT_KINDS` nếu có nền ảnh/clip (như `paper`); nếu nền trống thì tính chữ, nên luôn có `bg`/`vid`.
- `scene_kit.py`: hàm `headlines(heads, at=None, ...)` + khoá trong `scene_params.py` + một hàng trong `tools/casewide_showreel.py` (để có ảnh xem trước; `WHEN` mô tả: "chuỗi tít báo dồn dập cho tin kinh tế").
- `scene_kit.py`: hàm `pace(spans, plan, target=3.5)` nhận một khoảng lời dài (ví dụ 12 giây) và danh sách vai (`chart`, `photo`, `cutout`, `broll`, `headline`) rồi trả danh sách cảnh có mốc `at` chia đều 3 đến 4 giây, mỗi vai gọi hàm tương ứng của kit. Chỉ là hàm sinh cảnh, không đổi gì ở engine.
- Cổng: giữ nguyên. Khi chạy `html`, cổng 120 giây đầu và `floor.py` vẫn áp dụng.
- Gợi ý lượng hình cho nhịp nhanh (ước, **[chưa kiểm]**): trong 25 phút khoảng 430 cảnh 3,5 s, trong đó 40% cảnh dữ liệu (không tốn ảnh), 20% b-roll (clip stock/PD), 15% tít/ledger/counter, 25% ảnh (khoảng 110 lượt, khoảng 70 ảnh khác nhau). Số này lệch cao hơn mức CK hiện tại (76 đến 165 cảnh `photo`) nhưng chủ yếu là thêm cảnh dữ liệu.
- Thử trước: dựng một chương CK ở nhịp 3,5 giây và đặt cạnh chương cùng nội dung ở nhịp cũ (CLAUDE.md: "dựng thử một chương và so với chương tương ứng của `golden`"). Số liệu giữ chân (AVP CK 47 đến 80%, dao-dien-hinh-anh mục 3) cho thấy **vấn đề CK là CTR/đóng gói, không phải hình thân bài**; nhịp nhanh là một giả thuyết cần thử, chưa có bằng chứng nội bộ rằng nó tăng giữ chân.

---

## 2. Thiếu ảnh AI

### 2.1 Mọi nguồn ảnh AI hiện có (đọc từ code, docs, memory; trạng thái hôm nay chỉ nói chắc nếu có trong yêu cầu)

| Nguồn | Hạn mức mỗi ngày | Chất lượng | Giữ nhân vật nhất quán? | Trạng thái hôm nay |
|---|---|---|---|---|
| **Google Flow ảnh** (Nano Banana 3 mặc định; Pro theo chủ kênh 30/11) `webauto flow generate --mode image`, `tools/flow/flowloop.py` | NB3 0 credit, khoảng 20 ảnh/ngày (`docs/ops/flow.md` mục 3); Pro có hạn mức riêng, từng chạm trần (30/11) | Tốt nhất đang có (chủ kênh đòi Pro cho SS-tier) | Chưa: chế độ ảnh không có tham chiếu; chỉ nhất quán nhờ prompt "khối neo" **[chưa kiểm]** | Giao diện mới làm hỏng script (theo yêu cầu). Cần sửa trước, **[chưa kiểm được hôm nay]** |
| **Flow clip** (Omni 1.2 Flash, Veo 3.1 Lite) | 50 credit/ngày miễn phí (Veo 10 credit, tối đa 5 clip) hoặc ngân sách 1050 credit tới 23/12 (omni12: 5 s = 15 credit); `shots --ref` cho nhân vật | Tốt, 720p/1080p | **Có ở mức clip**: `shots --ref <ảnh nhân vật>` và `--image` khung đầu | Cùng giao diện Flow: cùng rủi ro hỏng |
| **Grok Bot** (`scripts/ai_img_request.py`, webhook) | ~2 phút/ảnh; hạn mức Grok theo tuần | Khá | Không | Hôm nay trả **0/12** (theo yêu cầu) |
| **Muse** (`scripts/muse_img_request.py`, `muse-cli`, `webauto/muse.py`) | Không ghi hạn mức; ~30 s/ảnh (đo 27/11) | Chưa so | Không (hay gửi lại nguyên ảnh cũ trong cùng luồng; có xoay luồng mỗi 8 ảnh) | **[chưa kiểm]** (phụ thuộc phiên đăng nhập, mã thoát 4 khi hết phiên) |
| **Leonardo.ai** (`python -m webauto leonardo`, PR #720, `docs/ops/leonardo.md`) | 150 credit/ngày: `seedream-flash` Medium 1936x1088 = 20 (7 ảnh), `auto` 1344x768 = 8 (18 ảnh), `flux-schnell` 1,5/ảnh nhưng chặn trên gói free, `nb-pro` 140 (1 ảnh) | Chỉ `auto` được thử thật (đạt); còn lại **chưa thử** | Không có tham số tham chiếu trong tool | **[chưa kiểm]** (Chrome ở Mint, tải từ `~/Downloads`) |
| **Bing Image Creator** (`webauto bing`, `docs/ops/bing.md`, MAI-Image Flash) | 15 nhanh, tối đa 200 prompt/24 giờ, mỗi lần 4 ảnh gần trùng | 1248x832, cắt 16:9 = 1248x702, cần phóng 1,5 lần (`webauto upscale`, Real-ESRGAN x2) | **Mẹo thử**: một prompt "2x2 storyboard grid" cho một ảnh gồm 4 cảnh khác nhau cùng một lần vẽ (cùng nhân vật, cùng phòng) nhưng mỗi ô chỉ 624x416; tài liệu kết luận không đủ độ phân giải để cắt (không có cờ `--grid`) | **[chưa kiểm]**; dùng "cuối cùng khi hết nguồn khác" theo chủ kênh 11/12 |
| **Cloudflare Workers AI** (`flux-1-schnell`, thông tin ở Mint `~/.config/cloudflare/`; **chưa có tool trong repo**, chỉ gọi `curl`) | Hạn mức "neuron" miễn phí theo ngày, số chưa biết | Schnell 4 bước: khá cho nền, kém cho mặt người, độ phân giải thấp **[chưa kiểm]** | Không | Xác minh 16/12 hoạt động (memory); không đọc credentials theo lệnh |
| **ChatGPT qua Chrome thật** (`webauto/chatgpt.py`) | Theo gói của chủ kênh; có kiểm Cloudflare "verify human" **không được lách** | **[chưa kiểm]** | Có thể nhờ hội thoại nhiều lượt giữ nhân vật (cùng luồng chat) **[chưa kiểm]** | **[chưa kiểm]** |
| **Gemini web** (`webauto/gemini_video.py`, ảnh sang clip; viết lời) | ~3 clip/ngày gói Pro; hết thì exit 5 | clip 1280x720 có logo ✦ (cắt 12,5% bên phải) | Có theo khung đầu | **[chưa kiểm]** |
| **Kho SDXL chung** ("Kênh tạo ảnh", ComfyUI, RealVisXL V5 + Lightning; `library/assets/shared/*.jsonl`) | Đã có sẵn: 7.848 dòng catalog trong 15 lô (đếm `wc -l`); máy chỉ bật theo giờ | Ảnh minh hoạ chung, khá, không tên riêng, không chữ | **Không có nhân vật có tên.** Chỉ có chủ đề chung (phòng, đường, vật, tay) | Có sẵn trên đĩa, dùng như `minh_hoa_chung`; nhập bằng `library/tools/assets.py find/shared-pull` |
| **Nguồn công cộng** thay AI: Commons, Pexels, Pixabay, Coverr, Europeana, NASA (`ai_fallback.py`, `pexels.py`, `pixabay.py`, `coverr.py`, `commons_find.py`, `media_search.py`) | Không giới hạn theo ngày (Commons 429 thì lùi), cần khoá trong biến môi trường | Thật, không phỏng dựng | Ảnh thật nhất quán theo bộ sưu tập (cùng người, cùng thời) | Dùng được; ảnh thay thế tự điền (`ai_images.py`: Commons > Pexels > Pixabay > tái dùng, nhãn MINH HỌA CHUNG) |
| **Phim PD** (`pdvideo.py` + `hf_pdvideo.py`: Internet Archive (Prelinger, gov.archives, gov.dod), Commons, NASA, Open Beelden) | Không giới hạn | Phim thật đen trắng; Bonnie đã dùng Prelinger 1936-37 | Cùng một phim = cùng bối cảnh; cắt nhiều đoạn ra nhiều "cảnh" | Dùng được (`{"kind": "pdvideo", "ref": "ia:<id>", "start", "dur"}`); mỗi item kiểm giấy phép riêng |

Ghi chú: chủ kênh cấm trộn nguồn để so sánh ("một nguồn cho một việc", flow.md mục 4; memory 09/12). Điều này **ủng hộ** nguyên tắc "một chuỗi, một nguồn".

### 2.2 Câu hỏi nền: nhân vật nhất quán là điều không nguồn nào bảo đảm

- Chỉ có **clip** (Flow `shots --ref`, Gemini khung đầu) giữ được nhân vật qua tham chiếu, và nó tốn credit (15 cho 5 giây ở Omni 1.2).
- Với ảnh, cách duy nhất hôm nay là **khối neo trong prompt** (tuổi, áo, tóc, bối cảnh, ánh sáng, phong cách, "không rõ mặt") dùng nguyên văn ở mọi ảnh của chuỗi và **một nguồn duy nhất**. Hiệu quả **[chưa kiểm]**, nên thử một chuỗi mẫu trước khi dựng thật.
- Cách rẻ nhất giải bài toán là **bỏ nhu cầu giữ mặt** ở phần lớn các ảnh chuỗi: ba trong năm ảnh là vai, tay, bóng lưng, chi tiết đồ vật, bối cảnh rộng (đúng điện ảnh: Bonnie `director.md` cũng nói "không dựng mặt" với người trả giá). Mặt rõ chỉ ở 1 đến 2 ảnh gốc, những ảnh còn lại là cận cắt hoặc ảnh thật.
- Người thật có chân dung PD (Bonnie, Clyde 1934): §15 mục 2 đã cho ghi file Commons làm tham chiếu trong prompt; ảnh thật làm khoá mặt, AI chỉ dựng bối cảnh.

### 2.3 Thứ tự dự phòng cho cảnh chuỗi phân cảnh

Nguyên tắc: **đi từ thật đến tổng hợp, từ rẻ đến đắt, và không nguồn nào chặn Long** (chủ kênh 04/12, 18/12). Mỗi ảnh trong chuỗi có một "vai" (bối cảnh rộng, cỡ vừa, cận mặt, chi tiết vật, bóng/lưng). Mỗi vai chọn bậc thấp nhất đủ dùng.

| Bậc | Cách làm | Khi nào chọn | Tốn AI | Ghi chú rủi ro |
|---|---|---|---|---|
| 1 | **Ảnh PD thật + phim PD cắt nhiều đoạn**: Commons/FSA/LoC cho cùng nhân vật hoặc cùng thời; `pdvideo` cắt 3 đến 5 đoạn 3 đến 4 giây từ một phim | Có tư liệu cùng bối cảnh (CL lịch sử: Bonnie đã có Prelinger 1936) | 0 | Kiểm giấy phép từng item; người xem thấy ngay là tư liệu thật, nhãn không cần "PHỎNG DỰNG" |
| 2 | **Một ảnh AI gốc + nhiều cận cắt + camera chậm** | Cần một nhân vật có mặt, hoặc một phòng cụ thể; có 1 đến 2 ảnh gốc ≥2560 px | **1 đến 2 mỗi khoảnh khắc** | Chuỗi nhìn "một ảnh bị cắt" nếu cắt lười; cần ghi `identity` để cổng tính lặp (mục 3). Cắt nhiều khung khác nhau thật sự (mắt, tay, vật, cả cảnh), không đẩy ba lần vào cùng một mặt |
| 3 | **Nhiều ảnh AI gốc từ MỘT nguồn** (Flow Pro/NB3, hoặc Leonardo seedream, hoặc Muse) cho vai rộng/vừa/cận; còn lại là bậc 1, 4 | Khoảnh khắc đỉnh mà bậc 1, 2 chưa đủ | 3 đến 5 mỗi khoảnh khắc | Mặt có thể lệch giữa các ảnh: dùng khối neo, ưu tiên khung không mặt |
| 4 | **Clip stock tâm trạng và ảnh stock/SDXL kho chung** (đường vắng, xe cũ, bàn làm việc, tay, đèn, mưa), `broll`/`photo` với `illus: MINH HỌA CHUNG` | Vai bối cảnh và vật, không cần nhân vật | 0 | Đúng "tâm trạng", sai cụ thể; `ai_fallback.py` đã tự làm cho khe `aiNN` (Commons > Pexels > Pixabay > tái dùng). CK: loại hàng hiệu/logo |
| 5 | **Minh hoạ phong cách #258** (`woodcut`, `film16`, `blueprint`, `pencil`, `oneline`, `papercut`) phủ lên ảnh thật hoặc SDXL | Cần "một tay vẽ thống nhất" cho các ảnh khác nguồn; CL hợp `woodcut`/`film16`, MIM `blueprint`/`pencil`, CK `oneline` | 0 | Gộp danh tính bằng phong cách; **style được cổng tính là danh tính tách riêng** (cùng file đổi style không tính lặp). Gợi ý hiện hành ~3 style mỗi Long, không liền nhau (`html` chỉ cảnh báo) |
| 6 | **Image-to-video** từ một ảnh gốc đã duyệt (`flow --image`, `gemini-video`) | Cần chuyển động thật ở khoảnh khắc đỉnh nhất, còn credit | 1 ảnh gốc + 15 credit/5 s | Chỉ 1 đến 2 lần mỗi Long (ngân sách credit) |

Thứ tự chủ kênh hỏi, so với bảng: (1) "1 ảnh AI gốc + nhiều cận + camera chậm" là bậc 2; (2) "ảnh PD + phim PD cắt nhiều đoạn" là bậc 1 và nên **thử trước**, vì miễn phí và không gặp vấn đề khai AI; (3) "sketch/style #258" là bậc 5, dùng để **đồng bộ hoá** chứ không thay thế nội dung; (4) "clip stock tâm trạng" là bậc 4 cho phần không cần nhân vật. Thứ tự đề xuất theo từng vai thay vì một thứ tự cứng.

**Quy tắc áp dụng cho một chuỗi 5 ảnh** (gợi ý, không phải luật):
- Ảnh 1: bối cảnh rộng, thường bậc 1 hoặc 4 (không cần nhân vật).
- Ảnh 2: ảnh AI gốc A (nhân vật trong bối cảnh), bậc 2 hoặc 3.
- Ảnh 3: cận cắt từ A hoặc ảnh thật (tay, vật, bóng), bậc 2/1.
- Ảnh 4: ảnh AI gốc B hoặc stock cận cảnh (khoảnh khắc cao điểm), bậc 3/4.
- Ảnh 5: cận cắt từ A hoặc B kèm `hush` hoặc `escape`, rồi trở về cảnh thường.
- Cả chuỗi dùng cùng `illus`, cùng `fx` (hạt/bụi), cùng `tone`, cùng nguồn AI, và lắng nghe cùng một mood nhạc (hoặc nhạc rút hẳn bằng `hush`).

### 2.4 Ước số ảnh AI một Long thực sự cần nếu chỉ dùng chuỗi ở 2 đến 3 khoảnh khắc

| Kịch bản | Tính | Số ảnh AI gốc |
|---|---|---|
| Tối thiểu (bậc 1+2+4) | 2 chuỗi × 1 ảnh gốc, phần còn lại ảnh thật/stock/cận cắt | **2** |
| Hợp lý (bậc 2+3) | 3 chuỗi × 2 ảnh gốc (nhân vật + cao điểm) | **6** |
| Xa nhất (đa số AI) | 3 chuỗi × 3 ảnh gốc | **9** |
| Đắt nhất theo ý ban đầu | 3 chuỗi × 5 ảnh khác nhau | 15 |

So với hiện nay: Bonnie dự kiến 12 ảnh AI lẻ (`ai01` đến `ai12`); nếu chuyển sang chuỗi, các ảnh lẻ có thể gộp thành 2 đến 3 chuỗi, nên **6 đến 9 ảnh AI gốc mỗi Long** đủ, ít hơn 12. Khả năng cung cấp mỗi ngày: Flow NB3 ~20, Leonardo 7 đến 18 (tuỳ mô hình), Bing tới 200 prompt (độ phân giải thấp), nên **ngày nào có ít nhất một nguồn chạy được là đủ cho một Long**; điều đang hỏng là cả Grok và Flow cùng lúc. Sửa Flow là việc hiệu quả nhất (bước 0 của kế hoạch).

---

## 3. Rủi ro

1. **Cổng `visual_mix` (ảnh lặp):** `REPEAT_WARN = 4`, `REPEAT_ERROR = 6`, đếm theo `(file ảnh, style)`; `MIN_IMAGES_PER_MINUTE = 4` chỉ cảnh báo. Rủi ro hai chiều: (i) dùng chung một khoá cho năm cận cắt thì dính >4 (cảnh báo) hoặc >6 (lỗi) nếu ảnh gốc còn xuất hiện ở chỗ khác; (ii) lưu cận thành file riêng thì cổng không thấy, **đúng chữ luật nhưng trái tinh thần** ("crop/camera/layout không đổi danh tính", storytelling-guide). Đề xuất `identity` (mục 1.A) để cổng nhìn đúng; **không** lách bằng cách lưu file khác để qua cổng. Giữ mỗi ảnh gốc ≤3 lượt (1 trong chuỗi, 1 cận, 1 nhắc lại).
2. **Letterbox:** cảnh `PHỎNG DỰNG` bị cắt 2.39:1 (138 px mỗi thanh): khung ảnh gốc phải còn đầu/mặt trong vùng giữa; ảnh có mặt sát mép trên/dưới bị mất. Prompt nên ghi "centered composition, headroom".
3. **Khai nội dung tổng hợp** (CLAUDE.md, §15 mục 4 và 5): mọi ảnh AI cần chip "PHỎNG DỰNG" trên khung; mô tả có dòng "Một số hình là phỏng dựng bằng AI dựa trên tư liệu"; bật `status.containsSyntheticMedia` khi đăng (`youtube_upload.py` có trường này; **[chưa kiểm]** `publish_long.py` tự bật cho Long chứa ảnh AI hay không: grep không thấy trong `publish_long.py`, chỉ thấy ở `factory/channel.py` và `youtube_upload.py`). Chuỗi nhiều ảnh AI liên tục làm phần "phỏng dựng" chiếm tỉ lệ lớn hơn: nên đánh dấu chip ở mọi cảnh (letterbox cũng chạy theo chip). Ảnh thay thế stock dán nhãn "MINH HỌA CHUNG" (không phải khai AI).
4. **Người còn sống:** §15 mục 6: người còn sống (và người mất gần đây có thân nhân còn sống) không có ảnh AI rõ mặt. Không thi thể, không bạo lực, không đặt nhân vật vào hành vi nguồn không ghi (Bonnie `director.md`: "không máu, không thi thể, không giả lại tấm ảnh xì gà"). Chuỗi phục kích (ambush) nên chia ở ngoài khung (xe, đường, bụi, tay cầm súng không mặt), không cảnh bắn. CK: tít báo và ảnh người cắt nền **không** tên người sống/doanh nghiệp theo quy ước của kênh và rủi ro bản quyền; dùng chữ đặt lại, nhân vật minh hoạ chung.
5. **Mặt không nhất quán giữa ảnh:** rủi ro chất lượng lớn nhất; chủ kênh đã phàn nàn khi nghe "như máy làm" (memory `feedback-artist-stance`) và về mặt bị cắt (25/11). Giảm bằng: bớt mặt rõ, một nguồn, một khối neo, soát tờ chuỗi bằng mắt.
6. **Quá tay:** chuỗi dùng ở 2 đến 3 khoảnh khắc đỉnh; dùng ở mọi chương thì thành công thức (ý của dao-dien-hinh-anh 9.2). Im lặng cũng thế: dùng 2 đến 3 lần mỗi Long, mỗi lần một lý do.
7. **Spam hàng loạt:** CLAUDE.md cấm dựng hàng loạt theo khuôn. Chuỗi phải khác nhau về hình thức giữa các video (đổi cam, fx, số ảnh, có/không `escape`). `scene_kit.sequence` không được tạo ra một khuôn cố định.
8. **Hạn mức:** Pro hết thì không hạ model (chủ kênh 30/11) mà chuyển nguồn (04/12): `ai_images.py` đã làm khâu này; chuỗi cần thêm một bước "đổi nhân vật sang vai không mặt" khi mất nguồn giữa chừng. Đã bỏ "chờ hạn mức" (flow `--wait-limit 0`).
9. **Nhịp CK nhanh:** dễ vỡ cổng chữ (>10% giây chữ toàn màn hình) và cổng 120 giây đầu; thêm cảnh dữ liệu, không thêm thẻ chữ. Nguy cơ đọc khó: số trên biểu đồ phải đủ lâu để đọc (dao-dien-hinh-anh 2.6); 3 giây một biểu đồ nhiều số là quá nhanh, nên cảnh biểu đồ giữ dài hơn, nhịp nhanh dành cho ảnh/b-roll/tít.
10. **Quota token:** các chức năng trên đều là code nhỏ; không có rủi ro chi phí mới, trừ `flow --image` (credit).

---

## 4. Kế hoạch triển khai để giao một agent code (một PR, theo bước)

Ước công theo "ngày agent" (một agent Sonnet/Codex làm, một phiên). Codex tạm dừng theo memory 05/12 nên mặc định Sonnet trong worktree `_merge`; không đổi checkout prod khi agent đang chạy. Tiếng Việt ghi bằng Python UTF-8. Mỗi bước có test, không chạm cảnh hiện có.

| Bước | Việc | File | Công | Kiểm |
|---|---|---|---|---|
| 0 | Sửa script Flow theo giao diện mới (ảnh): chạy `--probe`, sửa selector; thử 1 ảnh | `webauto/flow.py`, `tools/flow/flowloop.py` | 0,5 đến 1,5 (phụ thuộc UI; cần trình duyệt, ở Mint) | `python -m webauto flow generate --mode image --prompt ... --headless` ra 1 ảnh |
| 1 | `scene_kit.sequence()` + khoá `seq`/`identity` trong `scene_params` + test | `motion/long/scene_kit.py`, `scene_params.py`, `tests/test_scene_kit.py` | 0,5 | `check()` sạch; cam không lặp liền nhau; `illus` đều |
| 2 | `identity` trong `visual_mix.measure` (chỉ cảnh có khoá này) + test | `tools/visual_mix.py`, `tests/test_visual_mix.py` | 0,3 | năm cảnh cùng `identity` tính 5 lượt; Long cũ giữ nguyên byte |
| 3 | Mẫu prompt chuỗi (khối neo + danh sách góc máy, góc không mặt) và `img_sheet` hàng theo `seq` | `motion/long/ai_prompt.py` hoặc `ai_seq.py`, `img_sheet.py`, mẫu trong `docs/pm/ai-image/` | 0,5 | sinh file mẫu từ Bonnie (không gọi bot) |
| 4 | `crop_variants.py` (cắt N khung 16:9 từ một ảnh gốc, ghi `identity`, từ chối ảnh <2560 px) | `motion/long/crop_variants.py` | 0,5 | test với ảnh giả |
| 5 | `hush` trong `scene_params`, `build_long` (cạnh `quiet`), `mix_chapter`, `calibrated_bgm_gain`, `sfx_long.build` + test đo RMS | `motion/long/build_long.py`, `sfx_long.py`, `scene_params.py`, `tests/` | 1,0 | sample mix: RMS trong cửa sổ ≤ -40 dB so với ngoài; `check_mix_level` vẫn đạt; không `quiet` hiện có đổi |
| 6 | `B.headlines` + `scene_kit.headlines()` + `scene_params` + `casewide_showreel` | `motion/hf/assets/engine/casewide.js`, `scene_kit.py`, `tools/casewide_showreel.py` | 1,0 đến 1,5 (theo bẫy `motion-scene-dev`: font chưa nạp, class trùng phụ đề, `fromTo` hiện sớm) | `python tools/casewide_showreel.py --only headlines` ra ảnh xem trước; `hf_qa` |
| 7 | `scene_kit.pace()` (chia 3 đến 4 giây theo vai) | `motion/long/scene_kit.py` + test | 0,5 | tổng các cảnh = khoảng lời; không cảnh <2,5 s |
| 8 | Showreel + skill: thêm một đoạn vào `creator-long/SKILL.md` mục 2b (sequence, hush, headlines, pace là **gợi ý**, không thêm luật) | `.claude/skills/creator-long/SKILL.md`, `docs/pm/dao-dien-hinh-anh.md` mục 9.7 (đánh dấu "đã có `hush`") | 0,3 | đọc lại |
| 9 | Thử một chuỗi thật trên `cl-bonnie-clyde` (không render hàng loạt): 2 khoảnh khắc (ví dụ ch00 phục kích; ch09 bài thơ), dùng bậc 1/2/4 trước; xem tờ chuỗi; dựng một chương, `render ch00 --draft`, so với chương cũ | `data/long/cl-bonnie-clyde/gen_scenes.py` (chủ kênh duyệt) | 0,5 đến 1,0 (không tính chờ nguồn ảnh) | Lead soát bằng mắt |
| 10 | Thử nhịp CK 3,5 giây trên một chương CK mới (khi có Long CK kế tiếp) và đặt cạnh chương theo nhịp cũ; đo AVP khi đăng | một topic CK | 0,5 | so sánh bằng mắt, chưa có số liệu |

**Tổng ước tính**: mã chính (bước 1 đến 8) khoảng **5 đến 6 ngày agent**; bước 0 thêm 0,5 đến 1,5; bước 9, 10 là thử nghiệm sản xuất. Có thể chia PR: (A) bước 1 đến 4 (chuỗi), (B) bước 5 (hush), (C) bước 6 đến 7 (CK), nhỏ và độc lập. Ba PR không phụ thuộc nhau; (A) có giá trị cả khi chưa sửa Flow (dùng bậc 1, 4).

**Thứ tự ưu tiên đề xuất**: bước 0 (mở nguồn ảnh) song song với (B) hush (ít rủi ro, một chỗ trong `mix_chapter`) và (A) chuỗi; (C) cuối vì cần thử trên Long CK thật.

**Điều cần chủ kênh/Lead quyết** (không tự làm):
1. Cho chuỗi dùng nguồn nào khi Flow chưa sửa (Leonardo `seedream-flash` hay Muse) và có chấp nhận mặt không nhất quán ở các ảnh cận không.
2. Có chấp nhận thêm khoá `identity` vào cổng `visual_mix` (hướng thêm, không đổi luật hiện có) hay giữ cổng nguyên và dựa vào soát tay.
3. Có cho phép tít báo mô phỏng (tên báo hư cấu) trong CK.
4. Thử nhịp 3,5 giây trên một chương trước khi chuyển cả kênh.

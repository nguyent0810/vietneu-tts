# Thiết kế: đạo diễn tự cân lại nguồn hình khi AI cạn (02/12/2026)

PO 02/12: AI không đủ 55 % thì giảm AI, tăng nguồn cộng đồng và HyperFrames, vẫn đúng mỹ thuật, không dừng. Cân lại ở tầng đạo diễn (`tools/long/shotlist.py`) với trần theo loại nguồn. Chỉ là thiết kế; số đo lấy từ plan thật 02/12, ước tính có ghi rõ.

## 1. Pipeline đang dừng ở đâu

| Chỗ | File:dòng | Hành vi |
|---|---|---|
| Nguồn gán cứng theo vai | `shotlist.py:35-37`, `assign_sources` `:315` | 6 vai luôn là `ai`, không biết hạn mức. `build` chỉ cảnh báo lệch 10 điểm. |
| Thiếu ảnh beat | `media_plan.py:292-295` (`give`), `cmd_fill` `:399` | Không có `ai_bNNN.png` thì ghi `missing`, trả 1. |
| Câu trần bị kéo về AI | `media_plan.py:311-315`, `:329-333` | Beat pexels/hf/text còn trần thì đổi `source -> ai`: thiếu AI lại sinh thêm cầu AI. |
| Cổng trước render | `problems` `:172-174`, `:198-200`; `render_long.sh:20` | "câu trống", "thiếu file media" làm `check` trả 1, render dừng id đó. |
| Clip | `flow_clips.sh:85-95` | Hết Gemini, Flow, Grok thì in "LỖI: không nguồn nào tạo được", không có nguồn ngoài AI. Flow bất thường exit 4, Grok ZDR exit 3 dừng cả lô. |
| Gắn clip | `cmd_clips` `:900-902`, `:919` | Chưa có file thì "chờ", trả 1. |
| Ảnh Gemini | `gemini_video.py:335-338` | Hết lượt thì dừng, exit 5; không ai ghi lại để bước sau biết. |
| Pexels bị khoá vai | `long_media_mix.py:386`, `:468`, `:471` | Chỉ PLACE/SYMBOL/BREATH, bỏ 50 s đầu; `STOCK_MAX_SHARE = .15` (`media_plan.py:438`). |

Không chỗ nào ghi "nguồn X đã cạn" và không bước nào giảm cầu AI.

## 2. Mô hình dữ liệu: sổ hạn mức nguồn

File `output/cl_staging/long/source_capacity.json` (gitignored, cạnh `visual_ledger.json`). Module mới `tools/long/source_capacity.py`, chỉ stdlib.

```json
{"gemini_clip:fs": {"state": "limited", "since": "2026-12-02T09:14", "until": "2026-12-03T07:00",
                    "reason": "exit 5", "day": "2026-12-02", "used": 5, "cap": 5, "fails": 0}}
```

Khoá là `<nguồn>:<tài khoản>`. Tài khoản là `fs`, `bud` (Gemini mỗi kênh một hồ sơ) hoặc `shared`.

| Trạng thái | Nghĩa | TTL |
|---|---|---|
| `ok` | Dùng được, còn `cap - used` | `used` về 0 khi sang ngày |
| `limited` | Hết lượt ngày | Tới 07:00 hôm sau |
| `exhausted` | Hết tiền hoặc credit (Grok 402, Flow) | Flow: tới ngày 1 tháng sau. Grok: 7 ngày rồi thử lại 1 lần. Xoá tay bằng `clear`. |
| `error` | Lỗi tạm (Gemini "Something went wrong", Muse 502) | 3 lỗi liên tiếp thì 30 phút, gấp đôi mỗi lần, tối đa 6 giờ |
| `blocked` | Flow "unusual activity", Grok ZDR | Không tự hết, chỉ `clear` tay |

Hết TTL thì đọc ra là `ok`.

Ai ghi:

| Công cụ | Tín hiệu | Ghi |
|---|---|---|
| `flow_clips.sh` Gemini | exit 5 / 0 / khác | `limited` / `used+1` / `fails+1` |
| `flow_clips.sh` Flow | return 7 / 4 / 0 | `exhausted` / `blocked` / `used+1` |
| `flow_clips.sh` Grok | exit 3 / log có `402` hoặc `balance` / 0 | `blocked` / `exhausted` / `used+1` |
| `webauto gemini-video images`, `muse_images.py`, Cloudflare, ChatGPT | mã thoát + dòng `OK` trong log | qua lệnh bọc `source_capacity.py run <khoá> -- <lệnh>` |

Lệnh bọc `run` đếm dòng ` OK` để cộng `used`; exit 5 thành `limited`, `402|balance` thành `exhausted`, `502` thành `error`. Không phải sửa `creator_v2/webauto`.

Ước lượng: `capacity(channel) -> {"images": n, "clips": n}` = tổng `cap - used` của nguồn `ok` thuộc kênh. `cap` mặc định trong module:

| Khoá | cap/ngày | Ghi chú |
|---|---|---|
| `gemini_clip:<kênh>` | 5 | docstring `gemini_video.py:10` ghi ~3; lấy theo số quan sát |
| `gemini_image:<kênh>` | 20 | chưa đo, xem câu hỏi 2 |
| `cloudflare_flux:shared` | 50 | |
| `chatgpt_image:shared` | 10 | chưa đo |
| `grok_image`, `grok_clip`, `flow`, `muse` | 0 khi không `ok` | |

Chạm `limited` thì `cap` chỉnh về `used` quan sát. `--ai-images N --clips N` ép tay.

## 3. Thuật toán cân lại

### 3.1 Đầu vào, đầu ra

`shotlist.rebalance(sl, *, have, capacity, profile) -> dict`: hàm thuần, không mạng, không đọc đĩa.

- `have`: tập tên `ai_bNNN` đã có file (do `media_plan` quét).
- `capacity`: `{"images": n, "clips": n}`, ảnh chụp sổ hạn mức.
- `profile`: trần theo kênh và thế giới (`fs`, `bud`, `bud_ancient`; cổ đại nhận biết bằng `ANCIENT_WORLD`, `long_media_mix.py:390`).

Beat thêm trường: `source_plan` (nguồn gốc, ghi một lần), `via` (loại con), `demoted` (lý do). `source` thêm hai giá trị: `public` (Commons, bảo tàng, phim công cộng) và `reuse` (ảnh AI của chính bài, crop và máy quay mới). Shotlist lên `version: 2`, thêm `quota.effective` và khối `rebalance` (capacity đã dùng, bảng trước/sau, `degraded`).

### 3.2 Thứ tự giữ AI

Cầu AI = beat `source_plan` thuộc `ai/flow` chưa có file. Cầu ≤ `capacity.images` thì không đổi gì. Vượt thì xếp hạng, cấp ảnh từ trên xuống, phần còn lại bị hạ:

1. Beat trong 0–40 s và khung đầu của beat clip (O1, O3, mở bài là P0).
2. ESTAB đầu chương.
3. REACT (mặt người, không nguồn nào thay được).
4. CHAR lần đầu một nhân vật xuất hiện trong chương.
5. CHAR còn lại, `hold_s` dài trước.
6. INSERT.
7. SYMBOL, CALLBACK (hạ đầu tiên; CALLBACK vốn là gọi lại hình cũ).

Hoà thì theo `b` tăng dần. Beat đã có file không bao giờ bị hạ.

### 3.3 Bảng thay thế theo vai

Mỗi beat bị hạ đi lần lượt qua danh sách, nhận loại đầu tiên còn trần và hợp điều kiện.

| Vai | Thứ tự thay |
|---|---|
| ESTAB | pano ghép 2 ảnh AI cùng cảnh → Pexels video → pdvideo → ảnh public + parallax |
| CHAR | reuse (ảnh cùng `cast`, crop mới) → public (tranh, phù điêu) → cảnh HF nếu câu có dữ liệu |
| REACT | reuse crop cận mặt từ ảnh CHAR cùng cảnh → giữ ảnh beat trước nếu tổng ≤ 9 s |
| INSERT | reuse crop chi tiết → Pexels ảnh cận vật → hiện vật bảo tàng |
| SYMBOL | Pexels ảnh/video → public → cảnh HF (`illus`, `oneline`) → reuse |
| CALLBACK | reuse ảnh beat gốc của mô-típ → AI |
| PLACE, BREATH | giữ Pexels → public → reuse ESTAB |
| DATA, KEY, QUOTE, CHAPTER | không đổi |

Chốt cuối cho mọi vai: reuse ảnh ESTAB gần nhất của chương, nên thuật toán không có nhánh dừng.

Điều kiện mỹ thuật (lọc trước khi tính trần):

- `bud_ancient`: Pexels chỉ query thiên nhiên (`_ancient_ok`, PR #607); CHAR, INSERT không đi Pexels.
- FS: Pexels qua `NOT_VIETNAM`, `OTHER_RELIGION` có sẵn; CHAR chỉ nhận Pexels khi câu không nhắc tên nhân vật.
- Cảnh HF chỉ cho beat có `fact_terms` hoặc khớp `_DATA`; không ép sơ đồ vào câu kể.
- Không bao giờ hạ sang `text`.

### 3.4 Trần theo loại (tỉ lệ giây)

| Loại | Mục tiêu cũ | Trần khi cân lại |
|---|---|---|
| pexels (ảnh + video) | .12 | FS .28 · BUD .25 · `bud_ancient` .22; video ≤ .15 |
| public | 0 | FS .15 · BUD .20; pdvideo ≤ .05 |
| hf | .15 | .25 và chỉ câu có dữ liệu |
| text | .08 | .09 (`TEXT_ERROR = .10`, `visual_mix.py:18`) |
| reuse | 0 | .20; mỗi ảnh ≤ 3 lần dùng trong bài |
| ai + flow | .60 | sàn mềm .25 |

Dưới sàn .25: vẫn chạy, ghi `rebalance.degraded = true`, in `!! AI dưới sàn`. Xem câu hỏi 1.

### 3.5 Ở trong các cổng

- Vai không đổi, nên `vai_run`, `fact_char`, trần CHAR (`visual_gates.py`) không bị ảnh hưởng.
- `nguon_run` (> 3 beat liên tiếp cùng nguồn): khi chọn loại, bỏ qua loại sẽ tạo chuỗi thứ 4; thêm `public`, `reuse` vào danh sách cổng này.
- `nguon_lech` (`visual_gates.py:84-89`): so với `quota.effective` khi có, không thì `target`.
- Nhịp 120 s: beat bị hạ trong 0–120 s có `hold_s > 8` phải là clip, pano, hoặc ảnh `layout: full` (auto-cine v2). Không được thì chia `cuts`.
- O1/O3: 0–40 s cấm `reuse` và cấm cảnh HF thay ảnh; mỗi beat một file khác nhau; cần ≥ 6 chữ ký.
- `mo_40s_an_tuong`: xem mục 4.
- dHash ±3 câu và "ảnh trùng hệt cùng chương" (`media_plan.py:192-195`): reuse phải cách lần dùng trước ≥ 8 câu, crop khác, cam khác.
- `visual_mix`: crop không tạo danh tính mới (`visual_mix.py:6`), lặp > 4 cảnh báo, > 6 lỗi. Vì vậy trần 3 lần/ảnh.
- Bài ≥ 600 s: `video_share` ≥ 10 % và 1 cảnh động mỗi 3 phút; cân lại phải báo số cảnh động còn thiếu.

### 3.6 Tất định

Chỉ sắp xếp, không ngẫu nhiên. Luôn tính từ `source_plan`, nên cùng `have` và `capacity` cho kết quả y hệt. Capacity đã dùng lưu trong shotlist. Beat bị hạ đã có media thì không tự nâng lại; muốn nâng dùng `--promote`.

### 3.7 Báo cáo trước/sau

`report()` in thêm: nguồn theo giây (kế hoạch / hiệu lực / trần), số beat hạ theo vai và loại, số ảnh AI còn phải tạo, số cảnh động thiếu, cờ `degraded`.

### 3.8 Ví dụ thật: `L_bw_c1_axathe` (BUD, 645 beat, 5.132 s)

Đo 02/12: 519 beat AI/flow, có 213 ảnh, thiếu 306 beat = 2.428 s (47 % bài). Thiếu theo vai: CHAR 135 (1.070 s), INSERT 86 (799 s), SYMBOL 65 (384 s), ESTAB 10 (95 s), REACT 8 (60 s), CALLBACK 2 (19 s). 0–40 s không thiếu beat nào. Hiện `fill` trả 1 và bài đứng.

Giả định capacity 60 ảnh/ngày (số giả định, chưa đo). Phần dưới là ước tính theo `hold_s` trung bình mỗi vai, chưa chạy mô phỏng:

- Giữ AI 60: ESTAB 10, REACT 8, CHAR 42 (đầu chương và giữ dài).
- Hạ 246: SYMBOL 65 → Pexels thiên nhiên; CALLBACK 2 → reuse; INSERT 86 → reuse 60, bảo tàng 26; CHAR 93 → reuse 48, public 25, cảnh HF 20.

| Nguồn | Trước (kế hoạch) | Sau |
|---|---|---|
| AI + flow | 4.202 s · 81,9 % | ≈ 2.280 s · 44 % |
| reuse | 0 | ≈ 960 s · 19 % |
| pexels | 789 s · 15,4 % | ≈ 1.173 s · 23 % (trần .25 theo phán đoán) |
| public | 0 | ≈ 440 s · 9 % |
| hf | 75 s · 1,5 % | ≈ 234 s · 5 % |
| text + chapter | 68 s · 1,3 % | không đổi |

Bài render được sau 1 ngày tạo ảnh thay vì khoảng 6 ngày (306 ảnh / 60). Điều kiện chưa kiểm: bài có thật là "cổ đại" theo `ANCIENT_WORLD` không; nếu có, trần Pexels là .22 và khoảng 50 s SYMBOL phải sang public.

Ví dụ clip, `L_fs_2027_kichhinh` (FS, 726 s): đủ 69/69 ảnh nhưng 0/3 clip (chỉ có `clip_01.gemini_fail.png`); `media_mix_report` ghi AI tĩnh 73,8 %, clip 0 %. Bài ≥ 600 s cần `ceil(726/180) = 5` cảnh động. Theo mục 4: câu 1 lấy pano ghép `ai_b001` + `ai_b002`, câu 84 và 86 lấy Pexels video, thêm 2 parallax ở ESTAB giữa bài.

## 4. Clip dự phòng cho 4–6 beat động

Thứ tự cho mỗi beat clip:

1. Gemini → Flow → Grok (giữ như hiện tại, bỏ nguồn không `ok` trong sổ).
2. Pexels video (FS đời sống; BUD chỉ thiên nhiên).
3. pdvideo: `{"kind":"pdvideo","ref":"commons:File:X.webm","start":..,"dur":..}`, giấy phép qua `hf_pdvideo.ok_license`.
4. Pano: ghép 2–3 ảnh cùng cảnh bằng `pano_stitch.py`, gắn bằng `apply_lib.pano()`.
5. Parallax độ sâu: `layout: depth` + `cine.dolly_parallax`.

Câu 1: video ngoài không khớp cảnh mở thì dùng pano của chính ảnh AI mở bài.

Tiêu chí nhận:

- Chuyển động có thật trong nguồn: video quay hoặc dựng, hoặc pano đã ghép với tỉ lệ ≥ 2:1.
- Thời lượng nguồn ≥ `hold_s` của beat; không lặp vòng, không đứng hình.
- Nguồn ≥ 1280×720, không logo, không chữ, không watermark.
- Đúng thời đại và thương hiệu (mục 3.3); id không nằm trong `avoid_pexels_ids`.
- Parallax chỉ tính khi tách lớp thành công (Apple Vision lùi im lặng): bước gắn kiểm file lớp tồn tại.

Cấm lách cổng:

- Không tạo mp4 từ ảnh tĩnh (ffmpeg `zoompan`, Ken Burns xuất mp4, lặp khung, nội suy khung) để được tính `kind video`.
- Không gắn `pan` lên ảnh thường chưa ghép.
- Không khai `cine push_in` là mở bài động.
- Thực thi: mỗi `clip_NN.mp4` phải có `clip_NN.src.json` (`engine`, `ref`) do công cụ tạo clip ghi; `check` chặn mp4 trong `ai_media/` thiếu tệp này. Thêm phép thử đứng hình: 3 khung ở 20/50/80 % có dHash lệch ≤ 2 bit thì chặn.

## 5. Kế hoạch tích hợp

Thêm:

- `tools/long/source_capacity.py`: `load`, `mark`, `capacity`, `clear`; CLI `status | mark | clear | run`.
- `shotlist.py`: `REBALANCE_CAPS`, `KEEP_ORDER`, `FALLBACK`; `rebalance()`; `quota()` trả thêm `effective`; `report()` thêm bảng trước/sau; `SOURCES` thêm `public`, `reuse`. `QUOTA_TARGET` giữ nguyên.
- `library/schema/shotlist.json`: enum `source` thêm 2 giá trị; trường tuỳ chọn `source_plan`, `via`, `demoted`, `rebalance`.
- `media_plan.py rebalance <id> [--write] [--ai-images N] [--clips N] [--promote]`: quét `have`, đọc sổ, gọi `rebalance`, in báo cáo.

Sửa:

- `fill_from_shotlist`: câu trần của beat không phải AI đi theo `FALLBACK`, bỏ đoạn đổi `source -> ai` (`:311-315`, `:329-333`); gắn `reuse` (crop, cam, `reuse_of`) và giữ ảnh beat trước. `cmd_fill` chỉ trả 1 khi còn câu trần sau khi đã cân lại.
- `cmd_mix` và `enrich_stock`: thêm tham số `stock_beats` (câu đầu beat có `source == "pexels"`) thay cho lọc cứng `STOCK_ROLES` khi shotlist v2; trần lấy từ `quota.effective`; `OPENING_GUARD_S` giữ.
- `cmd_clips`: clip chưa có file và sổ báo hết lượt thì gắn theo mục 4 thay vì "chờ".
- `flow_clips.sh`: gọi `source_capacity.py mark` ở các nhánh 0/5/7/4/3; ghi `.src.json`; hết ba nguồn thì exit 0 kèm `CLIP_FALLBACK <id> <clip>`.
- `visual_gates.py`: `nguon_lech` dùng `effective`; `nguon_run` thêm `public`, `reuse`.
- Thứ tự mới: relink → clean → **rebalance** → mix → fill → todo → clips → check.

Tương thích: plan không shotlist không đổi. Shotlist v1 thì coi `source_plan = source`. Không chạy `rebalance` thì hành vi như cũ. `rebalance` đổi băm shotlist nên phải chạy trước render và QA (`qa_gate.py:191-192`).

Không đổi: luật vai và beat (`assign_roles`, `enforce_rules`), ngưỡng các cổng nhịp/O1/O3/mo_40s/dHash, `prompt_builder` (tự bỏ beat hết là `ai/flow` qua `IMAGE_SOURCES`), `creator_v2/webauto`, `hf_batch_render.py`, bridge.

## 6. Kế hoạch thử và danh sách nghiệm thu

Unit (`tests/test_shotlist_rebalance.py`, `tests/test_source_capacity.py`):

1. Capacity ≥ cầu: shotlist không đổi. Capacity 0: không ném lỗi, không beat AI nào thiếu file, `degraded` đúng.
2. Capacity nhỏ: beat 0–40 s và ESTAB đầu chương giữ AI, SYMBOL bị hạ trước.
3. Không loại nào vượt trần; `text` ≤ .09; không chuỗi > 3 beat cùng nguồn bị hạ.
4. 0–40 s không có `reuse`, ≥ 6 file khác nhau. Reuse: ≤ 3 lần/ảnh, cách ≥ 8 câu, crop khác.
5. `bud_ancient`: không CHAR/INSERT nào sang Pexels.
6. Chạy hai lần cùng đầu vào cho JSON giống hệt.
7. Sổ: TTL hết thì `ok`; `blocked` không tự hết; 3 lỗi thành `error` 30 phút; `run` với lệnh giả exit 5 thành `limited`, log `402` thành `exhausted`.
8. `flow_clips.sh` với ba engine giả đều lỗi: exit 0, có `CLIP_FALLBACK`, sổ được ghi (mở rộng `tests/test_flow_clips_engine.py`).
9. `check` chặn mp4 thiếu `.src.json` và mp4 đứng hình.

Tích hợp không mạng: sao `plan_L_bw_c1_axathe.json`, shotlist và 213 tên ảnh (file giả 1×1 khác màu) vào `tmp_path`; chạy `rebalance --ai-images 60 --write` → `mix` → `fill` → `check`. Kỳ vọng: `todo` còn đúng 60 dòng; sau khi tạo 60 file giả, `check` không còn "câu trống" hay "thiếu file media"; `visual_gates.block_issues` rỗng.

Nghiệm thu:

- [ ] Sổ báo AI cạn thì `rebalance → … → check` kết thúc 0, không sửa tay.
- [ ] Báo cáo trước/sau in đủ, lưu trong shotlist.
- [ ] Plan không shotlist và plan không chạy `rebalance`: bộ test cũ xanh, kết quả không đổi.
- [ ] Không ngưỡng cổng nào bị nới.
- [ ] Chạy cả test gốc repo và `creator_v2` trước PR.
- [ ] Skill `long-video` ghi bước `rebalance`.

## 7. Rủi ro và câu hỏi cho PO

Rủi ro:

- Reuse nhiều làm bài "lặp hình" dù qua cổng; trần .20 và 3 lần/ảnh là phán đoán, cần xem một bài mẫu.
- Ảnh bảo tàng và Commons lệch phong cách với ảnh AI của bài; cần grade chung, chưa thiết kế ở đây.
- Ví dụ axathe là ước tính; capacity 60 ảnh/ngày và `cap` của Gemini ảnh, ChatGPT chưa đo.

Câu hỏi:

1. AI dưới sàn 25 % giây: vẫn tự render và đăng, hay render xong chờ PO xem?
2. Giờ đặt lại lượt Gemini và số ảnh/ngày thật của mỗi tài khoản là bao nhiêu? Thiết kế tạm lấy 07:00 và 20 ảnh.
3. BUD truyện Ấn Độ cổ: có cho CHAR dùng tranh và phù điêu bảo tàng (Ajanta, Gandhara) không? Nếu không, CHAR chỉ còn reuse và trần reuse phải lên khoảng .30.

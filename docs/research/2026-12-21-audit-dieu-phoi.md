# Audit điều phối lâu dài FS/BUD/VSD (21/12/2026)

Chủ kênh hỏi: "mình có run bug với orchestration điều phối lâu dài chưa, audit lại toàn bộ workflow". Lần audit trước: `2026-11-28-ra-soat-workflow.md` (cổng QA render/đăng). Lần này ba mảng, mỗi mảng một agent chỉ đọc, tái hiện trên bản sao, chạy test:

1. Bộ điều phối hình `tools/long/media_plan.py`.
2. Chuỗi render → QA → đăng Long/Short.
3. Điều phối thợ, sổ cái, hạn mức, việc định kỳ.

## Kết luận của Lead

- Vòng thợ tự động đã chết từ 01/12; việc vẫn chạy bằng tay, không mất dữ liệu; các bảng giám sát báo sai vì đọc nguồn chết.
- Bộ điều phối hình chưa tin được để chạy tự động: trần stock thủng, truy vấn stock không theo lời, không biết hình tay đã có, không kiểm giấy phép. Gốc của Nan Đà 25 lượt render.
- Nhiều kiểm chỉ chạy lúc render/đăng thay vì trước: giấy phép, trùng file, mô tả, stock.
- Thứ tự sửa (mỗi mảng một PR, test trước): (1) cổng trước render: `checks_only` mọi chương + giấy phép + trùng nguồn trong `media_plan check`; (2) freeze stock vào plan + tờ soát từng câu vào repo; (3) `media_plan`: trần stock áp cho mọi nguồn, truy vấn theo lời, bảo vệ media tay, 429 tôn trọng Retry-After; (4) `publish_issues()` chạy ở `qa_gate --approve`; (5) giám sát thợ: quota/worker stale, tắt/sửa loophealth, `review_due` có lệnh đóng; sửa skill `lead-dispatch`; (6) đưa builder/agy_turns/perline vào repo, sửa 3 test đỏ.

Runbook: `docs/ops/lead-runbook-fs-bud-vsd.md` mục 7.

---


# Phụ lục: media_plan

## Audit bộ điều phối hình Long (`tools/long/media_plan.py`) — 21/12/2026

Phạm vi: `tools/long/media_plan.py`, `tools/long/shotlist.py` (rebalance), `tools/long/rebalance_config.py`,
`tools/long/asset_library.py`, `tools/long_media_mix.py`, `hf_commons.py`, `tools/long/source_capacity.py`.
Không sửa code repo. Không đụng YouTube, `.env`, token.

## Kết luận ngắn

Bộ điều phối **chưa chạy ổn lâu dài được**. Lỗi không nằm ở một chỗ. Có bốn lỗi gốc nối vào nhau:

1. **Trần chỉ chặn phần thêm mới, không chặn phần có sẵn.** Shotlist tự gán Pexels cho mọi beat BREATH và một nửa SYMBOL (18 % giây). `--cap pexels=.05` không hạ phần đó. Trần thấp chỉ đẩy các beat bị hạ sang cảnh HF hoặc giữ ảnh, còn Pexels vẫn lên.
2. **Truy vấn stock theo vai, không theo lời.** Câu không có từ gợi cảnh nhận truy vấn mặc định của vai (`rain drops leaves`), và không có giới hạn lặp.
3. **Shotlist không biết plan đã có gì.** Shotlist không thấy visual tay và tư liệu đã gắn, nên đếm "thiếu ảnh" gấp đôi thực tế. Từ đó trần, `todo` và `check` đều đo sai.
4. **Không kiểm sớm.** Giấy phép, trùng file giữa chương và 429 đều chỉ lộ lúc render hoặc lúc chạy mạng.

Ngoài ra có **bốn thước đo khác nhau cho cùng một tỉ lệ**: rebalance quota, `_mix_shares`, `fill_mix` và `visual_gates`. Vì vậy các con số luôn vênh nhau: stock là 18 %, 13,5 % hay 5 %? Tái dùng là 0 % hay 13 %?

## 1. Tái hiện

Cách làm: chép plan đầu vào (`plan_L_fs_2027_tamtai.json.bak20261221170102`, bản trước mix) sang id tạm `L_fs_audit_tmp`. Chạy đúng chuỗi relink → clean → shotlist → rebalance `--cap pexels=.05 --cap public=.45` → mix → fill → todo → check, toàn bộ offline. Log và các bản chụp trung gian nằm ở `/private/tmp/claude-501/-Users-nguyenthanhtung-Documents-Local-AI-Vietneu-TTS/a39fe0e6-8b52-49ea-bde1-8b1bbb19b0b5/scratchpad/run/`.

Kết quả **trùng khớp `plan_tools_variant.json`**: `visuals` giống hệt; `media` chỉ khác đường dẫn `lib_…` do id khác. Mọi file tạm đã chuyển vào `~/.Trash/audit_1221_media_plan_tmp_171555/`. Không còn file `*audit_tmp*` trong `output/`.

| Triệu chứng | Tái hiện | Số đo |
|---|---|---|
| Stock lên 13,5 % dù cap .05 | Có | `_mix_shares`: Pexels 0,74 % sau mix → 13,55 % sau fill. Trong rebalance: pexels kế hoạch/hiệu lực/trần = 18 %/18 %/5 % |
| "rain drops leaves" lạc nghĩa | Có | 32 spec Pexels: 18 là `rain drops leaves`, đều là beat BREATH nguồn gốc pexels. Ví dụ câu 51 "Chỗ này phải nói thật.", 56 "Hợi, Mão, Mùi.", 75 "Bây giờ đến cái bẫy." |
| +9 cảnh `illus` | Có | 9 illus đều nằm ở beat **DATA nguồn hf (không bị hạ)**, cảnh chung `road`/`house`/`moon` |
| Chỉ ~30 ảnh khác nhau | Có (35) | Ảnh/clip thật khác nhau, không tính stock: 9 local có file, 16 Commons, 10 pdvideo. Thêm 5 local trỏ file không tồn tại |
| `todo` 193, kể cả câu đã có Commons | Một phần | Con số 193 là `demand` của rebalance: chỉ 91 beat thực sự trống, 85 beat đã bị visual tay phủ kín, 13 beat đã có media (3 Commons). `todo` lần này ra 131 dòng: 18 dòng xin ảnh cho beat đã có visual phủ, 1 dòng cho câu 444 đang có Commons, 6 dòng cho câu đã có local/video |
| degraded, kho 114 ảnh | Có (115) | Kho loại `file không còn trên máy` 1288, `cỡ` 1174, `giấy phép` 300 |
| `fill --online` gặp 429 | Mô phỏng | Xem mục 2.5 |
| `check` báo tái dùng 11 % > 10 % | Có (13 %) | 7,9 điểm trong 13 % là câu đang giữ ảnh của beat trước vì beat AI của nó **chưa có ảnh**. Không phải tái dùng thật |

## 2. Nguyên nhân gốc (có file:dòng)

### 2.1 Trần Pexels không có hiệu lực (P0)

- `tools/long/shotlist.py:38-40, 328-329`: `ROLE_SOURCE` gán Pexels cho mọi BREATH và SYMBOL có số beat chẵn, không xét kênh, nội dung hay trần. Tập Tam Tai: 18 % giây.
- `tools/long/shotlist.py:1011-1012`: `demand` chỉ gồm beat nguồn ai/flow chưa có ảnh. Beat Pexels không bao giờ vào diện cân lại.
- `tools/long/shotlist.py:1050-1051`: beat ngoài `demand` được cộng giây bằng `ctx.add(...)` mà **không qua `share_ok`**. Rebalance chỉ in 18 %/5 % rồi coi như xong.
- `tools/long/media_plan.py:1447-1450` (`Realiser.fits`): `return src == cur or ...`. Gắn đúng nguồn hiện tại thì luôn vượt qua trần.
- `tools/long/media_plan.py:563-572` (lượt 2 của fill): câu trần thuộc beat nguồn khác ai/flow đi `R.realise(b, line=i)`. Cùng nguồn Pexels thì được gắn hết, ra 32 spec.
- `tools/long/media_plan.py:628-641`: sau fill chỉ **báo** `pexels 18% > trần 5%` và đặt `degraded`, không hoàn lại phần dư. `_cap_stock_share` (2585) chỉ chạy trong `mix`, tức là **trước** fill.
- Hệ quả ngược: trần thấp làm beat bị hạ (CHAR, SYMBOL) hết đường stock, phải đi `hf/scene` hoặc `reuse/hold`. Còn beat Pexels có sẵn vẫn lên đủ.
- Nhánh phụ: `media_plan.py:2902-2904` (mix khi không có beat bị hạ) dùng hằng `STOCK_MAX_SHARE = .15` và bỏ qua `caps_override` của tập.

### 2.2 Truy vấn stock không theo nghĩa, lặp vô hạn (P0; cùng gốc với bối cảnh lạc của BUD Nan Đà)

- `tools/long_media_mix.py:387` có `_ROLE_DEFAULT_QUERY = {"BREATH": "rain drops leaves", "PLACE": "vietnam alley night lights"}`. `beat_query` (425-453) lùi về chuỗi này khi câu không có đạo cụ hay khái niệm nào.
- `tools/long/media_plan.py:1632-1645` (`Realiser._pexels`) gọi `broll_query` rồi `beat_query`, **không qua `diversify_queries`** (chỉ có ở `enrich_stock`, `long_media_mix.py:610`). Vì vậy một truy vấn bị lặp 18 lần.
- Không có cổng nội dung trước render. Ảnh hay clip stock chỉ được chấm (vibe) khi tập bật `look`. Thư viện chặn (`library/media_blocklist.json`) chỉ phản ứng sau lỗi: tuyết, Alps, mái tôn, cần câu ở Nan Đà đều phải đợi render mới thấy.

### 2.3 Shotlist mù trước plan: `demand`, trần HF, `todo` đều sai (P0)

- `tools/long/shotlist.py:425 build` / `317 assign_sources` dựng beat chỉ từ lời. Không đọc `row.visuals` hay `row.media`.
- `shotlist.py:1011`: `demand` gồm cả 85 beat bị visual tay phủ kín và 13 beat đã có media → 193 thay vì 91. Lượt AI và số beat bị hạ tính trên con số sai.
- `tools/long/prompt_builder.py:117-134` + `media_plan.py:3159-3172` (`todo_lines_from_shotlist`): xin ảnh cho mọi beat ai/flow chưa có file, không xét câu đã có visual hay Commons.
- `media_plan.py:448-451` (`protected`): không coi media `commons`/`museum`/`pdvideo`/`ext` là được bảo vệ. Khi `ai_bNNN.png` có file, `give()` (453-466) sẽ **ghi đè Commons tuyển tay** ở câu đầu beat. Lần này chưa xảy ra chỉ vì file chưa tồn tại.
- Trần `hf` .25 đo trên nhãn shotlist (23 %), trong khi visual thật của plan chiếm 38,4 % (`_mix_shares` trước fill) và 41,3 % sau fill.

### 2.4 Chọn tư liệu từ catalog không xét lời (P0)

- `media_plan.py:871-905` (`_catalog_pass`) trả **mục chưa dùng đầu tiên** theo vai/kind, không so với lời. Kết quả lần chạy: câu 153 "Kim Lâu là cái tên…" nhận "Lumière – Saigon. La sortie de l'arsenal"; câu 386 "tháng âm năm 2027…" nhận "HM Japan Hong Kong". Đây là cách chọn cố định theo thứ tự catalog, chưa xét nội dung.
- `_public_still` (1155-1228) nhận ứng viên đầu tiên qua cổng kỹ thuật (cỡ, dHash, blocklist chú thích). Không chấm độ khớp với lời.

### 2.5 429 / offline (P1)

Mô phỏng bằng urlopen giả trả 429 với `Retry-After: 120`. Sổ capacity trỏ sang file scratch nên sổ thật không đổi.

- `hf_commons.py:40-49` (`_get`): thử 6 lần, ngủ 13/16/19/22/25 s, tổng 95 s mỗi request. **Bỏ qua `Retry-After`**, dù `hf_pdvideo.py:133-137` đã tôn trọng nó.
- Sau 6 lần, `source_capacity.guard` (278-299) xếp 429 là `limited` (252-260), rồi `_apply` (162-165) **khoá `commons:shared` tới 07:00 hôm sau**. Một đợt 429 ngắn biến thành cả ngày không dùng Commons cho **mọi** lượt fill. Đã kiểm `SC.ready('commons')` = False.
- `media_plan.py:1045-1069` (`_prefetch`): tải ảnh không qua guard, không ngắt mạch. Ba ứng viên ra 18 request và **286 s chờ**; mỗi beat lặp lại từ đầu.
- `_pdvideo_commons` (1250-1264) cũng không qua guard. Lỗi chỉ in "nguồn kế" rồi beat sau gọi lại.
- Offline: `archival_first` hạ 77 beat sang `public` (tư liệu) mà không biết tư liệu có thật không. Không có catalog phù hợp hay mạng thì 55 beat trượt, trở lại AI hoặc giữ ảnh. Đây là lý do số ảnh khác nhau thấp và `todo` phình.

### 2.6 Kiểm giấy phép và trùng file quá muộn (P1)

- `media_plan.check` (3366) và `problems` (195-241) **không kiểm giấy phép**. `hf_commons.fetch` chỉ ném "cần allow_by" lúc bridge tải, tức sau khoảng 15 phút render chương. Plan tuyển tay Tam Tai hiện có 148 Commons, **121 chưa có sidecar cache** nên chưa biết giấy phép. Nan Đà hiện sạch (108/108 có cache, không thiếu `by`).
- `problems` (215-227) chỉ so trùng **ảnh local, cùng chương, cùng crop**. Commons, bảo tàng, pdvideo và Pexels đã đóng băng không được so. Trong khi đó bridge chặn trùng byte theo lần render (`hyperframes_bridge.py:3019, 3149`), còn `pexels_long.prepare` chặn trùng toàn bài (`tools/pexels_long.py:399, 442`). Ba luật khác nhau, ở ba thời điểm khác nhau.
- Plan tay Tam Tai đang có **49 tư liệu dùng y hệt (cùng file, cùng crop) ở chương khác**; Nan Đà có 7. `check` không báo gì.

### 2.7 Chỉ số tái dùng của `check` gộp sai (P1)

- `media_plan.py:3318-3348` (`fill_mix`): câu đang giữ ảnh của beat khác bị tính là `tai_dung`. Tập này 13 % gồm: 7,9 % giữ sang beat AI **chưa có ảnh**, 1,5 % giữ sang beat Pexels, 1,0 % giữ sang beat HF, 0,5 % giữ sang beat text, 1,2 % `reuse/hold` theo kế hoạch, 1,1 % media tái dùng thật. Cảnh báo `TAI_DUNG_VUOT_TRAN` vì vậy che mất lỗi thật là thiếu ảnh.
- `media_category` (3295-3315) chỉ coi ảnh **local** lặp lại là tái dùng. Commons lặp 49 lần vẫn được tính là "tư liệu".

### 2.8 `fill` chèn `illus` chung cho beat DATA (P1)

- `media_plan.py:563-572` → `realise` → `_hf` (1707-1725): beat DATA nguồn hf mà plan không có visual dữ liệu thì nhận `{"type":"illus","scene":"road|house|moon"}`. Đó là hình minh hoạ chung, không mang dữ liệu, chỉ làm tăng phần hình chữ/đồ hoạ. Trong lần chạy có 9 cảnh như vậy (câu 58, 148, 181, 299, 318, 342, 350, 369, 384).

### 2.9 Kho tài sản tự thoái hoá (P1)

- `library/assets/manifest.jsonl`: 6780 dòng. Ảnh `img`: 3195 bản ghi **trỏ file đã xoá và không có `remote_path`**, 737 chỉ còn trên kho xa. Vì vậy `asset_library.py:342-344` loại 1288 ảnh ("file không còn trên máy").
- Nguyên nhân: nạp kho (`ingest`) chỉ ghi đường dẫn local. Đẩy lên kho xa (`library/tools/assets.py:2503 push_assets`) không chạy tự động. Các bước dọn file sau đăng không biết file nào đang nằm trong kho.
- Đường dẫn kho là tương đối với gốc repo (`record_file` → `safe_path`, 219-224). Các bản ghi `research/ai_media/p4_thanglong/...` thiếu tiền tố `output/cl_staging/long/` nên không bao giờ tìm thấy file.

### 2.10 Các con số "cần tạo" không khớp nhau (P2)

Trong cùng một lần chạy: rebalance "còn phải tạo 107", fill "218 beat thiếu ảnh", `todo` 131, `demand` 193. Lead không biết tin số nào.

## 3. Rà các bước còn lại

- **Tính đúng của trần**: chỉ đúng với phần *thêm mới* (`_option` → `share_ok`). Sai với phần có sẵn (2.1). Thước đo là `hold_s` của shotlist, không phải thời lượng thật của plan (2.3). Chỉ cảnh báo sau fill, không cưỡng chế.
- **Tie-break**: `pick_reuse` theo (khác chương, khoảng cách câu, b), tất định, ổn. `_catalog` lấy mục đầu tiên (2.4). `broll_query` và `_rebal_default` xoay theo `b % n`, tất định nhưng không theo nghĩa. Thứ tự nguồn `_still_order` theo số lần đã dùng, ổn.
- **Chống lặp**: Pexels lặp truy vấn không giới hạn trong Realiser (2.2). Tư liệu thì `public_used` chỉ chống trong một lượt fill, cộng sổ 40 tập. Tư liệu đã có trong plan bị lặp thì không ai kiểm (2.6). dHash ±3 câu chỉ áp cho reuse, kho và pano.
- **`todo`**: đếm theo shotlist, không theo plan (2.3). Thứ tự theo `kept` thì đúng.
- **429/offline**: xem 2.5.
- **Giấy phép**: chỉ kiểm lúc tải (fill online hoặc render). Không có bước kiểm offline từ sidecar trong `check`.
- **Trùng file trong/giữa chương**: xem 2.6.
- **Đường dẫn kho**: xem 2.9. `AL.place` chép vào `ai_media/<key>/lib_*`, ổn. `have_names` đọc `ai_media/<key>`; plan tay dùng tên `aNN` nên rebalance không thấy ảnh đó là đã có.

## 4. Test

Đã chạy 491 test liên quan (media_plan*, rebalance*, shotlist*, asset_library, long_media_mix*, media_fill_order, source_capacity, pexels_long*, visual_gates*, asset_gate, media_map): **490 đạt, 1 hỏng**.

- Hỏng: `tests/test_long_rebalance_integration.py::test_axathe_ai_can_60_anh_render_duoc[khong_cong_cong]`. Test này cũng hỏng trên bản HEAD sạch (đã xuất `git archive HEAD` ra scratch để chạy). Sau khi "tạo" đủ ảnh trong `todo`, `fill` vẫn trả 1, vì 63 beat `reuse/hold` không gắn được. Test chạy trên dữ liệu thật `plan_L_bw_c1_axathe`, nên có thể do dữ liệu đã đổi hoặc do hồi quy ở nhánh `reuse/hold` (`media_plan.py:1762-1767`). Cần điều tra riêng.

Những nhánh chưa có test:

- Trần ghi đè **thấp hơn** phần Pexels có sẵn của shotlist. `test_caps_override_ha_tran_thi_cong_dong_nhan_it_hon` chỉ kiểm phần cộng đồng nhận ít hơn.
- `Realiser.fits` khi `src == cur`. `fill` không vượt trần stock sau khi gắn: hiện chỉ test cờ `over_cap_after_fill` trong integration, mà test đó lại đang hỏng.
- `Realiser._pexels` lặp truy vấn, và truy vấn mặc định của vai cho câu không có nghĩa cảnh.
- `todo` và `demand` bỏ qua beat có visual hoặc media sẵn (không có test nào dùng `visual_covered`). `give()` không ghi đè Commons.
- `_catalog` chọn theo lời.
- 429 với `Retry-After` của `hf_commons._get`. Ngắt mạch `_prefetch`. 429 ngắn **không** khoá cả ngày: `test_source_capacity.py:188` hiện **ghi chặt** hành vi 429 → `limited`.
- `check` kiểm giấy phép và trùng tư liệu giữa chương.
- `fill_mix` tách "giữ vì thiếu ảnh" khỏi "tái dùng".
- Kho: bản ghi mất file, không có remote.

## 5. Đề xuất sửa (theo mức độ)

### P0: chặn chất lượng

**P0-1. Trần Pexels phải áp lên cả phần có sẵn.**
- Nguyên nhân và vị trí: 2.1; `shotlist.py:1050-1051`, `media_plan.py:1447-1450`, `628-641`.
- Cách sửa:
  - Trong `rebalance`: khi `caps[pexels]` nhỏ hơn phần pexels của kế hoạch, đưa các beat Pexels dư (BREATH trước, rồi SYMBOL, câu muộn trước) vào diện cân lại. Chúng đi theo bảng thay thế của vai: tư liệu, AI, giữ ảnh, text.
  - `fits()` bỏ lối tắt `src == cur` cho loại có trần; Realiser chỉ cộng giây khi đã gắn thật.
  - Cuối `fill`: gọi `_cap_stock_share(row, caps.pexels)`. Còn vượt thì trả mã lỗi, không chỉ báo `degraded`.
  - Mix ở nhánh không có beat bị hạ: dùng `caps_override`.
- Test cần thêm: shotlist có 18 % pexels với `--cap pexels=.05` → sau rebalance + fill, `_mix_shares["Pexels"] ≤ .05 + ε`. `fits` từ chối nguồn hiện tại khi đã vượt trần.

**P0-2. Stock theo nghĩa, không theo vai; giới hạn lặp.**
- Nguyên nhân và vị trí: 2.2; `long_media_mix.py:387`, `media_plan.py:1632-1645`.
- Cách sửa:
  - Bỏ truy vấn mặc định của vai khi lời không khớp `BROLL_MOOD` hay `CONCEPT_BROLL`. Khi đó trả None để beat đi nguồn kế (giữ ảnh trước, text, AI).
  - Realiser giữ bộ đếm truy vấn trong tập, mỗi truy vấn tối đa 2 lần, rồi mới dùng `ALTERNATES`.
  - Trước render chạy `pexels_long.prepare` thử và làm tờ khung (contact sheet) cho mọi stock (giống `snap_scenes.py`). Với BUD, bật vibe gate cho stock kể cả khi tập không bật `look`.
- Test cần thêm: 20 beat BREATH lời trung tính → không truy vấn nào quá 2 lần, không có `rain drops leaves` khi lời không nhắc mưa/khóc/buồn.

**P0-3. Shotlist, `demand` và `todo` phải biết plan đã có gì.**
- Nguyên nhân và vị trí: 2.3; `shotlist.py:1011`, `media_plan.py:3159-3172`, `448-451`.
- Cách sửa:
  - Đánh dấu beat `covered` (visual phủ hết beat, hoặc câu đầu đã có media tuyển tay commons/museum/pdvideo/ext/local) ngay khi `build`/`rebalance` (`media_plan` truyền `row` vào). Beat `covered` không vào `demand`, không vào `todo`.
  - `protected()` thêm các loại tư liệu và mọi media không mang `rebalance`/`role` do máy gắn.
  - Trần và tỉ lệ đo trên `fill_mix`/`visual_mix_scenes` của plan, không đo trên `hold_s` của shotlist.
- Test cần thêm: plan có visual phủ beat AI → `demand` và `todo` không chứa beat đó. Plan có Commons ở câu đầu beat AI có file `ai_bNNN` → `fill` không ghi đè.

**P0-4. Catalog tư liệu chọn theo lời.**
- Nguyên nhân và vị trí: 2.4; `media_plan.py:871-905`.
- Cách sửa: mục catalog phải có `tags`/`themes`. `_catalog_pass` chấm độ khớp với lời (dùng `PUBLIC_THEMES`/`_themes` có sẵn). Dưới ngưỡng thì không chọn, beat đi nguồn kế.
- Test cần thêm: hai mục catalog cùng vai, lời khớp mục thứ hai → chọn mục thứ hai; không khớp mục nào → None.

**P0-5. Kiểm giấy phép trước render.**
- Nguyên nhân và vị trí: 2.6; `media_plan.py:3366`.
- Cách sửa:
  - `check` đọc sidecar `chunks_cache/commons/*.json`. Commons không phải PD/CC0 mà thiếu `by: true` → lỗi chặn. Chưa có sidecar → `check --licenses` gọi API imageinfo theo lô (50 tên mỗi request, có lùi theo Retry-After) rồi ghi sidecar.
  - Gợi ý tự thêm `by: true` khi giấy phép là BY/BY-SA (credit đã nằm ở mô tả).
- Test cần thêm: sidecar CC BY-SA, spec không có `by` → `check` trả 1, có dòng `GIAY_PHEP`.

### P1

**P1-1. 429 lùi đúng cách, không khoá cả ngày.**
- Nguyên nhân và vị trí: 2.5; `hf_commons.py:40-49`, `source_capacity.py:162-165, 252-260`, `media_plan.py:1045-1069`.
- Cách sửa:
  - `_get` tôn trọng `Retry-After` (như `hf_pdvideo`) và có trần tổng thời gian chờ.
  - Tách 429 ngắn (có `Retry-After` ≤ 10 phút) thành trạng thái `error`/`cooldown` theo phút, không dùng `limited` tới 07:00.
  - `_prefetch` đi qua guard cho `commons:shared` và ngắt mạch sau 2 lần 429 liên tiếp trong lượt.
  - `_pdvideo_*` qua guard.
- Test cần thêm: urlopen giả 429 + `Retry-After: 30` → tổng ngủ ≥ 30 s mỗi lần thử, và sổ không khoá tới hôm sau. Prefetch 3 ứng viên 429 → tối đa 2 request rồi nguồn vào `_DOWN`.

**P1-2. Một luật trùng file cho cả bài, kiểm ở `check`.**
- Nguyên nhân và vị trí: 2.6; `media_plan.py:215-227`.
- Cách sửa: khoá trùng = (loại, ref/file/sha của file cache, crop, start). Áp cho mọi media kể cả tư liệu và Pexels đã đóng băng, trên toàn bài, với chính sách rõ ràng: cùng chương thì chặn; khác chương thì cảnh báo hoặc chặn theo cờ `RC`. Bridge, `pexels_long` và `asset_gate` dùng chung hàm này.
- Test cần thêm: cùng một file Commons ở hai chương khác nhau → `check` báo; cùng chương → chặn.

**P1-3. Tách "thiếu ảnh" khỏi "tái dùng" trong `fill_mix`.**
- Nguyên nhân và vị trí: 2.7; `media_plan.py:3318-3348`.
- Cách sửa: câu giữ sang beat ai/flow chưa có file thì tính vào loại mới `thieu_anh` và in rõ. `media_category` coi tư liệu lặp (cùng ref + crop) là tái dùng.
- Test cần thêm: beat AI thiếu file sau một beat có ảnh → `thieu_anh` > 0, `tai_dung` = 0.

**P1-4. Không chèn `illus` chung cho beat DATA.**
- Nguyên nhân và vị trí: 2.8; `media_plan.py:1707-1725`.
- Cách sửa: beat DATA thiếu visual thì dựng thẻ dữ liệu thật qua `_mix_data_visuals` khi có factpack. Không có thì giữ ảnh trước hoặc báo để Lead viết visual, không đặt `illus` road/house.
- Test cần thêm: beat DATA không có factpack → không sinh `illus`.

**P1-5. Kho không mất file.**
- Nguyên nhân và vị trí: 2.9.
- Cách sửa:
  - `ingest --write` gọi `push_assets` cho bản ghi mới (hoặc chặn dọn file nếu chưa có `remote_path`). Bước dọn sau đăng bỏ qua file có trong manifest mà chưa có remote.
  - Có lệnh `assets prune`/`relink` cho 3195 bản ghi mồ côi và sửa tiền tố `research/ai_media/...`.
- Test cần thêm: bản ghi mất file, không remote → không lọt vào pool (đã có). Dọn file không xoá ảnh kho chưa có remote.

**P1-6. Sửa test integration đang đỏ.**
- Nguyên nhân và vị trí: mục 4.
- Cách sửa: xác định do dữ liệu hay do hồi quy `reuse/hold`. Tách test khỏi dữ liệu thật: chép một ảnh chụp plan vào `tests/fixtures`.

### P2

- **P2-1.** Một module đo tỉ lệ duy nhất (`fill_mix` mở rộng) cho rebalance, mix, fill, check và visual_gates. Báo cáo một con số "ảnh cần tạo" (= dòng `todo`) ở mọi bước (2.10).
- **P2-2.** `rebalance --priority archival_first` khi offline mà không có catalog khớp: in cảnh báo "77 beat chờ tư liệu online", hoặc thăm dò cache `public_search` trước khi hạ beat.
- **P2-3.** Shotlist `assign_sources`: không gán Pexels cứng theo `b % 2`. Gán theo trần kênh và theo nghĩa câu.
- **P2-4.** `relink` báo 5 file `aNN.png` của tập Tam Tai không tồn tại: thêm gợi ý tìm theo tên trong `grokbot/`/`ai_media/` khác.

## 6. Ghi chú quy trình

- Không sửa file nào trong repo, không commit. File tạm của id `L_fs_audit_tmp` (plan + 2 bản `.bak`, shotlist, `grokbot/fs_audit_tmp/clips.md`, `todo_fs_audit_tmp.txt`, `ai_media/fs_audit_tmp/lib_*.png`) đã chuyển vào `~/.Trash/audit_1221_media_plan_tmp_171555/`.
- Một lần đã dùng `rm -rf` trên thư mục **scratch của phiên này** (bản `git archive` dở) trước khi xuất lại. Lệnh không đụng repo hay `output/`.
- Mô phỏng 429 dùng `SOURCE_CAPACITY` trỏ vào file scratch. `output/cl_staging/long/source_capacity.json` không đổi (vẫn 5 khoá, không có `commons`).

# Phụ lục: render_publish

## Audit chuỗi Long + Short FS/BUD/VSD: plan → render → cổng → đăng → dọn (21/12/2026)

Phạm vi: chỉ đọc code, chạy test, chạy thử khô (không `--confirm`, không gọi YouTube/Studio, không đọc token/.env).
Repo: main `55ff647b`. Lần audit trước: `docs/research/2026-11-28-ra-soat-workflow.md` (B1–B12).

## 0. Tóm tắt

- Lỗi tốn thời gian nhất (Nan Đà 25 lượt render) có **một gốc chung**: phần lớn bước kiểm hình chỉ chạy **trong lúc
  bridge dựng từng chương**, chương nào lỗi thì dừng, sửa, render lại; chương sau lỗi tiếp thì lại một vòng. Giấy phép
  Commons, trùng file trong chương, stock lạc đề đều không có kiểm trước render. Bridge đã có sẵn chế độ `checks_only`
  (dựng composition, resolve media, không render hình). Dùng chế độ này cho mọi chương trước khi render chương đầu là
  sửa nhanh nhất (P0-1).
- Stock Pexels/Pixabay được **chọn trong lúc render và không ghi lại vào plan** (chỉ có sidecar `out/<id>.stock.json`).
  Vì thế không soát stock từng câu trước render được, nên phải dùng script tay ngoài repo (`freeze_stock.py`,
  `refreeze.py`, `stock_sheet.py`, `perline.py`) (P0-2).
- Lỗi "câu 25" ở chương ch09 thực ra là **câu 320** của plan: thông báo lỗi chương ghi số câu tính trong chương (P0-3).
- Cổng O9 (khung đồng màu 0–40 s) chạy **trước render, trên mp4 của lần render TRƯỚC**. Nó không chặn, và lần render
  mới không được kiểm O9 (P1-1).
- upload_long vẫn còn nhiều kiểm chỉ chạy lúc đăng: mô tả > 5000 byte (2 plan vẫn vỡ sau #956), tiêu đề, nhạc,
  cờ AI, dự đoán, SEO. Hai trong số đó dừng **cả lô** bằng `SystemExit` (P1-2).
- 3 test đỏ: 1 test lỗi thời (frozen_scene #902), **1 hồi quy thật** (fill→todo không hội tụ, từ commit 53889ff8),
  1 lỗi môi trường (test gọi cứng `.venv/bin/python`, worktree không có .venv) (mục 5).
- Có 412 file `.py/.sh` ngoài git trong `output/cl_staging/`. Mỗi tập Long có một bộ `build_plan.py` + `apply_media.py`
  + công cụ riêng, chép qua chép lại giữa các tập: B9 tái phát (mục 6).

## 1. Đối chiếu B1–B12 (28/11)

| # | Trạng thái 21/12 | Bằng chứng |
|---|---|---|
| B1 O1–O5 không chặn | **Đã sửa** | `hf_batch_render.py:1961` `PACING_BLOCK_PREFIXES` có O1/O2/O3/O5; dùng chung `pacing_blockers` cho render_one + render_chapters (`:2730`). **Còn sót O9** (xem P1-1) |
| B2 không cổng khung trống | **Đã sửa** | `tools/long/qa_gate.py:216` quét std<6 cả video, chặn duyệt/đăng |
| B3 auto_publish.sh đếm phẩy | **Đã bỏ** (không port) | không còn trong repo |
| B4 upload_long không đòi QA | **Đã sửa** | `upload_long.py:492-499` gọi `qa_gate.upload_block_reason` |
| B5 vòng render tự vá plan | **Đã sửa trong repo** (`render_long.sh` không tự vá), **tái phát ngoài repo**: `research/bud_nanda/apply_media.py`, `bud_dhaniya/tools/{refreeze,fill_bare}.py` sửa plan giữa các lượt render, ghi thẳng `PLAN.write_text`, bỏ qua `save_plan_rows` | `apply_media.py:110-111` |
| B6 thẻ nửa câu / timeline 1 mốc | Đã sửa (#558); không thấy tái phát trong check Nan Đà | — |
| B7 review_gate.sh argument too long | **Đã sửa** | `scripts/agents/review_gate.sh:16,46` ghi prompt ra file, > 200 KB thì đọc qua file |
| B8 hf_shorts_report KeyError | **Đã sửa** | `hf_shorts_report.py:40-42` bỏ qua plan khuôn |
| B9 script sản xuất ngoài git | **Tái phát, nặng hơn** | mục 6 |
| B10 bảng Cổng một nguồn | **Lệch lại một phần**: bảng `long-video` SKILL:333-350 thiếu O9, các cổng của `media_plan check` (CLIP_TOI, ANH_GAN_GIONG, trùng ảnh cùng chương, TAI_DUNG_VUOT_TRAN), cổng trùng byte của bridge, cổng giấy phép | `.claude/skills/long-video/SKILL.md:333` |
| B11, B12 | Đã sửa (task 166) | — |
| Q12 cổng QA cho Short khi đăng | **Chưa làm** cho FS/BUD (chỉ có độ to + content_sha1 + quảng cáo); VSD có QA qua `studio.py --qa --strict` (`pipelines/vsd/pipeline.py:204,261`) | `tools/publish/upload_fs.py:216-245` |

## 2. Truy nguyên sự cố 21/12

### 2.1 Nan Đà: lỗi giấy phép CC BY-SA chỉ lộ khi render chương (~15 phút)

- Log: `out/L_bud_nanda.render.2.log:38`: `chương ch09 lỗi: LỖI: câu 25: File:North Torana, Sanchi 04.jpg: giấy phép
  'CC BY-SA 3.0' cần allow_by` (sau 870 s).
- Cơ chế: spec `{"kind":"commons","file":...}` chỉ được nhận CC BY/BY-SA khi spec có `"by": true`
  (`hyperframes_bridge.py:1644` → `hf_commons.fetch(..., allow_by=bool(media.get("by")))`, `hf_commons.py:129-130`).
  Cờ này phải ghi tay: bộ tìm tự động `_commons_adapter` thì tự đặt (`tools/long/media_plan.py:938-941`), còn script tay
  thì đặt theo danh sách cứng (`research/bud_nanda/apply_media.py:31` `BY = {"C2","C4","C5","C6"}`,
  `bud_dhaniya/tools/fill_bare.py` đặt `by: True` cho mọi Commons). Đổi ảnh tay mà quên cờ là lỗi.
- `media_plan.py check` (`problems()`, `media_plan.py:195-241`) **không kiểm giấy phép**. Plan hiện tại đã đúng (dry-run:
  mọi Commons không `by` đều là Public domain/CC0 theo cache `chunks_cache/commons/*.json`), nhưng không bước nào trước
  render bắt được lần quên.
- Số câu: câu 25 của chương ch09 = **câu 320** của plan (offset ch09 = 295, khớp `OFF` trong scratch `perline.py`).
  Plan có "North Torana, Sanchi 04" ở câu 23, 60, 320. `render_chapters` trả nguyên thông báo của bridge chạy trên
  script đã cắt (`hf_batch_render.py:2756` remap khoá `int(k) - a`; `:2817` trả lỗi không cộng lại `a`).

### 2.2 Trùng file bị chặn ở render

- Bridge chặn ảnh/clip trùng byte (sha1) trong **một lần chạy bridge = một chương** (`hyperframes_bridge.py:3140-3153`).
  Việc này chỉ xảy ra sau khi tải hết media của chương.
- Cổng trước render `media_plan.problems()` chỉ so file **local, không phải mp4** (`media_plan.py:211-226`), tức bỏ qua
  Commons/bảo tàng/ext/openverse/pdvideo/Pexels/clip local. Script tay phải tự né ("commons trùng chương thì đổi
  stock: bridge chặn", `apply_media.py:6,68-69`).
- Hai nguồn Pexels khác query vẫn có thể về cùng file (đúng lý do bridge chặn), nên chỉ phát hiện được sau khi freeze
  stock (P0-2).

### 2.3 qa_sheet 15 s bỏ sót cảnh lạc

- `qa_gate.contact_sheet` lấy 1 khung/15 s (`qa_gate.py:25,74-96`). Nan Đà 40,6 phút có 377 cảnh, TB 6,5 s/cảnh
  (render.2.log), nên tờ khung chỉ phủ khoảng 40% số cảnh.
- `tools/long/qa_sheet.py` (khung theo câu có visual) không được nối vào đâu (chỉ có trong test danh sách m8).
- Lead dùng `scratchpad/perline.py`: hardcode `OFF=[0,19,46,...]` và đường dẫn tương đối, lấy khung giữa mỗi câu có
  `stock_path` từ `L_bud_nanda_chapters/chNN.media.json` + `L_bud_nanda.json`.
- Stock chọn lúc render: `hf_batch_render.py:1292-1316` gọi `pexels_long.prepare(row, ...)` trên bản trong bộ nhớ, chỉ ghi
  `out/<id>.stock.json`, **không ghi về plan**. Check Nan Đà hiện tại: 112 clip `video`, chỉ 3 có `stock_path`
  → `media_plan check` in "109 clip chưa tải (đo lúc render/QA sau)" và cổng clip tối CLIP_TOI coi như không chạy trước
  render. Lúc render, CLIP_TOI chỉ cảnh báo (`hf_batch_render.py:1315-1316`; log: câu 143, 421 YAVG < 20 vẫn render).
- Rủi ro phụ: `avoid_ids` lấy từ `visual_ledger.avoid` (`:1299`), mà sổ này đổi mỗi lần một Long khác được `--approve`
  (`qa_gate.py:296-301`). Vì vậy stock của câu chưa freeze có thể khác giữa hai lượt render, và tờ soát lượt trước không
  còn chắc khớp bản cuối.

### 2.4 upload_long dừng muộn (sau #956)

Chạy khô offline `upload_long.description()` + `seo_check` trên 148 plan còn `render.json` (không gọi YouTube):
- **Vẫn vỡ > 5000 byte dù đã gộp Commons**: `L_bud_vuoan` 5978 B, `L_bw_c3_capcodoc` 6364 B (đều đã đăng nên không
  ảnh hưởng ngay, nhưng chứng tỏ bậc gộp #956 chưa đủ cho mọi trường hợp).
- `L_bud_nanda` 4793 B, `L_bud_dhaniya` 4303 B: sát trần.
- 3 plan cũ (T10) có seo ERROR `KEYWORD_NOT_EARLY`.

Các kiểm chỉ chạy lúc đăng (`tools/publish/upload_long.py`):

| Kiểm | Dòng | Hậu quả | Nên chuyển về |
|---|---|---|---|
| Tiêu đề > 100 ký tự / có `<>` | :482-483 `raise SystemExit` | **dừng cả lô** (các row sau không đăng) | lint plan + `qa_gate --approve` |
| Mô tả > 5000 byte | :391-392 `raise SystemExit` (trong `description()`, gọi :484) | **dừng cả lô** | `qa_gate --approve` (render.json đã có credits) |
| Nhạc chưa có trong danh mục ghi nguồn | :58 `hf_music.credit` KeyError | crash cả lô | như trên (nằm trong `description`) |
| Thiếu `ai_faces`/`ai_realistic` | :485-490 | dừng row | `media_plan check` (biết ngay khi gắn ảnh AI); **lưu ý** `ai_media_missing_flags` chỉ quét `media`, bỏ sót `chapter_bg` dùng ảnh AI (`:277-286`, plan Nan Đà `chapter_bg` toàn ảnh `research/ai_media`) |
| Thiếu dòng dự đoán | :505-508 | dừng row | `qa_gate --approve` cảnh báo + in mẫu dòng |
| seo_check ERROR | :510-517 | dừng row | `qa_gate --approve` |
| Thiếu `tags` | :528 `r["tags"]` chỉ đọc khi `--confirm` | **dry-run đạt, đăng thật KeyError** | lint plan |
| Thumbnail > 2 MB / sai định dạng | không kiểm; :557-561 lỗi chỉ in sau khi video đã lên | video lên không thumbnail | kiểm trước `upload_video` (hiện tất cả ≤ 0,4 MB) |
| Playlist chưa ánh xạ | :519-522 chỉ in khi `--playlist` | video lẻ ngoài playlist | lint plan |
| Plan đổi SEO sau QA | `qa_gate.plan_digest` băm cả `seo/title/thumbnail/description` (:117-118) | sửa mô tả là phải quét lại cả video 40 phút | tách băm hình (QA) với băm đóng gói (kiểm lúc đăng) |

Short (`upload_fs.py`/`upload_bud.py`):
- Dry-run đếm sai: `would_post += 1` cả khi bị CHẶN độ to/nội dung/quảng cáo, vì chỉ `continue` khi `--confirm`
  (`upload_fs.py:219-241`). Dòng "Sẽ đăng N video" vì thế cao hơn số thật.
- Không kiểm tiêu đề ≤ 100, mô tả ≤ 5000, không cổng QA hình, không dự đoán.
- `upload_fs.credits_for` không xử lý credit dạng dict (BUD có, `upload_bud.py:98-99`). Hiện 0/445 render.json FS có
  dạng dict nên lỗi chưa xảy ra.
- `upload_fs.py` và `upload_bud.py` giống nhau khoảng 95% (diff chỉ khác hằng số kênh). Q12 gộp chưa làm.

### 2.5 Studio collect

- Repo **đã có** đường Playwright: `creator_v2/webauto/studio.py:391-395,466-471` (`--profile`, commit 42d6f6c7 01/12).
  `pw_browser.page_captureDownload` lưu vào cùng `DOWNLOAD_DIR` (`pw_browser.py:134-157`). Hồ sơ `~/.webauto_profiles/
  {studio,studio_bud}` đã có.
- Adapter tay `output/cl_staging/analytics/studio_pw_collect.py` import **checkout khác**
  (``) và vá `studio.newest_download`. Đây là bản trùng của tính năng đã có.
- Chưa kiểm được trên Studio thật (ngoài phạm vi: không đụng YouTube). Cần một lượt Lead chạy
  `python -m webauto studio collect --profile studio --channel <FS>` để xác nhận. Nếu lỗi thì sửa trong
  `creator_v2/webauto/studio.py`, không giữ adapter.

## 3. Điểm phát hiện thêm

- **O9 kiểm nhầm video** (`hf_batch_render.py:2381-2397`): `pacing()` gọi `opening_gate(row, segs)` **trước** vòng
  chương (`:1911`, `:2724`), không có `video_path`, nên tự lấy `output/cl_staging/long/out/<id>.mp4`, tức video của lượt
  TRƯỚC. Log Nan Đà 13:50 in 3 lỗi O9 (9,9–12,5 s) từ bản cũ. O9 không có trong `PACING_BLOCK_PREFIXES` nên không chặn.
  Lần render đầu thì không có mp4 nên không kiểm. Sau render không ai chạy lại O9 trên bản mới (qa_gate chỉ quét std<6,
  ngưỡng O9 là std<20).
- **Cảnh báo ngập**: `media_plan check L_bud_nanda` in 143 dòng, trong đó 79 dòng `giu_ngan`, kiểu "giữ 2.5 s < 2.5 s"
  (làm tròn hiển thị, `visual_gates.py:79-80`). Tín hiệu chặn thật (6 dòng `!!`) bị chìm.
- `TAI_DUNG_VUOT_TRAN` 39% > trần 10% vẫn "sẵn sàng render" (`RC.REUSE_FILL_GATE == "warn"`, `media_plan.py:3357-3362`).
  Nếu PO muốn trần 10% (PO 18/12) là luật thì cổng phải là "block", hoặc ghi rõ trong bảng Cổng rằng đây chỉ là cảnh báo.
- `save_plan_rows` (`hf_batch_render.py:271-286`): plan trên đĩa hỏng JSON thì `except Exception: existing_rows = []`,
  sau đó ghi đè file chỉ còn row mới. Các row khác trong file mất không báo.
- `tools/long_plan_build.py` docstring + `BUD_BASE/FS_BASE` (`:37-40`) trỏ khung pilot 07/11 (`plan_long_tt5.json`,
  `plan_P5_12canhcua.haiku_v1.json`). Thực tế mỗi tập dựng bằng `research/<tập>/build_plan.py` ngoài repo (có gọi
  `save_plan_rows`). Builder trong repo gần như chỉ còn dùng cho pilot.
- `tools/long/pace_precheck.py` (ước nhịp từ txt) chỉ còn được nhắc trong test danh sách. `tools/long/qa_sheet.py` cũng
  vậy. Cả hai là thư viện chưa nối: nối vào bước chuẩn hoặc gỡ.
- `hf_cleanup.py:41-45` `LANES` không có `vsd`; không dọn `plan_*.json.bak*` (Nan Đà 8 bản), không dọn
  `research/ai_media` của tập đã đăng. Đĩa đầy là lỗi `render_long.sh` exit 3/4.
- Spec stock ghi `"provider": "pexels"` cho cả clip Pixabay (nhà thật ở `stock_source.provider`). Đây là thiết kế cố
  ý (`pexels_long.py:348`) nhưng dễ đọc nhầm khi soát. Ghi công lấy từ evidence nên vẫn đúng.

## 4. Đề xuất sửa (P0 → P2)

### P0-1. Tiền kiểm chương bằng `checks_only` trước khi render chương đầu
- Bằng chứng: §2.1, §2.2; `hf_batch_render.py:2786-2828` render tuần tự, gặp lỗi chương thì `return False`.
  Bridge đã có `checks_only` (`hyperframes_bridge.py:2967-2970, 3473`; `hf_batch_render.checks_only_cmd:536`).
- Sửa: trong `render_chapters`, trước vòng render, chạy `checks_only_cmd(chapter_cmd(...))` cho **mọi chương có khoá
  đổi** (song song 2–3 tiến trình). Gom mọi lỗi (giấy phép, trùng byte, media thiếu, figure+clip, tràn chữ) thành một
  danh sách, dừng trước khi render hình. Thông báo lỗi đổi số câu sang số câu cả plan (`câu {a + n}`). Cách làm: thêm
  `--sid-offset` cho bridge, hoặc regex `câu (\d+)` cộng `a` trong `render_chapters`.
- Test: `tests/test_render_chapters_preflight.py`: plan 3 chương giả, chương 3 có commons BY thiếu `by`, mock subprocess
  bridge `checks_only` trả lỗi. Kỳ vọng: không render chương 1, lỗi ghi "câu <số toàn cục>". Thêm test remap số câu cho
  thông báo lỗi.

### P0-2. Freeze stock vào plan + tờ soát từng câu TRƯỚC render (đưa script tay vào repo)
- Bằng chứng: §2.3; `hf_batch_render.py:1292-1316`; `research/bud_dhaniya/tools/{freeze_stock,refreeze,stock_sheet}.py`,
  `scratchpad/perline.py`.
- Sửa:
  1. `media_plan.py freeze <id> --write`: gọi `pexels_long.prepare` với cùng `avoid_ids/stock_kw` như runner (tách hàm
     `stock_args(row, rid)` từ `hf_batch_render.py:1294-1306` để hai nơi dùng chung), ghi `stock_path/sha/source` vào plan.
     Kèm danh sách từ chặn theo tag (port `BAD` từ refreeze, đưa vào `library/media_blocklist.json` theo kênh) và sổ
     `rejects` theo plan.
  2. `media_plan.py sheet <id>`: tờ 1 khung/câu cho mọi media (local, commons, museum, stock đã freeze), nhãn = câu +
     nguồn + query (port `stock_sheet.py`). Sau render, `qa_gate.py --per-scene` lấy khung giữa mỗi cảnh từ
     `out/<id>.json` segments (port `perline.py`, không hardcode offset).
  3. `render_long.sh`: chạy `media_plan.py freeze` → `check` (CLIP_TOI lúc này đo được) → render. Runner Long FS/BUD gặp
     clip chưa freeze thì **dừng** thay vì tự chọn.
- Test: freeze xong `prepare` lần hai không đổi plan (tất định); runner chặn khi còn clip chưa freeze; sheet có đúng N ô
  = số câu có media.

### P0-3. Cổng giấy phép + trùng nguồn trong `media_plan check` (offline)
- Bằng chứng: §2.1, §2.2; `media_plan.py:195-241`.
- Sửa: trong `problems()`:
  (a) Commons/pdvideo: đọc sidecar cache (`chunks_cache/commons/<stem>.json`) rồi `hf_commons.ok_license(lic, allow_by=bool(by))`.
  Sai thì báo `GIAY_PHEP: câu N <file> là CC BY-SA, thêm "by": true`. Chưa có cache thì `--online` tải thử bằng `_prefetch`.
  (b) Gốc rễ nên sửa luôn: Long đã chấp nhận BY/BY-SA (`hf_commons.py:27`) và ghi công tự động, vậy bỏ yêu cầu cờ tay.
  Bridge lane `long` gọi `allow_by=True` (Short giữ như cũ).
  (c) Mở rộng khoá trùng thành `(chương, kind, file|ref|stock_sha256|path)` cho mọi loại media, kể cả mp4 local.
- Test: plan giả có commons BY không `by` → check exit 1 (hoặc với (b): bridge lane long nhận). Hai câu cùng chương cùng
  `File:X` → báo. Khác chương → không báo.

### P1-1. O9 chạy đúng video
- Bằng chứng: §3, `hf_batch_render.py:2381-2397, 1911`.
- Sửa: `pacing()` truyền `video_path=None` và tắt nhánh tự dò `cand_paths` trước render. Chuyển O9 sang sau ghép cuối
  (trong `render_chapters` sau `part.replace(final_mp4)`) hoặc vào `qa_gate.run` (kiểm `check_opening_solid_frames` trên
  mp4 mới, ghi vào `issues`). Thêm "O9:" vào bảng Cổng.
- Test: row có mp4 cũ đặc màu ở 10 s → `pacing()` không còn trả O9. `qa_gate.run` trên mp4 giả có 1 s đặc màu ở 10 s
  → issue O9.

### P1-2. `upload_long --preflight` / kiểm đóng gói lúc `qa_gate --approve`
- Bằng chứng: §2.4.
- Sửa: tách `publish_issues(row) -> list[str]` (tiêu đề, `description()` gồm nhạc + 5000 byte, tags có và tổng ≤ 500 ký
  tự, thumbnail có + ≤ 2 MB + jpg/png, cờ AI kể cả `chapter_bg`, prediction, seo ERROR, playlist ánh xạ được). Gọi
  hàm này ở `qa_gate --approve` (chặn duyệt, trừ dự đoán chỉ cảnh báo) và trong vòng đăng. Đổi `raise SystemExit` ở
  :392, :483 thành dừng row (`continue`) để các row sau vẫn đăng.
  Mô tả > 5000 sau mọi bậc: thêm bậc "chỉ ghi số lượng tư liệu theo giấy phép + link trang danh mục" (hoặc đưa danh
  mục đầy đủ vào bình luận ghim / hồ sơ sáng tạo), áp dụng cho `L_bud_vuoan`, `L_bw_c3_capcodoc`.
- Test: row thiếu tags → `publish_issues` báo. Hai row, row 1 tiêu đề 120 ký tự → row 2 vẫn tới bước dry-run.
  Fixture render.json của vuoan → description ≤ 5000.

### P1-3. Sửa 3 test đỏ (mục 5)
- `test_long_rebalance_integration[khong_cong_cong]`: hồi quy thật từ 53889ff8, sửa code (mục 5.2).
- `test_hf_qa_scenes` fixture 2: lọc `advisory`.
- `test_motion_picker`: `sys.executable` thay `ROOT/.venv/bin/python` (và `tests/test_agent_ledger.py` nếu cùng mẫu).

### P1-4. Studio collect: bỏ adapter ngoài repo
- Bằng chứng: §2.5.
- Sửa: Lead chạy một lượt `cd creator_v2 && python -m webauto studio collect --profile studio --channel <FS>`. Nếu lỗi
  thì sửa trong `creator_v2/webauto/studio.py` + test với `PlaywrightBrowser` giả. Ghi lệnh chuẩn vào
  `docs/ops/` hoặc skill analytics. Bỏ `output/cl_staging/analytics/studio_pw_collect.py` vào Thùng rác.

### P1-5. Short: dry-run đếm đúng + kiểm tiêu đề/mô tả + gộp uploader
- Bằng chứng: §2.4 Short.
- Sửa: dry-run `continue` khi bị chặn (in "CHẶN", không cộng `would_post`). Thêm kiểm tiêu đề ≤ 100 / mô tả ≤ 5000.
  Gộp `upload_fs.py`/`upload_bud.py` thành `tools/publish/upload_short.py --channel fs|bud` (hằng số kênh như
  `CHANNEL` của upload_long). Giữ hai file cũ làm vỏ gọi lại một thời gian.
- Test: dry-run với 1 row bị chặn độ to → "Sẽ đăng 0". Credit dict ở FS → chuỗi.

### P2
- P2-1 Gom cảnh báo `media_plan check`: `giu_ngan`/`giu_dai` in số đếm + 5 ví dụ; in giá trị 2 chữ số
  (`visual_gates.py:79-81`). Test: 79 cảnh báo → 1 dòng tổng.
- P2-2 `TAI_DUNG_VUOT_TRAN`: PO chốt warn hay block, ghi vào bảng Cổng (`media_plan.py:3357`).
- P2-3 `qa_gate.plan_digest` tách băm hình (script/media/visuals/chapters/qa_blank_ok/overflow_allow) khỏi đóng gói.
  `upload_block_reason` kiểm thêm `shotlist_sha1` như `approve` (`qa_gate.py:306-320` vs `:281-283`).
- P2-4 `save_plan_rows`: plan hỏng JSON thì dừng, không ghi đè (`hf_batch_render.py:282-284`). Test: file rác → raise.
- P2-5 `hf_cleanup.py`: thêm `vsd`, dọn `plan_*.json.bak*` > 14 ngày của plan đã đăng, `research/ai_media/<tập>` sau
  khi đã nạp kho (`mark_library_used`).
- P2-6 Bảng Cổng `long-video` §6: thêm O9, cổng `media_plan check`, cổng bridge (trùng byte, giấy phép), cổng đóng gói.
- P2-7 Nối hoặc gỡ `tools/long/qa_sheet.py`, `tools/long/pace_precheck.py` (thư viện chưa dùng, theo luật 13/11).
  `long_plan_build.py`: cập nhật docstring, bỏ hằng pilot hoặc nhận `--base` bắt buộc.
- P2-8 Plan-time: soát trùng khung giờ giữa các plan chưa đăng (offline, cùng kênh + `day` + `slot`) trong lint plan. Hiện
  chỉ phát hiện lúc đăng (`upload_long.py:478-479`, bỏ qua row).

## 5. Ba test đỏ trên main

Chạy: `.venv/bin/python -m pytest <test>` trên main 55ff647b, máy sản xuất.

### 5.1 `tests/test_hf_qa_scenes.py::test_real_fixture_phan_tu_bi_cat_boi_cha_overflow_khong_bao`: **test lỗi thời**
- Lỗi: `assert rep["findings"] == []`, có 1 finding `{'advisory': True, 'code': 'frozen_scene', 'phase': 'end'}`.
- Nguyên nhân: #902 (624b3fb3, 17/12) thêm `frozen_scene` advisory vào `hf_qa.audit_scenes` (`hf_qa.py:914`). Fixture tĩnh
  nên luôn "đứng hình". Test chưa cập nhật. Test có `@requires_chrome` nên CI (không Chrome) bỏ qua, chỉ đỏ trên máy Lead.
- Sửa: `assert [f for f in rep["findings"] if not f.get("advisory")] == []`. Không phải bug sản phẩm.

### 5.2 `tests/test_long_rebalance_integration.py::test_axathe_ai_can_60_anh_render_duoc[khong_cong_cong]`: **hồi quy thật**
- Lỗi: lần `fill --write` thứ hai trả 1: "còn 126 beat thiếu ảnh" (ai_b021…) dù đã "tạo" đủ ảnh trong `todo`.
  "63 beat hạ chưa gắn được nguồn thay: reuse/hold".
- Dò từng commit (git archive vào scratchpad, cùng dữ liệu thật qua `LONG_DATA_SRC`): `d1dcd01f` **đạt**,
  `53889ff8` (18/12 "Long fill order: sửa theo review #916") trở đi **trượt**.
- Nguyên nhân: 53889ff8 cho beat tư liệu trượt đi `realise(b, skip_current=...)` (`media_plan.py:514-515`) và
  `_degrade` giữ trần tái dùng 10%. Khi không có nguồn công cộng: lượt fill 1 hạ beat sang `reuse/hold` → `todo` không
  liệt kê → lượt fill 2 `reuse/hold` trượt trần → rơi về AI ảnh mới không có trong `todo`. Chu trình
  `fill → todo → tạo ảnh → fill` không còn hội tụ sau một vòng. Thực tế phải chạy todo nhiều vòng hoặc lọt câu trần.
- Sửa: `todo` cần tính cả beat `reuse/*` sẽ trượt trần (chạy mô phỏng `_degrade` như fill), hoặc fill lượt 1 không hạ
  sang `reuse/hold` khi trần tái dùng đã đầy mà gán thẳng AI để `todo` thấy. Giữ test như kỳ vọng hiện tại.
- Test chỉ chạy khi có dữ liệu thật (`output/` gitignored), CI bỏ qua. Nên tách một fixture nhỏ vào `tests/fixtures/`
  để CI bắt được lần sau.

### 5.3 `tests/test_motion_picker.py::MotionPickerTests::test_jsonl_has_preset_reason_focus`: **môi trường**
- Ở checkout chính: **đạt** (cả file 9/9). Ở checkout không có `.venv` (worktree agent `.claude/worktrees/*`, bản
  `git archive`): `FileNotFoundError: .../.venv/bin/python` (đã tái hiện trong scratchpad).
- Nguyên nhân: `tests/test_motion_picker.py:114` gọi cứng `ROOT / ".venv/bin/python"`. `tests/test_agent_ledger.py`
  cũng nhắc `.venv/bin/python`, cần soát.
- Sửa: dùng `sys.executable`. Không phải bug sản phẩm.

### 5.4 Cả bộ `tests/` (trừ 2 test trên)
`pytest tests` (bỏ 2 test 5.1, 5.2): **3 failed, 3917 passed, 9 skipped** (8 phút 32 giây). `test_motion_picker` ĐẠT
trong lượt này, nên 5.3 là lỗi môi trường. Thêm 3 test đỏ, **cả ba đều phụ thuộc dữ liệu thật trong `output/`** (gitignored,
đã bị dọn hoặc sửa tay). CI bỏ qua cả ba:
- `tests/test_cine_still_fx.py::test_asset_gate_accepts_cine_stills_with_depth_and_fx` (:133): 136 file
  `research/ai_media/p1_temiya_v2/*.png` không còn, vì đã dọn sau khi đăng.
- `tests/test_voice_sound_wiring.py::test_plan_72_rerun_in_temp_dir_keeps_cache_and_mix[L_fs_27]` (:292): thiếu
  `output/cl_staging/long/research/long_test/plan_cb_long.json`.
- `tests/test_voice_sound_wiring.py::test_four_builders_rerun_preserves_legacy_tts_and_sound[build_T10_mao...]`: test
  **import builder ngoài repo** `output/cl_staging/long/build_T10_mao.py:75`. Builder này assert
  `NGHIA["Kim Bạch Kim"] == "vàng pha bạc"`, trong khi `output/cl_staging/long/canchi.py:19` (sửa tay 13/12) ghi
  "vàng lá mỏng". Đây là bằng chứng B9: test trong repo phụ thuộc code ngoài git.
- Sửa (P1-3 mở rộng): test dùng dữ liệu thật phải `skip` khi thiếu file (như `test_long_rebalance_integration`), hoặc
  chuyển fixture nhỏ vào `tests/fixtures/`. `canchi.py` đưa vào repo (`fs_calendar/`) có test, hoặc builder T10 đọc
  `fs_calendar`.

## 6. Script ngoài repo đang nằm trong quy trình

`find output/cl_staging -name '*.py' -o -name '*.sh'` → **412 file**. Nhóm đang dùng (tháng 12) nên vào repo:

| Script | Việc | Đưa vào |
|---|---|---|
| `long/research/<tập>/build_plan.py` (nanda, dhaniya, tet2027, 2027_tamtai/kimlau/lenhuong; 6–67 KB/tập) | dựng plan từ txt + bảng | `tools/long_plan_build.py` nhận `--tables/--facts`; phần riêng tập thành dữ liệu (yaml/json), không phải code |
| `long/research/<tập>/apply_media.py` (nanda, dhaniya) | gắn media tay từ `media_map.txt`, tự né trùng commons/chương, đặt `by` | `tools/long/media_map.py apply --map media_map.txt` (đã có media_map.py: mở rộng định dạng mã C*/N*/v:/i:). Ghi qua `save_plan_rows` |
| `bud_dhaniya/tools/{freeze_stock,refreeze,stock_sheet,fill_bare}.py`, scratch `perline.py` | freeze stock + loại theo tag + tờ soát + vá câu trống | P0-2: `media_plan.py freeze/sheet`, `qa_gate --per-scene` |
| `research/<tập>/tools/cf.py` (nanda, dhaniya, tyluuly `cf2.py`), `ai_media/bud_tyluuly/_bing*.sh` | gọi Cloudflare/Bing tạo ảnh | đã có `webauto bing`, Cloudflare: một CLI chung `tools/long/ai_images.py --engine cf\|bing` |
| `research/fs_2027_*/gen_facts.py`, `build_docs.py`, `verify_commons.py`, `commons_cands.py`, `fs_2027_common.py`, `long/canchi.py` | facts/bảng can chi + tìm Commons | `fs_calendar/` hoặc `tools/long/facts/`, có test (dữ liệu can chi dễ sai) |
| `analytics/studio_pw_collect.py` | Studio qua Playwright | bỏ, dùng `creator_v2/webauto` `--profile` (P1-4) |
| `grok/build_fs_*.py`, `build_001c_bud_dot5_1216.py` (127 KB) | builder lô Short | đã có `builders/short/` (đang untracked trong git status): commit vào đó |
| `research_packaging/phatphapmaunhiem/tools/*` | phân tích đối thủ | `tools/research/` nếu còn chạy định kỳ, không thì để |
| `infra/oracle_vsd_setup.sh`, `intel_daily/set_*.sh` | cài máy Oracle | `deploy/oracle/` (bỏ phần chứa secret) |

Lưu ý: `git status` còn nhiều builder Short untracked ngay trong repo (`builders/short/build_bud_kekelap*.py`,
`build_fs_tet_som*.py`, `compose_bud_kekelap_*.py`) và dữ liệu `creator_v2/data/long/*`. Đây là việc cần commit, không
phải script vá.

## 7. Lệnh đã chạy (để lặp lại)

- `.venv/bin/python tools/long/media_plan.py check L_bud_nanda` → 143 dòng, exit 0 "sẵn sàng render" (dù
  TAI_DUNG 39%, 109 clip chưa freeze).
- Chạy khô offline `upload_long.description()` + `seo_check.check_row` trên 148 plan có render.json (không gọi YouTube).
- Dò từng commit `git archive {d1dcd01f^, d1dcd01f, 53889ff8, e7546a8d, 99d1dc95, 443d312f, 2b2471a1}` → scratchpad,
  chạy `tests/test_long_rebalance_integration.py` với `LONG_DATA_SRC`.
- 3 test đỏ chạy riêng. Test motion_picker chạy thêm trong bản archive không `.venv`.
- Không chạy: `upload_long.py` (kể cả dry-run, vì gọi `hf_coverage.occupied_slots` = YouTube API), `hf_cleanup.py`
  (xác nhận qua YouTube), `slot_guard audit`, Studio.

# Phụ lục: orchestration

## Audit điều phối dài hạn, 21/12/2026 (chỉ đọc)

## Kết luận
Điều phối KHÔNG còn chạy theo thiết kế gốc. Vòng thợ tự động (loop) chết từ 01/12. Từ 08/12 mọi việc thực tế chạy qua agy_local, review_gate.sh gọi tay và Lead. Phần "tay" vẫn chạy được (81 lượt agy_local từ 08/12, 137 ok / 4 failed trong tháng 12) nhưng các công cụ giám sát (quota_state, worker_status, loop_health, review_due) đều đọc nguồn đã chết, nên báo sai hoặc báo nhiễu. Không có thảm hoạ dữ liệu; có 3 bug thật và nhiều lệch tài liệu.

## Số liệu (21/12)
- Queue: 440 file .md; queue_hold: 67; reports: 816 file (gồm .err/.prompt).
- Ticket chưa có report: 7 (176, 177, 178, 179, 797, 798, 840). 176-179 (4/12) là ticket intel T3-T6 đã thành PR từ lâu, 797/798/840 đã có review (report r2 hoặc PR). Quá deadline và không report: 3 (797, 798, 840, deadline 15/12). Thực chất không có việc tồn đọng thật, chỉ là ticket không được đóng sổ.
- Ticket P0 mở: 000_w51_performance_3kenh (deadline 22/12) đã có report 13:29 hôm nay.
- Report chờ review: không có cơ chế đánh dấu "đã review" nên không đếm được; file reports/*_rN.md cho thấy vòng review chạy tay.
- Sổ cái 616 dòng; từ 08/12 chỉ ghi agy_local (81 lượt). Agent codex/grok/claude không ghi sổ nữa dù skill bắt Lead tự ghi lượt ngoài vòng (codex 1 failed + 7 ok, claude_opus 9 ok trong tháng).
- agy_local failed gần đây đều là reviewer exit 3/4 (185 ngày 10/12, 840 ngày 15/12, 858 ngày 16/12, t951 ngày 20/12, chỉ 6 giây).

## Vì sao UNKNOWN / stale
1. quota_state.py:244-247 đọc agy và grok từ `output/cl_staging/grok/logs/*.agy.log|*.grok.log` (read_worker_logs). Thư mục này không được ghi từ 01/12 (loop_v5.log cuối 10:25 01/12; audit_1129.*.log cuối 29/11) vì loop chết. review_gate.sh ghi stderr vào `reports/<t>.md.err`, không vào logs/, nên lượt agy hôm nay không bao giờ vào quota. Kết quả: agy "UNKNOWN stale" dù đang chạy ngon. last_exhausted_at agy 22/11, grok 29/11.
2. claude: đọc `~/.claude/projects/**.jsonl` các dòng "system/informational/notice" (quota_state.py:136-162). Chỉ có sự kiện khi bị chạm hạn mức; không có "% đã dùng". Không có dòng nào mới hơn 6 giờ nên luôn stale = UNKNOWN. Đây là hành vi thiết kế nhưng skill diễn giải "UNKNOWN -> chỉ giao P2/P3" nên Lead bị chặn nhầm.
3. Thông tin tốt hơn đang nằm sẵn: `heartbeat/agy_quota.json` (18/12 13:49; có tuần gemini 0.0 reset 21/12 02:14Z và claude_gpt reset 21/12 11:28Z) nhưng quota_state không đọc, và nó cũng đã cũ 3 ngày (không rõ ai ghi).
4. worker_status.py status đọc `worker_state.json` (29/11 16:04): grok "hết tiền, thử lại ≥ 29/11 15:39", agy "ok 29/11". Dữ liệu 22 ngày tuổi, không có cờ stale nên tưởng đang đúng. Cần `worker_status.py reset grok` mới sạch (không chạy, chỉ đọc).
5. gemini_cli và grokbot: mảng rỗng cứng (`agents["gemini_cli"]=[]`, quota_state.py:248), luôn UNKNOWN.
6. Chỉ codex "ok" vì ~/.codex/sessions còn phiên mới (do tạo ảnh qua CLI), tức là số liệu Codex hiện đo việc tạo ảnh, không phải thợ code.

## Cron / launchd
- Chỉ có `com.vieneu.loophealth` (LaunchAgent, mỗi 600 s, `loop_health.py --notify`), LastExitStatus 256 (exit 1) vì kiểm thấy "queue có task chờ nhưng không làn nào sống". Tức là cứ 10 phút báo lỗi (có thể spam thông báo) về một vòng đã bỏ. Nó cũng là bằng chứng loop chết.
- Không có launchd/cron nào cho loop_v5.sh, quota_state, worker_status. crontab của user chỉ chứa việc của dự án khác (nextgen-bindup), không liên quan; không ảnh hưởng.
- heartbeat: all.json updated 01/12 (pid 33138 chết); only-codex/skip-codex từ 04/11; file `.*.state.json` và agy_quota.json không có `updated_at_epoch` nên loop_health coi "cũ không rõ" = LỖI (loop_health.py:132-134). Đây là bug nhỏ: file không phải heartbeat vòng bị lẫn vào glob("*.json") và bị tính LỖI.
- Hook STOP: `output/cl_staging/grok/STOP` và `DUNG` có tồn tại; loop_v4 tìm `$G/DUNG` (loop_v4_ledger.sh:17), kiểm tra file DUNG, không phải STOP: hai tên khác nhau.

## review_due.py và issue #799
- review_due.py in nhiều khoản ĐO đã quá hạn từ 10/11 tới 20/12 (TN3, THUMB, CMP-C1/C2/B-S1/B-S2, SHADOW_W46/W47, TN3_FS) và "REVIEW THÁNG 12/2026 chưa làm (lần cuối 24/10)". Khoản ĐO chỉ biến mất khi trường `ket_qua` trong tn_*.json được điền; không có lệnh `done` cho từng mã (lệnh done chỉ có tuan/thang, review_due.py:83), nên 20+ dòng nhiễu bịt mất cảnh báo thật. Chưa ai điền ket_qua trong ~6 tuần: thí nghiệm không được chốt.
- "GrokBot fs_refresh_1218 XONG – chờ Lead": nguồn là loop_health.py:288 (grokbot_rows). Thư mục output/cl_staging/grokbot/fs_refresh_1218 có notes.md, job.json, lo.json, 3 log, không thấy DONE.txt; ticket đã xong từ 18/12 nhưng không có chỗ để Lead "ack", nên báo mãi mãi.
- Issue #799 (ghim) cập nhật cuối 15/12, mô tả "việc kế: hook SessionStart". Checklist hằng ngày/tuần vẫn đúng chủ đề. Không có sổ nào cho thấy review tuần W51 đã chạy; ticket 000_w51_performance_3kenh (21/12 11:08) là bước đầu.
- PR mở: chỉ #769 (flow --new-project, treo từ 17/12). Issue P0 mở: #818, #817, #803, #799.

## Oracle intel
docs/intel/daily có 2026-12-19, 2026-12-20; brief 19-20/12; latest/*.md cập nhật 20/12 06:43. Chạy ổn (PR #948 đã tự merge). Brief 21/12 chưa có lúc audit (lúc 17h, có thể do cron 06:00 hôm nay chưa merge); nên kiểm `gh pr list --search intel` (không chạy).

## Lệch tài liệu
.claude/skills/lead-dispatch/SKILL.md:
- Dòng 3 (mô tả) và bảng định tuyến dòng 42-44, 49: Codex là thợ chính cho code và là reviewer thứ hai. Thực tế từ 08/12 Codex bỏ code (memory feedback_codex_removed_1208; runbook 179 nói "tạm dừng 05/12"; lead-ops nói "Codex, agy, Grok là thợ (D2, 18/12)"). Ba tài liệu mâu thuẫn nhau về ngày và về việc Codex còn hay không.
- Dòng 53: "Gemini web viết lời Long" (19/11) đã bị thay: agy chính, Sonnet dự phòng (memory feedback_script_source_agy 16/12; runbook dòng 87). Dòng bảng 46 vẫn trỏ `creator_v2/scripts/gemini_chat.py`.
- Dòng 95, 98: review bắt buộc bằng Codex phiên khác/agy; dòng 98 "Bản sửa của Lead phải qua Codex review". Codex đã bỏ.
- Dòng 105: "Không tự merge" mâu thuẫn quyết định PO 29/11 "Lead tự merge PR" (memory feedback_lead_self_merge).
- Dòng 103: "Co-Authored-By: Claude Opus 5.5": phiên hiện tại Sonnet 5.5; chuỗi nên lấy từ hệ thống, không cố định.
- Ghi sổ ngoài vòng (dòng 27-35): thực tế chỉ review_gate.sh ghi; Lead và subagent hiếm ghi, nên first-pass và quota méo.
- Dòng 54 máy C đúng (tạm bỏ 12/11). Skill trỏ tên model `gemini-4-neon-high` (review_gate.sh:13 đã đổi 01/12), nhất quán.
- loop_v4_ledger.sh: skill vẫn nhắc "loop_v4_ledger.sh tự ghi"; thực tế loop hiện là loop_v5.sh (đã chết). 3 phiên bản loop_v2..v5 + loop.sh cùng tồn tại, không ghi cái nào là thật.

docs/ops/lead-runbook.md (377 dòng):
- Toàn bộ đường dẫn scripts/..., tools/runners/jobs.py, docs/ops/render-node.md ... "không tồn tại" ở gốc repo nhưng CÓ ở `creator_v2/` (tôi kiểm 14/14). Runbook ghi "lệnh chạy từ creator_v2/" ở dòng 13 nên đúng; chỉ cần lưu ý khi grep tự động.
- Máy C: dòng 165, 232, 282 còn mô tả máy C là "dựng Long thứ hai khi chủ kênh báo rảnh", không đồng bộ với "TẠM BỎ 12/11" của lead-dispatch và memory (memory ghi 12/11 bỏ). Runbook là của creator_v2 (CL/MIM/CK) nên có thể do mỗi bên một khung: cần ghi rõ phạm vi, tránh Lead BUD/FS hiểu nhầm.
- Dòng 175-176: "agy node Mint" và "Codex tạm dừng 05/12" lệch 08/12. Dòng 37-48: các lời nhắc cron "máy chính Windows" khác với máy Mac hiện tại của Lead BUD/FS; Lead trên Mac không có `jobs.py`/Mint/ssh nên chạy nguyên văn sẽ lỗi.
- Runbook không hề nhắc loop_health, review_due, #799, quota_state; nghĩa là hai bộ điều phối (creator_v2 và BUD/FS/VSD) tồn tại song song, không tham chiếu nhau, trừ docs/intel.

## Đề xuất sửa
### P0
1. Tắt hoặc sửa com.vieneu.loophealth (chạy 10 phút/lần, luôn exit 1). Hoặc `launchctl unload` plist (cần PO, không làm ở đây), hoặc sửa loop_health.py: khi STOP/DUNG tồn tại hoặc không có làn nào cấu hình thì exit 0. Bằng chứng: launchctl LastExitStatus 256; loop_health.py:128-139.
2. Quyết định chính thức "vòng tự động đã chết, việc chạy tay": ghi 1 dòng ở lead-dispatch §0 (agy_local + review_gate.sh + Lead). Nếu PO muốn bật lại loop thì khởi động `loop_v5.sh` có launchd; nếu không, xoá heartbeat cũ và để loop_health chỉ kiểm cái đang chạy.
3. Chốt/đóng các khoản ĐO quá hạn (điền `ket_qua` trong tn_*.json hoặc thêm `review_due.py done <mã>`): hiện 20+ dòng nhiễu làm che review tháng 12 và #799. Review tháng 12 và tuần W51 cần làm thật.

### P1
4. quota_state.py:244-248: thêm nguồn agy từ `reports/*.md.err` (hoặc từ agent_ledger outcome quota) và từ heartbeat/agy_quota.json; gắn cờ stale cho worker_state.json (worker_status.py in "cũ N ngày"). Bằng chứng: agy_local 81 lượt từ 08/12 nhưng agy UNKNOWN. Cũng đổi skill: UNKNOWN + agy_local ok gần đây = coi là ok, tránh chặn việc P0/P1.
5. Sửa lead-dispatch: bỏ Codex khỏi bảng định tuyến (dòng 3, 42-44, 49, 95, 98, 105), thay review bằng agy_local --sandbox rồi Sonnet; sửa dòng 53 (agy chính, Sonnet dự phòng) và dòng 105 "Lead tự merge" (PO 29/11); bỏ attribution cố định.
6. Dùng một mã agent duy nhất trong sổ cái (`agy` và `agy_local`/`agy_c` tách làm 3 hàng trong summary, làm first-pass và failed rate không so sánh được).
7. Ghi sổ lượt claude_opus/sonnet/codex ảnh: thêm bước bắt buộc hoặc wrapper (hiện chỉ review_gate.sh và loop ghi).

### P2
8. loop_health.py:130: glob chỉ lấy file có `loop_pid` (bỏ `.*.state.json`, agy_quota.json); thêm lệnh `ack` cho GrokBot (ghi DONE.ack) để dòng "XONG chờ Lead" biến mất (loop_health.py:288).
9. Đồng bộ tên cờ dừng STOP và DUNG (loop_v4_ledger.sh:17).
10. Ticket 797, 798, 840, 176-179: ghi report đóng (một dòng trỏ PR/review) để queue sạch. Dọn queue 440 file bằng chuyển sang `done/` (cần PO duyệt, không rm).
11. Runbook: thêm đầu trang "dành cho creator_v2 (Windows, Mint, Mac QA)"; ghi máy C đang bỏ cho BUD/FS; Codex dừng từ 08/12; thêm mục liên kết sang lead-dispatch và #799.
12. Gỡ/ghi chú loop_v2/v3/v4/loop.sh (chỉ v5 là bản cuối), và PR #769 treo từ 17/12.

## Chưa kiểm
Không đọc .env/token, không ssh sang Oracle/Mint, không kiểm GitHub PR intel 21/12 chính xác. `launchctl list` chỉ lọc theo tên vieneu/grok/agy/loop; có thể còn job khác tên khác.

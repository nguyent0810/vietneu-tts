---
name: shorts-studio
description: Dựng short dọc 9:16 có lời đọc tiếng Việt cho BẤT KỲ kênh/chủ đề nào bằng HyperFrames -- bộ thiết bị hình (device) dùng lại được, khối registry đã cài sẵn, nhiều theme, luật đa dạng chống rập khuôn, và cổng QA kiểm duyệt khắt khe. Dùng khi làm short mới cho kênh FS, BUD hoặc kênh mới, khi cần đổi phong cách hay kiểm tra bố cục & âm thanh.
---

# Shorts Studio (HFS)

Đường `studio.py` (thiết bị/theme/kênh mới): một short = **một file spec JSON** $\rightarrow$ `studio.py` dựng job HyperFrames (một composition, một timeline GSAP paused), render, trộn âm thanh, chạy QA. Lô sản xuất FS/BUD đi đường `builders/short/` + `shortbuild/` (mục dưới).
Engine: `hyperframes_short/studio/` (core.js, base.css, devices/*.js, themes/*.json). Builder: `studio.py` (gốc repo).

### Builder sản xuất trong repo

Hai đường dựng, chọn theo việc: (1) short sản xuất FS/BUD theo lô (tra cứu, bảng năm, ai_cards…) → builder trong `builders/short/` + package `shortbuild/` (CSS/theme, footer, plan + packaging sidecar, render, guard `validate`); (2) short thử thiết bị/theme mới hoặc kênh mới → spec JSON + `studio.py`. Giữ builder legacy trong `output/` nguyên trạng; không thêm credit ảnh hay tên công cụ lên HTML.

---

## 1. Vibe từng kênh & "Chữ ký" hình riêng

Mỗi video phải có một **"chữ ký" hình riêng**, không để 2 video kề nhau lặp lại cùng một phong cách hay hiệu ứng thị giác:
- **Phong Thủy (FS)**: Nền chàm huyền bí hoặc đỏ son – vàng kim (`tet-poster`, `son-mai`), bát quái/Thái cực mờ sau bảng, dấu son niêm ấn, núi non thủy mặc. Biến chuyển qua la bàn Hậu Thiên xoay 3D, sơ đồ bàn tay chỉ tay nét vàng, hoặc dải hạt ngũ hành.
- **Phật Giáo (BUD)**: Nền nâu trầm / vàng nghệ ấm cúng (`saffron`), hoa sen nở đáy, ánh nến lung linh.
  - **ẢNH THẬT tượng Phật (Luật 17)**: Sử dụng ảnh thật tượng Phật, phù điêu, tranh cổ từ bảo tàng công cộng CC0 (CMA, Met, AIC) hoặc Wikimedia Commons. **Cấm vẽ mặt Đức Phật bằng code, hoạt hình, biếm họa.** Từ 23/10/2026 được dùng ảnh AI (ChatGPT, Flow) có mặt Đức Phật khi mặt không méo và trang nghiêm. Sử dụng trang nghiêm: không đặt chữ đè lên mặt tượng, không cắt ngang đầu tượng, chuyển động máy chậm (scale 1.00 $\rightarrow$ 1.04).
  - **KHÔNG in credit/ghi chú kỹ thuật lên hình (PO 04/11/2026)**: video phục vụ trải nghiệm người xem. Cấm dòng kiểu "Ảnh minh hoạ AI (ChatGPT qua GrokBot) · không phải tư liệu lịch sử", "ảnh Daderot, CC0", tên bảo tàng/giấy phép, tên công cụ, model, bot. Credit ảnh (kể cả CC BY-SA) chỉ ghi trong **mô tả** qua `media_credits` của packaging. Được giữ dòng nguồn kinh ngắn (vd "TƯƠNG ƯNG 4.18") vì là nội dung.

---

## 2. Quy chuẩn Bố cục 1080×1920

Toàn bộ bố cục dọc 9:16 phải tuân thủ nghiêm ngặt các mốc tọa độ hiển thị:
- **Tiêu đề (Header)**: Vùng $y = 110 - 400$. Chip danh mục top 64, tiêu đề 2 dòng đậm nét (cỡ chữ $\ge 64\text{px}$).
- **Nội dung chính (Body)**: Vùng $y = 430 - 1440$. Phủ $\ge 85\%$ bề ngang an toàn ($x$ trong $60 - 940$, $cover \ge 880\text{px}$).
- **Khoảng trống dọc**: Tuyệt đối không để khoảng trống dọc nào $> 250\text{px}$ giữa các thành phần.
- **Cỡ chữ**: Nội dung/giải nghĩa $\ge 36\text{px}$; chữ số chính/năm sinh $\ge 90\text{px}$.
- **Phụ đề**: Nằm hoàn toàn dưới $y = 1490$ (tránh đè nút Shorts bên phải và vùng điều khiển).
- **Khung cuối (Hold Frame)**: Đứng yên tuyệt đối $\ge 3$ giây ở cuối video (`mean abs difference` $\le 0.05$) để người xem kịp pause và chụp màn hình.
- **Mỹ thuật BUD**: Tuyệt đối không đè chữ/bảng lên mặt tượng Phật.

---

## 3. Quy chuẩn Âm thanh (Audio Mixing)

- **Phật Giáo (BUD)**:
  - Nhạc thiền tĩnh lặng, không lời, không trống (`hf_music.CATALOG["bud"]`: White Lotus, Peace of Mind, That Zen Moment...).
  - Mức nhạc khoảng **$-20\text{ dB}$ LUFS dưới giọng đọc** (chênh lệch đúng $-20.0\text{ dB}$, vd giọng $-18\text{ LUFS}$ thì nhạc $-38\text{ LUFS}$).
  - Nhạc vào trước giọng đọc $0,5 - 1\text{s}$ (`adelay=600|600`).
  - Ở 3 giây cuối, nhạc giảm dần nhưng giữ nhẹ $\sim 40\%$ âm lượng nền cho tới hết video (`afade=t=out:st=dur-3:d=3:silence=0.4`), không tắt phụt.
  - **Điểm nhấn**: 1 tiếng chuông xoay Tây Tạng CC0 (Tibetan singing bowl) ở giây 0 hoặc trước câu Phật dạy.
- **Phong Thủy (FS)**: Nhạc phương Đông chậm, huyền bí (`CATALOG["fs"]`). **BỎ Asian Drums cho dạng bảng tĩnh**. Có tiếng gió/chuông gió nhẹ khi đóng dấu son.
- **Xoay vòng chống spam YouTube**: Không để bản nhạc nào chiếm $> 35\%$ số short trong 7 ngày gần nhất trên kênh. Ghi sổ `bgm_shorts.json`.

---

## 4. Dạng thắng & Dạng đã thua (Định hướng nội dung)

### Dạng thắng (Tập trung sản xuất):
1. **Bảng tự dò (10–15s)**: Hook tìm kiếm $\rightarrow$ Bảng tuổi/năm/chi/ngày $\rightarrow$ Khung cuối giữ $\ge 3\text{s}$ + CTA lưu/pause.
2. **Short BUD** (chủ kênh 12/12 và 22/12, thay "Lời Phật 9 giây"): v2 đa cảnh chuyển động, 30–45 giây (Tiền Thân 55–70 giây), tiêu đề ≤ 35 ký tự, dựng bằng `python -m shortbuild.bud_v2 build SPEC.json`; thẻ kệ tượng lớn lặp vòng: `docs/ops/lead-runbook-fs-bud-vsd.md` mục 7.3.
3. **Nhân quả trong kinh (75–120s)**: Mở bằng cảnh cao trào nhất $\rightarrow$ Lùi lại kể $\rightarrow$ Cú lật nhân quả $\rightarrow$ 1 câu Phật dạy $\rightarrow$ Câu hỏi chiêm nghiệm.
4. **Biểu tượng – trả lời nhanh (12–18s)**: Ảnh tượng/pháp khí hero $\rightarrow$ Câu hỏi chi tiết lạ $\rightarrow$ Trả lời 1–2 dòng + spotlight chỉ vào chi tiết.
5. **Chỉ tay / nhân tướng (8–12s)**: Hook tự kiểm (*"Bạn có đường này không?"*) $\rightarrow$ Sơ đồ bàn tay nét vàng + đèn soi $\rightarrow$ Thẻ giải nghĩa tham khảo.
6. **"N con giáp tháng tới" (10–15s)**: Bảng 12 chi có N ô sáng theo tam hợp/lục hợp với chi tháng (tính bằng code) $\rightarrow$ Không hứa tiền.

### Dạng đã thua (KHÔNG làm lại):
- Hỏi – giảng lý thuyết 20–35s (khô khan, tụt view).
- Hoạt hình Tiền Thân kể tóm tắt (thiếu cao trào, không cú lật).
- Cung hoàng đạo phương Tây (lệch tệp khán giả).
- Giọng dọa nạt (*"hậu họa"*, *"tai ương"*) hoặc hứa tiền bạc (*"giàu ngầm"*).

### Lời đọc và hook
[Chuẩn §2–7](../../../docs/script/audio-script.md#2-hợp-đồng-giao-lời), [Short kể](../../../docs/script/profiles/short-story.md), [Short thắng9–18s](../../../docs/script/profiles/short-win-9-18.md) sở hữu luật lời/ngân sách; [BUD](../../../docs/script/profiles/bud.md)/[FS](../../../docs/script/profiles/fs.md) sở hữu nguồn/giọng. Hook trừu tượng/danh từ cụ thể là gợi ý; khung đầu vẫn kiểm hình hiện có. Ví dụ số liệu ở [spec](references/spec.md); không coi tương quan stay là lệnh cấm cách hỏi.
Gói cảm hứng cách dẫn dắt (ví dụ, không phải luật): [doc_truoc_khi_viet.md](../../../docs/prompts/short/doc_truoc_khi_viet.md); khi agy viết lời Short, dán khối sau `---` ngay sau đoạn vai trò của prompt.
Gói cảm hứng đóng gói (tiêu đề Short, khung 0 khớp câu đầu; ví dụ, không phải luật): [cam_hung.md](../../../docs/prompts/dong_goi/cam_hung.md).

---

## 5. Khối Registry HyperFrames đã cài sẵn

Lead đã cài sẵn các khối registry vào thư mục `hyperframes_short/compositions/`:
- **Components**:
  - `components/ink-bleed-reveal`: Lộ diện loang mực truyền thống cho tiêu đề và tranh thủy mặc.
  - `components/text-shimmer`: Vệt sáng quét qua chữ tiêu đề hoặc từ khóa.
  - `components/grain-overlay`: Phủ hạt phim vintage tăng chiều sâu (chú ý: CSS keyframes không seek-safe, dùng thận trọng).
  - `components/particle-text-dissolve`: Tụ hạt / tan hạt vàng tạo chữ.
  - `components/constellation-hub`: Đồ thị sao / vòng liên kết chòm sao/ngũ hành.
- **Compositions**:
  - `ui-3d-reveal.html`: Lật thẻ 3D phối cảnh cho bảng danh sách.
- > [!CAUTION]
  > **Luật 18**: Thợ **KHÔNG chạy `hyperframes add`** (chế độ tự động bị chặn). Khi cần khối registry mới, ghi tên khối vào báo cáo để Lead cài đặt.

---

## 6. Quy trình Đạo diễn & Dựng bài

1. **Brief**: Kênh (FS/BUD), chủ đề, mục tiêu, luật kênh. Số liệu tính bằng code (`tuvi_year.py`, `canchi.py`, `amlich.py` trong `fs_calendar/`), lời kinh đối chiếu `hf_sutta.py`.
2. **Kịch bản**: 6–8 câu (với dạng 30s) hoặc 1–3 câu (với dạng 9–15s). Câu 1 theo mục Hook 1 giây.
3. **Beat sheet & Thiết bị**: Khung 0 đủ nghĩa; $\ge 3$ khung khác nhau; không lặp khung/trục liền kề; ảnh stock/tượng không để trơ trọi.
4. **Theme**: Chọn theo kênh (`tet-poster`, `son-mai` cho FS; `saffron` cho BUD).
5. **Spec JSON**: Khai báo vùng an toàn, anchor thời gian, âm thanh (-20 dB LUFS, chuông CC0).
6. **Bộ kiểm bắt buộc (QA Gate)**:
   - Tràn chữ: `overflow n=0`, font900 có mặt.
   - Top $\ge 40$ ở 4 mốc (10%, 35%, 65%, cuối).
   - Đo khoảng trống dọc ($gap \le 250\text{px}$) và độ phủ ngang an toàn ($cover \ge 85\%$).
   - Soát hiển thị ở $1080\times 1920$ và $168\text{px}$ (thumbnail mobile đọc rõ tiêu đề và tên hàng).
   - Dựng tờ ảnh tại 4 mốc: 25%, 50%, 75%, cuối.
   - **Giật khung trong cảnh** (17/11, lỗi Quét nhà): `--qa` có mp4 thì `tools/frame_jumps.py` đo mọi khung, bỏ quanh seam; thấy giật thì `qa.json` `jumps.ok=false` (`--strict` chặn). Tờ ảnh tĩnh không thấy loại lỗi này. Viết device mới: mọi tween cùng thuộc tính của cùng phần tử phải nối đuôi, không chồng giờ (xem `tour.js`, test `tests/test_studio_pan_tour.py`).
   - **Tràn chữ khi đã đứng yên** (16/12, lô 6 VSD "TỪ CH", "NGUYỄN HOÀ…"): `check` của HyperFrames chỉ xếp `canvas_overflow` mức info nên qa cũ vẫn ok. `--qa` nay chạy thêm `overflow_check` (mỗi 0,5 s + mốc cặp +0,12 s, kể cả lúc chuyển cảnh; tràn như nhau ở cả hai mốc mới tính) -> `qa.json` `overflow.ok=false` (`--strict` chặn). Soát job đã dựng: `studio.py overflow <id|spec.json>...`. Thiết bị chữ lớn/nhãn dùng `c.fitText` / `c.fitSeal` (hình bao sau xoay) / `c.fitSvgText` trong core.js — co theo `L.safeL..safeR` (60..1020), đo lại khi webfont nạp; cố ý tràn thì gắn `data-layout-allow-overflow`.
   - **Mở xem và mô tả thật từng ảnh (Luật 15 & 17)**: Nhìn tận mắt, mô tả thật những gì thấy vào báo cáo.
   - Hook: `.venv/bin/python library/tools/hook_lint.py <plan>`, exit 0 (cờ và danh sách từ trong `references/spec.md`).
   - **Cổng 3 giây đầu (#253)**: Tự động chạy trong `studio.py` (áp cho BUD, FS, VSD) kiểm tra:
     + Ảnh đầu tối: pixel trung bình xám < 50 luma.
     + Câu 1 chữ trần: cảnh mở chỉ có chữ trên nền trống (cần ảnh/clip/photo/split hoặc thêm img/bg/vid).
     + Chữ hook hiện trễ quá 0,8 giây.
     + *Chế độ*: Mặc định CẢNH BÁO, không chặn các dạng thắng (bảng năm sinh FS, tượng/chú BUD). Bật cờ `--strict-hook` để kích hoạt chặn.
7. **Bàn giao**: mp4 + `.render.json` tại `output/cl_staging/studio_out/` (hoặc thư mục task); ghi sổ `bgm_shorts.json`.

---

## Đăng

Short có ảnh AI phỏng dựng người/nhân vật rõ mặt: đặt `"ai_faces": true` trên dòng plan BUD/FS;
cảnh AI như thật về sự kiện/nơi có thật hoặc nhạc AI chủ đạo: `"ai_realistic": true` (VSD thiếu khoá thì mặc định true + cảnh báo).
Tiêu đề/mô tả/chữ thumbnail qua lint quảng cáo (`library/ad_friendly_terms.json`); bỏ qua bằng `--seo-ok` khi PO cho.
VSD đặt ở cấp gốc spec `output/cl_staging/vsd/specs/*.json` (giữ khoá khi đưa vào queue).
Uploader khai `status.containsSyntheticMedia: true` và thêm đúng một dòng cuối mô tả:
"Một số hình là phỏng dựng bằng AI dựa trên tư liệu." Không có khoá thì giữ hành vi cũ;
credit/AI chỉ ở mô tả, không in lên hình.

## Sau khi đăng: đo mở đầu + chấm theo lô (#772)

Đo, không phải cổng: không chặn render hay đăng, chỉ để đọc theo lô.
`.venv/bin/python tools/ops/short_opening_measure.py --channels fs,bud,vsd [--limit N]` đo các mp4 đã render
(giây vào lời, số quãng lặng > 0,3 s, chữ/giây 3 s đầu, đổi cảnh/10 s), ghép số xem, ghi
`output/cl_staging/ops/short_opening/<ngày>.md` + `.csv`. Short chấm theo lô (trung vị view + % chạm 1.000 view,
lô < 5 Short là chưa đủ mẫu) ở mục "Short theo lô" của `tools/ops/scorecard.py`, không phán đạt/thua từng Short.

## Tra kho trước khi tạo ảnh

Ảnh AI tạo khi thiếu ảnh thật phải được lưu và lần sau tra kho dùng lại (`library/tools/assets.py`).

1. **Tra kho theo kênh, rồi bộ chung:** `.venv/bin/python library/tools/assets.py find --pham-vi <kênh> --tag "<chủ thể>" --kind img`. Kết quả xếp ảnh của kênh trước, `chung` là fallback. `kho_loc` của kênh (nếu có trong yaml) được áp cả khi fallback.
2. **Không có mới tạo lô ảnh** (ChatGPT/GrokBot hoặc Flow theo luật kênh), không tạo trùng cảnh đã có trong kho. Chuẩn bị `asset_needs.json`, mỗi mục có `prompt`, có thể thêm `filename`, `pham_vi`, `tags`; chạy `.venv/bin/python -m library.tools.ai_image_batch plan asset_needs.json --lo <tên-lô> --backend chatgpt|flow|both`. Với ChatGPT, `send-chatgpt <thư-mục-lô>` chỉ in lệnh mặc định; chỉ dùng `--run` khi được giao gửi thật. Với Flow, `run-flow <thư-mục-lô> [--headless]` gọi Webauto ở repo V2 cấu hình qua `WEBAUTO_REPO`.
3. **Lead soát trước khi nạp**: chạy `sheet <thư-mục-lô>`, mở và xem tờ ảnh; Lead tạo dấu `LEAD_DA_XEM` và ghi tên file cần loại vào `LOAI_BO.txt` (mỗi dòng một tên). Sau đó `ingest <thư-mục-lô>` gọi `assets.add_asset(..., ai=True)`; ảnh Flow được ghi dấu cắt `crop`.
4. **Dùng xong:** `.venv/bin/python library/tools/assets.py mark-used <asset_id> <video_id> <kênh> <YYYY-MM-DD>`. Lần sau `find --exclude-used-days 7 --channel <kênh>` loại ảnh đã dùng trên kênh đó trong 7 ngày.

Scan nạp GrokBot: chỉ `output/cl_staging/grokbot/*/out/*.png` của lô có file `LEAD_DA_XEM`.

## Lệnh thực thi

```bash
# Xem thiết bị và theme có sẵn
.venv/bin/python studio.py devices
.venv/bin/python studio.py themes

# Build và kiểm tra QA spec (mặc định cảnh báo hook, dùng --strict-hook để chặn)
.venv/bin/python studio.py build output/cl_staging/studio_specs/<id>.json --render --qa [--strict] [--strict-hook]
```
Mẫu spec tham khảo: `examples/demo_fs_sinhcon.json` (`tet-poster`), `demo_bud_batchanhdao.json` (`saffron`).
Chi tiết kỹ thuật sâu xem tại `references/`: [themes.md](file://references/themes.md), [qa.md](file://references/qa.md), [devices.md](file://references/devices.md), [spec.md](file://references/spec.md).

## Cinematic v3 cho Short dọc (opt-in, 10/12/2026)
Port có chọn lọc từ Long #680 (`creator_v2/.../cine_v3.js`). Bật bằng `"cine": "v3"` ở gốc spec `studio.py`. Tắt bằng bỏ khoá, `false` hoặc `"off"` (HTML/plan.json giữ nguyên từng byte); giá trị khác (0, "v1"…) báo lỗi.
- **Khoá spec**: `cine_hud: false` (giữ kicker/chân trang), `cine_depth: false` (không tách lớp bằng `hf_depth`, chỉ tách giả CSS).
- **Khoá cảnh** `"cine_v3": {"layers", "rack", "letterbox", "hero"}` (bool) hoặc `false` để tắt hết cho cảnh. Mặc định:
  - `layers` (2.5D): bật ở `pan_tour` và `hook_*` có `img`. Nền và chủ thể trôi lệch nhau.
  - `rack`: chỉ `pan_tour` và chỉ khi có `layers`. Nền mờ tối đa 2,5px rồi lấy nét chậm; chủ thể giữ nét.
  - `letterbox`: chỉ cảnh ảnh, khi có nhãn/note PHỎNG DỰNG hoặc khai `true`. Matte mảnh trên/dưới trong khung ảnh (~5,5% cao); không dùng thanh 2.39 vì sẽ ăn khung dọc.
  - `hero`: chỉ bật khi khai. Ẩn phụ đề trong cảnh, nên chỉ dùng cho khoảnh khắc hình không lời quan trọng.
- **HUD**: kicker và chân trang mờ đi khi hết cảnh móc, hiện lại ở cảnh kết; spec chỉ có móc + kết thì không ẩn. Thanh tiến độ giữ nguyên. Mọi tween nằm trọn trong cảnh.
- **Depth**: dùng lại `hf_depth.split_depth` (Apple Vision, cache `chunks_cache/depth`, cùng Long). Không có hoặc lỗi thì dùng mặt nạ CSS mềm quanh tâm chú ý (stop đầu/`imgPos`); render không bao giờ hỏng vì depth.
- **Dùng khi**: Short tư liệu VSD (ảnh di tích/tranh) trước. BUD/FS chỉ dùng sau khi pilot VSD được duyệt. Bảng tra FS không dùng.
- **Không port**: thẻ chương chữ kẹp giữa chủ thể và nền (P2), letterbox 2.39 toàn khung, chọn cảnh theo tỉ lệ băm (Short ít ảnh nên bật theo thiết bị), model `remove-background`/isnet.
- **Kiểm**: `plan.json` có `cine` (đếm layers/depth/css…). Soát tờ ảnh xem mép mask và nhãn nằm trên matte. Test: `tests/test_studio_cine_v3.py`.

## Adapter lời Short
Câu trọn/hiệu lực theo [lõi §9](../../../docs/script/audio-script.md#9-adapter-và-mức-kiểm). Truyện/test_cell dùng [Short kể](../../../docs/script/profiles/short-story.md), ngân sách riêng dạng thắng dùng `audio_profile: short_win_9_18` (daytable tự chọn). `pd_scenes` → chip PHỎNG DỰNG của ai_cards giữ nguyên; không thêm lint phỏng dựng. Lời/nguồn tách theo lõi, cách tạo hình vẫn ở skill này.

## Short MIM / CK / CL: cửa sổ sốc 3 giây (chủ kênh 15/11 và 17/11/2026, #454)
Builder của ba kênh này là `creator_v2/motion/stier/build.py`, không phải `studio.py`. Quy tắc gốc: `creator_v2/docs/pm/storytelling-guide.md`, mục "Tiêu đề và mở đầu kiểu survival". Chỉ đổi lớp đóng gói và 3 giây đầu; thân bài giữ cách kể hiện tại.
- **Spec khai `hook_kind`**: `bi_kich` (người + mất mát/kết cục), `nghich_ly` (điều người xem tin ngược với hồ sơ) hoặc `dong_ho` (mốc thời gian + khoản mất; CK: khoản tiền + tình huống thua thiệt). Đổi dạng giữa các Short liền nhau trong kênh.
- **Câu 1 ≤ 9 từ**, thì hiện tại, nêu đúng nghịch lý/bi kịch đó. Không chào, không giới thiệu chủ đề.
- **Câu hỏi hậu quả trước giây 3** (điều tiêu đề hứa và Short trả lời).
- **Khung 0 là hình mạnh nhất của bài** (clip có giấy phép > ảnh AI phỏng tác nhân vật/cảnh có nhãn PHỎNG DỰNG theo storytelling-guide §15 > ảnh tư liệu có chuyển động máy > đồ họa AI minh họa chung `minh_hoa_chung` có nhãn MINH HỌA > motion graphic). Không chữ trần, không logo/kicker kênh mở đầu, không ảnh bạo lực thật, không ảnh AI rõ mặt người còn sống.
- **Tiêu đề ≤ 60 ký tự** đặt bi kịch, nghịch lý hoặc đồng hồ lên đầu. Chỉ dùng sự kiện có trong lời đọc và nguồn của bài; sử "không ghi" thì không viết "không hề". Dấu hỏi chỉ khi Short trả lời.
- **Cổng tự động**: `short_retention()` trong `creator_v2/motion/stier/script_lint.py`, chạy ở `build.py --preflight`. Theo chuẩn chung 075b (#471, chủ kênh 17/11): `hook_kind`, câu 1 ≤ 9 từ, câu hỏi trong 3 giây đầu chỉ là CẢNH BÁO; chỉ chặn tiêu đề > 60 ký tự và cảnh mở chữ trần/logo (Short hẹn từ 01/12). Chất lượng hook do người soát, không do regex.
- **Đợt đầu theo luật này**: dựng 1 Short mẫu mỗi kênh cho chủ kênh duyệt rồi mới làm cả loạt.
- **Đo**: so CTR và % xem tiếp ở giây 3 với baseline 28 ngày tháng 11 của kênh; nhật ký đổi tiêu đề ở `creator_v2/output/retitle/applied.jsonl`.

## Short MIM / CK / CL: know-how v5 (15/12/2026, #763)
Đây là kinh nghiệm để tham khảo khi làm lô lab, không phải luật mới và không có cổng mới. Các cảnh báo `short_retention()` ở mục trên (câu 1 ≤ 9 từ, câu hỏi trước giây 3, tiêu đề ≤ 60 ký tự) vẫn như cũ và đi cùng nhau với mọi điều dưới đây.
- **Đo trước khi sửa.** `python scripts/stier_opening_measure.py "*-lab-2026121*"` (từ `creator_v2/`) đọc `output/stier/<slug>/{final.mp4,timing.json}` và ghi `output/ops/stier_opening/` (csv, json, md): giây vào lời, quãng lặng > 0,3 s trong 3 s đầu, chữ/giây trong 3 s đầu, theo từng Short và theo lô. Đo trên tiếng đã trộn nên nhạc to che lặng; nếu hầu hết đã vào lời ở giây 0 thì giả thuyết "đầu bài chậm" bỏ, còn không thì chỉ sửa đúng biến đó trước. Anh em của `tools/ops/short_opening_measure.py` (FS/BUD/VSD), không thay nó.
- **Vật quen ngay khung đầu.** Chọn đề có một thứ người xem nhận ra tức thì (tô phở, điện thoại, tờ tiền). Hỏi mình: người lướt qua có thấy vật đó cùng lúc nghe chữ đầu tiên không? Khai tuỳ chọn `frame0_object` (chữ tự do, không kiểm) trong JSON lô.
- **Hình dáng leo thang.** Hai kiểu thử: giải pháp → lỗi → giải pháp tệ hơn → phi lý; hoặc giấu chủ thể đến khoảng ba chục phần trăm bài. Chỗ rẽ gắt nằm khá muộn (khoảng 65–85% bài), vài câu lại có điều mới, đầu bài ít số, câu cuối ngắn. Cách giao việc cho người viết: [mẫu brief](../../../creator_v2/docs/pm/briefs/short-leo-thang-brief.md), kể chuyện chứ không đưa danh sách luật, không giới hạn chữ.
- **Điều chưa chắc đặt ngoài lời.** Nhãn giả định, số làm tròn nằm ở mô tả và chữ nhỏ trên hình; lời đọc nói dứt khoát. Gọi người nghe là "bạn" từ câu hai khi hợp mạch; vẫn không dựng nhân vật hư cấu.
- **Giọng đầu bài.** Khung 0 có chuyển động hoặc chữ rất lớn đúng lúc từ đầu tiên được đọc; không để đầu bài lặng. Ngân sách clip Flow hotshot dùng như cũ (`docs/ops/flow.md`).
- **Tiêu đề (giả thuyết chưa thử).** Một mệnh đề, từ khoá đứng đầu, ít dấu hai chấm, không nhồi hashtag. Chưa nằm trong đợt thí nghiệm đầu; chỉ ghi lại để lô sau tự thử.
- **Đọc kết quả theo lô.** Trung vị 24 giờ và tỉ lệ vượt 1.000 lượt theo lô từ 5 Short trở lên; không kết luận từng Short.
- **Khung 0 (v5).** Một con số cụ thể. Ở CK, bài thắng là số tiền, hoặc một con số tại hai thời điểm.
- **Người viết lời Short.** Cùng thứ tự như Long (agy Gemini, rồi Gemini web hoặc codex `-m gpt-6-luna`; không Claude); gắn `lab.writer` trên spec Short.
- **Lịch Short (phân tích 15/12).** 20:00 VN là giờ của Long hằng ngày, đừng xếp Short vào 13:00Z. CK lúc 12:00 VN yếu (0,73 lần trung vị tuần), MIM thứ Hai và thứ Tư yếu, CL gần như phẳng theo giờ. Kiểm novelty của enqueue CL cũng khớp cả video cũ đã ẩn: bản làm lại cần tiêu đề mới rõ rệt.
- **Lab.** `shorts_lab.py hide` là công cụ ẩn Short cũ định dạng thất bại. Bản làm lại ghi `lab.format "remake-v5"` + `remake_of`.

## Khoá nội dung Short đã duyệt + cổng đăng + sổ hero (PR8, 29/11/2026)
Sự cố bud001c: builder ngoài git sửa 8 ảnh nền nhưng SINH LẠI kịch bản/tiêu đề cả 62 bài, chỉ render 8 → 54 video lệch packaging.
Luật cho thợ (BUD ai_cards/statue_cards và mọi Short có plan đã duyệt):
1. Plan đã duyệt là nguồn sự thật. Builder ghi plan bằng `tools.short.frozen_plan.guard_write_plan(rows, plan, channel=, packaging_dir=)`
   thay `shortbuild.plan.write_plan`: row có `approved: true`/`content_sha1` mà script/title/packaging đổi → `FrozenContentError`, không ghi.
2. Render lại MỘT bài: `row = frozen_plan.row_for_render(plan, rid, packaging_dir)` → dựng từ đúng row đó, rồi
   `frozen_plan.stamp_render(out_dir, rid, row)` ghi `content_sha1` vào `out/<rid>.render.json`. Không chạy lại bước viết lời.
3. Lead duyệt lô: `.venv/bin/python -m tools.short.frozen_plan freeze <plan> --approve [--ids a,b]`; kiểm lệch:
   `… frozen_plan report <plan>` (khớp / LỆCH / chưa có sidecar).
4. `upload_bud` / `upload_fs` tự CHẶN bài có sidecar `content_sha1` khác plan/packaging hiện tại (in `CHẶN nội dung lệch video`).
5. Hero BUD: trước khi tạo ảnh nền, `.venv/bin/python -m tools.short.hero_ledger check bud <plan>` (dHash ≤ 10 bit so 8 short gần
   nhất cùng kênh và trong lô → đổi ảnh); prompt nền ghép từ bible tối thiểu `hero_ledger.hero_prompt(row)` (Ấn Độ cổ, trang nghiêm,
   cấm con giáp/đồ hiện đại/chữ); sau duyệt `… hero_ledger record bud <plan>`. FS bảng tra không dùng lớp này.

> Bài học gần đây (13/12/2026): xem [ap-dung-short-1213.md](../../../docs/research/viral-2026-12/ap-dung-short-1213.md). Builder Short phải tự chuẩn hoá -14 LUFS sau render (lời tra cứu có đuôi lặng đo thấp); bước ngoặt "Nhưng đừng lo" và thẻ chữ khung 0 là hai thử cho kênh khác mượn.

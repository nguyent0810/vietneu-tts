# Quy trình render v4 (ĐỀ XUẤT, chưa áp dụng)

> Trạng thái: **đề xuất chờ chủ kênh duyệt** (issue #734). File này không phải luật, không cổng nào đọc nó, không đổi mặc định nào. Quy trình đang có hiệu lực vẫn là `creator_v2/CLAUDE.md` (8 bước Long) và `motion/stier/README.md` (Short).

Mục tiêu của v4: giữ nguyên quy trình đang chạy, chỉ **xếp chỗ** cho các công cụ thêm vào ngày 11/12/2026 để chúng được dùng đúng lúc, đúng liều:

| Công cụ mới | PR | Loại |
|---|---|---|
| Ảnh Leonardo / Bing (`python -m webauto leonardo|bing`) | #720 | Nguồn ảnh |
| Phóng 2x Real-ESRGAN (`python -m webauto upscale`, `bing import --upscale`) | #724 | Xử lý ảnh |
| Tách nền rembg (`motion/long/cutout.py`, `cutout_clean.py`, `collage.py cut`) | #724, #735, #737 | Xử lý ảnh |
| Look `collage` (Long) | #735 | Diện mạo, chỉ chọn tay |
| Cảnh `escape`, `glass`, `zoom` (Long và Short) | #737 | Cảnh, chỉ khi spec ghi tên |
| `style_sheet.py`, theme `gridcard`, cảnh `ucard` (Short) | #730, #731 | Phân tích mẫu, diện mạo Short |

Nguyên tắc của chủ kênh (11/12/2026) mà đề xuất này bám theo: cải thiện là thêm vào và sắp xếp, không thay công cụ, look, cảnh hay script đang dùng; công cụ hình mới chỉ dùng có đạo diễn hình ảnh, theo cảnh và chủ đề, không đại trà.

## 1. Long: thứ tự bước

"Tự động" = chạy bằng lệnh, không cần người quyết. "Tay" = cần người (Lead hoặc agent được giao) chọn hoặc soi bằng mắt. Bước in đậm là chỗ v4 thêm; các bước còn lại giữ như hiện nay.

| # | Bước | Ai làm | Công cụ | Ghi chú v4 |
|---|---|---|---|---|
| 1 | Chọn đề, viết `plan.md`, `plan_sources.py --write` | Tay (chủ kênh duyệt plan) | như cũ | không đổi |
| 2 | Tư liệu: `research_long.py`, `media_search.py`, soi contact sheet | Tự động + tay soi | như cũ | không đổi |
| 2a | Ảnh AI / ảnh web khi thiếu hình | Tay chọn nguồn, tự động chạy lô | Flow, Leonardo, Bing, kho SDXL; `assets.py add` | Mỗi việc một nguồn (không gửi cùng prompt sang hai nơi) |
| **2b** | **Phóng 2x ảnh nhỏ sẽ lên khung lớn** | Tay chọn ảnh, tự động chạy | `python -m webauto upscale <file\|thư mục>` hoặc `bing import --upscale` | Chỉ ảnh dưới 1920 px mà cảnh cần tràn khung (ảnh mở đầu, pano, thumbnail). Xem chi phí mục 4 |
| 3 | Kịch bản (`prose.md` → `script.md`), soát sự thật, Lead duyệt | Tay | như cũ | không đổi |
| **3a** | **Lượt đạo diễn hình ảnh** | Tay (Lead) | ghi vào spec và ghi chú cảnh | Chọn look (`variety.py next-look` gợi ý look thường; `collage` chỉ khi chủ đề hợp). Đánh dấu vài khoảnh khắc đáng dùng `escape` / `glass` / `zoom` và ảnh nào cần cắt rời. Không có khoảnh khắc hợp thì không dùng |
| 4 | Viết cảnh tay (`gen_scenes.py`) | Tay / agent | như cũ | Cảnh mới chỉ xuất hiện ở các khoảnh khắc đã đánh dấu ở 3a |
| **4a** | **Cắt PNG cho ảnh đã chọn** | Tự động chạy, tay soi PNG | `python motion/long/collage.py cut <topic> --keys <khoá> --clean` | Khoảng 20 giây mỗi ảnh. Chạy trước bước `html` |
| 5 | Giọng: `takes` → `stt_takes.py` → `pick` → `tts` | Tự động (tay nghe duyệt CH00–CH01) | như cũ | không đổi |
| 6 | `html` (các cổng tự chạy) → `clip_sheet.py` → `render` → `final` | Tự động + tay soi clip sheet | như cũ | Bước `html` báo ngay nếu cảnh `escape` thiếu PNG cắt |
| 7 | QA bằng mắt trên contact sheet, QA trên máy Mac | Tay + tự động | `qa_on_mac.py` | Soi thêm khung của từng cảnh mới (viền cắt, chữ trên kính đọc được) |
| 8 | Báo chủ kênh, lên lịch, lưu trữ | như luật hiện hành | như cũ | không đổi |

Cổng tự động hiện có (`floor.py`, `visual_mix`, `variety.py audit`, `lint_html.py`, `craft.py`, `scene_params.py`) giữ nguyên ngưỡng. v4 không thêm cổng.

## 2. Short: thứ tự bước

| # | Bước | Ai làm | Công cụ | Ghi chú v4 |
|---|---|---|---|---|
| **0** | **(Tuỳ chọn) Rút phong cách từ video mẫu** | Tự động đo, tay viết `style.json` | `python scripts/style_sheet.py <video> --out <thư mục>` | Chỉ khi thử khuôn mới. Chỉ giữ số đo và lời mô tả, không giữ khung hình hay âm thanh của video mẫu |
| 1 | Viết spec: theme, câu, cảnh | Tay / agent | `data/stier/specs/<slug>.json` | Theme `gridcard` và cảnh `ucard`, `escape`, `glass`, `zoom` chỉ khi chủ đích chọn |
| **1a** | **Cắt PNG cho cảnh `escape`** | Tự động chạy, tay soi | `cutout.py` rồi `cutout_clean.py`, ghi vào `spec.cuts` | Khoảng 20 giây mỗi ảnh |
| 2 | `build.py <slug> --preflight` | Tự động | như cũ | Nay báo cả lỗi `spec.cuts` trước khi gọi TTS |
| 3 | `build.py <slug>` (TTS → render → ghép tiếng) | Tự động | như cũ | không đổi |
| 4 | Soi tờ khung (`final_sheet.jpg` / `qa_sheet.png`) | Tay | như cũ | không đổi |
| 5 | Enqueue, lên lịch | Lead | `enqueue_mim.py` / `enqueue_ck.py` | không đổi |
| **5a** | **Ghi sổ thí nghiệm** | Lead | `shorts_lab.py add … --style-sheet <tên>` | Nối khuôn rút từ style sheet với kết quả 24 giờ |
| 6 | Chấm 24 giờ | Tự động | `shorts_lab.py check`, `report` | Báo cáo có thêm mục gom theo style sheet |

## 3. Mỗi công cụ mới cắm vào đâu

| Công cụ | Long | Short | Tự động hay tay |
|---|---|---|---|
| Leonardo / Bing | Bước 2a | Ảnh nền khi cần | Tay chọn prompt; lô chạy tự động trong hạn mức |
| Phóng 2x | Bước 2b | Hiếm khi cần (khung dọc 1080 px) | Tay chọn ảnh |
| Tách nền | Bước 4a; thumbnail | Bước 1a | Tay chọn ảnh, soi PNG |
| Look `collage` | Bước 3a | không có | Tay; `next-look` không gợi ý |
| `escape` / `glass` / `zoom` | Bước 3a → 4 | Bước 1 | Tay; không bộ chọn nào tự thêm |
| `style_sheet` | không dùng | Bước 0 | Đo tự động, phán đoán tay |
| Theme `gridcard` + `ucard` | không có | Bước 1 | Tay |

## 4. Chi phí thời gian CPU (máy chính không có GPU)

Số đo trong PR #724 trên máy chính: Real-ESRGAN 2x mất 113 đến 303 giây mỗi ảnh (trung bình khoảng 200 giây); rembg 16 đến 29 giây mỗi ảnh.

| Việc | Mỗi ảnh | Ví dụ cho một Long |
|---|---|---|
| Tách nền | khoảng 20 giây | 6 ảnh: khoảng 2 phút |
| Xoá mảnh vụn (`--clean`) | dưới 1 giây | không đáng kể |
| Phóng 2x | 2 đến 5 phút | 8 ảnh: khoảng 27 phút; 30 ảnh: khoảng 1 giờ 40 phút |

Hệ quả:
- Tách nền rẻ, làm ngay trên máy chính lúc nào cũng được.
- Phóng 2x đắt: phóng cả lô 30 ảnh ngốn gần bằng thời gian render vài chương. Vì vậy chỉ phóng ảnh đã chọn dùng ở khung lớn, và nên chạy khi máy không render (cả hai đều dùng hết CPU; `hf_upscale` không xếp hàng qua khoá render).
- Leonardo `seedream-flash` ra thẳng 1936×1088 nên không cần phóng: ảnh mở đầu và ảnh thumbnail nên lấy từ nguồn này trước, để dành Real-ESRGAN cho ảnh Bing / Leonardo Auto thật sự cần.

## 5. Việc cần chủ kênh quyết (chưa làm gì trong code)

1. **Liều dùng cảnh mới.** Gợi ý: mỗi Long tối đa 2–3 cảnh `escape`, `zoom` chỉ ở chỗ sang chương, `glass` cho 1–2 câu chốt; mỗi Short tối đa một `escape` và một `zoom`. Hiện không có gì giới hạn ngoài mắt người đạo diễn. Muốn ghi thành hướng dẫn, thành cảnh báo, hay để tự do?
2. **Tần suất look `collage`.** Gợi ý: không quá một Long mỗi kênh trong hai tuần, và chỉ cho đề tài giải thích (tiền, đồ vật, quy trình). Hiện chỉ có luật chung "look khác video ngay trước".
3. **Cảnh `glass` có tính vào ngân sách chữ không.** Hiện cổng chữ (`visual_mix`) coi `glass` là cảnh hình vì có ảnh nền, trong khi `quote` (cũng là một câu trên nền ảnh) tính là chữ. Nếu dùng `glass` nhiều, tỉ lệ chữ thật sẽ cao hơn số cổng báo.
4. **Theme `gridcard` và các kiểm tra của Short MIM.** `build.py` đang bỏ qua ba kiểm tra với `gridcard` mà theme `mim` có: mix lint (khi `mix: true`), giữ khung 0 cho cảnh kinetic mở đầu, và ký hiệu trước số của `counter`. Giữ như vậy (vì `gridcard` dùng `ucard`) hay áp như `mim`?
5. **Nơi chạy phóng 2x.** Máy ảnh (chạy SDXL ban đêm) có GPU; chạy Real-ESRGAN ở đó sẽ nhanh hơn nhiều và không tranh CPU với render. Cần chủ kênh đồng ý dùng máy đó cho việc này.
6. **Đưa lượt đạo diễn hình ảnh (bước 3a) vào quy trình chính thức.** Nếu duyệt, sẽ thêm một dòng vào mục "Quy trình một Long" của `CLAUDE.md` và brief của agent; hiện chỉ nằm trong file đề xuất này.

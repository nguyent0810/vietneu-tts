# Hồ sơ S-tier: kỹ năng dựng motion graphic cho Short hình sự

Mỗi video là một vụ án có thật, kể trong khoảng 28–36 giây. Hình ảnh là tư liệu gốc thuộc phạm vi công cộng, không dùng ảnh AI. Chuyển động bám theo mốc thời gian của **từng chữ** trong giọng đọc.

Một vụ án = **một file spec JSON**. Mọi thứ còn lại (giọng, mốc từ, ảnh, bản đồ, HTML, âm thanh, render, ghép tiếng) chạy tự động. Mỗi video mất khoảng 2 phút trên máy 12 nhân.

Video mẫu làm tay: `motion/hf/compositions/monalisa.html` (vụ trộm Mona Lisa 1911). Engine chung là bản tổng quát hoá của file này.

## Ngôn ngữ hình ảnh (xu hướng 2026 đã nghiên cứu)

**Nên làm:**
- **Cắt dán hồ sơ lưu trữ.** Giấy cũ, ảnh in viền trắng, băng dính, con dấu đỏ, vạch đen che tên.
- **Chữ động là hình chính.** Chữ lớn đập vào đúng lúc chữ đó được đọc.
- **Ngữ pháp phim tài liệu tiết chế.** Dùng ngày tháng số lật, bản đồ tự vẽ, máy quay lia trên trang báo.
- **Một màu nhấn duy nhất** (đỏ son `--red`). Phụ đề trắng 2–4 chữ, chữ quan trọng tô đỏ.
- **Âm thanh.** Nền trầm liên tục. Tiếng đập chỉ đặt ở khoảnh khắc lật. **Lặng hẳn** trước câu chốt (cảnh `question`).
- **Kết vòng lặp.** Cảnh cuối trùng cảnh đầu (`hero` + `loop`) để người xem xem lại.

**Tránh (đã thành sáo mòn):** bảng dây đỏ, glitch/VHS tràn lan, phụ đề kiểu Hormozi.

**Tránh lặp khuôn (chính sách "inauthentic content" của YPP, 07/2025):** mỗi vụ phải đổi thứ tự và loại cảnh.

## Các file

| File | Vai trò |
|---|---|
| `motion/hf/assets/engine/casefile.js` | Engine: 19 loại cảnh, dựng từ `window.CASE`. Tất định: không Math.random/Date/fetch. |
| `motion/hf/assets/engine/casefile.css` | Toàn bộ style (khung 1080x1920). |
| `motion/stier/build.py` | spec → TTS → mốc từng từ (hf_align) → tải ảnh PD → bản đồ (hf_geo) → data.js + HTML → sfx → render → ghép tiếng. |
| `motion/stier/sfx.py` | Âm thanh tổng hợp bằng numpy, đặt đúng các mốc của từng loại cảnh. |
| `motion/stier/research.py` | Lấy bài Wikipedia EN + ảnh Commons **chỉ giữ Public domain/CC0**. Kèm bảng ảnh đánh số để chọn bằng mắt. |
| `motion/stier/find.py`, `grab.py`, `peek.py` | Tìm ảnh PD, trích đoạn quanh từ khoá để đối chiếu dữ kiện. |
| `motion/stier/w.py`, `count.py` | Ghi spec và đếm số từ (mục tiêu ≤ 130 âm tiết ≈ 35 giây). |
| `data/stier/specs/*.json` | Spec từng vụ (nội dung đã viết). |

## Spec

```json
{
 "title": "...", "description": "...", "tags": ["..."],
 "kicker": "HỒ SƠ 1911", "sub": "VỤ TRỘM MONA LISA",
 "acc": ["chữ", "tô", "đỏ"],
 "lines": ["Mỗi phần tử là MỘT câu đọc.", "..."],
 "imgs": {"key": "File:Tên file trên Commons.jpg"},
 "map": {"countries": [], "context": [], "labels": {}, "bbox": [], "pins": [{"name": "", "lon": 0, "lat": 0, "label": ""}]},
 "scenes": [ {"type": "hero", "img": "key", "intro": true, "head": "TIÊU ĐỀ"}, {"type": "date", "at": 2, "...": "..."} ],
 "say": {"=ELIZA": "Ê-li-dơ", "seoul": "Xơ-un"},
 "sources": ["link bài gốc"]
}
```

**Mốc thời gian.** Dùng cho `at`, `until`, `reveal`, `strike`, `swap`, `plusAt`, `dayAt`, `headAt`, `signAt`, `labelAt`, `imgAt`, `dimAt`, `groupAt[]`, `headTimes[]`:

| Cách viết | Nghĩa |
|---|---|
| `3` | Đầu câu 3. |
| `[3, "chữ"]` | Lúc đọc chữ đó trong câu 3. |
| `[3, "chữ", 1]` | Lần xuất hiện thứ 2 của chữ đó. |
| `[3, "chữ", 0, -0.2]` | Lệch sớm 0,2 giây. |
| `[3, null, 0, 0.3]` | Đầu câu 3 cộng 0,3 giây. |

Viết sai chữ neo là **lỗi cứng**, build dừng ngay trước khi tốn thời gian render.

**Bảng đọc `say`** (tuỳ chọn, như video dài). Chỉ đổi lời đưa vào TTS, phụ đề và chữ trên màn hình vẫn giữ chữ gốc, mốc `[i, "chữ"]` vẫn neo theo chữ gốc. Khoá thường khớp không phân biệt hoa/thường (`"seoul"` khớp cả `Seoul`). Khoá có `=` đứng đầu khớp đúng hoa/thường (`"=ELIZA"` không đụng tới chữ `eliza`). Dấu câu quanh chữ được giữ. Câu không có chữ nào trong bảng giữ nguyên cache giọng. Khi thêm hoặc sửa `say`, chỉ những câu đổi cách đọc mới phải đọc lại.

Riêng `at` ở cấp cảnh là thời điểm cảnh bắt đầu. Cảnh kéo dài tới khi cảnh sau bắt đầu.

## Các loại cảnh

| Loại | Dùng cho | Tham số chính |
|---|---|---|
| `hero` | Mở / kết vòng | `img`, `frame` (gold/print), `intro`, `loop`, `head`, `strike`, `tape{text,at}`, `shatter{at,text}` |
| `date` | Ngày tháng số lật | `date`, `day`, `bg`, `groupAt[]`, `sub{text,at}`, `stamp{text,at}` |
| `doc` | Máy quay lia trang báo / tài liệu | `img`, `moves[{at,x,y,z}]`, `tag{text,hidden,reveal}`, `credit` |
| `photo` | Ảnh tràn khung / ảnh in, vòng khoanh đỏ | `img`, `mode` (full/print), `focus`, `circles[{x,y,at}]`, `label`, `stamp` |
| `counter` | Số đếm lớn | `to`, `from`, `prefix`, `suffix`, `until`, `label`, `sub`, `img` |
| `calendar` | N ô bị gạch | `n`, `unit`, `title` (`*nhấn*`) |
| `clock` | Kim quay, "+N" | `from`, `to`, `swap`, `plus`, `plusAt`, `turns` |
| `file` | Thẻ hồ sơ giấy, lật 3D + con dấu | `k`, `name`, `desc`, `img`, `stamp` |
| `crowd` | Đám đông bóng đen ngược sáng | `object`, `label` |
| `map` | Biên giới thật tự vẽ, ghim, tuyến đường (+ mugshot / song sắt) | `pins[]`, `routes[]`, `zoom`, `mug`, `stamp`, `bars`, `big` |
| `mug` | Ảnh hồ sơ tội phạm, gỡ vạch tên, con dấu, song sắt | `mug{img,name,at,reveal}`, `stamp`, `bars`, `big`, `ghost` |
| `question` | Câu hỏi trong **lặng** | `text` |
| `quote` | Trích dẫn gõ máy chữ | `text`, `by` |
| `kinetic` | Chữ lớn xếp tầng | `items[{text,at,acc,size,serif,sm}]` (`sm`: dòng phụ nhỏ, trần 64px thay 150px, nét 700) |
| `evidence` | Tang vật dưới đèn | `img`, `tag`, `callouts[]` |
| `split` | Hai ảnh đối chiếu + dấu | `a`, `b`, `sign`, `title` |
| `timeline` | Mốc năm | `items[{year,text,at}]` |
| `ledger` | Sổ sách, bảng liệt kê | `title`, `rows[{k,v,at}]`, `total` |
| `slam` | Một dòng chữ đập mạnh | `text`, `sub`, `bg`, `white` |

### Cảnh chọn tay (11/12/2026, #733)

Ba cảnh dưới đây chỉ chạy khi spec ghi đúng `type`; không bộ chọn nào tự đưa vào. Dùng có đạo diễn hình ảnh, chọn theo cảnh và chủ đề (chủ kênh 11/12/2026). Spec mẫu: `data/stier/specs/mim-lab-20261213-1-router-dat-sai-cho.json`.

| Loại | Dùng cho | Tham số chính |
|---|---|---|
| `escape` | Frame Escape: chủ thể bật ra khỏi khung ảnh | `img`, `focus`, `anchor`, `frame{x,y,w,h}`, `push{s,x,y,r}`, `pushAt`, `head`, `headAt`; bắt buộc `spec.cuts{<khoá ảnh>: "local:<png>"}` |
| `glass` | Liquid Glass: một câu trên tấm kính mờ, nền ảnh `bg` hoặc `clip` | `text` (`*nhấn*`), `bg`, `k`, `by`, `y`, `size`, `panelAt`, `textAt`, `veil` |
| `zoom` | Zoom Through: lao xuyên ảnh sang cảnh kế (một Short dùng tối đa một lần) | `img`, `focus`, `dive`, `to`, `over` |

PNG cắt rời cho `escape`: `python motion/long/cutout.py <vào.jpg> <ra.png>` rồi `python motion/long/cutout_clean.py <ra.png>` (rembg offline, khoảng 20 giây mỗi ảnh trên CPU), ghi đường dẫn vào `spec.cuts`. `build.py --preflight` báo ngay khi file trong `spec.cuts` không có, sai dạng `local:` hoặc khoá không có trong `imgs`.

### Trường schema bắt buộc trong spec

Mọi cảnh sau cảnh đầu cần `at` cấp cảnh. Mốc `at` cấp cảnh đầu mặc định bằng 0; các mốc được builder tự điền không cần khai báo. Các mục trong danh sách tùy chọn chỉ bắt các trường bên trong khi danh sách được khai báo.

| Loại cảnh | Trường bắt buộc; trường lồng khi dùng |
|---|---|
| `hero`, `doc`, `photo`, `evidence` | `img`; `doc.moves[]{at,x,y,z}`, `photo.circles[]{x,y,at}`, `evidence.callouts[]{x,y,text,at}` nếu có |
| `date` | `date` (builder tự điền `dayAt`, `groupAt`) |
| `counter` | `to` (builder tự điền `until`) |
| `calendar` | `n` (builder tự điền mốc và `step`) |
| `question`, `slam` | `text` |
| `quote` | `text`; riêng `mode: karaoke` cần `line`, builder lấy `text` từ câu đó |
| `kinetic` | `items` không rỗng, mỗi phần tử có `text, at` |
| `timeline` | `items` không rỗng, mỗi phần tử có `year, text, at`; không dùng `rows` |
| `split` | `a{img}`, `b{img}` (builder tự điền mốc) |
| `chart` | `points[]{v,at}` không rỗng nếu `kind: line`; còn lại `bars[]{v,at}` không rỗng |
| `cards3d` | `cards[]{k,v,at}` không rỗng |
| `table` | `cols[]`, `rows[]{k,v[]}` không rỗng; `hl[]{at}` nếu có |
| `board` | `nodes[]{text,x,y,at}`, `arrows[]{from,to,at}` nếu có |
| `ledger` | `rows[]{k,v,at}`, `total{k,v,at}` nếu có |
| `map` | `pins[]{name}`, `routes[]{from,to,at}`, `mug{img,at}` nếu có; dữ liệu bản đồ nằm ở `spec.map` |
| `mug` | `mug{img,at}` nếu có |
| `clock`, `file`, `crowd`, `source` | Không có trường đặc thù bắt buộc trong cổng này |

Các khối tùy chọn như `stamp{text,at}`, `label{text,at}`, `tape{text,at}`, `shatter{at}`, `bars{at}`, `big{text,at}`, `chart.ref{v,at}` và `chart.badge{text,at}` cần đủ trường khi được dùng.

Trong `evidence`, chữ chú thích dùng `tag` hoặc `callouts`: engine bỏ qua `code`, `title`, `desc`, nên preflight chỉ cảnh báo.

**Cảnh có footage (lỗi 04/11/2026):** không có loại cảnh `clip`. Dùng `{"type": "kinetic", "clip": "pexels:<id>", "win": "top", ...}` (hoặc ô `win-band`/`full`). `build.py` chỉ gắn video khi cảnh có trường `clip` dạng `pexels:<id>`; loại cảnh lạ làm `casefile.js` ném lỗi, render vẫn thoát mã 0 và video đứng ở khung mở. Sau mỗi render phải xem tờ khung và xác nhận hình đổi.

## Biến thể hiển thị cảnh Short (#885 đợt 1)

Cùng dữ liệu, thêm cách vẽ: `counter` (`stack` chữ số rơi xếp chồng, `ring` vòng tiến trình, `odometer` đồng hồ cây số lăn), `date` (`tearcal` xé lịch, `postmark` dấu bưu điện, `typed` gõ máy chữ), `slam` (`glitch`/`slice`/`zoom`/`outline` = các `fx` có sẵn, thêm `ink` con dấu và `banner` băng rôn chéo), `kinetic` (`wordstack` chữ xếp dần nửa dưới, `ticker` thanh chữ trượt, `karaoke` một khối chữ tô màu theo lời). Kiểu cũ (`classic`/`reel`/`punch`) là mặc định, không bao giờ được ghi vào cảnh.

- Chọn: `variant` ghi tay trong cảnh > khoá spec ép cả video (`counter_variant`, `date_variant`, `slam_variant`, `kinetic_variant`; ghi `classic`/`reel`/`punch` để ép kiểu cũ) > Short cũ giữ kiểu cũ > Short mới: băm slug chọn điểm xuất phát, các cảnh cùng loại xoay vòng (`motion/stier/variants.py`, `build.plan()` gọi trước mix_lint, chạy cả CL, không cần `mix`).
- "Short cũ" = slug nằm trong `data/stier/_legacy_shorts.json` (mọi spec có trước 17/12/2026) hoặc không có file này: render lại không đổi byte. Spec mới ngoài danh sách là Short mới.
- Đợt 2: `photo` (`polaroid` thẻ ảnh in, `halfsplit` ảnh nửa trên + chữ nửa dưới, `stampcrop` cắt vào chi tiết + vòng khoanh), `chart` (`race` thanh ngang xếp hạng, `lollipop` que + chấm cho `bars`; `area` đường có tô vùng cho `kind: line`), `ledger` (`receipt` hoá đơn in nhiệt), `cards3d` (`versus` hai thẻ + VS, chỉ khi đúng 2 thẻ), `timeline` (`zigzag` trục giữa, `bigyear` năm cực lớn). Khoá ép: `photo_variant`, `chart_variant`, `ledger_variant`, `cards3d_variant`, `timeline_variant`. Chọn trong các biến thể HỢP cảnh (`variants._fits`), không hợp cái nào thì giữ kiểu cũ: photo có `circles`/`focus`, chart có `ref`/`badge`/`ghost`/giá trị âm hoặc ngoài 2-7 cột, timeline quá 5-6 mốc hoặc mốc dài >64 ký tự, ledger quá 8 dòng.
- Giữ kiểu cũ ở: cảnh mở (khung 0 là thumbnail), `counter` có `img`, `kinetic` có `win`/`hypo`/dòng `fx: "type"`, `slam` có `fx` ghi tay khác `punch`.
- JS: bảng `SV` trong `casefile.js`; mỗi `B.<type>` có một dòng điều phối đầu hàm. Khung dọc, nội dung trong y 200..1440 (phụ đề từ y 1478), màu theo `--red/--paper`.
- Xem thử: `python motion/stier/variant_preview.py <thư mục> [--theme mim]` chụp khung cuối từng biến thể + lưới `all.jpg`.

## Ba vùng, khuôn cực ngắn, khung cuối đứng (#913, chọn tay, không bộ chọn nào tự đưa vào)

Chỉ chạy khi spec ghi đúng khoá; Short cũ không đổi byte.

- Cảnh `zone3`: vùng trên (y 0..880) ảnh đổi 2–3 s mỗi ảnh một đường máy chậm, vùng giữa (880..1250) chữ 2–4 từ theo mốc từng từ của giọng (số và từ trong `acc` nhấn màu), vùng dưới nền chuyển động tự làm. Tham số: `shots[{img, at?, focus?}]` (không `at` thì chia đều; `every` giây một ảnh, xoay vòng), `bg` = `tunnel` | `grid3d` | `mapdrift` | `waves`, `period` (giây một chu kỳ nền), `maxWords`. Cảnh này thay phụ đề đáy trong thời gian cảnh.
- Cảnh `loopcard` + `"micro": true` trong spec (lời 8–45 từ): khung chữ 4–6 dòng (`lines` + `question` cuối), nền tràn khung khép vòng (chu kỳ chia đúng thời lượng, hết cảnh mọi dòng về trạng thái đầu). Dòng là chuỗi hoặc `{text, at}`; `*từ*` nhấn màu.
- `"hold_end": 2.5` (0,5–5 giây): khung cuối đứng yên tuyệt đối, video dài thêm đúng từng ấy (không giọng); mọi chuyển động dừng ở cuối phần có giọng.
- `"caps": "cum"`: phụ đề chia theo nghĩa (không để lẻ một chữ, không cắt đôi con số hay từ ghép), tối đa 2 dòng trong x 40–902; chữ giữ nguyên văn (`motion/hf/assets/engine/chu/`). Bỏ trường này thì phụ đề như cũ (cụm tối đa 4 từ).
- Nền chỉ vẽ bằng code (SVG, một tween tiến trình + onUpdate), không clip hay gameplay. Xem thử: `python motion/stier/zone3_preview.py <thư mục>` (khung + mp4 mẫu, không TTS).

## Theme `gridcard` và style sheet (11/12/2026, #727)

- `"theme": "gridcard"`: diện mạo Short MIM "thẻ giao diện nổi trên sàn lưới" (giọng, nhạc, mood như `mim`; phụ đề từng từ trong ô trắng, từ khoá ô vàng). Chọn tay cho đề hợp (mẹo từng bước, bảng tra); theme `mim` vẫn là mặc định của kênh. `enqueue_mim.py` nhận cả hai theme.
- Cảnh riêng `ucard`: `hue` (blue/red/green/orange), `step`, `icon`, `head`, `pill`, `cards[]` với `kind` là `window` (`title`, `rows[{t,v,st,at}]`), `chips` (`title`, `cols`, `items[{t,sub,st,at}]`), `stat` (`title`, `big`, `unit`, `sub`, `eg`, `bigAt`, `subAt`) hoặc `cta` (`k`, `t`, `btn`). Spec mẫu: `data/stier/specs/mim-lab-20261212-1-wifi-kenh-1-6-11.json`.
- `python scripts/style_sheet.py <video> --out <thư mục>`: đo một video mẫu (khung mỗi giây, tờ khung, nhịp cắt, độ to, khoảng lặng) ra `measure.json`; người hoặc agent xem tờ khung rồi viết `style.json`. Chỉ giữ số đo và lời mô tả trong `data/style_sheets/<tên>/`, không giữ khung hình hay âm thanh của video mẫu.
- Khi đăng Short theo khuôn rút từ style sheet, ghi sổ thí nghiệm kèm tên: `python scripts/shorts_lab.py add ... --style-sheet <tên>`; `report` gom thêm kết quả 24 giờ theo tên đó.

## Lịch và thời gian dựng một Short (luật Lead)

- **Slot cùng ngày cần dựng xong, QA và duyệt trước giờ hẹn ít nhất 3 giờ.** `upload_one.py` chặn giờ hẹn cách bây giờ dưới 30 phút; phần còn lại là thời gian TTS, render (2–3 phút mỗi vòng, có thể 2 vòng), soi khung và chờ chủ kênh. Bắt đầu sản xuất quá muộn so với mốc này thì dời slot ngay từ đầu, đừng chạy đua.
- **Dùng slot kế tiếp còn trống**, không dùng lại giờ đã có item cùng kênh. Trước khi chọn giờ, liệt kê `publish_at` của kênh bằng `file:state.sqlite?mode=ro` và kiểm không có hai item `stage` khác `failed` trùng giờ (các bản `-r2`/`-v2` thay thế phải được báo rõ).
- **Giờ hẹn ghi theo VN, đổi sang UTC (trừ 7 giờ) khi so với sổ.**

## Quy tắc nội dung

1. Mọi dữ kiện (ngày tháng, con số, trích dẫn) phải đối chiếu được với bài nguồn trong `sources`. Chỗ nào là diễn ý thì ghi rõ "DIỄN Ý". Không bịa lời trích.
2. Ảnh chỉ lấy từ Public domain/CC0. `build.py` kiểm lại giấy phép lúc tải và dừng nếu không phải PD.
3. Không đưa ảnh thi thể hay ảnh gây sốc.
4. Không lặp chủ đề đã có trên kênh. Kiểm bằng `data/channel_titles/CL.json` và `factory/lines/novelty.py`.

## Chạy

```bash
python motion/stier/research.py <slug>          # tư liệu + bảng ảnh
python motion/stier/build.py <slug> --draft     # bản nháp
```

**Yêu cầu:**
- Node ≥ 22. Nếu Node hệ thống cũ hơn thì dùng `npx -p node@22 -p hyperframes@0.8.75`.
- ffmpeg có trong PATH.
- vieneu TTS, giọng "Anh Khôi".

**Lưu ý khi tải ảnh:** upload.wikimedia.org **chặn tải bản gốc (lỗi 429)**. Phải xin ảnh thu nhỏ ở cỡ chuẩn 1920/1280/960 px nhỏ hơn bản gốc. `build.py` đã tự xử lý việc này.

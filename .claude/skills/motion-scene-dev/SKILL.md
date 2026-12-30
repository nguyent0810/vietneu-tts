---
name: motion-scene-dev
description: "Thêm hoặc sửa cảnh / hiệu ứng trong kho video dài (longform.js, engine.js, hyperframes_bridge.py) mà không làm vỡ render: luật tất định của HyperFrames, các bẫy đã dính (đo toạ độ khi font chưa nạp, class trùng phụ đề, svg không giãn, fromTo hiện sớm, transform bị ghi đè), cách thử bằng showreel và hf_qa. Dùng khi cần một loại sơ đồ/bố cục/chuyển cảnh mới cho video dài."
---

# Viết cảnh mới cho kho video dài

## Nơi đặt
- Sơ đồ: `visuals.<type> = { build(inner, ln, i, ctx), enter(tl, inner, ln, ctx) }` trong
  `longform.js`; đăng ký `VISUAL_TYPES` trong `hyperframes_bridge.py`. `ctx.until` = giây
  kết thúc khoảng sơ đồ; `when(ctx, step, fallback)` ra thời điểm của `at`/`word`.
- Bố cục ảnh: `layouts.<name> = { build, enter?, enterCont?, motion?(tl, clip, ln, mEnd) }`
  (motion trả true = tự lo chuyển động clip); thêm vào `MEDIA_LAYOUTS` (+ `LAYOUT_POOL`).
- Biến thể: `variantOf("<họ>", spec, [...])` — bộ chọn lo luân phiên.
- Hành vi mới cho Long đã đăng KHÔNG được đổi khung: gác sau biến `V.mp === "v2"` (plan `motion_policy: "v2"`,
  bridge chỉ ghi biến khi plan có khoá) như `motion2` / `transition()` / ledger / stat; thử `python hf_showreel.py draft v2`.
- CSS: `longform.css`; màu theo biến `--lf-*` (nền giấy ghi đè trong `inkwash_long.html`).
- Bộ style bổ sung (#258: woodcut, papercut, oneline, film16, blueprint, pencil): `longform_styles.js` + `.css`,
  nạp SAU longform.js ở 7 style Long, `register(name, def)` chỉ THÊM khoá mới vào `HF_LONG.visuals`. Opt-in, trần
  3 cảnh/video, không liền nhau (`hyperframes_bridge.style_scene_issues`). Font của style phải là họ KHÁC font kho
  đã nạp (khai báo @font-face kép làm lệch raster chữ cảnh cũ). Kiểm: `python hf_style_demo.py stills|determinism|regress <compositions của main>`.

## Luật tất định (HyperFrames tua tới từng khung rồi chụp)
- Mọi chuyển động nằm trên `tl` đã pause. Không `Math.random` (dùng `HF.rng(HF.hashSeed(..))`),
  không `Date`, không mạng lúc render (địa lý nướng sẵn bằng `hf_geo`).
- Trạng thái thay đổi liên tục (hạt, số đếm, shader): MỘT tween tiến trình + `onUpdate`
  tính từ `t` — không đặt tween ở thời điểm âm, không `tl.call`.

## Bẫy đã dính (đừng lặp)
| Triệu chứng | Nguyên nhân | Cách đúng |
|---|---|---|
| Phần tử hiện lơ lửng từ giây 0 | `fromTo` vẽ trạng thái đầu ngay lúc dựng | CSS mặc định ẩn + `tl.set` + `tl.to` |
| Dạ quang/nét vẽ lệch chữ | đo `getBoundingClientRect` khi font chưa nạp | phần tử CON của thứ được đánh dấu, đặt bằng `inset`, SVG viewBox 0..100 |
| Chữ lớn/dấu son tràn mép ("TỪ CH") | cỡ chữ cố định, không đo bề rộng thật; nhãn xoay chỉ tính hộp chưa xoay | Short: `c.fitText`/`c.fitSeal` (core.js) đo lại sau `document.fonts.load`; `style.textWrap=""` đặt SAU `whiteSpace` sẽ xoá nowrap |
| Chữ trích dẫn trắng trên giấy | class `.w` trùng chữ phụ đề trong base.css | đặt tiền tố riêng (`qw`, `lf-*`) |
| Nét vẽ tay chỉ còn vệt ngắn | `<svg>` tuyệt đối với left+right không giãn | ghi rõ `width/height` |
| Nét thành chấm 1px | `non-scaling-stroke` làm dash theo pixel | lộ dần bằng `clipPath` / mặt nạ `conic-gradient` |
| Thẻ tên nhảy khỏi ghim | tween `x` ghi đè `translate(-50%)` | chỉ tween opacity, hoặc tween phần tử con |
| Chữ dựng đứng từng ký tự | `display:grid` cho chuỗi span | grid chỉ khi cần chồng lớp |
| Ảnh full-frame loé qua lớp giấy | crossfade hai khung giống hệt | tráo cảnh tức thì trong cùng nhóm |
| Phụ đề chìm trên ảnh (nền giấy) | bóng tối dưới ảnh + chữ mực tối | `--lf-shade` màu giấy |
| Chữ dính liền ("SƠĐỒ") | khoảng trắng cuối inline-block bị bỏ | `margin-right` thay khoảng trắng |
| Xoay/phóng SVG sai tâm | `transformOrigin` tính theo bbox phần tử | `svgOrigin: "x y"` |
| Chữ lớn gãy giữa từ ("KHU/ẤY") | ký tự tách span rời, trình duyệt ngắt ở bất kỳ đâu | gom ký tự vào `.wd` (`inline-block; nowrap`) theo từ |
| QA báo chữ nhỏ thiếu tương phản dù màu khai báo đủ | `check` đo điểm ảnh; nét mảnh 18px bị khử răng cưa nhạt đi | chọn màu dư ~7:1 cho chữ nhỏ (footer giấy `#2b2620`) |
| Cùng mốc t ra hai khung khác nhau tuỳ thứ tự seek (10/11, clip gạch chéo `pencil`) | `fromTo` có thuộc tính CHỈ trong `from` (`attr.x`) -> GSAP lấy giá trị hiện tại lúc khởi tạo làm đích | mọi thuộc tính có mặt ở cả `from` lẫn `to`, hoặc đặt tĩnh lúc dựng và chỉ tween thứ thay đổi; kiểm bằng `hf_style_demo.py seekorder` |

## Thử
1. `node --check longform.js`; test tĩnh trong `tests/test_hf_longform.py` cho luật mới.
2. Thêm cảnh vào `hf_showreel.py`, render `HF_QA=1 HF_KEEP_HTML=1 python hf_showreel.py looks [c]`.
3. `hf_qa` phải ĐẠT (WCAG AA ≥ 4.5:1, không lỗi bố cục/runtime); phát hiện cố ý thêm vào
   `hf_qa.ALLOW`.
4. Rút khung ở đầu, giữa, cuối mỗi cảnh; NHÌN trước khi dùng cho video thật.
5. Tuỳ chọn (#986, lệnh chạy tay, không vào CI; chưa có khung vàng cho tới khi Lead sinh lần đầu bằng `accept` trên máy chuẩn): với PR chạm file engine (`longform.js`, `casewide.js`, `engine.js`, CSS engine) có thể chạy `python tools/scene_regress.py check --machine <nhãn>`; nó chụp mỗi loại cảnh ở ba mốc, so băm cảm nhận với khung vàng trong `tests/golden/scenes/` và in loại cảnh nào lệch. Đổi hình có chủ ý thì `accept` rồi dán danh sách cảnh đổi vào mô tả PR. `determinism` và `seekorder` của cùng lệnh kiểm chụp hai lần và chụp ngược thứ tự mốc.

## Cảnh `myth`: biến thể hiển thị (`variant`)
`B.myth` (casewide.js) có 5 kiểu, cùng dữ liệu `{mythLab, myth, truthLab, truth, strikeAt, truthAt}`:
`strike` (gạch hai gạch, mặc định của Long legacy, không đổi byte), `split` (câu sai nứt, hai nửa trượt lên/xuống, câu đúng ở khe),
`stamp` (con dấu SAI trên tờ báo cũ, lật mặt sau ra câu đúng), `tear` (mảnh giấy xé đôi lộ câu đúng), `shatter` (ký tự vỡ rồi ghép thành câu đúng).
Chọn: `variant` ghi tay trong cảnh > `spec["myth_variant"]` > Long legacy = strike > Long mới: `build_long.apply_myth_variants` (băm topic + xoay vòng
trong video; cùng cơ chế với `timeline_variant`). Thêm kiểu mới: đăng ký `MYV.<tên>` trong casewide.js, thêm vào `MYTH_VARIANTS`, thử bằng
một composition nhiều cảnh myth rồi rút khung trước/sau (clip-path và `fromTo` theo bẫy ở bảng trên; mọi vị trí tính từ chỉ số, không random).

## Cảnh `counter` và `date`: biến thể hiển thị (`variant`)
Cùng cơ chế bảng `SCENE_VARIANTS` (khoá ép `counter_variant` / `date_variant`; Long legacy giữ `classic` / `reel`, không ghi `variant`).
- `counter` (`CTV` trong casewide.js, cùng tham số from/to/dec/suffix/prefix/year/img/label/sub): `flap` bảng điện tử lật chữ số, `gauge` đồng hồ kim,
  `receipt` số in trên biên lai. Số chạy bằng MỘT tween giá trị + `onUpdate` (tất định); `gauge`/`flap` không đặt nhãn ở dưới y~850 vì màn tối đáy làm mờ.
- `date` (`DTV`, cùng `date`/`day`/`dayAt`/`groupAt`/`sub`; `groupAt` tối đa 3 nhóm, `day` là dòng chữ): `tearcal` xấp lịch xé trang tới ngày,
  `postmark` dấu bưu điện đóng lên giấy (ngày dài quá ~12 ký tự thì chữ co nhỏ), `typed` ngày gõ máy chữ. Nhóm số k hiện đúng `groupAt[k]`.
- Màu chỉ dùng biến look (`--red --paper --ink --gold`). Thử: dựng composition một cảnh rồi seek `window.__timelines.main` và chụp khung.

## Cảnh `question` / `slam` / `source`: biến thể hiển thị (`variant`)
Cùng cơ chế `SCENE_VARIANTS` (bảng trong `build_long.py`) + nhánh một dòng đầu `B.<type>` trong casewide.js; mặc định legacy không đổi byte
(`plain` / `punch` / `card`). Khoá ép cả video: `question_variant`, `slam_variant`, `source_variant`. Màu theo biến look (`--red/--paper/--ink/--dim`;
chữ trên nền `--red` chọn trắng/tối theo độ sáng để look sulfur không mất chữ).
- question: `search` (gõ vào ô tìm kiếm, con trỏ nhấp nháy), `dossier` (phiếu thẩm vấn + dấu CHƯA CÓ LỜI ĐÁP), `ghost` (chữ đè nền mờ, "?" nét lớn).
- slam: `ink` (con dấu đóng xuống giấy, lún mực), `news` (tít báo cắt từng chữ), `banner` (băng đỏ nghiêng, chữ đập lên). `fx` ghi tay khác `punch` vẫn dùng `SLAM[fx]`, build không gán variant.
- source: `scan` (trang quét, thanh sáng lia tới dòng trích), `circle` (bút đỏ khoanh đoạn trích), `redact` (bôi đen quanh, đoạn trích lộ ra).
Bẫy đã gặp: phần tử chữ phải `position:absolute` (nếu không, `top/left` bị bỏ qua); thanh sáng/vòng khoanh gắn làm CON của span trích để bám đúng dòng,
KHÔNG đo toạ độ lúc dựng (font chưa nạp); span trích xuống dòng thì vòng khoanh lệch, nên đặt nó `display:block; width:fit-content; max-width:74%`;
bộ lọc `feDisplacementMap` dùng cho nét mực phải tĩnh (seed cố định); chữ dài một dòng được tách đôi (`qLines`) để cỡ chữ đủ lớn cho điện thoại.
Xem thử: dựng composition nhiều cảnh bằng `build_long.HTML`, seek `window.__timelines.main` và chụp khung cuối từng kiểu ở vài look (classic, sulfur, steel).

## Cảnh `quote`, `chapter`, `kinetic`: biến thể hiển thị (`variant`)
Cùng cơ chế `SCENE_VARIANTS` (xem myth): `variant` ghi tay > `spec[quote_variant|chapter_variant|kinetic_variant]` > Long legacy = kiểu cũ > Long mới xoay vòng
(kiểu cũ nằm trong vòng xoay nên khoảng 1/3-1/4 cảnh vẫn là kiểu cũ). Mặc định kiểu cũ giữ nguyên byte (`type` / `card` / `beat`). Chỉ ghi các giá trị đã có dữ liệu, mọi vị trí tính từ chỉ số.
- `quote`: `press` (trang báo/thư cũ, gạch chân từng từ theo `at`/`typeDur`), `soft` (bật `quoteKinetic`, hiện mờ cả câu), `plain` (chữ serif lớn, vạch đỏ bên trái, hiện theo từ), `radio` (bật `radio`: sóng âm + nhãn "GIỌNG ĐỌC MINH HỌA"). `radio` KHÔNG vào vòng xoay: nhãn chỉ đúng với câu `{"q":1}` (giọng trích lọc radio), nên chỉ ghi tay.
- `chapter`: `leader` (đếm lùi phim 16mm 3-2-1 quét kim rồi số chương, tiêu đề bên phải đúng `titleAt`), `dossier` (bìa hồ sơ, nhãn tiêu đề, dấu đóng "CHƯƠNG n"), `classic` (bật cờ `classic`, chỉ ghi tay; có tác dụng ở theme shanghai). Theme shanghai và look collage giữ thẻ riêng, bỏ qua `leader`/`dossier`. Số chương và tiêu đề luôn hiện (nhãn `CHƯƠNG n` có sẵn ngay cả khi số đang đếm lùi).
- `kinetic`: `ink` (chữ viết tay Itim, viền chạy theo nét + quét trái sang phải rồi tô; dòng `acc` có nét gạch tay), `cutout` (mỗi từ một mẩu giấy cắt, phông/nền/góc xen kẽ, bật theo `at` + 0.07 s/từ). Bỏ qua `fx`/`lay` của từng dòng.
- Bẫy: `clip-path` cắt cả `box-shadow` ngoài và `outline` (mẩu giấy tối cần viền thì dùng `inset` shadow); SVG presentation attribute không hiểu `var(--x)` (đặt qua `style.stroke`); không đo chiều rộng chữ khi font chưa nạp (ước lượng `ký tự x cỡ x hệ số`, `underline` dùng 0.47 cho Itim).
- Xem thử: dựng composition từ `build_long.HTML` + `CASE` rồi `__timelines.main.pause(t); 0` (nhớ `; 0`, trả về timeline làm treo trình duyệt khi serialize) bằng Playwright msedge.

## Short CL/MIM/CK: biến thể hiển thị (`variant`, #885 đợt 1)
Engine Short (`casefile.js`, khung 1080x1920) có bảng `SV` + một dòng điều phối đầu `B.counter/date/slam/kinetic`; chọn ở `motion/stier/variants.py` (`apply_short_variants`, gọi trong `build.plan()`).
Ưu tiên: `variant` ghi tay > khoá spec `<type>_variant` > Short cũ (slug trong `data/stier/_legacy_shorts.json`) giữ kiểu cũ, không đổi byte > Short mới băm slug + xoay vòng. Bộ biến thể: counter stack/ring/odometer, date tearcal/postmark/typed,
slam glitch/slice/zoom/outline/ink/banner, kinetic wordstack/ticker/karaoke (xem README stier). Thêm biến thể: `SV.<type>.<tên>` trong casefile.js + thêm tên vào `SHORT_VARIANTS` + thêm guard nếu cảnh nào không hợp.
Bẫy: nội dung chỉ trong y 200..1440 (kicker ở trên, phụ đề từ 1478); `--paper` của theme tối (MIM/CK) là nền tối nên mực dấu không dùng `multiply` (`inkOf/blendOf`), chữ trên nền `--red` chọn trắng/tối (`onRedS`);
`kinetic` cũ có `size` riêng thì kẹp theo `fsz` (tránh tràn mép); cảnh mở giữ kiểu cũ vì khung 0 là thumbnail.
Xem thử: `python motion/stier/variant_preview.py <thư mục> [--theme mim]` (khung cuối từng biến thể + `all.jpg`). Bẫy harness: `evaluate` KHÔNG được trả về timeline GSAP (crash renderer), và phải seek `tl.time(t, false)` (không suppressEvents) thì `onUpdate` của bộ đếm mới chạy.
Đợt 2 (#885): `photo` polaroid/halfsplit/stampcrop, `chart` race/lollipop (bars) + area (line), `ledger` receipt, `cards3d` versus (đúng 2 thẻ), `timeline` zigzag/bigyear. Bộ chọn lọc theo `variants._fits` (từng biến thể tự khai điều kiện hợp cảnh).
Bẫy: chart race/lollipop dùng lớp `chtitle/chunit/chnote` của theme CK/MIM (theme `case` không có CSS biểu đồ, build đã chặn chart ở CL); `area` gọi lại `B.chart` rồi chèn vùng tô lên đầu scene; mốc trong dữ liệu mẫu của `variant_preview` tính từ đầu cảnh và được dịch đệ quy.

## Chỉ ghi tay, không vào vòng xoay (#901, học từ doorlessai/explainer-video, MIT, viết lại)

Một số kỹ thuật là tuỳ chọn trên cảnh sẵn có, KHÔNG thêm vào `*_VARIANTS` (thêm vào tuple đổi chỉ số băm, làm Long đang dở đổi kiểu):
- `bars` `"variant": "gap"` (`BRV.gap`): hai đường cùng mốc `base` (mặc định 100) rồi tách; `items` đúng 2 mục `{k, v, at, acc}`, `yearA/yearB` nhãn trục. Hợp CK: lương vs giá, lãi kép.
- `map` tuỳ chọn `arrows` (đầu mũi tên bám tiếp tuyến), `packets` (chấm sáng có đuôi chạy dọc tuyến sau khi vẽ xong, tween tiến trình + `getPointAtLength`, tất định), `clock: [{at, text}]` (bộ đếm mốc khoá trên màn). Toạ độ/mốc phải có nguồn; không có số đo thì gắn nhãn minh hoạ.
Xem thử: `python tools/casewide_showreel.py --only bars,map`. Khoá mới phải vào `scene_params.SCENE_KEYS`.
- `photo` tuỳ chọn `draw` (đóng băng rồi vẽ đè, `scene_kit.mark_*`): `circle {x,y,r,ry?,label?}`, `arrow {from,to,bend?,label?}`, `dim {others, x?,y?,r?}` (không có x,y,r thì chừa sáng các circle/number), `label {x,y,text}`, `ruler {from,to,text}`, `number {n,x,y,label?}`; nét nào cũng có `at`. Toạ độ 0..1 theo ẢNH, `r` theo bề rộng ảnh. Máy chạy tới mốc nét đầu rồi đứng; điểm bị cắt khỏi khung thì engine báo lỗi. Không đi cùng `kin`, triptych, parallax. Cảnh được dài tới 12 s và không bị tự tách. Chỉ khoanh người thật khi nguồn ghi rõ vị trí.
- `question` `"variant": "guess"` (`scene_kit.guess`): `options` 2-4, `answer` đếm từ 0, `count` nhịp 2-5 (mặc định 3), `answerAt` mốc lật, `countAt?`. Không có `answerAt` thì phải có cảnh guess sau trong cùng chương (cùng text, options, answer) lật đáp án. visual_mix tính là đồ hoạ (`quiz`), không phải thẻ chữ.
- `map`: nhãn nước tự lùi mờ khi bật `arrows`/`packets` và tuyến bắt đầu chạy (tránh tuyến đè chữ).
- `org` tuỳ chọn `packets`: chấm sáng chạy dọc các đường nối (`flowDots`, dùng chung với map).
- `s.punch` (mốc nhịp, giây, trên photo/slam/kinetic/counter/quote): `camPunch` đẩy nhanh vào đúng nhịp rồi hạ cánh mềm + rung nhỏ. Mặc định tắt; ảnh mạnh thì để yên (dao-dien-hinh-anh 1.2).
- Cảnh mới `explode` (Long casewide.js và Short casefile.js, SVG 2.5D, không three.js): `layers: [{t, s?, at, acc?}]` từ trên xuống, `explodeAt`. Hợp cấu tạo/gói phí nhiều tầng. Short xem thử: `python motion/stier/variant_preview.py <thư mục>`.
- hf_qa: cảnh báo `text_collision` (chữ chồng chữ > 32% hộp nhỏ hơn) và `frozen_scene` (khung giữa và cuối y hệt) gắn `advisory`: không bao giờ thành lỗi ở `--strict`.

## Đồ hoạ kể chuyện ghi tay: `ruler`, `flow`, `lanes` (casewide.js, Long)

Mặc định không ai chèn; viết bằng `scene_kit` trong `gen_scenes.py`. `visual_mix` tính là đồ hoạ dữ liệu; được giữ tới 20 s, không autosplit (đừng đặt `bg`/`vid` chỉ để trang trí: nền đã đủ). Xem thử: `python tools/casewide_showreel.py --only ruler`.

- `ruler(steps, unit, direction, title, note, dim)`: con số không hình dung nổi. `steps` 2-7 bậc `(tên, v, at)` hoặc `{t, v, at, s?, img?, shape?}` (circle/square/rod/cell/virus/atom); `"in"` = v nhỏ dần (lao vào), `"out"` = lớn dần (lùi ra). Bậc trước luôn đứng bên trái làm thước, đúng tỉ lệ; `dim="area"` khi vẽ số tiền thành ô. Cách nhau ít nhất ~2 s để máy kịp đi. Số phải có nguồn; hình khối là minh hoạ thì ghi ở `note`.
- `flow(source, out, unit, title, note)`: một khoản tiền tách nhánh. `source` = `(tên, số, at)`, `out` 2-6 nhánh `(tên, số, at)` hoặc `{t, v, at, acc?, s?}`; tổng nhánh phải bằng nguồn (sai thì kit, `scene_params` và engine đều báo lỗi). Dải dưới 10 px được vẽ 10 px và có ghi chú; số luôn ghi ở đầu nhánh. `acc` cho đúng một nhánh cần nổi.
- `lanes(clock, a, b, title, breaks, meet_at, meet_x, meet_text)`: "cùng lúc đó". `clock` = `(từ, đến)`, mỗi tuyến `(tên, [(mốc, chữ, at)])` 1-4 sự kiện; mốc `"1955"`, `"3/1955"`, `"28/3/1955"`. Trục đúng tỉ lệ thời gian, đoạn trống dài thì `breaks` (có dấu ngắt). Một kim đồng hồ kéo hai tuyến theo lời; `meet_at` là lúc chụm lại, không sự kiện nào được nằm sau điểm gặp. Chữ mỗi sự kiện ngắn (tối đa hai dòng, mỗi dòng ~16 ký tự).

## Cảnh canvas nhận dữ liệu: `canvas` (casewide.js, Long, chỉ khổ ngang)

`K.canvas(canh, data, at=..., img=...)`, dài 4–19,6 s. Mã và README từng cảnh ở `creator_v2/motion/hf/assets/engine/canh/<tên>/`; `data/*.json` ở đó chỉ là mẫu thử, số liệu và câu chữ phải soát nguồn lại.

- `ck-to-tien-cat-phan-v1`: một tổng tiền bị cắt dần đúng tỉ lệ diện tích; tổng các phần lệch quá 0,2% là lỗi. Ví dụ tự đặt phải có `gia_dinh`. `factcheck_lint` bỏ qua cả cảnh khi có `gia_dinh`, nên tự đối chiếu thuế suất và mức đóng.
- `cl-ho-so-duoi-den-v1`: hồ sơ một nhân vật dưới quầng đèn; bắt buộc `img` (khoá ảnh của topic), chỉnh `chi_tiet` x/y/r theo từng ảnh.
- `mim-ban-ve-tu-sang-v1`: tín hiệu đi qua từng khối, một nhánh có thể tắc (`tac`).

Mốc trong `data` khác `ruler`/`flow`: **số là giây tính từ đầu cảnh**, `[dòng, "từ"]` mới neo theo lời. Node render phải có bản mã chứa cảnh này trước khi dựng.

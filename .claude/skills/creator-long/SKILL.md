---
name: creator-long
description: "Làm Long cho CL / MIM / CK từ kịch bản đã duyệt đến video hẹn giờ: thứ tự lệnh (b-roll, ảnh stock, cảnh, html, render, final), bẫy đã gặp (12/12/2026), mẫu brief cho agent 'chuẩn bị Long đến hết cảnh', đóng gói và hẹn giờ, chạy nhiều máy (máy chính, máy C, Mint, Mac QA). Dùng khi dựng, sửa lỗi hoặc giao việc dựng một Long CL/MIM/CK. BUD/FS dùng skill long-video."
---

> Phạm vi: kênh MIM, CK, CL (code ở creator_v2/).

# Long CL / MIM / CK: từ kịch bản duyệt đến hẹn giờ

Đây là kiến thức tra cứu, không phải luật mới. Luật và cổng nằm ở `creator_v2/CLAUDE.md`; skill `long-video` lo BUD/FS.
Lời Long (trước bước 1): `creator_v2/docs/pm/viet-loi-long.md`; mẫu brief dưới đây chỉ cho khâu cảnh, không phải brief người viết lời.

Kinh nghiệm kể chuyện từ video đối thủ (18/12/2026, chỉ để tham khảo, không phải luật): xem mục "Năm bài học kể chuyện" trong `creator_v2/docs/pm/viet-loi-long.md`.
Người viết lời (kinh nghiệm 15/12): agy Gemini trước. agy trả 429 "Individual quota reached" thì hạn mức tính cho cả tài khoản, đổi model Gemini không giúp. Phương án kế: Gemini web qua `scripts/gemini_chat.py`, hoặc GPT qua `codex exec --skip-git-repo-check -m gpt-6-luna -s read-only --output-last-message <file> -` với brief đưa qua stdin (prompt nhiều dòng truyền làm đối số sẽ tới nơi là rỗng; model mặc định gpt-6.1-terra bị tài khoản ChatGPT từ chối nên luôn ghi `-m`). Từ 16/12/2026 (chủ kênh duyệt) Claude Sonnet qua subagent là người viết dự phòng sau agy máy chính và agy máy thứ hai, trước GPT: dùng mẫu `docs/prompts/viet_loi/claude_viet_loi.md` (viết, trau chuốt, bổ sung), Opus chỉ điều phối và duyệt; thứ tự đầy đủ ở `viet-loi-long.md`. Hạn mức hồi lại, nên thử agy bằng một dòng trước khi giao việc cho người viết.
Mọi lệnh chạy từ `creator_v2/`. `<t>` là tên topic (`data/long/<t>/`, `output/long/<t>/`).

## 1. Thứ tự lệnh

Đầu vào: `script.md`, `voice.wav` + `timing.json` đã có, `director.md` nếu đã có lượt đạo diễn (`docs/pm/dao-dien-hinh-anh.md`).

0. Hình từ kho chung (tuỳ chọn, trước khi gọi ảnh AI hay stock): `python scripts/asset_pick.py <t>` in ứng viên theo từng cảnh (chỉ đề xuất, không gắn); chọn xong dùng `assets.py shared-pull` rồi `assets.py place`.
1. B-roll: `python motion/long/broll_search.py <t> --pools` (gom query từ `_Q` trong `gen_scenes.py`).
2. Cảnh: `python data/long/<t>/gen_scenes.py` (ghi `chNN.json` + `spec.json`).
3. Tải clip: `python scripts/fetch_broll.py <t>`. Script này ghi lại `broll/index.json` chỉ còn id đã chọn, nên chạy trước bước 2 sẽ làm hồ rỗng.
4. Soát: `python data/long/<t>/gen_scenes.py --audit`.
5. Ảnh stock: `python scripts/fetch_stock_imgs.py <t>` tải mọi `EXT:pexels:<id>` / `EXT:pixabay:<id>` trong `spec.imgs` còn thiếu về `output/long/<t>/img/<key>.jpg` + `.json`. Phải xong trước `html`, không thì lỗi "chưa có <key>.jpg". Khoá lấy từ biến môi trường, không in ra.
6. Thay clip xấu: ghi id vào `data/long/<t>/ban.txt`, chạy lại cả chuỗi 1-4 (không chạy lẻ).
7. Tờ soát: `python motion/long/clip_sheet.py <t>` và `python motion/long/img_sheet.py <t>`, xem ảnh tờ, rồi thêm `--ok`. Đổi cảnh là dấu `--ok` cũ hết hiệu lực: chạy lại cả hai trước khi render.
7b. Hỏi trước (chỉ đọc, chạy được trước `takes`): `python motion/long/build_long.py <t> check [--json]` gom mọi lỗi cổng vào một bảng (CHẶN/CẢNH BÁO, bước, nguồn, lời). `render` cũng in bản rút gọn của bảng này (chỉ các dòng CHẶN; `check --for-render`, chạy ở tiến trình con, tối đa 120 giây, tắt bằng `LONG_PRECHECK=0`) trước khi dựng, không chặn thêm gì.
7c. Phát âm dùng chung (tuỳ chọn, #987): `python scripts/say_suggest.py <t>` (chỉ đọc, chạy trước `takes`) in từ trong lời đã có trong `data/say_lexicon.json` và từ lạ (chữ Latin, viết tắt, số kèm đơn vị) chưa có cách đọc. Thêm `"say_shared": true` vào spec.json thì từ điển chung áp trước, `say` riêng của topic luôn thắng; không có khoá này thì lời và khoá giọng giữ y như cũ (đổi lời là phải đọc lại giọng). Trước khi bật, đọc nhóm (a) của `say_suggest.py`: đó là đúng những chữ sẽ bị thay. Từ điển chỉ nhận chữ không thể là chữ Việt (công cụ dựng lọc "ma", "san", số trần, khoá nhiều chữ; mục thêm tay ghi `"manual": true`). Dựng lại từ điển: `python scripts/say_lexicon_build.py [--write] [--conflicts]`; đổi từ điển là đổi lời của topic đang bật cờ ở những chữ liên quan (các câu đó phải đọc lại), nên chỉ dựng lại khi không còn Long bật cờ nào làm dở. Đọc bản theo nhu cầu (tuỳ chọn): `takes 1` → `stt_takes.py` → `takes 3 --weak-only` → `stt_takes.py` → `pick`; không cờ thì `takes 3` đọc đủ như cũ.
7d. Tên nước ngoài bị đọc rời từng chữ cái (24/12: "Phrăng", "Xtê", "Phlo" ở 5 Long CL đã hẹn lịch): âm tiết không có trong tiếng Việt thì giọng đọc đánh vần. `takes` in cảnh báo; soi riêng bằng `python scripts/say_spellcheck.py <t>`. Sửa bằng âm tiết đọc được: "Phờ-răng", "Sờ-tiu". Soi `say` và lời trong spec, không chỉ `takes.json` (file này có thể chỉ còn vài câu của lượt thu lại).
7e. Bản giọng (chủ kênh nghe mẫu và chọn 25/12 cho CL và CK; MIM chờ nghe mẫu Thanh Bình): Long mới ghi `"tts_engine": "vieneu-3.9.1-fp32"` vào spec.json trước `takes`; giọng của kênh giữ tên cũ. Long đang dở (đã có `tts/`) không thêm khoá này: đổi khoá là đọc lại cả bài. Máy dựng cài một lần: `python tools/tts_engine.py cai vieneu-3.9.1-fp32` (từ gốc repo). Bản này đọc chậm hơn bản cũ, nên chạy `takes 1`, `stt_wrap`, `takes 3 --weak-only`, `stt_wrap`, `pick`, `tts`. Viết tắt đọc sai thì thêm vào `say` của spec; "NĐ-CP" viết sẵn thành chữ.
7e. Thay một Long đang hẹn lịch bằng bản sửa (chỉ khi chủ kênh đã duyệt đúng Long đó): spec thêm `youtube.rev: "r2"`, đổi `titles[0]` (YouTube còn giữ bản cũ nên trùng tiêu đề bị từ chối) → `render --allow-published` → QA → `python scripts/unschedule.py --channel <CH> --slug long-<t>` (chạy khô, rồi `--apply`) → đổi tên `pub/result.json` cũ → `publish_long.py` đúng giờ cũ → chỉ A/B, dự đoán và lưu kho sang video mới. Thiếu `rev` thì lệnh đăng trả về video cũ mà không báo lỗi.
8. `python motion/long/build_long.py <t> html` cho CẢ topic (không `html chNN`: cổng `spec.imgs` chỉ thấy chương đã xử lý nên báo sai "ảnh không cảnh nào dùng").
   - Soi đồ hoạ trước khi xếp render: `python tools/lead/snap_scenes.py <t>` (~3 phút) rồi nhìn `output/long/<t>/snap/sheet_N.jpg`. 19–20/12 cách này bắt được chữ tối trên thẻ tối, 29/37 cột không có số, thẻ redact che đen suốt cảnh, nhãn chồng nhau: cổng tự động và lưới khung sau render đều bỏ sót. Dòng thời gian: mốc `at` phải tăng dần và khớp chỗ lời nhắc tới mốc ấy.
   - Sửa engine `casewide.js` thì cảnh cũ có đổi hình không: `python tools/scene_regress.py check` (khung vàng từng loại cảnh, xem `.claude/skills/motion-scene-dev/SKILL.md`); lệnh chạy tay, không thay việc nhìn tờ ảnh của Long.
9. Kiểm mức nhạc: xem `output/long/<t>/chNN/music_level.json` sau `html`. Nhạc thấp hơn giọng khoảng 21 dB trở lên thì `final` báo lỗi; nâng gain cue của chương đó trong bảng BGM ở `gen_scenes.py`, chạy lại từ bước 2 và `html`.
10. `build_long.py <t> render` rồi `build_long.py <t> verify [--json]` (chỉ đọc; chương KHỚP/CŨ/THIẾU/KHÔNG KIỂM ĐƯỢC; mã thoát 3 khi chỉ có chương không kiểm được; CHẠY Ở MÁY ĐÃ DỰNG: khoá băm cả byte file engine nên chương dựng ở node Linux lệch khoá ở máy Windows; `sync_topic_to_node.py <t> --pull --verify` chạy cùng phép này, `tools/lead/state.py --key-check` dùng cho bảng tiến độ) rồi `build_long.py <t> final`. Sửa audio hay cảnh của một chương sau khi render thì chương đó mất hiệu lực: `render chNN` lại rồi `final`.
11. QA: xem khung hình thật; Sau `final`, `qa_tech.py` tự quét trên máy dựng (đen, màn trống, đứng hình giữa chương, lặng tiếng; chỉ cảnh báo) và ghi `output/long/<t>/qa_tech.json` + tờ khung hình `qa_tech_sheet.jpg` cho các đoạn nghi vấn; tắt bằng `final --no-qa-tech` hoặc `LONG_QA_TECH=0`; chạy tay `python motion/long/qa_tech.py <t>`, hiệu chỉnh Long cũ `qa_tech.py --file <mp4> [--topic <t>] [--out <dir>]`. `publish_long.py` in tóm tắt và cảnh báo (không từ chối). Kiểm lại trên Mac vẫn dùng được: `python tools/ops/qa_on_mac.py <t>` (thêm LUFS). Khoảng 9 s đen ở cuối cùng là chỗ màn hình kết, không phải lỗi (qa_tech đã chừa).
12. Đóng gói và hẹn giờ: mục 4. Trước khi đăng thật: `python motion/long/publish_long.py <t> <KÊNH> <giờ> --check` (không API, không ghi) in "SẴN SÀNG ĐĂNG" hoặc danh sách còn thiếu.

## 2. Bẫy đã gặp (12/12/2026)

Cảnh và clip
- Số trên màn hình viết `≈`, không dùng `~` (`check_scene_durations` báo lỗi).
- Callout bằng chứng: phần tử thứ hai hiện trong vòng 1,0 s sau phần tử đầu.
- Cảnh dài từ 2,5 s trở lên, tính 4,4 từ/giây. Một ảnh dùng quá 6 lần là lỗi.
- Sau khi có thời gian TTS thật (`timing.json`), cảnh dưới 2,5 s làm `gen_scenes.py` báo lỗi: số từ/giây thật có thể khác 4,4, nên cảnh vừa đủ lúc viết có thể ngắn đi. Cách sửa là gộp hoặc dời các mốc `sp` trong `gen_scenes.py` cho hai cảnh sát nhau thành một, hoặc kéo mốc sang cảnh kế; đừng nới lỏng ngưỡng. Chạy lại `--audit` sau khi sửa.
- Clip HDR (`arib-std-b67`, `bt2020`) làm `html` lỗi: đổi sang bt709 bằng ffmpeg `zscale` + `tonemap`, hoặc thêm vào `ban.txt`.
- Clip gần đen: `clip_sheet.py` (và `html`) báo "clip gần đen", `final` sẽ bị `blackdetect` bắt. Hai cách: thay clip (id vào `ban.txt`, chạy lại cả chuỗi 1-4), hoặc nếu cảnh tối là chủ ý (đêm, hầm, lò) và đã xem tay thì ghi `"dark_ok": ["<id>"]` trong `data/long/<t>/spec.json`. Chỉ ghi `dark_ok` cho clip đã nhìn, không ghi cả lố cho qua.
- CK: không logo, biển hiệu, linh vật, tên công ty trong clip và ảnh (áo in logo, quầy chuỗi cửa hàng, cốc có thương hiệu). Tiền nước ngoài không logo thì dùng được (chuyện quan trọng hơn đạo cụ đúng chữ).

Nguồn ảnh
- API Commons trả 429: thử lại có lùi dần. File SVG nhỏ cần ảnh thu nhỏ dạng raster (đã sửa ở bản dựng stier, PR #748).

Trước khi dựng từ xa
- `plan.md` của Long mới phải có đủ 5 dòng (`dạng`, `khuôn`, `cụm cầu`, `lăng kính`, `bằng chứng cầu`) trước khi `build_long.py <t> render`; cổng này chạy cả trên máy dựng từ xa (C, Mint), nên thiếu dòng thì cả lượt đồng bộ và xếp hàng uổng. Chạy `python motion/long/plan_fields.py <t>` ở máy chính trước khi đẩy topic sang máy khác (mã thoát 1 nếu thiếu), rồi mới `sync_topic_to_node.py`. Các dòng viết dạng `- **dạng:** ...` cũng được; dòng thêm khác (ví dụ `nhãn: S` hay `B`) cổng bỏ qua.

Dựng nhiều chương
- Dựng lại một chương có thể làm chương khác mất hiệu lực, vì nó đổi tài sản dùng chung mà khoá của chương kia băm vào. Trước `final`, kiểm mọi chương bằng `chapter_problems`, đừng chỉ chương vừa sửa.
- Cổng đa dạng nhạc ở `final` báo lặp bản nhạc (thường do Long cùng kênh dựng song song): `final` tự bỏ các ô `bgm_picks.json` có bài bị nêu, chọn lại bằng `resolve_bgm`, chạy lại `html` chương đó để trộn tiếng (không render lại hình), audit lại, tối đa 3 lượt, và in `bài cũ -> bài mới`. Lặp `look` thì vẫn dừng: sửa tay như trước (xoá khoá bị nêu hoặc chọn bài khác trong `bgm_picks.json`, chạy lại `final`). Cạn bài hợp lệ trong thư viện thì `resolve_bgm`/`repick_bgm` tự soạn nhạc bằng `bgm/gen.py` (pick `gen:<mood>:<chủ đề>:<ô>`, seed tất định nên chạy lại giữ nguyên, video khác ra bài khác; in một dòng `soạn nhạc mới`); chạy được cả trên máy không có `output/music`. Thư viện còn bài hợp lệ thì vẫn ưu tiên thư viện. Không dùng `--allow-repeat` để qua cổng.

Đăng
- `motion/long/publish_long.py` từ chối khi `output/ops/predictions.jsonl` chưa có dòng dự đoán của topic (mẫu: một dòng hiện có; khoá `topic`, `channel`, `made`, `check`, `pred.views_7d`). Upload xong thêm `video_id` vào dòng đó.
- A/B Studio (`python -m webauto studio abtest ...`) lỗi ngay sau upload vì nút bị ẩn khi video còn xử lý: chạy lại sau 30-60 phút.
- Bước `jobs.py` có tiêu đề trong ngoặc kép: chạy từ bash, không từ Windows PowerShell 5.1 (ngoặc kép bị tách).
- Cảnh điểm nhấn #258 (`woodcut`, `film16`, `blueprint`, `pencil`, `oneline`, `papercut`): chỉ khi spec ghi tên. Gợi ý (không phải luật, `html` chỉ cảnh báo): khoảng 3 mỗi Long, không liền nhau. Theo kênh: CL `woodcut`/`film16`, MIM `blueprint`/`pencil`, CK `oneline`; mẫu tĩnh `motion/long/style_demo.py`.

Short
- Spec CK cần `sources`; gói từ chối dòng "Nguồn:" rỗng.
- Sửa spec xong thì `touch` `final.mp4` (luật mtime).
- Short công khai hơn 24 h mà gần 0 view là chưa được phân phối: đừng lặp cùng đề tài trên một kênh trong vòng một tuần.
- Bảng phong cách `data/style_sheets/` (tạo bằng `scripts/style_sheet.py`) cấp biến cho Shorts lab: `shorts_lab.py add --style-sheet`.

## 2b. Hình và âm thanh của Long: ghi chú từ đợt nghiên cứu v5 (12/2026)

Là điều để cân nhắc khi viết `director.md` và cảnh, không phải luật hay cổng; nguồn: `docs/research/viral-2026-12/dot2/de-xuat-v5.md`, và sổ tay `docs/pm/dao-dien-hinh-anh.md` (2.6, 7, 9.6). Đạo diễn quyết theo từng nội dung, không theo tỉ lệ.
- Hỏi ở lượt đạo diễn: cảnh này là **vật làm việc** (cơ chế, bằng chứng, con số đang hiện ra) hay **không khí cộng chữ**? Với MIM/CK, một biểu đồ một ý, vẽ dần theo lời, giữ đủ lâu để đọc. Cảnh nào vẽ dần được: skill `motion-library`, mục "Vẽ cơ chế".
- Cold open dựng từ **bằng chứng chính của đề** khi có (tài liệu gốc, bản đồ, biểu đồ đầu tiên), từ nguồn rõ bản quyền: Commons, OSM, PD, kho đã có; không CCTV, hãng thông tấn, ảnh vệ tinh có bản quyền, mặt tiền thương hiệu.
- Một dòng **grade chung** của video ở đầu `director.md` (màu, hạt, tương phản) khi nguồn hình lệch nhau.
- Nhãn nguồn nhỏ dưới biểu đồ và ảnh tư liệu: dùng `srcnote` / `credit`; ta có nguồn thật.
- **Callback cảnh mở (CL, thử ở khoảng 50%):** dùng lại đúng ảnh hoặc clip của cold open (cùng khoá, không cần nguồn mới), lần này có một chi tiết mới người xem chưa thấy hoặc chưa hiểu; ghi ở ô Motif của chương giữa bài. Không có chi tiết mới thì đừng quay lại. Lời kể của đoạn ấy do người viết lời quyết (`viet-loi-long.md`); hình chỉ đi theo.
- Âm thanh giữ như hiện nay (-14 LUFS, nhạc thấp hơn giọng khoảng 16 dB). Muốn so với video ngoài thì đo tay 150 giây đầu bằng `ffmpeg` (`ebur128`, `silencedetect`); đó là đồng hồ tham chiếu, không có ngưỡng đạt.
- Ghi chú kiểm (chưa làm): trong kho, bản đồ, cột, đồng hồ đếm, sổ, trục thời gian, lưới ô và chấm người đã vẽ dần theo mốc `at`; mấy cảnh nến, thác tiền, lưới nhiệt chỉ bật khi theme `chart`. Chưa có dự án nào bật chúng trên MIM/CK; nếu cần, đó là việc `motion-scene-dev`.
- Cảnh "vật thể chuyển động" (tờ giấy/cửa sổ trong không gian nhẹ, chữ nhấn đúng chữ nói) cho MIM, CL: hướng thử, chưa làm; thử trên một chương bằng `desk`/`zoom`/`escape` trước.

### Showreel casewide và danh mục biến thể (#876)

Trước khi viết `director.md` và `gen_scenes`, mở showreel: `python tools/casewide_showreel.py` (từ `creator_v2/`) sinh `output/showreel/showreel.jpg` + `showreel.md` (type x biến thể, tham số chính, dùng khi); `--only <type,...>`, `--look <tên>`, `--list` (danh mục). `python tools/casewide_showreel.py --recent <CL|MIM|CK>` in type và biến thể kênh chưa dùng trong ~10 Long gần nhất (chỉ in, không chặn). Biến thể: timeline rail/circle/wave/vertical/film/zoom/calendar; myth strike/split/stamp/tear/shatter; ledger book/receipt/register/notebook; bars columns/race/pictograph/versus; counter classic/flap/gauge/receipt; date reel/tearcal/postmark/typed; question plain/search/dossier/ghost; slam punch/ink/news/banner; source card/scan/circle/redact. Ép: `variant` trong cảnh, hoặc `spec.<type>_variant` cả video (ghi tay thắng tự xoay; kiểu đầu là kiểu cũ của Long legacy). Thêm biến thể mới: thêm vào `SCENE_VARIANTS` rồi một dòng mô tả vào `WHEN` của tool.

### Cảnh `timeline`: biến thể `variant`

Cùng dữ liệu `items:[{year,text,at,color?}]`, `title?`; chỉ đổi cách vẽ. `variant`: `rail` (trục ngang, kiểu cũ), `circle` (mặt đồng hồ, kim + cung chạy tới từng mốc), `wave` (đường sóng, mốc ở đỉnh/đáy), `vertical` (trục dọc, máy trượt xuống), `film` (dải phim, mỗi mốc một khung), `calendar` (tờ lịch bóc từng tờ), `zoom` (năm cỡ lớn đổi số giữa các mốc). Cảnh ghi tay `variant` thắng; `spec.timeline_variant` áp cho cả video; không ghi thì Long cũ (`_legacy_topics.json`) giữ `rail`, Long mới chọn theo băm topic và xoay vòng giữa các cảnh timeline trong video (`build_long.apply_timeline_variants`). Với `circle` nên ≤ 8 mốc, `wave` ≤ 7.

### Cảnh `ledger` và `bars`: biến thể `variant` (#876)

Cùng dữ liệu, chỉ đổi cách vẽ; màu theo biến look (`--paper --red --gold --ink`). `ledger` (`rows:[{k,v,at}]`, `total`, `title`): `book` (sổ cũ), `receipt` (hoá đơn cuộn, dòng tổng đóng dấu viền), `register` (băng in + màn hình máy tính tiền cộng dồn, số tổng nhảy; nếu các dòng cộng không ra tổng thì màn hình chỉ hiện từng giá trị nhập), `notebook` (sổ tay kẻ dòng, dòng viết từ trái sang, tổng khoanh tròn bằng nét tay). `bars` (`items:[{k,v,lbl?,at,acc?}]`, `max`, `unit`): `columns` (cột dọc cũ), `race` (thanh ngang chạy đua, số ở mũi thanh), `pictograph` (cột đồng xu xếp chồng, `icon:"block"` cho khối; mỗi ô là một bước tròn, nhãn vẫn ghi số thật), `versus` (đúng 2 mục: hai cột to + vạch đứt + "gấp N lần"; không đủ 2 mục thì giữ cột cũ). Ghi tay `variant` thắng; `spec.ledger_variant` / `spec.bars_variant` áp cả video; Long cũ giữ `book`/`columns`, Long mới chọn theo băm topic và xoay vòng (`build_long.SCENE_VARIANTS`).

### Chuỗi phân cảnh khi thiếu ảnh AI (#923)

Kiến thức để cân nhắc, không phải luật. Học từ đối thủ CL: khoảnh khắc đỉnh dựng bằng 4 đến 6 ảnh liên tục cùng nhân vật và bối cảnh, máy chạy chậm. Nguồn: `docs/pm/research/storyboard-va-thieu-anh-ai-2026-12-18.md`.
- Hàm dựng: `scene_kit.sequence(items, at_list, ...)` trả list cảnh `photo` (máy xen `push_in, dolly, pull_out, pan, tilt_up`, chuyển cảnh mềm, `illus="PHỎNG DỰNG"` ở mọi cảnh nên letterbox đều). Một gốc nhiều cận: `("ai02a", (x, y))` hoặc `{"img": "ai02a_c1", "src": "ai02a"}`. Mỗi cảnh mang `seq` và `identity`; cổng `visual_mix` cảnh báo khi một ảnh gốc quá 3 lượt kể cả cận (cổng ảnh lặp cũ giữ nguyên). Tờ `img_sheet` ghi tên chuỗi ở thẻ ảnh để soát mặt lệch theo chuỗi.
- Prompt chuỗi: **một nguồn AI cho cả chuỗi** (trộn nguồn thì mặt đổi); dùng nguyên văn một khối neo (tuổi, áo, tóc, bối cảnh, ánh sáng, phong cách) ở mọi ảnh. Ưu tiên khung không cần mặt: vai, tay, bóng lưng, vật thay mặt rõ; mặt rõ chỉ ở 1 đến 2 ảnh gốc, còn lại là cận cắt hoặc ảnh thật.
- Thứ tự dự phòng khi thiếu ảnh AI, chọn theo từng vai trong chuỗi: ảnh/phim PD cắt đoạn (`pdvideo` 3 đến 5 đoạn) -> một ảnh gốc nhiều cận + máy chậm -> nhiều ảnh gốc cùng một nguồn -> stock/SDXL tâm trạng (cho vai bối cảnh, vật) -> style minh hoạ #258 để đồng bộ nét. Cận phải khác khung thật sự (mắt, tay, vật, cả cảnh), không đẩy ba lần vào cùng một mặt; không lưu cận thành file khác để lách cổng, hãy khai `src`.

## 3. Mẫu brief cho agent "chuẩn bị Long đến hết cảnh"

Dán nguyên, thay phần trong `<>`. Agent dừng ở `html` đã sạch, không render, không upload.

```
Việc: chuẩn bị Long <t> (kênh <CL|MIM|CK>) đến hết bước `html`. Không render, không upload, không sửa video đã đăng.
Đọc trước: creator_v2/CLAUDE.md, .claude/skills/creator-long/SKILL.md, docs/pm/dao-dien-hinh-anh.md, data/long/<t>/director.md.
Đã có: script.md, voice.wav, timing.json, plan.md.
Làm theo thứ tự ở SKILL mục 1, bước 1-9. Clip xấu thì ban.txt rồi chạy lại cả chuỗi.
Kênh CK: không logo/biển hiệu/linh vật/tên công ty trong clip và ảnh.
Xong khi: gen_scenes --audit sạch, clip_sheet và img_sheet đã xem và --ok, `html` cả topic không lỗi, music_level.json ổn.
Báo cáo (tiếng Việt): lệnh đã chạy, lỗi gặp và cách xử lý, id clip đã cấm, ảnh còn thiếu, việc cần Lead quyết.
Ghi tiếng Việt bằng Python utf-8, kiểm lại diff sau khi ghi.
```

## 4. Đóng gói và hẹn giờ

1. Tiêu đề, thumbnail, mô tả: tham khảo skill `long-packaging` (số liệu BUD/FS, tinh thần dùng cho cả ba kênh). Quét mô tả tìm ghi chú nội bộ (`CẦN KIỂM`, `<>`, `data/long`) trước khi upload.
2. Thêm dòng dự đoán vào `output/ops/predictions.jsonl`.
3. Ghi `"approved": "<ngày> - <lời duyệt>"` vào spec (lời duyệt: quyết định đứng của chủ kênh 22/11; Long qua cổng và QA khung hình thì Lead tự hẹn lịch, không chờ chủ kênh xem).
4. `python motion/long/publish_long.py <t> <KÊNH> <publishAt ISO UTC> [--wait] [--playlist ...]`: private + `publishAt`, bước đã xong được bỏ qua khi chạy lại. Chọn giờ theo lịch kênh; xem `schedule_audit.py` và tiêu đề đã lên kênh trước khi dựng.
5. Thêm `video_id` vào dòng dự đoán; đặt A/B (mục 2) sau khi video xử lý xong.
   A/B/C thử cả tiêu đề lẫn thumbnail (chủ kênh 17/12/2026): mỗi video 3 cặp tiêu đề + thumbnail, mỗi cặp là một kiểu đã học (số, câu hỏi, trước/sau, nghịch lý...), cặp 1 = `titles[0]` + t1 (bản đang chạy). Đóng gói thì viết `titles[1..2]` cùng kiểu với t2/t3.
   Trước khi viết ba phương án, xem `python scripts/ab_log.py patterns --md --channel <KÊNH>`: đây là tư liệu tham khảo, không phải công thức. Gán kiểu tiêu đề/thumbnail (danh sách trong `data/ab_attrs.json`) lúc `ab_log.py add --attr "t1:title_kind=...,thumb_kind=..."`.
   `python -m webauto studio abtest studio_<kênh> <id> t2.jpg t3.jpg --title2 "<titles[1]>" --title3 "<titles[2]>" --go` (chế độ "Tiêu đề và hình thu nhỏ"), rồi `ab_log.py add ... --mode both`. Kết quả gom vào `docs/pm/title-patterns-<kênh>.md` để lần sau chọn kiểu thắng.
6. Sau khi kiểm upload thật: dọn file nặng vào Thùng rác (theo quy ước dọn hiện hành).

## 5. Nhiều máy

Chi tiết và lệnh đồng bộ: `docs/ops/render-node.md` (cũng có `docs/ops/mac-helper.md`).
- Máy chính (Windows): viết cảnh, TTS, xem tờ soát, QA bằng mắt, upload. Chỉ máy này có credentials.
- Máy C (Windows, máy dựng thứ hai): nhận một Long dựng trọn; mỗi lúc một việc nặng.
- Mint (Linux): dựng trọn Long CK qua `tools/ops/sync_topic_to_node.py <t>` rồi `html` / `render` / `final`, rồi `--pull` (kéo cả `captions.vi.srt` do `final` sinh; máy chính không cần dựng lại phụ đề). Chạy python trên Mint bằng `.venv/bin/python`: python3 hệ thống thiếu numpy. Không có credentials. Cũng chạy ảnh/clip đêm.
- Mac: lưu trữ và QA kỹ thuật (`qa_on_mac.py`), không dựng, không credentials.
- Sau mỗi lần merge, cập nhật checkout trên mọi máy trước khi chạy lại (cổng nhánh đòi HEAD chứa `origin/main`).

## 6. Shorts cắt từ Long

Ghi chú ngắn, vì Short cắt từ Long đi qua spec Short trong khi Long đi qua skill này. Skill `shorts-studio` là nơi nói về cách dựng Short; ở đây chỉ nhắc hai điều hay sót khi viết spec:
- `description` và `sources` của spec Short là chữ công khai: không để đường dẫn repo (`data/long/...`, `output/...`) và không chữ `factcheck` (tên file nội bộ). `enqueue` chép `sources` nguyên văn nên một dòng nội bộ sẽ lên kênh. Quét tay trước khi xếp hàng, giống bước quét mô tả Long ở mục 4.
- Mô tả Short CK phải có dòng "Nội dung giáo dục, không phải tư vấn đầu tư." (nhãn miễn trừ của kênh; `motion/stier/enqueue_ck.py` có hằng `DISCLAIMER`). Thiếu thì thêm vào `description` của spec trước khi `enqueue`.

### Viết cảnh bằng `scene_kit` thay vì chép khung gen_scenes (#876)

`motion/long/scene_kit.py` gom các hàm dựng cảnh mà mọi `gen_scenes.py` từng chép (photo, broll, kinetic, ledger, counter, date, myth, timeline, quote, source, chapter...) và thêm hàm cho loại cảnh casewide mà khung chép chưa có: pano, escape, glass, zoom, calendar, candles/race/waterfall (theme chart), 6 style #258 (`woodcut`, `papercut`, `oneline`, `film16`, `blueprint`, `pencil`), `transition_in`, và 4 cảnh chuyển từ BUD/FS: `compare`, `doc`, `stat`, `list_`. Mỗi hàm trả một dict cảnh đúng khoá engine, mốc `at` do người viết truyền vào; gen_scenes cũ giữ nguyên.

```python
import sys; sys.path.insert(0, "motion/long")
from scene_kit import photo, broll, ledger, glass, compare, stat, check
scenes = [photo("File:A.jpg", cam="push_in"), compare({"title": "Gửi"}, {"title": "Mua"}, title="HAI CÁCH"), stat(72, "NGƯỜI BỊ LỪA", suffix="%", ring=0.72)]
assert not check(scenes)   # soát khoá bằng scene_params, không cần render
```

Xem hình từng loại: `python motion/long/scene_kit_demo.py <thư mục ra>` (lưới `all.jpg`, ảnh tổng hợp, không đụng data/output). Đây là danh mục để chọn khi hợp nội dung, không phải luật.

---
name: creator-long
description: "Làm Long cho CL / MIM / CK từ kịch bản đã duyệt đến video hẹn giờ: thứ tự lệnh (b-roll, ảnh stock, cảnh, html, render, final), bẫy đã gặp (12/12/2026), mẫu brief cho agent 'chuẩn bị Long đến hết cảnh', đóng gói và hẹn giờ, chạy nhiều máy (máy chính, máy C, Mint, Mac QA). Dùng khi dựng, sửa lỗi hoặc giao việc dựng một Long CL/MIM/CK. BUD/FS dùng skill long-video."
---

# Long CL / MIM / CK: từ kịch bản duyệt đến hẹn giờ

Đây là kiến thức tra cứu, không phải luật mới. Luật và cổng nằm ở `creator_v2/CLAUDE.md`; skill `long-video` lo BUD/FS.
Lời Long (trước bước 1): `creator_v2/docs/pm/viet-loi-long.md`; mẫu brief dưới đây chỉ cho khâu cảnh, không phải brief người viết lời.
Mọi lệnh chạy từ `creator_v2/`. `<t>` là tên topic (`data/long/<t>/`, `output/long/<t>/`).

## 1. Thứ tự lệnh

Đầu vào: `script.md`, `voice.wav` + `timing.json` đã có, `director.md` nếu đã có lượt đạo diễn (`docs/pm/dao-dien-hinh-anh.md`).

1. B-roll: `python motion/long/broll_search.py <t> --pools` (gom query từ `_Q` trong `gen_scenes.py`).
2. Cảnh: `python data/long/<t>/gen_scenes.py` (ghi `chNN.json` + `spec.json`).
3. Tải clip: `python scripts/fetch_broll.py <t>`. Script này ghi lại `broll/index.json` chỉ còn id đã chọn, nên chạy trước bước 2 sẽ làm hồ rỗng.
4. Soát: `python data/long/<t>/gen_scenes.py --audit`.
5. Ảnh stock: `python scripts/fetch_stock_imgs.py <t>` tải mọi `EXT:pexels:<id>` / `EXT:pixabay:<id>` trong `spec.imgs` còn thiếu về `output/long/<t>/img/<key>.jpg` + `.json`. Phải xong trước `html`, không thì lỗi "chưa có <key>.jpg". Khoá lấy từ biến môi trường, không in ra.
6. Thay clip xấu: ghi id vào `data/long/<t>/ban.txt`, chạy lại cả chuỗi 1-4 (không chạy lẻ).
7. Tờ soát: `python motion/long/clip_sheet.py <t>` và `python motion/long/img_sheet.py <t>`, xem ảnh tờ, rồi thêm `--ok`. Đổi cảnh là dấu `--ok` cũ hết hiệu lực: chạy lại cả hai trước khi render.
8. `python motion/long/build_long.py <t> html` cho CẢ topic (không `html chNN`: cổng `spec.imgs` chỉ thấy chương đã xử lý nên báo sai "ảnh không cảnh nào dùng").
9. Kiểm mức nhạc: xem `output/long/<t>/chNN/music_level.json` sau `html`. Nhạc thấp hơn giọng khoảng 21 dB trở lên thì `final` báo lỗi; nâng gain cue của chương đó trong bảng BGM ở `gen_scenes.py`, chạy lại từ bước 2 và `html`.
10. `build_long.py <t> render` rồi `build_long.py <t> final`. Sửa audio hay cảnh của một chương sau khi render thì chương đó mất hiệu lực: `render chNN` lại rồi `final`.
11. QA: xem khung hình thật; QA kỹ thuật trên Mac: `python tools/ops/qa_on_mac.py <t>`. Khoảng 9 s đen ở cuối cùng là chỗ màn hình kết, không phải lỗi.
12. Đóng gói và hẹn giờ: mục 4.

## 2. Bẫy đã gặp (12/12/2026)

Cảnh và clip
- Số trên màn hình viết `≈`, không dùng `~` (`check_scene_durations` báo lỗi).
- Callout bằng chứng: phần tử thứ hai hiện trong vòng 1,0 s sau phần tử đầu.
- Cảnh dài từ 2,5 s trở lên, tính 4,4 từ/giây. Một ảnh dùng quá 6 lần là lỗi.
- Clip HDR (`arib-std-b67`, `bt2020`) làm `html` lỗi: đổi sang bt709 bằng ffmpeg `zscale` + `tonemap`, hoặc thêm vào `ban.txt`.
- CK: không logo, biển hiệu, linh vật, tên công ty trong clip và ảnh (áo in logo, quầy chuỗi cửa hàng, cốc có thương hiệu). Tiền nước ngoài không logo thì dùng được (chuyện quan trọng hơn đạo cụ đúng chữ).

Nguồn ảnh
- API Commons trả 429: thử lại có lùi dần. File SVG nhỏ cần ảnh thu nhỏ dạng raster (đã sửa ở bản dựng stier, PR #748).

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
3. Chủ kênh đồng ý: ghi `"approved": "<ngày> - <lời duyệt>"` vào spec.
4. `python motion/long/publish_long.py <t> <KÊNH> <publishAt ISO UTC> [--wait] [--playlist ...]`: private + `publishAt`, bước đã xong được bỏ qua khi chạy lại. Chọn giờ theo lịch kênh; xem `schedule_audit.py` và tiêu đề đã lên kênh trước khi dựng.
5. Thêm `video_id` vào dòng dự đoán; đặt A/B (mục 2) sau khi video xử lý xong.
6. Sau khi kiểm upload thật: dọn file nặng vào Thùng rác (theo quy ước dọn hiện hành).

## 5. Nhiều máy

Chi tiết và lệnh đồng bộ: `docs/ops/render-node.md` (cũng có `docs/ops/mac-helper.md`).
- Máy chính (Windows): viết cảnh, TTS, xem tờ soát, QA bằng mắt, upload. Chỉ máy này có credentials.
- Máy C (Windows, máy dựng thứ hai): nhận một Long dựng trọn; mỗi lúc một việc nặng.
- Mint (Linux): dựng trọn Long CK qua `tools/ops/sync_topic_to_node.py <t>` rồi `html` / `render` / `final`, rồi `--pull`. Không có credentials. Cũng chạy ảnh/clip đêm.
- Mac: lưu trữ và QA kỹ thuật (`qa_on_mac.py`), không dựng, không credentials.
- Sau mỗi lần merge, cập nhật checkout trên mọi máy trước khi chạy lại (cổng nhánh đòi HEAD chứa `origin/main`).

# Học chung giữa các nhóm kênh (bản tạm v0)

Tài liệu cho agent lead nhóm FS/BUD/VSD đọc và áp dụng những gì nhóm MIM/CK/CL đã làm. **Bản tạm v0, sẽ cập nhật. Đây KHÔNG phải skill**; chưa có luật nào ở đây được coi là "master". Không chứa số liệu kênh. Cổng nào dưới đây đã nối vào luồng MIM/CK/CL thì ghi rõ; luồng FS/BUD (`output/cl_staging/long/`, `upload_long.py`) chưa nối, mục 1.4 nói cách tự áp dụng.

Issue liên quan: #671 (học chung 6 kênh), #672 (áp dụng vào workflow), #674 (HyperFrames nghệ thuật), #669 (vòng thử nghiệm).

File phụ: [phuong-phap.md](phuong-phap.md) (cách học và ra quyết định, chi tiết hơn mục 3).

---

## 1. Hai cổng mới và bộ chấm dự đoán (PR #673)

Đường chạy: `plan.md` đủ 5 trường -> render (`build_long.py render`) -> ghi dự đoán -> upload (`publish_long.py`) -> chấm dự đoán sau 7/28 ngày.

### 1.1 Cổng plan: `motion/long/plan_fields.py`

`plan.md` của Long **mới** phải có đủ 5 dòng, mỗi dòng không rỗng. Cho phép tiền tố gạch đầu dòng hoặc in đậm (`- **dạng:** ...`):

| Trường | Ý nghĩa ngắn |
|---|---|
| `dạng:` | kể chuyện / giải thích / tra cứu / nghe nền / tin tức (xem mục 3) |
| `khuôn:` | khuôn tiêu đề-nội dung đang thử; có thể kèm mã thử nghiệm `H<số>` (ví dụ `H23`) |
| `cụm cầu:` | cụm đề tài có người xem sẵn |
| `lăng kính:` | một câu: vì sao người Việt bình thường bấm vào, viết bằng thứ họ sờ được hằng ngày |
| `bằng chứng cầu:` | video công khai cùng khuôn (kênh, tên video, tuổi video) chứng minh cầu; không có thì ghi "không có" và coi là cược |

- Chạy tay: `python motion/long/plan_fields.py <topic>` (mã thoát 1 nếu thiếu).
- Tự chạy trong `build_long.py render <topic>`: thiếu trường thì dừng (`SystemExit`), không render.
- Ghi đè có lý do, chủ kênh cho phép: `--skip-plan-fields "<lý do>"` (chỉ in cảnh báo). Thiếu lý do thì lỗi.
- Được miễn tự động: topic nằm trong `data/long/_legacy_topics.json`, đã có `final.mp4`, hoặc đã có trong `upload_log` (state done), hoặc không có danh sách legacy/spec. Nghĩa là kênh nào muốn dùng phải có `data/long/_legacy_topics.json` liệt kê các topic cũ, nếu không mọi topic có spec đều bị coi là mới.
- `scripts/plan_sources.py` cũng dùng `plan_fields.missing()` để báo thiếu trường.

### 1.2 Cổng dự đoán: `motion/long/prediction_gate.py`

Trước khi `publish_long.py` upload, file `output/ops/predictions.jsonl` phải có một dòng JSON khớp video (khoá `topic`, `video` hoặc `slug`; `long-<topic>` cũng khớp), tối thiểu:

- `views_7d`: `[lo, hi]` (hai số, lo <= hi), đặt trong `pred` hoặc ở cấp cao nhất;
- `check` (hoặc `check_at`): ngày `AAAA-BB-CC` sẽ chấm.

Mẫu một dòng (một dòng thật trong file, không xuống dòng):

```
{"topic":"<topic>","channel":"<KÊNH>","made":"AAAA-BB-CC","check":"AAAA-BB-CC","pred":{"views_7d":[lo,hi],"views_28d":[lo,hi],"ctr_pct":[lo,hi],"avp_pct":[lo,hi]},"why":"một câu giả thuyết"}
```

- Thiếu dòng: dừng, in mẫu trên. Bỏ qua có chủ đích: `--no-prediction "<lý do>"` (lý do được in ra).
- Sau upload thành công, `record_video_id` ghi thêm `video_id` vào đúng dòng đó để bộ chấm ghép được.
- Nên ghi `why`: giả thuyết một câu, để khi chấm biết mình sai ở đâu.

### 1.3 Bộ chấm: `scripts/score_predictions.py`

```
python scripts/score_predictions.py [--today AAAA-BB-CC] [--write]
    [--predictions output/ops/predictions.jsonl] [--analytics-dir data/analytics] [--out output/ops/predictions_scored.jsonl]
```

- Chỉ đọc file, không gọi API.
- Lấy số thực từ `data/analytics/<KÊNH>/183/{videos,video_x_day}.json` (do `analytics_pull_183.py` ghi): tổng lượt xem N ngày lịch tính từ ngày đăng (N = 7 hoặc 28) so với khoảng `views_7d` / `views_28d`.
- Chỉ chấm khi đã đủ N ngày cộng 2 ngày trễ của API và dữ liệu đã kéo tới ngày đó. Chưa tới hạn, thiếu `video_id` hoặc thiếu số thì báo lý do, không chấm.
- `--write` ghi các dòng đã chấm vào `predictions_scored.jsonl`.

### 1.4 Với luồng FS/BUD (chưa nối cổng)

Luồng FS/BUD (`output/cl_staging/long/`, `upload_long.py`) **chưa gọi** `plan_fields.gate` hay `prediction_gate.gate`; hai cổng chỉ nằm trong `build_long.py render` và `publish_long.py`. Tự áp dụng thủ công, không cần sửa code:

1. **Trường plan:** chép 5 dòng vào `plan.md` (hoặc file brief tương đương) của mỗi Long mới, tự chạy `python motion/long/plan_fields.py <topic>` nếu cấu trúc `data/long/<topic>/` giống; nếu không, tự đọc lại 5 dòng trước khi giao render.
2. **Dự đoán:** trước mỗi lần upload, thêm một dòng JSON như mục 1.2 vào một file dự đoán **ngoài repo** (ví dụ một file `.jsonl` trong thư mục làm việc riêng của nhóm; không commit số liệu lên repo công khai).
3. **Chấm:** sau 7 và 28 ngày, so với số xem thực tế trong Studio hoặc file analytics của nhóm; ghi "đúng khoảng / cao hơn / thấp hơn" và một câu nguyên nhân. Nếu nhóm có file analytics cùng cấu trúc, có thể trỏ `--predictions` và `--analytics-dir` sang đó.
4. Muốn nối thật vào code: tạo issue riêng; việc nối chỉ là gọi hai hàm `gate()` trước bước render / upload của luồng FS/BUD.

---

## 2. Chuyển cảnh v2 (PR #675, issue #674)

Hàm `build_long.transitions_mode(topic, spec)` trả `"v2"` hoặc `"v1"`. Thứ tự quyết định:

1. Khoá `"transitions": "v1" | "v2"` trong `spec.json` (ghi rõ thì thắng tất cả).
2. Tệp `output/long/<topic>/transitions.mode` (ghi lần đầu để Long đang dựng dở không đổi giữa chừng).
3. Topic cũ (trong `_legacy_topics.json`) = `v1`; Long mới chưa có `final.mp4` và chưa có chương render = `v2`.

**Ghim v1** (giữ hành vi cũ từng byte cho một Long): đặt `"transitions": "v1"` trong `spec.json`, hoặc ghi `v1` vào `transitions.mode` trước khi dựng.

Luật v2 (`motion/long/cine_auto.py`), mặc định **cắt thẳng**, hiệu ứng chỉ khi có lý do và còn ngân sách thời gian:

| Hiệu ứng | Khi nào | Ngân sách |
|---|---|---|
| `flash_white` | cảnh sốc / tiết lộ (`reveal`, `shock`) | tối đa 1 lần mỗi 180 giây |
| `light_leak` | chuyển mốc thời gian (năm đổi) | cách hiệu ứng trước >= 20 giây |
| `match_dissolve` | hai ảnh cùng bố cục, cùng khung, cùng tỷ lệ | cách hiệu ứng trước >= 20 giây |
| `dip_black` / `whip` | chuyển mềm thường, chỉ khi quá lâu chưa có hiệu ứng | cách hiệu ứng trước >= 30 giây |
| (không có) | mọi trường hợp còn lại | cắt thẳng |

- `light_leak` và `match_dissolve` do `motion/hf/assets/engine/hf_transitions.js` dựng (GSAP trên timeline tạm dừng, tất định, tua được). File này nạp sau `hf_styles.js` và trước `casewide.js`; chương không dùng hai tên mới thì không nạp, nên chương cũ không đổi `render_key`. Dùng qua `scene.transition_in = "light_leak" | "match_dissolve"`.
- v2 cũng đặt `autoTr = False` (tắt xoay vòng chuyển cảnh theme).
- So sánh v1/v2 trên một Long đã dựng: `python motion/long/cine_auto.py` (đọc `output/long/<topic>/*/data.js`, in số chuyển cảnh trước/sau).
- Tiêu chí tinh thần: chuyển cảnh phải phục vụ câu chuyện; hiệu ứng nhiều không phải đẹp.

---

## 3. Phương pháp (tóm tắt; chi tiết ở phuong-phap.md)

1. **Dạng là biến số 0.** Trước khi chọn đề tài, chọn dạng: kể chuyện, giải thích, tra cứu, nghe nền, tin tức. Mỗi dạng có khán giả, độ dài và nhịp khác nhau; làm sai dạng thì chất lượng dựng không cứu được.
2. **Chọn khuôn rồi mới chọn đề tài**, và chọn đề tài theo **cụm có cầu ngoài thị trường**: có video công khai của kênh khác, cùng khuôn, được xem nhiều so với quy mô kênh họ. Cộng **lăng kính riêng**: một câu cho thấy vì sao người Việt bình thường bấm vào.
3. **Ghi dự đoán trước mỗi lần đăng, chấm ở 7 và 28 ngày.** Mục đích là hiệu chỉnh trực giác, không phải để đúng.
4. **Nhịp học:** thứ Hai xem bảng điểm (scorecard) tuần; hằng tháng làm radar kênh khác và blind test (đoán video thắng/thua khi che số).
5. **"Master" phải đo được trước khi thành luật.** Một mẹo chỉ thành luật khi có tiêu chí đo, ngưỡng viết trước, và đủ mẫu; còn lại là giả thuyết.

---

## 4. Liên kết

- #671 học chung 6 kênh; #672 áp dụng vào workflow (hai cổng, chấm dự đoán); #674 HyperFrames nghệ thuật (chuyển cảnh v2); #669 vòng thử nghiệm.
- Đợt 4 (30/12/2026), học từ số của chính kênh: [bai-hoc-tu-so-kenh-minh.md](bai-hoc-tu-so-kenh-minh.md) (dự đoán, đường giữ chân, kênh nhỏ cùng ngách) và sổ luật chọn đề đã lọc số [luat-chon-de.md](luat-chon-de.md); công cụ `scripts/prediction_baseline.py`.
- Nguồn tham khảo cục bộ của nhóm MIM/CK/CL (chứa số riêng, chưa làm sạch, đọc để lấy phương pháp, đừng chép số): `docs/pm/youtube-mastery/` (đặc biệt `20-cong-thuc-6-kenh.md`, `99-ap-dung.md`) và `docs/pm/youtube-mastery/luat-tam.md`.

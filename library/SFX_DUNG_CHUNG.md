# Thư viện SFX dùng chung (YouTube Audio Library): hướng dẫn cho FS, BUD, VSD

65 tiếng động thật (mưa, đêm, cửa, bước chân, súng, máy bay, radio, gõ phím, tiền xu, gió, suối, chim, sóng, đồng hồ…) dùng chung cho cả 6 kênh. Chủ kênh đã duyệt dùng. Code + catalog nằm trong repo (`creator_v2/motion/sfxlib/`), **file âm thanh thì không**: chúng ở Drive riêng và được kéo về máy bằng một lệnh.

## 1. Chuẩn bị
- Dùng đúng remote rclone đã dùng cho ảnh/video chung. Đặt biến môi trường `ASSET_REMOTE` (và `ASSET_REMOTE_ROOT` nếu khác mặc định). Không ghi giá trị vào repo, issue hay PR.
- `rclone` có trong PATH; Python có `numpy`, `soundfile`.

## 2. Kéo file về
Chạy từ thư mục `creator_v2/`:
```
python motion/sfxlib/remote.py pull --all          # cả 65 file (~0,5 GB)
python motion/sfxlib/remote.py pull --group 3      # chỉ một nhóm
python motion/sfxlib/remote.py status              # còn thiếu gì
```
File về `creator_v2/output/sfx_lib/ytal/<id>.wav` (gitignored). Đổi chỗ bằng `--dest <thư mục>` hoặc biến `SFX_LIB_DIR`. Lệnh chạy lại an toàn: file đã đủ và đúng sha256 thì bỏ qua, tải lỗi không để lại file dở.

## 3. Xem danh mục
`creator_v2/motion/sfxlib/catalog_ytal.json`, mỗi mục có `id`, `title`, `group`, `kind`, `tags_vi`, `tags_en`, `duration`, `loudness_lufs`.
- Nhóm: 1 phố cổ/đêm, 2 điệp viên/hình sự, 3 chiến tranh/lịch sử, 4 công nghệ/vũ trụ, 5 tài chính/văn phòng, 6 thiên nhiên/tâm linh (chuông gió, mõ, suối, chim), 7 căng thẳng/chuyển cảnh.
- `kind: "bed"` là nền dài lặp được (chuẩn hoá -30 LUFS); `kind: "hit"` là tiếng điểm (đỉnh -6 dBFS, có thể dài vài chục giây: cắt lại khi dùng).

## 4. Dùng trong code
```python
import sys; sys.path.insert(0, "creator_v2/motion")
from sfxlib import lookup

e = lookup.pick(tags=["mưa", "rain"], kind="bed", min_len=20, exclude_recent=used_ids)   # None nếu thiếu file
if e:
    a = lookup.load_audio(e)                    # float32 (n, 2) 48 kHz, None nếu không đọc được
    a = lookup.loop_fill(a, 90.0)               # bed: lặp có crossfade cho đủ 90 s
    used_ids.append(e["id"])
```
Tag không phân biệt dấu. Lọc thêm: `group=3`, `max_len=6`, `kind="hit"`. Với `hf_ambience` (KINDS: rain, wind, river, market, night_insects…) có sẵn bảng đổi: `lookup.AMBIENCE_KIND_TAGS["rain"]`.

Gắn vào lớp foley/sound của pipeline mình (ví dụ trong `hf_sfx`/`hf_ambience`, không sửa code của họ trong PR này): đặt bed bằng cộng thẳng vào bus, hit bằng `Mix.put`-tương đương:
```python
for t, kw in events:                         # events: (giây, từ khoá)
    e = lookup.pick(tags=[kw], kind="hit", max_len=6)
    a = lookup.load_audio(e) if e else None
    if a is None:
        continue                             # thiếu file: giữ tiếng tổng hợp cũ
    i = int(t * 48000); bus[i:i + len(a)] += a[: len(bus) - i] * 0.35
```
Gợi ý mức: bed dưới giọng (khoảng -30 LUFS gốc, sau mix còn thấp hơn giọng ~15-20 dB, tự lùi khi có lời); hit ngắn (1-4 s, fade cuối), nhỏ hơn giọng, không đặt hai hit liền nhau dưới 20-40 s. Bản mẫu đầy đủ cho video dài MIM/CK/CL: `layer.plan(lines, "ytal")` đọc từ khoá trong lời đọc rồi trả danh sách sự kiện, bạn tự đặt vào mix của mình bằng `layer.apply(put, events)`.

## 5. Giấy phép
YouTube Audio Library SFX: dùng được trong video YouTube, kể cả kênh bật kiếm tiền; không cần ghi công trừ khi catalog ghi `attribution_required: true` (khi đó thêm dòng ghi công, `lookup.credit_lines(ids)`). **Không đăng lại, không chia sẻ công khai file âm thanh** (không commit vào repo, không đưa vào bản nhạc/gói bán). Drive chỉ chia sẻ trong các nhóm làm kênh.

## 6. Thêm SFX mới vào thư viện chung
1. Tải từ YouTube Studio, Thư viện âm thanh, Hiệu ứng âm thanh, giữ mp3.
2. Lập manifest JSONL (`file, title, category, duration, group, license`), thêm luật tag cho tiêu đề mới trong `TAGS` của `motion/sfxlib/ytal_import.py`.
3. `python motion/sfxlib/ytal_import.py --manifest <manifest> --src <thư mục mp3>` (đổi sang WAV 48 kHz, cắt lặng, chuẩn hoá, ghi catalog).
4. `python motion/sfxlib/remote.py push --all` (chỉ đẩy file thiếu/khác, kiểm sha256 trên remote).
5. Mở PR chỉ gồm `catalog_ytal.json` + code; không có file âm thanh.

## 7. Sự cố
- `sha256 tải về lệch`: chạy lại `pull`; vẫn lệch thì báo, đừng sửa catalog tay.
- `status` báo thiếu: `pull --all`. Chưa kéo mà pipeline chạy: `find/pick` trả rỗng/None, `sfx_long` giữ tiếng tổng hợp, video vẫn dựng bình thường.
- `Missing ASSET_REMOTE`: chưa đặt biến môi trường (mục 1).
- Nền nghe nhỏ/lớn: chỉnh `sfx_ytal: {"bed_gain", "hit_gain"}` trong spec Long (MIM/CK/CL), hoặc hệ số nhân ở pipeline của bạn. Bật cho Long MIM/CK/CL bằng `"sfx_source": "ytal"` (hoặc `"mix"`, nhỏ hơn 30%); mặc định tắt.

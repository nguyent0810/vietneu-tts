# Dùng thư viện cho kênh khác (bản thử, trước P7)

Thư viện sinh ra ở repo kênh FS và BUD. Trang này chỉ cho kênh khác dùng phần nào, bỏ qua phần nào, và gửi kết quả về bằng cách nào. Đọc trước: `README.md` và `docs/adr/0018-thu-vien-tri-thuc-chung.md`, nhất là mục 7.

## Phần dùng được ngay
| Phần | Ở đâu | Ghi chú |
|---|---|---|
| 138 thẻ kỹ thuật dựng | `cards/canh/`, `cards/template/`, `cards/thiet_bi/` | 106 thẻ cảnh gắn `pham_vi: chung`. Mỗi thẻ có mô tả, số nguồn, ví dụ ngoài, và cờ `da_dung` (đã dựng ở FS/BUD hay chưa). |
| 26 thẻ chủ đề / hook / thumbnail | `cards/khuon/chude_*`, `cards/kich_ban/hook_*`, `cards/*/thumb_*` | Mỗi thẻ ghi `chua_duoc` và mức bằng chứng. Nghiên cứu gốc: `research/chu_de_hook_thumbnail_2026-10-26.md`. |
| Báo cáo kiểm kê | `inventory/report.md` | 2.752 mục sau khử trùng, gom về 138 kỹ thuật. |
| Sinh prompt ảnh AI (#60) | `tools/prompt_builder.py`, `assets/lexicon/chung.json` | Tất định, không gọi LLM: khối phong cách của hồ sơ kênh + chủ thể từ điển + văn hoá kênh + ánh sáng + cụm cấm chữ/logo/mặt. Kênh mới khai khối phong cách và từ điển riêng trong `channels/<kenh>.yaml` (mẫu `lich_su.yaml`). Công cụ đọc plan Long theo đường dẫn của repo này (`output/cl_staging/long/`), kênh ngoài cần một lớp chuyển nhỏ. |
| Lệnh tra cứu | `tools/lib.py find`, `rank`, `pick`, `register-cell` | Chỉ cần Python 3 chuẩn, chạy được trên Windows (đầu ra UTF-8). `pick` của kênh ngoài không ghi gì vào `channels/`; muốn sinh lại hồ sơ FS/BUD thì dùng `lib.py sync`. |

## Lấy ảnh AI chung
Máy tạo ảnh sinh theo lô (vd `20261205`, 6 kênh). Danh mục và sổ "đã dùng" nằm trong git (`library/assets/shared/`); file ảnh thì không. Chủ kênh cấp quyền đọc máy ảnh cho máy của bạn trước.
1. **Đặt nguồn** (một lần, không ghi vào repo): biến môi trường `AIGEN_SRC` là thư mục chứa các thư mục lô (ổ mạng hoặc ổ cục bộ), hoặc `ssh:<host>:<path>` (dùng `scp`). Cấu trúc nguồn: `<AIGEN_SRC>/<lô>/<kênh>/<file>`. Từ 22/12/2026 nguồn chung là máy lưu trữ: `AIGEN_SRC=ssh:<host>:media/library/img`. Video cold open: `library/assets/video/README.md`.
2. **Cập nhật danh mục:** `git pull`.
3. **Lấy ảnh của kênh mình** (kiểm sha256, nạp vào manifest local, chạy lại không nhân đôi):
   ```bash
   python library/tools/assets.py shared-pull --batch 20261205 --pham-vi bud,chung
   ```
4. **Tra cứu:**
   ```bash
   python library/tools/assets.py find --pham-vi bud --channel bud --tag <từ khoá>
   ```
   Mặc định loại ảnh đã dùng ở kênh bất kỳ trong 30 ngày, và ảnh đã dùng ở chính kênh bạn bất kể ngày. `--allow-reuse` tắt lọc này.
5. **Ghi đã dùng** khi ảnh vào video:
   ```bash
   python library/tools/assets.py mark-used <asset_id> <video_id> bud 2026-12-06
   ```
   Lệnh ghi thêm một dòng vào `library/assets/shared/used/<kênh>.jsonl`.
6. **Mở PR** chỉ chứa file `used/<kênh>.jsonl` của kênh bạn, để các kênh khác thấy ảnh đã dùng.

Phía máy Lead: `python library/tools/assets.py shared-import <thư mục lô> [--drop <ref,...>]` (kiểm sha, ghi `shared/<lô>.jsonl`, chép ảnh vào `output/asset_library/sdxl<lô>/<kênh>/`, nạp manifest local), rồi commit danh mục.

## Phần chỉ để tham khảo
- **"Cách dựng" trỏ vào engine HyperFrames của repo này** (`longform.js`, `engine.js`, `studio/devices/*.js`). Nếu kênh bạn dùng engine khác, hãy lấy ý tưởng, đừng gọi thẳng code đó.
- **Chọn cảnh (#70 `tools/scene_picker.py` + `scenes/catalog.json`) và motion ảnh tĩnh (#71 `tools/motion_picker.py`)** gắn engine `longform.js`. Kênh dùng engine khác: mượn luật (chọn cảnh theo nghĩa câu trước, không lặp cảnh liền kề, ảnh tĩnh chia shot), đừng gọi thẳng.
- **273 thẻ `noi_dung: trich_tu_dong`** (luật, quy trình, khuôn, bài học…) mới là trích máy, chưa có diễn giải. Nhãn `pham_vi` của chúng chưa được duyệt, và nhiều thẻ `khuon` gắn `chung` thật ra là khuôn riêng của BUD/FS. Đừng áp chúng vào kênh bạn.

## Năm bước thử
1. **Lấy thư viện.**
   ```bash
   git clone https://github.com/nguyent0810/vietneu-tts.git   # nhánh main
   ```
   Chỉ cần thư mục `library/`.
2. **Khai hồ sơ kênh.** Chép `channels/_mau.yaml` thành `channels/<kenh>.yaml`.
   - Mỗi khuôn ghi `trang_thai` là `thang`, `ngang` hoặc `thua`, theo số liệu thật của kênh, kèm nguồn.
   - Chuỗi đang thắng nằm trong một khuôn thua thì ghi vào `bao_ve` và đặt `tu_khoa`.
   - Khuôn thua hoặc ngang thì ghi `ly_do_thua`, chọn trong `hook`, `chu_de`, `ctr`, `nhip`, `hinh`. `pick` chỉ gợi ý những thẻ chữa đúng lý do đó (trường `chua_duoc` của thẻ; thẻ hình mặc định chỉ chữa `hinh`). Nếu không có thẻ nào, lệnh báo "thư viện chưa có" thay vì gợi ý bừa.
   - `do_hop_mac_dinh` là độ hợp chung (0–3) cho mọi thẻ `chung`. Thẻ nào hợp hơn hoặc kém hơn thì ghi đè trong `do_hop`; ghi 0 để loại thẻ đó.
   - `thu_muc_thu_nghiem` là thư mục ô thử, tính từ gốc repo kênh bạn.
3. **Chọn chỗ áp và kỹ thuật.**
   ```bash
   python library/tools/lib.py pick --channel <kenh> --usage-root <repo kênh>
   ```
   Lệnh tự loại khuôn đang thắng và các ô thử chạm chuỗi bảo vệ. `rank --channel <kenh>` cho danh sách đầy đủ hơn. Đọc thẻ của kỹ thuật được chọn trong `cards/`.
4. **Đăng ký ô thử.**
   ```bash
   python library/tools/lib.py register-cell --channel <kenh> --ma <MÃ> --khuon <khuôn thua/ngang> --ky-thuat <id thẻ> --gia-thuyet "..." --usage-root <repo kênh>
   ```
   Sau đó tự thêm slot, đối chứng, ngày đo, ngưỡng thắng và ngưỡng thua (mẫu: ô LIB1 của BUD).
5. **Dựng, đăng, đo**, rồi gửi kết quả về theo mục dưới.

## Gửi kết quả về
Ghi `library/eval/<kenh>/ket_qua.md`, rồi mở PR vào `main`, hoặc nhắn phiên Lead. Gồm:
- thẻ đã dùng (id) và thẻ đã cân nhắc nhưng bỏ, kèm lý do;
- chỗ thẻ sai hoặc thiếu: nhãn `pham_vi` sai, "Cách dựng" không làm theo được, rủi ro chưa ghi;
- số đo của ô thử: view, AVP hoặc giữ chân so với đối chứng, ngày đo;
- kỹ thuật mới kênh bạn có mà thư viện chưa có (để thêm adapter hoặc thẻ).

Lead sẽ ghi `bang_chung` vào thẻ, kèm nhãn kênh của bạn.

Không đưa khoá, token hay dữ liệu kênh riêng tư vào PR.

## SFX dùng chung
Thư viện tiếng động thật cho mọi kênh: xem [SFX_DUNG_CHUNG.md](SFX_DUNG_CHUNG.md).

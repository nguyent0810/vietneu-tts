# Máy research intel (Oracle): đọc gì, ở đâu — cho mọi kênh

Một máy Oracle chạy bộ research `intel/` 24/7 cho 6 kênh (FS, BUD, VSD, CL, MIM, CK). Máy không dựng video, không
đăng gì. Kết quả công khai lên repo qua một PR cuốn chiếu mỗi sáng (`intel/daily`, 06:00 VN); Lead đội FS/BUD/VSD kiểm
và merge. Repo không ghi IP, khoá hay đường dẫn riêng của máy.

## Đọc gì trước khi chọn đề

| File (trên `main`) | Nội dung |
|---|---|
| `docs/intel/latest/<kênh>.md` | Đề nóng (điểm, tín hiệu, bằng chứng, cột #), đã có trên kênh, lịch 21 ngày |
| `docs/intel/daily/<YYYY>/<MM>/<YYYY-MM-DD>.md` | Báo cáo ngày đủ 6 kênh + "Đối thủ: 10 video bứt phá nhất 72 giờ" |
| `docs/intel/agent/<kênh>.{md,json}` | Gói thống kê gọn cho agent (≤ 3 KB): cụm đề, mẫu tiêu đề, giờ đăng có ý nghĩa thống kê. **Chưa có trên main** (sẽ có khi PR gói agent merge) |

Kênh: `fs`, `bud`, `vsd`, `cl`, `mim`, `ck`. Khi dẫn nguồn trong plan/brief: `intel <YYYY-MM-DD> <kênh> đề#<n>` hoặc
video đối thủ `<video_id> ×r` (r = số lần vượt trung vị view của chính kênh đối thủ đó).

## Tín hiệu lấy từ đâu

YouTube Data API (video đối thủ trong ngách, chụp view 4 lần/ngày), gợi ý tìm kiếm, Google Trends VN, Wikipedia, RSS
báo đã soát điều khoản, lịch lễ/âm lịch. Không quét RSS kênh YouTube (robots.txt). Chấm điểm bằng thuật toán, không LLM.

## Đối thủ của từng kênh

Danh sách đối thủ = hạt giống cố định trong `library/channels/<kênh>.yaml` (`intel.competitors.fixed`) + kênh tự dò
qua bộ lọc liên quan (≥ 40% tiêu đề khớp `niche_regex`). Muốn thêm/bớt đối thủ: đội nào cũng gửi PR sửa hạt giống trong
yaml (không cần chạy lệnh), hoặc nhờ Lead đội FS/BUD/VSD chạy `python3 -m intel competitor mute|add <kênh> <id|@handle>` trên máy Oracle.

## Xem thumbnail đối thủ

FreshRSS trên máy Oracle (feed "Đối thủ <KÊNH> — 7 ngày", có thumbnail, view/ngày, thẻ `[×r]`) chỉ nghe nội bộ, mở
qua đường hầm SSH. Đội nào cần thì gửi khoá công khai ssh cho Lead để được cấp tài khoản chỉ-đường-hầm (không shell).

## Chưa có

Quy ước PR báo cáo: `docs/intel/README.md`.

Analytics kênh mình (thắng/thua 7 ngày, CTR) đang làm (T3, issue #642): khi xong sẽ vào `docs/intel/agent/`
(phần công khai) — số riêng tư không bao giờ lên repo.

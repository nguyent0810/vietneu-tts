# Máy research intel (Oracle): đọc gì, ở đâu — cho mọi kênh

Một máy Oracle chạy bộ research `intel/` 24/7 cho 6 kênh (FS, BUD, VSD, CL, MIM, CK). Máy không dựng video, không
đăng gì. Kết quả công khai lên repo qua một PR cuốn chiếu mỗi sáng (`intel/daily`, 06:00 VN). **Oracle tự merge sau
kiểm thuật toán; Lead vẫn đọc** (PO duyệt 14/12, #778): cổng merge và nhãn `intel-hold` ở `docs/intel/README.md`.
Repo không ghi IP, khoá hay đường dẫn riêng của máy.

Bộ quét `scripts/secret_scan.py` soát dữ liệu máy (đường dẫn, IP nội bộ, tài khoản) trong `docs/intel/` ở mức **chỉ cảnh báo**, không chặn PR (chủ kênh 24/12/2026). Thấy dòng `CẢNH BÁO` thì Lead mở đúng file:dòng để che.

## Đọc gì trước khi chọn đề

| File (trên `main`) | Nội dung |
|---|---|
| `docs/intel/latest/<kênh>.md` | Đề nóng (điểm, tín hiệu, bằng chứng, cột #), đã có trên kênh, lịch 21 ngày |
| `docs/intel/daily/<YYYY>/<MM>/<YYYY-MM-DD>.md` | Báo cáo ngày đủ 6 kênh + "Đối thủ: 10 video bứt phá nhất 72 giờ" |
| `docs/intel/agent/<kênh>.{md,json}` | Gói thống kê gọn cho agent (≤ 3 KB): cụm đề, mẫu tiêu đề, giờ đăng có ý nghĩa thống kê |
| `docs/intel/brief/<YYYY-MM-DD>.md` | Bản tin sáng TƯ VẤN FS/BUD/VSD: tối đa 3 đề MỚI/kênh (video đối thủ thật, view, r), nhóm đề theo luật kênh, cụm người xem mới gõ. Lead đối chiếu plan đã duyệt rồi quyết thêm/đổi/bỏ; không thay plan |

Kênh: `fs`, `bud`, `vsd`, `cl`, `mim`, `ck`. Khi dẫn nguồn trong plan/brief: `intel <YYYY-MM-DD> <kênh> đề#<n>` hoặc
video đối thủ `<video_id> ×r` (r = số lần vượt trung vị view của chính kênh đối thủ đó).

## Tín hiệu lấy từ đâu

YouTube Data API (video đối thủ trong ngách, chụp view 4 lần/ngày), gợi ý tìm kiếm, Google Trends VN, Wikipedia, RSS
báo đã soát điều khoản, lịch lễ/âm lịch. Không quét RSS kênh YouTube (robots.txt). Chấm điểm bằng thuật toán, không LLM.
Video đối thủ phát trực tiếp (đang/sắp phát, hoặc tiêu đề có "LIVE", "trực tiếp"…) và video tổng hợp/playlist không làm
nguồn tín hiệu; danh sách dấu hiệu sửa ở `intel/data/noise_filter.json`.

Từ #856 (v3) mỗi kênh có mục **"Từ khoá đang lên"**: cụm gợi ý tìm kiếm YouTube mới so với 7/28 ngày (hạt giống + bung
chữ cái, ≤ 300 truy vấn/ngày) và truy vấn Google Trends đang tăng, kèm "kênh mình có bài chưa". Cuối báo cáo có
**"Kênh/ngách mới"** (dò tuần): kênh lạ có video 7 ngày vượt xa số người đăng ký, chỉ đề xuất, Lead duyệt mới thêm.
Hạt giống sửa ở khối `intel.discovery` của `library/channels/<kênh>.yaml`; bảng free tier ở `docs/intel/README.md`.

"Đã có trên kênh" lấy từ video của chính kênh mình, kể cả riêng tư/hẹn giờ: `python3 -m intel corpus-sync --kenh
fs|bud|vsd|all` chạy mỗi sáng 05:30 VN bằng token OAuth chỉ-đọc của từng kênh (không phải token đăng video). Tiêu đề
video chưa công khai chỉ dùng để chống trùng trên máy, không bao giờ lên repo (báo cáo chỉ đếm "đề trùng nội dung chưa
công khai").

Bản tin sáng (`intel pr --brief`, ngay trước khi chép outbox lên PR) do code chọn, không qua mô hình (`intel/report/picks.py`,
PO duyệt 31/12/2026). Đề mới = video đối thủ gấp ≥ 3 lần mức kênh họ mà 7 ngày trước chưa được in trong bản tin nào; đã nêu thì chỉ
còn một dòng "vẫn còn", trừ khi view gấp đôi. Không có gì mới thì bản tin nói thẳng là không có. Luật từng kênh nằm ở
`library/channels/<kênh>.yaml`, khối `intel.brief`: `skip` (không phải đề của kênh), `skip_phrases` (chỉ áp cho cụm gõ), `lanes` (nhóm in gộp kèm luật dùng).

**Lead ghi quyết định** để đề không quay lại: `python3 -m intel decide lay|loai|de_sau <kênh> <mã>` (mã video in dưới mỗi đề,
hoặc mã đề 12 ký tự trong báo cáo ngày), rồi commit `docs/intel/decisions.jsonl` qua PR. `lay` ẩn vĩnh viễn, `loai` ẩn 30 ngày,
`de_sau` không ẩn; mã video chỉ ẩn đúng video ấy trong bản tin, muốn bộ chấm điểm bỏ cả đề thì ghi mã đề; đổi ý thì ghi thêm dòng mới, dòng sau cùng của mỗi mã có hiệu lực. Máy Oracle tự lấy sổ từ `main` trước mỗi
lượt radar và bản tin (`intel/decisions.py`); đầu bản tin ghi ngày của dòng mới nhất. Riêng mã `intel/` thì vẫn phải có người
kéo bản clone trên máy. Sổ nằm trong git công khai: đừng ghi tên bài chưa đăng.

Mỗi kênh còn có mục "Đối thủ hot làm gì": bảng trung vị (vào tiếng, chữ/phút, cắt 15 s đầu, chữ trên hình, LUFS, nhạc dưới
lời, độ dài tiêu đề, chữ thumbnail, kiểu móc mở đầu, mình vs đối thủ) chép từ kết quả máy nhà đẩy vào hộp thư
`$INTEL_HOME/inbox/hot/<ngày>/summary.json` (docs/ops/hot_analyze.md mục 9); không có/cũ quá 3 ngày/bị chặn bot thì
chỉ một dòng "Đêm qua không có phân tích video hot".

## Đối thủ của từng kênh

Danh sách đối thủ = hạt giống cố định trong `library/channels/<kênh>.yaml` (`intel.competitors.fixed`) + kênh tự dò
qua bộ lọc liên quan (≥ 40% tiêu đề khớp `niche_regex`). Muốn thêm/bớt đối thủ: đội nào cũng gửi PR sửa hạt giống trong
yaml (không cần chạy lệnh), hoặc nhờ Lead đội FS/BUD/VSD chạy `python3 -m intel competitor mute|add <kênh> <id|@handle>` trên máy Oracle.

**Kênh mình** (từ 31/12): radar chụp view công khai của video 6 kênh (dưới 14 ngày: 4 lần/ngày; cũ hơn: mỗi tuần). Bản tin in
trung vị view các bài 2–60 ngày tuổi theo Short/Long, thêm nhóm chủ đề nếu kênh khai `intel.brief.own_groups` (hiện chỉ FS: tiêu
đề BUD và VSD không chia nhóm được bằng chữ), và cạnh mỗi đề nóng là bài mạnh nhất cùng đề hoặc cùng nhóm của mình. "14 ngày gần
đây xuống" có phần do bài mới chưa kịp gom view; đọc như tín hiệu. Mã: `intel/sources/own_stats.py`, `intel/report/own.py`.

## Xem thumbnail đối thủ

FreshRSS trên máy Oracle (feed "Đối thủ <KÊNH> — 7 ngày", có thumbnail, view/ngày, thẻ `[×r]`) chỉ nghe nội bộ, mở
qua đường hầm SSH. Đội nào cần thì gửi khoá công khai ssh cho Lead để được cấp tài khoản chỉ-đường-hầm (không shell).

## Chưa có

Quy ước PR báo cáo: `docs/intel/README.md`.

Analytics kênh mình (thắng/thua 7 ngày, CTR) đang làm (T3, issue #642): khi xong sẽ vào `docs/intel/agent/`
(phần công khai) — số riêng tư không bao giờ lên repo.

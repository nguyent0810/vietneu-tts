# Kế hoạch 30 ngày (15/12/2026 - 15/01/2027)

Đề xuất, không thêm cổng hay luật. Dựng trên công cụ sẵn có: `scripts/schedule_audit.py`,
`output/ops/predictions.jsonl`, `data/shorts_slots.json`, `data/long/<đề>/plan.md`,
`docs/intel/latest/*.md`, `scripts/shorts_lab.py`.

## Cách dùng

- Lịch nằm ở `data/plan/calendar.json`: mỗi ngày x kênh (MIM, CK, CL) có 1 ô Long (đề, giai đoạn,
  máy, hạn render xong = ngày đăng - 2 ngày) và 3 ô Short.
- Xem trạng thái: `python tools/plan_status.py` (mặc định 7 ngày tới). Tùy chọn: `--today`, `--days`,
  `--predictions`, `--data-dir`, `--out-dir`. Chỉ đọc file, không gọi YouTube, không cần credentials.
- Giai đoạn tự dò từ file: `plan.md` = plan; `script.md` = script; có `chNN.json` = scenes; mọi chương
  có `timing.json` = voice; có `render.log` = render; có `final.run.json`/`final.mp4` = QA; có dòng trong
  predictions = scheduled; quá ngày đăng = published.
- Dòng "Calendar ghi khác file" nghĩa là stage trong calendar đã cũ, sửa tay. Máy C/Mint giữ file riêng nên
  Long đang render ở đó có thể hiện giai đoạn thấp hơn trên máy chính.
- Soát lịch thật trên YouTube vẫn là `python scripts/schedule_audit.py` (cần credentials, không chạy trong PR này).

## Nhịp tuần

- Thứ Hai: đọc `docs/intel/latest/<cl|mim|ck>.md` + số analytics tuần, chọn đề cho ô TRỐNG đến hết tuần
  sau, ghi slug vào `calendar.json`, nâng/hạ stage theo `plan_status.py`.
- Hằng ngày: chạy `plan_status.py`, xử lý dòng TRỄ trước, rồi mới lấy đề mới.
- Short: 3/ngày/kênh theo lab 10/12 (MIM 11:30, 19:00, 21:00; CK 12:00, 17:30, 20:30; CL 12:00, 18:00,
  21:00 là giờ đề xuất vì lưới chưa có CL). Hai Short đầu cắt từ Long cùng kênh (loại L), Short thứ ba
  là định dạng thử của lab (`shorts_lab.py`, verdict 24h).
- Thứ Hai tuần sau: so predictions với số thật (check_at) rồi chỉnh đề các tuần còn lại.

## Năng lực (giờ)

| Hạng mục | Số |
|---|---|
| Voice + render một Long trên một máy | 1,5 + 2,5 = 4 giờ |
| Máy render (một việc nặng mỗi máy) | 3 (main, C, Mint) |
| Giờ dùng được mỗi máy mỗi ngày | ~16 |
| Trần tính toán | 3 x 16 / 4 = 12 Long/ngày |
| Mục tiêu chủ kênh (1 Long/ngày/kênh) | 3 Long/ngày |
| Thực tế (kịch bản, scenes, soát, sửa lỗi là nút thắt) | ~1 Long/ngày toàn hệ thống |
| Ô Long trong 32 ngày | 96 ô mục tiêu |

Khoảng cách: máy không phải nút thắt, khâu viết/scenes/QA mới là. 32 ngày x ~1/ngày = ~32 Long, so với 96 ô
mục tiêu, thiếu ~64. Trong lịch: 9 Long đã hẹn giờ + 8 Long đã có đề = 17; thêm 22 ô TRỐNG đánh dấu `*`
(vừa năng lực, cần chốt đề) = ~39; còn lại 57 ô TRỐNG nằm ngoài năng lực hiện tại.

Ô TRỐNG trong tháng: MIM 26, CK 26, CL 27 (trong đó trong năng lực: MIM 8, CK 7, CL 7).

## Máy

CL render trên C, CK trên Mint (kèm upscale đêm), MIM trên máy chính. Đây là đề xuất, đổi theo máy rảnh.

## Bảng tháng (Long; `*` = TRỐNG trong năng lực)

| Ngày | MIM | CK | CL |
|---|---|---|---|
| 12-15 | mim-t2-pin-chai | ck-k4-tra-sua | cl-illuminati |
| 12-16 | mim-t4-otp-sms | ck-k5-banh-mi | cl-five-points |
| 12-17 | mim-t3-gia-xe-mua | ck-k6-giao-do-an | cl-tam-hoang |
| 12-18 | mim-t5-dien-thoai-nong | ck-k7-the-gym | TRỐNG |
| 12-19 | mim-t6-bo-nho-day | TRỐNG | TRỐNG |
| 12-20 | TRỐNG | TRỐNG | TRỐNG* |
| 12-21 | TRỐNG | ck-lai-suat-tiet-kiem-12-2026 | TRỐNG |
| 12-22 | mim-thiet-bi-doi-cap-nhat | TRỐNG | TRỐNG |
| 12-23 | TRỐNG | TRỐNG | TRỐNG |
| 12-24 | TRỐNG | ck-c16-quyen-mua-phat-hanh-them | TRỐNG |
| 12-25 | TRỐNG* | TRỐNG | cl-ceausescu-25-12-1989 |
| 12-26 | TRỐNG | TRỐNG | TRỐNG |
| 12-27 | TRỐNG | TRỐNG* | TRỐNG |
| 12-28 | TRỐNG* | TRỐNG | cl-fbi-mafia-luat-su |
| 12-29 | TRỐNG | TRỐNG | TRỐNG |
| 12-30 | TRỐNG | TRỐNG* | TRỐNG |
| 12-31 | TRỐNG* | TRỐNG | TRỐNG* |
| 01-01 | TRỐNG | TRỐNG | TRỐNG |
| 01-02 | TRỐNG | TRỐNG* | TRỐNG |
| 01-03 | TRỐNG* | TRỐNG | TRỐNG* |
| 01-04 | TRỐNG | TRỐNG | TRỐNG |
| 01-05 | TRỐNG | TRỐNG* | TRỐNG |
| 01-06 | TRỐNG* | TRỐNG | TRỐNG* |
| 01-07 | TRỐNG | TRỐNG | TRỐNG |
| 01-08 | TRỐNG | TRỐNG* | TRỐNG |
| 01-09 | TRỐNG* | TRỐNG | TRỐNG* |
| 01-10 | TRỐNG | TRỐNG | TRỐNG |
| 01-11 | TRỐNG | TRỐNG* | TRỐNG |
| 01-12 | TRỐNG* | TRỐNG | TRỐNG* |
| 01-13 | TRỐNG | TRỐNG | TRỐNG |
| 01-14 | TRỐNG | TRỐNG* | TRỐNG |
| 01-15 | TRỐNG* | TRỐNG | TRỐNG* |

Slug có chữ "tạm" (cl-fbi-mafia-luat-su, ck-lai-suat-tiet-kiem-12-2026, mim-thiet-bi-doi-cap-nhat) sẽ đổi khi
Lead chốt đề. Ceausescu 25/12 là ngoại lệ ngách đã được duyệt. Ngày 15-18/12 đã có 9 Long hẹn giờ nên 4 ngày đầu
vượt mức 1/ngày; từ 19/12 mới là nhịp thực tế.

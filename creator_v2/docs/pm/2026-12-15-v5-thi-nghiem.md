# Sổ thí nghiệm v5 (15/12/2026)

Refs #763. Nguồn: đề xuất v5 và chốt của chủ kênh ngày 15/12. Đây là sổ ghi, không phải cổng: không thí nghiệm nào chặn việc dựng hay đăng.

## Cách đọc sổ

- Thứ tự chạy: 5, 8, 1, 4, 6, rồi 2 (chạy trên Long CL kế tiếp).
- Thí nghiệm 7 (giọng người) đã bỏ theo chủ kênh 15/12. Không làm linh vật/nhân vật đại diện (mascot).
- So sánh giữa hai Long khác đề chỉ có giá trị "gợi ý" (indicative): không đăng hai lần cùng một đề, nên nhánh A thường là trung vị 3 Long cùng dạng gần nhất của kênh, đọc ở cùng mốc giữ chân. n từ 1 đến 3 chỉ cho biết hướng.
- Shorts: mỗi nhánh từ 5 Short trở lên, đọc trung vị lô và tỉ lệ vượt 1000 view/24 giờ, không phán từng Short.
- Viết dự đoán trước khi đăng (dòng trong `output/ops/predictions.jsonl`, thêm trường tự do `exp`, `arm`, `label`).

## Nơi ghi số liệu

| Loại | Nơi ghi | Lệnh |
|---|---|---|
| Thumbnail Test & Compare | `data/ab_log.json` | `python scripts/ab_log.py add ... --exp 4 --angle "<góc>"`, rồi `record` khi đến hạn |
| Shorts lab | `output/ops/shorts_lab.jsonl` | `python scripts/shorts_lab.py add ... --exp 6 --arm B` |
| Dự đoán Long | `output/ops/predictions.jsonl` | dòng có `topic`, `check`, `pred.views_7d` cộng `"exp": N, "arm": "A|B"` |
| CTR theo nguồn (Studio) | `data/analytics/ctr_by_source_<ngày>.json` | Lead đọc trong Studio |

Cờ `--exp`, `--angle`, `--arm` của `ab_log.py` và `shorts_lab.py` đến từ PR #825 (chưa merge tại thời điểm viết). Trước khi merge, ghi `exp6-B` vào chữ của `--format` và ghi góc vào chữ của `--variant`.

## Bảng thí nghiệm

| # | Giả thuyết | Nhánh | Video | Chỉ số | Ngày đọc | Ghi ở | Kết quả |
|---|---|---|---|---|---|---|---|
| 5 | Kênh yếu vì bao bì hay vì phân phối? | Chỉ đọc, không đổi gì: 10 Long gần nhất mỗi kênh CL, MIM, CK | 30 Long | CTR và số hiển thị theo nguồn (Home, Suggested, Search, External), AVP; thêm tỉ lệ view từ tìm kiếm của 10 Short | 15/12 đến 17/12 | `data/analytics/ctr_by_source_*.json` + bảng trong sổ này | _chưa có_ |
| 8 | Mở đầu Shorts đã đủ nhanh chưa (từ đầu tiên, khoảng lặng, tốc độ nói)? | Đo các Short lab đã đăng (khoảng 45) | Short còn `final.mp4` | Từ đầu tiên (giây), khoảng lặng trên 0,3 giây, từ/giây trong 3 giây đầu, cắt/10 giây; ghép view 24 giờ | chạy 17-18/12, ghi 18/12 | `output/ops/stier_opening/` + bảng trong sổ này | _chưa có_ |
| 1 | Một câu hứa sau cold open giúp giữ chân | B: câu hứa trong khoảng 90 giây đầu sau cold open. A: bản không có | CL: `cl-ceausescu-25-12-1989` (A) và `cl-fbi-mafia-luat-su` (B); CK: Long tiệm vàng (B) so với Long ứng dụng vay hoặc trung vị 3 Long gần nhất (A) | Giữ chân ở 0:30 và 3:00, AVP; dự đoán B hơn A từ 5 điểm | 72 giờ và 7 ngày sau mỗi lần đăng (dự kiến đầu đến giữa tháng 1) | `predictions.jsonl` với `exp:1` | _chưa có_ |
| 4 | Ba góc thumbnail (nghịch lý con số, lợi ích hoặc câu hỏi, trước và sau) hơn ba biến thể cùng bố cục | Ba biến thể trong Test & Compare, mỗi biến thể một góc | CL Ceausescu (khoảng 25/12), MIM giao đồ ăn "3 phút", CK chênh lệch tiệm vàng | CTR; "Winner" hoặc chênh từ 0,3 điểm; "chưa kết luận" vẫn chấp nhận. Đọc trước kết quả test cũ (Bao Thanh Thiên) làm mốc | bắt đầu 21-26/12, đóng muộn nhất 08/01 | `data/ab_log.json` (`--exp 4 --angle`) | _chưa có_ |
| 6 | Short có khung "leo thang" giữ người xem tốt hơn | B: khung leo thang (giải pháp, lỗi, giải pháp tệ hơn, phi lý). A: lô lab đã đăng | Từ 5 Short B mỗi kênh CK, MIM, CL | Trung vị view 24 giờ của lô và tỉ lệ trên 1000; ngưỡng B từ 1,5 lần A | bắt đầu 19-21/12; đọc lô 28/12 và 04/01 | `shorts_lab.jsonl` (`--exp 6 --arm B`) | _chưa có_ |
| 2 | Quay lại cảnh mở ở khoảng 50% bài, kèm dữ kiện mới, giữ người xem | B: có callback. A: Long CL liền trước (khác đề, chỉ gợi ý) | Long CL kế tiếp, ưu tiên `cl-fbi-mafia-luat-su`; Ceausescu chỉ khi chương giữa chưa dựng | Giữ chân quanh 45-55% và 2 phút cuối; ngưỡng từ 3 điểm | 7 ngày sau đăng | `predictions.jsonl` với `exp:2, arm:B` | _chưa có_ |

## Quy tắc đi kèm

- Thí nghiệm 5 xong (có ghi chú kết luận "bao bì", "phân phối" hoặc "cả hai" cho từng kênh) trước khi dựng Test & Compare cho video mới.
- Thử thumbnail trên video cũ: chủ kênh đã cho phép, nhưng chỉ mở sau khi thí nghiệm 4 đóng, từng video một và báo chủ kênh từng lần.
- Chưa xếp lịch trong đợt này: thí nghiệm 3 (vẽ cơ chế kiểu PolyMatter) và 9 (tiêu đề Short một mệnh đề).
- Nhắc ngày đọc nằm trong `scripts/weekly_rhythm.py` (chạy mỗi thứ Hai).

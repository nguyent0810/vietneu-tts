# Bảng thắng / thua / đang thử, 3 kênh FS, BUD, VSD (21/12/2026)

Dùng cho runbook Lead. Chỉ đọc và tính, không đụng YouTube ngoài truy vấn Analytics chỉ đọc cho VSD.

## 0. Nguồn, cách đọc, giới hạn

- Studio xuất 21/12 (FS 13:28, BUD 11:26): `output/cl_staging/analytics/2026-12-21/{fs,bud}/videos.csv`. Kỳ 28d = khoảng 24/11 đến 21/12; kỳ 7d = 7 ngày gần nhất. AVP ghi theo phần trăm (có thể trên 100% vì xem lặp).
- Ghép khuôn: video id -> `uploaded.json` -> `plan_*.json` (lane, style, batch_id, test_cell). Short ghép được 99% số view 28d (FS 1.633.485/1.645.732; BUD 59.489/60.217). Long hầu như không có lane/style trong plan; nhóm Long theo tiền tố id plan (`L_fs_*`, `L_bud_*`, `L_bw_*`).
- Ngưỡng theo ADR-0017: bài trúng = vượt 10k view/tuần và AVP >= 1,3 lần trung vị AVP của nhóm cùng độ dài (trung vị 28d, bài đăng trong 75 ngày: FS <15 s = 147,5%; 15-30 s = 114,2%; 30+ s = 101,4%. BUD 15-30 s = 82,0%; 30+ s = 72,1%). Luật dừng khuôn: 14 ngày gần nhất có >= 6 bài, trung vị dưới sàn, không bài nào vượt 3 lần sàn. Sàn FS 1.000 view; sàn BUD = trung vị short cùng cửa sổ (tính được 356 view, 58 bài đăng từ 07/12).
- VSD: không có Studio, chỉ API Analytics (đã truy vấn video 01/11 đến 21/12, chỉ đọc) cộng `api_week_w50_w51.json`.
- Giới hạn: (1) Studio cắt 500 dòng cho 28d và lifetime; BUD lifetime thiếu nhiều bài cũ nên không dùng. (2) CTR của Short BUD trong CSV thường là 0,0, coi là UNKNOWN (CTR kênh BUD 28d 3,4%; Short feed chiếm 91,5% nguồn). (3) Bài đăng dưới 14 ngày chưa đủ 28d, đọc là tạm thời. (4) Nguồn traffic từng bài: UNKNOWN (CSV chỉ có CTR/impressions theo bài).
- Dự đoán đã tới hạn mà chưa chấm: KHÔNG CÓ. Trong 53 dòng `output/cl_staging/ops/predictions.jsonl`, hạn sớm nhất là 24/12/2026 (xem mục 4). Không có dòng nào có check <= 21/12.

Bảng tổng kênh (Studio 21/12, 28d):

| Kênh | Short có view | View Short | Bài Short >= 10k | Long có view | View Long | Sub 28d (Short / Long) |
|---|---|---|---|---|---|---|
| FS | 414 | 1.645.732 | 30 | 86 | 160.285 | 685 / 228 |
| BUD | 312 | 60.217 | 0 | 72 | 3.001 | 338 / 12 |
| VSD | 27 Short tiếng Việt có view (API 01/11-21/12) | w51 (14-20/12) 6.227 view/20 video (API) | 0 | Không có Long | - | 2 sub w51 (API) |

Tuần 15-21/12 (cột 7d): FS có 7 Short >= 10k view, 19 Short >= 3k; BUD có 0 Short >= 10k, 1 bài >= 3k, 2 bài >= 1k.

---

## 1. FS (Phong Thủy)

### 1.1 Short, THẮNG

Số trong ngoặc: n bài / trung vị view 28d / bài >= 10k / AVP 28d trung vị / CTR 28d trung vị. Mọi số lấy từ videos.csv ghép plan.

| Khuôn / làn | Số liệu | Vì sao thắng (ADR-0017) | Ví dụ |
|---|---|---|---|
| `ngaytot` + `month_sheet` ("Tháng X năm Y ngày nào tốt để làm nhà/cưới hỏi/khai trương", bảng 10 s) | 5 bài, trung vị 36.404, 4/5 >= 10k, AVP 277%, CTR 12,7%, tổng 208.545 view. Lifetime 4 bài trung vị 63.238, tất cả >= 10k | AVP gấp 1,88-2,05 lần nhóm <15 s; bền nhất: bài 18/11 vẫn 26.328 view trong 7d mới nhất | Lh1FDqkkt_k 77.237 view 28d (AVP 277%, CTR 15,8%, 45 sub); 2Dym67_YhAg 36.404 (AVP 302%); W7YbiMc__PQ 30.321 (AVP 301%) |
| `tuoi` + `yeartable` đề "Năm 2027: tuổi nào ..." (bảng, 10-16 s, có chìa khoá tuổi) | 64 bài (đăng 15/10-25/11), trung vị 28d 1.608, 12 bài >= 10k, tổng 800.151 view, AVP 124%, CTR 5,5%. Lifetime 66 bài, trung vị 10.860, 34 bài >= 10k | Tập trung view vào vài bài: top 5 = 480k. Bài top có AVP gấp 1,4-1,8 nhóm | qUvNmKZgmlM 180.396 (AVP 190%, 80 sub); Gj-IfYRso1c 108.116 (AVP 263%); QnvlHMyIxWs 77.066 (39 sub) |
| `hoangdao_daily` + `daytable` bám sự kiện lịch (Tam Nương, Chủ Nhật) | 53 bài, 10 bài >= 10k. Bài đăng 30/11-19/12: 20 bài, trung vị 6.363, max 43.577 | Chỉ thắng khi có mốc lịch cụ thể: Tam Nương 11/12 đạt 43.577; bài ngày thường trung vị thấp (xem 1.2) | wvaMoRLLQOE 43.577 (Tam Nương 11/12); vnhAEr6rwNw 10.802 trong 3 ngày (Chủ Nhật 20/12, AVP 162%); _mcSJ2OzNk4 15.954 |
| `tuoi` + `wheel` (vòng 10 s, 3 tuổi) | 3 bài, trung vị 7.310, 1 bài >= 10k, mới 1-9 ngày tuổi | Tạm thời (xem 1.3, đang thử) | Tam hợp tháng Chạp rR3uPtC9sak; XpZt-WnNGpc "Tam Tai 2027 năm cuối" 6.753 chỉ 1 ngày |
| `tuoi` + `shift` ("Đổi vận 2027: 3 tuổi lên, 3 tuổi chững", lô `fs_dauto_1218`) | 1 bài, 14.671 view sau 2 ngày, AVP 166% (gấp 1,13 nhóm <15 s) | Chưa đủ ADR (AVP dưới 1,3 lần); cần 2-3 bài cùng khuôn mới chắc | xDpIG1tFFVs |

Nguồn trùng khớp: `000_w51_performance_3kenh.md` mục 1.4 (ngày tốt giảm chậm nhất, yeartable -81%/bài do sóng tắt).

### 1.2 Short, THUA (nên dừng hoặc đổi khuôn)

Dùng trung vị 28d (bài đăng đã qua 21 ngày) và trung vị lifetime. Tất cả đều là khuôn đã ngừng đăng (bài cuối đăng 13-20/11), nên mục này là danh sách "đừng làm lại".

| Khuôn / làn | Số liệu | Ghi chú |
|---|---|---|
| `tuoi` + `hongchi` | 25 bài, trung vị 28d 8, trung vị lifetime 1.412, AVP lifetime 59%, CTR 1,3%; 2 bài >= 10k | Dưới sàn 1.000 view ở 28d; AVP dưới nhóm; bài cuối 27/10 |
| `tuoi` + `decade_grid`, `tuoi` + `decade_han_grid` | 4 + 2 bài, trung vị 28d 148 và 30; AVP 99% và 62% | Bài cuối 19/11 |
| `ngaytot` + `yeartable` (khuôn cũ) | 6 bài, trung vị 28d 16; lifetime 12.828 (cao, bài ra sóng đầu rồi tắt) | Khuôn đúng của ngày tốt là `month_sheet`, không phải `yeartable` |
| `tuoi` + `laban` | 6 bài đăng gần, trung vị 28d 23,5, AVP 87%; (13 bài lifetime trung vị 24.642 nhờ vài bài trúng cũ) | Không còn kéo view 28d |
| `lich` + `laban` | 4 bài, trung vị 28d 115,5; lifetime 6 bài 6.944 | Dừng |
| `congiap_thang` (wheel_12chi_3d, yeartable) | 3 bài, trung vị 8-17, AVP 43-69% | Dừng; đúng với kế hoạch thay bằng thẻ 7 s (`fs_c7_*`, mục 1.3) |
| `t10moi` + `yeartable` | 3 bài, trung vị 28d 16 (lifetime 5.646, 1 bài 44.411) | Sóng ngắn |
| `nhao` + `oilpaint`, `kinhdich_game`, `nguhanh` | trung vị 28d 0 (nhao 3 bài, lifetime 1.099); Ngũ Hành 23 bài chưa có số; kinhdich_game 412 view | Dừng, đã ghi trong ADR sổ thất bại |

Luật dừng khuôn (14 ngày gần nhất, bài đăng từ 07/12, n >= 6, trung vị dưới 1.000, không bài nào vượt 3.000): KHÔNG khuôn FS nào chạm. Kiểm tra: `tuoi|month_sheet` n=17 trung vị 1.535; `tuoi` + `split` n=8 trung vị 2.668; `hoangdao_daily|daytable` n=13 trung vị 5.739. Nhóm gần ngưỡng nhất: `lich|calendar` n=4 trung vị 1.142, `lich|bars` n=2 trung vị 498 (chưa đủ 6 bài).

Nhóm "thua trong lô còn chạy" (báo trước, chưa tới luật dừng): `tuoi|month_sheet` (sinh năm 19xx tháng Chạp, 26 bài, trung vị 28d 2.595, max 5.677, 0 bài >= 10k, CTR 3,5%): ổn định nhưng không trúng; `tuoi|unit_grid` (4 bài, trung vị 1.558, AVP 127%); `nam_sinh_menh|ledger` (12 bài, trung vị 2.453, 0 bài >= 10k, CTR 7,6%): sổ cái nền.

### 1.3 Short, ĐANG THỬ

| Thử nghiệm | Giả thuyết (từ plan/predictions) | Tình hình 21/12 | Hạn đọc |
|---|---|---|---|
| Thẻ 7-10 s con giáp `fs_c7_0106` đến `fs_c7_0111` (6 bài, lane `con_giap_card`), thay làn thua "tháng X N ngày hoàng đạo" | Trung vị >= 1.000 view/7d, ở lại 35-60% (dự đoán 7d 1.000-10.000) | Lịch hẹn 06-11/01/2027, chưa công khai; UNKNOWN | 13/01/2027 đến 18/01/2027 |
| `fs_tet_0204_donglo` (bản 34 s "Nhưng đừng lo" + 3 mốc có tên, `trial_miles`) | Thắng nếu >= 1,5 lần trung vị lô tra cứu 10 s mùa Tết | Hẹn 04/02/2027; UNKNOWN | 11/02/2027 |
| Lô `fs_dauto_1218`: `shift` (1 bài, 14.671 view/2 ngày) và `yearsao` (1 bài, 1.894 view/3 ngày, AVP 114%) | Đổi khuôn Năm 2027 sang "đổi vận 3 tuổi lên/chững" và sao theo năm | Mới 1-3 ngày tuổi, chưa kết luận; shift sớm có tín hiệu | ~28/12 (kế hoạch cứu 18/12 đo lại 28/12) |
| Lô `fs_tt_kl_1217` (Tam Tai/Kim Lâu, `tuoi` + `wheel`) | 1 bài đã đăng: XpZt-WnNGpc 6.753 view sau 1 ngày | Chưa đủ mẫu (cần >= 5) | ~28/12 |
| Lô `fs_dot5_1208` cũ: `tuoi` + `split` 7 bài trung vị 2.230 (max 8.939, "Nam mạng sao Thái Bạch 1952" AVP 141%); `tuoi` + `wheel` 2 bài trung vị 8.835 | Chia nam/nữ trong một bảng (ADR: gộp hai giới vào một bảng, không tách tiêu đề) | `split` chưa bài nào >= 10k; `wheel` tốt hơn `split` về trung vị | Đọc lại 28/12 theo cohort đăng |
| Cứu FS 18/12: tăng Tam Tai/Kim Lâu, kéo Short Tết lên cuối 12 | Khôi phục view/ngày từ 27-37k lên mức 80k tháng 12 | API w51: 36k/ngày so 68k/ngày w50 (-47%); xem báo cáo w51. Bài mới 14-18/12 (22 bài) gom 61,7k view/5 ngày | ~28/12 |

Số Short mới 14-21/12 vẫn giữ AVP (trung vị 28d ~140% với `month_sheet`), mất ở mặt phân phối.

### 1.4 Long FS

Số Long 28d: 86 bài có view, tổng 160.285 (chủ yếu 3 bài Oct và `L_fs_tv06`). Số bài >= 3k: 4. CTR/AVP là 28d từ CSV.

THẮNG:

| Khuôn | Số liệu | Ví dụ |
|---|---|---|
| Long ngắn 5-6 phút "Tuổi X Năm 2027: ..." (3 tập đầu `L_fs_02`, `03`, `04`, đăng 04-07/10) | 28d: 63.743 / 41.174 / 19.039 view, CTR 4,6% / 5,4% / 7,9%, AVP 37-45%, sub 58 / 40 / 32. Hai tập còn lại cùng loạt (`L_fs_01` 7 phút, `L_fs_05` 5 phút) chỉ 593 và 619: khác nhau ở tuổi, không phải khuôn | wZxE9rMpzq4 Tuổi Sửu 2027 (63.743, 58 sub); Io70QtQ1yP8 Tuổi Mùi (41.174); 5FTNNixQVCQ Tuổi Tuất (19.039) |
| Tử vi trọn đời theo năm sinh `L_fs_tv06` (Kỷ Mùi 1979 "Tuổi 49 gặp năm tuổi") | 18.449 view 28d, CTR 9,5%, AVP 28%, 66 sub (Studio scorecard: 10.480 view/14 ngày). Các tập cùng dòng: tv01-tv05 chỉ 71-1.702 view (tv05 Đinh Mùi 1967 1.702, CTR 10,0%) | ugM7qiGeCNQ; VELAv4AlON8 |

Nhận định: CTR 9,5-10% trên hai bài tv05/tv06 là mức gói thumbnail/tiêu đề tốt; tv06 thắng vì năm sinh phổ biến (49 tuổi gặp năm tuổi).

THUA / dưới chuẩn (Long FS bài đăng từ 04/12, bước trung vị):

| Khuôn | Số liệu | Ghi chú |
|---|---|---|
| `d25_dongho` (Long 7-22 phút theo năm sinh/tuổi 2027, lô 04-19/12) | 16 bài, trung vị 142, max 361, tổng 2.296, CTR 0,8-4,9%, 5 sub | Trung vị dưới 150 view sau 2-17 ngày: nên dừng hoặc đổi khuôn (ADR, nhưng bài còn trẻ) |
| `L_fs_484_*` dòng hồ (3 bài, 11/28-12/05) | trung vị 229, max 470 | |
| `thang_am` (Tuổi X tháng 10/11 âm lịch, 6-7 phút) | 15 bài, trung vị 243, max 2.083 (Mão tháng 10 âm, CTR 8,4%), tổng 5.268, 7 sub | CTR không thấp hẳn nhưng AVP 16-40%; chỉ thắng khi nhắm đúng ngày sự kiện |
| Long 30 phút kiến thức/phong thủy (`L_fs_01..27` trừ 3 bài thắng `02/03/04`, 24 bài có số 28d) | trung vị 28d 125 (tính lại 21/12 từ uploaded.json + videos.csv), CTR 2-10% | Ví dụ: `L_fs_09` Hướng nhà (13), `L_fs_24` Huế (5), `L_fs_25` Tần Thủy Hoàng (12): view dưới 20 |

ĐANG THỬ (Long FS):

| Thử nghiệm | Giả thuyết | Tình hình | Hạn đọc |
|---|---|---|---|
| `L_fs_tet2027` (IEssEiE6Nko, Long tra cứu mùa Tết 20 phút) | Dự đoán 7d 300-3.000, 28d 1.500-15.000, CTR 3-8%, AVP 15-30% | Chưa công khai trong CSV 21/12; UNKNOWN | 16/01/2027 |
| `L_fs_dem_thuy` (Đêm nghe mệnh Thủy) | Pilot dạng mới, đồng cảm theo mệnh; 7d 80-800 | UNKNOWN (hẹn) | 13/01/2027 |
| `L_fs_t12_mui`, `L_fs_t12_ty` (Long tháng x tuổi, 21-22 phút) | 28d 400-4.000 | UNKNOWN (hẹn) | 26/01 và 28/01/2027 |
| Dòng "Long 2027 tuổi" mới 2027_* (3 bài, 08-14/12: Thân Tý Thìn 375, Tỵ Dậu Sửu 72...) | Cụm tam hợp | trung vị 186; xem bảng THUA phía trên (nhóm Long tam hợp 2027 chưa đủ số) | - |

---

## 2. BUD (Phật Giáo)

### 2.1 Short, THẮNG

BUD chưa có bài trúng theo ADR-0017 (0 bài >= 10k ở 28d và 7d; bài cao nhất 3.116 view). Trung vị 28d của short BUD bài đăng trong 21 ngày: 356. Có tín hiệu tương đối:

| Khuôn / làn | Số liệu | Ghi chú |
|---|---|---|
| `hoa_ra_la` + `v2_scenes` (đa cảnh 30-45 s, lô `BV2_B`) | 4 bài, trung vị 144,5 nhưng 1 bài 3.116; `BV2_B` n=2 trung vị 1.588 | Một bài kéo: 4cUhT2SEXQM "Sao tóc tượng Phật lại xoắn tròn?" 3.116 view/7 ngày, AVP 101% (gấp 1,41 nhóm 30+ s), 10 sub, CTR Short 2,0%; 4 bài còn lại cùng khuôn: `BV2_A` bud_v2_mavuong 179, `BV2_TN6` 110, `muon_loai` 660, `tien_than` 347. Bỏ bài đầu, 4 bài còn lại trung vị ~263. Chưa đủ để thay khuôn nền |
| `tuong` + `ai_cards`, `bud_list3_w48` (liệt kê "kinh kể mấy ...") | 6 bài, trung vị 28d 704, max 1.301 ("Bốn cảnh già, bệnh, chết, tu sĩ..." AVP 167%, gấp 2,04 lần nhóm) | Dẫn đầu nhóm cũ về AVP, vẫn dưới 3 lần sàn |
| `tuong` + `statue_cards` (thẻ tượng) | 54 bài, trung vị 259, max 1.164 (5ugp89QXVSs, 21 sub). Sub/1k view cao hơn thẻ AI: 3,6 so 2,2 (w51), 8,8 so 4,1 (w50) | Khuôn nền, giữ sub tốt hơn thẻ AI |

Tóm lại BUD đang ở dạng "nền 300-1.000 view/bài, không có bài vượt": đúng với ADR-0017 mục 4.

### 2.2 Short, THUA

Sàn BUD là trung vị window (356). Luật dừng khuôn (14 ngày, n >= 6, trung vị dưới sàn, max <= 3 x 356 = 1.068):

| Khuôn | Số liệu | Kết luận |
|---|---|---|
| `doi` + `ai_cards` (lô `DOT5_doi`, "đời thường của Phật", đăng 16-19/12) | 10 bài, trung vị 319,5, max 971; 28d tạm thời | CHẠM luật dừng trên số tạm thời (bài mới 4 ngày tuổi, lô DOT5). Đọc lại 28/12 trước khi dừng |
| `tuong` + `ai_cards` (DOT3/DOT4) | 22 bài trung vị 437, max 1.084 | Không dừng (max > 3 lần sàn) |
| `tuong` + `statue_cards` | 20 bài trung vị 343, max 1.164 | Gần sàn; không chạm luật vì max vượt 1.068 |
| Khuôn Oct-Nov cũ: `oilpaint` (19 bài), `dustbeam` (19), `lightfield` (21), `silence` (20), `inkwash` (17) của lane `tuong` | Trung vị 28d 0-1 (lifetime 772-977, max 2.666) | Đã ngừng đăng từ 11-15/11; không tái dùng |
| `niem` + `statue_cards`, `kinh_chu` + `statue_cards`, `doi_song`, `phap`+* (Pháp/Kinh chữ/Niệm) | trung vị 28d 0-10 | Dừng (đúng với ADR: mệnh đề khái niệm 3-12 view) |
| Các ô TN: `TN1_statement`/`TN1_question` (trung vị lifetime 0), `RP27` (22 bài, 0), `W47_tuong_story` | không bài vượt 1.001 | Đã đóng |

### 2.3 Short, ĐANG THỬ

| Thử nghiệm | Giả thuyết | Tình hình | Hạn đọc |
|---|---|---|---|
| Lô `BV2_A/B/C/TN6` (Short v2, 30-45 s, đa cảnh, vẽ đè) | Đa cảnh + hook sự việc đủ phá trần 1.000. Dự đoán `bud_v2_mavuong`: 7d 400-3.000, ở lại 30-45% | `bud_v2_mavuong` (wx4413NrHQc, đăng 18/12): 179 view tới 21/12, AVP 75%: dưới dải dự đoán, chưa tới hạn | 27/12/2026 |
| `DOT5_doi` vs `DOT5_tuong` (16-19/12) | So thẻ AI "đời" với thẻ tượng | `DOT5_tuong` 4 bài trung vị 829, `DOT5_doi` 10 bài trung vị 320: lô tượng đang nhỉnh | ~28/12 |
| Lô `hoa_ra_la` "vì sao ... hình tượng" nhân bản từ bài tóc xoắn | Cần >= 3 bài cùng mẫu; hiện 4 bài `hoa_ra_la`, 1 bài trúng | Mới có 1 tín hiệu | ~28/12 |

### 2.4 Long BUD

Long BUD gần như không phân phối: 72 bài có view 28d, tổng 3.001 view, 12 sub, 0 bài > 640. Tuần 15-21/12: 30 bài có view, tổng 578.

THẮNG: không có. Bài cao nhất bài đăng 11-12/2026: `L_bud_P3_ananda` 143 (CTR 4,0%, AVP 20%); Châu Lợi Bàn Đặc j7loVvpz36g 134 view/5 ngày (CTR 3,5%, AVP 8%); Đề Bà Đạt Đa 132 (CTR 5,2%, AVP 26,5%).

THUA (dưới 100 view sau trên 10 ngày):

| Khuôn | Số liệu |
|---|---|
| `L_bud_NN` 30 phút "Lời Phật dạy về ..." | 26 bài, trung vị 28d 4,5, max 140 (đăng 02/10-14/12) |
| `L_bw_*` đêm nghe 65-69 phút (ember_long: khó ngủ, buông thư, A Xà Thế, Paṭācārā) | 5 bài, trung vị 68, max 128, CTR 2,6-5,3%, AVP 6-20% |
| Tụng kinh Pali 7 giờ, Kinh chiều | 100 và 79 view |
| Truyện Tiền Thân `tt01..03` (47-57 phút, 18-29/10) | 0-2 view |

ĐANG THỬ (Long BUD, chưa tới hạn): `L_bw_f2_thucgiac` (xem mục 4), `L_bud_adida` (30/12), `L_bw_c3_capcodoc`, `L_bud_vuoan`, `L_bud_ngaquy` (29/12), `L_bw_a3_giadinh` (31/12), `L_bud_tyluuly` (13/01), `L_bud_thanhdao` (22/01), `L_bud_dhaniya` (23/01), `L_bud_nanda` (20/01). Giả thuyết chung: Long nghe BUD có nền 13-150 view/tuần; mốc vía/lễ + tên nhân vật quen đẩy lên 60-300 view/7d. Hiện chưa có số cho các bài này trong CSV 21/12 (hẹn giờ/chưa tới).

---

## 3. VSD (Văn Sử Địa)

Số lấy từ API Analytics (chỉ đọc, `output/cl_staging/analytics/2026-12-21/api_week_w50_w51.json` khóa `vsd` và truy vấn video 01/11-21/12). Chỉ Short; kênh chưa đăng Long (video dài nhất 132 s). Không có CTR/impressions: UNKNOWN. Kênh mới được mở phân phối Short từ 15/12.

Tổng: w50 28 view (9 video); w51 6.227 view (20 video), AVP trung vị 54,3%, 2 sub. Đợt 17-23/11: 14 Short, mỗi bài 142-1.231 view (tính 01/11-21/12), rồi gần như không có phân phối tới 14/12 (1-14 view/ngày). Đợt 16-19/12: 13 Short.

### 3.1 Short, THẮNG (tương đối, chưa có luật VSD riêng)

Chưa có bài vượt 10k, không có ADR riêng cho VSD, nên chỉ ghi bài dẫn đầu và dạng:

| Dạng | Số liệu | Ví dụ |
|---|---|---|
| Câu hỏi "vì sao / có thật / hay" về di tích, giai thoại (bài đăng 16-19/12) | 13 bài, trung vị 393 view, top 5 = 1.029 / 888 / 730 / 717 / 672 | loYygKRXgK8 "Áo dài từng bắt đầu từ một tờ lệnh?" 1.029 (AVP 28%); ykjLIph0QC4 "Chùa Một Cột" 888 (AVP 51%); 8udE3NoAq9g "Hồ Hoàn Kiếm hay hồ Lục Thủy" 730 (AVP 62%) |
| Dạng giữ người xem cao (AVP) | iemMI8S3XCU "Hồ Quý Ly ra tiền giấy trước châu Âu" 268 view, AVP 132%, 1 sub; tr6-1Xd3L-A Huyền Trân 373 view, AVP 74% | Hai bài này AVP tốt nhưng view thấp |

### 3.2 Short, THUA

| Dạng | Số liệu |
|---|---|
| Bài nối "ngắn rồi tắt" ở đợt 17-23/11: `viq3l0arhc4` Hoàng Thành Thăng Long 142; `_tp8r4wbCJk` Sông Cửu Long 555; bVIJcCtiLqo Tây Sơn ăn Tết sớm 422 | Dưới ~600 sau 4 tuần (viq 142 chỉ ví dụ thấp nhất) |
| Đợt 16-19/12 thấp: `FJqLtmfpqYY` trầu cau 51 (AVP 54%); `H-KydoHrl6Q` Lý Chiêu Hoàng 16; `AbJF1Zxvgcw` Nam Việt hay Việt Nam 93 | Mới 2-5 ngày tuổi, chưa kết luận |
| 13 video tiếng Anh cũ (Top 10 Rock Bands, 2025) | 1-6 view: kênh cũ, không liên quan |

Không đủ n để chấm luật dừng cho VSD (chưa có sàn). Sàn tham chiếu nên đặt trong 2-3 tuần tới từ trung vị ~390.

### 3.3 ĐANG THỬ (VSD)

| Thử nghiệm | Giả thuyết | Tình hình | Hạn đọc |
|---|---|---|---|
| Lô 3 (`vsd_l3_*`, 5 bài: quangtrung, thapcham, lelai, cuadong, songgianh) | Khuôn lô 3 (lời agy, vòng lặp, cine v3, mở bằng câu hỏi). Dự đoán 7d 150-2.000 | Chỉ `cuadong` (z5Uj04jTvUk, đăng 17/12 11:00, 16 s) công khai: 626 view/4 ngày, AVP 63% (dải dự đoán 65-105%, 7d 150-1.500); 4 bài còn lại UNKNOWN (hẹn) | 24/12 (cuadong), 27/12 (songgianh), 29/12 (quangtrung), 01/01, 03/01/2027 |
| `vsd_ht_huynh`, `vsd_ht_nguyen` (đề dòng họ) | Đối thủ Hoàng->Huỳnh 132k; dự đoán 7d 300-5.000, 28d 500-15.000 | UNKNOWN (hẹn) | 05/01, 07/01/2027 |
| `gt_*` lô 3 giai thoại (6 bài card/nocard) | Giai thoại nhân vật quen + đảo chiều + câu bình; ở lại 35-60%, 7d 500-8.000 | UNKNOWN (hẹn) | 09/01 đến 19/01/2027 |
| `gt4_*` (6 bài, TN6 leo thang vs đối chứng, 74-85 s), `gt5_*` (12 bài, 75-81 s) | So card vs nocard, "leo thang" vs "đối chứng" | UNKNOWN (hẹn) | `gt5` 08/01 đến 30/01; `gt4` 21/01 đến 31/01/2027 |

---

## 4. Dự đoán (`output/cl_staging/ops/predictions.jsonl`): đã tới hạn mà chưa chấm

Kết luận: không có. Hạn sớm nhất là 24/12/2026 (3 ngày nữa). Danh sách gần hạn nhất và số tạm tính (chỉ để đối chiếu, KHÔNG chấm):

| Dự đoán | Hạn | Số tới 21/12 | Dải dự đoán | Tạm đọc |
|---|---|---|---|---|
| `L_bw_f2_thucgiac` (NA8eovOEbTA, BUD Long đêm nghe 101 phút, đăng 17/12) | 24/12 | 83 view (7d), CTR 3,87%, AVP 4,3% | 7d 40-150; CTR 2-5%; AVP 8-20% | Views và CTR trong dải; AVP dưới dải (4,3 < 8) |
| `vsd_l3_cuadong` (z5Uj04jTvUk, VSD Short 16 s, đăng 17/12) | 24/12 | 626 view/4 ngày, AVP 63% | 7d 150-1.500; AVP 65-105% | Views trong dải; AVP sát cận dưới |
| `bud_v2_mavuong` (wx4413NrHQc, BUD Short v2, đăng 18/12) | 27/12 | 179 view/3 ngày, AVP 75% | 7d 400-3.000; ở lại 30-45% | View đang dưới dải; AVP 75% cao hơn "ở lại" dự đoán (khác đơn vị, không so trực tiếp) |
| `vsd_l3_songgianh` | 27/12 | UNKNOWN (chưa công khai) | | |
| `vsd_l3_quangtrung`, `L_bw_c3_capcodoc`, `L_bud_vuoan`, `L_bud_ngaquy` | 29/12 | UNKNOWN | | |
| `L_bud_adida`, `L_bw_a3_giadinh` | 30/12, 31/12 | UNKNOWN | | |

Còn lại 43 dòng hạn 01/01/2027 đến 11/02/2027: đủ số `gt*`, `gt4_*`, `gt5_*`, `vsd_ht_*`, `fs_c7_*`, `L_fs_*`, `L_bud_*`.

Ghi chú: các dòng `bud_v2_mavuong`, `fs_c7_*`, `fs_tet_0204_donglo` không có `video_id` trong dòng prediction; `video_id` lấy bằng `uploaded.json` (id plan -> video id).

---

## 5. Việc Lead nên làm trước 28/12 (đề xuất, không thực thi)

1. FS: làm thêm `ngaytot|month_sheet` (tháng Chạp/Giêng: nhập trạch, khai trương, xuất hành) và đào lại họ "Năm 2027: tuổi nào ..." yeartable (đã dừng từ 25/11, bài top vẫn >10k/tuần); đọc lại `shift`, `wheel` ngày 28/12.
2. FS Long: dừng `d25_dongho` (16 bài, trung vị 142) hoặc đổi khuôn; giữ khuôn Tử vi trọn đời năm sinh phổ biến (tv06, CTR 9,5%).
3. BUD: không dừng lô `DOT5_doi` vội (4 ngày tuổi); đọc lại 28/12; làm thêm `hoa_ra_la` "vì sao ... hình tượng" để kiểm chứng; chưa đầu tư thêm Long BUD ngắn hạn.
4. VSD: giữ vòng tự động; đặt sàn VSD sau 2-3 tuần số; kênh chưa có Long.
5. Lấy lại Studio FS/BUD sau 28/12 để đo theo cohort ngày đăng.

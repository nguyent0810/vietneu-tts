# Short nào đang thắng: FS + BUD (28 ngày 31/10–27/11/2026)

Ngày đo: 28/11/2026. Chỉ đọc số liệu, không đụng YouTube. Mục đích: Lead lên lô Short 08/12–31/12.

## 0. Nguồn và giới hạn

- Lệnh chính: `hf_shorts_report.py 2026-10-31 2026-11-27 --json <scratch>/r28.json` (Analytics + videos.list). Script gốc lỗi `KeyError: 'id'` với FS vì `plan_fs_dot6_1222_khuon2_cho.json` không phải list dict có `id`. Đã chạy bản sao ở scratchpad có bỏ qua phần tử không có `id` (không sửa repo).
- Giờ đăng = `publishedAt` UTC + 7. Trung vị theo lane/độ dài/giờ chỉ tính bài đăng trong cửa sổ (FS n=122, BUD n=118); top 15 gồm cả bài đăng cũ hơn (view gộp trong cửa sổ).
- "Xem hết" = `averageViewPercentage` (AVP, có thể >100% vì lặp vòng). Stay (engagedViews/view) theo từng bài KHÔNG có trong báo cáo: UNKNOWN. Số stay cấp nhóm lấy từ `briefs/phan_tich_tuan_2026-11-25.md` và `grok/reports/093_short_decline_bud_swipe.md`.
- Analytics trễ vài ngày: view bài đăng 24–27/11 chưa đủ. Giờ/độ dài có lẫn tuổi bài (bài cũ hơn có nhiều view hơn); đọc là xu hướng, không phải nhân quả.
- Lane/dạng suy từ `output/cl_staging/{fs,bud}/plan_*.json` qua sổ `uploaded.json`.

## 1. FS (Phong Thuỷ)

Tổng: 179 short có view, trung vị bài của pipeline 6.508 view, AVP 133% (`hf_shorts_report.py`).

### Top 15 (28 ngày)

| id | Tiêu đề | Dài s | View | AVP% | Lane / dạng | Đăng (VN) |
|---|---|---|---|---|---|---|
| LQt91YMCeYQ | Năm 2027: 4 tuổi phạm Thái Tuế | 10 | 147.281 | 197 | tuoi / yeartable | 19/10 22:00 |
| Gj-IfYRso1c | Năm 2027: tuổi nào phạm Kim Lâu? | 10 | 147.157 | 264 | tuoi / yeartable | 25/10 15:00 |
| OwqnzHzrIh4 | Năm 2027: năm sinh nào bước vào tuổi 49, 53, 61? | 13 | 125.032 | 173 | tuoi / yeartable | 02/11 11:30 |
| qUvNmKZgmlM | Năm 2027: tuổi nào gặp sao tốt? Bảng đủ nam nữ | 15 | 103.282 | 199 | tuoi / yeartable | 31/10 11:30 |
| iuGY6KtYX3c | Năm 2027 mệnh Thủy: mệnh nào được nâng, mệnh nào bị khắc | 16 | 100.206 | 179 | tuoi / yeartable | 04/11 11:30 |
| lo1qxMm4jmE | Năm 2027: tháng âm lịch nào thuận cho tuổi bạn? | 15 | 91.902 | 159 | tuoi / yeartable | 01/11 11:30 |
| GFYHNZDKpwA | Tết 2027 rơi vào ngày nào dương lịch? | 14 | 85.175 | 187 | lich / tet_calendar | 04/11 17:00 |
| 2C1PMUcabRo | Thiên La và Địa Võng 2027: ai cần cẩn trọng? | 16 | 74.043 | 153 | tuoi / yeartable | 11/11 22:00 |
| YnA0SVWOlr0 | Sao hạn 2027: nữ mạng gặp 3 sao xấu | 10 | 68.477 | 216 | tuoi / yeartable | 29/10 15:00 |
| fZ-I-RmcHOk | Năm 2027: nam mạng gặp 3 đại hạn lớn | 12 | 52.161 | 226 | tuoi / yeartable | 03/11 22:00 |
| jgJ3u0Z5q1k | Năm 2027 là năm con gì, mệnh gì? | 30 | 45.352 | 104 | tuoi / laban | 07/10 19:00 |
| ik4NNRdWOJM | Mão, Mùi, Dần hợp tháng 10 âm, vậy mặt trái là gì? | 13 | 44.404 | 151 | t10moi / yeartable | 03/11 18:00 |
| jwUaVRHJ3lc | Hạn Toán Tận năm 2027: những tuổi nào cần cẩn trọng? | 14 | 40.702 | 164 | tuoi / yeartable | 08/11 22:00 |
| JLKKVBRVvEo | Năm 2027: bốn dạng Kim Lâu phân theo năm sinh | 13 | 37.209 | 209 | tuoi / yeartable | 05/11 09:30 |
| blfukImKutk | Ngày mai 11/11 là ngày Tam Nương: tuổi nào nên tránh? | 15 | 37.086 | 147 | hoangdao_daily / daytable | 10/11 06:00 |

Nguồn: `r28.json`, sắp theo `views`.

### Trung vị (bài đăng 31/10–27/11, view trong cửa sổ)

| Lane | n | Trung vị view | AVP% |
|---|---|---|---|
| hoangdao_daily (daytable) | 27 | 11.914 | 147 |
| ngaytot | 5 | 7.319 | 152 |
| tuoi (yeartable chủ yếu) | 63 | 6.516 | 117 |
| t10moi | 3 | 5.632 | 143 |
| lich | 17 | 4.016 | 110 |
| nam_sinh_menh ("Sinh năm X mệnh gì") | 4 | 1.780 | 89 |

| Dải dài | n | Trung vị view | AVP% |
|---|---|---|---|
| 13–16 s | 50 | 12.691 | 149 |
| <=12 s | 15 | 7.319 | 184 |
| 17–22 s | 26 | 5.252 | 115 |
| 23–27 s | 18 | 3.827 | 91 |
| 28–35 s | 12 | 4.034 | 87 |

| Giờ đăng VN | n | Trung vị | Ghi chú |
|---|---|---|---|
| 21:00 | 11 | 13.468 | |
| 06:00 | 16 | 11.439 | hoàng đạo ngày |
| 09:00 | 4 | 11.247 | n nhỏ |
| 15:00 | 24 | 7.094 | |
| 22:00 | 26 | 6.168 | |
| 11:00 | 21 | 4.310 | bài 11:30 đầu tháng 11 rất cao nhưng là bài cũ |
| 19:00 | 7 | 4.326 | AVP 95 |
| 17:00 | 9 | 4.237 | AVP 84 (yếu nhất; 093 đã đề nghị bỏ) |

Brief tuần: <=16s gấp ~3 lần 21–27s cùng cửa sổ 2 ngày (W47: 7.819 so với 2.479; stay 42,4% so với 50,2%). View 2 ngày bài thắng giảm 34,5% W46→W47 (`briefs/phan_tich_tuan_2026-11-25.md` mục 2). Số liệu mới nhất cho thấy FS đang xuống đà, vẫn gấp ~10 lần BUD.

### Dạng thắng FS

1. **Bảng năm 2027 (yeartable), 10–16 s, câu hỏi tra cứu có "Năm 2027" ở đầu tiêu đề.** Chủ đề: Thái Tuế, Kim Lâu, sao hạn nam/nữ, Thiên La Địa Võng, Toán Tận, mốc tuổi 49/53/61. Mở: câu hỏi chữ + bảng tra ngay giây 0–3. Trần ~150k view. Hook trong plan `curiosity_self_check` (n=34, trung vị 7.185) hơn `search_intent` (n=26, 4.273).
2. **Hoàng đạo hằng ngày (daytable), 15–16 s, 06:00 VN**, tiêu đề "Ngày mai <ngày> ... tuổi nào nên tránh" (Tam Nương, Nguyệt Kỵ). Trung vị cao nhất lane (11.914), ổn định. Chú ý W47 giảm 36% (brief).
3. **Tết 2027 (tet_calendar), 14 s** (trung vị 11.656, n=4) và **ngày tốt tháng (ngaytot)** AVP 152. Nên làm tiếp tới sát Tết; đếm ngược Tết là khuôn hợp mùa.
4. Giờ: 06:00, 15:00, 21:00–22:00 (17:00 và 19:00 yếu).

### Dạng thua FS (bỏ hoặc ép ngắn)

1. Mọi dạng >=20 s: laban 28–30 s (trung vị 2.983), month_sheet (3.869), độ dài 23–35 s (<4.100). Cắt về <=16 s hoặc bỏ.
2. "Sinh năm X mệnh gì, hợp màu gì?" (nam_sinh_menh): 1.780, AVP 89. Dạng lặp hàng chục bài trong plan Nov, bỏ.
3. Khung 17:00 và 19:00.

## 2. BUD (Phật Giáo)

Tổng: 172 short có view, trung vị 335 (pipeline), AVP 80%; trung vị bài đăng trong cửa sổ 625. Stay cấp kênh 23,8–30,3% (brief 25/11 và 093); 093: stay>=35% (n19) trung vị 1.240, <25% (n49) 299.

### Top 15

| id | Tiêu đề | Dài s | View | AVP% | Lane / style | Đăng (VN) |
|---|---|---|---|---|---|---|
| WEagGcH_eSI | Câu thứ sáu Chú Đại Bi nghĩa là gì? | 34 | 3.464 | 170 | niem / statue_cards | 01/11 23:20 |
| _15byFAtUHM | Bị thương ở chân, Đức Phật làm gì? | 22 | 2.971 | 161 | tuong / ai_cards | 17/11 02:30 |
| UHAIDX4h3As | Đau lưng, Đức Phật làm gì? | 23 | 2.227 | 173 | tuong / ai_cards | 15/11 02:30 |
| W3aOzAwUVCI | Sư mới đến chùa thấy sân bẩn, Đức Phật dạy làm gì? | 26 | 2.045 | 104 | tuong / ai_cards | 09/11 15:00 |
| k2gtYZ_Aab8 | Đứng xin cơm giữa mùa cày, Đức Phật bị nói gì? | 27 | 1.993 | 160 | tuong / ai_cards | 08/11 15:00 |
| smr4De6rW6s | Vị sư bệnh nằm một mình, Đức Phật làm gì? | 25 | 1.679 | 100 | tuong / ai_cards | 05/11 10:30 |
| 9zFDDh8kuis | Vì sao gọi Đức Phật là Như Lai? | 18 | 1.377 | 114 | phap / oilpaint | 09/11 06:00 |
| EUws3cVVrAY | Sợ người nấu buồn, Phật làm gì? | 24 | 1.324 | 120 | tuong / ai_cards | 18/11 02:30 |
| uQkcrIAfzqA | Đêm đông giá rét, Đức Phật làm gì? | 23 | 1.317 | 239 | tuong / ai_cards | 16/11 02:30 |
| WxainBGqPJE | Rửa chân xong, Đức Phật dạy gì? | 24 | 1.262 | 93 | tuong / ai_cards | 17/11 17:30 |
| rRVrbRcDX4k | Trước khi đi, Đức Phật dặn ta nương tựa vào ai? | 27 | 1.240 | 71 | tuong / oilpaint | 15/11 06:00 |
| YZM7iNyM9I4 | Đức Phật cho phép đi dép loại nào? | 29 | 1.128 | 84 | tuong / statue_cards | 31/10 15:00 |
| UF5Aymrnd7E | Ai nuôi Đức Phật khi mẹ Ngài mất? | 28 | 1.127 | 121 | tuong / lightfield | 14/11 23:20 |
| eyo5Ep7gAhI | Vì sao sư Việt ăn chay, còn sư Thái ăn mặn? | 23 | 1.121 | 92 | tuong / dustbeam | 09/11 23:20 |
| tDlyVoN9p5A | Đức Phật thành đạo dưới cây gì? | 28 | 1.120 | 111 | tuong / statue_cards | 03/11 23:20 |

### Trung vị (bài đăng 31/10–27/11)

| Style | n | Trung vị | AVP% |
|---|---|---|---|
| ai_cards | 21 | 881 | 104 |
| dustbeam | 9 | 692 | 95 |
| oilpaint | 8 | 676 | 72 |
| statue_cards | 45 | 659 | 69 |
| silence | 8 | 643 | 92 |
| lightfield | 10 | 555 | 84 |
| inkwash | 3 | 251 | 78 |
| budtable (lookup) | 2 | 142 | 122 |

| Lane | n | Trung vị | Dải dài | n | Trung vị |
|---|---|---|---|---|---|
| tuong | 76 | 693 | 28–35 s | 17 | 984 |
| doi_song | 7 | 630 | 23–27 s | 59 | 630 |
| kinh_chu | 8 | 498 | 17–22 s | 39 | 594 |
| niem | 15 | 493 | <=12 s | 2 | 142 |
| phap | 10 | 298 | | | |

Theo hook trong plan (bài đăng từ 31/10): `giai_nghia_cau_chu` (n3) 953; `tinh_huong_doi_song`/"Đức Phật làm gì?" (n30) 748; `statement` (n6) 346; `question` (n6) 248. Format `doi_thuong_cua_phat` n23 trung vị 881 so với `phap_loi_phat` 248.

Giờ VN (n nhỏ, lẫn tuổi bài): 02:30 (n5) 1.324; 17:30 (n3) 1.033; 23:20 (n18) 742; 15:00 (n20) 690; 06:00 (n27) 614; 19:00 (n25) 502; 10:00–10:30 (n19) 410.

### Dạng thắng BUD

1. **"<Tình huống đời thường cụ thể>, Đức Phật làm gì?"** (đau lưng, bị thương ở chân, đêm đông, xin cơm giữa mùa cày), style ai_cards, 22–27 s. Mở: câu hỏi nêu tình huống cụ thể + hình AI có nhân vật ngay giây 0. Trung vị ai_cards 881, nhiều bài AVP >150%. Là khuôn chính.
2. **Giải nghĩa câu chú (Đại Bi)**: câu thứ sáu 3.464 (ngoại lệ), cả nhóm 953; nhưng PO đã dừng chuỗi "Câu thứ N" (tập sau giảm xuống 55–326). Nếu làm lại: tiêu đề độc lập như câu hỏi tìm kiếm, không số thứ tự (docs/pm/bud-fs-28d-2026-11-research.md Q2).
3. **"Vì sao ...?" một danh hiệu/biểu tượng** (Như Lai 1.377) dài 18 s.
4. Độ dài 22–29 s; giờ 02:30 (khán giả quốc tế), 15:00, 17:30, 23:20; thử thêm 02:30 vì n còn nhỏ.

### Dạng thua BUD

1. Style inkwash và budtable/lookup (bảng chữ không hình): 251 và 142. 093: lookup lk07/lk08 stay 8%/4%.
2. Hook khẳng định kiểu "Kinh kể / Kinh nêu năm ni cô..." và lane phap (trung vị 298; `statement` 346): người xem không có lý do dừng.
3. Khung 10:00–10:30 và 19:30 (410 / 502).

## 3. Nhịp đăng Short thực tế 14–28/11 (số short/ngày)

Nguồn: `r28.json`, đếm `publishedAt`+7h, 14–26/11 (27–28/11 chưa có dữ liệu Analytics).

| Ngày | FS (số, giờ) | BUD (số, giờ) |
|---|---|---|
| 14/11 | 4: 11:30 15:00 21:00 22:00 | 4: 06:00 15:00 19:30 23:20 |
| 15/11 | 5: 11:30 15:00 19:00 21:00 22:00 | 4: 02:30 06:00 15:00 19:30 |
| 16/11 | 5: 06:00 11:00 15:00 17:00 22:00 | 4: 02:30 06:00 10:30 19:30 |
| 17/11 | 5: 06:00 11:00 15:00 17:00 22:00 | 4: 02:30 06:00 17:30 19:30 |
| 18/11 | 5: như 17/11 | 4: như 17/11 |
| 19/11 | 4: 06:00 11:00 15:00 22:00 | 3: 06:00 17:30 19:30 |
| 20/11 | 5: 06:00 11:00 15:00 17:00 22:00 | 5: 02:30 06:00 10:30 15:00 19:30 |
| 21/11 | 4 | 4 |
| 22/11 | 5 | 5 |
| 23/11 | 3: 15:00 21:00 22:00 | 2: 06:00 19:30 |
| 24/11 | 4 | 4 |
| 25/11 | 3 | 5 |
| 26/11 | 2 (dữ liệu chưa đủ) | 2 (chưa đủ) |

Nhịp ổn định: FS ~4–5/ngày, BUD ~4/ngày (đến 22/11). Từ 23/11 thấp hơn có thể do dữ liệu trễ.

Lịch đã xếp (sổ `uploaded.json` + plan, theo trường `day`): FS 3–5 short/ngày đến 07/12, rồi không có gì đến 31/12 (chỉ vài bài rời 17/01, 22/01, 01/02/2027); BUD 4–5/ngày đến 07/12 và 1 bài 12/12.

`hf_coverage.py --credentials ... --from 2026-12-08 --days 24` (gồm cả Long):

- FS: 08/12 1, 09/12 2, 10/12 0, 11/12 1, 12/12 0, 13–16/12 1/ngày, 17/12 0, 18–24/12 1/ngày, 25/12 0, 26/12 1, 27–31/12 0. Ngày trống đầu tiên 10/12.
- BUD: 08–10/12 1/ngày, 11/12 0, 12/12 2, 13–14/12 1, 15/12 0, 16/12 1, 17–19/12 0, 20/12 1, từ 21/12 đến 31/12 toàn 0. Ngày trống đầu tiên 11/12.

Khoảng ~1 video/ngày là Long hoặc đã hẹn rải rác; chưa phải Short.

**Nhu cầu**: lấp 08–31/12 (24 ngày): FS 4 short/ngày x 24 = ~96 (5/ngày = 120); BUD 4/ngày x 24 = ~96. Trừ các Short đã hẹn rải rác (<=10 mỗi kênh). Ước ~90 FS + ~90 BUD. Đề xuất ưu tiên chất hơn lượng cho BUD (tỷ lệ bài >1.000 view thấp).

## 4. Chủ đề đã dùng 60 ngày (29/09–07/12 theo plan + `uploaded.json`)

Nguồn: `output/cl_staging/{fs,bud}/plan_*.json` trường `day` khớp `uploaded.json`. FS 326 bài đến 30/11 + 30 bài 01–07/12; BUD 445 bài đến 30/11 + 33 đến 12/12. Đếm theo lane/từ khóa (một bài có thể vào nhiều nhóm).

**FS:** tuoi 144, hoangdao_daily 36, lich 30, nhao 26, kinhdich 26, nguhanh 25, nam_sinh_menh 16, ngaytot 12. Từ khóa đã dùng: sao hạn (60 bài chứa "sao"), mệnh (57), quẻ (18), ngày nào tốt (13), Tết (11), Tam Nương (9), Tam hợp (7), Thái Tuế (6), Kim Lâu (6), Tam Tai (6), Hoang Ốc (3), Thiên La (2), Toán Tận (1), Nguyệt Kỵ (1). Đã làm kín: "Năm 2027: ..." tuổi phạm / hạn / sao; hoàng đạo hằng ngày tới 07/12; "Sinh năm X mệnh gì"; Tam hợp Tỵ Dậu Sửu / Hợi Mão Mùi; Thiên can ngũ hợp; tháng 11 âm Tý; Tết 2027 giờ xuất hành; lịch âm Chạp 2027; tuổi Sửu/Dần/Mão tháng Chạp.
**Nên tránh lặp:** Thái Tuế/Kim Lâu/Tam Tai các tuổi 2027 theo cùng khung "4 tuổi", mọi "Sinh năm 19xx mệnh gì", Tam Nương ngày 5/12. Còn trống: Toán Tận/Hoang Ốc/Thiên La chỉ 1–3 bài (có thể mở rộng đúng dạng thắng), Tết đếm ngược, hoàng đạo 08/12 trở đi, mốc tuổi theo năm sinh.

**BUD:** tuong 204, phap 81, niem 76, doi 65, kinh_chu 14, jataka 14, doi_song 12, lookup 2. Đã làm: Đức Phật làm gì (đời thường), Chú Đại Bi câu 1–11, Pháp Cú kệ 1–2/173, Kinh Rải Tâm Từ, Thập Bát La Hán, Quan Âm dương liễu, Vesak, Tám nỗi khổ, Tứ chánh cần, Năm sức mạnh, kinh kể bốn cách nằm, Bát Đức Phật khất thực, mưa bảy ngày, Như Lai, thành đạo, v.v. Danh sách tiêu đề đầy đủ: đọc `plan_*.json` trường `title` có `day` >= 2026-09-29.
**Nên tránh:** chuỗi "Câu thứ N" Chú Đại Bi (PO đã dừng), "Kinh nêu/kể ... năm điều" kiểu liệt kê, lặp ai/ngày thành đạo.

## 5. UNKNOWN

- Stay/engagedViews từng Short: không có từ script (chỉ có cấp nhóm từ brief 25/11 và 093). Lệnh `hf_brief.py`, `hf_trends.py` không chạy lại (brief 25/11 đã có số; trends cần search quota); UNKNOWN cho xu hướng đối thủ.
- Số 26–28/11: Analytics trễ, chưa đủ.
- Hiệu ứng giờ đăng bị lẫn với tuổi bài và lane (ví dụ 06:00 chủ yếu hoàng đạo, 02:30 BUD n=5).
- CTR/impressions Short: vô nghĩa (research 13/11).

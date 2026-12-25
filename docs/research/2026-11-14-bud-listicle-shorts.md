# BUD: có nên làm Short dạng liệt kê ("10 sự thật thú vị về Đức Phật")?

Ngày 14/11/2026. Chỉ nghiên cứu: không đăng, không sửa lịch, không commit.

## Kết luận
**KHÔNG làm dạng "N sự thật thú vị" chung chung. CÓ thể làm dạng liệt kê hẹp, gồm 3 mục, tiêu đề là một câu hỏi cụ thể, mỗi mục có nguồn kinh.** Lý do:
1. Ở thị trường Việt, dạng "sự thật thú vị về Đức Phật" gần như không có video thắng (§1).
   - Short liệt kê Phật giáo thắng lớn có hai loại. Loại một là "Phật dạy N dấu hiệu/thứ…" kèm hứa phước, tài lộc, tổ tiên che chở, thường dài 1,5–3 phút. Loại này vi phạm luật BUD.
   - Loại hai là bộ sưu tập nhân vật ("10 đại đệ tử", "10 vị Phật và Bồ Tát thường gặp"), chỉ đạt 0,1–0,37 triệu view.
2. Trên kênh mình, bài liệt kê thắng khi tiêu đề là câu hỏi về một vật hoặc nhân vật cụ thể (≈1.000 view). Bài thua khi tiêu đề là mệnh đề giáo lý (≈200 view) (§2).
3. Mười mục trong 21–27 giây chỉ còn 2–2,5 giây mỗi mục. Thời lượng đó không đủ cho giọng thầy và cho khán giả 35+ là người **nghe**. Khoảng 60% các "sự thật" hay gặp không có trong kinh Pāli, hoặc chỉ có trong chú giải, Phật truyện Hán dịch hay dân gian (§3). Làm dạng này sẽ va luật "không gán cho Đức Phật điều không có trong đoạn kinh nguồn".

## 1. Đối thủ
Cách lấy số: chạy search.list (videoDuration=short, xếp theo view) rồi videos.list, ngày 14/11, chỉ đọc, khoảng 1.300 đơn vị quota.
- Script tạm `yt_list_scan.py` và dữ liệu thô `yt_list.json`, `yt_list2.json` nằm trong thư mục nháp của phiên, không lưu vào repo.
- Không chạy `hf_trends.py`: công cụ này làm cho Long và có ghi file. Đã đọc bản cache `output/cl_staging/briefs/bud_trends.md` (13/11). Trong đó "sự thật về đức phật" là gợi ý tìm kiếm hạng 10/10. Có nhu cầu tìm, nhưng là cho Long.
- Không mở khung hình nên chưa biết cách mở đầu. Phần "mở đầu" dưới đây suy từ tiêu đề.

| Kênh | Tiêu đề (rút gọn) | View | Dài | Dạng / cách mở (suy từ tiêu đề) |
|---|---|---|---|---|
| Kho Tàng Phật Pháp | Đức Phật thử lòng ông lão… điều kỳ diệu | 32,0 tr | 31s | truyện AI, phép màu, không liệt kê |
| Lời Giảng Phật Pháp | 9 DẤU HIỆU BẠN CÓ NHÂN QUẢ TỐT | 2,13 tr | 2:31 | liệt kê đời sống, "bạn" |
| PHẬT PHÁP LIVE | Lời Phật dạy: 5 dấu hiệu tổ tiên đang che chở bạn | 1,98 tr | 3:00 | liệt kê + hứa phước (BUD cấm) |
| PHẬT PHÁP LIVE | Vứt 3 thứ này của tổ tiên là tự cắt phước báu | 1,36 tr | 2:20 | liệt kê + doạ mất phước (BUD cấm) |
| Phật Pháp Thiện Tâm | Vị Phật đầu tiên thành đạo trên trái đất là ai? | 708 n | 52s | câu hỏi một đáp án |
| 베트남체험삶의현장 | Sự thật ít người biết về Tam Chúc | 613 n | 52s | "sự thật" về một ngôi chùa cụ thể |
| Yuki | 10 Đại Đệ Tử của Đức Phật | 370 n | 1:33 | bộ sưu tập nhân vật |
| Tin Sâu Nhân Quả | 8 vị Phật độ mệnh 12 con giáp | 333 n | 28s | bảng tra tuổi (giống `bud_lk` đã RETIRE) |
| Tượng Phật Thanh Phong | 10 Vị Phật và Bồ Tát thường gặp | 322 n | 51s | bộ sưu tập tượng (kênh bán tượng) |
| 69 Tổng Hợp | 10 đệ tử của Đức Phật | 301 n | 29s | 10 mục / 29s, khoảng 2,9 s/mục |
| Tâm Ca Phật Pháp | 10 vị đại đệ tử, bạn giống vị nào? | 126 n | 1:37 | liệt kê + tự soi (đăng 03/11) |
| Minh Hiên Gems; Góc Nhìn; Phật Giáo | 12 vị Phật, Bồ Tát… / Top 10 vị… / 11 vị… | 12–76 n | 34–56s | bộ sưu tập, phần đuôi rất dài |
| Ancasa | Top 5 sự thật thú vị về Hồ Gươm / Văn Miếu | 21–49 n | 54–57s | "Top 5 sự thật": thấp ngay cả ngoài ngách |

Tìm "sự thật thú vị phật giáo" và "điều ít ai biết về đức phật" **không ra Short Phật giáo dạng liệt kê nào nổi**. Kết quả bị lấn bởi Tây Du Ký, "Phật sống 12 tuổi", hoặc nội dung ngoài ngách.

Đối chiếu tiếng Anh. Video thắng lớn là **một sự thật, một bí ẩn**, không phải danh sách:
- Nas Daily "He never eats after 12 pm" (60,3 tr, 59s);
- Rahul factX "secret of Buddha's curly hair" (59,9 tr, 56s; truyện ốc che đầu là dân gian);
- Zack D. Films "Mummified Monk Inside A Buddha Statue" (27,0 tr, 30s).

Danh sách đánh số chỉ thắng khi là **lời khuyên đời sống**: kênh Buddhism "Three rules for a happy life" (12,0 tr, 43s), "4 Painful Truths In Life" (5,0 tr, 30s), "Be silent in these 3 situations" (4,1 tr, 27s). Những video này đều ngắn và có **3–4 mục**.

## 2. Khớp dữ liệu kênh
Nguồn: `output/cl_staging/scoreboard/scoreboard_2026-11-14.json` (30/10–11/11; ngưỡng BUD: ĐẠT ≥ 900, THUA < 720). Hai bài cuối bảng lấy từ `grok/reports/137_bud_list_research.md` (số 7 ngày).

| Bài | View | Stay | AVP | Hạng | Kiểu tiêu đề |
|---|---|---|---|---|---|
| Đức Phật cho nhà sư dùng 5 thứ thuốc nào? | 1.068 | 25,0% | 75 | ĐẠT | câu hỏi + số + vật cụ thể |
| Bánh xe luân hồi vẽ những gì? | 1.058 | 37,4% | 72 | ĐẠT | câu hỏi về một vật, đáp bằng danh sách |
| Tam thế Phật là gì? | 982 | 25,5% | 287 | ĐẠT | câu hỏi về 3 nhân vật; xem lại nhiều |
| Vì sao hai bên tượng Phật là A Nan và Ca Diếp? | 841 | 20,6% | 69 | GIỮA | câu hỏi về 2 nhân vật |
| Bốn niềm an lạc lớn nhất của người kiếm ra tiền là gì? | 441 | – | – | chưa xếp | liệt kê đời sống, lane `phap` |
| Hoa sen trong Phật giáo: 4 màu, 4 ý nghĩa | 240 | 20,0% | 64 | THUA | mệnh đề "4 X, 4 Y" |
| Bốn ngọn núi già chết đang ập đến… | 213 | 15,6% | 70 | THUA | ẩn dụ giáo lý |
| Bốn phước lành lớn của người biết kính trên nhường dưới | 196 | 21,4% | 65 | THUA | mệnh đề giáo lý |
| 5 điều báo hiếu (T5GoK0XP61g, DN 31) | 1.061 | 20,9% | 95 | ĐẠT | liệt kê đời sống, giọng kể |
| 5 điều về lời nói (2XhX9d1_Koc, AN 5.198) | 1.123 | 27,9% | 149 | ĐẠT | liệt kê đời sống, giọng kể |

Rút ra:
- Cùng là liệt kê, nhưng **tiêu đề câu hỏi về vật hoặc nhân vật cụ thể đạt khoảng 1.000 view; tiêu đề mệnh đề giáo lý chỉ khoảng 200**.
- Stay của bài liệt kê (20–28%) thấp hơn bài truyện (`tuong` thắng 35–43%). AVP thì cao, tức người xem có xem lại.
- Trung vị kênh là 647. Hai bài liệt kê lời khuyên có nguồn kinh đạt mức ĐẠT, chưa tới THẮNG.

## 3. Rủi ro nội dung: 20 "sự thật" hay gặp
Nhãn: **K** = có trong kinh/luật Pāli (đã dò bằng `hf_sutta.py`, bản Sujato CC0). **T** = chỉ có trong chú giải, Phật truyện Bắc truyền hoặc truyền thống Việt. **?** = dân gian, không rõ nguồn. Các nguồn Hán tạng chưa đối chiếu CBETA trong repo nên ghi là "chưa đối chiếu".

| # | "Sự thật" | Nhãn | Nguồn / ghi chú |
|---|---|---|---|
| 1 | Vừa sinh đứng dậy, đi 7 bước, tuyên bố "ta là bậc tối thượng" | K | MN 123:20.2 (đi về hướng bắc, có lọng trắng) |
| 2 | Mỗi bước nở một hoa sen đỡ chân | T | Không có trong MN 123. Có trong Phật truyện Bắc truyền (Lalitavistara, Phổ Diệu T186), chưa đối chiếu |
| 3 | Chín rồng phun nước tắm | T | Pāli chỉ nói **hai dòng nước, một mát một ấm** (MN 123:19.2). "Chín rồng" là Hán truyền (T185/T186), chưa đối chiếu |
| 4 | Hoàng hậu sinh Ngài khi đứng | K | MN 123:15.2 |
| 5 | Mẹ mất 7 ngày sau khi sinh | K | MN 123:13.2 (BUD đã có bài, 401 view) |
| 6 | Tên Tất-đạt-đa (Siddhattha) | T | Không có trong Nikāya. Có trong chú giải (Nidānakathā) |
| 7 | Vợ tên Da-du-đà-la | T | Luật chỉ gọi "mẹ La Hầu La" (Vin Mv 1.54). Tên riêng có trong chú giải |
| 8 | Ba lâu đài theo ba mùa, hồ sen ba màu | K | AN 3.39:1.3, 2.1 |
| 9 | Bốn cảnh già, bệnh, chết, tu sĩ | K/T | DN 14:2.1–2.14 kể cho **Phật Tỳ-bà-thi**. Với Đức Thích Ca chỉ có trong chú giải |
| 10 | Xuất gia năm 29 tuổi, nhập diệt năm 80 | K | DN 16:5.27, 2.25 |
| 11 | Thành đạo năm 35 tuổi, thuyết pháp 45 năm | T | Suy ra từ chú giải, không có câu kinh trực tiếp |
| 12 | Sau thành đạo ngồi 7 tuần dưới 7 cây | T | Vin Mv 1.1–1.4 kể vài tuần. Đủ "7 tuần" là chú giải |
| 13 | Mỗi ngày ăn một bữa, nhờ vậy khoẻ và nhẹ nhõm | K | MN 65:2.1–2.2 |
| 14 | Nằm nghiêng bên phải, thế sư tử | K | AN 4.246 (pilot 137 P3 đã dùng) |
| 15 | Có thể sống trọn tuổi thọ nếu được thỉnh | K | DN 16:3.3 |
| 16 | Nhập diệt giữa hai cây sala; bữa ăn cuối do Cunda dâng | K | DN 16:4.38, 5.1 (BUD đã có bài) |
| 17 | Nhục kế trên đỉnh đầu | K | DN 30:2.13 "đỉnh đầu như khăn quấn". Nghĩa còn tranh luận |
| 18 | Tóc xoắn ốc vì 108 con ốc bò lên che nắng | ? | Truyện dân gian, không thấy trong kinh |
| 19 | Sinh, thành đạo, nhập diệt cùng ngày rằm Vesak | T | Truyền thống Theravāda. Bắc truyền dùng ngày khác (8/4, 8/12, 15/2) |
| 20 | Lên cung trời Đao Lợi giảng pháp cho mẹ | T | Chú giải Pháp Cú / Abhidhamma; Hán có kinh riêng (T815), chưa đối chiếu |

Tỉ lệ: 9 mục K (có 1 mục K/T), 10 mục T, 1 mục ?. Phần lớn các "sự thật thú vị" quen tai thuộc nhóm T. Nhóm K đã bị BUD dùng một phần (mục 5, 14, 16). **Dạng 10 mục buộc phải trộn K với T**, rất khó tách rõ trong 2 giây mỗi mục.

## 4. Khuôn đề xuất
Không làm 5 hay 10 mục. **Chỉ làm 3 mục**, ở hai khuôn:

**Khuôn A: "Hỏi, đếm 3" (lane `tuong`).**
- Tiêu đề là câu hỏi có số và vật hoặc người cụ thể ("…làm 3 việc gì?").
- Câu 1 (≤ 2,5s) nhắc lại câu hỏi bằng một ảnh lạ, ví dụ: "Vừa chào đời, Đức Phật làm ba việc."
- 3 mục × 5–6s. Mỗi mục có một ảnh riêng: tượng, bích hoạ, hoặc ảnh AI trang nghiêm, vào đúng câu bắt đầu mục. Số mục chỉ là chip nhỏ ở góc. **Không bảng, không thẻ chữ toàn khung.**
- 3–4s cuối là insight cộng câu nguồn ("Kinh Trung Bộ 123 kể vậy").
- Tổng 21–26s. Giọng thầy là kênh chính, chữ chỉ là phụ đề.

**Khuôn B: "Kinh nói, dân gian thêm" (nhóm "hiểu lầm có nguồn" đã được duyệt 27/10).**
- Tiêu đề hỏi thẳng vào một chi tiết dân gian: "Phật đản sinh có nở hoa sen không?"
- 3 nhịp, mỗi nhịp khoảng 6s: kinh Pāli nói gì → truyền thống thêm gì (ghi rõ "Phật truyện Bắc truyền kể") → insight.
- Khuôn này biến chính rủi ro ở §3 thành nội dung.

**10 đề mẫu** (kiểm trùng bằng tiêu đề trong scoreboard và plan 137; chưa chạy `hf_novelty`):

| # | Khuôn | Đề | Nguồn | Ghi chú trùng |
|---|---|---|---|---|
| 1 | A | Vừa chào đời, Đức Phật làm 3 việc gì? | MN 123:20.2 | — |
| 2 | B | Phật đản sinh có nở hoa sen dưới chân không? | MN 123:20.2 (không có sen); Lalitavistara/T186 | — |
| 3 | B | Chín rồng phun nước tắm Phật: kinh kể mấy dòng nước? | MN 123:19.2 | — |
| 4 | A | Hoàng hậu Ma-da sinh Đức Phật khác người thường 3 điều gì? | MN 123:15.2, 18.2, 13.2 | gần bài "Mẹ Đức Phật mất…" (401) |
| 5 | A | Thái tử sống trong mấy lâu đài, mỗi cái cho mùa nào? | AN 3.39:2.1 | — |
| 6 | B | Bốn cảnh già, bệnh, chết, tu sĩ: kinh kể về vị Phật nào? | DN 14:2.1–2.14 | — |
| 7 | A | Đức Phật dặn 4 nơi nào nên đến chiêm bái? | DN 16:5.8 | — |
| 8 | A | Đức Phật ăn một bữa mỗi ngày, Ngài nói được 3 điều gì? | MN 65:2.1–2.2 | — |
| 9 | A (`doi_song`) | Người tu tâm từ được 3 điều gì khi ngủ? | AN 11.15:2.2 | — |
| 10 | A | Người trúng tên độc đòi biết 3 điều gì trước khi rút tên? | MN 63:5.6–5.9 | — |

**Đo:**
- Ô thử **6 bài** (4 khuôn A, 2 khuôn B), đăng xen với lịch `tuong` thường ở khung 12:30/19:30, không thay slot của làn đang thắng. Chỉ bắt đầu **sau khi pilot 137 có số d7**: Sóng A đăng 16–19/11, nên đo khoảng 26/11.
- Mốc đo d2 (scoreboard: ĐẠT ≥ 900) và d7 (stay, AVP so với p25/p50 cohort 7 ngày: stay p50 30,3%).
- **WIN:** ≥ 4/6 bài ĐẠT và trung vị stay ≥ 28%.
- **LOSE:** ≥ 4/6 bài THUA (< 720). Thua thì RETIRE, ghi vào sổ thất bại ADR 0017.

**Khác pilot 137 ở đâu:**
1. Tiêu đề 137 là mệnh đề "Kinh kể / Kinh nêu…" ("Kinh kể bốn cách nằm", "Năm vị đệ tử kinh nêu trước hết"). Ở kênh mình, chính kiểu này rơi vào khoảng 200 view (§2). Khuôn mới bắt buộc tiêu đề **câu hỏi**.
2. 137 làm 4–5 mục, mỗi mục khoảng 4s. Khuôn mới làm 3 mục, mỗi mục 5–6s, cho người nghe 35+.
3. 137 chọn đề theo danh sách trong kinh AN 1 (đệ tử, ni, cư sĩ, ít người biết tên). Khuôn mới chọn đề theo **điều người xem đã nghe** (đản sinh, chín rồng, bốn cảnh) rồi đối chiếu với kinh. Hướng này khớp nhu cầu tìm kiếm "sự thật về đức phật".
4. Chưa có số của 137, nên đây là đề xuất **nối tiếp**, không phải thay thế. Nếu 137 Micro-Doc LOSE vì hình hoặc nhịp, khuôn A cũng phải xem lại trước khi chạy.

## 5. Ba rủi ro chính
1. **Sai nguồn.** "Sự thật" quen tai phần lớn là chú giải hoặc dân gian (§3). Mỗi mục phải có dòng `hf_sutta`, và nhãn T phải được nói thành lời ("Phật truyện kể").
2. **Stay thấp.** Bài liệt kê của BUD có stay 20–28%, thấp hơn truyện. Danh sách kéo AVP (xem lại) nhưng làm mất người ở giây đầu. Khuôn A phải mở bằng hình ảnh lạ, không mở bằng con số.
3. **Trượt sang khuôn đã RETIRE hoặc bị cấm.** Đối thủ thắng nhờ "dấu hiệu tổ tiên, phước báu" và bảng tra tuổi ("8 vị Phật độ mệnh"). Khuôn A và B phải qua checklist loại trừ của 137 (`137_bud_list_pilot_plan.md` §5) và không được hứa phước hay tài lộc.

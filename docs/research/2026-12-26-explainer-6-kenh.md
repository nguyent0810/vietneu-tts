# Explainer cho 6 kênh: dùng ở đâu, bao nhiêu, bằng gì (26/12/2026)

Issue #1067, nối tiếp #901. Người đọc: Lead và chủ kênh. Bản này chỉ gồm tài liệu và ba cảnh thử; không đổi đường dựng nào đang chạy.

Nhãn dùng trong bài: **[ĐO]** số lấy trong phiên này hoặc từ file đo có sẵn trong repo; **[QS]** đọc từ trang công khai ngày 26/12/2026; **[ƯỚC]** ước lượng, chưa đo; **[PĐ]** phỏng đoán.

## 0. Kết luận

"Explainer" ở đây là cảnh vẽ bằng mã, trong đó người xem **thấy một vật biến đổi đúng theo lời đang đọc**. Nó trả lời câu "vì sao" và "tính thế nào". Nó không thay bảng tra cứu, không thay ảnh gợi cảm xúc, và không phải lúc nào cũng đáng công.

| Kênh | Kết luận | Tỉ lệ nên thử | Đo bằng |
|---|---|---|---|
| **FS** | Dùng trong **Long**, ở câu giảng cơ chế và cách tính (Tam Tai, Kim Lâu, ngũ hành, nạp âm). **Không** đụng Short tra cứu đang thắng nhờ bảng ở khung đầu. | 3–6 cảnh mỗi Long, mỗi cảnh 15–40 giây, khoảng 5–8% thời lượng | đường giữ chân tại đoạn cảnh cơ chế so với đoạn bảng chữ trong cùng bài |
| **BUD** | Dùng cho **giáo lý có cấu trúc** (31 cõi, các con số, tầng bậc) và **ví dụ có sẵn trong kinh** (mâm cơm, mũi tên, chiếc bè). **Không** dùng cho Đêm nghe, tụng kinh, đoạn vỗ về. | Long giảng giải 10–15%; Long truyện 1–2 cảnh; Đêm nghe 0%; Short thử 3 bài | số phút xem trung bình của Long so với trung vị 3,7 phút; engaged views của Short so với trung vị 356 |
| **VSD** | Giữ làm khuôn chính. Số lượt xem sớm rất tốt nhưng mới 10 bài, 0,5–4 ngày tuổi, chưa có AVP. Chưa nên kết luận gì hơn "đáng làm tiếp". | như hiện nay (5 Short/ngày) | bật Analytics cho máy dựng VSD, so engaged views theo loại bài |
| **CL** (vụ án) | Nên dùng cho mặt bằng hiện trường, tuyến đường, dòng thời gian đối chiếu. Làm qua #901 (biến thể của kho cảnh sẵn có), không bê máy dựng VSD sang. | 2–4 cảnh mỗi Long | tờ điểm rơi Long (#981) tại các cảnh ấy |
| **MIM** (công nghệ, AI) | Kênh hợp nhất về bản chất: đề của kênh vốn là "máy này chạy thế nào". | 20–35% | như CL |
| **CK** (kinh tế) | Kênh đã gần là explainer (biểu đồ). Chỉ thêm **ẩn dụ bằng vật** cho khái niệm khó; không cần dự án riêng. | 1–3 cảnh mỗi Long | như CL |

Phần CL, MIM, CK chỉ là đề xuất cho phiên phụ trách ba kênh ấy.

**Ba việc nên làm trước**

1. Làm bộ nối nhỏ để một cảnh vẽ bằng mã chèn được vào Long FS/BUD như một clip (mục 4.2), nghiệm thu bằng cảnh Tam Tai mẫu trên một chương dựng thử, không đăng.
2. Long BUD "31 cõi" (27/01/2027): 4–6 cảnh quanh một vật duy nhất là toà tháp 31 bậc. Đây là phép thử rõ nhất vì đề vốn là một tấm bản đồ, và hướng H1 của `2026-12-18-bud-render-dot-pha.md` đã cần đúng vật này.
3. Cho máy dựng VSD đọc được Analytics và ghi loại bài vào sổ số liệu. Không có bước này thì mọi kết luận về explainer vẫn chỉ dựa trên lượt xem thô.

**Lý do phản đối mạnh nhất** (đầy đủ ở mục 6): người xem FS đến để *tra phần của mình*, người xem BUD đến để *nghe và được vỗ về*. Cả hai kênh đang nghẽn ở đề và đóng gói, không nghẽn ở chỗ "khó hiểu". Explainer có thể làm đẹp thêm một phần mà người xem không thiếu, với giá mỗi cảnh một lần viết mã riêng.

## 1. Vì sao explainer VSD giải thích tốt

### 1.1 Tám cơ chế, đọc từ mã và phim đã dựng

Nguồn: `pipelines/vsd/lead/BRIEF.md`, `hyperframes_short/explainer/lib/stage.js`, ba cảnh `scenes/{bachdang,coloa,motcot}.js`, tờ khung ba bài mẫu `pipelines/vsd/lead/mau/*.jpg`.

| # | Cơ chế | Ở đâu trong mã / phim | Vì sao giúp hiểu |
|---|---|---|---|
| 1 | **Một câu "vật này hoá vật kia" trước khi viết** | BRIEF bước 3: "Không có câu ấy thì chưa có bài". Cổ Loa: năm lớp đất đắp hoá mai rùa. Bạch Đằng: mặt nước hạ xuống lộ bãi cọc. Một Cột: ngôi chùa là nhuỵ của đoá sen | Ý chính được mang bằng một hình, người xem nhớ hình thay vì nhớ câu |
| 2 | **Một không gian, một vật chính, không cắt cảnh** | Mỗi cảnh là một hàm vẽ theo giây `t`; máy quay đi theo mốc `camAt`, hai mốc trùng giây mới là cắt | Mắt không phải định hướng lại sau mỗi 4 giây như khi ghép ảnh |
| 3 | **Chuyển động gắn vào từng từ của lời** | `st.cue(câu, "từ")` trả giây của từ ấy; tiếng động cũng đặt theo từ (`"at": [2, "chín"]`) | Tai nghe "chín vòng" đúng lúc mắt thấy vòng thứ chín |
| 4 | **Cho xem thứ máy ảnh không chụp được**: cắt lớp, hạ nước, tháo rời | Cổ Loa cắt ngang luỹ; Một Cột nhấc mái, lộ đòn chống | Đây là phần ảnh tư liệu và ảnh AI không làm được, nên có lý do tồn tại |
| 5 | **Con số có vật mang** | "5 LẦN ĐẮP" đánh số ngay trên lớp đất; thước "4 m" đứng cạnh cột; chữ lớn tối đa 24 ký tự, mỗi lúc một cụm | Số không trôi trên nền trống |
| 6 | **Một chất liệu dân gian cho cả bài** | Cổ Loa: tranh Đông Hồ trên giấy điệp; Bạch Đằng: sa bàn; `ex_styles.json` xoay kiểu, không lặp | Không có cảnh "lấp chỗ" làm vỡ thế giới của bài |
| 7 | **Nhịp có cổng** | `STILL_MAX = 2.6` giây hình đứng yên; giây 0 vật đã chuyển động; nhịp mới ở giây 2–4 và 6–9 | Bài yếu của BUD mất người nhiều nhất ở giây 3–11 [ĐO, báo cáo 23/12] |
| 8 | **Nói rõ đâu là minh hoạ** | Dòng nhỏ "Mặt cắt: minh hoạ, không theo tỉ lệ"; `facts.md` mỗi câu một nguồn | Hình vẽ không bị hiểu thành tư liệu |

Cơ chế 1–5 là phần "giải thích". Cơ chế 6–8 là phần kỷ luật. Kênh khác muốn mượn thì phải mượn cả hai; chỉ mượn máy vẽ sẽ ra bảng chữ có hiệu ứng.

### 1.2 Số liệu VSD ủng hộ tới đâu

Lượt xem công khai của 48 Short mới nhất trên kênh, đọc lúc khoảng 22:00 ngày 26/12 (giờ Việt Nam). Loại bài phân bằng mắt trên ảnh khung của từng bài. [ĐO]

| Nhóm | Số bài | Lượt xem (xếp tăng dần) | Trung vị |
|---|---|---|---|
| Explainer vẽ bằng mã, đăng 23–26/12 | 10 | 3, 225, 316, 713, 942, 959, 1.044, 1.074, 1.196, 2.266 | **951** |
| Vòng tự động (thẻ chữ, ảnh), đăng 22–26/12 | 23 | 0 … 213 | **36** |
| Khuôn trước đó (ảnh AI + thẻ), đăng 19–21/12 | 14 | 1 … 1.083 | 406 |

So trong cùng ngày đăng:

| Ngày đăng (giờ Mỹ theo trang) | Explainer | Vòng tự động |
|---|---|---|
| 22/12 | chưa có | 151, 65, 15, 213, 0 |
| 23/12 | 713, 942, 3 | 141, 15, 44, 115, 43 |
| 24/12 | 2.266, 1.196, 1.044 | 52, 1, 15, 25, 41 |
| 25/12 | 1.074, 225, 959 | 36, 22, 21, 32, 108 |
| 26/12 | 316 | 36, 4, 8 |

Bài cao nhất: [Chuông Quy Điền](https://youtu.be/YHTNLM80yCw) 2.266 sau hai ngày, cao hơn đỉnh cũ của kênh (1.231). Tiếp theo: [Nước ta từng có mấy tên](https://youtu.be/o_F7SE1UZlk) 1.196, [Lương Thế Vinh cân voi](https://youtu.be/gHkO_4xzlnU) 1.074, [Thành Cổ Loa](https://youtu.be/jnJy1IPoWpo) 1.044, [Nguyễn Hiền xâu chỉ](https://youtu.be/tby-1IHC-Ww) 959, [Bạch Đằng 1288](https://youtu.be/ZGvOw_VXav0) 942.

**Đọc cho đúng mức:**

- Mẫu ít: 10 bài, tuổi 0,5–4 ngày (bài thứ 11 vừa lên chưa đầy một giờ lúc đọc, không tính). Chỉ có lượt xem; **chưa có engaged views, AVP, giây xem trung bình**. Từ 31/03/2025 mỗi lần phát lại Short được tính thêm một lượt xem.
- Explainer đăng ở khung 13:00, 19:30, 21:30; vòng tự động ở 06:30, 11:30, 15:00, 18:00, 20:30. Khung giờ khác nhau, chưa tách được.
- Đề cũng khác: explainer chọn đề "vì sao, bằng cách nào" về tên quen; vòng tự động nhiều đề dạng tiểu sử, sự kiện.
- Nhóm so sánh yếu. Explainer gấp 26 lần vòng tự động, nhưng chỉ gấp 2,3 lần khuôn ảnh AI của tuần trước. Chín trong mười bài nằm quanh hoặc dưới mức 1.000–1.200 mà kênh đã từng chạm. Chỉ một bài vượt hẳn.
- Một bài explainer (Trần Anh Tông, lặp vòng 18 giây) đứng ở 3 lượt xem sau ba ngày. Chưa rõ vì sao; vẫn tính vào trung vị.
- Trong tuần 14–20/12, AVP của Short VSD trung vị 54% [ĐO, `2026-12-21-thang-thua-3kenh.md`]. Chưa biết explainer có cải thiện con số này không; đây mới là câu hỏi chính.

Kết luận dùng được: **explainer là khuôn duy nhất của VSD tuần này được phân phối đều ở mức 700–1.200, có một bài 2.266**. Chưa chứng minh được explainer "giải thích tốt nên giữ người xem"; điều ấy cần AVP.

## 2. Ngoài kia làm gì hiệu quả

Lượt xem đọc từ trang tìm kiếm và trang video công khai ngày 26/12/2026 [QS]. Không tải video nào. Nhận xét về cách dựng của kênh ngoài dựa trên tiêu đề, ảnh bìa và hiểu biết chung về kênh; không bóc từng cảnh.

### Phong thuỷ, tử vi

| Video | Lượt xem | Điều rút ra |
|---|---|---|
| [Những vấn đề cơ bản của Tử Vi (Phần 1)](https://youtu.be/tDJkMAYZKuQ), kênh Vui Vẻ | 590 nghìn, 2 tháng | Explainer hoạt hình tiếng Việt về tử vi có người xem. Kênh lớn, nên không suy thẳng sang FS |
| [Thân, Mệnh, Tứ Hoá, Can Chi, Âm Dương, Ngũ Hành trong Tử Vi](https://youtu.be/PtS7bDMB3sc), Vui Vẻ | 181 nghìn, 1 tháng | như trên |
| [Cách tính bàn tay Kim Lâu, Hoang Ốc](https://youtu.be/K7EKoFCMxhQ) | 125 nghìn, 5 năm | Có cầu tìm kiếm bền cho **"cách tính"**, dù hình chỉ là bàn tay và bảng |
| [Cách tính Tam Tai, Kim Lâu, Hoang Ốc rất dễ hiểu](https://youtu.be/C1GmoSRphlc) | 74 nghìn, 6 năm | như trên |
| [Hướng dẫn tính tuổi Kim Lâu cực dễ 1368](https://youtu.be/cbNVGtybHOQ) | 41 nghìn, 5 năm | Tiêu đề chứa luôn đáp án "1, 3, 6, 8" |
| [The myth behind the Chinese zodiac](https://youtu.be/may2s9j4RLk), TED-Ed | 9,7 triệu | Hoạt hình cắt giấy cho mười hai con giáp: chất liệu Á Đông, một câu chuyện |
| [The hidden meanings of yin and yang](https://youtu.be/ezmR9Attpyc), TED-Ed | 5,1 triệu | Một vật (vòng âm dương) biến đổi suốt bài |
| [How feng shui shaped Hong Kong's skyline](https://youtu.be/mlDBgOkxgS8), Vox | 3,7 triệu | Phong thuỷ kể bằng bản đồ và công trình thật |

Điều đáng chú ý cho FS: các bài "cách tính" tiếng Việt có lượt xem dài hạn nhưng dựng rất thô. Đó là chỗ một cảnh cơ chế đẹp có thể hơn, **nếu nằm trong một đề tra cứu theo tuổi** (ADR-0019: đề kiến thức thuần không có lưu lượng tìm kiếm).

### Phật giáo

| Video | Lượt xem | Điều rút ra |
|---|---|---|
| [Buddhism Explained](https://youtu.be/lNdgT6VCuu0), Cogito | 2,48 triệu | Explainer hoạt hình 20 phút, sơ đồ và bản đồ |
| [Đạo Phật thực sự là gì? Hiểu ngay trong 5 phút](https://youtu.be/vM72RVJ9iGk), Kiến Thức Thú Vị | 1,07 triệu, 4 năm | Explainer tiếng Việt cho người mới |
| [Tất tần tật về hệ thống Phật giáo của Việt Nam trong 11 phút](https://youtu.be/wH_fVBpADsw) | 118 nghìn, 10 tháng | Sơ đồ hệ phái |
| [The 31 Planes of Existence: Buddhist Abhidhamma Explained](https://youtu.be/tOcJzoqku-w) | 164 nghìn, 1 năm | Đúng đề 31 cõi, 17 phút |
| [The 31 Planes of Existence, Buddha's Map of Consciousness](https://youtu.be/csHVstoxppU) | 74 nghìn, 1 năm | như trên |
| [Chư Thiên, 31 cõi trời](https://youtu.be/zep0aHnElFQ), Radio Suy Ngẫm | 118 nghìn, 9 tháng | Tiếng Việt, 68 phút, **dạng nghe** |
| [Sáu cõi đến sau khi chết](https://youtu.be/V6tMy4Qk5k4), Radio Suy Ngẫm | 200 nghìn, 2 năm | Tiếng Việt, 30 phút, dạng nghe |
| [Tứ Diệu Đế, diễn giải từ kinh gốc](https://youtu.be/0lM4OvdDhTY) | 455 nghìn, 1 năm | 68 phút, dạng nghe |

Ở ngách Phật giáo tiếng Việt, bài nhiều lượt xem nhất về giáo lý đều là bài **nghe dài**. Explainer thắng ở lớp người mới ("Đạo Phật là gì"), không thấy thắng ở lớp Phật tử nghe pháp. Khớp với chẩn đoán 18/12: người dùng Long BUD phần lớn là người nghe, trung vị xem 12%.

### Lịch sử, văn hoá Việt

Đã bóc kỹ 12 Short trong báo cáo 23/12 (trích trong `pipelines/vsd/lead/Y_TUONG.md`): Zack D. Films mở giữa hành động, mỗi câu một thao tác thấy được ([Đấu trường ngập nước](https://youtu.be/1viUer3QQ18) 32,9 triệu). Bài dài: [Tóm tắt nhanh lịch sử Việt Nam](https://youtu.be/MjeFdeEBZBo), EZ Sử, 17,4 triệu; [4000 năm lịch sử Việt Nam trong 61 phút](https://youtu.be/8zm03EjUOVo), Văn Vở, 5,7 triệu. Cả hai là hoạt hình nét đơn giản, một giọng kể.

### Vụ án, công nghệ, kinh tế (cho CL, MIM, CK)

| Video | Lượt xem | Điều rút ra |
|---|---|---|
| [The Hunt for America's Smartest Killer](https://youtu.be/wkVygetgeRY), fern | 13,9 triệu | Hiện trường dựng 3D góc chéo, người là hình khối không mặt |
| [The Search For D. B. Cooper](https://youtu.be/CbUjuwhQPKs), LEMMiNO | 24,7 triệu | Hồ sơ nền tối, bản đồ, dòng thời gian |
| [Thảm án Lê Văn Luyện](https://youtu.be/7iy1i6iV12M), Kỳ Án 3D Lab | 129 nghìn sau 2 ngày | **Kênh Việt đang làm vụ án bằng 3D và được phân phối nhanh** |
| [Vụ Tô Thị Ty Na](https://youtu.be/jHF2T70cMko), Kỳ Án 3D Lab | 79 nghìn sau 4 ngày | như trên |
| [Transformers, the tech behind LLMs](https://youtu.be/wjZofJX0v4M), 3Blue1Brown | 12 triệu | Một cơ chế, đi từng bước, mọi thứ vẽ bằng mã |
| [Vì sao chip 2nm khó đến mức gần như bất khả thi?](https://youtu.be/4d9JgiElfOM) | 172 nghìn, 2 tuần | Đề đứng đầu bản tin MIM ngày 26/12; là đề "vì sao máy khó làm" |
| [Giải thích cách sản xuất chip dễ hiểu nhất](https://youtu.be/D5JKdAhszIY) | 264 nghìn | như trên |
| [How The Economic Machine Works](https://youtu.be/PHe0bXAIuk0), Ray Dalio | 160 triệu | Cả nền kinh tế kể bằng một cỗ máy |
| [Giải thích khủng hoảng kinh tế 2008 bằng hoạt hình](https://youtu.be/g44Es0qxiXg), Lóng | 1,3 triệu | Explainer kinh tế tiếng Việt |
| [Giải thích về kinh tế cho người chưa biết gì](https://youtu.be/ajSgPQMVSiw), Mèo Giải Thích | 289 nghìn, 11 tháng | như trên |

Repo gốc `doorlessai/explainer-video` (MIT, 6,6 nghìn sao, 133 kiểu) có sẵn kiểu cho cả ba ngách: `fern-3d-crime-room`, `lemmino-noir-dossier`, `split-timeline-heist` (vụ án); `llm-transformer-3d`, `machine-cutaway-3d`, `system-arch-iso` (công nghệ); `inflation-basket-shrink`, `macro-cycle-clock`, `polymatter-vector-econ` (kinh tế). Không có kiểu nào cho phong thuỷ hay Phật giáo: hai kênh ấy phải tự nghĩ ngôn ngữ hình, như mục 3.

## 3. Từng kênh

Ba cảnh mẫu ở `docs/research/explainer-6-kenh/`. Cả ba dùng nguyên máy chụp của VSD, khung ngang 1920×1080, không lời đọc; mốc giây là ước lượng 0,24 giây mỗi tiếng.

### 3.1 FS Phong Thuỷ

**Hiện trạng.** Long FS đã có gần nửa thời lượng là "cảnh dữ liệu" (Tam Tai: HyperFrames khoảng 47%, `director.md`). Nhưng cảnh dữ liệu ấy chủ yếu là **bảng chữ**: plan Long Kim Lâu có 46 cảnh `ledger` trên 85 cảnh đồ hoạ; Tam Tai có 29 trên 64 [ĐO, đếm từ plan]. Tờ khung cho thấy rất nhiều khung nền đen với vài dòng chữ nhỏ. Bảng trả lời "tuổi nào", không trả lời "vì sao lại ba năm ấy".

**Nên dùng** (trong Long):
- Câu giảng luật và cách tính: "mỗi nhóm có ba năm liền", "chia cho chín, nhìn số dư", "tương sinh đi vòng, tương khắc đi chéo".
- Câu gỡ nghịch lý: "tam hợp Thái Tuế mà vẫn Tam Tai".
- Ngay trước bảng tra lớn, để bảng xuất hiện như kết quả của cảnh vừa xem.

**Không nên dùng:**
- Short tra cứu (ngày tốt, bảng nhiều tuổi). Khuôn `month_sheet` có AVP 277%, 4/5 bài trên 10 nghìn lượt xem [ĐO, 21/12]; nó thắng vì bảng đọc được **từ khung đầu**. Một cảnh dựng dần sẽ lấy mất đúng thứ ấy.
- Bảng phần thưởng giữa Long: phải đứng yên cho người xem dừng hình.
- Đoạn luận từng tuổi, đoạn kết vỗ về, đoạn hoá giải: không có cơ chế nào để vẽ; ảnh đúng nghĩa hợp hơn.
- Không để cảnh cơ chế kéo đề về phía "kiến thức trường phái" (ADR-0019).

**Bộ chất liệu FS** (để không giống VSD):

| | FS | VSD (để so) |
|---|---|---|
| Chất liệu | sơn mài: nền then, loang cánh gián, vàng quỳ, khảm vỏ trứng, xà cừ | tranh Đông Hồ, giấy điệp, sa bàn, mỗi bài một kiểu |
| Vật chính | đĩa mười hai chi (Ngọ ở trên như la bàn), bàn cửu cung chín ô, vòng sáu mươi hoa giáp, thẻ gỗ | thành, thuyền, chùa, người thợ |
| Màu | then `#150807`, cánh gián `#5a1a10`, vàng quỳ `#E8C36A`, ngà `#F1E6CF`; năm màu hành: `#5E8FCB` Thuỷ, `#EDE2CB` Kim, `#D9552F` Hoả, `#5FB58A` Mộc, vàng đất cho Thổ | màu bột tranh dân gian, sáng |
| Chuyển động | xoay vành, kéo sợi chỉ vàng, khảm từng mảnh, ánh bóng lướt mặt sơn; dứt khoát, có điểm dừng | máy quay bay, cắt lớp, người làm việc |
| Âm thanh | mõ gỗ, tiếng tick khi mảnh khảm vào chỗ, chuông nhỏ khi khép vòng | trống, cồng, tiếng bút |
| Cấm | người, mặt, tay; màu đỏ doạ cho hạn; hứa tiền | cảnh sau 1858 |

Cung Tam Tai trong cảnh mẫu mang màu hành của chính nhóm tam hợp, không tô đỏ: đúng luật "không doạ".

**Năm cảnh cụ thể**

1. **Tam Tai: bốn nhóm, mỗi nhóm ba năm, khép kín vòng mười hai** (đã dựng mẫu). Gắn Long `L_fs_2027_tamtai`, chương 1, bốn câu lời đã duyệt. Bốn tam giác tam hợp được kéo bằng chỉ vàng; soi nhóm Hợi Mão Mùi; cung Tỵ Ngọ Mùi khảm lên vành ngoài cùng ba mốc 2025, 2026, 2027; cuối cảnh bốn cung của bốn nhóm ghép lại vừa kín vòng. Bảng bên phải hiện cùng nhịp, nên bảng là *kết quả* của hình.

   ![FS Tam Tai](explainer-6-kenh/khung/fs_tamtai.jpg)

2. **Kim Lâu: phép chia cho chín.** Long `L_fs_2027_kimlau`, mở bài và chương 1 ("Chia cho chín, nhìn số dư. Dư một, ba, sáu hoặc tám là phạm"). Bàn cửu cung chín ô; từng hạt (mỗi hạt một tuổi mụ) rơi lần lượt vào ô 1 tới 9 rồi quay vòng; hạt cuối dừng ở ô nào, ô ấy sáng. Bốn ô 1, 3, 6, 8 khảm sẵn tên Thân, Thê, Tử, Lục Súc. Lời hiện có đã viết "Chín ô tròn đang hiện đây, bốn ô đã tô đậm": lời đã chờ sẵn cảnh này.
3. **Tam hợp Thái Tuế mà vẫn Tam Tai.** Long Tam Tai, chương 4. Vẫn chiếc đĩa của cảnh 1: chi Mùi vừa là một đỉnh của tam giác tam hợp, vừa là mảnh cuối của cung Tam Tai. Hai vành xoay ngược nhau rồi dừng, cho thấy hai cách đếm khác nhau cùng rơi vào một ô.
4. **Mậu Thân 1968 và Kỷ Dậu 1969: vì sao hai năm sinh liền nhau chung một mệnh.** Vòng sáu mươi hoa giáp khảm sáu mươi mảnh; các mảnh dính nhau thành từng đôi, mỗi đôi một màu nạp âm; đôi Mậu Thân, Kỷ Dậu trượt ra giữa. Dữ kiện nạp âm phải lấy từ `facts.json` của bài, không lấy từ bản nghiên cứu này.
5. **Ngũ hành: sinh đi vòng, khắc đi chéo.** Cho Long có đoạn ngũ hành (ví dụ `L_fs_dem_thuy`) và cho làn Short ngũ hành nếu mở lại. Năm mảnh khảm trên một đĩa; mũi chỉ vàng đi quanh thành vòng tương sinh; rồi chính vòng ấy gập lại thành ngôi sao năm cánh tương khắc.

### 3.2 BUD Phật giáo

**Hiện trạng.** Long BUD có 12 cảnh mỗi phút, 31% là clip, xen b-roll chung làm vỡ thế giới của bài; người xem phần lớn là người nghe (trung vị xem 12%, 3,7 phút) [ĐO, 18/12]. Đối thủ ra bài 168 nghìn lượt xem với 0,5–0,8 ảnh mỗi phút. Hình không phải thứ quyết định ở ngách này.

**Nên dùng:**
- Giáo lý có **con số và tầng bậc**: 31 cõi, tuổi thọ từng cõi, bốn và tám, mười hai.
- **Ví dụ có sẵn trong kinh.** Kinh đã tự chọn vật để ví: mâm cơm không ai nhận (Tương Ưng 7.2), mũi tên thứ hai (Tương Ưng 36.6), chiếc bè (Trung Bộ 22), dây đàn (Tăng Chi 6.55), con rùa mù và khúc gỗ (Tương Ưng 56.48). Vẽ đúng vật ấy thì không phải bịa ẩn dụ, và không phải vẽ Đức Phật. Số hiệu kinh ở đây ghi theo trí nhớ, phải soát lại theo luật nguồn của kênh trước khi dùng.
- Mốc định hướng trong Long dài: "đang ở tầng nào, còn bao xa" (hướng H1 ngày 18/12).

**Không nên dùng:**
- Đêm nghe, tụng kinh, đoạn vỗ về: hình phải lùi lại. Thêm chuyển động là làm phiền.
- Cảnh truyện có nhân vật và cảm xúc (Nan Đà, Tỳ Lưu Ly): tranh trang nghiêm làm tốt hơn hình vẽ bằng mã.
- Bất cứ cảnh nào cần vẽ Đức Phật hay một vị thánh bằng nét đơn giản.

**Bộ chất liệu BUD:**

| | BUD |
|---|---|
| Chất liệu | gỗ trầm, ánh đèn dầu rọi từ trên, bụi sáng bay chậm, giấy dó ngà |
| Vật chính | tháp bậc trên đài sen, lá bồ đề, bát, mâm, bè, dây đàn, ngọn đèn |
| Hiện diện của Đức Phật | **toà trống dưới cội bồ đề, có vầng sáng**. Đây là cách mỹ thuật Phật giáo buổi đầu vẫn làm (Sanchi, Bharhut), nên trang nghiêm mà không cần vẽ hình người |
| Màu | nâu trầm `#1f120a`, vàng nghệ `#F0B24A`, ngà `#F6EAD0`, hồng sen `#C7785F`, than hồng `#D9623A` chỉ cho điều bất thiện |
| Chuyển động | chậm, vào ra trong 0,8–1,4 giây, không nảy, không rung; vật thiêng (vầng sáng, toà) **đứng yên** trong khi vật đời thường chuyển động |
| Âm thanh | chuông bát, chime, khoảng lặng; không trống, không whoosh |
| Cấm | hình Đức Phật kiểu hoạt hình, biểu tượng tôn giáo khác, cảnh cực hình, lời gán cho Phật mà không có kinh |

**Năm cảnh cụ thể**

1. **31 cõi là bốn con số: 4, 7, 16, 4** (đã dựng mẫu). Gắn Long `L_bud_31coi` (27/01/2027), chương 1, sáu câu liền của lời đang soạn. Toà tháp 31 bậc có sẵn dạng bóng mờ; bốn con số hiện thành hàng khi được đọc, rồi từng số bay về cạnh nhóm bậc của nó trong lúc nhóm ấy đặc lại; bậc cõi người có ngọn đèn; bốn bậc vô sắc tan thân, chỉ còn đường sáng ("không còn thân, chỉ còn tâm"); cuối cảnh một ngoặc ôm cả tháp và số đếm lên 31.

   ![BUD 31 cõi](explainer-6-kenh/khung/bud_31coi.jpg)

2. **Tuổi thọ tăng theo tầng** (cùng Long, đoạn "Tới Tha Hoá Tự Tại... là chín tỷ hai trăm mười sáu triệu năm"). Cạnh mỗi bậc trời dục giới là một cây nến; nến tầng trên dài gấp bốn tầng dưới, khung hình phải lùi ra mới chứa nổi; nến cõi người co lại còn một chấm. Con số chỉ lấy từ gói dữ kiện của bài.
3. **Ngũ Tịnh Cư: năm cõi Đức Phật chưa từng sinh** (cùng Long, chương trả lời lời thách). Một vệt sáng đi qua mọi bậc của tháp, riêng năm bậc vẫn tối và trong. Không cần chữ nào ngoài con số 5.
4. **Khi bị chửi mắng: mâm cơm không ai nhận** (đã dựng mẫu; đề 30/01/2027). Lời mắng là những mảnh nhọn bay ra từ khung cửa; tới lời hỏi "dọn cơm đãi khách" các mảnh hoá thành mâm cơm; mâm dừng trước toà, khoảng cách không khép lại; mâm quay về; rồi hoá lại thành mảnh nhọn, rơi về bậc cửa. Toà trống và vầng sáng không đổi từ đầu tới cuối: đó là điều cảnh muốn nói. Lời trong file mẫu là lời phỏng theo, **chưa đối chiếu bản dịch**.

   ![BUD mâm cơm](explainer-6-kenh/khung/bud_monqua.jpg)

5. **Khi bị chửi mắng: mũi tên thứ hai** (cùng đề, nếu lời có dùng). Một mũi tên cắm xuống đất là cái đau đã xảy ra; bàn tay vô hình giương mũi thứ hai là phần mình tự thêm; mũi thứ hai tan thành lá bồ đề trước khi rời cung.

### 3.3 VSD

Không đổi cách làm. Ba lưu ý:
- **Chưa tăng tỉ lệ 3D.** Trên máy dựng VSD một Short 3D mất khoảng 30 phút, 2D khoảng 7 phút (`BRIEF.md`). Trong mười bài đã đăng, cả bốn bài trên 1.000 lượt xem đều là 2D (cao nhất là Chuông Quy Điền); hai bài 3D được 942 và 316. Mẫu quá ít để nói 3D kém, nhưng đủ để nói 2D không thiệt.
- **Đọc số theo engaged views và AVP**, không theo lượt xem. Phép thử lặp vòng 8 cặp trong `BRIEF.md` đã thiết kế đúng; thiếu quyền Analytics trên máy dựng thì không chấm được.
- **Rủi ro lớn nhất là lặp tay nghề**: cùng một bộ vẽ (`viet2d.js`), cùng dáng người, cùng bố cục chữ trên, vật giữa, phụ đề dưới. Cổng xoay kiểu đã có; nên soi thêm sáu bài liền nhau trên một tờ mỗi tuần.

### 3.4 CL, MIM, CK (đề xuất)

Theo `creator_v2/CLAUDE.md`, ba kênh là CL "Into The Killer's Mind" (vụ án), MIM "Mind in the Machine" (công nghệ, AI), CK "Biểu Đồ Biết Nói" (kinh tế, chứng khoán).

| Kênh | Đoạn nên dùng | Đoạn không nên | Chất liệu riêng | Ví dụ cảnh |
|---|---|---|---|---|
| CL | "hắn vào bằng lối nào", "vì sao 75 phút ấy không ai thấy", tuyến di chuyển, hai lời khai lệch nhau | tái hiện bạo lực, thân thể nạn nhân; đoạn chân dung và cảm xúc gia đình | hồ sơ giấy, mặt bằng nét kỹ thuật trên nền tối, ghim đỏ, băng dính; người là khối không mặt | mặt bằng căn nhà nhìn chéo, vệt đi của hung thủ vẽ dần theo lời; hai dòng thời gian chạy song song, chỗ lệch sáng lên |
| MIM | gần như mọi đoạn "máy làm việc thế nào": chip, mô hình ngôn ngữ, robot | tin tức, phát ngôn, giá cổ phiếu | bản vẽ kỹ thuật, lưới, ánh xanh lạnh, khối trong suốt | một từ đi qua các lớp của mô hình; lát cắt transistor thu nhỏ tới khi nguyên tử đếm được |
| CK | khái niệm trừu tượng cần một vật: lạm phát, lãi kép, chu kỳ | số liệu: biểu đồ đã đủ; không logo, mã cổ phiếu, tên công ty (luật kênh) | giấy kẻ ô, đồng xu, cân, giỏ hàng | giỏ hàng co lại theo năm trong khi tờ tiền giữ nguyên; đồng hồ chu kỳ bốn pha |

Cách làm: theo #901, thêm biến thể vào kho cảnh `casewide`/`casefile` đang có. Sáu Long chuẩn của `creator_v2` là mức phải so (luật "cải thiện là thêm vào hệ thống đang chạy"). Không cần bê máy dựng của VSD sang: `creator_v2` đã có cảnh bản đồ, hồ sơ, biểu đồ; thứ thiếu là cơ chế 1–3 ở mục 1.1, tức là cách *nghĩ* cảnh.

## 4. Nối vào máy dựng đang có

### 4.1 Cái đã có

- Máy vẽ: `hyperframes_short/explainer/` (`lib/stage.js` 99 dòng, `capture.py`, `build.py`). Cảnh là một file JS xuất `init(st)` trả về hàm vẽ theo giây. Chạy được cả khung dọc lẫn khung ngang (`"kho": "ngang"`), đã dùng cho Long VSD (`pipelines/vsd/long_ex.py`).
- Long FS/BUD: `hyperframes_bridge.py` nhận `media: {"kind": "video", "path": ...}` cho từng câu, bố cục `full`.
- Ba cảnh mẫu của bản này chạy bằng đúng `capture.py`, không sửa dòng nào của máy dựng.

### 4.2 Long FS và BUD: chèn cảnh như một clip (nên làm trước)

Đường đi: lời và giọng của Long giữ nguyên → lấy mốc từng từ của vài câu cần cảnh → dựng cảnh thành mp4 câm 1920×1080 → khai trong plan như một clip `full` cho đúng các câu ấy.

Còn thiếu:

| Việc | Vì sao | Công [ƯỚC] |
|---|---|---|
| Đổi mốc từ của Long (manifest giọng, `hf_align`) sang `timing.json` cho một dải câu | cảnh cần `st.cue(câu, "từ")` theo giọng thật | nửa ngày |
| Tắt `st.captions` trong cảnh | Long đã có phụ đề riêng; để nguyên sẽ thành hai lớp phụ đề | vài dòng |
| Kiểm clip giữ đúng độ dài, không lặp, không bị cắt theo câu | chưa kiểm trong phiên này | 1–2 giờ |
| Đưa tiếng động của cảnh vào lớp trộn của Long | hiện tiếng động explainer đi qua `studio.mix_audio` của Short | nửa ngày |
| Soát chữ: dùng sổ `texts.json` mà `capture.py` đã ghi (vùng an toàn, cỡ chữ) | `hf_qa` không nhìn được chữ nằm trong clip | 2–3 giờ |
| Tính cảnh này là "đồ hoạ dữ liệu" trong `media_plan`/`visual_mix` | để không bị đếm là stock hay clip AI | 1–2 giờ |
| Bộ vẽ riêng kênh `lib/fs2d.js`, `lib/bud2d.js` | nền, đĩa, tháp, toà trống... viết một lần, cảnh sau gọi lại | 1–2 ngày mỗi kênh, làm dần theo cảnh |

Phương án khác là viết loại cảnh mới trong `longform.js`. Hợp cho vật dùng lại nhiều (đĩa mười hai chi có tham số), không hợp cho cảnh viết riêng từng bài. Nên để sau khi biết cảnh nào thật sự lặp lại từ ba lần.

### 4.3 Short FS và BUD

`build.py` đã dựng trọn Short có giọng, nhưng thư mục ra và giọng đang gắn với VSD. Cần cho nó nhận kênh, rồi đưa mp4 vào đường đăng sẵn có (`tools/publish/upload_fs.py`, `upload_bud.py`). [ƯỚC] nửa ngày tới một ngày. Chỉ làm khi phép thử Short ở mục 5 được duyệt.

### 4.4 Công người và giờ máy

| Số | Giá trị | Loại |
|---|---|---|
| Short VSD 36 giây, 2D, Mac có GPU, 4 tiến trình | 82 giây trọn bài (đọc lời 2,5 + chụp 75 + trộn tiếng 4) | [ĐO] `vsd_ex_coloa.render.json` |
| Short VSD 36 giây, 3D, cùng máy | 108 giây | [ĐO] `vsd_ex_bachdang.render.json` |
| Cảnh mẫu FS 18,5 giây, khung ngang 2D, **một** tiến trình, Mac đang bận (tải 18) | 48 giây, tức 2,6 giây máy cho mỗi giây phim | [ĐO] phiên này |
| Máy dựng VSD (không GPU): một Short | 2D khoảng 7 phút, 3D khoảng 30 phút | ghi trong `BRIEF.md`, không đo lại |
| Máy dựng VSD: 45 giây phim Long | 2D khoảng 8 phút, 3D khoảng 35 phút | ghi trong `long_ex.py` |
| Công viết một cảnh | 3–5 vòng chụp rồi sửa; `BRIEF.md` đặt trần 90 phút một bài | quy ước của VSD |
| Ba cảnh mẫu của bản này | mỗi cảnh 83–124 dòng mã (dòng dài), 3–5 vòng chụp rồi sửa | [ĐO] phiên này |
| Thêm vào một Long FS: 4 cảnh × 25 giây | giờ máy không đáng kể (dưới 5 phút trên Mac); công agent 4–6 giờ cho lần đầu, [PĐ] giảm còn 1–2 giờ khi có bộ vẽ kênh | [ƯỚC] |

Giờ máy không phải chỗ đắt. Chỗ đắt là **mỗi cảnh một lần nghĩ và một lần viết**, không tự động hoá được như bảng.

## 5. Thử nghiệm nhỏ

Các ngưỡng dưới đây để quyết làm tiếp hay dừng. Không ngưỡng nào thành cổng chặn.

| # | Kênh | Bài | So với | Chỉ số | Nhân rộng nếu | Bỏ nếu |
|---|---|---|---|---|---|---|
| T1 | BUD Long | `L_bud_31coi` (27/01) với 4–6 cảnh tháp 31 bậc | 8 Long BUD gần nhất (trung vị 3,7 phút, xem 12%) và chính bài ấy ở các đoạn không có cảnh | phút xem trung bình 7 ngày và 28 ngày; độ dốc đường giữ chân trong 20 giây quanh mỗi cảnh; đỉnh "phát lại nhiều" | phút xem trung bình ≥ 4,8 và không cảnh nào có bậc tụt rõ | người xem rời ngay tại cảnh ở từ 2 trong số các cảnh |
| T2 | FS Long | Long tra cứu kế tiếp chưa dựng (ví dụ Mậu Thân 1968 + Kỷ Dậu 1969) với 3–4 cảnh cơ chế | trong cùng bài: đoạn cảnh cơ chế so với đoạn `ledger`; ngoài bài: Tam Tai, Kim Lâu, Lên hương | độ dốc giữ chân theo đoạn (`hf_long_retention.py`); phút xem trung bình | độ dốc ở đoạn cảnh cơ chế tốt hơn trung vị đoạn `ledger` của chính bài | không khác hoặc kém hơn: giữ bảng, dừng |
| T3 | BUD Short | 3 bài "ví dụ trong kinh" 20–30 giây (mâm cơm, mũi tên, rùa mù) | Short thẻ tượng đăng cùng tuần | engaged views 7 ngày, AVP, giây xem | 2/3 bài ≥ 700 engaged views (gấp đôi trung vị 356) và AVP ≥ 81% | cả ba dưới trung vị |
| T4 | FS Short | 4 cặp ở **khung của làn đang thua** (luật 18/12): bài A "cách tính trong 15 giây" có bàn cửu cung đủ chín ô từ khung 0; bài B bảng tĩnh cùng đề | A so với B trong cặp | engaged views 7 ngày; AVP | A thắng ≥ 3/4 cặp và AVP A ≥ 114% | AVP A dưới 100%: bảng đã đủ, dừng |
| T5 | VSD | tiếp phép thử 8 cặp trong `BRIEF.md`; thêm cột loại bài | explainer, lặp vòng, vòng tự động | engaged views, AVP, giây xem ở 72 giờ và 7 ngày | n ≥ 30 explainer có số 7 ngày thì mới chốt tỉ lệ | |
| T6 | CL/MIM/CK | một chương dựng thử với 2 cảnh cơ chế | chương tương ứng của `golden` | tờ soát và tờ điểm rơi (#981) | do phiên phụ trách quyết | |

Giới hạn phải nhớ khi đọc T1 và T2: Long BUD và Long FS mới thường chỉ có vài trăm lượt xem. Theo luật L6 của `long-packaging`, dưới 1.500 lượt hiển thị thì không kết luận về đóng gói; với đường giữ chân cũng nên coi là chiều hướng. So trong cùng một bài (đoạn có cảnh và đoạn không) đỡ nhiễu hơn so giữa các bài.

T4 có thể thua ngay từ thiết kế: thứ FS thắng là bảng đọc được ở khung 0. Vì vậy bài A buộc phải có đủ chín ô từ khung đầu, cảnh chỉ thêm phần "hạt rơi vào ô".

## 6. Lý do phản đối

1. **Giải sai bài toán.** FS thắng nhờ người xem tra phần của mình (bảng 10 giây, AVP 277%). BUD thắng, khi thắng, nhờ đề và cảm giác nghe; đối thủ 168 nghìn lượt xem gần như không có hình. Hai kênh nghẽn ở đề, tiêu đề, ảnh bìa (chính chủ kênh đã chốt "đóng gói trước hiệu ứng"). Explainer cải thiện phần hiểu, mà chưa có số nào nói người xem bỏ đi vì không hiểu.
2. **Không thành mặc định được.** Bảng sinh ra từ dữ liệu; cảnh cơ chế phải nghĩ và viết từng cái. Với nhịp nhiều Long mỗi tuần, thứ phải làm tay sẽ bị bỏ trước tiên, hoặc thoái hoá thành "bảng có hiệu ứng". Bài học 10/11: cải thiện chỉ sống khi thành mặc định.
3. **Bằng chứng VSD còn mỏng.** Mười bài, bốn ngày, chỉ lượt xem, khung giờ và đề khác nhóm so sánh. Chín trong mười bài chưa vượt mức kênh đã từng chạm.
4. **Ba kênh chung một máy vẽ sẽ giống nhau.** Cùng `stage.js`, cùng kiểu phụ đề, cùng cách đặt chữ lớn. YouTube coi nội dung hàng loạt theo khuôn là rủi ro. Bộ chất liệu ở mục 3 giảm rủi ro này chứ không xoá được.
5. **BUD là chỗ dễ lỡ tay nhất.** Hình vẽ bằng mã dễ bị nhìn thành hoạt hình. Toà trống và vầng sáng là cách an toàn, nhưng vẫn cần chủ kênh xem một cảnh thật trước khi dùng rộng.
6. **Kéo lời về phía "giảng".** Có cảnh đẹp thì người viết muốn thêm đoạn giảng cho đáng cảnh. Với FS, đó là đi ngược ADR-0019.

**Nói thẳng chỗ không nên dùng:** Short tra cứu FS; Đêm nghe và tụng kinh BUD; mọi đoạn vỗ về của cả hai kênh. Với CK, không cần mở dự án explainer: kênh đã là biểu đồ, chỉ cần vài vật ẩn dụ. Không kênh nào nên dùng explainer cho trọn một video, trừ VSD đang làm và MIM nếu phiên phụ trách muốn thử.

## 7. Đề xuất ticket con

| Ưu tiên | Ticket | Xong khi |
|---|---|---|
| P1 | **Bộ nối cảnh cơ chế vào Long FS/BUD** (mục 4.2): mốc từ, tắt phụ đề, kiểm độ dài clip, soát chữ | Cảnh Tam Tai mẫu nằm đúng chỗ trong một chương dựng thử của Long Tam Tai, khớp giọng thật, một lớp phụ đề; không đăng |
| P1 | **Long BUD 31 cõi: 4–6 cảnh tháp 31 bậc** (T1), gộp với hướng H1 ngày 18/12 | Chủ kênh xem tờ khung trước 20/01; dựng kịp lịch 27/01 |
| P1 | **Số liệu VSD theo loại bài**: quyền Analytics cho máy dựng, cột loại (explainer, lặp vòng, tự động) trong sổ số liệu | Có bảng engaged views và AVP theo loại cho bài đăng từ 23/12 |
| P2 | **Bộ vẽ FS** (`lib/fs2d.js`): nền sơn mài, đĩa mười hai chi, bàn cửu cung, vòng hoa giáp; kèm cảnh Kim Lâu | Cảnh Kim Lâu dựng được từ dưới 60 dòng nhờ bộ vẽ |
| P2 | **Bộ vẽ BUD** (`lib/bud2d.js`): toà trống, lá bồ đề, đài sen, tháp bậc, mâm; kèm 3 Short "ví dụ trong kinh" (T3) | Ba Short qua soát nguồn và soát hình, hẹn giờ theo luật kênh |
| P2 | **FS Long kế tiếp với 3–4 cảnh cơ chế** (T2) | Có so sánh độ dốc giữ chân theo đoạn sau 28 ngày |
| P3 | **FS Short 4 cặp ở khung thua** (T4); cần `build.py` nhận kênh (mục 4.3) | Bảng so 4 cặp sau 7 ngày |
| P3 | **CL/MIM/CK**: chuyển mục 3.4 và danh sách kiểu ở mục 2 vào #901 | Phiên phụ trách ba kênh nhận hoặc từ chối, có lý do |
| P3 | **Ghi vào ADR-0020 một đoạn**: cảnh cơ chế là một lựa chọn cho "câu giải thích cơ chế", cạnh bảng; kèm bộ chất liệu từng kênh. Là hướng dẫn, không phải cổng | ADR cập nhật, runbook trỏ tới |

## 8. Cảnh mẫu: file và cách chạy

```
docs/research/explainer-6-kenh/
  chup.py            chụp thử một cảnh, ghép tờ khung
  fs_tamtai.js/.json     FS · Tam Tai (18,5 giây)
  bud_31coi.js/.json     BUD · 31 cõi (24,4 giây)
  bud_monqua.js/.json    BUD · mâm cơm không ai nhận (16,7 giây)
  khung/*.jpg        tờ khung nén, tổng khoảng 0,4 MB
```

Chạy từ gốc repo bằng python của môi trường dựng: `python docs/research/explainer-6-kenh/chup.py fs_tamtai --at 1.2,5.6,9.6,13.7,18.4`. Thêm `--keep <thư mục> --mp4` để lấy khung gốc và bản mp4 câm.

Điều đã kiểm trên ba cảnh: mở từng tờ khung và khung phóng to; dấu tiếng Việt đúng; sổ chữ của máy chụp không báo chữ nào ra ngoài vùng an toàn 60–1860 × 50–1030 hay nhỏ hơn 26 px. Điều chưa làm: chưa có giọng thật, chưa có tiếng động, chưa xem bản chuyển động trọn vẹn bằng mắt (mới dựng mp4 của cảnh FS để đo giờ máy), chưa ai ngoài phiên này duyệt.

Dữ kiện trong cảnh FS (bốn nhóm tam hợp và ba năm Tam Tai của từng nhóm; Tỵ 2025, Ngọ 2026, Mùi 2027) khớp với lời đã duyệt của Long Tam Tai. Cách chia 4, 7, 16, 4 trong cảnh BUD lấy nguyên từ lời đang soạn của Long 31 cõi.

## 9. Điều chưa chắc

- Explainer VSD có giữ người xem tốt hơn không: **chưa biết**, thiếu AVP và engaged views.
- Người xem BUD có chấp nhận hình vẽ bằng mã không: chưa thử trên kênh. Toà trống là suy luận từ truyền thống mỹ thuật, chưa phải phản hồi của Phật tử.
- Clip chèn vào Long qua `media.path` có giữ đúng độ dài và nhịp không: chưa kiểm.
- Số hiệu các kinh ở mục 3.2 ghi theo trí nhớ. Lời mẫu của cảnh mâm cơm là lời phỏng theo.
- Nạp âm của Mậu Thân, Kỷ Dậu và mọi dữ kiện FS ngoài cảnh 1: phải lấy từ gói dữ kiện của bài.
- Nhận xét về cách dựng của kênh ngoài (mục 2) không dựa trên bóc từng cảnh. Lượt xem của kênh lớn (Vui Vẻ, TED-Ed) phản ánh cả sức của kênh, không riêng định dạng.
- Mọi con số công ở mục 4.2 và 4.4 có nhãn [ƯỚC] là ước lượng của người viết.

## Nguồn trong repo

`pipelines/vsd/ex.py`, `long_ex.py`, `lead/BRIEF.md`, `lead/Y_TUONG.md`, `lead/ex_styles.json`, `lead/mau/`; `hyperframes_short/explainer/`; `docs/adr/0017`, `0019`, `0020`, `0021`; `docs/ops/lead-runbook-fs-bud-vsd.md`; skill `long-video`, `motion-library`, `motion-scene-dev`, `shorts-studio`, `shorts-lookup`; `docs/research/2026-12-18-bud-render-dot-pha.md`, `2026-12-21-thang-thua-3kenh.md`, `anim_style_catalog/`, `viral-2026-12/`; `docs/intel/latest/*.md` (26/12); `creator_v2/CLAUDE.md`. Repo ngoài: `github.com/doorlessai/explainer-video` (MIT); chỉ đọc mô tả và danh sách kiểu, không chép mã.

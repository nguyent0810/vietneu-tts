# Long BUD: tái đánh giá cách render và hướng đột phá (áp dụng đầu tiên cho Long "31 cõi", 27/01/2027)

Ngày 18/12. Vai: đạo diễn hình ảnh và âm thanh. Đầu vào:
- Bóc tách đối thủ "Phật Pháp Màu Nhiệm": `docs/research/2026-12-18-doi-thu-phat-phap-mau-nhiem.md` (mục "Bóc tách sâu").
- Số đo: `output/cl_staging/research_packaging/phatphapmaunhiem/*_analyze.json`, gồm `BUD_L_bud_tyluuly_analyze.json`.
- Tờ khung Tỳ Lưu Ly: `output/cl_staging/long/out/L_bud_tyluuly.qa_sheet.jpg`.
- Số kênh: `output/cl_staging/briefs/bud.md`, mục Long (8 Long gần nhất).

Giới hạn:
- Không có A/B nào so riêng phần hình. Kết luận về "rối, mỏi" là suy luận từ số đo và tờ khung, chưa phải kết quả thử.
- Phiên này không nghe bằng tai. Phần tiếng dựa trên phổ đo được.
- Ghi chú lịch: trong `plans_1217/de_xuat_long_0104_0131.md`, suất B5 ngày 27/01 vẫn ghi đề "Xem ngày, cúng sao". Lead
  giao đề 31 cõi cho suất này, nên cần sửa lại plan.

## 1. Chẩn đoán

### Người dùng BUD Long là người nghe hay người xem?

Phần lớn là **người nghe**, hình đóng vai phụ:
- 8 Long gần nhất: trung vị xem **12%**, trung bình **3,7 phút**. Tỉ lệ còn ở 2% đầu là 45–100%, tức mở đầu giữ được người
  xem, nhưng người xem rời dần sau đó.
- Long giữ lâu nhất là **A Xà Thế: 11,8 phút**. Đây là truyện có cốt, không phải bài nhiều hình nhất.
- Long đêm "Khó ngủ" đạt 5,5 phút dù chỉ xem 8%. Đây là kiểu người bật để nghe.
- Đối thủ ra bài 168k view chỉ với **0,5–0,8 ảnh/phút**, không chữ, không SFX. Bài thắng và bài thua (Ngạ Quỷ, 109 view)
  làm cùng một khuôn. Hình không phải thứ quyết định ở ngách này. Cái quyết định là đề, đóng gói và cảm giác nghe.

Kết luận: mục tiêu giờ xem (BUD mới có 1.121 giờ, hạn 31/01) phụ thuộc vào việc **người ta để video chạy được lâu**. Hình
phải làm được hai việc: (a) giữ người xem trong 90 s đầu; (b) sau đó **không làm phiền**, đồng thời cho người xem một mốc
để định hướng (đang ở đâu trong bài, còn bao nhiêu).

### Hình: mạnh và yếu

| | BUD (Tỳ Lưu Ly) | Đối thủ (7 Long) |
|---|---|---|
| Số cảnh / nhịp | 549 cảnh, 12,1 cảnh/phút, trung vị 4,1 s (p90 8,8 s) | 16–21 ảnh, 0,5–0,8 ảnh/phút; 16 s/ảnh trong 2 phút đầu, sau đó 1 ảnh/chương |
| Chuyển động | push/pull/pan/rack/parallax, 31% là clip | chỉ zoom 0,05%/s, cắt cứng |
| Chữ | phụ đề từng từ, thẻ chương (15 cảnh) | không chữ, không thẻ |
| Tính thống nhất | Ảnh AI tả thực kiểu Ấn cổ, xen **b-roll chung** (tường gạch, nến đỏ, lá, mây, giọt nước). Ước từ tờ khung: khoảng 1/4–1/3 số khung là b-roll lấp chỗ | Một bộ tranh Phật giáo Á Đông sáng, vàng kem, cùng tay vẽ |

**Mạnh:**
- 90 s đầu có nhịp và có cảnh, nên khớp với tỉ lệ còn ở 2% đầu khá tốt.
- Ảnh nhân vật đẹp và có cảm xúc.
- Có phụ đề cho người xem không bật tiếng.

**Yếu:**
1. **Nhịp 4 s đều suốt 45 phút là nhịp của video "xem", không phải "nghe".** Sau phút thứ 3, mỗi 4 s lại có một kích thích
   thị giác mới. Người xem không cần nhiều kích thích như vậy, còn người nghe thì không nhìn tới. Cái giá phải trả là
   khoảng 550 ảnh/clip cho một bài, cộng với khâu lấp chỗ trống.
2. **B-roll chung làm vỡ "thế giới".** Tường gạch hay nến đỏ cắm giữa chuyện thành Ca Tỳ La Vệ không có nghĩa gì. Chúng chỉ
   lấp giây. Mỗi lần như vậy là một lần mất tập trung.
3. **Không có thứ gì xuyên suốt.** 549 cảnh không có mô-típ nào lặp lại để người xem nhận ra "đây là BUD" hay "mình đang ở
   đâu trong bài". Thẻ chương có, nhưng chỉ chiếm 1,6% thời lượng và là thẻ tối tách khỏi hình.

### Tiếng: nhạc bass có che giọng không?

**Không che giọng. Vấn đề ngược lại: nhạc gần như biến mất.**
- Phổ nhạc: **88% năng lượng dưới 150 Hz**, trọng tâm 134 Hz. Phổ giọng (Thục Đoan): 70% ở 150–500 Hz, 28% ở 500–2.000 Hz,
  chỉ **0,7% dưới 150 Hz**. Hai dải gần như không chồng nhau, nên không có che phổ.
- Nhạc dưới lời là −24,6 dB theo mốc TTS (−27,2 dB đo bằng VAD), so với −18,5 dB của đối thủ.
  - Loa điện thoại và loa laptop cắt phần lớn dải dưới khoảng 200 Hz, nên phần nghe được của nhạc chỉ còn khoảng 10% năng
    lượng, lại ở mức −25 dB.
  - Kết quả: **trên điện thoại, Long BUD thực tế là giọng khô cộng 12 lần cắt cảnh mỗi phút**. Trên tai nghe, nhạc là một
    nền trầm ù, nghe nặng chứ không ấm.
- Chuẩn tiếng:
  - LUFS −16,0 (thấp hơn khoảng 1,2 dB so với đối thủ).
  - True peak −1,4 dB, sát trần.
  - LRA 2,1, rất phẳng.
  - Nghỉ đều 0,42 s mọi câu, đọc 199 chữ/phút. Không có "hơi thở" ở mốc chương, nên không có chỗ để một chuyển cảnh lớn
    xảy ra.
- Đối thủ không có ambience và SFX. **Cả hai bên đều để trống lớp không khí âm.** Đây là chỗ mình có thể vượt.

## 2. Các hướng đột phá cho 31 cõi (xếp hạng)

Nguyên tắc chung: rút số cảnh, tăng độ sâu của mỗi cảnh, và có **một thiết bị kể chuyện** mà đối thủ không có. Mọi nguồn
đều miễn phí: Grok/ChatGPT/agy/Cloudflare FLUX/Bing cho ảnh AI, âm tổng hợp, Commons/NASA cho nền vũ trụ nếu cần.

### H1 (xếp hạng 1). "Trục 31 cõi": bản đồ dọc kiêm mục lục, máy quay đi lên hoặc xuống tầng theo chương

- **Là gì:**
  - Một trục dọc mảnh ở mép trái, 31 vạch chia thành 5 dải màu: 4 đường khổ (1–4), Người (5), trời Dục giới (6–11),
    Sắc giới (12–27), Vô sắc giới (28–31). Cách chia theo Abhidhammattha Saṅgaha, có nguồn.
  - Khi sang chương, trục **mở thành mục lục** (tên nhóm, dải đang ở sáng lên). Cùng lúc, máy quay **đi dọc một "tháp
    ảnh"**: ảnh cõi cũ, rồi lớp chuyển (mây, lửa, sương), rồi ảnh cõi mới, có mây tiền cảnh trôi nhanh hơn để tạo thị sai.
    Chấm sáng leo đúng số tầng, thẻ chương hiện ngay trong thiết bị.
  - Phần thân chương thì trục **thu về dạng tối giản** (một vạch và chấm "6 / 31"). Ảnh hero được đẩy máy rất chậm.
- **Vì sao đột phá:**
  - Đề 31 cõi vốn là một không gian dọc. Thiết bị biến **cấu trúc nội dung thành chuyển động**: đi lên là phước tăng, đi
    xuống là đọa.
  - Người xem nhảy theo chương. Ở bài Cõi Trời của đối thủ, 8/10 đỉnh "phát lại nhiều" nằm trong vòng ≤ 17 s quanh mốc
    chương. Trục cho người xem một bản đồ để nhảy, và báo "còn bao xa" để họ ở lại.
  - Đối thủ cắt cứng, không có chữ và không có mô-típ.
  - Trục dùng lại được cho thumbnail ("Bạn sẽ ở tầng mấy?"), cho Short trích (cắt một đoạn leo tầng 20 s), và cho cả loạt
    thế giới quan (bài sau dùng tiếp trục, chỉ đổi điểm sáng).
- **Hiệu quả kỳ vọng:**
  - Giảm tụt ở mốc chương (hiện chưa đo được vì Long BUD thiếu info chương). Tăng thời gian xem trung bình từ khoảng
    3,7 phút.
  - Mô-típ nhận diện cho cả loạt.
- **Chi phí:**
  - Code khoảng 1–1,5 ngày (xem mục 5).
  - Ảnh: 12–16 hero, mỗi nhóm cõi hoặc chương 1–2 ảnh, cộng 3–4 ảnh lớp chuyển. Tổng **khoảng 20 ảnh thay cho khoảng
    550**.
  - Render không đắt hơn: prototype 26 s 720p render mất khoảng 50 s lúc máy đang chạy một render Long khác.
- **Rủi ro:**
  - Cõi địa ngục và ngạ quỷ dễ ra tối và đáng sợ (bài học thumbnail Ngạ Quỷ). Nên giữ tông đỏ than và tro, không máu me.
  - Thiên tử, Đế Thích, Phạm Thiên dễ trượt sang **hình tượng Ấn giáo hoặc Hy Lạp** (#921). `look_hint` phải ghi "Đông Á,
    Phật giáo, Tứ Thiên Vương kiểu hộ pháp chùa Việt", và soát tờ khung trước render.
  - Mỗi chương mở trục một lần, cả bài khoảng 10–12 lần, nên ít nguy cơ thành "giấy dán tường".
  - Chữ trục 19 px ở 720p chỉ vừa đọc trên điện thoại. Bản 1080p nên dùng ≥ 28 px.
  - Thuật ngữ: kinh Bắc truyền hay nói "28 tầng trời + 6 đường". Lời cần một câu giải thích vì sao là 31.
- **Cách đo:**
  - So 31 cõi với 2 Long BUD gần nhất cùng độ dài: % xem, thời gian xem trung bình, đường còn xem quanh 10 mốc chương, đỉnh
    "phát lại nhiều".
  - Mức đạt: thời gian xem trung bình ≥ 1,5 lần trung vị 3,7 phút, không có hố > 8 điểm ở mốc chương.

### H2 (xếp hạng 2). "Âm theo tầng": nền không khí riêng cho từng nhóm cõi, nhạc dải trung và mix lại

- **Là gì:**
  - Mỗi nhóm cõi có một **nền âm (ambient bed)** riêng, crossfade ngay trong lúc máy quay đi lên hoặc xuống:
    - Người: gió đất, drone Rê trầm.
    - Trời Dục giới: pad ngũ cung Rê ở dải 290–740 Hz, có chút lấp lánh cao.
    - Sắc giới: chuông bát kéo dài, rất thưa.
    - Vô sắc: gần như lặng, một nốt treo.
    - Ngạ quỷ và địa ngục: gió khô, tiếng trầm có nhịp đập chậm. Không la hét.
  - Gõ một chuông bát đúng lúc thẻ chương hiện.
  - Nhạc chính đổi sang **chữ ký ngũ cung dải trung** (đề xuất P1 của tài liệu đối thủ).
  - Mix lại: nhạc −18 dB dưới lời, LUFS −14,5, true peak ≤ −2 dB. Nghỉ 2,5 s ở mốc chương, đúng chỗ máy quay di chuyển.
- **Vì sao:** người nghe là số đông, và đây là lớp **cả hai kênh đều đang bỏ trống**. Không gian âm đổi theo tầng giúp người
  chỉ nghe vẫn "thấy" mình đang lên hay xuống.
- **Chi phí:**
  - Rẻ nhất trong ba hướng. Nền âm tổng hợp bằng ffmpeg, tất định, không cần nguồn ngoài (xem `bed_31coi.sh`).
  - Chỉnh `hf_music` (prompt và bộ lọc phổ), `hf_foley` (beds), các thông số mix và `tts.pauses`.
- **Rủi ro:**
  - Nền âm lấn giọng. Giữ nền ≤ −24 dB dưới lời và lọc thông cao 120 Hz.
  - Vòng lặp lộ ra. Pad phải điều biến chậm, không lặp ngắn.
  - Giọng nữ tần số cao (241 Hz) với pad dải trung có thể chồng 300–700 Hz, nên khoét EQ khoảng 3 dB ở 400–600 Hz trên
    nhạc.
- **Cách đo:** `deep_analyze`: `music_under_voice_db` khoảng −18, `music_band_share` 150–2.000 Hz ≥ 0,6, LUFS và true
  peak. Soát tai 3 đoạn. Dùng chung thước đo % xem và thời gian xem trung bình với H1 (H1 và H2 đi cùng một bản).

### H3 (xếp hạng 3). "Ít cảnh, cảnh sâu": hồ sơ nhịp phễu cho Long giảng

- **Là gì:**
  - 90 s đầu giữ nhịp hiện tại (4–8 s/cảnh) để móc người xem.
  - Phút 2–5: khoảng 10–15 s/cảnh.
  - Từ phút 5: **20–45 s/cảnh**. Mỗi cảnh là hero 2.5D (tách lớp, thị sai, hạt sáng hoặc khói), chỉ cắt ở ranh ý.
  - **Bỏ b-roll chung lấp chỗ.** Thiếu hình thì kéo dài hero chứ không chèn gạch hay nến.
- **Hiệu quả:**
  - Giảm 70–80% khối lượng ảnh, khoảng 100 media thay cho 550, nên Long làm nhanh hơn.
  - Một phong cách nhất quán cho cả bài.
- **Rủi ro:**
  - Người "xem" thấy chậm. Nhịp phễu giữ 90 s đầu để bù.
  - Nếu ảnh hero yếu thì lộ ngay, nên cần soát tờ khung kỹ hơn.
- **Cách đo:** bản thử theo luật thư viện (làn thử, không thành cổng). So đường còn xem phút 1 và phút 5 với 2 Long gần
  nhất cùng dạng.

H1, H2 và H3 **gộp được thành một bản cho 31 cõi**. H1 là thiết bị, H2 là tiếng của thiết bị, H3 là nhịp của phần thân
chương.

## 3. Prototype (H1 + một phần H2)

- **File:**
  - `output/cl_staging/long/research/bud_31coi/proto/proto_31coi_truc_720p.mp4`: 26 s, 1280×720, 3,4 MB, có tiếng.
  - `proto_31coi_tokhung.jpg`: tờ khung, 10 mốc.
  - `_proto_31coi.html`: bản sao composition.
  - `bed_31coi.sh`: nền âm tổng hợp.
- **Nguồn dựng:** worktree `../wt-31coi-proto` (nhánh `proto/31coi-device` từ origin/main), file
  `hyperframes_short/compositions/_proto_31coi.html`, ảnh placeholder ở `hyperframes_short/assets/proto31/`. Chưa commit.
- **Ảnh placeholder:** `bud_ngaquy/ai_b001` (làng, cõi người), `bud_adida/ai_b340` (biển mây, lớp chuyển), `bud_adida/ai_b047`
  (vườn cây ngọc, trời Dục giới). Không có ảnh tôn giáo khác, không có chữ credit trên hình.
- **Kịch bản cảnh:**

  | mốc | diễn biến |
  |---|---|
  | 0–2,6 s | Cõi người, đẩy máy chậm, sương trôi. Trục tối giản, chấm sáng ở "5 / 31" |
  | 2,6–5,6 s | Trục mở thành mục lục: nền tối mép trái, 5 nhóm hiện lần lượt từ dưới lên, "Cõi người" sáng |
  | 6–12,5 s | Máy quay **đi lên xuyên mây**: ảnh người trôi xuống, biển mây và mặt trời qua giữa, mây tiền cảnh trôi nhanh gấp khoảng 1,8 lần. Lớp màu đổi từ đất ấm sang vàng ngà. Chấm sáng leo từ 5 lên 6, dải Dục giới bừng lên. Tiếng: gió đất tắt, gió dâng khi qua mây, pad ngũ cung vào |
  | 12,4–17,5 s | Thẻ chương trong thiết bị: "CHƯƠNG 2 · Tứ Thiên Vương · Tầng thứ 6 trên 31". Chuông bát gõ ở 12,4 s |
  | 17,5–26 s | Trục thu về tối giản, giữ hero trời, đẩy máy 4,5%, hạt sáng trôi (tất định) |

- **Kỹ thuật:**
  - Theo `motion-scene-dev`: mọi chuyển động nằm trên `tl` đã pause.
  - Trạng thái đầu đặt bằng `tl.set`, không dùng `fromTo`.
  - Hạt sáng chạy bằng một tween tiến trình với `onUpdate`, seed cố định.
  - Mây tiền cảnh đặt toạ độ theo chỉ số.
  - Không đo toạ độ chữ. Nối ảnh bằng mask gradient.
  - GSAP 3 không tween được `className`/`textContent`, nên dùng tween màu và hai nhãn tráo bằng độ mờ.
- **Tiếng:** chỉ có nền âm, không có lời. Nền chuẩn hoá về −25 LUFS để nghe thử. Khi có lời thì đặt khoảng −18 đến
  −24 dB dưới lời.
- **Thấy được từ tờ khung:**
  - Cú leo qua mây đọc được ý "lên tầng" ngay, không cần chữ.
  - Thẻ chương rõ và đẹp hơn thẻ tối tách rời hiện tại.
  - **Cần chỉnh:**
    - Dạng tối giản (17,5 s về sau) mờ quá trên nền sáng. Nên tăng độ đậm hoặc thêm một nền tối hẹp sau vạch.
    - Nhãn "5 / 31" ở 0 s chồng lên đèn dầu trong ảnh.
    - Thử thêm hướng **đi xuống** (trời xuống khổ cảnh) với lớp chuyển lửa hoặc tro.
    - Thử cỡ chữ 1080p.

## 4. Đề xuất đổi mặc định cho Long BUD (làn thử trước, không thành cổng)

1. **Mix** (áp cho mọi Long BUD, rủi ro thấp):
   - Nhạc −18 dB dưới lời (`sound.music_gap_db` 18 → khoảng 12).
   - LUFS −14,5, true peak ≤ −2 dB.
   - Nhạc dải trung, ngũ cung, không dồn bass. Cổng phổ: dải 150–2.000 Hz ≥ 0,6.
2. **Nghỉ**: 2,5 s ở mốc chương. Đây là chỗ cho chuyển cảnh lớn. Nghỉ câu 1,0–1,2 s ở Long giảng (đi cùng đề xuất P0
   "giọng giảng có thở").
3. **Nhịp phễu cho Long giảng hoặc thế giới quan** (`pace_profile: "listen"`):
   - 90 s đầu nhịp như cũ.
   - Từ phút 5, trung vị ≥ 20 s/cảnh.
   - Tắt lấp chỗ bằng b-roll chung, ưu tiên kéo dài hero.
4. **Mỗi loạt có một thiết bị riêng.** 31 cõi dùng trục tầng. Các loạt sau tự chọn thiết bị (ví dụ bản đồ hành trình
   Đức Phật, vòng 12 nhân duyên). Đây là gợi ý cho đạo diễn, không thành lint.

Long tự sự (truyện nhân vật như Tỳ Lưu Ly, A Xà Thế) **giữ nhịp cũ** cho tới khi có số đo. Truyện đang là dạng giữ lâu
nhất (11,8 phút).

## 5. Việc cần code (khi Lead duyệt)

| việc | nơi | ước lượng |
|---|---|---|
| Lớp phủ bền `realm_axis` (trục, dải màu, chấm, dạng mở và tối giản) chạy suốt video; plan khai `device: {type: realm_axis, levels: {chapter_no: level}}` | `longform.js` (gác `V.mp === "v2"`), `hyperframes_bridge.py` (VISUAL_TYPES và truyền level theo chương) | 0,5 ngày |
| Bố cục chuyển `tower` (2–3 ảnh xếp dọc nối mask, máy quay đi lên hoặc xuống theo dấu chênh tầng, mây hoặc lửa tiền cảnh thị sai) | `longform.js` layouts + `MEDIA_LAYOUTS` (không vào `LAYOUT_POOL`, chỉ ghi tay) | 0,5 ngày |
| `chapter_variant: "axis"`: thẻ chương lồng vào thiết bị | `longform.js` chapter + `SCENE_VARIANTS` (ghi tay) | 0,2 ngày |
| `pace_profile: "listen"` (nhịp phễu, tắt b-roll chung) | `long_media_mix` / media_plan rebalance | 0,3 ngày |
| Nền âm theo nhóm, crossfade ở mốc chương, chuông ở thẻ | `hf_foley.py` (beds tổng hợp như `bed_31coi.sh`), khoá plan `sound.beds` | 0,3 ngày |
| Nhạc chữ ký ngũ cung dải trung, cổng phổ, mix −18 dB, LUFS −14,5 | `hf_music.py`, khâu chuẩn hoá cuối | 0,3 ngày |
| Test tĩnh, showreel, hf_qa (tương phản chữ trục), thử seekorder | `test_hf_longform.py`, `hf_showreel.py` | 0,3 ngày |
| Ảnh: khoảng 14 hero theo nhóm cõi và 4 lớp chuyển, phong cách "tranh Phật giáo Á Đông sáng" thống nhất, `look_hint` chặn Ấn giáo và Hy Lạp | agy, Grok, Cloudflare (miễn phí) | nửa ngày công thợ |

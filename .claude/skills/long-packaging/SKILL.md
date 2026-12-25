---
name: long-packaging
description: "Đóng gói video dài (tiêu đề, thumbnail, metadata SEO, A/B testing) cho kênh Phong Thuỷ (FS) và Phật Giáo (BUD) dựa trên số liệu thực nghiệm kênh. Dùng khi đặt tên, làm thumbnail, kiểm tra độ dày lời hứa trong kịch bản, lên lịch và quản lý thử nghiệm A/B Test & Compare."
---

> Phạm vi: kênh FS, BUD (và VSD khi skill ghi rõ).

# Đóng gói Video Dài (Long Packaging): Tiêu đề & Thumbnail theo Số Liệu Thực Nghiệm

Quy chuẩn đóng gói video dài dựa trên nghiên cứu CTR ngày 11/11/2026 (`docs/research/thumb_ctr/report.md`) và quyết định PO (#282).
Mọi công cụ hỗ trợ nằm trong `tools/long_packaging/`.

---

## 1. Hệ thống luật có bằng chứng (FS)

| # | Luật | Bằng chứng thực nghiệm | Cỡ mẫu & Tương quan | Độ chắc |
|---|---|---|---|---|
| **L1** | **Long tra cứu theo tuổi:** Tên tuổi/can chi + năm là dòng to nhất, đứng đầu, $\le 4$ từ (vd: `TUỔI MÙI 2027`, `ĐINH MÙI 1967`). Dùng đúng cụm từ khoá người dùng gõ tìm. | Long một tuổi đạt CTR $\approx 8\%$ so với chủ đề chung $\approx 4,5\%$. CTR đi liền tỉ lệ view từ Search. | $n = 16$, Pearson $r = 0,87$, Spearman $0,81$ | **Vừa** |
| **L2** | **Chủ thể linh vật:** Một con vật linh vật cận mặt, mắt nhìn thẳng, cao $\ge 40\%$ khung hình ở nửa phải. Không dùng cảnh nhiều người nhỏ hay kiến trúc cho Long theo tuổi. | Cả 5 Long một tuổi có mặt con vật cận đều $\ge 7,7\%$ (Tuất, Sửu, Tý, Mùi 2027, Mão T10). Mão AIVANG 8,26% so với 3 con giáp cùng khuôn 4,71%. | $n = 5$ | **Thấp–vừa** |
| **L3** | **Long chủ đề chung (nhà, cưới, bàn thờ...):** Dòng phụ phải là câu hỏi tra cứu cá nhân ("năm sinh nào...?", "tuổi bạn...?"), kèm năm. | NAVY chung có câu hỏi năm sinh đạt 4,7–7,9%; chung không neo chỉ đạt 2,1–2,4%. | $n = 6$ | **Thấp** |
| **L4** | **Số lượng chữ:** Tổng chữ $\le 9$ từ, $\le 2$ cỡ chữ. Bỏ các dòng chữ li ti. | 8 thumbnail $\ge 7,7\%$ đều có 5–9 từ và $\le 2$ cỡ chữ. | $n = 8$ | **Thấp** |
| **L5** | **Không kỳ vọng đổi khuôn cứu chủ đề sống bằng Browse:** Tài liệu/nhân vật (Tả Ao, Huế, Tần) ở 1,4–2,3% dù có tên mỏ neo. Cần chọn chủ đề có lượng tìm kiếm trước khi làm thumbnail. | Cùng khuôn THUYMAC/DO25 mà CTR chênh 2–2,5 lần. | $n = 12$ | **Vừa** |
| **L6** | **Quy tắc đo lường:** Chỉ kết luận khi có $\ge 1.500$ impressions trong cùng cửa sổ tuổi video. Không so video Search với video Browse. Thay thumbnail giữa đời phải ghi mốc để tách dữ liệu. | Tuổi video làm lệch số (Io70: trọn đời 7,7% so với 11,6% ở 28d muộn). | Toàn kênh | **Cao** |

### Đặc thù kênh Phật giáo (BUD)
- 13 Long tháng 10–11 nằm gọn trong dải **2,0–4,1%**, không phân biệt nhiều theo kiểu thumbnail.
- BUD không có cơ chế "tra cứu theo tuổi". Tín hiệu tốt duy nhất là tên riêng nhân vật nổi tiếng (Đường Tăng 4,11%, Konagamana 13,5%).
- Không áp đặt luật L1–L4 của FS sang BUD. Với BUD, ưu tiên tên riêng quen thuộc và hình ảnh tượng/phù điêu trang nghiêm.

---

## 2. Nguyên tắc Tiêu đề & Thumbnail

1. **Lời hứa:** theo [audio-script §4](../../../docs/script/audio-script.md#4-lời-hứa-và-tiến-triển); chỉ đúng câu trả trong script, công cụ khớp từ không thay đọc nghĩa.
2. **Khuôn tên mỏ neo (BUD; Long FS theo L1 và docs/adr/0019 mục 5):**
   - Dạng: `[MỎ NEO VIẾT HOA] Ngoài Đời Thật: [Nhân vật / Vấn đề] — [Câu hỏi nghịch lý]?`
   - Ví dụ: `TRẠNG TRÌNH Ngoài Đời Thật: Ai Đã Viết Những Lời Sấm Mang Tên Ông?`
3. **Thumbnail:**
   - Ưu tiên **2–5 từ**, tối đa 8 từ khi cần nói rõ nghịch lý (PO 03/11).
   - Đọc hiểu trong 1–2 giây trên màn hình điện thoại ở kích thước thu nhỏ (168 px).
   - Nền AI không chữ (chủ thể cận mặt, chừa khoảng trống; Long FS là con giáp hoặc biểu tượng của hạn, không có người: ADR-0019 mục 6) + chữ tự đặt bằng `tools/long/thumb_cb.py`.
4. **Luật lời theo kênh:** [FS](../../../docs/script/profiles/fs.md), [BUD](../../../docs/script/profiles/bud.md). Không viết lại một bộ luật nguồn/hứa tiền trong skill đóng gói.
5. **Gói cảm hứng đóng gói (ví dụ, không phải luật):** [cam_hung.md](../../../docs/prompts/dong_goi/cam_hung.md) — ba hướng thumbnail cho FS/BUD/VSD, cặp tiêu đề trước/sau của kênh mình, 150 ký tự đầu mô tả; khi nhờ agent đặt tiêu đề/tả thumbnail, dán khối sau `---` ngay sau đoạn vai trò.

---

## 3. Quy trình 7 bước chuẩn

```mermaid
flowchart TD
    A["1. Quét đối thủ (hf_trends)"] --> B["2. Viết 5 góc tiêu đề"]
    B --> C["3. Kiểm lời hứa (promise_check.py)"]
    C --> D["4. Lead chọn 2 bản chung kết"]
    D --> E["5. Chạy A/B Test & Compare"]
    E --> F["6. Ghi sổ A/B (ab_ledger.py)"]
    F --> G["7. Cập nhật luật sau 5–10 lần thử"]
```

1. **Quét tiêu đề đối thủ:** Chạy `python hf_trends.py bud fs` xem các video nhiều view/ngày gần đây trong ngách.
2. **Viết 5 góc dạng "câu hỏi có đáp án":**
   - Góc 1: Tra cứu trực diện (Search).
   - Góc 2: Nghịch lý / hiểu lầm phổ biến.
   - Góc 3: Mỏ neo nhân vật ngoài đời thật.
   - Góc 4: Hướng dẫn thực hành / giải pháp.
   - Góc 5: Trải nghiệm cá nhân hoá ("Tuổi của bạn...").
3. **Kiểm lời hứa trong kịch bản:**
   - Chạy:
     ```bash
     .venv/bin/python tools/long_packaging/promise_check.py <plan.json> --only <id> --question "<câu hỏi>"
     ```
   - **Tín hiệu công cụ (CB):** Phần trả lời trong `script[]` đếm được $\ge 3$ câu. Nếu $< 3$ câu, công cụ báo `CẢNH BÁO: phần trả lời quá mỏng` $\rightarrow$ Đọc lại nghĩa; bổ sung/đổi câu hỏi khi lời chưa trả, không đệm câu cho đủ ba.
4. **Lead chọn và duyệt 2 bản vào chung kết** (docs/adr/0021): lấy 2 phương án tốt nhất kèm thiết kế thumbnail tương ứng.
5. **Chạy A/B/C bằng Test & Compare trên YouTube Studio, thử cả tiêu đề lẫn thumbnail theo cặp kiểu** (chủ kênh 17/12/2026, cùng cách CL ở skill creator-long, #899): mỗi video 3 cặp tiêu đề + thumbnail, mỗi cặp là một kiểu đã học (số, câu hỏi, trước/sau, nghịch lý, mỏ neo nhân vật...). Cặp A = tiêu đề + thumbnail đang chạy; cặp B, C mỗi cặp một kiểu, tiêu đề và thumbnail trong cặp cùng kiểu. Công cụ có sẵn ở `creator_v2/webauto/studio_abtest.py` (hồ sơ `studio` = FS, `studio_bud` = BUD; ô 1 luôn là bản đang chạy):
   ```bash
   cd creator_v2
   # chạy thử: điền, chụp, đóng không lưu
   .venv/bin/python -m webauto studio abtest <profile> <video_id> t2.jpg t3.jpg --title2 "<tiêu đề B>" --title3 "<tiêu đề C>"
   # thật: Set test + Save + đọc lại
   .venv/bin/python -m webauto studio abtest <profile> <video_id> t2.jpg t3.jpg --title2 "<tiêu đề B>" --title3 "<tiêu đề C>" --go
   ```
   Chip tự chọn theo đầu vào: chỉ ảnh = chỉ thumbnail (`thumb`), chỉ `--title2/--title3` = chỉ tiêu đề (`title`), có cả hai = "Tiêu đề và hình thu nhỏ" (`both`, số tiêu đề phải bằng số ảnh). `--title3` cần `--title2`; tiêu đề ≤ 100 ký tự, không `<` `>`, không trùng nhau. Kết quả công cụ trả:
   - `running`: video đang có thử nghiệm chạy hoặc chờ, công cụ không làm gì.
   - `old-test` (chỉ ở chạy thử, không `--go`): video có thử nghiệm ĐÃ KẾT THÚC; chạy thử bấm Huỷ ở hộp xác nhận nên báo cáo cũ còn nguyên.
   - **Cẩn thận:** chạy `--go` trên video có thử nghiệm đã kết thúc thì công cụ bấm "New test" rồi xác nhận, và Studio **XOÁ báo cáo thử nghiệm cũ**. Vì vậy trước khi `--go` phải đọc kết quả cũ và ghi vào sổ (`ab_ledger.py close`, bước 6), rồi mới mở thử nghiệm mới.
   - `dry` / `set`: chạy thử điền xong đóng không lưu / đã Set test + Save.
6. **Ghi sổ A/B/C** (`--var-c` và `--mode` tuỳ chọn; `--mode` ghi đúng chip ở bước 5). Sổ chạy từ **gốc repo** (`cd ..` nếu đang ở `creator_v2/` sau bước 5). `close` chỉ ghi vào bản ghi đang PENDING (bản đã đóng không bị ghi đè; thử lại trên cùng video thì `add` một bản mới), và từ chối bên thắng hay số liệu cho phương án không có trong bản ghi (vd `--winner C` khi không có `--var-c`).
   - Mở thử nghiệm:
     ```bash
     cd ..   # về gốc repo nếu đang ở creator_v2/
     .venv/bin/python tools/long_packaging/ab_ledger.py add --video <id> --key <key> --mode both --var-a "<cặp A: kiểu + tiêu đề>" --var-b "<cặp B>" --var-c "<cặp C>" --rule L1
     ```
   - Khi có kết quả:
     ```bash
     .venv/bin/python tools/long_packaging/ab_ledger.py close --video <id> --winner C --imp-a 5000 --imp-b 5200 --imp-c 5100 --ctr-a 7.2 --ctr-b 8.4 --ctr-c 8.9 --notes "C nghịch lý thắng"
     ```
7. **Cập nhật luật sau mỗi 5–10 lần thử:** Định kỳ đối soát lại các luật L1–L6 dựa trên dữ liệu tích luỹ trong sổ `packaging_ab.jsonl`.

---

## 4. Bộ công cụ trong repo

- **`tools/long_packaging/promise_check.py`**: Quét kịch bản, xác định chương và số câu trả lời cho tiêu đề/thumbnail; cảnh báo khi $< 3$ câu.
- **`tools/long_packaging/ab_ledger.py`**: Quản lý sổ ghi chép thử nghiệm A/B (`output/cl_staging/long/packaging_ab.jsonl`).
- **`tools/long_packaging/apply_meta.py`**: Áp tiêu đề mới, thay 2 câu đầu mô tả và gộp tag cho video đã hẹn giờ. Mặc định dry-run, ghi backup trước khi áp.
- **`tools/long_packaging/reschedule.py`**: Dời lịch phát sóng theo kế hoạch định trước, giải phóng chuỗi ô bị chiếm và phá vòng lặp. Mặc định dry-run, ghi sổ khôi phục.

---

## 5. Long của CL / MIM / CK (creator_v2): ba góc thumbnail trong Test & Compare (thí nghiệm 4, v5)

Phần này là hiểu biết để dùng, không thêm cổng. `motion/long/thumb.py` giữ nguyên lint (cảnh báo > 7 từ, lỗi > 10 từ, chữ < 44 px ở khung 1280, ảnh phẳng).

- **BUD/FS dùng cùng cách ba góc, theo cặp tiêu đề + thumbnail** (17/12/2026): bước 5–6 mục 3 (`--title2/--title3`, sổ `ab_ledger.py --mode both --var-c`). Mẫu HTML góc dưới đây thuộc creator_v2; BUD/FS chỉ mượn ý ba góc khác hẳn nhau, thumbnail dựng bằng công cụ của kênh mình.
- **Ba biến thể = ba góc, không phải ba lần đổi chữ.** Test & Compare cũ của ta (ví dụ Bao Thanh Thiên) cùng một bố cục; kết quả đọc ra khó kể vì không biết đổi cái gì. Thí nghiệm 4 cho mỗi video ba góc khác hẳn: (i) số nghịch lý, (ii) lợi ích / câu hỏi người xem tự hỏi, (iii) trước / sau. Mẫu ví dụ: `creator_v2/motion/long/thumbs/_angle_a_number.html`, `_angle_b_benefit.html`, `_angle_c_beforeafter.html` (dấu gạch dưới đầu tên = mẫu, không thuộc chủ đề nào, `thumb.py <topic>` không dựng chúng). Copy sang `<topic>_t1.html`, `_t2`, `_t3` rồi đổi vật và số theo đề.
- **Mỗi thumbnail là một cảnh có đạo diễn:** tối đa 5 từ chữ lớn, MỘT vật trung tâm chiếm khoảng 40-60% khung, một khối màu sáng, bỏ nhãn mono nhỏ. Vật tự vẽ (điện thoại hiện hai giá, cái cân, ví), không logo hãng. Không linh vật / nhân vật hoạt hình (chủ kênh đã bỏ).
- **CL:** vẫn khuôn tên `TÊN + Ngoài Đời Thật` cho video mới; thumbnail Long CL là mặt lớn, tối đa 4 từ. Góc (iii) của CL nên là "trước / sau" của số phận nhân vật, không ép vật vẽ.
- **Soi ở cỡ feed trước khi đăng:** `python motion/long/thumb_sheet.py <topic> [--vs <thư mục jpg thumbnail top trong ngách>] [--out file.jpg]` xếp `t1..t3` (đúng ảnh `tN_tiny.jpg` 168 px của `thumb.py`) cạnh 6-10 thumbnail top. Chỉ để người nhìn: nếu ba góc không phân biệt nổi ở cỡ này thì làm lại góc, không đăng. Thư mục thumbnail tham chiếu Lead giữ ngoài git.
- **Ghi sổ:** `python scripts/ab_log.py add --video ID --channel CL --topic "..." --mode thumb --start <ngày> --variant "t1 góc A: ..." --variant "t2 góc B: ..." --variant "t3 góc C: ..."`, rồi `record` khi đến hạn (<= 14 ngày). Ngưỡng: người thắng hoặc chênh CTR >= 0,3 điểm; "chưa kết luận" là kết quả chấp nhận được. Với n = 1 video mỗi kênh chỉ là chiều hướng.
- **Chưa thử thumbnail trên video cũ** cho đến khi thí nghiệm 4 đóng; sau đó Lead mới đề xuất từng cái một, báo chủ kênh.
- **Tiêu đề và thumbnail là hai nửa của một câu hỏi** (giả thuyết, chưa có đối chứng): thumbnail nêu vật / con số, tiêu đề đặt câu hỏi; không lặp nguyên chữ nhau. Từ khoá chủ đề nằm ở nửa đầu tiêu đề.
- **Dòng đầu mô tả và mốc chương** mang một hai cụm người Việt thật sự gõ để tìm (giả thuyết). Vẫn quét mô tả tìm ghi chú nội bộ trước khi đăng (`meta_lint.py`, `CẦN KIỂM`, `<>`).


---

## 6. Bộ kiểu chữ thumbnail (`motion/long/thumb_kit.py`, creator_v2: MIM / CK / CL)

Công cụ THÊM, không thay: mẫu HTML cũ trong `motion/long/thumbs/` và lệnh `thumb.py <topic>` chạy y nguyên. Kit sinh một mẫu `thumbs/<topic>_tN.html` từ file mô tả JSON nhỏ (ảnh nền + khung cắt, dòng chữ, hiệu ứng gắn từ/dòng, vị trí khối chữ trái/phải/trên, dấu chỉ mắt), rồi `thumb.py` dựng và lint như cũ. Kit tự tính khung chữ sau xoay/phối cảnh và từ chối ghi khi chữ tràn khung an toàn 40 px, đè badge thời lượng hoặc nhỏ hơn 44 px ở khung 1280; từ chối ghi đè file đã có trừ khi `--overwrite`.

```bash
cd creator_v2
python motion/long/thumb_kit.py motion/long/thumb_kit_examples/mim_a.json <topic> t2   # 11 mô tả mẫu ở thư mục đó
python motion/long/thumb_kit.py --effects     # liệt kê hiệu ứng;  --hints = gợi ý theo kênh;  --fonts = font
python motion/long/thumb.py <topic> t2        # dựng + lint như mọi thumbnail
```

Hiệu ứng (tối đa 2 loại khác nhau trên một thumbnail để không rối): `marker` (băng dạ quang mép xù), `brush_box` (vệt cọ đỏ), `underline` (nét cọ gạch dưới), `slant` (cả khối nghiêng/xéo), `punch` (chữ đâm ra theo phối cảnh, khối 3D), `size_jump` (một số to gấp 2-3 lần), `metal` / `stone` (khắc kim loại, đá), `tag_box` (số trong hộp màu), `news_cut` (chữ cắt dán báo cũ). Dấu chỉ mắt SVG: `circle` (vòng khoanh tay), `arrow` (mũi tên cong), `line` (đường nối), toạ độ theo % khung.

Cỡ chữ và chiều sâu (vòng 2): `block.box` `[x%, y%, w%, h%]` cho kit tự phóng khối chữ vào vùng đó, mỗi dòng tới hết bề ngang vùng (dòng ngắn to hơn dòng dài, tối đa `block.grow` = 2,2 lần cỡ gốc; ảnh mẫu của chủ kênh cho chữ chiếm 45-60% bề ngang, 40-75% chiều cao). Slant/punch bị lệch ra khung thì kit tịnh tiến khối vào, không co chữ; vẫn tràn thì mới co từng bước. `block.halo` đặt quầng tối/sáng cục bộ dưới khối chữ để tách nền thay vì phủ tối cả ảnh; `fg` đặt chủ thể PNG cắt nền ĐÈ lên một phần chữ. Nét cọ của `underline`, `brush_box`, `circle`, `arrow`, `line` vẽ bằng path độ dày thay đổi (đầu đậm, đuôi thuôn, mép xơ, lớp lệch, vệt khô, tất định theo `seed`), mũi tên có đầu tô đặc, nét tối thiểu 24 px khung 1920. `metal` và `stone` vẫn mờ hơn các kiểu khác ở 168 px: chỉ dùng khi nền rất đơn giản (tường, bầu trời, mặt nước).

Preset theo kênh (gợi ý mặc định, ghi đè được trong JSON, không phải luật): `"channel": "mim|ck|cl"` + `"palette": "<tên|số>"`; ghi đè bằng `bg.base`, `bg.tone`, `block.accent`, `block.accent2`. Mỗi kênh có 4 bảng màu xoay vòng để video liền nhau không giống nhau.
- **MIM** (công nghệ quanh ta): nền sáng (xanh bạc hà, xanh trời, vàng nhạt, kem cam), chữ đen than, băng vàng chanh, nhấn cam và xanh dương, mũi tên cong đỏ; `marker` / `slant` / `punch` / `underline`.
- **CK** (tiền, số): nền đậm màu tươi (ngọc, cam, tím, đỏ đen) hoặc cắt dán (ảnh đặt vào một ô `bg.box`, phần còn lại là màu nền), chữ trắng viền đậm (mặc định `outline`), số vàng to vượt trội, hộp đỏ/vàng; `size_jump` / `tag_box` / `punch` / `underline`. Không dùng màu hay hình gợi logo ngân hàng.
- **CL** (hồ sơ, tội phạm, lịch sử): giấy cũ, kem, đỏ thẫm, đen; `news_cut` / `brush_box`, vòng khoanh và dây đỏ kiểu bảng điều tra (`circle`, `line`); `stone` / `metal` chỉ cho đề cổ sử trên nền đơn giản. Không máu me, không hài.
- `python motion/long/thumb_kit.py --preset <kênh>` in bảng màu và hiệu ứng; `--suggest <kênh> --history-dir <thư mục JSON đã dùng>` (hoặc `--history a.json b.json ...`) đọc 3 mô tả mới nhất và chỉ IN bảng màu + hiệu ứng khác chúng, không ghi gì.
- `news_cut` tô màu giấy theo DÒNG (cùng dòng cùng màu) và khoảng từ trong dòng hẹp hơn khoảng dòng, để mắt đọc theo dòng chứ không theo cột. `bg.offset [dx%, dy%]` và `bg.scale` dời/phóng ảnh nền (để chữ nằm trên, phần hình kể chuyện như làn sóng vẫn thấy); `avoid` `[[x%,y%,w%,h%],...]` là các ô cần chừa (mặt, chủ thể): chữ chạm vào thì kit cảnh báo, không chặn.

Font: chỉ font OFL đủ dấu tiếng Việt in hoa, đã nhìn chữ thử `Ậ Ệ Ỗ Ữ Ằ Ẵ Ỷ Ơ Ư Đ` sau khi dựng. Dùng: Be Vietnam Pro, Anton, Barlow Condensed (thẳng và nghiêng), Playfair Display, Alfa Slab One, Yeseva One. Đã loại vì thiếu glyph: Archivo Black, Courier Prime, Lilita One; Bebas Neue, Staatliches, Cinzel không có tiếng Việt. Bước dòng của từng font đã đủ cho dấu chồng; đừng ép `line-height` thấp hơn.

**Năm bài học rút từ 18 thumbnail mẫu của chủ kênh. Là kinh nghiệm để thử A/B, KHÔNG phải luật, và chưa có số CTR nào chứng minh:**
1. Hình tự kể chuyện khi che hết chữ: nếu che chữ mà không hiểu có chuyện gì thì đổi hình trước khi đổi chữ.
2. Chữ bù cho hình, không nhắc lại hình: hình là chiếc ví thì chữ hỏi "ai lấy?", không ghi "ví".
3. Kiểu chữ theo chủ đề: đề lịch sử / vương triều dùng đá hoặc kim loại, hồ sơ vụ án dùng chữ báo cắt dán, đề tiền / công nghệ đời thường dùng băng dạ quang và số to; một kiểu cho cả ba kênh là lý do thumbnail của ta giống nhau.
4. Dấu chỉ mắt (vòng khoanh, mũi tên cong) dẫn mắt tới chi tiết đáng hỏi, thay vì chữ thêm.
5. Nền sáng cũng được (MIM): tách khỏi feed toàn nền tối; chữ tối trên băng vàng đọc được ở 168 px.

Bài học dựng bản A/B/C cho 14 Long (22/12/2026, cũng là kinh nghiệm, không phải luật): (1) ảnh PHỦ KÍN khung, đẩy sáng/màu, chữ lớn bên trái, kể chuyện bằng hình hơn khung chia đôi cứng "mảng màu | ảnh kho" (mảng màu phẳng tối đa 1 trong 3 bản của một Long); (2) ảnh dựng riêng đã mạnh thì giữ, đừng thay bằng ảnh kho; (3) chừa lề trái ≥ 3% (lề 2% bị kit từ chối và co chữ); (4) `fg` còn nhận `fit`, `border`, `rotate`, `filter` để chèn ảnh nhỏ kiểu ảnh dán (vd lưỡi lam), `bg.fade_left` làm mép ảnh dời sang phải tan vào màu nền (đặt `bg.base` đúng màu giấy, không dùng `bg.filter` làm lệch màu); (5) dấu chồng Ố, Ề trong metal/stone cần hộp nới lên (kit đã xử lý), nhớ nhìn chữ ở cỡ 1280 chứ không chỉ 168 px; (6) dấu chỉ mắt phải chỉ đúng thứ cần nhìn (màn hình, chấm vị trí), kiểm bằng mắt từng bản.

**Quy ước A/B với bộ kiểu mới: mỗi video 2 bản kiểu mới + 1 bản kiểu cũ** (bản cũ là đối chứng, vẫn là mẫu `thumbs/` thường). Ví dụ t1 = kiểu cũ đang chạy, t2 = `marker`/`size_jump`/`news_cut` theo kênh, t3 = kiểu mới thứ hai khác hẳn t2 (đổi kiểu và cả chủ thể hoặc lời hứa, theo luật phương án ở `thumb.py`). Ghi vào `scripts/ab_log.py` như thí nghiệm 4 mục 5. Soi bằng `thumb_sheet.py` ở cỡ 168 px trước khi đưa vào Test & Compare.

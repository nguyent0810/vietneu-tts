# MIM · Bản vẽ tự sáng

## Bản 1.1 (API giữ nguyên)
- Nhãn khối to hơn 20%; tên dài tự co cho vừa khối.
- Dòng nguồn nằm trên y 890.

Cả cỗ máy nằm mờ trên bản vẽ. Tín hiệu đi tới khối nào, khối đó sáng và nhô lên; một nhánh bị tắc là điểm bất ngờ.

| Tham số | Ý nghĩa |
|---|---|
| da | "xanh" hoặc "than" |
| khoi[] | id, ten, hinh, x, y, w, h; `at` chỉ đặt cho khối khởi đầu; ghi, ghi_at, ghi_ben ("tren", "phai", bỏ trống là dưới) |
| day[] | tu, toi, at, keo (giây chạy); tac: true là nhánh không đi tới được |
| nhin[] | máy quay: at, khoi, gan (0 tới 0,3), phong |
| chi_sang | id khối: chỉ sáng khối đó, dùng để quay lại ở chương sau |
| cau_hoi | {chu, het, y, rong}: câu hỏi lớn từ khung đầu, tắt ở giây `het` |
| nhan, nguon | nhãn góc (mặc định SƠ ĐỒ MINH HOẠ); dòng nguồn |

Hình có sẵn: may_quet, ma_vach, day_so, kho_so, gia, nha_may, chip, cong_ba_mat, ro_day, tam_nano, cong_bon_mat, hop. Hình khác: đưa đường SVG khung 24x24 vào `svg` (phần này chưa thử).
Độ dài hợp: 8-16 giây; 3-5 khối. Tên khối dưới 16 ký tự. x, y là toạ độ trước khi nghiêng, nên sau khi đổi phải xem lại bằng demo.
Bốn khối chip là sơ đồ khái niệm, không đúng tỉ lệ. Không dùng logo hãng.

## Cách dùng
```js
const c = await CANH["mim-ban-ve-tu-sang-v1"].tao(data);   // data: xem data/*.json
khung.append(c.canvas);                        // canvas 1920x1080, hoặc 1080x1920 khi data.kho = "doc"
CANH.gan(tl, c, t0);                           // gắn vào timeline GSAP đang dừng, bắt đầu ở giây t0
// hoặc tự tua: c.seek(giây tính từ đầu cảnh)
```
Nạp `style.css` (phông tại chỗ) trước `scene.js`. Mở `demo.html` để xem và kéo thời gian. `c.tieng` là danh sách mốc tiếng động [giây, loại, mức]; không kèm tệp tiếng.

## Đã kiểm và chưa kiểm
- Đã kiểm: tua lộn xộn vẫn ra cùng hình (lệch lớn nhất 19/255 ở vài điểm ảnh, do làm nhoè); khoảng 22 ms một khung ở 1920x1080.
- `CANH.gan` dùng setter để tua có tắt sự kiện vẫn vẽ lại. Đã thử với casewide.js và GSAP thật (tua lộn xộn cho cùng hình).
- Không mạng, không đồng hồ thực, ngẫu nhiên có hạt giống. Mã tự viết; phông Be Vietnam Pro và Playfair Display theo SIL OFL.
- Gói này là canvas 2D, không phải SVG/DOM: màu đổi qua `da`, không qua biến CSS.

## Trong engine Long (creator_v2)
- Cảnh ghi tay: `K.canvas("mim-ban-ve-tu-sang-v1", data, at=...)` hoặc `{"type": "canvas", "canh": "mim-ban-ve-tu-sang-v1", "data": {...}, "at": ...}`.
- Mốc trong `data` (`at`, `ghi_at`, `het`): số = giây tính từ đầu cảnh; `[dòng, "từ"]` = neo vào lời. `dai` do build tự ghi.
- Chỉ nhận `scene.js` và `data/`. Không dùng `style.css`, `demo.html` và phông kèm gói gốc: phông lấy từ link Google Fonts của composition; chỉ dựng khổ ngang.

# CL · Hồ sơ dưới ngọn đèn

## Bản 1.1 (API giữ nguyên)
- Câu ở đoạn khoanh có vùng tối riêng phía sau, đọc được cả khi nằm trên phần sáng của ảnh.
- Dòng ghi công nằm trên y 890.

Bàn hồ sơ trong đêm. Đèn rọi tấm ảnh trước, dời sang tờ hồ sơ theo lời, cuối cùng quay về chi tiết gây nghi vấn.

| Tham số | Ý nghĩa |
|---|---|
| kho, dai | như trên: "doc" là dọc; độ dài tính bằng giây |
| da | "am" (đèn vàng) hoặc "lanh" (đèn trắng) |
| lech | chỉ bản ngang: ảnh nằm bên "trai" hoặc "phai" |
| anh | src (đường dẫn hoặc data URI), mat [x, y] từ 0 tới 1; giu_cho "nguoi" hoặc "vat" khi chưa có ảnh |
| ten, dong[] | chu, at. 2-4 dòng, mỗi dòng dưới 30 ký tự |
| chi_tiet | x, y (0 tới 1), r (theo bề rộng ảnh), at, chu (xuống dòng bằng \n) |
| ghi_cong | dòng nguồn ảnh, luôn hiện |
| anh.dung_lai | nhãn như "HÌNH DỰNG LẠI", nếu cần |

Độ dài hợp: 7-14 giây. Ảnh giữ nguyên tỉ lệ, không vẽ thêm lên mặt; chỉ có một vòng khoanh mảnh quanh chi tiết.
**Chưa nên dùng khi chưa có ảnh thật:** hai lượt người xem thử (AI) đều xếp cảnh này là chờ ảnh; vòng khoanh cũng phải chỉnh theo ảnh.
Trong gói KHÔNG có ảnh người thật: hình bóng đen và chiếc thìa là ô giữ chỗ, phải thay trước khi dùng. Đã thử với một ảnh ngang; chưa thử với ảnh Khun Sa và Frank Morris.
Nếu ảnh khác nguồn (origin) với trang thì canvas bị khoá đọc; dùng ảnh cùng nguồn hoặc data URI.
Các dòng về Khun Sa chỉ để thử. Riêng "Thủ lĩnh vũ trang, Tam Giác Vàng" là tôi viết, CHƯA có nguồn: phải soát trước khi dùng.
Cấm: đèn đỏ, dấu kết tội, đặt câu chốt ngụ ý có tội khi chưa có bản án.

## Cách dùng
```js
const c = await CANH["cl-ho-so-duoi-den-v1"].tao(data);   // data: xem data/*.json
khung.append(c.canvas);                        // canvas 1920x1080, hoặc 1080x1920 khi data.kho = "doc"
CANH.gan(tl, c, t0);                           // gắn vào timeline GSAP đang dừng, bắt đầu ở giây t0
// hoặc tự tua: c.seek(giây tính từ đầu cảnh)
```
Nạp `style.css` (phông tại chỗ) trước `scene.js`. Mở `demo.html` để xem và kéo thời gian. `c.tieng` là danh sách mốc tiếng động [giây, loại, mức]; không kèm tệp tiếng.

## Đã kiểm và chưa kiểm
- Đã kiểm: tua lộn xộn vẫn ra cùng hình từng điểm ảnh lấy mẫu; khoảng 24 ms một khung ở 1920x1080.
- `CANH.gan` dùng setter để tua có tắt sự kiện vẫn vẽ lại. Đã thử với casewide.js và GSAP thật (tua lộn xộn cho cùng hình).
- Không mạng, không đồng hồ thực, ngẫu nhiên có hạt giống. Mã tự viết; phông Be Vietnam Pro và Playfair Display theo SIL OFL.
- Gói này là canvas 2D, không phải SVG/DOM: màu đổi qua `da`, không qua biến CSS.

## Trong engine Long (creator_v2)
- Cảnh ghi tay: `K.canvas("cl-ho-so-duoi-den-v1", data, at=...)` hoặc `{"type": "canvas", "canh": "cl-ho-so-duoi-den-v1", "data": {...}, "at": ...}`.
- Mốc trong `data` (`at`, `ghi_at`, `het`): số = giây tính từ đầu cảnh; `[dòng, "từ"]` = neo vào lời. `dai` do build tự ghi.
- Chỉ nhận `scene.js` và `data/`. Không dùng `style.css`, `demo.html` và phông kèm gói gốc: phông lấy từ link Google Fonts của composition; chỉ dựng khổ ngang.
- Cảnh cần khoá ảnh của topic: `img="<khoá trong spec.imgs>"` (cấp cảnh). Build ghi `data.anh.src`; không khai `src` / `giu_cho`. Thiếu ảnh là lỗi. `ghi_cong` trống thì build tự ghi công theo giấy phép.

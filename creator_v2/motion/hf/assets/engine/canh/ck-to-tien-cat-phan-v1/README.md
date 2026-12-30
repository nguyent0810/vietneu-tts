# CK · Tờ tiền bị cắt phần

Một tờ phiếu bằng tổng tiền; từng phần bị cắt khỏi tờ ấy đúng tỉ lệ diện tích. Số trên tờ phiếu giảm theo từng nhát cắt, tới phần người xem thật sự cầm.

| Tham số | Ý nghĩa |
|---|---|
| kho | "doc" là dọc; bỏ trống là ngang |
| dai | độ dài cảnh, giây |
| da | "giay" (sáng) hoặc "dem" (tối) |
| lech | chỉ bản ngang: phần bị cắt nằm bên "phai" hoặc "trai" |
| gia_dinh, nguon | nhãn ví dụ giả định; dòng nguồn |
| tong | so, nhan, ten, don_vi, le (số lẻ thập phân, mặc định 2) |
| phan[] | ten, nhan, so, at; `con` là tên của phần còn lại ngay sau nhát cắt ấy |
| con_lai | so, nhan, ten, at |

Độ dài hợp: 8-18 giây. Các nhát cắt cách nhau ít nhất 1,5 giây, chốt sau nhát cuối ít nhất 1 giây. 1-4 phần là đẹp; 5-6 phần chưa thử. Tên phần nên dưới 18 ký tự.
Mã báo lỗi nếu tổng các phần lệch tổng quá 0,2%. Số trung gian trên tờ phiếu do mã trừ ra; sau nhát cuối hiện dấu "?" cho tới mốc chốt.
Cấm: bỏ nhãn ví dụ giả định; vẽ giống tiền thật; chia tiếp phần còn lại khi không có nguồn.
Số liệu trong data lấy từ tin nhắn của phiên Windows; cần soát lại trước khi dùng thật.

## Cách dùng
```js
const c = await CANH["ck-to-tien-cat-phan-v1"].tao(data);   // data: xem data/*.json
khung.append(c.canvas);                        // canvas 1920x1080, hoặc 1080x1920 khi data.kho = "doc"
CANH.gan(tl, c, t0);                           // gắn vào timeline GSAP đang dừng, bắt đầu ở giây t0
// hoặc tự tua: c.seek(giây tính từ đầu cảnh)
```
Nạp `style.css` (phông tại chỗ) trước `scene.js`. Mở `demo.html` để xem và kéo thời gian. `c.tieng` là danh sách mốc tiếng động [giây, loại, mức]; không kèm tệp tiếng.

## Đã kiểm và chưa kiểm
- Đã kiểm trên máy Windows của phiên gửi: tua lộn xộn vẫn ra cùng hình từng điểm ảnh lấy mẫu; khoảng 23 ms một khung ở 1920x1080 (i5-12400F, trình duyệt ẩn, chưa tính ghi ảnh).
- `CANH.gan` dùng setter để tua có tắt sự kiện vẫn vẽ lại. Mới thử bằng timeline giả, CHƯA thử với GSAP thật và casewide.js.
- Không mạng, không đồng hồ thực, ngẫu nhiên có hạt giống. Mã do phiên này viết; phông Be Vietnam Pro và Playfair Display theo SIL OFL.
- Gói này là canvas 2D, không phải SVG/DOM: màu đổi qua `da`, không qua biến CSS.

## Trong engine Long (creator_v2)
- Cảnh ghi tay: `K.canvas("ck-to-tien-cat-phan-v1", data, at=...)` hoặc `{"type": "canvas", "canh": "ck-to-tien-cat-phan-v1", "data": {...}, "at": ...}`.
- Mốc trong `data` (`at`, `ghi_at`, `het`): số = giây tính từ đầu cảnh; `[dòng, "từ"]` = neo vào lời. `dai` do build tự ghi.
- Chỉ nhận `scene.js` và `data/`. Không dùng `style.css`, `demo.html` và phông kèm gói gốc: phông lấy từ link Google Fonts của composition; chỉ dựng khổ ngang.

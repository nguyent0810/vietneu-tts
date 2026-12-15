# Mẫu brief Short "leo thang" (v5, thí nghiệm 6, Refs #763)

Dành cho agy Gemini viết lời Short MIM / CK / CL. Đây là một câu chuyện nhờ viết, không phải bảng luật: Lead điền các ô trong ngoặc nhọn, giữ nguyên phần còn lại, và đưa kèm một đoạn giọng mẫu của kênh. Brief không chứa số chữ, số giây hay tên cổng, người viết không bị giới hạn độ dài câu.

Các cảnh báo của `build.py --preflight` (câu đầu gọn, có câu hỏi trước giây 3, tiêu đề dưới 60 ký tự) vẫn chạy như cũ, sau khi lời đã viết xong. Brief này không thay chúng và không cần nhắc chúng với người viết.

---

## Brief giao cho người viết

Bạn viết lời đọc cho một Short dọc của kênh {MIM | CK | CL}, người nghe là người Việt đang lướt điện thoại, chưa biết gì về chủ đề.

**Chuyện cần kể.** {Một đoạn 3-5 dòng: ai hoặc cái gì, chuyện gì xảy ra, vì sao đáng nghe. Dữ kiện lấy từ gói dữ kiện đính kèm; con số nào cần nói đúng thì Lead đã ghi sẵn ở đó.}

**Hình dáng chuyện, theo kiểu leo thang.** Chuyện này đi như một chuỗi cách chữa sai nối nhau: ai đó gặp một rắc rối nhỏ, tìm ra một cách giải quyết, cách đó có một lỗi, họ vá lỗi bằng một cách tệ hơn, và đến cuối thì mọi thứ trượt sang chỗ phi lý mà người nghe phải thốt lên "sao lại thế được". Ví dụ cho dễ hình dung (đừng chép): một quán thêm phí cho đỡ lỗ, khách bớt đi, quán tăng phí tiếp, rồi ra một cái giá không ai còn chịu nổi. Có thể đổi hình dáng nếu chuyện đòi hỏi, ví dụ giấu nhân vật chính cho tới gần giữa bài rồi mới cho người nghe thấy ai đang gây ra tất cả. Chỗ rẽ gắt nhất của chuyện nên đến khá muộn, khi người nghe đã tin vào hướng đi trước đó; sau đó chuyện kết nhanh bằng một câu ngắn, để lại cái đọng.

**Nhịp.** Cứ vài câu lại có một điều mới xảy ra, đừng kể hai ba câu liền về cùng một ý. Ở đầu bài, người nghe chưa cần nhiều số: một hai con số đủ, còn lại để dành cho đoạn sau.

**Giọng.** Nói với người nghe là "bạn" từ câu thứ hai nếu hợp mạch, nói về chính họ (tiền trong ví, chiếc điện thoại họ đang cầm), không dựng một nhân vật hư cấu để kể thay. Điều còn chưa chắc chắn (giả định, số làm tròn, ngoại lệ) không đọc trong lời: Lead đã đặt nó vào mô tả video và một dòng nhỏ trên hình, nên lời được nói thẳng, dứt khoát.

**Hình khung đầu.** {Một vật quen thuộc người xem nhìn thấy ngay: tô phở, màn hình điện thoại, tờ tiền... ghi vào `frame0_object` trong spec lô. Lời đầu nên nói về chính vật đó.}

**Giọng mẫu của kênh** (đọc để bắt nhịp, không bắt chước nội dung):

> {Dán 6-10 câu lời của một Short đã đăng của kênh, ưu tiên Short đã qua 1.000 lượt xem.}

**Việc bạn trả về.** Chỉ phần lời, mỗi câu một dòng, đọc to thành tiếng phải trôi. Con số nói như người ta nói thường ngày, không đọc từng chữ số. Kèm một dòng tiêu đề đề xuất, đặt điều khiến người ta phải xem lên đầu.

---

## Dành cho Lead (không gửi cho người viết)

- Thí nghiệm 6: lô B gồm ít nhất 5 Short mỗi kênh. Ghi `shorts_lab.py add ... --variable "leo thang K1|K2|K4" --format "<khuôn>"` (thêm `--exp 6 --arm B` khi cờ có; trước đó ghi `exp6-B` vào `--format`). Lô A là các lô lab đã đăng cùng khuôn.
- K1 = giải pháp, lỗi, giải pháp tệ hơn, phi lý. K2 = giấu chủ thể tới khoảng 30% bài. K4 = các cách rẽ khác do câu chuyện đòi hỏi.
- Đọc lời như một người nghe trước khi dựng; đọc phần "Đo mở đầu" (`scripts/stier_opening_measure.py "<glob lô>"`) để so nhịp lô B với lô A, đó là số đo, không phải điều kiện đăng.
- Đọc kết quả theo trung vị lô và tỉ lệ vượt 1.000 lượt trong 24 giờ; không phán từng Short.

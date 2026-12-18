# Các cách triển khai Long (xoay vòng; cách chính không lặp 5 bài gần nhất cùng kênh)

Kênh nào dùng cách nào: `CACH_KENH` trong `creator_v2/scripts/viet_loi_v3.py`. Mọi cách đều cần cái giá thật và một nghịch lý hoặc câu hỏi chưa trả trong 3 câu đầu (PO 29/11: tăng kịch tính, nghịch lý).

FS/BUD/VSD từ 07/12/2026: "nhân vật", "một người", "ca đã gặp" trong các cách dưới đây (HANH_TRINH, THAY_KE_CA, HAI_TUONG_LAI, BA_THE_HE...) là chính người nghe (ngôi "bạn"), hoặc người thật / người trong kinh có nguồn trong dữ kiện; không dựng nhân vật giả định (kenh_luat.md, mục "Kể theo góc người xem"). Chữ "nhân vật phỏng dựng" chỉ còn áp dụng CL và bài FS/BUD viết trước 07/12. Bài viết ngoài viet_loi_v3 (agy, Gemini) lấy và ghi cách ở cùng một sổ xoay: `.venv/bin/python tools/long/cach_ledger.py pick <KÊNH> [--record <id> <CÁCH>]`.

- HANH_TRINH: Theo hành trình của một nhân vật phỏng dựng đi từ cảnh này sang cảnh khác; mỗi khái niệm xuất hiện đúng lúc nhân vật cần đến nó. Nối các đoạn bằng "nhưng…" hoặc "vì vậy…", không nối bằng "và rồi…".
- VONG_MO: Mở bằng một câu hỏi lớn và hẹn trả lời; mỗi đoạn trả một phần rồi mở ngay một câu hỏi mới khiến người nghe muốn ở lại; câu hỏi lớn chỉ khép trọn ở cuối.
- THOI_GIAN: Đi theo trục thời gian: từ Tết năm sinh, qua tuổi mụ hôm nay, tới các mốc trong năm xét; thời gian tự dẫn người nghe đi tiếp.
- HOI_DAP: Dẫn bằng những câu người xem hay hỏi thật ("Nhiều bạn hỏi: …"), trả lời gọn trong vài câu đầu rồi giải thích; câu hỏi sau nảy ra từ câu trả lời trước.
- VAT_XUYEN_SUOT: Một đồ vật đời thường quay lại ở đầu, giữa và cuối bài, mỗi lần mang thêm một nghĩa mới, làm sợi chỉ nối các ý.
- NGHICH_LY: Mở bằng một điều tưởng như mâu thuẫn trong bảng dữ kiện, rồi gỡ từng lớp cho tới khi người nghe tự thấy vì sao nó không mâu thuẫn.
- CHUONG: Chia bài thành các phần lớn, mỗi phần mở bằng một câu hỏi người xem hay tìm (dòng riêng bắt đầu bằng "## "), trả lời gọn ngay đầu phần rồi kể sâu; giữa các phần vẫn nối bằng câu móc.
- DEM_NGUOC: Mở bằng một hạn chót có thật trong đời người nghe (ngày động thổ, ngày cưới, ngày giỗ); mỗi đoạn là một mốc gần hơn, cái giá của việc chọn sai lớn dần; đáp án tới ngay trước hạn.
- LAT_NGUOC_NIEM_TIN: Mở bằng một điều dân gian ai cũng tin, kể cho người nghe tin hẳn; rồi dữ kiện lật nó từng lớp, mỗi lần lật để lộ một điều đúng hơn chứ không chỉ bác bỏ.
- DIEU_TRA: Mở bằng một dấu hiệu lạ chưa giải thích được; lần theo manh mối như người điều tra, mỗi manh mối loại một giả thuyết; lời giải ở khoảng 3/4 bài, đảo điều người nghe đoán.
- LOI_THACH: Mở bằng một lời thách người nghe tự làm ngay một phép kiểm trên chính mình (năm sinh, hướng cửa, một thói quen); mỗi bước lộ thêm một lớp, bước cuối là điều họ không ngờ.
- THAY_KE_CA: Giọng người từng trải kể vài ca đã gặp, không tên, mỗi ca một nút thắt và một cái giá; ca cuối cùng quay về chính người đang nghe.
- HAI_TUONG_LAI: Cùng một người, cùng một ngã rẽ, kể song song hai tương lai tuỳ lựa chọn; hai mạch so le, gặp lại ở cuối để người nghe tự chọn.
- BA_THE_HE: Ba thế hệ một nhà nhìn cùng một chuyện bằng ba niềm tin khác nhau; va chạm giữa họ là động cơ, dữ kiện là người phân xử.
- GIAI_MA_CAU_XUA: Mỗi phần mở bằng một câu xưa có thật (ca dao, tục ngữ, câu kinh, câu sách cổ) mà người nghe tưởng đã hiểu; giải mã từng chữ để lộ nghĩa ngược với cách hiểu quen.
- CAI_GIA_AN: Mở bằng một lựa chọn tưởng có lợi; mỗi đoạn lộ thêm một cái giá ẩn mà người chọn chưa thấy; kết bằng cách nhìn ra cái giá trước khi trả.
- GIANG_BAN_DO: Cho đề thế giới quan hoặc bách khoa (cõi, tầng, vị, nơi): giảng như dẫn người nghe đi trên một tấm bản đồ. Mở bằng khẳng định có nguồn rồi lật ở khoảng 22–40 giây ("nơi ấy có thật… nhưng điều ít ai biết là…"); trước khoảng 50 giây đặt chuỗi 3–4 câu hỏi ngắn làm lộ trình. Mỗi chương mở bằng tên nơi hoặc tên vị, kết bằng một câu cầu nối gọi tên chương sau, để người xem nhảy theo mục lục; một câu móc đặt trước chương đinh. Gọi tên kinh, luận thành tiếng; con số làm mỏ neo (28 = 6 + 18 + 4). Kết theo thứ tự: gọi lại cảnh mở, đưa người nghe về lại chính mình bằng cảm xúc (cụ thể chỉ khi nó chạm lòng; một câu như "cõi trời ngay trong tâm mình" nghe ấm và đủ), hẹn đề liên quan, một lời mời bình luận có cấu trúc (viết đúng một câu vào phần bình luận), hồi hướng ngắn.

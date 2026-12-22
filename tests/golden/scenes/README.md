# Khung vàng cảnh (#986)

`manifest.json` liệt kê mẫu cho từng loại cảnh của hai engine (`casewide`, `longform`), mỗi mẫu có ba mốc chụp
(`start`, `mid`, `end`). Mục `missing` là loại cảnh chưa có mẫu trong showreel; không bịa mẫu cho chúng.

Thư mục `casewide/` và `longform/` chứa `golden.json` (băm dHash 256 bit, hệ điều hành, nhãn máy) và `thumbs/` (ảnh
JPEG cạnh dài 160 px để người review nhìn). Hiện CHƯA có khung vàng thật: sinh trên máy chuẩn sau khi merge.

Sinh lại manifest (không chụp), từ gốc repo:

    python tools/scene_regress.py manifest --build

Sinh khung vàng lần đầu trên máy chuẩn (cần Chrome, Node, font của máy):

    python tools/scene_regress.py accept --machine <nhãn máy>

Trước khi merge PR chạm file engine: `python tools/scene_regress.py check --machine <nhãn máy>`. Đổi hình có chủ ý thì
`accept` rồi dán danh sách in ra vào mô tả PR. Mỗi hệ điều hành hoặc máy một bộ khung vàng; không dùng khung vàng của máy khác.

Bộ chụp `casewide` dựng trang tạm trong `creator_v2/motion/hf/` (thư mục `assets/long/_showreel/` và các file
`_showreel_*.html`) rồi tự dọn, đúng như `creator_v2/tools/casewide_showreel.py`: đừng chạy hai lệnh này cùng lúc, và
đừng chạy trên máy đang dựng video. Hai bộ chụp thật CHƯA được chạy lần nào (viết khi máy đang dựng); lần chạy đầu
trên máy chuẩn là lần kiểm thật, lỗi gì thì ghi vào #986.

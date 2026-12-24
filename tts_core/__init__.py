"""Phần giọng đọc dùng chung cho mọi kênh, không phụ thuộc phiên bản VieNeu.

key      engine_id -> khoá cache (vắng engine_id = bản cũ, khoá không đổi)
text     vá chữ trước khi đọc, bảng nghỉ, hàm ghép khúc
guard    chống tiếng thừa cuối câu, câu đọc lặp, câu cụt
client   gọi tiến trình đọc của một engine (worker.py chạy ở môi trường riêng của engine đó)
engines.json  bảng engine: phiên bản gói, precision, commit mô hình
"""

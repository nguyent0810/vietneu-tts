"""Vòng tự động VSD (#858): file chủ đề -> agy viết -> soát sự thật -> lint -> ảnh -> spec -> check_layout -> queue/ready.

Mô-đun:
    config  -- đường dẫn, biến môi trường, đọc file env khoá (không in giá trị)
    topics  -- kiểm file chủ đề + sổ trạng thái sqlite (todo/doing/done/failed)
    rules   -- luật nội dung tất định (năm >= 1858, lãnh thổ, tương truyền/sử chép, số không có trong dữ kiện)
    agy     -- gọi agy CLI (viết, soát, soát ảnh), phân loại lỗi hạn mức/đăng nhập
    media   -- ảnh: kho -> Commons -> Cloudflare FLUX; dò dải đen, ảnh tối; sổ neuron/ngày
    spec    -- dựng spec studio + đóng gói SEO từ bản lời đã đạt
    notify  -- mở issue `vsd-topics-low` khi còn ít đề (không mở trùng)
    loop    -- một bước `autoloop-step` + CLI
"""

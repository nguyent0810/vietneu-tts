# Graphify: thử đồ thị tri thức cho agent (#326) - kết quả A/B và quyết định

Ngày 15/12/2026. Quyết định: **bỏ (không tích hợp)**.

## Cách thử
- Dựng đồ thị toàn `creator_v2/` (code, bỏ `data/`, `output/`, `.ref/`, `motion/hf/assets/clips/`, `node_modules/`, cache, media, bí mật qua `.graphifyignore`), chế độ không dùng LLM (`GRAPHIFY_BACKEND=none`).
- Kết quả dựng: 1.284 file, 50 giây, 12.917 node, 23.863 cạnh, graphify-out 38 MB. Chạy cục bộ, không gọi mạng.
- A/B: 4 câu hỏi đọc code thật, mỗi câu chạy 2 lần bằng subagent Haiku: (A) chỉ Grep/Read, (B) ưu tiên `graphify affected/explain/query`, được grep để xác nhận. Đáp án chuẩn lấy từ grep thủ công.

## Kết quả
| Câu hỏi | A token / lượt gọi | A đúng? | B token / lượt gọi | B đúng? |
|---|---|---|---|---|
| Ai gọi `upload_when_free` | 52,5k / 1 | đúng 3/3 | 52,8k / 2 | đúng 3/3 |
| Ai gọi `next_upload_at` | 53,8k / 1 | đúng 4/4 | 54,1k / 2 | đúng, nhưng đồ thị sót 2/4 và báo 3 cạnh sai; agent phải grep sửa |
| `do_takes` định nghĩa/gọi ở đâu | 50,9k / 1 | đúng | 51,9k / 2 | đúng, nhưng đồ thị không có cạnh gọi nào của code; nhờ grep |
| `wait_turn` làm gì, ai gọi | 59,9k / 3 | đúng | 60,3k / 5 | đúng, cạnh gián tiếp bị ghi thành trực tiếp |
| **Tổng** | **217,1k / 6** | 4/4 | **219,1k / 11** | 4/4 (nhờ grep) |

## Kết luận
- Đồ thị không giảm token: B bằng hoặc nhỉnh hơn A (+1%), gần gấp đôi số lượt gọi công cụ. Chi phí chủ yếu là ngữ cảnh nền của subagent, không phải việc tìm kiếm; câu hỏi tra cứu của repo này vốn chỉ cần một lệnh grep.
- Độ chính xác của đồ thị thấp hơn grep cho "ai gọi X" (sót cạnh gọi qua tên động/import, thêm cạnh sai), nên agent vẫn phải grep lại: đúng như kết quả thử 1 (7/9, sót chỗ gọi `do_takes`).
- Con số "giảm 230 lần token" của `graphify benchmark` so với việc đọc cả repo, không so với grep, nên không dùng được.
- Chi phí vận hành: 38 MB đồ thị cần dựng lại sau mỗi thay đổi lớn, thêm một công cụ nữa để agent học.

Quyết định: không tích hợp, không thêm vào AGENTS.md. Có thể xem lại nếu repo lớn gấp nhiều lần hoặc cần câu hỏi kiến trúc (cộng đồng, hub) thay vì tra cứu điểm gọi.

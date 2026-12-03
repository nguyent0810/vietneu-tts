# Nghiên cứu mức đồng bộ tông + xử lý khối "ký ức" (FS / BUD), 04/12

PO 04/12: "Nghiên cứu kĩ về cách thực hiện nghệ thuật và phù hợp nhất với kênh và tự chốt đề xuất". Lead chốt sau khi xem tờ so sánh (pilot cũ của #631: 24 media mỗi kênh — ~11 AI, 6 Commons/bảo tàng, 4 Pexels, 3 phim Kahn).

## Nguyên tắc nghề (mỗi ý một nguồn)
1. Cân độ sáng/tương phản trước, sắc độ sau — [Mixing Light](https://mixinglight.com/portfolio/shot-matching-workflow). Với ta: L là đòn bẩy chính.
2. Kéo tư liệu nhẹ về look phim; cảnh hiện đại quá sắc phải "làm cũ" để ngồi được trong chuỗi — [FilmLight, Hatton](https://www.filmlight.ltd.uk/customers/case-studies/hatton.php).
3. Làm suy giảm nguồn sạch để hoà — [HPA, The Story of Us](https://hpaonline.com/mti-film-applies-novel-color-grading-approach-to-national-geographic-documentary-series-the-story-of-us-with-morgan-freeman).
4. Tư liệu phải đọc ra là tư liệu; grade không lộ, kéo bớt bão hoà — [Post, The Vietnam War (Ken Burns)](https://www.postmagazine.com/Publications/Post-Magazine/2018/January-1-2018/Documentary-I-The-Vietnam-War-I-.aspx).
5. Hạt phim đều là chất keo; "cảm thấy chứ không thấy" — [Frame.io](https://blog.frame.io/2023/08/14/how-a-pro-colorist-uses-film-grain/).
6. Look phục vụ cảm xúc; cảnh phá tông phải loại ở khâu chọn, không cố grade — [No Film School, Sheffield Doc/Fest](https://nofilmschool.com/2018/08/color-grading-sheffield-doc-fest).
7. Màu hiện vật là bằng chứng: ΔE > ~3 là thấy được — [The Met](https://www.metmuseum.org/en/perspectives/color-photography-standards-van-gogh-sunflowers), [Heritage Science](https://link.springer.com/10.1186/s40494-021-00536-x).
8. Giữ tư liệu gần gốc và công khai chỉnh sửa — [Netflix](https://partnerhelp.netflixstudios.com/hc/en-us/articles/360060531753-Archival-and-Found-Footage-Best-Practices) (đã có qua `edits` trong evidence).

## Kết quả thử (độ chênh = std của L/a/b trung bình giữa các media; max|ΔL| = media không phải AI xa trung vị L ảnh AI nhất)
| | gốc | A (fs.1/bud.1) | B | C (mạnh tất cả) | R (chốt) |
|---|---|---|---|---|---|
| FS chênh | 15.6/7.0/7.3 | 12.8/4.7/4.8 | 10.4/4.2/4.5 | 9.6/2.8/3.0 | 10.8/5.0/5.0 |
| FS max\|ΔL\| | 48.3 | 42.4 | 34.4 | 34.5 | 36.4 |
| BUD chênh | 12.3/6.2/8.1 | 10.4/4.3/6.4 | 10.1/3.5/5.7 | 8.8/2.8/4.6 | 10.1/4.7/6.7 |

- C kéo sắc mạnh làm hỏng hình: lá Văn Miếu xám ô-liu, tranh cưới mất ấm, lá sen ô-liu, phim chùa đơn sắc ám đỏ.
- B kéo sắc stock 70% làm bẩn: trời xanh thành tím nhạt, đêm tím, sương gỉ.
- "Làm dịu nền trắng" của ảnh hiện vật: được trên phông liền, hỏng trên bia đá (xám) và tượng Kiến Xương (quầng loang) → TẮT.
- Sepia ký ức: M1 [1.5,4.5] gần như đen trắng; M2 [3,9]; M3 [6,16] ấm cổ điển, khớp tông ấm của ảnh AI FS.

## Chốt (Lead 04/12) — id mới, fs.1/bud.1 giữ nguyên
- **fs.2**: AI như fs.1; stock L 50% ±12, màu 50% ±6, scale .8–1.2; ảnh bảo tàng/Commons màu: L 40% ±10, màu 35% kẹp ±3 (giữ màu hiện vật); gentle + sepia lẻ như cũ; ký ức M3 [6,16]; vignette AI .22, stock + cộng đồng .30; làm dịu nền TẮT.
- **bud.2**: như fs.2 nhưng stock màu 35% ±4 (giữ sen xanh, trời đêm, sương lạnh tự nhiên); ký ức M2 [3,9] (an tịnh, không đậm); vignette .22 mọi nguồn.
- **bud_ancient**: dùng bud.2; ảnh hiện vật nền sáng dùng bố cục khung/ghim trên nền tối thay vì sửa điểm ảnh.
- Cảnh stock trời xanh ban ngày/quá sáng (L trung bình > ~55): loại ở khâu chọn bằng lọc vibe (PR vibe 2), không cố grade.
- An toàn ảnh Phật: không bao giờ tăng mức gentle (gentle mạnh làm phim tượng đơn sắc ám đỏ); không tự làm dịu nền ảnh Phật.

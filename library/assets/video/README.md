# Kho video dùng chung (cold open, chuyển chương)

- `<lô>.jsonl`: danh mục một lô video (metadata: asset_id, sha256, id, pham_vi, `file` = `<nguồn>/<id>.mp4`, w/h, dur, title, prompt, use, tags, source, license). Không có file video, không đường dẫn máy.
- File thật nằm ở kho xa, cùng gốc với kho ảnh chung: `<gốc kho>/video/<nguồn>/<id>.mp4`, kèm `<id>.json` (bản sao dòng danh mục). Ảnh ở `<gốc kho>/img/<lô>/<kênh>/<file>`.
- Lấy file: `scp <máy kho>:<gốc kho>/video/flow/cl_v01.mp4 .` rồi kiểm `sha256sum` với dòng danh mục.

## Lô `coldopen20261222` (19 video, 15 giây trừ bud_v03 6 giây, 1280x720)

Cảnh "hook" 15 giây viết chung chung để dùng lại: không gắn nhân vật, năm hay sự kiện; không chữ, không mặt người nhận ra được; chỉ tiếng nền. Nhịp 3 đoạn: 0–5 s mở, 5–10 s chuyển động chính, 10–15 s chạm đỉnh rồi dừng ở khung đẹp. Chừa 1/3 khung tối để đặt chữ tiêu đề.

| kênh | id | cảnh |
|---|---|---|
| CL | cl_v01–cl_v04 | hồ sơ dưới đèn bàn, hành lang toà án, xe đen dưới mưa, bàn mạt chược + vali tiền |
| MIM | mim_v01–mim_v03 | mạch điện thoại lùi ra thành phố đêm, điện thoại úp sáng lên, phòng máy chủ |
| CK | ck_v01, ck_v01_1, ck_v02, ck_v03 | chợ đầu mối 3 giờ sáng (2 bản), đồng xu rơi chậm, một ngày ở ngã tư thành phố |
| BUD | bud_v01–bud_v03 | đèn dầu trong chánh điện, giọt sương lá bồ đề, bão tan và tượng Phật toả sáng (6 s) |
| FS | fs_v01, fs_v02 | la bàn phong thuỷ trong sương, nhà cổ có sân ao |
| VSD | vsd_v01–vsd_v03 | bản đồ cổ bừng sáng, đoàn người trên đèo, sách cổ lật trong gió |

Gợi ý dùng (kinh nghiệm, không phải luật): mở đầu Long trước câu móc, thẻ chuyển chương, nền khung đầu Short. Một video không mở đầu hai Long liền nhau cùng kênh; xoay bản phụ (`_1`, `_b`). Bản gốc tải từ Flow, hậu kỳ theo quy trình sẵn có của từng kênh.

## Lô `nen2d20261230` (16 tệp, 12 giây lặp liền mạch, 30 fps, không tiếng)

Cảnh nền vẽ bằng mã (canvas 2D), không chữ, không mặt người, không dùng tư liệu bên ngoài. Mỗi cảnh có bản ngang 1920x1080 và bản dọc 1080x1920. File: `<gốc kho>/video/nen2d20261230/<id>.mp4`.

| phạm vi | cảnh | ghi chú khi dùng |
|---|---|---|
| chung | `chung-bui-anh-sang` (ấm, lạnh, trung tính) | nền chữ, thẻ chương |
| CL | `cl-den-ban`, `cl-hem-dem-dong-a` | bàn hồ sơ: quãng giữa phim nửa trái gần đen; con hẻm mang kiến trúc Nhật, chỉ hợp đề Nhật |
| MIM | `mim-chip-lop`, `mim-may-chu-den` | hành lang máy chủ sáng gắt ở giữa khung, tránh đặt chữ giữa |
| CK | `ck-dong-tien-nhanh` | tiền hao dần qua từng nhánh |

## Lô `nen2d20261230b` (20 tệp, 12 giây lặp liền mạch, 30 fps, không tiếng)

Cùng cách làm và cùng thông số với lô trên. Mỗi cảnh có bản ngang và bản dọc. File: `<gốc kho>/video/nen2d20261230b/`.

| phạm vi | cảnh | ghi chú khi dùng |
|---|---|---|
| CL | `cl-song-suong`, `cl-cua-tu-dong`, `cl-ban-toa-trong`, `cl-soi-day-manh-moi` | thuyền ra khỏi khung khoảng 1/3 vòng; cửa tù mở rồi khép; bản ngang chừa chữ bên trái |
| MIM | `mim-cong-tac-nano`, `mim-goi-tin`, `mim-man-hinh-khoa`, `mim-khoa-mat-khau` | hai cảnh đầu chỉ trống phần trên bên trái |
| CK | `ck-hoa-don-dai`, `ck-can-hai-dia` | hoá đơn nền sáng, chữ phủ phải tối màu; cân thăng bằng ở giây 8–10 |

## Lô `nen2d20261230c` (42 tệp, 12 giây lặp liền mạch, 30 fps, không tiếng)

Cùng cách làm và cùng thông số với hai lô trên. Mỗi cảnh có bản ngang và bản dọc. File: `<gốc kho>/video/nen2d20261230c/`. Cảnh có `_v2` thay bản cũ cùng tên ở lô đầu.

| phạm vi | cảnh | ghi chú khi dùng |
|---|---|---|
| chung | `chung-muc-loang`, `chung-song-am` | mực phủ kín quanh giây 6, hợp chuyển cảnh; sóng âm có lúc phẳng |
| CL | `cl-pho-hoa-kieu`, `cl-hem-sai-gon-xua`, `cl-dam-dong-bong`, `cl-dau-van-tay`, `cl-den-ban_v2`, `cl-den-tran-lac`, `cl-mua-cua-kinh` | đề Việt Nam hoặc phố người Hoa dùng hai cảnh đầu; vân tay do mã tạo, không phải của ai |
| MIM | `mim-ban-ve-xanh`, `mim-chip-mat-tren_v2`, `mim-mang-no-ron`, `mim-may-chu-den_v2`, `mim-wafer-xoay` | bản ngang chừa chữ bên trái, trừ hành lang máy chủ |
| CK | `ck-ghe-trong-xe`, `ck-giay-ke-o`, `ck-ke-hang-voi`, `ck-lich-xe-to`, `ck-quan-ca-phe-ngay`, `ck-xo-thung`, `ck-xu-roi-cot` | giấy kẻ và lịch nền sáng, chữ phủ phải tối màu; lịch đứng yên khoảng 3 giây cuối |

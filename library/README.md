# Thư viện kỹ thuật dựng video

Tạo snapshot định kỳ:

```sh
python3 library/tools/inventory.py fetch
python3 library/tools/inventory.py build
python3 library/tools/inventory.py report --offline
python3 library/tools/cards.py
python3 library/tools/lib.py check
```

`fetch` tải metadata/dữ liệu văn bản GitHub về `chunks_cache/library_src/`, không tải video/ảnh. Lỗi từng nguồn được ghi vào báo cáo; `--offline` chỉ dùng cache. `build` chuẩn hóa, gắn nhãn theo `inventory/taxonomy.json` và khử trùng chính xác + gần trùng (Jaccard shingle ký tự 5-gram; ngưỡng mặc định 0.8). `report` cập nhật `inventory/{records,clusters}.jsonl`, `techniques.json`, `inventory/report.md` và báo cáo epic.

`cards.py` sinh thẻ nháp cho kỹ thuật trong `techniques.json`. Front matter là YAML hợp lệ ở dạng JSON để chỉ cần Python chuẩn; các lần chạy sau cập nhật trường máy, giữ trường người điền và phần thân. Schema nằm tại `library/schema/card.schema.json`. `lib.py check` trả mã lỗi khác 0 khi sai; `lib.py find` nhận `--loai`, `--dinh-dang`, `--pham-vi`, `--ngach`, `--da-dung` (có thể lặp `--loai`).

`lib.py rank --channel fs|bud [--top 10]` xếp ưu tiên kỹ thuật; `lib.py pick --channel fs|bud [--json]` chỉ chọn khuôn ngang/thua và ô thử nghiệm. Truyền `--usage-root` khi đọc dữ liệu từ checkout khác. `pick` tách từng ô trong `experiments/*.json` và loại ô nào khớp `tu_khoa` của một chuỗi `bao_ve` (in ra dòng gạch ngang).

`lib.py register-cell --channel bud --ma LIB1 --khuon phap --ky-thuat text_reveal --gia-thuyet "..." [--dry]` đăng ký ô thử áp thư viện vào `experiments/lib_<kenh>.json`. Lệnh từ chối khuôn thắng, mã trùng và ô nhắc tới chuỗi bảo vệ.

lịch chạy định kỳ: chờ đánh giá điều phối agent (epic #37)

Thêm nguồn bằng adapter Python trả record theo `record(...)` trong `inventory.py`; pipeline tagging/dedup/report dùng chung, không cần sửa cấu trúc đầu ra. Taxonomy có thể mở rộng bằng cách thêm kỹ thuật và từ khóa vào JSON.

Kênh khác muốn dùng thử: xem `CHO_KENH_KHAC.md` và hồ sơ mẫu `channels/_mau.yaml`.

Kho ảnh AI chung 6 kênh (#650): `python3 library/tools/assets.py shared-import|shared-pull`, danh mục và sổ đã dùng ở `library/assets/shared/`; cách dùng cho kênh khác trong `CHO_KENH_KHAC.md`, mục "Lấy ảnh AI chung".

Ảnh của bot tạo ảnh trên máy Lead (GrokBot): bot lưu phẳng, tên có tiền tố kênh (`fs_…`, `bud_…`, `vsd_…`). Lead soát tờ ảnh, rồi
```sh
.venv/bin/python library/tools/pack_bot_batch.py <thư mục ảnh bot> --batch grok<YYYYmmdd> --out ~/Downloads/lib_ai --prompts <prompts.csv|.md> [--drop 048,099] [--retag 003=tang_si]
.venv/bin/python library/tools/assets.py shared-import ~/Downloads/lib_ai/grok<YYYYmmdd>   # ghi shared/<lô>.jsonl, chép vào output/asset_library, nạp manifest
.venv/bin/python library/tools/assets.py push --id <asset_id>                                # từng ảnh lên kho xa, máy khác lấy được
```
Nhãn phải là `{"core": [...], "domain": [...]}` (`find` hỏng cả kho nếu nhãn là danh sách); script tự ghi đúng dạng. Commit `library/assets/shared/<lô>.jsonl`.

## Kho xa: giải phóng đĩa máy chính

Remote rclone đặt ngoài repo (repo public): biến môi trường `ASSET_REMOTE`, `ASSET_REMOTE_ROOT`, hoặc file `~/.config/vietneu/asset_remote.env` (dòng `KEY=VALUE`; biến môi trường thắng).

```sh
.venv/bin/python library/tools/assets.py push --all-local       # đẩy mọi tài sản còn trên máy, so sha256 hai đầu
.venv/bin/python library/tools/assets.py phash-backfill         # ghi phash vào manifest: ảnh chỉ còn trên kho xa vẫn chọn được
.venv/bin/python library/tools/assets.py prune --dry-run        # xem sẽ dời gì
.venv/bin/python library/tools/assets.py prune --yes [--keep-days 7]
```

`prune` không xoá: dời file vào `~/.Trash/library_prune_<YYYYmmdd>/` giữ nguyên đường dẫn tương đối. Giữ lại file mà plan nào trong `output/` nhắc tới (kể cả plan chưa đăng), file đã dùng mà public chưa quá N ngày, file chưa có `phash`, và file mà sha trên máy hoặc trên kho xa lệch.

Long (`media_plan.py rebalance/fill`) chọn được ảnh chỉ còn trên kho xa; `fill` tải về `output/asset_cache/` (rclone copyto, so sha256) rồi mới gắn. Kho xa lỗi thì bỏ ảnh đó, có cảnh báo, fill đi tiếp nguồn thay thế.

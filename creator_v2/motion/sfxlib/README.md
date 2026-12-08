# sfxlib: thư viện SFX chung

Hướng dẫn đầy đủ (tiếng Việt): `library/SFX_DUNG_CHUNG.md`.
- `catalog_ytal.json`: danh mục (có trong repo). File âm thanh KHÔNG có trong repo (YouTube Audio Library cấm phát tán công khai); chúng ở Drive riêng, kéo bằng `remote.py pull`.
- `lookup.py` tra cứu/nạp/lặp; `layer.py` xếp theo từ khoá cho sfx_long; `ytal_import.py` nhập lô mới; `ytal_verify.py` kiểm sha256; `remote.py` push/pull rclone.
- Định dạng WAV 16-bit 48 kHz stereo: mọi pipeline đọc thẳng, không giải mã mp3 thêm lần nữa; thư viện ~0,5 GB.
- Thư mục `sfxlib` (không phải `sfx`) vì `motion/stier/sfx.py` đã giữ tên đó.

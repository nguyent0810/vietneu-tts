# Giấy phép thư viện mẫu cho nhạc nền phối khí

Mẫu âm thanh KHÔNG nằm trong repo. `fetch_samples.py` tải về `output/music/_samples/vsco2ce/` (gitignored) theo
`samples_manifest.json` (commit ghim + sha256 từng file, 191 file, ~234 MB).

## Đang dùng: VSCO 2 Community Edition (Versilian Studios)

- Nguồn: https://github.com/sgossner/VSCO-2-CE (commit ghim trong manifest), trang chủ http://vis.versilstudios.net/vsco-community.html
- Giấy phép: **CC0 1.0 Universal** (file `LICENSE` gốc của repo; GitHub API báo `CC0-1.0`). Dùng cho mọi mục đích kể cả thương mại.
- Readme gốc (`Readme.txt`, mục Terms): dùng cho MỌI mục đích; xin đừng bán lại chính bộ mẫu; xin ghi công Versilian Studios/Sam Gossner
  (và Ivy Audio/Simon Dalzell khi áp dụng) kèm link trang chủ. Đây là lời xin, không phải điều kiện bắt buộc của CC0,
  nhưng ta ghi: mô tả video của nhạc phối khí có dòng `Mẫu nhạc cụ: VSCO 2 Community Edition (Versilian Studios, CC0) — vis.versilstudios.net/vsco-community.html`
  (`gen.SAMPLE_LIBS`, `describe.music_credit`).
- Phần dùng: Upright Nr1 (piano), Flute, Violin/Cello Section, Solo Contrabass pizz, Harp, Glockenspiel, Timpani,
  VSCO 1 bass/tenor drum, shaker, claves, tambourine.

## Đã cân nhắc, không dùng

- Salamander Grand Piano (Alexander Holm): CC BY 3.0, ~1,9 GB. Không cần vì Upright Nr1 (CC0) đủ cho nhạc nền; nếu sau này thêm,
  phải đặt `credit="Piano: Salamander Grand Piano (Alexander Holm), CC BY 3.0"` trong `gen.SAMPLE_LIBS` và `describe` sẽ tự ghi.
- Soundfont (sf2) không rõ giấy phép: cấm. Không dùng fluidsynth/sfizz (không cần: bộ phát mẫu tự viết trong `orch.py`).

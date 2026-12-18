# Bàn giao Lead (PM) xưởng Long MIM / CK / CL (25/11/2026)

> **Đã thay bằng `docs/ops/lead-runbook.md` (18/12/2026).** Bản này chỉ giữ để tra lịch sử; trạng thái và đường dẫn bên dưới đã cũ.

Tài liệu cho phiên Lead mới (Claude điều phối). Đọc file này, rồi `CLAUDE.md` + `AGENTS.md` trong `creator_v2/`, rồi memory (`MEMORY.md` tự nạp). Repo PUBLIC: file này không chứa khoá, đường dẫn credentials, IP hay tên user máy. Thông tin truy cập máy C nằm trong memory cục bộ (`reference-may-c-render.md`), không ở đây.

## 0. Trạng thái lúc bàn giao

| Kênh | Đã hẹn giờ (private + publishAt) | Đang làm |
|---|---|---|
| CL | tới 30/11 (Dreyfus `O6W0b85uJ_g` 29/11 21:00 VN); trống từ 01/12 | chờ chủ kênh duyệt đề tài (Kawashima / Hijikata) |
| CK | tới 01/12 (FTSE `bP07gbKRipg` 01/12 20:00 VN) | chờ duyệt đề tài (cổ phiếu thưởng / bị hạn chế) |
| MIM | tới 03/12 (Ariane `KnfbAJzGgSw` 03/12 20:00 VN) | chờ duyệt đề tài (Mars Climate Orbiter / Therac-25) |

Cập nhật 26/11: prompt Gemini mới (#531: tờ nhịp, giọng mẫu riêng 5 kênh `docs/pm/giong-mau/`, luật 40 giây mở) áp dụng từ đợt đề tài kế tiếp. Nhạc nền −16 dB (ch00 −19), ảnh dọc luôn vào khung (#533). Việc toàn diện hiển thị ảnh theo tỉ lệ: #532.
Bài học dựng 26/11 (Ariane, CK): trước khi đẩy lên máy C, quét sẵn cục bộ `ledger_overflow`, độ dài tiêu đề thẻ/biểu đồ, mood nhạc có trong kho kênh (MIM/CK không có tense/dark/sad), giấy phép ảnh (CK/MIM không nhận CC BY-SA), tên file ảnh AI khớp khoá spec, khoảng cách thẻ file ≥ 5 cảnh, counter đếm ngay từ đầu cảnh; html chỉ báo từng lỗi một nên quét trước tiết kiệm nhiều vòng.

Đề tài đã có plan chờ duyệt (đợt sau): `mim-mars-climate-orbiter-sai-don-vi`, `mim-therac-25-lieu-xa`, `ck-c10-co-phieu-thuong`, `ck-c12-co-phieu-bi-han-che`, `cl-kawashima-yoshiko`, `cl-hijikata-shinsengumi`.

Việc dọn còn treo: commit các thư mục `data/long/<topic>/` mới qua worktree PR; dọn worktree cũ; bug `plan_sources.py --write` chèn khối trùng (nên mở issue); đo lại 05/12 (#515).

## 1. Luật của chủ kênh đang có hiệu lực (tóm tắt, chi tiết ở memory)

- Shorts tạm dừng cả 3 kênh. Chỉ Long, chất lượng SS. Mỗi kênh 1 Long/ngày. Lấp ngày trống trước.
- Chủ kênh duyệt **đề tài (plan.md)**. Sau đó Lead tự làm hết: kịch bản, dựng, QA, **render xong là hẹn giờ đăng ngay, không chờ chủ kênh xem** (22/11). Upload luôn private + `publishAt`.
- Không xoá / sửa / gỡ lịch video đã đăng khi chưa hỏi. Thay video private chỉ khi lỗi đổi nghĩa.
- Flow (Google Flow, Veo/Omni): ~1.050 credit tới reset 23/12; mỗi Long 2 clip mở đầu (~30 credit). Bị từ chối do chính sách thì được hoàn credit; đổi prompt hoặc dùng ảnh + chuyển động máy.
- Ảnh AI phỏng dựng nhân vật lịch sử rõ mặt: được (guide §15), có nhãn. Người còn sống: không ảnh AI rõ mặt, không bịa lời.
- CK: clip không logo / mã cổ phiếu / tên công ty; một câu "không phải khuyến nghị đầu tư".
- Lời kể: hay như văn (literary-first), số đọc tròn như nói, không mở bằng "trả lời ba câu hỏi", không giới hạn độ dài câu trong brief, ≤ 3 mục mỗi danh sách nói.

## 2. Quy trình một Long (thứ tự thật đã chạy)

1. **Plan**: `data/long/<topic>/plan.md` (vì sao, cold open, vòng lặp mở, chương). `python scripts/plan_sources.py <topic> --write`. Gửi chủ kênh duyệt.
2. **Tư liệu ảnh**: `python motion/long/research_long.py <topic> "Bài Wiki 1" "Bài 2" ...` → `output/long/<topic>/research.json` + `sheet_*.jpg`. Thiếu ảnh: `motion/long/media_search.py`, `motion/long/commons_find.py`; ảnh AI: viết `data/long/<topic>/ai_prompts.md` (prompt tự đủ nghĩa, bot không đọc được `refs/`) rồi `python scripts/ai_img_request.py <topic> --wait 900`.
3. **Viết lời** (giao subagent Sonnet vì Gemini web hỏng, issue #529; ưu tiên agy Gemini khi chạy lại được):
   - `viet_loi_in/1_ho_so.md` (hồ sơ), `2_du_kien.md` (bảng dữ kiện có URL đã mở, nhãn CHẮC/DỊ BẢN/CHƯA KIỂM), `3_giong_mau.md` (mẫu giọng), `4_dan_chuong.md`.
   - `prose.md` văn xuôi tự do → `python scripts/prose_to_script.py prose.md script.md`.
   - Mẫu tốt để chép khuôn: MIM `data/long/mim-air-canada-chatbot-90-ngay/`, CK `data/long/ck-c9-vay-10-trieu-margin/`, CL `data/long/cl-dreyfus-dao-ma/`.
4. **Soát dữ kiện**: một subagent KHÁC người viết, chỉ sửa chỗ dữ kiện; điền `factcheck.md`. Câu trích có nhãn TRÍCH DỊCH phải có dòng `- TRÍCH DỊCH chNN: "<Việt>" — nguyên văn: "<gốc>" — <URL> — CHẮC`. Kiểm: `python motion/long/factcheck_lint.py <topic>`. Câu trích không tìm được nguyên văn thì đổi thành lời kể, không giữ nhãn. (Dreyfus: soát bắt 5 lỗi thật, gồm 2 "câu trích" không có nguồn.)
5. **spec.json**: tiêu đề (mở bằng bi kịch/nghịch lý, ≤ 60 ký tự), mô tả, tags, giọng, `"say"` (phiên âm tên nước ngoài: khoá chữ thường khớp theo từng token tách khoảng trắng; `"=X"` khớp đúng hoa thường). Lời có dòng rỗng thì TTS lỗi "TTS trả về âm thanh rỗng" — gộp vào dòng trước.
6. **Cảnh** `gen_scenes.py` (viết tay theo mẫu golden/Dreyfus, có thể giao Sonnet rồi Lead vá): `CUTS[ch]` = danh sách (dòng, từ) đầu mỗi cảnh; helper `PH/BR/DT/LED/TL/FL/EV/QUOTE/SL/KN/...`. Chạy `python data/long/<topic>/gen_scenes.py` ghi `chNN.json`. B-roll Pexels: `python scripts/fetch_broll.py <topic>`; clip không tải được thì thêm id vào `data/long/<topic>/ban.txt` rồi chạy lại gen_scenes.
7. **Giọng**: `build_long.py <topic> takes 3` → `stt_wrap.py <topic>` → `build_long.py <topic> pick` → `build_long.py <topic> tts`. Take cache theo câu: sửa vài câu chỉ đọc lại câu đó.
8. **html** `build_long.py <topic> html` → `img_sheet.py <topic>` (+ `--ok` sau khi soát) → `clip_sheet.py <topic> --ok` → `render ch00..chNN` → `final`.
9. **Đóng gói**: `python motion/long/describe.py <topic>` (mô tả ≤ 5.000 byte; quá thì gom credit ảnh theo giấy phép, rút danh sách Pexels); thumbnail mẫu `motion/long/thumbs/<topic>_t1.html` (bắt buộc `<div id="root" data-composition-id="main" ...>`, thiếu là render treo) → `python motion/long/thumb.py <topic> t1`; QA bằng mắt.
10. **Đăng**: ghi `"approved"` vào spec; nhánh phải chứa origin/main (`git merge --ff-only origin/main` trong vietneu-main nếu an toàn); `long_output.final_problems(full=True)` cần `ch*/silent.key` khớp manifest (render trên C thì kéo `*.key` về); `python motion/long/publish_long.py <topic> <CH> <ISO UTC> --add-to <playlistId>`. Kiểm lại bằng API: privacy private + publishAt đúng.
11. Sau đăng: retro ngắn, dọn file nặng vào Recycle Bin (memory "Autopublish then recycle").

### Cổng hay chặn ở bước html/render (gom từ Air Canada + Dreyfus)

| Cổng | Cách sửa đúng (không lách) |
|---|---|
| Cảnh ngoài 2,5–9 s | dời `CUTS` theo thời lượng thật (`output/long/<topic>/chNN/timing.json`, segments theo câu), hoặc thêm cảnh mới (tăng số mọi cảnh sau) |
| Phần tử con thứ hai hiện > 1 s sau đầu cảnh (ledger/timeline/file/evidence/map/org/split) | cho phần tử 0 và 1 hiện ở 0,02 và 0,08 của cảnh |
| Tiêu đề thẻ rộng > 872 px | chia dòng `\n` hoặc rút ngắn |
| Ledger > 1128 px một dòng | rút chữ |
| Clip HDR / clip ngắn hơn cảnh + 0,5 s / clip thiếu file | ban clip; clip Flow ngắn thì slow-mo minterpolate |
| Thẻ chương < 2,5 s; date thiếu `groupAt` 3 mốc | dời CUTS / thêm mốc |
| craft `_early_question`: câu hỏi trong 8 dòng hoặc 330 chữ đầu | sửa một dòng mở thành câu hỏi |
| factcheck (số/ngày/TRÍCH DỊCH chưa có trong factcheck.md) | soát thật rồi điền; không dùng `--allow-factcheck` |
| floor.py: < 5.000 âm tiết, < 40 ảnh, < 30 b-roll, < 14 loại cảnh | viết thêm nội dung thật / thêm tư liệu, không hạ ngưỡng |

`build_long.py html` dừng ở chương lỗi đầu tiên với một số cổng (nhịp cảnh); sửa theo hệ thống (helper) thay vì từng cảnh để khỏi chạy lại nhiều vòng.

## 3. Cách chạy việc nặng (quan trọng)

- Claude Code tự giết shell nền khi RAM máy chính < ~23% ("reaper"). **Không chạy render/upload/chép lớn bằng shell nền của phiên.** Chạy tách hẳn bằng WMI:
  ```powershell
  Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{CommandLine="powershell -NoProfile -ExecutionPolicy Bypass -File `"$env:TEMP\lead\run_seq.ps1`" -name <ten> -stepstr `"<args1>;<args2>`""}
  ```
  `run_seq.ps1` chạy tuần tự `.venv\Scripts\python.exe <args>` từ `creator_v2`, ghi `$TEMP\lead\job_<ten>.log`, dừng ở bước lỗi đầu tiên (nội dung script: xem mục 7). Bị reaper giết lệnh chờ: báo chủ kênh, không tự bật lại.
- Một job nặng mỗi lúc trên mỗi máy. Render tuần tự.
- Commit: qua `git worktree` từ origin/main, PR, đọc test trước rồi mới merge (lượt gọi riêng). Không checkout nhánh trong `vietneu-main` (agent khác đang đọc).
- Mọi lệnh `gh` kèm `--repo nguyent0810/vietneu-tts`.

## 4. Máy C (máy render thứ hai)

Chủ kênh 24/11: "tận dụng máy C hết công suất" (chỉ để render; agy trên C vẫn bỏ). Truy cập SSH qua file cấu hình cục bộ (chi tiết trong memory, không ghi vào repo). Mẫu:
- Chép thư mục: `tar -cf - -C <src> . | ssh -F <cfg> <alias máy C> "tar -xf - -C <thư mục dựng trên máy C>/creator_v2/<dst>"`; file lẻ `scp -F <cfg>`.
- Lệnh PowerShell phức tạp: `powershell -NoProfile -OutputFormat Text -EncodedCommand <base64 UTF-16LE>` (dựng bằng `iconv -t UTF-16LE | base64 -w0`). Tạo thư mục bằng `New-Item`, không dùng `|` trong chuỗi ssh thô (cmd sẽ hiểu sai).
- Job trên C: script `<thư mục dựng trên máy C>\run_c_<ten>.ps1` (cùng khuôn run_seq, danh sách bước cố định), khởi chạy tách bằng `Invoke-CimMethod Win32_Process` qua ssh; log `<thư mục dựng trên máy C>\job_<ten>.log`. Mẫu đầy đủ voice → html → sheets → render → final: `run_c_drfull.ps1`.
- Trên C, `motion/hf/assets/long` là junction tới `output/long`. Code trên C chép từ `git show origin/main:<file>` khi có bản sửa mới.
- Không chép credentials, khoá Pexels, phiên Flow/Gemini sang C. Không kill tiến trình lạ trên C. Đĩa C còn ít (~5–6 GB), dọn render cũ sau khi đăng.
- Sau render: kéo `final.mp4` + `ch*/silent.key` + timing về máy chính để describe/thumbnail/publish (upload chỉ từ máy chính).

## 5. Công cụ web / AI

- **Google Flow** (clip): `python -m webauto flow shots --ref <ảnh> --shots shots.txt --out <dir> --duration 5|8 --purpose <topic>`; dòng shots: `ten | prompt | frame=<ảnh>`. 5 s ≈ 15 credit, 8 s ≈ 24. Clip AI dùng làm broll: chép `output/long/<topic>/broll/<id>.mp4` (id dạng 990xxxxx) + `<id>.json` `{"ai_generated": true}` để mô tả tự khai nội dung tổng hợp. Cảnh có nghi lễ quân sự / vũ khí dễ bị từ chối.
- **Grok Bot** (ảnh AI): `scripts/ai_img_request.py` (webhook trong biến môi trường user; không in).
- **Pexels**: `PEXELS_API_KEY` trong biến môi trường user; `motion/long/pexels.py search/get`, `scripts/fetch_broll.py`.
- **Wikimedia**: hay 429/HTML khi tải dồn; nghỉ rồi dùng URL thumb.
- **Browsentic MCP**: điều khiển trình duyệt của chủ kênh (Flow, YouTube Studio) khi cần thao tác tay.
- **Subagent**: viết lời/soát dữ kiện = Sonnet (luôn đặt `model`); tra cứu nhanh = Haiku; Opus chỉ điều phối + duyệt. Brief phải ghi file được ghi, file báo cáo, tiêu chí đạt.

## 6. Làm content cho từng kênh

**CL** (chuyện có thật: tội ác, gián điệp, án oan, nhân vật lịch sử). Trục: một con người + cái giá họ trả. Cold open trong khoảnh khắc căng (thì hiện tại), dừng ở đỉnh, câu hỏi chưa trả lời. 12–16 chương, độ dài theo câu chuyện (Vidocq ~43 phút được duyệt). Thoại phỏng dựng cho người đã mất được phép nếu có nhãn [PD]. Ảnh: Commons + AI phỏng dựng rõ mặt có nhãn. Thumbnail: mặt lớn, ≤ 4 từ. Lịch cũ T3-T5-CN, nay 1/ngày.

**MIM** (công nghệ hỏng: lỗi phần mềm, AI, hệ thống tự động). Kể như điều tra: một đồng hồ đếm (45 phút Knight, 90 ngày Air Canada, 37 giây Ariane), cơ chế kỹ thuật giải thích bằng hình ảnh đời thường, nói rõ "không phải AI" khi đúng vậy. Nguồn gốc: báo cáo điều tra, phán quyết toà, hồ sơ SEC. Giọng Thanh Bình, trích Ngọc Huyền.

**CK** (chứng khoán cho người mới, "Biểu Đồ Biết Nói"). Một nhân vật đại diện người xem (vd. "Hạnh") đi qua quyết định có tiền thật; tiêu đề có số tiền/cái giá (CTR tốt hơn); giải thích thuật ngữ bằng ví dụ; số chính xác lên màn hình, lời đọc số tròn; không khuyến nghị mua bán, không mã cổ phiếu/logo trên hình. Dòng series "chứng khoán cho người mới" trước.

Chung: tiêu đề/cold open/hình mở đầu dẫn bằng bi kịch hoặc nghịch lý; chữ toàn màn hình ≤ 15% thời lượng, ưu tiên hình (pano, camera, clip); mỗi kênh nhạc nền/look khác 3 video gần nhất (`motion/variety.py audit`).

## 7. Phụ lục: run_seq.ps1

```powershell
param([string]$name, [string]$stepstr)
$steps = $stepstr -split ";"
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"
Set-Location "<đường dẫn tới vietneu-main\creator_v2>"
$log = Join-Path $PSScriptRoot "job_$name.log"
"START $(Get-Date -Format s)" | Out-File -Encoding utf8 $log
foreach ($s in $steps) {
  "== $s  $(Get-Date -Format s)" | Out-File -Append -Encoding utf8 $log
  $p = Start-Process -FilePath ".venv\Scripts\python.exe" -ArgumentList $s -NoNewWindow -Wait -PassThru -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
  Get-Content "$log.out","$log.err" -Encoding utf8 | Select-Object -Last 15 | Out-File -Append -Encoding utf8 $log
  "exit $($p.ExitCode)" | Out-File -Append -Encoding utf8 $log
  if ($p.ExitCode -ne 0) { "FAIL" | Out-File -Append -Encoding utf8 $log; exit 1 }
}
"DONE $(Get-Date -Format s)" | Out-File -Append -Encoding utf8 $log
```
Lưu ở `%TEMP%\lead\run_seq.ps1` (thư mục tạm: nếu mất thì tạo lại từ đây).

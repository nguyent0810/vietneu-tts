# Vòng tự động Short VSD (#858)

PO duyệt 16/12/2026: Short VSD chạy 24/7 trên Oracle, không người duyệt từng bài; Lead soát ngẫu nhiên sau một tháng.
Vòng này chỉ làm phần trước render. Render, QA và đăng theo khung giờ vẫn do pipeline sẵn có (`next-render`,
`next-upload`, n8n 30 phút/lần).

```
topics/*.json ──(Lead soạn, PR)──> sổ sqlite: todo
autoloop-step (30 phút/lần, mỗi lượt tối đa 1 đề):
  viết lời: agy (chính) → Claude `claude -p --model sonnet` → Gemini API (dự phòng khi bên trước hết lượt / chưa đăng nhập / quá giờ)
  → lint + luật kênh tất định (lời VÀ mọi chữ trên hình) → soát sự thật độc lập bằng bên KHÁC bên viết (bắt buộc, VSD_REVIEW_REQUIRE_OTHER;
     agy/Claude → gemini_api → cf_llm)
     ├ trước lint: tự sửa tất định chỗ không đổi nghĩa (`spec.autofix`: tên sách quá trần bỏ đuôi từ dấu phẩy · — (, không có dấu thì để lint báo; nhãn mốc /
     │  chú thích quá trần bỏ trống; không đụng lời đọc), log `autofix`
     └ trượt bất kỳ cổng nào: viết lại với lỗi gộp (không lặp) của mọi bản trước, tối đa VSD_MAX_REWRITES lần (mặc định 2 → 3 bản, trần 4);
        bản cuối chỉ còn 1–2 lỗi thì thêm đúng một lần; vẫn trượt → failed + lý do
  → ảnh từng cảnh: kho → Commons (file chỉ định, rồi tìm theo commons_query) → Cloudflare FLUX khi còn neuron
       → không còn nguồn đạt: cảnh dựng bằng HyperFrames không cần ảnh (thẻ chữ từ chính câu đọc đã soát)
  → spec studio + đóng gói SEO → luật đa dạng của studio trên bản dựng cuối → check_layout.sh → queue/ready/al_<id>.json
pipeline: ready → render + QA → đăng hẹn giờ khung trống → uploaded.json
autoloop-step lượt sau: thấy al_<id> trong uploaded.json → done + video_id; pipeline failed → failed + lý do của pipeline
```

## Các cổng (một bài chỉ vào hàng đợi khi qua hết)

| Cổng | Ở đâu | Trượt thì |
|---|---|---|
| Hình dạng bản lời, 8–16 câu, câu ≤ 32 từ, câu 1 ≤ 22 từ (trần ở `auto/rules.py`, lời giao viết đọc cùng chỗ), phẩy cuối câu, rò markup (`audio_script_rules`) | `auto/spec.py: draft_lint` | viết lại |
| Đa dạng cảnh của studio (≥ 3 khung, khung/trục liền kề, ≤ 1 cơ chế tròn) trên đúng dãy thiết bị sẽ dựng (cảnh 0 theo thẻ chữ của đề), ≥ 3 câu có ảnh. Khung/trục liền kề do bộ dựng tự gỡ (`rotation.untangle`: đổi cảnh sang thiết bị chở cùng chữ, vd stamp ngay trước close → window/source_card), chỉ phần không gỡ được mới về người viết | `draft_lint` + `studio.variety`; kiểm lại trên spec cuối (`spec_variety`) | viết lại |
| SEO #854: tiêu đề ≤ 60 ký tự chứa nguyên một cụm từ khoá; 150 ký tự đầu mô tả có từ khoá; cổng quảng cáo `seo_check.ad_lint` | `draft_lint` | viết lại |
| Luật kênh trên MỌI chữ người xem nghe/thấy (lời, tiêu đề, mô tả, thẻ mở, chữ trên từng cảnh, dòng chân, câu kết): năm ≥ 1858, cụm lãnh thổ tranh chấp / miệt thị vùng miền, số không có trong dữ kiện; chữ trùng ≥ 2 cụm hai từ của dữ kiện `tuong_truyen` phải có "tương truyền" (tiêu đề/mô tả/dòng chân: ngay trong chính chữ đó); thẻ `quote` phải là nguyên văn trong một dữ kiện; nguồn trên thẻ `quote`/`source` phải là tên một nguồn của đề | `auto/rules.py` | viết lại (không tốn lượt soát) |
| Số liệu sử: số chỉ có trong dữ kiện `so_lieu` của FILE ĐỀ (không dựa vào `facts` bên viết tự khai) → câu đang đọc phải có "sử chép" / "<sách> chép" ("cá chép" không tính); không đặt ở tiêu đề, dòng chân | `rules.py` | viết lại |
| Giai thoại: câu (hoặc chữ trên hình của câu) chứa ≥ 2 cụm hai chữ đặc trưng của dữ kiện `tuong_truyen` → câu đọc phải có "tương truyền"; thêm kiểm theo `facts` khai | `rules.py` | viết lại |
| Soát sự thật độc lập: người soát chỉ nhận dữ kiện + nguồn + năm + mô tả khung 0 (không nhận `title_hint`/`angle`), đối chiếu từng câu và từng chữ trên hình | bên khác bên viết (`review_prompt`) | viết lại |
| Ảnh: cạnh ngắn ≥ 640, khung 0 không tối (luma ≥ 50), dải đen cắt bỏ (còn ≥ 55% hình; ảnh đen hoàn toàn bị loại) | `auto/media.py: qa_image` | nguồn kế |
| Ảnh vẽ: không chữ/logo, không đồ hiện đại, người Việt/Đông Á cổ, không biểu tượng tôn giáo khác, không ghép khung. Ảnh tìm tự động trên Commons: đúng thứ cần minh hoạ, không tôn giáo khác, không chữ hiện đại chèn thêm | lượt soát ảnh (`image_prompt`, ảnh chép vào thư mục tạm) | ảnh vẽ bị loại: vẽ lại tối đa 2 lần nữa, prompt nối vế phủ định theo loại lỗi (chữ / tay-mặt / đồ hiện đại-tôn giáo, khác thì cả ba; log `image_redraw`), hết neuron thì thôi; còn lại: nguồn kế; không bên nào soát được thì không dùng ảnh đó |
| Bố cục: `check_layout.sh` (hyperframes check layout + contrast) | `loop.layout_check` | viết lại (rút chữ) |
| Render QA, thời lượng 15–90 s, 1080x1920 + tiếng, cổng quảng cáo khi đăng | pipeline sẵn có | pipeline failed → đề failed |

## Nhà cung cấp lời: agy chính, Claude dự phòng, Gemini API + Cloudflare làm bên soát thứ ba

- Thứ tự `VSD_LLM_PROVIDERS=agy,claude,gemini_api,cf_llm` (mặc định). Mỗi lượt kiểm trước khi lấy đề, không gọi mô hình:
  agy bằng `agy login --status`, Claude bằng có binary (`CLAUDE_BIN`) + token, `gemini_api` bằng có `GEMINI_API_KEY` trong
  `~/.config/vsd/gemini.env`, `cf_llm` bằng có khoá Cloudflare + còn neuron hôm nay. Bên đang nghỉ coi như không dùng được.
- Vai: agy, Claude, `gemini_api` viết + soát + soát ảnh. `cf_llm` (Workers AI `VSD_CF_LLM_MODEL`, mặc định
  `@cf/meta/llama-3.3-70b-instruct-fp8-fast`) CHỈ soát lời (`VSD_CF_LLM_ROLE=review`, tiếng Việt kém hơn nên không viết),
  KHÔNG soát ảnh trừ khi model nhìn được ảnh và đặt `VSD_CF_LLM_VISION=1`. Neuron của `cf_llm` (theo `usage`, ước lượng
  `VSD_CF_LLM_NEURONS_PER_CALL` khi thiếu) tính vào cùng trần ngày `VSD_CF_DAILY_NEURONS` với ảnh (`cf_usage.json`, mục `llm`).
- `gemini_api`: Google Gemini API (AI Studio, free tier) qua HTTPS `generativelanguage.googleapis.com`, model
  `VSD_GEMINI_MODEL` (mặc định `gemini-2.5-flash`), structured output JSON theo schema (`responseSchema`). Khoá gửi bằng
  header, không nằm trong URL; lỗi chỉ ghi mã HTTP. Soát ảnh: ảnh gửi inline base64, thu nhỏ ≤ 1024px.
- **Hết hạn mức → nghỉ tới đúng giờ reset bên đó báo + 5 phút** (sự cố 16/12: agy báo "Individual quota reached … Resets in
  153h45m" mà vòng chỉ nghỉ 2 giờ, mỗi lần agy "hồi" lại lấy đề, Claude viết lại rồi hoãn vì không ai soát, đốt hạn mức
  Claude ~6 ngày). Đọc được: agy "Resets in XhYmZs", Claude "resets at <giờ>" / "resets 3pm (TZ)", HTTP `Retry-After`, Gemini
  `retryDelay` (hết lượt ngày `PerDay` → 00:00 giờ Thái Bình Dương), Cloudflare hết neuron → 00:00 UTC. Trần 14 ngày. Không
  đọc được giờ reset → `VSD_AGY_QUOTA_COOLDOWN_MIN` / `VSD_CLAUDE_QUOTA_COOLDOWN_MIN` / `VSD_API_QUOTA_COOLDOWN_MIN`. Chưa
  đăng nhập, quá giờ, trả lời hỏng → nghỉ `VSD_AGY_ERROR_COOLDOWN_MIN`. Giờ nghỉ của từng bên: `autoloop-status` → `cooldowns`.
- Soát sự thật BẮT BUỘC bởi bên KHÁC bên viết khi `VSD_REVIEW_REQUIRE_OTHER=1` (MẶC ĐỊNH, quyết định của Lead 16/12).
  Thứ tự soát: agy/Claude (bên còn lại) → `gemini_api` → `cf_llm`. Ví dụ agy đang nghỉ: Claude viết, `gemini_api` soát;
  agy + Claude cùng nghỉ: `gemini_api` viết, `cf_llm` soát. Không có cặp (một bên viết được + một bên KHÁC soát được) thì lượt
  trả `deferred` TRƯỚC khi lấy đề, log ghi "cần nhà cung cấp thứ hai (…) để soát"; giữa lượt cũng không cho một bên viết nếu
  sau đó không còn bên khác soát (không đốt hạn mức vô ích). Bên soát hỏng giữa lượt thì đề về `todo`, không đăng, KHÔNG
  tính lần hoãn. Đặt `VSD_REVIEW_REQUIRE_OTHER=0` mới cho soát bằng chính bên viết (log ghi `same_provider`).
- Soát ảnh chỉ bằng bên nhìn được ảnh; không bên nào soát được thì như cũ: không dùng ảnh chưa soát (rơi xuống nguồn kế /
  cảnh không ảnh).
- Sổ ghi bên viết và bên soát của từng đề (cột `writer`, `reviewer`; `autoloop-status`; `packaging.writer/reviewer` trong spec;
  `_writer/_reviewer` trong `work/<id>/review<n>.json`).
- Claude chạy: `claude -p <prompt> --model sonnet --output-format json --json-schema <schema> --no-session-persistence
  --tools Read --permission-mode dontAsk` trong thư mục tạm NGOÀI repo, stdin `/dev/null`, timeout `VSD_CLAUDE_TIMEOUT_S`.
  Token `CLAUDE_CODE_OAUTH_TOKEN` đọc từ `/home/ubuntu/.config/vsd/claude.env`, chỉ đưa vào môi trường tiến trình con.
- Mọi bên đều hết lượt: đề về `todo`, KHÔNG tính vào số lần hoãn của đề.

## Ảnh: không bao giờ dừng đề vì ảnh (PO 16/12)

Mỗi cảnh ảnh đi chuỗi: kho (`library_tag`) → Commons file chỉ định (`commons`) → tìm trên Commons (`commons_query`,
PD/CC0/CC BY(-SA), ghi công vào mô tả) → Cloudflare (`draw`) khi còn neuron và có khoá → cảnh HyperFrames không ảnh.
Cảnh không ảnh chỉ dùng chữ đã qua cổng: cụm in đậm của câu đọc + chú thích ảnh, trên `stamp` / `window` / `source_card`
(thẻ nguồn ghi tên sách của dữ kiện câu đó), chọn thiết bị không phạm luật đa dạng với cảnh liền kề. Khung 0 không có ảnh
đạt thì mượn ảnh đạt đầu tiên của đề, không có nữa thì dùng nền giấy dó dựng tất định (`media.paper_texture`, không chữ,
không người): khung 0 luôn cần nền ảnh (cổng 3 giây đầu của studio cảnh báo cảnh mở chữ trần). Mượn ảnh, hoặc nền giấy mà câu 1 chỉ
vào hình (“này”, “đây là”, “bức ảnh”…, `loop._POINTS`), thì câu 1 và chữ thẻ mở được viết lại một lần theo đúng thứ sẽ hiện ở khung 0 rồi soát lại từ đầu
(`loop._refit_hook`, không trừ vào số lần viết lại).

Hết neuron Cloudflare mà đề chưa đủ ảnh (khung 0 có ảnh riêng + 2 hình trong thân): đề về `todo`, chờ 00:00 UTC, không tính lần
hoãn; các đề có nguồn ảnh không cần vẽ được lấy trước. Mọi đề còn lại đều phải chờ thì lượt trả `throttled` (`autoloop-status`:
`waiting_images`). Lead sửa đề đang chờ (thêm file Commons) thì đề được xét lại ngay. Ngoại lệ: video đã hẹn giờ còn dưới 2 ngày
(2 × số khung/ngày) thì vẫn ra bài bằng cảnh không ảnh để không trống lịch. Thiếu khoá Cloudflare không làm hoãn đề. Spec ghi `packaging.images` (nguồn từng ảnh) và
`packaging.fallback_scenes` (câu dựng không ảnh). Chỉ ghi công và nhãn AI cho ảnh thật sự nằm trong spec.

Chú thích ảnh phải là tên của đúng thứ trong ảnh: lượt soát lời nhận mô tả ảnh đang chiếu của từng cảnh. Sau lượt soát, `spec.build`
tự bỏ chú thích khi ảnh lấy từ nguồn kế (không phải nguồn đầu tiên đề khai) hoặc khi hình là bản đồ/sơ đồ (`spec.note_fits`). Bài mở
không thẻ mà câu 2 cũng là ảnh thì tự mở bằng thẻ chữ (`spec.needs_card`), khỏi trùng chuyển động máy quay.

Sổ neuron Cloudflare theo ngày UTC: `pipelines/vsd/autoloop/cf_usage.json`; trần `VSD_CF_DAILY_NEURONS` (mặc định 8000 <
10.000 free), mỗi ảnh tính `VSD_CF_NEURONS_PER_IMAGE` (200). Gặp HTTP 429 cũng đánh dấu hết ngày.

## Xoay khuôn giữa các bài (16/12)

Trước đây mọi bài chỉ có 2 bộ cố định (thẻ: `son-mai` + Mystic Force; không thẻ: `dossier` + Asian Drums), tức 5 Short/ngày
cùng nhạc, cùng màu (chính sách Spam của YouTube nêu đích danh "cùng nhạc nền trên nhiều video"). Giờ `spec.build` đọc 6 spec
VSD gần nhất trong `queue/{ready,rendering,rendered,uploading,uploaded}/` (theo mtime, `spec.recent_specs`) rồi:

- Theme: có thẻ mở → `son-mai` / `archive`; không thẻ → `dossier` / `blueprint` (`spec.THEMES`, cả bốn đã dựng VSD dọc).
  Chọn cái ít dùng nhất trong 6 bài; hoà thì cái dùng lâu hơn, rồi tất định theo mã bài. Mọi spec vẫn qua `check_layout.sh`
  trước khi vào hàng đợi, nên theme lệch khổ dọc / chữ Việt bị chặn ở đó.
- Nhạc: ít dùng nhất trong `hf_music.SHORT_POOL["vsd"]` (chỉ bài có tên gốc trong `hf_music.TITLES`) so với 6 bài, cùng luật
  hoà. Bài đã chọn ghi vào `audio.bgm` (cùng `audio.pool = "vsd"`) để dòng `Nhạc: <tên> — Kevin MacLeod ...` trong
  `packaging.sources` (pipeline đưa vào mô tả khi đăng) khớp đúng bài studio trộn.
- Cảnh mở: dấu mở bài = nhóm kicker (SỬ/ĐỊA/VĂN) + thứ tự 3 thiết bị đầu. Trùng y hệt một trong 3 bài gần nhất thì đổi cảnh 1
  sang cảnh không ảnh khác (`stamp` / `window` / `source_card` dựng từ chữ đã qua cổng) không va khung/trục với cảnh 0, 2 và
  giữ `variety_warnings`; không có ứng viên thì giữ nguyên và ghi lý do.

Lựa chọn ghi ở `look_rotation` của spec (`theme`, `bgm`, `music`, `theme_why`, `bgm_why`, `window`, `opening`) và dòng log
`look` (`ok` / `swapped`) trong `vsd_autoloop.jsonl`.

## Lỗi tạm và giới hạn

check_layout hỏng hạ tầng → đề về `todo`, vòng nghỉ `VSD_AGY_ERROR_COOLDOWN_MIN`. Trình duyệt của check chọn ở
`pipelines/vsd/browser.py` (`HYPERFRAMES_BROWSER_PATH` → Chromium Playwright → `/usr/bin/chromium`; snap chromium chết dưới
`NoNewPrivileges`). Mỗi bước thử khởi trình duyệt TRƯỚC khi lấy đề (cache 10 phút): hỏng thì `deferred`, không gọi LLM.
`RUNTIME_FAIL` (check không mở được trình duyệt / không đo mốc nào) hoãn đề không tính lần; `LINT_FAIL` là lỗi nội dung,
viết lại như `ERR`. Hỏng trình duyệt 3 lần liên tiếp → mở/bình luận issue nhãn `vsd-browser-check` (một lần tới khi
check đo lại được). Lỗi code/hạ tầng khác → đề về `todo`;
một đề bị hoãn (có tính) `VSD_AUTOLOOP_MAX_DEFERS` lần thì thành failed. Lượt bị ngắt giữa chừng (máy tắt, systemd giết vì
quá `TimeoutStartSec`) được xử lý ở lượt sau: mục `al_<id>` đã nằm trong hàng đợi sống → `queued`; đã có trong
`uploaded.json` hoặc `queue/uploaded/` → `done`; còn lại về `todo`, KHÔNG tính lần hoãn. `TimeoutStartSec=6h` của unit phủ
trường hợp thường (4 lượt lời + 8 lượt soát ảnh, mỗi lượt tới 2 bên × 10 phút, cộng 2 × check_layout 25 phút); quá giờ thì
lượt sau tự phục hồi như trên.

Khung đăng: `VSD_PUBLISH_SLOTS_UTC` của autoloop (file `autoloop.env`) PHẢI trùng env của n8n/pipeline đăng (hiện
`23:30,04:30,08:00,11:00,13:30`); số khung quyết định trần hàng đợi. Thư mục spec cố định
`output/cl_staging/vsd/specs/` (đúng chỗ `check_layout.sh` đọc), không đổi qua env.

Không chạy trước lịch quá xa: số mục trong `queue/{ready,rendering,rendered,uploading}` cộng số video đã hẹn giờ trong tương
lai (`uploaded.json`) đạt `VSD_AUTOLOOP_MAX_DAYS_AHEAD` × số khung/ngày (mặc định 4 × 5 = 20: vòng này chỉ làm dự phòng, lịch chính là bài explainer) thì lượt trả `throttled`.

## File chủ đề

`pipelines/vsd/topics/<đợt>.json`, schema `topics/schema.json`, ví dụ 3 đề ở `topics/examples/vidu_3_de.json` (thư mục
`examples/` không được nạp). Mỗi đề: `id`, `lane` (su/dia/van), `era_year` (< 1858), `title_hint`, `angle` (chỉ định hướng
cho bên viết, không phải dữ kiện), `facts` (≥ 5, mỗi dòng có `id`, `text`, `kind` = su_lieu | so_lieu | tuong_truyen,
`source`), `sources` (tên sách + quyển/đoạn), `visuals.hook` (khung 0) + `visuals.items` (≥ 3 hình, `key` không bắt đầu
bằng `_`; nguồn: `library_tag` / `commons` "File:…" / `commons_query` / `draw` prompt tiếng Anh ngắn, một chủ thể),
`seo_keywords` (≥ 2 cụm người xem gõ).

Viết dữ kiện cho chặt: bên viết chỉ được dùng đúng những dòng này, và mọi con số trong lời và trên hình phải xuất hiện trong
dữ kiện hay nguồn. Dữ kiện càng cụ thể (tên, năm, nơi, một chi tiết lật) thì bài càng hay; dữ kiện mơ hồ thì người soát sẽ
đánh trượt. Nên có `commons_query` cho khung 0 để khi kho trống vẫn có ảnh thật.

Nạp đợt mới (máy Mac, việc hằng ngày khi có issue `vsd-topics-low`):
1. Soạn file, kiểm: `.venv/bin/python -m pipelines.vsd autoloop-validate pipelines/vsd/topics/<đợt>.json` (exit 0 = đạt).
2. PR thêm file vào `pipelines/vsd/topics/`, merge, đóng issue `vsd-topics-low`.
3. Oracle `git pull` (cách đang dùng cho pipeline); lượt kế tự nạp đề mới thành todo. Sửa một đề còn `todo` thì lượt kế
   cập nhật dữ liệu; đề đã chạy thì không bị đổi.

Đề failed (kể cả failed ở pipeline render/đăng): đọc lý do trong `autoloop-status`, sửa dữ kiện trong file (PR) nếu cần,
rồi `python -m pipelines.vsd autoloop-retry <id>`. Pipeline hỏng ở bước `upload` (`.log.json` có `"step": "upload"`; video
có thể đã lên YouTube) thì retry từ chối; kiểm Studio trước rồi mới chạy `autoloop-retry --force <id>`. Retry chuyển mục cũ `queue/failed/al_<id>.json` (+ `.log.json`) sang
`queue/failed_retried/` (không xoá) để lượt sau không bị chặn trùng và không bị đánh failed lại.

## Cài đặt trên Oracle (một lần)

### agy bản Linux

Có bản Linux arm64 chính thức (tra 16/12/2026): `https://antigravity.google/cli/install.sh` nhận `uname -m` = `aarch64`
→ gói `linux_arm64` (có cả `linux_arm64_musl`); trang tải ghi "Linux (x64 and ARM64)", yêu cầu glibc ≥ 2.28. Lead đã cài
16/12 tại `/home/ubuntu/.local/bin/agy`, bản 1.5.31 (giống Mac).

```bash
curl -fsSL https://antigravity.google/cli/install.sh | bash      # đã làm 16/12
/home/ubuntu/.local/bin/agy login --no-browser                   # PO làm một lần: mở URL trên máy mình, dán mã về
/home/ubuntu/.local/bin/agy login --status; echo $?              # 0 = đã đăng nhập
```

Dịch vụ không có `~/.local/bin` trong PATH: luôn đặt `AGY_BIN=/home/ubuntu/.local/bin/agy` trong file cấu hình. Phiên đăng
nhập lưu ở keyring của máy (Linux Secret Service). Nếu Oracle không có keyring mà `login --status` cứ trả 1 sau khi đăng
nhập, Claude vẫn gánh cả viết lẫn soát; phương án thêm cho agy: chạy bằng khoá Gemini API free (`{"modelProvider": "gemini"}`
trong `~/.gemini/antigravity-cli/settings.json` + `GEMINI_API_KEY` trong môi trường dịch vụ, file 600, không vào repo).

**Bẫy 16/12:** dưới systemd agy báo `not signed in` dù trong SSH vẫn chạy: máy chủ không có keyring, agy chỉ đọc
file token `~/.gemini/antigravity-cli/antigravity-oauth-token-unified` khi có biến `SSH_CONNECTION`. Service đã đặt
biến giả này; chạy tay ngoài SSH (cron, n8n) cũng phải đặt.

### Claude Code CLI (dự phòng)

Lead đã cài bản chính thức tại `/home/ubuntu/.local/bin/claude` (2.1.348). Đặt `CLAUDE_BIN=/home/ubuntu/.local/bin/claude`
trong file cấu hình. Token dài hạn (`claude setup-token`) ghi vào `/home/ubuntu/.config/vsd/claude.env`:
`CLAUDE_CODE_OAUTH_TOKEN=…`, quyền 600.

### Gemini API (bên soát thứ ba, viết dự phòng)

PO tạo khoá ở AI Studio (free tier) rồi chạy trên Mac `bash output/cl_staging/infra/oracle_vsd_setup.sh gemini`: script hỏi
khoá bằng `read -rs` (không hiện), ghi `/home/ubuntu/.config/vsd/gemini.env` (`GEMINI_API_KEY=…`, quyền 600) qua stdin của
ssh, gọi thử một lần và chỉ in "OK" / mã HTTP. Không in IP, không in khoá. `cf_llm` dùng lại `cf_ai.env` sẵn có.

### File trên máy (không vào repo)

| File | Nội dung | Quyền |
|---|---|---|
| `/home/ubuntu/.config/vsd/autoloop.env` | cấu hình (mẫu: `deploy/oracle/vsd-autoloop.env.example`), có `AGY_BIN`, `CLAUDE_BIN` | 600 |
| `/home/ubuntu/.config/vsd/claude.env` | `CLAUDE_CODE_OAUTH_TOKEN=…` | 600 |
| `/home/ubuntu/.config/vsd/gemini.env` | `GEMINI_API_KEY=…` (AI Studio, free tier) | 600 |
| `/home/ubuntu/.config/vsd/cf_ai.env` | `CF_ACCOUNT_ID=…`, `CF_AI_TOKEN=…` (token mẫu "Workers AI" của tài khoản Cloudflare riêng cho Oracle) | 600 |
| `/home/ubuntu/.config/vsd/gh_issue.env` | `VSD_GH_TOKEN=…` (PAT fine-grained, chỉ repo vietneu-tts, Issues: Read and write) | 600 |

Python tự đọc các file khoá, không `source`, không in giá trị. Thiếu khoá Cloudflare: cảnh cần ảnh vẽ đi tiếp xuống cảnh
không ảnh (và không có `cf_llm`). Thiếu token GitHub: log `notify no_token`, vòng vẫn chạy. Thiếu token Claude / khoá
Gemini: bên đó coi như không dùng được.

### Lịch chạy

Khuyên dùng systemd timer riêng (bước có thể dài 30–60 phút vì lời + check_layout, không nên chen vào chuỗi n8n
render → upload):

```bash
sudo cp deploy/oracle/vsd-autoloop.service deploy/oracle/vsd-autoloop.timer /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now vsd-autoloop.timer
systemctl list-timers vsd-autoloop.timer; journalctl -u vsd-autoloop.service -n 50
```

Muốn dùng n8n thì thêm một chuỗi riêng (Schedule 30 phút → Execute Command):
`set -a; . /home/ubuntu/.config/vsd/autoloop.env; set +a; cd ~/vietneu-tts && .venv/bin/python -m pipelines.vsd autoloop-step`.
Bước tự khoá: hai lượt chồng nhau thì lượt sau trả `busy`.

Kết quả mỗi lượt là một dòng JSON trên stdout: `{"code": ok|no_work|deferred|throttled|busy|item_failed|system_error, ...}`.
Mã thoát 0 trừ `system_error` (1).

## Xem trạng thái

```bash
.venv/bin/python -m pipelines.vsd autoloop-status     # số đề, hàng đợi/trần, nghỉ của agy/claude/layout, neuron hôm nay, bên viết/soát, 10 đề failed
tail -n 30 pipelines/vsd/logs/vsd_autoloop.jsonl      # claim, llm switch/same_provider, check pass/fail, media no_image/image_rejected/image_redraw/fallback_scenes, look, layout, queued, defer, notify
.venv/bin/python -m pipelines.vsd status              # hàng đợi render/đăng (pipeline cũ)
```

Hồ sơ từng đề để Lead soát ngẫu nhiên: `pipelines/vsd/autoloop/work/<id>/` (`draft1.json`, `review1.json` hoặc
`check1.json`, `draft2.json`…, `spec<n>.json`). Spec đã xếp hàng: `output/cl_staging/vsd/specs/al_<id>.json`; ảnh:
`output/cl_staging/vsd/autoloop/img/<id>/` (khung 0 là `__hook__.jpg`). Mỗi spec mang `packaging.topic_id`, `lot`,
`writer`, `reviewer`, `images`, `fallback_scenes`, `ab = VSD-AL-card|nocard` (thẻ chữ khung 0 xen kẽ theo id).

## Mã nguồn

`pipelines/vsd/auto/`: `config.py` (biến môi trường), `topics.py` (kiểm file + sổ sqlite), `rules.py` (luật kênh tất
định trên mọi chữ), `agy.py` (gọi agy + prompt; prompt = vai trò + khối gói Short #852 + hồ sơ `docs/script/profiles/vsd.md`
+ luật kênh + dữ kiện đề + khối gói đóng gói #854), `llm.py` (agy → Claude, chọn bên soát), `media.py`, `spec.py`
(+ cảnh không ảnh), `notify.py`, `loop.py`. Test: `tests/test_vsd_autoloop.py` (giả lập agy, Claude, Cloudflare, Commons,
GitHub, check_layout; không gọi mạng).

## Xoay cách kể + kho thiết bị + cổng trùng dãy cảnh (16/12, `auto/rotation.py`)

PO: "timeline dùng chung một loại". Gốc là cách kể, nên:

- Cách kể (`rotation.CACH_KE`, 6 cách: khoảnh khắc, ba chi tiết, xưa–nay, giải mã một chữ, hành trình bản đồ, nghịch lý),
  mỗi cách một khuôn nhịp + loại cảnh ưu tiên. `loop.produce` chọn cách ít dùng nhất trong 6 bài gần nhất, đưa vào
  `agy.write_prompt` như GỢI Ý ngắn kèm ví dụ (không phải luật). Ghi `look_rotation.cach_ke`.
- Kho thiết bị (`rotation.POOL`, 13 thiết bị studio): `rotation.alternatives` đổi một cảnh sang thiết bị/tham số khác chở
  ĐÚNG chữ đã có (time_spine ↔ ledger / list_build, stamp ↔ window, count_ring → window, split → list_build,
  source_card có/không dấu, quote rise/karaoke, hook_slam → hook_poster khi đề có năm, biến thể pan_tour/hook_slam).
  `rotation.rotate` chọn cái ít dùng nhất trong 6 bài (trừ điểm ưu tiên của cách kể), không thêm cảnh báo đa dạng.
- Cổng trùng (`rotation.gate`): so dãy `thiết bị[:biến thể]` với 6 bài (difflib ratio); > 0,6 thì xếp lại từng cảnh.
  Ghi `look_rotation.devices` (`seq`, `sim_before`, `sim_max`, `sim_with`, `reshuffled`, `ok`) và log `rotate`.
- Biến thể mới chỉ ở chỗ đo thấy lặp: `pan_tour` (`frame` khung tranh treo, `split` ảnh trên + chú thích lớn dưới) và
  `hook_slam` (`fullbleed` ảnh tràn + thẻ chữ đè, `frame` ảnh trên + chữ dưới); `studio.VARIANTS`, `devices/variants.js`.
  Cảnh không có `variant` = kiểu cũ.
- Lô viết tay (`tools/build_lo6_specs.py`) cũng qua `rotate_all` (theo thứ tự đăng, `--no-rotate` = như cũ); lời đã viết
  nên chỉ mượn bộ ưu tiên của một cách kể (`look_rotation.khuon`).
- Nhìn/nghe (`rotation.pick_look` + `apply_look`, chỉ đổi tham số sẵn có): bộ SFX cue (`SFX_SETS`: trống trận, giấy cổ, chuông
  chùa, mõ gỗ; gain giữ nguyên), kiểu máy quay ảnh pan_tour (`MOTION_SETS` trên stops x/y/z: đẩy vào, kéo ra, lia, nâng),
  bộ chuyển cảnh (`SEAM_SETS` của core.js: blur / curve-side-hard / zoom-blur-inv). Số bộ mỗi loại khác nhau để chu kỳ lệch
  nhau. Ghi `look_rotation.sfx_set|image_motion|seam_set`; cổng trùng so `full_seq` = 5 yếu tố nhìn/nghe + dãy cảnh.

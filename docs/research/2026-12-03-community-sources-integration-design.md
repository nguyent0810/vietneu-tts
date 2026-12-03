# Thiết kế: nối thêm nguồn cộng đồng vào đạo diễn Long BUD/FS (03/12/2026)

**Trạng thái (03/12):** PR 1 (ảnh tĩnh cộng đồng, mục 8) đã merge (#622). PR 2 (video cộng đồng, bằng chứng tới mô tả,
trần chờ duyệt) đã implement ở nhánh `feat/community-video`. Còn chờ PO: câu hỏi 1 (`CAPS_SET`) và câu hỏi 2 (Coverr).
Lệch so với thiết kế ở PR 2: (g) bộ `current` của `_CAPS` KHÔNG thêm khoá `stock_video_per_source` (thiếu = không chặn),
để `caps` ghi vào shotlist mới và golden hồi quy y như trước; (h) `stock_sidecar` chỉ ghi `provider` khi nhà khác Pexels
(`.stock.json` của bài render lại không đổi byte nào; `visual_ledger` đọc thiếu = pexels); (i) `visual_ledger.pexels_ids`
chỉ còn id Pexels (trước đó lẫn id của dòng `.stock.json` mọi nhà; test PR 1 sửa theo); (j) khi mọi nhà sống đều đã đủ
`per_source_cap`, `prepare` thử nhà dưới trần trước rồi nhà đã đủ trần (cảnh báo) thay vì dừng render (trần mềm); Pexels
trong chế độ xoay cũng bọc `guard("pexels:shared")`; HTTPError không phân loại (404 một file CDN) bỏ ứng viên/sang nhà kế;
plan có `stock_order` mà mọi nhà chết/hết clip thì KHÔNG dừng render: hạ beat xuống ảnh Pexels cùng query, rồi reuse ảnh AI
của bài (khung cắt `REUSE_CROPS["estab"]`, `stock_fallback` ghi vào spec), chốt cuối bỏ media câu đó, in "!! STOCK"; plan cũ
vẫn dừng như origin/main; cache tìm của `hf_stockvideo` chỉ ghi trường đã chuẩn hoá, URL bỏ query string (token Coverr),
lúc tải lấy URL mới qua `GET /videos/<id>?urls=true`; bản gọn của mô tả ghi thêm mã từng clip stock; (k) catalog Lumière thêm bản quét 640×480 "Moulin à homme pour l'arrosage des
rizières (1898)" (cùng phim với bản 1440×1080 dính `risk`), năm của "On board of the Tonkin" để `null` (chưa kiểm);
(l) `library/licences/pexels.md` là bản tóm tắt (hai bản nghiên cứu chưa chép nguyên văn trang Pexels); (m) skill
`long-packaging` không sửa (chưa có mục ghi công), mẫu khối mới nằm trong skill `long-video`; (n) Pixabay ngày 03/12
chiều đã gọi được từ máy Lead (smoke: 30 ứng viên, 1 clip cắt 1920×1080), Cloudflare chỉ chặn từng lúc — `guard` vẫn xử lý.
Lệch so với thiết kế ở PR 1: (a) `env_key` giữ luật **file `.env` thắng biến môi trường** (như `load_keys` từ #619), không
phải ngược lại như test mục 7 ghi; (b) phạm vi ColBase theo câu hỏi 3 được ép bằng `JPS_SCOPE` (FS: INSERT/SYMBOL chỉ theo
chủ đề; BUD: CHAR/SYMBOL; BUD cổ: chỉ ガンダーラ/仏塔), nên `PUBLIC_QUERIES_JA` bỏ mục BUD INSERT/BREATH và 仏伝 của BUD cổ;
(c) chưa thêm dòng registry clip (pexels/pixabay/coverr) và `CAPS_SET`, `PUBLIC_CATALOGS = ()` (để PR 2); (d) `_has` của
thư viện chặn chỉ so chuỗi con cho mục chữ Hán/Kana (chữ Việt có dấu vẫn so theo từ); (e) `hf_museum._get` thử lại bằng
certifi khi lỗi chứng chỉ (ColBase dùng gốc SECOM ECC mà kho CA của Python macOS thiếu); (f) catalog cũ
`DATA/public_catalog.json` vẫn chép `title`/`year` vào plan như trước, chỉ catalog trong repo mới bỏ các khoá phụ.

**PR 3 (04/12, nhánh `feat/dpla-upscale`, PO duyệt):** (o) DPLA là nguồn ảnh tĩnh thứ 10 trong `hf_extmedia` (kind `ext`,
ref `dpla:<id>`, khoá `DPLA_KEY`): luôn `rightsCategory="Unlimited Re-Use"` + danh sách trắng `DPLA_RIGHTS` (PDM, CC0, CC BY,
CC BY-SA, NoC-US -> họ `pd` trong `hf_evidence.licence`), lọc chiến tranh `ARCHIVE_REJECT_TERMS`, ảnh lớn nhất trong các URL
ứng viên (`dpla_candidates`: IIIF manifest, `isShownBy`, mẫu ContentDM/IIIF/ids.si.edu/Islandora/NYPL), UA riêng không "&"
(tường lửa ids.si.edu); (p) phóng to 2× `hf_upscale.py` (Real-ESRGAN x2plus qua `spandrel`, MPS, trọng số ghim sha256 ở
`chunks_cache/models/`): ảnh cạnh dài [800, 1600) ở vai không mặt người, plan ghi `"upscale": "2x"`, bridge dùng bản phóng
và thêm `edits` vào bằng chứng, mô tả BY/BY-SA ghi "đã phóng to"; AIC vào thứ tự nguồn chỉ khi phóng được
(`PUBLIC_UPSCALE_ONLY_SOURCES`); (q) Open Beelden (`hf_openbeelden.py`, ref `ob:<số>` trong `hf_pdvideo`): chỉ mục OAI-PMH
cục bộ, bỏ EUscreen/NC/ND/chiến tranh, làn pdvideo fs/bud ≤ 10 s (`PDVIDEO_SOURCES`), file chọn bằng ffprobe (mp4 "hd" có khi
404/moov cuối); (r) `PROVIDER_DENY` chặn Science Museum Group ở Openverse/Europeana/DPLA/Commons; (s) `PUBLIC_THEMES` nhận
nhiều từ (JA/EN) và nguồn ưu tiên (la bàn -> Wellcome). Sửa sau review: bản phóng tạo lúc `fill` là asset (cache theo sha256 cạnh ảnh gốc),
render không cần mô hình, thiếu bản phóng -> HyperFramesError; trọng số chỉ tải bằng `upscale_still.py --fetch-weights`;
chỉ mục Open Beelden thiếu/cũ -> `fill` thu tiếp tối đa `OPENBEELDEN_PAGES_PER_RUN` trang, bản ghi cũ hơn 7 ngày kiểm lại
GetRecord trước khi cắt.

Người implement đọc kèm:

- `docs/research/2026-12-02-director-rebalance-design.md` (PR #617, khung cân lại nguồn).
- `docs/research/2026-12-03-community-sources-stills.md` và `…-motion.md` (số đo yield, giấy phép).

Luật PO 02/12: nguồn cộng đồng trước, càng nhiều càng tốt; ảnh AI chỉ lấp phần hụt.

Mọi tên trường API dưới đây đã gọi thật ngày 03/12 từ máy này (Japan Search, Rijksmuseum không khoá; Smithsonian, Coverr, Europeana bằng khoá trong `video_tool_clone/.env`, chỉ in tên trường). Riêng Pixabay bị Cloudflare chặn (HTTP 429, trang "Just a moment…"), tên trường lấy từ mẫu Lead dán.

## 0. Hiện trạng cần biết trước khi sửa

| Chỗ | Hành vi hôm nay | Hệ quả cho thiết kế |
|---|---|---|
| `media_plan._public_online` | Ảnh tĩnh chỉ gọi `hf_museum.search(q, 6)` (AIC, Cleveland, Met). Chỉ trả `{"kind":"museum","ref":…}`, **không tải thử**. | Ảnh hỏng chỉ lộ lúc render (`HyperFramesError`). Thiết kế mới tải thử ngay lúc `fill`. |
| `hf_museum.search` / `hf_extmedia.search` | Nuốt lỗi từng nguồn, chỉ `print`. | Sổ hạn mức không thấy nguồn hỏng. Cần tham số `strict`. |
| `hf_museum` nguồn `aic` | `_info` tải ảnh 843 px (trần IIIF công khai của AIC). | Không đạt ngưỡng 1600 px, bị loại khỏi đường tự động (vẫn dùng tay được). |
| `hyperframes_bridge.resolve_media` | Đã có đủ kind `museum`, `commons`, `openverse`, `ext`, `pdvideo`. Stock đi nhánh `provider == "pexels"`. | Ảnh tĩnh mới **không cần sửa bridge**. |
| `tools/pexels_long.prepare` | Đóng băng stock lúc render, cache trước, mạng sau. Chỉ Pexels. | Là điểm duy nhất mọi clip stock đi qua (mix, fill, clip dự phòng). Xoay nhà cung cấp đặt ở đây. |
| `SOURCE_REGISTRY` | `IMAGE_SOURCES`/`CLIP_SOURCES` lọc `kind == "image"/"clip"` và được cộng thành **capacity AI**. | Nguồn cộng đồng phải mang `kind` khác, nếu không sẽ thổi phồng số ảnh AI còn lượt. |
| `source_capacity.default_cap` | Khoá **không có** trong registry có cap 0, đọc ra `limited`. | Mọi nguồn mới phải có dòng registry trước khi gọi `guard`. |
| `upload_long.credits` | Đọc chuỗi `media_credits` trong `<id>.render.json`, phân loại bằng regex. Bản gọn in câu "ghi ngay trên khung hình" (sai luật 04/11). | Thêm kênh có cấu trúc `media_evidence`; render cũ giữ nguyên đường cũ. |
| `visual_ledger` | Sổ cái giữa các tập, ghi khi `qa_gate --approve`; chỉ lưu `pexels_ids`, cửa sổ 8 tập. | Dùng lại làm sổ xoay vòng nguồn cộng đồng. |
| `hf_pdvideo.ia_verdict` | Đã không tin `licenseurl` tự khai. | Không có "lỗ hổng IA". Chỉ thiếu bộ `universal_newsreels`. |
| `library/media_blocklist.json` | Đang có sửa chưa commit ở máy Lead (đổi thụt dòng + 2 mục). | Implement trong worktree từ `main`; chỉ **thêm** mục bằng `MB.add`, không ghi lại cả file. |

Khoá có sẵn trong `video_tool_clone/.env` (đã kiểm tên, không đọc giá trị): `PEXELS_API_KEY`, `PIXABAY_API_KEY`, `COVERR_API_KEY`, `SMITHSONIAN_API_KEY`, `EUROPEANA_KEY`.

## 1. Quyết định và lý do

| # | Quyết định | Lý do |
|---|---|---|
| D1 | Ảnh tĩnh mới (Smithsonian, Japan Search, Rijksmuseum) thêm vào `hf_museum.SOURCES`; plan vẫn ghi `{"kind":"museum","ref":"si:…"}`. Commons, Openverse, Wellcome, Europeana dùng kind sẵn có. | Bridge, cổng, schema không đổi. Plan cũ không đổi. |
| D2 | Thứ tự nguồn con nằm trong cấu hình `PUBLIC_STILL_ORDER[profile][role]`. `COMMUNITY_FIRST` giữ dạng cặp `(loại, via)`; chỉ thêm ghi đè theo profile. | `shotlist.rebalance` là hàm thuần, chỉ biết loại. Nhà cung cấp cụ thể chỉ biết khi có mạng. |
| D3 | `fill --online` **tải thử** ứng viên (ghi cache + bằng chứng) trước khi nhận. Hỏng thì ứng viên kế, nguồn kế, cuối cùng `community_miss` về AI như #617. | Render không còn chết vì ảnh công cộng 404/429. Kiểm được cỡ ảnh, ảnh dọc, trùng dHash. |
| D4 | Truy vấn tiếng Nhật lấy từ bảng tuyển tay `PUBLIC_THEMES` (regex trên lời tiếng Việt của beat cho ra từ khoá JA và từ khoá lõi EN), rồi mới tới mặc định theo vai. Không gọi LLM. | Tất định, kiểm thử được. Số đo: tiếng Anh trên Japan Search gần như 0, tiếng Nhật 21–100/100. |
| D5 | Japan Search tự động chỉ nhận CSDL `cobas` (ColBase). NDL (`dignl`) chỉ qua catalog tuyển tay kèm số trang. | NDL là sách: phải chọn trang, tự động sẽ ra trang chữ. ColBase là ảnh hiện vật, có `contentsUrl`. |
| D6 | Clip stock: giữ `provider: "pexels"` trong plan với nghĩa "làn stock". Nhà cung cấp thật (pexels, pixabay, coverr) chọn trong `pexels_long.prepare`, ghi ở `stock_source.provider`. | Một điểm sửa phủ cả mix, fill, clip dự phòng. `visual_ledger`, `_realised`, cổng không phải đổi. |
| D7 | Xoay nhà cung cấp chỉ bật khi shotlist có `rebalance.stock_order` (ghi lúc `rebalance --write`). | Plan và shotlist đã render không có khoá này nên chạy y như cũ. |
| D8 | Clip Pixabay/Coverr cắt đúng khuôn Pexels: 6 s giữa clip, chậm 0,8×, bỏ tiếng, thêm hạ về 1080p. | `PEXELS_CLIP_MAX_S`, cổng đứng hình, nhịp 120 s giữ nguyên. |
| D9 | Bằng chứng giấy phép là khối `evidence` thêm vào sidecar `.json` sẵn có, do một module nhỏ `hf_evidence.py` tạo. Chuỗi `credit` cũ giữ nguyên. | Sáu fetcher dùng chung một schema. Cache cũ thiếu `evidence` vẫn đọc được. |
| D10 | Bằng chứng đi tới mô tả qua lớp `Credit(str)` mang thuộc tính `.evidence`; bridge ghi thêm `media_evidence` cạnh `media_credits`. | Không đổi số phần tử trả về của `resolve_media`. Render cũ không có `media_evidence` thì `upload_long` đi đường cũ, mô tả không đổi một byte. |
| D11 | Trần mới là bộ `proposed_1203` trong cấu hình, mặc định vẫn `current`. Giữ tên khoá `pexels_video` với nghĩa "video stock mọi nhà". | PO chưa duyệt. Tên khoá đã nằm trong shotlist v2 trên đĩa, schema, báo cáo, test. |
| D12 | Chống dùng lại giữa các tập: mở rộng `visual_ledger` (thêm `community_refs`, cửa sổ 40 tập). Không dùng `library/tools/assets.py mark-used`. | `visual_ledger` đã là sổ của pipeline Long, đã ghi lúc QA duyệt, đã có đường né id Pexels. `assets.py` cần quét manifest theo file, phục vụ kho đa kênh và lọc 7 ngày. |
| D13 | Sổ hạn mức: thêm `guard()` bọc lệnh **tìm** của từng nguồn. 429 hoặc Cloudflare thành `limited` tới 07:00; 401 thành `blocked`; 5xx/timeout thành `error` (3 lần). Lỗi tải một file chỉ bỏ ứng viên. | Pixabay bị Cloudflare chặn phải tự nhường nguồn kế, không dừng. Một file 404 không được khoá cả nguồn. |
| D14 | Coverr dựng xong nhưng `enabled: False`. | Trang API ghi "free as long as you don't… use the videos for commercial use", trái trang licence. Xem câu hỏi 2. |
| D15 | Phim Lumière/Veyre là catalog tuyển tay trong repo, FS, đoạn ≤ 10 s, giữ cờ `risk`; bản có cờ không tự dùng. | Bản 1440×1080 trích từ phim 2025 có rủi ro Content ID. Bản quét 640×480 không dính cờ. |
| D16 | Hoãn: Mia (điều khoản chưa đọc được), NPM Đài Bắc (không API), Mixkit (không API, Phật giáo toàn Restricted), IA tự động cho FS. | Ngoài phạm vi 2 PR. |

## 2. Thay đổi theo module

### 2.1 `stock_image.py`: đọc khoá

```python
def env_key(name: str, env_file: Path | None = None) -> str | None:
    """os.environ[name] nếu có, không thì dòng NAME=... trong video_tool_clone/.env. Không in, không log giá trị."""
```

`env_file=None` nghĩa là đọc `ENV_FILE` lúc gọi (để test `monkeypatch.setattr(stock_image, "ENV_FILE", tmp)`). `load_keys()` giữ chữ ký, viết lại bằng `env_key`.

### 2.2 `hf_evidence.py` (module mới ở gốc repo, chỉ stdlib)

```python
SCHEMA = 1
SNAP_DIR = ROOT / "chunks_cache" / "licence_snapshots"      # ngoài beat_assets: hf_cleanup không dọn
TRACKED = ROOT / "library" / "licences"                     # <provider>.md: bản chép điều khoản có ngày, có URL

class Credit(str):
    """Chuỗi ghi công cũ + bằng chứng có cấu trúc. Dùng như str ở mọi chỗ cũ."""
    evidence: dict | None
    def __new__(cls, text: str, evidence: dict | None = None): ...

def scrub(text: str) -> str            # (api_key|wskey|key|token)=… -> =***; dùng cho MỌI url/lỗi ghi ra đĩa hoặc in
def licence(name: str, url: str = "", basis: str = "") -> dict     # chuẩn hoá; tên lạ, NC, ND -> ValueError
def snapshot(payload: bytes | str | dict, *, kind: str, url: str = "", ext: str = "json") -> dict
def tracked_licence(provider: str) -> dict                        # snapshot kind="tracked_copy" từ library/licences
def record(*, source: str, asset_id: str, page_url: str, licence: dict, snapshot: dict, source_url: str,
           source_bytes: bytes | None, local: Path, credit: str, title: str = "", author: str = "",
           institution: str = "", cut: dict | None = None, modifications: tuple[str, ...] = (),
           flags: dict | None = None, now: datetime | None = None) -> dict
def validate(ev: dict) -> list[str]                               # [] = hợp lệ
def description_lines(evs: list[dict], compact: bool = False) -> list[str]
```

`licence()` trả `{"name", "url", "family", "attribution_required", "basis"}`. Bảng họ giấy phép:

| family | Ví dụ tên | Bắt buộc ghi công |
|---|---|---|
| `cc0` | CC0, CC0 1.0 | không |
| `pdm` / `pd` | Public Domain Mark, Public domain, PD-old | không |
| `by` | CC BY x.y, ColBase (chuẩn chính phủ Nhật 2.0, tương thích CC BY 4.0) | có |
| `by-sa` | CC BY-SA x.y | có, kèm ghi chú bản chỉnh sửa |
| `platform` | Pexels License, Pixabay Content License, Coverr License | không |

`snapshot()` ghi `SNAP_DIR/<sha256>.<ext>` (trùng nội dung thì không ghi lại) và trả `{"kind": "api_record"|"licence_page"|"tracked_copy", "sha256", "path", "url"}`; `url` đã qua `scrub`.

### 2.3 `hf_museum.py`: ba nguồn mới

Chữ ký đổi (mặc định giữ hành vi cũ):

```python
def _get(url, tries=4, raw=False, headers: dict | None = None)
def search(q, limit=8, sources=("aic", "cma", "met"), strict: bool = False) -> list[dict]   # strict: ném lỗi nguồn
def fetch(ref) -> tuple[Path, Credit]        # Credit là str; cache trúng mà sidecar thiếu evidence thì Credit(text, None)
```

Mỗi `_x_search` trả thêm `license`, `page`, `w`, `h` (None nếu API không cho) và `caption` (tiêu đề + mô tả, dùng cho thư viện chặn). `_info(ref)` trả thêm `license`, `license_url`, `page`, `author`, `institution`, `_record` (JSON gốc của hiện vật; `fetch` lấy ra làm `snapshot`, không ghi vào sidecar). Ba nguồn cũ bổ sung `page` (`met`: `objectURL`; `aic`: `https://www.artic.edu/artworks/<id>`; `cma`: `url`).

CLI thêm `--src`: `hf_museum.py search --src si "Buddha"`.

**Smithsonian (`si`)**, khoá `SMITHSONIAN_API_KEY`, chỉ CC0:

```text
SI_UNITS = ("NMAA", "FSG", "SAAM", "CHNDM", "NMAfA", "NMAI", "NMNHANTHRO", "NAA", "HMSG")
GET https://api.si.edu/openaccess/api/v1.0/search
    ?q=<từ khoá> AND online_media_type:"Images" AND unit_code:(NMAA OR FSG OR …)&rows=min(100, limit*4)&api_key=<khoá>
hàng = response.rows[]; nhận khi:
    row.unitCode ∈ SI_UNITS
    m = row.content.descriptiveNonRepeating.online_media.media[0]; m.type == "Images"; m.usage.access == "CC0"
    m.resources có label "High-resolution JPEG" với max(width, height) ≥ PUBLIC_MIN_LONG_EDGE
    tiêu đề không khớp SI_TITLE_REJECT
ref   = "si:" + row.id                      (dạng ld1-1643390182193-1643390191198-0)
img   = https://ids.si.edu/ids/deliveryService?id=<m.idsId>&max=2600
page  = descriptiveNonRepeating.record_link
date  = content.freetext.date[0].content; place = content.freetext.place[0].content
credit = "<title> — Smithsonian <tên đơn vị>, CC0"
_info: GET …/content/<row.id>?api_key=<khoá> -> response (cùng hình dạng một hàng); kiểm lại unitCode + CC0, sai thì ValueError
```

Đo 03/12 với bộ lọc trên: "Buddha" 131 (NMAA 91), "zodiac" 71 (toàn CHNDM), "incense" 402, "Vietnam" 298 (toàn NMNHANTHRO). Không có bộ lọc đơn vị: 20 hàng đầu là 15 SIL + 4 NMNHENTO. `media_usage:"CC0"` một mình vẫn lọt NMNHBOTANY, nên danh sách trắng đơn vị là bắt buộc.

**Japan Search (`jps`)**, không khoá:

```text
GET https://jpsearch.go.jp/api/item/search/jps-cross?keyword=<JA>&f-rights=com&f-db=cobas&size=min(100, limit*4)
hàng = list[].common; nhận khi:
    contentsRightsType ∈ {"pdm", "cc0", "ccby"}; database ∈ JPS_AUTO_DBS (= ("cobas",)); contentsAccess == "internet"
    contentsUrl[0] có; từ khoá nằm trong title + description (so chuỗi con sau NFKC)
    tiêu đề không chứa mục nào của JPS_TITLE_REJECT
ref  = "jps:" + list[].id                   (vd jps:cobas-166191)
img  = contentsUrl[0] bỏ "/slideshow_s/"    (đã thử: 302 sang file gốc 1709×3000; hỏng thì lùi về contentsUrl[0])
page = linkUrl; title = titleEn or title
licence: ccby -> "CC BY 4.0" (basis "ColBase, 政府標準利用規約 2.0"), cc0 -> "CC0", pdm -> "Public domain"
credit = "<title> — <bảo tàng>, CC BY 4.0, ColBase (https://colbase.nich.go.jp/)"
    bảo tàng theo common.provider: tnm Tokyo National Museum, kyohaku Kyoto NM, narahaku Nara NM,
    kyuhaku Kyushu NM, tobunken Tokyo Research Institute for Cultural Properties, nabunken Nara Research Institute; lạ thì "ColBase"
_info("jps:<id>"): GET https://jpsearch.go.jp/api/item/<id> -> common; kiểm lại quyền
_info("jps:dignl-<pid>#<n>"): common.iiifUrl -> manifest.sequences[0].canvases[n-1].images[0].resource.service["@id"]
    + "/full/1920,/0/default.jpg"; thiếu "#n" -> ValueError("NDL cần số trang")
```

**Rijksmuseum (`rijks`)**, không khoá, mọi lệnh gửi `Accept: application/ld+json`:

```text
GET https://data.rijksmuseum.nl/search/collection?description=<từ>&imageAvailable=true   (thiếu thì thêm lượt title=<từ>)
    -> orderedItems[].id = https://id.rijksmuseum.nl/<oid>            (tối đa limit*2 hiện vật)
_info(oid), 3 lệnh:
    GET https://id.rijksmuseum.nl/<oid>     -> identified_by[] (type "Name" đầu tiên = tiêu đề),
                                               produced_by.timespan.identified_by[0].content = niên đại, shows[0].id
    GET <shows[0].id>                       -> subject_to[].classified_as[].id phải là
                                               …/publicdomain/mark/1.0/ hoặc …/publicdomain/zero/1.0/ (sai -> ValueError)
                                               digitally_shown_by[0].id
    GET <digitally_shown_by[0].id>          -> access_point[0].id = https://iiif.micr.io/<x>/full/max/0/default.jpg
ref = "rijks:<oid>"; page = https://id.rijksmuseum.nl/<oid>; credit = "<title> — Rijksmuseum, Public domain"
```

`fetch` đã thu ảnh về ≤ 2600 px. Bốn lệnh mỗi hiện vật nên kết quả tìm phải được cache (mục 2.6).

### 2.4 `hf_extmedia.py`, `hf_commons.py`, `hf_openverse.py`

- `hf_extmedia`: khoá Europeana = `stock_image.env_key("EUROPEANA_KEY") or "api2demo"` (import trong hàm, cả `search` lẫn `_lookup`). `search(..., strict=False)` như `hf_museum`. Đã thử khoá thật: HTTP 200.
- Ba module: `fetch` trả `Credit` và ghi `evidence` vào sidecar. Bằng chứng lấy từ dữ liệu đã có: Commons `descriptionurl` + `extmetadata` (snapshot = `imageinfo`), Openverse `foreign_landing_url` + bản ghi API, extmedia `page` + bản ghi chỉ mục.
- `hf_commons.fetch`: thêm `modifications=("resize",)`; giấy phép BY/BY-SA lấy `license_url` từ `extmetadata.LicenseUrl`.
- Không đổi luật giấy phép, không đổi tên file cache, không đổi chuỗi `credit`.

### 2.5 `tools/long/source_capacity.py`

```python
class SourceDown(RuntimeError):
    def __init__(self, key: str, state: str, until: str | None = None): ...

def classify_exc(exc: BaseException) -> str | None:
    """HTTPError 429 -> "limited"; 403 có header cf-mitigated hoặc thân chứa "Just a moment" -> "limited";
    401/403 khác -> "blocked"; 5xx -> "error"; URLError/timeout/ConnectionError -> "error"; còn lại (400, 404, ValueError) -> None."""

def guard(key: str, fn, *, path=None, now=None):
    """Nguồn không ok -> SourceDown ngay, không gọi mạng. fn() ném lỗi phân loại được -> mark + SourceDown.
    Lỗi không phân loại được ném nguyên. Thành công mà sổ đang có fails/trạng thái xấu -> mark ok (n=0)."""

def ready(src: str, channel: str = "shared") -> bool:
    """Dòng registry có, enabled không False, khoá env (nếu có) tồn tại, sổ đang ok."""
```

`_status` liệt kê thêm `COMMUNITY_SOURCES` khi có `--channel`. `reason` ghi vào sổ phải qua `hf_evidence.scrub`.

### 2.6 `tools/long/media_plan.py`: đường ảnh công cộng

Thêm (đều thay được trong test, `None` = mặc định):

```python
STILL_ADAPTERS: dict[str, callable] = {...}    # tên nguồn -> fn(q, limit) -> [ứng viên]
PREFETCH = None                                # callable(spec) -> Path | None
VISUAL_LEDGER_REFS = None                      # callable(channel, pid, day) -> set[str]
_DOWN: set[str] = set()                        # nguồn đã SourceDown trong lượt chạy này: không thử lại
```

Ứng viên chuẩn:

```python
{"ref": "si:ld1-…",                        # id chuẩn "<nguồn>:<id>" cho used / sổ cái / thư viện chặn
 "spec": {"kind": "museum", "ref": "si:ld1-…"},      # đúng thứ ghi vào plan (kind bridge đã có)
 "title": str, "caption": str, "license": str, "w": int | None, "h": int | None}
```

| Tên trong `STILL_ADAPTERS` | Gọi | `spec` | `ref` |
|---|---|---|---|
| `met`, `cma`, `smithsonian`, `japansearch`, `rijksmuseum` | `hf_museum.search(q, 6, sources=(mã,), strict=True)` (mã: `met`, `cma`, `si`, `jps`, `rijks`) | `{"kind":"museum","ref":r}` | `r` |
| `commons` | `hf_commons.search(q, 30, allow_by=True)` | `{"kind":"commons","file":f}` + `"by": True` khi giấy phép là BY/BY-SA | `"commons:" + f` |
| `openverse` | `hf_openverse.search(q, 20)` | `{"kind":"openverse","ref":r}` | `r` (`ov:<uuid>`) |
| `wellcome`, `europeana` | `hf_extmedia.search(q, srcs=(tên,), limit=15, strict=True)` | `{"kind":"ext","ref":r}` | `r` |

Hàm mới:

```python
def _spec_id(spec: dict) -> str                 # "commons:File:X.jpg" cho commons, còn lại spec["ref"]
def _still_queries(src: str, beat: dict, text: str, profile: str) -> list[str]
def _search_cached(src: str, q: str) -> list[dict]      # chunks_cache/public_search/<src>/<sha1(q)[:16]>.json
def _prefetch(spec: dict) -> Path | None                # gọi đúng fetch mà bridge sẽ gọi; lỗi -> None
def _still_ok(path: Path, beat: dict, moving: bool, hashes: set[int]) -> tuple[bool, bool]   # (đạt, ảnh_dọc)
def _still_order(profile: str, role: str, counts: dict[str, int]) -> list[str]
```

`_public_online` nhánh ảnh tĩnh mới (nhánh `pdvideo` giữ nguyên):

```text
for src in _still_order(profile, role, counts):          # counts = số ảnh công cộng mỗi nguồn đã dùng trong bài
    nếu src ∈ _DOWN hoặc not SC.ready(src): bỏ
    for q in _still_queries(src, beat, text, profile)[:PUBLIC_MAX_QUERIES_PER_BEAT]:
        try: cands = _search_cached(src, q)              # bên trong: SC.guard(f"{src}:shared", …)
        except SourceDown: _DOWN.add(src); break
        for c in cands:
            bỏ nếu c.ref ∈ used, hoặc MB.caption_blocked(c.caption, channel, profile),
               hoặc biết w,h mà max < PUBLIC_MIN_LONG_EDGE, hoặc (src == "openverse" và caption khớp OPENVERSE_PERSON)
            path = _prefetch(c.spec)                     # tối đa PUBLIC_MAX_FETCH_PER_BEAT lần mỗi beat
            đạt, dọc = _still_ok(path, beat, moving, hashes)
            nếu đạt: trả {**c.spec, "_tall": dọc}
trả None
```

- `_still_queries`: (1) các dòng `PUBLIC_THEMES` khớp `text` (đã `fold`) và hợp `profile`: lấy `ja` cho `japansearch`, `core` cho nguồn khác; (2) mặc định theo vai: `PUBLIC_QUERIES_JA[profile][role]` cho `japansearch`, `PUBLIC_CORE_TERMS[profile][role]` cho nguồn kiểu `core` (Smithsonian, Rijksmuseum), `PUBLIC_QUERIES[profile][role]` cho nguồn còn lại. Truy vấn qua `MB.query_blocked`. FS + `japansearch` chỉ dùng (1), không dùng mặc định theo vai.
- `_search_cached`: TTL `PUBLIC_SEARCH_TTL_H`. Mạng lỗi mà còn cache cũ thì dùng cache cũ. Kết quả rỗng cũng cache.
- `_still_ok`: cạnh dài ≥ `PUBLIC_MIN_LONG_EDGE`; dHash không gần (≤ `DHASH_NEAR_BITS`) ảnh công cộng nào đã nhận trong bài. Ảnh dọc (`h > 1.1 * w`): loại khi beat phải có chuyển động (`Realiser._moving`), còn lại nhận.
- `_still_order`: lấy `PUBLIC_STILL_ORDER[profile].get(role) or ["*"]`; ba nguồn đầu xếp ổn định theo số lần đã dùng trong bài (ít trước), phần đuôi giữ thứ tự. Tất định, và không để một bảo tàng chiếm cả bài.

Sửa `Realiser`:

- `public_used`: tính thêm kind `ext`, `openverse`, dùng `_spec_id`; cộng `VISUAL_LEDGER_REFS(...)` hoặc mặc định `VL.community_refs(channel, exclude=pid, day=row.get("day"))`.
- `_public`: ảnh có `_tall` thì **không** ghi `layout` và `cine` (bridge tự chọn `pinned` cho ảnh dọc, `motion_layout(tall=True)`); bỏ khoá `_tall` trước khi ghi plan. Ảnh ngang như cũ (`layout: full` + `cine`).

Sửa `_catalog(profile, role, kind, used, hold: float = 0.0)`:

- Đọc `DATA/public_catalog.json` trước (như cũ), rồi các file trong `RC.PUBLIC_CATALOGS` (đường dẫn tương đối gốc repo).
- Mục có `max_dur`: bỏ khi `hold > max_dur`; `dur` trả về = `min(mục.dur, max_dur, hold + 1)`.
- Mục có `risk` khác rỗng: bỏ, trừ khi `RC.PDVIDEO_CURATED_ALLOW_RISK`.
- Khoá phụ không ghi vào plan: `profiles`, `roles`, `note`, `max_dur`, `risk`, `year`, `title`.

`resolve_public` truyền `hold_s` của beat vào `_catalog`. Cờ `--online` giữ nguyên nghĩa. Không có cờ thì không gọi mạng nào (chỉ catalog), như hôm nay.

### 2.7 `hf_stockvideo.py` (module mới ở gốc repo): Pixabay, Coverr

Chỉ stdlib + ffmpeg qua `pexels_long._slow_video`. Chữ ký khớp `pexels_long.fetch`:

```python
CACHE = stock_image.CACHE_DIR / "stock_video"            # chunks_cache/beat_assets/stock_video/<provider>/
PROVIDERS = ("pixabay", "coverr")

def search(provider: str, query: str) -> list[dict]      # ứng viên đã chuẩn hoá, có cache phản hồi
def acceptable(c: dict, channel: str | None, world: str | None) -> str | None     # lý do loại, None = nhận
def fetch(provider: str, query: str, used: set[str], avoid_ids=(), channel=None, world=None) -> tuple[Path, dict]
    # như pexels_long.fetch: cache trước; hết ứng viên -> ValueError; nguồn chết -> SourceDown (qua SC.guard)
```

Ứng viên chuẩn: `{"id", "page", "author", "title", "tags", "duration", "w", "h", "url", "ai", "premium", "record"}`.

**Pixabay** (`PIXABAY_API_KEY`):

```text
GET https://pixabay.com/api/videos/?key=<khoá>&q=<query ≤ 100 ký tự>&video_type=film&safesearch=true&per_page=50&lang=en
hit: id, pageURL, type, tags, duration, user, isAiGenerated, isGRated, isLowQuality, name, description,
     videos.{large, medium, small, tiny}.{url, width, height, size}
loại khi: isAiGenerated; tags chứa "ai generated"; not isGRated; isLowQuality; type != "film"; duration < STOCK_MIN_SRC_S
bản tải: bản NHỎ nhất trong (small, medium, large) có width ≥ 1920, height ≥ 1080, width > height; không có -> loại
         (mẫu thật: small 1920×1080; clip dọc có large 2160×3840 -> loại)
author = user; page = pageURL; title = name
cache phản hồi: CACHE/pixabay/_search/<sha256(q)[:20]>.json, TTL 24 h (điều khoản API buộc cache 24 h)
```

**Coverr** (`COVERR_API_KEY`, header `Authorization: Bearer <khoá>`):

```text
GET https://api.coverr.co/videos?query=<query>&page_size=25&urls=true
đáp: hits[], total, page, pages; hit: id, title, slug, description, tags[], duration (chuỗi số), max_width, max_height,
     is_vertical, is_ai_generated, is_premium, aspect_ratio, urls.{mp4, mp4_download, mp4_preview}
loại khi: is_ai_generated; is_premium; is_vertical; max_width < 1920; float(duration) < STOCK_MIN_SRC_S
bản tải: urls.mp4_download        (URL mang token gắn với khoá, sống tới 0 h UTC)
page = https://coverr.co/videos/<slug>-<id>; author = "Coverr"
cache phản hồi: CACHE/coverr/_search/…, hết hạn lúc 0 h UTC kế tiếp
sau khi tải xong: PATCH https://api.coverr.co/videos/<id>/stats/downloads (tài liệu ghi "recommended"); lỗi thì bỏ qua
```

`acceptable(c, channel, world)` ghép chuỗi `tags + title + description + page`, loại theo thứ tự:

1. `MB.caption_blocked(chuỗi, channel, world)` (thư viện chặn, dữ liệu).
2. Khớp `RC.STOCK_TAG_REJECT["all"]`, rồi `[channel]`, rồi `[world]` (so nguyên từ, không phân hoa thường).
3. `id` nằm trong `avoid_ids` (dạng `pixabay:<id>`) hoặc `MB.ids(channel, world)`.

`fetch` sau khi tải: `asset_safety` đúng nghi thức Pexels (assert, ghi record `fetched_stock_no_content_review`, assert lại), cắt bằng `pexels_long._slow_video(data, duration, max_h=1080)`, `pexels_long.has_visible_text` (dính chữ thì ứng viên kế), ghi `<key>_<id>.source.json`:

```json
{"provider": "pixabay", "id": "214940", "page": "https://pixabay.com/videos/id-214940/", "author": "Kanenori",
 "query": "temple pond garden", "filename": "ab12…_214940.mp4", "evidence": {…}}
```

Giới hạn: Pixabay ≥ 0,7 s giữa hai lệnh (trần 100 lệnh/60 s), Coverr 1 s; timeout 20 s; thử 2 lần; 429/403 không chờ, ném ngay cho `guard`. Tải file bị Cloudflare chặn cũng tính là lỗi nguồn (cùng tên miền).

### 2.8 `tools/pexels_long.py`: xoay nhà cung cấp lúc đóng băng

```python
def _slow_video(data: bytes, duration: float, max_h: int | None = None) -> bytes
    # max_h: thêm ",scale=-2:'min(max_h,ih)'" vào -vf. None = lệnh ffmpeg hôm nay, không đổi một ký tự.
def frozen_asset(spec)            # thư mục cho phép: beat_assets/pexels_long và beat_assets/stock_video (mọi cấp con)
def stock_sidecar(row)            # mỗi dòng thêm "provider" (mặc định "pexels")
def prepare(row, avoid_ids=(), stock_order: tuple[str, ...] | None = None, per_source_cap: float | None = None)
```

`prepare` với `stock_order=None` (mọi plan cũ, mọi test cũ): y như hôm nay. Khi có `stock_order`:

```text
tổng_s   = Σ shotlist.est_duration(câu) của row["script"]
trần_clip = floor(per_source_cap × tổng_s / RC.PEXELS_CLIP_MAX_S) nếu per_source_cap, không thì vô hạn
đếm      = {nhà: số clip đã đóng băng sẵn trong row (theo thư mục stock_path)}
với spec video chưa đóng băng thứ k (theo thứ tự câu):
    thử lần lượt stock_order xoay trái k vị trí, rồi "pexels" nếu chưa có trong danh sách
    bỏ nhà khi: not SC.ready(nhà) | đếm[nhà] ≥ trần_clip | nhà đã SourceDown trong lượt này
    pexels    -> fetch(...) hôm nay
    nhà khác  -> hf_stockvideo.fetch(nhà, query, used, avoid_ids, channel, world)
    SourceDown hoặc ValueError -> nhà kế
    mọi nhà hỏng -> ValueError("Stock video: hết file cho <query>; đã thử …")       (hành vi dừng như hôm nay)
spec ảnh (kind image): luôn Pexels như hôm nay
```

`avoid_ids`: id trần là Pexels (như cũ); `pixabay:<id>`, `coverr:<id>` cho nhà khác. `spec["provider"]` giữ `"pexels"`; nhà thật ở `spec["stock_source"]["provider"]`. Pexels tải mới cũng ghi `evidence` vào `.source.json`.

`hf_batch_render.py` (đoạn gọi `prepare`, ~dòng 985): đọc shotlist; có `rebalance.stock_order` thì truyền `stock_order` và `per_source_cap = rebalance.caps.get("stock_video_per_source")`; `avoid_ids` cộng thêm các ref `pixabay:`/`coverr:` từ `VL.community_refs`.

`shotlist.rebalance`: ghi thêm `out["rebalance"]["stock_order"] = list(RC.STOCK_VIDEO_ORDER.get(profile, ("pexels",)))`. Đây là thay đổi duy nhất trong `shotlist.py` ngoài mục 2.10.

### 2.9 Bằng chứng tới mô tả: bridge, batch render, `upload_long`

- `hyperframes_bridge.resolve_media`, nhánh stock: `Credit(f"{Tên}: {tác_giả} ({page})", source.get("evidence"))` với `Tên` theo `stock_source.provider` (`Pexels`, `Pixabay`, `Coverr`). Pexels ra đúng chuỗi cũ. Các nhánh khác đã nhận `Credit` từ fetcher, không sửa.
- Ở ba chỗ bridge gom `credit` (`media_credits.append`, hai chỗ `visual_credits.append`): nếu `getattr(credit, "evidence", None)` thì thêm `{**evidence, "credit": str(credit), "line": <số câu>}` vào danh sách `media_evidence`. Bốn chỗ trả kết quả có `media_credits` thêm khoá `media_evidence`.
- `hf_batch_render.py`: ba chỗ đang cộng/ghi `media_credits` làm y vậy cho `media_evidence` (bỏ trùng theo `asset_id` + `cut`).
- `tools/publish/upload_long.py`:

```python
def credits(rid, compact=False) -> str:
    data = json.loads(render.json)
    ev = data.get("media_evidence") or []
    if not ev:
        return _legacy_credits(data, compact)       # thân hàm hôm nay, chuyển nguyên văn
    rest = [c for c in data.get("media_credits") or [] if c not in {e["credit"] for e in ev}]
    lines = hf_evidence.description_lines(ev, compact) + _legacy_parts(rest, compact)
    return "Tư liệu hình ảnh:\n" + "\n".join(lines) if lines else ""
```

`description_lines`:

| Loại | Bản đầy đủ | Bản gọn (`compact`) |
|---|---|---|
| Bắt buộc ghi công (`by`, `by-sa`) | `• <Nguồn> — <tiêu đề ≤ 60> / <tác giả ≤ 40> (<giấy phép>, <URL giấy phép>): <page_url>` | giữ từng dòng, tiêu đề ≤ 30 |
| `by-sa` có `modifications` | thêm ` — đã <cắt đoạn, chỉnh tốc độ…>; phần đã chỉnh phát hành theo <giấy phép>` | giữ |
| `by` có `modifications` | thêm ` — đã chỉnh sửa` | giữ |
| Phim `pdvideo` | `• <Nguồn> — «<tiêu đề>» / <tác giả> (<giấy phép>): <page_url>` | giữ |
| `cc0`, `pdm`, `pd` (ảnh) | `• <Nguồn> — <tiêu đề> (<giấy phép>): <page_url>` | gom: `• <Nguồn> (<giấy phép>): <n> tư liệu` |
| `platform` (stock) | `• <Nguồn> — <tác giả> (<tên licence>): <page_url>` | gom: `• <Nguồn> (<tên licence>): <tác giả 1, 2, … ≤ 12> và <k> tác giả khác` |

Thứ tự dòng: theo nguồn (A–Z) rồi theo `line`. `description()` giữ cơ chế hai bước sẵn có (đầy đủ, quá 5000 byte thì gọn, vẫn quá thì dừng).

Sửa kèm trong `_legacy_parts` bản gọn: câu "Tác giả, giấy phép của từng tư liệu ghi ngay trên khung hình." đổi thành "Giấy phép từng tư liệu lưu kèm hồ sơ video." (credit không lên hình từ 04/11). Chỉ ảnh hưởng mô tả đăng sau này ở chế độ gọn.

### 2.10 Việc nhỏ đi kèm

- `tools/long/visual_ledger.py`: `entry()` thêm `community_refs` (mọi `_spec_id` của media kind `museum`/`commons`/`openverse`/`ext`/`pdvideo`, cộng `"<provider>:<id>"` từ `.stock.json` và `stock_source`). Thêm `community_refs(channel, exclude=None, day=None, n=RC.COMMUNITY_REUSE_WINDOW) -> set[str]`. `pexels_ids` và `avoid()` giữ nguyên.
- `tools/long/media_blocklist.py`: regex đoán `kind id` trong `add()` thêm `si|jps|rijks|ov|wellcome|europeana|artic|pixabay|coverr`. `_has()`: mục chứa ký tự ngoài ASCII không có khoảng trắng (chữ Nhật/Hán) thì so chuỗi con (ranh giới `\w` không dùng được cho CJK).
- `tools/long/shotlist.py`: `_community_options` đọc `RC.COMMUNITY_FIRST_BY_PROFILE.get(ctx.profile, {}).get(role)` trước, không có thì `RC.COMMUNITY_FIRST[role]`. `Realiser.realise(only=…)` trong `media_plan.py` dùng cùng một hàm tra (`RC.community_first(profile, role)`).
- `hf_pdvideo.py`: thêm `IA_PD_COLLECTIONS = {"universal_newsreels": "Universal City Studios hiến vào phạm vi công cộng năm 1976 (NARA)"}` và một nhánh trong `ia_verdict` trả `("Public domain", "bộ <tên>: <căn cứ>")`, đặt sau nhánh Prelinger. `fetch` ghi `evidence` (Commons có `source_sha256` vì tải cả file; IA/NASA đọc HTTP range nên `source_sha256: null` + `local_sha256`), trả `Credit`.
- `tools/long_media_mix.py`, phần nhịp hình của `hf_batch_render`, `creator_v2/`: không sửa.

## 3. Cấu hình (`tools/long/rebalance_config.py`)

```python
# ---- sổ nguồn: thêm dòng cộng đồng. kind KHÁC "image"/"clip" để không cộng vào capacity AI ----
SOURCE_REGISTRY |= {
    "met":          {"kind": "community_image", "per_channel": False, "cap": None},
    "cma":          {"kind": "community_image", "per_channel": False, "cap": None},
    "commons":      {"kind": "community_image", "per_channel": False, "cap": None},
    "openverse":    {"kind": "community_image", "per_channel": False, "cap": None},
    "wellcome":     {"kind": "community_image", "per_channel": False, "cap": None},
    "europeana":    {"kind": "community_image", "per_channel": False, "cap": None, "env": "EUROPEANA_KEY"},
    "smithsonian":  {"kind": "community_image", "per_channel": False, "cap": None, "env": "SMITHSONIAN_API_KEY"},   # 1.000 lệnh/giờ
    "japansearch":  {"kind": "community_image", "per_channel": False, "cap": None},
    "rijksmuseum":  {"kind": "community_image", "per_channel": False, "cap": None},
    "pexels":       {"kind": "community_clip",  "per_channel": False, "cap": None, "env": "PEXELS_API_KEY"},
    "pixabay":      {"kind": "community_clip",  "per_channel": False, "cap": None, "env": "PIXABAY_API_KEY"},       # 100 lệnh/60 s
    "coverr":       {"kind": "community_clip",  "per_channel": False, "cap": None, "env": "COVERR_API_KEY", "enabled": False},  # CHỜ PO, câu hỏi 2
}
COMMUNITY_SOURCES = tuple(k for k, v in SOURCE_REGISTRY.items() if v["kind"].startswith("community_"))
# IMAGE_SOURCES, CLIP_SOURCES, DEFAULT_CAPS, PER_CHANNEL: công thức giữ nguyên.

# ---- trần: CHỜ PO DUYỆT (03/12). "current" = số đang chạy; đổi một chữ khi PO duyệt ----
CAPS_SET = "current"            # "current" | "proposed_1203"
_CAPS = {
    "current": {
        "fs":          {"pexels": .28, "pexels_video": .15, "stock_video_per_source": None, "public": .15, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
        "bud":         {"pexels": .25, "pexels_video": .15, "stock_video_per_source": None, "public": .20, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
        "bud_ancient": {"pexels": .22, "pexels_video": .15, "stock_video_per_source": None, "public": .20, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
    },
    "proposed_1203": {
        "fs":          {"pexels": .28, "pexels_video": .22, "stock_video_per_source": .12, "public": .15, "pdvideo": .08, "hf": .25, "text": .09, "reuse": .20},
        "bud":         {"pexels": .25, "pexels_video": .22, "stock_video_per_source": .12, "public": .20, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
        "bud_ancient": {"pexels": .22, "pexels_video": .22, "stock_video_per_source": .12, "public": .20, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
    },
}
REBALANCE_CAPS = _CAPS[CAPS_SET]
# `pexels` = mọi stock (ảnh + video, mọi nhà); `pexels_video` = video stock chung mọi nhà (nghiên cứu gọi là stock_video).

# ---- thứ tự loại theo profile (ghi đè COMMUNITY_FIRST theo vai) ----
COMMUNITY_FIRST_BY_PROFILE = {
    "bud_ancient": {"SYMBOL": [("public", "image"), ("pexels", "image"), ("pexels", "video")]},
}
def community_first(profile: str, role: str) -> list[tuple[str, str]]: ...

# ---- nguồn con ----
STOCK_PROVIDERS = ("pexels", "pixabay", "coverr")
STOCK_VIDEO_ORDER = {"fs": ("pixabay", "pexels", "coverr"), "bud": ("pixabay", "pexels", "coverr"),
                     "bud_ancient": ("pixabay", "coverr", "pexels")}
STOCK_MIN_SRC_S = 6.0
STOCK_MIN_W, STOCK_MIN_H = 1920, 1080
STOCK_TAG_REJECT = {
    "all": ("hindu", "hinduism", "shiva", "krishna", "vishnu", "ganesha", "ganesh", "iskcon", "iskon", "jain", "jainism",
            "church", "cathedral", "chapel", "mosque", "masjid", "islam", "muslim", "christian", "christ", "jesus",
            "crucifix", "bible", "sikh", "gurdwara", "synagogue", "shinto", "torii",
            "ai generated", "portrait", "selfie", "model", "logo", "brand"),
    "fs": ("china", "chinese", "japan", "japanese", "kyoto", "tokyo", "korea", "korean", "thailand", "thai", "india",
           "indian", "bali", "indonesia", "nepal", "tibet", "myanmar", "cambodia"),
    "bud": (),
    "bud_ancient": ("city", "street", "car", "traffic", "skyscraper", "building", "neon", "phone", "tourist", "road"),
}
PUBLIC_STILL_ORDER = {      # mục 5 giải thích từng dòng
    "bud_ancient": {"CHAR":   ("met", "smithsonian", "japansearch", "cma", "rijksmuseum", "commons"),
                    "INSERT": ("met", "smithsonian", "cma", "japansearch", "commons", "wellcome"),
                    "SYMBOL": ("smithsonian", "met", "rijksmuseum", "japansearch", "cma", "commons"),
                    "*":      ("met", "cma", "smithsonian", "rijksmuseum", "commons", "wellcome")},
    "bud":         {"CHAR":   ("smithsonian", "japansearch", "met", "cma", "commons"),
                    "INSERT": ("smithsonian", "japansearch", "met", "cma", "commons", "wellcome"),
                    "SYMBOL": ("japansearch", "smithsonian", "met", "cma", "commons", "openverse"),
                    "*":      ("smithsonian", "met", "cma", "japansearch", "commons", "openverse")},
    "fs":          {"INSERT": ("japansearch", "met", "cma", "smithsonian", "commons", "wellcome"),
                    "SYMBOL": ("japansearch", "commons", "met", "cma", "wellcome", "smithsonian"),
                    "ESTAB":  ("commons", "europeana", "rijksmuseum", "openverse"),
                    "PLACE":  ("commons", "europeana", "rijksmuseum", "openverse"),
                    "*":      ("commons", "europeana", "met", "cma")},
}
PUBLIC_QUERY_STYLE = {"smithsonian": "core", "rijksmuseum": "core", "japansearch": "ja"}    # còn lại: cụm PUBLIC_QUERIES
PUBLIC_CORE_TERMS = {
    "bud_ancient": {"CHAR": ("Gandhara", "Buddha", "bodhisattva"), "INSERT": ("reliquary", "Gandhara", "stupa"),
                    "SYMBOL": ("stupa", "lotus", "Borobudur"), "*": ("Buddha", "Borobudur")},
    "bud": {"CHAR": ("Buddha", "bodhisattva", "arhat"), "INSERT": ("sutra", "Buddhist"), "SYMBOL": ("lotus", "mandala"), "*": ("Buddha",)},
    "fs": {"INSERT": ("incense", "Vietnam", "zodiac"), "SYMBOL": ("zodiac", "almanac"), "ESTAB": ("Annam", "Tonkin", "Hanoi"),
           "PLACE": ("Annam", "Tonkin", "Hanoi"), "*": ("Vietnam",)},
}
PUBLIC_QUERIES_JA = {       # mặc định theo vai; FS không có (FS chỉ đi theo PUBLIC_THEMES)
    "bud_ancient": {"CHAR": ("ガンダーラ", "仏伝"), "INSERT": ("ガンダーラ", "仏塔"), "SYMBOL": ("仏塔", "仏伝")},
    "bud": {"CHAR": ("釈迦", "羅漢", "観音"), "INSERT": ("経典", "香炉"), "SYMBOL": ("蓮", "曼荼羅"), "BREATH": ("蓮",)},
}
PUBLIC_THEMES = (           # (regex trên lời đã fold, từ JA | None, từ lõi EN, profile áp dụng)
    (r"gandhara|kien da la", "ガンダーラ", "Gandhara", ("bud", "bud_ancient")),
    (r"cuoc doi duc phat|dan sinh|xuat gia|thanh dao", "仏伝", "Buddha life", ("bud", "bud_ancient")),
    (r"thap|bao thap|xa loi", "仏塔", "stupa", ("bud", "bud_ancient")),
    (r"tien than|ban sinh", "本生", "jataka", ("bud", "bud_ancient")),
    (r"thich ca|duc phat|the ton", "釈迦", "Buddha", ("bud",)),
    (r"niet ban", "涅槃", "parinirvana", ("bud",)),
    (r"quan am|quan the am", "観音", "Guanyin", ("bud",)),
    (r"a di da|tinh do", "阿弥陀", "Amitabha", ("bud",)),
    (r"dia tang", "地蔵", "Ksitigarbha", ("bud",)),
    (r"la han", "羅漢", "arhat", ("bud",)),
    (r"man da la", "曼荼羅", "mandala", ("bud",)),
    (r"hoa sen|dai sen", "蓮", "lotus", ("bud",)),
    (r"khat thuc|binh bat", "托鉢", "alms bowl", ("bud",)),
    (r"bo de", "菩提樹", "bodhi tree", ("bud",)),
    (r"chep kinh|kinh dien|cuon kinh", "経典", "sutra", ("bud",)),
    (r"bat quai|que dich|kinh dich", "八卦", "bagua", ("fs",)),
    (r"con giap|muoi hai con giap|can chi", "十二支", "zodiac", ("fs",)),
    (r"lich van nien|hoang lich|xem lich", "暦", "almanac", ("fs",)),
    (r"lu huong|bat huong|nen huong|thap huong", "香炉", "incense burner", ("fs", "bud")),
    (r"am duong", "陰陽", "yin yang", ("fs",)),
    (r"ngu hanh", "五行", "five elements", ("fs",)),
    (r"phuong hoang|chim phuong", "鳳凰", "phoenix", ("fs",)),
    (r"trong dong|dong son", "銅鼓", "bronze drum", ("fs",)),
    (r"gom co|gom chu dau|an nam", "安南", "Annam ceramics", ("fs",)),
    (r"la ban|la kinh", None, "compass", ("fs",)),          # 羅盤 chỉ có ở NDL (sách), ColBase 0 -> không JA tự động
)
JPS_AUTO_DBS = ("cobas",)
JPS_TITLE_REJECT = ("春画", "裸婦", "遊女", "武士", "合戦", "甲冑", "刀", "神社", "鳥居")
SI_TITLE_REJECT = r"skull|cranium|human remains|skeleton|scalp|mummy"
OPENVERSE_PERSON = r"\b(?:portrait|selfie|face|man|woman|girl|boy|child|children|people|monk|nun)\b"
PUBLIC_MIN_LONG_EDGE = 1600
PUBLIC_MAX_QUERIES_PER_BEAT = 6
PUBLIC_MAX_FETCH_PER_BEAT = 3
PUBLIC_SEARCH_TTL_H = 168
PUBLIC_CATALOGS = ("library/public_catalog/pd_films_indochine.json",)
PDVIDEO_CURATED_MAX_S = 10.0
PDVIDEO_CURATED_ALLOW_RISK = False
COMMUNITY_REUSE_WINDOW = 40         # số tập gần nhất cùng kênh không được lặp asset cộng đồng
```

Regex trong `PUBLIC_THEMES` chạy trên lời đã qua `shotlist.fold` (bỏ dấu, chữ thường), có ranh giới từ hai đầu khi ghép.

Thư viện chặn: không thêm mục nào trong PR. Luật cứng nằm ở `STOCK_TAG_REJECT`, `JPS_TITLE_REJECT`, `SI_TITLE_REJECT`; thư viện chặn vẫn là vòng học của QA.

### 3.1 Dữ liệu mới trong repo

`library/public_catalog/pd_films_indochine.json` (ref đã tra trên Commons ngày 03/12 bằng `hf_pdvideo.py search`; implementer chạy `hf_pdvideo.py info <ref>` để lấy tên file đầy đủ và `strip` để chọn `start`):

| Phim | Bản trên Commons | Cỡ | Cờ | Tự dùng |
|---|---|---|---|---|
| Le village de Namo, panorama (1900) | `Auguste & Louis Lumière - Le village de Namo - Panorama pris d'une chaise à porteu…webm` | 640×480, 42 s | không | có |
| Promenade du dragon à Cholon I (1900) | `Auguste & Louis Lumière - Promenade du dragon à Cholon - I (1900).webm` | 640×480, 48 s | không | có |
| Saigon, la sortie de l'arsenal (1899) | `Auguste & Louis Lumière - Saigon. La sortie de l’arsenal (1899).webm` | 640×480, 48 s | không | có |
| Coolies à Saïgon (1897) | `Coolies à Saïgon - Court métrage 1897.webm` | 1280×720, 46 s | kiểm `info` | có nếu không dính `RISK` |
| Human-powered waterwheel for rice paddies | `Human-powered waterwheel for rice paddies.webm` | 1440×1080, 53 s | `risk` | không |
| On board of the Tonkin passenger ship | `On board of the Tonkin passenger ship.webm` | 1440×1080, 55 s | `risk` | không |
| Enfants annamites ramassant des sapèques (1901) | hai bản | | | **không đưa vào** (cảnh ném tiền cho trẻ em bản xứ) |
| Fumerie d'opium (1899) | | | | **không đưa vào** (thuốc phiện) |

Mỗi mục:

```json
{"kind": "pdvideo", "ref": "commons:File:….webm", "start": 4, "dur": 9, "max_dur": 10, "fit": "blur",
 "profiles": ["fs"], "roles": ["ESTAB", "PLACE"], "title": "Le village de Namo", "year": 1900, "risk": "", "note": "bản quét gốc 640×480"}
```

`fit: "blur"` vì nguồn 4:3 cỡ nhỏ. Mục tuyển tay không qua ngưỡng `CLIP_MIN_W/H` (đường catalog vốn không kiểm cỡ); cổng đứng hình và `.src.json` không áp cho `pdvideo`.

`library/licences/{pexels,pixabay,coverr}.md`: URL trang giấy phép, ngày chép, các câu trích nguyên văn (đã có trong hai bản nghiên cứu). Dùng làm `tracked_copy` khi trang giấy phép không tải được (Pixabay đang bị Cloudflare chặn).

## 4. Schema bằng chứng (khối `evidence` trong sidecar)

Thêm vào file `.json` cạnh asset (ảnh: `chunks_cache/{museum,commons,openverse,extmedia}/…json`; phim: `chunks_cache/pdvideo/…json`; stock: `…source.json`). Các khoá cũ ở cấp trên giữ nguyên.

```json
{"schema": 1,
 "source": "smithsonian",
 "asset_id": "si:ld1-1643390182193-1643390191198-0",
 "page_url": "https://asia.si.edu/object/F1923.15/",
 "title": "Buddha draped in robes portraying the Realms of Desire",
 "author": "",
 "institution": "Smithsonian National Museum of Asian Art",
 "licence": {"name": "CC0 1.0", "url": "https://creativecommons.org/publicdomain/zero/1.0/", "family": "cc0",
             "attribution_required": false, "basis": "online_media.media[0].usage.access = CC0"},
 "snapshot": {"kind": "api_record", "sha256": "…", "path": "chunks_cache/licence_snapshots/<sha256>.json",
              "url": "https://api.si.edu/openaccess/api/v1.0/content/ld1-…?api_key=***"},
 "downloaded_utc": "2026-12-03T09:14:22Z",
 "file": {"source_url": "https://ids.si.edu/ids/deliveryService?id=FS-F1923.15_001&max=2600", "source_sha256": "…",
          "bytes": 1840221, "w": 2600, "h": 2588, "local": "chunks_cache/museum/si_ld1_….jpg", "local_sha256": "…"},
 "cut": null,
 "modifications": ["resize"],
 "flags": {"ai_generated": false, "premium": false, "risk": ""},
 "credit": "Buddha draped in robes… — Smithsonian National Museum of Asian Art, CC0"}
```

| Trường | Bắt buộc | Ghi chú |
|---|---|---|
| `source`, `asset_id`, `page_url`, `licence.name`, `licence.family`, `downloaded_utc`, `credit` | có | `page_url` là trang cho người xem, không phải URL CDN |
| `licence.url` | có với `by`, `by-sa`, `cc0`, `pdm`, `platform` | |
| `snapshot.sha256` + `snapshot.kind` | có | `api_record` cho bảo tàng/Commons/Openverse/Europeana; `licence_page` hoặc `tracked_copy` cho stock |
| `file.source_url` | có | qua `scrub`; với Coverr bỏ hẳn query string (token gắn với khoá) |
| `file.source_sha256` | có, trừ phim đọc HTTP range (IA, NASA) | khi null phải có `file.local_sha256` |
| `cut` | có với video | `{"start", "dur", "speed", "fit", "audio": "removed"}`; stock: `start` = điểm giữa trừ 3 s, `speed` 0.8 |
| `modifications` | có (có thể rỗng) | từ vựng: `resize`, `cut`, `speed`, `crop`, `scale`, `audio_removed` |
| `flags.ai_generated`, `flags.premium` | có với stock | giá trị tại thời điểm tải |
| `flags.risk` | có với `pdvideo` | chuỗi `credit_note` khi khớp `hf_pdvideo.RISK` |

Trong `<id>.render.json`, mỗi phần tử `media_evidence` là bản ghi trên cộng `line`. File này được `hf_cleanup` giữ, nên bằng chứng của video sống lâu hơn cache.

## 5. Thứ tự nguồn và lý do (số đo 03/12)

Ảnh tĩnh, theo profile:

| Profile, vai | Thứ tự | Lý do |
|---|---|---|
| `bud_ancient` CHAR, INSERT | Met, Smithsonian, Japan Search, Cleveland, Rijks, Commons | Thế giới Ấn Độ cổ cần tượng/phù điêu do bảo tàng tự chụp (an toàn với luật ảnh 3D). Smithsonian "Buddha" 131 ảnh CC0 ở đơn vị nghệ thuật (NMAA 91), 3600 px. ガンダーラ 57 bản ghi ColBase. Commons xếp sau vì ảnh tượng do người ngoài chụp chỉ có nhãn PD-Art là không đủ. |
| `bud_ancient` SYMBOL | Smithsonian, Met, Rijks, Japan Search (仏塔 24, 仏伝 19) | Rijks "Borobudur" 28 kết quả theo mô tả, mẫu 12/12 PD. Đổi loại: `public` trước `pexels` vì Pexels ở thế giới cổ chỉ được truy vấn thiên nhiên. |
| `bud` CHAR | Smithsonian, Japan Search, Met, Cleveland, Commons | 釈迦 98/100, 羅漢 100, 観音 95, 阿弥陀 100, 地蔵 98 (ColBase, đủ quyền, từ khoá có trong tiêu đề). |
| `bud` SYMBOL | Japan Search (蓮 100, 曼荼羅 100, 経典 100), Smithsonian, Met | Yield cao nhất mọi nguồn đã đo. |
| `fs` INSERT, SYMBOL | Japan Search theo chủ đề (香炉 100, 暦 89, 十二支 32, 干支 21, 銅鼓 15, 安南 21, 八卦 10), Met, Cleveland, Smithsonian, Commons, Wellcome | Smithsonian cho FS yếu: "zodiac" 71 toàn Cooper Hewitt (hoàng đạo phương Tây), "Vietnam"/"incense" toàn hiện vật dân tộc học. Rijks "compass" là la bàn hàng hải, không đưa vào. |
| `fs` ESTAB, PLACE | Commons, Europeana, Rijks, Openverse | Ảnh Đông Dương 1900 nằm ở Commons (gồm kho British Library) và Europeana (Tropenmuseum, KITLV). Rijks: Annam 6, Hanoi 5, Tonkin 3. Japan Search 安南/仏印 phần lớn là sách NDL, để catalog tuyển tay. |
| mọi profile | Openverse cuối, không cho CHAR/INSERT, lọc từ chỉ người | Ảnh Flickr hiện đại: rủi ro quyền chân dung. |
| mọi profile | AIC không có trong thứ tự | Ảnh tối đa 843 px. |

Trong một bài, ba nguồn đầu được xoay theo số lần đã dùng (ít trước).

Video stock:

| Profile | Thứ tự xoay | Lý do |
|---|---|---|
| `fs`, `bud` | Pixabay, Pexels, Coverr | Pixabay 183 đến 11.579 kết quả/truy vấn và có `tags` để lọc tôn giáo khác, lọc AI. Pexels là chốt chắc chắn chạy được từ máy này. Coverr kho nhỏ (núi sương 21/21, lúa 3/3), mạnh ở thiên nhiên, điều khoản cấm claim Content ID. |
| `bud_ancient` | Pixabay, Coverr, Pexels | Chỉ cảnh thiên nhiên; Coverr hợp nhất. |

Xoay theo chỉ số clip nên ba nhà chia đều khi cùng sống. Nhà nào chết (Pixabay hôm nay) thì phần của nó dồn sang nhà kế. Với bộ trần `proposed_1203`, không nhà nào vượt 12 % giây của bài.

`COMMUNITY_OPENING` giữ nguyên `{("pexels","video"), ("public","pdvideo")}`: clip stock mọi nhà và phim Lumière tuyển tay đều vào được 0–40 s của FS.

Chống lặp giữa các tập: asset cộng đồng đã dùng trong 40 tập gần nhất cùng kênh (theo `visual_ledger`, ghi lúc QA duyệt) coi như đã dùng. Hết ứng viên mới thì nguồn kế, cuối cùng về AI. Giới hạn đã biết: hai bài cùng dựng song song, chưa duyệt QA, có thể chọn trùng; chấp nhận, vì `qa_gate` duyệt bài sau sẽ thấy ở sổ.

## 6. Ngoại tuyến, cache, giới hạn, thử lại

| Nguồn | Khoá sổ | Giới hạn công bố | Giãn cách | Thử lại | Cache tìm | Cache file |
|---|---|---|---|---|---|---|
| Met, Cleveland | `met:shared`, `cma:shared` | không công bố | như hiện có | như hiện có | 7 ngày | `chunks_cache/museum/` |
| Smithsonian | `smithsonian:shared` | 1.000 lệnh/giờ/khoá | không | 2 lần, 2 s; 429 ném ngay | 7 ngày | `chunks_cache/museum/si_*` |
| Japan Search | `japansearch:shared` | không công bố | 0,3 s | 2 lần | 7 ngày | `chunks_cache/museum/jps_*` |
| Rijksmuseum | `rijksmuseum:shared` | không công bố, hay lỗi tạm khi gọi dồn | 0,2 s | 2 lần | 7 ngày | `chunks_cache/museum/rijks_*` |
| Commons | `commons:shared` | 429 khi dồn | 0,3 s (sẵn có) | sẵn có (6 lần) | 7 ngày | `chunks_cache/commons/` |
| Openverse | `openverse:shared` | ẩn danh, thấp | sẵn có | sẵn có | 7 ngày | `chunks_cache/openverse/` |
| Wellcome, Europeana | `wellcome:shared`, `europeana:shared` | theo khoá | sẵn có | sẵn có | 7 ngày | `chunks_cache/extmedia/` |
| Pexels | `pexels:shared` | theo khoá | sẵn có | sẵn có | không (như cũ) | `beat_assets/pexels_long/` |
| Pixabay | `pixabay:shared` | 100 lệnh/60 s; buộc cache 24 h | 0,7 s | 2 lần; 429/403 ném ngay | 24 h | `beat_assets/stock_video/pixabay/` |
| Coverr | `coverr:shared` | không công bố | 1 s | 2 lần | tới 0 h UTC | `beat_assets/stock_video/coverr/` |

- Không `--online`: `fill`/`clips` không gọi mạng, chỉ catalog (hành vi hôm nay). Test dùng `PUBLIC_RESOLVER`, `STILL_ADAPTERS`, `PREFETCH`.
- Có `--online` mà mạng chết: cache tìm còn thì dùng (kể cả quá hạn); không còn thì nguồn kế; hết nguồn thì `community_miss`, beat về AI hoặc `FALLBACK` như #617. `fill` không bao giờ dừng vì một nguồn.
- Render: file đã đóng băng trong cache thì không cần mạng. Clip chưa có: xoay nhà, nhà chết thì nhà kế, hết nhà mới báo lỗi như Pexels hôm nay.
- Thiếu khoá: nguồn coi như chưa sẵn sàng, in một dòng mỗi lượt chạy, không ghi sổ.
- Mọi dòng in, lý do ghi sổ, URL trong sidecar đều qua `scrub`.
- `stock_video/` nằm trong `beat_assets` nên theo luật dọn 45 ngày của `hf_cleanup`. `licence_snapshots/` và `public_search/` nằm ngoài, không bị dọn.

## 7. Kế hoạch thử

Mọi test trong `tests/`, chạy `.venv/bin/python -m pytest`, không mạng, không khoá thật, không ffmpeg/tesseract. Khuôn giả mạng như `tests/test_hf_museum.py` (`monkeypatch.setattr(mod.urllib.request, "urlopen", …)`, `time.sleep` thành no-op). Khoá giả: `monkeypatch.setattr(stock_image, "ENV_FILE", tmp/".env")` với giá trị `"SECRET-…"`. Sổ: `SOURCE_CAPACITY`, `MEDIA_BLOCKLIST` trỏ `tmp_path`. Cache: `monkeypatch.setattr(mod, "CACHE", tmp_path)`. Phản hồi mẫu viết ngay trong test, cắt gọn theo hình dạng ở mục 2.

`tests/test_stock_image_env_key.py`
- `test_env_key_doc_file_va_uu_tien_bien_moi_truong`: file có `X=abc`, env có `X=def` thì trả `def`; không có cả hai thì `None`.
- `test_load_keys_giu_chu_ky_cu`: vẫn trả `(pexels, pixabay)`.

`tests/test_hf_evidence.py`
- `test_credit_la_str_va_mang_evidence`: `json.dumps`, `==`, `.split` như str; `.evidence` đúng.
- `test_scrub_che_khoa_trong_url_va_loi`: `api_key=`, `wskey=`, `key=`, `token=` thành `***`.
- `test_licence_chuan_hoa_va_chan_nc_nd`: CC BY-SA 4.0 ra `by-sa` + bắt buộc ghi công; "CC BY-NC" ném `ValueError`.
- `test_snapshot_theo_noi_dung_khong_ghi_trung`: hai lần cùng payload ra một file, cùng sha.
- `test_record_du_truong_va_validate`: thiếu `page_url` thì `validate` báo; `source_bytes=None` cần `local_sha256`.
- `test_description_lines_day_du_va_gon`: BY-SA có `modifications` ra ghi chú chỉnh sửa; CC0 bản gọn gom theo nguồn; stock gom tác giả, giữ 12 tên.

`tests/test_hf_museum_new_sources.py`
- `test_si_chi_nhan_cc0_don_vi_nghe_thuat_du_co`: hàng NMNHBOTANY, hàng thiếu `usage`, hàng ảnh 800 px bị loại; URL tìm có `unit_code:(` và `online_media_type`.
- `test_si_info_kiem_lai_giay_phep_luc_tai`: `/content/` trả không CC0 thì `ValueError`.
- `test_si_khong_lo_khoa_khi_loi`: giả 429; chuỗi in ra và sidecar không chứa `SECRET`.
- `test_jps_chi_cobas_quyen_mo_va_tu_khoa_trong_tieu_de`: `incr`, `dignl`, tiêu đề không chứa từ khoá, tiêu đề có 春画 đều bị loại; URL có `f-rights=com` và `f-db=cobas`.
- `test_jps_anh_goc_bo_slideshow_s_va_credit_colbase`: `img` không còn `slideshow_s/`; credit có "ColBase (https://colbase.nich.go.jp/)"; `evidence.licence.attribution_required` đúng.
- `test_jps_ndl_can_so_trang`: `jps:dignl-1` ném lỗi; `jps:dignl-1#5` lấy canvas thứ 5.
- `test_rijks_ba_buoc_va_chi_public_domain`: `subject_to` là InC thì loại; PDM thì ra `access_point`; mọi lệnh có `Accept: application/ld+json`.
- `test_search_strict_nem_loi_nguon`: `strict=True` ném; mặc định vẫn nuốt và in (test cũ `test_search_met_hong_khong_lam_mat_aic` giữ xanh).
- `test_search_mac_dinh_van_ba_nguon_cu`: không truyền `sources` thì không gọi si/jps/rijks.
- `test_fetch_ghi_evidence_va_cache_cu_van_doc_duoc`: sidecar mới có `evidence` hợp lệ; sidecar cũ chỉ có `credit` trả `Credit` với `evidence None`.

`tests/test_hf_extmedia_key.py`
- `test_europeana_dung_khoa_trong_env_file`: URL có `wskey=SECRET-…`; không có khoá thì `api2demo`.
- `test_search_strict`.

`tests/test_source_capacity.py` (thêm)
- `test_nguon_cong_dong_khong_cong_vao_capacity_ai`: `capacity("fs")` trước và sau khi thêm dòng registry bằng nhau; `IMAGE_SOURCES` không chứa `smithsonian`.
- `test_moi_nguon_cong_dong_co_dong_registry`: mọi tên trong `PUBLIC_STILL_ORDER`, `STOCK_VIDEO_ORDER` có trong registry và đọc ra `ok` khi sổ trống.
- `test_guard_429_va_cloudflare_thanh_limited`: HTTPError 429; HTTPError 403 có `cf-mitigated`; lần gọi kế `SourceDown` mà không chạy `fn`.
- `test_guard_401_thanh_blocked_5xx_dem_3_lan`.
- `test_guard_valueerror_khong_ghi_so`.
- `test_ready_thieu_khoa_hoac_tat`: `coverr` (`enabled False`) không sẵn sàng.

`tests/test_media_plan_public_sources.py`
- `test_thu_tu_nguon_theo_profile_va_vai`: adapter giả ghi lại thứ tự gọi; `fs/PLACE` gọi `commons` trước; `bud/CHAR` gọi `smithsonian` trước.
- `test_xoay_ba_nguon_dau_theo_so_lan_da_dung`.
- `test_nguon_down_nhuong_nguon_ke_va_khong_goi_lai`: adapter đầu ném `SourceDown`; beat vẫn có ảnh từ nguồn hai; beat sau không gọi lại nguồn đầu.
- `test_prefetch_hong_hoac_anh_nho_thi_ung_vien_ke`: `PREFETCH` trả ảnh 843 px rồi ảnh 2000 px.
- `test_anh_doc_khong_ghi_layout_va_bi_loai_o_beat_can_chuyen_dong`.
- `test_trung_dhash_giua_hai_nguon_bi_bo`.
- `test_truy_van_ja_theo_chu_de_roi_mac_dinh_vai`: lời "đốt nén hương trên bát hương" ra 香炉; `fs` không có chủ đề thì không gọi `japansearch`; `bud_ancient` không nhận 釈迦.
- `test_blocklist_va_so_cai_loai_ung_vien`: id trong `MB.ids`, tiêu đề dính từ cấm, ref có trong `VISUAL_LEDGER_REFS` đều bị bỏ.
- `test_cache_tim_dung_lai_va_dung_cache_cu_khi_mang_loi`.
- `test_offline_khong_goi_adapter`: `ONLINE=False` thì adapter không được gọi.
- `test_catalog_trong_repo_ton_trong_max_dur_va_risk`: mục `risk` bị bỏ; `hold 12 s` bỏ mục `max_dur 10`; `dur` trả ≤ 10; mục `profiles ["fs"]` không tới `bud`.
- `test_pd_films_indochine_hop_le`: file JSON trong repo: mọi mục `kind pdvideo`, `dur ≤ 10`, `profiles == ["fs"]`, `ref` qua `hf_pdvideo.parse_ref`.

`tests/test_hf_stockvideo.py`
- `test_pixabay_loc_ai_doc_va_do_phan_giai`: ba hit theo mẫu thật (đền 4K ngang, chùa dọc, đền ISKCON); chỉ hit đầu qua; bản chọn là `small` 1920×1080.
- `test_bud_loai_ton_giao_khac_theo_tags`: `acceptable` trả lý do cho `hindu`, `shiva`, `krishna`, `iskcon`, `jain`, `church`, `mosque`.
- `test_fs_loai_dia_danh_ngoai_va_bud_ancient_loai_canh_hien_dai`.
- `test_pixabay_cache_24h`: lần hai trong 24 h không gọi mạng; quá 24 h gọi lại.
- `test_pixabay_cloudflare_thanh_source_down`: 429 thân "Just a moment…" ra `SourceDown`, sổ `pixabay:shared` là `limited`.
- `test_coverr_bearer_va_loc_premium_ai_doc`: header `Authorization: Bearer SECRET-…`; hit premium, AI, dọc bị loại; `duration` dạng chuỗi được đọc.
- `test_coverr_bang_chung_khong_chua_token`: `evidence.file.source_url` không có query string; sidecar không chứa `SECRET`.
- `test_fetch_ghi_source_json_co_evidence_va_cut`: `_slow_video` giả; `cut.speed == 0.8`; `flags.ai_generated is False`.
- `test_fetch_bo_id_da_dung_va_file_trung`: `avoid_ids={"pixabay:1"}` thì lấy hit kế.

`tests/test_pexels_long_rotation.py`
- `test_khong_stock_order_thi_y_nhu_cu`: chỉ gọi `fetch` Pexels; kết quả bằng bản trước thay đổi.
- `test_xoay_nha_theo_chi_so_clip`: ba clip, thứ tự `("pixabay","pexels","coverr")` (fetch giả) ra ba nhà khác nhau; `spec["provider"]` vẫn `"pexels"`, `stock_source.provider` đúng.
- `test_nha_chet_nhuong_nha_ke`: Pixabay ném `SourceDown`; mọi clip vẫn đóng băng; Pixabay chỉ bị gọi một lần.
- `test_tran_moi_nha_theo_giay`: `per_source_cap` nhỏ thì nhà đầy bị bỏ qua.
- `test_frozen_asset_nhan_thu_muc_stock_video_va_chan_ngoai_cache`.
- `test_stock_sidecar_co_provider`.
- `test_slow_video_max_h_none_giu_lenh_cu`: chụp `subprocess.run`; không có `scale=` khi `max_h=None`.

`tests/test_upload_long_evidence_credits.py`
- `test_render_cu_khong_evidence_mo_ta_khong_doi`: ba test cũ trong `test_upload_long_pexels_credits.py` giữ xanh, không sửa.
- `test_evidence_ra_dinh_dang_moi`: có "Tư liệu hình ảnh:", dòng `• Smithsonian … (CC0 1.0): https://…`.
- `test_by_sa_co_ghi_chu_chinh_sua`.
- `test_credit_khong_co_evidence_van_duoc_ghi_theo_kieu_cu`: lẫn hai loại, không dòng nào bị lặp.
- `test_ban_gon_gom_stock_giu_tung_dong_bat_buoc_ghi_cong`.
- `test_ban_gon_khong_con_cau_tren_khung_hinh`.

`tests/test_bridge_media_evidence.py`
- `test_resolve_media_stock_credit_theo_provider`: `stock_source.provider = "pixabay"` ra "Pixabay: … (…)"; Pexels ra đúng chuỗi cũ.
- `test_media_evidence_song_song_media_credits`: fetcher giả trả `Credit` có evidence; kết quả bridge có `media_evidence` với `line`.

`tests/test_visual_ledger.py` (thêm, hoặc file mới nếu chưa có)
- `test_entry_ghi_community_refs`: plan có `museum`, `commons`, `ext`, `pdvideo` + `.stock.json` có `provider pixabay`.
- `test_community_refs_cua_so_40_tap_cung_kenh`; `test_pexels_ids_khong_doi`.

`tests/test_media_blocklist.py` (thêm)
- `test_caption_chu_nhat_so_chuoi_con`; `test_add_doan_kind_id_cho_nguon_moi`.

`tests/test_shotlist_rebalance.py` (thêm)
- `test_caps_set_current_bang_so_cu`: `REBALANCE_CAPS` bằng đúng ba dòng trước PR (so từng khoá cũ).
- `test_caps_proposed_1203`: `monkeypatch` `CAPS_SET`; `pexels_video .22`, `stock_video_per_source .12`, `fs.pdvideo .08`.
- `test_rebalance_ghi_stock_order`; `test_shotlist_cu_khong_stock_order_van_validate`.
- `test_bud_ancient_symbol_thu_public_truoc`; `test_fs_va_bud_giu_thu_tu_cu`.

`test_hf_pdvideo.py` (gốc repo, thêm)
- `test_universal_newsreels_la_pd_co_can_cu`; `test_ia_tu_khai_van_bi_chan` (test cũ giữ xanh).

Nghiệm thu tay sau khi merge (Lead, có mạng, không đưa vào CI):

- [ ] `hf_museum.py search --src si "Buddha"`, `--src jps "釈迦"`, `--src rijks "Borobudur"` ra kết quả; `fetch` một ref mỗi nguồn, mở sidecar thấy `evidence`.
- [ ] `source_capacity.py status --channel fs` liệt kê nguồn cộng đồng; `pixabay:shared` thành `limited` sau một lượt `fill --online` (Cloudflare), bài vẫn fill xong.
- [ ] Một bài FS và một bài BUD: `rebalance --write` rồi `fill --online --write`; đếm ảnh theo nguồn, không nguồn nào quá nửa số ảnh công cộng.
- [ ] Render một bài, mở `<id>.render.json` thấy `media_evidence`; `upload_long --dry-run` in khối "Tư liệu hình ảnh:" dưới 5000 byte.
- [ ] `grep` khoá thật trong `chunks_cache/**/*.json`, `output/cl_staging/long/out/*.json`, `source_capacity.json`: không có.
- [ ] Render lại một bài đã đăng (shotlist không có `stock_order`): `.stock.json` và mô tả không đổi.
- [ ] Chạy cả test gốc repo và `tests/` trước PR.

## 8. Thứ tự làm: 2 PR

**PR 1: ảnh tĩnh cộng đồng vào đạo diễn** (mục A, B, phần ảnh của D, F, G). Không đụng đường render.

1. `stock_image.env_key`; `hf_evidence.py`.
2. `rebalance_config.py`: dòng registry cộng đồng, `PUBLIC_*`, `JPS_*`, `SI_*`, `COMMUNITY_FIRST_BY_PROFILE`, `COMMUNITY_REUSE_WINDOW`.
3. `source_capacity.py`: `SourceDown`, `classify_exc`, `guard`, `ready`.
4. `hf_museum.py` (si, jps, rijks, `strict`, evidence); `hf_extmedia.py` (khoá, `strict`, evidence); `hf_commons.py`, `hf_openverse.py` (evidence).
5. `media_plan.py`: `STILL_ADAPTERS`, `_public_online` mới, `_catalog` nhiều file + `hold`, `Realiser` (ảnh dọc, `public_used`); `visual_ledger.community_refs`; `media_blocklist` (CJK, tiền tố id); `shotlist._community_options` theo profile.
6. Test PR 1; cập nhật skill `long-video` (bước `fill --online`, danh sách nguồn) và `library/cards/cong_cu` nếu có thẻ `hf_museum`.

Sau PR 1, credit của nguồn mới vẫn tới mô tả qua đường chuỗi cũ (nhánh `other`), đủ ghi công ColBase.

**PR 2: video cộng đồng, bằng chứng tới mô tả, trần chờ duyệt** (mục C, phần còn lại của D, E).

1. `hf_stockvideo.py`; `pexels_long` (`_slow_video(max_h)`, `frozen_asset`, `stock_sidecar`, `prepare` xoay nhà); `hf_batch_render` truyền `stock_order`; `shotlist.rebalance` ghi `stock_order`.
2. `rebalance_config.py`: `CAPS_SET` + `_CAPS`, `STOCK_*`, dòng registry clip.
3. `library/public_catalog/pd_films_indochine.json`, `library/licences/*.md`; `hf_pdvideo` (`universal_newsreels`, evidence).
4. Bridge + `hf_batch_render` (`media_evidence`); `upload_long.credits`.
5. Test PR 2; skill `long-video` + `long-packaging` (mẫu khối ghi công mới).

PR 2 phụ thuộc PR 1 ở `hf_evidence`, `guard`, `community_refs`.

## 9. Không đổi

- Thuật toán `shotlist.rebalance` (ngoài một khoá `stock_order` và tra thứ tự theo profile), `KEEP_ORDER`, `FALLBACK`, `COMMUNITY_OPENING`, mọi ngưỡng cổng (nhịp 120 s, O1/O3, dHash, chuỗi nguồn, sàn AI).
- Kind media trong plan và nhánh tương ứng của bridge; `provider: "pexels"` trong plan; chuỗi credit Pexels; tên file cache hiện có.
- Mặc định của `hf_museum.search` (ba nguồn cũ), luật giấy phép của Commons/Openverse/extmedia, `ia_verdict` (chỉ thêm một bộ sưu tập).
- Giá trị trần đang chạy (`CAPS_SET = "current"`).
- Plan, shotlist, `.render.json`, `.stock.json` của bài đã render.
- `library/media_blocklist.json` (không thêm, không định dạng lại), `creator_v2/`, `video_tool_clone/`, `tools/long_media_mix.py`.
- Không thư viện pip mới, không gọi LLM, không Playwright.

## 10. Câu hỏi cho PO (3)

1. **Duyệt bộ trần `proposed_1203`?** Video stock chung .15 lên .22, mỗi nhà ≤ .12, `pdvideo` FS .05 lên .08. Đề xuất: duyệt cho `fs` và `bud` sau một bài pilot mỗi kênh; `bud_ancient` giữ .15 (chỉ cảnh thiên nhiên, tăng stock dễ lộ hiện đại). Lưu ý trần tổng `pexels` (.28/.25) không đổi, nên video stock tăng thì ảnh stock giảm tương ứng.
2. **Bật Coverr?** Trang API viết miễn phí "as long as you don't… use the videos for commercial use", trang licence lại cho dùng thương mại. Đề xuất: giữ `enabled: False`, PO gửi một email xin Coverr xác nhận bằng văn bản cho kênh bật kiếm tiền; có thư thì đổi một chữ trong registry. Trong lúc chờ, Pexels + Pixabay đủ dùng.
3. **Hiện vật Nhật/Trung trên hai kênh?** ColBase là nguồn yield cao nhất nhưng là hiện vật trong bảo tàng Nhật. Đề xuất: FS chỉ dùng cho vật thể theo chủ đề (lư hương, lịch, 12 con giáp, bát quái, trống đồng, gốm An Nam) ở vai INSERT/SYMBOL, không dùng cho cảnh và người; BUD thường dùng tranh, tượng Phật Nhật cho CHAR/SYMBOL; BUD Ấn Độ cổ chỉ dùng hiện vật Gandhara và tháp. Thiết kế đang đặt đúng như đề xuất này.

# Mở rộng kho ảnh tĩnh cộng đồng (không AI), hợp lệ cho kênh BẬT kiếm tiền: BUD + FS

Ngày 03/12/2026. Phạm vi: chỉ ảnh tĩnh, chỉ giấy phép PD / PDM / CC0 / CC BY / CC BY-SA, hoặc điều khoản riêng của tổ chức có ghi rõ cho phép dùng thương mại. Loại NC, ND, "chỉ biên tập", "chỉ cá nhân/giáo dục", và mọi nguồn bắt trả phí khi dùng thương mại.

Số liệu thô kèm URL truy vấn chính xác: `docs/research/2026-12-03-community-sources-stills.yield.json`.

Không đọc `.env` hay khoá nào. Chỉ dùng truy cập công khai: `DEMO_KEY` của api.data.gov, hoặc API không cần khoá. Không sửa code repo.

## 0. Tóm tắt cho Lead

- **Năm nguồn nên tích hợp tiếp:**
  1. Smithsonian Open Access (gồm National Museum of Asian Art, tức Freer|Sackler cũ).
  2. Japan Search API. Đây là cửa vào ColBase (4 bảo tàng quốc gia Nhật) và NDL Digital (sách cổ hết hạn bảo hộ).
  3. Rijksmuseum (Linked Art API).
  4. Minneapolis Institute of Art (Mia). Cần xác nhận câu chữ điều khoản trước khi bật.
  5. National Palace Museum Đài Bắc, Open Data (CC BY 4.0). Giấy phép rõ nhất nhóm Á Đông nhưng không có API.
- **Cách cắm vào hệ thống:** director hiện chỉ đi `hf_museum.search()` (`tools/long/media_plan.py::_public_online`). Thêm nguồn mới vào `hf_museum.SOURCES` và `hf_museum._info()` là beat "public" tự hưởng, không phải sửa director.
- **Phát hiện lớn nhất:** tìm bằng **tiếng Nhật** qua Japan Search cho độ liên quan và số lượng cao nhất cho cả hai kênh. Ví dụ, trong 100 kết quả đầu đã lọc "cho phép thương mại": 釈迦 98, 八卦 95, 十二支 94, 香炉 100, 暦 100, 羅盤 50 (toàn sách la bàn phong thuỷ của NDL), 仏印 53, 安南 48. Ngược lại, tìm bằng tiếng Anh trên Japan Search gần như toàn rác.
- **Truy vấn cụm từ dài trả rất ít ở mọi bảo tàng.** Ví dụ "Gandhara relief", "Buddha life relief", "Chinese almanac", "luopan". Truy vấn một từ khoá trả nhiều hơn hẳn: Smithsonian "Buddha" 124, "zodiac" 108; Rijks "Borobudur" ~117, "Buddha" ~70; Mia "Buddha" 138, "Vietnam" 102. Vì vậy `search()` mới nên tách truy vấn thành từ khoá lõi.
- **Smithsonian có nhiễu lớn từ tiêu bản khoa học (NMNH).** Ví dụ "Hanoi" 411 và "bagua" 901 ảnh CC0 gần như toàn tiêu bản thực vật; "Bagua" còn là tên một tỉnh ở Peru. Bắt buộc lọc theo `unitCode`.
- **Loại hẳn**, vì điều khoản cấm hoặc thu phí dùng thương mại:
  - Harvard Art Museums: API chỉ cho phi thương mại.
  - Digital Silk Road / Toyo Bunko: chỉ cho dùng riêng tư.
  - Gallica/BnF: dùng thương mại phải trả phí.
- **Không dùng làm nguồn tự động:**
  - Flickr API: key thương mại phải xin phép. Ảnh British Library đã có 90.409 file trên Commons, tức đã có qua `hf_commons`.
  - Unsplash: cấm gom ảnh để tái tạo dịch vụ.
  - Pixabay: ảnh stock, ≤1280 px nếu chưa được duyệt.

## 1. Kết quả đo thực nghiệm (cùng một bộ truy vấn)

Ngưỡng: cạnh dài ≥ 1600 px. Cách đọc từng ô:

- **Smithsonian / Mia / SMK:** `qua lọc giấy phép và ≥1600px / qua lọc giấy phép / tổng hit`. Smithsonian quét tối đa 1000 bản ghi đầu; Mia tối đa 500.
- **Rijksmuseum:** `ước lượng (đạt/đã kiểm mẫu)`. Đã tìm theo title + description, `imageAvailable=true`; kiểm tối đa 12 bản ghi mỗi truy vấn (giấy phép ở `VisualItem.subject_to`, kích thước ở IIIF `info.json`).
- **Japan Search (EN):** `khớp chặt trong top 100 (tổng hit)`. "Khớp chặt" là bản ghi chứa đủ mọi từ khoá. Phải đo kiểu này vì tổng hit tiếng Anh rất nhiễu, ví dụ "Tonkin" 585.918 hit.
- "HTTP 429" nghĩa là DEMO_KEY hết hạn mức, chưa đo được.

| Nhóm | Truy vấn | Smithsonian | Rijksmuseum | Mia | SMK | Japan Search (EN) |
|---|---|---|---|---|---|---|
| BUD | Gandhara relief | 0 / 0 / 5 | 1 (1/1 mẫu) | 0 / 0 / 0 | 0 / 0 / 0 | 0/100 (tổng 2067) |
| BUD | Ajanta | 1 / 1 / 54 | 0 (0/0 mẫu) | 0 / 0 / 0 | 0 / 0 / 0 | 0/100 (tổng 20437) |
| BUD | Jataka | 0 / 0 / 28 | 0 (0/0 mẫu) | 0 / 0 / 0 | 0 / 0 / 0 | 0/100 (tổng 124509) |
| BUD | Buddha life relief | 1 / 1 / 7 | 0 (0/0 mẫu) | 0 / 0 / 0 | 0 / 0 / 0 | 0/100 (tổng 1227) |
| BUD | Borobudur relief | 0 / 0 / 8 | 3 (3/3 mẫu) | 0 / 0 / 0 | 5 / 5 / 5 | 0/100 (tổng 2441) |
| BUD | Bodhi tree | 3 / 3 / 7 | 1 (1/1 mẫu) | 3 / 3 / 3 | 0 / 0 / 0 | 10/100 (tổng 2346) |
| BUD | Buddhist monk alms | 0 / 0 / 1 | 0 (0/0 mẫu) | 2 / 2 / 2 | 0 / 0 / 0 | 8/100 (tổng 132) |
| FS | compass geomancy | 0 / 0 / 0 | 0 (0/0 mẫu) | 0 / 0 / 0 | 0 / 0 / 0 | 0/100 (tổng 646) |
| FS | luopan | 0 / 0 / 0 | 0 (0/0 mẫu) | 0 / 0 / 0 | 0 / 0 / 0 | 0/100 (tổng 799) |
| FS | bagua | 901 / 901 / 1829 | 0 (0/0 mẫu) | 1 / 1 / 1 | 0 / 0 / 0 | 0/100 (tổng 19215) |
| FS | Chinese almanac | HTTP 429 | 0 (0/0 mẫu) | 0 / 0 / 0 | 0 / 0 / 0 | 0/100 (tổng 1646) |
| FS | zodiac animal painting | HTTP 429 (chưa đo) | 0 (0/0 mẫu) | 0 / 0 / 0 | 0 / 0 / 0 | 0/100 (tổng 6185) |
| FS | Tonkin | HTTP 429 (chưa đo) | 3 (3/3 mẫu) | 0 / 0 / 2 | 0 / 0 / 0 | 2/100 (tổng 585918) |
| FS | Annam | HTTP 429 (chưa đo) | 6 (6/6 mẫu) | 1 / 1 / 1 | 0 / 0 / 0 | 0/100 (tổng 118450) |
| FS | Indochine | HTTP 429 (chưa đo) | 0 (0/4 mẫu) | 0 / 0 / 0 | 0 / 0 / 0 | 1/100 (tổng 118331) |
| FS | Vietnamese village | HTTP 429 (chưa đo) | 0 (0/1 mẫu) | 0 / 0 / 0 | 0 / 0 / 0 | 0/100 (tổng 1067) |
| FS | incense altar | HTTP 429 (chưa đo) | 0 (0/0 mẫu) | 10 / 10 / 12 | 0 / 0 / 0 | 2/100 (tổng 11016) |
| BROAD | Buddha | 124 / 125 / 1234 | 70 (12/12 mẫu) | 138 / 138 / 161 | 37 / 40 / 40 | 79/100 (tổng 5547) |
| BROAD | Gandhara | 0 / 0 / 115 | 4 (4/4 mẫu) | 2 / 2 / 3 | 0 / 0 / 0 | 15/100 (tổng 4523) |
| BROAD | Borobudur | 1 / 1 / 54 | 117 (12/12 mẫu) | 0 / 0 / 1 | 5 / 5 / 5 | 0/100 (tổng 30565) |
| BROAD | zodiac | 108 / 109 / 359 | 15 (12/12 mẫu) | 44 / 45 / 65 | 2 / 2 / 2 | 8/100 (tổng 8544) |
| BROAD | Vietnam | 5 / 5 / 25721 | 0 (0/12 mẫu) | 102 / 102 / 183 | 0 / 0 / 0 | 55/100 (tổng 2075) |
| BROAD | Hanoi | 411 / 411 / 567 | 5 (5/9 mẫu) | 1 / 1 / 2 | 0 / 0 / 0 | 4/100 (tổng 321966) |
| BROAD | compass | 33 / 33 / 2077 | 32 (12/12 mẫu) | 10 / 10 / 12 | 0 / 0 / 0 | 1/100 (tổng 18824) |
| **Tổng 17 truy vấn chuẩn** | | **906**: 901 là nhiễu 'bagua' (tỉnh Bagua, Peru; tiêu bản NMNH); thực ≈5 trên 10/17 truy vấn đo được | **14** | **17** | **5** | xem bảng tiếng Nhật |

| Truy vấn (JA) | Nghĩa | Khớp chặt trong top 100 (đã lọc f-rights=com) | Tổng hit | CSDL chính |
|---|---|---|---|---|
| ガンダーラ | Gandhara | 60 | 91 | cobas:57, dignl:29 |
| ジャータカ | Jataka | 1 | 57 | dignl:33, cobas:2, niigata_banbi_db:1 |
| 本生 | bản sinh (Jataka) | 71 | 475 | dignl:48, cb1:8, cobas:7 |
| 釈迦 | Thích Ca | 98 | 2439 | cobas:95, keioobjecthub:4, ojiya_dna:1 |
| 涅槃 | Niết bàn | 79 | 698 | cobas:32, dignl:28, keioobjecthub:7 |
| 菩提樹 | cây Bồ đề | 65 | 127 | dignl:57, cobas:5, niigata_banbi_db:1 |
| 托鉢 | khất thực | 69 | 148 | dignl:52, cobas:11, saga:3 |
| ボロブドゥール | Borobudur | 2 | 2 | cobas:1, dignl:1 |
| 羅盤 | la bàn phong thuỷ | 50 | 54 | dignl:50 |
| 八卦 | bát quái | 95 | 308 | dignl:69, cobas:10, nij21:7 |
| 暦 | lịch | 100 | 26107 | tfam_art_db:61, cobas:25, keioobjecthub:12 |
| 十二支 | 12 con giáp | 94 | 568 | dignl:54, cobas:17, tokyomuseumcolection:14 |
| 安南 | An Nam | 48 | 703 | dignl:30, cobas:18 |
| 仏印 | Đông Dương thuộc Pháp | 53 | 310 | dignl:96, cobas:1, nda01:1 |
| 香炉 | lư hương | 100 | 939 | cobas:83, nakamura:7, niigata_banbi_db:4 |

Smithsonian: không có truy vấn nào chạy sau khi thêm bộ đếm `unitCode` (hết DEMO_KEY). Nhiễu NMNH được nhận diện qua ví dụ trong `examples` của file JSON.

Ghi chú khi đọc bảng:

- **Smithsonian:**
  - Ví dụ đạt của "Buddha" và "Bodhi tree" là tượng, bia và phù điêu Phật của NMAA và SAAM, ảnh 3500–4200 px.
  - "zodiac" chủ yếu là Cooper Hewitt (CHNDM: hoàng đạo phương Tây, mẫu thêu). Phần dùng được cho FS ít hơn con số.
  - "Hanoi", "Vietnam", "bagua", "compass" lẫn nhiều tiêu bản NMNH và đồ khoa học.
- **Rijksmuseum:** "Vietnam" 0/12 đạt, phần lớn là ảnh thế kỷ 20 còn bản quyền. "Borobudur" đạt 12/12 mẫu với ảnh lớn.
- **Mia:** API trả sẵn `rights_type`, `image_width` và `image_height`, nên lọc được ngay.
- **SMK:** gần như không có tư liệu cho hai chủ đề này.
- **Japan Search, ảnh:** API không trả kích thước. Đo theo mẫu: ColBase ảnh gốc 1409×3000 (bỏ `slideshow_s/` khỏi URL), NDL IIIF 4732×3038.
- **Albert-Kahn (Archives de la Planète)**, đo riêng qua Opendatasoft API:
  - Số bản ghi "Librement réutilisable" (CC0 hoặc CC BY 4.0): "Viêt Nam" 69, Indochine 42, Tonkin 20, Annam 19, pagode 89, bouddh\* 188, autel 386, Inde 496, Angkor 38, Gandhara 0.
  - Ảnh trong open data chỉ 593×800 px nên cột ≥1600 bằng 0.
  - Có 54.998 bản ghi mở. Phần lớn autochrome Bắc Kỳ 1914–1921 không có trong tập này.

## 2. Đánh giá từng nguồn

Cột "Sống?" ghi mã HTTP đo ngày 03/12/2026 từ máy này. Câu trích giấy phép giữ nguyên văn tiếng Anh, hoặc nguyên văn ngôn ngữ gốc kèm diễn giải.

### 2.1 Nguồn sống, đã đo yield

| Nguồn | Giấy phép ảnh (trích nguyên văn + link gốc) | Thương mại / kiếm tiền | Ghi công | API (endpoint, khoá, giới hạn) | Phân giải tối đa | Sống? |
|---|---|---|---|---|---|---|
| **Smithsonian Open Access** (NMAA/Freer\|Sackler, Cooper Hewitt, SAAM…) | "On February 25th, 2020, the Smithsonian released over 2.8 million CC0 interdisciplinary 2-D and 3-D images…"; "License CC0" ([registry.opendata.aws/smithsonian-open-access](https://registry.opendata.aws/smithsonian-open-access/), trang do SI quản lý). Từng ảnh có `online_media.media[].usage.access = "CC0"`; ảnh không có trường này thì KHÔNG dùng. [si.edu/openaccess](https://www.si.edu/openaccess) trả 403 cho máy này và WebFetch | Có (CC0) | Không bắt buộc; nên ghi "Smithsonian, CC0" | `https://api.si.edu/openaccess/api/v1.0/search?q=…&rows=…&api_key=…`. Khoá api.data.gov miễn phí (đăng ký email). DEMO_KEY: "Hourly Limit: 30 requests per IP address per hour", "Daily Limit: 50 requests per IP address per day". Khoá thường: "1,000 requests per hour" ([api.data.gov manual](https://api.data.gov/docs/developer-manual/)). Thực đo: header `x-ratelimit-limit: 10`, dính 429 nhiều lần | JPEG/TIFF gốc, ví dụ 3616×3600, 4214×3619 | 200; 429 khi vượt hạn mức |
| **Japan Search** → ColBase + NDL Digital + … | **ColBase:** "ColBaseに掲載されている情報は、利用規約…にもある通り、出典を明記することで、商用・非商用問わず、申請書も不要で、誰でも無料で利用できます。画像の加工も可能です。" và "政府標準利用規約（第2.0版）に準拠…（クリエイティブ・コモンズ の「CC-BY…」と互換性があります。）". Diễn giải: ghi nguồn là dùng được cả thương mại, không cần xin, được chỉnh sửa; tương thích CC BY. Nguồn: tạp chí Cục Văn hoá Nhật, [bunka.go.jp](https://www.bunka.go.jp/prmagazine/rensai/bunkazai/bunkazai_119.html); trang điều khoản gốc của ColBase là SPA, máy không đọc được. **NDL:** "公開範囲が「インターネット公開（保護期間満了）」となっている場合は、ご自由にご利用いただけます。当館への申請は不要です。" Diễn giải: hết hạn bảo hộ thì tự do dùng, không cần đăng ký ([ndl.go.jp/use/reproduction](https://www.ndl.go.jp/use/reproduction)). Bộ lọc `f-rights` có trong [tài liệu API](https://jpsearch.go.jp/static/developer/webapi/) | Có, khi `f-rights=com` và whitelist `contentsRightsType ∈ {pdm, cc0, ccby}`. Ảnh NDL nào cũng phải là "インターネット公開（保護期間満了）" | ColBase: bắt buộc ghi nguồn. NDL: không bắt buộc, nên ghi | `https://jpsearch.go.jp/api/item/search/jps-cross?keyword=…&f-rights=com&size=100`, không khoá. Chưa thấy công bố giới hạn tốc độ | ColBase ~3000 px; NDL IIIF ~4700 px | 200 |
| **Rijksmuseum** | "you will find a Public Domain or Creative Commons Zero (CC0) Public Domain Dedication under the copyright notice"; "can be freely used, including for commercial purposes, without needing to request permission"; với CC BY 4.0: "acknowledge the Rijksmuseum as the source" ([data.rijksmuseum.nl/policy](https://data.rijksmuseum.nl/policy)). Từng ảnh có `subject_to` = PDM 1.0 | Có | Không bắt buộc với PD/CC0 ("credit the Rijksmuseum… even if this is not required"). Bắt buộc với CC BY | Tìm: `https://data.rijksmuseum.nl/search/collection?title=…|description=…&imageAvailable=true`. Chi tiết: Linked Art `https://id.rijksmuseum.nl/{id}` → VisualItem → DigitalObject → IIIF (micr.io). Không khoá; không thấy công bố giới hạn; có lỗi tạm thời khi gọi dồn | IIIF `full/max`, ví dụ 4992×6666 | 200 |
| **Minneapolis Institute of Art (Mia)** | **UNKNOWN, chưa trích được nguyên văn.** Trang điều khoản trả 429. Tìm kiếm cho thấy hai trang chính thức: [open-access](https://collections.artsmia.org/info/open-access) (ảnh PD tải bản lớn, theo đoạn trích tìm kiếm) và [copyright-and-image-access](https://new.artsmia.org/copyright-and-image-access/) (theo đoạn trích tìm kiếm: "limited non-commercial and educational purposes") | Tác phẩm PD thì về luật là tự do, nhưng **phải đọc tay điều khoản trước khi bật** | UNKNOWN | `https://search.artsmia.org/{q}?size=…`, không khoá. Trả `rights_type`, `image_width`, `image_height` | Ví dụ 6795×8494 | 200 (search); 429 (trang điều khoản) |
| **SMK – National Gallery of Denmark** | Theo tìm kiếm: SMK từ bỏ quyền trên ảnh chụp tác phẩm PD, dùng CC0 từ 2015, đổi nhãn sang PDM năm 2024 ([smk.dk/en/article/smk-open](https://smk.dk/en/article/smk-open), [Commons:SMK](https://commons.wikimedia.org/wiki/Commons:SMK_-_Statens_Museum_for_Kunst)). Trang SMK là SPA nên không trích được nguyên văn. API trả `public_domain` cho từng bản ghi | Có với `public_domain=true` | Không bắt buộc; SMK đề nghị ghi tên tác giả | `https://api.smk.dk/api/v1/art/search/?keys=…&filters=[has_image:true],[public_domain:true]`, không khoá | Có trường `image_width`; đa số ≥1600 | 200 |
| **Albert-Kahn, Archives de la Planète** | Siêu dữ liệu bộ dữ liệu: "Licence Ouverte (Etalab) pour l'index documentaire et soumis à CGU pour les images". Từng bản ghi có `licence_reutilisation_1` ∈ {"Librement réutilisable (CC-00) - Domaine Public", "Librement réutilisable (CC-BY-4.0)", "Non-librement réutilisable (droits réservés)", "non-diffusable"} ([API Opendatasoft](https://opendata.hauts-de-seine.fr/api/explore/v2.1/catalog/datasets/archives-de-la-planete)). Trang CGU `cgu_media` trả 404 | Có với hai nhãn "Librement" | Bắt buộc với CC BY | `…/records?where=search("…")`, không khoá | Open data chỉ 593×800; bản HD: UNKNOWN | 200 |

### 2.2 Nguồn sống nhưng chặn truy cập tự động hoặc cần khoá (chưa đo yield)

| Nguồn | Giấy phép (trích + link) | Thương mại | API / khoá / giới hạn | Phân giải | Sống? |
|---|---|---|---|---|---|
| **Library of Congress** | Tài liệu được đánh dấu "public domain" hoặc "no known copyright restrictions (in which case it may be used freely)". Đồng thời: "You, as a user of Library collections, ultimately have the responsibility for complying with copyright law." ([loc.gov/legal/understanding-copyright](https://www.loc.gov/legal/understanding-copyright/)) | Có với hai nhãn trên. Vẫn tự kiểm quyền chân dung và luật nước sở tại | `https://www.loc.gov/photos/?q=…&fo=json`, không khoá. "Requests per minute: 20", vượt thì bị chặn "1 hour" ([working-within-limits](https://www.loc.gov/apis/json-and-yaml/working-within-limits/)) | Ảnh gốc lớn | **403**: Cloudflare "Just a moment…" chặn mọi `?fo=json` từ máy này và WebFetch. Thử từ IP khác (máy Oracle) |
| **NYPL Digital Collections** | "The Public Domain filter limits results from the API to materials that have no copyright issues…"; `highResLink` ("original, uncropped 8-bit TIFF") chỉ có với tài liệu "No Known U.S. Copyright restrictions" ([api.repo.nypl.org](https://api.repo.nypl.org/)) | Có (PD), nhưng là đánh giá theo luật **Mỹ** | `…/api/v2/items/search?q=…&publicDomainOnly=true`. Token miễn phí; "10,000 requests per day" | TIFF gốc | 401 (thiếu token, đúng như mong đợi) |
| **Yale (LUX / YUAG)** | Trang chính sách trả 403. Theo tìm kiếm, YUAG cho tải ảnh PD không cần xin phép ([rights-and-reproductions](https://artgallery.yale.edu/using-collection/using-images/rights-and-reproductions)). **Nguyên văn: UNKNOWN** | Có lẽ có | `https://lux.collections.yale.edu/api/search/item?q=…` | IIIF | **202** + `x-amzn-waf-action: challenge` |
| **LACMA** | "LACMA is providing high resolution images of these works free of charge and for use without restriction."; kèm "may be subject to other restrictions as well, including rights of privacy and publicity" ([lacma.org terms](https://www.lacma.org/about/contact-us/terms-use)) | Có, với ảnh gắn "Public Domain High Resolution Image Available" | Không có API công khai | Lớn | 200 (web) |
| **Brooklyn Museum** | Không đọc được (429) → UNKNOWN | UNKNOWN | Cần `api_key` | ? | 429 |
| **Walters Art Museum** | Không đọc được (403) → UNKNOWN | ? | ? | ? | 403 |
| **National Gallery of Art (Mỹ)** | Repo dữ liệu gắn CC0-1.0; "Images and media files are not included in the dataset" ([github NGA opendata](https://github.com/NationalGalleryOfArt/opendata)) | Có (ảnh open access) | Không có API tìm; CSV + IIIF. Ít tư liệu Á Đông | IIIF | 403 (site) |
| **Getty Museum** | "With some exceptions, the data available from this API is made available under CC0"; "Many of the linked images are part of Getty's Open Content program… under CC0 — but not all of the images are." ([data.getty.edu docs](https://data.getty.edu/museum/collection/docs/)) | Có với Open Content | Linked Art/SPARQL, không khoá. Ít tư liệu Á Đông | IIIF | 200 |
| **National Palace Museum Taiwan** | "中階圖檔及本網站文字均以「CC授權條款4.0」之CC BY 姓名標示規範，無須申請、不限用途、不用付費即可公開使用". Diễn giải: ảnh 6 MP theo CC BY 4.0, không cần xin, mọi mục đích, miễn phí. Mẫu ghi công bắt buộc: "○○○○○ The National Palace Museum, Taipei, CC BY 4.0 @ www.npm.gov.tw". Ngoại lệ: "但不包括專利權及商標權" (không bao gồm quyền sáng chế và nhãn hiệu) ([theme.npm.edu.tw/opendata](https://theme.npm.edu.tw/opendata/)) | **Có** | Không có API JSON; chỉ có form ASP.NET (POST + token). Trang liệt kê 108.671 mục. `openmuse.npm.gov.tw` không phân giải DNS | 6 MP | 200 (web) |
| **National Museum of Korea (e-museum)** | KOGL loại 1: được dùng thương mại và chỉnh sửa, bắt buộc ghi nguồn ([mcst.go.kr KOGL](https://www.mcst.go.kr/kor/s_open/kogl/koglType.jsp?pTab=01), qua tìm kiếm). Nhưng loại KOGL gán **theo từng ảnh**; [kogl.or.kr](https://www.kogl.or.kr/info/licenseType1.do) không trả lời | Có, chỉ với ảnh gắn loại 1 | `emuseum.go.kr/openapi` trả 500; cần khoá | ? | 500 |
| **Flickr Commons** (gồm British Library) | "no known copyright restrictions"; "PARTICIPATING INSTITUTIONS ARE SHARING THE BENEFIT OF THEIR RESEARCH WITHOUT PROVIDING AN EXPRESSED OR IMPLIED WARRANTY"; "CONDUCT AN INDEPENDENT ANALYSIS OF APPLICABLE LAW BEFORE PROCEEDING WITH A PARTICULAR NEW USE" ([flickr.com/commons/usage](https://www.flickr.com/commons/usage/)) | Ảnh thì được. **API thì không:** "commercial use of the API is allowed only with prior permission" ([Flickr API keys](https://www.flickr.com/services/api/misc.api_keys.html)) | Cần key | Gốc | "Invalid API Key". Ảnh BL đã có 90.409 file trên Commons ([Category](https://commons.wikimedia.org/wiki/Category:Images_from_the_British_Library)) |
| **Pixabay** | "Use Content for free", không bắt buộc ghi công; cấm phân phối "Standalone"; "If Content contains any recognisable trademarks, logos or brands, you cannot use that Content for commercial purposes in relation to goods and services" ([license summary](https://pixabay.com/service/license-summary/)) | Có | Cần key; "100 requests per 60 seconds"; bắt buộc cache 24h; cấm hotlink vĩnh viễn ([API docs](https://pixabay.com/api/docs/)) | `largeImageURL` ≤1280. Ảnh gốc chỉ khi "approved for full API access" | 400 (thiếu key) |
| **Unsplash** | "including for commercial purposes, without permission from or attributing the photographer"; "This license does not include the right to compile images from Unsplash to replicate a similar or competing service." ([unsplash.com/license](https://unsplash.com/license)) | Có, nhưng ảnh stock hiện đại, ít giá trị tư liệu | Cần key | Gốc | 401 |

### 2.3 Loại bỏ (giấy phép không cho dùng thương mại, hoặc không rõ)

| Nguồn | Lý do (trích + link) |
|---|---|
| **Harvard Art Museums** | "The API is for non-commercial use only." ([github harvardartmuseums/api-docs](https://github.com/harvardartmuseums/api-docs)) |
| **Digital Silk Road / Toyo Bunko** | "本サイトで提供する史料については、著作権法で定められた私的利用を越える範囲でのご利用はできません。" Diễn giải: không được dùng vượt phạm vi sử dụng riêng tư. Thêm: "無断転載は固くお断りいたします" ([dsr.nii.ac.jp/toyobunko/license](https://dsr.nii.ac.jp/toyobunko/license/)) |
| **Gallica / BnF** | Trang điều khoản trả 403 với máy. Theo trả lời chính thức của Bộ trưởng trước Quốc hội Pháp: "La réutilisation commerciale de ces contenus est payante et fait l'objet d'une licence." Diễn giải: dùng thương mại phải trả phí và có giấy phép ([assemblee-nationale.fr QE 23878](https://questions.assemblee-nationale.fr/dyn/14/questions/QANR5L14QE23878.pdf); [bnf.fr – utilisation commerciale](https://www.bnf.fr/fr/faire-une-utilisation-commerciale-dune-reproduction)) |
| **EFEO (photothèque)** | Phải liên hệ thư viện ảnh cho mọi yêu cầu sao chụp ([efeo.fr base.php?code=295](https://www.efeo.fr/base.php?code=295), qua tìm kiếm). Không có giấy phép mở → UNKNOWN |
| **Museums of India** | Trang chủ ghi "Copyright © 2020 All Rights Reserved"; `www.museumsofindia.gov.in` không kết nối được → UNKNOWN |
| **Thư viện Quốc gia VN (nlv.gov.vn)** | Không tìm thấy giấy phép mở hay API → UNKNOWN |

## 3. Rủi ro

1. **Quyền chân dung người nhận diện được.** Giấy phép CC hay PD chỉ phủ bản quyền, không phủ quyền chân dung.
   - LACMA: "may be subject to other restrictions as well, including rights of privacy and publicity".
   - Commons: "Consent to be photographed is not consent to use… for commercial or advertising use" ([Commons:Personality rights](https://commons.wikimedia.org/wiki/Commons:Personality_rights)).
   - Ảnh Đông Dương cũ rủi ro thấp. Ảnh nhà sư hay dân làng **hiện đại** (Flickr/Openverse) rủi ro cao. Không dùng cận mặt người thật cho nội dung tiêu cực (bệnh, xui, hạn). `hf_openverse.py` đã có luật này; nên chép sang module mới.
2. **Nhãn hiệu.** Pixabay cấm dùng thương mại ảnh có logo/nhãn hiệu gắn với hàng hoá/dịch vụ. NPM loại trừ quyền sáng chế và nhãn hiệu. Rủi ro thấp với video tư liệu, nhưng tránh để logo nổi bật trong khung.
3. **Ảnh chụp tác phẩm 3D** (tượng, phù điêu Gandhara/Borobudur).
   - Commons: "{{PD-Art}} does not apply to 3D works of art such as sculptures, since the photographer was able to generate originality by virtue of a choice of viewpoints and lighting arrangements" và "2D is OK, 3D is not" ([Commons:When to use the PD-Art tag](https://commons.wikimedia.org/wiki/Commons:When_to_use_the_PD-Art_tag)).
   - Bridgeman v. Corel chỉ áp cho bản sao 2D trung thực ([Commons:Reuse of PD-Art photographs](https://commons.wikimedia.org/wiki/Commons:Reuse_of_PD-Art_photographs)).
   - Ảnh tượng do **chính bảo tàng chụp** và phát hành CC0/PDM thì an toàn, vì bảo tàng là chủ quyền nhiếp ảnh và đã từ bỏ. Ví dụ: Smithsonian, Rijks, SMK, Met, AIC, Cleveland, ColBase.
   - Ảnh 3D trên Commons, Flickr hay Openverse do **người khác chụp** thì phải có CC0/BY/BY-SA của chính nhiếp ảnh gia. Nhãn PD-Art là không đủ.
4. **Lãnh thổ.** "No known U.S. copyright restrictions" (NYPL, LoC) là đánh giá theo luật Mỹ. DSR ghi rõ không bảo đảm hết hạn ở mọi nước. Flickr Commons: "laws around the world differ". Ảnh trước 1900 an toàn. Ảnh 1930–1950 không rõ tác giả thì cẩn trọng.
5. **CC BY-SA.** Nếu cắt, chỉnh màu hay ghép chữ lên ảnh BY-SA thì bản chỉnh sửa có thể phải mang BY-SA. Nên ưu tiên PD/CC0/BY. Nếu dùng BY-SA thì ghi "đã chỉnh sửa" và giấy phép trong mô tả.
6. **Hình ảnh tôn giáo nhạy cảm.** Tránh cắt mặt Phật để làm nền chữ giật gân. Không đặt tượng Phật hay kinh cạnh hình ma quỷ, cảnh "xui xẻo" (FS), hay ở vị trí bất kính. Tượng vỡ thì chú thích là hiện vật bảo tàng.
7. **Content ID.** Rủi ro với ảnh tĩnh thấp, vì hệ thống chủ yếu khớp âm thanh và video. Có thể có claim nhầm từ bên thứ ba đã tải lên tác phẩm PD nổi tiếng. Giữ `.json` bằng chứng giấy phép cạnh mỗi ảnh (như `hf_museum`) để khiếu nại.
8. **"Reused content" và "inauthentic content" của YPP** ([support.google.com/youtube/answer/1311392](https://support.google.com/youtube/answer/1311392)):
   - Reused content là "channels that repurpose content that's already on YouTube or another online source".
   - Không kiếm tiền được với "Image slideshows, templated storylines, or scrolling text with minimal or no narrative, commentary, or educational value".
   - Chính sách "repetitious content" đã đổi tên thành "inauthentic content" từ 15/07/2025.
   - Video 30+ phút dày ảnh tĩnh giữ an toàn nhờ lời kể gốc, chương, chuyển động riêng (Ken Burns, 2.5D, sơ đồ). Không đọc nguyên văn tài liệu của người khác. Không để mẫu dựng giống hệt nhau giữa các video. Cổng variety và floor hiện có đã làm việc này.

## 4. Đề xuất: top 5 nguồn nên tích hợp

Thứ hạng chấm theo ba yếu tố: yield cho BUD/FS × độ an toàn giấy phép × chi phí tích hợp.

| # | Nguồn | Yield BUD | Yield FS | Giấy phép | Chi phí | Ghi chú |
|---|---|---|---|---|---|---|
| 1 | **Smithsonian OA** (lọc NMAA/SAAM/CHNDM/NAA, bỏ NMNH) | Cao: Buddha 124, tượng/bia/phù điêu NMAA | Trung bình: zodiac 108 (phần lớn Cooper Hewitt), compass 33 | CC0 từng ảnh, rất an toàn | Thấp: 1 lệnh gọi/truy vấn, kích thước có sẵn | Cần khoá api.data.gov riêng: PO đăng ký email, để ở `.env`. DEMO_KEY quá ít |
| 2 | **Japan Search** (ColBase + NDL) | Rất cao khi tìm tiếng Nhật: 釈迦 98, 涅槃 79, 本生 71, 托鉢 69, ガンダーラ 60 | Rất cao: 八卦 95, 十二支 94, 香炉 100, 暦 100, 羅盤 50, 仏印 53, 安南 48 | ColBase tương thích CC BY (bắt buộc ghi nguồn); NDL hết hạn = tự do | Trung bình: cần bảng truy vấn EN→JA; ảnh NDL là trang sách, phải chọn trang từ IIIF manifest | Không khoá. Whitelist `contentsRightsType ∈ {pdm,cc0,ccby}`; bỏ `others`, `incr`, `undet` |
| 3 | **Rijksmuseum** | Borobudur ~117 (12/12 mẫu đạt), Buddha ~70, Gandhara 4 | zodiac ~15, Annam 6, Hanoi 5, Tonkin 3; compass ~32 (chủ yếu la bàn hàng hải) | PDM/CC0 từng ảnh, rất an toàn | Trung bình: 3 bước Linked Art + `info.json` | Không khoá; ảnh rất lớn |
| 4 | **Mia** | Buddha 138, Bodhi tree 3 | Vietnam 102, zodiac 44, incense altar 10, compass 10 | Hiện vật PD, nhưng câu chữ điều khoản site **cần xác nhận** | Rất thấp: 1 lệnh gọi trả sẵn quyền và kích thước | Bật sau khi Lead/PO đọc tay trang open-access |
| 5 | **National Palace Museum Đài Bắc** | Tranh Phật Trung Hoa (chưa đo) | Tranh 12 con giáp, đồ bát quái, lịch (chưa đo) | CC BY 4.0, "不限用途" (mọi mục đích), rõ nhất | Cao: không có API; phải giả lập form ASP.NET | Làm sau. Thay thế có cùng chi phí: NYPL (token miễn phí, PD, TIFF gốc) |

Ứng viên dự bị:

- **NYPL:** giấy phép rõ; cần token.
- **LoC:** giấy phép rõ; bị Cloudflare chặn ở máy này.
- **Albert-Kahn:** CC0/CC BY nhưng ảnh 800 px.
- **SMK:** an toàn nhưng gần như không có tư liệu cho hai chủ đề.

### 4.1 Cách cắm vào hệ thống (theo khuôn `hf_museum.py`)

Đường đi hiện tại: `tools/long/media_plan.py::_public_online` → `hf_museum.search(q, 6)` → `{"kind": "museum", "ref": …}` → `hf_museum.fetch(ref)` → `(jpg, credit)` + `.json` bằng chứng. Cách cắm gọn nhất:

```text
hf_museum.SOURCES = {"met":…, "aic":…, "cma":…, "si": _si_search, "jps": _jps_search, "rijks": _rijks_search, "mia": _mia_search}
mỗi _x_search(q, limit) -> [{"ref": "si:<id>", "title", "date", "place", "img", "thumb",
                             "license": "CC0|PDM|CC BY 4.0|…", "credit": "…", "page": "<url trang gốc>",
                             "w": int, "h": int}]
_info(ref): kiểm lại giấy phép lúc tải (như met/aic/cma hiện tại); không còn hợp lệ thì ValueError.
fetch(ref): giữ nguyên; cache chunks_cache/museum/<ref>.jpg + .json (thêm license, page, w, h, retrieved_at).
```

- **si:**
  - Tìm: `search?q=<từ khoá lõi>&rows=100&api_key=$SI_KEY`.
  - Lọc: `unitCode ∈ {NMAA, SAAM, CHNDM, NAA, NMAH}` và `media.type=="Images"` và `usage.access=="CC0"` và `max(w,h)>=1600`.
  - `img` = `resources[label="High-resolution JPEG"].url`. `page` = `content.descriptiveNonRepeating.record_link`.
  - `credit` = `"<title> — Smithsonian <unit>, CC0"`.
  - Nên thử thêm `q=<kw> AND unit_code:NMAA`. Chưa kiểm được vì hết DEMO_KEY.
- **jps:**
  - Tìm: `jps-cross?keyword=<từ khoá JA>&f-rights=com&size=50`.
  - Lọc: `contentsRightsType ∈ {pdm,cc0,ccby}`, và bản ghi phải chứa từ khoá (chống nhiễu).
  - ColBase:
    - `img` = `contentsUrl` bỏ `slideshow_s/`.
    - `credit` = `"<titleEn|title> — <bảo tàng>, ColBase (https://colbase.nich.go.jp/)"`.
  - NDL:
    - Đọc `iiifUrl` manifest rồi chọn trang. Lần đầu nên để Lead chọn tay và ghi vào catalog công cộng.
    - `credit` = `"<title> — 国立国会図書館デジタルコレクション (PD)"`.
  - `RC.PUBLIC_QUERIES` cần thêm nhánh `ja`. Ví dụ CHAR/BUD = 釈迦, 涅槃, 本生, ガンダーラ; SYMBOL/FS = 羅盤, 八卦, 十二支, 暦, 香炉; PLACE/FS = 安南, 仏印.
- **rijks:**
  - Tìm: `search/collection?description=<kw>&imageAvailable=true` (và `title=`).
  - Với từng id: object → `shows[0]` → `subject_to` (giữ PDM/CC0/BY) → `digitally_shown_by[0]` → `access_point[0].id` (IIIF `full/max`) → `info.json` cho w/h.
  - Cache 3 lệnh gọi trung gian này.
- **mia:**
  - Tìm: `search.artsmia.org/<kw>?size=50`.
  - Lọc: `rights_type=="Public Domain"`, `image=="valid"`, `image_width/height`.
  - `page` = `https://collections.artsmia.org/art/<id>`. URL ảnh gốc cần thử.
  - Gắn cờ tắt cho tới khi xác nhận điều khoản.
- **Blocklist:** mọi nguồn vẫn qua `MB.caption_blocked(...)` và `library/media_blocklist.json` như hiện tại.

### 4.2 Mẫu dòng ghi công trong mô tả video

```text
Tư liệu hình ảnh (giấy phép mở; chi tiết từng ảnh lưu kèm dự án):
• <Tên tác phẩm/ảnh> (<niên đại>, <xuất xứ>) — <Tổ chức>, <Giấy phép> — <link trang gốc>
ví dụ:
• Tượng Phật (Gandhara, thế kỷ 2–3) — Smithsonian National Museum of Asian Art, CC0 — https://www.si.edu/object/…
• 羅盤 (1886) — 国立国会図書館デジタルコレクション, phạm vi công cộng — https://dl.ndl.go.jp/pid/847258
• 阿弥陀如来立像 — Tokyo National Museum, ColBase (https://colbase.nich.go.jp/) — https://colbase.nich.go.jp/collection_items/tnm/C-1867
• <tên hiện vật> The National Palace Museum, Taipei, CC BY 4.0 @ www.npm.gov.tw   (giữ đúng mẫu NPM yêu cầu)
• "<tiêu đề>" — <tác giả>, CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/), đã cắt và chỉnh màu
```

Quy tắc ghi công:

- Không in dòng ghi công lên màn hình (luật 04/11). Chỉ ghi trong mô tả.
- Với CC BY/BY-SA, bắt buộc có: tác giả, giấy phép kèm link, nguồn, và "đã chỉnh sửa" nếu có chỉnh.
- Với CC0/PDM, ghi công là phép lịch sự nhưng nên giữ để làm bằng chứng.
- Nếu mô tả gần 5000 ký tự: gom ảnh CC0/PD thành một dòng theo tổ chức. Riêng CC BY/BY-SA vẫn ghi từng ảnh.

## 5. Nguồn có giấy phép UNKNOWN nhưng tiềm năng cao

- **Mia:** yield tốt (Vietnam 102, Buddha 138, ảnh rất lớn, API rẻ). Câu chữ điều khoản dùng thương mại chưa trích được.
- **Yale (YUAG/LUX):** chính sách được mô tả là PD không cần xin, nhưng site trả 403 và API bị WAF chặn.
- **EFEO photothèque:** hơn 180.000 ảnh Đông Dương. Không có giấy phép mở, phải liên hệ.
- **Museums of India:** "All Rights Reserved", không kết nối được.
- **Korea e-museum:** loại KOGL theo từng ảnh chưa xác minh được; API trả 500.
- **Albert-Kahn bản HD:** độ phân giải và trang CGU chưa xác minh.
- **Walters, Brooklyn:** không đọc được điều khoản.

## 6. Giới hạn của lần đo này

- **Smithsonian:** DEMO_KEY bị dùng chung IP với một agent khác chạy cùng lúc. Đã chạm trần ngày: lần thử cuối trả `429` với `retry-after: 82202` (khoảng 23 giờ) và `x-ratelimit-remaining: 0`. Vì vậy 7 truy vấn FS ghi "HTTP 429" là **chưa đo**: Chinese almanac, zodiac animal painting, Tonkin, Annam, Indochine, Vietnamese village, incense altar. Muốn đo tiếp phải có khoá api.data.gov riêng hoặc chạy lại sau 24 giờ.
- **Rijksmuseum:** là ước lượng từ mẫu ≤12 bản ghi mỗi truy vấn.
- **Japan Search:** chỉ đo độ liên quan trong 100 kết quả đầu; tổng hit tiếng Anh không đáng tin.
- **Lọc theo kích thước:** chỉ áp được ở Smithsonian, Mia, SMK, Rijks (từng ảnh). Japan Search chỉ có mẫu kích thước.
- **Chưa đo yield:** LoC, NYPL, Yale, Brooklyn, Harvard, Flickr, Pixabay, Unsplash, NPM, Korea, vì bị chặn hoặc cần khoá.

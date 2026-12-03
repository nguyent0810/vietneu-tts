# Nguồn video chuyển động cộng đồng (không AI) cho Long BUD/FS — 03/12/2026

Mục tiêu: mở rộng kho **clip chuyển động thật** (stock + phim phạm vi công cộng) cho video dài ≥30' của BUD và FS, nhất là 40 s mở đầu (`COMMUNITY_OPENING`). Kênh bật kiếm tiền nên chỉ nhận PD / CC0 / CC BY / CC BY-SA, hoặc điều khoản nền tảng cho phép dùng thương mại. Không nhận NC / ND / chỉ dùng biên tập (editorial).

Đã có sẵn, không nghiên cứu lại: `tools/pexels_long.py` (Pexels), `hf_pdvideo.py` (Commons, Internet Archive gồm Prelinger, NASA). Số đếm thô và URL từng request nằm trong [`2026-12-03-community-sources-motion.yield.json`](2026-12-03-community-sources-motion.yield.json).

Phương pháp: chỉ gọi endpoint công khai không cần khoá. Riêng Europeana dùng `api2demo`, khoá demo công khai có trong tài liệu của Europeana. Không đọc `.env`. Nguồn nào cần khoá thì ghi "cần key miễn phí" và thử trang web công khai thay thế. Trang chặn bot (Cloudflare 403) được ghi FAILED, không đoán số.

---

## 1. Tóm tắt

| Hạng | Nguồn | Giấy phép | Rủi ro Content ID | Số lượng theo đề BUD/FS | Công tích hợp |
|---|---|---|---|---|---|
| 1 | **Pixabay video API** | Pixabay Content License: thương mại, không cần ghi công | Trung bình (không có điều khoản cấm đăng ký Content ID) | **Rất cao** (183 đến 11.579 kết quả/truy vấn) | Thấp, chép khuôn `pexels_long.py` |
| 2 | **IA: FedFlix + Universal Newsreels** (danh sách trắng bộ sưu tập trong `hf_pdvideo ia`) | Tác phẩm của Chính phủ Mỹ (17 U.S.C. §105) / Universal hiến tặng vào PD năm 1976 | Trung bình (tư liệu PD hay bị bên bán lại claim) | Thấp nhưng **đúng đề FS** (làng VN thập niên 1960, vịnh Bắc Bộ) | Rất thấp |
| 3 | **Coverr** | Thương mại, không cần ghi công, **cấm claim qua Content ID** | **Thấp nhất** | Trung bình với cảnh thiên nhiên (núi sương 21/21, lúa 3/3, nến 15) | Trung bình: API cần key xin qua email |
| 4 | **Commons: phim Lumière/Gabriel Veyre về Đông Dương** (danh sách ref tuyển tay, chạy bằng `hf_pdvideo` sẵn có) | PD (tác phẩm 1896–1901) | **Cao** nếu bản nguồn là bản phục chế 2025 rip từ YouTube | Rất ít (≈6 phim) nhưng **vô giá cho mở đầu FS** | Rất thấp |
| 5 | **Mixkit** (chỉ clip *Free License*) | Mixkit Free License cho phép dùng trên YouTube; **Restricted License chỉ dùng cá nhân** | Trung bình | Nến, thư pháp, sương, mưa: khá. Phật giáo: **gần như toàn Restricted** | Trung bình: không có API, phải đọc HTML và kiểm `data-license` từng clip |

Loại bỏ hoặc hoãn: Videvo và Mazwai (đã chuyển hướng sang Freepik), Vecteezy và Videezy (403, chưa xác minh được giấy phép), Europeana/Open Beelden/EUscreen (gần như 0 kết quả theo đề; EUscreen chỉ cho xem không thương mại), Dareful (CC BY 4.0, 242 clip, không có đề Á Đông), British Pathé và AP Archive (403 / bị chặn, là kho trả phí), IA lọc theo `licenseurl` tự khai (nhiễu và sai giấy phép), Library of Congress (bị Cloudflare chặn, xem mục UNKNOWN), NARA API (cần key), NOAA/USGS (PD nhưng lệch đề).

---

## 2. Bảng số lượng (nguồn × truy vấn)

`tổng (khớp_đề/mẫu)`. "khớp_đề" là số kết quả trong mẫu trả về (tối đa 50; với Mixkit là toàn bộ) có tiêu đề hoặc slug chứa từ khoá chủ đề. Đây là thước đo độ đúng đề, **không phải** số clip dùng được. Ngày đo: 03/12/2026.

| Truy vấn | Pixabay (web) | Commons (đã có) | IA FedFlix | IA Universal NR | IA licenseurl tự khai* | Europeana open | Mixkit | Coverr** |
|---|---|---|---|---|---|---|---|---|
| buddhist monk | 214+ | 117 (24/50) | 0 | 0 | 62 (12/50) | 0 | 0 | 100 (0/36) |
| temple incense | 781+ | 3 (2/3) | 0 | 0 | 7 (1/7) | 0 | 1 (1/1) | 18 (4/18) |
| lotus pond | 2.111+ | 2 (1/2) | 0 | 0 | 2 (1/2) | 0 | 3 (2/3) | 22 (3/22) |
| misty mountain | 11.579+ | 4 (0/4) | 1 (0/1) | 0 | 10 (1/10) | 0 | 20 (15/20) | 21 (21/21) |
| vietnam village | 2.409+ | 3.872 (29/50)† | 24 (7/24) | 3 (0/3) | 78 (15/50) | 0 | 0 | 6 (1/6) |
| rice field vietnam | 5.684+ | 1 (0/1) | 6 (0/6) | 0 | 15 (0/15) | 0 | 0 | 3 (3/3) |
| roof tiles rain | 4.006+ | 4 (1/4) | 0 | 0 | 1 (1/1) | 0 | 2 (1/2) | 21 (2/20) |
| lunar new year | 2.131+ | 528 (25/50) | 1 (1/1) | 0 | 127 (2/50) | 0 | 0 | 1 (0/1) |
| calligraphy | 183+ | 118.975 (7/50)† | 1 (0/1) | 0 | 23 (5/23) | 2 (0/2) | 22 (21/22) | 100 (0/36) |
| candle flame | 2.755+ | 135 (33/50) | 0 | 0 | 17 (14/17) | 0 | 34 (27/34) | 59 (15/36) |
| Indochine 1900 | 2+ ("Indochina 1900") | 2 (2/2) | 0 | 0 | 0 | 0 | 0 | 0 |
| Tonkin | 2+ (bị sửa thành "Tolkien") | 126 (phần lớn Tonkin Highway, Úc) | 14 (12/14) | 1 | 23 (2/23) | 0 | 0 | 0 |

\* IA lọc theo `licenseurl` PD/BY/BY-SA, đã loại Prelinger. Mẫu "buddhist monk" toàn là phim võ thuật Hong Kong 1984 do người tải gắn nhãn PD, cộng bản rip `mirrortube`. **Không tin được.** `hf_pdvideo` hiện chấp nhận mọi item IA có `licenseurl` PD/CC, nên đây là **lỗ hổng cần siết** (xem mục 5).
\** Coverr tìm theo nghĩa (Algolia), 100 là trần hiển thị. Cột khớp đề chỉ tính clip không AI, không premium (cờ `isAiGenerated`, `isPremium` lấy từ SSR).
† Bộ lọc `filetype:video` của Commons search lúc chạy hình như không được áp, nên con số này phóng đại.

Các nguồn không đo được: Vecteezy, Videezy, Library of Congress (403 cho cả curl lẫn WebFetch); Videvo (301 sang `freepik.com/videos`); Pixabay API (`[ERROR 400] Invalid or missing API key`, nên số Pixabay lấy từ tiêu đề trang web công khai).

**Mixkit theo một từ khoá** (`/free-stock-video/<từ>/`, đếm cả các trang): candle 325, rain 335, mist 340, fog 215, river 216, temple 164, village 157, lantern 60, rice 40, buddha 31, lotus 16, monk 4. Mixkit không ghép được cụm nhiều từ: "buddhist monk" ra 0.

**Mixkit: mẫu giấy phép từng clip** (`data-license` trên trang clip, xem JSON `mixkit_licence_sample`):

| Từ | Số clip kiểm | Free | Restricted (chỉ dùng cá nhân) |
|---|---|---|---|
| buddha | 20 | 0 | 20 |
| temple | 20 | 7 | 13 |
| lotus | 10 | 0 | 10 |
| monk | 3 | 1 | 2 |

Nghĩa là Mixkit gần như vô dụng cho cảnh Phật giáo của kênh kiếm tiền. Clip Free còn lại chủ yếu là Senso-ji (Tokyo) và các đền châu Âu.

**Pixabay: độ đúng đề** (đọc tay 20 kết quả đầu của "temple incense"): 15/20 hợp đề, trong đó có ít nhất 2 clip gắn tag **"Ai Generated"**, và có cả chùa Bái Đính (Ninh Bình). Vì vậy phải lọc tag `ai generated` khi tích hợp, vì kênh cần nguồn không AI.

---

## 3. Từng nguồn

Ghi chú: "LIVE" là mã HTTP thật đo ngày 03/12/2026 bằng curl (UA trình duyệt) hoặc WebFetch.

### 3.1 Pixabay video: NÊN TÍCH HỢP (hạng 1)
- **Giấy phép** ([license-summary](https://pixabay.com/service/license-summary/), [terms](https://pixabay.com/service/terms/), cập nhật 20/10/2026):
  - "Use Content without having to attribute the author (although giving credit is always appreciated by our community!)"
  - "Modify or adapt Content into new works"
  - "You cannot sell or distribute Content (either in digital or physical form) on a Standalone basis."
  - "If Content contains any recognisable trademarks, logos or brands, you cannot use that Content for commercial purposes"
  - Trích terms: "we grant you an irrevocable, worldwide, perpetual (or as long as allowed by law), non-exclusive and royalty-free right to download, use, copy, modify or adapt the Content for commercial or non-commercial purposes"
  - **Không có câu nào về Content ID** trong license-summary và terms.
- **YouTube kiếm tiền:** được (thương mại + không đứng riêng). Không cần ghi công.
- **API** ([docs](https://pixabay.com/api/docs/)): `GET https://pixabay.com/api/videos/?key=…&q=…`. **Cần key miễn phí.** Giới hạn: "100 requests per 60 seconds". "requests must be cached for 24 hours". Độ phân giải: large thường 3840×2160 (có thể trống), medium 1920×1080 (bản cũ 1280×720).
- **LIVE:** API không key trả 400; trang web 200 qua WebFetch; curl bị 403 (Cloudflare).
- **Lưu ý:** có clip AI (tag "Ai Generated"), cần lọc. Clip có người nhận diện được hoặc thương hiệu thì bỏ.

### 3.2 Coverr: NÊN TÍCH HỢP (hạng 3)
- **Giấy phép** ([coverr.co/license](https://coverr.co/license)):
  - "Everything Coverr publishes is free for commercial and personal projects."
  - "Coverr grants you a free, irrevocable, non-exclusive, worldwide license to download, copy, modify, perform and use them, including commercially."
  - Ghi công: "Not required for anything you download from Coverr, on any plan, though it's always appreciated."
  - Cấm: "No selling, giving away or uploading the raw files, packs or collections to other stock sites or marketplaces." và "...claiming them through YouTube Content ID, which would block everyone else using the same clip."
  - Về AI: "It follows the same rules as the stock library." Nhưng clip AI không phải nguồn cộng đồng, nên lọc `isAiGenerated`.
  - Clip premium: "can be downloaded on Plus and higher plans". Bỏ qua (`isPremium`).
- **API** ([docs](https://api.coverr.co/docs/), [auth](https://api.coverr.co/docs/auth/), [videos](https://api.coverr.co/docs/videos/)): `GET https://api.coverr.co/videos?query=…&urls=true`, header `x-api-key`. Key xin qua email ("contact us at team@coverr.co"). Trả về `duration`, `max_width`, `max_height`, `tags`.
  - **Mâu thuẫn cần hỏi Coverr:** trang API viết "This access is free as long as you don't charge for it yourself, AKA re-sell or use the videos for commercial use." Câu này trái với trang licence ("Free (Demo) apps: required [attribution]. Pro and higher (Production) apps: not required."). Trước khi dùng API cho kênh kiếm tiền, phải xin xác nhận bằng văn bản. Tải tay qua web thì đã có licence thương mại rõ ràng.
- **LIVE:** web 200 (dữ liệu tìm kiếm nằm trong SSR), docs 200.

### 3.3 Mixkit: CHỈ clip Free License (hạng 5)
- **Giấy phép** (nội dung modal license trên [mixkit.co/free-stock-video](https://mixkit.co/free-stock-video/); trang [mixkit.co/license](https://mixkit.co/license/) nạp nội dung bằng JS): "Videos under the Mixkit Video Free License can be used in commercial projects, for example in YouTube videos, Social Media Marketing, Online Marketing ads and Music videos. Videos under the Mixkit Video Restricted License can be used for non commercial projects, for example only in personal Social Media posts."
- Trang clip Restricted ghi: "Download this free stock video clip for personal use only, under the Mixkit Restricted License". Bản tải về chỉ là "low resolution".
- Ghi công: "No attribution required."
- **Chưa đọc được nguyên văn** điều khoản Content ID và phân phối lại (văn bản đầy đủ nằm trong modal JS), nên mục này UNKNOWN.
- **API:** không có. Phải đọc HTML; độ phân giải tối đa 4K/1080p tuỳ clip.
- **LIVE:** 200.

### 3.4 Videvo: LOẠI
- **LIVE:** `https://www.videvo.net/` trả **301 sang `https://www.freepik.com/videos`**; `/terms-of-use/` cũng 301. Terms của Freepik lại 301 sang [magnific.com/legal/terms-of-use](https://www.magnific.com/legal/terms-of-use), trong đó §8.1 viết: "Unless otherwise indicated, authorization to use Magnific Content is free of charge and conditioned upon any use by the User being duly attributed to the Website/Company" và "When any Magnific Content is marked or identified as for editorial use … the User shall only be entitled to use it for such editorial use."
- Kết luận: kho Videvo cũ không còn tồn tại độc lập. Phần còn lại là Freepik, bắt buộc ghi công, có lẫn editorial, không có API công khai cho video miễn phí. Không đáng công tích hợp.

### 3.5 Mazwai: LOẠI
- **LIVE:** `mazwai.com` trả **301 sang `freepik.com/videos`**. Giống Videvo.

### 3.6 Vecteezy / Videezy: UNKNOWN
- **LIVE:** 403 (Cloudflare) trên mọi trang tìm kiếm và trang giấy phép, cho cả curl lẫn WebFetch. `support.vecteezy.com/...free-and-pro-licenses` trả 404.
- Giấy phép **UNKNOWN**: không xác minh được nguyên văn nên không dùng. Cả hai đều là kho lẫn Free/Pro/Editorial.

### 3.7 Life of Vids, Dareful
- Life of Vids: **LIVE 000** (timeout), giấy phép UNKNOWN.
- Dareful ([dareful.com](https://www.dareful.com/), LIVE 200): "Creative Commons Attribution 4.0 International License", dùng được "in all types of personal, commercial or educational projects forever". Kho có "1-11 of 242 videos". Không có đề chùa, châu Á hay sương. Vì là CC BY nên phải ghi công (dòng gợi ý của Dareful: "Video courtesy of Dareful"). Yield thấp, không ưu tiên.

### 3.8 Internet Archive ngoài Prelinger: SIẾT + DANH SÁCH TRẮNG (hạng 2)
- **Universal Newsreels** (611 item): mô tả bộ sưu tập ([metadata](https://archive.org/metadata/universal_newsreels/metadata)) ghi "Universal City Studios gifted Universal Newsreel to the American people, put the newsreels into the public domain, and gave film materials to the National Archives in 1976."
- **FedFlix** (13.556 item; [metadata](https://archive.org/metadata/FedFlix/metadata)) ghi "the best movies of the United States Government … all of these fine flix are available for reuse without any restrictions whatsoever." Cơ sở pháp lý: [17 U.S.C. §105](https://www.copyright.gov/title17/92chap1.html#105), "Copyright protection under this title is not available for any work of the United States Government". Lưu ý: FedFlix lẫn một số phim do nhà thầu sản xuất (khi đó §105 không chắc áp dụng), nên phải kiểm `creator` từng item.
- Theo đề: FedFlix có "VIETNAM VILLAGE REBORN" (1967), "VILLAGE RESETTLEMENT PROGRAM, QUANG NGAI" (1967) và cảnh vịnh Bắc Bộ. Bối cảnh là chiến tranh, nên chỉ cắt cảnh làng, ruộng, mái nhà, tránh cảnh quân sự.
- **API:** `https://archive.org/advancedsearch.php` (không cần key), LIVE 200. Mã hoá `licenseurl:*licenses\/by\/*`; ghép `OR` không escape thì backend Elasticsearch báo lỗi.
- **Lỗ hổng hiện tại:** lọc theo `licenseurl` tự khai cho ra phim thương mại gắn nhãn PD sai (ví dụ "The 8 Diagram Pole Fighter (1984)", gắn PD bởi người tải). Đề xuất: chỉ nhận `collection ∈ {prelinger, FedFlix, universal_newsreels, nasa}` hoặc item có `licenseurl` **và** không thuộc `feature_films*`, `mirrortube`, `social-media-video`, `deemphasize`, `altcensored`, `fringe`.

### 3.9 Phim Lumière / Gabriel Veyre (Đông Dương 1899–1901) trên Commons (hạng 4)
- [Category:Films by Gabriel Veyre](https://commons.wikimedia.org/wiki/Category:Films_by_Gabriel_Veyre) có 23 mục. Phim Đông Dương gồm: *Le village de Namo – Panorama pris d'une chaise à porteurs* (1900), *Enfants annamites ramassant des sapèques* (1901), *Fumerie d'opium* (1899), *On board of the Tonkin passenger ship*, *Promenade du dragon à Cholon*, *Le roi du Cambodge se rendant au palais*, *Moulin à homme pour l'arrosage des rizières*.
- Commons ghi giấy phép (extmetadata `LicenseShortName`) là "Public domain" cho cả 4 file đã kiểm.
- **Rủi ro Content ID:** nguồn (`Credit`) của *Le village de Namo* và *On board of the Tonkin* ghi "from the film «Lumière, l'aventure continue» (Thierry Frémaux, 2025)". *Fumerie d'opium* và *Enfants annamites* ghi nguồn "YouTube". Bản phục chế mới rất có thể đã được nhà phát hành đăng ký Content ID, dù tác phẩm gốc là PD. `hf_pdvideo.RISK` đã bắt mẫu "from the film". Cần giữ cờ này **và** ưu tiên bản quét gốc 640×480 trước bản 1440×1080.
- Về bản phục chế: [Chỉ thị EU 2019/790, Điều 14](https://eur-lex.europa.eu/eli/dir/2019/790/oj) quy định bản tái tạo trung thực một "work of visual art" đã hết bảo hộ thì không phát sinh quyền mới. Tuy nhiên áp dụng cho phim là chưa chắc chắn, và **Content ID không xét luật**. Vì vậy chỉ dùng đoạn ≤10 s, đặt trong khung có xử lý (màu, viền, chữ) và lưu bằng chứng.
- Gaumont/Pathé và Institut Lumière (bản gốc độ phân giải cao) là kho thương mại: **không dùng**.

### 3.10 Library of Congress (moving image): UNKNOWN nhưng đáng giá
- **LIVE:** `loc.gov/film-and-videos/?fo=json` trả **403 (Cloudflare "Just a moment…")** cho curl và WebFetch. `loc.gov/free-to-use/` và `loc.gov/legal/` thì đọc được.
- [loc.gov/legal](https://www.loc.gov/legal/): "we generally do not own the rights to materials in our collections" và "You should determine for yourself whether or not an item is protected by copyright or in the public domain." Giới hạn tự động: "no more than 10 requests per minute".
- [Free to Use](https://www.loc.gov/free-to-use/) có bộ "Public Domain Films from the National Film Registry". Bộ Paper Print / Edison (1897–1920) có cảnh Nhật, Trung Hoa, Ấn Độ đầu thế kỷ. **Chưa đếm được** do bị chặn. Cần chạy từ trình duyệt thật hoặc xin LoC mở IP.

### 3.11 NARA Catalog API: cần key miễn phí
- [archives.gov/research/catalog/help/api](https://www.archives.gov/research/catalog/help/api): "An assigned API key must be incorporated into each API request." Giới hạn "10,000 queries per month per API key".
- Quyền ([archives.gov privacy/legal](https://www.archives.gov/global-pages/privacy.html)): "Generally, materials produced by Federal agencies are in the public domain and may be reproduced without permission." Trang cũng lưu ý donor restriction ("we cannot confirm copyright status for any item").
- **LIVE:** `/api/v2/records/search` không key trả về vỏ SPA HTML, không phải JSON. Phần lớn phim NARA đã có bản trên IA (FedFlix, Universal Newsreels), nên **ưu tiên thấp**.

### 3.12 Europeana / Open Beelden / EUscreen
- **Europeana** (LIVE 200, `api2demo`, `reusability=open`, `qf=TYPE:VIDEO`): **0 kết quả cho 11/12 truy vấn** ("calligraphy" ra 2, không đúng đề). "temple" ra 10 (Mông Cổ, Museum of Ethnography Thuỵ Điển, CC0). Yield quá thấp.
- **Open Beelden** ([openbeelden.nl](https://www.openbeelden.nl/), LIVE 200, OAI-PMH tại `/feeds/oai/` không cần key): giấy phép **theo từng item**, bộ lọc trên trang liệt kê cả BY-SA, BY, CC0, PDM **lẫn NC/ND**. Kho "enkele duizenden items", chủ yếu thời sự Hà Lan và Đông Ấn (Indonesia). Có thể có Borobudur/Bali, nhưng tìm kiếm phía web là POST và rất chậm. Nội dung Open Beelden đã được Commons và Europeana gom một phần. **Không ưu tiên.**
- **EUscreen** ([terms](https://euscreen.eu/wordpress/terms-of-use/)): "solely for personal and non-commercial purposes", nên **LOẠI**.

### 3.13 British Pathé, AP Archive: LOẠI (trả phí)
- British Pathé: **LIVE 403**; `/pages/licensing` trả 404. AP Archive: công cụ fetch bị từ chối, curl 403.
- Không xác minh được điều khoản bằng nguồn chính, nên giấy phép **UNKNOWN**. Cả hai đều là kho bán licence. Clip của họ trên YouTube **đã được đăng ký Content ID**: đây là suy luận, chưa có nguồn chính. Không dùng.

### 3.14 NOAA / USGS
- Tác phẩm liên bang là PD ([17 U.S.C. §105](https://www.copyright.gov/title17/92chap1.html#105)). Trang chính sách USGS trả 405 cho fetch tự động, NOAA chuyển hướng sang `/noaa-collections` rồi trả 405. Nội dung chủ yếu là đại dương và địa chất Mỹ, **lệch đề**. Không ưu tiên.

### 3.15 Nguồn châu Á kiểu Pexels
- video-ac.com (ACworks, Nhật): **LIVE 405** cho request tự động, điều khoản UNKNOWN. Có giá trị tiềm năng (chùa và Tết châu Á) nhưng chưa xác minh được.
- Không tìm được kho miễn phí Việt Nam nào có giấy phép thương mại rõ ràng.

---

## 4. Luật phía YouTube

**(a) Content ID với stock miễn phí.**
- [Qualify for Content ID](https://support.google.com/youtube/answer/1311402) yêu cầu "Copyright owners must have the exclusive rights to the material that's evaluated". Trong danh sách nội dung có thể không độc quyền có "music or video that was licensed, but without exclusivity" và "mashups, "best of"s, compilations, and remixes of other works". Như vậy clip Pixabay/Pexels/Mixkit (licence không độc quyền) **về luật không được** đưa vào Content ID, nhưng vẫn có thể bị bên thứ ba đăng ký sai. Coverr là nơi duy nhất ghi cấm điều này thành văn ("claiming them through YouTube Content ID").
- **Chưa tìm được tài liệu nguồn chính** (của Pixabay, Pexels hay Mixkit) mô tả vụ cụ thể clip video của họ bị claim. Pixabay chỉ nói về nhạc trong FAQ (trang bị 429, chưa đọc được nguyên văn).
- Đường xử lý ([Dispute](https://support.google.com/youtube/answer/2797454)): lý do hợp lệ là "Having all the necessary rights to the content in your video"; "The claimant has 30 days to respond"; bị từ chối thì "you may be eligible to appeal"; "The claimant then has 7 days to respond to the appeal".
- Doanh thu ([Monetization during disputes](https://support.google.com/youtube/answer/7000961)): khiếu nại trong 5 ngày thì "any revenue from the video will be held, starting with the first day the claim was placed".
- Cách khác: cắt đoạn bị claim trong Studio ([Remove claimed content](https://support.google.com/youtube/answer/2902117)).

**(b) YPP "inauthentic content" / "reused content".**
- [Monetization policies](https://support.google.com/youtube/answer/1311392): ngày 15/07/2025 đổi tên "repetitious content" thành "inauthentic content", phủ cả nội dung "repetitive or mass-produced".
- Không được: "Image slideshows, templated storylines, or scrolling text with minimal or no narrative, commentary, or educational value."
- Reused content: "repurpose content that's already on YouTube or another online source" mà không thêm giá trị. Áp dụng "even if you have permission from the original creator".
- Trang **không nhắc stock footage**. Video tài liệu có lời kể riêng, kịch bản riêng và dựng có chủ đích thì thuộc vùng được phép ("add a storyline and commentary"). Rủi ro nằm ở **tính rập khuôn giữa các video**, không nằm ở nguồn stock. Khi thêm nguồn thì phải tiếp tục xoay vòng clip, không lặp clip giữa các tập.

**(c) CC BY-SA có buộc cả video thành BY-SA không? Không.**
- [CC FAQ – collection](https://creativecommons.org/faq/#if-i-create-a-collection-that-includes-a-work-offered-under-a-cc-license-which-licenses-may-i-choose-for-the-collection): "All Creative Commons licenses … allow licensed material to be included in collections such as anthologies, encyclopedias, and broadcasts. You may choose a license for the collection, however this does not change the license applicable to the original material."
- [When is my use considered an adaptation?](https://creativecommons.org/faq/#when-is-my-use-considered-an-adaptation): "Generally, a modification rises to the level of an adaptation under copyright law when the modified work is based on the prior work but manifests sufficient new creativity to be copyrightable". Câu "synching music in timed relation with a moving image is always considered an adaptation" **chỉ áp cho nhạc**. [BY-SA 4.0 §1(a)](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en) cũng chỉ ghi điều này "where the Licensed Material is a musical work, performance, or sound recording".
- Hệ quả:
  - Clip BY-SA đặt cạnh nội dung khác thì không lây sang cả video.
  - Nếu chính clip bị chỉnh đủ sáng tạo (ghép, phủ hiệu ứng nặng) thì **phần clip đã chỉnh** phải mang BY-SA: "The Adapter's License You apply must be a Creative Commons license with the same License Elements". Ghi rõ điều này trên dòng credit.
  - Phải ghi "indicate if you have modified the work", ví dụ cắt đoạn hay đổi tốc độ 0,8×.

**(d) Bằng chứng cần giữ cho mỗi clip.** Gồm:
1. URL trang clip (không phải URL CDN).
2. ID clip và tên người đăng.
3. Tên giấy phép, kèm **ảnh chụp hoặc HTML trang giấy phép trong ngày tải**, có sha256.
4. Ngày giờ tải (UTC).
5. URL file gốc và sha256 file gốc.
6. Đoạn cắt (start/dur) và các chỉnh sửa.
7. Cờ AI hoặc premium tại thời điểm tải.

`hf_pdvideo.py` đã ghi `.json` cùng tên với mp4, chỉ cần bổ sung mục 3 và 5. Khi bị claim: dán trang giấy phép + URL trang clip vào form dispute, chọn lý do "necessary rights".

*(Âm thanh và nhạc tụng: ngoài phạm vi, xem ticket 170. Lưu ý chung là audio của clip stock phải bỏ: `-an`, như `pexels_long` đang làm.)*

---

## 5. Khuyến nghị tích hợp

Mỗi nguồn mới theo khuôn sẵn có:
- `search(q) → [{ref, license, credit, page, w, h, dur, ai:false}]`
- `fetch(ref, start, dur) → chunks_cache/<src>/<ref>_<start>_<dur>.mp4 + .json` (bằng chứng như mục 4d)

Ref có tiền tố `pixabay:<id>`, `coverr:<id>`, `mixkit:<id>`.

1. **Pixabay**: module `tools/pixabay_video.py`, chép cấu trúc `pexels_long.py`.
   - Khoá đọc qua credential loader hiện có; cache JSON 24 h theo yêu cầu của API.
   - Lọc: `tags` chứa "ai generated" thì bỏ; bỏ clip có người cận mặt; `duration ≥ 6`; ưu tiên `large` (4K) rồi `medium`.
   - Trong `COMMUNITY_FIRST`/`COMMUNITY_OPENING`: thêm `("pixabay","video")` ngay sau `("pexels","video")`.
2. **IA danh sách trắng**: sửa `hf_pdvideo.ia` thành chỉ nhận các collection tin cậy (prelinger, FedFlix, universal_newsreels) hoặc loại các collection nhiễu đã nêu ở 3.8. Thêm `ia:FedFlix` vào gợi ý tìm cho FS (làng, ruộng VN 1960s).
3. **Coverr**: xin key, kèm câu hỏi bằng văn bản về dùng thương mại qua API. Lọc `isAiGenerated=false`, `isPremium=false`. Nếu Coverr không xác nhận thì dùng thủ công (Lead chọn clip trên web, ghi ref) cho cảnh núi sương, ruộng, mưa.
4. **Lumière/Veyre**: một bảng ref tuyển tay (`library/pd_films_indochine.json`) gồm khoảng 6–8 phim, đánh dấu `risk: restored_2025` cho bản trích "Lumière, l'aventure continue". Dùng cho 0–40 s của FS, đoạn ≤10 s.
5. **Mixkit**: đọc HTML, **bắt buộc** `data-license="videoFree"` trên trang clip, bản tải từ nút "Download Free Video". Dùng cho nến, thư pháp, mưa, sương. Không dùng cho tượng Phật/chùa (gần như toàn Restricted).

**Trần (`CAPS` trong `rebalance_config.py`), đề xuất:**
- Đổi `pexels_video .15` thành trần chung `stock_video .22` (Pexels + Pixabay + Coverr + Mixkit) và giữ trần con mỗi nguồn ≤ .12. Lý do: thêm nguồn để **thay AI và đa dạng hoá**, không phải để tăng tỉ lệ stock quá mức. Trần con giữ cho nhịp hình không lộ một kho.
- `pdvideo`: FS tăng `.05 → .08` (đủ chỗ cho Veyre + FedFlix ở mở đầu và đoạn lịch sử); BUD và bud_ancient giữ `.05` (PD châu Á Phật giáo ít).
- Số liệu này là đề xuất, PO quyết.

**Dòng credit trong mô tả** (TASL theo [CC FAQ attribution](https://creativecommons.org/faq/#how-do-i-properly-attribute-material-offered-under-a-creative-commons-license) và [YouTube CC](https://support.google.com/youtube/answer/2797468)):

```
Tư liệu hình ảnh:
• Pixabay — <người đăng> (Pixabay Content License): <URL trang clip>
• Coverr — <tiêu đề> (Coverr License): <URL>
• Mixkit — <tiêu đề> (Mixkit Free License): <URL>
• «Le village de Namo» (1900), Gabriel Veyre / Société Lumière — phạm vi công cộng — Wikimedia Commons: <URL>
• «Vietnam Village Reborn» (1967), Chính phủ Hoa Kỳ — phạm vi công cộng — Internet Archive/FedFlix: <URL>
• «<tiêu đề>» — <tác giả> — <URL> — CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/) — đã cắt đoạn, chỉnh tốc độ/màu; đoạn đã chỉnh phát hành theo CC BY-SA 4.0
```

Gom theo nguồn, mỗi clip một dòng. Credit **chỉ** đặt trong mô tả, không đặt trên hình (luật kênh, 04/11). Với nguồn không bắt buộc ghi công (Pixabay, Coverr, Mixkit) vẫn nên ghi, vì giúp đối chiếu khi bị claim.

---

## 6. Nguồn giấy phép UNKNOWN nhưng đáng giá

- **Library of Congress, phim Paper Print / Edison 1897–1920** (cảnh Nhật, Trung Hoa, Ấn Độ đầu thế kỷ): quyền có thể là PD, nhưng bị Cloudflare chặn nên chưa đếm và chưa đọc trang Rights & Access.
- **Vecteezy / Videezy**: kho lớn, nhưng giấy phép free và yêu cầu ghi công chưa xác minh được (403).
- **video-ac.com**: kho châu Á, điều khoản chưa đọc được (405).
- **Mixkit**: nguyên văn điều khoản Content ID và phân phối lại (modal JS).
- **Open Beelden**: Đông Ấn thuộc Hà Lan (Borobudur, Bali). Giấy phép theo item, cần lọc PDM/CC0/BY/BY-SA qua OAI `oai_oi`.

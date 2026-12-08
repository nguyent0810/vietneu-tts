# Sau khi bật kiếm tiền: giữ YPP, quảng cáo, doanh thu, tăng trưởng (nghiên cứu 07/12/2026)

Phạm vi: các kênh faceless tiếng Việt làm bằng pipeline có AI hỗ trợ (ảnh AI, lời đọc TTS, đồ hoạ chuyển động HyperFrames, kịch bản LLM theo khuôn người thiết kế). FS vừa vào YPP. BUD chưa vào. Các kênh còn lại là VSD, CL, MIM và CK.

Quy ước:
- Nguồn chính là YouTube Help Center, blog YouTube/Google và Creator Insider (qua bài đưa tin). Nguồn phụ là báo công nghệ và trang dữ liệu bên thứ ba.
- Mọi nguồn được truy cập ngày **07/12/2026**. Câu trích ngắn để nguyên tiếng Anh.
- **UNKNOWN** nghĩa là chưa kiểm được. Không có số liệu riêng nào của kênh trong tài liệu này.

---

## 0. Ba việc gấp nhất (tóm tắt)

1. **Từ 01/02/2027 YPP đổi luật.**
   - Kênh mới phải có **8.000 giờ xem/365 ngày** hoặc **20M lượt xem Short/90 ngày**, cộng 1.000 người đăng ký.
   - Kênh đã ở trong YPP phải **chấp nhận điều khoản mới trước 31/01/2027**.
   - Muốn nhận tiền từ quỹ Short (Creator Pool) mỗi tháng, kênh phải có **10M lượt xem Short đủ điều kiện trong 90 ngày**.
   - Nguồn: [Changes to YPP, 12843009](https://support.google.com/youtube/answer/12843009?hl=en), [Shorts revenue sharing, 12504220](https://support.google.com/youtube/answer/12504220?hl=en).
   - Hệ quả cho FS: nếu dưới ngưỡng 10M, doanh thu Short có thể về 0 từ tháng 02/2027. Vì vậy doanh thu sẽ phải dựa vào Long.
   - Hệ quả cho BUD: nên đạt 4.000 giờ và nộp đơn **trước 01/02/2027**. Trang chính thức không nói đơn nộp trước ngày đó có được giữ ngưỡng cũ hay không (**UNKNOWN**).
2. **Chính sách "inauthentic content" được làm rõ hai lần, 15/07/2025 (trang Help) và 16/07/2026 (theo báo chí).**
   - Ba nhóm bị cấm kiếm tiền: (a) generic/repetitive, (b) unsatisfying/off-putting, (c) AI personas đóng vai chuyên gia ở chủ đề nhạy cảm (sức khoẻ, pháp lý, **tài chính**, chính trị).
   - CK (tài chính) có rủi ro trực tiếp ở nhóm (c).
   - BUD có rủi ro ở luật reused content: "readings of other materials you did not originally create".
3. **Gắn nhãn AI.** Phải bật "AI use" khi nội dung **trông thật** về người, sự kiện hoặc địa điểm có thật. Pipeline hiện chỉ bật cờ `containsSyntheticMedia` khi `ai_faces`. Như vậy chưa đủ cho cảnh CL/VSD phỏng dựng sự kiện thật bằng ảnh hoặc clip AI trông như thật.

---

## 1. Giữ được quyền kiếm tiền

### 1.1 YouTube soát lại kênh sau khi đã vào YPP

Nguồn: [YouTube channel monetization policies, 1311392](https://support.google.com/youtube/answer/1311392?hl=en).
- YouTube soát định kỳ, không có lịch cố định: "Our reviewers regularly check to see whether monetizing channels follow these policies."
- Người soát xem chủ đề chính, video xem nhiều nhất, video mới nhất, video chiếm phần lớn giờ xem và metadata (tiêu đề, thumbnail, mô tả). Họ cũng có thể xem phần khác của kênh: "our reviewers can, and may check other parts of your channel".
- Luật được áp **cho cả kênh**: "Our reused content policy applies to your channel as a whole." Một làn video yếu có thể kéo cả kênh xuống.
- YouTube báo quyết định bằng email hoặc trong sản phẩm. Theo bài đưa tin ([TechCrunch 20/07/2026](https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/)), kênh thường có 21 ngày để kháng nghị.
- Theo [9269689](https://support.google.com/youtube/answer/9269689?hl=en), hệ thống quảng cáo còn theo dõi việc tự khai có chính xác hay không: "Our systems also check to see if you make consistently accurate monetization decisions on your channel." Kênh tự khai sai nhiều lần có thể mất kiếm tiền.
- Từ 10/03/2025, video mới tải lên, kể cả video đang private, có thể bị soát thêm về độ phù hợp quảng cáo, có khi do người soát, và mất tới 24 giờ. Nguồn: [10008196](https://support.google.com/youtube/answer/10008196?hl=en) và trang 1311392.

### 1.2 Inauthentic content: các mốc

- **15/07/2025:** đổi tên "repetitious content" thành "inauthentic content" và nói rõ phạm vi gồm nội dung "repetitive or mass-produced". Luật reused content không đổi.
  - Nguồn: [1311392](https://support.google.com/youtube/answer/1311392?hl=en); [SEJ 11/07/2025](https://www.searchenginejournal.com/youtube-monetization-update-spam-not-reaction-channels/550755/).
  - YouTube nêu ví dụ: kênh đăng "nearly identical narrated stories or slideshows with repeated narration".
- **21/01/2026:** thư CEO đặt việc giảm "low quality, repetitive content" và "AI slop" làm ưu tiên. Nguồn: [blog.google, 21/01/2026](https://blog.google/intl/en-in/products/platforms/from-the-ceo-whats-coming-to-youtube-in-2026/).
- **16/07/2026 (ngày theo báo chí):** chia rõ ba nhóm, áp cho mọi thành viên YPP. YouTube nói đây là làm rõ, không phải luật mới.
  - Lead kiểm 07/12/2026: chữ của ba nhóm CÓ trên trang 1311392, nhưng nhật ký thay đổi của trang chỉ ghi mốc mới nhất 15/07/2025 (đổi tên "repetitious" → "inauthentic"); mốc 16/07/2026 chỉ thấy ở báo chí dưới đây.
  - Nguồn: [TechCrunch 20/07/2026](https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/), [Tubefilter 13/07/2026](https://www.tubefilter.com/2026/07/13/youtube-inauthentic-content-monetization-policy-update/).
  - Matt Halprin (Trust & Safety, trên Creator Insider): "that exact same new tool can allow you to make lots of videos really quickly that are very similar."

Nội dung hiện hành trên [1311392](https://support.google.com/youtube/answer/1311392?hl=en), trích ngắn:

**(a) Generic or repetitive.** Định nghĩa: "content that looks like it's made with a template".
- Được kiếm tiền:
  - "Same intro and outro for your videos, but the bulk of your content is different"
  - "Similar content, like a series following a set of characters across episodes" (mỗi tập phải có cốt truyện, góc nhìn hoặc ý riêng)
- Không được kiếm tiền:
  - "Similar or repetitive content with low educational value, commentary, narratives, or minimal variation across videos"
  - "Videos where characters are put in the same situation over and over again with the same outcome"
  - "Image slideshows, templated storylines, or scrolling text with minimal or no narrative, commentary, or educational value"
  - "AI-generated content made with generic or unoriginal templates giving the impression of mass production"

**(b) Unsatisfying or off-putting.**
- Định nghĩa: nội dung "relies heavily on emotionally manipulative formulas", "mimics existing formats or stories to a degree that the videos feel interchangeable", hoặc "designed to shock or surprise viewers for the sole purpose of getting views".
- Được kiếm tiền:
  - "Content with a cohesive storyline that doesn't rely solely on shock value"
  - "Content that utilizes creative tools to assist in delivering a unique, well-researched, or creative narrative"
- Không được kiếm tiền:
  - "Content that repeatedly uses disturbing themes (such as violence or loss) without building a cohesive narrative"
  - "Content that lacks a clear narrative arc or logical progression"
  - "Content that uses deceptive or misleading imagery or narratives"

**(c) AI Personas Related to Sensitive Topics.**
- Định nghĩa: "channels that use AI-generated personas to deliver information on sensitive topics".
- Ví dụ không được kiếm tiền: "AI-generated podcast hosts offering financial guidance, investment tips, or wealth management advice", "An AI "doctor" providing medical diagnoses, health advice, or wellness remedies".

**Nguyên tắc chung cho AI:** "If you use automated tools or templates to help create your content, the final product must still demonstrate your creative vision".

### 1.3 Reused content

Nguồn: [1311392](https://support.google.com/youtube/answer/1311392?hl=en).
- Định nghĩa: kênh "repurpose content that's already on YouTube or another online source" mà "without adding significant original commentary, substantive modifications, or educational or entertainment value".
- Không được kiếm tiền:
  - "Content that exclusively features readings of other materials you did not originally create". Đây là điểm **quan trọng cho BUD** (đọc nguyên văn kinh hoặc bản dịch có sẵn) và cho mọi bài chỉ đọc lại nguồn.
  - "Content downloaded or copied from another online source without any substantive modifications"
- Trang này **không nhắc** Creative Commons hay public domain. Giấy phép CC chỉ cho phép dùng. Nó không miễn luật reused content.

### 1.4 Vì sao kênh AI-hỗ trợ, theo khuôn, không mặt dễ gặp rủi ro

Phần này suy từ các trích dẫn trên. Đây là đánh giá của tác giả, không phải lời YouTube.

| Dấu hiệu người soát dễ thấy | Luật liên quan | Kênh có nguy cơ |
|---|---|---|
| Nhiều video cùng khung: cùng mở bài, cùng cấu trúc chương, chỉ đổi tuổi hoặc ngày | (a) "minimal variation across videos" | FS (tra cứu theo tuổi, ngày tốt), VSD |
| Ảnh tĩnh nối nhau với lời đọc ít phân tích | (a) "Image slideshows ... minimal or no narrative" | BUD (nghe ngủ), FS Long |
| Đọc nguyên văn kinh, truyện hoặc tài liệu người khác viết | reused, "exclusively features readings" | BUD |
| Giọng AI xưng là chuyên gia, khuyên đầu tư hoặc tiết kiệm | (c) AI persona, tài chính | CK |
| Mở bằng cảnh gây sốc lặp đi lặp lại, tình tiết bạo lực không gắn vào mạch truyện | (b) off-putting | CL |
| Clip AI không liên quan ghép lại | (b) ("unrelated AI clips stitched together", theo Tubefilter) | mọi kênh |

Những gì đang làm tốt và nên giữ: xoay cách kể, chặn mở bài lặp, kể theo góc người xem (PR #684), dùng khuôn chương có nội dung khác nhau. Các việc này khớp với ví dụ được phép "the bulk of your content is different" và "series ... with its own plot, angle, or idea".

### 1.5 Gắn nhãn nội dung bị chỉnh sửa hoặc tổng hợp (altered/synthetic)

Nguồn: [14328491](https://support.google.com/youtube/answer/14328491?hl=en).

**Phải khai** nội dung "seems realistic". Các trường hợp:
- "Makes a real person appear to say or do something they didn't do"
- "Alters footage of a real event or place"
- Ví dụ trên trang: "AI generated music"; "Making it look like a real person has been arrested or imprisoned"; cảnh thời tiết trông thật ở một thành phố có thật mà không xảy ra.

**Không cần khai:**
- Nội dung rõ ràng không thật hoặc hoạt hình.
- Chỉnh thẩm mỹ (lọc màu, làm mờ nền...).
- AI dùng cho kịch bản, dàn ý, tiêu đề, thumbnail, phụ đề.
- Nâng cấp hoặc sửa hình, tiếng.
- "Cloning one's own voice".

**Hệ quả:**
- Khai không làm giảm doanh thu: "Disclosing AI content alone won't limit a video's audience or impact its eligibility to earn money."
- Nhiều lần không khai có thể bị YouTube tự gắn nhãn, gỡ nội dung hoặc **tạm ngưng YPP**.
- YouTube có thể tự gắn nhãn khi phát hiện C2PA hoặc dùng hệ thống nội bộ.

**Áp vào pipeline:**
- `youtube_upload.py`, `short_upload.py` và `tools/publish/upload_long.py` hiện chỉ đặt `containsSyntheticMedia=True` khi `ai_faces`.
- Cần mở rộng điều kiện: ảnh hoặc clip AI **trông như thật** mô tả sự kiện, địa điểm hoặc nhân vật **có thật**. Ví dụ: CL phỏng dựng hiện trường hay nghi phạm, VSD dựng ảnh như thật về trận đánh. Trường hợp nhạc nền do AI tạo cũng phải khai.
- Phong cách thuỷ mặc hay minh hoạ rõ ràng là tranh thì không cần khai.

### 1.6 Bảng kiểm cho pipeline: cần đổi gì, cần lưu gì làm bằng chứng

Mục đích là khi bị soát lại hoặc phải kháng nghị, kênh có thể chứng minh "creative vision" của người làm.

1. **Hồ sơ sáng tạo cho mỗi video** (lưu ngoài repo public hoặc trong `output/`). Gồm:
   - Brief hoặc ý tưởng gốc do người chọn: đề tài, góc nhìn, lý do làm.
   - Bản nháp LLM và bản sau khi Lead sửa, kèm diff để thấy phần người sửa.
   - Nguồn tham khảo đã soát sự thật.
   - Plan cảnh và các quyết định chọn hoặc loại ảnh.
   - Kết quả QA.
   - Phần lớn đã có ở plan.md, sổ cái và hf_qa. Chỉ cần gom vào một thư mục cho mỗi video và giữ ít nhất 12 tháng.
2. **Chỉ số khác biệt giữa các video trong cùng làn.** Mở rộng `khuon_lap` và chống lặp để đo:
   - độ trùng câu mở và độ trùng cấu trúc chương giữa N video gần nhất;
   - tỷ lệ cảnh hoặc ảnh dùng lại.
   - Đặt ngưỡng chặn trước khi đăng.
3. **Không làm video chỉ đọc nguyên văn.** Với kinh hoặc văn bản cổ: trích đoạn ngắn rồi giảng giải hoặc kể bối cảnh, phần bình giảng phải chiếm phần lớn thời lượng. Áp cho BUD và VSD.
4. **CK: không xưng là chuyên gia.** Giọng AI không tự giới thiệu là "chuyên gia, cố vấn tài chính". Nội dung chuyển sang giải thích khái niệm và kể chuyện. Không có câu kiểu "bạn nên mua...". Thêm dòng nói rõ nội dung là giáo dục, không phải lời khuyên đầu tư. CK đã có hướng "cho người mới", nên siết thêm ở prompt và ở lint.
5. **Mở rộng cờ AI** như mục 1.5.
6. **Tự khai quảng cáo trung thực** (xem mục 2) và lưu câu trả lời bảng hỏi tự khai theo từng video.
7. **Lượng đăng.** Nên ưu tiên ít video hơn nhưng mỗi video khác hẳn nhau. Không đăng hàng loạt các biến thể chỉ khác tham số. FS đang chạy lô tra cứu theo tuổi: mỗi video cần có lời giảng riêng, không chỉ thay tên tuổi.

---

## 2. Hướng dẫn nội dung thân thiện với nhà quảng cáo, theo ngách

Nguồn chính: [Advertiser-friendly content guidelines, 6162278](https://support.google.com/youtube/answer/6162278?hl=en) và trang lịch sử cập nhật [9725604](https://support.google.com/youtube/answer/9725604?hl=en).

Các điểm chung:
- Luật áp cho "all portions of your content (video, Short, or live stream, thumbnail, title, description, and tags)".
- Có ba mức: "can earn ad revenue", "limited ad earnings" (biểu tượng vàng trong Studio) và "no ad earnings". Trang 6162278 không định nghĩa màu biểu tượng.
- Phải trả lời bảng hỏi tự khai (self-certification questionnaire) trong Studio khi tải lên. Hệ thống đối chiếu câu trả lời với kết quả phân loại. Nếu thấy hệ thống phân loại sai, gửi yêu cầu xem xét để người soát kiểm: "If our reviewer disagrees with our automated system, we will take the reviewer's decision as final" ([9269689](https://support.google.com/youtube/answer/9269689?hl=en)).
- Các cập nhật gần đây ([9725604](https://support.google.com/youtube/answer/9725604?hl=en)):
  - 07/2025: tục mạnh trong 7 giây đầu có thể vẫn được kiếm tiền.
  - 01/2026: chủ đề gây tranh cãi được kiếm tiền đầy đủ "when the context is non-graphic and dramatized".
  - 03/2026: siết nội dung gây sốc.
  - 08/2026: làm rõ cách mô tả cái chết trong nội dung giáo dục, tài liệu và tin tức.

| Ngách | Điều trang 6162278 nói | Rủi ro bị hạn chế quảng cáo, cách tránh |
|---|---|---|
| **FS (tử vi, phong thuỷ, lịch âm)** | Trang **không có mục** về bói toán, chiêm tinh hay huyền bí. Không thấy hạn chế trực tiếp. | Rủi ro gián tiếp: (1) "scientifically unproven remedies for medical conditions" thuộc mức no ads, vì vậy không nói đặt vật phẩm phong thuỷ để chữa bệnh; (2) siêu dữ liệu gây hiểu lầm (theo 10008196, YouTube tăng xử lý từ 01/2025); (3) xổ số, số đề, cờ bạc. Trang 6162278 chỉ nhắc gambling liên quan trẻ em; luật Community Guidelines về cờ bạc trực tuyến siết từ 03/2025. Đề xuất không gắn "con số may mắn" với xổ số hay lô đề. Mức hạn chế cụ thể cho xổ số là **UNKNOWN**. |
| **BUD (Phật giáo)** | "Religion" chỉ xuất hiện như một nhóm được bảo vệ trong mục thù ghét. Nội dung tôn giáo trung tính không bị hạn chế. | Tránh chê bai hay so sánh hạ thấp tôn giáo khác. Tránh hứa chữa bệnh bằng tụng niệm (thuộc "unproven remedies"). Video nghe ngủ thì rủi ro chính là inauthentic hoặc reused (mục 1), không phải quảng cáo. |
| **CL (true crime)** | Kiếm tiền được: "Reports of nearby homicide events without graphic descriptions of the casualties". Bị hạn chế: "A documentary on a recent homicide featuring descriptive language of the circumstances of death"; "Highly graphic descriptions of tragedies". Không kiếm tiền: "Focus on blood ... crime scenes or accident photos with little to no context". Chủ đề lạm dụng trẻ em: "Descriptive content related to child abuse as the main topic" thuộc mức no ads. | Kể diễn biến điều tra, không tả chi tiết cái chết. Không đưa ảnh hiện trường hay máu lên thumbnail. Tránh vụ án có trẻ em là nạn nhân chính. Nếu bắt buộc làm, viết không mô tả chi tiết và chấp nhận mức hạn chế. Cập nhật 08/2026 về mô tả cái chết trong tài liệu thì trang không trích được chi tiết (**UNKNOWN**, cần đọc lại mục Violence). |
| **CK (tài chính)** | Không có mục riêng về tài chính. Gần nhất là "Enabling dishonest behavior". | Rủi ro lớn nằm ở chính sách YPP (AI persona, mục 1.2c), không ở quảng cáo. Tránh làm giàu nhanh, hứa lợi nhuận, quảng bá sàn hay coin chưa được cấp phép. Từ 09/2026 YouTube tự phát hiện khuyến mãi trả phí chưa khai ("Branded Content", theo 10008196). |
| **MIM (công nghệ, AI)** | Không có hạn chế đặc thù. | Hướng dẫn bẻ khoá, vượt bản quyền hay lách thanh toán thuộc "Enabling dishonest behavior". Giữ ở mức giới thiệu và so sánh công cụ. |
| **Chung: ngôn ngữ** | "hell/damn" được; "shit" trên tiêu đề hoặc thumbnail bị hạn chế; "f*ck" trên tiêu đề hoặc thumbnail thì không có quảng cáo. | Tiếng Việt cũng được đối xử tương tự. Lint tiêu đề nên chặn từ tục. |

---

## 3. Đòn bẩy doanh thu sau YPP

### 3.1 Quảng cáo giữa video (mid-roll) cho video từ 8 phút

Nguồn: [6175006](https://support.google.com/youtube/answer/6175006?hl=en); [blog.youtube, Mid-roll ads updates explained](https://blog.youtube/creator-and-artist-stories/mid-roll-ads-updates-explained/); [SEJ](https://www.searchenginejournal.com/youtube-details-changes-coming-to-mid-roll-ads-on-may-12/540924/).

- Điều kiện: "On monetized videos that are 8 minutes or longer, you can turn on ads during the middle of the video".
- Có ba cách đặt:
  - **Thủ công:** bạn chỉ chỗ được phép chèn, hệ thống quyết định có phát hay không.
  - **Tự động:** "our systems help find natural breakpoints".
  - **Kết hợp cả hai.**
- Nên đặt vào "a pause in audio or transition in visual". Tránh giữa câu. Studio đánh dấu đỏ những slot khó phát quảng cáo.
- Từ 12/05/2025, YouTube dồn quảng cáo vào các điểm ngắt tự nhiên. Video cũ có slot thủ công được thêm slot tự động. Theo thử nghiệm nội bộ của YouTube, kênh dùng cả hai cách có doanh thu quảng cáo cao hơn "over 5%" so với chỉ đặt thủ công. Đây là số của YouTube, chưa có nguồn độc lập xác nhận.
- Trang 6175006 **không nhắc chương (chapters)** và không nêu số mid-roll tối đa.

**Đề xuất cho Long 30 phút (kể chuyện, nghe ngủ):**
- Đặt slot thủ công **đúng tại ranh giới chương**, chỗ có im lặng hoặc chuyển cảnh. Pipeline đã sinh mốc chương trong `upload_long.py` nên có thể dùng lại.
- Bật thêm slot tự động.
- Video nghe ngủ của BUD (khi đã vào YPP): ít slot hơn và đặt xa nhau, vì quảng cáo ồn có thể làm người nghe bỏ đi. Đây là giả thuyết, cần thử A/B và đo tỷ lệ giữ chân quanh mỗi slot.
- YouTube Data API v3 có lẽ không đặt được vị trí quảng cáo (**UNKNOWN**, cần kiểm). Có thể phải đặt trong Studio, bằng tay hoặc qua Playwright với hồ sơ `studio` sẵn có.

### 3.2 Short: chia doanh thu

Nguồn: [12504220](https://support.google.com/youtube/answer/12504220?hl=en), [12843009](https://support.google.com/youtube/answer/12843009?hl=en).

- Quảng cáo giữa các Short được gộp chung mỗi tháng, trừ phần trả cho nhạc, rồi chia theo "share of total engaged views" ở từng nước. Nhà sáng tạo giữ 45% ("keep 45% of their allocated revenue").
- Short **không dùng nhạc có bản quyền** thì toàn bộ phần doanh thu đi vào quỹ nhà sáng tạo.
- Lượt xem không được tính: "Non-original Shorts", lượt xem ảo, và Short vi phạm hướng dẫn quảng cáo.
- **Từ 01/02/2027:** phải có ≥10M lượt xem Short đủ điều kiện trong 90 ngày (tính đến ngày 15 của tháng trước) mới được chia tiền tháng đó. Thiếu ngưỡng thì vẫn ở trong YPP và vẫn có doanh thu Long. Sẽ tự được chia lại khi đủ ngưỡng.
- RPM của Short thường thấp hơn Long nhiều. Không có số chính thức cho Việt Nam (**UNKNOWN**).

### 3.3 Các yếu tố quyết định RPM

- **Địa lý.** Theo ước tính của Dynamoi ([trang dữ liệu Việt Nam](https://dynamoi.com/data/youtube-adsense-rpm/vn)), RPM nhà sáng tạo ở Việt Nam khoảng **$0,22/1.000 lượt xem** và CPM phát khoảng $1,14, xếp 78/90 thị trường. Ecomobi đưa ra mức thấp hơn ($0,10–0,30) ([ecomobi](https://ecomobi.com/?p=30053)). Khán giả kiều bào ở Mỹ, Úc, Canada có CPM cao hơn nhiều, nhưng con số "$8–25" của fluxnote chưa được kiểm chứng. **Hãy đo bằng số thật trong Studio** (Analytics, Doanh thu, theo địa lý).
- **Mùa vụ.** Nhiều nguồn phụ cho thấy CPM cao nhất vào Q4 và tụt mạnh đầu tháng 1. Raptive viết: "the beginning of January typically being the lowest point of the entire year" ([Raptive](https://help.raptive.com/hc/en-us/articles/360038609991-Why-did-my-RPM-drop-at-the-beginning-of-the-year)). Google AdSense nói nhà quảng cáo chi nhiều vào cuối quý ([blog AdSense](https://blog.google/products/adsense/keep-your-audience-engaged-post-holidays/)). Tác động riêng của Tết (06/02/2027) lên CPM Việt Nam: **UNKNOWN**. Giả thuyết là chi tiêu quảng cáo tiêu dùng tăng trước Tết rồi giảm ngay sau, nhưng chưa có nguồn. Tết lại là mùa nhu cầu xem cao nhất của FS (tử vi năm mới), nên lượng xem tăng có thể bù cho CPM.
- **Định dạng.** Long ≥8 phút có mid-roll, nên RPM thường cao hơn Short nhiều. RPM tính trên mọi lượt xem; với Short thì "includes all engaged views" ([9314357](https://support.google.com/youtube/answer/9314357?hl=en)).
- **Độ phù hợp quảng cáo.** Video bị biểu tượng vàng thì có ít nhà quảng cáo hơn.

### 3.4 Các nguồn thu khác

| Tính năng | Tình trạng ở Việt Nam | Nguồn |
|---|---|---|
| Hội viên (Channel memberships) | Việt Nam **có** trong danh sách. Không áp cho kênh "made for kids". Video có nhiều nhận diện nhạc (music claims) có thể ảnh hưởng điều kiện. | [7636690](https://support.google.com/youtube/answer/7636690?hl=en) |
| Super Thanks | Việt Nam **có** trong danh sách. Video có Content ID claim hoặc tắt bình luận thì không có Super Thanks. | [10879035](https://support.google.com/youtube/answer/10879035?hl=en) |
| YouTube Shopping (chương trình tiếp thị liên kết) | Việt Nam **có** trong danh sách ([13376398](https://support.google.com/youtube/answer/13376398?hl=en), đếm 26 quốc gia; một số nguồn phụ nói 12–14). Phải ở trong YPP, đạt ngưỡng người đăng ký, không phải kênh nhạc hay kênh cho trẻ em. Nhà bán và sàn hợp tác tại Việt Nam: **UNKNOWN**, xem tab Kiếm tiền trong Studio. Từ 2027 phải chấp nhận Commerce Product Module. | [13376398](https://support.google.com/youtube/answer/13376398?hl=en), [Vietnam News/Bizhub](https://bizhub.vietnamnews.vn/youtube-shopping-affiliate-programme-launched-in-viet-nam-post362849.html), [12843009](https://support.google.com/youtube/answer/12843009?hl=en) |
| YouTube Premium / Premium Lite | Từ 01/02/2027: quỹ Premium Lite bằng 60% doanh thu thuần, phần xem Premium tính theo quỹ 30% (theo cách bản tóm tắt trang mô tả; **cần đọc lại nguyên văn**). | [12843009](https://support.google.com/youtube/answer/12843009?hl=en) |

Gợi ý theo ngách:
- Shopping hợp với MIM (thiết bị) và có thể với FS (lịch, sách tử vi). Với FS cần cẩn trọng vì quảng bá vật phẩm "chiêu tài" dễ thành hứa hẹn kết quả.
- Hội viên hợp với FS. Quyền lợi có thể là bảng tra cứu cá nhân hoá hoặc lịch tháng sớm. Phải làm nội dung mới cho hội viên, không khoá nội dung cũ.

### 3.5 Bật kiếm tiền có ảnh hưởng đến đề xuất không?

**Không.** Trang [16559651](https://support.google.com/youtube/answer/16559651?hl=en) viết:
- "focusing on recommending videos that viewers will find satisfying, irrespective of their monetization status"
- "observing no impact on search or recommendation traffic when disabling monetization on a particular video"

Cùng trang nói Short và Long được đánh giá riêng và "will not inherently confuse the algorithm".

---

## 4. Tăng trưởng sau khi bật kiếm tiền

### 4.1 Những gì không đổi

Thuật toán không ưu ái video bật hay tắt quảng cáo (mục 3.5). Thứ thay đổi là **rủi ro bị soát lại** và **động cơ tài chính**: RPM theo định dạng, tỷ trọng Long so với Short, và mốc 10M lượt xem Short từ 2027.

### 4.2 Tăng quy mô mà không chạm luật lặp

Rút từ ví dụ "được phép" của YouTube ([1311392](https://support.google.com/youtube/answer/1311392?hl=en)):
- **Series có nhân vật hoặc khung cố định nhưng mỗi tập có ý riêng** ("a series following a set of characters across episodes"). Ví dụ: FS có series tử vi theo năm sinh, mỗi tập phải có phân tích riêng, không chỉ thay tham số.
- **Intro và outro chung thì được**, miễn phần thân video khác nhau.
- **Công cụ phục vụ một câu chuyện có nghiên cứu** ("unique, well-researched, or creative narrative").
- **Đăng ít mà khác.** Thư CEO 2026 và Halprin đều nhấn rằng người xem không thích "lots of videos really quickly that are very similar".

Không có nguồn chính thống nào nêu cách các kênh không mặt cụ thể tăng quy mô. Các bài nguồn phụ về "faceless" chủ yếu là nội dung SEO thương mại nên không được trích ở đây (**UNKNOWN**).

### 4.3 Nên đo gì

Đo theo tuần, theo kênh và theo định dạng (Long, Short, Long nghe ngủ):

| Chỉ số | Lấy ở đâu | Dùng để làm gì |
|---|---|---|
| RPM theo định dạng và theo nước | Studio, Analytics, Doanh thu | Quyết định tỷ trọng Long/Short và chủ đề hợp kiều bào |
| Doanh thu trên 1.000 lượt hiển thị (= CTR × RPM / 1000) | Tự tính từ CSV Studio (đã có flow Studio CSV) | So sánh gói tiêu đề, thumbnail theo tiền thật chứ không chỉ theo lượt xem |
| Giờ xem trên mỗi người xem, người xem quay lại | Analytics, Khán giả | Đo mức gắn bó: khách quen là thứ thể hiện kênh "authentic" |
| Tỷ lệ giữ chân quanh slot mid-roll | Đường giữ chân trong Studio | Chỉnh vị trí đặt slot |
| Số video bị hạn chế quảng cáo / tổng số, và kết quả kháng nghị | Studio, Nội dung, cột Kiếm tiền | Kiểm lại lint tiêu đề và cách viết |
| Lượt xem Short đủ điều kiện trong 90 ngày | Analytics | Theo dõi ngưỡng 10M (2027) và ngưỡng kênh hoạt động 1M |

---

## 5. Âm nhạc, bản quyền và Content ID

- **Nhạc Kevin MacLeod (incompetech, CC BY 4.0).** Được dùng trên video kiếm tiền: "Yes, AND you can monetize the videos. Be sure to credit me." Credit phải nằm **trong phần mô tả**, theo mẫu `Title Kevin MacLeod (incompetech.com) / Licensed under Creative Commons: By Attribution 4.0 / https://creativecommons.org/licenses/by/4.0/` ([incompetech FAQ](https://incompetech.com/music/royalty-free/faq.html)).
  - Vẫn có claim sai do bên phân phối đăng ký nhạc vào Content ID. Incompetech dặn: "Be sure to add credits BEFORE YOU DISPUTE THE CLAIM" ([incompetech Content ID](https://incompetech.com/music/royalty-free/youtube-contentid.html)).
  - Theo [2797454](https://support.google.com/youtube/answer/2797454?hl=en), sau khi kháng nghị, bên claim có 30 ngày để trả lời. Không trả lời thì claim hết hiệu lực.
- **CC không chặn được Content ID.** Video đang có claim thì không gắn được giấy phép CC ([2797468](https://support.google.com/youtube/answer/2797468?hl=en)). Claim còn làm mất Super Thanks trên video đó (10879035) và có thể ảnh hưởng điều kiện Hội viên (7636690).
- **Short có nhạc**: một phần doanh thu được chia cho bên nhạc (12504220). Short không có nhạc có bản quyền thì toàn bộ phần doanh thu đi vào quỹ nhà sáng tạo.
- **Nhạc do AI tạo** thuộc ví dụ phải khai nhãn AI ("AI generated music", 14328491).
- **Ảnh public domain, CC hoặc ảnh AI.** Ghi credit trong phần mô tả là điều kiện của giấy phép CC BY. Credit **không** làm video trở nên "transformative". Ảnh chỉ nối nhau mà không có lời kể hay phân tích vẫn rơi vào luật slideshow. Luật hiện tại không in credit lên hình (feedback_no_onscreen_credits) vẫn đúng: credit đặt trong mô tả là đủ.
- **Video kinh CC BY-SA (BUD).** Giấy phép cho phép dùng, nhưng nếu đọc hoặc phát lại nguyên văn mà không bình giảng thì vướng reused, "exclusively features readings". BY-SA còn yêu cầu phần chuyển thể phải dùng cùng giấy phép. Việc này có xung đột với mô hình kinh doanh hay không: **UNKNOWN pháp lý**, cần đọc điều khoản cụ thể của từng nguồn.

---

## 6. BUD trước khi vào YPP: ngưỡng và cách tính

Nguồn: [72851](https://support.google.com/youtube/answer/72851?hl=en), [12843009](https://support.google.com/youtube/answer/12843009?hl=en), [13429240 (YPP mở rộng)](https://support.google.com/youtube/answer/13429240?hl=en).

- **Ngưỡng hiện tại** (đến 31/01/2027): 1.000 người đăng ký **và** 4.000 giờ xem đủ điều kiện trong 12 tháng, **hoặc** 10M lượt xem Short trong 90 ngày.
- **Giờ xem từ Short không được tính** vào 4.000 giờ. Trang viết qualified watch hours từ Short trong Shorts Feed "won't count towards the 4,000 qualified public watch hours threshold". Hai đường được tính riêng và không cộng dồn.
- **Từ 01/02/2027, với kênh mới:** 1.000 người đăng ký **và** 8.000 giờ trong 365 ngày, **hoặc** 20M lượt xem Short trong 90 ngày. Đơn nộp trước 01/02 mà chưa được duyệt có được giữ ngưỡng cũ không: **UNKNOWN**, trang không nói.
- **YPP mở rộng (fan funding):** 500 người đăng ký, 3 video công khai trong 90 ngày, cộng 3.000 giờ hoặc 3M lượt xem Short. Việt Nam **có** trong danh sách. Tầng này mở Hội viên, Super Thanks và Shopping nhưng **không** có chia doanh thu quảng cáo. Theo bài đưa tin, tầng này không đổi năm 2027.
- **Thời gian duyệt:** thường khoảng 1 tháng. Bị từ chối thì có 21 ngày để kháng nghị, hoặc nộp lại sau 30 ngày. Bị từ chối lặp lại thì phải chờ 90 ngày.
- **Hệ quả cho BUD:**
  1. Ưu tiên giờ xem Long (nghe ngủ 20–30 phút trở lên) để đạt 4.000 giờ trước 31/01/2027. Ghi chú trong memory về mốc 31/01/2027 trùng với hạn chót này.
  2. Trước khi nộp, soát toàn kênh theo mục 1: video nổi bật nhất và video mới nhất không được là kiểu "đọc nguyên văn kinh" hay "ảnh tĩnh + đọc".
  3. Nếu chậm, đi đường YPP mở rộng (3.000 giờ) để mở Super Thanks và Hội viên trước.
- **Luật kênh hoạt động từ 2027** (cho kênh đã ở trong YPP): đạt ít nhất một trong ba điều kiện. (1) 1.000 giờ trong 365 ngày. (2) 1M lượt xem Short trong 90 ngày. (3) Mỗi 90 ngày đăng 2 Long hoặc 5 Short. Lịch hiện tại của FS dư sức đạt.

---

## Đề xuất áp dụng

### P0 (làm ngay, trước 31/01/2027)

1. **Chấp nhận điều khoản YPP mới cho FS trong Studio** (các module Watch Page, Shorts, và Commerce nếu có) trước 31/01/2027. Ngày đó rơi vào Chủ nhật, nên làm sớm.
   - Nguồn: [12843009](https://support.google.com/youtube/answer/12843009?hl=en).
   - Cách đo: Studio, Kiếm tiền, trạng thái các module.
2. **BUD chạy nước rút giờ xem Long để nộp đơn trước 01/02/2027.**
   - Nguồn: 72851 và 12843009.
   - Cách đo: số giờ đủ điều kiện trong 12 tháng (Studio, tab Kiếm tiền), theo dõi theo tuần. Có ngày nộp đơn cụ thể.
3. **Soát trước khi BUD nộp đơn:** gỡ khỏi chế độ công khai hoặc làm lại các video chỉ đọc nguyên văn kinh, và các video ảnh tĩnh kèm lời đọc ít bình giảng. Đặt video tốt nhất lên đầu trang kênh.
   - Nguồn: 1311392 (reused, "exclusively features readings"; generic, "Image slideshows").
   - Cách đo: tỷ lệ video trong 30 video mới nhất và 10 video xem nhiều nhất đạt bảng kiểm.
4. **CK: bỏ vai "chuyên gia AI tư vấn tài chính".** Prompt và lint chặn các câu xưng chuyên gia, câu khuyên mua bán cụ thể, câu hứa lợi nhuận. Thêm dòng miễn trừ "nội dung giáo dục".
   - Nguồn: 1311392 (AI Personas); TechCrunch 20/07/2026.
   - Cách đo: số câu bị lint chặn mỗi kịch bản bằng 0. Hiện chưa có cảnh báo YPP: trạng thái **UNKNOWN**, cần kiểm Studio.
5. **Mở rộng điều kiện bật `containsSyntheticMedia`**: ảnh hoặc clip AI trông thật về người, sự kiện hoặc địa điểm có thật (CL, VSD), và nhạc AI. Thêm cờ `ai_realistic_event` vào plan, upload_long.py đọc cờ đó.
   - Nguồn: [14328491](https://support.google.com/youtube/answer/14328491?hl=en).
   - Cách đo: tỷ lệ video có cờ trên số video có cảnh như thật, mục tiêu 100%. Số video bị YouTube tự gắn nhãn bằng 0.

### P1 (trong 2–4 tuần)

6. **Hồ sơ "creative vision" cho mỗi video** (brief của người, diff Lead sửa trên bản nháp LLM, nguồn đã soát, plan cảnh, QA), giữ ≥12 tháng để kháng nghị.
   - Nguồn: 1311392 ("final product must still demonstrate your creative vision"; quyền kháng nghị).
   - Cách đo: % video có đủ hồ sơ.
7. **Cổng khác biệt giữa các video trong cùng làn:** so N video gần nhất, đo độ trùng câu mở, độ trùng cấu trúc chương, tỷ lệ ảnh hoặc cảnh dùng lại. Vượt ngưỡng thì chặn đăng. Đặc biệt áp cho lô tra cứu tuổi của FS.
   - Nguồn: 1311392 (a) và (b); blog CEO 2026.
   - Cách đo: điểm trùng trung bình theo làn, và số lô bị chặn.
8. **Mid-roll cho Long FS:** đặt slot thủ công tại mốc chương và bật thêm slot tự động. Thử A/B giữa hai cách (chỉ tự động, hoặc chương + tự động) trên các video cùng làn.
   - Nguồn: 6175006; blog.youtube về cập nhật mid-roll.
   - Cách đo: RPM Long, độ sụt giữ chân tại slot.
9. **Bảng tuần về doanh thu**: RPM theo định dạng và theo nước, doanh thu trên 1.000 lượt hiển thị, giờ xem trên mỗi người, tỷ lệ người xem quay lại, số video bị hạn chế quảng cáo. Ghép vào scorecard hoặc Oracle (dữ liệu doanh thu để ngoài repo public).
   - Nguồn: 9314357; 16559651.
   - Cách đo: bảng có đủ dữ liệu 4 tuần liên tiếp.
10. **Lint tiêu đề và thumbnail cho quảng cáo:** chặn từ tục, ảnh máu hoặc hiện trường (CL), câu hứa chữa bệnh (FS, BUD), "xổ số, lô đề" (FS).
    - Nguồn: 6162278.
    - Cách đo: tỷ lệ biểu tượng vàng dưới 5% video mới (mục tiêu tạm, cần chỉnh theo thực tế).
11. **FS: chuẩn bị cho mốc Short 10M/90 ngày.** Dự báo lượt xem Short đủ điều kiện trong 90 ngày. Nếu không đạt, chuyển nguồn lực từ Short sang Long và dùng Short làm cửa dẫn sang Long, không còn coi Short là nguồn thu.
    - Nguồn: 12504220, 12843009.
    - Cách đo: lượt xem Short đủ điều kiện trong 90 ngày, tỷ lệ chuyển từ Short sang Long.

### P2 (khi có dữ liệu)

12. **Hội viên cho FS** với quyền lợi là nội dung mới (lịch tháng sớm, bảng tra cứu riêng). **Super Thanks**: bật và đảm bảo video không có claim.
    - Nguồn: 7636690, 10879035.
    - Cách đo: số hội viên và doanh thu fan funding mỗi tháng.
13. **Chủ đề hợp khán giả kiều bào** (theo dữ liệu địa lý thật của kênh). Thử giờ đăng hợp múi giờ Mỹ cho một vài Long.
    - Nguồn: Dynamoi (RPM thấp ở Việt Nam).
    - Cách đo: % giờ xem từ nước ngoài, RPM theo nước.
14. **Kế hoạch mùa vụ:** dồn Long chủ lực của FS (tử vi năm Đinh Mùi 2027) vào cuối Q4 và trước Tết. Chuẩn bị cho mức RPM thấp đầu tháng 1.
    - Nguồn: Raptive, AdSense blog. Tác động của Tết là UNKNOWN.
    - Cách đo: RPM theo tháng so với năm trước.
15. **Shopping tiếp thị liên kết** thử ở MIM (thiết bị) khi kênh vào YPP.
    - Nguồn: 13376398.
    - Cách đo: doanh thu trên 1.000 lượt xem từ Shopping.
16. **Quy trình xử lý Content ID cho nhạc incompetech:** kiểm credit trong mô tả trước, rồi mới kháng nghị. Lưu ISRC và trang nguồn.
    - Nguồn: incompetech FAQ và trang Content ID; 2797454.
    - Cách đo: số claim mở và thời gian xử lý.

---

## Chưa chắc / cần PO kiểm trong Studio

- [ ] FS: tab **Kiếm tiền** có thông báo chấp nhận điều khoản 2027 (Watch Page, Shorts, Commerce Product Module) không, và đã chấp nhận chưa.
- [ ] FS: cột **Kiếm tiền** trong danh sách nội dung: những video nào đang có biểu tượng vàng, lý do, đã yêu cầu xem xét chưa.
- [ ] FS: lượt xem Short đủ điều kiện trong 90 ngày, để ước lượng ngưỡng 10M từ 02/2027. Ghi ngoài repo public.
- [ ] FS: RPM Long và Short theo nước (Việt Nam so với Mỹ, Úc, Canada...). Ghi ngoài repo.
- [ ] FS: Studio có gợi ý đặt mid-roll ở mốc chương không, và có slot đánh dấu đỏ không. Data API có đặt được slot không (**UNKNOWN**).
- [ ] FS: Hội viên, Super Thanks, Shopping có hiện để bật không. Danh sách nhà bán cho Shopping ở Việt Nam (**UNKNOWN**).
- [ ] BUD: số giờ đủ điều kiện trong 12 tháng ở tab Kiếm tiền. Ngày dự kiến đạt 4.000 giờ. Đơn nộp trước 01/02/2027 có được giữ ngưỡng cũ không (**UNKNOWN**, YouTube chưa nói).
- [ ] BUD: giấy phép cụ thể của từng nguồn video kinh CC BY-SA, và nghĩa vụ share-alike khi kiếm tiền (**UNKNOWN pháp lý**).
- [ ] CK, MIM, CL: kênh nào đang hoặc sắp nộp YPP. CK cần soát toàn kênh theo luật AI persona trước khi nộp.
- [ ] Cập nhật 08/2026 về mô tả cái chết trong nội dung tài liệu (CL): đọc lại nguyên văn mục Violence trên 6162278 (**UNKNOWN chi tiết**).
- [ ] Mức hạn chế quảng cáo cho nội dung liên quan xổ số hoặc số may mắn (**UNKNOWN**, trang AFG không nhắc).
- [ ] Thư CEO 2026 bản gốc trên blog.youtube (tài liệu này trích từ blog.google, bản khu vực Ấn Độ).
- [ ] Cách chia doanh thu Premium Lite (60%) và Premium (30%) từ 2027: bản tóm tắt trang 12843009 nêu số, nhưng cần đọc lại nguyên văn.

---

## Nguồn (truy cập 07/12/2026)

Chính thức:
- YouTube channel monetization policies (inauthentic, reused, AI personas): https://support.google.com/youtube/answer/1311392?hl=en
- YPP overview & eligibility: https://support.google.com/youtube/answer/72851?hl=en
- Changes to YPP (01/02/2027): https://support.google.com/youtube/answer/12843009?hl=en
- Expanded YPP: https://support.google.com/youtube/answer/13429240?hl=en
- Shorts revenue sharing: https://support.google.com/youtube/answer/12504220?hl=en
- Altered or synthetic content disclosure: https://support.google.com/youtube/answer/14328491?hl=en
- Advertiser-friendly content guidelines: https://support.google.com/youtube/answer/6162278?hl=en
- AFG updates history: https://support.google.com/youtube/answer/9725604?hl=en
- YouTube policy updates: https://support.google.com/youtube/answer/10008196?hl=en
- Monetization systems explained: https://support.google.com/youtube/answer/9269689?hl=en
- Mid-roll ad breaks: https://support.google.com/youtube/answer/6175006?hl=en
- Mid-roll ads updates explained: https://blog.youtube/creator-and-artist-stories/mid-roll-ads-updates-explained/
- Recommendations "good to know": https://support.google.com/youtube/answer/16559651?hl=en
- Revenue/RPM metrics: https://support.google.com/youtube/answer/9314357?hl=en
- Channel memberships eligibility: https://support.google.com/youtube/answer/7636690?hl=en
- Super Thanks eligibility: https://support.google.com/youtube/answer/10879035?hl=en
- Shopping affiliate eligibility: https://support.google.com/youtube/answer/13376398?hl=en
- Creative Commons on YouTube: https://support.google.com/youtube/answer/2797468?hl=en
- Dispute a Content ID claim: https://support.google.com/youtube/answer/2797454?hl=en
- CEO letter 2026 (blog.google, 21/01/2026): https://blog.google/intl/en-in/products/platforms/from-the-ceo-whats-coming-to-youtube-in-2026/

Nguồn phụ:
- TechCrunch 20/07/2026: https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/
- Tubefilter 13/07/2026: https://www.tubefilter.com/2026/07/13/youtube-inauthentic-content-monetization-policy-update/
- Search Engine Journal 11/07/2025: https://www.searchenginejournal.com/youtube-monetization-update-spam-not-reaction-channels/550755/
- Search Engine Journal 11/08/2026 (YPP 2027): https://www.searchenginejournal.com/youtube-updates-partner-program-terms-shorts-payout-rules/585331/
- Search Engine Journal (mid-roll 12/05/2025): https://www.searchenginejournal.com/youtube-details-changes-coming-to-mid-roll-ads-on-may-12/540924/
- Tubefilter 15/01/2026 (controversial issues): https://www.tubefilter.com/2026/01/15/youtube-sensitive-content-ad-monetization-guidelines-update/
- incompetech FAQ: https://incompetech.com/music/royalty-free/faq.html ; Content ID: https://incompetech.com/music/royalty-free/youtube-contentid.html
- Dynamoi RPM Vietnam: https://dynamoi.com/data/youtube-adsense-rpm/vn
- Raptive (RPM đầu năm): https://help.raptive.com/hc/en-us/articles/360038609991-Why-did-my-RPM-drop-at-the-beginning-of-the-year
- Bizhub, Shopping affiliate tại Việt Nam: https://bizhub.vietnamnews.vn/youtube-shopping-affiliate-programme-launched-in-viet-nam-post362849.html

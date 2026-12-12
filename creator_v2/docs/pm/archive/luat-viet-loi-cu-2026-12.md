# Luật viết lời Long cũ (lưu trữ 12/12/2026)

> Không còn áp dụng cho người viết. Cách viết hiện hành: [viet-loi-long.md](../viet-loi-long.md). Chữ dưới đây chuyển nguyên văn từ các file nêu ở từng mục; cổng tự động trong code (floor.py, lint cảnh báo...) không đổi.

## creator_v2/CLAUDE.md, Quy trình một Long, bước 3 và gạch con "Cơ chế văn xuôi"

3. **Kịch bản** `script.md`: độ dài theo câu chuyện, không cố định số phút hay số chương (chủ kênh 18/11/2026: "độ dài dài ngắn phụ thuộc vào nội dung câu chuyện, không cần cố định"; Vidocq ~43 phút được duyệt). Chỉ còn sàn tối thiểu của `floor.py`. Viết theo `docs/pm/storytelling-guide.md` **§14** (chủ kênh 15–16/11/2026, đè lên §13): trục là nhân vật + cái giá, không phải nguồn; người kể (Sonnet hoặc agy Gemini) được phóng tác điện ảnh; người soát (model còn lại) **chỉ** sửa chỗ nói tới tư liệu (tên, năm, số, chức danh, ai làm gì, lời trích) và không bịa lời/cảm xúc người còn sống — không cắt chất kể. Codex không viết/không soát lời tiếng Việt. **Lead duyệt** sau bước đó; không chờ chủ kênh (từ 11/11/2026). Chủ kênh vẫn xem bản dựng ở bước 8.
   - **Cơ chế văn xuôi (#476, chủ kênh 17/11/2026):** người kể (agy Gemini) viết văn xuôi tự do `prose.md` (mẫu giọng + dossier + số phút mỗi chương, không lint), độ dài theo câu chuyện. `python scripts/prose_to_script.py prose.md script.md` chỉ tách ở cuối câu, không đổi chữ ([PD]…[/PD] → `{pd}`); TTS đọc nguyên câu (bản A). Không giới hạn độ dài câu, cả trong brief lẫn trong code: số chữ trong brief làm người viết ép câu cụt. Viết và đọc thử CH00–CH01 trước (`python scripts/tts_sample.py <topic> script.md CH00 CH01` → `output/long/<topic>/tts_test/`), chủ kênh nghe duyệt rồi mới viết các chương còn lại.

## creator_v2/docs/pm/storytelling-guide.md, §13 (phần bảng sáu luật) và dòng "Lint cảnh báo"

## 13. Mạch kể Long (từ review của chủ kênh, Mata Hari ch03, 11/11/2026)

Các ví dụ gợi ý cho Long V2; quyền phỏng dựng mới trong hồ sơ V2 đè gợi ý cũ khi mâu thuẫn. Ví dụ lấy từ review của chủ kênh, không phải dữ kiện đã kiểm. Khi dùng phải đối chiếu `factcheck.md` của bài.

| # | Luật | Trước (lỗi) | Sau (gợi ý) |
|---|---|---|---|
| 1 | **Gộp dữ kiện thành một chặng đời.** Không tách nơi ở, năm sinh, tên con thành từng câu ngang nhau như đọc hồ sơ. Kết đoạn bằng một điểm đọng lấy từ chính dữ kiện. | Bà sống ở Java. Sau đó ở Sumatra. Năm 1897 sinh Norman-John. Năm 1898 sinh Louise Jeanne. | Theo chồng sang Đông Ấn Hà Lan, vùng đất ngày nay là Indonesia, bà sống ở Java, rồi Sumatra. Hai người có hai con: Norman-John, sinh năm 1897, và Louise Jeanne, sinh năm 1898. Bà trở thành mẹ khi còn rất trẻ. |
| 2 | **Nói giới hạn của nguồn một lần**, ngay cạnh nhận định cần giới hạn. Không dừng câu chuyện để bình về phương pháp. | “Ta chỉ có thể nói…”, “phải nói chậm hơn…”, “người kể thường có lý do để kể…” | Nhưng cuộc hôn nhân ấy không êm đềm. Qua lời kể của bà và một số người quen, MacLeod hiện lên là người hay uống rượu, dễ nổi giận. Đó là những lời kể còn lại; chúng chưa đủ để tái hiện trọn vẹn cuộc sống bên trong gia đình. |
| 3 | **Mạch kể đi tới.** Bối cảnh, địa lý cần thiết thì đặt trước; phần không tạo diễn biến thì bỏ. Câu gợi không khí không gánh thêm kết luận lịch sử. | (Kể xong chuyện gia đình mới quay lại giải thích Java ở phía nam, Sumatra ở phía tây; câu “một thế giới hoàn toàn khác” nối ngay sang nguồn gốc nghệ danh.) | Đưa địa lý lên câu mở của đoạn. Giữ câu không khí nếu mốc tuổi đúng, nhưng tách khỏi mọi kết luận cần nguồn. |
| 4 | **Mất mát lớn có khoảng lặng bằng một dữ kiện cụ thể** (ví dụ tuổi, sau khi xác minh) **trước** khi bàn nguyên nhân hay tranh cãi. Không thêm “nỗi đau xé lòng”, không tưởng tượng cảnh khóc. | (Cái chết của đứa con được kể như đối chiếu các tài liệu về nguyên nhân.) | Năm 1899, Norman-John qua đời. Cậu bé mới hai tuổi. Một số tài liệu cho rằng cả hai đứa trẻ đã bị đầu độc và chỉ Louise Jeanne sống sót. Tuy nhiên, nguyên nhân cái chết của Norman-John vẫn còn tranh cãi. |
| 5 | **Giữ trình tự thời gian.** Kết cục xa (hàng chục năm sau) để đúng chỗ của nó. Hai nguồn trông như đối lập có thể cùng đúng: kiểm trước khi kể như hai phiên bản. | “Bà được quyền nuôi con” rồi “người chồng đưa cô bé đi”, kể như hai bản đối lập; chen tin con gái mất năm 1919 vào đoạn bà sắp đi Paris. | Bà được trao quyền nuôi con gái. Nhưng trên thực tế, cô bé vẫn ở với cha. (Chưa xác minh được thì viết hẹp: “Những tài liệu còn lại chưa thống nhất về việc ai trực tiếp nuôi Louise Jeanne sau cuộc chia tay.”) |
| 6 | **Không kể hộ động cơ người thật.** Kết tiết chế; sức kéo đến từ một câu hỏi tự nhiên, không từ lời bình lạnh. | “Không còn chồng, không còn con trai, và không có nghề.” “Ánh nhìn… có thể bán.” | Cuộc hôn nhân đổ vỡ. Con trai đã mất. Ở tuổi hai mươi lăm, bà phải tìm một cách kiếm sống. Điểm đến tiếp theo là Paris. (Câu hỏi người nghe tự đặt: bà sẽ sống bằng cách nào?) |


**Lint cảnh báo** (`motion/long/script_lines.py`, chỉ cảnh báo, theo §12): `RAO_NGUON` (luật 2), `NHIP_DEU` (luật 1), `NHAY_MOC` (luật 5), `META_NGUOI_KE` (luật 2 và 6).

## creator_v2/docs/pm/storytelling-guide.md, §14 (đoạn dưới tiêu đề)

Quyền kể/phỏng dựng, giới hạn người còn sống, nhãn và routing Sonnet/Gemini được chuyển nguyên quyết định PO15–16/11 sang [hồ sơ V2](../../../docs/script/profiles/v2-narrative.md). Phần câu trọn, nguồn và vòng tự sửa theo [lõi §2–7](../../../docs/script/audio-script.md#2-hợp-đồng-giao-lời). Không biến gợi ý §13 thành cổng.

## docs/script/profiles/v2-narrative.md (toàn văn)

# V2 — delta cách viết Long từ 15/11/2026 (#430, chủ kênh duyệt A–E)

Chủ kênh: "tôi không muốn nguồn là trục kể"; xếp hạng hiện tại CK > MIM > CL. Hồ sơ này giữ quyết định PO15–16/11, đè gợi ý cũ trong storytelling-guide §13 khi mâu thuẫn; không mở rộng quyền sang BUD.

1. **Trục kể = nhân vật + cái giá.** Mỗi Long có một người (hoặc một hộ/ một khoản tiền với CK), một mục tiêu hay nỗi sợ, chuỗi lựa chọn → hậu quả. Đối chiếu "phim kể / hồ sơ ghi / nguồn A–B" chỉ dùng 1–2 lần làm cú twist, KHÔNG làm trục hay lộ trình.
2. **Tách 3 vai.** Người nghiên cứu: `factcheck.md` + hồ sơ truyện (dòng thời gian, nhân vật, xung đột, chi tiết đắt, mâu thuẫn nguồn và bản đã chọn). Người kể: viết lời từ hồ sơ, tự do sáng tạo trong luật dưới. Người soát (model khác họ người kể): chỉ chặn sai sự thật, số ngoài factcheck, lời/cảm xúc bịa cho người còn sống, nội dung nguy hiểm; không cắt chất kể.
3. **Phỏng dựng và giả thuyết được phép**, dựng từ tư liệu, đánh `{pd}` cuối câu: cảnh của câu ấy tự mang nhãn PHỎNG DỰNG như phụ đề phim (`scenekit.write`, #431 mục B; một câu được mang nhiều dấu, vd `{beat: diễn biến} {pd}`). **Nới 16/11 (chủ kênh duyệt A):** chi tiết không khí — thời tiết, ánh sáng, âm thanh, đồ vật, người vô danh — kể thẳng, KHÔNG rào bằng lời ("hãy hình dung" lặp mỗi chương nghe như xin lỗi, kéo người nghe ra khỏi truyện). Rào bằng lời ("có lẽ", "biết đâu", câu hỏi tu từ) chỉ khi đoán nội tâm/động cơ của người thật có tên. Không bịa bằng chứng, con số, phán quyết.
4. Theo lõi §6: ~8% rào nguồn là gợi ý Long, nguồn lên `srcnote`/`sub`. Khi các nguồn lệch: người kể chọn bản đáng tin nhất (ghi lý do trong factcheck), chỉ kể hai bản khi chính sự lệch là điểm hấp dẫn.
5. **Người còn sống** (nạn nhân, người bị nghi oan…): chỉ theo nguồn xác thực, kèm dẫn chứng thật trên hình; không dựng lời hay nội tâm.
6. **Câu cho tai nghe (PO16/11):** theo lõi §2/§5. Gợi ý đỉnh hai nhịp: câu ngắn để lặng rồi câu dài ngân; không coi đây là quota hay lint.
7. **Lời thoại phỏng dựng (chủ kênh duyệt D, 16/11):** được dựng câu thoại ngắn cho nhân vật lịch sử đã mất từ lâu khi hợp diễn biến tư liệu, đánh `{pd}` (nhãn PHỎNG DỰNG trên hình), không đặt trong ngoặc trích, không gắn `[TRÍCH DỊCH]`. Lời trích THẬT vẫn phải có nguồn. Người còn sống: giữ luật 5, không dựng lời.
8. **Model:** người kể là Sonnet hoặc agy Gemini; người soát là model còn lại. Codex không viết/không review lời tiếng Việt (mất dấu, cắt chất kể — bake-off #430).
9. **Chỉnh 16/11/2026 (chủ kênh): "không cần soát kỹ như vậy, chỉ tập trung những chỗ … có liên quan tới tư liệu thì phải chính xác, những chỗ khác cứ để … phóng tác mới ra phong cách điện ảnh".**
   - Người soát CHỈ sửa câu chạm tư liệu: tên người/nơi, năm/ngày, con số, chức danh, sự kiện ai làm gì, lời trích. Mọi thứ khác — không khí, cảnh, hình ảnh, nhịp, kịch tính, cảm giác của người vô danh — để nguyên, không cắt, không bắt thêm `{pd}`/"hãy hình dung".
   - Nhãn PHỎNG DỰNG trên hình: dùng khi cảnh minh hoạ một sự việc cụ thể không có ảnh thật; không bắt buộc cho câu không khí.
   - Giới hạn duy nhất ngoài tư liệu: không bịa lời nói, nội tâm hay cảm xúc cụ thể của người thật còn sống.
10. **§13 luật 2 và 6** ("nói giới hạn nguồn", "không kể hộ động cơ") chỉ còn là gợi ý giọng văn cho người kể, không phải lý do để người soát cắt câu.


## creator_v2/docs/pm/model-routing.md, hai dòng "Viết lời Long" và "Soát lời Long"

| Viết lời Long (người kể) | Sonnet hoặc agy Gemini (chủ kênh đang nghe so sánh, #430) | model còn lại | — | Bake-off #430: Gemini kịch tính nhưng hay bịa chi tiết tư liệu; Sonnet cuốn và chặt. Codex mất dấu tiếng Việt, loại [ĐO] |
| Soát lời Long (người soát) | model khác người kể (Sonnet ↔ agy) | — | — | Chỉ sửa chỗ chạm tư liệu (§14 mục 7) |

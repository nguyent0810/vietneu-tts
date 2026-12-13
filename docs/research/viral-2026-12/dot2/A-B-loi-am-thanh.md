# GH-763 · Mảng A (lời và cấu trúc kể) + B (âm thanh) cho video LONG

Ngày đo: 13/12/2026. Nguồn: phụ đề tự động/thủ công của YouTube (yt-dlp), metadata (chương, lượt xem, subs), 150 giây đầu audio của mỗi video đo bằng ffmpeg ebur128 và số liệu mức dB 100 ms (script tự viết). Mọi kết luận gắn [ĐO] hoặc [SUY LUẬN].

## 0. Mẫu và độ tin cậy

14 video Long, 14 kênh. 11 video có transcript đủ để phân tích lời (mục 1–3); 3 video chỉ có audio (Johnny Harris, Wendover, Economics Explained) vì phụ đề dính 429 sau 3 lần thử, tôi dừng theo luật brief. Audio đo được cho cả 14.

| # | Video (link) | Kênh | Lượt xem | Subs | Dài | Ngôn ngữ | Transcript |
|---|---|---|---|---|---|---|---|
| 1 | [The INSANE Truth About OpenAI](https://youtu.be/dsDcQmJHwQc) | Magnates Media | 1,28 triệu | 1,86 triệu | 39:38 | EN | có |
| 2 | [The Unbreakable Kryptos Code](https://youtu.be/jVpsLMCIB0Y) | LEMMiNO | 9,47 triệu | 5,93 triệu | 47:01 | EN | có |
| 3 | [The Panama Canal Should Not Be Possible](https://youtu.be/lx_1hV5he1k) | Thoughty2 | 1,35 triệu | 5,7 triệu | 46:59 | EN | có |
| 4 | [J.P. Morgan Documentary](https://youtu.be/5jjdErDkDZE) | Business Casual | 5,32 triệu | 1,15 triệu | 40:21 | EN | có |
| 5 | [The Jewel Thieves Who Outsmarted the World](https://youtu.be/03PJMQ5b2PE) | Fern | 2,22 triệu | 5,77 triệu | 21:24 | EN | có |
| 6 | [Why the Average New Car Costs $50,000](https://youtu.be/QEVTeJtzJFo) | PolyMatter | 194 nghìn | 1,93 triệu | 16:28 | EN | có |
| 7 | [Tóm tắt toàn bộ tội ác Khmer Đỏ và Pol Pot](https://youtu.be/5lApNYKsGrg) | Taca WHY | 2,79 triệu | 713 nghìn | 29:52 | VI | có |
| 8 | [4000 năm lịch sử Việt Nam trong 61 phút](https://youtu.be/8zm03EjUOVo) | Văn Vở | 5,53 triệu | 496 nghìn | 61:34 | VI | có |
| 9 | [Pol Pot đã bị "kết thúc" như thế nào](https://youtu.be/BJnDgbcydjs) | Trạm Cuối | 3,06 triệu | 460 nghìn | 20:15 | VI | có |
| 10 | [Giấu người trong quầy bán thịt, Hồng Kông thập đại kỳ án](https://youtu.be/93JplhmS4Q4) | Tra Án | 1,78 triệu | 453 nghìn | 25:15 | VI | có |
| 11 | [Vụ án sát nhân Lululemon](https://youtu.be/6oM6qGMMm0Y) | iamhamy | 486 nghìn | 233 nghìn | 69:53 | VI | có |
| 12 | [How One River Built Egypt](https://youtu.be/20CgG5pUv9Q) | Johnny Harris | 3,14 triệu | 8,04 triệu | 41:27 | EN | không |
| 13 | [Why Botswana Got So Wealthy](https://youtu.be/PXuQ5ZEBfTA) | Wendover | 1,22 triệu | 4,92 triệu | 18:42 | EN | không |
| 14 | [AI Is Speedrunning India's Economic Demise](https://youtu.be/4hPRHFTY08I) | Economics Explained | 2,40 triệu | 2,9 triệu | 17:35 | EN | không |

Mức "outlier" [ĐO] so với trung vị 25 video gần nhất của kênh (chỉ tính được cho 6 kênh EN): Business Casual 5,32 triệu / 392 nghìn = 13,6 lần; Thoughty2 2,0 lần; Magnates 1,6 lần; LEMMiNO 1,2 lần (kênh toàn video hàng triệu); Fern 0,46 lần (video mới 9/12, chưa đủ tuổi); PolyMatter 0,8 lần. Kênh VN tôi không kéo được trung vị (429), dùng tỉ lệ view/subs làm thay thế: Văn Vở 11,1 lần, Trạm Cuối 6,6 lần, Taca WHY 3,9 lần, Tra Án 3,9 lần, iamhamy 2,1 lần. Nghĩa là: 3 video trong mẫu (Fern, PolyMatter, một phần LEMMiNO) thực ra là "video bình thường của kênh lớn", không phải outlier; giữ vì chúng cho ví dụ cấu trúc sạch. Kết luận về "cơ chế gây outlier" chủ yếu dựa Business Casual, Văn Vở, Trạm Cuối, Taca WHY, Tra Án, Thoughty2.

Cảnh báo dữ liệu VN: phụ đề VN là tự động, sai chính tả nhiều ("Fromping", "Ponp"), nên tôi chỉ dùng để xem cấu trúc, không dùng để đếm chữ chính xác.

## 1. Mở đầu (3 phút đầu): kiểu hook, lời hứa, vòng mở

| Video | Kiểu hook (0:00) | Lời hứa nói thẳng? | Vòng mở trong 3 phút | Khi nào payoff đầu tiên |
|---|---|---|---|---|
| Magnates OpenAI | Trích đoạn phỏng vấn "Why should we trust you? / You shouldn't" (0:00–0:09), rồi nêu lời hứa: "trying to overthrow their CEO", "abandoning their original principles", "the insane history", "affects us all" | Có, 30 giây, liệt kê 3 điều | Mâu thuẫn "đảo chính CEO" nằm ở đoạn mở, trả ở phần 8 (~29:20) | Cụm "Sam extremely good at becoming powerful... island full of cannibals" ở 1:57 là payoff nhân vật nhỏ; payoff lời hứa lớn sau 29 phút |
| LEMMiNO Kryptos | Không hook; vào thẳng bối cảnh: toà nhà CIA, nghệ sĩ Sanborn, tấm đồng đục chữ (0:05). Hook là chính vật thể: "some sort of code... concealed by at least two ciphers" (0:41) | Không | Mã chưa ai giải (K4) | K1–K3 được giải ở ~11–17 phút; vòng K4 mở xuyên suốt và kết bằng "go and solve the damn thing" |
| Thoughty2 Panama | Giọng đùa: "Hello, this is 42. In 1534, Charles V had a brilliant idea" rồi bẻ lái bằng châm biếm ("stolen. I mean, purchased"). Lời hứa ở 1:20 và 2:00: "27,000 người chết", "bốn thế kỷ cố nối hai đại dương cách nhau 50 dặm" | Có, ở 1:20–2:00 (sau mở truyện) | "Tại sao 350 năm không ai đào nổi?" | Từ 2:00 chuyển sang Lesseps; trả lời "tại sao" rải đều |
| Business Casual JP Morgan | Câu cách ngôn: "Examine the success of any titan... you will find a coveted green commodity... Money" | Gián tiếp (tiền = chủ đề) | Gần như không có vòng mở; kể theo thời gian | Không có payoff đơn; là tiểu sử tuyến tính, hấp dẫn nhờ nhân vật |
| Fern Jewel Thieves | Mở giữa hành động: "An Audi smashes through the glass facade of a mall in Dubai" (0:00), kể 3 phút vụ cướp 4 triệu USD, rồi "What if they're all somehow connected?" (1:15) | Gián tiếp: câu hỏi "liên kết hay không" | Vòng mở lớn: 3 vụ cướp ở 3 thành phố có liên quan không | ~16:00 (khoảng 75% video): dấu vân tay khớp, "bingo". Trước đó ~14 phút chỉ có tiền sử nhân vật |
| PolyMatter xe giá | Con số: "84% xe mới bán ở Mỹ không phải xe, mà là xe tải" (0:00) | Không nói; câu hỏi ngầm "vì sao xe tải thống trị" | Chuỗi nguyên nhân (thuế gà, CAFE) | Ngay 0:50–2:30: trả lời nguyên nhân 1 rồi 2 rồi 3. Điểm nhấn "ability to opt out" ở 7:30 |
| Taca WHY Khmer Đỏ | Khung chính trị đương đại: "lớp trẻ Campuchia đòi đất online... video này là lời nhắc" (0:00–0:25), rồi 2 phút lùi lại lịch sử | Có: "một lời nhắc cho cả hai nước" | Không rõ, là tóm tắt tuyến tính | Không rõ payoff; giá trị là tóm tắt gọn |
| Văn Vở 4000 năm | Niềm tự hào quốc gia + hài: "Trên sân nhà chúng ta không ngán bất cứ ai. Từng đánh bại 3 trong 5 cường quốc" (0:00), kèm disclaimer "để giải trí, không có tính tham khảo" (0:30), "Ok, bắt đầu thôi" | Có (toàn bộ lịch sử trong 1 video) | Không | Không có; giá trị là "một lần học xong". 21 chương theo triều đại (chương = nhà) |
| Trạm Cuối Pol Pot | Cold open bạo lực rồi câu hỏi: "Hắn từng ra lệnh giết hại hàng triệu người... Vì sao một thế lực từng thống trị cả một dân tộc lại bị quét sạch chỉ trong vài tuần?" (0:00–0:55) | Có (câu hỏi cuối đoạn mở) | "Sụp đổ trong vài tuần" | Phần cuối (19:00–19:30): cái chết im lặng, không quốc kỳ, "công lý đến quá muộn hoặc chưa bao giờ đến" |
| Tra Án Hồng Kông | Kết quả giật gân: "cô gái 16 tuổi mất tích, dấu vết ở quầy bán thịt heo... tin đồn thịt heo" (0:00–0:25), rồi "lùi thời gian về ngày 29/4/2008" | Có (hỏi "tại sao cô gái bị sát hại") | Ai giết, vì sao, thịt heo | 12:20–19:20: bắt Đinh Khởi Thái, tìm thấy mảnh thi thể ở cống, tức ~50–75% video |
| iamhamy Lululemon | Hậu quả + nghịch lý: "hơn 300 vết thương, còn người kia bị trói, kể rằng bị hai tên cướp tấn công" (0:00–0:30) | Ngầm: nghi ngờ lời kể | Ai thực sự giết người; lời kể nạn nhân có đáng tin? | Kết luận ở ~68:00: "người sống sót chính là hung thủ", tức ~97% video. Cả video 70 phút giữ vòng mở này |

Tóm lại [SUY LUẬN từ 11 video có transcript]:
- Cold open trong 11 video: 6 mở bằng kết quả/hậu quả giật gân (Trạm Cuối, Tra Án, iamhamy, Magnates, Fern theo cách cảnh hành động, Thoughty2 theo cách nhân vật + châm biếm); 2 mở bằng con số/sự kiện lệch (PolyMatter, Văn Vở "3 trong 5 cường quốc"); 2 mở bằng tuyến tính hay cách ngôn (Business Casual, LEMMiNO). Hai video chậm nhất vẫn thắng nhờ chủ đề lớn (JP Morgan là chủ đề tìm kiếm sẵn có; Kryptos có bí ẩn tự thân), không nhờ hook.
- Lời hứa nói thẳng trong 30–120 giây xuất hiện ở 6/11 video (Magnates, Thoughty2, Trạm Cuối, Tra Án, Taca, Văn Vở).
- Vòng mở dài nhất (trả ở ~97% video): iamhamy. Fern trả ở 75%. Magnates trả ở ~74% (29:20 của 39:38). Trạm Cuối và Tra Án trả ở 50–95%.

Với CL (Long 25–45 phút): mẫu gần nhất là Tra Án (25 phút) và Trạm Cuối (20 phút) cho VN; Magnates và Fern cho EN. Cả bốn có cold open ≤ 30 giây rồi "lùi lại" bằng một câu chuyển.

## 2. Nhịp chương, re-hook ở ~50% và ~75%, kết

[ĐO] số chương theo metadata YouTube: Magnates 12 (Part 1–10, "Start Your Own Business" ở 17:00), LEMMiNO 13 (theo chủ đề: bảng Vigenère, giải K2, K4, "IDBYROWS mishap"), PolyMatter 10, Văn Vở 21 (mỗi triều đại một chương, 2–7 phút), Economics Explained 13, Johnny Harris 8 (chương dài 2–10 phút). Business Casual, Thoughty2, Fern, Taca, Trạm Cuối, Tra Án, iamhamy: 0 chương.

Nhịp chương [SUY LUẬN]: Magnates ~3 phút/chương; Văn Vở ~3 phút; Johnny Harris ~5 phút; LEMMiNO ~3,6 phút nhưng chương cuối rất dài (K4: 27→45 phút). Không có chương nào dưới 1:30.

Re-hook giữa video (lấy mẫu phụ đề ở ~50%, ~75%):
- Magnates ~50% (19:00–20:00): "Elon wanted to take over OpenAI... leaving. Unfortunately for OpenAI, this meant he was also taking his investment money... huge funding problem... employees worried" rồi "very controversial decision: switch to for-profit". Đây là re-hook dạng "mất tiền, sự kiện mới" nối thẳng vào chương sau. Ở ~75% (29:20–30:00): "Friday Sam was kicked out... by Saturday, something very unexpected" là cliffhanger mini.
- Thoughty2 ~50% (23:20): "yellow fever... less than a year... one case" (payoff số liệu) rồi "So, Stevens arranged the logistics. Gorgas dealt with the mosquitoes. Finally..." (tóm tắt chương cũ, mở chương mới). ~75%: bắt đầu địa chính trị Trung Quốc/Huawei, mở vòng cập nhật thời sự (45:30).
- Fern ~50% (10:20–11:00): "April 15th 2007... Audi's explode through the entrance" (lặp lại cảnh cold open ở giữa video, đúng chỗ khớp câu chuyện); ~75% (16:00): "bingo, fingerprints match". Đây là cấu trúc "lặp cold open, rồi trả lời".
- Business Casual ~50% (19:30–20:30): "Corsair Pact" mini-anecdote, "Morgan refused to dock until both parties agreed... holding railroad presidents hostage" rồi cái chết của người cha ("perhaps liberating"). Re-hook bằng giai thoại nhân vật, không bằng câu hỏi.
- Trạm Cuối ~50% (9:35–10:25): kể số liệu quân sự ("tiêu diệt hơn 38.500", "5800 phương tiện"), rồi "Đó chính là thời điểm Việt Nam hiểu rằng..." (câu chuyển chương, mở hướng mới).
- Tra Án ~50% (12:20): "Đội chống án đã mai phục... 11 giờ đêm xuất hiện" cảnh bắt người; ~75% (18:40–19:20): "mùi hôi thối giống chuột chết bốc ra từ cống thoát nước" rồi "hơn 20 mảnh thịt". Mỗi lần dùng chi tiết giác quan (mùi, bùn) làm điểm kéo.
- LEMMiNO ~50% (23:20): chi tiết lạ "chữ Q thừa", "Star Trek? James Bond?" (đoán), mở chương K4 (24:00). Ở ~75% (35:00): "one method that's not just theory but actually has some evidence" rồi biểu đồ mã hoá 2013.
- iamhamy 50% (34:40–35:20): giày bẩn, ba lô, "đi cùng một người đàn ông da trắng khác, mặc toàn đồ đen" rồi "chi tiết này đã lập tức...": cliffhanger giữa câu.

Kết (cuối ~1–2 phút):
- Magnates: nói "Nah, I'm just kidding. None of this was AI" (36:30), tức cú twist ngay sau câu "This entire video was created by...". Sau đó teaser video khác "click here, the story of the $47 billion cult" ở 39:00. Trước đó kết luận "results will impact us all" lặp lại tuyên bố hứa ở 0:38.
- LEMMiNO: khép bằng người xem ("Maybe one of you watching right now will break the unbreakable... Go and solve the damn thing").
- Thoughty2: callback cold open ("I think at least Charles V would be delighted"), kết sau 15 giây số liệu.
- Business Casual: quảng cáo Acorns ở 38:30–39:30 rồi giới thiệu sách Chernow, kết "stay smart".
- Fern: tóm tắt số liệu (380 vụ, hàng trăm triệu USD, "most of them were never caught") rồi link video khác.
- Tra Án: kết đạo đức/cảm xúc ("lời cảnh tỉnh cho những cạm bẫy... hãy thêm yêu thương, thấu hiểu cho con trẻ... Vương Gia Mai tìm thấy sự bình yên").
- Trạm Cuối: kết bằng câu nghịch lý công lý ("Công lý đã đến quá muộn hoặc có lẽ chưa bao giờ đến").
- Văn Vở: kết giáo huấn yêu nước ("không được phép quên đi lịch sử... triều đại nào ăn chơi xa đọa thì sớm muộn diệt vong"), xin đăng ký.
- iamhamy: tòa tuyên chung thân, rồi cảnh hiện nay của cửa hàng, hoa và bức tranh gốm chữ "love" (kết bằng hình ảnh địa điểm, giống kiểu điện ảnh).

[SUY LUẬN] Kết thúc của VN thiên về lời khuyên/đạo đức (Tra Án, Văn Vở) hoặc nghịch lý (Trạm Cuối); kết EN thiên về callback (Thoughty2), mời người xem tham gia (LEMMiNO) và teaser sang video khác (Magnates, Fern).

## 3. Cách nói số, giọng người kể, từ cảm xúc

Số trong lời (từ transcript) [ĐO]:
- EN nói số theo cách người nói: "around $4 million worth of gems", "a 21 trillion-dollar GDP", "84%", "five grand on a $70,000 Super Duty", "$22,000 up to $28,000", "27,000 people". Không đọc chữ số lẻ; làm tròn và so sánh ("three and a half times more F-series than Civics"). PolyMatter và Thoughty2 gắn từng con số vào người cụ thể hoặc so sánh.
- VN (auto-sub): "hơn 300 vết thương", "38.500 quân... 5800 phương tiện", "29 tháng 4 năm 2008", "356 năm trị vì", "khoảng 90 năm". VN kể số tuyệt đối có độ chính xác cao, ít làm tròn kiểu so sánh ("gấp bao nhiêu lần"), ngoại trừ iamhamy ("300 vết thương chỉ vì một chiếc quần legging", đặt số cạnh vật nhỏ).
- Script của ta (đọc): "bốn chục nghìn... chín mươi sáu nghìn — gấp hai phẩy bốn lần" (mim-t3-gia-xe-mua, CH00) tức đã nói số theo lời nói và gắn với nỗi đau cụ thể. Phù hợp với kiểu PolyMatter/Thoughty2, chưa thấy khác biệt xấu.

Giọng người kể và từ cảm xúc [SUY LUẬN]:
- Magnates: nhãn cảm xúc đặt thẳng trong tiêu đề và lời ("INSANE", "crazy", "terrified", "tragically", "extremely"), người kể không giấu quan điểm.
- Thoughty2: châm biếm, tự nói ngoài lề ("stolen—I mean purchased", "every minute of which you'll hate and wish you were dead"). Đây là kiểu "người kể có cá tính", không cần diễn xuất.
- LEMMiNO: ít từ cảm xúc, nhưng có câu thấm ("Everyone will know your name... the whole circus"), kết bằng thách thức người xem.
- Business Casual: giọng kể trang trọng, tính từ cổ điển ("titan of industry", "tragically", "liberating").
- Fern: thì hiện tại, kể điện ảnh ("Several figures dressed in black jump out"), ít bình luận; nguồn dẫn rõ ("According to a GQ article", "partially based on this article by The New Yorker", "link in the description").
- PolyMatter: "we/our" ("Americans, with our well-documented love of convenience"), khô nhưng có câu châm.
- Taca WHY, Văn Vở: văn nói đời thường, lặp "mà", "thì", "nên là"; có bình luận ngoài lề ("biết nói sao cho đúng đây", "ăn lông ở lỗ"); đưa giá trị quốc gia vào lời.
- Trạm Cuối: kể bằng giọng nghiêm trọng, ngữ điệu kịch ("kẻ đã biến Phnom Penh... thành phố ma", "địa ngục trần gian"), câu ngắn gối nhau.
- Tra Án: giọng thông tin trung tính, giác quan mạnh ở điểm nóng, kết đạo đức.
- iamhamy: văn nói thân mật, giải thích thương hiệu cho người chưa biết ("Dành cho ai chưa biết thì Lululemon là..."), "thì" lặp nhiều, dựng hiện trường chi tiết ("giày cỡ 14... bước vào vũng máu").

Điểm đáng chú ý: 5 trong 5 kênh VN dùng hậu quả trước, lùi lại sau; 6/6 kênh EN có transcript có trích nguồn hoặc nêu "according to / based on" ít nhất một lần trong 3 phút đầu, nhưng ở VN chỉ Văn Vở có disclaimer (và nó là câu đùa "để giải trí").

## 4. Âm thanh (14 video, 150 giây đầu; [ĐO] trừ khi ghi khác)

Cột: LUFS tích hợp, LRA, "đáy" = mức dB phân vị 5 (phần yên nhất, thường là nhạc nền + khoảng lặng), "gap" = chênh giữa mức nói (P80) và đáy, "% lặng" = tỉ lệ cửa sổ 100 ms thấp hơn mức nói 15 dB, "lặng ≥0,4s/phút" = số khoảng lặng ≥0,4 giây mỗi phút, "chữ/phút" = số từ trong phụ đề từ 5–150 giây (VN: âm tiết/phút vì mỗi từ VN là một âm tiết).

| Video | LUFS | LRA | gap (dB) | % lặng | lặng≥0,4s/phút | chữ/phút |
|---|---|---|---|---|---|---|
| Magnates OpenAI | -11,7 | 6,6 | 20,6 | 16 | 9,2 | 125 |
| LEMMiNO Kryptos | -18,6 | 3,1 | 15,9 | 6 | 3,2 | 172 (phụ đề 2 dòng, ước hơi cao) |
| Thoughty2 Panama | -20,6 | 5,7 | 19,9 | 14 | 8,8 | 145 |
| Business Casual JP Morgan | -22,2 | 2,7 | 23,6 | 14 | 4,0 | 142 |
| Fern Jewel Thieves | -14,9 | 4,3 | 17,0 | 7 | 4,0 | 151 |
| PolyMatter xe giá | -17,1 | 5,4 | 20,6 | 16 | 8,8 | 126 |
| Johnny Harris Egypt | -15,0 | 5,7 | 13,6 | 3 | 1,2 | không có phụ đề |
| Wendover Botswana | -24,3 | 2,6 | 20,4 | 12 | 4,8 | không có phụ đề |
| Economics Explained | -18,7 | 2,7 | 20,3 | 18 | 8,8 | không có phụ đề |
| Taca WHY Khmer Đỏ | -14,8 | 2,7 | 23,2 | 29 | 18,8 | 225 |
| Văn Vở 4000 năm | -14,1 | 5,5 | 29,0 | 14 | 7,6 | 294 |
| Trạm Cuối Pol Pot | -10,6 | 5,0 | 20,9 | 20 | 5,2 | 166 (phụ đề thiếu, ước thấp) |
| Tra Án Hồng Kông | -15,0 | 1,9 | 20,6 | 20 | 10,0 | 223 |
| iamhamy Lululemon | -18,2 | 2,5 | 17,0 | 7 | 0 | 276 |

Phát hiện [ĐO]:
1. LUFS rất khác nhau: EN tài liệu -15 đến -24 LUFS (Business Casual -22, Wendover -24, tức nhỏ hơn mức -14 mà ta chuẩn hoá). Các kênh VN thiên về to: -10,6 đến -15 (trừ iamhamy -18). Không có tương quan rõ giữa to và lượt xem (Business Casual -22 LUFS có 13,6 lần trung vị; Magnates -11,7 chỉ 1,6 lần). YouTube hạ mức của file to hơn -14 xuống [SUY LUẬN từ chính sách chuẩn hoá phổ biến, chưa kiểm nguồn chính thức ở đợt này], nên chạy ta ở -14 là hợp lý, không nên chạy to hơn.
2. LRA ở 150 giây đầu: 1,9–6,6 LU, đa số < 6. Intro có nhạc to hơn thoại thường kéo LRA lên (Magnates 6,6; Johnny Harris 5,7). Mức giọng giữa các video đồng đều.
3. Đáy so với mức nói (gap): 13,6 dB (Johnny Harris, nhạc nền liên tục, chỉ 3% khoảng lặng) đến 29 dB (Văn Vở). Trong EN, trung vị ~20 dB. Số này là cận trên của "nhạc nền thấp hơn giọng" vì đáy có thể là lặng thật; nghĩa là nhạc đặt khoảng ≥ 14–20 dB dưới giọng ở đa số video EN. Ta đặt 16 dB (docs/pm/dao-dien-hinh-anh.md dòng 389) nằm trong khoảng, gần phía to hơn.
4. Khoảng lặng: Taca WHY có nhiều khoảng lặng nhất (18,8 lần/phút, 29% cửa sổ lặng); iamhamy 0 lần nhưng chỉ 7% lặng (kể liên tục, nhạc nền thế chỗ). Magnates, Thoughty2, PolyMatter, Economics Explained: 8,8–9,2 lần/phút, tức một khoảng lặng ≥0,4 giây mỗi ~7 giây. LEMMiNO và Johnny Harris ít khoảng lặng (1–3 lần/phút), nhịp kể liền. [SUY LUẬN] Không có "nhịp lặng chuẩn" chung; nhịp lặng tương quan với phong cách kể (liền với bí ẩn kỹ thuật, ngắt nhiều với kể chuyện).
5. Tốc độ: EN 125–172 từ/phút (đa số 125–150, tức nhịp bình thường). VN auto-sub 166–294 âm tiết/phút; tiếng Việt nói thông thường khoảng 200–250 âm tiết/phút [SUY LUẬN, không có nguồn đã kiểm], nên Taca/Tra Án (≈225), iamhamy (276), Văn Vở (294) nhanh hơn trung bình. Văn Vở nhanh nhất mà vẫn 5,5 triệu lượt: nhịp nhanh và hài là một phần cá tính.
6. Nhạc dưới giọng và SFX [SUY LUẬN từ phổ + transcript có thẻ [Music]]: Fern có thẻ [music] gần như mỗi 15–20 giây (nhạc dẫn cảnh rõ); Tra Án, iamhamy, Trạm Cuối có [âm nhạc] rải rác (nhạc xuất hiện ở điểm nhấn, không phủ đều); Thoughty2 và PolyMatter hầu như không có thẻ nhạc trong 3 phút, tức nhạc rất thấp hoặc chỉ nền; Magnates có "[Music]" ở các đoạn đệm giữa chương. Tôi không đo được độ nén "ducking" riêng (chưa có stem tách rời); chỉ ước theo gap. Chỉ số "onsets" tôi tính lúc đầu (đếm đột biến mức trong vùng lặng) quá nhiễu (23–71 lần/phút do nhịp âm tiết), nên bỏ, không dùng để nêu SFX/phút.

## 5. So với giọng TTS của ta (đọc cl-five-points/script.md 60 dòng đầu, mim-t3-gia-xe-mua/script.md 40 dòng đầu)

Thống kê script [ĐO]: cl-five-points 408 dòng, 7976 chữ, trung bình 19,5 chữ/dòng, 35 dấu `{pd}`, 29 dấu `‖`, 10 chương; mim-t3-gia-xe-mua 259 dòng, 6458 chữ, 24,9 chữ/dòng, 22 `{pd}`, 9 `‖`, 10 chương.

Giống đối thủ:
- Cold open bằng cảnh/khoảnh khắc (CL: "Chiều ngày 4 tháng 7 năm 1857, ngày Quốc khánh...", gạch rời tay; MIM: mưa, giá 40 nghìn thành 96 nghìn). Giống kiểu Fern (cảnh) và Tra Án/iamhamy (hậu quả trước).
- Có câu hỏi vòng mở rõ ("Vậy rốt cuộc ai là người đứng ở đầu phố hôm ấy?", "Vậy đúng cái gì vừa đổi trong mười phút ấy?"), giống Trạm Cuối/Magnates.
- Số nói theo lời nói ("gấp hai phẩy bốn lần", "Tám trăm đến một nghìn người").
- Trích nguồn có lời ("Trên trang giải thích chính thức... Uber phủ nhận", "Trong bài giải thích đăng ngày 8 tháng 3 năm 2023, Grab...") giống Fern ("according to a GQ article"); kênh VN lớn trong mẫu hầu như không làm vậy (chỉ Văn Vở có disclaimer). [SUY LUẬN] Đây là điểm khác biệt có ích của ta.

Khác:
1. Lời hứa nói thẳng sớm: Magnates liệt kê lời hứa 3 điều ở 0:12–0:38; Thoughty2 nêu ở 1:20–2:00; Trạm Cuối ở 0:55. Script CL nêu lời hứa muộn hơn: sau cảnh mở, "Khoan đã... ai là kẻ đứng ở đầu phố?" rồi mới có "Gangs of New York không đáng bị chế giễu" (đoạn chuyển thật sự khoảng dòng 40–55). Script MIM nêu lộ trình ở cuối CH00: "Hôm nay, mình lần theo nó — từ vỉa hè..., qua... bốn mươi ba góc phố giả lập" (khoảng dòng 25–28). Khoảng 60–90 giây, tương đương Thoughty2, chậm hơn Magnates/Trạm Cuối.
2. Câu dài hơn: MIM 24,9 chữ/dòng (một dòng nhiều mệnh đề). So với phụ đề EN (mỗi ý ~10–15 từ, các kênh như PolyMatter dùng câu dài vừa phải) thì dài hơn nhưng không phải vấn đề với TTS ngắt `{pd}`. [SUY LUẬN]: nên kiểm nghe bản render thay vì kết luận từ chữ.
3. Tính cách người kể: đối thủ có giọng riêng (Thoughty2 châm biếm, Văn Vở hài, Magnates cảm xúc thẳng). Script CL/MIM văn trau chuốt, ít tự bình luận ngoài lề, ít nói "mình" ngoài lộ trình. [SUY LUẬN] Hợp "story-first" và "artist stance" đã chốt; không nên ép hài.
4. Nhịp lặng: script có `{pd}` ~1 mỗi 11–12 dòng (CL) và 1 mỗi 12 (MIM). Đối thủ EN có ~9 khoảng lặng ≥0,4 giây mỗi phút; Taca WHY 19/phút. Không đo được tốc độ audio ta ở đợt này (không render), nên đây là việc kiểm khi có bản render: đo `silencedetect` cùng cách để so ra con số thật.
5. Re-hook giữa video và "lặp cold open": Fern lặp cảnh mở ở 50% video; Magnates dùng "Start Your Own Business" làm điểm nghỉ ở 43%; Thoughty2 callback đầu-cuối. Hai script đọc (60/40 dòng đầu) chưa cho thấy điểm này; cần đọc cả script mới kết luận cho ta.

## 6. Kết luận để chuyển

### (1) Chuyển được cho 6 kênh
- Lời hứa trong 30–90 giây, nói thẳng một câu về điều người xem sẽ biết ("vì sao... trong vài tuần", "ai thật sự là..."). Có ở Magnates, Trạm Cuối, Thoughty2 [ĐO]. Cho CL (hội kín/băng đảng) và CK (cách món quen kiếm tiền) làm được ngay với công cụ hiện có: chỉ là một câu cuối CH00, không tốn render.
- Lặp lại cảnh/chi tiết mở ở khoảng 50% (Fern) và callback ở cuối (Thoughty2). Với ta: một clip hay một ảnh của cold open xuất hiện lại cùng câu kể mới ở giữa video; kết kể lại hình mở đầu bằng thông tin mới. Dùng thư viện tư liệu và HyperFrames sẵn có, không cần quay người.
- Chi tiết giác quan để kéo ở 50–75% (Tra Án: mùi, bùn, mảnh thi thể; iamhamy: giày cỡ 14). Phù hợp CL và BUD/VSD kể sử; MIM/CK dùng chi tiết con số hoặc màn hình.
- Số nói thành lời + gắn người cụ thể (PolyMatter, MIM của ta). Giữ.
- Nguồn nói ra trong lời (Fern: "according to a GQ article"; ta: "Trên trang giải thích chính thức... Uber"). Giữ: nó là nét riêng của ta so với kênh VN lớn.
- Kết thúc bằng một câu nghịch lý/hình ảnh địa điểm (Trạm Cuối "công lý đến quá muộn"; iamhamy hoa trước cửa hàng) thay vì lời khuyên đạo đức (Tra Án, Văn Vở) nếu muốn khác với đối thủ VN.

### (2) Khác gì quy trình hiện tại (v4, director, storytelling)
- v4/storytelling-guide đã có 5 dạng mở đầu, nguồn có hàng rào, "story-first". Phát hiện này không mâu thuẫn; thêm hai điều chưa thấy trong script đọc: lời hứa nói sớm (≤90 giây), và lặp cold open giữa video.
- Mức âm lượng: ta chuẩn hoá -14 LUFS, đối thủ EN tài liệu thường nhỏ hơn (-17 đến -24 trong 150 giây đầu) và kênh VN to hơn (-10 đến -15). Ta ở giữa; không cần thay.
- Nhạc: 16 dB dưới giọng của ta nằm trong khoảng 14–20 dB mà phổ đo gợi; cổng 12–21 dB là hợp lý.

### (3) Đề xuất cho v5 (cho chủ kênh duyệt, không phải luật)
1. Thử nghiệm A/B ở đoạn mở: một bản có "câu lời hứa" ngay sau cold open (≤60–90 giây) và một bản như hiện tại, đo giữ chân 30 giây và 3 phút. Cùng chủ đề, cùng kênh; chủ kênh chọn cặp.
2. Thử "lặp cold open" ở ~50% cho 2–3 Long CL, đo AVP quanh mốc đó (so lại với Long trước không có).
3. Khi có bản render, chạy cùng script đo (tôi để `aud.py` trong thư mục mảng) trên 150 giây đầu để lấy: LUFS, gap, khoảng lặng/phút, âm tiết/phút của TTS ta, so với bảng mục 4. Đề xuất đây là "đồng hồ tham chiếu" cho chủ kênh, không phải cổng.
4. Không làm gì về hài/châm biếm cưỡng ép; giữ giọng "artist" hiện tại, vì đối thủ thành công nhờ giọng riêng, không nhờ công thức mượn.

### (4) Không nên chép
- Disclaimer "để giải trí, không tham khảo" của Văn Vở (có thể là cách tránh nghĩa vụ nguồn; ta có luật nguồn riêng).
- Tiêu đề/nhãn "INSANE", "crazy" của Magnates; kết đạo đức rập khuôn của Tra Án; giọng bình luận chính trị đương đại của Taca WHY (rủi ro nội dung).
- Quảng cáo giữa video (Business Casual, PolyMatter, Magnates) vì không liên quan đến cơ chế giữ chân của ta.
- Kể "ai đúng/ai sai" về nhân vật còn sống (CL/FS/BUD): giữ luật hiện hành.
- Số "chữ/phút" của kênh VN từ auto-sub: không dùng làm mục tiêu cho TTS.

### (5) Giới hạn dữ liệu
- 3 video thiếu transcript do 429 (Johnny Harris, Wendover, Economics Explained); MrBallen không tải được (thiếu metadata/audio), đã bỏ khỏi mẫu.
- Phụ đề VN tự động sai chính tả; số từ/phút VN có thể thấp (Trạm Cuối) hoặc cao do nhận dạng.
- Chỉ đo 150 giây đầu audio; mid-video nhạc/SFX không đo được. Không tách stem nên "ducking" là ước từ gap, không phải đo.
- Trung vị kênh chỉ có cho kênh EN và dùng 25 video mới nhất (kênh lớn có thể lệch). Kênh VN dùng tỉ lệ view/subs.
- "Outlier" không đồng đều: Fern, PolyMatter không phải outlier; tuyên bố cơ chế dựa nhiều vào Business Casual, Văn Vở, Trạm Cuối, Taca, Tra Án, Thoughty2.
- Tốc độ nói tiếng Việt "bình thường" 200–250 âm tiết/phút là ước chưa có nguồn đã kiểm.
- Không đọc đủ script CL/MIM của ta (chỉ 60/40 dòng đầu theo brief) nên so sánh re-hook giữa video và kết chưa làm.

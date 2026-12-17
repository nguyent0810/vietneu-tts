"""Dựng 12 spec Short VSD giai thoại lô 5 (gt5_*, đăng các ngày lẻ 01–23/01/2027, 11:00 UTC) -> output/cl_staging/vsd/gt/specs/.

Làm y hệt lô 4 (build_gt4_specs.py, dùng lại helper của build_gt_specs.py; không đổi spec cũ):
- A/B thẻ chữ khung 0: 6 card (son-mai, mystic_force) + 6 nocard (dossier, asian_drums), nhãn "VSD-5-card|nocard".
- TN6 "leo thang" (#772 T5): 6 bài, "bạn" từ câu 2, cú lật ở 70–80%; 6 bài đối chứng không gọi "bạn" trước câu cuối.
  Phối chéo đủ 4 ô, mỗi ô 3 bài: card×leo {haibatrung, thanhtong, ngulao}, card×control {khanhdu, vannga, baquat},
  nocard×leo {dinhchieu, ylan, dangdung}, nocard×control {vanthinh, nguyentrung, boichau}.
- Lời 13–14 câu (agy viết 2 bản/đề, Lead chọn + sửa tối thiểu; bản thô: output/cl_staging/vsd/gt/agy_raw_gt5_variants.md).
Chạy từ gốc repo: .venv/bin/python pipelines/vsd/tools/build_gt5_specs.py [id ...]
"""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("build_gt4_specs", Path(__file__).with_name("build_gt4_specs.py"))
G4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G4)
G = G4.G
ROOT, P, pan, ts, src, stamp, split, close, hook = G.ROOT, G.P, G.pan, G.ts, G.src, G.stamp, G.split, G.close, G.hook
window, lst, quote, ring = G4.window, G4.lst, G4.quote, G4.ring
GT = G4.GT
AI_NOTE = G4.AI_NOTE
CARD = dict(theme="son-mai", bgm="mystic_force.mp3")
NOCARD = dict(theme="dossier", bgm="asian_drums.mp3")
J = {}

# ---------------------------------------------------------------- 1 Hai Bà Trưng (CARD + TN6)
J["gt5_haibatrung"] = dict(
 slot="2027-01-01", ab="VSD-5-card", tn6=True, **CARD, ai=True,
 kicker="GIAI THOẠI · NĂM 40", foot="Hai Bà Trưng · Mê Linh",
 title="Hai Bà Trưng: Thái thú phải bỏ chạy",
 desc="Năm 40, Thái thú Tô Định dùng luật pháp trói buộc người Giao Chỉ; Trưng Trắc, Trưng Nhị khởi binh đánh Luy Lâu, Tô Định bỏ chạy về Nam Hải, 65 thành hưởng ứng và Trưng Trắc xưng vương ở Mê Linh.",
 tags=["#haibatrung", "#trungtrac", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: Hậu Hán thư chỉ chép Tô Định dùng pháp luật trói buộc, việc Tô Định giết Thi Sách là theo Đại Việt sử ký toàn thư; chuyện Trưng Trắc ra trận không mặc tang chồng là lời tương truyền. Về kết cục năm 43, Hậu Hán thư chép Mã Viện chém Hai Bà, còn sử Việt chép Hai Bà thế cô mà mất (tương truyền gieo mình xuống sông Hát).",
 lines=[
  "Nắm trọn **luật pháp** trong tay, viên Thái thú Giao Chỉ lại bị **Hai Bà Trưng** lật ngược thế cờ.",
  "**Bạn** thử đặt mình vào đất **Giao Chỉ** xưa, khi viên Thái thú dùng luật **trói buộc** người Việt.",
  "**Trưng Trắc** và **Trưng Nhị** là con gái Lạc tướng huyện **Mê Linh**.",
  "Chồng Trưng Trắc là **Thi Sách**, người **Chu Diên**, được Hậu Hán thư và Toàn thư cùng chép.",
  "Thái thú **Tô Định** dùng luật trói buộc, Toàn thư chép y **giết Thi Sách**, còn Hậu Hán thư không ghi.",
  "**Bạn** đừng nghĩ nỗi đau mất chồng sẽ khiến người phụ nữ ấy **cúi đầu**.",
  "Mùa xuân năm **bốn mươi**, Hai Bà **khởi binh**, đánh thẳng trị sở **Luy Lâu**.",
  "Tương truyền khi ra trận, **Trưng Trắc** không mặc **đồ tang chồng** để giữ **khí thế** cho quân.",
  "Nhưng cú đảo chiều lớn nhất mà **bạn** sắp thấy lại đến ngay sau **tiếng hô** ấy.",
  "**Tô Định** phải **bỏ chạy** về **Nam Hải**, còn Cửu Chân, Nhật Nam, Hợp Phố đồng loạt hưởng ứng.",
  "Hai Bà lấy **sáu mươi lăm** thành, Trưng Trắc tự lập làm vua, gọi là **Trưng Vương**, đóng đô ở **Mê Linh**.",
  "Năm bốn mươi hai, nhà Hán sai **Mã Viện** sang; năm bốn mươi ba, Hai Bà thua ở **Cấm Khê** và mất, làm vua khoảng **ba năm**.",
  "Sử gia **Lê Văn Hưu** bàn trong Toàn thư: Hai Bà là đàn bà, **hô một tiếng** mà dựng nước xưng vương **dễ như trở bàn tay**.",
  "Từ hai người con gái Mê Linh, **Hai Bà Trưng** đã để lại khí phách **xưng vương**, bạn nghĩ sao về bản lĩnh này?"],
 scenes=[
  hook(0, "MÙA XUÂN NĂM 40 · MÊ LINH", "THÁI THÚ", "BỎ CHẠY", [0, "lật"], "ai_hb_elephants", "50% 45%"),
  P(1, "ai_hb_banner", "GIAO CHỈ · THẾ KỶ I", [1, "trói"], 1.0, 1.45, 0.5, 0.5, 0.45),
  ts(2, "HUYỆN MÊ LINH", [("TRƯNG TRẮC", "Con gái Lạc tướng", [2, "trưng"]), ("TRƯNG NHỊ", "Em gái", [2, "nhị"])]),
  src(3, "HẬU HÁN THƯ · TOÀN THƯ", "Chồng Trưng Trắc", "Là [[Thi Sách]], người Chu Diên.", [3, "thi"], "CHU DIÊN", [3, "chu"]),
  split(4, ("THÁI THÚ", "TÔ ĐỊNH", [4, "tô"]), ("TOÀN THƯ CHÉP", "GIẾT THI SÁCH", [4, "giết"])),
  stamp(5, "TANG", "喪", "KHÔNG CÚI ĐẦU", [5, "cúi"]),
  P(6, "hb_dongho", "TRANH ĐÔNG HỒ · HAI BÀ RA TRẬN", [6, "luy"], 1.0, 1.35, 0.5, 0.5, 0.45),
  window(7, "KHÔNG TANG", "TƯƠNG TRUYỀN", "GIỮ KHÍ THẾ CHO QUÂN", [7, "khí"], 170),
  stamp(8, "LẬT", "翻", "CÚ ĐẢO CHIỀU", [8, "đảo"]),
  P(9, "ai_hb_flee", "TÔ ĐỊNH BỎ CHẠY VỀ NAM HẢI", [9, "chạy"], 1.0, 1.45, 0.5, 0.5, 0.45),
  ring(10, "THÀNH TRÌ", 65, "THÀNH", [10, "sáu"], "TRƯNG VƯƠNG", [10, "vương"]),
  ts(11, "KHÁNG HÁN", [("NĂM 42", "Mã Viện sang", [11, "mã"]), ("NĂM 43", "Thua ở Cấm Khê", [11, "cấm"])]),
  quote(12, "Hô một tiếng mà dựng nước xưng vương dễ như trở bàn tay.", "LÊ VĂN HƯU · TOÀN THƯ"),
  close(13, "Bạn nghĩ sao về **bản lĩnh** này?", 2)],
 cues=[([0, "lật"], "drum", .8), ([9, "chạy"], "drum", .9), ([12, "hô"], "paper", .8)],
 sources=["Nguồn: Hậu Hán thư, Nam Man truyện (Trưng Trắc con gái Lạc tướng Mê Linh, vợ Thi Sách; Tô Định dùng pháp luật trói buộc; chiếm 65 thành, xưng vương; Mã Viện sang năm 42–43); Đại Việt sử ký toàn thư (Tô Định giết Thi Sách; Tô Định chạy về Nam Hải; lời bàn của Lê Văn Hưu); Wikipedia tiếng Việt, mục Hai Bà Trưng."],
 ai_what="đoàn voi chiến, bờ sông dựng cờ và cảnh Tô Định bỏ chạy",
 imgs=["hb_dongho"])

# ---------------------------------------------------------------- 2 Lê Văn Thịnh (NOCARD)
J["gt5_vanthinh"] = dict(
 slot="2027-01-03", ab="VSD-5-nocard", tn6=False, **NOCARD, ai=True,
 kicker="GIAI THOẠI · NHÀ LÝ", foot="Thái sư Lê Văn Thịnh",
 title="Lê Văn Thịnh: Thủ khoa bị chép hóa hổ",
 desc="Lê Văn Thịnh đỗ đầu khoa thi Nho học đầu tiên năm 1075, năm 1084 đòi được sáu huyện ba động Quảng Nguyên, làm tới Thái sư; năm 1096 Toàn thư chép ông hóa hổ trên hồ Dâm Đàm mưu hại vua rồi bị đày.",
 tags=["#levanthinh", "#nhaly", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: Đại Việt sử lược chép vụ hồ Dâm Đàm vào tháng 11 năm 1095 và chỉ nói khói sương, không có chuyện hóa hổ; Toàn thư chép vào năm 1096 kèm chi tiết con hổ. Nhiều nhà nghiên cứu xem đây là án oan.",
 lines=[
  "Ít ai ngờ **Lê Văn Thịnh**, vị **thủ khoa đầu tiên** đòi lại đất biên giới, lại bị sử chép **hóa hổ mưu giết vua**.",
  "Ông là người **hương Đông Cứu**, Bắc Ninh, sống vào thời **nhà Lý**.",
  "Tháng hai năm một nghìn không trăm bảy mươi lăm, vua **Lý Nhân Tông** mở khoa **Minh kinh bác học**, khoa thi Nho học **đầu tiên**.",
  "Sách **Toàn thư** chép ông **đỗ đầu** và được vào **hầu vua học**.",
  "Năm một nghìn không trăm tám mươi tư, ông đến **trại Vĩnh Bình** bàn việc **biên giới** với quan nhà Tống.",
  "Nhà Tống phải trả lại **sáu huyện**, **ba động** thuộc **châu Quảng Nguyên**.",
  "Người Tống có thơ tiếc rằng: vì tham **voi Giao Chỉ**, bỏ mất **vàng Quảng Nguyên**.",
  "Sang năm một nghìn không trăm tám mươi lăm, ông được làm **Thái sư**.",
  "Nhưng năm một nghìn không trăm chín mươi sáu, **Toàn thư** chép vụ lạ ở **hồ Dâm Đàm**, tức **Hồ Tây**.",
  "Vua ngự thuyền nhỏ xem đánh cá, chợt **mây mù** nổi lên, tiếng **mái chèo** rào rào đến gần, vua lấy **giáo ném**.",
  "Mù tan, trong thuyền có **con hổ**, người đánh cá **Mục Thận** quăng lưới trùm lên thì ra là **Thái sư Lê Văn Thịnh**.",
  "Sử nói ông có gia nô nước **Đại Lý** giỏi phép lạ, nhưng vua nghĩ ông **có công**, không nỡ giết mà đày lên **Thao Giang**.",
  "Nhiều nhà nghiên cứu sau này cho chuyện hóa hổ là **hoang đường**, có thể là **án oan**, còn quê Đông Cứu nay thờ ông như **vị khai khoa**.",
  "Từ vị **thủ khoa đầu tiên** đến án đày đầy nghi vấn, **Lê Văn Thịnh** có chịu oan không, bạn nghĩ sao?"],
 scenes=[
  P(0, "ai_vt_tiger", "HỒ DÂM ĐÀM · TOÀN THƯ CHÉP", [0, "hổ"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(1, "NHÀ LÝ", [("ĐÔNG CỨU", "Quê ở Bắc Ninh", [1, "đông"]), ("THỜI LÝ", "Triều Lý Nhân Tông", [1, "lý"])]),
  window(2, "1075", "KHOA THI ĐẦU TIÊN", "MINH KINH BÁC HỌC", [2, "minh"]),
  P(3, "ai_vt_exam", "ĐỖ ĐẦU · HẦU VUA HỌC", [3, "đầu"], 1.0, 1.45, 0.5, 0.5, 0.45),
  stamp(4, "BIÊN", "邊", "TRẠI VĨNH BÌNH · 1084", [4, "biên"]),
  split(5, ("NHÀ TỐNG TRẢ", "6 HUYỆN", [5, "sáu"]), ("CÙNG", "3 ĐỘNG", [5, "ba"])),
  quote(6, "Vì tham voi Giao Chỉ, bỏ mất vàng Quảng Nguyên.", "THƠ NGƯỜI TỐNG"),
  stamp(7, "THÁI SƯ", "師", "NĂM 1085", [7, "thái"]),
  src(8, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Năm 1096", "Vụ lạ trên [[hồ Dâm Đàm]], tức Hồ Tây.", [8, "dâm"], "HỒ TÂY", [8, "tây"]),
  P(9, "ai_vt_fog", "VUA NGỰ THUYỀN NHỎ XEM ĐÁNH CÁ", [9, "giáo"], 1.0, 1.45, 0.5, 0.5, 0.45),
  lst(10, "MÙ TAN", [("CON HỔ TRONG THUYỀN", [10, "hổ"]), ("MỤC THẬN QUĂNG LƯỚI", [10, "lưới"]), ("LÀ LÊ VĂN THỊNH", [10, "thái"])]),
  window(11, "THAO GIANG", "KHÔNG NỠ GIẾT", "ĐÀY LÊN", [11, "đày"], 170),
  P(12, "vt_statue", "TƯỢNG THỜ LÊ VĂN THỊNH", [12, "khai"], 1.0, 1.6, 0.5, 0.4, 0.3),
  close(13, "Ông **có chịu oan** không?", 3)],
 cues=[([0, "hổ"], "drum", .8), ([9, "giáo"], "drum", .9), ([12, "oan"], "paper", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (khoa thi Minh kinh bác học năm 1075, Lê Văn Thịnh đỗ đầu; năm 1084 bàn cương giới ở trại Vĩnh Bình, nhà Tống trả sáu huyện ba động châu Quảng Nguyên; năm 1085 làm Thái sư; năm 1096 vụ hồ Dâm Đàm, Mục Thận quăng lưới, đày lên Thao Giang); Đại Việt sử lược; Wikipedia tiếng Việt, mục Lê Văn Thịnh."],
 ai_what="con hổ trên thuyền, buổi thi và thuyền vua trên hồ",
 imgs=["vt_statue"])

# ---------------------------------------------------------------- 3 Trần Khánh Dư (CARD)
J["gt5_khanhdu"] = dict(
 slot="2027-01-05", ab="VSD-5-card", tn6=False, **CARD, ai=True,
 kicker="GIAI THOẠI · NHÀ TRẦN", foot="Nhân Huệ vương Trần Khánh Dư",
 title="Trần Khánh Dư: Từ bán than tới Vân Đồn",
 desc="Trần Khánh Dư từng là con nuôi vua, phạm tội phải về Chí Linh bán than; được tha, làm Phó đô tướng quân giữ Vân Đồn, cuối năm 1287 bị xiềng vì đánh không lợi, xin khất vài ngày rồi đánh tan đoàn thuyền lương Trương Văn Hổ.",
 tags=["#trankhanhdu", "#vandon", "#nhatran", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: Toàn thư chép chuyện vua gặp thuyền than ở Bình Than vào năm 1282; tội trước đó của ông là vụ tư thông với công chúa Thiên Thụy. Sử ghi trận thuyền lương vào tháng 12 năm Đinh Hợi (đầu năm 1288 dương lịch).",
 lines=[
  "Ít ai ngờ người từng **bán than** như **Trần Khánh Dư** lại **hai lần** từ kẻ có tội thành người lập công.",
  "Là **Nhân Huệ vương** nhà Trần, ông có công đánh giặc, được Thượng hoàng nhận làm **Thiên tử nghĩa nam**, con nuôi vua.",
  "Sau ông **phạm tội nặng**, bị đánh roi suýt chết, tước hết quan tước, tịch thu gia sản, về **Chí Linh** bán than.",
  "Khi vua đóng thuyền ở **bến Bình Than**, thấy thuyền lớn chở than có người lái **đội nón lá**, mặc áo ngắn.",
  "Vua ngờ là **Nhân Huệ vương**, sai người đuổi gọi, ông đáp: lão là **người buôn bán**, có việc gì mà phải triệu.",
  "Vua bảo **người thường** tất không dám nói thế; gặp mặt, vua than nam nhi đến nỗi này thực là **cùng cực**.",
  "Vua **tha tội**, ban áo ngự, cho ngồi dưới các vương, trên công hầu, rồi ông làm **Phó đô tướng quân** giữ **Vân Đồn**.",
  "Cuối năm **một nghìn hai trăm tám mươi bảy**, thuyền lương quân Nguyên do **Trương Văn Hổ** chỉ huy tiến vào, ông đánh **không lợi**.",
  "Thượng hoàng sai trung sứ **xiềng ông về kinh**, ông xin khất **hai, ba ngày** lập công rồi về chịu **búa rìu**.",
  "Trung sứ nghe theo, ông liệu **thuyền lương nặng** tất đi sau nên thu nhặt **tàn quân** chờ sẵn.",
  "Thuyền lương quả đến, ông **đánh tan**, bắt lương thực, khí giới **nhiều không kể xiết**, được Thượng hoàng **tha tội**.",
  "**Mất lương**, quân Nguyên lâm vào thế khốn, đến năm **một nghìn hai trăm tám mươi tám** thua lớn ở **Bạch Đằng**.",
  "Hai lần từ kẻ có tội hóa người lập công, bản lĩnh **Trần Khánh Dư** thật **hiếm có**, bạn có nể ông không?"],
 scenes=[
  hook(0, "NHÂN HUỆ VƯƠNG · NHÀ TRẦN", "BÁN THAN", "LẬP CÔNG", [0, "hai"], "ai_kd_charcoal", "50% 50%"),
  P(1, "kd_sac", "SẮC PHONG THỜ NHÂN HUỆ VƯƠNG", [1, "nghĩa"], 1.0, 1.5, 0.5, 0.45, 0.4),
  lst(2, "PHẠM TỘI NẶNG", [("ĐÁNH ROI SUÝT CHẾT", [2, "roi"]), ("TƯỚC HẾT QUAN TƯỚC", [2, "tước"]), ("VỀ CHÍ LINH BÁN THAN", [2, "chí"])]),
  P(3, "ai_kd_charcoal", "BẾN BÌNH THAN · THUYỀN CHỞ THAN", [3, "nón"], 1.0, 1.45, 0.5, 0.5, 0.45),
  quote(4, "Lão là người buôn bán, có việc gì mà phải triệu.", "TRẦN KHÁNH DƯ · TOÀN THƯ"),
  src(5, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Vua gặp người lái thuyền than", "Nam nhi mà đến nỗi này thì thực là [[cùng cực]].", [5, "cùng"], "VUA THAN", [5, "than"]),
  P(6, "kd_vandon", "VÂN ĐỒN · QUẢNG NINH NGÀY NAY", [6, "vân"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(7, "CUỐI NĂM 1287", [("THUYỀN LƯƠNG", "Trương Văn Hổ chỉ huy", [7, "trương"]), ("TRẬN ĐẦU", "Đánh không lợi", [7, "lợi"])]),
  stamp(8, "KHẤT", "乞", "HAI, BA NGÀY", [8, "khất"]),
  split(9, ("THUYỀN LƯƠNG", "NẶNG · ĐI SAU", [9, "nặng"]), ("ÔNG", "CHỜ SẴN", [9, "chờ"])),
  P(10, "ai_kd_fleet", "ĐÁNH TAN THUYỀN LƯƠNG", [10, "tan"], 1.0, 1.45, 0.5, 0.5, 0.45),
  window(11, "BẠCH ĐẰNG", "NĂM 1288", "QUÂN NGUYÊN THUA LỚN", [11, "bạch"], 170),
  close(12, "Bạn có **nể** ông không?", 1)],
 cues=[([0, "hai"], "drum", .8), ([8, "khất"], "paper", .8), ([10, "tan"], "drum", .9)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (Trần Khánh Dư được làm Thiên tử nghĩa nam; phạm tội bị đánh roi, tước quan, về Chí Linh bán than; vua gặp thuyền than ở Bình Than, tha tội, ban áo ngự; làm Phó đô tướng quân giữ Vân Đồn; tháng 12 năm Đinh Hợi đánh không lợi bị xiềng, xin khất rồi đánh tan thuyền lương Trương Văn Hổ, được tha tội); Việt Nam sử lược của Trần Trọng Kim; Wikipedia tiếng Việt, mục Trần Khánh Dư."],
 ai_what="thuyền chở than trên sông và trận đánh thuyền lương",
 imgs=["kd_sac", "kd_vandon"])

# ---------------------------------------------------------------- 6 Hồ Nguyên Trừng (NOCARD)
J["gt5_nguyentrung"] = dict(
 slot="2027-01-11", ab="VSD-5-nocard", tn6=False, **NOCARD, ai=True,
 kicker="GIAI THOẠI · NHÀ HỒ", foot="Hồ Nguyên Trừng · Nam Ông",
 title="Hồ Nguyên Trừng: Tù binh thành thần súng",
 desc="Hồ Nguyên Trừng, con trưởng Hồ Quý Ly, từng nói Thần không sợ đánh, chỉ sợ lòng dân không theo; năm 1407 bị nhà Minh bắt, về sau làm quan bộ Công, chế thần thương và được tế mỗi khi tế binh khí.",
 tags=["#honguyentrung", "#nhaho", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: danh xưng Hỏa khí chi thần là cách gọi thường gặp trong sách Việt; Minh sử chép ông chế thần thương và được tế cùng binh khí. Vế đối của Hồ Quý Ly và câu sợ lòng dân không theo là theo Đại Việt sử ký toàn thư.",
 lines=[
  "Hiếm ai như **Hồ Nguyên Trừng**, **tể tướng** bại trận thành tù binh lại được chính nước địch tế như **thần súng**.",
  "Ông sinh năm một nghìn ba trăm bảy mươi tư, là **con trưởng** của **Hồ Quý Ly**, mẹ không phải công chúa.",
  "Muốn lập em là Hán Thương, Quý Ly ra **vế đối**: hòn đá lạ bằng nắm tay, có lúc **làm mây làm mưa** để nhuần thấm sinh dân.",
  "Nguyên Trừng đối: **cây thông nhỏ** ba tấc, ngày sau làm **rường cột** để chống đỡ xã tắc.",
  "Quý Ly bèn lập Hán Thương làm **thái tử**, để ông làm **bề tôi**, giữ chức **Tả tướng quốc**.",
  "Khi triều đình bàn đánh hay hòa với **nhà Minh**, ông nói: Thần **không sợ đánh**, chỉ sợ **lòng dân không theo**.",
  "Cuối năm một nghìn bốn trăm linh sáu, quân Minh sang, ông cầm quân chống, trừ trận **Lãnh Kinh** các trận đều **thua**.",
  "Tháng năm năm một nghìn bốn trăm linh bảy, ông bị bắt cùng **Hồ Quý Ly**, **Hồ Hán Thương**, giải sang **Trung Quốc**.",
  "Nhà Minh dùng ông ở **bộ Công** trông coi chế tạo súng, sau ông lên tới **Tả thị lang bộ Công**.",
  "Minh sử chép ông chế ra **thần thương**, mỗi khi **tế binh khí** đều tế cả ông.",
  "Ông được gọi là **Hỏa khí chi thần**, tức **vị thần của súng**.",
  "Nơi đất khách, ông viết **Nam Ông mộng lục**, chép chuyện **người thật việc thật** ở quê nhà.",
  "**Bảy mươi tuổi** vẫn xin ở lại làm quan, ông mất năm một nghìn bốn trăm bốn mươi sáu ở **Trung Quốc**.",
  "Bị bắt sang đất địch mà vẫn được tế như thần súng, tài năng của **Hồ Nguyên Trừng** khiến bạn **khâm phục** hay **tiếc thương**?"],
 scenes=[
  P(0, "ai_nt_cannon", "HỎA KHÍ CHI THẦN", [0, "súng"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(1, "HỒ NGUYÊN TRỪNG", [("1374", "Ông ra đời", [1, "sinh"]), ("CON TRƯỞNG", "Của Hồ Quý Ly", [1, "trưởng"])]),
  quote(2, "Hòn đá lạ bằng nắm tay, có lúc làm mây làm mưa.", "HỒ QUÝ LY RA VẾ ĐỐI"),
  P(3, "ai_nt_inkstone", "CÂY THÔNG NHỎ BA TẤC", [3, "thông"], 1.0, 1.45, 0.5, 0.5, 0.45),
  stamp(4, "BỀ TÔI", "臣", "TẢ TƯỚNG QUỐC", [4, "tả"]),
  src(5, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Bàn đánh hay hòa với nhà Minh", "Thần không sợ đánh, chỉ sợ [[lòng dân không theo]].", [5, "lòng"], "LỜI TÂU", [5, "nói"]),
  P(6, "nt_taydo", "THÀNH NHÀ HỒ · THANH HÓA", [6, "minh"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(7, ("NĂM 1407", "BỊ BẮT", [7, "bắt"]), ("GIẢI SANG", "TRUNG QUỐC", [7, "trung"])),
  window(8, "BỘ CÔNG", "CHẾ TẠO SÚNG", "TẢ THỊ LANG", [8, "súng"], 170),
  src(9, "MINH SỬ", "Chế ra thần thương", "Mỗi khi [[tế binh khí]] đều tế cả ông.", [9, "tế"], "THẦN THƯƠNG", [9, "thần"]),
  P(10, "ai_nt_cannon", "HỎA KHÍ CHI THẦN", [10, "vị"], 1.0, 1.6, 0.5, 0.5, 0.4),
  stamp(11, "MỘNG", "夢", "NAM ÔNG MỘNG LỤC", [11, "nam"]),
  ring(12, "VẪN XIN LÀM QUAN", 70, "TUỔI", [12, "bảy"], "MẤT NĂM 1446", [12, "mất"]),
  close(13, "**Khâm phục** hay tiếc thương?", 2)],
 cues=[([0, "súng"], "drum", .8), ([5, "lòng"], "paper", .8), ([10, "vị"], "drum", .9)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (vế đối hòn đá lạ – cây thông nhỏ; lời Thần không sợ đánh, chỉ sợ lòng dân không theo; các trận 1406–1407, bị bắt tháng 5 năm 1407); Minh sử (chế thần thương, tế binh khí đều tế cả ông); Minh thực lục (Tả thị lang bộ Công, năm 1443 bảy mươi tuổi xin ở lại); Wikipedia tiếng Việt, mục Hồ Nguyên Trừng."],
 ai_what="xưởng súng, bàn nghiên mực và đoàn tù binh",
 imgs=["nt_taydo"])

# ---------------------------------------------------------------- 7 Dương Vân Nga (CARD)
J["gt5_vannga"] = dict(
 slot="2027-01-13", ab="VSD-5-card", tn6=False, **CARD, ai=True,
 kicker="GIAI THOẠI · ĐINH – TIỀN LÊ", foot="Thái hậu Dương Vân Nga",
 title="Dương Vân Nga: Thái hậu trao long bào",
 desc="Năm 980, khi nhà Tống sắp sang đánh mà vua Đinh Toàn mới sáu tuổi, Thái hậu họ Dương sai lấy áo long cổn khoác cho Lê Hoàn; năm 981 Lê Hoàn phá quân Tống và lập bà làm Đại Thắng Minh hoàng hậu.",
 tags=["#duongvannga", "#lehoan", "#nhadinh", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: Toàn thư chỉ chép bà họ Dương, tên Dương Vân Nga theo dã sử. Có giả thuyết cho rằng bà và Lê Hoàn liên quan tới cái chết của cha con Đinh Tiên Hoàng; sử cũ chép thủ phạm là Đỗ Thích.",
 lines=[
  "Mẹ của vua lại tự tay khoác **long bào** cho người khác để giữ nước, đó là quyết định của **Thái hậu Dương Vân Nga**.",
  "Toàn thư chỉ chép bà **họ Dương**, tên **Dương Vân Nga** là theo dã sử; bà là vợ vua Đinh Tiên Hoàng, mẹ của **Đinh Toàn**.",
  "Năm chín trăm bảy mươi chín, **Đinh Tiên Hoàng** và con trưởng **Đinh Liễn** bị **Đỗ Thích** giết.",
  "**Đinh Toàn** mới **sáu tuổi** lên ngôi, bà làm **Hoàng thái hậu**, Thập đạo tướng quân Lê Hoàn nhiếp chính.",
  "Các đại thần **Đinh Điền**, **Nguyễn Bặc** nghi Lê Hoàn nên dấy binh, nhưng bị ông **dẹp**.",
  "Năm chín trăm tám mươi, **nhà Tống** chuẩn bị **sang đánh**.",
  "Thái hậu sai **Lê Hoàn** chọn dũng sĩ đánh giặc, lấy **Phạm Cự Lạng** làm đại tướng quân.",
  "**Phạm Cự Lạng** cùng các tướng mặc **áo trận** vào nội phủ, nói chúa thượng còn **trẻ thơ**, liều chết chặn giặc có công cũng khó ai biết.",
  "Họ bàn tôn **ông Thập đạo** làm **Thiên tử** rồi mới xuất quân, quân sĩ đều hô **vạn tuế**.",
  "Thấy mọi người quy phục, **Thái hậu** sai lấy **áo long cổn** khoác lên người **Lê Hoàn**, mời lên ngôi hoàng đế.",
  "Năm chín trăm tám mươi mốt, **Lê Hoàn** đánh tan **quân Tống**, lập bà làm **Đại Thắng Minh hoàng hậu**.",
  "Dân gian gọi bà là **Lưỡng triều hoàng hậu**, và bà mất năm **một nghìn**.",
  "Sử gia đời sau từng **chê trách**, nhưng nhiều người ngày nay nhìn lại thấy bà đặt **vận nước** lên trên ngôi của **con mình**.",
  "Gạt ngôi riêng để trao **long bào** giữ nước, **Thái hậu Dương Vân Nga** thể hiện bản lĩnh hiếm có, bạn nghĩ sao về lựa chọn ấy?"],
 scenes=[
  hook(0, "HOA LƯ · NĂM 980", "THÁI HẬU", "TRAO NGÔI", [0, "long"], "ai_vn_robe", "50% 45%"),
  P(1, "ai_vn_hoalu", "KINH ĐÔ HOA LƯ · THẾ KỶ X", [1, "dương"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(2, "NĂM 979", [("ĐINH TIÊN HOÀNG", "Bị Đỗ Thích giết", [2, "đỗ"]), ("ĐINH LIỄN", "Con trưởng cũng chết", [2, "liễn"])]),
  window(3, "6 TUỔI", "ĐINH TOÀN LÊN NGÔI", "LÊ HOÀN NHIẾP CHÍNH", [3, "sáu"], 200),
  split(4, ("ĐINH ĐIỀN · NGUYỄN BẶC", "DẤY BINH", [4, "dấy"]), ("LÊ HOÀN", "DẸP YÊN", [4, "dẹp"])),
  stamp(5, "TỐNG", "宋", "SẮP SANG ĐÁNH", [5, "tống"]),
  P(6, "ai_vn_generals", "CHỌN DŨNG SĨ ĐÁNH GIẶC", [6, "cự"], 1.0, 1.45, 0.5, 0.5, 0.45),
  src(7, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Phạm Cự Lạng nói", "Chúa thượng còn [[trẻ thơ]], liều chết có công thì ai biết?", [7, "trẻ"], "ÁO TRẬN", [7, "áo"]),
  lst(8, "Ở NỘI PHỦ", [("TÔN ÔNG THẬP ĐẠO", [8, "tôn"]), ("LÀM THIÊN TỬ", [8, "thiên"]), ("QUÂN HÔ VẠN TUẾ", [8, "vạn"])]),
  P(9, "ai_vn_robe", "ÁO LONG CỔN", [9, "long"], 1.0, 1.5, 0.5, 0.5, 0.45),
  ts(10, "NĂM 981", [("PHÁ TỐNG", "Lê Hoàn đánh tan quân Tống", [10, "tống"]), ("HOÀNG HẬU", "Đại Thắng Minh", [10, "đại"])]),
  window(11, "HAI TRIỀU", "LƯỠNG TRIỀU HOÀNG HẬU", "MẤT NĂM 1000", [11, "lưỡng"], 170),
  P(12, "ai_vn_river", "VẬN NƯỚC TRÊN NGÔI CON", [12, "vận"], 1.0, 1.4, 0.5, 0.5, 0.45),
  close(13, "Bạn nghĩ sao về **lựa chọn** ấy?", 2)],
 cues=[([0, "long"], "drum", .8), ([7, "trẻ"], "paper", .8), ([9, "long"], "drum", .9)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (năm 979 Đinh Tiên Hoàng, Đinh Liễn bị Đỗ Thích giết, Đinh Toàn sáu tuổi lên ngôi; Đinh Điền, Nguyễn Bặc dấy binh bị dẹp; năm 980 Phạm Cự Lạng cùng các tướng tôn Lê Hoàn, Thái hậu sai lấy áo long cổn khoác cho Lê Hoàn; năm 981 phá quân Tống; lập Đại Thắng Minh hoàng hậu); Wikipedia tiếng Việt, mục Đại Thắng Minh Hoàng hậu."],
 ai_what="kinh đô Hoa Lư, cảnh trao áo long cổn, các tướng vào nội phủ và trận trên sông",
 imgs=[])

# ---------------------------------------------------------------- 10 Mạc Đăng Dung (NOCARD + TN6)
J["gt5_dangdung"] = dict(
 slot="2027-01-19", ab="VSD-5-nocard", tn6=True, **NOCARD, ai=True,
 kicker="GIAI THOẠI · NHÀ MẠC", foot="Mạc Đăng Dung · Cổ Trai",
 title="Mạc Đăng Dung: Ngư dân lên ngai vàng",
 desc="Mạc Đăng Dung xuất thân đánh cá ở Cổ Trai, thi đỗ Đô lực sĩ, cầm lọng theo xe vua, năm 1527 lên ngôi lập nhà Mạc; làm vua ba năm thì nhường ngôi cho con, về Cổ Trai lấy nghề đánh cá làm vui.",
 tags=["#macdangdung", "#nhamac", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: sử nhà Lê – Trịnh lên án Mạc Đăng Dung việc giết vua Lê Chiêu Tông, Lê Cung Hoàng và năm 1540 ra hàng nhà Minh ở Nam Quan; ngày nay giới sử học đánh giá lại nhiều mặt của nhà Mạc. Khi làm Thái thượng hoàng ông vẫn quyết định việc lớn.",
 lines=[
  "Từng chỉ là người **cầm lọng** theo xe vua, **Mạc Đăng Dung** lại có ngày ngồi lên ngai vàng lập **nhà Mạc**.",
  "**Bạn** thử hình dung một chàng trai nghèo ở làng **Cổ Trai**, nay thuộc Hải Phòng, sống bằng nghề **đánh cá**.",
  "Thời vua **Lê Uy Mục** mở kỳ thi võ, ông dự thi **đánh vật** và đỗ **Đô lực sĩ**.",
  "Từ đó, ông được sung vào **đội túc vệ**, giữ việc **cầm lọng** theo xe vua.",
  "Giữa thời loạn cuối **Lê sơ**, ông cầm quân dẹp các phe, **hai mươi lăm tuổi** đã làm **Đô chỉ huy sứ**.",
  "**Bạn** đừng vội nghĩ hành trình của chàng trai đánh cá chỉ dừng ở đây.",
  "Ông thăng dần qua tước **bá, hầu, công**, đến tháng tư năm một nghìn năm trăm hai mươi bảy được phong **An Hưng vương**.",
  "Sang **tháng sáu** cùng năm, ông ép vua **Lê Cung Hoàng** nhường ngôi, lên làm vua, lập ra **nhà Mạc**.",
  "**Lê Quý Đôn** chép rằng lúc này thần dân phần nhiều **hướng về** ông, đều ra đón về **kinh đô**.",
  "Nhưng cú ngoặt khiến **bạn** bất ngờ nhất lại không nằm ở ngày ông bước lên **ngai vàng**.",
  "Cuối năm một nghìn năm trăm hai mươi chín, làm vua mới **ba năm**, ông **nhường ngôi** cho con là **Mạc Đăng Doanh**.",
  "Ông lui về làm **Thái thượng hoàng**, trở lại **Cổ Trai** và lấy nghề **đánh cá** làm thú vui.",
  "Dẫu về lại chiếc **thuyền chài**, ông vẫn là người **quyết định việc lớn**.",
  "Từ người đánh cá lên ngai vàng rồi lại về thuyền chài, **Mạc Đăng Dung** tạo nên một **vòng tròn hiếm thấy**, bạn thấy khí phách ấy thế nào?"],
 scenes=[
  P(0, "ai_dd_parasol", "CẦM LỌNG THEO XE VUA", [0, "lọng"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(1, "LÀNG CỔ TRAI", [("HẢI PHÒNG", "Quê ông ngày nay", [1, "hải"]), ("NGHỀ CHÀI", "Nhà nghèo đánh cá", [1, "đánh"])]),
  P(2, "ai_dd_wrestle", "THI ĐÁNH VẬT · ĐÔ LỰC SĨ", [2, "vật"], 1.0, 1.45, 0.5, 0.5, 0.45),
  stamp(3, "LỌNG", "傘", "ĐỘI TÚC VỆ", [3, "túc"]),
  window(4, "25 TUỔI", "ĐÔ CHỈ HUY SỨ", "GIỮA THỜI LOẠN", [4, "đô"], 180),
  P(5, "ai_dd_fisher", "CHÀNG TRAI ĐÁNH CÁ", [5, "cá"], 1.0, 1.45, 0.5, 0.5, 0.45),
  lst(6, "THĂNG DẦN", [("BÁ · HẦU · CÔNG", [6, "bá"]), ("THÁNG 4 · 1527", [6, "tư"]), ("AN HƯNG VƯƠNG", [6, "an"])]),
  src(7, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Tháng 6 năm 1527", "Ép vua [[Lê Cung Hoàng]] nhường ngôi, lập nhà Mạc.", [7, "cung"], "NHÀ MẠC", [7, "mạc"]),
  quote(8, "Thần dân phần nhiều hướng về Đăng Dung, đều ra đón về kinh đô.", "LÊ QUÝ ĐÔN · ĐẠI VIỆT THÔNG SỬ"),
  stamp(9, "NGOẶT", "轉", "CHƯA PHẢI NGAI VÀNG", [9, "ngoặt"]),
  ring(10, "Ở NGÔI", 3, "NĂM", [10, "ba"], "NHƯỜNG NGÔI CHO CON", [10, "nhường"]),
  P(11, "ai_dd_oldfisher", "VỀ CỔ TRAI · NGHỀ ĐÁNH CÁ", [11, "cá"], 1.0, 1.45, 0.5, 0.5, 0.45),
  window(12, "VIỆC LỚN", "VẪN DO ÔNG", "QUYẾT ĐỊNH", [12, "quyết"], 170),
  close(13, "Bạn thấy **khí phách** ấy thế nào?", 2)],
 cues=[([0, "lọng"], "paper", .8), ([7, "cung"], "drum", .9), ([11, "cá"], "drum", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (Mạc Đăng Dung người Cổ Trai, thuở nhỏ làm nghề đánh cá, đỗ Đô lực sĩ, sung túc vệ cầm lọng theo vua; tháng 6 năm 1527 ép Lê Cung Hoàng nhường ngôi; cuối năm 1529 nhường ngôi cho Mạc Đăng Doanh, về Cổ Trai); Đại Việt thông sử của Lê Quý Đôn (thần dân phần nhiều hướng về Đăng Dung); Wikipedia tiếng Việt, mục Mạc Thái Tổ."],
 ai_what="cảnh cầm lọng theo xe vua, thi đánh vật và thuyền đánh cá",
 imgs=[])

# ---------------------------------------------------------------- 11 Cao Bá Quát (CARD)
J["gt5_baquat"] = dict(
 slot="2027-01-21", ab="VSD-5-card", tn6=False, **CARD, ai=True,
 kicker="GIAI THOẠI · NHÀ NGUYỄN", foot="Cao Bá Quát · Chu Thần",
 title="Cao Bá Quát: Chữa bài thi, suýt mất đầu",
 desc="Năm 1841 làm sơ khảo trường Thừa Thiên, Cao Bá Quát cùng Phan Nhạ lấy son hòa muội đèn chữa bài thi phạm trường quy; Bộ Lễ nghị xử tử, vua Thiệu Trị giảm án, còn năm cử nhân thi lại đều đỗ lại.",
 tags=["#caobaquat", "#nhanguyen", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: câu Văn như Siêu, Quát vô tiền Hán là lời tương truyền; Đại Nam thực lục chép ông và Phan Nhạ chữa chữ phạm húy trong các quyển thi. Các nguồn ghi khác nhau việc năm 1855 ông tử trận hay bị bắt rồi bị xử.",
 lines=[
  "Chữa bài thi cứu người tài, **Cao Bá Quát** suýt **mất đầu**, vậy mà **năm người kia** thi lại vẫn đỗ.",
  "Ông sinh năm một nghìn tám trăm linh tám, quê **Phú Thị**, **Gia Lâm**, Hà Nội.",
  "Tương truyền người đời khen: **văn như Siêu, Quát vô tiền Hán**, xếp ông ngang **Nguyễn Văn Siêu**.",
  "Năm một nghìn tám trăm ba mươi mốt, thi Hương đỗ **Á nguyên** trường Hà Nội, ông bị **Bộ Lễ** duyệt xuống **cuối bảng**.",
  "Thi Hội nhiều lần **hỏng**, năm một nghìn tám trăm bốn mươi mốt ông làm **Hành tẩu bộ Lễ**, đi **sơ khảo** trường Thừa Thiên.",
  "Thấy vài bài hay nhưng phạm **trường quy**, ông cùng đồng sự **Phan Nhạ** lấy **son hòa muội đèn** chữa lại.",
  "Việc phát giác, Bộ Lễ nghị **xử tử**, vua **Thiệu Trị** xét giảm xuống án **giảo giam hậu**, tức giam chờ.",
  "Ngờ đâu **năm cử nhân** được chữa bài phải thi lại cả **ba kỳ**, và đều **đỗ lại**.",
  "Ông bị giam **gần ba năm**, chịu **tra tấn**, cuối năm một nghìn tám trăm bốn mươi ba được **tha**.",
  "Sau đó ông theo tàu sang **Giang Lưu Ba**, nay thuộc **Indonesia**, làm việc **chuộc tội**.",
  "Ông để lại câu đối: **Thập tải luân giao cầu cổ kiếm**, **nhất sinh đê thủ bái mai hoa**.",
  "Nghĩa là mười năm kết giao tìm **gươm cổ**, một đời chỉ **cúi đầu lạy hoa mai**.",
  "Năm một nghìn tám trăm năm mươi tư ông làm **quân sư** khởi nghĩa **Mỹ Lương**, năm sau khởi nghĩa **thất bại**, ông mất.",
  "Dám liều thân cứu **người tài**, chỉ cúi đầu trước **hoa mai**, khí phách **Cao Bá Quát** có khiến bạn nể phục không?"],
 scenes=[
  hook(0, "TRƯỜNG THI THỪA THIÊN · 1841", "CHỮA BÀI", "MẤT ĐẦU", [0, "đầu"], "ai_bq_exam", "50% 50%"),
  ts(1, "CAO BÁ QUÁT", [("1808", "Ông ra đời", [1, "sinh"]), ("PHÚ THỊ", "Gia Lâm, Hà Nội", [1, "phú"])]),
  quote(2, "Văn như Siêu, Quát vô tiền Hán.", "TƯƠNG TRUYỀN · LỜI NGƯỜI ĐỜI"),
  split(3, ("THI HƯƠNG 1831", "Á NGUYÊN", [3, "á"]), ("BỘ LỄ XẾP", "CUỐI BẢNG", [3, "cuối"])),
  P(4, "bq_exam", "MỘT TRƯỜNG THI HƯƠNG · ẢNH 1915", [4, "sơ"], 1.0, 1.4, 0.5, 0.5, 0.45),
  src(5, "ĐẠI NAM THỰC LỤC", "Trường thi Thừa Thiên, 1841", "Lấy [[son hòa muội đèn]] chữa lại bài phạm trường quy.", [5, "son"], "PHAN NHẠ", [5, "phan"]),
  stamp(6, "TỬ", "死", "BỘ LỄ NGHỊ XỬ TỬ", [6, "tử"]),
  window(7, "ĐỖ LẠI", "5 CỬ NHÂN", "THI LẠI CẢ 3 KỲ", [7, "đỗ"], 170),
  P(8, "ai_bq_prison", "GẦN BA NĂM TRONG NGỤC", [8, "tra"], 1.0, 1.45, 0.5, 0.5, 0.45),
  ts(9, "CHUỘC TỘI", [("GIANG LƯU BA", "Theo tàu đi xa", [9, "giang"]), ("INDONESIA", "Làm việc chuộc tội", [9, "chuộc"])]),
  quote(10, "Thập tải luân giao cầu cổ kiếm, nhất sinh đê thủ bái mai hoa.", "CÂU ĐỐI CAO BÁ QUÁT"),
  P(11, "ai_bq_plum", "CÚI ĐẦU LẠY HOA MAI", [11, "hoa"], 1.0, 1.4, 0.5, 0.5, 0.45),
  lst(12, "KHỞI NGHĨA MỸ LƯƠNG", [("1854 · QUÂN SƯ", [12, "quân"]), ("1855 · THẤT BẠI", [12, "thất"]), ("ÔNG MẤT", [12, "mất"])]),
  close(13, "Khí phách ấy có khiến **bạn nể phục**?", 3)],
 cues=[([0, "đầu"], "drum", .8), ([6, "tử"], "drum", .9), ([10, "thập"], "paper", .8)],
 sources=["Nguồn: Đại Nam thực lục (năm 1841 Cao Bá Quát và Phan Nhạ làm sơ khảo trường Thừa Thiên chữa chữ trong quyển thi, Bộ Lễ nghị tội chết, vua giảm xuống giảo giam hậu; năm cử nhân thi lại đều được lấy đỗ); Wikipedia tiếng Việt, mục Cao Bá Quát (Á nguyên 1831 bị xếp cuối bảng; giam gần ba năm, đi hiệu lực Giang Lưu Ba; khởi nghĩa Mỹ Lương 1854–1855)."],
 ai_what="cảnh chữa bài dưới đèn, nhà ngục và hoa mai",
 imgs=["bq_exam"])

# ---------------------------------------------------------------- 8 Ỷ Lan (NOCARD + TN6)
J["gt5_ylan"] = dict(
 slot="2027-01-15", ab="VSD-5-nocard", tn6=True, **NOCARD, ai=True,
 kicker="GIAI THOẠI · NHÀ LÝ", foot="Nguyên phi Ỷ Lan · Linh Nhân",
 title="Ỷ Lan: Người khiến vua quay lại đánh",
 desc="Năm 1069 vua Lý Thánh Tông đánh Chiêm Thành không được phải lui quân, nghe tin Nguyên phi Ỷ Lan ở nhà trị nước giỏi, dân gọi là Quan Âm, vua quay lại đánh, bắt được Chế Củ, đổi lấy ba châu Địa Lý, Ma Linh, Bố Chính.",
 tags=["#ylan", "#nhaly", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: chuyện cô gái hái dâu tựa cây lan được Toàn thư chép theo lời tục truyền. Năm 1073 bà khiến vua giam Thượng Dương thái hậu cùng 72 cung nhân, việc này bị sử gia chê trách.",
 lines=[
  "Không bước ra trận, **Nguyên phi Ỷ Lan** lại tạo nên bước ngoặt mang về **ba châu** đất cho **nhà Lý**.",
  "**Bạn** thử hình dung xa giá vua đi qua, dân đổ ra xem, nhưng **tương truyền** một cô gái hái dâu cứ đứng tựa **cây lan**.",
  "Bà họ Lê, người hương **Thổ Lỗi**, sau đổi là **Siêu Loại**.",
  "Toàn thư chép theo lời tục truyền: vua **Lý Thánh Tông** đi cầu tự, gọi bà vào cung, phong **Ỷ Lan phu nhân**, nghĩa là **người tựa cây lan**.",
  "Năm một nghìn không trăm sáu mươi sáu, bà sinh hoàng tử **Càn Đức**, sau là vua **Lý Nhân Tông**, được phong Thần phi rồi **Nguyên phi**.",
  "**Bạn** đừng nghĩ dấu ấn của bà chỉ dừng lại trong **hoàng cung**.",
  "Tháng hai năm một nghìn không trăm sáu mươi chín, vua thân chinh đánh **Chiêm Thành**, giao **Nguyên phi** coi việc nước, có Thái sư **Lý Đạo Thành** giúp.",
  "Thế nhưng nhà vua đánh mãi **không được**, đành phải **lui quân**.",
  "Cú đảo chiều mà **bạn** sắp nghe lại đến ngay khi vua về tới **châu Cư Liên**.",
  "Tại đây, vua nghe tin Nguyên phi **trị nước giỏi**, lòng dân **hòa hợp**, được dân gọi là **Quan Âm**.",
  "Vua nói: **Nguyên phi** là đàn bà còn làm được như thế, ta là **nam nhi** lại chẳng được việc gì hay sao, bèn **quay lại đánh**.",
  "Lần này, nhà vua **đánh thắng** và bắt được vua Chiêm là **Chế Củ**.",
  "**Chế Củ** xin dâng ba châu **Địa Lý, Ma Linh, Bố Chính**, vùng Quảng Bình, Quảng Trị nay, để **chuộc tội**.",
  "Chỉ coi việc nước ở nhà, **Nguyên phi Ỷ Lan** lại xoay chuyển cả **cuộc chiến**, bạn nghĩ sao về bản lĩnh này?"],
 scenes=[
  P(0, "ai_yl_court", "NGUYÊN PHI Ỷ LAN · NHÀ LÝ", [0, "ba"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(1, "LAN", "蘭", "CÔ GÁI TỰA CÂY LAN", [1, "lan"]),
  ts(2, "QUÊ BÀ", [("THỔ LỖI", "Tên làng xưa", [2, "thổ"]), ("SIÊU LOẠI", "Tên đổi sau", [2, "siêu"])]),
  P(3, "ai_yl_mulberry", "NGƯỜI TỰA CÂY LAN", [3, "phu"], 1.0, 1.45, 0.5, 0.5, 0.45),
  lst(4, "TỪ CÔ GÁI HÁI DÂU", [("1066 · SINH CÀN ĐỨC", [4, "càn"]), ("THẦN PHI", [4, "thần"]), ("NGUYÊN PHI", [4, "nguyên"])]),
  window(5, "CUNG", "DẤU ẤN", "KHÔNG CHỈ TRONG HOÀNG CUNG", [5, "hoàng"], 200),
  src(6, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Tháng 2 năm 1069", "Vua thân chinh Chiêm Thành, giao [[Nguyên phi]] coi việc nước.", [6, "nguyên"], "LÝ ĐẠO THÀNH", [6, "đạo"]),
  split(7, ("VUA ĐÁNH", "KHÔNG ĐƯỢC", [7, "được"]), ("ĐÀNH", "LUI QUÂN", [7, "lui"])),
  stamp(8, "LẬT", "翻", "CHÂU CƯ LIÊN", [8, "cư"]),
  P(9, "ai_yl_court", "DÂN GỌI BÀ LÀ QUAN ÂM", [9, "quan"], 1.0, 1.6, 0.5, 0.5, 0.4),
  quote(10, "Nguyên phi là đàn bà còn làm được như thế, ta là nam nhi lại chẳng được việc gì hay sao!", "LÝ THÁNH TÔNG · TOÀN THƯ"),
  P(11, "ai_yl_return", "QUAY LẠI ĐÁNH · BẮT CHẾ CỦ", [11, "chế"], 1.0, 1.45, 0.5, 0.5, 0.45),
  ts(12, "BA CHÂU DÂNG ĐẤT", [("ĐỊA LÝ · MA LINH", "Và Bố Chính", [12, "địa"]), ("QUẢNG BÌNH · QUẢNG TRỊ", "Vùng đất nay", [12, "quảng"])]),
  close(13, "Bạn nghĩ sao về **bản lĩnh** này?", 2)],
 cues=[([0, "ba"], "paper", .8), ([8, "cư"], "drum", .9), ([10, "nam"], "drum", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (tục truyền vua Lý Thánh Tông đi cầu tự gặp cô gái hái dâu tựa cây lan; năm 1066 sinh Càn Đức; tháng 2 năm 1069 vua đánh Chiêm Thành, giao Nguyên phi coi việc nước, lui quân về châu Cư Liên, nghe tin Nguyên phi trị nước giỏi, quay lại đánh bắt Chế Củ; Chế Củ dâng ba châu Địa Lý, Ma Linh, Bố Chính); Wikipedia tiếng Việt, mục Ỷ Lan."],
 ai_what="cảnh triều đình nhà Lý, cô gái hái dâu và đoàn thuyền chiến",
 imgs=[])

# ---------------------------------------------------------------- 12 Phan Bội Châu (NOCARD)
J["gt5_boichau"] = dict(
 slot="2027-01-23", ab="VSD-5-nocard", tn6=False, **NOCARD, ai=True,
 kicker="GIAI THOẠI · CẬN ĐẠI", foot="Phan Bội Châu · Sào Nam",
 title="Phan Bội Châu: Bị cấm thi, lại đỗ đầu",
 desc="Năm 1897 Phan Bội Châu bị án suốt đời không được đi thi vì bạn bỏ sách vào tráp; được xóa án, năm 1900 ông đỗ Giải nguyên trường Nghệ An; năm 1925 bị Pháp bắt cóc, xử khổ sai chung thân rồi phải ân xá trước sức ép cả nước.",
 tags=["#phanboichau", "#dongdu", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: các nguồn ghi khác nhau ngày mất của ông năm 1940. Ảnh trường thi là trường thi Hà Nam khoa 1897, không phải trường Nghệ An nơi ông dự thi.",
 lines=[
  "Ít ai ngờ người từng mang án **cấm thi suốt đời** như **Phan Bội Châu** lại đỗ **Giải nguyên** rồi lay động cả nước.",
  "Ông sinh năm một nghìn tám trăm sáu mươi bảy, quê ở **Nam Đàn**, **Nghệ An**.",
  "Khoa thi Hương năm một nghìn tám trăm chín mươi bảy, ông vào tới **trường nhì** thì gặp **tai họa**.",
  "Người bằng hữu là **Trần Văn Lương** bỏ mấy cuốn sách vào tráp của ông mà **ông không biết**.",
  "Ông bị khép tội **hoài hiệp văn tự**, tức mang sách vào trường thi, chịu án **chung thân bất đắc ứng thí**, suốt đời không được đi thi.",
  "Ông vào **Huế** dạy học, được các quan mến tài xin vua **Thành Thái** xóa án.",
  "Ngay khoa thi Hương năm một nghìn chín trăm, ông đỗ đầu, thành **Giải nguyên** trường **Nghệ An**.",
  "Năm một nghìn chín trăm linh bốn, ông lập **Duy Tân hội**.",
  "Năm một nghìn chín trăm linh năm, ông sang **Nhật**, mở phong trào **Đông Du** đưa **hàng trăm thanh niên** sang học.",
  "Ngày ba mươi tháng sáu năm một nghìn chín trăm hai mươi lăm, ông bị **Pháp bắt cóc** ở **Thượng Hải**.",
  "Ông bị giải về xử án **khổ sai chung thân**, tưởng như mọi chuyện đã **chấm hết**.",
  "Nhưng **nhân dân cả nước** đấu tranh đòi thả, buộc Toàn quyền **Varenne** phải ân xá, đưa ông về an trí ở **Bến Ngự**, Huế.",
  "Người ta gọi ông là **Ông già Bến Ngự**, sống **mười lăm năm** cuối đời ở đó, mất năm một nghìn chín trăm bốn mươi.",
  "Án cấm thi thành **Giải nguyên**, án chung thân thành ngày cả nước đòi thả, bạn thấy khí phách **Phan Bội Châu** thế nào?"],
 scenes=[
  P(0, "bc_portrait", "PHAN BỘI CHÂU · ẢNH NĂM 1928", [0, "giải"], 1.0, 1.5, 0.5, 0.4, 0.3),
  ts(1, "PHAN BỘI CHÂU", [("1867", "Ông ra đời", [1, "sinh"]), ("NAM ĐÀN", "Nghệ An", [1, "nam"])]),
  P(2, "bc_exam", "MỘT TRƯỜNG THI HƯƠNG · NĂM 1897", [2, "trường"], 1.0, 1.45, 0.5, 0.5, 0.45),
  stamp(3, "SÁCH", "書", "BỎ VÀO TRÁP", [3, "tráp"]),
  window(4, "CẤM THI", "CHUNG THÂN", "SUỐT ĐỜI KHÔNG ĐƯỢC THI", [4, "suốt"], 170),
  src(5, "TÓM Ý · TIỂU SỬ PHAN BỘI CHÂU", "Vào Huế dạy học", "Các quan mến tài xin vua [[Thành Thái]] xóa án.", [5, "thành"], "XÓA ÁN", [5, "xóa"]),
  stamp(6, "NGUYÊN", "元", "GIẢI NGUYÊN · 1900", [6, "giải"]),
  split(7, ("NĂM 1904", "LẬP HỘI", [7, "lập"]), ("TÊN HỘI", "DUY TÂN", [7, "duy"])),
  lst(8, "PHONG TRÀO ĐÔNG DU", [("1905 · SANG NHẬT", [8, "nhật"]), ("MỞ ĐÔNG DU", [8, "đông"]), ("HÀNG TRĂM THANH NIÊN", [8, "thanh"])]),
  window(9, "BẮT CÓC", "THƯỢNG HẢI", "30/6/1925", [9, "thượng"], 170),
  stamp(10, "TÙ", "囚", "KHỔ SAI CHUNG THÂN", [10, "khổ"]),
  P(11, "ai_bc_hut", "VỀ AN TRÍ Ở BẾN NGỰ", [11, "bến"], 1.0, 1.45, 0.5, 0.5, 0.45),
  ts(12, "BẾN NGỰ · HUẾ", [("15 NĂM", "Cuối đời an trí", [12, "mười"]), ("1940", "Ông mất", [12, "mất"])]),
  close(13, "Bạn thấy **khí phách** ấy thế nào?", 2)],
 cues=[([0, "giải"], "paper", .8), ([6, "giải"], "drum", .9), ([11, "nhân"], "drum", .8)],
 sources=["Nguồn: Wikipedia tiếng Việt, mục Phan Bội Châu (1867–1940; khoa thi Hương 1897 bị khép tội hoài hiệp văn tự, án chung thân bất đắc ứng thí, được vua Thành Thái xóa án; Giải nguyên trường Nghệ An năm 1900; lập Duy Tân hội 1904, sang Nhật 1905, phong trào Đông Du; bị bắt cóc ở Thượng Hải 30/6/1925, xử khổ sai chung thân, được Toàn quyền Varenne ân xá, an trí ở Bến Ngự, Huế)."],
 ai_what="ngôi nhà ở Bến Ngự",
 imgs=["bc_portrait", "bc_exam"])

# ---------------------------------------------------------------- 4 Nguyễn Đình Chiểu (NOCARD + TN6)
J["gt5_dinhchieu"] = dict(
 slot="2027-01-07", ab="VSD-5-nocard", tn6=True, **NOCARD, ai=True,
 kicker="GIAI THOẠI · NAM KỲ", foot="Nguyễn Đình Chiểu · cụ đồ Chiểu",
 title="Nguyễn Đình Chiểu: Mù mà không cúi đầu",
 desc="Năm 1848 Nguyễn Đình Chiểu bỏ thi về chịu tang mẹ, bị mù, hôn ước bị hủy; ông dạy học, làm thuốc, viết Lục Vân Tiên, Văn tế nghĩa sĩ Cần Giuộc, rồi sống 26 năm ở Ba Tri, không chịu ở vùng Pháp chiếm.",
 tags=["#nguyendinhchieu", "#lucvantien", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: chuyện ông từ chối đất đai và tiền dưỡng lão của chủ tỉnh Bến Tre là theo lời con ông là Nguyễn Đình Chiêm kể lại (Phan Văn Hùm ghi); năm ông ra Huế các nguồn ghi 1846, 1847 hoặc 1849.",
 lines=[
  "Mất đôi mắt, lỡ khoa thi lẫn hôn ước, nhưng **Nguyễn Đình Chiểu** lại trở thành **ngòi bút sáng nhất** Nam Kỳ.",
  "**Bạn** thử hình dung đang ở đỉnh tuổi trẻ mà bỗng mất gần như **tất cả**.",
  "Năm một nghìn tám trăm bốn mươi ba, hai mươi mốt tuổi, ông đỗ **Tú tài** ở trường thi **Gia Định**, được nhà họ Võ khá giả hứa gả con gái.",
  "Năm một nghìn tám trăm bốn mươi tám, đang ở **Huế** chờ thi, nghe tin **mẹ mất**, ông bỏ thi về Nam chịu tang.",
  "Đến **Quảng Nam**, ông ốm nặng rồi **bị mù**, cuộc hôn ước cũng bị **hủy**.",
  "**Bạn** đừng vội nghĩ **bóng tối** có thể khuất phục người đàn ông này.",
  "Ông dạy học, làm thuốc, được gọi là **cụ đồ Chiểu**, đọc cho học trò chép truyện thơ Nôm **Lục Vân Tiên** hơn hai nghìn câu lục bát.",
  "Năm một nghìn tám trăm năm mươi chín, Pháp chiếm **Gia Định**, ông lánh về **Cần Giuộc**.",
  "Cuối năm một nghìn tám trăm sáu mươi mốt, nghĩa quân đánh đồn Pháp, ông soạn **Văn tế nghĩa sĩ Cần Giuộc** với câu: **Sống đánh giặc, thác cũng đánh giặc**.",
  "Nhưng cú lật khiến **bạn** nể nhất lại đến khi ông về **Ba Tri**, không chịu ở vùng **Pháp chiếm**.",
  "Chủ tỉnh Bến Tre người Pháp nhờ nhuận chính **Lục Vân Tiên**, nhưng theo lời con ông kể lại, mọi đề nghị trả **đất đai** và cấp tiền dưỡng lão đều bị ông **từ chối**.",
  "Ông sống **hai mươi sáu năm** ở **Ba Tri** rồi mất năm một nghìn tám trăm tám mươi tám.",
  "Mù lòa mà không cúi đầu, **Nguyễn Đình Chiểu** giữ trọn **khí phách** chống giặc, bạn ấn tượng điều gì nhất ở ông?"],
 scenes=[
  P(0, "dc_portrait", "CHÂN DUNG NGUYỄN ĐÌNH CHIỂU", [0, "ngòi"], 1.0, 1.5, 0.5, 0.4, 0.3),
  stamp(1, "MẤT", "失", "GẦN NHƯ TẤT CẢ", [1, "tất"]),
  ts(2, "NĂM 1843", [("TÚ TÀI", "Trường thi Gia Định", [2, "tú"]), ("21 TUỔI", "Được hứa gả con gái", [2, "hứa"])]),
  P(3, "ai_dc_road", "1848 · BỎ THI VỀ CHỊU TANG", [3, "mẹ"], 1.0, 1.45, 0.5, 0.5, 0.45),
  lst(4, "Ở QUẢNG NAM", [("ỐM NẶNG", [4, "ốm"]), ("BỊ MÙ", [4, "mù"]), ("HÔN ƯỚC BỊ HỦY", [4, "hủy"])]),
  window(5, "BÓNG TỐI", "KHÔNG KHUẤT PHỤC", "CỤ ĐỒ CHIỂU", [5, "khuất"], 180),
  P(6, "ai_dc_blind", "CỤ ĐỒ CHIỂU · LỤC VÂN TIÊN", [6, "lục"], 1.0, 1.45, 0.5, 0.5, 0.45),
  split(7, ("1859", "GIA ĐỊNH MẤT", [7, "pháp"]), ("ÔNG LÁNH VỀ", "CẦN GIUỘC", [7, "cần"])),
  quote(8, "Sống đánh giặc, thác cũng đánh giặc.", "VĂN TẾ NGHĨA SĨ CẦN GIUỘC · 1861"),
  stamp(9, "LẬT", "翻", "VỀ BA TRI", [9, "ba"]),
  src(10, "THEO LỜI CON ÔNG KỂ", "Chủ tỉnh Bến Tre nhờ nhuận chính Lục Vân Tiên", "Mọi đề nghị trả đất, cấp tiền đều bị [[từ chối]].", [10, "từ"], "KHÔNG NHẬN", [10, "đất"]),
  ring(11, "Ở BA TRI", 26, "NĂM", [11, "hai"], "MẤT NĂM 1888", [11, "mất"]),
  close(12, "Bạn ấn tượng **điều gì** nhất?", 2)],
 cues=[([0, "ngòi"], "paper", .8), ([8, "sống"], "drum", .9), ([10, "từ"], "drum", .8)],
 sources=["Nguồn: Wikipedia tiếng Việt, mục Nguyễn Đình Chiểu (đỗ Tú tài Gia Định 1843; năm 1848 bỏ thi về chịu tang mẹ, ốm rồi mù ở Quảng Nam, hôn ước bị hủy; Lục Vân Tiên; lánh về Cần Giuộc 1859; Văn tế nghĩa sĩ Cần Giuộc cuối năm 1861; sống ở Ba Tri 1862–1888; từ chối đề nghị của chủ tỉnh Bến Tre theo lời kể của Nguyễn Đình Chiêm), dẫn Nguyễn Đình Chiểu toàn tập; Văn tế nghĩa sĩ Cần Giuộc."],
 ai_what="con đường về chịu tang và lớp học của cụ đồ",
 imgs=["dc_portrait"])

# ---------------------------------------------------------------- 5 Lê Thánh Tông (CARD + TN6)
J["gt5_thanhtong"] = dict(
 slot="2027-01-09", ab="VSD-5-card", tn6=True, **CARD, ai=True,
 kicker="GIAI THOẠI · LÊ SƠ", foot="Lê Thánh Tông · Hồng Đức",
 title="Lê Thánh Tông: Hoàng tử út giữ tấc đất",
 desc="Lê Tư Thành là con út vua Lê Thái Tông, không có phần ngôi; sống sót qua cuộc cướp ngôi của Lê Nghi Dân, năm 1460 được đại thần đón lên ngôi lúc 18 tuổi, năm 1473 dụ quan biên giới: Một thước núi, một tấc sông của ta lẽ nào lại nên vứt bỏ.",
 tags=["#lethanhtong", "#hongduc", "#nhale", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: lời dụ năm 1473 trích theo bản dịch Đại Việt sử ký toàn thư. Ảnh bản đồ là trang Thừa tuyên Sơn Tây trong tập bản đồ Hồng Đức (bản chép đời sau).",
 lines=[
  "Không có phần **ngai vàng**, **Lê Thánh Tông** lại trở thành vị vua để lại lời răn **đanh thép**.",
  "**Bạn** thử hình dung phận một hoàng tử út đứng ngoài vòng **quyền lực**.",
  "Sinh năm một nghìn bốn trăm bốn mươi hai, **Lê Tư Thành** là con út vua **Lê Thái Tông**.",
  "Mẹ là **Ngô Thị Ngọc Dao** chỉ là bậc **tiệp dư**, còn ngôi thái tử thuộc về anh **Bang Cơ**.",
  "Ông sinh được **vài tháng** thì vua cha **mất**, anh ông lên làm vua **Lê Nhân Tông**.",
  "**Bạn** tưởng hoàng tử út không tranh ngôi thì sẽ sống **bình yên** cả đời sao?",
  "Tháng mười năm một nghìn bốn trăm năm mươi chín, anh cả **Lê Nghi Dân** đảo chính, giết vua Nhân Tông và Thái hậu, **cướp ngôi**.",
  "Sống sót qua biến cố, **Lê Tư Thành** bị đổi làm **Gia vương**.",
  "Tháng sáu năm một nghìn bốn trăm sáu mươi, đại thần **Nguyễn Xí**, **Đinh Liệt** binh biến, bức tử Nghi Dân, đón ông lên ngôi khi **mười tám tuổi**.",
  "Lên ngôi rồi, điều khiến **bạn** bất ngờ nhất lại ở năm **một nghìn bốn trăm bảy mươi ba**.",
  "Ông dụ quan coi biên giới **Lê Cảnh Huy**: **một thước núi, một tấc sông** của ta lẽ nào lại nên vứt bỏ, phải kiên quyết **tranh biện**.",
  "Ông răn chớ cho họ **lấn dần**, nếu dám đem đất của **Thái Tổ** làm mồi cho giặc thì tội phải **tru di**.",
  "Ông trị vì **ba mươi tám năm**, để lại thời **Hồng Đức** thịnh trị, tự xưng **Tao Đàn nguyên súy**; Toàn thư tả ông là bậc **trí dũng** đủ giữ nước.",
  "Từ hoàng tử út ngoài cuộc, **Lê Thánh Tông** đã giữ chặt từng **tấc đất**, bạn nghĩ sao về khí phách ấy?"],
 scenes=[
  hook(0, "NHÀ LÊ SƠ · 1460", "CON ÚT", "THÀNH VUA", [0, "đanh"], "ai_lt_throne", "50% 45%"),
  P(1, "ai_lt_prince", "HOÀNG TỬ ÚT NGOÀI VÒNG QUYỀN LỰC", [1, "quyền"], 1.0, 1.45, 0.5, 0.5, 0.45),
  ts(2, "LÊ TƯ THÀNH", [("1442", "Ông ra đời", [2, "sinh"]), ("CON ÚT", "Vua Lê Thái Tông", [2, "út"])]),
  split(3, ("MẸ", "TIỆP DƯ", [3, "tiệp"]), ("THÁI TỬ", "ANH BANG CƠ", [3, "bang"])),
  P(4, "lt_statue", "TƯỢNG VUA LÊ THÁNH TÔNG", [4, "mất"], 1.0, 1.6, 0.5, 0.4, 0.3),
  stamp(5, "YÊN", "安", "BÌNH YÊN CẢ ĐỜI?", [5, "bình"]),
  src(6, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Tháng 10 năm 1459", "Lê Nghi Dân giết vua Nhân Tông và Thái hậu, [[cướp ngôi]].", [6, "cướp"], "ĐẢO CHÍNH", [6, "đảo"]),
  window(7, "GIA VƯƠNG", "SỐNG SÓT", "QUA BIẾN CỐ", [7, "gia"], 170),
  P(8, "ai_lt_throne", "LÊN NGÔI NĂM 18 TUỔI", [8, "mười"], 1.0, 1.45, 0.5, 0.5, 0.45),
  stamp(9, "DỤ", "諭", "NĂM 1473", [9, "bạn"]),
  quote(10, "Một thước núi, một tấc sông của ta, lẽ nào lại nên vứt bỏ?", "LÊ THÁNH TÔNG · TOÀN THƯ"),
  P(11, "lt_map", "BẢN ĐỒ HỒNG ĐỨC · THỪA TUYÊN SƠN TÂY", [11, "thái"], 1.0, 1.4, 0.5, 0.5, 0.45),
  lst(12, "38 NĂM TRỊ VÌ", [("HỒNG ĐỨC THỊNH TRỊ", [12, "hồng"]), ("TAO ĐÀN NGUYÊN SÚY", [12, "tao"]), ("TRÍ DŨNG GIỮ NƯỚC", [12, "trí"])]),
  close(13, "Bạn nghĩ sao về **khí phách** ấy?", 2)],
 cues=[([0, "đanh"], "drum", .8), ([6, "cướp"], "drum", .9), ([10, "thước"], "paper", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (Lê Tư Thành con Lê Thái Tông và Ngô thị; năm 1459 Lê Nghi Dân giết Nhân Tông cướp ngôi; năm 1460 Nguyễn Xí, Đinh Liệt bức tử Nghi Dân, đón Tư Thành lên ngôi; năm 1473 dụ Lê Cảnh Huy về một thước núi một tấc sông; lời tả thiên tư, trí dũng); Wikipedia tiếng Việt, mục Lê Thánh Tông và Quang Thục Hoàng thái hậu."],
 ai_what="cảnh hoàng tử trong cung đêm và lễ lên ngôi",
 imgs=["lt_statue", "lt_map"])

# ---------------------------------------------------------------- 9 Phạm Ngũ Lão (CARD + TN6)
J["gt5_ngulao"] = dict(
 slot="2027-01-17", ab="VSD-5-card", tn6=True, **CARD, ai=True,
 kicker="GIAI THOẠI · NHÀ TRẦN", foot="Điện súy Phạm Ngũ Lão",
 title="Phạm Ngũ Lão: Bị đâm giáo vẫn ngồi yên",
 desc="Giai thoại kể chàng trai Phù Ủng ngồi đan sọt mải nghĩ binh thư, bị lính đâm giáo vào đùi vẫn ngồi yên; Toàn thư chép Phạm Ngũ Lão theo hầu Hưng Đạo Vương, được gả con gái nuôi, lên Điện súy thượng tướng quân và đánh giặc Nguyên ở Bạch Đằng.",
 tags=["#phamngulao", "#nhatran", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: chuyện ngồi đan sọt bị đâm giáo vào đùi là giai thoại dân gian, không có trong chính sử; Toàn thư chép ông được Hưng Đạo Vương gả con gái nuôi là Anh Nguyên quận chúa.",
 lines=[
  "Tương truyền bị **đâm giáo** vì cản đường, **Phạm Ngũ Lão** lại thành danh tướng lừng lẫy **nhà Trần**.",
  "**Bạn** hãy hình dung con đường làng **Phù Ủng**, nay thuộc **Hưng Yên**, nơi đời ông rẽ hướng.",
  "Giai thoại kể khi **Hưng Đạo Vương** đi qua, có chàng trai ngồi **đan sọt** giữa đường mà mải nghĩ.",
  "Lính quát không nghe, lấy giáo **đâm vào đùi** chảy máu nhưng chàng vẫn **ngồi yên**.",
  "Tới đây, **bạn** có tò mò vì sao chàng quên cả **vết thương** không?",
  "Hỏi ra, chàng đang nghĩ một câu trong **binh thư**, nên **Hưng Đạo Vương** cho chữa thương, đưa về theo mình.",
  "**Toàn thư** chép ông theo hầu Vương, ham **đọc sách**, ngâm thơ, quân lính dưới quyền như **cha con**.",
  "Kháng chiến chống **quân Nguyên** lần hai năm một nghìn hai trăm tám mươi lăm, ông **đánh đâu thắng đó**, lập nhiều công.",
  "Sang lần ba năm một nghìn hai trăm tám mươi tám, ông cùng các tướng đánh ở **Bạch Đằng**.",
  "Nhưng cú đảo chiều khiến **bạn** bất ngờ nhất là chàng trai ấy thành **con rể** chính **Hưng Đạo Vương**.",
  "Vương gả con gái nuôi **Anh Nguyên quận chúa**, ông lên **Điện súy thượng tướng quân**, tước Quan nội hầu, con gái làm phi vua **Trần Anh Tông**.",
  "Vậy mà trong bài **Thuật hoài**, ông vẫn viết mình **thẹn** khi nghe người đời kể chuyện **Vũ hầu** Gia Cát Lượng.",
  "Năm một nghìn ba trăm hai mươi, ông mất, vua **nghỉ chầu năm ngày**.",
  "Từ chàng trai bị **đâm giáo** bên đường đến bậc đại tướng biết tự thẹn, khí phách **Phạm Ngũ Lão** gợi cho bạn điều gì?"],
 scenes=[
  hook(0, "PHÙ ỦNG · NHÀ TRẦN", "ĐÂM GIÁO", "DANH TƯỚNG", [0, "giáo"], "ai_nl_basket", "50% 50%"),
  P(1, "ai_nl_basket", "LÀNG PHÙ ỦNG · HƯNG YÊN", [1, "phù"], 1.0, 1.45, 0.5, 0.5, 0.45),
  stamp(2, "SỌT", "筐", "ĐAN SỌT GIỮA ĐƯỜNG", [2, "sọt"]),
  window(3, "NGỒI YÊN", "GIÁO ĐÂM VÀO ĐÙI", "GIAI THOẠI KỂ", [3, "yên"], 170),
  P(4, "ai_nl_general", "HƯNG ĐẠO VƯƠNG DỪNG LẠI", [4, "vết"], 1.0, 1.45, 0.5, 0.5, 0.45),
  src(5, "GIAI THOẠI KỂ", "Hưng Đạo Vương hỏi", "Chàng đang nghĩ một câu trong [[binh thư]].", [5, "binh"], "CHỮA THƯƠNG", [5, "chữa"]),
  lst(6, "TOÀN THƯ CHÉP", [("HAM ĐỌC SÁCH", [6, "đọc"]), ("NGÂM THƠ", [6, "ngâm"]), ("QUÂN NHƯ CHA CON", [6, "cha"])]),
  ts(7, "CHỐNG QUÂN NGUYÊN", [("1285", "Lần thứ hai", [7, "hai"]), ("THẮNG", "Đánh đâu thắng đó", [7, "thắng"])]),
  P(8, "ai_nl_bachdang", "BẠCH ĐẰNG · 1288", [8, "bạch"], 1.0, 1.45, 0.5, 0.5, 0.45),
  stamp(9, "RỂ", "婿", "CON RỂ HƯNG ĐẠO VƯƠNG", [9, "rể"]),
  split(10, ("TƯỚC", "QUAN NỘI HẦU", [10, "quan"]), ("CHỨC", "ĐIỆN SÚY", [10, "điện"])),
  quote(11, "Tu thính nhân gian thuyết Vũ hầu.", "PHẠM NGŨ LÃO · THUẬT HOÀI"),
  ts(12, "NĂM 1320", [("ÔNG MẤT", "Danh tướng nhà Trần", [12, "mất"]), ("VUA NGHỈ CHẦU", "Năm ngày", [12, "chầu"])]),
  close(13, "Khí phách ấy gợi cho **bạn** điều gì?", 1)],
 cues=[([0, "giáo"], "drum", .8), ([3, "đâm"], "paper", .8), ([9, "rể"], "drum", .9)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (khi Phạm Ngũ Lão mất năm 1320: người Phù Ủng, theo hầu Hưng Đạo Vương, được gả con gái nuôi Anh Nguyên quận chúa, ham đọc sách ngâm thơ, quân lính như cha con, làm tới Điện súy thượng tướng quân, vua nghỉ chầu năm ngày); bài thơ Thuật hoài của Phạm Ngũ Lão; Wikipedia tiếng Việt, mục Phạm Ngũ Lão. Chuyện đan sọt bị đâm giáo là giai thoại dân gian."],
 ai_what="chàng trai đan sọt bên đường, đoàn quân và trận Bạch Đằng",
 imgs=[])

TN6_IDS = {i for i, d in J.items() if d["tn6"]}


def credits():
    p = GT / "img" / "credits.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def make(i, d):
    cred = credits()
    dd = dict(d)
    srcs = list(d["sources"])
    if d.get("hedge"):
        srcs.append(d["hedge"])
    srcs.append(AI_NOTE.format(d["ai_what"]))
    srcs += ["Ảnh: " + cred[k]["credit"].replace("\n", " ") for k in d["imgs"] if k in cred]
    dd["sources"] = srcs
    sp = G.make(i, dd)
    sp["packaging"]["experiment"] = "TN6-leothang" if d["tn6"] else "TN6-control"
    sp["packaging"]["lot"] = "VSD-5 giai thoại (agy 2 bản, Lead chọn)"
    return sp


def source_md(i, d, sp):
    pk = sp["packaging"]
    out = [f"# Nguồn {i}", "", f"Tiêu đề: {pk['title']}", f"Giờ đăng (UTC): {pk['publish_slot_utc']}",
           f"Nhánh A/B: {pk['ab']}", f"Thí nghiệm: {pk['experiment']}", "",
           "## Nguồn và ghi công (đưa vào mô tả, không in lên hình)", ""]
    out += [f"- {s}" for s in pk["sources"]]
    out += ["", "## Lời đọc (agy viết 2 bản, Lead chọn + sửa tối thiểu; bản thô ở agy_raw_gt5_variants.md)", ""]
    out += [f"{n}. {l}" for n, l in enumerate(d["lines"])]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    out = GT / "specs"; out.mkdir(parents=True, exist_ok=True)
    (GT / "sources").mkdir(parents=True, exist_ok=True)
    only = sys.argv[1:]
    for i, d in J.items():
        if only and i not in only:
            continue
        sp = make(i, d)
        (out / f"{i}.json").write_text(json.dumps(sp, ensure_ascii=False, indent=2), encoding="utf-8")
        (GT / "sources" / f"{i}.md").write_text(source_md(i, d, sp), encoding="utf-8")
        print("spec", i, len(d["lines"]), sp["packaging"]["ab"], sp["packaging"]["experiment"], d["slot"])

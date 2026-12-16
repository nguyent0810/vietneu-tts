"""Dựng 28 spec Short VSD lô 6 (lo6_*) -> output/cl_staging/vsd/lo6/specs/ cho hàng đợi Oracle (PO 16/12/2026: 5 Short/ngày).

Khác lô 5 (build_gt5_specs.py), lô này áp gói cảm hứng PO 15–16/12 (docs/prompts/short/doc_truoc_khi_viet.md,
docs/prompts/dong_goi/cam_hung.md): câu đầu chỉ vào khung 0, chữ lật nhân quả, tên nói muộn, câu kết không hỏi "bạn".
- Trộn 3 mảng: Sử 14 (lane vsd_su), Địa 7 (vsd_dia), Văn 7 (vsd_van).
- A/B thẻ chữ khung 0 giữ như lô 4–5: 14 card (son-mai) + 14 nocard (dossier), nhãn "VSD-6-card|nocard".
- Thí nghiệm kiểu kết (packaging.experiment): "ket-vong" (quay về hình câu đầu) / "ket-khac" (nơi chốn hôm nay,
  hai vế, chi tiết để lại), 14/14, phối chéo với card/nocard.
- KHÔNG ghi publish_slot_utc: uploader Oracle tự chọn khung trống trong VSD_PUBLISH_SLOTS_UTC.
- Lời: agy viết 2 bản/đề (bản thô output/cl_staging/vsd/lo6/agy/), Lead chọn bản + sửa tối thiểu ở đây.
- Xoay kho thiết bị + cổng trùng dãy cảnh (16/12, pipelines/vsd/auto/rotation.py): theo thứ tự J, mỗi bài đổi cảnh sang
  thiết bị/biến thể ít dùng nhất trong 6 bài trước (chỉ dùng chữ đã có), giống > 60% dãy cảnh thì xếp lại. Lời đã viết
  nên không đổi cách kể; chỉ mượn bộ ưu tiên thiết bị của một cách kể (look_rotation.khuon). `--no-rotate` = như cũ.
Chạy từ gốc repo: .venv/bin/python pipelines/vsd/tools/build_lo6_specs.py [id ...]
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("build_gt4_specs", Path(__file__).with_name("build_gt4_specs.py"))
G4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G4)
G = G4.G
G.IMG = "output/cl_staging/vsd/lo6/img/"   # helper im()/hook() đọc biến này lúc gọi
ROOT = G.ROOT
P, pan, ts, src, stamp, split, close, hook = G.P, G.pan, G.ts, G.src, G.stamp, G.split, G.close, G.hook
window, lst, quote, ring = G4.window, G4.lst, G4.quote, G4.ring
L6 = ROOT / "output/cl_staging/vsd/lo6"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from pipelines.vsd.auto import rotation as RT  # noqa: E402
AI_NOTE = "Hình ảnh {} là phỏng dựng bằng AI, không phải hiện vật hay cảnh thật."
BGM_NAME = {"mystic_force.mp3": "Mystic Force", "asian_drums.mp3": "Asian Drums", "lightless_dawn.mp3": "Lightless Dawn",
            "darkling.mp3": "Darkling", "ishikari_lore.mp3": "Ishikari Lore"}
LANE = {"Sử": "vsd_su", "Địa": "vsd_dia", "Văn": "vsd_van"}
J = {}


def D(i, mang, card, ket, bgm, **kw):
    J[i] = dict(mang=mang, card=card, ket=ket, bgm=bgm, **kw)


# ================================================================ SỬ
# ---------------------------------------------------------------- 1 Thiên Mụ (Chúa Nguyễn)
D("lo6_thienmu", "Sử", True, "vong", "mystic_force.mp3",
 kicker="GIAI THOẠI · CHÚA NGUYỄN", foot="Chùa Thiên Mụ · Huế",
 title="Chùa Thiên Mụ: mang tên một bà lão",
 desc="Chùa Thiên Mụ ở Huế mang tên một bà lão áo đỏ: Đại Nam thực lục chép lời dân kể năm 1601, bà nói sẽ có chân chúa đến dựng chùa, và Nguyễn Hoàng dựng chùa ngay trên gò ấy.",
 tags=["#chuathienmu", "#nguyenhoang", "#hue", "#chuanguyen", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: chuyện bà già áo đỏ là lời dân kể được Đại Nam thực lục tiền biên chép lại (tương truyền), không phải sự kiện đã kiểm chứng. Tháp Phước Duyên dựng năm 1844 đời Thiệu Trị; đời Tự Đức có lúc đổi tên chùa là Linh Mụ.",
 lines=[
  "Đây là **tháp nhiều tầng** trong sương sớm **sông Hương**, còn ngôi chùa mang tên một **bà lão**.",
  "Năm **Tân Sửu**, **một nghìn sáu trăm linh một**, vị trấn thủ **Thuận Hóa** đi xem hình thế núi sông.",
  "Giữa đồng bằng nổi lên một **gò cao**, như hình **đầu rồng** quay lại nhìn, phía trước trông ra **sông lớn**.",
  "**Đại Nam thực lục** chép lời **dân kể**: ban đêm từng có bà già **áo đỏ quần xanh** ngồi trên gò.",
  "Tương truyền bà nói sẽ có vị **chân chúa** đến dựng chùa, để **tụ linh khí**, cho bền **long mạch**.",
  "Nói xong bà **biến mất**, **thế là** gò ấy mang tên **núi Thiên Mụ**, bà già nhà trời.",
  "Và người đi xem đất hôm ấy cho dựng chùa **ngay trên gò**, đặt tên **chùa Thiên Mụ**.",
  "Ông là chúa **Nguyễn Hoàng**, trấn thủ **Thuận Hóa** từ năm **một nghìn năm trăm năm mươi tám**.",
  "**Hóa ra** ngôi chùa nổi tiếng nhất xứ Huế mang tên một **bà lão không ai biết là ai**.",
  "Đời **Tự Đức**, chùa có lúc đổi thành **Linh Mụ** vì kiêng chữ Thiên, **nhưng** người Huế vẫn gọi cả hai tên.",
  "Còn **tháp bảy tầng Phước Duyên** trước chùa do vua **Thiệu Trị** dựng năm **một nghìn tám trăm bốn mươi tư**.",
  "Tháp nhiều tầng vẫn đứng bên **sông Hương** trong sương sớm, trước ngôi chùa mang tên **bà lão**."],
 scenes=lambda: [
  hook(0, "HUẾ · BỜ SÔNG HƯƠNG", "TÊN CHÙA", "MỘT BÀ LÃO", [0, "bà"], "l6_tm_tower", "50% 40%"),
  ts(1, "THUẬN HÓA", [("1558", "Trấn thủ Thuận Hóa", [1, "trấn"]), ("1601", "Đi xem núi sông", [1, "xem"])]),
  P(2, "l6_tm_hill", "GÒ CAO NHƯ ĐẦU RỒNG", [2, "rồng"], 1.0, 1.4, 0.5, 0.5, 0.45),
  src(3, "ĐẠI NAM THỰC LỤC TIỀN BIÊN", "Lời dân kể", "Đêm đêm có bà già [[áo đỏ quần xanh]] ngồi trên gò.", [3, "áo"], "DÂN KỂ", [3, "dân"]),
  P(4, "l6_tm_oldwoman", "TƯƠNG TRUYỀN · LỜI BÀ LÃO", [4, "chân"], 1.0, 1.45, 0.5, 0.5, 0.45),
  window(5, "THIÊN MỤ", "NÚI THIÊN MỤ", "BÀ GIÀ NHÀ TRỜI", [5, "bà", 2], 230),
  P(6, "l6_tm_lord", "DỰNG CHÙA TRÊN GÒ", [6, "gò"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(7, "CHÚA", "阮潢", "NGUYỄN HOÀNG", [7, "nguyễn"]),
  P(8, "l6_tm_gate", "CHÙA THIÊN MỤ HÔM NAY", [8, "bà"], 1.0, 1.35, 0.5, 0.5, 0.45),
  split(9, ("TÊN CŨ", "THIÊN MỤ", [9, "chùa"]), ("ĐỜI TỰ ĐỨC", "LINH MỤ", [9, "linh"])),
  ts(10, "THÁP PHƯỚC DUYÊN", [("1601", "Dựng chùa", [10, "tháp"]), ("1844", "Thiệu Trị dựng tháp", [10, "thiệu"])]),
  close(11, "Ngôi chùa mang tên **một bà lão**.", 3)],
 cues=[([0, "bà"], "drum", .8), ([5, "biến"], "paper", .8), ([7, "nguyễn"], "drum", .9)],
 sources=["Nguồn: Đại Nam thực lục tiền biên, quyển 1 (năm Tân Sửu 1601, Nguyễn Hoàng xem hình thế, lời dân kể về bà già áo đỏ, dựng chùa Thiên Mụ); Đại Nam nhất thống chí (chùa Thiên Mụ, tháp Phước Duyên)."],
 ai_what="gò đất bên sông, bà lão áo đỏ trên gò và đoàn người của chúa Nguyễn",
 imgs=["l6_tm_tower", "l6_tm_gate"])

# ---------------------------------------------------------------- 2 Đào Duy Từ (Chúa Nguyễn)
D("lo6_daoduytu", "Sử", False, "vong", "asian_drums.mp3",
 kicker="GIAI THOẠI · ĐÀNG TRONG", foot="Lũy Thầy · Quảng Bình",
 title="Đào Duy Từ: bị đuổi thi, dân gọi Thầy",
 desc="Đào Duy Từ bị gạt khỏi kỳ thi vì cha làm nghề ca xướng, vào Đàng Trong chăn trâu, rồi được chúa Nguyễn Phúc Nguyên trọng dụng và bày việc đắp lũy Trường Dục, lũy Nhật Lệ, nay dân gọi Lũy Thầy.",
 tags=["#daoduytu", "#luythay", "#chuanguyen", "#dangtrong", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: chi tiết bị gạt khỏi kỳ thi và đi ở chăn trâu theo Đại Nam liệt truyện tiền biên; các bản kể đời sau thêm thắt khác nhau.",
 lines=[
  "Đây là **cậu học trò** bị đuổi khỏi **cổng trường thi**, tay vẫn còn ôm **tráp sách**.",
  "Theo **Đại Nam liệt truyện**, cậu quê huyện **Tống Sơn**, **Thanh Hóa**, có cha làm nghề **ca xướng**.",
  "Lệ thời ấy, **con nhà ca xướng** không được dự thi, nên đi **thi Hương**, cậu bị phát hiện rồi **gạt ra**.",
  "**Thế là** năm **một nghìn sáu trăm hai mươi lăm**, ông bỏ vào **Đàng Trong**, chăn trâu cho một nhà giàu ở **Bồng Sơn**.",
  "**Nhưng** người chăn trâu ấy làm bài **Ngọa Long cương**, tự ví mình với **Gia Cát Khổng Minh** còn nằm chờ thời.",
  "**Rồi** Khám lý **Trần Đức Hòa** nhận ra tài của ông, **gả con gái** và đứng ra tiến cử.",
  "Năm **một nghìn sáu trăm hai mươi bảy**, chúa **Nguyễn Phúc Nguyên** trọng dụng, cho ông làm **Nha úy Nội tán**.",
  "Ông bày việc đắp **lũy Trường Dục** năm **một nghìn sáu trăm ba mươi**, rồi **lũy Nhật Lệ** năm sau ở **Quảng Bình**.",
  "**Ai ngờ**, lũy Nhật Lệ ấy lại được dân gian gọi là **Lũy Thầy**, nghĩa là **lũy của ông thầy**.",
  "Người mưu sĩ ấy là **Đào Duy Từ**, con của người ca xướng **Đào Tá Hán**, mất năm **một nghìn sáu trăm ba mươi tư**.",
  "Cậu học trò **ôm tráp sách** bị đuổi khỏi **cổng trường thi** năm ấy, sau được dân gọi bằng đúng **một chữ Thầy**."],
 scenes=lambda: [
  P(0, "l6_dt_expel", "BỊ GẠT KHỎI TRƯỜNG THI", [0, "tráp"], 1.0, 1.4, 0.5, 0.5, 0.45),
  src(1, "ĐẠI NAM LIỆT TRUYỆN TIỀN BIÊN", "Quê Tống Sơn, Thanh Hóa", "Cha làm nghề [[ca xướng]].", [1, "ca"], "XUẤT THÂN", [1, "cha"]),
  stamp(2, "CẤM", "禁", "CON NHÀ CA XƯỚNG", [2, "gạt"]),
  P(3, "l6_dt_buffalo", "1625 · CHĂN TRÂU Ở BỒNG SƠN", [3, "chăn"], 1.0, 1.45, 0.5, 0.5, 0.45),
  split(4, ("NGƯỜI CHĂN TRÂU", "LÀM THƠ", [4, "ngọa"]), ("TỰ VÍ", "KHỔNG MINH", [4, "khổng"])),
  P(5, "l6_dt_poem", "ĐƯỢC TIẾN CỬ", [5, "tiến"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(6, "VÀO ĐÀNG TRONG", [("1625", "Bỏ vào Nam", [6, "năm"]), ("1627", "Nha úy Nội tán", [6, "nha"])]),
  P(7, "l6_dt_wall", "LŨY TRƯỜNG DỤC · LŨY NHẬT LỆ", [7, "nhật"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(8, "THẦY", "LŨY THẦY", "LŨY CỦA ÔNG THẦY", [8, "lũy", 3], 300),
  P(9, "l6_dt_map", "HOÀNH SƠN · SÔNG GIANH · LŨY THẦY", [9, "đào"], 1.0, 1.35, 0.5, 0.5, 0.5),
  close(10, "Dân gọi bằng **một chữ Thầy**.", 3)],
 cues=[([2, "gạt"], "drum", .8), ([8, "ai"], "drum", .9), ([9, "đào"], "paper", .8)],
 sources=["Nguồn: Đại Nam liệt truyện tiền biên, quyển 3 (truyện Đào Duy Từ: xuất thân nhà ca xướng, bị gạt khỏi thi, vào Nam năm 1625, bài Ngọa Long cương, Trần Đức Hòa tiến cử, đắp lũy Trường Dục 1630 và Nhật Lệ 1631, mất 1634); Đại Nam thực lục tiền biên."],
 ai_what="cảnh trường thi, chăn trâu, án thư và chiến lũy",
 imgs=["l6_dt_map"])

# ---------------------------------------------------------------- 3 Huyền Trân (Chăm Pa)
D("lo6_huyentran", "Sử", True, "khac", "lightless_dawn.mp3",
 kicker="GIAI THOẠI · NHÀ TRẦN", foot="Nhà Trần · Chăm Pa · 1306",
 title="Huyền Trân: lễ chiêu hồn hay lối thoát?",
 desc="Năm 1306 công chúa Huyền Trân về làm vợ vua Chăm Pa Chế Mân, hai châu Ô, Lý làm sính lễ thành đất Huế; năm 1307 Chế Mân mất, Trần Khắc Chung mượn lễ chiêu hồn bên bờ biển đưa công chúa về.",
 tags=["#huyentran", "#champa", "#nhatran", "#hue", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: việc Huyền Trân đi tu về sau là theo truyền ngôn và các đền thờ địa phương (tương truyền). Lời đọc kể trung tính về tục lệ của Chăm Pa.",
 lines=[
  "Người con gái **mặc áo cung đình** trên **chiếc thuyền đêm** này vừa thoát khỏi **giàn hỏa**.",
  "Trước đó, năm **một nghìn ba trăm linh một**, Thượng hoàng **Trần Nhân Tông** sang chơi **Chăm Pa**, hứa gả con gái.",
  "**Rồi** năm **một nghìn ba trăm linh sáu**, con gái nhà Trần về làm vợ vua Chăm Pa **Chế Mân**.",
  "Vua **Chế Mân** dâng **hai châu Ô, Lý** làm lễ cưới, năm sau đổi tên là **Thuận châu, Hóa châu**.",
  "**Ai ngờ** tháng năm, năm **một nghìn ba trăm linh bảy**, **Chế Mân** mất.",
  "Theo **tục nước ấy**, vua mất thì hoàng hậu phải lên **giàn hỏa** chết theo.",
  "**Thế là** vua **Trần Anh Tông** sai **Trần Khắc Chung** sang Chăm Pa, mượn cớ **viếng tang**.",
  "Ông nói nếu công chúa hỏa táng thì không ai làm **lễ chiêu hồn**, xin để nàng ra **bờ biển** làm lễ rồi về.",
  "**Vậy mà** lễ chiêu hồn ấy **hóa ra** là một **cuộc giải thoát**.",
  "**Toàn thư** chép, ra tới nơi, ông dùng **thuyền nhẹ** đưa nàng theo **đường biển** về nước, lâu ngày mới tới.",
  "Người con gái nhà Trần ấy chính là công chúa **Huyền Trân**.",
  "**Tương truyền** về sau nàng đi tu, còn **hai châu sính lễ** năm nào chính là **đất Huế hôm nay**."],
 scenes=lambda: [
  hook(0, "NĂM 1307 · ĐƯỜNG BIỂN", "THOÁT KHỎI", "GIÀN HỎA", [0, "giàn"], "l6_ht_boat", "50% 50%"),
  ts(1, "LỜI HỨA GẢ", [("1301", "Thượng hoàng sang Chăm Pa", [1, "thượng"]), ("1306", "Về làm vợ Chế Mân", [2, "chế"])]),
  P(2, "l6_ht_wedding", "1306 · VỀ CHĂM PA", [2, "vợ"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(3, ("SÍNH LỄ", "CHÂU Ô · CHÂU LÝ", [3, "hai"]), ("NĂM SAU", "THUẬN · HÓA", [3, "thuận"])),
  P(4, "l6_ht_tower", "THÁP CHĂM PA", [4, "mất"], 1.0, 1.35, 0.5, 0.45, 0.4),
  stamp(5, "HỎA", "火", "TỤC NƯỚC ẤY", [5, "giàn"]),
  P(6, "l6_ht_envoy", "TRẦN KHẮC CHUNG VIẾNG TANG", [6, "viếng"], 1.0, 1.4, 0.5, 0.5, 0.45),
  src(7, "LỜI TRẦN KHẮC CHUNG · TOÀN THƯ", "Năm 1307", "Xin ra [[bờ biển]] làm lễ chiêu hồn rồi về.", [7, "bờ"], "CHIÊU HỒN", [7, "chiêu"]),
  P(8, "l6_ht_beach", "LỄ CHIÊU HỒN BÊN BỜ BIỂN", [8, "giải"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(9, "BIỂN", "THEO ĐƯỜNG BIỂN", "LÂU NGÀY MỚI TỚI", [9, "lâu"], 300),
  P(10, "l6_ht_boat", "CÔNG CHÚA HUYỀN TRÂN", [10, "huyền"], 1.2, 1.6, 0.5, 0.5, 0.45),
  close(11, "Hai châu sính lễ là **đất Huế hôm nay**.", 4)],
 cues=[([0, "giàn"], "drum", .8), ([5, "giàn"], "drum", .9), ([8, "giải"], "paper", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư, bản kỷ Trần Anh Tông (năm 1301 Thượng hoàng sang Chiêm Thành hứa gả; năm 1306 gả Huyền Trân cho Chế Mân, nhận châu Ô, Lý; năm 1307 đổi là Thuận châu, Hóa châu; Chế Mân mất, Trần Khắc Chung đón công chúa về theo đường biển)."],
 ai_what="chiếc thuyền đêm, đám cưới, lễ viếng và lễ chiêu hồn bên bờ biển",
 imgs=["l6_ht_tower"])

# ---------------------------------------------------------------- 4 Chế Bồng Nga (Chăm Pa)
D("lo6_chebongnga", "Sử", False, "khac", "darkling.mp3",
 kicker="GIAI THOẠI · CHĂM PA", foot="Chăm Pa · Đại Việt · 1390",
 title="Chế Bồng Nga: ngã xuống vì một màu sơn",
 desc="Vua Chăm Pa Chế Bồng Nga từng vào tận kinh thành Thăng Long năm 1371; năm 1390 một bề tôi trốn sang quân Trần chỉ chiếc thuyền sơn xanh là thuyền vua, Trần Khát Chân cho súng bắn vào.",
 tags=["#chebongnga", "#champa", "#nhatran", "#trankhatchan", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: diễn biến theo Đại Việt sử ký toàn thư (sử Việt); lời đọc kể Chế Bồng Nga như một vị vua mạnh của Chăm Pa, không phán xét.",
 lines=[
  "Vị vua từng vào tận **Thăng Long** lại ngã xuống trên **chiếc thuyền sơn màu xanh** này.",
  "Nửa sau **thế kỷ mười bốn**, vị vua **Chăm Pa** ấy nhiều lần đem quân đánh ra **Đại Việt**.",
  "Năm **một nghìn ba trăm bảy mươi mốt**, quân ông theo đường biển vào **cửa Đại An**, tiến thẳng vào **kinh thành Thăng Long**.",
  "**Đại Việt sử ký toàn thư** chép cung điện bị **đốt phá**, vua **Trần Nghệ Tông** phải lánh sang bờ sông Đông Ngàn.",
  "Đến **tháng giêng** năm **một nghìn ba trăm chín mươi**, ông lại đem **chiến thuyền** tiến ra.",
  "**Nhưng** ở **Hải Triều**, tức sông Luộc, tướng nhà Trần là **Trần Khát Chân** đã đem quân chặn lại.",
  "Giữa lúc ấy, một bề tôi của vua Chăm Pa tên **Ba Lậu Kê** bị **trách phạt**, sợ bị giết.",
  "**Thế là** người này trốn sang quân Trần, chỉ rằng **chiếc thuyền sơn màu xanh** nổi bật kia là **thuyền của vua**.",
  "**Rồi** Trần Khát Chân cho **các súng** cùng bắn vào **chiếc thuyền ấy**.",
  "Người trên chiếc thuyền ấy là vua **Chế Bồng Nga**, ông **trúng đạn chết**, còn quân **Chăm Pa** rút về.",
  "Xưa từng vào tận **Thăng Long**, **vậy mà** ở **sông Luộc** lại ngã xuống vì một màu sơn do người của mình chỉ ra."],
 scenes=lambda: [
  P(0, "l6_cb_greenboat", "THUYỀN SƠN MÀU XANH", [0, "xanh"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(1, "CHĂM PA · THẾ KỶ 14", [("1371", "Vào Thăng Long", [2, "năm"]), ("1390", "Trận Hải Triều", [4, "tháng"])]),
  P(2, "l6_cb_fleet", "1371 · VÀO CỬA ĐẠI AN", [2, "đại"], 1.0, 1.4, 0.5, 0.5, 0.45),
  src(3, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Năm 1371", "Cung điện bị [[đốt phá]], vua lánh sang Đông Ngàn.", [3, "đốt"], "THĂNG LONG", [3, "cung"]),
  P(4, "l6_cb_capital", "CHIẾN THUYỀN LẠI TIẾN RA", [4, "chiến"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(5, ("CHĂM PA", "CHẾ BỒNG NGA", [5, "hải"]), ("TƯỚNG NHÀ TRẦN", "KHÁT CHÂN", [5, "khát"])),
  P(6, "l6_cb_defector", "BỀ TÔI BỊ TRÁCH PHẠT", [6, "trách"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(7, "XANH", "青", "THUYỀN CỦA VUA", [7, "thuyền", 2]),
  P(8, "l6_cb_cannon", "CÁC SÚNG CÙNG BẮN", [8, "súng"], 1.0, 1.45, 0.5, 0.5, 0.45),
  window(9, "1390", "CHẾ BỒNG NGA", "TRÚNG ĐẠN · QUÂN RÚT VỀ", [9, "trúng"], 260),
  close(10, "Ngã xuống vì **một màu sơn**.", 3)],
 cues=[([3, "đốt"], "drum", .8), ([7, "chỉ"], "drum", .9), ([8, "súng"], "drum", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (năm 1371 quân Chiêm Thành vào cửa Đại An, đánh vào kinh thành, vua lánh sang Đông Ngàn; tháng giêng năm 1390 Trần Khát Chân chặn ở Hải Triều, Ba Lậu Kê chỉ thuyền sơn xanh, Chế Bồng Nga trúng đạn chết)."],
 ai_what="đoàn chiến thuyền, thuyền sơn xanh, kinh thành bốc khói và cảnh nổ súng",
 imgs=[])

# ---------------------------------------------------------------- 5 Lý Chiêu Hoàng
D("lo6_chieuhoang", "Sử", True, "vong", "ishikari_lore.mp3",
 kicker="GIAI THOẠI · LÝ – TRẦN", foot="Cung nhà Lý · 1225",
 title="Lý Chiêu Hoàng: chiếc khăn đổi triều đại",
 desc="Năm 1224 Lý Chiêu Hoàng lên ngôi lúc 7 tuổi; Toàn thư chép nữ hoàng ném khăn trầu cho Trần Cảnh 8 tuổi, Trần Thủ Độ lo việc thành hôn, cuối năm 1225 nhà Lý nhường ngôi cho nhà Trần.",
 tags=["#lychieuhoang", "#trancanh", "#tranthudo", "#nhaly", "#nhatran", "#vansudia", "#shorts"],
 hedge="Ghi chú: chuyện ném khăn trầu do Toàn thư chép; nhiều nhà sử học cho rằng cuộc chuyển ngôi do Trần Thủ Độ sắp đặt.",
 lines=[
  "Đây là **chiếc khăn lụa gói trầu** rơi trên nền gạch, thứ làm **đổi cả triều đại**.",
  "Năm **một nghìn hai trăm hai mươi tư**, vua **Lý Huệ Tông** bệnh, đi tu, truyền ngôi cho con gái.",
  "Cô công chúa mới **bảy tuổi** ấy trở thành **vị nữ hoàng duy nhất** trong sử Việt.",
  "**Nhưng** người nắm việc trong cung là **Trần Thủ Độ**, ông đưa người cháu **tám tuổi** vào hầu.",
  "**Đại Việt sử ký toàn thư** chép, cậu bé hầu bưng nước rửa, còn vị nữ hoàng thấy thì **ưa**.",
  "Nữ hoàng lấy **khăn trầu** ném cho cậu, **rồi** cậu về kể chuyện với **Trần Thủ Độ**.",
  "**Thế là** Trần Thủ Độ cho **đóng cửa thành**, lo việc **thành hôn** cho hai đứa trẻ.",
  "**Ai ngờ**, đến tháng chạp năm **Ất Dậu**, tức cuối năm **một nghìn hai trăm hai mươi lăm**, ngai vàng đổi chủ.",
  "Vị nữ hoàng **Lý Chiêu Hoàng**, vốn là công chúa **Phật Kim**, xuống chiếu **nhường ngôi** cho chồng.",
  "Cậu bé hầu ấy là **Trần Cảnh**, lên ngôi **Trần Thái Tông**, khép lại **hơn hai trăm năm** nhà Lý.",
  "Nhiều nhà sử học cho rằng cuộc **chuyển ngôi** này do **Trần Thủ Độ** sắp đặt.",
  "Một triều đại đổi chủ, mà khởi đầu chỉ là **hai đứa trẻ** và **chiếc khăn lụa gói trầu** rơi trên nền gạch."],
 scenes=lambda: [
  hook(0, "CUNG ĐIỆN NHÀ LÝ · 1225", "CHIẾC KHĂN", "ĐỔI TRIỀU", [0, "đổi"], "l6_ch_scarf", "50% 55%"),
  ts(1, "NĂM 1224", [("LÝ HUỆ TÔNG", "Bệnh, đi tu", [1, "bệnh"]), ("TRUYỀN NGÔI", "Cho con gái", [1, "truyền"])]),
  P(2, "l6_ch_empress", "NỮ HOÀNG BẢY TUỔI", [2, "nữ"], 1.0, 1.4, 0.5, 0.45, 0.4),
  split(3, ("NẮM VIỆC TRONG CUNG", "TRẦN THỦ ĐỘ", [3, "thủ"]), ("VÀO HẦU", "CHÁU 8 TUỔI", [3, "tám"])),
  P(4, "l6_ch_page", "CẬU BÉ HẦU BƯNG NƯỚC", [4, "bưng"], 1.0, 1.4, 0.5, 0.5, 0.45),
  src(5, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Năm 1225", "Chiêu Hoàng lấy [[khăn trầu]] ném cho Cảnh.", [5, "khăn"], "TOÀN THƯ CHÉP", [5, "ném"]),
  P(6, "l6_ch_gate", "ĐÓNG CỬA THÀNH", [6, "đóng"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(7, "ĐỔI", "禪", "NGAI VÀNG ĐỔI CHỦ", [7, "ngai"]),
  P(8, "l6_ch_den", "LÝ CHIÊU HOÀNG NHƯỜNG NGÔI", [8, "nhường"], 1.0, 1.35, 0.5, 0.5, 0.45),
  ts(9, "ĐỔI TRIỀU", [("NHÀ LÝ", "Hơn hai trăm năm", [9, "hai"]), ("NHÀ TRẦN", "Trần Thái Tông", [9, "thái"])]),
  P(10, "l6_ch_scarf", "AI SẮP ĐẶT?", [10, "sắp"], 1.2, 1.6, 0.5, 0.5, 0.45),
  close(11, "Bắt đầu từ **hai đứa trẻ**.", 3)],
 cues=[([0, "đổi"], "drum", .8), ([5, "ném"], "paper", .8), ([7, "ngai"], "drum", .9)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (năm 1224 Lý Huệ Tông truyền ngôi cho công chúa Phật Kim; năm 1225 Trần Cảnh vào hầu, chuyện khăn trầu, Trần Thủ Độ lo thành hôn; tháng chạp năm Ất Dậu Chiêu Hoàng nhường ngôi cho Trần Cảnh)."],
 ai_what="chiếc khăn trầu, nữ hoàng nhỏ tuổi, cậu bé hầu và cửa thành",
 imgs=["l6_ch_den"])

# ---------------------------------------------------------------- 6 Diên Hồng
D("lo6_dienhong", "Sử", False, "khac", "asian_drums.mp3",
 kicker="GIAI THOẠI · NHÀ TRẦN", foot="Hội nghị Diên Hồng · 1284",
 title="Đánh hay hòa? Triều Trần hỏi các cụ già",
 desc="Cuối năm 1284, trước lần quân Nguyên sang thứ hai, Thượng hoàng Trần Thánh Tông không hỏi quan mà triệu các bô lão về thềm điện Diên Hồng hỏi nên đánh hay hòa; Toàn thư chép muôn người cùng nói: Đánh.",
 tags=["#dienhong", "#nhatran", "#khangchiennguyen", "#tranthanhtong", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="",
 lines=[
  "Các **cụ già tóc bạc** trên thềm điện này cùng giơ tay, nói đúng **một chữ Đánh**.",
  "Chuyện diễn ra vào **tháng chạp năm Giáp Thân**, cuối năm **một nghìn hai trăm tám mươi tư**.",
  "Khi đó, **quân Nguyên** do **Thoát Hoan** chỉ huy sắp tràn sang **lần thứ hai**.",
  "Cả **triều đình** lúc ấy phải đứng trước một **câu hỏi sống còn**: nên đánh, hay nên hòa.",
  "Nếu là **bạn**, chuyện lớn đến vậy hẳn sẽ đem ra **hỏi quan**.",
  "**Nhưng** hôm ấy, **Thượng hoàng Trần Thánh Tông** lại **không hỏi quan**.",
  "**Ai ngờ**, người ngài triệu về thềm **điện Diên Hồng**, ban yến rồi hỏi, lại là **các phụ lão** từ các làng.",
  "**Toàn thư** chép các **bô lão** đều nói **Đánh**, muôn người cùng một lời, như bật ra từ một miệng.",
  "**Thế là** sang năm **một nghìn hai trăm tám mươi lăm**, **quân Trần** thắng ở Hàm Tử, Chương Dương và Tây Kết.",
  "**Rồi** quân Trần lấy lại **Thăng Long**, còn **Thoát Hoan** rút chạy.",
  "Câu hỏi thuộc về **triều đình**, còn câu trả lời lại đến từ **những người già ở các làng**."],
 scenes=lambda: [
  P(0, "l6_dh_elders", "THỀM ĐIỆN DIÊN HỒNG", [0, "đánh"], 1.0, 1.35, 0.5, 0.5, 0.45),
  ts(1, "THÁNG CHẠP GIÁP THÂN", [("1284", "Cuối năm", [1, "cuối"]), ("LẦN 2", "Quân Nguyên sắp sang", [2, "lần"])]),
  P(2, "l6_dh_river", "QUÂN NGUYÊN · THOÁT HOAN", [2, "thoát"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(3, ("NÊN", "ĐÁNH?", [3, "đánh"]), ("HAY NÊN", "HÒA?", [3, "hòa"])),
  P(4, "l6_dh_banquet", "HỎI QUAN?", [4, "quan"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(5, "HỎI", "問", "KHÔNG HỎI QUAN", [5, "không"]),
  P(6, "l6_dh_village", "PHỤ LÃO TỪ CÁC LÀNG", [6, "phụ"], 1.0, 1.4, 0.5, 0.5, 0.45),
  quote(7, "Đánh! Muôn người cùng một lời, như bật ra từ một miệng.", "TOÀN THƯ CHÉP · ĐIỆN DIÊN HỒNG"),
  P(8, "l6_dh_river", "1285 · HÀM TỬ · CHƯƠNG DƯƠNG · TÂY KẾT", [8, "hàm"], 1.2, 1.6, 0.5, 0.5, 0.45),
  window(9, "THĂNG LONG", "LẤY LẠI KINH THÀNH", "THOÁT HOAN RÚT CHẠY", [9, "thoát"], 220),
  close(10, "Câu trả lời từ **những người già** ở các làng.", 3)],
 cues=[([0, "đánh"], "drum", .9), ([5, "không"], "paper", .8), ([7, "đánh"], "drum", .9)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (tháng chạp năm Giáp Thân 1284, Thượng hoàng triệu phụ lão họp ở thềm điện Diên Hồng, ban yến, hỏi kế; các bô lão đều nói Đánh, muôn người cùng một lời; năm 1285 thắng ở Hàm Tử, Chương Dương, Tây Kết, lấy lại kinh thành)."],
 ai_what="các bô lão trên thềm điện, buổi yến, đường làng và trận đánh trên sông",
 imgs=[])

# ---------------------------------------------------------------- 7 Trần Bình Trọng
D("lo6_binhtrong", "Sử", True, "vong", "mystic_force.mp3",
 kicker="GIAI THOẠI · NHÀ TRẦN", foot="Bãi Thiên Mạc · 1285",
 title="Quỷ nước Nam hay vương đất Bắc?",
 desc="Năm 1285 Trần Bình Trọng bị quân Nguyên bắt ở bãi Thiên Mạc; giặc cho ăn ông không ăn, hỏi có muốn làm vương đất Bắc không, ông thét: Ta thà làm quỷ nước Nam, chứ không thèm làm vương đất Bắc.",
 tags=["#tranbinhtrong", "#nhatran", "#khangchiennguyen", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="",
 lines=[
  "Đây là **vị tướng bị trói** vẫn **đứng thẳng** trước **mâm cỗ** không ai động đến.",
  "Ông vốn dòng dõi **Lê Đại Hành**, được ban **họ Trần**, và lấy **công chúa Thụy Bảo**.",
  "Đầu năm **một nghìn hai trăm tám mươi lăm**, ông đánh **quân Nguyên** ở **bãi Thiên Mạc** để cản giặc.",
  "**Nhưng** trận ấy ông **bị bắt**, bị trói đưa vào giữa **trướng giặc**.",
  "**Đại Việt sử ký toàn thư** chép giặc cho ăn, ông **không ăn**, hỏi việc nước, ông **không trả lời**.",
  "**Thế là** kẻ địch đưa ra **cái giá cao nhất**, hỏi ông có muốn làm **vương đất Bắc** không.",
  "Ông thét lên: Ta thà làm **quỷ nước Nam**, chứ không thèm làm **vương đất Bắc**.",
  "Thét xong câu ấy thì ông **bị giết**, còn **vua** nghe tin rất thương, truy tặng tước **Bảo Nghĩa vương**.",
  "Kẻ địch đưa ra **một ngôi vương**, **vậy mà** nhận lại câu trả lời còn được học đến **hôm nay**.",
  "Vị tướng **nước Nam** năm ấy có tên là **Trần Bình Trọng**.",
  "Và giữa trướng giặc năm ấy, **vị tướng bị trói** vẫn **đứng thẳng**, **mâm cỗ** trước mặt vẫn không ai động đến."],
 scenes=lambda: [
  hook(0, "BÃI THIÊN MẠC · 1285", "BỊ TRÓI", "ĐỨNG THẲNG", [0, "đứng"], "l6_bt_tent", "50% 45%"),
  src(1, "DÒNG DÕI · TOÀN THƯ", "Lê Đại Hành", "Được ban [[họ Trần]], lấy công chúa Thụy Bảo.", [1, "họ"], "HỌ TRẦN", [1, "công"]),
  P(2, "l6_bt_battle", "BÃI THIÊN MẠC · CẢN GIẶC", [2, "thiên"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(3, "BẮT", "擒", "BỊ ĐƯA VÀO TRƯỚNG GIẶC", [3, "trướng"]),
  P(4, "l6_bt_tent", "KHÔNG ĂN · KHÔNG ĐÁP", [4, "không"], 1.2, 1.55, 0.5, 0.55, 0.6),
  split(5, ("GIẶC HỨA", "VƯƠNG ĐẤT BẮC", [5, "vương"]), ("CÁI GIÁ", "CAO NHẤT", [5, "cao"])),
  quote(6, "Ta thà làm quỷ nước Nam, chứ không thèm làm vương đất Bắc.", "TRẦN BÌNH TRỌNG · TOÀN THƯ CHÉP"),
  P(7, "l6_bt_shrine", "TRUY TẶNG BẢO NGHĨA VƯƠNG", [7, "bảo"], 1.0, 1.35, 0.5, 0.5, 0.45),
  window(8, "VƯƠNG", "MỘT NGÔI VƯƠNG", "ĐỔI LẤY MỘT CÂU TRẢ LỜI", [8, "câu"], 260),
  P(9, "l6_bt_offer", "TRẦN BÌNH TRỌNG", [9, "trần"], 1.0, 1.35, 0.5, 0.5, 0.45),
  close(10, "Vị tướng bị trói **vẫn đứng thẳng**.", 2)],
 cues=[([0, "đứng"], "drum", .8), ([6, "quỷ"], "drum", .9), ([8, "vậy"], "paper", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (năm 1285 Trần Bình Trọng đánh ở bãi Thiên Mạc, bị bắt, không ăn, không đáp; câu: Ta thà làm quỷ nước Nam, chứ không thèm làm vương đất Bắc; truy tặng Bảo Nghĩa vương)."],
 ai_what="vị tướng bị trói trong trướng, trận đánh bên sông, viên tướng giặc và điện thờ",
 imgs=[])

# ---------------------------------------------------------------- 8 Tiền giấy Hồ Quý Ly
D("lo6_tiengiay", "Sử", False, "khac", "darkling.mp3",
 kicker="GIAI THOẠI · NHÀ HỒ", foot="Thông bảo hội sao · 1396",
 title="Hồ Quý Ly ra tiền giấy trước châu Âu",
 desc="Năm 1396 Hồ Quý Ly phát hành tiền giấy Thông bảo hội sao, tiền giấy đầu tiên trong sử Việt: mỗi mệnh giá một hình từ rong tới rồng, làm giả thì tội chết, giữ tiền đồng thì bị trị tội.",
 tags=["#tiengiay", "#hoquyly", "#thongbaohoisao", "#nhaho", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: mệnh giá, hình vẽ và luật phạt theo Đại Việt sử ký toàn thư (sử chép); không còn tờ Thông bảo hội sao nào được tìm thấy, hình trong video là phỏng dựng. Tiền giấy đầu tiên ở châu Âu: ngân hàng Stockholms Banco, Thụy Điển, năm 1661.",
 lines=[
  "Tờ **tiền giấy hình rồng** này từng khiến **xâu tiền đồng** bên cạnh bị cấm tiêu.",
  "Tháng tư năm **một nghìn ba trăm chín mươi sáu**, vị **Thái sư** nắm quyền cuối nhà Trần phát hành **Thông bảo hội sao**.",
  "Theo **Đại Việt sử ký toàn thư**, đây chính là loại **tiền giấy đầu tiên** trong **sử Việt**.",
  "**Thế là** dân phải nộp **một quan tiền đồng** vào kho để đổi lấy **một quan hai tiền giấy**.",
  "**Nhưng** ai giữ lại hay đem tiêu **tiền đồng** thì đều bị **trị tội**.",
  "Trên mỗi mệnh giá lại vẽ một hình riêng: **mười đồng** vẽ **rong**, còn **ba mươi đồng** vẽ **sóng nước**.",
  "**Rồi** một tiền vẽ mây, hai tiền vẽ rùa, ba tiền vẽ lân, năm tiền vẽ phượng, còn **một quan** vẽ **rồng**.",
  "Từ tờ vẽ rong đến tờ vẽ rồng, ai làm **tiền giả** đều chịu **tội chết**, ruộng đất tài sản bị **tịch thu**.",
  "Vị **Thái sư** phát hành tờ tiền ấy chính là **Hồ Quý Ly**.",
  "**Vậy mà** nhà Hồ chỉ tồn tại từ năm **một nghìn bốn trăm** đến **một nghìn bốn trăm linh bảy**.",
  "Còn ở **châu Âu**, tờ **tiền giấy đầu tiên** tại Thụy Điển mãi năm **một nghìn sáu trăm sáu mươi mốt** mới ra đời.",
  "Triều **nhà Hồ** đã khép lại, còn **Thông bảo hội sao** đi trước châu Âu hơn **hai trăm sáu mươi năm**."],
 scenes=lambda: [
  P(0, "l6_tg_note", "TIỀN GIẤY HÌNH RỒNG · PHỎNG DỰNG", [0, "đồng"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(1, "NĂM BÍNH TÝ", [("1396", "Tháng tư", [1, "tháng"]), ("HỘI SAO", "Thông bảo hội sao", [1, "thông"])]),
  P(2, "l6_tg_print", "IN TIỀN BẰNG VÁN KHẮC", [2, "tiền"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(3, ("NỘP", "1 QUAN ĐỒNG", [3, "nộp"]), ("NHẬN", "1 QUAN 2 TIỀN GIẤY", [3, "hai"])),
  P(4, "l6_tg_exchange", "GIỮ TIỀN ĐỒNG · BỊ TRỊ TỘI", [4, "trị"], 1.0, 1.4, 0.5, 0.5, 0.45),
  lst(5, "MỆNH GIÁ · HÌNH VẼ", [("10 ĐỒNG · RONG", [5, "rong"]), ("30 ĐỒNG · SÓNG", [5, "sóng"]), ("1 QUAN · RỒNG", [6, "rồng"])]),
  P(6, "l6_tg_animals", "MÂY · RÙA · LÂN · PHƯỢNG", [6, "rùa"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(7, "TỬ", "死", "LÀM GIẢ · TỘI CHẾT", [7, "chết"]),
  P(8, "l6_tg_vault", "HỒ QUÝ LY", [8, "hồ"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(9, "NHÀ HỒ", [("1400", "Lên ngôi", [9, "một"]), ("1407", "Mất nước", [9, "bảy"])]),
  P(10, "l6_tg_note", "CHÂU ÂU · 1661", [10, "sáu"], 1.2, 1.6, 0.5, 0.5, 0.45),
  close(11, "Đi trước châu Âu **hơn hai trăm sáu mươi năm**.", 6)],
 cues=[([3, "nộp"], "paper", .8), ([7, "chết"], "drum", .9), ([10, "châu"], "drum", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (tháng 4 năm Bính Tý 1396 phát hành tiền giấy Thông bảo hội sao; mệnh giá 10 đồng vẽ rong, 30 đồng vẽ sóng, 1 tiền vẽ mây, 2 tiền vẽ rùa, 3 tiền vẽ lân, 5 tiền vẽ phượng, 1 quan vẽ rồng; làm giả bị tội chết, tịch thu điền sản; 1 quan tiền đồng đổi 1 quan 2 tiền giấy)."],
 ai_what="tờ tiền giấy, xưởng in, cảnh đổi tiền và kho tiền",
 imgs=[])

# ---------------------------------------------------------------- 9 Nguyễn Trãi, Lệ Chi Viên
D("lo6_nguyentrai", "Sử", True, "khac", "lightless_dawn.mp3",
 kicker="GIAI THOẠI · LÊ SƠ", foot="Lệ Chi Viên · 1442",
 title="Nguyễn Trãi và vụ án vườn vải Lệ Chi",
 desc="Năm 1442 vua Lê Thái Tông mất đột ngột ở trại vải Lệ Chi Viên; Nguyễn Thị Lộ bị buộc tội giết vua, Nguyễn Trãi, người viết Bình Ngô đại cáo, bị giết ba họ; 22 năm sau Lê Thánh Tông giải oan.",
 tags=["#nguyentrai", "#lechivien", "#lethaitong", "#binhngodaicao", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: sử không kết luận ai gây ra cái chết của vua Lê Thái Tông; câu khen Ức Trai tâm thượng quang Khuê tảo là lời tương truyền của vua Lê Thánh Tông.",
 lines=[
  "Từ **vườn vải đêm**, **đèn lồng** và **trại tre** này, một người bị giết **cả ba họ**.",
  "**Vậy mà** năm **một nghìn bốn trăm hai mươi tám**, chính ông là người viết **Bình Ngô đại cáo**.",
  "**Tháng bảy năm một nghìn bốn trăm bốn mươi hai**, vua **Lê Thái Tông** đi tuần miền đông, ghé **Côn Sơn**, Chí Linh.",
  "Đó là chỗ ở của tác giả **bản tuyên ngôn thắng trận**, có vợ lẽ là **Nguyễn Thị Lộ**.",
  "Bà làm **Lễ nghi học sĩ** trong cung, theo hầu vua về trại vải **Lệ Chi Viên**, huyện **Gia Định**, Bắc Ninh.",
  "**Ai ngờ**, **Đại Việt sử ký toàn thư** chép vua **mất đột ngột** ngay tại đó, mới hai mươi tuổi.",
  "**Thế là** triều đình buộc **Thị Lộ** tội giết vua, và khép chồng bà vào án **tru di tam tộc**.",
  "Người viết bản tuyên ngôn ấy chết vì một cái chết ở **vườn vải**, tên ông là **Nguyễn Trãi**.",
  "**Rồi** phải **hai mươi hai năm sau**, năm **một nghìn bốn trăm sáu mươi tư**, mới có người nói lại cho ông.",
  "Vua **Lê Thánh Tông** xuống chiếu **giải oan**, truy tặng tước, tìm **con cháu còn sót** cho làm quan.",
  "**Tương truyền**, vua còn khen: **Ức Trai tâm thượng quang Khuê tảo**, nghĩa là lòng ông **sáng như sao Khuê**.",
  "Cái chết đột ngột ở **Lệ Chi Viên** kéo theo **ba họ**, còn chiếu **giải oan** phải đợi hai mươi hai năm."],
 scenes=lambda: [
  hook(0, "LỆ CHI VIÊN · 1442", "VƯỜN VẢI", "BA HỌ", [0, "ba"], "l6_nt_orchard", "50% 50%"),
  window(1, "1428", "BÌNH NGÔ ĐẠI CÁO", "CHÍNH ÔNG VIẾT", [1, "bình"], 300),
  P(2, "l6_nt_king", "VUA LÊ THÁI TÔNG ĐI TUẦN", [2, "côn"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(3, "CÔN SƠN", "CHỖ Ở CỦA TÁC GIẢ", "VỢ LẼ NGUYỄN THỊ LỘ", [3, "nguyễn"], 230),
  P(4, "l6_nt_conson", "THEO HẦU VUA", [4, "lệ"], 1.0, 1.35, 0.5, 0.5, 0.45),
  src(5, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Tháng 7 năm 1442", "Vua [[mất đột ngột]] ở trại vải.", [5, "mất"], "20 TUỔI", [5, "hai"]),
  P(6, "l6_nt_orchard", "ÁN TRU DI TAM TỘC", [6, "tru"], 1.2, 1.6, 0.5, 0.5, 0.45),
  split(7, ("VIẾT", "ĐẠI CÁO", [7, "tuyên"]), ("BỊ GIẾT", "BA HỌ", [7, "nguyễn"])),
  P(8, "l6_nt_hermit", "22 NĂM SAU", [8, "hai"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(9, "GIẢI OAN", [("1442", "Án Lệ Chi Viên", [9, "vua"]), ("1464", "Lê Thánh Tông giải oan", [9, "giải"])]),
  quote(10, "Ức Trai tâm thượng quang Khuê tảo.", "TƯƠNG TRUYỀN · LỜI VUA LÊ THÁNH TÔNG"),
  close(11, "Chiếu giải oan **đợi hai mươi hai năm**.", 4)],
 cues=[([0, "ba"], "drum", .8), ([5, "mất"], "drum", .9), ([10, "ức"], "paper", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (Thái Tông, tháng 7 năm 1442: vua đi tuần, ghé Côn Sơn, mất ở trại vải Lệ Chi Viên; Nguyễn Thị Lộ và Nguyễn Trãi bị khép tội; Thánh Tông năm 1464 xuống chiếu tha tội, truy tặng, tìm con cháu Nguyễn Trãi)."],
 ai_what="vườn vải đêm, đoàn vua đi tuần, am núi và bầu trời sao",
 imgs=["l6_nt_conson"])

# ---------------------------------------------------------------- 10 Đinh Bộ Lĩnh
D("lo6_dinhbolinh", "Sử", False, "vong", "asian_drums.mp3",
 kicker="GIAI THOẠI · NHÀ ĐINH", foot="Hoa Lư · thế kỷ 10",
 title="Đinh Bộ Lĩnh: từ cờ lau đến ngai vàng",
 desc="Cậu bé chăn trâu ở Hoa Lư lấy bông lau làm cờ bày trận giả; Toàn thư chép lời truyền có rồng vàng che khi bị chú đuổi đánh; lớn lên Đinh Bộ Lĩnh dẹp loạn mười hai sứ quân, năm 968 lập nước Đại Cồ Việt.",
 tags=["#dinhbolinh", "#dinhtienhoang", "#hoalu", "#daicoviet", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: chuyện hai con rồng vàng che là lời truyền được Toàn thư chép lại, không phải sự kiện đã kiểm chứng.",
 lines=[
  "Đây là **lá cờ bằng bông lau trắng** cắm trên bãi cỏ ven **núi đá**.",
  "Xa xa là **đàn trâu**; nơi đây từng có một **cậu bé** cha mất sớm, theo mẹ về quê **Hoa Lư**.",
  "Đi **chăn trâu**, cậu được đám trẻ tôn làm **trưởng**, **khoanh tay làm kiệu** khiêng đi.",
  "Cậu lấy **bông lau làm cờ**, bày **trận giả** đánh nhau với trẻ làng khác.",
  "**Nhưng** có lần **người chú** giận, cầm **gươm** đuổi theo cậu.",
  "Cậu chạy đến **cầu Đàm Gia**, **rồi** cầu gãy, cậu ngã xuống **bùn**.",
  "**Toàn thư** chép lời truyền: người chú định đâm thì thấy **hai con rồng vàng** che, sợ quá bỏ đi.",
  "**Ai ngờ**, đứa trẻ từng bày **trận giả** bằng cờ lau ấy, lớn lên thật sự dẹp loạn **mười hai sứ quân**.",
  "Ông được gọi là **Vạn Thắng Vương**, đến năm **chín trăm sáu mươi tám** thì lên ngôi **hoàng đế**.",
  "**Thế là** ông lập nước, đặt quốc hiệu **Đại Cồ Việt**, đóng đô ngay tại quê nhà **Hoa Lư**.",
  "Cậu bé chăn trâu ngày nào chính là **Đinh Bộ Lĩnh**, tức **Đinh Tiên Hoàng**.",
  "Còn ở bãi cỏ ven **núi đá** kia, tất cả từng mở ra từ **lá cờ bằng bông lau trắng**."],
 scenes=lambda: [
  P(0, "l6_db_flag", "CỜ BÔNG LAU · HOA LƯ", [0, "núi"], 1.0, 1.35, 0.5, 0.5, 0.45),
  ts(1, "HOA LƯ", [("CHA MẤT SỚM", "Theo mẹ về quê", [1, "cha"]), ("CHĂN TRÂU", "Tôn làm trưởng", [2, "trưởng"])]),
  P(2, "l6_db_kids", "KHOANH TAY LÀM KIỆU", [2, "kiệu"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(3, ("CỜ", "BÔNG LAU", [3, "cờ"]), ("TRẬN", "TRẬN GIẢ", [3, "trận"])),
  P(4, "l6_db_flag", "NGƯỜI CHÚ CẦM GƯƠM", [4, "gươm"], 1.25, 1.6, 0.4, 0.5, 0.45),
  stamp(5, "GÃY", "斷", "CẦU ĐÀM GIA", [5, "gãy"]),
  P(6, "l6_db_dragon", "LỜI TRUYỀN · RỒNG VÀNG CHE", [6, "rồng"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ring(7, "DẸP LOẠN", 12, "SỨ QUÂN", [7, "mười"], "VẠN THẮNG VƯƠNG", [8, "vạn"]),
  P(8, "l6_db_throne", "NĂM 968 · LÊN NGÔI", [8, "hoàng"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(9, "ĐẠI CỒ VIỆT", "QUỐC HIỆU", "ĐÓNG ĐÔ Ở HOA LƯ", [9, "đóng"], 190),
  P(10, "l6_db_den", "ĐỀN VUA ĐINH · HOA LƯ", [10, "đinh"], 1.0, 1.35, 0.5, 0.5, 0.45),
  close(11, "Mở ra từ **lá cờ bông lau**.", 3)],
 cues=[([5, "gãy"], "drum", .8), ([7, "mười"], "drum", .9), ([9, "đại"], "paper", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư, kỷ nhà Đinh (Đinh Bộ Lĩnh mồ côi cha, chăn trâu ở Hoa Lư, trẻ chăn trâu tôn làm trưởng, lấy bông lau làm cờ; chuyện người chú đuổi đánh ở cầu Đàm Gia và rồng vàng che; dẹp loạn mười hai sứ quân, năm 968 lên ngôi, quốc hiệu Đại Cồ Việt, đóng đô ở Hoa Lư)."],
 ai_what="cờ bông lau, trẻ chăn trâu, rồng vàng và ngai vàng ở Hoa Lư",
 imgs=["l6_db_den"])

# ---------------------------------------------------------------- 11 Phùng Khắc Khoan
D("lo6_khackhoan", "Sử", True, "khac", "ishikari_lore.mp3",
 kicker="GIAI THOẠI · LÊ TRUNG HƯNG", foot="Làng Bùng · Thạch Thất",
 title="Trạng Bùng có thật là Trạng nguyên?",
 desc="Dân gian gọi Phùng Khắc Khoan là Trạng Bùng, nhưng năm 1580 ông đỗ Hoàng giáp chứ không đỗ Trạng nguyên; năm 1597 ngoài bảy mươi tuổi ông đi sứ nhà Minh, xướng họa với sứ Triều Tiên, và tương truyền đem giống ngô về.",
 tags=["#phungkhackhoan", "#trangbung", "#giaithoai", "#nhale", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: việc Phùng Khắc Khoan mang giống ngô về là lời tương truyền, chưa có chính sử xác nhận ông là người đầu tiên đưa ngô vào Việt Nam.",
 lines=[
  "**Này là** **bắp ngô vàng** trên vạt áo thụng, ngay cạnh **tráp đựng sách** của vị quan.",
  "Ông là người **làng Bùng**, thuộc **Phùng Xá, Thạch Thất, Hà Nội**.",
  "Ông sống từ năm **một nghìn năm trăm hai mươi tám** đến năm **một nghìn sáu trăm mười ba**.",
  "Khi đã **ngoài bảy mươi tuổi**, năm **một nghìn năm trăm chín mươi bảy**, ông làm **chánh sứ** sang nhà Minh.",
  "Chuyến đi sứ ấy để xin cho **vua Lê** được **phong**.",
  "**Rồi** tại **Bắc Kinh**, ông gặp sứ thần Triều Tiên là **Lý Túy Quang**, hai người làm thơ xướng họa.",
  "Vì phục tài, dân gian gọi ông là **Trạng Bùng**, **nhưng** thật ra ông không đỗ **Trạng nguyên**.",
  "Theo **Đăng khoa lục**, năm **một nghìn năm trăm tám mươi**, ông đỗ **Hoàng giáp** dưới triều Lê Trung hưng.",
  "Đó là **đệ nhị giáp tiến sĩ** **Phùng Khắc Khoan**, người được dân gọi bằng chữ **Trạng**.",
  "**Vậy mà** thứ ông được nhớ nhiều nhất trong làng, **hóa ra** lại là một **hạt ngô**.",
  "**Tương truyền** khi về, ông giấu mang theo **giống ngô**, **rồi** dạy dân trồng.",
  "Ở **làng Bùng**, người dân lập **đền thờ** vị quan ấy.",
  "Trong sách **Lý Túy Quang** là **thơ xướng họa**, còn ở làng Bùng là một **hạt ngô**."],
 scenes=lambda: [
  hook(0, "LÀNG BÙNG · THẠCH THẤT", "BẮP NGÔ", "TRÊN ÁO QUAN", [0, "ngô"], "l6_kk_corn", "50% 50%"),
  ts(1, "PHÙNG XÁ", [("1528", "Ông ra đời", [2, "năm"]), ("1613", "Ông mất", [2, "sáu"])]),
  P(2, "l6_kk_exam", "VỊ QUAN LÀNG BÙNG", [2, "sống"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(3, "1597", "CHÁNH SỨ", "NGOÀI BẢY MƯƠI TUỔI", [3, "chánh"], 280),
  P(4, "l6_kk_poem", "SANG NHÀ MINH XIN PHONG", [4, "phong"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(5, ("ĐẠI VIỆT", "CHÁNH SỨ", [5, "bắc"]), ("TRIỀU TIÊN", "LÝ TÚY QUANG", [5, "lý"])),
  P(6, "l6_kk_poem", "THƠ XƯỚNG HỌA Ở BẮC KINH", [6, "trạng"], 1.2, 1.55, 0.5, 0.5, 0.45),
  src(7, "ĐĂNG KHOA LỤC", "Khoa năm 1580", "Đỗ [[Hoàng giáp]], không phải Trạng nguyên.", [7, "hoàng"], "HOÀNG GIÁP", [7, "đỗ"]),
  P(8, "l6_kk_exam", "ĐỆ NHỊ GIÁP TIẾN SĨ", [8, "phùng"], 1.2, 1.55, 0.5, 0.5, 0.45),
  stamp(9, "NGÔ", "玉米", "MỘT HẠT NGÔ", [9, "hạt"]),
  P(10, "l6_kk_field", "TƯƠNG TRUYỀN · GIỐNG NGÔ", [10, "giống"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(11, "ĐỀN THỜ", "LÀNG BÙNG", "DÂN LẬP ĐỀN THỜ", [11, "đền"], 220),
  close(12, "Ở làng Bùng là **một hạt ngô**.", 3)],
 cues=[([0, "ngô"], "drum", .8), ([6, "nhưng"], "drum", .9), ([9, "hạt"], "paper", .8)],
 sources=["Nguồn: Wikipedia tiếng Việt, mục Phùng Khắc Khoan (1528–1613; đỗ Hoàng giáp khoa Canh Thìn 1580; năm 1597 làm chánh sứ sang nhà Minh; xướng họa thơ với sứ thần Triều Tiên Lý Túy Quang); Đăng khoa lục. Việc mang giống ngô về là lời tương truyền."],
 ai_what="bắp ngô trên áo quan, trường thi, cảnh xướng họa và cánh đồng ngô",
 imgs=[])

# ---------------------------------------------------------------- 12 Trần Nhân Tông
D("lo6_nhantong", "Sử", False, "vong", "darkling.mp3",
 kicker="GIAI THOẠI · NHÀ TRẦN", foot="Núi Yên Tử · nhà Trần",
 title="Ngai vàng hay áo nâu trên núi Yên Tử?",
 desc="Trần Nhân Tông là vua khi quân Nguyên sang đánh lần hai và lần ba, cả hai lần đều thắng; năm 1293 ông nhường ngôi, năm 1299 xuất gia lên núi Yên Tử, lập dòng thiền Trúc Lâm, được tôn là Phật hoàng.",
 tags=["#trannhantong", "#yentu", "#truclam", "#nhatran", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="",
 lines=[
  "**Đây là** người mặc áo nâu giữa mây **Yên Tử**, bỏ lại chiếc **mũ vua** phía sau.",
  "Trước khi bước lên những **bậc đá** này, ông là **vị vua** ở ngôi khi **quân Nguyên** sang đánh.",
  "Theo **Đại Việt sử ký toàn thư**, quân Nguyên sang đánh lần thứ hai năm **một nghìn hai trăm tám mươi lăm**.",
  "**Rồi** đến năm **một nghìn hai trăm tám mươi bảy, tám mươi tám**, họ lại kéo sang **lần thứ ba**.",
  "Cả **hai lần** quân Nguyên tiến đánh ấy, vị vua này đều **giành chiến thắng**.",
  "**Nhưng** năm **một nghìn hai trăm chín mươi ba**, ông nhường ngôi cho con, lui về làm **Thái thượng hoàng**.",
  "**Vậy mà** đến năm **một nghìn hai trăm chín mươi chín**, ông bỏ lại tất cả để **xuất gia**.",
  "Người từng thắng **đế chế lớn nhất thời ấy** lại **đi chân lên núi Yên Tử**, lấy hiệu **Hương Vân Đại Đầu Đà**.",
  "**Thế là** trên ngọn núi ấy, ông lập nên **dòng thiền Trúc Lâm**, được người đời tôn là **Phật hoàng**.",
  "Ông chính là vua **Trần Nhân Tông**, sinh năm **một nghìn hai trăm năm mươi tám**.",
  "Đến năm **một nghìn ba trăm linh tám**, ông mất ở **am Ngọa Vân** trên núi **Yên Tử**.",
  "Chiếc **mũ vua** để lại phía sau, còn người mặc **áo nâu** vẫn đi trên bậc đá giữa mây **Yên Tử**."],
 scenes=lambda: [
  P(0, "l6_nh_steps", "NÚI YÊN TỬ", [0, "mũ"], 1.0, 1.35, 0.5, 0.5, 0.45),
  window(1, "VUA", "TRƯỚC KHI LÊN NÚI", "VỊ VUA THỜI KHÁNG NGUYÊN", [1, "vua"], 300),
  P(2, "l6_nh_victory", "KHÁNG NGUYÊN LẦN HAI · 1285", [2, "hai"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(3, "KHÁNG NGUYÊN", [("1285", "Lần thứ hai", [2, "năm"]), ("1287–88", "Lần thứ ba", [3, "ba"])]),
  P(4, "l6_nh_victory", "CẢ HAI LẦN ĐỀU THẮNG", [4, "chiến"], 1.25, 1.6, 0.5, 0.5, 0.45),
  split(5, ("1293", "NHƯỜNG NGÔI", [5, "nhường"]), ("LÀM", "THƯỢNG HOÀNG", [5, "thái"])),
  P(6, "l6_nh_steps", "1299 · XUẤT GIA", [6, "xuất"], 1.25, 1.6, 0.5, 0.5, 0.45),
  src(7, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Năm 1299", "Lên núi Yên Tử tu, hiệu [[Hương Vân Đại Đầu Đà]].", [7, "hương"], "XUẤT GIA", [7, "núi"]),
  P(8, "l6_nh_yentu", "DÒNG THIỀN TRÚC LÂM", [8, "trúc"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(9, "PHẬT HOÀNG", "竹林", "TRẦN NHÂN TÔNG", [9, "trần"]),
  P(10, "l6_nh_hut", "AM NGỌA VÂN · 1308", [10, "ngọa"], 1.0, 1.4, 0.5, 0.5, 0.45),
  close(11, "Người mặc **áo nâu** giữa mây Yên Tử.", 2)],
 cues=[([5, "nhường"], "paper", .8), ([6, "xuất"], "drum", .9), ([9, "trần"], "drum", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (Trần Nhân Tông ở ngôi khi quân Nguyên sang năm 1285 và 1287–1288; năm 1293 nhường ngôi cho Anh Tông; năm 1299 xuất gia ở Yên Tử; mất năm 1308 ở am Ngọa Vân); Tam tổ thực lục (hiệu Hương Vân Đại Đầu Đà, dòng thiền Trúc Lâm)."],
 ai_what="người áo nâu trên bậc đá, trận thắng bên sông và am tranh trên núi",
 imgs=["l6_nh_yentu"])

# ---------------------------------------------------------------- 13 Áo năm thân (Chúa Nguyễn)
D("lo6_aodai", "Sử", True, "khac", "mystic_force.mp3",
 kicker="GIAI THOẠI · CHÚA NGUYỄN", foot="Võ vương · Phủ biên tạp lục",
 title="Áo dài từng bắt đầu từ một tờ lệnh?",
 desc="Năm 1744 chúa Nguyễn Phúc Khoát xưng vương ở Phú Xuân, ra lệnh đổi y phục: áo cổ đứng, hai bên nách khâu kín; nhiều nhà nghiên cứu cho đây là tiền thân áo ngũ thân, áo dài; lệnh được Lê Quý Đôn chép trong Phủ biên tạp lục.",
 tags=["#aodai", "#aonguthan", "#nguyenphuckhoat", "#chuanguyen", "#lequydon", "#vansudia", "#shorts"],
 hedge="Ghi chú: việc coi chiếc áo theo lệnh năm 1744 là tiền thân của áo ngũ thân, áo dài là nhận định của nhiều nhà nghiên cứu, không phải kết luận duy nhất.",
 lines=[
  "Tà **áo năm thân** trên **giá gỗ** này có thể đã bắt đầu từ một **tờ lệnh**.",
  "Dáng **cổ đứng**, **cài khuy bên nách** ấy, nay là một **biểu tượng duyên dáng**.",
  "**Nhưng** ngược về năm **một nghìn bảy trăm bốn mươi bốn**, ở **Phú Xuân**, vị chúa xứ Đàng Trong xưng vương.",
  "Ông định lại **triều nghi**, **rồi** ban lệnh đổi **y phục** cho cả xứ.",
  "Đàn ông hay đàn bà đều dùng áo **cổ đứng**, **ngắn tay**, hai bên nách trở xuống phải **khâu kín liền**, không để xẻ mở.",
  "Riêng đàn ông thì được mặc áo **cổ tròn**, **tay hẹp** để tiện **làm việc**.",
  "**Nhiều nhà nghiên cứu cho là** chiếc áo ấy là tiền thân của **áo ngũ thân**, rồi của **áo dài** ngày nay.",
  "Người ban lệnh là chúa **Nguyễn Phúc Khoát**, tức **Võ vương**.",
  "**Ai ngờ**, người chép lại tờ lệnh ấy trong **Phủ biên tạp lục** lại là một vị quan của chúa **Trịnh**.",
  "**Hóa ra**, sau năm **một nghìn bảy trăm bảy mươi lăm**, nhà bác học **Lê Quý Đôn** vào Phú Xuân và ghi lại lệnh ấy.",
  "Chúa **Nguyễn** ban **tờ lệnh** đổi áo, còn một vị quan bên kia **sông Gianh** chép nó vào sách."],
 scenes=lambda: [
  hook(0, "PHÚ XUÂN · 1744", "ÁO NĂM THÂN", "MỘT TỜ LỆNH", [0, "tờ"], "l6_ad_tunic", "50% 45%"),
  window(1, "CỔ ĐỨNG", "CÀI KHUY BÊN NÁCH", "BIỂU TƯỢNG DUYÊN DÁNG", [1, "biểu"], 250),
  P(2, "l6_ad_lord", "1744 · XƯNG VƯƠNG Ở PHÚ XUÂN", [2, "xưng"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(3, "LỆNH", "令", "ĐỔI Y PHỤC CẢ XỨ", [3, "y"]),
  P(4, "l6_ad_tunic", "CỔ ĐỨNG · KHÂU KÍN", [4, "khâu"], 1.25, 1.6, 0.5, 0.45, 0.5),
  split(5, ("ĐÀN BÀ", "KHÂU KÍN LIỀN", [4, "đàn"]), ("ĐÀN ÔNG", "ĐƯỢC TAY HẸP", [5, "tay"])),
  P(6, "l6_ad_market", "TIỀN THÂN ÁO NGŨ THÂN?", [6, "ngũ"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(7, "VÕ VƯƠNG", "NGƯỜI BAN LỆNH", "NGUYỄN PHÚC KHOÁT", [7, "nguyễn"], 260),
  P(8, "l6_ad_scholar", "NGƯỜI CHÉP LẠI", [8, "trịnh"], 1.0, 1.4, 0.5, 0.5, 0.45),
  src(9, "PHỦ BIÊN TẠP LỤC · 1776", "Lê Quý Đôn", "Áo hai bên nách [[khâu kín liền]].", [9, "lê"], "CHÉP LỆNH", [9, "ghi"]),
  close(10, "Chúa Nguyễn ban lệnh, **quan chúa Trịnh** chép vào sách.", 4)],
 cues=[([3, "y"], "drum", .8), ([8, "ai"], "drum", .9), ([9, "lê"], "paper", .8)],
 sources=["Nguồn: Lê Quý Đôn, Phủ biên tạp lục (1776), chép lệnh đổi y phục ở Đàng Trong; Đại Nam thực lục tiền biên (năm 1744 Nguyễn Phúc Khoát xưng vương, định triều nghi, đổi y phục)."],
 ai_what="chiếc áo năm thân, chúa Nguyễn ban lệnh, cảnh chợ và người chép sách",
 imgs=[])

# ---------------------------------------------------------------- 14 Lê Phụng Hiểu
D("lo6_phunghieu", "Sử", False, "khac", "lightless_dawn.mp3",
 kicker="GIAI THOẠI · NHÀ LÝ", foot="Thác đao điền · 1028",
 title="Vàng bạc hay một cú ném đao đo đất?",
 desc="Năm 1028 Lê Phụng Hiểu dẹp loạn ba vương, giữ ngôi cho Lý Thái Tông; luận công, ông không xin vàng bạc mà xin ném đao từ núi Băng Sơn, đao rơi đến đâu lấy đất đến đó: ruộng thác đao điền.",
 tags=["#lephunghieu", "#thacdaodien", "#nhaly", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: khoảng cách hơn mười dặm là số liệu sử chép, không phải số đo kiểm chứng.",
 lines=[
  "Thanh đao lớn bay qua **cánh đồng lúa** này: rơi đến đâu, **ban đất đến đó**.",
  "Chuyện xảy ra năm **một nghìn không trăm hai mươi tám**, lúc vua **Lý Thái Tổ** mất.",
  "**Đại Việt sử ký toàn thư** chép **ba vương** Đông Chinh, Dực Thánh, Vũ Đức đem quân vây cung.",
  "Ba người muốn cướp ngôi của thái tử **Phật Mã**, **nhưng** một vị tướng nhà Lý đã ra tay.",
  "Giữ chức **Vũ vệ tướng quân**, ông rút gươm chạy thẳng ra cửa **Quảng Phúc**, đánh vào quân ba vương.",
  "**Rồi** quân ba vương tan chạy, thái tử lên ngôi, tức vua **Lý Thái Tông**.",
  "Khi luận công ban thưởng, **vậy mà** vị tướng ấy lại **không xin vàng bạc**.",
  "Ông xin đứng trên núi **Băng Sơn** ném đao, đao rơi đến đâu **xin ban đất đến đó**.",
  "Vua bằng lòng, **thế là** sử chép ông ném đao **xa hơn mười dặm**, rơi ở hương **Đa Mi**.",
  "Vua ban ruộng ấy và **miễn thuế**, từ đó gọi là **thác đao điền**, tức **ruộng ném đao**.",
  "Vị tướng nhà Lý ấy chính là **Lê Phụng Hiểu**.",
  "**Vàng bạc** ông không xin, còn **phần thưởng** của ông lại được đo bằng chính **sức tay** mình."],
 scenes=lambda: [
  P(0, "l6_ph_blade", "THANH ĐAO BAY QUA ĐỒNG LÚA", [0, "ban"], 1.0, 1.35, 0.5, 0.5, 0.45),
  ts(1, "NĂM 1028", [("LÝ THÁI TỔ", "Băng hà", [1, "lý"]), ("TRANH NGÔI", "Ba vương nổi loạn", [2, "ba"])]),
  P(2, "l6_ph_siege", "BA VƯƠNG VÂY CUNG", [2, "vây"], 1.0, 1.4, 0.5, 0.5, 0.45),
  lst(3, "BA VƯƠNG", [("ĐÔNG CHINH", [2, "đông"]), ("DỰC THÁNH", [2, "dực"]), ("VŨ ĐỨC", [2, "vũ"])]),
  P(4, "l6_ph_siege", "CỬA QUẢNG PHÚC", [4, "quảng"], 1.25, 1.6, 0.5, 0.5, 0.45),
  window(5, "LÝ THÁI TÔNG", "THÁI TỬ PHẬT MÃ", "LÊN NGÔI", [5, "thái", 2], 200),
  P(6, "l6_ph_throw", "LUẬN CÔNG BAN THƯỞNG", [6, "vàng"], 1.0, 1.4, 0.5, 0.5, 0.45),
  src(7, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Lời xin thưởng", "Đao rơi đến đâu, [[xin ban đất]] đến đó.", [7, "ban"], "NÚI BĂNG SƠN", [7, "băng"]),
  P(8, "l6_ph_field", "SỬ CHÉP · HƠN MƯỜI DẶM", [8, "mười"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(9, "ĐAO", "擲刀田", "THÁC ĐAO ĐIỀN", [9, "thác"]),
  P(10, "l6_ph_throw", "LÊ PHỤNG HIỂU", [10, "lê"], 1.25, 1.6, 0.5, 0.45, 0.4),
  close(11, "Phần thưởng đo bằng **sức tay** mình.", 2)],
 cues=[([4, "rút"], "drum", .9), ([8, "ném"], "drum", .8), ([9, "thác"], "paper", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (năm 1028, loạn ba vương Đông Chinh, Dực Thánh, Vũ Đức; Lê Phụng Hiểu ra cửa Quảng Phúc dẹp loạn; xin ném đao trên núi Băng Sơn, đao rơi ở hương Đa Mi, ruộng gọi là thác đao điền, được miễn thuế)."],
 ai_what="thanh đao bay qua đồng lúa, cảnh vây cung và ruộng ban thưởng",
 imgs=[])

# ================================================================ ĐỊA
# ---------------------------------------------------------------- 15 Quốc hiệu Việt Nam
D("lo6_quochieu", "Địa", True, "vong", "ishikari_lore.mp3",
 kicker="ĐỊA DANH · NHÀ NGUYỄN", foot="Quốc hiệu Việt Nam · 1804",
 title="Nam Việt hay Việt Nam? Ai đảo hai chữ?",
 desc="Năm 1802 vua Gia Long xin nhà Thanh đặt quốc hiệu Nam Việt; nhà Thanh không chịu vì trùng tên nước Nam Việt của Triệu Đà, vua Gia Khánh đảo thành Việt Nam; năm 1804 Gia Long xuống chiếu đổi quốc hiệu.",
 tags=["#quochieu", "#vietnam", "#gialong", "#nhanguyen", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="",
 lines=[
  "Đây là **hai chữ** đang đổi chỗ cho nhau trên một **tờ chiếu giấy vàng**.",
  "Chuyện bắt đầu từ năm **một nghìn tám trăm linh hai**, khi **Nguyễn Ánh** lên ngôi, lấy niên hiệu **Gia Long**.",
  "**Đại Nam thực lục** chép ông sai sứ sang **nhà Thanh** xin phong, và xin đặt quốc hiệu là **Nam Việt**.",
  "**Nhưng** lời xin đặt quốc hiệu ấy bị **nhà Thanh** từ chối.",
  "Bởi **Nam Việt** trùng đúng tên nước Nam Việt xưa của **Triệu Đà**.",
  "**Thế là** vua **Gia Khánh** cho đảo ngược vị trí hai chữ ấy.",
  "Chữ **Nam** lùi ra sau, chữ **Việt** bước lên trước, thành quốc hiệu **Việt Nam**.",
  "Đến năm **một nghìn tám trăm linh bốn**, sứ **nhà Thanh** sang phong.",
  "**Rồi** vua **Gia Long** xuống chiếu, chính thức đổi quốc hiệu là **Việt Nam**.",
  "**Hóa ra**, cái tên hôm nay ta gọi đất nước lại ra đời từ một lần **bị từ chối** và hai chữ **đảo chỗ**.",
  "Ba mươi tư năm sau, năm **một nghìn tám trăm ba mươi tám**, vua **Minh Mạng** đổi quốc hiệu thành **Đại Nam**.",
  "**Vậy mà** hai chữ từng đổi chỗ trên **tờ chiếu giấy vàng** năm ấy vẫn là tên gọi theo ta đến hôm nay."],
 scenes=lambda: [
  hook(0, "NĂM 1804 · QUỐC HIỆU", "NAM VIỆT", "VIỆT NAM", [0, "đổi"], "l6_qh_scroll", "50% 50%"),
  ts(1, "NHÀ NGUYỄN", [("1802", "Gia Long lên ngôi", [1, "gia"]), ("XIN PHONG", "Sứ sang nhà Thanh", [2, "sứ"])]),
  P(2, "l6_qh_envoy", "XIN ĐẶT QUỐC HIỆU NAM VIỆT", [2, "nam"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(3, "TỪ CHỐI", "否", "NHÀ THANH KHÔNG CHỊU", [3, "từ"]),
  P(4, "l6_qh_envoy", "TRÙNG TÊN NƯỚC CỦA TRIỆU ĐÀ", [4, "triệu"], 1.25, 1.6, 0.5, 0.5, 0.45),
  window(5, "越南", "VUA GIA KHÁNH", "ĐẢO HAI CHỮ", [5, "đảo"], 300),
  split(6, ("XIN", "南越 NAM VIỆT", [6, "nam"]), ("ĐƯỢC", "越南 VIỆT NAM", [6, "việt", 2])),
  P(7, "l6_qh_procession", "1804 · SỨ THANH SANG PHONG", [7, "sang"], 1.0, 1.4, 0.5, 0.5, 0.45),
  src(8, "ĐẠI NAM THỰC LỤC CHÍNH BIÊN", "Năm 1804", "Xuống chiếu đổi quốc hiệu là [[Việt Nam]].", [8, "việt"], "GIA LONG", [8, "chiếu"]),
  P(9, "l6_qh_king", "MỘT LẦN BỊ TỪ CHỐI", [9, "từ"], 1.0, 1.35, 0.5, 0.45, 0.4),
  ts(10, "QUỐC HIỆU", [("1804", "Việt Nam", [10, "ba"]), ("1838", "Đại Nam", [10, "đại"])]),
  close(11, "Hai chữ **đổi chỗ** vẫn theo ta đến hôm nay.", 2)],
 cues=[([3, "từ"], "drum", .9), ([5, "đảo"], "paper", .8), ([8, "chiếu"], "drum", .8)],
 sources=["Nguồn: Đại Nam thực lục chính biên, đệ nhất kỷ (Gia Long xin phong và xin quốc hiệu Nam Việt; nhà Thanh đổi thành Việt Nam; năm 1804 sứ Thanh sang phong, xuống chiếu đặt quốc hiệu Việt Nam); Wikipedia tiếng Việt, mục Việt Nam (quốc hiệu) (năm 1838 Minh Mạng đổi là Đại Nam)."],
 ai_what="tờ chiếu, đoàn sứ và triều đình nhà Nguyễn",
 imgs=[])

# ---------------------------------------------------------------- 16 Chùa Cầu Hội An
D("lo6_chuacau", "Địa", False, "khac", "asian_drums.mp3",
 kicker="ĐỊA DANH · HỘI AN", foot="Chùa Cầu · Lai Viễn Kiều",
 title="Chùa Cầu: gọi là chùa mà không có sư",
 desc="Chùa Cầu ở phố cổ Hội An tương truyền do thương nhân Nhật dựng; năm 1719 chúa Nguyễn Phúc Chu đặt tên Lai Viễn Kiều, cầu đón khách phương xa; dân gọi là chùa vì có miếu nhỏ thờ Bắc Đế Trấn Võ.",
 tags=["#chuacau", "#hoian", "#laivienkieu", "#chuanguyen", "#diadanh", "#vansudia", "#shorts"],
 hedge="Ghi chú: năm dựng cầu và người dựng là theo lời tương truyền; tên Lai Viễn Kiều do chúa Nguyễn Phúc Chu đặt năm 1719.",
 lines=[
  "Cây cầu mái ngói cong ở **Hội An** này gọi là **chùa**, mà **không có sư**.",
  "Cây cầu gỗ ấy bắc qua con lạch nhỏ giữa **phố cổ**, dưới ánh **đèn lồng vừa sáng**.",
  "Tên quen thuộc của nó là **Chùa Cầu**, còn một tên khác là **cầu Nhật Bản**.",
  "Tương truyền cầu do **thương nhân Nhật Bản** ở Hội An dựng khoảng **cuối thế kỷ mười sáu**, **đầu thế kỷ mười bảy**.",
  "Cây cầu ấy nối **khu phố người Nhật** với **khu phố người Hoa**.",
  "Ở hai đầu cầu có **tượng khỉ và tượng chó**; tương truyền cầu khởi công **năm Thân**, xong **năm Tuất**.",
  "**Rồi** năm **một nghìn bảy trăm mười chín**, chúa **Nguyễn Phúc Chu** đến Hội An.",
  "Chúa đặt cho cầu tên **Lai Viễn Kiều**, nghĩa là **cầu đón khách phương xa**.",
  "**Nhưng** có một **ngôi miếu nhỏ** thờ **Bắc Đế Trấn Võ** dựng gắn vào thân cầu, nên dân gọi là Chùa Cầu.",
  "**Hóa ra** cầu do **người Nhật** dựng, mang tên **chúa Việt** đặt, gọi là chùa mà không phải chùa.",
  "Nay **tấm biển Lai Viễn Kiều** vẫn còn trên cửa cầu, còn hình **Chùa Cầu** in trên tờ tiền **hai mươi nghìn đồng**."],
 scenes=lambda: [
  P(0, "l6_cc_bridge", "CHÙA CẦU · HỘI AN", [0, "sư"], 1.0, 1.35, 0.5, 0.5, 0.45),
  window(1, "HỘI AN", "PHỐ CỔ", "CÂY CẦU GỖ MÁI NGÓI", [1, "đèn"], 260),
  P(2, "l6_cc_inside", "CẦU NHẬT BẢN", [2, "nhật"], 1.0, 1.4, 0.5, 0.5, 0.45),
  src(3, "TƯƠNG TRUYỀN", "Cuối thế kỷ 16 – đầu thế kỷ 17", "Do [[thương nhân Nhật Bản]] dựng.", [3, "thương"], "TƯƠNG TRUYỀN", [3, "tương"]),
  P(4, "l6_cc_merchants", "PHỐ NHẬT · PHỐ HOA", [4, "hoa"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(5, ("NĂM THÂN", "TƯỢNG KHỈ", [5, "khỉ"]), ("NĂM TUẤT", "TƯỢNG CHÓ", [5, "tuất"])),
  P(6, "l6_cc_lord", "1719 · CHÚA NGUYỄN PHÚC CHU", [6, "phúc"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(7, "來遠橋", "LAI VIỄN KIỀU", "CẦU ĐÓN KHÁCH PHƯƠNG XA", [7, "cầu", 2], 220),
  P(8, "l6_cc_statue", "MIẾU BẮC ĐẾ TRẤN VÕ", [8, "miếu"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(9, "寺?", "GỌI LÀ CHÙA", "MÀ KHÔNG PHẢI CHÙA", [9, "không"], 300),
  close(10, "Gọi là chùa mà **không có sư**.", 3)],
 cues=[([3, "thương"], "paper", .8), ([7, "lai"], "drum", .8), ([9, "hóa"], "drum", .9)],
 sources=["Nguồn: Wikipedia tiếng Việt, mục Chùa Cầu (tương truyền thương nhân Nhật dựng cuối thế kỷ 16 – đầu thế kỷ 17; tượng khỉ, tượng chó; năm 1719 chúa Nguyễn Phúc Chu đặt tên Lai Viễn Kiều; miếu thờ Bắc Đế Trấn Võ); hồ sơ UNESCO Phố cổ Hội An (1999)."],
 ai_what="cảnh thương nhân ở bến Hội An và chúa Nguyễn đến thăm cầu",
 imgs=["l6_cc_bridge", "l6_cc_inside", "l6_cc_statue"])

# ---------------------------------------------------------------- 17 Hồ Hoàn Kiếm
D("lo6_hoguom", "Địa", True, "vong", "lightless_dawn.mp3",
 kicker="ĐỊA DANH · HÀ NỘI", foot="Hồ Hoàn Kiếm · Lục Thủy",
 title="Hồ Hoàn Kiếm hay hồ Lục Thủy?",
 desc="Hồ Hoàn Kiếm có ít nhất bốn tên: Lục Thủy thời Lý Trần, Hoàn Kiếm theo truyền thuyết vua Lê trả gươm cho rùa vàng, Thủy Quân thời chúa Trịnh tập thủy binh, rồi Tả Vọng khi hồ chia hai.",
 tags=["#hoguom", "#hohoankiem", "#hanoi", "#lucthuy", "#diadanh", "#vansudia", "#shorts"],
 hedge="Ghi chú: chuyện vua Lê trả gươm cho rùa vàng là truyền thuyết dân gian (tương truyền).",
 lines=[
  "Đây là **mặt hồ xanh** giữa Hà Nội, cây rủ ven bờ, **Tháp Rùa** giữa nước.",
  "Hồ này ở **Hà Nội**, nay quen gọi là **Hoàn Kiếm**, **nhưng** từ đầu tên hồ chẳng phải vậy.",
  "Thời **Lý**, thời **Trần**, hồ có tên là **Lục Thủy**, nghĩa là nước xanh.",
  "Truyện dân gian kể, **tương truyền** đầu đời **Lê**, vua Lê Thái Tổ, tức **Lê Lợi**, đi thuyền trên hồ.",
  "Một con **rùa vàng** nổi lên, đòi lại **thanh gươm thần** đã cho mượn đánh **giặc Minh**.",
  "Trong truyện, vua **trả lại**, rùa ngậm gươm lặn xuống, **thế là** hồ có tên **Hoàn Kiếm**, nghĩa là trả gươm.",
  "**Vậy mà** đến thời **Lê Trung hưng**, chúa Trịnh cho tập thủy quân ở đây, nên hồ còn gọi là **hồ Thủy Quân**.",
  "Về sau, hồ chia làm **hai**: phần **Tả Vọng** còn lại ngày nay, còn phần **Hữu Vọng** đã bị lấp.",
  "**Hóa ra** chỉ một cái hồ mà có ít nhất **bốn tên**, từ màu nước xanh, tập thủy quân đến lúc **chia hai**.",
  "Mà cái tên được nhớ nhất lại là **Hoàn Kiếm**, tên của một lần **trả lại**, không phải lần **nhận**.",
  "Mặt hồ xanh có **Tháp Rùa** giữa nước ấy, còn cái tên **trả gươm** thì ở lại đến nay."],
 scenes=lambda: [
  hook(0, "HÀ NỘI · HỒ GƯƠM", "MỘT HỒ", "MẤY TÊN?", [0, "tháp"], "l6_hg_lake", "47% 50%"),
  window(1, "HOÀN KIẾM", "TÊN QUEN GỌI", "TỪ ĐẦU CHẲNG PHẢI VẬY", [1, "chẳng"], 210),
  P(2, "l6_hg_green", "THỜI LÝ TRẦN · LỤC THỦY", [2, "lục"], 1.0, 1.4, 0.5, 0.5, 0.45),
  src(3, "TRUYỆN DÂN GIAN", "Sự tích Hồ Gươm", "Tương truyền vua [[Lê Thái Tổ]] đi thuyền trên hồ.", [3, "lê", 2], "TƯƠNG TRUYỀN", [3, "tương"]),
  P(4, "l6_hg_turtle", "RÙA VÀNG ĐÒI GƯƠM", [4, "rùa"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(5, "TRẢ", "還劍", "HOÀN KIẾM · TRẢ GƯƠM", [5, "hoàn"]),
  P(6, "l6_hg_navy", "THỜI LÊ TRUNG HƯNG · THỦY QUÂN", [6, "thủy"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(7, ("CÒN LẠI", "TẢ VỌNG", [7, "tả"]), ("ĐÃ LẤP", "HỮU VỌNG", [7, "hữu"])),
  P(8, "l6_hg_tower", "BỐN TÊN MỘT HỒ", [8, "bốn"], 1.0, 1.35, 0.5, 0.5, 0.45),
  lst(9, "BỐN TÊN", [("LỤC THỦY", [8, "màu"]), ("THỦY QUÂN", [8, "thủy"]), ("TẢ VỌNG", [8, "chia"]), ("HOÀN KIẾM", [9, "hoàn"])]),
  close(10, "Cái tên **trả gươm** ở lại đến nay.", 2)],
 cues=[([4, "rùa"], "drum", .8), ([5, "hoàn"], "drum", .9), ([9, "trả"], "paper", .8)],
 sources=["Nguồn: Wikipedia tiếng Việt, mục Hồ Hoàn Kiếm (tên Lục Thủy thời Lý Trần; hồ Thủy Quân thời Lê Trung hưng; chia Tả Vọng, Hữu Vọng); Đại Nam nhất thống chí; truyện dân gian Sự tích Hồ Gươm (vua Lê trả gươm, tương truyền)."],
 ai_what="rùa vàng và thanh gươm, thủy quân tập trên hồ và mặt hồ thời xưa",
 imgs=["l6_hg_tower", "l6_hg_lake"])

# ---------------------------------------------------------------- 18 Phố Hiến
D("lo6_phohien", "Địa", False, "khac", "darkling.mp3",
 kicker="ĐỊA DANH · HƯNG YÊN", foot="Phố Hiến · thế kỷ 17",
 title="Vì sao Phố Hiến từng thứ nhì lại tàn?",
 desc="Thứ nhất kinh kỳ, thứ nhì Phố Hiến: thế kỷ 17 Phố Hiến bên sông Hồng là bến cảng đón thuyền buôn Hoa, Nhật, Hà Lan, Anh; từ thế kỷ 18 sông bồi lắng, đổi dòng ra xa, thương cảng tàn dần.",
 tags=["#phohien", "#hungyen", "#thunhatkinhky", "#songhong", "#diadanh", "#vansudia", "#shorts"],
 hedge="Ghi chú: mốc thời gian thương cảng tàn lụi là ước chừng theo các tài liệu tổng thuật; nguyên nhân sông bồi lắng, đổi dòng là cách giải thích phổ biến.",
 lines=[
  "Bến sông đông **thuyền buồm** này từng đứng **thứ nhì** cả xứ, rồi thua chính **dòng sông**.",
  "Thế kỷ **mười bảy**, bên dưới **mái chùa cổ** trên bờ là **Phố Hiến**, thương cảng nằm bên sông Hồng.",
  "Trong **ca dao** có câu **Thứ nhất kinh kỳ, thứ nhì Phố Hiến**, chỉ đứng sau kinh đô **Thăng Long**, tức Kẻ Chợ.",
  "Bến cảng ấy đón thuyền buôn **người Hoa**, người **Nhật**, cùng cả những con **thuyền buồm phương Tây**.",
  "Thuyền buôn **Hà Lan**, **Anh** đều ghé bến, rồi **Công ty Đông Ấn Hà Lan** còn đặt hẳn thương điếm ở đây.",
  "Có **sông Hồng** chảy sát bên bờ, bến cảng **Phố Hiến** nhờ dòng nước ấy mà đứng **thứ hai** cả xứ.",
  "**Nhưng** bước sang thế kỷ **mười tám**, dòng sông từng nuôi bến cảng lại bắt đầu **bồi lắng**.",
  "**Ai ngờ** con sông cứ thế **đổi dòng** ra xa, để những con **thuyền lớn** không còn cách nào vào bến.",
  "**Thế là** thương cảng từng đứng **thứ nhì** cả xứ phải **tàn dần**, thua bởi chính dòng sông đã làm nên nó.",
  "Hôm nay ghé **thành phố Hưng Yên**, bạn vẫn còn gặp **chùa Chuông**, **Văn Miếu Xích Đằng** và các hội quán người Hoa.",
  "**Sông Hồng** từng dựng nên thương cảng rồi lại đổi dòng ra xa, còn những **di tích** xưa vẫn ở lại giữa **Hưng Yên**."],
 scenes=lambda: [
  P(0, "l6_pp_port", "PHỐ HIẾN · THẾ KỶ 17", [0, "dòng"], 1.0, 1.35, 0.5, 0.5, 0.45),
  ts(1, "PHỐ HIẾN", [("THẾ KỶ 17", "Thương cảng", [1, "thế"]), ("SÔNG HỒNG", "Chảy sát bờ", [1, "sông"])]),
  quote(2, "Thứ nhất kinh kỳ, thứ nhì Phố Hiến.", "CA DAO"),
  P(3, "l6_pp_port", "THUYỀN HOA · NHẬT · PHƯƠNG TÂY", [3, "thuyền", 2], 1.3, 1.65, 0.6, 0.5, 0.45),
  lst(4, "THUYỀN BUÔN GHÉ BẾN", [("NGƯỜI HOA", [3, "hoa"]), ("NGƯỜI NHẬT", [3, "nhật"]), ("HÀ LAN", [4, "hà"]), ("ANH", [4, "anh"])]),
  P(5, "l6_pp_traders", "THƯƠNG ĐIẾM HÀ LAN", [5, "thứ"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(6, "BỒI", "淤", "THẾ KỶ 18 · BỒI LẮNG", [6, "bồi"]),
  P(7, "l6_pp_silt", "SÔNG ĐỔI DÒNG RA XA", [7, "đổi"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(8, ("TỪNG", "THỨ NHÌ CẢ XỨ", [8, "thứ"]), ("RỒI", "TÀN DẦN", [8, "tàn"])),
  P(9, "l6_pp_vanmieu", "VĂN MIẾU XÍCH ĐẰNG · ẢNH ĐẦU THẾ KỶ 20", [9, "văn"], 1.0, 1.35, 0.5, 0.5, 0.45),
  close(10, "Di tích xưa **vẫn ở lại** giữa Hưng Yên.", 3)],
 cues=[([2, "thứ"], "paper", .8), ([6, "bồi"], "drum", .9), ([8, "tàn"], "drum", .8)],
 sources=["Nguồn: Wikipedia tiếng Việt, mục Phố Hiến (thương cảng thế kỷ 17 bên sông Hồng; thương nhân Hoa, Nhật, Hà Lan, Anh; thương điếm Công ty Đông Ấn Hà Lan; suy tàn khi sông bồi lắng, đổi dòng); ca dao Thứ nhất kinh kỳ, thứ nhì Phố Hiến."],
 ai_what="bến cảng Phố Hiến, thương điếm và dòng sông bồi lắng",
 imgs=["l6_pp_vanmieu"])

# ---------------------------------------------------------------- 19 Thành nhà Hồ
D("lo6_thanhnhaho", "Địa", True, "vong", "mystic_force.mp3",
 kicker="ĐỊA DANH · THANH HÓA", foot="Thành nhà Hồ · Tây Đô 1397",
 title="Thành nhà Hồ: xây 3 tháng, đứng 600 năm",
 desc="Năm 1397 Hồ Quý Ly cho đắp thành Tây Đô ở Vĩnh Lộc, Thanh Hóa; sử chép thành xây trong khoảng ba tháng bằng những khối đá lớn, đứng hơn sáu trăm năm, còn nhà Hồ chỉ tồn tại bảy năm.",
 tags=["#thanhnhaho", "#taydo", "#hoquyly", "#thanhhoa", "#disan", "#vansudia", "#shorts"],
 hedge="Ghi chú: thời gian xây khoảng ba tháng là số liệu sử chép trong Toàn thư.",
 lines=[
  "Đây là **cổng vòm đá** khổng lồ giữa **đồng lúa**, những khối đá xếp khít **không vữa**.",
  "Nơi này là **thành nhà Hồ**, còn gọi là **Tây Đô**, ở **Vĩnh Lộc**, Thanh Hóa.",
  "Mùa xuân năm **một nghìn ba trăm chín mươi bảy**, **Hồ Quý Ly** sai Thượng thư **Đỗ Tỉnh** đi xem đất, đắp thành.",
  "**Thế là** ở **động An Tôn**, những **khối đá lớn** đẽo vuông được xếp chồng lên nhau, dựng nên cổng chính vòm đá.",
  "**Đại Việt sử ký toàn thư** chép cả tòa thành ấy xây xong chỉ trong khoảng **ba tháng**.",
  "**Rồi** năm **một nghìn bốn trăm**, **Hồ Quý Ly** lên ngôi, lập ra nhà Hồ.",
  "**Nhưng** đến năm **một nghìn bốn trăm linh bảy**, nhà Hồ thua **quân Minh**, cha con Hồ Quý Ly bị bắt.",
  "Triều đại dựng nên bức thành ấy chỉ được **bảy năm**.",
  "**Vậy mà** bức thành sử chép dựng trong khoảng **ba tháng** lại đứng vững suốt hơn **sáu trăm năm**.",
  "Năm **hai nghìn không trăm mười một**, **UNESCO** công nhận thành nhà Hồ là **di sản văn hóa thế giới**.",
  "Triều đại đã qua, còn **cổng vòm đá** khổng lồ giữa **đồng lúa**, những khối đá **không vữa**, vẫn đứng đó."],
 scenes=lambda: [
  hook(0, "VĨNH LỘC · THANH HÓA", "CỔNG ĐÁ", "KHÔNG VỮA", [0, "vữa"], "l6_th_gate", "50% 50%"),
  window(1, "TÂY ĐÔ", "THÀNH NHÀ HỒ", "VĨNH LỘC · THANH HÓA", [1, "vĩnh"], 260),
  P(2, "l6_th_build", "1397 · ĐỖ TỈNH XEM ĐẤT", [2, "đỗ"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(3, ("VẬT LIỆU", "ĐÁ ĐẼO VUÔNG", [3, "khối"]), ("CỔNG CHÍNH", "VÒM ĐÁ", [3, "vòm"])),
  P(4, "l6_th_taydo", "SỬ CHÉP · KHOẢNG BA THÁNG", [4, "ba"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(5, "NHÀ HỒ", [("1397", "Đắp thành", [5, "rồi"]), ("1400", "Lên ngôi", [5, "lên"])]),
  P(6, "l6_th_fall", "1407 · THUA QUÂN MINH", [6, "minh"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(7, "7 NĂM", "胡", "MỘT TRIỀU ĐẠI", [7, "bảy"]),
  P(8, "l6_th_gate", "HƠN SÁU TRĂM NĂM", [8, "sáu"], 1.25, 1.6, 0.5, 0.5, 0.45),
  window(9, "2011", "UNESCO", "DI SẢN VĂN HÓA THẾ GIỚI", [9, "di"], 300),
  close(10, "Cổng vòm đá **vẫn đứng đó**.", 2)],
 cues=[([4, "ba"], "paper", .8), ([7, "bảy"], "drum", .9), ([8, "sáu"], "drum", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (mùa xuân năm 1397, Hồ Quý Ly sai Đỗ Tỉnh xem đất, đắp thành ở động An Tôn; năm 1400 lập nhà Hồ; năm 1407 thua quân Minh); hồ sơ UNESCO Thành nhà Hồ (di sản thế giới năm 2011)."],
 ai_what="cảnh dựng thành và quân Minh trước thành",
 imgs=["l6_th_gate", "l6_th_taydo"])

# ---------------------------------------------------------------- 20 Ngũ Hành Sơn
D("lo6_nguhanhson", "Địa", False, "khac", "ishikari_lore.mp3",
 kicker="ĐỊA DANH · ĐÀ NẴNG", foot="Ngũ Hành Sơn · Non Nước",
 title="Núi Non Nước hay Ngũ Hành Sơn?",
 desc="Năm ngọn núi đá vôi giữa cát trắng phía nam Đà Nẵng xưa dân gọi chung là núi Non Nước; đời vua Minh Mạng đặt tên theo ngũ hành: Kim, Mộc, Thủy, Hỏa, Thổ Sơn, gọi chung Ngũ Hành Sơn.",
 tags=["#nguhanhson", "#nonnuoc", "#danang", "#minhmang", "#diadanh", "#vansudia", "#shorts"],
 hedge="",
 lines=[
  "**Năm ngọn núi đá vôi** giữa **cát trắng** này từng được đặt tên theo **ngũ hành**.",
  "Nhìn từ trên cao, bạn thấy **năm ngọn núi** đứng riêng giữa dải cát ven biển phía nam **Đà Nẵng**.",
  "Từ lâu, dân địa phương chỉ gọi chung năm khối đá ấy là **núi Non Nước**.",
  "Trong năm ngọn, ngọn lớn và cao nhất có **chùa Tam Thai** cùng **chùa Linh Ứng**.",
  "**Nhưng** ngọn núi ấy không chỉ có chùa, mà còn nhiều hang động như **động Huyền Không**.",
  "Giữa vùng cát trắng ven biển, cả **năm khối đá** ấy cứ thế đứng riêng với một tên gọi giản dị.",
  "**Rồi** đến đời **vua Minh Mạng**, theo **Đại Nam nhất thống chí**, nhà vua đến thăm nơi này.",
  "**Thế là**, chỉ một lần vua đi qua, năm khối đá giữa cát bỗng thành cả một **vũ trụ ngũ hành**.",
  "Vua đặt tên cho năm ngọn là **Kim Sơn, Mộc Sơn, Thủy Sơn, Hỏa Sơn, Thổ Sơn**.",
  "**Hóa ra**, ngọn lớn và cao nhất có chùa và động ấy chính là **Thủy Sơn**, thuộc cụm **Ngũ Hành Sơn**.",
  "Trên cao là năm ngọn **Ngũ Hành Sơn** vua đặt, còn dưới chân núi vẫn có **làng đá mỹ nghệ Non Nước**."],
 scenes=lambda: [
  P(0, "l6_ns_aerial", "NĂM NGỌN NÚI GIỮA CÁT TRẮNG", [0, "ngũ"], 1.0, 1.35, 0.5, 0.5, 0.45),
  window(1, "5", "NĂM NGỌN NÚI", "PHÍA NAM ĐÀ NẴNG", [1, "đà"], 320),
  P(2, "l6_ns_aerial", "NÚI NON NƯỚC", [2, "non"], 1.3, 1.65, 0.45, 0.5, 0.45),
  split(3, ("CHÙA", "TAM THAI", [3, "tam"]), ("CHÙA", "LINH ỨNG", [3, "linh"])),
  P(4, "l6_ns_cave", "ĐỘNG HUYỀN KHÔNG", [4, "huyền"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(5, "NON NƯỚC", "MỘT TÊN GỌI", "GIẢN DỊ", [5, "giản"], 230),
  P(6, "l6_ns_king", "ĐỜI VUA MINH MẠNG", [6, "minh"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(7, "五行", "VŨ TRỤ", "NGŨ HÀNH", [7, "vũ"], 300),
  lst(8, "VUA ĐẶT TÊN", [("KIM SƠN", [8, "kim"]), ("MỘC SƠN", [8, "mộc"]), ("THỦY SƠN", [8, "thủy"]), ("HỎA SƠN", [8, "hỏa"]), ("THỔ SƠN", [8, "thổ"])]),
  P(9, "l6_ns_pagoda", "THỦY SƠN · NGỌN LỚN NHẤT", [9, "thủy"], 1.0, 1.4, 0.5, 0.5, 0.45),
  close(10, "Dưới chân núi vẫn là **làng đá Non Nước**.", 3)],
 cues=[([2, "non"], "paper", .8), ([7, "thế"], "drum", .9), ([9, "hóa"], "drum", .8)],
 sources=["Nguồn: Đại Nam nhất thống chí (Ngũ Hành Sơn, tên năm ngọn núi); Wikipedia tiếng Việt, mục Ngũ Hành Sơn (tên do vua Minh Mạng đặt; Thủy Sơn là ngọn lớn nhất, có chùa Tam Thai, Linh Ứng, động Huyền Không; làng đá mỹ nghệ Non Nước)."],
 ai_what="vua Minh Mạng đến thăm núi",
 imgs=["l6_ns_aerial", "l6_ns_cave", "l6_ns_pagoda"])

# ---------------------------------------------------------------- 21 Hà Nội, Thăng Long mất rồng
D("lo6_hanoi", "Địa", True, "vong", "darkling.mp3",
 kicker="ĐỊA DANH · HÀ NỘI", foot="Thăng Long · Hà Nội 1831",
 title="Thăng Long mất con rồng từ năm nào?",
 desc="Năm 1805 vua Gia Long đổi chữ Long là rồng trong tên Thăng Long thành chữ Long là thịnh; năm 1831 vua Minh Mạng lập tỉnh Hà Nội, nghĩa là phía trong sông, vùng đất giữa sông Hồng và sông Đáy.",
 tags=["#hanoi", "#thanglong", "#minhmang", "#gialong", "#diadanh", "#vansudia", "#shorts"],
 hedge="",
 lines=[
  "Đây là **vùng đất** nằm giữa **hai con sông** trên tấm **bản đồ cổ** giấy dó.",
  "Phần đất được tô sáng ấy là **Hà Nội**, nằm gọn giữa **sông Hồng** và **sông Đáy**.",
  "Hai chữ **Hà Nội** nghĩa là **phía trong sông**, gọi đúng theo vị trí vùng đất này.",
  "Năm **một nghìn tám trăm ba mươi mốt**, vua **Minh Mạng** chia lại các tỉnh, lập ra tỉnh **Hà Nội**.",
  "**Thế là** tính đến nay, cái tên **Hà Nội** chỉ mới có **gần hai trăm năm**.",
  "Còn năm **một nghìn không trăm mười**, vua **Lý Thái Tổ** dời đô về Đại La, đặt tên **Thăng Long**, tức rồng bay lên.",
  "**Nhưng** **Đại Nam thực lục** chép, năm **một nghìn tám trăm linh năm**, vua **Gia Long** đổi chữ Long trong tên ấy.",
  "Chữ Long nghĩa là **rồng** được đổi sang chữ Long nghĩa là **thịnh**.",
  "Đọc lên vẫn **y như cũ**, **vậy mà** từ đó **con rồng** không còn trong tên nữa.",
  "**Hóa ra**, cái tên **nghìn năm** rồng bay đã mất con rồng trước cả khi có tên **Hà Nội**.",
  "Trên tấm **bản đồ cổ** giấy dó kia, **vùng đất** giữa **hai con sông** vẫn nằm đó, còn con rồng đã rời khỏi tên."],
 scenes=lambda: [
  hook(0, "HÀ NỘI · TRONG SÔNG", "THĂNG LONG", "MẤT RỒNG", [0, "bản"], "l6_hn_map", "50% 50%"),
  P(1, "l6_hn_rivers", "SÔNG HỒNG · SÔNG ĐÁY", [1, "đáy"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(2, "河內", "HÀ NỘI", "PHÍA TRONG SÔNG", [2, "phía"], 300),
  P(3, "l6_hn_old", "BẢN ĐỒ HÀ NỘI · CUỐI THẾ KỶ 19", [3, "minh"], 1.0, 1.35, 0.5, 0.5, 0.45),
  ts(4, "TÊN HÀ NỘI", [("1831", "Lập tỉnh", [4, "tên"]), ("NAY", "Gần hai trăm năm", [4, "gần"])]),
  P(5, "l6_hn_dragon", "1010 · RỒNG BAY LÊN", [5, "rồng"], 1.0, 1.4, 0.5, 0.5, 0.45),
  src(6, "ĐẠI NAM THỰC LỤC", "Năm 1805", "Vua [[Gia Long]] đổi chữ Long trong tên Thăng Long.", [6, "gia"], "ĐỔI CHỮ", [6, "đổi"]),
  split(7, ("昇龍", "LONG · RỒNG", [7, "rồng"]), ("昇隆", "LONG · THỊNH", [7, "thịnh"])),
  P(8, "l6_hn_scroll", "ĐỌC VẪN NHƯ CŨ", [8, "con"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(9, "龍", "MẤT CON RỒNG", "TỪ NĂM 1805", [9, "mất"], 300),
  close(10, "Con rồng **đã rời khỏi tên**.", 3)],
 cues=[([2, "phía"], "paper", .8), ([7, "thịnh"], "drum", .9), ([9, "mất"], "drum", .8)],
 sources=["Nguồn: Đại Nam thực lục chính biên (năm 1805 đổi chữ Long 龍 trong Thăng Long thành 隆; năm 1831 Minh Mạng đặt tỉnh Hà Nội); Wikipedia tiếng Việt, mục Hà Nội và Thăng Long (1010 Lý Thái Tổ dời đô, đặt tên Thăng Long)."],
 ai_what="bản đồ giấy dó, con rồng bay trên kinh thành, tờ chiếu và hai dòng sông",
 imgs=["l6_hn_old"])

# ================================================================ VĂN
# ---------------------------------------------------------------- 22 Người con gái Nam Xương
D("lo6_vunuong", "Văn", False, "vong", "lightless_dawn.mp3",
 kicker="VĂN HỌC · TRUYỀN KỲ", foot="Chuyện người con gái Nam Xương",
 title="Một cái bóng: buộc tội hay minh oan?",
 desc="Chuyện người con gái Nam Xương trong Truyền kỳ mạn lục của Nguyễn Dữ: Vũ Nương chỉ bóng mình trên vách bảo là cha Đản, chồng đi lính về nghi oan vợ; lời buộc tội và lời minh oan cùng đến từ một đứa trẻ.",
 tags=["#vunuong", "#chuyennguoicongainamxuong", "#truyenkymanluc", "#nguyendu", "#nguvan9", "#vansudia", "#shorts"],
 hedge="Ghi chú: đây là truyện truyền kỳ (văn học), không phải sự kiện lịch sử.",
 lines=[
  "**Đây là** **cái bóng** in trên vách đất, chỗ đứa trẻ chỉ tay dưới ngọn đèn dầu.",
  "Trong **Truyền kỳ mạn lục** của **Nguyễn Dữ**, viết vào **thế kỷ mười sáu**, truyện kể về người con gái quê **Nam Xương**.",
  "Chồng đi lính khi nàng **có mang**, nàng sinh bé **Đản**, nuôi con và chăm mẹ chồng đến khi bà mất.",
  "Đêm đêm, nàng chỉ **bóng mình trên vách**, bảo con rằng: **cha Đản đây**.",
  "**Rồi** chồng nàng là **Trương Sinh** trở về, bế con ra mộ mẹ.",
  "**Ai ngờ** đứa bé lại hỏi: **ông cũng là cha tôi ư**?",
  "Nó kể trước đây có một **người đàn ông** đêm nào cũng đến, **mẹ Đản đi cũng đi**, **mẹ Đản ngồi cũng ngồi**.",
  "**Thế là** **Trương Sinh** nghi vợ, mắng đuổi; nàng không giãi bày được, đành gieo mình xuống **sông Hoàng Giang**.",
  "**Vậy mà** một đêm ngồi bên đèn, bé Đản chỉ bóng **Trương Sinh** trên vách: **cha Đản lại đến kia kìa**.",
  "**Hóa ra** đó chỉ là **cái bóng**, **nhưng** khi Trương Sinh hiểu ra thì **đã muộn**.",
  "Truyện còn kể nàng được **Linh Phi** dưới thủy cung cứu, hiện về giữa dòng sông **rồi biến mất**.",
  "Nàng là **Vũ Thị Thiết** trong **Chuyện người con gái Nam Xương**, truyện học ở **Ngữ văn lớp chín**.",
  "Lời **buộc tội** và lời **minh oan** cùng nằm ở **cái bóng trên vách đất**, chỗ đứa trẻ chỉ tay dưới ngọn đèn dầu."],
 scenes=lambda: [
  P(0, "l6_vn_shadow", "CÁI BÓNG TRÊN VÁCH", [0, "trẻ"], 1.0, 1.35, 0.5, 0.5, 0.45),
  src(1, "TRUYỀN KỲ MẠN LỤC", "Nguyễn Dữ · thế kỷ 16", "Chuyện người con gái [[Nam Xương]].", [1, "nam"], "TRUYỆN", [1, "truyện"]),
  P(2, "l6_vn_soldier", "CHỒNG ĐI LÍNH", [2, "đản"], 1.0, 1.4, 0.5, 0.5, 0.45),
  quote(3, "Cha Đản đây.", "LỜI NGƯỜI MẸ · TRONG TRUYỆN"),
  P(4, "l6_vn_soldier", "TRƯƠNG SINH TRỞ VỀ", [4, "trương"], 1.25, 1.6, 0.5, 0.5, 0.45),
  stamp(5, "CHA?", "父", "ÔNG CŨNG LÀ CHA TÔI Ư", [5, "cha"]),
  P(6, "l6_vn_shadow", "MẸ ĐẢN ĐI CŨNG ĐI", [6, "ngồi"], 1.25, 1.6, 0.4, 0.5, 0.45),
  window(7, "HOÀNG GIANG", "NGHI OAN", "GIEO MÌNH XUỐNG SÔNG", [7, "sông"], 200),
  P(8, "l6_vn_river", "CHA ĐẢN LẠI ĐẾN KIA KÌA", [8, "kia"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(9, ("HÓA RA", "CÁI BÓNG", [9, "bóng"]), ("TRƯƠNG SINH", "ĐÃ MUỘN", [9, "muộn"])),
  P(10, "l6_vn_mist", "HIỆN VỀ GIỮA DÒNG SÔNG", [10, "hiện"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(11, "VŨ NƯƠNG", "VŨ THỊ THIẾT", "NGỮ VĂN LỚP CHÍN", [11, "ngữ"], 230),
  close(12, "Buộc tội và minh oan từ **một cái bóng**.", 3)],
 cues=[([5, "cha"], "drum", .8), ([8, "kia"], "drum", .9), ([10, "biến"], "paper", .8)],
 sources=["Nguồn: Nguyễn Dữ, Truyền kỳ mạn lục (thế kỷ 16), Chuyện người con gái Nam Xương (bản dịch dùng trong sách Ngữ văn 9)."],
 ai_what="cái bóng trên vách, người lính trở về, bến sông và dòng sông sương",
 imgs=[])

# ---------------------------------------------------------------- 23 Mai An Tiêm
D("lo6_antiem", "Văn", True, "khac", "asian_drums.mp3",
 kicker="VĂN HỌC · LĨNH NAM CHÍCH QUÁI", foot="Lĩnh Nam chích quái · Truyện dưa hấu",
 title="Dưa hấu ngày Tết bắt đầu từ đảo hoang?",
 desc="Truyện dưa hấu trong Lĩnh Nam chích quái: Mai An Tiêm nói của cải mình có là do tiền thân, không phải ơn ai, bị vua Hùng đày ra đảo hoang, rồi sống nhờ hạt giống chim mang tới; quả dưa thành món ngày Tết.",
 tags=["#maiantiem", "#duahau", "#linhnamchichquai", "#truyendangian", "#tet", "#vansudia", "#shorts"],
 hedge="Ghi chú: đây là truyện dân gian trong Lĩnh Nam chích quái, không phải sử liệu; vị trí bãi An Tiêm ở Nga Sơn là tương truyền.",
 lines=[
  "Quả **dưa hấu** trên **bãi cát vắng** này, từng được **khắc tên** rồi thả xuống sóng biển.",
  "**Tây qua truyện** trong **Lĩnh Nam chích quái**, sách chép từ **thế kỷ mười lăm**, kể chuyện ấy.",
  "Trong truyện, có một người được **vua Hùng** nuôi, cho **làm quan**, lại hưởng nhiều **ân sủng**.",
  "**Nhưng** ông bảo, những gì mình có là do **tiền thân** tạo ra, **không phải ơn ai**.",
  "Vua nghe được thì giận, **thế là** đày ông cùng **vợ con** ra một **hòn đảo hoang** ngoài biển.",
  "**Ai ngờ**, một hôm có **đàn chim** từ phương tây bay tới, nhả hạt xuống **bãi cát**.",
  "Hạt mọc lên dây, ra quả **vỏ xanh ruột đỏ**, ông đặt tên là **tây qua**, tức dưa từ **phương tây**, rồi đem trồng.",
  "Ông **khắc tên** vào vỏ dưa rồi thả xuống biển; **thuyền buôn** vớt được, tìm ra đảo đổi lấy **lương thực**.",
  "**Hóa ra**, người bị đày vì nói **không mang ơn ai**, lại sống được nhờ **hạt giống** chim mang đến.",
  "Vua biết chuyện thì **hối hận**, cho **ông về** và lại cho **làm quan**.",
  "Trong truyện, tên ông là **Mai An Tiêm**, còn nơi ấy tương truyền ở **Nga Sơn, Thanh Hóa**, gọi là **bãi An Tiêm**.",
  "Một câu **không ơn ai** đưa ông ra đảo hoang; còn **quả dưa** chim mang hạt đến lại thành **món ngày Tết**."],
 scenes=lambda: [
  hook(0, "LĨNH NAM CHÍCH QUÁI", "QUẢ DƯA", "KHẮC TÊN", [0, "khắc"], "l6_at_melon", "50% 50%"),
  src(1, "LĨNH NAM CHÍCH QUÁI", "Thế kỷ 15", "[[Tây qua truyện]] · Truyện dưa hấu.", [1, "tây"], "TRUYỆN CỔ", [1, "kể"]),
  P(2, "l6_at_island", "NGƯỜI ĐƯỢC VUA HÙNG NUÔI", [2, "vua"], 1.0, 1.35, 0.5, 0.5, 0.45),
  stamp(3, "ƠN?", "恩", "KHÔNG PHẢI ƠN AI", [3, "không"]),
  P(4, "l6_at_island", "ĐÀY RA ĐẢO HOANG", [4, "đảo"], 1.25, 1.6, 0.5, 0.5, 0.45),
  window(5, "CHIM", "ĐÀN CHIM PHƯƠNG TÂY", "NHẢ HẠT XUỐNG CÁT", [5, "nhả"], 300),
  P(6, "l6_at_birds", "VỎ XANH RUỘT ĐỎ", [6, "vỏ"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(7, ("THẢ XUỐNG BIỂN", "QUẢ DƯA KHẮC TÊN", [7, "khắc"]), ("ĐỔI LẤY", "LƯƠNG THỰC", [7, "lương"])),
  P(8, "l6_at_float", "SỐNG NHỜ HẠT GIỐNG", [8, "hạt"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(9, "KẾT TRUYỆN", [("HỐI HẬN", "Vua cho về", [9, "hối"]), ("LÀM QUAN", "Như cũ", [9, "làm"])]),
  P(10, "l6_at_melon", "BÃI AN TIÊM · NGA SƠN", [10, "nga"], 1.25, 1.6, 0.5, 0.5, 0.45),
  close(11, "Quả dưa thành **món ngày Tết**.", 3)],
 cues=[([3, "không"], "drum", .8), ([5, "ai"], "drum", .9), ([7, "khắc"], "paper", .8)],
 sources=["Nguồn: Lĩnh Nam chích quái (bản Vũ Quỳnh, Kiều Phú hiệu đính, cuối thế kỷ 15), Tây qua truyện (Truyện dưa hấu)."],
 ai_what="quả dưa hấu trên bãi cát, đảo hoang, đàn chim và những quả dưa trôi trên biển",
 imgs=[])

# ---------------------------------------------------------------- 24 Chử Đồng Tử
D("lo6_chudongtu", "Văn", False, "vong", "darkling.mp3",
 kicker="VĂN HỌC · LĨNH NAM CHÍCH QUÁI", foot="Truyện đầm Nhất Dạ",
 title="Chử Đồng Tử: không áo mà cưới con vua",
 desc="Truyện đầm Nhất Dạ trong Lĩnh Nam chích quái: Chử Đồng Tử nghèo đến mức không có áo, vùi mình dưới cát đúng chỗ công chúa Tiên Dung quây màn tắm; hai người thành vợ chồng, một đêm thành quách mọc lên rồi bay về trời.",
 tags=["#chudongtu", "#tiendung", "#linhnamchichquai", "#damnhatda", "#truyendangian", "#vansudia", "#shorts"],
 hedge="Ghi chú: đây là truyện dân gian trong Lĩnh Nam chích quái, không phải sử liệu.",
 lines=[
  "Đây là **bức màn lụa** quây tròn bên mép nước, trên một **bãi cát** ven sông vắng.",
  "Trong **Lĩnh Nam chích quái**, truyện kể về một **chàng trai nghèo**, hai cha con chỉ có chung **một cái khố**.",
  "Cha mất, chàng nhường khố liệm cha, chịu cảnh **không có gì mặc**, ngày ngày đứng dưới nước **câu cá** đổi đồ ăn.",
  "Một lần, **con gái vua Hùng thứ ba** đi chơi thuyền, ghé bãi **Chử Xá**, sai **quây màn** trên bãi để tắm.",
  "Đúng chỗ ấy chàng trai đã **vùi mình** dưới cát trốn, **ai ngờ** nước dội trôi cát làm **lộ ra** chàng.",
  "**Vậy mà** công chúa cho là **duyên trời định**, kết làm **vợ chồng** với chàng trai nghèo không có áo.",
  "Vua giận không cho về, **thế là** vợ chồng **Chử Đồng Tử** và **Tiên Dung** cùng lập chợ buôn bán.",
  "Sau đó, chàng theo một **đạo sĩ** học đạo, được cho một **cây gậy** và một **chiếc nón**.",
  "Một đêm cắm gậy úp nón nghỉ giữa đường, nơi ấy hiện ra cả **thành quách**, **cung điện**.",
  "**Nhưng** sau đó cả thành **bay lên trời**, đất sụt xuống thành **đầm Nhất Dạ**, tức đầm một đêm.",
  "Đến nay, **đền Đa Hòa** ở **Hưng Yên** vẫn thờ **hai người** trong truyện.",
  "Cả một **kinh thành** mọc lên rồi mất sau một đêm, bắt đầu từ **bức màn lụa** quây tròn trên **bãi cát** vắng ấy."],
 scenes=lambda: [
  P(0, "l6_cd_curtain", "BÃI CHỬ XÁ", [0, "bãi"], 1.0, 1.35, 0.5, 0.5, 0.45),
  src(1, "LĨNH NAM CHÍCH QUÁI", "Nhất Dạ Trạch truyện", "Hai cha con chỉ có chung [[một cái khố]].", [1, "một"], "TRUYỆN CỔ", [1, "chàng"]),
  P(2, "l6_cd_fisher", "ĐỨNG DƯỚI NƯỚC CÂU CÁ", [2, "câu"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(3, "TIÊN DUNG", "CON GÁI VUA HÙNG", "QUÂY MÀN TRÊN BÃI", [3, "quây"], 250),
  P(4, "l6_cd_boat", "NƯỚC DỘI TRÔI CÁT", [4, "lộ"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(5, "DUYÊN", "緣", "DUYÊN TRỜI ĐỊNH", [5, "duyên"]),
  P(6, "l6_cd_den", "CHỬ ĐỒNG TỬ · TIÊN DUNG", [6, "chử"], 1.0, 1.35, 0.5, 0.5, 0.45),
  split(7, ("ĐẠO SĨ CHO", "CÂY GẬY", [7, "gậy"]), ("VÀ", "CHIẾC NÓN", [7, "nón"])),
  P(8, "l6_cd_city", "THÀNH QUÁCH HIỆN RA", [8, "thành"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(9, "NHẤT DẠ", "ĐẦM NHẤT DẠ", "ĐẦM MỘT ĐÊM", [9, "đầm", 2], 250),
  P(10, "l6_cd_den", "ĐỀN THỜ · PHỎNG DỰNG", [10, "đa"], 1.25, 1.6, 0.5, 0.5, 0.45),
  close(11, "Mọc lên rồi mất **sau một đêm**.", 3)],
 cues=[([4, "ai"], "drum", .8), ([8, "thành"], "drum", .9), ([9, "bay"], "paper", .8)],
 sources=["Nguồn: Lĩnh Nam chích quái, Nhất Dạ Trạch truyện (Truyện đầm Nhất Dạ: Chử Đồng Tử, Tiên Dung, bãi Chử Xá, gậy và nón, thành quách hiện ra và bay về trời)."],
 ai_what="bức màn trên bãi cát, chàng trai câu cá, thuyền công chúa, thành quách trong đêm và ngôi đền",
 imgs=["l6_cd_den"])

# ---------------------------------------------------------------- 25 Trầu cau
D("lo6_traucau", "Văn", True, "vong", "ishikari_lore.mp3",
 kicker="VĂN HỌC · LĨNH NAM CHÍCH QUÁI", foot="Truyện cau và trầu",
 title="Vì sao cưới hỏi phải có trầu cau?",
 desc="Truyện cau và trầu trong Lĩnh Nam chích quái: hai anh em họ Cao và người vợ lạc nhau vì một lần nhầm, hóa thành tảng đá vôi, cây cau, dây trầu; nhai cùng nhau mới ra màu đỏ, từ đó cưới hỏi phải có trầu cau.",
 tags=["#traucau", "#sutichtraucau", "#linhnamchichquai", "#cuoihoi", "#truyendangian", "#vansudia", "#shorts"],
 hedge="Ghi chú: đây là truyện dân gian trong Lĩnh Nam chích quái, không phải sử liệu.",
 lines=[
  "Đây là **miếng trầu** cánh phượng, **quả cau** bổ đôi, **cục vôi** trắng trên khay sơn son.",
  "Trong **Lĩnh Nam chích quái**, truyện kể thời **vua Hùng** có **hai** anh em nhà họ Cao.",
  "Họ giống nhau **như đúc** và thương nhau, **rồi** người anh lấy vợ là con gái nhà **họ Lưu**.",
  "**Nhưng** từ đó người anh ít gần em hơn, **ai ngờ** có lần trong bóng tối, người vợ **nhầm** em là chồng.",
  "Người anh **sinh nghi**, càng lạnh nhạt, **thế là** người em buồn bỏ đi, đến bờ sông không qua được.",
  "Người em ngồi **khóc mà chết**, hóa thành một **tảng đá vôi**.",
  "Người anh đi tìm em, đến chỗ ấy thì **tựa đá** mà chết, hóa thành **cây cau** mọc bên tảng đá.",
  "Người vợ đi tìm chồng, cũng chết ở đó, hóa thành **dây trầu** quấn quanh **cây cau**.",
  "**Vua Hùng** đi qua nghe chuyện, sai lấy lá trầu, quả cau nhai cùng **vôi tảng đá**, thấy ra **màu đỏ thắm**.",
  "**Ba** người lạc nhau vì **một** lần nhầm, **vậy mà** chỉ khi hợp lại thành miếng trầu mới ra màu đỏ.",
  "Truyện kể **từ đó** có **tục ăn trầu**, và cưới hỏi phải có **trầu cau**.",
  "Trên khay gỗ **sơn son** kia, **miếng trầu** têm cánh phượng, quả cau bổ đôi và **cục vôi** trắng lại ở bên nhau."],
 scenes=lambda: [
  hook(0, "LĨNH NAM CHÍCH QUÁI", "TRẦU CAU", "VÌ SAO?", [0, "cau"], "l6_tc_quid", "50% 50%"),
  src(1, "LĨNH NAM CHÍCH QUÁI", "Tân Lang truyện", "Thời vua Hùng, [[hai anh em]] nhà họ Cao.", [1, "hai"], "TRUYỆN CỔ", [1, "truyện"]),
  P(2, "l6_tc_brothers", "GIỐNG NHAU NHƯ ĐÚC", [2, "đúc"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(3, "NHẦM", "誤", "TRONG BÓNG TỐI", [3, "nhầm"]),
  P(4, "l6_tc_rock", "BỜ SÔNG KHÔNG QUA ĐƯỢC", [4, "sông"], 1.0, 1.4, 0.5, 0.5, 0.45),
  lst(5, "BA NGƯỜI HÓA THÀNH", [("NGƯỜI EM · ĐÁ VÔI", [5, "đá"]), ("NGƯỜI ANH · CÂY CAU", [6, "cau"]), ("NGƯỜI VỢ · DÂY TRẦU", [7, "trầu"])]),
  P(6, "l6_tc_rock", "CÂY CAU BÊN TẢNG ĐÁ", [6, "tựa"], 1.25, 1.6, 0.5, 0.5, 0.45),
  window(7, "TRẦU", "DÂY TRẦU", "QUẤN QUANH CÂY CAU", [7, "quấn"], 300),
  P(8, "l6_tc_quid", "MÀU ĐỎ THẮM", [8, "đỏ"], 1.25, 1.6, 0.5, 0.5, 0.45),
  split(9, ("LẠC NHAU", "MỘT LẦN NHẦM", [9, "lạc"]), ("HỢP LẠI", "MỚI RA MÀU ĐỎ", [9, "hợp"])),
  P(10, "l6_tc_wedding", "CƯỚI HỎI PHẢI CÓ TRẦU CAU", [10, "cưới"], 1.0, 1.4, 0.5, 0.5, 0.45),
  close(11, "Trầu, cau và vôi **lại ở bên nhau**.", 4)],
 cues=[([3, "nhầm"], "drum", .8), ([8, "đỏ"], "drum", .9), ([10, "cưới"], "paper", .8)],
 sources=["Nguồn: Lĩnh Nam chích quái, Tân Lang truyện (Truyện cau và trầu: anh em họ Cao, người vợ họ Lưu, đá vôi, cây cau, dây trầu; tục ăn trầu)."],
 ai_what="khay trầu cau, hai anh em, tảng đá bên sông và mâm lễ cưới",
 imgs=[])

# ---------------------------------------------------------------- 26 Sơn Tinh Thủy Tinh
D("lo6_sontinh", "Văn", False, "khac", "mystic_force.mp3",
 kicker="VĂN HỌC · TRUYỆN TẢN VIÊN", foot="Sơn Tinh · Thủy Tinh",
 title="Sơn Tinh thắng vì mạnh hay vì đến sớm?",
 desc="Truyện Sơn Tinh, Thủy Tinh: vua Hùng hứa gả Mỵ Nương cho ai đem sính lễ đến trước; Sơn Tinh đến sớm hơn và thắng, Thủy Tinh thua nhưng năm nào cũng dâng nước đánh lại, người xưa dùng truyện để giải thích mùa lũ sông Hồng.",
 tags=["#sontinhthuytinh", "#tanvien", "#bavi", "#linhnamchichquai", "#truyendangian", "#vansudia", "#shorts"],
 hedge="Ghi chú: đây là truyện dân gian (Lĩnh Nam chích quái, Truyện Tản Viên); lễ vật voi chín ngà, gà chín cựa, ngựa chín hồng mao theo bản kể quen thuộc trong sách giáo khoa.",
 lines=[
  "Dưới **núi Ba Vì** trong mây, **nước lũ đỏ phù sa** đang đánh lại một **cuộc thua**.",
  "**Truyện Tản Viên** kể ngày **Vua Hùng thứ mười tám** kén chồng cho con gái là **Mỵ Nương**.",
  "Có **hai người** đến cầu hôn: **chúa vùng núi Tản Viên** và **chúa vùng nước**.",
  "Nhà vua hẹn sang ngày mai, ai mang **sính lễ** đến **trước** sẽ được cưới **Mỵ Nương**.",
  "Theo **bản kể quen thuộc**, lễ vật phải đem tới gồm **voi chín ngà, gà chín cựa, ngựa chín hồng mao**.",
  "**Rồi** chúa vùng núi là **Sơn Tinh** đến trước, rước **Mỵ Nương** về núi.",
  "Còn chúa vùng nước là **Thủy Tinh** đến sau, **thế là** nổi giận, **dâng nước đánh**.",
  "Đáp lại, **Sơn Tinh** bốc đồi dời núi chặn nước, **nước dâng bao nhiêu** thì **núi cao bấy nhiêu**.",
  "**Vậy mà** nhìn kỹ trong truyện, người thắng không phải người **mạnh hơn**, mà chỉ là người **đến sớm hơn**.",
  "Cuối cùng **Thủy Tinh** thua phải rút đi, **nhưng** đến giờ cuộc thua ấy vẫn **đánh lại** mỗi mùa nước.",
  "Chính bằng truyện kể này, **người xưa** giải thích **mùa lũ hằng năm** của dòng **sông Hồng**.",
  "Một người thắng chỉ vì **đến sớm hơn**, còn người thua thì **năm nào cũng dâng nước đánh lại**."],
 scenes=lambda: [
  P(0, "l6_st_flood", "NÚI TẢN VIÊN · MÙA LŨ", [0, "cuộc"], 1.0, 1.35, 0.5, 0.5, 0.45),
  src(1, "TRUYỆN TẢN VIÊN", "Lĩnh Nam chích quái", "Vua Hùng kén chồng cho [[Mỵ Nương]].", [1, "mỵ"], "TRUYỆN CỔ", [1, "kén"]),
  P(2, "l6_st_bavi", "NÚI BA VÌ HÔM NAY", [2, "núi"], 1.0, 1.4, 0.5, 0.5, 0.45),
  window(3, "TRƯỚC", "AI ĐẾN TRƯỚC", "ĐƯỢC CƯỚI MỴ NƯƠNG", [3, "trước"], 300),
  P(4, "l6_st_gifts", "BẢN KỂ QUEN THUỘC · SÍNH LỄ", [4, "voi"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(5, ("ĐẾN TRƯỚC", "SƠN TINH", [5, "sơn"]), ("ĐẾN SAU", "THỦY TINH", [6, "thủy"])),
  P(6, "l6_st_battle", "DÂNG NƯỚC ĐÁNH", [6, "dâng"], 1.0, 1.4, 0.5, 0.5, 0.45),
  quote(7, "Nước dâng bao nhiêu, núi cao bấy nhiêu.", "TRUYỆN SƠN TINH, THỦY TINH"),
  P(8, "l6_st_battle", "MẠNH HƠN HAY SỚM HƠN?", [8, "sớm"], 1.25, 1.6, 0.5, 0.5, 0.45),
  stamp(9, "THUA", "水", "NĂM NÀO CŨNG ĐÁNH LẠI", [9, "đánh"]),
  P(10, "l6_st_flood", "MÙA LŨ SÔNG HỒNG", [10, "lũ"], 1.25, 1.6, 0.5, 0.5, 0.45),
  close(11, "Người thua **năm nào cũng đánh lại**.", 4)],
 cues=[([3, "trước"], "paper", .8), ([6, "dâng"], "drum", .9), ([9, "nhưng"], "drum", .8)],
 sources=["Nguồn: Lĩnh Nam chích quái, Truyện Tản Viên (Sơn Tinh, Thủy Tinh, vua Hùng kén rể cho Mỵ Nương); bản kể Sơn Tinh, Thủy Tinh trong sách Ngữ văn (lễ vật voi chín ngà, gà chín cựa, ngựa chín hồng mao)."],
 ai_what="núi Tản Viên mùa lũ, cảnh hai thần giao chiến và sính lễ",
 imgs=["l6_st_bavi"])

# ---------------------------------------------------------------- 27 Mãn Giác
D("lo6_mangiac", "Văn", True, "vong", "lightless_dawn.mp3",
 kicker="VĂN HỌC · THƠ THIỀN ĐỜI LÝ", foot="Cáo tật thị chúng · đời Lý",
 title="Sắp mất, sao thiền sư nhắc cành mai?",
 desc="Năm 1096 Thiền sư Mãn Giác lâm bệnh, đọc bài kệ Cáo tật thị chúng cho học trò; lời cuối không nói về cái chết mà nói: Đừng tưởng xuân tàn hoa rụng hết, đêm qua sân trước một cành mai.",
 tags=["#mangiac", "#caotatthichung", "#thothien", "#nhaly", "#nguvan", "#vansudia", "#shorts"],
 hedge="Ghi chú: bản dịch thơ dùng trong lời đọc là bản Ngô Tất Tố.",
 lines=[
  "**Đây là** **cành mai trắng** nở rạng sáng nơi sân chùa vắng, cánh hoa rụng dưới thềm.",
  "Hình ảnh ấy đi ra từ **lời cuối** của một **vị thiền sư đời Lý**.",
  "Sách **Thiền uyển tập anh** chép, ông được **vua Lý Nhân Tông** kính trọng.",
  "**Rồi** năm **một nghìn không trăm chín mươi sáu**, khi lâm bệnh sắp mất, ông đọc một bài kệ cho học trò.",
  "Bài kệ mang tên **Cáo tật thị chúng**, nghĩa là **có bệnh bảo mọi người**.",
  "Bản dịch quen thuộc của **Ngô Tất Tố** mở đầu: **xuân đi trăm hoa rụng**, xuân đến trăm hoa cười.",
  "Hai câu kế tiếp lại viết: **trước mắt việc đi mãi**, **trên đầu già đến rồi**.",
  "**Nhưng** lời sau cùng của người sắp mất lại **không nói về cái chết**.",
  "**Ai ngờ**, hai câu cuối lại nhắc: **đừng tưởng xuân tàn hoa rụng hết**, **đêm qua sân trước một cành mai**.",
  "Nguyên văn hai câu ấy là **Mạc vị xuân tàn hoa lạc tận**, **đình tiền tạc dạ nhất chi mai**.",
  "Người đọc bài kệ là **Thiền sư Mãn Giác**, và bài thơ được học trong **chương trình Ngữ văn**.",
  "Cánh hoa vẫn rụng dưới thềm sân chùa vắng, **vậy mà** **cành mai trắng** rạng sáng ấy vẫn nở."],
 scenes=lambda: [
  hook(0, "THƠ THIỀN ĐỜI LÝ", "LỜI CUỐI", "CÀNH MAI", [0, "mai"], "l6_mg_plum", "50% 45%"),
  window(1, "LỜI CUỐI", "VỊ THIỀN SƯ", "ĐỜI LÝ", [1, "thiền"], 260),
  P(2, "l6_mg_monk", "ĐƯỢC VUA LÝ NHÂN TÔNG KÍNH TRỌNG", [2, "nhân"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(3, "THIỀN UYỂN TẬP ANH", [("1096", "Lâm bệnh", [3, "lâm"]), ("BÀI KỆ", "Đọc cho học trò", [3, "kệ"])]),
  P(4, "l6_mg_monk", "CÁO TẬT THỊ CHÚNG", [4, "cáo"], 1.25, 1.6, 0.5, 0.5, 0.45),
  quote(5, "Xuân đi trăm hoa rụng, xuân đến trăm hoa cười.", "BẢN DỊCH NGÔ TẤT TỐ"),
  P(6, "l6_mg_spring", "TRÊN ĐẦU GIÀ ĐẾN RỒI", [6, "già"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(7, "KHÔNG", "死", "KHÔNG NÓI VỀ CÁI CHẾT", [7, "không"]),
  P(8, "l6_mg_plum", "ĐÊM QUA SÂN TRƯỚC MỘT CÀNH MAI", [8, "cành"], 1.25, 1.6, 0.5, 0.45, 0.4),
  src(9, "NGUYÊN VĂN", "Hai câu cuối", "[[Đình tiền tạc dạ nhất chi mai]].", [9, "đình"], "MÃN GIÁC", [9, "mạc"]),
  P(10, "l6_mg_spring", "THIỀN SƯ MÃN GIÁC", [10, "mãn"], 1.25, 1.6, 0.5, 0.5, 0.45),
  close(11, "Cành mai trắng **vẫn nở**.", 2)],
 cues=[([7, "nhưng"], "drum", .8), ([8, "ai"], "drum", .9), ([9, "mạc"], "paper", .8)],
 sources=["Nguồn: Thiền uyển tập anh (Thiền sư Mãn Giác, 1052–1096, bài kệ Cáo tật thị chúng); bản dịch thơ của Ngô Tất Tố."],
 ai_what="cành mai trong sân chùa, vị thiền sư lâm bệnh và khu vườn mùa xuân",
 imgs=[])

# ---------------------------------------------------------------- 28 Chữ quốc ngữ
D("lo6_quocngu", "Văn", False, "khac", "ishikari_lore.mp3",
 kicker="VĂN HỌC · CHỮ VIẾT", foot="Chữ quốc ngữ · Roma 1651",
 title="Chữ quốc ngữ sao lại in lần đầu ở Roma?",
 desc="Năm 1651 ở Roma, Alexandre de Rhodes cho in Từ điển Việt – Bồ Đào Nha – Latinh và Phép giảng tám ngày, những sách in chữ quốc ngữ đầu tiên còn lại; nhưng cách viết ấy là công sức của cả một chuỗi giáo sĩ và người Việt trước đó.",
 tags=["#chuquocngu", "#alexandrederhodes", "#tudienvietbola", "#chuviet", "#vanhoc", "#vansudia", "#shorts"],
 hedge="",
 lines=[
  "**Chữ ta viết hôm nay** lại in lần đầu trong cuốn **từ điển cổ** ngả vàng kia.",
  "Trên trang bìa toàn **chữ Latinh** ấy là cuốn **Từ điển Việt – Bồ Đào Nha – Latinh**.",
  "Sách in năm **một nghìn sáu trăm năm mươi mốt** ở **Roma**, cùng cuốn **Phép giảng tám ngày**.",
  "Hai cuốn ấy là những **sách in đầu tiên** bằng **chữ quốc ngữ** còn lại, in ở nơi xa chừng **mười nghìn cây số**.",
  "**Nhưng** thời đó, thứ chữ này chỉ dùng trong một **nhóm nhỏ**, còn người Việt vẫn viết **chữ Hán, chữ Nôm**.",
  "Chữ quốc ngữ thời đầu còn **khác bây giờ** nhiều, vì nhiều **cách ghi âm cũ** về sau đã bỏ.",
  "Người cho in hai cuốn sách ấy là **Alexandre de Rhodes**, cái tên thường gắn với **chữ quốc ngữ**.",
  "**Vậy mà** hóa ra, ông chỉ là người đi sau trong cả một **chuỗi người**.",
  "Năm **một nghìn sáu trăm mười bảy**, giáo sĩ **Francisco de Pina** đến **Đàng Trong**, rồi ghi tiếng Việt bằng chữ Latinh.",
  "Còn có công của **nhiều giáo sĩ** khác làm trước đó.",
  "Cuốn từ điển ấy không chỉ dựa vào **họ**, mà còn nhờ **những người Việt** đã giúp đỡ.",
  "**Một cái tên** gắn với lần in đầu ở **Roma**, còn cả một **chuỗi người** góp vào chữ ta viết hôm nay."],
 scenes=lambda: [
  P(0, "l6_qn_dict", "TỪ ĐIỂN VIỆT – BỒ – LA · 1651", [0, "từ"], 1.0, 1.35, 0.5, 0.35, 0.3),
  window(1, "LATINH", "TỪ ĐIỂN", "VIỆT – BỒ ĐÀO NHA – LATINH", [1, "từ"], 230),
  P(2, "l6_qn_print", "ROMA · 1651", [2, "roma"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(3, "SÁCH IN ĐẦU TIÊN", [("1651", "Từ điển", [3, "sách"]), ("1651", "Phép giảng tám ngày", [2, "phép"])]),
  P(4, "l6_qn_desk", "CHỮ HÁN · CHỮ NÔM VẪN DÙNG", [4, "hán"], 1.0, 1.4, 0.5, 0.5, 0.45),
  split(5, ("THỜI ĐẦU", "CÁCH GHI CŨ", [5, "cách"]), ("VỀ SAU", "ĐÃ BỎ", [5, "bỏ"])),
  P(6, "l6_qn_rhodes", "ALEXANDRE DE RHODES", [6, "alexandre"], 1.0, 1.35, 0.5, 0.4, 0.35),
  stamp(7, "CHUỖI", "鏈", "NGƯỜI ĐI SAU", [7, "chuỗi"]),
  P(8, "l6_qn_desk", "1617 · FRANCISCO DE PINA", [8, "francisco"], 1.25, 1.6, 0.5, 0.5, 0.45),
  window(9, "NHIỀU NGƯỜI", "CÁC GIÁO SĨ", "LÀM TRƯỚC ĐÓ", [9, "nhiều"], 200),
  P(10, "l6_qn_dict", "NHỜ NHỮNG NGƯỜI VIỆT GIÚP ĐỠ", [10, "việt"], 1.25, 1.6, 0.5, 0.5, 0.45),
  close(11, "Cả một **chuỗi người** góp vào chữ ta viết.", 3)],
 cues=[([2, "roma"], "paper", .8), ([7, "vậy"], "drum", .9), ([8, "francisco"], "drum", .8)],
 sources=["Nguồn: Wikipedia tiếng Việt, mục Chữ Quốc ngữ và Từ điển Việt–Bồ–La (Dictionarium Annamiticum Lusitanum et Latinum, Roma 1651; Phép giảng tám ngày; công của Francisco de Pina, Gaspar do Amaral, Antonio Barbosa và người Việt)."],
 ai_what="xưởng in ở Roma và cảnh giáo sĩ cùng người Việt ghi chép",
 imgs=["l6_qn_dict", "l6_qn_rhodes"])

ORDER = list(J)


# ---------------------------------------------------------------- dựng spec
def credits():
    p = L6 / "img" / "credits.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _norm(s):
    return re.sub(r"[^\w]", "", s.replace("**", "").lower(), flags=re.UNICODE)


def check_anchors(i, lines, node, path="scene"):
    """Soát tĩnh mốc [câu, "từ", lần] như studio.resolve (không cần TTS): thiếu từ -> lỗi ngay."""
    errs = []
    if isinstance(node, dict):
        for k, v in node.items():
            errs += check_anchors(i, lines, v, f"{path}.{k}")
    elif isinstance(node, list):
        if len(node) in (2, 3) and isinstance(node[0], int) and not isinstance(node[0], bool) and isinstance(node[1], str):
            ln, w, *n = node
            if not 0 <= ln < len(lines):
                return [f"{i} {path}: câu {ln} ngoài phạm vi"]
            want = n[0] if n else 1
            hits = sum(1 for t in lines[ln].split() if _norm(t).startswith(_norm(w)))
            if hits < want:
                errs.append(f"{i} {path}: không thấy '{w}' (lần {want}) trong câu {ln}: {lines[ln]}")
        else:
            for k, v in enumerate(node):
                errs += check_anchors(i, lines, v, f"{path}[{k}]")
    return errs


def fit_window(s):
    """Chữ lớn của window phải lọt khung 1080: ước bề rộng ~0.62·cỡ chữ mỗi ký tự Latin, ~1.0 mỗi chữ Hán.
    Dấu triện của stamp: chữ dài thì dời sang trái cho khỏi tràn mép phải (lo6_aodai "ĐỔI Y PHỤC CẢ XỨ" bị cắt, 16/12)."""
    if s.get("device") == "stamp":
        for p in s.get("stamps") or []:
            p["x"] = min(p.get("x", 520), RT._stamp_x(p.get("text", "")))
    if s.get("device") == "window" and s.get("word"):
        w = s["word"]
        units = sum(1.0 if ord(c) > 0x2E80 else 0.62 for c in w)
        s["size"] = min(s.get("size", 300), int(940 / max(units, 1)))
    return s


def make(i, d, cred):
    scenes = [fit_window(s) for s in d["scenes"]()]
    imgs = sorted({s["img"].rsplit("/", 1)[-1][:-4] for s in scenes if s.get("img")})
    ai_imgs = [k for k in imgs if (cred.get(k) or {}).get("ai", k not in cred)]
    srcs = list(d["sources"])
    if d.get("hedge"):
        srcs.append(d["hedge"])
    if ai_imgs:
        srcs.append(AI_NOTE.format(d["ai_what"]))
    srcs += ["Ảnh: " + cred[k]["credit"].replace("\n", " ") for k in imgs if cred.get(k, {}).get("credit")]
    srcs.append(f"Nhạc: {BGM_NAME[d['bgm']]} — Kevin MacLeod (incompetech.com), CC BY 4.0.")
    spec = {"channel": "vsd", "tts": True, "tail": 0.8, "loop": True, "capGroup": 3,
            "audio": {"pool": "vsd", "bgm": d["bgm"], "cues": [{"at": a, "sfx": s, "gain": g} for a, s, g in d["cues"]]},
            "out": f"output/cl_staging/vsd/out/{i}.mp4", "id": i, "lane": LANE[d["mang"]],
            "theme": "son-mai" if d["card"] else "dossier",
            "kicker": d["kicker"], "foot": d["foot"], "cine": "v3", "ai_realistic": bool(ai_imgs),
            "lines": d["lines"], "scenes": scenes}
    if not d["card"]:
        spec["hook_card"] = False
    spec["packaging"] = {"title": d["title"], "description_first_line": d["desc"], "hashtags": d["tags"], "sources": srcs,
                         "ab": "VSD-6-card" if d["card"] else "VSD-6-nocard",
                         "experiment": "ket-vong" if d["ket"] == "vong" else "ket-khac",
                         "mang": d["mang"], "lot": "VSD-6 (agy 2 bản, Lead chọn; gói cảm hứng 15–16/12)"}
    return spec


def rotate_all(specs):
    """specs: {id: spec} theo thứ tự đăng (J). Xoay từng bài với 6 bài trước làm 'gần nhất' (mới nhất trước). Tất định."""
    done = []
    for i, sp in specs.items():
        recent = list(reversed(done))[:RT.WINDOW]
        kh = RT.pick_cach_ke(i, recent, key="khuon")
        lk = RT.pick_look(i, recent)          # bộ SFX, kiểu máy quay ảnh, bộ chuyển cảnh
        full = {"theme": sp["theme"], "bgm": sp["audio"]["bgm"], **{k: lk[k] for k in RT.LOOK_KEYS[2:]}}
        scenes, rec = RT.gate(sp["scenes"], i, recent, kh["prefer"], {}, no_card=sp.get("hook_card") is False, look=full)
        scenes, sp["audio"]["cues"] = RT.apply_look(scenes, sp["audio"]["cues"], lk)
        sp["scenes"] = [fit_window(s) for s in scenes]
        sp["look_rotation"] = {"khuon": {"id": kh["id"], "name": kh["name"], "why": kh["why"]},
                               "theme": sp["theme"], "bgm": sp["audio"]["bgm"], **lk, "devices": rec}
        done.append(sp)
    return specs


def source_md(i, d, sp):
    pk = sp["packaging"]
    out = [f"# Nguồn {i}", "", f"Tiêu đề: {pk['title']}", f"Mảng: {pk['mang']} · lane {sp['lane']}",
           f"Nhánh A/B: {pk['ab']} · Thí nghiệm kết: {pk['experiment']}", "Giờ đăng: Oracle tự chọn khung trống (không ghim).", "",
           "## Nguồn và ghi công (đưa vào mô tả, không in lên hình)", ""]
    out += [f"- {s}" for s in pk["sources"]]
    out += ["", f"## Lời đọc (agy viết 2 bản, Lead chọn + sửa tối thiểu; bản thô ở agy/{i}.md)", ""]
    out += [f"{n}. {l}" for n, l in enumerate(d["lines"])]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    out = L6 / "specs"; out.mkdir(parents=True, exist_ok=True)
    (L6 / "sources").mkdir(parents=True, exist_ok=True)
    rot = "--no-rotate" not in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    cred, bad = credits(), []
    built = {i: make(i, d, cred) for i, d in J.items()}
    if rot:
        rotate_all(built)
    for i, d in J.items():
        if only and i not in only:
            continue
        sp = built[i]
        errs = check_anchors(i, d["lines"], sp["scenes"]) + check_anchors(i, d["lines"], sp["audio"]["cues"], "cues")
        if len(sp["scenes"]) != len(d["lines"]) or [s["line"] for s in sp["scenes"]] != list(range(len(d["lines"]))):
            errs.append(f"{i}: cảnh phải 1-1 với câu ({len(sp['scenes'])} cảnh / {len(d['lines'])} câu)")
        missing = [s["img"] for s in sp["scenes"] if s.get("img") and not (ROOT / s["img"]).exists()]
        if missing:
            errs.append(f"{i}: thiếu ảnh {sorted(set(missing))}")
        bad += errs
        (out / f"{i}.json").write_text(json.dumps(sp, ensure_ascii=False, indent=2), encoding="utf-8")
        (L6 / "sources" / f"{i}.md").write_text(source_md(i, d, sp), encoding="utf-8")
        print("spec", i, sp["lane"], len(d["lines"]), sp["packaging"]["ab"], sp["packaging"]["experiment"], len(sp["packaging"]["title"]))
    for e in bad:
        print("LỖI", e)
    sys.exit(1 if bad else 0)

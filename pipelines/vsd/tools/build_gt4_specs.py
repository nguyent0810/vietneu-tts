"""Dựng 6 spec Short VSD giai thoại lô 4 (gt4_*, đăng 14–24/01/2027) -> output/cl_staging/vsd/gt/specs/.

Dùng lại helper của build_gt_specs.py (không đổi 6 spec cũ). Thêm so với lô 3:
- A/B thẻ chữ khung 0: 3 card + 3 nocard (như VSD-3), nhãn "VSD-4-card|nocard".
- TN6 "leo thang" (#772 T5): 3 bài, "bạn" từ câu 2, cú lật ở 70–80%, rào đón xuống mô tả.
  Phối: TN6 = {quoctoan (card), trungtruc (nocard), thudo (card)} -> không trùng nhóm A/B.
- Lời 12–14 câu (agy viết 2 bản, Lead chọn, bản thô: output/cl_staging/vsd/gt/agy_raw_gt4_variants.md).
Chạy từ gốc repo: .venv/bin/python pipelines/vsd/tools/build_gt4_specs.py [id ...]
"""
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("build_gt_specs", Path(__file__).with_name("build_gt_specs.py"))
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)
ROOT, P, pan, ts, src, stamp, split, close, hook = G.ROOT, G.P, G.pan, G.ts, G.src, G.stamp, G.split, G.close, G.hook
GT = ROOT / "output/cl_staging/vsd/gt"


def window(line, word, lab, sub, sub_at, size=None):
    d = {"device": "window", "line": line, "word": word, "fill": "solid", "lab": lab, "sub": sub, "subAt": sub_at, "ghost": ""}
    if size:
        d["size"] = size
    return d


def lst(line, title, items):
    return {"device": "list_build", "line": line, "title": title, "items": [{"text": t, "at": a} for t, a in items], "ghost": ""}


def quote(line, text, source):
    return {"device": "quote", "line": line, "text": text, "source": source, "mode": "rise", "ghost": ""}


def ring(line, label, value, suffix, at, note, note_at):
    return {"device": "count_ring", "line": line, "label": label, "value": value, "from": 0, "suffix": suffix, "at": at,
            "note": note, "noteAt": note_at, "ghost": ""}


AI_NOTE = "Hình ảnh {} là phỏng dựng bằng AI, không phải hiện vật hay cảnh thật."
J = {}

# ---------------------------------------------------------------- 1 Trần Quốc Toản (CARD + TN6)
J["gt4_quoctoan"] = dict(
 slot="2027-01-14", ab="VSD-4-card", tn6=True, theme="son-mai", bgm="mystic_force.mp3", ai=True,
 kicker="GIAI THOẠI · NHÀ TRẦN", foot="Hoài Văn Hầu · Trần Quốc Toản",
 title="Trần Quốc Toản: Bóp nát cam rồi ra trận",
 desc="Năm 1282 Trần Quốc Toản mới mười lăm, mười sáu tuổi nên không được dự bàn ở Bình Than; sử chép ông bóp nát quả cam, về dựng cờ Phá cường địch, báo hoàng ân, rồi năm 1285 đánh ở Hàm Tử, Chương Dương.",
 tags=["#tranquoctoan", "#nhatran", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: tuổi 15–16, chi tiết bóp nát quả cam và con số hơn nghìn gia nô theo Khâm định Việt sử thông giám cương mục và Việt Nam sử lược; sử không ghi rõ năm mất (phim, truyện thường cho là 1285 nhưng chính sử không chép).",
 lines=[
  "Bị gạt khỏi hội nghị lớn vì còn nhỏ, **Trần Quốc Toản** lại góp công lấy lại cả kinh thành **Thăng Long**.",
  "**Bạn** thử đặt mình vào cảnh một thiếu niên bị gạt ra ngoài khi đất nước sắp có biến lớn.",
  "Năm một nghìn hai trăm tám mươi hai, vua Trần Nhân Tông họp vương hầu tại **Bình Than** bàn việc chống **quân Nguyên**.",
  "Hoài Văn Hầu Trần Quốc Toản khi ấy mới khoảng mười lăm, mười sáu tuổi nên **không được dự bàn**.",
  "Sử chép ông **căm tức** đến mức tay cầm quả cam mà **bóp nát** lúc nào không biết.",
  "**Bạn** đừng nghĩ cơn tức ấy chỉ dừng lại ở quả cam trên tay.",
  "Về nhà, ông gọi hơn **một nghìn** gia nô và người thân thuộc, tự sắm đủ **khí giới**.",
  "Ông viết sáu chữ **Phá cường địch, báo hoàng ân** lên lá cờ, tức là phá giặc mạnh, báo ơn vua.",
  "Rồi chàng thiếu niên ấy tự dẫn đạo quân của mình xông ra **đánh giặc**, đánh tới đâu giặc cũng phải **lùi**.",
  "Nhưng bước ngoặt lớn nhất mà **bạn** sắp thấy còn ở năm một nghìn hai trăm tám mươi lăm.",
  "Ông làm **phó tướng** cùng Trần Nhật Duật đánh quân Toa Đô tại **bến Hàm Tử**.",
  "Tiếp đó, ông cùng Trần Quang Khải và Phạm Ngũ Lão đánh ở **bến Chương Dương**, góp phần lấy lại **Thăng Long**.",
  "Sử không ghi rõ năm ông mất, nhưng Toàn thư chép vua rất thương tiếc, tự làm **văn tế** và truy phong **tước vương**.",
  "Từ cậu bé không được vào họp, **Trần Quốc Toản** đã khắc tên mình vào chiến thắng **Thăng Long**, bạn nghĩ sao về khí phách này?"],
 scenes=[
  hook(0, "HỘI NGHỊ BÌNH THAN · 1282", "BỊ GẠT RA", "VÌ CÒN NHỎ", [0, "nhỏ"], "ai_qt_orange", "50% 55%"),
  P(1, "ai_qt_binhthan", "BÌNH THAN · HỘI VƯƠNG HẦU", [1, "thiếu"], 1.0, 1.45, 0.5, 0.45, 0.4),
  ts(2, "HỘI NGHỊ BÌNH THAN", [("1282", "Vua Trần Nhân Tông họp vương hầu", [2, "năm"]), ("QUÂN NGUYÊN", "Bàn kế chống giặc", [2, "bàn"])]),
  stamp(3, "NHỎ", "幼", "KHÔNG ĐƯỢC DỰ BÀN", [3, "không"]),
  src(4, "TÓM Ý · VIỆT SỬ THÔNG GIÁM CƯƠNG MỤC", "Hội nghị Bình Than, 1282", "Tay cầm quả cam [[bóp nát]] lúc nào không biết.", [4, "bóp"], "CĂM TỨC", [4, "căm"]),
  P(5, "ai_qt_orange", "", [5, "quả"], 1.0, 1.6, 0.5, 0.5, 0.55),
  ring(6, "GIA NÔ · THÂN THUỘC", 1000, "NGƯỜI", [6, "nghìn"], "TỰ SẮM KHÍ GIỚI", [6, "khí"]),
  P(7, "ai_qt_flag", "PHÁ CƯỜNG ĐỊCH · BÁO HOÀNG ÂN", [7, "báo"], 1.0, 1.4, 0.5, 0.45, 0.4),
  lst(8, "ĐẠO QUÂN TỰ LẬP", [("TỰ DẪN QUÂN", [8, "tự"]), ("XÔNG RA ĐÁNH GIẶC", [8, "xông"]), ("GIẶC PHẢI LÙI", [8, "lùi"])]),
  window(9, "1285", "BƯỚC NGOẶT", "KHÁNG CHIẾN LẦN HAI", [9, "tám"]),
  split(10, ("PHÓ TƯỚNG", "QUỐC TOẢN", [10, "phó"]), ("BẾN HÀM TỬ", "ĐÁNH TOA ĐÔ", [10, "hàm"])),
  P(11, "ai_qt_chuongduong", "BẾN CHƯƠNG DƯƠNG · 1285", [11, "thăng"], 1.0, 1.5, 0.5, 0.5, 0.45),
  src(12, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Khi Hoài Văn Hầu mất", "Vua tự làm [[văn tế]], truy phong tước vương.", [12, "văn"], "TƯỚC VƯƠNG", [12, "truy"]),
  close(13, "Bạn nghĩ sao về **khí phách** này?", 2)],
 cues=[([0, "nhỏ"], "drum", .8), ([4, "bóp"], "paper", .8), ([11, "chương"], "drum", .9)],
 sources=["Nguồn: Khâm định Việt sử thông giám cương mục và Đại Việt sử ký toàn thư (hội nghị Bình Than 1282; Hoài Văn Hầu còn nhỏ không được dự bàn, bóp nát quả cam, hơn nghìn gia nô, cờ Phá cường địch báo hoàng ân; khi mất được vua làm văn tế, truy phong tước vương); Việt Nam sử lược của Trần Trọng Kim (trận Hàm Tử và Chương Dương năm 1285); Wikipedia tiếng Việt, mục Trần Quốc Toản."],
 ai_what="quả cam, bến Bình Than, lá cờ và trận thuyền trên sông",
 imgs=[])

# ---------------------------------------------------------------- 2 Nguyễn Công Trứ (NOCARD)
J["gt4_congtru"] = dict(
 slot="2027-01-16", ab="VSD-4-nocard", tn6=False, theme="dossier", bgm="asian_drums.mp3", ai=True,
 kicker="GIAI THOẠI · NHÀ NGUYỄN", foot="Nguyễn Công Trứ · Hi Văn",
 title="Nguyễn Công Trứ: Tổng đốc cưỡi bò vàng",
 desc="Nguyễn Công Trứ 41 tuổi mới đỗ Giải nguyên, lên tới Tổng đốc, lập Kim Sơn, Tiền Hải, rồi năm 1843 bị cách làm lính thú; về hưu năm 1848, ông tự tổng kết đời mình trong Bài ca ngất ngưởng.",
 tags=["#nguyencongtru", "#baicangatnguong", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: chuyện về hưu cưỡi bò vàng đeo đạc ngựa là giai thoại, dựa theo câu trong Bài ca ngất ngưởng của chính ông.",
 lines=[
  "Ít ai ngờ một vị đại thần từng làm **Tổng đốc** như **Nguyễn Công Trứ**, giai thoại kể về già lại cưỡi bò vàng đi chơi.",
  "Cuộc đời ông, sinh năm một nghìn bảy trăm bảy mươi tám, là chuỗi thăng trầm hiếm thấy trong sử Việt.",
  "Đường thi cử của ông lận đận nhiều năm, mãi tới năm một nghìn tám trăm mười chín mới đỗ **Giải nguyên** khi đã **bốn mươi mốt tuổi**.",
  "Đỗ muộn nhưng ông thăng tiến rất nhanh, từng giữ chức **Tham tri bộ Hình**.",
  "Năm một nghìn tám trăm hai mươi tám, làm **Dinh điền sứ**, ông chiêu dân nghèo đắp đê lấn biển lập nên hai huyện **Kim Sơn** và Tiền Hải.",
  "Rồi ông lên tới hàng **Tổng đốc**, nhưng cũng có những cú **ngã rất đau** giữa chốn quan trường.",
  "Năm một nghìn tám trăm bốn mươi mốt, ông chịu án **trảm giam hậu**, may mắn sau đó được **tha**.",
  "Đến năm một nghìn tám trăm bốn mươi ba, ông bị **cách hết chức**, giáng thẳng xuống làm **lính thú**.",
  "Tưởng sự nghiệp chấm hết, nhưng triều đình lại trọng dụng, đưa ông lên làm **Phủ doãn Thừa Thiên**.",
  "Năm một nghìn tám trăm bốn mươi tám, khi khoảng **bảy mươi tuổi**, ông chủ động **xin về hưu**.",
  "Chính ông tổng kết đời mình trong **Bài ca ngất ngưởng**: Khi Thủ khoa, khi Tham tán, khi Tổng đốc Đông.",
  "Ông còn viết: Lúc bình Tây, cờ đại tướng, có khi về Phủ doãn Thừa Thiên, và câu **Đạc ngựa bò vàng đeo ngất ngưởng**.",
  "Giai thoại kể khi về hưu, ông đi chơi **không cưỡi ngựa** mà cưỡi **bò vàng**, đeo đạc ngựa.",
  "Lên tới **Tổng đốc** rồi xuống làm lính, cuối cùng **Nguyễn Công Trứ** chọn ung dung trên lưng bò vàng, bạn có nể khí chất ấy không?"],
 scenes=[
  P(0, "ai_ct_cow", "GIAI THOẠI · CƯỠI BÒ VÀNG", [0, "bò"], 1.0, 1.4, 0.5, 0.5, 0.45),
  ts(1, "HI VĂN NGUYỄN CÔNG TRỨ", [("1778", "Ông ra đời", [1, "sinh"]), ("THĂNG TRẦM", "Hiếm thấy trong sử Việt", [1, "thăng"])]),
  window(2, "41 TUỔI", "GIẢI NGUYÊN · 1819", "LẬN ĐẬN NHIỀU NĂM", [2, "giải"], 220),
  stamp(3, "HÌNH", "刑", "THAM TRI BỘ HÌNH", [3, "tham"]),
  P(4, "ai_ct_dike", "DINH ĐIỀN SỨ · ĐẮP ĐÊ LẤN BIỂN", [4, "kim"], 1.0, 1.45, 0.5, 0.5, 0.5),
  split(5, ("LÊN", "TỔNG ĐỐC", [5, "tổng"]), ("XUỐNG", "NGÃ RẤT ĐAU", [5, "ngã"])),
  P(6, "ct_statue", "1841 · ÁN TRẢM GIAM HẬU", [6, "trảm"], 1.0, 1.9, 0.56, 0.45, 0.3),
  stamp(7, "LÍNH", "兵", "CÁCH HẾT CHỨC · 1843", [7, "cách"]),
  src(8, "TÓM Ý · TIỂU SỬ NGUYỄN CÔNG TRỨ", "Sau khi bị cách chức", "Được dùng lại, lên [[Phủ doãn Thừa Thiên]].", [8, "phủ"], "TRỌNG DỤNG", [8, "trọng"]),
  P(9, "ct_den", "ĐỀN THỜ NGUYỄN CÔNG TRỨ", [9, "hưu"], 1.0, 1.4, 0.5, 0.5, 0.45),
  quote(10, "Khi Thủ khoa, khi Tham tán, khi Tổng đốc Đông.", "BÀI CA NGẤT NGƯỞNG"),
  lst(11, "BÀI CA NGẤT NGƯỞNG", [("BÌNH TÂY · CỜ ĐẠI TƯỚNG", [11, "bình"]), ("PHỦ DOÃN THỪA THIÊN", [11, "phủ"]), ("ĐẠC NGỰA BÒ VÀNG", [11, "đạc"])]),
  pan(12, "ai_ct_cow", "GIAI THOẠI · VỀ HƯU", [(0.35, 0.5, 1.3, [12, 0.0]), (0.6, 0.5, 1.5, [12, "bò"])]),
  close(13, "Bạn có nể **khí chất** ấy không?", 2)],
 cues=[([0, "bò"], "paper", .8), ([7, "cách"], "drum", .9), ([10, "khi"], "paper", .8)],
 sources=["Nguồn: Wikipedia tiếng Việt, mục Nguyễn Công Trứ (1778–1858; 41 tuổi đỗ Giải nguyên năm 1819; Dinh điền sứ 1828 lập Kim Sơn, Tiền Hải; án trảm giam hậu 1841 rồi được tha; 1843 bị cách làm lính thú; Phủ doãn Thừa Thiên; xin về hưu 1848), dẫn Đại Nam liệt truyện; Bài ca ngất ngưởng của Nguyễn Công Trứ."],
 ai_what="con bò vàng và cảnh đắp đê",
 imgs=["ct_statue", "ct_den"])

# ---------------------------------------------------------------- 3 Tô Hiến Thành (CARD)
J["gt4_tohienthanh"] = dict(
 slot="2027-01-18", ab="VSD-4-card", tn6=False, theme="son-mai", bgm="mystic_force.mp3", ai=True,
 kicker="GIAI THOẠI · NHÀ LÝ", foot="Tô Hiến Thành · phụ chính",
 title="Tô Hiến Thành không cử người hầu bệnh",
 desc="Năm 1179 Tô Hiến Thành ốm nặng, Vũ Tán Đường ngày đêm hầu hạ, nhưng khi Thái hậu hỏi người thay, ông cử Trần Trung Tá: hỏi người hầu hạ thì cử Tán Đường, hỏi người giúp nước thì cử Trung Tá.",
 tags=["#tohienthanh", "#nhaly", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="",
 lines=[
  "Người hầu hạ mình ngày đêm bên giường bệnh lại không phải là người được **Tô Hiến Thành** tiến cử **thay chức**.",
  "Trước đó, bản lĩnh giữ **chữ công** của ông đã lộ rõ từ năm một nghìn một trăm bảy mươi lăm.",
  "Khi vua Lý Anh Tông mất, di chiếu lập thái tử **Long Cán** chưa đầy ba tuổi và giao ông làm **phụ chính**.",
  "Chiêu Linh Thái hậu muốn lập con mình là Long Xưởng nên đem **vàng bạc** đút lót vợ **Tô Hiến Thành**.",
  "Ông nhất quyết **không chịu**, cứ theo đúng di chiếu lập Long Cán, tức vua **Lý Cao Tông**.",
  "Bốn năm sau, vào năm một nghìn một trăm bảy mươi chín, Tô Hiến Thành **ốm nặng**.",
  "Suốt thời gian ấy, Tham tri chính sự **Vũ Tán Đường** ngày đêm **hầu hạ** ngay bên giường.",
  "Đỗ Thái hậu đến thăm và hỏi rằng ngày sau ai có thể **thay ông** gánh vác việc nước.",
  "Ngỡ rằng ông sẽ chọn người đang chăm sóc mình, nhưng ông lại tâu tên Gián nghị đại phu **Trần Trung Tá**.",
  "Thái hậu ngạc nhiên hỏi vì sao ông không tiến cử **Vũ Tán Đường**.",
  "Ông đáp thẳng: Nếu bệ hạ hỏi người hầu hạ thì xin cử **Tán Đường**, hỏi người giúp nước thì tôi xin cử **Trung Tá**.",
  "Năm một nghìn một trăm bảy mươi chín ông mất, tiếc là triều đình đã **không theo lời dặn**, còn đời sau ví ông với **Gia Cát Lượng**.",
  "Giữa tình riêng bên giường bệnh và **việc nước**, **Tô Hiến Thành** chỉ chọn nước, bạn có thấy câu trả lời ấy đáng suy ngẫm không?"],
 scenes=[
  hook(0, "PHỤ CHÍNH NHÀ LÝ · 1179", "HẦU BỆNH", "KHÔNG CỬ", [0, "tiến"], "ai_th_bed", "50% 50%"),
  P(1, "th_coin", "TIỀN THỜI LÝ CAO TÔNG", [1, "chữ"], 1.0, 1.8, 0.5, 0.5, 0.33),
  ts(2, "NĂM ẤT MÙI", [("1175", "Vua Lý Anh Tông mất", [2, "khi"]), ("CHƯA ĐẦY 3 TUỔI", "Thái tử Long Cán lên ngôi", [2, "long"])]),
  P(3, "ai_th_gold", "VÀNG BẠC ĐÚT LÓT", [3, "vàng"], 1.0, 1.5, 0.5, 0.5, 0.5),
  stamp(4, "KHÔNG", "不", "THEO DI CHIẾU", [4, "di"]),
  window(5, "1179", "ỐM NẶNG", "BỐN NĂM SAU", [5, "ốm"]),
  P(6, "ai_th_bed", "NGÀY ĐÊM HẦU HẠ BÊN GIƯỜNG", [6, "hầu"], 1.0, 1.5, 0.5, 0.5, 0.5),
  src(7, "VIỆT NAM SỬ LƯỢC · TRẦN TRỌNG KIM", "Đỗ Thái hậu đến thăm", "Ngày sau [[ai thay]] được ông?", [7, "thay"], "THÁI HẬU HỎI", [7, "hỏi"]),
  split(8, ("NGƯỜI HẦU", "VŨ TÁN ĐƯỜNG", [8, "chăm"]), ("ÔNG CỬ", "TRẦN TRUNG TÁ", [8, "trần"])),
  P(9, "ai_th_court", "", [9, "vũ"], 1.0, 1.4, 0.5, 0.5, 0.5),
  quote(10, "Hỏi người hầu hạ thì cử Tán Đường, hỏi người giúp nước thì cử Trung Tá.", "TÔ HIẾN THÀNH · 1179"),
  lst(11, "SAU KHI ÔNG MẤT", [("TRIỀU ĐÌNH KHÔNG THEO", [11, "không"]), ("ĐỜI SAU VÍ VỚI", [11, "đời"]), ("GIA CÁT LƯỢNG", [11, "gia"])]),
  close(12, "Tình riêng hay **việc nước**?", 2)],
 cues=[([0, "tiến"], "drum", .8), ([4, "không"], "paper", .8), ([10, "giúp"], "drum", .9)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (kỷ Lý Anh Tông, Lý Cao Tông), dẫn trong Việt Nam sử lược của Trần Trọng Kim (Chiêu Linh Thái hậu đút lót vàng bạc, ông theo di chiếu lập Long Cán; năm 1179 Vũ Tán Đường hầu hạ, ông cử Trần Trung Tá; triều đình không theo; người đời sau ví ông với Gia Cát Lượng); Wikipedia tiếng Việt, mục Tô Hiến Thành (1102–1179)."],
 ai_what="giường bệnh, khay vàng bạc và cung điện",
 imgs=["th_coin"])

# ---------------------------------------------------------------- 4 Nguyễn Trung Trực (NOCARD + TN6)
J["gt4_trungtruc"] = dict(
 slot="2027-01-20", ab="VSD-4-nocard", tn6=True, theme="dossier", bgm="asian_drums.mp3", ai=True,
 kicker="GIAI THOẠI · NAM KỲ 1868", foot="Nguyễn Trung Trực · Rạch Giá",
 title="Nguyễn Trung Trực: Vì sao tự nộp mình?",
 desc="Nguyễn Trung Trực đốt tàu Hy Vọng (L'Espérance) ở vàm Nhựt Tảo năm 1861, đánh úp đồn Kiên Giang năm 1868, rồi tự nộp mình để cứu nghĩa quân và dân; trước khi bị xử ông nói: Bao giờ Tây nhổ hết cỏ nước Nam thì mới hết người Nam đánh Tây.",
 tags=["#nguyentrungtruc", "#nhuttao", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: năm sinh có nguồn ghi 1837; ngày đánh đồn Kiên Giang các nguồn ghi 16 hoặc 19 tháng 6 năm 1868; việc ông tự nộp mình (theo lời khai) hay bị bắt, và việc Pháp có bắt mẹ ông hay không, các nguồn còn ghi khác nhau.",
 lines=[
  "Đốt tàu chiến Pháp rồi đánh úp cả đồn lớn, nhưng quyết định gây chấn động nhất của **Nguyễn Trung Trực** lại là tự **nộp mình**.",
  "**Bạn** sẽ hiểu ngay vì sao bước đi tưởng như thua cuộc ấy lại trở thành đỉnh cao khí phách.",
  "Tên thật ông là Nguyễn Văn Lịch, sinh khoảng năm một nghìn tám trăm ba mươi tám ở **Gia Định**.",
  "Sáng ngày mười tháng mười hai năm một nghìn tám trăm sáu mươi mốt, nghĩa quân của ông giả làm **đám cưới** tại vàm **Nhựt Tảo**.",
  "Ông phục kích và **đốt cháy** ngay tàu chiến Pháp mang tên **Hy Vọng**.",
  "Bảy năm sau, **bạn** sẽ thấy đòn đánh của ông còn táo bạo hơn nữa.",
  "Tháng sáu năm một nghìn tám trăm sáu mươi tám, lúc **bốn giờ sáng**, ông đánh úp thẳng vào **đồn Kiên Giang** của Pháp.",
  "Quân Pháp **vây ráp** ráo riết, bắn giết **người dân** hằng ngày để ép ông phải bước ra.",
  "Trước cảnh dân lành ngã xuống từng ngày, **bạn** nghĩ ông còn lựa chọn nào khác không?",
  "Ngày mười chín tháng chín năm một nghìn tám trăm sáu mươi tám, vì muốn cứu nghĩa quân và dân, ông chấp nhận **nộp mình**.",
  "Nhưng ngay trước giờ bị xử, lời ông cất lên đã đảo ngược hoàn toàn cái thế **thắng thua** của cuộc đối đầu ấy.",
  "Ông khẳng khái nói: **Bao giờ Tây nhổ hết cỏ nước Nam** thì mới hết người Nam **đánh Tây**.",
  "Ngày hai mươi bảy tháng mười năm ấy, ông bị xử chém ở **Rạch Giá** khi mới khoảng **ba mươi tuổi**, và nay đền thờ ông vẫn đứng đó.",
  "Bước ra **nộp mình** mà hiên ngang như người thắng trận, câu nói của **Nguyễn Trung Trực** có làm bạn tự hào không?"],
 scenes=[
  P(0, "ai_tt_fire", "VÀM NHỰT TẢO · 1861", [0, "nộp"], 1.0, 1.4, 0.5, 0.5, 0.45),
  stamp(1, "NỘP", "降", "TƯỞNG NHƯ THUA CUỘC", [1, "thua"]),
  ts(2, "NGUYỄN VĂN LỊCH", [("KHOẢNG 1838", "Sinh ở Gia Định", [2, "sinh"]), ("GIA ĐỊNH", "Tên thật Nguyễn Văn Lịch", [2, "gia"])]),
  P(3, "ai_tt_wedding", "NGHĨA QUÂN GIẢ ĐÁM CƯỚI", [3, "đám"], 1.0, 1.45, 0.5, 0.5, 0.5),
  window(4, "HY VỌNG", "TÀU CHIẾN PHÁP", "BỊ ĐỐT · 10/12/1861", [4, "đốt"], 200),
  split(5, ("1861", "NHỰT TẢO", [5, "bảy"]), ("1868", "KIÊN GIANG", [5, "táo"])),
  P(6, "ai_tt_fort", "ĐỒN KIÊN GIANG · 4 GIỜ SÁNG", [6, "đồn"], 1.0, 1.5, 0.5, 0.5, 0.5),
  lst(7, "PHÁP ÉP ÔNG RA", [("VÂY RÁP RÁO RIẾT", [7, "vây"]), ("BẮN GIẾT NGƯỜI DÂN", [7, "bắn"]), ("HẰNG NGÀY", [7, "hằng"])]),
  P(8, "ai_tt_grass", "", [8, "lựa"], 1.0, 1.35, 0.5, 0.5, 0.5),
  stamp(9, "CỨU DÂN", "救", "19/9/1868 · NỘP MÌNH", [9, "nộp"]),
  P(10, "tt_cmv1", "TƯ LIỆU CƠ MẬT VIỆN VỀ ÔNG", [10, "thắng"], 1.0, 1.6, 0.5, 0.5, 0.45),
  quote(11, "Bao giờ Tây nhổ hết cỏ nước Nam thì mới hết người Nam đánh Tây.", "NGUYỄN TRUNG TRỰC · 1868"),
  src(12, "TÓM Ý · RẠCH GIÁ", "27 tháng 10 năm 1868", "Bị xử chém khi mới [[khoảng 30 tuổi]].", [12, "ba"], "RẠCH GIÁ", [12, "rạch"]),
  close(13, "Câu nói ấy có làm **bạn** tự hào?", 2)],
 cues=[([0, "nộp"], "drum", .8), ([9, "nộp"], "paper", .8), ([11, "bao"], "drum", .9)],
 sources=["Nguồn: Wikipedia tiếng Việt, mục Nguyễn Trung Trực (tên thật Nguyễn Văn Lịch; đốt tàu L'Espérance ở vàm Nhựt Tảo sáng 10/12/1861; đánh đồn Kiên Giang tháng 6/1868; nộp mình ngày 19/9/1868 để cứu nghĩa quân và dân; bị xử chém ở Rạch Giá ngày 27/10/1868; câu nói về cỏ nước Nam), dẫn Đại Nam thực lục, Paulin Vial, Việt sử tân biên."],
 ai_what="tàu cháy, thuyền đám cưới, đồn lũy và cánh đồng cỏ",
 imgs=["tt_cmv1"])

# ---------------------------------------------------------------- 5 Trần Thủ Độ (CARD + TN6)
J["gt4_thudo"] = dict(
 slot="2027-01-22", ab="VSD-4-card", tn6=True, theme="son-mai", bgm="mystic_force.mp3", ai=True,
 kicker="GIAI THOẠI · NHÀ TRẦN", foot="Thái sư Trần Thủ Độ",
 title="Trần Thủ Độ: Bắt lính rồi thưởng vàng",
 desc="Thái sư Trần Thủ Độ bị tố quyền át cả vua nhưng thưởng người tố, thưởng cả người lính ngăn kiệu vợ mình, bắt người xin chức chặt ngón chân, và năm 1258 tâu: Đầu thần chưa rơi xuống đất, xin bệ hạ đừng lo.",
 tags=["#tranthudo", "#nhatran", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="Ghi chú: ba chuyện thưởng người tố, thưởng quân hiệu và chức câu đương được Đại Việt sử ký toàn thư chép cuối truyện Trần Thủ Độ, không ghi năm cụ thể.",
 lines=[
  "Bị nghi là **quyền át cả vua**, nhưng **Trần Thủ Độ** lại là chỗ dựa cứng rắn nhất của triều Trần.",
  "**Bạn** thử hình dung cảnh một vị Thái sư quyền lớn nhất triều Trần Thái Tông bị người ta tố thẳng trước mặt vua.",
  "Người ấy tâu: Bệ hạ còn thơ ấu mà Thủ Độ quyền át cả vua, xã tắc rồi sẽ ra sao?",
  "Trái ngược với mọi lo sợ, ông chẳng những không phạt mà còn **thưởng tiền lụa** cho **người đó**.",
  "Chưa dừng lại, **bạn** hãy xem cách ông xử chuyện của chính vợ mình là **Linh Từ Quốc mẫu**.",
  "Đi kiệu qua thềm cấm bị quân hiệu ngăn, bà về khóc: Mụ này làm vợ ông mà bị bọn quân hiệu khinh nhờn đến thế.",
  "Ông cho **bắt người lính** tới, nhưng hỏi rõ sự việc xong lại khen anh giữ **đúng phép** và thưởng vàng lụa.",
  "Đến khi bà xin cho một người làm **câu đương**, ông đồng ý nhưng bắt **chặt một ngón chân** để phân biệt, làm người kia van xin mãi mới thôi.",
  "Từng bước như thế đã quá nghiêm khắc, nhưng cú xoay chuyển làm **bạn** nể phục nhất diễn ra vào năm một nghìn hai trăm năm mươi tám.",
  "Khi **quân Mông Cổ** tràn vào, vua **hỏi kế** người dựng nên nhà Trần.",
  "Giữa lúc nguy cấp ấy, người từng bị nói là **quyền át cả vua** đã tâu một câu **đanh thép**.",
  "Ông nói: **Đầu thần chưa rơi xuống đất**, xin bệ hạ **đừng lo**.",
  "Sau đó quân Trần đánh ở **Đông Bộ Đầu**, quân Mông Cổ phải rút, và đến năm một nghìn hai trăm sáu mươi bốn ông qua đời.",
  "Không cậy quyền mà chỉ trọng **phép nước**, **Trần Thủ Độ** đã đáp lại mọi nghi ngờ bằng khí phách ấy, bạn thấy ông là người thế nào?"],
 scenes=[
  hook(0, "THÁI SƯ NHÀ TRẦN", "QUYỀN ÁT", "CẢ VUA", [0, "vua"], "t_tamquan", "50% 45%"),
  ts(1, "TRIỀU TRẦN THÁI TÔNG", [("THÁI SƯ", "Quyền lớn nhất triều", [1, "thái"]), ("BỊ TỐ", "Thẳng trước mặt vua", [1, "tố"])]),
  src(2, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Có người vào tâu vua", "Thủ Độ [[quyền át cả vua]], xã tắc rồi sẽ ra sao?", [2, "quyền"], "TỐ THẲNG", [2, "tâu"]),
  P(3, "ai_td_silk", "THƯỞNG TIỀN LỤA", [3, "thưởng"], 1.0, 1.5, 0.5, 0.5, 0.5),
  stamp(4, "VỢ", "妻", "LINH TỪ QUỐC MẪU", [4, "linh"]),
  P(5, "ai_td_palanquin", "KIỆU QUA THỀM CẤM", [5, "khóc"], 1.0, 1.45, 0.5, 0.5, 0.5),
  split(6, ("TƯỞNG", "BỊ TỘI", [6, "bắt"]), ("HÓA RA", "ĐƯỢC THƯỞNG", [6, "khen"])),
  window(7, "NGÓN CHÂN", "CHỨC CÂU ĐƯƠNG", "CHẶT ĐỂ PHÂN BIỆT", [7, "chặt"], 170),
  lst(8, "BA LẦN XỬ", [("NGƯỜI TỐ · ĐƯỢC THƯỞNG", [8, "từng"]), ("NGƯỜI LÍNH · ĐƯỢC KHEN", [8, "nghiêm"]), ("NGƯỜI XIN CHỨC · BỊ THỬ", [8, "xoay"])]),
  P(9, "ai_td_river", "1258 · QUÂN MÔNG CỔ TRÀN VÀO", [9, "hỏi"], 1.0, 1.45, 0.5, 0.5, 0.5),
  stamp(10, "KẾ", "計", "THÁI SƯ TÂU", [10, "đanh"]),
  quote(11, "Đầu thần chưa rơi xuống đất, xin bệ hạ đừng lo.", "TRẦN THỦ ĐỘ · 1258"),
  P(12, "t_khuonvien", "ĐỀN TRẦN · NAM ĐỊNH", [12, "đời"], 1.0, 1.4, 0.5, 0.5, 0.45),
  close(13, "Bạn thấy ông là **người thế nào**?", 3)],
 cues=[([0, "vua"], "drum", .8), ([6, "khen"], "paper", .8), ([11, "đầu"], "drum", .9)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (kỷ Trần Thái Tông: người tố Thủ Độ quyền át cả vua được thưởng tiền lụa; quân hiệu ngăn kiệu Linh Từ Quốc mẫu được thưởng vàng lụa; người xin chức câu đương phải chặt một ngón chân; năm 1258 Đầu thần chưa rơi xuống đất, xin bệ hạ đừng lo; Thủ Độ mất năm 1264); Việt Nam sử lược của Trần Trọng Kim; Wikipedia tiếng Việt, mục Trần Thủ Độ."],
 ai_what="kiệu trước thềm cung, khay tiền lụa và đoàn quân bên sông",
 imgs=["t_tamquan", "t_khuonvien"])

# ---------------------------------------------------------------- 6 Nguyễn Bỉnh Khiêm (NOCARD)
J["gt4_binhkhiem"] = dict(
 slot="2027-01-24", ab="VSD-4-nocard", tn6=False, theme="dossier", bgm="asian_drums.mp3", ai=True,
 kicker="GIAI THOẠI · TRẠNG TRÌNH", foot="Nguyễn Bỉnh Khiêm · Bạch Vân cư sĩ",
 title="Nguyễn Bỉnh Khiêm: Ba câu khuyên ba họ",
 desc="Nguyễn Bỉnh Khiêm 45 tuổi đỗ Trạng nguyên (1535), dâng sớ xin trị tội 18 lộng thần không được nghe nên về quê; tương truyền cả họ Nguyễn, Trịnh, Mạc đều tìm đến hỏi ý ông.",
 tags=["#nguyenbinhkhiem", "#trangtrinh", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 hedge="",
 lines=[
  "Chẳng cần giữ ghế trong triều, tương truyền **Nguyễn Bỉnh Khiêm** chỉ ngồi ở quê nhà mà đưa lời khuyên cho cả **ba họ lớn**.",
  "Ông sinh năm một nghìn bốn trăm chín mươi mốt, mất năm một nghìn năm trăm tám mươi lăm.",
  "Suốt thời Lê suy ông không dự thi, đến năm một nghìn năm trăm ba mươi lăm mới đi thi dưới triều Mạc.",
  "Đã **bốn mươi lăm tuổi**, ông vẫn đỗ **Trạng nguyên** khoa Ất Mùi.",
  "Ra làm quan nhà Mạc, ông dâng sớ xin trị tội **mười tám lộng thần** nhưng vua **không nghe**.",
  "Năm một nghìn năm trăm bốn mươi hai, ông **xin về quê** dạy học; về sau được phong tước Trình Quốc công nên người đời gọi là **Trạng Trình**.",
  "Rời triều đình tưởng như lặng lẽ ẩn cư, nhưng **tương truyền** cả ba họ Nguyễn, Trịnh, Mạc đều sai người tìm tới **hỏi ý**.",
  "Với **Nguyễn Hoàng**, ông nói: Hoành Sơn nhất đái, vạn đại dung thân, nghĩa là một dải **Hoành Sơn** có thể dung thân muôn đời.",
  "Với **họ Trịnh**, ông đáp: giữ chùa thờ Phật thì ăn oản, ý khuyên giữ **vua Lê** mà nắm quyền.",
  "Với **họ Mạc**, ông dặn: Cao Bằng tuy tiểu, khả diên số thế, nghĩa là **Cao Bằng** tuy nhỏ nhưng giữ được vài đời.",
  "Về sau, Nguyễn Hoàng vào trấn **Thuận Hóa** mở cõi phía Nam, còn họ Trịnh làm chúa vẫn giữ **vua Lê**.",
  "Riêng **họ Mạc** cũng lên giữ **Cao Bằng** thêm được mấy đời.",
  "Rời chốn quan trường mà tiếng nói vẫn vang khắp ba nhà, bạn có bất ngờ trước **tầm nhìn** của **Nguyễn Bỉnh Khiêm** không?"],
 scenes=[
  P(0, "bk_portrait", "TƯỢNG TRẠNG TRÌNH", [0, "ba"], 1.0, 1.35, 0.5, 0.45, 0.3),
  ts(1, "TRẠNG TRÌNH", [("1491", "Ông ra đời", [1, "sinh"]), ("1585", "Ông mất", [1, "mất"])]),
  split(2, ("THỜI LÊ SUY", "KHÔNG DỰ THI", [2, "suốt"]), ("TRIỀU MẠC", "MỚI ĐI THI", [2, "mới"])),
  stamp(3, "TRẠNG", "狀", "45 TUỔI · 1535", [3, "trạng"]),
  ring(4, "SỚ XIN TRỊ TỘI", 18, "LỘNG THẦN", [4, "mười"], "VUA KHÔNG NGHE", [4, "không"]),
  P(5, "ai_bk_hut", "VỀ QUÊ DẠY HỌC · 1542", [5, "trạng"], 1.0, 1.45, 0.5, 0.5, 0.5),
  lst(6, "TƯƠNG TRUYỀN · BA HỌ HỎI Ý", [("HỌ NGUYỄN", [6, "nguyễn"]), ("HỌ TRỊNH", [6, "trịnh"]), ("HỌ MẠC", [6, "mạc"])]),
  P(7, "ai_bk_mountain", "HOÀNH SƠN NHẤT ĐÁI", [7, "hoành"], 1.0, 1.4, 0.5, 0.5, 0.5),
  quote(8, "Giữ chùa thờ Phật thì ăn oản.", "TƯƠNG TRUYỀN · KHUYÊN HỌ TRỊNH"),
  split(9, ("CAO BẰNG", "TUY NHỎ", [9, "cao"]), ("GIỮ ĐƯỢC", "VÀI ĐỜI", [9, "giữ"])),
  src(10, "TÓM Ý · VỀ SAU", "Nửa sau thế kỷ mười sáu", "Nguyễn Hoàng vào trấn [[Thuận Hóa]], họ Trịnh giữ vua Lê.", [10, "thuận"], "MỞ CÕI", [10, "mở"]),
  P(11, "ai_bk_caobang", "CAO BẰNG", [11, "cao"], 1.0, 1.4, 0.5, 0.5, 0.5),
  close(12, "Bạn có bất ngờ trước **tầm nhìn** ấy?", 2)],
 cues=[([0, "ba"], "paper", .8), ([4, "mười"], "drum", .9), ([7, "hoành"], "drum", .8)],
 sources=["Nguồn: Wikipedia tiếng Việt, mục Nguyễn Bỉnh Khiêm (1491–1585; đỗ Trạng nguyên khoa Ất Mùi 1535 lúc 45 tuổi; dâng sớ xin trị tội 18 lộng thần không được nghe; năm 1542 về quê; tước Trình Quốc công); Đại Việt sử ký toàn thư chỉ chép việc đỗ Trạng và xin về. Ba lời khuyên cho họ Nguyễn, Trịnh, Mạc là lời tương truyền, không có trong chính sử."],
 ai_what="am dạy học, dãy Hoành Sơn và núi Cao Bằng",
 imgs=["bk_portrait"])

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
    sp["packaging"]["lot"] = "VSD-4 giai thoại (agy 2 bản, Lead chọn)"
    return sp


def source_md(i, d, sp):
    pk = sp["packaging"]
    out = [f"# Nguồn {i}", "", f"Tiêu đề: {pk['title']}", f"Giờ đăng (UTC): {pk['publish_slot_utc']}",
           f"Nhánh A/B: {pk['ab']}", f"Thí nghiệm: {pk['experiment']}", "",
           "## Nguồn và ghi công (đưa vào mô tả, không in lên hình)", ""]
    out += [f"- {s}" for s in pk["sources"]]
    out += ["", "## Lời đọc (agy viết 2 bản, Lead chọn + sửa tối thiểu; bản thô ở agy_raw_gt4_variants.md)", ""]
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

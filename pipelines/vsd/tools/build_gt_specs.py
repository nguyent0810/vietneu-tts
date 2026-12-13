"""Dựng 6 spec Short VSD giai thoại (gt_*), nhánh A/B card/nocard -> output/cl_staging/vsd/gt/specs/. Chạy từ gốc repo, tuỳ chọn id làm đối số."""
import json, sys
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[3]  # gốc repo (pipelines/vsd/tools -> 3 cấp lên)
IMG = "output/cl_staging/vsd/gt/img/"

def im(name):
    p = ROOT / IMG / (name + ".jpg")
    try: w, h = Image.open(p).size
    except FileNotFoundError: w, h = 1280, 720
    return {"img": IMG + name + ".jpg", "w": w, "h": h}

def pan(line, name, note, stops, label=""):
    s = {"device": "pan_tour", "line": line, **im(name), "label": label, "ghost": "", "stops": []}
    for i, (x, y, z, at, *n) in enumerate(stops):
        st = {"x": x, "y": y, "z": z, "at": at}
        if i == 0 and note: st["note"] = note
        elif n: st["note"] = n[0]
        s["stops"].append(st)
    return s

def P(line, name, note, w1, z0=1.0, z1=1.5, x=0.5, y0=0.5, y1=0.45):
    # w1 có thể là mốc đầy đủ [câu, "từ"] (như pan) hoặc tỉ lệ/số: không lồng mốc vào trong mốc.
    at1 = w1 if isinstance(w1, list) else [line, w1]
    return pan(line, name, note, [(x, y0, z0, [line, 0.0]), (x, y1, z1, at1)])

def ts(line, kick, items):
    return {"device": "time_spine", "line": line, "kick": kick, "items": [{"yr": a, "label": b, "at": c} for a, b, c in items], "ghost": ""}

def src(line, source, ref, snippet, hl, seal, sealAt):
    return {"device": "source_card", "line": line, "source": source, "ref": ref, "snippet": snippet, "hlAt": hl, "seal": seal, "sealAt": sealAt, "ghost": ""}

# Không có tham số kicker có chủ ý: kicker chồng lên chữ lớn trong QA nên stamp luôn để "kick" trống.
def stamp(line, big, han, text, at, x=520, y=1080, rot=-6):
    return {"device": "stamp", "line": line, "kick": "", "big": big, "han": han, "stamps": [{"text": text, "at": at, "x": x, "y": y, "rot": rot}], "ghost": ""}

def split(line, a, b):
    return {"device": "split", "line": line, "a": {"lab": a[0], "val": a[1], "at": a[2]}, "b": {"lab": b[0], "val": b[1], "at": b[2]}, "ghost": ""}

def close(line, q, span=2):
    return {"device": "close", "line": line, "q": q, "markSpan": span, "ghost": "", "fade": True, "lh": 1.55}

def hook(line, kick, g1, g2, at, name, pos="50% 50%"):
    return {"device": "hook_slam", "line": line, "kick": kick, "groups": [{"text": g1}, {"text": g2, "big": True, "at": at}], "markAt": at,
            "allAtStart": True, "ghost": "", "img": IMG + name + ".jpg", "imgPos": pos}

J = {}

# ---------------------------------------------------------------- 1 Nguyễn Hiền (CARD)
J["gt_nguyenhien"] = dict(
 slot="2027-01-02", ab="VSD-3-card", theme="son-mai", bgm="mystic_force.mp3", ai=True,
 kicker="GIAI THOẠI · TRẠNG NGUYÊN", foot="Nguyễn Hiền · khoa Đinh Mùi 1247",
 title="Trạng Nguyên 13 Tuổi Giải Câu Đố Vỏ Ốc Bằng Con Kiến",
 desc="Nguyễn Hiền đỗ Trạng nguyên năm 1247 lúc 13 tuổi, trẻ nhất lịch sử khoa cử Việt Nam; giai thoại kể cậu giải câu đố xâu chỉ qua vỏ ốc của sứ nhà Trung Hoa.",
 tags=["#nguyenhien", "#trangnguyen", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 lines=[
  "Đây là vị **Trạng nguyên trẻ nhất** lịch sử khoa cử Việt Nam, Nguyễn Hiền.",
  "Năm một nghìn hai trăm bốn mươi bảy, đời Trần Thái Tông, cậu đỗ đầu khi mới **mười ba tuổi**.",
  "Nhưng vì còn nhỏ, vua cho cậu về quê **ba năm** rồi mới bổ nhiệm.",
  "Giai thoại kể cậu vẫn thả diều, chơi cùng trẻ chăn trâu.",
  "Tương truyền, sứ nhà Trung Hoa đưa con ốc xoắn, thách **xâu chỉ qua ruột**, các quan đều bó tay.",
  "Vua phải triệu cậu, và cậu chỉ cách: buộc chỉ vào con kiến, **bôi mỡ** đầu kia vỏ ốc.",
  "Kiến chui qua ốc sang phía có mỡ, và sứ phải chịu nước Nam có nhân tài.",
  "Ông mất năm một nghìn hai trăm năm mươi sáu, mới **hai mươi hai tuổi**.",
  "Vị trạng nguyên **trẻ nhất** ấy từng bị cho về học lễ. Bạn có giải được câu đố vỏ ốc?"],
 scenes=[
  hook(0, "KHOA ĐINH MÙI · 1247", "TRẠNG NGUYÊN", "13 TUỔI", [0, "nhất"], "v_vm3", "50% 60%"),
  ts(1, "KHOA ĐINH MÙI", [("1247", "Đời Trần Thái Tông", [1, "năm"]), ("13 TUỔI", "Trạng nguyên trẻ nhất", [1, "mười"])]),
  src(2, "TÓM Ý · ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Khoa thi Đinh Mùi, 1247", "Vì còn nhỏ, về quê [[ba năm]] rồi mới bổ nhiệm.", [2, "ba"], "TRẠNG NGUYÊN", [2, "vua"]),
  P(3, "ai_n_kite", "GIAI THOẠI · THẢ DIỀU", [3, "chơi"], 1.0, 1.7, 0.45, 0.35, 0.3),
  stamp(4, "CHỈ", "穿線", "SỨ TRUNG HOA", [4, "sứ"]),
  P(5, "ai_n_shell", "XÂU CHỈ QUA VỎ ỐC", [5, "bôi"], 1.0, 2.2, 0.6, 0.5, 0.6),
  split(6, ("SỨ THỬ", "VỎ ỐC", [6, "ốc"]), ("TRẠNG ĐÁP", "CON KIẾN", [6, "kiến"])),
  pan(7, "v_bia2", "BIA TIẾN SĨ · VĂN MIẾU", [(0.5, 0.35, 1.0, [7, 0.0]), (0.5, 0.6, 1.4, [7, "hai"])]),
  close(8, "Bạn có giải được câu đố **vỏ ốc**?", 2)],
 cues=[([0, "nhất"], "drum", .8), ([4, "tương"], "paper", .8), ([6, "chui"], "drum", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (khoa Đinh Mùi 1247, Trần Thái Tông); Wikipedia tiếng Việt, mục Nguyễn Hiền (13 tuổi, trạng nguyên trẻ nhất; về quê 3 năm; mất 1256 thọ 22 tuổi). Chuyện thả diều và câu đố xâu chỉ qua vỏ ốc là giai thoại dân gian (tương truyền), không phải sử liệu.",
          "Hình ảnh thả diều và con kiến bên vỏ ốc là phỏng dựng bằng AI, không phải hiện vật hay cảnh thật.",
          "Ảnh: Văn Miếu – Quốc Tử Giám (3).jpg — Chuhai07, CC0, Wikimedia Commons", "Ảnh: Stelae of Doctors - Temple of Literature, Hanoi - DSC04569.JPG — Daderot, CC0, Wikimedia Commons"],
 figure="Nguyễn Hiền", imgs=["v_vm3", "v_bia2"])

# ---------------------------------------------------------------- 2 Mạc Đĩnh Chi (NOCARD)
J["gt_macdinhchi"] = dict(
 slot="2027-01-04", ab="VSD-3-nocard", theme="dossier", bgm="asian_drums.mp3", ai=True,
 kicker="GIAI THOẠI · TRẠNG NGUYÊN", foot="Mạc Đĩnh Chi · Lưỡng quốc Trạng nguyên",
 title="Bị Vua Chê Xấu, Mạc Đĩnh Chi Đáp Lại Bằng Bài Phú Gì?",
 desc="Năm 1304 Mạc Đĩnh Chi đỗ Trạng nguyên nhưng bị vua chê xấu; ông làm bài phú Ngọc tỉnh liên để đáp lại, rồi nổi danh với giai thoại đối đáp khi đi sứ nhà Nguyên.",
 tags=["#macdinhchi", "#trangnguyen", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 lines=[
  "Đây là Trạng nguyên bị vua chê **xấu** ngay ngày đỗ, Mạc Đĩnh Chi.",
  "Ông thông minh hơn người, nhưng người thấp bé, tướng mạo xấu.",
  "Năm một nghìn ba trăm linh tư, đời Trần Anh Tông, ông đỗ **Trạng nguyên**.",
  "Vua chê ông xấu, ông bèn làm bài phú **Ngọc tỉnh liên**, tự ví mình như sen trong giếng ngọc.",
  "Vua đọc xong khen hay, và thăng chức cho ông.",
  "Năm một nghìn ba trăm linh tám, ông đi sứ nhà Nguyên; giai thoại kể quan ải Pha Lũy đóng cổng, ra vế đối thử tài.",
  "Ông đối ngay: Tiên đối dị, đối đối nan, thỉnh tiên sinh tiên đối. Quan ải phục tài, mở cổng.",
  "Tương truyền, nhờ những câu đối như thế, ông được gọi là **Lưỡng quốc Trạng nguyên**.",
  "Bị chê vì dáng vẻ, ông đáp lại bằng **văn tài**. Bạn thích câu đối nào hơn?"],
 scenes=[
  P(0, "m_den", "ĐỀN MẠC ĐĨNH CHI", [0, "xấu"], 1.0, 1.35),
  split(1, ("TÀI", "HƠN NGƯỜI", [1, "thông"]), ("DÁNG", "THẤP BÉ", [1, "thấp"])),
  src(2, "TÓM Ý · ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Khoa thi 1304, đời Trần Anh Tông", "Mạc Đĩnh Chi đỗ [[Trạng nguyên]], vua chê xấu.", [2, "trạng"], "TRẠNG NGUYÊN", [2, "đỗ"]),
  P(3, "ai_m_lotus", "NGỌC TỈNH LIÊN · SEN TRONG GIẾNG NGỌC", [3, "sen"], 1.0, 1.5),
  stamp(4, "KHEN", "賞", "THĂNG CHỨC", [4, "thăng"]),
  P(5, "ai_m_gate2", "GIAI THOẠI · ẢI PHA LŨY", [5, "đóng"], 1.0, 1.5),
  src(6, "GIAI THOẠI KỂ · VẾ ĐỐI ĐÁP", "Ải Pha Lũy", "[[Tiên đối dị]], đối đối nan, thỉnh tiên sinh tiên đối.", [6, "tiên"], "PHỤC TÀI", [6, "quan"]),
  pan(7, "m_statue", "TƯỢNG MẠC ĐĨNH CHI", [(0.5, 0.4, 1.0, [7, 0.0]), (0.5, 0.35, 1.5, [7, "lưỡng"])]),
  close(8, "Bạn thích **câu đối** nào hơn?", 2)],
 cues=[([2, "trạng"], "drum", .8), ([4, "khen"], "paper", .8), ([6, "quan"], "drum", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư và Lịch triều hiến chương loại chí (Phan Huy Chú), dẫn trong Wikipedia tiếng Việt, mục Mạc Đĩnh Chi (đỗ Trạng nguyên 1304; vua chê xấu; bài phú Ngọc tỉnh liên; đi sứ nhà Nguyên 1308). Các câu đối ở ải Pha Lũy và việc được gọi là Lưỡng quốc Trạng nguyên là giai thoại (tương truyền), không phải sử liệu.",
          "Hình ảnh hoa sen trong giếng ngọc và cổng ải trong mưa là phỏng dựng bằng AI, không phải hiện vật hay cảnh thật.",
          "Ảnh: Den Mac Dinh Chi.jpg — Bigland at vi.wikipedia, Public domain, Wikimedia Commons", "Ảnh: Tượng Mạc Đĩnh Chi.jpeg — Duyệt-phố at Vietnamese Wikipedia, Public domain, Wikimedia Commons"],
 figure="Mạc Đĩnh Chi", imgs=["m_den", "m_statue"])

# ---------------------------------------------------------------- 3 Lương Thế Vinh (CARD)
J["gt_luongthevinh"] = dict(
 slot="2027-01-06", ab="VSD-3-card", theme="son-mai", bgm="mystic_force.mp3", ai=True,
 kicker="GIAI THOẠI · TRẠNG NGUYÊN", foot="Lương Thế Vinh · Trạng Lường",
 title="Trạng Lường Bị Chê Vì Viết Kinh Phật, Vua Lê Nói Gì?",
 desc="Lương Thế Vinh đỗ Trạng nguyên năm 1463, soạn Đại thành Toán pháp, nhưng bị bạn nho chê vì viết kinh Phật và không được thờ ở Văn Miếu; vua Lê Thánh Tông viết văn điếu khen ông là tài cái thế.",
 tags=["#luongthevinh", "#trangluong", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 lines=[
  "Đây là Trạng nguyên không được thờ ở Văn Miếu, nhưng vua hết lời khen, **Trạng Lường** Lương Thế Vinh.",
  "Năm một nghìn bốn trăm sáu mươi ba, đời Lê Thánh Tông, ông đỗ Trạng nguyên lúc **hai mươi ba tuổi**.",
  "Người đời gọi ông là **Trạng Lường**, vì ông giỏi đo lường, tính toán.",
  "Giai thoại kể ông tính chiều cao cái cây, chỉ nhờ **tỉ lệ bóng** của chiếc gậy.",
  "Ông soạn **Đại thành Toán pháp**, sách toán đầu tiên của nước ta, dùng dạy đến thế kỷ mười chín.",
  "Ông còn được cho là người chế ra **bàn tính gẩy**, ban đầu làm từ những viên bi đất xâu lại.",
  "Nhưng về già, ông viết sách giải kinh Phật, bị bạn nho **cười chê**, nên không được thờ ở Văn Miếu.",
  "Khi ông mất, vua Lê Thánh Tông viết văn điếu: Khuất ngón tay than tài cái thế, lấy ai làm Trạng nước Nam ta.",
  "Không được thờ ở **Văn Miếu**, Trạng Lường vẫn được vua và dân nhớ mãi. Bạn đã từng gẩy bàn tính chưa?"],
 scenes=[
  hook(0, "KHÔNG ĐƯỢC THỜ VĂN MIẾU", "TRẠNG", "LƯỜNG", [0, "trạng"], "l_vinh2", "50% 40%"),
  ts(1, "KHOA QUÝ MÙI", [("1463", "Đời Lê Thánh Tông", [1, "năm"]), ("23 TUỔI", "Đỗ Trạng nguyên", [1, "hai"])]),
  {"device": "window", "line": 2, "word": "LƯỜNG", "size": 270, "fill": "solid", "lab": "TRẠNG LƯỜNG", "sub": "ĐO LƯỜNG · HỌ LƯƠNG", "subAt": [2, "đo"], "ghost": ""},
  P(3, "ai_l_shadow", "GIAI THOẠI · ĐO CÂY BẰNG BÓNG GẬY", [3, "tỉ"], 1.0, 1.6, 0.5, 0.5, 0.45),
  src(4, "TÓM Ý · SÁCH TOÁN ĐẦU TIÊN", "Đại thành Toán pháp", "Dạy toán cho người Việt đến [[thế kỷ 19]].", [4, "thế"], "TOÁN PHÁP", [4, "soạn"]),
  P(5, "ai_l_abacus", "ĐƯỢC CHO LÀ NGƯỜI CHẾ BÀN TÍNH GẨY", [5, "bi"], 1.0, 1.8, 0.5, 0.55, 0.6),
  split(6, ("VỀ GIÀ", "GIẢI KINH PHẬT", [6, "ông"]), ("BẠN NHO", "CƯỜI CHÊ", [6, "cười"])),
  src(7, "VĂN ĐIẾU · VUA LÊ THÁNH TÔNG", "Khi Trạng Lường mất", "[[Khuất ngón tay]] than tài cái thế, lấy ai làm Trạng nước Nam ta.", [7, "khuất"], "TÀI CÁI THẾ", [7, "vua"]),
  close(8, "Bạn đã từng gẩy **bàn tính** chưa?", 2)],
 cues=[([0, "trạng"], "drum", .8), ([6, "cười"], "paper", .8), ([7, "khuất"], "drum", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (khoa Quý Mùi 1463, Lê Thánh Tông); Wikipedia tiếng Việt, mục Lương Thế Vinh (biệt danh Trạng Lường; Đại thành Toán pháp; bị bạn nho cười chê và không được thờ ở Văn Miếu; văn điếu của Lê Thánh Tông). Việc tính chiều cao cây bằng bóng gậy là giai thoại (kể lại); việc chế bàn tính gẩy ghi là 'được cho là'.",
          "Hình ảnh đo bóng gậy và bàn tính bi đất là phỏng dựng bằng AI, không phải hiện vật thật.",
          "Ảnh: Luong The Vinh2.jpg — Unknown author, Public domain, Wikimedia Commons"],
 figure="Lương Thế Vinh", imgs=["l_vinh2"])

# ---------------------------------------------------------------- 4 Chu Văn An (NOCARD)
J["gt_chuvanan"] = dict(
 slot="2027-01-08", ab="VSD-3-nocard", theme="dossier", bgm="asian_drums.mp3", ai=True,
 kicker="GIAI THOẠI · NGƯỜI THẦY", foot="Chu Văn An · Thất trảm sớ",
 title="Chu Văn An Dâng Sớ Xin Chém 7 Nịnh Thần: Vua Không Nghe, Ông Làm Gì?",
 desc="Chu Văn An dâng Thất trảm sớ xin chém bảy nịnh thần dưới thời Trần Dụ Tông; vua không nghe, ông từ quan về núi Phượng Hoàng, rồi được thờ ở Văn Miếu và tôn là Vạn thế sư biểu.",
 tags=["#chuvanan", "#thattramso", "#giaithoai", "#lichsuvietnam", "#vansudia", "#shorts"],
 lines=[
  "Đây là người thầy dám dâng sớ xin chém **bảy nịnh thần**, Chu Văn An.",
  "Ông sinh năm một nghìn hai trăm chín mươi hai, nhà bình thường, nhưng học rất giỏi.",
  "Đỗ Thái học sinh, ông không ra làm quan mà mở trường dạy học ở làng Huỳnh Cung.",
  "Vua Trần Minh Tông mời ông ra kinh, làm Tư nghiệp **Quốc Tử Giám**.",
  "Đến đời Trần Dụ Tông, gian thần lộng hành, vua chơi bời, bỏ bê triều chính.",
  "Ông dâng **Thất trảm sớ**, xin chém bảy nịnh thần, nhưng vua không nghe.",
  "Ông **từ quan**, về núi Phượng Hoàng ở Chí Linh, dạy học và viết sách.",
  "Năm một nghìn ba trăm bảy mươi ông mất, vua Trần Nghệ Tông cho thụy Văn Trinh và thờ ở Văn Miếu.",
  "Lời can không được nghe, nhưng ông là **Vạn thế sư biểu**, người thầy của muôn đời. Bạn có dám nói thẳng như ông?"],
 scenes=[
  P(0, "c_cva2", "TƯỢNG CHU VĂN AN", [0, "bảy"], 1.0, 1.4, 0.5, 0.4, 0.3),
  ts(1, "THẦY CHU", [("1292", "Chu Văn An ra đời", [1, "năm"]), ("HỌC GIỎI", "Nhà bình thường", [1, "nhưng"])]),
  P(2, "ai_c_school", "LÀNG HUỲNH CUNG · MỞ TRƯỜNG DẠY HỌC", [2, "dạy"], 1.0, 1.5, 0.5, 0.5, 0.55),
  src(3, "TÓM Ý · VUA TRẦN MINH TÔNG MỜI", "Kinh thành Thăng Long", "Làm [[Tư nghiệp]] Quốc Tử Giám.", [3, "tư"], "QUỐC TỬ GIÁM", [3, "mời"]),
  {"device": "list_build", "line": 4, "title": "ĐỜI TRẦN DỤ TÔNG", "items": [{"text": "GIAN THẦN LỘNG HÀNH", "at": [4, "gian"]}, {"text": "VUA CHƠI BỜI", "at": [4, "vua"]}, {"text": "BỎ BÊ TRIỀU CHÍNH", "at": [4, "bỏ"]}], "ghost": ""},
  {"device": "count_ring", "line": 5, "label": "THẤT TRẢM SỚ", "value": 7, "from": 0, "suffix": "NỊNH THẦN", "at": [5, "bảy"], "note": "Vua không nghe", "noteAt": [5, "nhưng"], "ghost": ""},
  P(6, "ai_c_hat2", "TỪ QUAN · NÚI PHƯỢNG HOÀNG", [6, "núi"], 1.0, 1.5),
  src(7, "TÓM Ý · ĐẠI VIỆT SỬ KÝ TOÀN THƯ", "Năm 1370", "Thụy [[Văn Trinh]], được thờ ở Văn Miếu.", [7, "văn"], "VĂN TRINH", [7, "thụy"]),
  close(8, "Bạn có dám **nói thẳng** như ông?", 2)],
 cues=[([5, "thất"], "drum", .9), ([6, "từ"], "paper", .8), ([8, "lời"], "drum", .7)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (Trần Dụ Tông, Trần Nghệ Tông); Wikipedia tiếng Việt, mục Chu Văn An (Thất trảm sớ, từ quan về núi Phượng Hoàng, mất 1370 thọ 78 tuổi, thụy Văn Trinh, thờ ở Văn Miếu; UNESCO vinh danh 2019).",
          "Hình ảnh lớp học làng và chiếc mũ cánh chuồn bên cổng là phỏng dựng bằng AI, không phải cảnh hay hiện vật thật.",
          "Ảnh: Chu Văn An 2.JPG — Phuongcacanh at Vietnamese Wikipedia, Public domain, Wikimedia Commons"],
 figure="Chu Văn An", imgs=["c_cva2"])

# ---------------------------------------------------------------- 5 Lê Quý Đôn (CARD)
J["gt_lequydon"] = dict(
 slot="2027-01-10", ab="VSD-3-card", theme="son-mai", bgm="mystic_force.mp3", ai=True,
 kicker="GIAI THOẠI · THẦN ĐỒNG", foot="Lê Quý Đôn · ba kỳ thi đỗ đầu",
 title="Thần Đồng Lê Quý Đôn Từng Trượt Thi Hội, Rồi Đỗ Đầu Cả Ba Kỳ Thi",
 desc="Lê Quý Đôn đỗ Giải nguyên năm 18 tuổi, trượt thi Hội mấy lần, ở nhà viết sách khoảng mười năm rồi đỗ Hội nguyên và Bảng nhãn năm 1752: cả ba kỳ thi đều đỗ đầu.",
 tags=["#lequydon", "#thandong", "#khoacu", "#lichsuvietnam", "#vansudia", "#shorts"],
 lines=[
  "Đây là thần đồng đỗ đầu năm mười tám tuổi, rồi **trượt** thi Hội mấy lần, Lê Quý Đôn.",
  "Mới năm tuổi, ông đã đọc được nhiều bài Kinh Thi.",
  "Năm một nghìn bảy trăm bốn mươi ba, mười tám tuổi, ông đỗ **Giải nguyên** thi Hương.",
  "Nhưng đi thi Hội, ông trượt mấy lần liền.",
  "Ông ở nhà khoảng **mười năm**, dạy học và viết sách; năm một nghìn bảy trăm bốn mươi chín xong Đại Việt thông sử.",
  "Năm một nghìn bảy trăm năm mươi hai, ông thi lại, đỗ **Hội nguyên**, vào thi Đình đỗ Bảng nhãn.",
  "Khoa ấy không lấy Trạng nguyên, nên cả ba kỳ thi ông đều đỗ đầu.",
  "Năm một nghìn bảy trăm sáu mươi, ông đi sứ nhà Thanh, làm thơ với sứ thần Triều Tiên, được họ khen ngợi.",
  "Thi trượt không phải hết: mười năm **viết sách** đã đưa ông lên đỉnh. Bạn từng đỗ lại sau lần trượt chưa?"],
 scenes=[
  hook(0, "THI HƯƠNG · THI HỘI", "THẦN ĐỒNG", "TỪNG THI TRƯỢT", [0, "trượt"], "q_kvtl", "50% 20%"),
  {"device": "window", "line": 1, "word": "5 TUỔI", "size": 240, "fill": "solid", "lab": "KINH THI", "sub": "ĐỌC ĐƯỢC NHIỀU BÀI", "subAt": [1, "đọc"], "ghost": ""},
  ts(2, "KHOA QUÝ HỢI", [("1743", "Giải nguyên thi Hương", [2, "năm"]), ("18 TUỔI", "Đỗ đầu", [2, "mười"])]),
  stamp(3, "RỚT", "落第", "MẤY LẦN LIỀN", [3, "mấy"]),
  P(4, "ai_q_books", "VIẾT SÁCH · MƯỜI NĂM Ở NHÀ", [4, "viết"], 1.0, 1.6),
  {"device": "window", "line": 5, "word": "1752", "fill": "solid", "lab": "THI LẠI · ĐỖ HỘI NGUYÊN", "sub": "THI ĐÌNH · BẢNG NHÃN", "subAt": [5, "vào"], "ghost": ""},
  {"device": "list_build", "line": 6, "title": "BA KỲ THI", "items": [{"text": "THI HƯƠNG · GIẢI NGUYÊN", "at": [6, "ấy"]}, {"text": "THI HỘI · HỘI NGUYÊN", "at": [6, "ba"]}, {"text": "THI ĐÌNH · BẢNG NHÃN", "at": [6, "đều"]}], "ghost": ""},
  src(7, "TÓM Ý · ĐI SỨ NHÀ THANH", "Năm 1760", "Thơ xướng họa với sứ thần [[Triều Tiên]]; họ khen ngợi.", [7, "triều"], "ĐI SỨ", [7, "đi"]),
  close(8, "Bạn từng **đỗ lại** sau lần trượt chưa?", 2)],
 cues=[([0, "trượt"], "drum", .8), ([3, "trượt"], "paper", .8), ([5, "hội"], "drum", .9)],
 sources=["Nguồn: Wikipedia tiếng Việt, mục Lê Quý Đôn (thần đồng; Giải nguyên 1743; trượt thi Hội; ở nhà dạy học viết sách 1743–1752, Đại Việt thông sử 1749; Hội nguyên và Bảng nhãn 1752; đi sứ nhà Thanh 1760 gặp sứ thần Triều Tiên); Đại Việt thông sử, Kiến văn tiểu lục, Vân đài loại ngữ của Lê Quý Đôn.",
          "Hình ảnh thư phòng bàn sách đèn dầu là phỏng dựng bằng AI, không phải cảnh thật.",
          "Ảnh: KienVanTieuLuc41-42.jpg — Lê Quý Đôn, Public domain, Wikimedia Commons"],
 figure="Lê Quý Đôn", imgs=["q_kvtl", "q_vdln"])

# ---------------------------------------------------------------- 6 Trần Hưng Đạo (NOCARD)
J["gt_hungdao"] = dict(
 slot="2027-01-12", ab="VSD-3-nocard", theme="dossier", bgm="asian_drums.mp3", ai=True,
 kicker="LỜI DẶN · NĂM 1300", foot="Hưng Đạo Vương · Trần Quốc Tuấn",
 title="Lời Dặn Cuối Đời Của Hưng Đạo Vương Năm 1300: Giữ Nước Bằng Gì?",
 desc="Tháng sáu năm 1300, Hưng Đạo Vương Trần Quốc Tuấn ốm nặng và tâu vua Trần Anh Tông: khoan thư sức dân, làm kế sâu rễ bền gốc, là thượng sách giữ nước.",
 tags=["#hungdaovuong", "#tranquoctuan", "#nhatran", "#lichsuvietnam", "#vansudia", "#shorts"],
 lines=[
  "Đây là lời dặn cuối đời của vị tướng ba lần đánh quân Nguyên Mông, **Hưng Đạo Vương**.",
  "Tháng sáu năm một nghìn ba trăm, ông ốm nặng, vua Trần Anh Tông ngự đến thăm.",
  "Vua hỏi: nếu giặc phương Bắc lại sang, thì kế sách thế nào?",
  "Ông tâu giặc cậy **trường trận**, ta dựa vào **đoản binh**.",
  "Muốn thắng, vua tôi phải đồng tâm, anh em hòa mục, cả nước góp sức.",
  "Rồi ông nói: **khoan thư sức dân**, để làm kế sâu rễ bền gốc.",
  "Ông gọi đó là **thượng sách** giữ nước.",
  "Ông còn dặn các con: khi mất phải hỏa táng, chôn kín ở vườn An Lạc, san đất trồng cây như cũ.",
  "Mộ phần giấu kín, nhưng lời dặn **khoan thư sức dân** vẫn còn đến nay."],
 scenes=[
  P(0, "h_statue", "TƯỢNG HƯNG ĐẠO VƯƠNG", [0, "ba"], 1.0, 1.45, 0.5, 0.55, 0.4),
  ts(1, "MÙA HÈ NĂM CANH TÝ", [("THÁNG SÁU", "Hưng Đạo Vương ốm nặng", [1, "tháng"]), ("1300", "Vua Trần Anh Tông ngự thăm", [1, "vua"])]),
  src(2, "ĐẠI VIỆT SỬ KÝ TOÀN THƯ · VUA HỎI", "Tháng sáu 1300", "Giặc phương Bắc lại sang, [[kế sách]] thế nào?", [2, "kế"], "VUA HỎI", [2, "vua"]),
  split(3, ("GIẶC CẬY", "TRƯỜNG TRẬN", [3, "giặc"]), ("TA DỰA", "ĐOẢN BINH", [3, "ta"])),
  P(4, "h_kb1904", "KIẾP BẠC · ẢNH NĂM 1904", [4, "cả"], 1.0, 1.5, 0.5, 0.5, 0.45),
  {"device": "window", "line": 5, "word": "SỨC DÂN", "size": 200, "fill": "solid", "lab": "KHOAN THƯ", "sub": "KẾ SÂU RỄ BỀN GỐC", "subAt": [5, "kế"], "ghost": ""},
  stamp(6, "SÁCH", "上策", "THƯỢNG SÁCH GIỮ NƯỚC", [6, "giữ"]),
  P(7, "ai_h_garden", "VƯỜN AN LẠC · LỜI DẶN CUỐI", [7, "chôn"], 1.0, 1.5),
  close(8, "Lời dặn **khoan thư sức dân** còn đến nay.", 4)],
 cues=[([3, "ta"], "drum", .8), ([5, "khoan"], "drum", .9), ([6, "giữ"], "paper", .8)],
 sources=["Nguồn: Đại Việt sử ký toàn thư (Trần Anh Tông; lời tâu và lời dặn năm Canh Tý 1300), dẫn trong Wikipedia tiếng Việt, mục Trần Hưng Đạo (khoan thư sức dân để làm kế sâu rễ bền gốc; dặn hỏa táng chôn kín ở vườn An Lạc).",
          "Hình ảnh khu vườn là phỏng dựng bằng AI, không phải địa điểm thật.",
          "Ảnh: Hưng Đạo Vương Trần Quốc Tuấn.jpg — Bonttvn, CC0, Wikimedia Commons", "Ảnh: Kiếp Bạc temple in 1904.jpg — André Salles, Public domain, Wikimedia Commons"],
 figure="Trần Quốc Tuấn", imgs=["h_statue", "h_kb1904"])

def make(i, d):
    nocard = d["ab"].endswith("nocard")
    spec = {"channel": "vsd", "tts": True, "tail": 0.8, "loop": True, "capGroup": 3,
            "audio": {"pool": "vsd", "bgm": d["bgm"], "cues": [{"at": a, "sfx": s, "gain": g} for a, s, g in d["cues"]]},
            "out": f"output/cl_staging/vsd/out/{i}.mp4", "id": i, "lane": "vsd_su", "theme": d["theme"],
            "kicker": d["kicker"], "foot": d["foot"], "cine": "v3", "ai_realistic": d["ai"],
            "lines": d["lines"], "scenes": d["scenes"]}
    if nocard: spec["hook_card"] = False
    spec["packaging"] = {"title": d["title"], "description_first_line": d["desc"], "hashtags": d["tags"],
                         "sources": d["sources"] + ["Nhạc: " + ("Mystic Force" if "mystic" in d["bgm"] else "Asian Drums") + " — Kevin MacLeod (incompetech.com), CC BY 4.0."],
                         "publish_slot_utc": d["slot"] + "T11:00:00Z", "ab": d["ab"]}
    return spec

if __name__ == "__main__":
    out = ROOT / "output/cl_staging/vsd/gt/specs"; out.mkdir(parents=True, exist_ok=True)
    only = sys.argv[1:]
    for i, d in J.items():
        if only and i not in only: continue
        sp = make(i, d); (out / f"{i}.json").write_text(json.dumps(sp, ensure_ascii=False, indent=2), encoding="utf-8"); print("spec", i, len(d["lines"]))

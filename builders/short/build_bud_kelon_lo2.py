"""Short BUD "kệ lớn" lô 2 (bud_kelon_29..42): thẻ kệ 10 giây, tượng lớn, vòng lặp liền. Đăng 06/01–05/02/2027.

Dùng nguyên engine của build_bud_kelon.py (ghép lớp, WebGL, render, QA); file này chỉ có lời kệ, nguồn, ảnh, lịch.
Đề: output/cl_staging/ops/nghien_cuu_short_2312/de.json (bud_01..12) + 2 đề theo cụm tìm kiếm (tức giận, sống vui vẻ).

Nhãn nguồn: chỉ lời Đức Phật nói trong kinh mới mang nhãn "Lời Phật dạy" (và không đi với ảnh Quan Âm / thiền sư).
Câu kể lại chuyện trong kinh ghi "Theo chuyện ..."; bài kệ của Thiền sư Mãn Giác ghi đúng tên ngài.

    .venv/bin/python builders/short/build_bud_kelon_lo2.py                      # soát lời + nguồn + lịch, không ghi gì
    .venv/bin/python builders/short/build_bud_kelon_lo2.py --snap 0 5 [--ids]   # xem thử
    .venv/bin/python builders/short/build_bud_kelon_lo2.py --render [--ids]     # job + mp4 + packaging + plan (không đăng)
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "builders" / "short")]
import build_bud_kekelap_lo3 as L3  # noqa: E402
import build_bud_kelon as M  # noqa: E402

L2, K = M.L2, M.K
M.IMG_DIR = ROOT / "output/cl_staging/long/research/ai_media/bud_kelon_lo2"
M.PLAN = K.BUD / "plan_kelon_lo2.json"
M.BATCH = "bud_kelon_lo2"
M.WHO.insert(0, ("su_mai", "vị thiền sư"))
M.PALS |= {
    "hong": ("38,14,26", "#FFF6F4", "#F6DEE0", "#FFD9A0", "#FFFFFF", "#DDB0B8", "#FFD3C4", "#FFE0D6"),
    "dat": ("26,11,6", "#FFF1E2", "#F0D8C6", "#FFC27A", "#FFF6E0", "#D0A080", "#FFB27A", "#FFD2A8"),
}
LONG = L3.LONG | {"thanbenh": ("snejV7EdQOo", "Lời Phật Dạy Khi Ốm Đau: Thân Bệnh Mà Tâm Không Bệnh, Cách Chăm Người Thân")}
PD = "Lời Phật dạy · "

# id: (đề gốc, ngày, giờ UTC)
LICH = {29: ("bud_01", "2027-01-06", "05:00"), 30: ("tim_tucgian", "2027-01-07", "05:00"), 31: ("bud_02", "2027-01-08", "05:00"),
        32: ("bud_07", "2027-01-09", "05:00"), 33: ("tim_songvui", "2027-01-10", "14:00"), 34: ("bud_04", "2027-01-11", "05:00"),
        35: ("bud_05", "2027-01-12", "05:00"), 36: ("bud_10", "2027-01-13", "05:00"), 37: ("bud_06", "2027-01-14", "05:00"),
        38: ("bud_12", "2027-01-15", "05:00"), 39: ("bud_09", "2027-01-16", "14:00"), 40: ("bud_03", "2027-01-17", "05:00"),
        41: ("bud_11", "2027-01-19", "05:00"), 42: ("bud_08", "2027-02-05", "12:00")}

# loai: PHAT = lời Đức Phật nói trong kinh; CHUYEN = kể lại chuyện trong kinh; SU = lời thiền sư
ND: dict[int, dict] = {
    29: dict(loai="PHAT", yt="Lúc khó nhất, mình tựa vào đâu?", src="Kinh Đại Bát Niết-bàn · Trường Bộ 16", doan=["dn16:2.26.1"], url="dn16", music="chuong_05",
             long="khongnhuy", y="Những ngày cuối đời, Đức Phật dặn A-nan: khi Ngài đi rồi, hãy tự làm hòn đảo cho mình và nương vào Chánh pháp.",
             note="Nếu hôm nay bạn thấy chung quanh toàn là nước, thì bên trong bạn vẫn có một chỗ đứng.",
             cta="Lúc khó nhất, điều gì đã giữ bạn lại? Kể một chữ thôi cũng được."),
    30: dict(loai="PHAT", yt="Giận xong rồi, sao hối mãi?", src="Tăng Chi Bộ 7.64", doan=["an7.64:14.3", "an7.64:14.4", "an7.64:12.2", "an7.64:12.3", "an7.64:12.4"], url="an7.64", music="cello_04",
             long="nonggian", y="Đức Phật nói cơn giận làm lòng rối tung mà lúc giận mình không hay; giận qua rồi mới thấy rát như bị lửa đốt.",
             note="Lỡ nặng lời rồi thì đừng tự đốt mình thêm. Một câu xin lỗi hôm nay cũng là một gáo nước.",
             cta="Có câu nào bạn ước mình đã không nói lúc giận? Không cần kể, chỉ cần gõ: Xin lỗi."),
    31: dict(loai="PHAT", yt="Thân đau, lòng có phải đau theo?", src="Tương Ưng Bộ 22.1", doan=["sn22.1:3.2", "sn22.1:3.5"], url="sn22.1", music="truc_03",
             long="thanbenh", y="Ông Nakulapitā già yếu, bệnh luôn, đến xin một lời dạy. Đức Phật dặn ông tập như vầy: thân bệnh, mà tâm không bệnh.",
             note="Thuốc cứ uống, thầy thuốc cứ gặp. Còn lòng mình, mỗi ngày dỗ dành một chút.",
             cta="Bạn hay người thân đang mệt? Để lại một lời chúc khoẻ cho người đọc sau bạn nhé."),
    32: dict(loai="PHAT", yt="Lúc khổ, ai mới là bạn thật?", src="Trường Bộ 31", doan=[f"dn31:26.{i}" for i in range(1, 9)], url="dn31", music="mai_02",
             long="giadinh", y="Đức Phật kể với chàng Sigāla bốn người bạn thật lòng: người giúp mình, người vui khổ có nhau, người khuyên điều hay, người biết thương mình.",
             note="Cả đời có được một người như vậy đã là giàu. Nhắn cho người ấy một câu đi bạn.",
             cta="Tên người bạn ấy bắt đầu bằng chữ gì? Gõ chữ đó thay một lời cảm ơn."),
    33: dict(loai="PHAT", yt="Muốn sống vui, bắt đầu từ đâu?", src="Kinh Phật Tự Thuyết 2.1", doan=["ud2.1:5.1", "ud2.1:5.2", "ud2.1:5.3", "ud2.1:5.4"], url="ud2.1", music="sen_01",
             long="batan", y="Bảy ngày mưa lạnh, rắn chúa Mucalinda xoè mang che cho Đức Phật. Mưa tạnh, Ngài thốt lên bài kệ về niềm vui này.",
             note="Niềm vui ấy không cần đợi trời tạnh. Lòng biết đủ, không làm đau ai, là đã vui được rồi.",
             cta="Hôm nay điều gì nhỏ xíu làm bạn vui? Viết xuống đây để tối nay đọc lại."),
    34: dict(loai="PHAT", yt="Làm ra tiền, nên chia mấy phần?", src="Trường Bộ 31", doan=["dn31:26.11", "dn31:26.12", "dn31:26.17", "dn31:26.19", "dn31:26.20", "dn31:26.21", "dn31:26.22"], url="dn31", music="truc_03",
             long="tienbac", y="Lời dạy cho người tại gia, trong bài kinh nói với chàng Sigāla: gom của như ong gom mật, rồi chia bốn phần. Đây là lời kinh, không phải lời khuyên đầu tư.",
             note="Chưa chia được bốn phần cũng không sao. Tháng này cất lại một chút, là đã bớt lo một chút.",
             cta="Trong bốn phần, phần nào khó với bạn nhất? Gõ 1 dùng, 2 làm ăn, 3 để dành."),
    35: dict(loai="PHAT", yt="Thương như mẹ giữ con một", src="Kinh Từ Bi · Kinh Tập 1.8", doan=["snp1.8:7.1", "snp1.8:7.2", "snp1.8:7.3", "snp1.8:7.4"], url="snp1.8", music="sen_01",
             long="tubi", y="Trong Kinh Từ Bi, Đức Phật lấy lòng mẹ thương con một làm thước đo cho lòng thương với hết thảy muôn loài.",
             note="Từng được ai thương như vậy, thì hôm nay mình thương lại một người khác.",
             cta="Bạn muốn gửi lòng thương này tới ai? Gõ tên gọi của người ấy: mẹ, con, chị, bạn..."),
    36: dict(loai="CHUYEN", yt="Lòng đang rối, bao giờ mới trong?", src="Theo chuyện A-nan lấy nước · Trường Bộ 16", doan=["dn16:4.24.3", "dn16:4.24.4"], url="dn16", music="chuong_05",
             long="nghinhieu", y="Suối cạn vừa bị năm trăm cỗ xe khuấy đục. A-nan ngại, Đức Phật vẫn bảo ông đi lấy nước; ông bước tới thì nước chảy trong veo. Kinh chép đó là chuyện lạ. Bài kệ là lời kênh viết theo chuyện, không phải lời Đức Phật.",
             note="Dòng suối nào cũng có lúc đục. Nó vẫn còn chảy, thì vẫn còn trong lại được.",
             cta="Lòng bạn hôm nay đang đục hay trong? Gõ một chữ thôi: Đục, hoặc Trong."),
    37: dict(loai="PHAT", yt="Của cải nào không ai lấy mất?", src="Tăng Chi Bộ 7.7", doan=["an7.7:2.7", "an7.7:2.9"], url="an7.7", music="cello_04",
             long="tienbac", y="Quan đại thần Ugga khen một người giàu có. Đức Phật bảo: của ấy còn bị lửa, nước, trộm chia phần; có bảy thứ của cải thì không: niềm tin, giới hạnh, biết thẹn, biết sợ điều sai, học hỏi, cho đi, trí tuệ.",
             note="Có những năm mình mất nhiều thứ. Đếm lại bảy thứ này, có khi bạn vẫn còn đủ.",
             cta="Trong bảy thứ, bạn đang có thứ nào nhiều nhất?"),
    38: dict(loai="CHUYEN", yt="Cho đi rồi, mình còn lại gì?", src="Theo chuyện người thợ gốm · Trung Bộ 81",
             doan=["mn81:21.7", "mn81:21.8", "mn81:21.11", "mn81:21.12", "mn81:21.19", "mn81:21.20"], url="mn81", music="mai_02",
             long="khongnhuy", y="Thời Phật Ca-diếp (vị Phật trước Đức Thích Ca), am của Ngài bị dột. Các sư gỡ mái tranh xưởng gốm nhà Ghaṭikāra; cha mẹ ông bảo cứ lấy đi. Ông vui suốt nửa tháng, và ba tháng ấy mưa không rơi vào xưởng. Bài kệ là lời kênh viết theo chuyện trong kinh.",
             note="Có khi thứ mình tưởng đã cho mất lại là thứ còn ở với mình lâu nhất.",
             cta="Lần gần nhất bạn cho đi mà thấy vui là khi nào?"),
    39: dict(loai="SU", yt="Tuổi xế rồi, còn gì để đợi?", src="Thiền sư Mãn Giác (1052–1096)", doan=[], url="", music="cello_04",
             long="trannhantong", y="Cuối năm 1096, Thiền sư Mãn Giác bệnh, gọi đại chúng lại đọc bài kệ này rồi ngồi kết già mà tịch, thọ 45 tuổi.",
             note="Đừng vội bảo mình hết mùa. Có khi cành mai ấy nở lúc mình đang ngủ.",
             cta="Năm nay bạn bao nhiêu tuổi, và đang đợi điều gì nở?"),
    40: dict(loai="PHAT", yt="Nói sao để người thương không đau?", src="Tăng Chi Bộ 5.198", doan=["an5.198:1.1", "an5.198:1.3"], url="an5.198", music="mai_02",
             long="loinoi", y="Đức Phật dạy lời lành có đủ năm điều: đúng lúc, thật, dịu dàng, có ích, và nói với lòng thương.",
             note="Người nhà mình hay nói thẳng, vì tưởng thương rồi thì không cần dịu. Hôm nay thử dịu một câu.",
             cta="Trong năm điều, bạn hay quên điều nào nhất khi nói với người nhà?"),
    41: dict(loai="CHUYEN", yt="Không có hoa, lấy gì dâng Phật?", src="Theo Kinh Đại Bát Niết-bàn · Trường Bộ 16", doan=["dn16:5.2.1", "dn16:5.2.2", "dn16:5.3.8", "dn16:5.3.9"], url="dn16", music="chuong_05",
             long="batan", y="Đêm cuối, hai cây sala nở hoa trái mùa, rơi phủ thân Đức Phật. Ngài bảo A-nan: kính Ngài cao nhất là người sống đúng theo lời dạy.",
             note="Không sắm nổi mâm lễ lớn cũng không sao. Một ngày bạn sống tử tế đã là hoa rồi.",
             cta="Hôm nay bạn dâng bông hoa nào: một lần nhịn, một lần giúp, hay một lần tha?"),
    42: dict(loai="PHAT", yt="Đêm giao thừa, bỏ lại điều gì?", src="Kinh Pháp Cú · kệ 221", doan=["dhp221:1", "dhp221:2", "dhp221:3", "dhp221:4"], url="dhp221-234", music="starry",
             long="buongbo", y="Kệ 221 mở đầu phẩm Phẫn nộ của Kinh Pháp Cú: bỏ giận, bỏ kiêu, vượt qua mọi trói buộc.",
             note="Năm cũ có gì nặng thì để lại bên này nửa đêm. Bước sang năm mới, tay mình nhẹ thôi.",
             cta="Trước giao thừa bạn muốn bỏ lại điều gì? Gõ một chữ rồi để nó ở lại đây."),
}

q = M.quick
CARDS = [
    q(29, 0, "P", "tc_dao.png", ["Lúc khó nhất,", "mình tựa vào đâu?"],
      [("!", "Hãy là hòn đảo của chính mình,"), ("!", "là chỗ nương của chính mình."), ("|", ""), ("", "Lấy Chánh pháp làm hòn đảo,"), ("", "lấy Chánh pháp làm chỗ nương.")],
      "lam", "suong", "news", scale=1.15, src=(470, 370), dy=100),
    q(30, 0, "M", "tc_thanhong.png", ["Giận xong rồi,", "sao hối mãi?"],
      [("", "Khi cơn giận đã đi qua,"), ("", "người ấy mới thấy xót,"), ("!", "như người vừa bị lửa đốt.")],
      "do", "huong", "play", scale=1.18, src=(400, 520), dy=190, text=dict(y=1136)),
    q(31, 0, "M", "tc_re.png", ["Thân đau,", "lòng có phải đau theo?"],
      [("", "Thân này hay bệnh, mong manh"), ("", "như trứng trong lớp vỏ mỏng."), ("!", "Dù thân ta có bệnh,"), ("!", "tâm ta sẽ không bệnh.")],
      "luc", "bui", "news", scale=1.18, src=(560, 480), dy=150, halo=dict(glow=.15)),
    q(32, 0, "P", "tc_hangda.png", ["Lúc khổ,", "ai mới là bạn thật?"],
      [("", "Giúp mình, vui khổ có nhau,"), ("", "khuyên điều hay, biết thương mình:"), ("|", ""), ("!", "bạn ấy, hãy giữ gìn"), ("!", "như mẹ giữ con thơ.")],
      "nau", "bui", "spec", src=(480, 460), dy=165),
    q(33, 0, "P", "tc_naga.png", ["Muốn sống vui,", "bắt đầu từ đâu?"],
      [("", "Vui thay, một mình mà biết đủ,"), ("", "đã nghe Pháp, đã thấy đường."), ("|", ""), ("!", "Vui thay, sống giữa cõi đời"), ("!", "mà không làm đau một ai.")],
      "ngoc", "suong", "news", scale=1.15, src=(470, 620), dy=130, halo=dict(rays=.25)),
    q(34, 0, "L", "bud_c026_phat_thich_ca.png", ["Làm ra tiền,", "nên chia", "mấy phần?"],
      [("", "Gom của"), ("", "như ong gom mật,"), ("", "rồi chia bốn phần:"), ("|", ""), ("!", "một để dùng,"), ("!", "hai để làm ăn,"), ("!", "một để dành"), ("!", "ngày hoạn nạn.")],
      "vang", "bui", "play", 2.1, src=(963, 225), at=(232, 300), text=dict(x=562, w=462, body_w=462, y=300, title_px=92, body_px=54, hi_px=60), halo=dict(r=300, ring=.35, glow=.5, rays=.5)),
    q(35, 0, "R", "tc_hong_lat.png", ["Thương", "đến đâu", "mới gọi", "là thương?"],
      [("", "Như mẹ liều thân"), ("", "che đứa con một,"), ("|", ""), ("!", "hãy mở lòng thương"), ("!", "không bến bờ"), ("!", "với hết thảy"), ("!", "muôn loài.")],
      "hong", "hoa", "news", 1.1, src=(611, 495), at=(807, 605), text=dict(y=200, w=500, title_px=106, body_px=58, hi_px=64)),
    q(36, 0, "L", "qa_dung.png", ["Lòng", "đang rối,", "bao giờ", "mới trong?"],
      [("", "Năm trăm cỗ xe"), ("", "vừa đi qua,"), ("", "suối cạn đục ngầu."), ("|", ""), ("!", "A-nan ôm bát"), ("!", "bước tới gần,"), ("!", "nước lại"), ("!", "chảy trong veo.")],
      "ngoc", "suong", "news", 1.2, src=(235, 250), at=(272, 300),
      seed=[[(80, 1340), (392, 1336), (396, 1478), (97, 1481)], [(421, 715), (431, 715), (443, 790), (452, 870), (458, 960), (463, 1040), (470, 1160), (476, 1300), (484, 1455), (474, 1455), (468, 1300), (462, 1160), (455, 1040), (450, 960), (445, 870), (435, 790)]],
      text=dict(x=592, w=440, body_w=440, y=290, src_2l=True, src_px=30, src_fw=600, title_px=98, body_px=54, hi_px=60), halo=dict(r=300, ring=0, glow=.35, rays=.35)),
    q(37, 0, "R", "tc_daden.png", ["Của cải", "nào không", "ai lấy mất?"],
      [("", "Lửa, nước, kẻ trộm"), ("", "không lấy được:"), ("|", ""), ("!", "lòng tin, nếp lành,"), ("!", "biết thẹn, biết sợ sai,"), ("!", "học hỏi, cho đi,"), ("!", "và trí tuệ.")],
      "tim", "bui", "play", 1.2, src=(612, 447), at=(824, 531), text=dict(title_px=98, w=520, body_px=52, hi_px=56), halo=dict(ring=0, glow=.45, rays=.5)),
    q(38, 0, "M", "tc_datnung.png", ["Cho đi rồi,", "mình còn lại gì?"],
      [("", "Nhường mái tranh cho Phật che mưa,"), ("", "xưởng gốm trống hoác nhìn trời."), ("!", "Nửa tháng lòng vui không dứt,"), ("!", "ba tháng mưa chẳng rơi vào.")],
      "dat", "bui", "spec", scale=1.25, src=(470, 560), dy=100),
    q(39, 0, "L", "su_mai.png", ["Tuổi xế rồi,", "còn gì", "để đợi?"],
      [("", "Xuân đi, trăm hoa rụng,"), ("", "xuân đến, trăm hoa nở."), ("|", ""), ("!", "Đừng bảo xuân tàn"), ("!", "là hoa rụng hết:"), ("!", "đêm qua, sân trước,"), ("!", "một cành mai.")],
      "lam", "hoa", "news", 1.2, src=(310, 494), at=(302, 533), text=dict(x=500, w=490, y=390, title_px=100, scrim=(5, 9, 26, .5, 370, 1330), src_2l=True, src_px=33, src_fw=600), halo=dict(ring=0, glow=.35, rays=.2)),
    q(40, 0, "R", "tc_ngocdung.png", ["Nói sao để", "người thương", "không đau?"],
      [("", "Nói đúng lúc,"), ("", "nói lời thật,"), ("", "nói dịu dàng,"), ("", "nói có ích,"), ("|", ""), ("!", "nói với"), ("!", "lòng thương:"), ("!", "lời ấy"), ("!", "là lời lành.")],
      "luc", "bui", "spec", 1.2, src=(692, 228), at=(790, 269), text=dict(x=62, w=460, y=240, title_px=92, body_px=56, hi_px=62), halo=dict(r=300, ring=0, glow=.4, rays=.4)),
    q(41, 0, "P", "tc_nam.png", ["Không có hoa,", "lấy gì dâng Phật?"],
      [("", "Cây sala trái mùa nở rộ,"), ("", "hoa rơi phủ khắp thân Ngài."), ("|", ""), ("!", "Nhưng sống đúng lời Ngài dạy"), ("!", "mới là dâng cúng cao nhất.")],
      "trang", "suong", "spec", scale=1.16, src=(330, 420), dy=70, text=dict(y=1010), halo=dict(rays=.15, glow=.15)),
    q(42, 0, "L", "tc_sondo.png", ["Đêm", "giao thừa,", "bỏ lại", "điều gì?"],
      [("", "Bỏ lại cơn giận,"), ("", "bỏ lại lòng kiêu,"), ("", "vượt mọi trói buộc."), ("|", ""), ("!", "Không bám níu,"), ("!", "khổ thôi"), ("!", "đuổi theo.")],
      "do", "nen", "play", 1.2, src=(235, 302), at=(217, 362), text=dict(x=592, w=440, body_w=440, y=245, title_px=90, body_px=54, hi_px=62, gap=28), halo=dict(r=300, ring=0, glow=.4, rays=.35)),
]

# 30: khói nhẹ, chỉ một phía (vai phải tượng có mép ảnh)
CARDS[1]["fx"].update(smoke=[(40, 1500, .7)])

# 39: bỏ màn tối bên phải để cành mai đầu khung hiện rõ (chữ đã có vùng tối riêng: scrim)
CARDS[10]["shade"] = "linear-gradient(180deg, rgba(5,9,26,0) 60%, rgba(5,9,26,.8) 100%)"
CARDS[13]["fx"].update(smoke=[], candles=0)
CARDS[5]["shade"] += ",linear-gradient(180deg, rgba(18,9,3,0) 74%, rgba(18,9,3,.96) 88%)"      # ảnh kho có dép: chìm vào tối
# 36, 40, 42: nửa chữ của ảnh vốn đã tối, chỉ phủ nhẹ để giữ suối, lá sen, ngọn nến
for _i, _g, _c in ((7, 270, "4,20,22"), (11, 90, "10,20,9"), (13, 270, "30,6,8")):
    CARDS[_i]["shade"] = f"linear-gradient({_g}deg, rgba({_c},.55) 0%, rgba({_c},.42) 38%, rgba({_c},0) 58%)"

# Bụi sáng không đậu lên mắt tượng (hạt rơi đúng con ngươi trông như mắt phát sáng): ô quanh hai mắt trên khung 1080x1920
MAT = {29: (415, 325, 670, 360), 30: (150, 535, 620, 720), 31: (590, 460, 990, 600), 32: (370, 480, 770, 600), 33: (410, 590, 680, 660),
       34: (170, 270, 300, 330), 35: (620, 520, 870, 620), 36: (255, 270, 365, 330), 37: (600, 490, 900, 610), 38: (260, 470, 760, 540),
       39: (230, 430, 460, 510), 40: (700, 230, 860, 280), 41: (180, 360, 440, 560), 42: (150, 290, 320, 360)}
OLD = "(.25 + .75 * clear(x, y))"
assert M.JS.count(OLD) == 1
M.JS = M.JS.replace(OLD, OLD + " * eye(x, y)") + """
function eye(x, y) { const [a, b, c, d] = T.eye; return cl((Math.max(a - x, x - c, b - y, y - d) - 15) / 50, 0, 1); }
"""


def num(c: dict) -> int:
    return int(c["id"][-2:])


def label(n: int) -> str:
    d = ND[n]
    return PD + d["src"] if d["loai"] == "PHAT" else "Thiền sư Mãn Giác · kệ Cáo tật thị chúng" if d["loai"] == "SU" else d["src"]


for _c in CARDS:
    _c.update(base=f"lo2_{num(_c)}", src_label=label(num(_c)))
    _c["text"]["eye"] = MAT[num(_c)]


def source(n: int) -> str:
    d = ND[n]
    if d["loai"] == "SU":
        return ("Nguồn: bài kệ chữ Hán của Thiền sư Mãn Giác (1052–1096), quen gọi là Cáo tật thị chúng, in trong Thơ văn Lý – Trần (Nguyễn Huệ Chi chủ biên). "
                "Kênh dịch bốn trong sáu câu từ nguyên văn: 春去百花落 / 春到百花開 / 莫謂春殘花落盡 / 庭前昨夜一枝梅. Đây là lời thiền sư, không phải lời Đức Phật.")
    src = d["src"].split(" · ", 1)[1] if d["src"].startswith("Theo chuyện") else d["src"].removeprefix("Theo ")
    ids = ", ".join(x.split(":")[1] for x in d["doan"])
    tail = "Lời Việt dịch sát nghĩa." if d["loai"] == "PHAT" else "Lời Việt kể lại theo kinh."
    return (f"Nguồn kinh: {src} (đoạn {ids}), đối chiếu Pali và bản dịch Anh của Bhikkhu Sujato (SuttaCentral, CC0): "
            f"https://suttacentral.net/{d['url']}/en/sujato. {tail}")


def sutta_check(b: dict) -> list[dict]:
    import hf_sutta  # noqa: PLC0415
    out = []
    for sid in ND[b["n"]]["doan"]:
        rows = {s["id"]: s for s in hf_sutta.fetch(sid.split(":")[0])["segments"]}
        out.append({"id": sid, "pi": rows[sid]["pi"], "en": rows[sid]["en"]})
    return out


def packaging(b: dict, nw: int) -> dict:
    n = b["n"]
    d, c = ND[n], CARDS[n - 29]
    vid, lt = LONG[d["long"]]
    de, day, slot = LICH[n]
    verse = "\n".join(x for k, x in c["lines"] if k != "|")
    phat = d["loai"] == "PHAT"
    mus = d["music"]
    mc = 'Nhạc: "Starry" Kevin MacLeod (incompetech.com), Creative Commons: By Attribution 4.0.' if mus == "starry" else "Nhạc: kênh tự soạn."
    ht = ["#Shorts", "#phậtpháp", "#anyên", "#lờiphậtdạy" if phat else "#lờihay"]
    tags = (["lời phật dạy"] if phat else ["thơ thiền"] if d["loai"] == "SU" else ["chuyện phật giáo"]) + ["phật pháp", "an yên"] + b["tags"] + [d["yt"].lower().rstrip("?")]
    desc = (f"{d['y']}\n\n{verse}\n({c['src_label']})\n\nLời nhắn của kênh: {d['note']}\n\nNghe trọn bài: {lt}\nhttps://youtu.be/{vid}\n\n"
            f"{d['cta']}\n\n{source(n)}\nHình tượng minh hoạ tạo bằng AI. {mc}\n\n" + " ".join(ht))
    assert len(d["yt"]) <= 35 and vid and lt, (n, d["yt"], vid, lt)
    assert phat or "lời phật dạy" not in " ".join(tags).lower() + c["src_label"].lower(), n
    return {"id": c["id"], "channel": "bud", "batch_id": M.BATCH, "khung": "trua", "series": "Kệ an yên", "de_goc": de, "day": day, "slot": slot, "hold": True,
            "title": d["yt"], "insight": d["y"], "channel_note": d["note"], "cta": d["cta"], "source": source(n),
            "kind": {"PHAT": "ĐÚNG KINH", "CHUYEN": "KỂ THEO KINH", "SU": "LỜI THIỀN SƯ"}[d["loai"]],
            "related_long": {"video_id": vid, "title": lt, "url": f"https://youtu.be/{vid}"},
            "description_preview": desc, "tags": tags, "tags_vi": tags, "hashtags": ht, "music": mus, "music_credit": L2.MUSIC_DESC[mus],
            "voice": False, "voice_name": None, "ai_faces": False, "duration_band": [10.0, 10.0],
            "publish": "CHƯA ĐĂNG — giữ (hold), Lead soát rồi hẹn giờ theo day/slot (UTC)"}


TAGS = {29: ["lời phật dạy lúc khó khăn", "nương tựa chính mình"], 30: ["lời phật dạy không nên tức giận", "nóng giận"], 31: ["phật dạy về bệnh tật", "lời phật dạy khi ốm"],
        32: ["phật dạy về bạn bè", "bạn thật lòng"], 33: ["phật dạy sống vui vẻ", "sống an vui"], 34: ["phật dạy về tiền bạc", "cách chia tiền"],
        35: ["kinh từ bi", "lời phật dạy về mẹ"], 36: ["truyện phật giáo", "a nan lấy nước"], 37: ["phật dạy về tiền bạc", "bảy thánh tài"],
        38: ["truyện phật giáo", "bố thí"], 39: ["mãn giác thiền sư", "cáo tật thị chúng", "thơ thiền ngày xuân"], 40: ["phật dạy cách nói chuyện", "phật dạy khẩu nghiệp"],
        41: ["phật nhập niết bàn", "cây sala"], 42: ["lời phật dạy đêm giao thừa", "lời phật dạy năm mới"]}


def base_card(cid: str) -> dict:
    n = int(cid[-2:])
    d, c = ND[n], CARDS[n - 29]
    mod = SimpleNamespace(KHO={cid: {"loi_viet": [x for k, x in c["lines"] if k != "|"]}}, sutta_check=sutta_check, packaging=packaging)
    return dict(id=c["id"], n=n, kho=cid, title=c["title"], yt=d["yt"], src=d["src"], inspired=d["loai"] != "PHAT", dur=10.0, music=d["music"],
                voice=None, note=d["note"], khung="trua", tags=TAGS[n], mod=mod)


M.base_card = base_card
_check = K.overflow_check
_hf = K.hf
K.hf = lambda job, args, timeout=1800: _hf(job, args, 240 if args.startswith("check") else timeout)      # soát tràn chữ hay treo khi máy tải nặng


def overflow_check(job: Path, dur: float) -> dict:
    """Máy quá tải thì bước soát tràn chữ có thể hết giờ: ghi ok=None để soát lại bằng --check, không bỏ dở cả lô."""
    try:
        return _check(job, dur)
    except subprocess.TimeoutExpired:
        return {"ok": None, "raw": "hết giờ"}


K.overflow_check = overflow_check


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ids", nargs="*", type=int)
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--snap", nargs="+", type=float)
    ap.add_argument("--check", action="store_true", help="soát lại tràn chữ của job đã dựng, ghi vào .render.json")
    ap.add_argument("--reuse-img", action="store_true")
    a = ap.parse_args()
    ms = [ND[num(c)]["music"] for c in CARDS]
    assert all(x != y for x, y in zip(ms, ms[1:])), ("nhạc trùng liền nhau", ms)
    for c in CARDS:
        if a.ids and num(c) not in a.ids:
            continue
        if a.snap:
            print(*M.snap(c, a.snap, a.reuse_img), sep="\n", flush=True)
        elif a.check:
            f = K.OUT / f"{c['id']}.render.json"
            rep = json.loads(f.read_text(encoding="utf-8"))
            rep["check"] = overflow_check(K.JOBS / c["id"], 10.0)
            f.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(c["id"], rep["check"], flush=True)
        elif a.render:
            if not a.ids and (K.OUT / f"{c['id']}.mp4").exists():
                continue
            if shutil.disk_usage(ROOT).free < 5 << 30:
                raise SystemExit(f"đĩa còn dưới 5 GB, dừng trước {c['id']}")
            print(json.dumps(M.render(c, a.reuse_img), ensure_ascii=False), flush=True)
        else:
            b = base_card(c["base"])
            nw = M.check_text(c, b)
            packaging(b, nw)
            print(c["id"], *LICH[num(c)], f"{nw} chữ", b["yt"], c["src_label"], c["fig"]["img"], len(sutta_check(b)), sep=" | ")


if __name__ == "__main__":
    main()

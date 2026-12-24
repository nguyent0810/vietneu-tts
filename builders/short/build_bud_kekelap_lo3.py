"""Lô 3 Short BUD "thẻ kệ lặp vòng" — 14 thẻ (bud_kekelap_18..31), đăng 08–16/01/2027.

Cùng khuôn lô 2 (build_bud_kekelap_lo2.py: 6 kiểu thẻ, lời nhắn của kênh, nhạc tự soạn, 5/14 bài có giọng Thục Đoan),
dùng lại nguyên hàm dựng HTML / giọng / nhạc / render / QA của lô 1 + lô 2. Khác lô 2:
  * đề chọn theo nhu cầu tìm kiếm (bản tin Oracle 19–20/12, output/cl_staging/briefs/bud.md): lúc khó khăn, bị chửi
    mắng thì im lặng, buông bỏ, nhớ người cũ, sân hận, mất ngủ, cha mẹ, nghiệp, vô thường cuối năm, tha thứ;
  * CHỈ kệ có số kinh (không thẻ CẢM HỨNG); không lặp kệ/đề của lô 1 + lô 2; 11 kệ lấy từ kho_ke, 3 kệ mới (EXTRA)
    đối chiếu hf_sutta lúc dựng (trường sutta_check của plan);
  * packaging có `day` (ngày đăng), `slot: null` (Lead chọn khung trống lúc đăng), `hold: true`;
  * music xoay lệch pha so với lô 2 (kiểu thẻ không còn đi cặp cố định với một bài nhạc).

    .venv/bin/python builders/short/build_bud_kekelap_lo3.py                       # job HTML + TTS + plan + packaging
    .venv/bin/python builders/short/build_bud_kekelap_lo3.py --render              # + render tuần tự từng bài
    .venv/bin/python builders/short/build_bud_kekelap_lo3.py --render --ids bud_kekelap_22
    .venv/bin/python builders/short/build_bud_kekelap_lo3.py --sheet               # tờ khung 168 px cho Lead

Không đăng gì. Ra: output/cl_staging/bud/out/<id>.mp4 (+ _sheet_1s / _168 / _loop / .render.json),
plan output/cl_staging/bud/plan_kekelap_lo3.json, sidecar output/cl_staging/bud/packaging/<id>.json,
tờ khung output/cl_staging/bud/out/bud_kekelap_lo3_sheet_168.jpg.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "builders" / "short"))
sys.path.insert(0, str(ROOT))
import build_bud_kekelap as K  # noqa: E402
import build_bud_kekelap_lo2 as L2  # noqa: E402

BUD, OUT, PKG, JOBS = K.BUD, K.OUT, K.PKG, K.JOBS
PLAN = BUD / "plan_kekelap_lo3.json"
BATCH = "bud_kekelap_lo3"
FPS = K.FPS

K.IMG.update({"ban": (f"{L2.G}/lib142_lo2/out/lib04_ban_kinh_go_trong_916.png", None)})

# Kệ mới (ngoài kho_ke). Lời Việt dịch sát từng câu Pali/Sujato; `doan` = đúng các đoạn SuttaCentral đã dịch.
EXTRA = {
    "n01": {"loai": "ĐÚNG KINH", "nguon_the": "Kinh Pháp Cú · kệ 127, 165",
            "pali": "Attanā akataṁ pāpaṁ, attanāva visujjhati",
            "url": "https://suttacentral.net/dhp116-128/en/sujato và https://suttacentral.net/dhp157-166/en/sujato",
            "tinh_than": "Nghiệp là việc tự mình làm: không nơi nào trốn được, và cũng chỉ tự mình gột sạch được mình.",
            "doan": ["dhp127:1", "dhp127:2", "dhp127:3", "dhp127:4", "dhp165:1", "dhp165:2", "dhp165:3", "dhp165:4"],
            "loi_viet": ["Lên giữa trời, xuống giữa biển,", "hay trốn vào khe núi sâu,", "khắp mặt đất không có chỗ",
                         "thoát được nghiệp ác mình làm.", "Tự mình làm điều ác,", "tự mình nhuốm bẩn mình.",
                         "Tự mình không làm ác,", "tự mình làm sạch mình."],
            "cau_nhan": "tự mình làm sạch mình."},
    "n02": {"loai": "ĐÚNG KINH", "nguon_the": "Kinh Tăng Chi · 3.35 (Kinh Hatthaka)",
            "pali": "Upasanto sukhaṁ seti, santiṁ pappuyya cetaso",
            "url": "https://suttacentral.net/an3.35/en/sujato",
            "tinh_than": "Đêm đông Đức Phật nằm trên lá vẫn ngủ an, vì lòng không còn lửa tham, sân, si thiêu đốt.",
            "doan": ["an3.35:8.1", "an3.35:8.2", "an3.35:8.3", "an3.35:8.4", "an3.35:9.1", "an3.35:9.2", "an3.35:9.3",
                     "an3.35:9.4"],
            "loi_viet": ["Bậc đã tắt hết lửa lòng", "lúc nào cũng ngủ an.", "Dục lạc không bám được vào,",
                         "mát lành, không còn vướng bận.", "Cắt hết mọi sợi dây níu kéo,", "gỡ nỗi lo nặng trong tim,",
                         "người tâm lặng ngủ an giấc,", "vì lòng đã tìm được bình yên."],
            "cau_nhan": "người tâm lặng ngủ an giấc,"},
    "n03": {"loai": "ĐÚNG KINH", "nguon_the": "Kinh Pháp Cú · kệ 347–348",
            "pali": "Muñca pure muñca pacchato, majjhe muñca bhavassa pāragū",
            "url": "https://suttacentral.net/dhp334-359/en/sujato",
            "tinh_than": "Buông cái đã qua, cái chưa tới và cả bây giờ: người trí cắt lưới mình tự giăng mà đi.",
            "doan": ["dhp347:1", "dhp347:2", "dhp347:3", "dhp347:4", "dhp348:1", "dhp348:2", "dhp348:3", "dhp348:4"],
            "loi_viet": ["Kẻ say đắm trôi theo dòng ái", "như nhện mắc lưới tự giăng.", "Người trí cắt lưới ấy mà đi,",
                         "không luyến tiếc, bỏ hết khổ đau.", "Buông cái đã qua, buông cái chưa tới,",
                         "buông cả bây giờ, sang tới bờ kia.", "Tâm được thả ra khắp mọi nơi,",
                         "không còn trở lại sinh và già."],
            "cau_nhan": "Buông cái đã qua, buông cái chưa tới,"},
}
KHO = {**L2.KHO, **EXTRA}
# Kho ghi thiếu đoạn: lời k25 có dòng "áo quần, chăn gối, tắm gội" (an4.63:4.4–4.5).
DOAN_FIX = {"k25": ["an4.63:3.1", "an4.63:3.2", "an4.63:3.3", "an4.63:3.4", "an4.63:4.1", "an4.63:4.2", "an4.63:4.3",
                    "an4.63:4.4", "an4.63:4.5", "an4.63:4.6"]}
# Kệ đã dùng ở lô 1 (dhp133–134, mn131 = k13, dhp121–122) + lô 2 (kho_id trong plan_kekelap_lo2.json).
USED_LO12 = {"k13", "k14", "k32", "c05", "k06", "k30", "k33", "k02", "k05", "c07", "k18", "k23", "k19", "k27", "k34"}
USED_UID_LO1 = {"dhp133", "dhp134", "dhp121", "dhp122", "mn131"}

LONG = {**L2.LONG,
        "khongnhuy": ("gdtYI1OImjM", "Khi Mọi Chuyện Không Như Ý: 5 Điều Phật Dạy Để Lòng Nhẹ Lại"),
        "thucgiac": ("NA8eovOEbTA", "Thức Giấc Lúc 2–3 Giờ Sáng? Nằm Yên Nghe Chuyện Những Đêm Đức Phật Một Mình Giữa Rừng"),
        "chame": ("vTIurwknM9U", "Lời Phật Dạy Về Cha Mẹ: Cõng Cha Mẹ Trăm Năm Vẫn Chưa Trả Hết Ơn (Theo Đúng Kinh Điển)"),
        "nhanqua": ("5_DNjpFfO38", "Luật Nhân Quả Theo Đúng Lời Phật: Nghiệp Là Gì? Có Phải Chuyện Gì Cũng Do Kiếp Trước?"),
        "dhaniya": ("fWR4qBvkJOk", "Nghe Mưa Trước Khi Ngủ: \"Mái Nhà Ta Đã Lợp, Trời Cứ Mưa\" | Kinh Phật Nghe Ngủ"),
        "voisaunga": ("mnIDTWESmK8", "Truyện Tiền Thân Đức Phật Tập 2: Voi Sáu Ngà Tự Cưa Ngà – 5 Câu Chuyện Về Nhẫn Nhục"),
        "nonggian": ("IMwIXmPn3cA", "Lời Phật Dạy Về Sự Nóng Giận: Món Quà Không Nhận, Năm Cách Dập Tắt Cơn Giận (Theo Đúng Kinh Điển)"),
        "nanda": ("", "Nan Đà (Long BUD phát 13/01/2027)"),
        "giadinh": ("GSBb7yLEx5U", "Nghe Trước Khi Ngủ: Vì Sao Càng Thương Lại Càng Làm Khổ Nhau — Lời Phật Dạy Giữ Bình Yên Trong Nhà"),
        }

DAY = {"18": "2027-01-08", "19": "2027-01-09", "20": "2027-01-10", "21": "2027-01-11", "22": "2027-01-11",
       "23": "2027-01-12", "24": "2027-01-12", "25": "2027-01-13", "26": "2027-01-13", "27": "2027-01-14",
       "28": "2027-01-15", "29": "2027-01-15", "30": "2027-01-16", "31": "2027-01-16"}

# id, khung, kho, kiểu, ảnh+crop, nhạc, tiêu đề thẻ (2 dòng), tiêu đề YT (≤35), lời nhắn, giọng (câu đọc), Long, CTA.
CARDS = [
    dict(id="bud_kekelap_18", khung="sang", kho="k31", variant="giay", img="son", crop=(110, 250, 970, 1110), music="truc_03",
         title=["Gặp chuyện khó,", "sao lòng đau gấp đôi?"], yt="Gặp chuyện khó, sao đau gấp đôi?",
         note="Chuyện khó hôm qua đã là một mũi tên. Sáng nay, mình đừng tự bắn thêm mũi thứ hai bằng lo lắng nữa.",
         voice="Như người trúng một mũi tên, mà không trúng mũi thứ hai.", long="khongnhuy",
         cta="Bạn đang mang mũi tên nào? Gõ A nếu là công việc, B nếu là sức khoẻ, C nếu là chuyện nhà."),
    dict(id="bud_kekelap_19", khung="toi", kho="k28", variant="trang", img=None, crop=None, music="chuong_05",
         title=["Không ai hiểu mình,", "đi một mình có sao không?"], yt="Không ai hiểu mình, phải làm sao?",
         note="Đêm nay nếu thấy mình một mình, cũng không sao. Voi lớn vẫn đi vững giữa rừng sâu, bạn cũng vậy.",
         voice=None, long="thucgiac",
         cta="Nếu đêm nay bạn thấy cô đơn, viết \"Con vẫn ổn\". Người đọc được sẽ biết họ không một mình."),
    dict(id="bud_kekelap_20", khung="sang", kho="k25", variant="nga", img="hang", crop=(470, 380, 1070, 1055), music="sen_01",
         title=["Cha mẹ già rồi,", "con làm gì cho đủ?"], yt="Cha mẹ già, con làm gì cho đủ?",
         note="Sáng nay, gọi về cho cha mẹ một cuộc, hỏi một câu đã ăn sáng chưa. Vậy là đã bắt đầu báo hiếu.",
         voice="Cha mẹ được gọi là Phạm Thiên, là những người thầy đầu tiên.", long="chame",
         cta="Gõ \"Con thương cha mẹ\" nếu sáng nay bạn sẽ gọi về nhà. Còn cha mẹ là còn phúc."),
    dict(id="bud_kekelap_21", khung="sang", kho="n01", variant="nuoc", img="den", crop=(420, 460, 860, 900), music="mai_02",
         title=["Làm điều ác rồi,", "trốn nghiệp được không?"], yt="Nghiệp ác có trốn được không?",
         note="Nghiệp không phải ai đó đang chờ phạt bạn. Hôm nay làm một việc lành, là tự mình gột sạch mình.",
         voice=None, long="nhanqua",
         cta="Hôm nay bạn sẽ làm một việc lành nào? Viết một chữ thôi: cho, giúp, nhường, xin lỗi..."),
    dict(id="bud_kekelap_22", khung="toi", kho="n02", variant="nen", img="hat", crop=(0, 800, 1080, 1660), music="starry",
         title=["Đêm nằm trằn trọc,", "làm sao cho ngủ yên?"], yt="Đêm cứ trằn trọc, sao ngủ yên?",
         note="Đêm nay, đặt chuyện ngày mai xuống một chút. Thở chậm, buông vai, giấc ngủ sẽ tự tìm đến.",
         voice="Người tâm lặng ngủ an giấc, vì lòng đã tìm được bình yên.", long="dhaniya",
         cta="Bạn hay thức vì điều gì? Gõ 1 nếu lo tiền bạc, 2 nếu lo gia đình, 3 nếu nghĩ chuyện cũ."),
    dict(id="bud_kekelap_23", khung="sang", kho="k17", variant="giay", img="da", crop=(270, 330, 1030, 1090), music="truc_03",
         title=["Bị chửi mắng,", "nên cãi lại hay im lặng?"], yt="Bị chửi mắng, cãi lại hay im?",
         note="Hôm nay có ai nói nặng bạn, không cần đáp trả. Im lặng mà lòng vững, là bạn đã thắng.",
         voice="Ta sẽ nhẫn chịu lời thô ác, vì đời nhiều người sống chẳng lành.", long="voisaunga",
         cta="Gõ \"Con nhẫn được\" nếu hôm nay bạn chọn không cãi lại. Một chữ thôi cũng là một lần thắng mình."),
    dict(id="bud_kekelap_24", khung="toi", kho="k10", variant="dem", img="dong", crop=(0, 0, 1080, 980), music="cello_04",
         title=["Bị nói nặng mà im lặng,", "có phải là thua?"], yt="Im lặng có phải là thua?",
         note="Ai to tiếng với bạn hôm nay, cứ để họ réo rắt như suối nhỏ. Đêm nay, lòng bạn là sông lớn, lặng lẽ trôi.",
         voice=None, long="loinoi",
         cta="Hôm nay bạn giống suối nhỏ hay sông lớn? Gõ \"Suối\" hoặc \"Sông\", thành thật thôi."),
    dict(id="bud_kekelap_25", khung="sang", kho="k11", variant="nga", img="mo", crop=(630, 160, 1070, 655), music="sen_01",
         title=["Giận quá,", "làm sao để không bùng lên?"], yt="Giận quá, làm sao hạ hoả?",
         note="Ai làm bạn nóng giận hôm nay, hít một hơi trước khi nói. Ghìm được cơn giận, bạn là người cầm lái.",
         voice=None, long="nonggian",
         cta="Bạn hay nổi giận vì điều gì nhất? Gõ A nếu vì người nhà, B nếu vì công việc, C nếu vì kẹt xe."),
    dict(id="bud_kekelap_26", khung="toi", kho="k03", variant="trang", img=None, crop=None, music="chuong_05",
         title=["Chia tay rồi,", "sao vẫn nhớ người cũ?"], yt="Chia tay rồi, sao vẫn còn nhớ?",
         note="Nhớ người cũ là vì mình đã từng thương thật. Đêm nay, cho lòng nhớ một chút, rồi đặt xuống.",
         voice=None, long="nanda",
         cta="Bạn đã buông được mấy phần? Gõ một số từ 1 đến 10. Một tháng sau đọc lại, bạn sẽ thấy mình đã đi xa."),
    dict(id="bud_kekelap_27", khung="toi", kho="k08", variant="nen", img="ban", crop=(0, 60, 1080, 920), music="starry",
         title=["Người làm mình đau,", "có nên tha thứ không?"], yt="Có nên tha thứ người làm mình đau?",
         note="Tha thứ không phải để người kia đúng. Là để đêm nay, chính bạn được ngủ yên.",
         voice="Chỉ lòng không hận mới làm hận lắng, đó là luật có tự ngàn xưa.", long="tonthuong",
         cta="Gõ \"Con buông hận\" trước khi ngủ. Không cần nói tên ai, chỉ cần lòng mình biết."),
    dict(id="bud_kekelap_28", khung="sang", kho="k24", variant="nuoc", img="mo", crop=(650, 180, 1080, 610), music="mai_02",
         title=["Phúc lớn nhất đời người,", "nằm ở đâu?"], yt="Phúc lớn nhất đời người ở đâu?",
         note="Phúc của bạn có khi đang ngồi ngay bên mâm cơm. Hỏi han cha mẹ, ôm con một cái, vậy là đủ.",
         voice=None, long="giadinh",
         cta="Bạn thấy phúc nhất khi nào? Gõ A nếu bên cha mẹ, B nếu bên con cái, C nếu làm xong việc yên ổn."),
    dict(id="bud_kekelap_29", khung="toi", kho="k20", variant="dem", img="da", crop=(0, 160, 1080, 1140), music="cello_04",
         title=["Thêm một năm trôi qua,", "mình đã sống sâu chưa?"], yt="Một năm trôi, mình sống sâu chưa?",
         note="Năm cũ sắp hết, đừng tiếc những ngày đã trôi. Chỉ cần đêm nay sống tỉnh, một ngày cũng đủ quý.",
         voice=None, long="vothuong",
         cta="Năm nay điều gì đáng nhớ nhất với bạn? Viết một chữ thôi: khoẻ, con, nhà, bạn..."),
    dict(id="bud_kekelap_30", khung="sang", kho="k15", variant="giay", img="dong", crop=(140, 40, 940, 840), music="truc_03",
         title=["Hơn thua với người,", "rốt cuộc được gì?"], yt="Hơn thua với người, được gì?",
         note="Hôm nay không cần hơn ai. Chỉ cần tốt hơn chính mình hôm qua một chút.",
         voice=None, long="batphong",
         cta="Hôm nay bạn muốn thắng thói quen nào của mình? Gõ A nếu là nóng nảy, B nếu là lười, C nếu là lo nghĩ."),
    dict(id="bud_kekelap_31", khung="toi", kho="n03", variant="trang", img=None, crop=None, music="chuong_05",
         title=["Biết là nên buông,", "sao mãi không buông được?"], yt="Sao mãi không buông được?",
         note="Đêm nay chưa buông hết cũng không sao. Mở bàn tay ra một chút, đặt xuống một chuyện thôi, rồi ngủ.",
         voice=None, long="buongbo",
         cta="Đêm nay bạn đặt xuống chuyện gì? Gõ A nếu chuyện cũ, B nếu chuyện một người, C nếu chuyện tiền."),
]


# ---------------------------------------------------------------- nội dung
def stanzas(c: dict) -> list[list[str]]:
    k = KHO[c["kho"]]
    nhan = k["cau_nhan"].strip()
    lines = list(k["loi_viet"])
    hit = [i for i, x in enumerate(lines) if x.strip() == nhan]
    assert hit, (c["id"], nhan)
    lines[hit[-1]] = "!" + lines[hit[-1]]          # câu nhấn lặp (điệp khúc k03) -> chỉ nhấn lần cuối
    return [lines[:4], lines[4:]]


def card(c: dict) -> dict:
    k = KHO[c["kho"]]
    return {**c, "stanzas": stanzas(c), "src": k["nguon_the"], "pali": k["pali"], "inspired": False,
            "kicker": "Lời Phật dạy", "dur": L2.VOICE_DUR if c["voice"] else 10.0}


def doan(kid: str) -> list[str]:
    return DOAN_FIX.get(kid) or KHO[kid]["doan"]


def sutta_check(c: dict) -> list[dict]:
    """Đối chiếu từng đoạn với SuttaCentral (hf_sutta: Pali + Sujato). Đoạn kho đã có Pali thì phải khớp."""
    import hf_sutta  # noqa: PLC0415
    k = KHO[c["kho"]]
    out = []
    for sid in doan(c["kho"]):
        rec = hf_sutta.fetch(sid.split(":")[0])
        rows = {s["id"]: s for s in rec["segments"]}
        assert sid in rows, (c["id"], sid)
        ref = next((x for x in k.get("sutta_check") or [] if x["id"] == sid), None)
        if ref:
            assert ref["pi"].strip() == rows[sid]["pi"].strip(), (c["id"], sid, "Pali lệch kho")
        out.append({"id": sid, "pi": rows[sid]["pi"], "en": rows[sid]["en"]})
    return out


def words(c: dict) -> int:
    return L2.words(c)


# ---------------------------------------------------------------- packaging + plan
def packaging(c: dict, nw: int) -> dict:
    k = KHO[c["kho"]]
    vid, ltitle = LONG[c["long"]]
    verse = "\n".join(K.plain(x) for st in c["stanzas"] for x in st)
    series = L2.SERIES[c["khung"]]
    intro = f"{series}. {k['tinh_than']}"
    srcline = (f"Nguồn kinh: {c['src']}, đối chiếu Pali và bản dịch Anh của Bhikkhu Sujato (SuttaCentral, CC0): {k['url']}. "
               "Lời Việt dịch sát nghĩa.")
    music = c["music"]
    mcredit = ("Nhạc: \"Starry\" Kevin MacLeod (incompetech.com), Creative Commons: By Attribution 4.0." if music == "starry"
               else "Nhạc: kênh tự soạn.")
    voice_line = "\nGiọng đọc: giọng đọc tổng hợp (TTS) của kênh." if c["voice"] else ""
    tagk = ["lời hay đầu ngày", "bình an buổi sáng"] if c["khung"] == "sang" else ["kệ trước khi ngủ", "ngủ ngon", "bình an buổi tối"]
    tags = ["lời phật dạy", "phật pháp", "an yên"] + tagk + [c["yt"].lower().rstrip("?")]
    hashtags = ["#Shorts", "#phậtpháp", "#anyên", "#lờiphậtdạy"] + (["#lờihayđầungày"] if c["khung"] == "sang" else ["#ngủngon"])
    long_block = f"Nghe trọn bài: {ltitle}\nhttps://youtu.be/{vid}\n\n" if vid else ""
    desc = (f"{intro}\n\n{verse}\n({c['src']})\n\nLời nhắn của kênh: {c['note']}\n\n"
            f"{long_block}{c['cta']}\n\n{srcline}\n{mcredit}{voice_line}\n\n" + " ".join(hashtags))
    assert len(c["yt"]) <= 35, (c["yt"], len(c["yt"]))
    assert "suttacentral.net" in srcline
    rl = {"video_id": vid, "title": ltitle, "url": f"https://youtu.be/{vid}" if vid else ""}
    if not vid:
        rl["note"] = "Long chưa có id: Lead điền video_id + thêm dòng 'Nghe trọn bài' vào mô tả khi Long đã hẹn giờ."
    return {"id": c["id"], "channel": "bud", "batch_id": BATCH, "exp": "BUD-kekelap-lo3", "khung": c["khung"], "series": series,
            "day": DAY[c["id"][-2:]], "slot": None, "hold": True,
            "title": c["yt"], "insight": intro, "channel_note": c["note"], "cta": c["cta"],
            "source": srcline, "kind": k["loai"], "related_long": rl,
            "description_preview": desc, "tags": tags, "tags_vi": tags, "hashtags": hashtags,
            "music": music, "music_credit": L2.MUSIC_DESC[music] if music != "starry" else
            "\"Starry\" Kevin MacLeod (incompetech.com), CC BY 4.0",
            "voice": bool(c["voice"]), "voice_name": "Thục Đoan (VieNeu v3, giọng kể BUD)" if c["voice"] else None,
            "media_credits": ([{"kind": "ai", "credit": "Ảnh tượng Phật minh hoạ AI (kho BUD, GrokBot)"}] if c["img"] else []),
            "ai_faces": False, "ai_realistic": bool(c["img"]) and c["variant"] != "giay",
            "duration_band": [c["dur"], c["dur"]], "device": f"kekelap_{c['variant']}", "words_on_card": nw,
            "publish": "CHƯA ĐĂNG — giữ (hold), Lead chọn khung trống và hẹn giờ theo `day`"}


def plan_row(c: dict, nw: int, sutta: list[dict], v: dict | None) -> dict:
    return {"id": c["id"], "series": "bud", "lane": "ke_lap_vong", "khung": c["khung"], "day": DAY[c["id"][-2:]],
            "style": f"kekelap_{c['variant']}", "batch_id": BATCH, "test_cell": "bud_kekelap_lo3",
            "format_subtag": "dense_card_loop" + ("_voice" if v else ""),
            "hook_type": "cau_hoi_doi_thuong", "narrative_structure": "the_tinh_lap_vong",
            "kho_id": c["kho"], "kind": KHO[c["kho"]]["loai"], "title": c["yt"], "card_title": " ".join(c["title"]),
            "script": [K.plain(x) for st in c["stanzas"] for x in st], "channel_note": c["note"],
            "src": c["src"], "sub_src": c["pali"], "words_on_card": nw, "read_time_s": [round(nw / 4, 1), round(nw / 3, 1)],
            "dur": c["dur"], "tts": bool(v), "voice_lines": v["lines"] if v else [], "voice_spec": v["spec"] if v else None,
            "bgm": c["music"], "bgm_file": L2.MUSIC[c["music"]][0],
            "img": K.IMG[c["img"]][0] if c["img"] else None, "img_kind": "ai" if c["img"] else "css_svg",
            "sutta_check": sutta, "related_long": LONG[c["long"]][0] or None,
            "job": f"hyperframes_short/jobs/{c['id']}", "out": f"output/cl_staging/bud/out/{c['id']}.mp4"}


def build(c: dict, render: bool) -> dict:
    job = JOBS / c["id"]
    job.mkdir(parents=True, exist_ok=True)
    (job / "hyperframes.json").write_text(json.dumps({"paths": {"blocks": ".", "components": "components", "assets": "assets"}}))
    (job / "index.html").write_text(L2.compose(c, job), encoding="utf-8")
    nw = words(c)
    sutta = sutta_check(c)
    v = L2.tts(c, job)
    rep: dict = {"id": c["id"], "khung": c["khung"], "variant": c["variant"], "music": c["music"], "words_on_card": nw, "dur": c["dur"]}
    if v:
        rep["voice"] = {"dur_s": v["manifest"]["duration_s"], "qa_failed": v["manifest"]["n_failed_qa"]}
    PKG.mkdir(parents=True, exist_ok=True)
    (PKG / f"{c['id']}.json").write_text(json.dumps(packaging(c, nw), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    row = plan_row(c, nw, sutta, v)
    if render:
        OUT.mkdir(parents=True, exist_ok=True)
        silent = job / "silent.mp4"
        p = K.hf(job, f'render . --output "{silent}" --quality looks --fps {FPS} --quiet', 3600)
        if p.returncode or not silent.exists():
            raise SystemExit(f"render lỗi {c['id']}: {(p.stderr or p.stdout)[-1500:]}")
        bed = job / "bgm_loop.wav"
        rep["music_loop"] = L2.music_bed(c, bed)
        final = bed
        if v:
            final = job / "mix.wav"
            rep["mix"] = L2.mix_voice(bed, v, final, c["dur"])
        mp4 = OUT / f"{c['id']}.mp4"
        rep["audio"] = K.mux(silent, final, mp4, c["dur"])
        probe = json.loads(K.sh(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,nb_frames:format=duration",
                                 "-of", "json", str(mp4)]).stdout)
        rep["probe"] = probe
        rep["loop"] = K.review_assets(c, mp4)
        rep["check"] = K.overflow_check(job, c["dur"])
        for f in (silent, bed, job / "mix.wav"):
            f.unlink(missing_ok=True)
        (OUT / f"{c['id']}.render.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return row | {"report": rep}


# ---------------------------------------------------------------- tờ khung 168 px cho Lead
def contact_sheet() -> Path:
    cards = [card(c) for c in CARDS]
    tw, th = 168, 299
    cols = 7
    pad = 64
    sheet = Image.new("RGB", (cols * (tw + 8) + 8, 2 * (th + pad) + 34), "white")
    d = ImageDraw.Draw(sheet)
    try:
        fnt = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 11)
        big = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 15)
    except OSError:
        fnt = big = ImageFont.load_default()
    d.text((8, 8), "BUD thẻ kệ lô 3 (08–16/01/2027) · khung 168 px, t = dur/2 · thứ tự id = thứ tự đăng", fill="black", font=big)
    for i, c in enumerate(cards):
        x0, y0 = 8 + (i % cols) * (tw + 8), 34 + (i // cols) * (th + pad)
        mp4 = OUT / f"{c['id']}.mp4"
        if mp4.exists():
            sheet.paste(K.grab(mp4, c["dur"] / 2, tw).resize((tw, th)), (x0, y0))
        else:
            d.rectangle([x0, y0, x0 + tw, y0 + th], outline="red")
            d.text((x0 + 6, y0 + 6), "chưa render", fill="red", font=fnt)
        meta = [f"{c['id'][-2:]} · {DAY[c['id'][-2:]][5:]} · {c['khung']} · {c['variant']}" + (" · GIỌNG" if c["voice"] else ""),
                c["yt"][:30], c["src"][:30]]
        for j, t in enumerate(meta):
            d.text((x0, y0 + th + 3 + j * 14), t, fill=(160, 30, 30) if j == 0 else "black", font=fnt)
    out = OUT / "bud_kekelap_lo3_sheet_168.jpg"
    sheet.save(out, quality=90)
    return out


def check_rotation() -> None:
    seq = [card(c) for c in CARDS]
    assert [c["id"] for c in seq] == [f"bud_kekelap_{i}" for i in range(18, 32)]
    for a, b in zip(seq, seq[1:]):
        assert a["variant"] != b["variant"], (a["id"], b["id"], "cùng kiểu liền nhau")
        assert a["music"] != b["music"], (a["id"], b["id"], "cùng nhạc liền nhau")
        assert a["img"] is None or a["img"] != b["img"], (a["id"], b["id"], "cùng ảnh liền nhau")
    for kh in ("sang", "toi"):
        s = [x for x in seq if x["khung"] == kh]
        for a, b in zip(s, s[1:]):
            assert a["variant"] != b["variant"] and a["music"] != b["music"], (a["id"], b["id"])
    assert sum(1 for x in seq if x["voice"]) == 5
    used = [x["kho"] for x in seq]
    assert len(set(used)) == 14 and not set(used) & USED_LO12, used
    assert all(KHO[k]["loai"] != "CẢM HỨNG" for k in used)
    uids = {s.split(":")[0] for k in used for s in doan(k)}
    assert not uids & USED_UID_LO1, uids & USED_UID_LO1
    from collections import Counter
    assert Counter(DAY.values()) == Counter({"2027-01-08": 1, "2027-01-09": 1, "2027-01-10": 1, "2027-01-11": 2,
                                             "2027-01-12": 2, "2027-01-13": 2, "2027-01-14": 1, "2027-01-15": 2,
                                             "2027-01-16": 2})
    for x in seq:
        if x["long"] == "nanda":
            assert DAY[x["id"][-2:]] >= "2027-01-13", x["id"]
        if x["long"] == "dhaniya":
            assert DAY[x["id"][-2:]] >= "2027-01-09", x["id"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--sheet", action="store_true")
    a = ap.parse_args()
    check_rotation()
    if a.sheet:
        print(contact_sheet())
        return
    rows = json.loads(PLAN.read_text(encoding="utf-8")) if PLAN.exists() else []
    byid = {r["id"]: r for r in rows}
    for c0 in CARDS:
        if a.ids and c0["id"] not in a.ids:
            continue
        c = card(c0)
        nw = words(c)
        assert 50 <= nw <= 100, (c["id"], nw)
        row = build(c, a.render)
        byid[c["id"]] = row
        PLAN.write_text(json.dumps([byid[x["id"]] for x in CARDS if x["id"] in byid], ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")
        print(json.dumps(row["report"], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

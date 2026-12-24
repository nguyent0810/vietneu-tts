"""Lô 2 Short BUD "thẻ kệ lặp vòng" — chạy thử 14 ngày (bud_kekelap_04..17), PO đã duyệt ý tưởng 18/12/2026.

Hai khung: SÁNG "Lời hay đầu ngày" (nền sáng, lời nâng đỡ để bắt đầu ngày) và TỐI "Kệ an yên trước khi ngủ" (nền tối).
Thứ tự id = thứ tự đăng đề xuất (ngày 1 sáng 04, tối 05; ngày 2 sáng 06, tối 07 ...); Lead tự hẹn giờ (`slot` để trống).

Khác lô 1 (build_bud_kekelap.py, dùng lại hàm render/âm thanh/tờ khung của nó) để giảm rủi ro "inauthentic content":
  * mỗi thẻ có MỘT câu "Lời nhắn của kênh" (giọng ấm, vỗ về) tách khỏi lời kệ, có nhãn riêng, chữ không chân;
  * 6 biến thể thiết kế xoay vòng, không hai bài liền nhau cùng kiểu: nga / nuoc / giay (giấy dó + mực, mới) cho
    sáng; dem / trang (trăng trên hồ, mới) / nen (ánh nến trong chùa, mới) cho tối;
  * nhạc: 4 bài tự soạn mới (compose_bud_kekelap_bgm.py) + sen_01 + Starry, không hai bài liền nhau cùng nhạc;
  * 5/14 bài có giọng đọc chậm Thục Đoan (giọng kể BUD, hf_voice v3) đọc câu nhấn + lời nhắn, dài 20 s (= 2 vòng nhạc
    10 s, vẫn lặp liền);
  * kệ ĐÚNG/GẦN KINH đối chiếu lại `hf_sutta.py` lúc dựng (trường sutta_check); 2 thẻ CẢM HỨNG ghi đúng người nói,
    kicker "Lời hay nẻo đạo", không ghi "Lời Phật dạy" (nguồn đã tra web 18/12).

    .venv/bin/python builders/short/build_bud_kekelap_lo2.py                       # job HTML + TTS + plan + packaging
    .venv/bin/python builders/short/build_bud_kekelap_lo2.py --render              # + render tuần tự từng bài
    .venv/bin/python builders/short/build_bud_kekelap_lo2.py --render --ids bud_kekelap_05
    .venv/bin/python builders/short/build_bud_kekelap_lo2.py --sheet               # tờ ghép 14 bài cho Lead

Không đăng gì. Ra: output/cl_staging/bud/out/<id>.mp4 (+ _sheet_1s / _168 / _loop / .render.json),
plan output/cl_staging/bud/plan_kekelap_lo2.json, sidecar output/cl_staging/bud/packaging/<id>.json,
tờ ghép output/cl_staging/bud/out/bud_kekelap_lo2_sheet.jpg.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "builders" / "short"))
sys.path.insert(0, str(ROOT))
import build_bud_kekelap as K  # noqa: E402

BUD, OUT, PKG, JOBS = K.BUD, K.OUT, K.PKG, K.JOBS
PLAN = BUD / "plan_kekelap_lo2.json"
KHO = {x["id"]: x for x in json.loads((BUD / "kho_ke" / "kho_ke.json").read_text(encoding="utf-8"))}
BATCH = "bud_kekelap_lo2"
FPS = K.FPS
VOICE_DUR = 20.0          # bài có giọng: 2 vòng nhạc 10 s
VOICE_T0 = 1.0            # giọng vào sau 1 s
VOICE_TEMPO = 0.88        # chậm hơn giọng kể Long (0.961)

G = "output/cl_staging/grokbot"
K.IMG.update({
    "hang": (f"{G}/lib142_lo2/out/lib04_tuong_phat_hang_da_916.png", "89e3734c60b92e6e"),
    "den": (f"{G}/lib48_lo2/out/lib02_den_dau_truoc_phat_916.png", None),
    "mo": (f"{G}/lib48_lo2/out/lib02_mo_go_chuong_nho_916.png", None),
    "hat": (f"{G}/lib48_lo2/out/lib02_chuoi_hat_go_916.png", None),
})

SERIES = {"sang": "Lời hay đầu ngày", "toi": "Kệ an yên trước khi ngủ"}
NOTE_LABEL = {"sang": "Lời nhắn đầu ngày của kênh", "toi": "Lời nhắn trước khi ngủ của kênh"}
MUSIC = {  # tên -> (đường dẫn hoặc tên trong chunks_cache/bgm_short/bud, giây bắt đầu, tự soạn vòng 10 s?)
    "mai_02": ("bgm/kekelap_mai_02.wav", 0.0, True), "truc_03": ("bgm/kekelap_truc_03.wav", 0.0, True),
    "sen_01": ("bgm/kekelap_sen_01.wav", 0.0, True), "cello_04": ("bgm/kekelap_cello_04.wav", 0.0, True),
    "chuong_05": ("bgm/kekelap_chuong_05.wav", 0.0, True), "starry": ("starry.mp3", 128.0, False),
}
MUSIC_DESC = {"mai_02": "tự soạn · harp đàn tranh + glock (Son ngũ cung)", "truc_03": "tự soạn · sáo trầm + harp (Fa ngũ cung 3/4)",
              "sen_01": "tự soạn · sáo + harp (Rê ngũ cung, nhạc bài 01)", "cello_04": "tự soạn · cello ấm + harp trầm (La thứ ngũ cung)",
              "chuong_05": "tự soạn · chuông chùa + dây nền (Mi thứ ngũ cung)", "starry": "Starry · Kevin MacLeod (CC BY 4.0)"}

# Thẻ CẢM HỨNG: nguồn đã tra lại web 18/12 (Epstein 1995 kể giai thoại Ajahn Chah; sách No Mud, No Lotus, Parallax 2014).
INSPIRED_SRC = {
    "c05": ("Thiền sư Ajahn Chah · lời kể", "Mark Epstein kể lại, Thoughts Without a Thinker (1995)",
            "Giai thoại Thiền sư Ajahn Chah (Thái Lan, 1918–1992) do Mark Epstein kể trong sách 'Thoughts Without a Thinker' "
            "(1995). Không phải lời Phật trong kinh. Lời Việt là diễn ý của kênh."),
    "c07": ("Ý từ Thiền sư Nhất Hạnh", "No Mud, No Lotus · Không bùn không sen (2014)",
            "Ý từ sách 'No Mud, No Lotus' (Không bùn không sen) của Thiền sư Thích Nhất Hạnh, Parallax Press 2014. "
            "Không phải lời Phật trong kinh. Lời Việt là diễn ý ngắn của kênh, không chép văn sách."),
}

LONG = {
    "buongbo": ("OME4Yr1yL2g", "Lời Phật Dạy Về Buông Bỏ: Chiếc Bè Qua Sông, Buông Bỏ Trong Tình Yêu (Theo Đúng Kinh Điển)"),
    "nghinhieu": ("oDfDF3RoTlg", "Lời Phật Dạy Khi Suy Nghĩ Quá Nhiều: Bớt Nghĩ Nhiều, Ngủ Ngon Hơn (Kinh Song Tầm, Kinh An Trú Tầm)"),
    "vothuong": ("M5MFWpgSweg", "Lời Phật Dạy Về Vô Thường: Hành Trình Qua 6 Phế Tích, Từ Mỹ Sơn Đến Na Lan Đà"),
    "samhoi": ("NNLdqnFxFs8", "Lời Phật Dạy Về Sám Hối: Lỡ Làm Sai Rồi Phải Làm Sao? Tụng Kinh Sám Hối Có Hết Tội Không?"),
    "batan": ("ACs62B40KOM", "Khi Lòng Bất An: 4 Lời Phật Dạy Để Tâm Yên Trở Lại"),
    "khongnhuy": ("gdtYI1OImjM", "Khi Mọi Chuyện Không Như Ý: 5 Điều Phật Dạy Để Lòng Nhẹ Lại"),
    "tienbac": ("ybiJXUunAn4", "Lời Phật Dạy Về Tiền Bạc Và Hạnh Phúc Gia Đình: Kiếm, Giữ, Dùng Tiền Thế Nào Cho Đúng?"),
    "tubi": ("IwvK_pO3M0M", "Lời Phật Dạy Về Từ Bi Hỷ Xả: Bốn Tâm Của Một Người Mẹ (Tứ Vô Lượng Tâm)"),
    "kisagotami": ("cevdFtReZK0", "Vì Sao Đức Phật Bảo Người Mẹ Mất Con Đi Xin Một Hạt Cải? | Tích Truyện Pháp Cú – Kisa Gotami"),
    "thienthoi": ("HgMZL2g6mgM", "Thiền Hơi Thở Cho Người Mới: Càng Cố Tĩnh Tâm, Càng Nhiều Suy Nghĩ?"),
    "loinoi": ("gYfxrisu_gg", "Lời Phật Dạy Về Lời Ăn Tiếng Nói: Cái Búa Trong Miệng, Bốn Lỗi Khẩu Nghiệp (Theo Đúng Kinh Điển)"),
    "batphong": ("vsgYkR-A9tM", "Tám Ngọn Gió Đời Người: Lời Phật Dạy Để Tâm Không Dao Động Trước Được Mất, Khen Chê (Bát Phong)"),
    "pali": ("E456FgTVxhw", "Tụng Kinh Pali Suốt Đêm (7 Giờ) – Kinh Hộ Trì Paritta, Nghe Trước Khi Ngủ Bình An"),
    "trannhantong": ("_5jjFNFPBgk", "Đêm Cuối Của Phật Hoàng Trần Nhân Tông: Mở Cửa Sổ Và Nói «Chính Là Giờ Ta Đi»"),
    "culapanthaka": ("j7loVvpz36g", "Châu Lợi Bàn Đặc: Bốn Tháng Không Thuộc Một Bài Kệ, Vì Sao Thành A-la-hán?"),
    "tonthuong": ("yDiZu6dRWgs", "Khi Bị Người Khác Làm Tổn Thương: 5 Lời Phật Dạy Để Không Ôm Hận"),
}

# id, khung, kho, kiểu, ảnh+crop, nhạc, tiêu đề thẻ (2 dòng), tiêu đề YT (≤35), lời nhắn, giọng (câu nhấn đọc), Long, CTA.
CARDS = [
    dict(id="bud_kekelap_04", khung="sang", kho="k14", variant="giay", img="son", crop=(110, 250, 970, 1110), music="mai_02",
         title=["Sao lòng cứ nặng", "chuyện đã qua?"], yt="Đừng tiếc quá khứ, đừng lo mai sau",
         note="Sáng nay, bạn chỉ cần sống trọn hôm nay thôi. Chuyện hôm qua, cứ để nó ngủ yên.",
         voice="Sống bằng những gì hôm nay có, nên gương mặt sáng trong.", long="nghinhieu",
         cta="Sáng nay bạn chọn buông điều gì? Viết 1 chữ: \"CŨ\" nếu là chuyện đã qua, \"LO\" nếu là chuyện chưa tới."),
    dict(id="bud_kekelap_05", khung="toi", kho="k32", variant="trang", img=None, crop=None, music="cello_04",
         title=["Mất người thân,", "khóc mãi có giúp được người đi?"], yt="Mất người thân, lòng nặng mãi",
         note="Thương nhớ là lẽ tự nhiên của người còn thương. Cứ để lòng nhẹ dần, sống tốt hôm nay là món quà cho người đã đi.",
         voice="Người trí mau thổi tan nỗi sầu vừa khởi, như gió thổi bay sợi bông.", long="kisagotami",
         cta="Viết \"Nam mô A Di Đà Phật\" để cùng hồi hướng cho người thân đã khuất."),
    dict(id="bud_kekelap_06", khung="sang", kho="c05", variant="nga", img="hang", crop=(470, 380, 1070, 1055), music="truc_03",
         title=["Thương một điều sẽ mất,", "thương sao cho khỏi đau?"], yt="Chiếc ly đã vỡ của thiền sư",
         note="Biết một ngày sẽ mất, mình càng nâng niu nó hôm nay. Và khi mất, lòng không vỡ theo.",
         voice=None, long="trannhantong",
         cta="Hôm nay bạn muốn nâng niu điều gì hơn? Gõ A nếu là một người, B nếu là sức khoẻ, C nếu là thời gian."),
    dict(id="bud_kekelap_07", khung="toi", kho="k06", variant="nen", img="dong", crop=(0, 20, 1080, 880), music="chuong_05",
         title=["Nỗi buồn cứ lớn dần,", "làm sao cho nó rơi đi?"], yt="Để nỗi buồn rơi như nước lá sen",
         note="Đêm nay, đừng cố gạt nỗi buồn đi. Nới lòng ra một chút, nó sẽ tự rơi như giọt nước trên lá sen.",
         voice=None, long="buongbo",
         cta="Đêm nay nỗi buồn của bạn nặng mấy phần? Gõ một số từ 1 đến 10, sáng mai đọc lại xem nó đã nhẹ đi chưa."),
    dict(id="bud_kekelap_08", khung="sang", kho="k30", variant="nuoc", img="mo", crop=(650, 180, 1080, 610), music="sen_01",
         title=["Lỡ làm sai rồi,", "giờ phải làm sao?"], yt="Lỡ làm sai rồi, giờ làm sao?",
         note="Lỡ sai hôm qua thì thôi tự trách. Hôm nay làm một việc lành nhỏ, rồi làm thêm lần nữa.",
         voice=None, long="samhoi",
         cta="Viết một việc lành nhỏ bạn sẽ làm hôm nay, mỗi người một giọt, gom lại thành niềm vui."),
    dict(id="bud_kekelap_09", khung="toi", kho="k33", variant="dem", img="dong", crop=(0, 0, 1080, 980), music="starry",
         title=["Tâm cứ nghĩ lung tung,", "làm sao cho yên?"], yt="Tâm cứ nghĩ lung tung, làm sao?",
         note="Nghĩ lung tung cũng không sao. Thở chậm ba hơi, tâm sẽ tự tìm đường về nhà.",
         voice="Người trí giữ gìn tâm, tâm được giữ đem an vui.", long="thienthoi",
         cta="Thử thở chậm ba hơi rồi viết \"Đã thở\" ở bình luận. Ai mất ngủ đêm nay đọc thấy sẽ thở theo bạn."),
    dict(id="bud_kekelap_10", khung="sang", kho="k02", variant="giay", img="dong", crop=(140, 40, 940, 840), music="mai_02",
         title=["Đời mình,", "ai đang cầm lái?"], yt="Ai đang dắt đời bạn đi?",
         note="Ngày hôm nay sẽ đi theo tâm bạn. Giữ tâm hiền một chút, ngày cũng hiền theo.",
         voice=None, long="batan",
         cta="Sáng nay tâm bạn đang thế nào? Gõ 1 nếu bình yên, 2 nếu còn rối, 3 nếu đang vội. Kênh đọc hết."),
    dict(id="bud_kekelap_11", khung="toi", kho="k05", variant="trang", img=None, crop=None, music="cello_04",
         title=["Lời người ta nói,", "sao cứ đọng mãi trong lòng?"], yt="Sống như giọt nước trên lá sen",
         note="Lời người ta nói hôm nay, cứ để nó trượt đi như nước trên lá sen. Bạn không cần mang nó vào giấc ngủ.",
         voice=None, long="loinoi",
         cta="Hôm nay có câu nói nào làm bạn buồn? Không cần kể, chỉ viết \"Con buông\" để đêm nay lòng nhẹ hơn."),
    dict(id="bud_kekelap_12", khung="sang", kho="c07", variant="nga", img="mo", crop=(630, 160, 1070, 655), music="truc_03",
         title=["Khổ quá,", "liệu có ích gì không?"], yt="Khổ đau có ích gì không?",
         note="Nếu sáng nay lòng còn nặng, đừng xấu hổ vì nó. Bùn hôm nay là đất cho sen ngày mai.",
         voice=None, long="culapanthaka",
         cta="Bạn đang đi qua \"bùn\" nào? Gõ A nếu là công việc, B nếu là gia đình, C nếu là sức khoẻ. Kênh sẽ chọn đề theo bạn."),
    dict(id="bud_kekelap_13", khung="toi", kho="k18", variant="nen", img="hat", crop=(0, 800, 1080, 1660), music="chuong_05",
         title=["Bị chê bai,", "lòng cứ chao đảo mãi?"], yt="Bị chê bai, giữ lòng sao đây?",
         note="Hôm nay ai khen hay chê, đêm xuống rồi cũng lặng. Lòng bạn như mặt hồ, cứ để nó trong lại.",
         voice=None, long="batphong",
         cta="Hôm nay bạn nghe lời khen hay lời chê nhiều hơn? Gõ \"Khen\" hoặc \"Chê\", rồi đọc lại câu kệ một lần trước khi ngủ."),
    dict(id="bud_kekelap_14", khung="sang", kho="k23", variant="nuoc", img="den", crop=(420, 460, 860, 900), music="sen_01",
         title=["Có bao nhiêu", "thì mới thấy đủ?"], yt="Có bao nhiêu mới thấy đủ?",
         note="Sáng nay còn khoẻ, còn người để thương, vậy là bạn đã giàu hơn mình nghĩ.",
         voice="Không bệnh là lợi lớn nhất, biết đủ là giàu nhất.", long="tienbac",
         cta="Kể một điều \"đủ\" bạn đang có sáng nay, chỉ một chữ thôi: khoẻ, nhà, mẹ, con... Đọc của nhau cũng thấy giàu thêm."),
    dict(id="bud_kekelap_15", khung="toi", kho="k19", variant="dem", img="da", crop=(0, 160, 1080, 1140), music="starry",
         title=["Nói nhiều để làm gì,", "khi một câu đã đủ?"], yt="Một câu nói đủ làm lòng yên",
         note="Đêm nay không cần nghĩ thêm điều gì. Chỉ một câu này thôi, đọc chậm, rồi ngủ ngon.",
         voice="Không bằng một lời có nghĩa, nghe xong lòng được an.", long="pali",
         cta="Câu nào làm bạn an nhất? Gõ 1 nếu \"nghe xong lòng được an\", 2 nếu \"nghe xong lòng lắng yên\"."),
    dict(id="bud_kekelap_16", khung="sang", kho="k27", variant="giay", img="da", crop=(270, 330, 1030, 1090), music="mai_02",
         title=["Có ít thì giữ,", "hay có ít vẫn chia?"], yt="Miếng ăn cuối cùng vẫn chia",
         note="Hôm nay, chia cho ai đó một chút, dù chỉ là một lời hỏi han. Lòng sẽ nhẹ hơn.",
         voice=None, long="tubi",
         cta="Hôm nay bạn sẽ chia điều gì? Gõ A nếu là một bữa ăn, B nếu là một lời hỏi han, C nếu là thời gian."),
    dict(id="bud_kekelap_17", khung="toi", kho="k34", variant="trang", img=None, crop=None, music="cello_04",
         title=["Xung quanh toàn người khó chịu,", "sống sao cho vui?"], yt="Sống vui giữa người khó chịu",
         note="Ai làm bạn buồn hôm nay, đêm nay mình không giữ họ trong lòng nữa. Ngủ ngon, nhẹ nhõm.",
         voice=None, long="tonthuong",
         cta="Trước khi ngủ, viết \"Con không giữ hận\" ở bình luận. Viết ra rồi, lòng tự buông bớt một chút."),
]


# ---------------------------------------------------------------- nội dung từ kho
def stanzas(c: dict) -> list[list[str]]:
    k = KHO[c["kho"]]
    nhan = k["cau_nhan"].strip()
    lines = [("!" + x) if x.strip() == nhan else x for x in k["loi_viet"]]
    assert any(x.startswith("!") for x in lines), (c["id"], nhan)
    return [lines[:4], lines[4:]]


def card(c: dict) -> dict:
    """Ghép thẻ đầy đủ (dạng của build_bud_kekelap) từ CARDS + kho."""
    k = KHO[c["kho"]]
    inspired = k["loai"] == "CẢM HỨNG"
    if inspired:
        src, sub, _ = INSPIRED_SRC[c["kho"]]
    else:
        src, sub = k["nguon_the"], k["pali"]
    voice = c["voice"]
    return {**c, "stanzas": stanzas(c), "src": src, "pali": sub, "inspired": inspired,
            "kicker": "Lời hay nẻo đạo" if inspired else "Lời Phật dạy",
            "dur": VOICE_DUR if voice else 10.0}


def sutta_check(c: dict) -> list[dict]:
    """Đối chiếu từng đoạn kho với SuttaCentral (hf_sutta, bản Pali + Sujato)."""
    k = KHO[c["kho"]]
    if k["loai"] == "CẢM HỨNG":
        return []
    import hf_sutta  # noqa: PLC0415
    out = []
    for sid in k["doan"]:
        rec = hf_sutta.fetch(sid.split(":")[0])
        rows = {s["id"]: s for s in rec["segments"]}
        assert sid in rows, (c["id"], sid)
        ref = next((x for x in k.get("sutta_check") or [] if x["id"] == sid), None)
        if ref:
            assert ref["pi"].strip() == rows[sid]["pi"].strip(), (c["id"], sid, "Pali lệch kho")
        out.append({"id": sid, "pi": rows[sid]["pi"], "en": rows[sid]["en"]})
    return out


# ---------------------------------------------------------------- HTML
def note_html(c: dict) -> str:
    return (f'<div id="note"><div class="nl"><i></i>{html.escape(NOTE_LABEL[c["khung"]])}<i></i></div>'
            f'<div class="nt">{html.escape(c["note"])}</div></div>')


NOTE_CSS = """
#note { margin: 24px auto 0; width: 780px; padding-top: 18px; text-align: center; border-top: 1.5px solid var(--nline); }
#note .nl { font-family: "Be Vietnam Pro"; font-weight: 700; font-size: 20px; letter-spacing: .2em; text-transform: uppercase; color: var(--nlab); white-space: nowrap; }
#note .nl i { display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: var(--nlab); vertical-align: middle; margin: 0 14px; opacity: .7; }
#note .nt { margin-top: 10px; font-family: "Be Vietnam Pro"; font-weight: 500; font-size: 30px; line-height: 1.42; color: var(--ntxt); }
"""

# Ép bố cục 3 kiểu cũ để có chỗ cho lời nhắn (chữ kết thúc trước ~1540 px, ngoài vùng UI dưới của Shorts).
OVERRIDE = {
    "nga": """
:root { --nline: rgba(160,122,58,.45); --nlab: #A07A3A; --ntxt: #4A3626; }
#archwrap { left: 350px; top: 92px; width: 380px; height: 432px; border-radius: 190px 190px 24px 24px; }
#arch { border-radius: 184px 184px 18px 18px; }
#halo { left: 190px; top: -60px; width: 700px; height: 700px; }
#rays { left: 40px; top: -190px; }
#text { top: 552px; }
#verse { font-size: 40px; line-height: 1.32; margin-top: 16px; }
#verse .hi { font-size: 42px; }
#foot { margin-top: 20px; }
""",
    "dem": """
:root { --nline: rgba(217,167,90,.4); --nlab: #D9A75A; --ntxt: #E9DFCB; }
#photo { height: 820px; -webkit-mask-image: linear-gradient(180deg, #000 0%, #000 50%, rgba(0,0,0,.5) 72%, transparent 98%); }
#photo img { height: 820px; object-fit: cover; }
#floor { top: 430px; }
#glow { top: 40px; }
#text { top: 596px; }
#vbox { margin-top: 22px; }
#foot { margin-top: 20px; }
""",
    "nuoc": """
:root { --nline: rgba(95,140,122,.45); --nlab: #5F8C7A; --ntxt: #2F4A42; }
#ring2 { left: 330px; top: 110px; width: 420px; height: 420px; }
#medal { left: 352px; top: 132px; width: 376px; height: 376px; }
#text { top: 556px; }
#verse { margin-top: 20px; }
#verse .st { margin-top: 20px; }
#verse .st:first-child .em, #verse .st:last-child .em { color: inherit; font-weight: inherit; }
#foot { margin-top: 18px; }
""",
}


def text_block(c: dict, extra_title_cls: str = "") -> str:
    return f"""
  <div id="text">
    <div class="kick"><i></i>{html.escape(c['kicker'])}<i></i></div>
    <div id="title" class="{extra_title_cls}"><span class="t t1">{html.escape(c['title'][0])}</span><span class="t t2">{html.escape(c['title'][1])}</span></div>
    <div id="verse">{K.verse_html(c)}</div>
    <div id="foot"><div class="src">{html.escape(c['src'])}</div><div class="pali">{html.escape(c['pali'])}</div></div>
    {note_html(c)}
  </div>"""


def ink_hero(job: Path, c: dict, size: tuple[int, int]) -> str:
    """Ảnh tượng chuyển sang tông mực nâu trên giấy (xám -> nâu mực, giữ chi tiết)."""
    p = ROOT / K.IMG[c["img"]][0]
    im = Image.open(p).convert("L").crop(c["crop"]).resize(size, Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255.0
    a = np.clip((a - .08) / .84, 0, 1) ** .9
    ink, paper = np.array([38, 30, 24], np.float32), np.array([240, 230, 212], np.float32)
    rgb = ink + (paper - ink) * a[..., None]
    dst = job / "assets" / "hero_ink.webp"
    dst.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb.astype(np.uint8)).save(dst, "WEBP", quality=90)
    return "assets/hero_ink.webp"


def variant_giay(c: dict, job: Path) -> tuple[str, str, str, set[str]]:
    src = ink_hero(job, c, (720, 720))
    # Lead 18/12: bỏ giọt mực loang ở chân hình (trông như vết bẩn).
    css = """
:root { --nline: rgba(150,58,40,.38); --nlab: #9A3324; --ntxt: #3A2E26; }
#bg { inset: 0; background: radial-gradient(120% 80% at 50% 30%, #F6EFE2 0%, #EFE4D0 60%, #E2D3B8 100%); }
#fiber { position: absolute; inset: 0; opacity: .5; mix-blend-mode: multiply; }
#wash1, #wash2 { position: absolute; border-radius: 50%; filter: blur(70px); }
#wash1 { left: -200px; top: -160px; width: 700px; height: 560px; background: rgba(90,74,60,.16); }
#wash2 { left: 640px; top: 1380px; width: 640px; height: 520px; background: rgba(90,74,60,.14); }
#mtn { left: 0; top: 1480px; width: 1080px; height: 440px; opacity: .55; }
#enso { left: 300px; top: 70px; width: 480px; height: 480px; }
#hero { left: 350px; top: 120px; width: 380px; height: 380px; border-radius: 50%; overflow: hidden;
  -webkit-mask-image: radial-gradient(circle, #000 62%, rgba(0,0,0,.85) 68%, transparent 71%); }
#hero img { width: 100%; height: 100%; display: block; transform-origin: 50% 40%; }
#seal { left: 712px; top: 420px; width: 54px; height: 54px; border-radius: 6px; background: #A8382A; box-shadow: 0 0 0 2px rgba(168,56,42,.25); }
#text { top: 556px; color: #2B241E; }
#text .kick { color: #9A3324; }
#text .kick i { display: inline-block; width: 54px; height: 2px; background: #2B241E; opacity: .5; vertical-align: middle; margin: 0 18px; border-radius: 2px; }
#title { margin-top: 12px; font-family: "Old Standard TT"; font-weight: 700; line-height: 1.12; }
#title .t1 { font-size: 60px; color: #231C16; }
#title .t2 { font-size: 64px; color: #9A3324; }
#verse { margin-top: 22px; font-family: "Spectral"; font-weight: 400; font-size: 40px; line-height: 1.32; color: #2B241E; }
#verse .st { margin-top: 22px; }
#verse .st:first-child { margin-top: 0; }
#verse .em { font-weight: 600; color: #9A3324; }
#verse .hi { font-weight: 600; font-size: 42px; }
#verse .hl { background-image: linear-gradient(100deg, #9A3324 0%, #9A3324 40%, #E0A15A 50%, #9A3324 60%, #9A3324 100%); }
#foot { margin-top: 20px; }
#foot .src { font-size: 24px; color: #6E5A48; }
#foot .pali { margin-top: 6px; font-size: 25px; color: #8C7A66; }
"""
    fiber = ('<svg id="fiber" width="1080" height="1920"><filter id="fb"><feTurbulence type="fractalNoise" baseFrequency=".012 .9" '
             'numOctaves="3" seed="7"/><feColorMatrix values="0 0 0 0 .45  0 0 0 0 .38  0 0 0 0 .3  0 0 0 .55 0"/></filter>'
             '<rect width="100%" height="100%" filter="url(#fb)"/></svg>')
    mtn = ('<svg id="mtn" class="abs" viewBox="0 0 1080 440"><defs><filter id="mb"><feGaussianBlur stdDeviation="6"/></filter>'
           '<linearGradient id="mg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3A3029" stop-opacity=".55"/>'
           '<stop offset="1" stop-color="#3A3029" stop-opacity="0"/></linearGradient></defs>'
           '<path filter="url(#mb)" fill="url(#mg)" d="M0 260 C90 170 150 120 230 160 C300 195 330 110 420 90 C500 72 560 170 640 180 '
           'C720 190 760 120 840 110 C930 100 990 180 1080 170 L1080 440 L0 440Z"/>'
           '<path filter="url(#mb)" fill="url(#mg)" opacity=".7" d="M0 330 C120 270 220 300 330 260 C430 225 520 300 640 290 '
           'C760 280 860 230 1080 280 L1080 440 L0 440Z"/></svg>')
    # vòng tròn thiền (enso) nét cọ: đường tròn hở, bề rộng nét đổi dần
    enso = ('<svg id="enso" class="abs" viewBox="0 0 480 480"><g fill="none" stroke="#2B241E" stroke-linecap="round">'
            '<path d="M240 22 A218 218 0 1 1 92 82" stroke-width="7" opacity=".75"/>'
            '<path d="M240 22 A218 218 0 0 1 400 92" stroke-width="12" opacity=".55"/>'
            '<path d="M120 420 A218 218 0 0 1 30 300" stroke-width="4" opacity=".5"/></g></svg>')
    seal = ('<svg id="seal" class="abs" viewBox="0 0 54 54"><path d="M27 12 C33 18 34 28 27 40 C20 28 21 18 27 12Z" fill="#F4E6D8"/>'
            '<path d="M27 40 C19 38 13 32 11 27 C18 27 24 31 27 40Z M27 40 C35 38 41 32 43 27 C36 27 30 31 27 40Z" fill="#F4E6D8" opacity=".85"/></svg>')
    body = f"""
  <div id="bg" class="abs"></div>
  {fiber}
  <div id="wash1"></div><div id="wash2"></div>
  {mtn}
  {enso}
  <div id="hero" class="abs"><img id="heroimg" src="{src}" alt=""/></div>
  {text_block(c)}
  {K.GRAIN}"""
    js = f"""
function frame(p) {{
  gsap.set("#wash1", {{ x: 50 * Math.sin(TAU * p), y: 24 * Math.sin(TAU * p + 1), scale: 1 + .05 * Math.sin(TAU * 2 * p) }});
  gsap.set("#wash2", {{ x: -40 * Math.sin(TAU * p + 2), y: 20 * Math.sin(TAU * 2 * p) }});
  gsap.set("#enso", {{ rotation: 6 * Math.sin(TAU * p), transformOrigin: "50% 50%" }});
  gsap.set("#heroimg", {{ scale: 1.05 + .02 * Math.sin(TAU * p), y: 3 * Math.sin(TAU * p + .5) }});
  sweep(p, .36, .6);
}}
"""
    return css, body, js, {"Old Standard TT", "Spectral", "Be Vietnam Pro"}


def variant_trang(c: dict, job: Path) -> tuple[str, str, str, set[str]]:
    r = K.prng(int(c["id"][-2:]) * 13)
    stars = [{"x": round(30 + r() * 1020, 1), "y": round(20 + r() * 440, 1), "s": round(1.5 + r() * 2.5, 1),
              "tw": round(r(), 3), "k": 1 + int(r() * 3)} for _ in range(46)]
    strips = [{"y": 556 + i * 6 + round(r() * 2, 1), "w": round(240 - i * 14 + r() * 50, 1), "ph": round(r(), 3),
               "k": 1 + (i % 3), "o": round(.75 - i * .09, 3)} for i in range(7)]
    css = """
:root { --nline: rgba(215,192,138,.38); --nlab: #D7C08A; --ntxt: #E6E1D3; }
#bg { inset: 0; background: linear-gradient(180deg, #08112A 0%, #13234A 30%, #1C3060 46%, #0E1C3C 50%, #0A1530 70%, #060C1E 100%); }
#moonglow { left: 290px; top: 40px; width: 500px; height: 500px; border-radius: 50%;
  background: radial-gradient(circle, rgba(255,244,214,.55) 0%, rgba(240,226,190,.18) 34%, rgba(200,200,230,0) 66%); }
#moon { left: 440px; top: 190px; width: 200px; height: 200px; border-radius: 50%;
  background: radial-gradient(circle at 42% 40%, #FFFBEE 0%, #F7EED2 55%, #E8DAB2 100%);
  box-shadow: 0 0 60px rgba(255,240,200,.55), 0 0 140px rgba(255,236,190,.25); }
#moon:after { content: ""; position: absolute; inset: 0; border-radius: 50%;
  background: radial-gradient(ellipse 30% 22% at 64% 60%, rgba(190,176,140,.22), transparent 70%),
              radial-gradient(ellipse 22% 30% at 36% 42%, rgba(190,176,140,.16), transparent 70%),
              radial-gradient(ellipse 40% 18% at 48% 80%, rgba(190,176,140,.12), transparent 70%); }
#mcol { left: 390px; top: 548px; width: 300px; height: 520px; border-radius: 50%;
  background: radial-gradient(ellipse 50% 50% at 50% 0%, rgba(255,236,190,.16), rgba(255,236,190,0) 70%); }
.star { position: absolute; left: 0; top: 0; width: 4px; height: 4px; border-radius: 50%; background: #FFF6DC; box-shadow: 0 0 6px #FFF1C8; }
#cloud1, #cloud2 { position: absolute; top: 0; left: 0; height: 60px; border-radius: 60px; filter: blur(14px); background: rgba(150,165,210,.28); }
#cloud1 { width: 420px; }
#cloud2 { width: 300px; }
#hills { left: 0; top: 432px; width: 1080px; height: 120px; }
.strip { position: absolute; left: 0; top: 0; height: 3px; border-radius: 3px;
  background: linear-gradient(90deg, rgba(255,240,200,0), rgba(255,240,200,.9), rgba(255,240,200,0)); }
#lotus { left: 0; top: 1560px; width: 1080px; height: 360px; }
#text { top: 600px; color: #E6E2D6; }
#text .kick { color: #D7C08A; }
#text .kick i { display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: #F0E3BE; box-shadow: 0 0 8px #F0E3BE; vertical-align: middle; margin: 0 18px; }
#title { margin-top: 12px; font-family: "Newsreader"; font-weight: 600; line-height: 1.12; }
#title .t { background: linear-gradient(180deg, #FFF8E6 0%, #E9D9AE 75%, #CDB680 100%); -webkit-background-clip: text; background-clip: text; color: transparent; }
#title .t1 { font-size: 58px; }
#title .t2 { font-size: 62px; }
#verse { margin-top: 24px; font-family: "Spectral"; font-weight: 400; font-size: 39px; line-height: 1.32; color: #E3DFD2; }
#verse .st { margin-top: 22px; }
#verse .st:first-child { margin-top: 0; }
#verse .em { font-weight: 600; color: #F0D48A; }
#verse .hi { font-weight: 600; font-size: 42px; }
#verse .hl { background-image: linear-gradient(100deg, #F0CE7A 0%, #F0CE7A 40%, #FFFBEA 50%, #F0CE7A 60%, #F0CE7A 100%); }
#foot { margin-top: 20px; }
#foot .src { font-size: 23px; color: #BFAE85; }
#foot .pali { margin-top: 6px; font-size: 25px; color: #8E8AA0; }
"""
    hills = ('<svg id="hills" class="abs" viewBox="0 0 1080 120" preserveAspectRatio="none">'
             '<path d="M0 90 C120 40 200 30 300 70 C380 100 450 40 560 52 C660 64 720 20 820 40 C920 60 1000 80 1080 60 L1080 120 L0 120Z" fill="#0B1733"/>'
             '<path d="M0 110 C160 80 300 96 460 88 C640 80 800 100 1080 92 L1080 120 L0 120Z" fill="#081128"/></svg>')
    leaf = ('<g fill="#0B1834" stroke="rgba(240,220,170,.35)" stroke-width="1.5">'
            '<ellipse cx="0" cy="0" rx="120" ry="22"/></g>')
    bud_ = ('<g fill="#13224A" stroke="rgba(245,225,175,.55)" stroke-width="1.6">'
            '<path d="M0 0 C-18 -30 -14 -70 0 -96 C14 -70 18 -30 0 0Z"/>'
            '<path d="M0 0 C-30 -12 -50 -40 -56 -66 C-34 -56 -12 -34 0 0Z"/>'
            '<path d="M0 0 C30 -12 50 -40 56 -66 C34 -56 12 -34 0 0Z"/></g>')
    lotus = (f'<svg id="lotus" class="abs" viewBox="0 0 1080 360">'
             f'<g transform="translate(170 150)">{leaf}</g><g transform="translate(150 150)">{bud_}</g>'
             f'<g transform="translate(900 190) scale(.8)">{leaf}</g><g transform="translate(930 190) scale(.75)">{bud_}</g>'
             f'<g transform="translate(560 260) scale(.6)">{leaf}</g></svg>')
    body = f"""
  <div id="bg" class="abs"></div>
  <div id="stars">{''.join(f'<div class="star" id="s{i}"></div>' for i in range(len(stars)))}</div>
  <div id="moonglow" class="abs"></div>
  <div id="moon" class="abs"></div>
  <div id="cloud1"></div><div id="cloud2"></div>
  {hills}
  <div id="mcol" class="abs"></div>
  <div id="refl">{''.join(f'<div class="strip" id="r{i}"></div>' for i in range(len(strips)))}</div>
  {lotus}
  {text_block(c)}"""
    js = f"""
const ST = {json.dumps(stars)};
const RF = {json.dumps(strips)};
function frame(p) {{
  gsap.set("#moonglow", {{ scale: 1 + .05 * Math.sin(TAU * 2 * p), opacity: .85 + .12 * Math.sin(TAU * 2 * p + .7) }});
  ST.forEach((q, i) => gsap.set("#s" + i, {{ x: q.x, y: q.y, scale: q.s / 4,
      opacity: .35 + .55 * Math.pow(.5 + .5 * Math.sin(TAU * (q.k * p + q.tw)), 2) }}));
  gsap.set("#cloud1", {{ x: -500 + 2100 * frac(p + .15), y: 250 + 12 * Math.sin(TAU * p) }});   // mây trôi qua trăng, ra khỏi khung ở mối nối
  gsap.set("#cloud2", {{ x: -400 + 1900 * frac(p + .62), y: 330 + 10 * Math.sin(TAU * p + 1) }});
  RF.forEach((q, i) => {{                        // vệt trăng gợn trên mặt hồ
    const dx = 22 * Math.sin(TAU * (q.k * p + q.ph));
    const w = q.w * (1 + .18 * Math.sin(TAU * (q.k * p + q.ph + .25)));
    gsap.set("#r" + i, {{ x: 540 - w / 2 + dx, y: q.y, width: w, opacity: q.o * (.75 + .25 * Math.sin(TAU * (2 * p + q.ph))) }});
  }});
  gsap.set("#lotus", {{ y: 4 * Math.sin(TAU * p) }});
  sweep(p, .42, .66);
}}
"""
    return css, body, js, {"Newsreader", "Spectral", "Be Vietnam Pro"}


def variant_nen(c: dict, job: Path) -> tuple[str, str, str, set[str]]:
    src = K.hero(job, c, (1080, 860))
    css = """
:root { --nline: rgba(232,170,90,.4); --nlab: #E2A75C; --ntxt: #EFE2CC; }
#bg { inset: 0; background: radial-gradient(90% 60% at 50% 80%, #2A160A 0%, #140A05 55%, #070302 100%); }
#photo { left: 0; top: 0; width: 1080px; height: 860px; overflow: hidden;
  -webkit-mask-image: linear-gradient(180deg, #000 0%, #000 48%, rgba(0,0,0,.45) 70%, transparent 96%); }
#photo img { width: 1080px; height: 860px; display: block; transform-origin: 50% 40%; filter: brightness(.82) saturate(1.05); }
#shade { inset: 0; background: linear-gradient(180deg, rgba(8,4,2,.05) 0%, rgba(8,4,2,.35) 26%, rgba(8,4,2,.88) 40%, rgba(8,4,2,.94) 100%); }
#warm { left: -140px; top: 1180px; width: 1360px; height: 900px; border-radius: 50%; mix-blend-mode: screen;
  background: radial-gradient(closest-side, rgba(255,170,80,.30), rgba(255,140,60,.10) 55%, rgba(255,120,40,0) 100%); }
.cdl { position: absolute; top: 1590px; width: 62px; height: 210px; }
.cdl .body { position: absolute; left: 0; bottom: 0; width: 62px; height: 150px; border-radius: 8px 8px 4px 4px;
  background: linear-gradient(90deg, #C9A77A 0%, #F2DFBF 35%, #E7CBA0 70%, #B48E62 100%); }
.cdl .wick { position: absolute; left: 29px; bottom: 150px; width: 4px; height: 14px; background: #2A1A10; border-radius: 2px; }
.cdl .fl { position: absolute; left: 13px; bottom: 158px; width: 36px; height: 70px; border-radius: 50% 50% 50% 50% / 62% 62% 38% 38%;
  transform-origin: 50% 100%; background: radial-gradient(ellipse at 50% 72%, #FFFFFF 0%, #FFF0B8 22%, #FFC25A 48%, rgba(255,140,40,.0) 74%); }
.cdl .halo { position: absolute; left: -110px; bottom: 90px; width: 282px; height: 282px; border-radius: 50%;
  background: radial-gradient(circle, rgba(255,196,110,.38) 0%, rgba(255,170,80,.12) 40%, rgba(255,160,70,0) 70%); }
#c1 { left: 110px; }
#c2 { left: 908px; top: 1630px; transform: scale(.82); transform-origin: 50% 100%; }
#smoke { left: 0; top: 0; width: 1080px; height: 1920px; }
#text { top: 600px; color: #EFE4D2; }
#text .kick { color: #E2A75C; }
#text .kick i { display: inline-block; width: 9px; height: 9px; transform: rotate(45deg); background: #E2A75C; vertical-align: middle; margin: 0 20px; }
#title { margin-top: 12px; font-family: "Playfair Display"; font-weight: 800; line-height: 1.12; }
#title .t { background: linear-gradient(180deg, #FFE9BE 0%, #F0B865 70%, #D08A38 100%); -webkit-background-clip: text; background-clip: text; color: transparent; }
#title .t1 { font-size: 56px; }
#title .t2 { font-size: 60px; }
#verse { margin-top: 24px; font-family: "Spectral"; font-weight: 400; font-size: 39px; line-height: 1.32; color: #ECE1CF; }
#verse .st { margin-top: 22px; }
#verse .st:first-child { margin-top: 0; }
#verse .em { font-weight: 600; color: #F4B860; }
#verse .hi { font-weight: 600; font-size: 42px; }
#verse .hl { background-image: linear-gradient(100deg, #F4B860 0%, #F4B860 40%, #FFF4D6 50%, #F4B860 60%, #F4B860 100%); }
#foot { margin-top: 20px; }
#foot .src { font-size: 23px; color: #C9A66B; }
#foot .pali { margin-top: 6px; font-size: 25px; color: #9C8664; }
"""
    candle = '<div class="halo"></div><div class="body"></div><div class="wick"></div><div class="fl"></div>'
    smoke = ('<svg id="smoke" class="abs" viewBox="0 0 1080 1920"><defs><filter id="sb"><feGaussianBlur stdDeviation="5"/></filter></defs>'
             '<g fill="none" stroke="rgba(235,225,210,.55)" stroke-linecap="round" filter="url(#sb)">'
             '<path id="sm0" stroke-width="5" d="M140 1560 C110 1460 190 1400 150 1300 C110 1200 200 1140 160 1040"/>'
             '<path id="sm1" stroke-width="4" d="M150 1560 C190 1470 120 1390 170 1290 C210 1200 130 1120 180 1020"/>'
             '<path id="sm2" stroke-width="4" d="M932 1610 C900 1520 970 1450 935 1360 C900 1270 975 1200 940 1110"/></g></svg>')
    body = f"""
  <div id="bg" class="abs"></div>
  <div id="photo" class="abs"><img id="heroimg" src="{src}" alt=""/></div>
  <div id="shade" class="abs"></div>
  <div id="warm" class="abs"></div>
  {smoke}
  <div class="cdl" id="c1">{candle}</div><div class="cdl" id="c2">{candle}</div>
  {text_block(c)}"""
    js = """
function flick(p, s) {
  return .5 * Math.sin(TAU * (5 * p + s)) + .3 * Math.sin(TAU * (11 * p + 2 * s)) + .2 * Math.sin(TAU * (17 * p + 3 * s));
}
function frame(p) {
  gsap.set("#heroimg", { scale: 1.04 + .015 * Math.sin(TAU * p), y: -4 * Math.sin(TAU * p + .6) });
  ["#c1", "#c2"].forEach((id, i) => {
    const f = flick(p, i * .37);
    gsap.set(id + " .fl", { scaleY: 1 + .07 * f, scaleX: 1 - .04 * f, skewX: 3 * Math.sin(TAU * (3 * p + i * .5)) });
    gsap.set(id + " .halo", { opacity: .85 + .15 * f, scale: 1 + .04 * f });
  });
  gsap.set("#warm", { opacity: .85 + .1 * flick(p, .2) });
  for (let i = 0; i < 3; i++) {                      // khói hương: trôi lên, đong đưa, mờ dần theo pha
    const f = frac(p + i / 3);
    const env = Math.pow(Math.sin(Math.PI * f), 1.3);
    gsap.set("#sm" + i, { y: -260 * f, x: 18 * Math.sin(TAU * (p + i * .3)), opacity: .55 * env });
  }
  sweep(p, .40, .64);
}
"""
    return css, body, js, {"Playfair Display", "Spectral", "Be Vietnam Pro"}


def variant_old(name: str):
    base = K.VARIANTS[name]

    def f(c: dict, job: Path) -> tuple[str, str, str, set[str]]:
        css, body, js, fams = base(c, job)
        body = body.replace(">Lời Phật dạy<", f">{html.escape(c['kicker'])}<")
        body, n = re.subn(r'(<div id="foot">.*?</div></div>)', lambda m: m.group(1) + "\n    " + note_html(c), body, count=1, flags=re.S)
        assert n == 1, name
        return css + OVERRIDE[name], body, js, fams
    return f


VARIANTS = {"nga": variant_old("nga"), "dem": variant_old("dem"), "nuoc": variant_old("nuoc"),
            "giay": variant_giay, "trang": variant_trang, "nen": variant_nen}


def compose(c: dict, job: Path) -> str:
    css, body, js, fams = VARIANTS[c["variant"]](c, job)
    dur = c["dur"]
    vw = 760 if c["variant"] == "dem" else 820
    return f"""<!doctype html>
<html lang="vi"><head><meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" />
<title>{c['id']}</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
{K.font_css(job, fams)}
{K.COMMON_CSS}
{css}
{NOTE_CSS}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur:.3f}" data-width="1080" data-height="1920">
{body}
</div>
<script>
{K.COMMON_JS}
{js}
document.fonts.ready.then(() => {{
  fitRow("#title .t", 820); fitRow("#verse .l", {vw}); fitRow("#foot .src", 820); fitRow("#foot .pali", 820); fitRow("#note .nl", 780);
  const st = {{ p: 0 }};
  const tl = gsap.timeline({{ paused: true }});
  tl.to(st, {{ p: 1, duration: {dur:.3f}, ease: "none", onUpdate: () => frame(st.p) }}, 0);
  frame(0);
  window.__timelines["main"] = tl;
}});
</script>
</body></html>
"""


# ---------------------------------------------------------------- giọng + âm thanh
def tts(c: dict, job: Path) -> dict | None:
    if not c["voice"]:
        return None
    import hf_voice  # noqa: PLC0415
    # Giọng của lô đã đăng, ghim tại đây: đổi giọng Long của kênh không được đổi tiếng bài dựng lại
    spec = hf_voice.new_tts("bud", voice="Thục Đoan", engine="v3", style="doc_truyen")
    spec.update(tempo=VOICE_TEMPO, pause=1.1)
    lines = [c["voice"], c["note"]]
    wav = job / "voice.wav"
    man = hf_voice.synth(lines, spec, wav)
    return {"wav": wav, "manifest": man, "lines": lines, "spec": {k: spec[k] for k in ("voice", "engine", "style", "tempo")}}


def music_bed(c: dict, wav: Path) -> dict:
    name, start, own = MUSIC[c["music"]]
    one = wav.with_name("bgm_10.wav")
    tmp = {"id": c["id"], "music": (name, start), "music_loop": own, "dur": 10.0}
    info = K.loop_music(tmp, one)
    x, sr = sf.read(one, dtype="float32")
    reps = int(round(c["dur"] / 10.0))
    sf.write(wav, np.concatenate([x] * reps), sr)
    one.unlink(missing_ok=True)
    return info | {"tiles": reps}


def mix_voice(bed: Path, v: dict, out: Path, dur: float) -> dict:
    """Giọng vào ở VOICE_T0; nhạc hạ ~7 dB dưới giọng (đường bao mượt, về đủ trước mối lặp)."""
    m, sr = sf.read(bed, dtype="float32")
    a, sr2 = sf.read(v["wav"], dtype="float32")
    assert sr == sr2 == 48000
    if a.ndim > 1:
        a = a.mean(axis=1)
    n = len(m)
    i0 = int(VOICE_T0 * sr)
    end = (i0 + len(a)) / sr
    assert end <= dur - 1.5, (end, dur)
    voice = np.zeros(n, np.float32)
    voice[i0:i0 + len(a)] = a
    # đường bao giảm nhạc: 1 ngoài giọng, 0.45 trong giọng, ramp 0.4 s
    env = np.ones(n, np.float32)
    s0, s1 = int((VOICE_T0 - .4) * sr), int((end + .2) * sr)
    env[s0:s1] = .45
    k = int(.4 * sr)
    win = np.hanning(2 * k)[:k]
    env[s0:s0 + k] = 1 - (1 - .45) * win
    env[s1 - k:s1] = .45 + (1 - .45) * win
    pk = float(np.abs(voice).max()) or 1.0
    vv = voice / pk * .55
    y = m * env[:, None] * .5 + vv[:, None]
    sf.write(out, np.clip(y, -1, 1), sr)
    return {"voice_start_s": VOICE_T0, "voice_end_s": round(end, 2), "duck": .45}


# ---------------------------------------------------------------- packaging + plan
def words(c: dict) -> int:
    txt = " ".join(c["title"]) + " " + " ".join(K.plain(x) for st in c["stanzas"] for x in st) + " " + c["note"]
    return len(re.findall(r"[\wÀ-ỹ-]+", txt))


def packaging(c: dict, nw: int) -> dict:
    k = KHO[c["kho"]]
    vid, ltitle = LONG[c["long"]]
    verse = "\n".join(K.plain(x) for st in c["stanzas"] for x in st)
    series = SERIES[c["khung"]]
    if c["inspired"]:
        intro = f"{series}. {k['tinh_than']}"
        srcline = INSPIRED_SRC[c["kho"]][2]
        cite = f"({c['src']}; {c['pali']})"
    else:
        intro = f"{series}. {k['tinh_than']}"
        srcline = (f"Nguồn kinh: {c['src']}, đối chiếu Pali và bản dịch Anh của Bhikkhu Sujato (SuttaCentral, CC0): {k['url']}. "
                   "Lời Việt dịch sát nghĩa.")
        cite = f"({c['src']})"
    music = c["music"]
    mcredit = ("Nhạc: \"Starry\" Kevin MacLeod (incompetech.com), Creative Commons: By Attribution 4.0." if music == "starry"
               else "Nhạc: kênh tự soạn.")
    voice_line = "\nGiọng đọc: giọng đọc tổng hợp (TTS) của kênh." if c["voice"] else ""
    tag0 = ["lời phật dạy", "phật pháp", "an yên"] if not c["inspired"] else ["lời hay", "phật pháp", "an yên", "thiền"]
    tagk = ["lời hay đầu ngày", "bình an buổi sáng"] if c["khung"] == "sang" else ["kệ trước khi ngủ", "ngủ ngon", "bình an buổi tối"]
    tags = tag0 + tagk + [c["yt"].lower().rstrip("?")]
    hashtags = ["#Shorts", "#phậtpháp", "#anyên"] + (["#lờiphậtdạy"] if not c["inspired"] else ["#lờihay"]) + \
        (["#lờihayđầungày"] if c["khung"] == "sang" else ["#ngủngon"])
    desc = (f"{intro}\n\n{verse}\n{cite}\n\nLời nhắn của kênh: {c['note']}\n\n"
            f"Nghe trọn bài: {ltitle}\nhttps://youtu.be/{vid}\n\n{c['cta']}\n\n{srcline}\n{mcredit}{voice_line}\n\n"
            + " ".join(hashtags))
    assert len(c["yt"]) <= 35, (c["yt"], len(c["yt"]))
    if c["inspired"]:
        assert "Lời Phật dạy" not in desc and "lời phật dạy" not in " ".join(tags), c["id"]
    return {"id": c["id"], "channel": "bud", "batch_id": BATCH, "exp": "BUD-kekelap-14d", "khung": c["khung"], "series": series,
            "slot": "", "title": c["yt"], "insight": intro, "channel_note": c["note"], "cta": c["cta"],
            "source": srcline, "kind": k["loai"], "related_long": {"video_id": vid, "title": ltitle, "url": f"https://youtu.be/{vid}"},
            "description_preview": desc, "tags": tags, "tags_vi": tags, "hashtags": hashtags,
            "music": c["music"], "music_credit": MUSIC_DESC[c["music"]] if music != "starry" else
            "\"Starry\" Kevin MacLeod (incompetech.com), CC BY 4.0",
            "voice": bool(c["voice"]), "voice_name": "Thục Đoan (VieNeu v3, giọng kể BUD)" if c["voice"] else None,
            "media_credits": ([{"kind": "ai", "credit": "Ảnh tượng Phật minh hoạ AI (kho BUD, GrokBot)"}] if c["img"] else []),
            "ai_faces": False, "ai_realistic": bool(c["img"]) and c["variant"] != "giay",
            "duration_band": [c["dur"], c["dur"]], "device": f"kekelap_{c['variant']}", "words_on_card": nw,
            "publish": "CHƯA ĐĂNG — chờ Lead/PO duyệt, Lead hẹn giờ"}


def plan_row(c: dict, nw: int, sutta: list[dict], v: dict | None) -> dict:
    return {"id": c["id"], "series": "bud", "lane": "ke_lap_vong", "khung": c["khung"], "style": f"kekelap_{c['variant']}",
            "batch_id": BATCH, "test_cell": "bud_kekelap_14d", "format_subtag": "dense_card_loop" + ("_voice" if v else ""),
            "hook_type": "cau_hoi_doi_thuong", "narrative_structure": "the_tinh_lap_vong",
            "kho_id": c["kho"], "kind": KHO[c["kho"]]["loai"], "title": c["yt"], "card_title": " ".join(c["title"]),
            "script": [K.plain(x) for st in c["stanzas"] for x in st], "channel_note": c["note"],
            "src": c["src"], "sub_src": c["pali"], "words_on_card": nw, "read_time_s": [round(nw / 4, 1), round(nw / 3, 1)],
            "dur": c["dur"], "tts": bool(v), "voice_lines": v["lines"] if v else [], "voice_spec": v["spec"] if v else None,
            "bgm": c["music"], "bgm_file": MUSIC[c["music"]][0],
            "img": K.IMG[c["img"]][0] if c["img"] else None, "img_kind": "ai" if c["img"] else "css_svg",
            "sutta_check": sutta, "related_long": LONG[c["long"]][0],
            "job": f"hyperframes_short/jobs/{c['id']}", "out": f"output/cl_staging/bud/out/{c['id']}.mp4"}


def build(c: dict, render: bool) -> dict:
    job = JOBS / c["id"]
    job.mkdir(parents=True, exist_ok=True)
    (job / "hyperframes.json").write_text(json.dumps({"paths": {"blocks": ".", "components": "components", "assets": "assets"}}))
    (job / "index.html").write_text(compose(c, job), encoding="utf-8")
    nw = words(c)
    sutta = sutta_check(c)
    v = tts(c, job)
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
        rep["music_loop"] = music_bed(c, bed)
        final = bed
        if v:
            final = job / "mix.wav"
            rep["mix"] = mix_voice(bed, v, final, c["dur"])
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


# ---------------------------------------------------------------- tờ ghép cho Lead
def contact_sheet() -> Path:
    cards = [card(c) for c in CARDS]
    tw, th = 270, 480
    cols = 7
    pad = 92
    sheet = Image.new("RGB", (cols * tw, 2 * (th + pad) + 40), "white")
    d = ImageDraw.Draw(sheet)
    try:
        fnt = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 13)
        big = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 18)
    except OSError:
        fnt = big = ImageFont.load_default()
    d.text((8, 8), "BUD thẻ kệ lặp vòng — lô 2 (14 ngày). Hàng trên: SÁNG (Lời hay đầu ngày) · hàng dưới: TỐI (Kệ an yên trước khi ngủ). "
           "Khung giữa video (t = dur/2).", fill="black", font=big)
    for i, c in enumerate(cards):
        row = 0 if c["khung"] == "sang" else 1
        col = [x for x in cards if x["khung"] == c["khung"]].index(c)
        mp4 = OUT / f"{c['id']}.mp4"
        x0, y0 = col * tw, 40 + row * (th + pad)
        if mp4.exists():
            sheet.paste(K.grab(mp4, c["dur"] / 2, tw).resize((tw, th)), (x0, y0))
        else:
            d.rectangle([x0 + 4, y0 + 4, x0 + tw - 4, y0 + th - 4], outline="red")
            d.text((x0 + 10, y0 + 10), "chưa render", fill="red", font=fnt)
        meta = [f"{c['id'][-2:]} · {c['kho']} · {c['variant']} · {c['music']}" + (" · GIỌNG" if c["voice"] else ""),
                c["yt"], f"{c['src'][:40]}"]
        for j, t in enumerate(meta):
            d.text((x0 + 4, y0 + th + 4 + j * 17), t, fill="black" if j else (160, 30, 30), font=fnt)
    out = OUT / "bud_kekelap_lo2_sheet.jpg"
    sheet.save(out, quality=86)
    return out


def check_rotation() -> None:
    seq = [card(c) for c in CARDS]
    for a, b in zip(seq, seq[1:]):
        assert a["variant"] != b["variant"], (a["id"], b["id"], "cùng kiểu liền nhau")
        assert a["music"] != b["music"], (a["id"], b["id"], "cùng nhạc liền nhau")
    for kh in ("sang", "toi"):
        s = [x for x in seq if x["khung"] == kh]
        for a, b in zip(s, s[1:]):
            assert a["variant"] != b["variant"] and a["music"] != b["music"], (a["id"], b["id"])
    assert len({x["variant"] for x in seq}) >= 5
    assert sum(1 for x in seq if x["voice"]) == 5
    used = {x["kho"] for x in seq}
    assert len(used) == 14 and not used & {"k13"}, used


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

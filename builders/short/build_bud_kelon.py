"""Short BUD "kệ lớn" (bud_kelon_*): Phật / Bồ Tát là chủ thể lớn tràn mép, lời kệ ngắn ở phần còn lại, vòng lặp liền.

Thay khuôn "thẻ kệ dày chữ" (build_bud_kekelap*.py, tượng nằm trong khung tròn nhỏ). Dùng lại của hai file đó: kho kệ,
đối chiếu kinh, nhạc lặp vòng, giọng, mux, tờ khung, packaging.

Mỗi khung hình ghép từ các lớp, mọi chuyển động là hàm của p = t/dur với số vòng nguyên nên khung cuối nối liền khung 0:
  nền (đã vá chỗ tượng) -> trăng (tuỳ chọn) -> hào quang + tia (WebGL) -> tượng tách nền (parallax, tiến lại rồi lùi)
  -> ánh sáng lướt trên tượng -> khói / sương (WebGL) -> màn tối dưới chữ -> bụi sáng / cánh sen / đèn nến (canvas) -> chữ.

Thêm một kệ mới = thêm một mục vào CARDS:
  base    id thẻ trong lô 2 / lô 3 (lấy kệ, nguồn, nhạc, giọng, packaging); lines = [(kiểu, dòng)] chọn NGUYÊN VĂN từ kho
          (kiểu "" thường, "!" câu nhấn, "|" = ngắt khổ); builder tự soát từng chữ với kho, lệch là dừng.
  fig     ảnh, scale (px khung / px ảnh), src = tâm mặt trong ảnh gốc, at = tâm mặt trên khung 1080x1920, cut = vùng bỏ khỏi mặt nạ
  plate   nền: None = chính ảnh đó (đã vá tượng); hoặc ảnh khác + scale + src/at + flip
  halo    tâm hào quang tính theo khung, r = bán kính, ring / rays / glow 0..1
  fx      bụi, cánh sen, khói (danh sách gốc khói), sương, đèn nến
  text    x, w, y, căn lề, cỡ chữ; pal = bảng màu; shade = CSS của màn tối dưới chữ

Tách nền: Vision của macOS (VNGenerateForegroundInstanceMask), chạy tại máy, mặt nạ lưu ở chunks_cache/matte/.

    .venv/bin/python builders/short/build_bud_kelon.py                      # chỉ đọc: soát lời với kho, liệt kê bài
    .venv/bin/python builders/short/build_bud_kelon.py --snap 0 5           # xem thử (chunks_cache/kelon_preview, không ghi gì khác)
    .venv/bin/python builders/short/build_bud_kelon.py --render [--ids ...] # job + mp4 + packaging + plan; bỏ --ids thì chỉ dựng bài chưa có mp4
    .venv/bin/python builders/short/build_bud_kelon.py --sheet              # tờ ghép so với bài cũ

Packaging đã có thì giữ day/slot/hold/publish Lead đã điền. Không đăng gì. Ra: output/cl_staging/bud/out/bud_kelon_NN.mp4, plan output/cl_staging/bud/plan_kelon.json.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi
from scipy import sparse as sp
from scipy.sparse.linalg import cg

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "builders" / "short"))
import build_bud_kekelap as K  # noqa: E402
import build_bud_kekelap_lo2 as L2  # noqa: E402

# Mọi ảnh gốc của khuôn này (ảnh dọc vẽ riêng + ảnh lấy từ kho Phật giáo). Đặt BUD_KELON_IMG nếu để nơi khác.
IMG_DIR = Path(os.environ.get("BUD_KELON_IMG") or ROOT / "output/cl_staging/long/research/ai_media/bud_kelon")
PREVIEW = ROOT / "chunks_cache" / "kelon_preview"
MATTE = ROOT / "chunks_cache" / "matte"
PLAN = K.BUD / "plan_kelon.json"
SHEET = K.OUT / "bud_kelon_sheet.jpg"
BATCH = "bud_kelon"
W, H = 1080, 1920
MX, MY = 90, 160                      # lề dư quanh khung để parallax không hở mép
PW, PH = W + 2 * MX, H + 2 * MY

CARDS = [
    dict(
        id="bud_kelon_01", base="bud_kekelap_04", layout="phat_phai",
        title=["Sao lòng", "cứ nặng", "chuyện", "đã qua?"],
        lines=[("", "Họ không than tiếc"), ("", "chuyện đã qua,"), ("", "không khấn cầu"), ("", "chuyện chưa tới,"),
               ("|", ""), ("!", "sống bằng những gì"), ("!", "hôm nay có,"), ("", "nên gương mặt"), ("", "sáng trong.")],
        fig=dict(img="bud_c014_phat_thich_ca.png", scale=1.86, src=(720, 250), at=(812, 640), edge=(.45, .45), grade="am", rim="#FFC27A", rim_k=0,
                 holes=[(640, 325, 678, 372, 150), (764, 325, 806, 376, 150)]),
        plate=dict(img="bud_c014_phat_thich_ca.png", scale=1.95, src=(1530, 760), at=(150, 1330), flip=True, tint=(.98, .73, .50)),
        halo=dict(x=812, y=600, r=420, glow=1.45, rays=1.0, ring=.8, col="#FFB851"),
        fx=dict(dust=64, dust_col="#FFD58A", petals=0, smoke=[(1130, 1960, .8), (-20, 1960, .5)], mist=.25, sheen="#FFE2A6"),
        shade="linear-gradient(90deg, rgba(24,10,16,.80) 0%, rgba(24,10,16,.62) 34%, rgba(24,10,16,.12) 58%, rgba(24,10,16,0) 70%),"
              "linear-gradient(180deg, rgba(20,8,14,.35) 0%, rgba(20,8,14,0) 22%, rgba(20,8,14,0) 55%, rgba(20,8,14,.62) 78%, rgba(14,6,10,.9) 100%)",
        text=dict(x=76, y=236, w=560, align="left", title_px=112, title_lh=1.13, body_px=50, body_lh=1.36, hi_px=60, gap=40, font="Playfair Display", fw=800),
        pal=dict(title="#FFF3DC", body="#F6E8D2", hi="#FFC765", hi2="#FFF6D8", src="#E3B57A"),
    ),
    dict(
        id="bud_kelon_02", base="bud_kekelap_08", layout="phat_tren",
        title=["Lỡ làm sai rồi,", "giờ phải làm sao?"],
        lines=[("", "Lỡ làm một điều ác,"), ("", "đừng làm lại, đừng làm nữa."), ("|", ""),
               ("!", "Đã làm một việc lành,"), ("!", "hãy làm lại, làm nhiều lần.")],
        fig=dict(img="bud_c010_phat_thich_ca.png", scale=1.66, src=(962, 262), at=(540, 416), edge=(.36, .5), grade=None, rim="#FFE0A0", rim_k=.2,
                 cut=[dict(ring=(963, 233, 160, 250), ymax=374, keep=(0, 335, 872, 1080))],
                 unk=[(1036, 330, 1190, 420), (862, 330, 965, 420), (724, 322, 872, 350)]),
        plate=None,
        halo=dict(x=540, y=384, r=356, glow=.35, rays=.8, ring=.42, col="#FFE3A2"),
        fx=dict(dust=26, dust_col="#FFF0C0", petals=20, smoke=[], mist=.6, mist_y=1000, sheen="#FFF1C8"),
        shade="linear-gradient(180deg, rgba(44,22,8,0) 0%, rgba(44,22,8,0) 38%, rgba(44,22,8,.70) 50%, rgba(36,17,6,.93) 59%, rgba(26,12,4,.97) 100%)",
        text=dict(x=80, y=962, w=900, align="center", title_px=106, title_lh=1.1, body_px=50, body_lh=1.3, hi_px=60, gap=22, font="Spectral", fw=800),
        pal=dict(title="#FFF6E2", body="#F3E3C6", hi="#FFCF73", hi2="#FFFBE8", src="#D9B27A"),
    ),
    dict(
        id="bud_kelon_03", base="bud_kekelap_11", layout="bo_tat_trai",
        title=["Lời người", "ta nói,", "sao cứ đọng", "mãi trong", "lòng?"],
        lines=[("", "Như giọt nước"), ("", "lăn khỏi lá sen,"), ("", "như nước chẳng"), ("", "thấm vào hoa sen,"), ("|", ""),
               ("!", "bậc hiền trí"), ("!", "không dính mắc.")],
        fig=dict(img="bud_c035_quan_am.png", scale=2.12, src=(640, 212), at=(226, 700), grade="dem", rim="#BFD8FF"),
        plate=dict(img="bud_c032_quan_am.png", scale=1.95, src=(1560, 610), at=(620, 1300), flip=False),
        moon=dict(x=212, y=626, r=338),
        halo=dict(x=212, y=626, r=350, glow=.8, rays=.16, ring=0, col="#BBD2FF"),
        fx=dict(dust=34, dust_col="#DCE8FF", petals=7, smoke=[], mist=.8, mist_y=1620, sheen="#DDE9FF"),
        shade="linear-gradient(270deg, rgba(6,14,38,.74) 0%, rgba(6,14,38,.62) 42%, rgba(6,14,38,.40) 50%, rgba(6,14,38,0) 62%),"
              "linear-gradient(180deg, rgba(6,12,32,.25) 0%, rgba(6,12,32,0) 20%, rgba(6,12,32,0) 62%, rgba(6,12,32,.8) 100%)",
        text=dict(x=474, y=196, w=510, body_w=476, align="left", title_px=108, title_lh=1.11, body_px=58, body_lh=1.32, hi_px=68, gap=34, font="Newsreader", fw=600),
        pal=dict(title="#F6F9FF", body="#DDE7FA", hi="#FFE3A3", hi2="#FFFFFF", src="#DDE7FA"),
    ),
    dict(
        id="bud_kelon_04", base="bud_kekelap_09", layout="can_mat",
        title=["Tâm cứ nghĩ lung tung,", "làm sao cho yên?"],
        lines=[("!", "Người trí giữ gìn tâm,"), ("!", "tâm được giữ đem an vui.")],
        src_label="Lời Phật dạy · Kinh Pháp Cú · kệ 36",
        fig=dict(img="bud_c004_phat_thich_ca.png", scale=1.27, src=(880, 520), at=(560, 636), grade=None, rim="#FFB860"),
        plate=None,
        halo=dict(x=560, y=500, r=560, glow=.55, rays=.0, ring=0, col="#FF9E48"),
        fx=dict(dust=30, dust_col="#FFC77A", petals=0, smoke=[(70, 1500, 1.2), (1040, 1560, 1.0)], mist=.12, smoke_behind=True, candles=9, sheen="#FFE9B8", flicker=.5),
        shade="linear-gradient(180deg, rgba(8,4,2,0) 0%, rgba(8,4,2,0) 47%, rgba(8,4,2,.70) 58%, rgba(8,4,2,.93) 67%, rgba(6,3,1,.98) 100%)",
        text=dict(x=80, y=1112, w=900, align="center", title_px=96, title_lh=1.14, body_px=50, body_lh=1.34, hi_px=66, gap=34, font="Playfair Display", fw=800),
        pal=dict(title="#FFF1D2", body="#EAD9BC", hi="#FFC25E", hi2="#FFF7DC", src="#C99C5C"),
    ),
]


# ---------------------------------------------------------------- khai báo gọn cho loạt bài (05 trở đi)
# màu: (nền tối r,g,b ; câu hỏi ; thân kệ ; nhấn ; vệt sáng ; nguồn ; hào quang ; bụi)
PALS = {
    "vang": ("18,9,3", "#FFF1D2", "#EAD9BC", "#FFC25E", "#FFF7DC", "#C99C5C", "#FFB24E", "#FFC77A"),
    "do": ("30,6,8", "#FFF2DD", "#F3DCC8", "#FFC766", "#FFF8E0", "#D9A56E", "#FFD27A", "#FFD58A"),
    "lam": ("5,9,26", "#F6F9FF", "#D9E3F8", "#FFD98A", "#FFFFFF", "#A9BDE2", "#8FB4FF", "#CFE0FF"),
    "ngoc": ("4,20,22", "#F3FBF4", "#D6EAE2", "#FFDF94", "#FFFFFF", "#9CC4B8", "#FFE9B0", "#F2F2C8"),
    "tim": ("24,8,34", "#FFF3FB", "#EADCF2", "#FFD58C", "#FFFFFF", "#C6A9D8", "#FFD9A0", "#FFE3C0"),
    "luc": ("10,20,9", "#F7FAE6", "#E2EBCB", "#FFD877", "#FFFBE0", "#B4C48A", "#FFF0A8", "#F6F0A8"),
    "nau": ("14,8,5", "#FBEFDC", "#E6D5BE", "#F6BE6C", "#FFF4DA", "#BF9A6C", "#FFC98A", "#FFD9A6"),
    "trang": ("16,15,18", "#FFFFFF", "#E6E3E4", "#FFD9A0", "#FFFFFF", "#B9B0B0", "#FFE6C8", "#FFF0DC"),
}
FONTS = {"play": ("Playfair Display", 800), "spec": ("Spectral", 800), "news": ("Newsreader", 600)}
FX = {
    "nen": dict(dust=30, petals=0, smoke=[(70, 1500, 1.1), (1040, 1560, .9)], mist=.12, smoke_behind=True, candles=9, flicker=.5),
    "huong": dict(dust=34, petals=0, smoke=[(40, 1500, 1.3), (1070, 1500, 1.1)], mist=.3, smoke_behind=True),
    "hoa": dict(dust=26, petals=18, smoke=[], mist=.35),
    "bui": dict(dust=70, petals=0, smoke=[], mist=.2),
    "suong": dict(dust=30, petals=6, smoke=[], mist=.8),
}


def quick(n: int, old: int, kind: str, img: str, title: list, lines: list, pal: str, fx: str, font: str = "play", scale: float = 1.34,
          src=None, at=None, halo: dict | None = None, plate: dict | None = None, src_label: str | None = None, text: dict | None = None, low: bool = False,
          **fig) -> dict:
    """kind: M cận mặt, P nửa trên, R tượng phải, L tượng trái. Ảnh dọc 941x1672: bỏ trống src/at thì phủ kín khung,
    dy (trong fig) đẩy xuống. src = tâm mặt (px ảnh gốc) để đặt hào quang."""
    dark, t, b, hi, hi2, sc, hc, dc = PALS[pal]
    g = lambda *st: "linear-gradient(180deg, " + ", ".join(f"rgba({dark},{a}) {p}%" for a, p in st) + ")"      # noqa: E731
    h = lambda ang, *st: f"linear-gradient({ang}deg, " + ", ".join(f"rgba({dark},{a}) {p}%" for a, p in st) + ")"      # noqa: E731
    src = src or (470, 480)
    dy = fig.pop("dy", 0)
    if at is None:
        at = (round(540 + (src[0] - 470.5) * scale), round(-160 + src[1] * scale + dy))
    F, W8 = FONTS[font]
    # low: bố cục P nhưng chữ hạ thấp như M, chừa chỗ cho vật ở nửa thân (voi của Phổ Hiền)
    T = {
        "M": dict(x=80, y=1112, w=900, align="center", title_px=96, title_lh=1.14, body_px=52, body_lh=1.34, hi_px=66, gap=34),
        "P": dict(x=80, y=962, w=900, align="center", title_px=106, title_lh=1.1, body_px=52, body_lh=1.3, hi_px=60, gap=22),
        "R": dict(x=76, y=236, w=560, align="left", title_px=112, title_lh=1.13, body_px=54, body_lh=1.36, hi_px=62, gap=40),
        "L": dict(x=474, y=196, w=510, body_w=476, align="left", title_px=108, title_lh=1.11, body_px=58, body_lh=1.32, hi_px=68, gap=34),
    }["M" if low else kind] | dict(font=F, fw=W8) | (text or {})
    shade = g((0, 0), (0, 52), (.55, 59), (.93, 68), (.98, 100)) if low else {
        "M": g((0, 0), (0, 47), (.70, 58), (.93, 67), (.98, 100)),
        "P": g((0, 0), (0, 38), (.70, 50), (.93, 59), (.97, 100)),
        "R": h(90, (.80, 0), (.62, 34), (.14, 58), (0, 70)) + "," + g((.3, 0), (0, 22), (0, 55), (.62, 78), (.92, 100)),
        "L": h(270, (.80, 0), (.68, 44), (.40, 54), (0, 68)) + "," + g((.25, 0), (0, 20), (0, 62), (.80, 100)),
    }[kind]
    H0 = {"M": dict(r=560, glow=.35, rays=0, ring=0), "P": dict(r=360, glow=.3, rays=.6, ring=0),
          "R": dict(r=400, glow=.8, rays=.8, ring=.6), "L": dict(r=380, glow=.8, rays=.5, ring=.5)}[kind]
    return dict(
        id=f"bud_kelon_{n:02d}", base=f"bud_kekelap_{old:02d}", layout={"M": "can_mat", "P": "phat_tren", "R": "phat_phai", "L": "bo_tat_trai"}[kind],
        title=title, lines=lines, src_label=src_label, plate=plate, shade=shade, text=T,
        fig=dict(img=img, scale=scale, src=src, at=at, rim=hc, **({"rim_k": .18} | {"edge": (.3, .55)} | {"grade": None} | fig)),
        halo=dict(x=at[0], y=at[1] - 20, col=hc) | H0 | (halo or {}),
        fx=dict(dust_col=dc, sheen=hi2, mist_y=1000 if kind == "P" else 1500) | FX[fx],
        pal=dict(title=t, body=b, hi=hi, hi2=hi2, src=b if kind == "L" or T.get("src_2l") else sc))


G = "bud_c"
KE = "Lời Phật dạy · Kinh Pháp Cú · kệ "
CARDS += [
    quick(5, 5, "L", f"{G}036_quan_am.png", ["Mất", "người thân,", "khóc mãi có", "giúp được", "người đi?"],
          [("", "Người trí mau"), ("", "thổi tan nỗi sầu"), ("", "vừa khởi,"), ("|", ""), ("!", "như gió thổi"), ("!", "bay sợi bông.")],
          "lam", "hoa", "news", 1.22, src=(946, 498), at=(190, 586), grade="dem", edge=(.45, .45),
          plate=dict(img=f"{G}024_phat_thich_ca.png", scale=1.95, src=(400, 420), at=(540, 760))),
    quick(6, 6, "M", "lh_go1.png", ["Thương một điều sẽ mất,", "thương sao cho khỏi đau?"],
          [("", "Vì biết một ngày nó sẽ vỡ,"), ("!", "nên mỗi lần được dùng"), ("!", "là một lần quý giá.")],
          "nau", "huong", "news", src_label="Thiền sư Ajahn Chah, nói về chiếc ly của mình"),
    quick(7, 7, "P", "qa_nuoc.png", ["Nỗi buồn cứ lớn dần,", "làm sao cho nó rơi đi?"],
          [("", "Ai vượt được ái dục thấp hèn,"), ("", "thứ khó vượt nhất trên đời,"), ("|", ""), ("!", "sầu muộn rơi khỏi người ấy"), ("!", "như giọt nước rơi khỏi lá sen.")],
          "lam", "suong", "news", src=(471, 392), dy=110, src_label=KE + "336"),
    quick(8, 10, "P", "tc_rung.png", ["Đời mình,", "ai đang cầm lái?"],
          [("!", "Chính tâm dắt thế gian đi,"), ("!", "chính tâm kéo ta xoay vần."), ("|", ""), ("", "Tâm là một điều duy nhất"), ("", "mà muôn sự đều theo về.")],
          "luc", "bui", "play", src=(478, 358), dy=110),
    quick(9, 12, "P", f"{G}098_bieu_tuong.png", ["Khổ quá,", "liệu có ích gì không?"],
          [("", "Sen không mọc trên đá hoa,"), ("!", "sen mọc lên từ bùn."), ("|", ""), ("", "Nỗi khổ bạn đang mang"), ("", "không phải điều đáng xấu hổ.")],
          "nau", "suong", "spec", 1.08, src=(546, 798), at=(540, 560), holes_bg=[(800, 0, 1500, 640)], halo=dict(r=520, glow=.35, rays=.45),
          src_label="Ý từ Thiền sư Thích Nhất Hạnh, sách Không bùn không sen"),
    quick(10, 13, "M", "tc_canmat.png", ["Bị chê bai,", "lòng cứ chao đảo mãi?"],
          [("!", "Người trí trước lời khen chê"), ("!", "cũng không hề dao động.")],
          "vang", "nen", "play", src=(485, 560), src_label=KE + "81"),
    quick(11, 14, "P", "ds_binhthuoc.png", ["Có bao nhiêu", "thì mới thấy đủ?"],
          [("", "Không bệnh là lợi lớn nhất,"), ("!", "biết đủ là giàu nhất,"), ("", "tin cậy là người thân nhất,"), ("", "Niết-bàn là vui nhất.")],
          "lam", "bui", "play", src=(480, 330), dy=110, src_label=KE + "204"),
    quick(12, 15, "P", "van_thu.png", ["Nói nhiều để làm gì,", "khi một câu đã đủ?"],
          [("", "Dù nói cả ngàn lời"), ("", "mà lời nào cũng vô nghĩa,"), ("|", ""), ("!", "không bằng một lời có nghĩa,"), ("!", "nghe xong lòng được an.")],
          "tim", "bui", "spec", dy=110, src_label=KE + "100", unk=[(110, 10, 235, 565)], seed=[[(161, 45), (139, 119), (151, 565), (218, 565), (186, 123)]]),
    quick(13, 16, "M", "tc_binhminh.png", ["Có ít thì giữ,", "hay có ít vẫn chia?"],
          [("", "Dù chỉ còn miếng ăn cuối cùng,"), ("", "nếu có người nhận,"), ("!", "họ cũng không ăn mà không chia phần.")],
          "vang", "hoa", "spec", src=(530, 430)),
    quick(14, 17, "R", f"{G}090_di_lac.png", ["Xung quanh", "toàn người", "khó chịu,", "sống sao", "cho vui?"],
          [("", "Vui thay, ta sống"), ("", "không hận giữa"), ("", "người hận thù;"), ("|", ""), ("!", "giữa những người"), ("!", "hận thù, ta sống"), ("!", "lòng không hận.")],
          "nau", "bui", "play", 1.2, src=(1131, 347), at=(884, 405), text=dict(title_px=86, x=68, y=226, w=470, body_px=52, hi_px=56), src_label=KE + "197",
          halo=dict(ring=.45, glow=.6)),
    quick(15, 18, "M", "ds_canmat.png", ["Gặp chuyện khó,", "sao lòng đau gấp đôi?"],
          [("!", "Như người trúng một mũi tên"), ("!", "mà không trúng mũi thứ hai.")],
          "lam", "nen", "spec", src=(470, 502)),
    quick(16, 19, "P", "pho_hien.png", ["Không ai hiểu mình,", "đi một mình có sao không?"],
          [("!", "Hãy một mình bước tới"), ("!", "như voi lớn giữa rừng sâu.")],
          "nau", "suong", "news", 1.17, src=(442, 370), at=(507, 256), low=True, text=dict(y=1146, gap=26), halo=dict(r=300), src_label=KE + "329"),
    # bản làm lại của 16 (16 đã đăng): kệ 328-330 gắn với chuyện voi Pārileyyaka ở với Phật trong rừng
    quick(16, 19, "P", "tc_voi.png", ["Không ai hiểu mình,", "đi một mình có sao không?"],
          [("", "Nếu không gặp bạn hiền,"), ("", "như vua bỏ lại đất đã chiếm,"), ("|", ""), ("!", "hãy một mình bước tới"), ("!", "như voi lớn giữa rừng sâu.")],
          "luc", "bui", "news", src=(274, 400), halo=dict(r=330, rays=.5), src_label=KE + "329") | dict(id="bud_kelon_16b", new_slot=True),
    quick(17, 20, "R", f"{G}002_phat_thich_ca.png", ["Cha mẹ", "già rồi,", "con làm gì", "cho đủ?"],
          [("", "Cha mẹ được gọi"), ("", "là Phạm Thiên,"), ("|", ""), ("!", "là những người"), ("!", "thầy đầu tiên,"), ("|", ""), ("", "đáng được con cái"), ("", "cúng dường.")],
          "luc", "bui", "spec", 2.2, src=(1405, 249), at=(838, 560),
          text=dict(w=520, src_px=33, src_fw=600, src_2l=True, scrim=(8, 16, 7, .66, 760, 1440), scrim_w=430), halo=dict(r=330, ring=.55, glow=.55, rays=.7)),
    quick(18, 21, "M", "dt_ngoc.png", ["Làm điều ác rồi,", "trốn nghiệp được không?"],
          [("!", "Khắp mặt đất không có chỗ"), ("!", "thoát được nghiệp ác mình làm.")],
          "nau", "huong", "play", 1.62, src=(521, 380), at=(610, 610), src_label=KE + "127"),
    quick(19, 22, "P", "tc_banthan.png", ["Đêm nằm trằn trọc,", "làm sao cho ngủ yên?"],
          [("", "Cắt hết mọi sợi dây níu kéo,"), ("", "gỡ nỗi lo nặng trong tim,"), ("|", ""), ("!", "người tâm lặng ngủ an giấc,"), ("!", "vì lòng đã tìm được bình yên.")],
          "ngoc", "bui", "news", src=(514, 310), dy=145),
    quick(20, 23, "R", f"{G}027_phat_thich_ca.png", ["Bị chửi mắng,", "nên cãi lại", "hay im lặng?"],
          [("", "Như voi giữa trận"), ("", "hứng mũi tên"), ("", "từ cung bay tới,"), ("|", ""), ("!", "ta sẽ nhẫn chịu"), ("!", "lời thô ác.")],
          "trang", "huong", "news", 1.55, src=(957, 262), at=(852, 620),
          text=dict(title_px=90, body_px=56, hi_px=64, src_px=33, src_fw=600, src_2l=True, scrim=(10, 10, 12, .74, 860, 1160), scrim_w=470), halo=dict(r=380, ring=.6, glow=.5, rays=.6), src_label=KE + "320"),
    quick(21, 24, "M", f"{G}064_van_thu.png", ["Bị nói nặng mà im lặng,", "có phải là thua?"],
          [("", "Cái gì vơi thì kêu vang,"), ("!", "cái gì đầy thì yên lặng.")],
          "vang", "bui", "news", 1.55, src=(966, 473), at=(540, 724)),
    quick(22, 25, "P", "vi_da.png", ["Giận quá, làm sao", "để không bùng lên?"],
          [("!", "Lấy không giận thắng giận,"), ("", "lấy hiền lành thắng ác,"), ("", "lấy cho đi thắng keo kiệt,"), ("", "lấy chân thật thắng dối gian.")],
          "do", "nen", "play", dy=110, src_label=KE + "223"),
    quick(23, 26, "L", f"{G}042_quan_am.png", ["Chia tay rồi,", "sao vẫn nhớ", "người cũ?"],
          [("", "Từ luyến ái"), ("", "sinh sầu."), ("|", ""), ("!", "Ai đã gỡ được"), ("!", "luyến ái, thì"), ("!", "không sầu.")],
          "tim", "hoa", "news", 2.35, src=(955, 235), at=(168, 640),
          text=dict(x=500, w=480, body_w=460, src_px=33, src_fw=600, src_2l=True, scrim=(20, 6, 30, .74, 560, 1290)), halo=dict(col="#E9D8FF", r=330)),
    quick(24, 27, "M", f"{G}079_the_chi.png", ["Người làm mình đau,", "có nên tha thứ không?"],
          [("!", "Chỉ lòng không hận"), ("!", "mới làm hận lắng.")],
          "vang", "huong", "spec", 1.55, src=(960, 462), at=(540, 706), src_label=KE + "5"),
    quick(25, 28, "P", "di_lac.png", ["Phúc lớn nhất đời người,", "nằm ở đâu?"],
          [("", "Chăm sóc mẹ cha,"), ("", "thương yêu vợ con,"), ("", "làm việc không rối ren:"), ("!", "đó là phúc lành cao nhất.")],
          "vang", "hoa", "spec", src=(490, 280), dy=110, halo=dict(glow=.2, rays=.35)),
    quick(26, 29, "R", f"{G}030_phat_thich_ca.png", ["Thêm một năm", "trôi qua,", "mình đã sống", "sâu chưa?"],
          [("", "Dù sống"), ("", "một trăm năm"), ("", "mà buông thả,"), ("", "tâm tán loạn,"), ("|", ""), ("!", "không bằng sống"), ("!", "một ngày giữ giới,"), ("!", "tâm lắng yên.")],
          "vang", "nen", "spec", 2.2, src=(957, 215), at=(858, 540),
          text=dict(title_px=100, w=520, body_px=54, src_px=33, src_fw=600, src_2l=True, scrim=(16, 8, 2, .80, 640, 1330), scrim_w=440), halo=dict(r=430, ring=0, glow=.3, rays=.4), src_label=KE + "110"),
    quick(27, 30, "M", "dat_ma.png", ["Hơn thua với người,", "rốt cuộc được gì?"],
          [("!", "Thắng được mình"), ("!", "thật hơn thắng mọi người khác.")],
          "do", "huong", "play", src_label=KE + "104"),
    quick(28, 31, "P", "add_tiepdan.png", ["Biết là nên buông,", "sao mãi không buông được?"],
          [("", "Buông cái đã qua,"), ("", "buông cái chưa tới,"), ("|", ""), ("!", "buông cả bây giờ,"), ("!", "sang tới bờ kia.")],
          "do", "bui", "news", src=(495, 330), dy=110, src_label=KE + "348"),
]


# ---------------------------------------------------------------- nội dung
def base_card(cid: str) -> dict:
    """Thẻ gốc + module của lô chứa nó (mod: KHO, sutta_check, packaging đúng lô)."""
    for name in ("build_bud_kekelap_lo2", "build_bud_kekelap_lo3"):
        mod = importlib.import_module(name)
        row = next((c for c in mod.CARDS if c["id"] == cid), None)
        if row:
            return {**mod.card(row), "mod": mod}
    raise SystemExit(f"không có thẻ gốc {cid}")


def norm(s: str) -> str:
    return " ".join(re.findall(r"[\wÀ-ỹ]+", s.lower()))


def check_text(c: dict, b: dict) -> int:
    """Câu hỏi và từng khổ kệ phải là một đoạn liền, nguyên chữ trong kho. Trả về số chữ trên hình (trừ nguồn)."""
    assert norm(" ".join(c["title"])) == norm(" ".join(b["title"])), (c["id"], "câu hỏi lệch")
    kho = norm(" ".join(b["mod"].KHO[b["kho"]]["loi_viet"]))
    st, cur = [], []
    for k, x in c["lines"] + [("|", "")]:
        if k == "|":
            st.append(norm(" ".join(cur)))
            cur = []
        else:
            cur.append(x)
    for s in st:
        assert s and s in kho, (c["id"], "không nguyên văn kho", s)
    n = len(" ".join([norm(" ".join(c["title"])), *st]).split())
    assert n <= 40, (c["id"], n)
    return n


# ---------------------------------------------------------------- ảnh
def find_img(name: str) -> Path:
    p = IMG_DIR / name
    if not p.exists():
        raise SystemExit(f"thiếu ảnh {name} trong {IMG_DIR} (đổi bằng BUD_KELON_IMG)")
    return p


SWIFT = r'''
import Foundation
import Vision
import CoreImage
let a = CommandLine.arguments
let h = VNImageRequestHandler(url: URL(fileURLWithPath: a[1]))
let r = VNGenerateForegroundInstanceMaskRequest()
try h.perform([r])
guard let o = r.results?.first else { exit(2) }
let b = try o.generateScaledMaskForImage(forInstances: o.allInstances, from: h)
try CIContext().writePNGRepresentation(of: CIImage(cvPixelBuffer: b), to: URL(fileURLWithPath: a[2]), format: .L8,
                                       colorSpace: CGColorSpace(name: CGColorSpace.linearGray)!)
'''


def matte(img: Path) -> np.ndarray:
    MATTE.mkdir(parents=True, exist_ok=True)
    out = MATTE / f"{hashlib.sha1(img.read_bytes()).hexdigest()[:16]}.png"
    if not out.exists():
        exe = MATTE / "vnmatte"
        if not exe.exists():
            (MATTE / "vnmatte.swift").write_text(SWIFT)
            K.sh(["swiftc", "-O", str(MATTE / "vnmatte.swift"), "-o", str(exe)])
        K.sh([str(exe), str(img), str(out)])
    return np.asarray(Image.open(out).convert("L"), np.float32) / 255


def fill(rgb: np.ndarray, known: np.ndarray) -> np.ndarray:
    """Vá vùng known = 0 bằng kim tự tháp kéo-đẩy (mượt, không vệt)."""
    levels, a, w = [], rgb * known[..., None], known.copy()
    while min(w.shape) > 2:
        levels.append((a, w))
        h2, w2 = (w.shape[0] + 1) // 2, (w.shape[1] + 1) // 2
        pa = np.pad(ndi.gaussian_filter(a, (1, 1, 0)), ((0, 1), (0, 1), (0, 0)), "edge")[::2, ::2][:h2, :w2]
        pw = np.pad(ndi.gaussian_filter(w, 1), ((0, 1), (0, 1)), "edge")[::2, ::2][:h2, :w2]
        a, w = pa, pw
    res = a / np.maximum(w, 1e-6)[..., None]
    for a, w in reversed(levels):
        hh, ww = w.shape
        up = np.stack([np.asarray(Image.fromarray(res[..., i].astype(np.float32)).resize((ww, hh), Image.BICUBIC)) for i in range(3)], -1)
        k = np.clip(w, 0, 1)[..., None]
        res = np.where(k > 1e-3, a + up * (1 - k), up)
    return res


def edge_from_core(rgb: np.ndarray, core: np.ndarray) -> np.ndarray:
    """Màu ở viền = màu điểm lõi gần nhất, làm mượt nhẹ (giữ nét tối của lọn tóc, không thành dải phẳng)."""
    iy, ix = ndi.distance_transform_edt(~core, return_distances=False, return_indices=True)
    out = rgb[iy, ix]
    return np.where(core[..., None], rgb, ndi.gaussian_filter(out, (.8, .8, 0)))


def cut_mask(m: np.ndarray, cuts: list[dict]) -> np.ndarray:
    yy, xx = np.mgrid[:m.shape[0], :m.shape[1]]
    for c in cuts:
        cx, cy, r0, r1 = c["ring"]
        d = np.hypot(xx - cx, yy - cy)
        kill = (d > r0) & (d < r1) & (yy < c["ymax"])
        x0, y0, x1, y1 = c["keep"]
        kill &= ~((xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1))
        m = m * (1 - ndi.gaussian_filter(kill.astype(np.float32), 1.0))
    lab, n = ndi.label(m > .4)
    if n > 1:                        # bỏ mảnh rời nhỏ
        sz = ndi.sum(m > .4, lab, range(1, n + 1))
        keep = ndi.binary_dilation(lab == 1 + int(np.argmax(sz)), iterations=4)
        m = m * keep
    return m


def refine(rgb: np.ndarray, m: np.ndarray, unk: list, out_px: int = 11, in_px: int = 6, sure: np.ndarray | None = None) -> np.ndarray:
    """Tách mép chính xác (closed-form matting, Levin 2008) trong dải hẹp quanh mép mặt nạ Vision; ngoài dải giữ 0/1.
    unk = các ô [x0,y0,x1,y1] mà mặt nạ thô sai nhiều, để thuật toán tự quyết theo màu."""
    I = np.pad(rgb / 255.0, ((1, 1), (1, 1), (0, 0)), "edge").astype(np.float64)
    fg = np.pad(m > .5, 1, "edge")
    band = ndi.binary_dilation(fg, iterations=out_px) & ~ndi.binary_erosion(fg, iterations=in_px, border_value=1)
    for x0, y0, x1, y1 in unk:
        band[y0 + 1:y1 + 1, x0 + 1:x1 + 1] = True
    if sure is not None:
        band &= ~np.pad(sure, 1)
    hh, ww = fg.shape
    win = ndi.binary_dilation(band, np.ones((3, 3)))
    win[[0, -1]] = False
    win[:, [0, -1]] = False
    cy, cx = np.nonzero(win)
    off = np.array([(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)])
    idx = (cy[:, None] + off[:, 0]) * ww + cx[:, None] + off[:, 1]
    X = I.reshape(-1, 3)[idx]
    mu = X.mean(1, keepdims=True)
    D = X - mu
    cov = np.einsum("nki,nkj->nij", D, D) / 9 + np.eye(3) * (1e-6 / 9)
    G = (1 + np.einsum("nki,nij,nlj->nkl", D, np.linalg.inv(cov), D)) / 9
    V = np.eye(9)[None] - G
    N = hh * ww
    Lp = sp.coo_matrix((V.ravel(), (np.repeat(idx, 9, 1).ravel(), np.tile(idx, (1, 9)).ravel())), shape=(N, N)).tocsr()
    u = np.flatnonzero(band.ravel())
    known = (fg & ~band).ravel().astype(np.float64)
    A = Lp[u][:, u] + sp.eye(len(u)) * 1e-7
    b = -(Lp[u] @ known)
    d = 1 / A.diagonal()
    x, _ = cg(A, b, x0=fg.ravel()[u].astype(np.float64), rtol=1e-5, maxiter=1500, M=sp.diags(d))
    a = known.copy()
    a[u] = np.clip(x, 0, 1)
    return a.reshape(hh, ww)[1:-1, 1:-1].astype(np.float32)


def place(a: np.ndarray, scale: float, src, at, flip: bool = False, mode: str = "nearest") -> np.ndarray:
    """Đặt ảnh lên khung có lề (PW x PH): điểm src của ảnh rơi đúng điểm at của khung 1080x1920."""
    h, w = a.shape[:2]
    if flip:
        a, src = a[:, ::-1], (w - 1 - src[0], src[1])
    big = np.stack([np.asarray(Image.fromarray(a[..., i].astype(np.float32)).resize(
        (round(w * scale), round(h * scale)), Image.LANCZOS)) for i in range(a.shape[2])], -1)
    ox, oy = round(at[0] + MX - src[0] * scale), round(at[1] + MY - src[1] * scale)
    ys, xs = np.arange(PH) - oy, np.arange(PW) - ox
    if mode == "zero":
        out = np.zeros((PH, PW, a.shape[2]), np.float32)
        iy, ix = (ys >= 0) & (ys < big.shape[0]), (xs >= 0) & (xs < big.shape[1])
        out[np.ix_(iy, ix)] = big[np.ix_(ys[iy], xs[ix])]
        return out
    def mirror(i: np.ndarray, n: int) -> np.ndarray:
        i = np.abs(i) % (2 * n - 2)
        return np.where(i >= n, 2 * n - 2 - i, i)
    return big[np.ix_(mirror(ys, big.shape[0]), mirror(xs, big.shape[1]))]


def hexrgb(s: str) -> np.ndarray:
    return np.array([int(s[i:i + 2], 16) for i in (1, 3, 5)], np.float32)


def grade(rgb: np.ndarray, how: str | None) -> np.ndarray:
    x = np.clip(rgb, 0, 255) / 255
    lum = (x @ np.array([.299, .587, .114], np.float32))[..., None]
    if how == "dem":                 # ngày -> đêm trăng: bớt màu, ngả lam, sáng giữ ở vùng sáng
        x = lum + (x - lum) * .55
        x = np.clip((x - .04) / .92, 0, 1) ** 1.28
        x = x * np.array([.80, .92, 1.14], np.float32) + np.array([.0, .008, .03], np.float32)
    elif how == "am":                # nâng tượng tối dưới hoàng hôn thành vàng ấm
        x = np.clip(x * 1.42, 0, 1) ** (.92 - .10 * lum)
        g = (x @ np.array([.299, .587, .114], np.float32))[..., None]
        x = np.clip(g + (x - g) * 1.12, 0, 1) * np.array([1.08, .985, .86], np.float32)
    return np.clip(x, 0, 1) * 255


def rim_light(rgb: np.ndarray, al: np.ndarray, col: str, power: float = .55) -> np.ndarray:
    """Viền sáng phía trong mép tượng (ngược sáng từ hào quang), không vẽ ra ngoài nên không thành viền cắt."""
    inner = np.clip(1 - ndi.gaussian_filter(al, 9), 0, 1) * al
    top = np.clip(1.25 - np.linspace(0, 1.5, al.shape[0], dtype=np.float32), 0, 1)[:, None]
    k = (np.clip(inner * 1.6, 0, 1) ** 1.3 * power * top)[..., None]
    c = hexrgb(col)
    return 255 - (255 - rgb) * (1 - k * c / 255)


def moon_png(job: Path, r: int) -> None:
    """Mặt trăng thật từ bud_c047 (phần bị bóng tượng che được vá, đằng nào cũng nằm sau đầu Bồ Tát)."""
    im = np.asarray(Image.open(find_img("bud_c047_quan_am.png")).convert("RGB"), np.float32)
    cx, cy, R = MOON_SRC
    crop = im[cy - R:cy + R, cx - R:cx + R]
    yy, xx = np.mgrid[-R:R, -R:R]
    d = np.hypot(xx, yy)
    lum = crop.mean(-1)
    dark = ndi.binary_dilation((lum < 95) & (d < R * .985), iterations=7)
    f = fill(crop, (~dark & (d < R * .97)).astype(np.float32))
    k = np.clip(ndi.gaussian_filter(dark.astype(np.float32), 5), 0, 1)[..., None]     # vân mặt trăng cho chỗ vá: mượn nửa đối xứng
    alt = np.where((d < R * .95)[..., None], fill(crop, (~dark & (d < R * .97)).astype(np.float32))[::-1, ::-1], f)
    f = f + k * (alt - ndi.gaussian_filter(alt, (26, 26, 0)))
    a = np.clip((R * .965 - d) / 5, 0, 1)
    g = f.mean(-1, keepdims=True)
    f = np.clip((f * .5 + g * .5) * np.array([.96, 1.0, 1.08]) * 1.12, 0, 255)
    o = Image.fromarray(np.dstack([f, a * 255]).astype(np.uint8)).resize((2 * r, 2 * r), Image.LANCZOS)
    o.save(job / "assets" / "moon.webp", "WEBP", quality=92)


MOON_SRC = (957, 312, 262)


def images(c: dict, job: Path) -> None:
    A = job / "assets"
    A.mkdir(parents=True, exist_ok=True)
    f = c["fig"]
    p = find_img(f["img"])
    rgb = np.asarray(Image.open(p).convert("RGB"), np.float32)
    raw = matte(p)
    m0 = cut_mask(raw, f.get("cut", []))
    for x0, y0, x1, y1, lum in f.get("holes", []):       # khe trời lọt giữa tai và cổ: sáng hơn ngưỡng là nền
        box = m0[y0:y1, x0:x1]
        box[ndi.binary_opening(rgb[y0:y1, x0:x1].mean(-1) > lum, iterations=1)] = 0
    sure = np.zeros(m0.shape, bool) if f.get("seed") else None
    for poly in f.get("seed", []):                       # vật mảnh Vision bỏ sót (thân gươm): đa giác chắc chắn thuộc tượng
        im = Image.new("L", m0.shape[::-1])
        ImageDraw.Draw(im).polygon(poly, fill=255)
        sure |= np.asarray(im) > 0
        m0 = np.maximum(m0, sure.astype(np.float32))
    m = refine(rgb, m0, f.get("unk", []), f.get("out_px", 11), f.get("in_px", 6), sure)
    # tượng: màu mép lấy từ phần lõi (khử nền dính ở viền), co mép ~1 px
    core = ndi.binary_erosion(m > .97, iterations=f.get("core", 1), border_value=1).astype(np.float32)
    # nền là chính ảnh đó thì giữ màu mép gốc (tệp vào nền); nền khác thì thay màu mép bằng màu lõi
    clean = rgb if c["plate"] is None else edge_from_core(rgb, core > 0)
    edge = np.clip((ndi.gaussian_filter(m, .6) - f.get("edge", (.14, .78))[0]) / f.get("edge", (.14, .78))[1], 0, 1)
    al = place(edge[..., None], f["scale"], f["src"], f["at"], mode="zero")[..., 0]
    fig = grade(place(clean, f["scale"], f["src"], f["at"]), f.get("grade"))
    fig = rim_light(fig, np.clip(al, 0, 1), f["rim"], f.get("rim_k", .55))
    # ảnh gốc hết trước đáy khung (cận mặt): tắt dần về tối để không lộ đường cắt
    end = f["at"][1] + MY + (rgb.shape[0] - f["src"][1]) * f["scale"]
    foot = np.clip((end - 30 - np.arange(PH, dtype=np.float32)) / 300, 0, 1)[:, None, None] if end < PH else np.ones((PH, 1, 1), np.float32)
    foot = foot * foot * (3 - 2 * foot)
    al = al * foot[..., 0]              # tượng tan dần vào nền, không chặn ngang lớp hào quang phía sau
    Image.fromarray(np.dstack([np.clip(fig, 0, 255), np.clip(al, 0, 1) * 255]).astype(np.uint8), ).save(
        A / "fig.webp", "WEBP", quality=93, alpha_quality=100, method=4)
    # nền
    b = c["plate"] or dict(img=f["img"], scale=f["scale"], src=f["src"], at=f["at"])
    q = find_img(b["img"])
    brgb, bm = (rgb, m) if c["plate"] is None else (np.asarray(Image.open(q).convert("RGB"), np.float32), matte(q))
    hole = ndi.binary_dilation(bm > .05, iterations=12)
    bg = np.where(hole[..., None], fill(brgb, (~hole).astype(np.float32)), brgb)
    for x0, y0, x1, y1 in f.get("holes_bg", []) if c["plate"] is None else []:      # xoá vật thừa trên nền
        hole[y0:y1, x0:x1] = True
    bg = np.where(hole[..., None], fill(brgb, (~hole).astype(np.float32)), brgb)
    soft = ndi.gaussian_filter(hole.astype(np.float32), 6)[..., None]
    bg = bg * (1 - soft) + ndi.gaussian_filter(bg, (7, 7, 0)) * soft
    bg = place(bg, b["scale"], b["src"], b["at"], b.get("flip", False))
    if b.get("tint"):
        bg = np.clip(bg / 255, 0, 1) ** 1.18 * np.array(b["tint"], np.float32) * 255
    if c["plate"] is None:
        bg *= foot
    if b.get("blur"):
        bg = ndi.gaussian_filter(bg, (b["blur"], b["blur"], 0))
    Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8)).save(A / "plate.webp", "WEBP", quality=90)
    if c.get("moon"):
        moon_png(job, c["moon"]["r"])


# ---------------------------------------------------------------- HTML
GLSL = r"""
precision highp float;
uniform vec2 R; uniform float p, uGlow, uRays, uRing, uRad, uMist, uMistY, uFl, uCyc; uniform vec2 H; uniform vec3 C;
uniform vec3 S0, S1; uniform int mode;
const float TAU = 6.2831853;
float hash(vec2 q){ q = fract(q * vec2(123.34, 456.21)); q += dot(q, q + 45.32); return fract(q.x * q.y); }
float vn(vec2 q){ vec2 i = floor(q), f = fract(q); f = f*f*f*(f*(f*6.-15.)+10.);
  return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y); }
float fbm(vec2 q){ float a=.5, s=0.; for(int i=0;i<5;i++){ s+=a*vn(q); q=mat2(1.6,1.2,-1.2,1.6)*q+7.3; a*=.5; } return s; }
// khói: nhiễu bẻ cong, đỉnh gợn mảnh; mọi trường trôi được trộn hai pha nên p=1 trùng p=0
float wisp(vec2 q, float t){ vec2 w = vec2(fbm(q*.8+vec2(0.,t*1.3)), fbm(q*.8+vec2(5.2,t*1.1+2.)));
  float n = fbm(vec2(q.x*1.5, q.y*.55) + 1.9*w + vec2(0., t*2.)); return pow(1.-abs(2.*n-1.), 5.5); }
float plume(vec2 u, vec3 s, float k){
  float y = (s.y - u.y) / 1000.; if (s.z <= 0. || y < 0.) return 0.;
  float sway = .055*sin(TAU*(p + y*.9) + s.x) * smoothstep(0.,.8,y) + .03*sin(TAU*(2.*p - y*1.7) + s.x*.7);
  float x = (u.x - s.x)/1000. - sway;
  float wd = .035 + .17*y;
  float env = exp(-x*x/(wd*wd)) * smoothstep(0.,.12,y) * (1.-smoothstep(.75,1.5,y));
  vec2 q = vec2(x*6.5/(.55+.8*y), y*4.2) + k;
  float f = fract(p*uCyc), sp = 1.35/uCyc*2.;
  float a = wisp(q, f*sp), b = wisp(q, (f-1.)*sp);
  return s.z * env * (a*(1.-f) + b*f) / sqrt(f*f+(1.-f)*(1.-f));
}
void main(){
  vec2 u = vec2(gl_FragCoord.x, R.y - gl_FragCoord.y) / R * vec2(1080., 1920.);
  vec3 col = vec3(0.);
  if (mode == 0) {
    vec2 d = u - H; float r = length(d) / uRad, a = atan(d.y, d.x);
    float br = .5 + .5*sin(TAU*uCyc*p);
    float g = exp(-r*r*1.55) * (.80 + .20*br) + .22*exp(-r*.9);
    // tia: tần số góc nguyên, pha quay số vòng nguyên
    float ry = .5+.5*cos(18.*a + TAU*p); ry *= .55+.45*cos(11.*a - TAU*p + 1.3); ry += .55*pow(.5+.5*cos(29.*a + TAU*2.*p + .7), 3.)*(.6+.4*cos(7.*a + TAU*p));
    ry = max(ry, 0.) * exp(-r*.62) * smoothstep(.35, 1.05, r) * (.8+.2*sin(TAU*p+2.));
    float ring = exp(-pow((r-1.)*34., 2.)) + .55*exp(-pow((r-.93)*60., 2.)) + .20*exp(-pow((r-1.)*7., 2.));
    ring *= .72 + .28*cos(3.*a - TAU*uCyc*p);
    col = C * (uGlow*g*uFl + uRays*ry*.62) + mix(C, vec3(1.,.95,.78), .22) * uRing*ring*1.1;
  } else {
    float s = plume(u, S0, 3.1) + plume(u, S1, 11.7);
    float f = fract(p*uCyc), sp = .9/uCyc*2.;
    vec2 q = u/vec2(620., 260.);
    float ma = fbm(q + vec2(f*sp, 0.) + 1.4*fbm(q*.7 + f*sp*.5)), mb = fbm(q + vec2((f-1.)*sp, 0.) + 1.4*fbm(q*.7 + (f-1.)*sp*.5));
    float m = (ma*(1.-f) + mb*f); m = smoothstep(.42, .95, m);
    float band = exp(-pow((u.y - uMistY)/330., 2.));
    col = mix(C, vec3(1.), .55) * (s*.62 + uMist*m*band*.75);
  }
  float dth = (hash(gl_FragCoord.xy + .5) - .5) / 255.;
  col = 1. - exp(-col*1.15);
  gl_FragColor = vec4(col + dth, 1.);
}
"""

JS = r"""
const TAU = Math.PI * 2, $ = s => document.querySelector(s), frac = x => x - Math.floor(x);
const cl = (x, a, b) => Math.max(a, Math.min(b, x));
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
function rng(s) { return () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function gl(id, mode) {
  const c = $(id), g = c.getContext("webgl", { preserveDrawingBuffer: true, antialias: false, alpha: false });
  const mk = (t, s) => { const o = g.createShader(t); g.shaderSource(o, s); g.compileShader(o);
    if (!g.getShaderParameter(o, g.COMPILE_STATUS)) throw new Error(g.getShaderInfoLog(o)); return o; };
  const P = g.createProgram(); g.attachShader(P, mk(g.VERTEX_SHADER, "attribute vec2 a; void main(){ gl_Position = vec4(a, 0., 1.); }"));
  g.attachShader(P, mk(g.FRAGMENT_SHADER, GLSL)); g.linkProgram(P); g.useProgram(P);
  g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), g.STATIC_DRAW);
  g.enableVertexAttribArray(0); g.bindAttribLocation(P, 0, "a"); g.vertexAttribPointer(g.getAttribLocation(P, "a"), 2, g.FLOAT, false, 0, 0);
  const U = n => g.getUniformLocation(P, n), h = CFG.halo, x = CFG.fx, S = i => x.smoke[i] || [0, 0, 0];
  g.viewport(0, 0, c.width, c.height); g.uniform2f(U("R"), c.width, c.height); g.uniform1i(U("mode"), mode);
  g.uniform2f(U("H"), h.x, h.y); g.uniform1f(U("uRad"), h.r); g.uniform1f(U("uGlow"), h.glow); g.uniform1f(U("uRays"), h.rays);
  g.uniform1f(U("uRing"), h.ring); g.uniform3fv(U("C"), rgb(h.col).map(v => v / 255)); g.uniform1f(U("uCyc"), CYC);
  g.uniform3fv(U("S0"), S(0)); g.uniform3fv(U("S1"), S(1)); g.uniform1f(U("uMist"), x.mist || 0); g.uniform1f(U("uMistY"), x.mist_y || 1700);
  const up = U("p"), uf = U("uFl");
  return (p, fl) => { g.uniform1f(up, p); g.uniform1f(uf, fl); g.drawArrays(g.TRIANGLES, 0, 3); g.finish(); };
}
// ---- bụi sáng, cánh sen, đèn nến (canvas 2D)
const cx = $("#pt").getContext("2d"), cb = $("#pb").getContext("2d"), R1 = rng(CFG.seed);
function dot(col, hard) { const o = document.createElement("canvas"); o.width = o.height = 128; const k = o.getContext("2d");
  const g = k.createRadialGradient(64, 64, 0, 64, 64, 64), c = rgb(col).join();
  g.addColorStop(0, `rgba(255,255,255,1)`); g.addColorStop(hard ? .5 : .16, `rgba(${c},${hard ? .55 : .85})`);
  g.addColorStop(hard ? .8 : .4, `rgba(${c},${hard ? .4 : .22})`); g.addColorStop(1, `rgba(${c},0)`); k.fillStyle = g; k.fillRect(0, 0, 128, 128); return o; }
const SP = dot(CFG.fx.dust_col, false), BK = dot(CFG.fx.dust_col, true), FL = dot("#FFB04A", false);
const DUST = Array.from({ length: CFG.fx.dust }, (_, i) => { const big = i % 7 === 0; return { x: R1() * 1080, y: 150 + R1() * 1850, ph: R1(),
  s: big ? 30 + R1() * 34 : 7 + R1() * 13, dy: 260 + R1() * 420, sw: 14 + R1() * 40, o: big ? .10 + R1() * .12 : .45 + R1() * .5, big, k: 2 + Math.floor(R1() * 3) }; });
function petalSprite(blur) { const o = document.createElement("canvas"); o.width = 160; o.height = 220; const k = o.getContext("2d");
  if (blur) k.filter = `blur(${blur}px)`; k.translate(80, 110);
  k.beginPath(); k.moveTo(0, -88); k.bezierCurveTo(46, -52, 58, 28, 8, 88); k.bezierCurveTo(-4, 92, -10, 90, -14, 84); k.bezierCurveTo(-58, 24, -40, -54, 0, -88); k.closePath();
  const g = k.createLinearGradient(0, -90, 0, 90); g.addColorStop(0, "#E98BA6"); g.addColorStop(.35, "#F6BFCB"); g.addColorStop(.8, "#FFF0EA"); g.addColorStop(1, "#F9E3B8");
  k.fillStyle = g; k.fill(); k.save(); k.clip(); const h = k.createLinearGradient(-56, 0, 56, 0); h.addColorStop(0, "rgba(150,50,80,.42)"); h.addColorStop(.4, "rgba(255,255,255,.18)"); h.addColorStop(1, "rgba(160,60,90,.20)");
  k.fillStyle = h; k.fillRect(-80, -110, 160, 220); k.strokeStyle = "rgba(200,90,120,.28)"; k.lineWidth = 1.4;
  for (let i = -3; i <= 3; i++) { k.beginPath(); k.moveTo(0, 88); k.quadraticCurveTo(i * 17, 0, i * 4, -86); k.stroke(); } k.restore(); return o; }
const PS = [petalSprite(0), petalSprite(5)];
const PET = Array.from({ length: CFG.fx.petals }, (_, i) => { const near = i % 5 === 0; return { x: near ? CFG.near[i % 2] : 30 + 1020 * ((i * .618 + .13 * R1()) % 1), ph: (i + .6 * R1()) / CFG.fx.petals,
  s: near ? .62 + R1() * .2 : .26 + R1() * .22, sw: near ? 24 : 40 + R1() * 70, r: R1() * TAU, near, d: R1() < .5 ? -1 : 1 }; });
const CAN = Array.from({ length: CFG.fx.candles || 0 }, (_, i) => ({ x: i % 2 ? 960 + R1() * 110 : 10 + R1() * 120, y: 330 + R1() * 720, s: 70 + R1() * 90, ph: R1(), o: .22 + R1() * .25 }));
const flick = (p, s) => .5 * Math.sin(TAU * (7 * CYC * p + s)) + .3 * Math.sin(TAU * (12 * CYC * p + 2 * s)) + .2 * Math.sin(TAU * (19 * CYC * p + 3 * s));
function parts(p) {
  cx.clearRect(0, 0, 1080, 1920); cb.clearRect(0, 0, 1080, 1920); cx.globalCompositeOperation = "lighter";
  for (const q of CAN) { const f = flick(p, q.ph), s = q.s * (1 + .05 * f); cx.globalAlpha = q.o * (.85 + .2 * f); cx.drawImage(FL, q.x - s, q.y - s, 2 * s, 2 * s); }
  for (const q of DUST) { const f = frac(CYC * p + q.ph), e = Math.pow(Math.sin(Math.PI * f), 1.3), tw = .72 + .28 * Math.sin(TAU * (q.k * CYC * p + q.ph));
    const x = q.x + q.sw * Math.sin(TAU * (CYC * p + q.ph)), y = q.y - q.dy * f; cx.globalAlpha = q.o * e * tw * (.25 + .75 * clear(x, y));
    cx.drawImage(q.big ? BK : SP, x - q.s, y - q.s, 2 * q.s, 2 * q.s); }
  cx.globalCompositeOperation = "source-over";
  for (const q of PET) { const f = frac(p + q.ph), y = -160 + 2240 * f, x = q.x + q.sw * Math.sin(TAU * (2 * f + q.ph)) + (q.near ? 0 : q.d * 90 * (f - .5));
    const vis = y > CFG.petal_fade ? cl(1 - (y - CFG.petal_fade) / 160, 0, 1) : 1; if (vis <= 0) continue;
    const k = q.near ? cx : cb; const tx = q.near ? 1 : clear(x, y); if (tx <= 0) continue;
    k.save(); k.globalAlpha = (q.near ? .8 : .95) * vis * tx; k.translate(x, y); k.rotate(q.r + q.d * TAU * f * .8 + .5 * Math.sin(TAU * (3 * f + q.ph)));
    k.scale(q.s * (.28 + .72 * Math.abs(Math.cos(TAU * (1.5 * f + q.ph)))), q.s); k.drawImage(PS[q.near ? 1 : 0], -80, -110); k.restore(); }
}
const T = CFG.text;
const clear = (x, y) => cl(Math.max(T.x - 20 - x, x - T.x - T.w, T.y - 20 - y, y - CFG.text_bottom) / 90, 0, 1);   // 0 trong vùng chữ, 1 khi cách >= 90 px
const back = gl("#back", 0), front = gl("#front", 1), H = CFG.halo;
function frame(p) {
  const z = .5 - .5 * Math.cos(TAU * p), s = Math.sin(TAU * p);                 // z: 0 -> 1 -> 0, tượng tiến lại rồi lùi
  const fl = 1 + (CFG.fx.flicker || 0) * .16 * flick(p, .2);
  gsap.set("#plate", { scale: 1.004 + .014 * z, x: 10 * s });
  gsap.set("#moon", { scale: 1 + .018 * z, x: 5 * s });
  gsap.set("#fig", { scale: 1 + .062 * z, x: -7 * s, y: 6 * z });
  const w = cl((p - .18) / .5, 0, 1), sw = w * w * (3 - 2 * w);                 // một lượt sáng lướt qua tượng mỗi vòng
  gsap.set("#sheen", { backgroundPosition: `${(130 - 160 * sw).toFixed(3)}% 0`, opacity: .55 * Math.sin(Math.PI * sw) });
  gsap.set("#warm", { opacity: (.55 + .2 * Math.sin(TAU * CYC * p)) * fl });
  back(p, fl); front(p, 1); parts(p);
  const u = cl((p - .34) / .34, 0, 1);
  document.querySelectorAll(".hi span").forEach(e => e.style.backgroundPosition = (100 - 100 * u).toFixed(3) + "% 0");
}
"""


def text_html(c: dict, src: str) -> str:
    parts = src.split(" · ", 1) if c["text"].get("src_2l") else [src]          # src_2l: tách "Lời Phật dạy" và tên kinh thành hai dòng
    src = "<br/>".join(f"<span>{html.escape(x)}</span>" for x in parts)
    t = "".join(f'<div class="t"><span>{html.escape(x)}</span></div>' for x in c["title"])
    v = "".join('<div class="gap"></div>' if k == "|" else f'<div class="l{" hi" if k == "!" else ""}"><span>{html.escape(x)}</span></div>'
                for k, x in c["lines"])
    return f'<div id="scrim"></div><div id="text"><div id="title">{t}</div><div id="verse">{v}</div><div id="src">{src}</div></div>'


def source_label(b: dict, c: dict) -> str:
    return c.get("src_label") or (b["src"] if b["inspired"] else f"Lời Phật dạy · {b['src']}")


def scrim_css(t: dict) -> str:
    """scrim=(r,g,b,độ đậm, y trên, y dưới): vùng tối mép mềm sau cột chữ, dùng khi chữ đè lên áo hoặc hào quang sáng."""
    if "scrim" not in t:
        return "display: none;"
    r, g, b, a, y0, y1 = t["scrim"]
    return (f"left: {t['x'] - 90}px; top: {y0}px; width: {t.get('scrim_w', t['w']) + 90}px; height: {y1 - y0}px; border-radius: 80px; "
            f"background: rgba({r},{g},{b},{a}); filter: blur(46px);")


def compose(c: dict, b: dict, job: Path) -> str:
    t, pal, h = c["text"], c["pal"], c["halo"]
    dur, cyc = b["dur"], int(round(b["dur"] / 10))
    fx = dict(c["fx"])
    cfg = dict(near={"bo_tat_trai": [1045, 1045], "phat_phai": [35, 35]}.get(c["layout"], [1045, 35]), halo=h, fx=fx, text=t, text_bottom=1560, petal_fade=t["y"] - 90 if c["layout"] == "phat_tren" else 1700,
               seed=int(hashlib.sha1(c["id"].encode()).hexdigest()[:6], 16))
    ox, oy = MX + h["x"], MY + h["y"]
    moon, front = "", '<canvas id="front" width="540" height="960"></canvas>'      # smoke_behind: khói sau tượng (cận mặt, không vắt qua má)
    if c.get("moon"):
        m = c["moon"]
        moon = f'<img id="moon" class="abs" src="assets/moon.webp" style="left:{m["x"] - m["r"]}px;top:{m["y"] - m["r"]}px" alt=""/>'
    fams = {t["font"], "Spectral", "Be Vietnam Pro"}
    return f"""<!doctype html>
<html lang="vi"><head><meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" />
<title>{c['id']}</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
{K.font_css(job, fams)}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: #000; }}
#root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; background: #0A0604; }}
.abs {{ position: absolute; }}
.layer {{ position: absolute; left: {-MX}px; top: {-MY}px; width: {PW}px; height: {PH}px; transform-origin: {ox}px {oy}px; }}
#plate {{ background: url(assets/plate.webp) 0 0 / 100% 100%; }}
#fig img {{ width: 100%; height: 100%; display: block; }}
#sheen {{ position: absolute; inset: 0; mix-blend-mode: soft-light; background: linear-gradient(105deg, rgba(255,255,255,0) 38%, {fx['sheen']} 50%, rgba(255,255,255,0) 62%) 130% 0 / 300% 100% no-repeat;
  -webkit-mask: url(assets/fig.webp) 0 0 / 100% 100%; }}
#warm {{ position: absolute; inset: 0; mix-blend-mode: soft-light; background: radial-gradient(circle at {ox}px {oy + 80}px, {h['col']} 0, rgba(255,255,255,0) {int(h['r'] * 1.25)}px);
  -webkit-mask: url(assets/fig.webp) 0 0 / 100% 100%; }}
canvas {{ position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; }}
#back, #front {{ mix-blend-mode: screen; }}
#shade {{ inset: 0; background: {c['shade']}; }}
#text {{ position: absolute; left: {t['x']}px; top: {t['y']}px; width: {t['w']}px; text-align: {t['align']}; }}
#text span {{ display: inline-block; white-space: nowrap; padding: .06em .04em .1em; margin: -.06em -.04em -.1em; }}
#title .t {{ font-family: "{t['font']}"; font-weight: {t['fw']}; font-size: {t['title_px']}px; line-height: {t['title_lh']}; letter-spacing: -.012em; color: {pal['title']};
  text-shadow: 0 2px 6px rgba(0,0,0,.55), 0 6px 34px rgba(0,0,0,.55); }}
#verse {{ margin-top: {t['gap']}px; }}
#verse .l {{ font-family: "Spectral"; font-weight: 600; font-size: {t['body_px']}px; line-height: {t['body_lh']}; color: {pal['body']}; text-shadow: 0 2px 5px rgba(0,0,0,.6), 0 4px 22px rgba(0,0,0,.5); }}
#verse .gap {{ height: {int(t['body_px'] * .42)}px; }}
#verse .hi {{ font-weight: 800; font-size: {t['hi_px']}px; line-height: 1.28; text-shadow: none; filter: drop-shadow(0 2px 5px rgba(0,0,0,.6)); }}
#verse .hi span {{ -webkit-background-clip: text; background-clip: text; color: transparent;
  background-image: linear-gradient(100deg, {pal['hi']} 0%, {pal['hi']} 42%, {pal['hi2']} 50%, {pal['hi']} 58%, {pal['hi']} 100%); background-size: 320% 100%; background-position: 100% 0; }}
#scrim {{ position: absolute; {scrim_css(t)} }}
#src {{ margin-top: {max(24, int(t['gap'] * .8))}px; font-family: "Be Vietnam Pro"; font-weight: {t.get("src_fw", 500)}; font-size: {t.get("src_px", 27)}px; line-height: 1.35; color: {pal['src']}; text-shadow: 0 1px 4px rgba(0,0,0,.7); }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur:.3f}" data-width="1080" data-height="1920">
  <div id="plate" class="layer"></div>
  {moon}
  <canvas id="back" width="540" height="960"></canvas>
  <canvas id="pb" width="1080" height="1920"></canvas>
  {front if fx.get("smoke_behind") else ""}
  <div id="fig" class="layer"><img src="assets/fig.webp" alt=""/><div id="warm"></div><div id="sheen"></div></div>
  {"" if fx.get("smoke_behind") else front}
  <div id="shade" class="abs"></div>
  <canvas id="pt" width="1080" height="1920"></canvas>
  {text_html(c, source_label(b, c))}
</div>
<script>
const CFG = {json.dumps(cfg, ensure_ascii=False)}, CYC = {cyc};
const GLSL = {json.dumps(GLSL)};
{JS}
document.fonts.ready.then(() => {{
  for (const s of ["#title .t span", "#verse .l:not(.hi) span", "#verse .hi span", "#src span"]) {{   // co cả nhóm nếu dòng dài nhất tràn cột
    const e = [...document.querySelectorAll(s)], w = Math.max(0, ...e.map(x => x.offsetWidth)), M = s.startsWith("#title") ? T.w : (T.body_w || T.w);
    if (w > M) e.forEach(x => {{ const q = x.parentElement; q.style.fontSize = (parseFloat(getComputedStyle(q).fontSize) * M / w * .995).toFixed(2) + "px"; }});
  }}
  const st = {{ p: 0 }}, tl = gsap.timeline({{ paused: true }});
  tl.to(st, {{ p: 1, duration: {dur:.3f}, ease: "none", onUpdate: () => frame(st.p) }}, 0);
  frame(0);
  window.__timelines["main"] = tl;
}});
</script>
</body></html>
"""


# ---------------------------------------------------------------- dựng, render
def voice(b: dict, job: Path) -> dict | None:
    """Giọng của thẻ gốc: dùng lại file đã đọc và đạt QA; chưa có thì đọc mới bằng đúng hàm của lô 2."""
    if not b["voice"]:
        return None
    old = K.JOBS / b["id"]
    if (old / "voice.wav").exists() and (old / "voice.json").exists():
        for n in ("voice.wav", "voice.json"):
            shutil.copy(old / n, job / n)
        return {"wav": job / "voice.wav", "manifest": json.loads((job / "voice.json").read_text(encoding="utf-8")), "lines": [b["voice"], b["note"]]}
    return L2.tts(b, job)


WHO = [("quan_am", "Bồ Tát Quán Thế Âm"), ("qa_", "Bồ Tát Quán Thế Âm"), ("lh_", "vị La Hán"), ("ds_", "Đức Phật Dược Sư"), ("add_", "Đức Phật A Di Đà"),
       ("van_thu", "Bồ Tát Văn Thù"), ("pho_hien", "Bồ Tát Phổ Hiền"), ("the_chi", "Bồ Tát Đại Thế Chí"), ("dt_", "Bồ Tát Địa Tạng"),
       ("di_lac", "Đức Di Lặc"), ("vi_da", "Hộ Pháp Vi Đà"), ("dat_ma", "Tổ Bồ Đề Đạt Ma"), ("bieu_tuong", "hoa sen"), ("", "Đức Phật Thích Ca")]


KEEP = ("day", "slot", "hold", "publish")     # Lead điền khi xếp lịch: chạy lại không được xoá


def write_packaging(c: dict, b: dict, n: int) -> None:
    pk = b["mod"].packaging(b, n)
    who = next(v for k, v in WHO if k in c["fig"]["img"])
    pk.update(id=c["id"], batch_id=BATCH, exp="BUD-kelon", device=f"kelon_{c['layout']}", words_on_card=n, ai_realistic=True,
              media_credits=[{"kind": "ai", "credit": f"Hình {who} minh hoạ AI (kho BUD)"}])
    f = K.PKG / f"{c['id']}.json"
    if f.exists():
        old = json.loads(f.read_text(encoding="utf-8"))
        pk = {**{k: v for k, v in old.items() if k not in pk}, **pk, **{k: old[k] for k in KEEP if old.get(k) not in (None, "")}}
    elif c.get("new_slot"):              # bản làm lại của bài đã đăng: không thừa hưởng ngày/giờ của bài gốc
        pk.update(day=None, slot=None, hold=True)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(pk, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def write_plan(row: dict) -> None:
    """Chỉ thay dòng của bài vừa render; đọc lại ngay trước khi ghi, giữ nguyên mọi dòng khác."""
    rows = json.loads(PLAN.read_text(encoding="utf-8")) if PLAN.exists() else []
    old = next((r for r in rows if r["id"] == row["id"]), None)
    if old is None:
        rows.append(row)
    else:
        rows[rows.index(old)] = {**old, **row}
    PLAN.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def make_job(c: dict, b: dict, job: Path, reuse_img: bool = False) -> None:
    job.mkdir(parents=True, exist_ok=True)
    (job / "hyperframes.json").write_text(json.dumps({"paths": {"blocks": ".", "components": "components", "assets": "assets"}}))
    if not (reuse_img and (job / "assets" / "fig.webp").exists()):
        images(c, job)
    (job / "index.html").write_text(compose(c, b, job), encoding="utf-8")


def snap(c: dict, times: list[float], reuse_img: bool) -> list[Path]:
    """Xem thử: dựng và chụp trong chunks_cache/kelon_preview, không đụng job, packaging, plan hay mp4 thật."""
    b = base_card(c["base"])
    check_text(c, b)
    job = PREVIEW / c["id"]
    make_job(c, b, job, reuse_img)
    p = K.hf(job, f"snapshot . --describe false --no-end --at {','.join(f'{x:g}' for x in times)}", 600)
    if p.returncode:
        raise SystemExit(f"chụp lỗi {c['id']}: {(p.stderr or p.stdout)[-800:]}")
    return sorted((job / "snapshots").glob("frame-*.png"))[:len(times)]


def render(c: dict, reuse_img: bool) -> dict:
    b = base_card(c["base"])
    n = check_text(c, b)
    sutta = b["mod"].sutta_check(b)
    job = K.JOBS / c["id"]
    make_job(c, b, job, reuse_img)
    v = voice(b, job)
    imgs = [c["fig"]["img"]] + ([c["plate"]["img"]] if c["plate"] else []) + (["bud_c047_quan_am.png"] if c.get("moon") else [])
    rep: dict = {"id": c["id"], "layout": c["layout"], "words_on_card": n, "dur": b["dur"], "music": b["music"], "voice": bool(v)}
    row = {"id": c["id"], "series": "bud", "lane": "ke_lap_vong", "khung": b["khung"], "style": f"kelon_{c['layout']}", "batch_id": BATCH,
           "base": c["base"], "kho_id": b["kho"], "title": b["yt"], "card_title": " ".join(c["title"]),
           "script": [x for k, x in c["lines"] if k != "|"], "src": b["src"], "words_on_card": n, "dur": b["dur"], "tts": bool(v),
           "voice_lines": v["lines"] if v else [], "bgm_file": L2.MUSIC[b["music"]][0], "img": [os.path.relpath(find_img(x), ROOT) for x in imgs], "img_kind": "ai",
           "sutta_check": sutta, "job": f"hyperframes_short/jobs/{c['id']}", "out": f"output/cl_staging/bud/out/{c['id']}.mp4"}
    silent, bed = job / "silent.mp4", job / "bgm_loop.wav"
    for _ in range(3):                  # máy thiếu RAM thì Chrome có thể bị đóng giữa chừng: thử lại
        p = K.hf(job, f'render . --output "{silent}" --quality looks --fps {K.FPS} --quiet', 3600)
        if p.returncode == 0 and silent.exists():
            break
    if p.returncode or not silent.exists():
        raise SystemExit(f"render lỗi {c['id']}: {(p.stderr or p.stdout)[-1500:]}")
    rep["music_loop"] = L2.music_bed(b, bed)
    final = bed
    if v:
        final = job / "mix.wav"
        rep["mix"] = L2.mix_voice(bed, v, final, b["dur"])
    mp4 = K.OUT / f"{c['id']}.mp4"
    rep["audio"] = K.mux(silent, final, mp4, b["dur"])
    rep["loop"] = K.review_assets({"id": c["id"], "dur": b["dur"]}, mp4)
    rep["check"] = K.overflow_check(job, b["dur"])
    (K.OUT / f"{c['id']}.render.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for f in (silent, bed, job / "mix.wav"):
        f.unlink(missing_ok=True)
    write_packaging(c, b, n)
    write_plan(row | {"report": rep})
    return rep


def frame_at(cid: str, t: float, tw: int) -> Image.Image:
    """Khung tại giây t từ mp4; mp4 đã dọn thì chụp lại từ bản sao của job HTML gốc."""
    mp4 = K.OUT / f"{cid}.mp4"
    if mp4.exists():
        return K.grab(mp4, t, tw)
    tmp = ROOT / "chunks_cache" / "kelon_old" / cid
    png = tmp / f"t{t:.3f}.png"
    if not png.exists():
        shutil.copytree(K.JOBS / cid, tmp, dirs_exist_ok=True)
        K.hf(tmp, f"snapshot . --describe false --no-end --at {t:.3f}", 600)
        shutil.copy(next((tmp / "snapshots").glob("frame-00-*.png")), png)
        shutil.rmtree(tmp / "snapshots")
    return Image.open(png).convert("RGB")


def contact_sheet() -> Path:
    tw, th, pad = 405, 720, 40
    cells = [("cu: bud_kekelap_04", "bud_kekelap_04", 20.0)] + [(c["id"], c["id"], base_card(c["base"])["dur"]) for c in CARDS[:4]]
    sheet = Image.new("RGB", (tw * len(cells) + 8 * (len(cells) - 1), 3 * (th + 8) + pad), "#FFFFFF")
    d = ImageDraw.Draw(sheet)
    fnt = ImageFont.load_default(24)
    for i, (lab, cid, dur) in enumerate(cells):
        x = i * (tw + 8)
        d.text((x + 6, 4), lab, fill="#A01E1E" if i == 0 else "#111111", font=fnt)
        for j, t in enumerate((0.0, dur / 2, dur - 1 / K.FPS)):
            sheet.paste(frame_at(cid, t, tw).resize((tw, th)), (x, pad + j * (th + 8)))
    sheet.save(SHEET, quality=90)
    return SHEET


def all_sheet(ids: list[str] | None = None, out: str = "bud_kelon_all.jpg") -> Path:
    """Tờ ghép khung giây 0 của mọi bài (hoặc các bài trong ids)."""
    cards = [c for c in CARDS if not ids or c["id"] in ids]
    tw, th, cols = 360, 640, min(7, len(cards))
    rows = (len(cards) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 8), rows * (th + 40)), "#FFFFFF")
    d = ImageDraw.Draw(sheet)
    fnt = ImageFont.load_default(22)
    for i, c in enumerate(cards):
        x, y = i % cols * (tw + 8), i // cols * (th + 40)
        d.text((x + 4, y + 5), f"{c['id'][10:]}  (thay {c['base'][-2:]})", fill="#111111", font=fnt)
        if (K.OUT / f"{c['id']}.mp4").exists():
            sheet.paste(K.grab(K.OUT / f"{c['id']}.mp4", 0.0, tw).resize((tw, th)), (x, y + 36))
    sheet.save(K.OUT / out, quality=90)
    return K.OUT / out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--snap", nargs="+", type=float, help="chụp thử khung tại các giây này")
    ap.add_argument("--reuse-img", action="store_true", help="không tách nền / ghép ảnh lại")
    ap.add_argument("--sheet", action="store_true")
    ap.add_argument("--all-sheet", action="store_true", help="tờ ghép khung giây 0 của mọi bài")
    ap.add_argument("--out", default="bud_kelon_all.jpg", help="tên tờ ghép cho --all-sheet")
    a = ap.parse_args()
    if a.sheet or a.all_sheet:
        print(contact_sheet() if a.sheet else all_sheet(a.ids, a.out))
        return
    known = {c["id"] for c in CARDS}
    assert not set(a.ids or []) - known, f"id lạ: {set(a.ids) - known}"
    for c in CARDS:
        if a.ids and c["id"] not in a.ids:
            continue
        if a.snap:
            print(*snap(c, a.snap, a.reuse_img), sep="\n", flush=True)
        elif a.render:
            if not a.ids and (K.OUT / f"{c['id']}.mp4").exists():
                continue                      # muốn dựng đè bài đã có thì phải gọi đích danh bằng --ids
            if shutil.disk_usage(ROOT).free < 5 << 30:
                raise SystemExit(f"đĩa còn dưới 5 GB, dừng trước {c['id']}")
            print(json.dumps(render(c, a.reuse_img), ensure_ascii=False), flush=True)
        else:
            b = base_card(c["base"])
            print(c["id"], c["layout"], f"{check_text(c, b)} chữ", f"{b['dur']:g} s", c["fig"]["img"], source_label(b, c), sep=" | ")


if __name__ == "__main__":
    main()

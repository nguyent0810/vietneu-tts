"""Thử nghiệm BUD "thẻ kệ dày chữ lặp vòng" (3 Short 11 s, không lời) — học bài 80k view của "Phật Pháp Màu Nhiệm".

Khuôn đối thủ (docs/research/2026-12-18-doi-thu-phat-phap-mau-nhiem.md, mục "Bóc tách Short"): một thẻ tĩnh, 86 chữ
hiện trọn từ khung 0, video 10 s mà cần 21–29 s mới đọc hết -> người xem xem lại; khung cuối = khung đầu nên lặp liền.
Bản của mình giữ đúng cơ chế đó, thêm:
  * lời kệ CÓ KINH, nguồn ghi ngay trên thẻ (đối chiếu `hf_sutta.py`, bản Việt dịch sát nghĩa từ Pali + bản Sujato);
  * chữ có phân cấp (kicker / tiêu đề hỏi đời thường / thân kệ / câu nhấn màu / nguồn), vùng an toàn UI Shorts;
  * chuyển động vi tế TUẦN HOÀN đúng chu kỳ video (mọi chuyển động là hàm của p = t/dur với tần số nguyên),
    nên khung dur ≡ khung 0: vòng lặp không lộ chỗ nối; chữ đứng yên tuyệt đối;
  * nhạc cắt vòng bằng chồng mờ đuôi -> đầu (đuôi đoạn nhạc chảy thẳng vào đầu), không tắt phụt;
  * mỗi bài một biến thể thiết kế để so: nga (ngà + hào quang + cánh sen), dem (đêm đèn + bụi vàng),
    nuoc (mặt nước ngọc + giọt rơi, gợn sóng).

    .venv/bin/python builders/short/build_bud_kekelap.py                 # dựng job HTML + plan + packaging (không render)
    .venv/bin/python builders/short/build_bud_kekelap.py --render        # + render tuần tự từng bài, trộn nhạc, tờ khung
    .venv/bin/python builders/short/build_bud_kekelap.py --render --ids bud_kekelap_02

Không đăng gì. Ra: output/cl_staging/bud/out/<id>.mp4 + <id>_sheet_1s.jpg + <id>_168.jpg/.mp4 + <id>_loop.jpg + <id>.render.json;
plan output/cl_staging/bud/plan_kekelap.json; sidecar output/cl_staging/bud/packaging/<id>.json.
"""
from __future__ import annotations

import argparse
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
HF = ROOT / "hyperframes_short"
ST = HF / "studio"
JOBS = HF / "jobs"
BUD = ROOT / "output" / "cl_staging" / "bud"
OUT = BUD / "out"
PKG = BUD / "packaging"
PLAN = BUD / "plan_kekelap.json"
MUSIC = ROOT / "chunks_cache" / "bgm_short" / "bud"
HFV = "hyperframes@0.8.75"
NODE = ('export NVM_DIR="$HOME/.nvm"; . "$NVM_DIR/nvm.sh" >/dev/null 2>&1; nvm use 26 >/dev/null 2>&1 || nvm use 22 >/dev/null 2>&1; '
        'export PRODUCER_BROWSER_GPU_MODE=hardware; ')
W, H, FPS = 1080, 1920, 30
TARGET_LUFS, TARGET_TP = -14.0, -1.0      # khớp cổng short_loudness
XFADE = 1.6                                # giây chồng mờ đuôi -> đầu cho nhạc lặp vòng
BATCH = "bud_kekelap"

GROK = "output/cl_staging/grokbot"
# Ảnh AI trong kho (library/tools/assets.py find --pham-vi bud --tag tuong_phat), không có chữ, không tôn giáo khác.
IMG = {
    "dong": (f"{GROK}/lib142_lo1/out/lib03_tuong_phat_dong_ngoi_916.png", "181f839b29890c44"),
    "son": (f"{GROK}/lib142_lo1/out/lib03_tuong_phat_go_son_son_916.png", None),
    "da": (f"{GROK}/lib48_lo2/out/lib02_tuong_phat_da_co_916.png", None),
}

# Dòng kệ: "!" đầu dòng = câu nhấn (màu nhấn + vệt sáng), "~" = dòng điệp (nhạt hơn), *chữ* = chữ nhấn trong dòng.
CARDS = [
    {
        "id": "bud_kekelap_01", "variant": "nga", "dur": 10.0,
        "title": ["Bị người thân nói lời nặng,", "nên làm gì?"],
        "stanzas": [
            ["Đừng nói lời thô ác với ai,",
             "người nghe sẽ nói lại với mình.",
             "Lời qua tiếng lại chỉ đem khổ,",
             "đòn trả lại có thể tới thân."],
            ["!Nếu bạn tự giữ mình lặng yên",
             "!như chiếc chiêng đồng đã vỡ,",
             "là bạn đã chạm đến *Niết-bàn*,",
             "trong lòng không còn *tranh cãi*."],
        ],
        "src": "Kinh Pháp Cú · kệ 133–134",
        "pali": "Sace neresi attānaṁ, kaṁso upahato yathā",
        "img": "dong", "crop": (140, 0, 940, 900),
        "music": ("bgm/kekelap_sen_01.wav", 0.0), "music_loop": True,   # PO 18/12: bỏ Healing; tự soạn (compose_bud_kekelap_sen.py)
        "check": [("dhp133", ["dhp133:1", "dhp133:2", "dhp133:3", "dhp133:4"]),
                  ("dhp134", ["dhp134:1", "dhp134:2", "dhp134:3", "dhp134:4"])],
        "yt_title": "Người thân nói nặng, nên làm gì?",
        "insight": "Bị người thân nói lời nặng, Đức Phật dạy đừng đáp trả bằng lời thô ác: lời qua tiếng lại chỉ đem khổ. "
                   "Giữ mình lặng yên như chiếc chiêng đồng đã vỡ, gõ vào không còn vang, thì trong lòng không còn tranh cãi.",
        "cta": "Nếu hôm nay bạn đã giữ được im lặng trước một lời nặng, viết \"Nam mô Bổn Sư Thích Ca Mâu Ni Phật\" "
               "ở bình luận để nhắc mình và nhắc người.",
        "related": ("IMwIXmPn3cA", "Lời Phật Dạy Về Sự Nóng Giận: Món Quà Không Nhận, Năm Cách Dập Tắt Cơn Giận"),
        "sc": "https://suttacentral.net/dhp129-145/pli/ms",
        "tags": ["lời phật dạy", "kinh pháp cú", "lời nói", "người thân nói lời nặng", "nhẫn nhục", "đạo làm người",
                 "phật pháp", "an yên"],
        "hashtags": ["#Shorts", "#lờiphậtdạy", "#kinhphápcú", "#phậtpháp", "#anyên"],
    },
    {
        "id": "bud_kekelap_02", "variant": "dem", "dur": 10.0,
        "title": ["Cứ nghĩ mãi chuyện đã qua,", "làm sao buông?"],
        "stanzas": [
            ["Đừng tìm về quá khứ,",
             "đừng mong ngóng tương lai.",
             "Quá khứ đã qua rồi,",
             "tương lai thì chưa tới."],
            ["Điều đang có ngay đây,",
             "hãy nhìn cho thật rõ,",
             "không lay, không lung chuyển,",
             "biết vậy, hãy vun bồi."],
            ["!Việc đáng làm, làm ngay hôm nay,",
             "!ai biết ngày mai còn hay mất?"],
        ],
        "src": "Trung Bộ 131 · Kinh Nhất Dạ Hiền Giả",
        "pali": "Atītaṁ nānvāgameyya, nappaṭikaṅkhe anāgataṁ",
        "img": "son", "crop": (0, 230, 1080, 1210),
        "music": ("starry.mp3", 128.0),
        "check": [("mn131", [f"mn131:3.{i}" for i in range(1, 11)])],
        "yt_title": "Nghĩ mãi chuyện cũ, làm sao buông?",
        "insight": "Cứ nghĩ mãi chuyện đã qua? Kinh Nhất Dạ Hiền Giả dạy: quá khứ đã qua, tương lai chưa tới; "
                   "điều đang có ngay đây thì nhìn cho rõ, và việc đáng làm thì làm ngay hôm nay.",
        "cta": "Viết \"Nam mô Bổn Sư\" và một việc bạn sẽ làm ngay hôm nay, để mai đọc lại thấy mình đã buông được chuyện cũ.",
        "related": ("oDfDF3RoTlg", "Lời Phật Dạy Khi Suy Nghĩ Quá Nhiều: Bớt Nghĩ Nhiều, Ngủ Ngon Hơn"),
        "sc": "https://suttacentral.net/mn131/en/sujato",
        "tags": ["lời phật dạy", "buông bỏ", "kinh nhất dạ hiền giả", "trung bộ 131", "sống trong hiện tại",
                 "suy nghĩ quá nhiều", "phật pháp", "an yên"],
        "hashtags": ["#Shorts", "#lờiphậtdạy", "#buôngbỏ", "#phậtpháp", "#sốnghiệntại"],
    },
    {
        "id": "bud_kekelap_03", "variant": "nuoc", "dur": 10.0,
        "title": ["Việc thiện nhỏ quá,", "làm có đáng gì?"],
        "stanzas": [
            ["Chớ xem thường điều *ác* nhỏ,",
             "~nghĩ rằng: “Chẳng đến với ta.”",
             "~Giọt nước rơi từng giọt,",
             "~chum nước rồi cũng đầy.",
             "Người *dại* đầy điều *ác*",
             "~vì gom góp từng chút."],
            ["Chớ xem thường điều *thiện* nhỏ,",
             "~nghĩ rằng: “Chẳng đến với ta.”",
             "~Giọt nước rơi từng giọt,",
             "~chum nước rồi cũng đầy.",
             "!Người *trí* đầy *phước lành*",
             "!vì gom góp từng chút."],
        ],
        "src": "Kinh Pháp Cú · kệ 121–122",
        "pali": "Udabindunipātena, udakumbhopi pūrati",
        "img": "da", "crop": (270, 330, 1030, 1090),
        "music": ("ripples.mp3", 119.0),
        "check": [("dhp121", [f"dhp121:{i}" for i in range(1, 7)]), ("dhp122", [f"dhp122:{i}" for i in range(1, 7)])],
        "yt_title": "Việc thiện nhỏ, làm có đáng gì?",
        "insight": "Việc thiện nhỏ có đáng gì không? Kinh Pháp Cú kệ 121–122: giọt nước rơi từng giọt, chum nước rồi cũng đầy. "
                   "Điều ác nhỏ cũng vậy, điều thiện nhỏ cũng vậy.",
        "cta": "Viết \"Nam mô Bổn Sư\" và một việc thiện nhỏ bạn làm hôm nay, mỗi người một giọt nước vào chum.",
        "related": ("5_DNjpFfO38", "Luật Nhân Quả Theo Đúng Lời Phật: Nghiệp Là Gì? Có Phải Chuyện Gì Cũng Do Kiếp Trước?"),
        "sc": "https://suttacentral.net/dhp116-128/en/sujato",
        "tags": ["lời phật dạy", "kinh pháp cú", "việc thiện", "nhân quả", "nghiệp báo", "phước lành", "phật pháp",
                 "giọt nước đầy chum"],
        "hashtags": ["#Shorts", "#lờiphậtdạy", "#kinhphápcú", "#nhânquả", "#phậtpháp"],
    },
]

SUJATO = {"dhp133": "dhp129-145", "dhp134": "dhp129-145", "dhp121": "dhp116-128", "dhp122": "dhp116-128", "mn131": "mn131"}


# ---------------------------------------------------------------- nội dung
def plain(line: str) -> str:
    return line.lstrip("!~").replace("*", "")


def card_words(c: dict) -> int:
    txt = " ".join(c["title"]) + " " + " ".join(plain(x) for st in c["stanzas"] for x in st)
    return len(re.findall(r"[\wÀ-ỹ-]+", txt))


def sutta_text(c: dict) -> list[dict]:
    """Đối chiếu: kéo đúng các câu Pali + Sujato của bài kinh đã ghi (hf_sutta.py, cache SuttaCentral)."""
    sys.path.insert(0, str(ROOT))
    import hf_sutta  # noqa: E402
    out = []
    for uid, segs in c["check"]:
        hf_sutta.fetch(uid)
        data = json.loads((ROOT / "chunks_cache" / "suttacentral" / f"{SUJATO[uid]}.json").read_text(encoding="utf-8"))
        rows = {s["id"]: s for s in data["segments"]}
        miss = [s for s in segs if s not in rows]
        assert not miss, (c["id"], miss)
        out += [{"id": s, "pi": rows[s]["pi"], "en": rows[s]["en"]} for s in segs]
    return out


# ---------------------------------------------------------------- HTML
def font_css(job: Path, fams: set[str]) -> str:
    faces = json.loads((ST / "fonts" / "faces.json").read_text(encoding="utf-8"))
    out = []
    for f in faces:
        if f["family"] in fams:
            src = ST / f["file"]
            dst = job / "assets" / "fonts" / src.parent.name / src.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists():
                shutil.copy(src, dst)
            out.append(f["css"].replace(f["file"], f"assets/fonts/{src.parent.name}/{src.name}"))
    return "\n".join(out)


def hero(job: Path, c: dict, size: tuple[int, int]) -> str:
    p = ROOT / IMG[c["img"]][0]
    im = Image.open(p).convert("RGB").crop(c["crop"])
    im = im.resize(size, Image.LANCZOS)
    dst = job / "assets" / "hero.webp"
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, "WEBP", quality=88)
    return "assets/hero.webp"


def line_html(line: str) -> str:
    cls = "l"
    if line.startswith("!"):
        cls += " hi"
    elif line.startswith("~"):
        cls += " soft"
    body = html.escape(line.lstrip("!~"))
    body = re.sub(r"\*([^*]+)\*", r'<b class="em">\1</b>', body)
    inner = f'<span class="hl">{body}</span>' if "hi" in cls else body
    return f'<div class="{cls}">{inner}</div>'


def verse_html(c: dict) -> str:
    return "".join(f'<div class="st">{"".join(line_html(x) for x in st)}</div>' for st in c["stanzas"])


def prng(seed: int):
    s = seed & 0xFFFFFFFF

    def r() -> float:
        nonlocal s
        s = (s + 0x6D2B79F5) & 0xFFFFFFFF
        t = s
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296
    return r


# Đường cánh sen (SVG) dùng chung.
PETAL = ('<svg viewBox="0 0 40 60" width="100%" height="100%"><defs><linearGradient id="pg" x1="0" y1="0" x2="0" y2="1">'
         '<stop offset="0" stop-color="#FBE3E6"/><stop offset="1" stop-color="#E7909F"/></linearGradient></defs>'
         '<path d="M20 2 C34 16 36 40 20 58 C4 40 6 16 20 2Z" fill="url(#pg)"/>'
         '<path d="M20 8 C22 24 22 40 20 54" stroke="#D97A8A" stroke-width="1" fill="none" opacity=".55"/></svg>')

COMMON_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 1080px; height: 1920px; overflow: hidden; background: #000; }
#root { position: relative; width: 1080px; height: 1920px; overflow: hidden; }
.abs { position: absolute; }
#text { position: absolute; left: 130px; width: 820px; text-align: center; }
.kick { font-family: "Be Vietnam Pro"; font-weight: 600; font-size: 25px; letter-spacing: .32em; text-transform: uppercase; }
.t { white-space: nowrap; display: block; }
.st { margin-top: 26px; }
.st:first-child { margin-top: 0; }
.l { white-space: nowrap; display: block; }
.hl { display: inline-block; -webkit-background-clip: text; background-clip: text; color: transparent;
      background-size: 320% 100%; background-repeat: no-repeat; }
.src { font-family: "Be Vietnam Pro"; font-weight: 600; letter-spacing: .14em; text-transform: uppercase; white-space: nowrap; }
.pali { font-family: "Spectral"; font-style: italic; font-weight: 400; white-space: nowrap; }
#grain { position: absolute; inset: 0; pointer-events: none; mix-blend-mode: multiply; opacity: .16; }
"""

GRAIN = ('<svg id="grain" width="1080" height="1920"><filter id="gn"><feTurbulence type="fractalNoise" baseFrequency=".85" '
         'numOctaves="2" seed="11"/><feColorMatrix values="0 0 0 0 .35  0 0 0 0 .28  0 0 0 0 .2  0 0 0 .6 0"/></filter>'
         '<rect width="100%" height="100%" filter="url(#gn)"/></svg>')

# JS dùng chung: fit chữ theo khung (sau khi font nạp), driver tuần hoàn p = t/dur.
COMMON_JS = r"""
const TAU = Math.PI * 2;
const frac = x => x - Math.floor(x);
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
function fitRow(sel, maxW) {           // co cỡ chữ đồng loạt cho nhóm dòng để dòng dài nhất vừa maxW
  const els = [...document.querySelectorAll(sel)];
  if (!els.length) return;
  let worst = 1;
  for (const e of els) { const w = e.scrollWidth; if (w > maxW) worst = Math.min(worst, maxW / w); }
  if (worst < 1) for (const e of els) {
    const fs = parseFloat(getComputedStyle(e).fontSize); e.style.fontSize = (fs * worst * 0.995).toFixed(2) + "px"; }
}
function sweep(p, a, b) {               // vệt sáng lướt qua câu nhấn trong cửa sổ [a,b] của vòng; ngoài cửa sổ đứng yên
  const u = clamp((p - a) / (b - a), 0, 1);
  const x = 100 - u * 100;             // background-position: 100% (vệt ngoài phải) -> 0% (vệt ngoài trái)
  document.querySelectorAll(".hl").forEach(e => e.style.backgroundPosition = x.toFixed(3) + "% 0");
}
"""


def variant_nga(c: dict, job: Path) -> tuple[str, str, str, set[str]]:
    src = hero(job, c, (1000, 1125))
    r = prng(133)
    petals = []
    for i in range(14):
        side = i % 3
        x = (40 + r() * 140) if side == 0 else (880 + r() * 150) if side == 1 else (80 + r() * 920)
        y0 = (40 + r() * 1100) if side != 2 else (1380 + r() * 260)
        petals.append({"x": round(x, 1), "y": round(y0, 1), "ph": round(r(), 4), "s": round(22 + r() * 20, 1),
                       "dy": round(380 + r() * 240, 1) if side != 2 else round(160 + r() * 80, 1),
                       "sw": round(18 + r() * 26, 1), "rot": round(r() * 360, 1), "o": round(.5 + r() * .35, 2)})
    rays = "".join(f'<path d="M500 500 L{500 + 520 * np.cos(np.radians(a - 1.6)):.1f} {500 + 520 * np.sin(np.radians(a - 1.6)):.1f} '
                   f'L{500 + 520 * np.cos(np.radians(a + 1.6)):.1f} {500 + 520 * np.sin(np.radians(a + 1.6)):.1f}Z"/>'
                   for a in range(0, 360, 15))
    css = """
#bg { inset: 0; background: radial-gradient(120% 70% at 50% 22%, #FFF9EC 0%, #F8EEDA 45%, #EAD9B9 100%); }
#lotusbed { left: 0; top: 1500px; width: 1080px; height: 420px; opacity: .55; }
#halo { left: 140px; top: -20px; width: 800px; height: 800px; border-radius: 50%;
  background: radial-gradient(circle, rgba(255,222,150,.95) 0%, rgba(255,208,128,.55) 28%, rgba(255,214,150,.18) 52%, rgba(255,230,180,0) 70%); }
#rays { left: 40px; top: -120px; width: 1000px; height: 1000px; opacity: .32;
  -webkit-mask-image: radial-gradient(circle, #000 18%, rgba(0,0,0,.6) 40%, transparent 66%); }
#rays path { fill: #E9B85C; }
#archwrap { left: 290px; top: 118px; width: 500px; height: 562px; border-radius: 250px 250px 28px 28px; padding: 7px;
  background: linear-gradient(180deg, #E8C77A, #B98A3E 60%, #D9B56A); box-shadow: 0 18px 50px rgba(120,80,30,.28), 0 0 0 1px rgba(255,255,255,.35) inset; }
#arch { width: 100%; height: 100%; border-radius: 244px 244px 22px 22px; overflow: hidden; position: relative; }
#arch img { position: absolute; left: 0; top: 0; width: 100%; height: 100%; object-fit: cover; transform-origin: 50% 32%; }
#arch .lit { position: absolute; inset: 0; background: radial-gradient(70% 45% at 50% 30%, rgba(255,230,170,.32), rgba(255,230,170,0) 70%); mix-blend-mode: screen; }
.petal { position: absolute; left: 0; top: 0; width: 30px; height: 45px; will-change: transform, opacity; }
#text { top: 712px; color: #3A2B20; }
#text .kick { color: #A07A3A; }
#text .kick i { display: inline-block; width: 60px; height: 1px; background: #C9A45C; vertical-align: middle; margin: 0 18px; }
#title { margin-top: 14px; font-family: "Playfair Display"; font-weight: 800; line-height: 1.12; }
#title .t1 { font-size: 60px; color: #33241A; }
#title .t2 { font-size: 66px; color: #9E2F23; }
#rule { margin: 16px auto 0; width: 300px; height: 22px; }
#verse { margin-top: 20px; font-family: "Spectral"; font-weight: 400; font-size: 42px; line-height: 1.36; color: #3A2C22; }
#verse .em { font-weight: 600; color: #9E2F23; }
#verse .hi { font-weight: 600; font-size: 44px; }
#verse .hl { background-image: linear-gradient(100deg, #9E2F23 0%, #9E2F23 40%, #D9932F 50%, #9E2F23 60%, #9E2F23 100%); }
#foot { margin-top: 26px; }
#foot .src { font-size: 25px; color: #8A6326; }
#foot .src i { display: inline-block; width: 46px; height: 1px; background: #C9A45C; vertical-align: middle; margin: 0 14px; }
#foot .pali { margin-top: 8px; font-size: 26px; color: #9A8466; }
"""
    lotus = ('<svg id="lotusbed" class="abs" viewBox="0 0 1080 420" preserveAspectRatio="none"><defs>'
             '<linearGradient id="lb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#EAD9B9" stop-opacity="0"/>'
             '<stop offset="1" stop-color="#D8BE90"/></linearGradient></defs>'
             '<path d="M0 260 C180 200 300 250 420 230 C560 205 700 250 860 225 C960 210 1030 230 1080 220 L1080 420 L0 420Z" fill="url(#lb)"/>'
             '<g fill="none" stroke="#C99A86" stroke-width="2" opacity=".7">'
             '<path d="M150 300 C150 250 175 215 200 200 C225 215 250 250 250 300"/><path d="M200 300 C170 280 140 250 120 236 C150 236 185 255 200 300"/>'
             '<path d="M200 300 C230 280 260 250 280 236 C250 236 215 255 200 300"/>'
             '<path d="M830 320 C830 280 850 252 870 240 C890 252 910 280 910 320"/><path d="M870 320 C845 305 822 282 806 270 C830 270 858 285 870 320"/>'
             '<path d="M870 320 C895 305 918 282 934 270 C910 270 882 285 870 320"/></g></svg>')
    rule = ('<svg id="rule" viewBox="0 0 300 22"><path d="M0 11 H118 M182 11 H300" stroke="#C9A45C" stroke-width="1.4"/>'
            '<path d="M150 2 C158 8 160 14 150 20 C140 14 142 8 150 2Z" fill="#C98B6E"/>'
            '<path d="M150 20 C138 18 128 13 124 9 C134 9 144 12 150 20Z M150 20 C162 18 172 13 176 9 C166 9 156 12 150 20Z" fill="#E0A98F"/></svg>')
    body = f"""
  <div id="bg" class="abs"></div>
  <div id="halo" class="abs"></div>
  <svg id="rays" class="abs" viewBox="0 0 1000 1000">{rays}</svg>
  {lotus}
  <div id="archwrap" class="abs"><div id="arch"><img id="heroimg" src="{src}" alt=""/><div class="lit"></div></div></div>
  <div id="text">
    <div class="kick"><i></i>Lời Phật dạy<i></i></div>
    <div id="title"><span class="t t1">{html.escape(c['title'][0])}</span><span class="t t2">{html.escape(c['title'][1])}</span></div>
    {rule}
    <div id="verse">{verse_html(c)}</div>
    <div id="foot"><div class="src"><i></i>{html.escape(c['src'])}<i></i></div><div class="pali">{html.escape(c['pali'])}</div></div>
  </div>
  <div id="petals">{''.join(f'<div class="petal" id="pt{i}">{PETAL}</div>' for i in range(len(petals)))}</div>
  {GRAIN}"""
    js = f"""
const PET = {json.dumps(petals)};
function frame(p) {{
  const b = Math.sin(TAU * 2 * p);                         // 2 nhịp thở / vòng
  gsap.set("#halo", {{ scale: 1 + 0.045 * b, opacity: 0.82 + 0.16 * Math.sin(TAU * 2 * p + 0.6) }});
  gsap.set("#rays", {{ rotation: 15 * p, transformOrigin: "50% 50%" }});   // 24 tia, xoay đúng 1 bước tia / vòng
  gsap.set("#heroimg", {{ scale: 1.035 + 0.018 * Math.sin(TAU * p), y: 4 * Math.sin(TAU * p + 1.2) }});
  PET.forEach((q, i) => {{
    const f = frac(p + q.ph);
    const env = Math.pow(Math.sin(Math.PI * f), 1.6);
    gsap.set("#pt" + i, {{ x: q.x + q.sw * Math.sin(TAU * (2 * p + q.ph)), y: q.y + q.dy * f,
      rotation: q.rot + 38 * Math.sin(TAU * (p + q.ph)), scale: q.s / 30, opacity: q.o * env }});
  }});
  sweep(p, 0.42, 0.66);
}}
"""
    return css, body, js, {"Playfair Display", "Spectral", "Be Vietnam Pro"}


def variant_dem(c: dict, job: Path) -> tuple[str, str, str, set[str]]:
    src = hero(job, c, (1080, 980))
    r = prng(131)
    motes = [{"x": round(60 + r() * 960, 1), "y": round(120 + r() * 1700, 1), "ph": round(r(), 4),
              "s": round(3 + r() * 5, 1), "dy": round(260 + r() * 260, 1), "tw": round(r(), 3),
              "o": round(.35 + r() * .5, 2)} for _ in range(42)]
    css = """
#bg { inset: 0; background: radial-gradient(90% 60% at 50% 30%, #2A1A10 0%, #140C07 55%, #070403 100%); }
#photo { left: 0; top: 0; width: 1080px; height: 980px; overflow: hidden;
  -webkit-mask-image: linear-gradient(180deg, #000 0%, #000 52%, rgba(0,0,0,.55) 72%, transparent 96%); }
#photo img { width: 1080px; height: 980px; display: block; transform-origin: 50% 36%; filter: saturate(1.05) contrast(1.04); }
#vig { inset: 0; background: radial-gradient(75% 55% at 50% 30%, rgba(0,0,0,0) 40%, rgba(5,3,2,.55) 100%); }
#glow { left: 190px; top: 90px; width: 700px; height: 700px; border-radius: 50%; mix-blend-mode: screen;
  background: radial-gradient(circle, rgba(255,196,108,.55) 0%, rgba(255,170,80,.22) 35%, rgba(255,150,60,0) 68%); }
#floor { left: 0; top: 560px; width: 1080px; height: 1220px;
  background: linear-gradient(180deg, rgba(9,5,3,0) 0%, rgba(9,5,3,.78) 16%, rgba(9,5,3,.92) 30%, rgba(9,5,3,.96) 100%); }
.mote { position: absolute; left: 0; top: 0; width: 8px; height: 8px; border-radius: 50%;
  background: radial-gradient(circle, #FFE6A8 0%, #F2B95A 45%, rgba(242,185,90,0) 72%); }
#text { top: 690px; color: #EFE6D6; }
#text .kick { color: #D9A75A; }
#text .kick i { display: inline-block; width: 9px; height: 9px; transform: rotate(45deg); background: #D9A75A; vertical-align: middle; margin: 0 20px; }
#title { margin-top: 12px; font-family: "Spectral"; font-weight: 800; line-height: 1.12; }
#title .t { background: linear-gradient(180deg, #FBE7B2 0%, #E8B860 70%, #C98F3A 100%); -webkit-background-clip: text; background-clip: text; color: transparent; }
#title .t1 { font-size: 58px; }
#title .t2 { font-size: 64px; }
#vbox { position: relative; margin: 26px auto 0; width: 760px; padding-left: 34px; text-align: left; }
#vbox:before { content: ""; position: absolute; left: 0; top: 6px; bottom: 6px; width: 2px;
  background: linear-gradient(180deg, rgba(217,167,90,0), #D9A75A 18%, #D9A75A 82%, rgba(217,167,90,0)); }
#verse { font-family: "Spectral"; font-weight: 400; font-size: 40px; line-height: 1.3; color: #EDE3D1; }
#verse .st { margin-top: 14px; }
#verse .st:first-child { margin-top: 0; }
#verse .hi { font-weight: 600; font-size: 43px; }
#verse .hl { background-image: linear-gradient(100deg, #F4B860 0%, #F4B860 40%, #FFF3D0 50%, #F4B860 60%, #F4B860 100%); }
#foot { margin-top: 24px; }
#foot .src { font-size: 23px; color: #C9A66B; }
#foot .pali { margin-top: 6px; font-size: 25px; color: #9C8664; }
"""
    body = f"""
  <div id="bg" class="abs"></div>
  <div id="photo" class="abs"><img id="heroimg" src="{src}" alt=""/></div>
  <div id="glow" class="abs"></div>
  <div id="vig" class="abs"></div>
  <div id="floor" class="abs"></div>
  <div id="motes">{''.join(f'<div class="mote" id="m{i}"></div>' for i in range(len(motes)))}</div>
  <div id="text">
    <div class="kick"><i></i>Lời Phật dạy<i></i></div>
    <div id="title"><span class="t t1">{html.escape(c['title'][0])}</span><span class="t t2">{html.escape(c['title'][1])}</span></div>
    <div id="vbox"><div id="verse">{verse_html(c)}</div></div>
    <div id="foot"><div class="src">{html.escape(c['src'])}</div><div class="pali">{html.escape(c['pali'])}</div></div>
  </div>"""
    js = f"""
const MO = {json.dumps(motes)};
function frame(p) {{
  const fl = 0.5 * Math.sin(TAU * 3 * p) + 0.3 * Math.sin(TAU * 7 * p + 1.3) + 0.2 * Math.sin(TAU * 11 * p + 2.1);
  gsap.set("#glow", {{ opacity: 0.78 + 0.14 * Math.sin(TAU * 2 * p) + 0.05 * fl, scale: 1 + 0.03 * Math.sin(TAU * 2 * p) }});
  gsap.set("#heroimg", {{ scale: 1.03 + 0.016 * Math.sin(TAU * p), y: -5 * Math.sin(TAU * p + 0.8) }});
  MO.forEach((q, i) => {{
    const f = frac(p + q.ph);
    const env = Math.pow(Math.sin(Math.PI * f), 1.4);
    const tw = 0.7 + 0.3 * Math.sin(TAU * (3 * p + q.tw));
    const inText = (q.y - q.dy * f) > 760 ? 0.55 : 1;      // bớt sáng khi đi qua vùng chữ
    gsap.set("#m" + i, {{ x: q.x + 14 * Math.sin(TAU * (p + q.ph)), y: q.y - q.dy * f, scale: q.s / 8,
      opacity: q.o * env * tw * inText }});
  }});
  sweep(p, 0.40, 0.64);
}}
"""
    return css, body, js, {"Spectral", "Be Vietnam Pro"}


def variant_nuoc(c: dict, job: Path) -> tuple[str, str, str, set[str]]:
    src = hero(job, c, (840, 840))
    css = """
#bg { inset: 0; background: linear-gradient(180deg, #F1F6F1 0%, #E1EDE6 48%, #CCE1D7 78%, #B9D4C9 100%); }
.blob { position: absolute; border-radius: 50%; filter: blur(60px); }
#b1 { left: -120px; top: 160px; width: 620px; height: 420px; background: rgba(255,255,255,.55); }
#b2 { left: 560px; top: 820px; width: 640px; height: 460px; background: rgba(255,255,255,.42); }
#b3 { left: 160px; top: 1500px; width: 760px; height: 300px; background: rgba(160,205,190,.45); }
#ring2 { left: 306px; top: 140px; width: 468px; height: 468px; border-radius: 50%; border: 1.5px solid rgba(95,140,122,.55); }
#medal { left: 330px; top: 164px; width: 420px; height: 420px; border-radius: 50%; overflow: hidden;
  box-shadow: 0 20px 44px rgba(40,80,66,.25), 0 0 0 5px #F4F8F4, 0 0 0 7px rgba(120,160,140,.7); }
#medal img { width: 100%; height: 100%; display: block; transform-origin: 50% 40%; }
#text { top: 628px; color: #24423A; }
#text .kick { color: #5F8C7A; }
#text .kick i { display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: #B0475D; vertical-align: middle; margin: 0 18px; }
#title { margin-top: 10px; font-family: "Newsreader"; font-weight: 600; line-height: 1.1; }
#title .t1 { font-size: 64px; color: #1E3A33; }
#title .t2 { font-size: 64px; color: #B0475D; }
#verse { margin-top: 24px; font-family: "Spectral"; font-weight: 400; font-size: 38px; line-height: 1.3; color: #24423A; }
#verse .st { margin-top: 24px; }
#verse .st:first-child { margin-top: 0; }
#verse .soft { font-style: italic; color: #5E7F74; }
#verse .st:first-child .em { font-weight: 600; color: #6E6259; }
#verse .st:last-child .em { font-weight: 600; color: #B0475D; }
#verse .hi { font-weight: 600; font-size: 42px; }
#verse .hl { background-image: linear-gradient(100deg, #B0475D 0%, #B0475D 40%, #E58A9E 50%, #B0475D 60%, #B0475D 100%); }
#verse .hl .em { color: inherit; }
#foot { margin-top: 22px; }
#foot .src { font-size: 24px; color: #4F7A6A; }
#foot .pali { margin-top: 6px; font-size: 25px; color: #7C978D; }
#water { left: 0; top: 1560px; width: 1080px; height: 360px; }
#drop { left: 528px; top: 0; width: 24px; height: 34px; }
"""
    rings = "".join(f'<ellipse id="rg{i}" cx="540" cy="150" rx="10" ry="2" fill="none" stroke="#6E9C8C" stroke-width="2.4"/>'
                    for i in range(4))
    body = f"""
  <div id="bg" class="abs"></div>
  <div class="blob" id="b1"></div><div class="blob" id="b2"></div><div class="blob" id="b3"></div>
  <svg id="water" class="abs" viewBox="0 0 1080 360">{rings}</svg>
  <svg id="drop" class="abs" viewBox="0 0 24 34"><path d="M12 1 C18 12 22 18 22 23 A10 10 0 0 1 2 23 C2 18 6 12 12 1Z" fill="#8DB9AA" opacity=".9"/>
    <ellipse cx="8.5" cy="21" rx="2.6" ry="4" fill="#fff" opacity=".7"/></svg>
  <div id="ring2" class="abs"></div>
  <div id="medal" class="abs"><img id="heroimg" src="{src}" alt=""/></div>
  <div id="text">
    <div class="kick"><i></i>Lời Phật dạy<i></i></div>
    <div id="title"><span class="t t1">{html.escape(c['title'][0])}</span><span class="t t2">{html.escape(c['title'][1])}</span></div>
    <div id="verse">{verse_html(c)}</div>
    <div id="foot"><div class="src">{html.escape(c['src'])}</div><div class="pali">{html.escape(c['pali'])}</div></div>
  </div>"""
    js = """
const DROPS = 2;            // 2 giọt / vòng (5,5 s một giọt)
const LIFE = 0.42;          // đời một gợn sóng, tính theo nửa vòng
function frame(p) {
  gsap.set("#b1", { x: 60 * Math.sin(TAU * p), y: 30 * Math.sin(TAU * p + 1) });
  gsap.set("#b2", { x: -50 * Math.sin(TAU * p + 2), y: 26 * Math.sin(TAU * 2 * p) });
  gsap.set("#b3", { x: 40 * Math.sin(TAU * p + 0.5), scaleX: 1 + 0.06 * Math.sin(TAU * 2 * p) });
  gsap.set("#heroimg", { scale: 1.04 + 0.018 * Math.sin(TAU * p), y: 3 * Math.sin(TAU * p + 0.4) });
  gsap.set("#ring2", { scale: 1 + 0.012 * Math.sin(TAU * 2 * p), opacity: 0.75 + 0.2 * Math.sin(TAU * 2 * p + 1) });
  const q = frac(DROPS * p);                       // pha trong một giọt: 0 = chạm nước
  const fall = clamp((q - 0.80) / 0.20, 0, 1);       // rơi ở 20% cuối mỗi nhịp
  gsap.set("#drop", { y: 1572 + 104 * fall * fall, opacity: q > 0.78 ? Math.min(1, (q - 0.78) / 0.04) : 0,
                      scaleY: 1 + 0.25 * fall });
  for (let g = 0; g < 4; g++) {                    // 4 vòng sóng loang từ mỗi giọt, vòng sau trễ 0,07 nhịp
    const f = frac(q - g * 0.07);
    const life = f / LIFE;
    const on = life < 1;
    const rx = 18 + 440 * Math.pow(Math.min(life, 1), 0.72);
    const env = on ? Math.min(1, life / 0.06) * Math.pow(1 - life, 1.4) : 0;
    const el = document.getElementById("rg" + g);
    el.setAttribute("rx", rx.toFixed(2)); el.setAttribute("ry", (rx * 0.2).toFixed(2));
    el.setAttribute("opacity", (0.75 * env).toFixed(4));
    el.setAttribute("stroke-width", (2.8 - 1.6 * Math.min(life, 1)).toFixed(3));
  }
  sweep(p, 0.30, 0.52);
}
"""
    return css, body, js, {"Newsreader", "Spectral", "Be Vietnam Pro"}


VARIANTS = {"nga": variant_nga, "dem": variant_dem, "nuoc": variant_nuoc}


def compose(c: dict, job: Path) -> str:
    css, body, js, fams = VARIANTS[c["variant"]](c, job)
    dur = c["dur"]
    return f"""<!doctype html>
<html lang="vi"><head><meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" />
<title>{c['id']}</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
{font_css(job, fams)}
{COMMON_CSS}
{css}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur:.3f}" data-width="1080" data-height="1920">
{body}
</div>
<script>
{COMMON_JS}
{js}
document.fonts.ready.then(() => {{
  fitRow("#title .t", 820); fitRow("#verse .l", {760 if c['variant'] == 'dem' else 820}); fitRow("#foot .src", 820); fitRow("#foot .pali", 820);
  const st = {{ p: 0 }};
  const tl = gsap.timeline({{ paused: true }});
  tl.to(st, {{ p: 1, duration: {dur:.3f}, ease: "none", onUpdate: () => frame(st.p) }}, 0);
  frame(0);
  window.__timelines["main"] = tl;
}});
</script>
</body></html>
"""


# ---------------------------------------------------------------- render + âm thanh
def sh(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode:
        raise SystemExit(f"lỗi {cmd[0]}: {(r.stderr or r.stdout)[-1500:]}")
    return r


def hf(job: Path, args: str, timeout: int = 1800) -> subprocess.CompletedProcess:
    return subprocess.run(["/bin/bash", "-lc", f'{NODE} cd "{job}" && npx --yes {HFV} {args}'],
                          capture_output=True, text=True, timeout=timeout)


def loudnorm_json(path: Path) -> dict:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af",
                        f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA=7:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        raise SystemExit("không đo được loudnorm")
    return json.loads(m.group(0))


def loop_music(c: dict, wav: Path, sr: int = 48000) -> dict:
    """Đoạn nhạc [s, s+dur+XFADE]; XFADE giây đầu = chồng mờ (căn bậc hai) của đuôi [dur, dur+XFADE] và đầu [0, XFADE].
    Khi phát lặp: mẫu cuối (s+dur-) nối thẳng vào mẫu đầu (≈ s+dur) -> không gãy nhịp, không tắt phụt."""
    name, start = c["music"]
    dur = c["dur"]
    src = ROOT / name if "/" in name else MUSIC / name
    if c.get("music_loop"):        # bản tự soạn đã là vòng tròn đúng dur: lấy nguyên, không chồng mờ
        sh(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-t", f"{dur:.3f}", "-ac", "2", "-ar", str(sr), str(wav)])
        return {"file": name, "start_s": start, "xfade_s": 0.0, "loop": "tự soạn, vòng tròn 10,0 s"}
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur + XFADE + 0.2:.3f}", "-i",
                          str(src), "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
    n, nx = int(round(dur * sr)), int(round(XFADE * sr))
    assert len(x) >= n + nx, (len(x), n + nx)
    y = x[:n].copy()
    t = np.linspace(0, 1, nx, endpoint=False)[:, None]
    y[:nx] = x[:nx] * np.sqrt(t) + x[n:n + nx] * np.sqrt(1 - t)
    seam = float(np.abs(y[-1] - y[0]).max())
    pcm = (np.clip(y, -1, 1) * 32767).astype("<i2").tobytes()
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(sr), "-ac", "2", "-i", "pipe:0", str(wav)],
                       input=pcm, capture_output=True)
    if p.returncode:
        raise SystemExit(p.stderr.decode()[-800:])
    return {"file": name, "start_s": start, "xfade_s": XFADE, "seam_jump": round(seam, 5)}


def mux(video: Path, wav: Path, out: Path, dur: float) -> dict:
    gain = TARGET_LUFS - float(loudnorm_json(wav)["input_i"])
    for limit in (0.84, 0.72, 0.6, 0.5):
        sh(["ffmpeg", "-loglevel", "error", "-y", "-i", str(video), "-i", str(wav), "-af",
            f"volume={gain:.2f}dB,alimiter=limit={limit}:attack=5:release=80:level=disabled",
            "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-t", f"{dur:.3f}", "-movflags", "+faststart", str(out)])
        m = loudnorm_json(out)
        if float(m["input_tp"]) <= TARGET_TP - 0.05:
            break
    return {"lufs": float(m["input_i"]), "true_peak_db": float(m["input_tp"]), "gain_db": round(gain, 2)}


def grab(video: Path, t: float, width: int = 1080) -> Image.Image:
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-ss", f"{max(0.0, t - 0.002):.4f}", "-frames:v", "1", "-vf", f"scale={width}:-2",
                        "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
    return Image.open(io.BytesIO(p.stdout)).convert("RGB")


def review_assets(c: dict, mp4: Path) -> dict:
    dur = c["dur"]
    nfr = int(round(dur * FPS))
    # tờ khung 1 s/khung (0..10 s) + khung cuối
    times = [float(i) for i in range(int(dur))] + [(nfr - 1) / FPS]
    tw = 300
    ims = [grab(mp4, t, tw) for t in times]
    th = ims[0].height
    cols = 6
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 26)), "white")
    d = ImageDraw.Draw(sheet)
    for i, (im, t) in enumerate(zip(ims, times)):
        x, y = (i % cols) * tw, (i // cols) * (th + 26)
        sheet.paste(im, (x, y))
        d.text((x + 6, y + th + 6), f"{t:.2f}s" + (" (khung cuối)" if i == len(ims) - 1 else ""), fill="black")
    sheet.save(OUT / f"{c['id']}_sheet_1s.jpg", quality=88)
    # bản 168 px: khung 0 + mp4 nhỏ
    grab(mp4, 0.0, 168).save(OUT / f"{c['id']}_168.jpg", quality=92)
    sh(["ffmpeg", "-v", "error", "-y", "-i", str(mp4), "-vf", "scale=168:-2", "-c:v", "libx264", "-crf", "20", "-c:a", "aac",
        "-b:a", "96k", str(OUT / f"{c['id']}_168.mp4")])
    # soát mối lặp: khung cuối | khung 0 | chênh x8; so với chênh trung bình giữa 2 khung liền kề
    a = np.asarray(grab(mp4, (nfr - 1) / FPS), np.float32)
    b = np.asarray(grab(mp4, 0.0), np.float32)
    seam = float(np.abs(a - b).mean())
    steps = [float(np.abs(np.asarray(grab(mp4, (k + 1) / FPS), np.float32) - np.asarray(grab(mp4, k / FPS), np.float32)).mean())
             for k in (60, 150, 240)]
    s = 360
    pa, pb = Image.fromarray(a.astype(np.uint8)).resize((s, 640)), Image.fromarray(b.astype(np.uint8)).resize((s, 640))
    diff = Image.fromarray(np.clip(np.abs(a - b) * 8, 0, 255).astype(np.uint8)).resize((s, 640))
    lp = Image.new("RGB", (3 * s, 670), "white")
    for i, im in enumerate((pa, pb, diff)):
        lp.paste(im, (i * s, 0))
    ImageDraw.Draw(lp).text((6, 646), f"khung cuoi | khung 0 | chenh x8   seam={seam:.3f}  buoc thuong={np.mean(steps):.3f}", fill="black")
    lp.save(OUT / f"{c['id']}_loop.jpg", quality=88)
    return {"seam_mad": round(seam, 4), "step_mad": round(float(np.mean(steps)), 4),
            "seam_ok": seam <= max(1.5, 2.5 * float(np.mean(steps)))}


def overflow_check(job: Path, dur: float) -> dict:
    p = hf(job, f"check --json --no-contrast --at 0,{dur / 2:.2f},{dur - 0.1:.2f}", 900)
    try:
        j = json.loads(p.stdout[p.stdout.index("{"):])
    except Exception:
        return {"ok": None, "raw": (p.stdout + p.stderr)[-600:]}
    issues = j.get("issues") or j.get("findings") or []
    bad = [i for i in issues if (i.get("severity") in ("error", "warning"))]
    return {"ok": not bad, "n_issues": len(issues), "bad": bad[:8]}


# ---------------------------------------------------------------- plan + packaging
def packaging(c: dict, words: int, music: dict | None) -> dict:
    vid, ltitle = c["related"]
    mt = {"starry.mp3": "Starry", "ripples.mp3": "Ripples"}.get(c["music"][0])
    credit = (f"\"{mt}\" Kevin MacLeod (incompetech.com), CC BY 4.0" if mt
              else "kênh tự soạn (orch.py, mẫu nhạc cụ VSCO-2 CE, CC0)")
    verse = "\n".join(plain(x) for st in c["stanzas"] for x in st)
    desc = (f"{c['insight']}\n\n{verse}\n({c['src']})\n\n"
            f"Nghe trọn bài giảng: {ltitle}\nhttps://youtu.be/{vid}\n\n{c['cta']}\n\n"
            f"Nguồn kinh: {c['src']}, đối chiếu Pali và bản dịch Anh của Bhikkhu Sujato (SuttaCentral, CC0): {c['sc']}. "
            f"Lời Việt dịch sát nghĩa.\n"
            + (f"Nhạc: \"{mt}\" Kevin MacLeod (incompetech.com), Creative Commons: By Attribution 4.0.\n\n" if mt
               else "Nhạc: kênh tự soạn.\n\n")
            + " ".join(c["hashtags"]))
    assert len(c["yt_title"]) <= 35, (c["yt_title"], len(c["yt_title"]))
    return {"id": c["id"], "channel": "bud", "batch_id": BATCH, "exp": "BUD-kekelap",
            "title": c["yt_title"], "insight": c["insight"], "cta": c["cta"],
            "source": f"{c['src']}: {c['sc']} (Pali + bản dịch Sujato, CC0). Lời Việt dịch sát nghĩa.",
            "related_long": {"video_id": vid, "title": ltitle, "url": f"https://youtu.be/{vid}"},
            "description_preview": desc, "tags": c["tags"], "tags_vi": c["tags"], "hashtags": c["hashtags"],
            "music_credit": credit,
            "media_credits": [{"kind": "ai", "credit": "Ảnh tượng Phật minh hoạ AI (kho BUD, GrokBot/ChatGPT)"}],
            "ai_faces": False, "ai_realistic": True,
            "duration_band": [10, 12], "device": f"kekelap_{c['variant']}", "words_on_card": words,
            "publish": "CHƯA ĐĂNG — chờ Lead/PO duyệt"}


def plan_row(c: dict, words: int, sutta: list[dict]) -> dict:
    return {"id": c["id"], "series": "bud", "lane": "ke_lap_vong", "style": f"kekelap_{c['variant']}", "batch_id": BATCH,
            "test_cell": "bud_kekelap", "format_subtag": "dense_card_loop", "hook_type": "cau_hoi_doi_thuong",
            "narrative_structure": "the_tinh_lap_vong", "hypothesis": "chữ dày > thời gian video -> xem lại (APV > 100%)",
            "title": c["yt_title"], "card_title": " ".join(c["title"]),
            "script": [plain(x) for st in c["stanzas"] for x in st], "src": c["src"], "pali_line": c["pali"],
            "words_on_card": words, "read_time_s": [round(words / 4, 1), round(words / 3, 1)], "dur": c["dur"],
            "tts": False, "bgm_file": c["music"][0], "img": IMG[c["img"]][0], "img_asset_id": IMG[c["img"]][1],
            "img_kind": "ai", "sutta_check": sutta, "job": f"hyperframes_short/jobs/{c['id']}",
            "out": f"output/cl_staging/bud/out/{c['id']}.mp4"}


def build(c: dict, render: bool) -> dict:
    job = JOBS / c["id"]
    job.mkdir(parents=True, exist_ok=True)
    (job / "hyperframes.json").write_text(json.dumps({"paths": {"blocks": ".", "components": "components", "assets": "assets"}}))
    (job / "index.html").write_text(compose(c, job), encoding="utf-8")
    words = card_words(c)
    sutta = sutta_text(c)
    rep: dict = {"id": c["id"], "variant": c["variant"], "words_on_card": words,
                 "read_time_s": [round(words / 4, 1), round(words / 3, 1)], "dur": c["dur"]}
    PKG.mkdir(parents=True, exist_ok=True)
    pk = packaging(c, words, None)
    (PKG / f"{c['id']}.json").write_text(json.dumps(pk, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    row = plan_row(c, words, sutta)
    if render:
        OUT.mkdir(parents=True, exist_ok=True)
        silent = job / "silent.mp4"
        p = hf(job, f'render . --output "{silent}" --quality looks --fps {FPS} --quiet', 3600)
        if p.returncode or not silent.exists():
            raise SystemExit(f"render lỗi {c['id']}: {(p.stderr or p.stdout)[-1500:]}")
        wav = job / "bgm_loop.wav"
        rep["music"] = loop_music(c, wav)
        mp4 = OUT / f"{c['id']}.mp4"
        rep["audio"] = mux(silent, wav, mp4, c["dur"])
        probe = json.loads(sh(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,nb_frames:format=duration",
                               "-of", "json", str(mp4)]).stdout)
        rep["probe"] = probe
        rep["loop"] = review_assets(c, mp4)
        rep["check"] = overflow_check(job, c["dur"])
        silent.unlink(missing_ok=True)
        wav.unlink(missing_ok=True)
        (OUT / f"{c['id']}.render.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return row | {"report": rep}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--ids", nargs="*")
    a = ap.parse_args()
    rows = json.loads(PLAN.read_text(encoding="utf-8")) if PLAN.exists() else []
    byid = {r["id"]: r for r in rows}
    for c in CARDS:
        if a.ids and c["id"] not in a.ids:
            continue
        w = card_words(c)
        assert 60 <= w <= 90, (c["id"], w)
        assert 10 <= c["dur"] <= 12
        row = build(c, a.render)
        byid[c["id"]] = row
        print(json.dumps(row["report"], ensure_ascii=False))
    PLAN.write_text(json.dumps([byid[c["id"]] for c in CARDS if c["id"] in byid], ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")


if __name__ == "__main__":
    main()

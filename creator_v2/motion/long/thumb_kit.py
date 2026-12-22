"""Bộ kiểu chữ thumbnail: sinh mẫu HTML từ một file mô tả JSON nhỏ, ghi ra motion/long/thumbs/<topic>_tN.html
để `thumb.py <topic>` dựng và lint như mọi mẫu khác. Chỉ THÊM: mẫu cũ và lệnh cũ không đổi.

    python motion/long/thumb_kit.py spec.json <topic> <tN> [--overwrite] [--dry-run] [--allow-thumb]
    python motion/long/thumb_kit.py --effects | --hints | --fonts

Mô tả (JSON), mọi toạ độ dấu chỉ mắt tính theo % khung:
  {"channel": "mim|ck|cl",                       # chỉ chọn bảng màu mặc định, không bắt buộc
   "bg": {"src": "assets/long/x/img/a.jpg", "box": [x%, y%, w%, h%], "pos": "50% 40%", "zoom": 1.2,
          "scrim": "left|right|bottom|top|none", "scrim_opacity": 0.6, "tone": "dark|light",
          "base": "#0b0b0b", "filter": "brightness(.9) contrast(1.1)"},
   "block": {"pos": "left|right|top", "x": 80, "y": null, "valign": "middle|top|bottom", "dy": 0,
             "box": [x%, y%, w%, h%],          # tự phóng khối chữ vào vùng này (mỗi dòng tới hết bề ngang, tối đa `grow` lần cỡ gốc)
             "halo": {"color": "#000000", "opacity": 0.5},   # quầng cục bộ dưới khối chữ
             "fx": ["slant"], "skew": -12, "rotate": -4, "gap": 0},
   "fg": {"src": "cut.png", "box": [x%, y%, w%, h%]},       # chủ thể PNG cắt nền đè lên một phần chữ
   "lines": [{"text": "SAO VẪN NGHE?", "size": 190, "color": "#fff", "font": null, "fx": [],
              "words": ["SAO", {"t": "VẪN", "fx": "marker", "color": "#111"}, "NGHE?"]}],
   "marks": [{"type": "circle", "cx": 70, "cy": 40, "rx": 9, "ry": 14, "color": "#ff2a2a"},
             {"type": "arrow", "from": [50, 60], "to": [65, 45], "bend": 0.3},
             {"type": "line", "from": [10, 10], "to": [30, 40]}]}
Hiệu ứng (kết hợp được, tối đa 2 loại khác nhau trên một thumbnail, để không rối):
  marker brush_box underline slant punch size_jump metal stone tag_box news_cut (xem --effects).
`slant` và `punch` là biến đổi cả khối chữ (block.fx); các hiệu ứng khác gắn vào từ hoặc dòng.

Chữ có transform vẫn phải qua lint/FIT: kit tự tính khung sau xoay/phối cảnh và TỪ CHỐI ghi khi chữ tràn khung an toàn 40 px,
đè badge thời lượng góc dưới-phải (x>1590, y>930 trên khung 1920) hoặc nhỏ hơn 44 px ở khung 1280 (66 px ở khung 1920).
Lệnh sau đó chạy lại lint của thumb.py trên HTML vừa sinh (không ghi nếu lint báo lỗi, trừ khi --allow-thumb).
"""
from __future__ import annotations

import argparse
import html as _html
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
THUMBS = HERE / "thumbs"

W, H = 1920, 1080
SAFE = 40                       # khung an toàn như FIT của thumb.py
BADGE = (1590, 930)             # badge thời lượng: x > 1590 và y > 930 trên khung 1920 (BADGE_REF 1060,620 của khung 1280)
MIN_PX = 66                     # 44 px ở khung 1280 = 66 px ở khung 1920
MAX_FX = 2
TALL_HEAD = 0.30                # phần băng/vệt/hộp nhô lên để ôm dấu chồng Ổ Ố Ấ (em), khớp CSS .tall
DOT_AIR = 0.22                  # chỗ chừa cho dấu nặng trên một dòng có băng/vệt/hộp (em)
MAX_WORDS = 8                   # thumb.py: > 7 từ cảnh báo, > 10 lỗi

# ---------------------------------------------------------------------------------------------------------------
# Font. Chỉ font OFL có ĐỦ dấu tiếng Việt in hoa (đã kiểm cmap bằng fontTools và nhìn chữ thử Ậ Ệ Ỗ Ữ Ằ Ẵ Ỷ Ơ Ư Đ).
# em = bề rộng trung bình một ký tự in hoa/số/dấu cách (đơn vị em, đo bằng PIL, nhân 1,06 ở est_width để dư);
# lh = bước dòng (em) đủ cho dấu chồng của Ẫ Ể Ỗ không chạm dòng trên.
# Đã loại vì thiếu glyph: Archivo Black, Courier Prime, Lilita One (thiếu Ậ Ệ Ỗ Ữ Ằ...); Bebas Neue, Staatliches, Cinzel: không có tiếng Việt.
# ---------------------------------------------------------------------------------------------------------------
FONTS = {
    "bevn":   {"css": "'Be Vietnam Pro'", "gf": "Be+Vietnam+Pro:wght@900", "weight": 900, "style": "normal", "em": 0.570, "lh": 1.16},
    "anton":  {"css": "'Anton'", "gf": "Anton", "weight": 400, "style": "normal", "em": 0.382, "lh": 1.16},
    "barlow": {"css": "'Barlow Condensed'", "gf": "Barlow+Condensed:ital,wght@0,900;1,900", "weight": 900, "style": "normal", "em": 0.391, "lh": 1.08},
    "barlowi": {"css": "'Barlow Condensed'", "gf": "Barlow+Condensed:ital,wght@0,900;1,900", "weight": 900, "style": "italic", "em": 0.379, "lh": 1.08},
    "playfair": {"css": "'Playfair Display'", "gf": "Playfair+Display:wght@900", "weight": 900, "style": "normal", "em": 0.546, "lh": 1.18},
    "alfa":   {"css": "'Alfa Slab One'", "gf": "Alfa+Slab+One", "weight": 400, "style": "normal", "em": 0.617, "lh": 1.16},
    "yeseva": {"css": "'Yeseva One'", "gf": "Yeseva+One", "weight": 400, "style": "normal", "em": 0.544, "lh": 1.10},
}

# Kiểu mặc định theo hiệu ứng. Dòng/từ có thể đặt "font" riêng.
EFFECTS = {
    "marker":    {"font": "bevn", "doc": "từ khoá trên băng dạ quang mép xù (kiểu WHY SO SKINNY?); chữ tối, băng vàng"},
    "brush_box": {"font": "barlowi", "doc": "từ trên vệt cọ đỏ, chữ trắng; hợp một từ chốt câu hỏi"},
    "underline": {"font": "bevn", "doc": "nét cọ vẽ tay gạch dưới từ khoá"},
    "slant":     {"font": "barlowi", "block": True, "doc": "cả khối chữ nghiêng/xéo (skew + rotate), nhiều dòng thẳng nếp"},
    "punch":     {"font": "anton", "block": True, "doc": "chữ đâm ra theo phối cảnh, khối 3D đổ bóng dày"},
    "size_jump": {"font": "anton", "doc": "một số/từ to gấp 2-3 lần các từ khác (words[].scale, mặc định 2,2)"},
    "metal":     {"font": "alfa", "doc": "chữ khắc kim loại bạc, viền tối, hợp đề lịch sử/công nghệ"},
    "stone":     {"font": "playfair", "doc": "chữ đá/đục khắc, hợp đề lịch sử, bia, vương triều"},
    "tag_box":   {"font": "bevn", "doc": "con số/từ trong hộp màu có bóng cứng, hơi nghiêng"},
    "news_cut":  {"font": "playfair", "doc": "chữ cắt dán báo cũ cho hồ sơ vụ án: mỗi từ một mảnh giấy, nhiều font"},
}
PAPER_LINES = ["#f1ead6", "#d9b45a", "#111111", "#e6dcc0"]       # màu giấy theo DÒNG (news_cut)
DARK_PAPER = {"#111111"}
NEWS_FONTS = ["playfair", "anton", "bevn", "alfa", "yeseva"]
BLOCK_FX = {"slant", "punch"}
TALL_FX = ("marker", "brush_box", "tag_box")     # băng/vệt/hộp cao thêm khi ôm dấu chồng
BOX_FX = ("marker", "brush_box", "tag_box", "news_cut")

# Preset theo kênh (gợi ý mặc định, ghi đè được trong JSON: channel + palette, bg.base/bg.tone, block.accent/accent2; không phải luật).
# Mỗi kênh có vài bảng màu xoay vòng để các video liền nhau không giống nhau. `tone`: nền sáng (light) hay đậm (dark).
CHANNEL_HINTS = {
    "mim": {"mood": "công nghệ quanh ta: nền sáng, sạch; chữ đen than, băng vàng chanh, nhấn cam và xanh dương, mũi tên cong đỏ",
            "fx": ["marker", "slant", "punch", "underline"], "marks": ["arrow", "circle"],
            "palettes": [
                {"name": "bac-ha", "tone": "light", "base": "#bff5e1", "ink": "#1b1d22", "accent": "#e8ff3a", "accent2": "#ff3b30", "accent3": "#1f6bff"},
                {"name": "troi", "tone": "light", "base": "#cfe9ff", "ink": "#14171c", "accent": "#fff04a", "accent2": "#ff5a1f", "accent3": "#1f6bff"},
                {"name": "vang-nhat", "tone": "light", "base": "#fff3b8", "ink": "#16181d", "accent": "#d7ff3a", "accent2": "#ff3b30", "accent3": "#1f6bff"},
                {"name": "kem-cam", "tone": "light", "base": "#ffe9d6", "ink": "#16181d", "accent": "#fff200", "accent2": "#ff7a00", "accent3": "#1f6bff"}]},
    "ck": {"mood": "tiền, số: nền đậm màu tươi hoặc cắt dán; chữ trắng viền đậm, số vàng to vượt trội, hộp đỏ/vàng; không màu/hình gợi logo ngân hàng",
           "fx": ["size_jump", "tag_box", "punch", "underline"], "marks": ["circle", "arrow"],
           "palettes": [
                {"name": "ngoc", "tone": "dark", "base": "#06675f", "ink": "#ffffff", "accent": "#ffd400", "accent2": "#ff3b2e", "accent3": "#ffd400"},
                {"name": "cam", "tone": "dark", "base": "#e8590c", "ink": "#ffffff", "accent": "#ffe600", "accent2": "#8f1010", "accent3": "#ffe600"},
                {"name": "tim", "tone": "dark", "base": "#3b1a7a", "ink": "#ffffff", "accent": "#ffd400", "accent2": "#ff4d6d", "accent3": "#ffd400"},
                {"name": "do-den", "tone": "dark", "base": "#0e0e12", "ink": "#ffffff", "accent": "#ffd400", "accent2": "#ff2d2d", "accent3": "#ffd400"}]},
    "cl": {"mood": "hồ sơ, tội phạm, lịch sử: giấy cũ, kem, đỏ thẫm, đen; vòng khoanh và dây đỏ kiểu bảng điều tra; không máu me, không hài; stone/metal chỉ cho đề cổ sử trên nền đơn giản",
           "fx": ["news_cut", "brush_box", "stone", "metal"], "marks": ["circle", "line"],
           "palettes": [
                {"name": "kem-do", "tone": "light", "base": "#e8dcc0", "ink": "#1b1511", "accent": "#b3141a", "accent2": "#8f1d1d", "accent3": "#b3141a"},
                {"name": "den-vang-cu", "tone": "dark", "base": "#0c0b0a", "ink": "#efe6d2", "accent": "#d4a64a", "accent2": "#c8201f", "accent3": "#d4a64a"},
                {"name": "do-tham", "tone": "dark", "base": "#3a0d12", "ink": "#f3e7d3", "accent": "#e9d8a6", "accent2": "#b3141a", "accent3": "#e9d8a6"},
                {"name": "xam-ho-so", "tone": "light", "base": "#bdb7a8", "ink": "#15130f", "accent": "#c8201f", "accent2": "#1c1c1c", "accent3": "#c8201f"}]},
}
DEFAULT_PALETTE = {"name": "mac-dinh", "tone": "dark", "base": "#101114", "ink": "#ffffff", "accent": "#ffd400", "accent2": "#ff3b30", "accent3": "#ffd400"}


def resolve_palette(channel, which=None) -> dict:
    """Bảng màu theo kênh: `which` là tên hoặc số thứ tự (mặc định 0). Không có kênh thì bảng mặc định."""
    if channel is None:
        return dict(DEFAULT_PALETTE)
    pals = CHANNEL_HINTS[channel]["palettes"]
    if which is None:
        return dict(pals[0])
    if isinstance(which, bool) or not isinstance(which, (int, str)):
        raise KitError("palette là tên hoặc số thứ tự")
    for i, p_ in enumerate(pals):
        if which == i or which == p_["name"]:
            return dict(p_)
    raise KitError(f"bảng màu {which!r} không có ở kênh {channel}: {', '.join(x['name'] for x in pals)}")


def suggest(channel: str, history: list[dict]) -> dict:
    """Gợi ý bảng màu + hiệu ứng KHÁC 3 thumbnail gần nhất (`history`: mô tả JSON, mới nhất trước). Chỉ gợi ý, không ghi gì."""
    if channel not in CHANNEL_HINTS:
        raise KitError(f"kênh lạ {channel!r}: mim | ck | cl")
    recent = [h for h in history[:3] if isinstance(h, dict)]
    pals = CHANNEL_HINTS[channel]["palettes"]
    used_pal, used_fx = [], set()
    for h in recent:
        try:
            used_pal.append(resolve_palette(h.get("channel", channel), h.get("palette"))["name"])
        except KitError:
            pass
        fxs = set(_as_list((h.get("block") or {}).get("fx")))
        for ln in h.get("lines") or []:
            if isinstance(ln, dict):
                fxs |= set(_as_list(ln.get("fx")))
                for w in ln.get("words") or []:
                    if isinstance(w, dict):
                        fxs |= set(_as_list(w.get("fx")))
        used_fx |= fxs
    free = [p_["name"] for p_ in pals if p_["name"] not in used_pal] or [p_["name"] for p_ in pals if p_["name"] != (used_pal[0] if used_pal else None)]
    fresh_fx = [f for f in CHANNEL_HINTS[channel]["fx"] if f not in used_fx] or [f for f in CHANNEL_HINTS[channel]["fx"] if f != next(iter(used_fx), None)]
    return {"channel": channel, "palette": free[0], "palette_options": free, "fx": fresh_fx[:2], "avoid_palettes": used_pal, "avoid_fx": sorted(used_fx)}


HEX = re.compile(r"^#[0-9a-fA-F]{3,8}$")
FILTER_RE = r"^(?:(?:brightness|contrast|saturate|grayscale|sepia|hue-rotate|blur)\([\d.\s%a-z]*\)\s*)+$"
SRC_BAD = re.compile(r"[\"'<>()\\\s]")
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
TNAME = re.compile(r"^t\d+$")


class KitError(ValueError):
    pass


def esc(text) -> str:
    return _html.escape(str(text), quote=True)


def color(value, default: str) -> str:
    value = default if value in (None, "") else str(value)
    if not HEX.match(value):
        raise KitError(f"màu không hợp lệ {value!r} (dùng #rgb hoặc #rrggbb)")
    return value


def num(value, default: float, lo: float, hi: float, what: str) -> float:
    value = default if value is None else value
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not (lo <= value <= hi):
        raise KitError(f"{what} phải là số trong [{lo}, {hi}], nhận {value!r}")
    return float(value)


# ---------------------------------------------------------------------------------------------------------------
# Hình vẽ tay (data-URI SVG): vệt cọ, nét gạch, kết cấu đá
# ---------------------------------------------------------------------------------------------------------------
def _svg_uri(svg: str) -> str:
    return "url(\"data:image/svg+xml," + quote(svg, safe="/:=,;") + "\")"


def _rng(seed: int):
    import random
    return random.Random(seed)


def _ribbon(pts, widths, jit=0.0, rnd=None) -> str:
    """Đường viền khép kín của một nét có độ dày thay đổi dọc đường tâm `pts` (mép xơ nhẹ nếu jit > 0)."""
    n = len(pts)
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        x0, y0 = pts[max(i - 1, 0)]
        x1, y1 = pts[min(i + 1, n - 1)]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        w = widths[i] / 2
        jl = rnd.uniform(-jit, jit) if (rnd and jit) else 0.0
        jr = rnd.uniform(-jit, jit) if (rnd and jit) else 0.0
        left.append((x + nx * (w + jl), y + ny * (w + jl)))
        right.append((x - nx * (w + jr), y - ny * (w + jr)))
    poly = left + right[::-1]
    return "M" + " L".join(f"{a:.1f} {b:.1f}" for a, b in poly) + " Z"


def brush_stroke(pts, wmax, fill, seed, tail=True, dry=True, extra_layer=True) -> str:
    """Nét cọ tất định theo seed: đầu đậm, đuôi thuôn, mép xơ, lớp thứ hai lệch, vệt khô và vài sợi lông ở đuôi."""
    r = _rng(seed)
    n = len(pts)
    base = [wmax * (1 - 0.72 * (i / max(n - 1, 1)) ** 1.25) * r.uniform(0.9, 1.08) for i in range(n)]
    out = [f'<path d="{_ribbon(pts, base, wmax * 0.06, r)}" fill="{fill}"/>']
    if extra_layer:
        off = [(x + wmax * 0.05, y + wmax * 0.2) for x, y in pts]
        out.append(f'<path d="{_ribbon(off, [w * 0.62 for w in base], wmax * 0.05, r)}" fill="{fill}" opacity=".78"/>')
    if dry:
        for k in range(3):
            sub = [(x, y + (k - 1) * wmax * 0.2) for x, y in pts[int(n * 0.08): int(n * (0.62 + 0.12 * k)) + 1]]
            if len(sub) > 2:
                out.append(f'<path d="{_ribbon(sub, [wmax * 0.045] * len(sub))}" fill="#000" opacity=".16"/>')
    if tail:
        xe, ye = pts[-1]
        x0, y0 = pts[-3]
        dx, dy = xe - x0, ye - y0
        ln = math.hypot(dx, dy) or 1.0
        dx, dy = dx / ln, dy / ln
        for k in range(3):
            o = (k - 1) * wmax * 0.16
            seg = [(xe + dx * t * wmax * 1.3 - dy * o, ye + dy * t * wmax * 1.3 + dx * o) for t in (0, 0.4, 0.8, 1.0)]
            out.append(f'<path d="{_ribbon(seg, [wmax * 0.16, wmax * 0.12, wmax * 0.07, 0.5])}" fill="{fill}" opacity=".85"/>')
    return "".join(out)


def underline_uri(fill: str, seed: int = 3) -> str:
    pts = [(8 + 384 * t / 20, 34 + 7 * math.sin(t / 20 * 5.0) - 9 * t / 20) for t in range(21)]
    return _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 64" preserveAspectRatio="none">'
                    + brush_stroke(pts, 25, fill, seed) + "</svg>")


def brush_box_uri(fill: str, seed: int = 5) -> str:
    """Vệt cọ rộng: 6 nét ngang chồng nhau, đầu cuối so le, kiểu quét một mảng sơn."""
    r = _rng(seed)
    out = []
    for k in range(7):
        y = 12 + k * 15.5
        x0, x1 = r.uniform(4, 26), r.uniform(372, 396)
        pts = [(x0 + (x1 - x0) * t / 14, y + r.uniform(-2.5, 2.5)) for t in range(15)]
        out.append(f'<path d="{_ribbon(pts, [r.uniform(21, 27) * (0.55 if t in (0, 14) else 1) for t in range(15)], 1.6, r)}" '
                   f'fill="{fill}" opacity="{r.uniform(.9, 1):.2f}"/>')
    for k in range(5):
        y = 20 + k * 20
        out.append(f'<path d="M{r.uniform(20, 80):.0f} {y} L{r.uniform(260, 380):.0f} {y + r.uniform(-3, 3):.0f}" stroke="#000" stroke-opacity=".13" '
                   f'stroke-width="2.2" fill="none"/>')
    return _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 124" preserveAspectRatio="none">' + "".join(out) + "</svg>")


def stone_uri() -> str:
    return _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" width="260" height="260"><filter id="n"><feTurbulence type="fractalNoise" '
                    'baseFrequency=".9" numOctaves="3" seed="7"/><feColorMatrix type="saturate" values="0"/></filter>'
                    '<rect width="260" height="260" filter="url(#n)" opacity=".55"/></svg>')


MARKER_CLIP = ("polygon(0% 8%,2.5% 0%,50% 3%,97.5% 1%,100% 13%,97.5% 30%,100% 47%,98% 66%,100% 83%,97% 100%,50% 97%,3% 100%,"
               "0% 84%,2.5% 65%,0% 46%,2% 27%)")
PAPER_CLIPS = ["polygon(0 6%,5% 0,40% 4%,100% 0,98% 40%,100% 100%,60% 96%,0 100%,3% 50%)",
               "polygon(2% 0,100% 5%,97% 55%,100% 96%,45% 100%,0 94%,4% 45%)",
               "polygon(0 0,58% 5%,100% 0,100% 100%,40% 95%,0 100%,4% 52%)"]


# ---------------------------------------------------------------------------------------------------------------
# Đo khung: ước chiều rộng + khung sau transform
# ---------------------------------------------------------------------------------------------------------------
def est_width(text: str, size: float, font: str) -> float:
    return len(text) * FONTS[font]["em"] * 1.06 * size


def _mat_slant(rotate: float, skew: float):
    r, k = math.radians(rotate), math.tan(math.radians(skew))
    cr, sr = math.cos(r), math.sin(r)
    # CSS `rotate(r) skewX(s)`: điểm co (skew) trước, xoay sau
    return lambda x, y: (cr * (x + k * y) - sr * y, sr * (x + k * y) + cr * y)


def _mat_persp(p: float, ry: float, rx: float):
    cy, sy = math.cos(math.radians(ry)), math.sin(math.radians(ry))
    cx, sx = math.cos(math.radians(rx)), math.sin(math.radians(rx))

    def f(x, y):
        y1, z1 = y * cx, y * sx                       # rotateX trước
        x2, z2 = x * cy + z1 * sy, -x * sy + z1 * cy  # rồi rotateY
        w = 1 - z2 / p                                # perspective(p)
        if w <= 0.05:
            raise KitError("phối cảnh quá gắt (chữ bị kéo ra vô hạn): giảm góc hoặc tăng perspective")
        return x2 / w, y1 / w
    return f


def transformed_box(rect, origin, fn):
    ox, oy = origin
    xs, ys = [], []
    for x, y in ((rect[0], rect[1]), (rect[2], rect[1]), (rect[2], rect[3]), (rect[0], rect[3])):
        tx, ty = fn(x - ox, y - oy)
        xs.append(tx + ox)
        ys.append(ty + oy)
    return min(xs), min(ys), max(xs), max(ys)


def stacked_mark(text: str) -> bool:
    """Có chữ mang hai dấu chồng phía trên (Ổ Ố Ấ Ễ Ẳ...): dấu trên cùng nhô khỏi băng/hộp cỡ thường."""
    up = {"\u0301", "\u0300", "\u0309", "\u0303"}
    return any(set(d) & up and set(d) & {"\u0302", "\u0306"} for d in (unicodedata.normalize("NFD", c) for c in unicodedata.normalize("NFC", text)))


def _as_list(v) -> list:
    if v in (None, ""):
        return []
    return list(v) if isinstance(v, (list, tuple)) else [v]


def _norm_lines(spec: dict) -> list[dict]:
    lines = spec.get("lines")
    if not isinstance(lines, list) or not lines:
        raise KitError("thiếu `lines` (danh sách dòng chữ)")
    out = []
    for li, ln in enumerate(lines):
        if isinstance(ln, str):
            ln = {"text": ln}
        words_in = ln.get("words")
        if words_in is None:
            words_in = str(ln.get("text", "")).split()
        words = []
        for w in words_in:
            w = {"t": w} if isinstance(w, str) else dict(w)
            if not str(w.get("t", "")).strip():
                raise KitError(f"dòng {li + 1}: từ rỗng")
            w["fx"] = _as_list(w.get("fx")) + _as_list(ln.get("fx"))
            words.append(w)
        if not words:
            raise KitError(f"dòng {li + 1} không có chữ")
        out.append({"size": num(ln.get("size"), 150, 20, 500, f"dòng {li + 1}.size"), "color": ln.get("color"),
                    "font": ln.get("font"), "words": words})
    return out


def _check_fx(names) -> None:
    for n in names:
        if n not in EFFECTS:
            raise KitError(f"hiệu ứng lạ {n!r}; có: {', '.join(EFFECTS)}")


def word_font(line_font, w, fx_all, idx) -> str:
    if w.get("font"):
        f = w["font"]
    elif "news_cut" in w["fx"]:
        f = NEWS_FONTS[(idx * 2 + 1) % len(NEWS_FONTS)]
    elif line_font:
        f = line_font
    else:
        f = next((EFFECTS[n]["font"] for n in fx_all if EFFECTS[n]["font"] in FONTS), "bevn")
    if f not in FONTS:
        raise KitError(f"font lạ {f!r}; có: {', '.join(FONTS)}")
    return f


def build_full(spec: dict) -> tuple[str, list[str], list[str]]:
    """Trả (html, vấn đề từ chối, cảnh báo). Có vấn đề tức là kit từ chối ghi (chữ tràn, nhỏ, đè badge, ...). Lỗi mô tả ném KitError.
    Có block.box thì kit tự phóng cỡ chữ vào vùng đó và tự thu nhỏ từng bước nếu sau xoay/phối cảnh còn tràn."""
    shrink = 1.0
    while True:
        page, problems, warns = _build(spec, shrink)
        geometry = [x for x in problems if "tràn" in x or "badge" in x]
        if not geometry or not (spec.get("block") or {}).get("box") or shrink < 0.45:
            return page, problems, warns
        shrink *= 0.95


def build(spec: dict) -> tuple[str, list[str]]:
    """Như build_full nhưng chỉ trả (html, vấn đề từ chối)."""
    page, problems, _ = build_full(spec)
    return page, problems


def _build(spec: dict, shrink: float = 1.0) -> tuple[str, list[str], list[str]]:
    problems: list[str] = []
    warns: list[str] = []
    channel = spec.get("channel")
    if channel is not None and channel not in CHANNEL_HINTS:
        raise KitError(f"kênh lạ {channel!r}: mim | ck | cl")
    pal = resolve_palette(channel, spec.get("palette"))
    bg = spec.get("bg") or {}
    blk = spec.get("block") or {}
    block_fx = _as_list(blk.get("fx"))
    _check_fx(block_fx)
    for n in block_fx:
        if n not in BLOCK_FX:
            raise KitError(f"{n} gắn vào từ/dòng, không phải block.fx (block.fx chỉ nhận slant, punch)")
    if len(block_fx) > 1:
        raise KitError("block.fx chỉ một hiệu ứng khối (slant hoặc punch)")
    lines = _norm_lines(spec)

    fx_union: list[str] = list(block_fx)
    for ln in lines:
        for w in ln["words"]:
            _check_fx(w["fx"])
            for n in w["fx"]:
                if n in BLOCK_FX:
                    raise KitError(f"{n} là hiệu ứng cả khối: đặt ở block.fx, không đặt ở từ/dòng")
                if n not in fx_union:
                    fx_union.append(n)
    if len(fx_union) > MAX_FX:
        raise KitError(f"{len(fx_union)} hiệu ứng ({', '.join(fx_union)}) > {MAX_FX}: bớt cho đỡ rối")
    word_count = sum(len(ln["words"]) for ln in lines)
    if word_count > MAX_WORDS:
        raise KitError(f"{word_count} từ > {MAX_WORDS}: rút còn 3-5 từ")

    tone = bg.get("tone") or pal["tone"]
    if tone not in ("dark", "light"):
        raise KitError("bg.tone: dark | light")
    ink = pal["ink"] if pal["tone"] == tone else ("#f4f1e8" if tone == "dark" else "#101114")
    accent, accent2 = color(blk.get("accent"), pal["accent"]), color(blk.get("accent2"), pal["accent2"])
    outline = blk.get("outline", channel == "ck" and tone == "dark")       # chữ trắng viền đậm (mặc định cho CK nền đậm)
    outline = color(None, "#111111") if outline is True else (color(outline, "#111111") if outline else None)
    pos = blk.get("pos", "left")
    if pos not in ("left", "right", "top"):
        raise KitError("block.pos phải là left, right hoặc top")
    margin_x = num(blk.get("x"), 80, SAFE, 900, "block.x")

    # ---- bố cục từng dòng ----
    def word_scale(w):
        if "size_jump" in w["fx"]:
            return num(w.get("scale"), 2.2, 1.3, 3.5, "words[].scale")
        return num(w.get("scale"), 1.0, 0.4, 3.5, "words[].scale")

    def measure(li, ln, size):
        total_w, lh_max = 0.0, 0.0
        parts = []
        for wi, w in enumerate(ln["words"]):
            font = word_font(ln["font"], w, fx_union, li * 7 + wi)
            scale = word_scale(w)
            ws = size * scale
            pad = 0.36 if any(n in BOX_FX for n in w["fx"]) else 0.0
            pad += 0.2 if "news_cut" in w["fx"] else 0.0
            if "brush_box" in w["fx"]:
                pad += 0.5                                   # vệt cọ tràn ra ngoài chữ
            total_w += est_width(str(w["t"]), ws, font) + pad * ws
            parts.append({"w": w, "font": font, "scale": scale, "size": ws})
            lh = FONTS[font]["lh"] * scale + (0.2 if "news_cut" in w["fx"] else 0.12 if any(n in BOX_FX for n in w["fx"]) else 0.0)
            lh_max = max(lh_max, lh)
        news = any("news_cut" in w["fx"] for w in ln["words"])
        total_w += (len(parts) - 1) * (0.07 if news else 0.26) * size
        return parts, total_w, size * lh_max

    gap = num(blk.get("gap"), 0, -60, 200, "block.gap")

    def dot_air(li):
        """Dấu nặng (NGỌ, VẬN, LỘC) thò xuống dưới dòng: dòng sau có băng/vệt/hộp thì chừa thêm chỗ, tính theo em của dòng này."""
        if li + 1 >= len(lines) or not any(n in BOX_FX for w in lines[li + 1]["words"] for n in w["fx"]):
            return 0.0
        # Từ kiểu news_cut đã có mảnh giấy riêng ôm dấu, không tính.
        return DOT_AIR * max((word_scale(w) for w in lines[li]["words"]
                              if "news_cut" not in w["fx"] and "\u0323" in unicodedata.normalize("NFD", str(w["t"]))), default=0.0)

    def tall_head(li):
        """Băng/vệt/hộp ôm dấu chồng cao hơn dòng thường: chừa phần nhô phía trên (em của dòng này) để không đè dòng trên, không tràn mép."""
        tall = [word_scale(w) for w in lines[li]["words"]
                if stacked_mark(str(w["t"])) and any(n in TALL_FX for n in w["fx"])]
        return TALL_HEAD * max(tall, default=0.0)
    box = blk.get("box")
    sizes = [ln["size"] for ln in lines]
    if box is not None:
        if not (isinstance(box, list) and len(box) == 4):
            raise KitError("block.box dạng [x%, y%, w%, h%]")
        bx, by, bw, bh = (num(v, 0, 0, 100, "block.box") * (W if i % 2 == 0 else H) / 100 for i, v in enumerate(box))
        grow = num(blk.get("grow"), 2.2, 1.0, 4.0, "block.grow")
        ratios = []
        for li, ln in enumerate(lines):
            _, w1, h1 = measure(li, ln, 1.0)
            ratios.append((w1, h1 + dot_air(li) + tall_head(li)))
        # mỗi dòng phóng tới bề ngang của vùng (dòng ngắn to hơn dòng dài), không quá `grow` lần cỡ gốc
        sizes = [min(bw / r[0], lines[i]["size"] * grow) for i, r in enumerate(ratios)]
        total = sum(sizes[i] * ratios[i][1] for i in range(len(sizes))) + gap * (len(sizes) - 1)
        if total > bh:
            sizes = [z * (bh - gap * (len(sizes) - 1)) / max(1.0, total - gap * (len(sizes) - 1)) for z in sizes]
        sizes = [z * shrink for z in sizes]
        margin_x = bx if pos != "right" else W - (bx + bw)
    layout = []
    for li, ln in enumerate(lines):
        size = sizes[li]
        parts, total_w, h = measure(li, ln, size)
        for p_ in parts:
            if p_["size"] < MIN_PX:
                problems.append(f"chữ {p_['w']['t']!r} chỉ {p_['size']:.0f}px < {MIN_PX}px (44px ở khung 1280)")
        layout.append({"parts": parts, "size": size, "w": total_w, "h": h, "ln": ln, "font": parts[0]["font"], "air": size * dot_air(li), "head": size * tall_head(li)})

    total_h = sum(r["head"] + r["h"] + r["air"] for r in layout) + gap * (len(layout) - 1)
    valign = blk.get("valign", "middle")
    if blk.get("y") is not None:
        y0 = num(blk.get("y"), 0, 0, H, "block.y")
    elif box is not None:
        y0 = by if valign == "top" else (by + bh - total_h if valign == "bottom" else by + (bh - total_h) / 2)
    elif valign == "top" or pos == "top":
        y0 = 70.0
    elif valign == "bottom":
        y0 = H - 90 - total_h
    else:
        y0 = (H - total_h) / 2
    y0 += num(blk.get("dy"), 0, -500, 500, "block.dy")
    y = y0
    for r in layout:
        if pos == "left":
            r["x0"], r["x1"] = margin_x, margin_x + r["w"]
        elif pos == "right":
            r["x0"], r["x1"] = W - margin_x - r["w"], W - margin_x
        else:
            r["x0"], r["x1"] = W / 2 - r["w"] / 2, W / 2 + r["w"] / 2
        r["y"] = y + r["head"]
        y += r["head"] + r["h"] + r["air"] + gap

    # ---- biến đổi cả khối ----
    rect_all = (min(r["x0"] for r in layout), min(r["y"] - r["head"] for r in layout), max(r["x1"] for r in layout),
                max(r["y"] + r["h"] for r in layout))
    origin = ((rect_all[0] + rect_all[2]) / 2, (rect_all[1] + rect_all[3]) / 2)
    css_tf, fn, extra = "", None, 0.0
    if "slant" in block_fx:
        skew, rot = num(blk.get("skew"), -12, -35, 35, "block.skew"), num(blk.get("rotate"), -4, -25, 25, "block.rotate")
        css_tf = f"rotate({rot:g}deg) skewX({skew:g}deg)"
        fn = _mat_slant(rot, skew)
    elif "punch" in block_fx:
        ry, rx = num(blk.get("ry"), 14, -40, 40, "block.ry"), num(blk.get("rx"), 4, -25, 25, "block.rx")
        rot = num(blk.get("rotate"), -5, -25, 25, "block.rotate")
        persp = num(blk.get("perspective"), 1400, 500, 5000, "block.perspective")
        css_tf = f"rotate({rot:g}deg) perspective({persp:g}px) rotateY({ry:g}deg) rotateX({rx:g}deg)"
        f3, fr = _mat_persp(persp, ry, rx), _mat_slant(rot, 0)
        fn = lambda x, y: fr(*f3(x, y))                    # noqa: E731  (xoay phẳng sau phối cảnh)
        extra = max(r["size"] for r in layout) * 0.15      # độ dày khối 3D đổ ra
    depth = int(max(8, round(max(r["size"] for r in layout) * 0.11))) if "punch" in block_fx else 0

    if box is not None and fn is not None:
        # Có vùng chữ: sau xoay/phối cảnh nếu cả khối lệch ra ngoài khung an toàn thì tịnh tiến nó vào (không co cỡ chữ vội).
        for _ in range(3):
            ub = [transformed_box((r["x0"], r["y"] - r["head"], r["x1"] + extra, r["y"] + r["h"] + extra), origin, fn) for r in layout]
            ux0, uy0, ux1, uy1 = min(b[0] for b in ub), min(b[1] for b in ub), max(b[2] for b in ub), max(b[3] for b in ub)
            dx = max(0.0, SAFE - ux0) - max(0.0, ux1 - (W - SAFE))
            dy = max(0.0, SAFE - uy0) - max(0.0, uy1 - (H - SAFE))
            if abs(dx) < 1 and abs(dy) < 1:
                break
            for r in layout:
                r["x0"] += dx
                r["x1"] += dx
                r["y"] += dy
            origin = (origin[0] + dx, origin[1] + dy)
            rect_all = (rect_all[0] + dx, rect_all[1] + dy, rect_all[2] + dx, rect_all[3] + dy)

    for i, r in enumerate(layout):
        rect = (r["x0"], r["y"] - r["head"], r["x1"] + extra, r["y"] + r["h"] + extra)
        r["box"] = transformed_box(rect, origin, fn) if fn else rect
        x0, ya, x1, yb = r["box"]
        label = " ".join(str(p["w"]["t"]) for p in r["parts"])
        if x0 < SAFE or ya < SAFE or x1 > W - SAFE or yb > H - SAFE:
            problems.append(f"dòng {i + 1} {label!r} tràn khung an toàn {SAFE}px sau biến đổi "
                            f"(x {x0:.0f}-{x1:.0f}, y {ya:.0f}-{yb:.0f}): giảm cỡ, bớt chữ hoặc dời khối")
        if x1 > BADGE[0] and yb > BADGE[1]:
            problems.append(f"dòng {i + 1} {label!r} đè vùng badge thời lượng góc dưới-phải")
        for ai, av in enumerate(spec.get("avoid") or []):
            if not (isinstance(av, list) and len(av) == 4):
                raise KitError("avoid dạng [[x%, y%, w%, h%], ...]")
            ax, ay, aw, ah = (num(v, 0, 0, 100, "avoid") * (W if k % 2 == 0 else H) / 100 for k, v in enumerate(av))
            if x0 < ax + aw and x1 > ax and ya < ay + ah and yb > ay:
                warns.append(f"CẢNH BÁO dòng {i + 1} {label!r} đè vùng cần chừa #{ai + 1} (mặt/chủ thể)")

    # ---- HTML ----
    gf = []
    for f in sorted({p["font"] for r in layout for p in r["parts"]}):
        if FONTS[f]["gf"] not in gf:
            gf.append(FONTS[f]["gf"])
    link = "https://fonts.googleapis.com/css2?" + "&".join(f"family={g}" for g in gf) + "&display=swap"

    css = [
        "*{margin:0;padding:0;box-sizing:border-box}",
        f"html,body{{width:{W}px;height:{H}px;overflow:hidden;background:{color(bg.get('base'), pal['base'] if pal['tone'] == tone else ('#101114' if tone == 'dark' else '#f3f1ea'))}}}",
        f"#root{{position:relative;width:{W}px;height:{H}px;overflow:hidden;font-family:'Be Vietnam Pro',sans-serif;color:{ink}}}",
        ".abs{position:absolute}",
        ".kl{position:absolute;white-space:nowrap;isolation:isolate}",
        ".w{display:inline-block;position:relative;vertical-align:baseline}",
        ".sp{display:inline-block;width:.26em}.sp.sm{width:.07em}",
    ]
    if tone == "dark":
        css.append(".kl{text-shadow:0 .05em .22em rgba(0,0,0,.55)}")
    css.append(f".fx-marker{{color:#111!important;text-shadow:none;margin:0 .12em}}.fx-marker::before{{content:'';position:absolute;z-index:-1;"
               f"left:-.16em;right:-.16em;top:-.13em;bottom:-.06em;background:{accent};clip-path:{MARKER_CLIP};transform:rotate(-1.4deg)}}")
    css.append(f".fx-brush_box{{color:#fff!important;text-shadow:none;margin:0 .14em;padding:0 .04em}}.fx-brush_box::before{{content:'';position:absolute;z-index:-1;"
               f"left:-.5em;right:-.5em;top:-.12em;bottom:-.16em;background:{brush_box_uri(accent2)} 0 0/100% 100% no-repeat;transform:rotate(-3.5deg)}}")
    css.append(".fx-marker.tall::before{top:-.32em}.fx-brush_box.tall::before{top:-.3em}.fx-tag_box.tall{padding-top:.2em;margin-top:-.2em}")   # ôm trọn Ổ Ố Ấ
    css.append(f".fx-underline{{line-height:1.1}}.fx-underline::after{{content:'';position:absolute;z-index:-1;left:-.06em;right:-.1em;bottom:-.1em;height:.34em;"
               f"background:{underline_uri(accent2)} 0 0/100% 100% no-repeat;transform:rotate(-1deg)}}")
    css.append(f".fx-tag_box{{color:#111!important;text-shadow:none;background:{accent};padding:0 .16em;margin:0 .06em;border-radius:.07em;"
               f"box-shadow:.07em .07em 0 #000;transform:rotate(-2.2deg)}}")
    css.append(".fx-metal{padding-top:.24em;margin-top:-.24em;color:transparent!important;background:linear-gradient(180deg,#ffffff 0%,#dfe4ea 30%,#8a939e 48%,#f4f7fa 52%,#aab2bc 78%,#69727d 100%);"
               "-webkit-background-clip:text;background-clip:text;text-shadow:none;filter:drop-shadow(.025em 0 0 #14181e) drop-shadow(-.025em 0 0 #14181e) "
               "drop-shadow(0 .025em 0 #14181e) drop-shadow(0 -.025em 0 #14181e) drop-shadow(.045em 0 0 #07090c) drop-shadow(-.045em 0 0 #07090c) drop-shadow(0 .045em 0 #07090c) drop-shadow(0 -.045em 0 #07090c) drop-shadow(0 0 .05em rgba(255,255,255,.55)) drop-shadow(0 .08em .07em rgba(0,0,0,.8))}")
    css.append(f".fx-stone{{padding-top:.24em;margin-top:-.24em;color:transparent!important;background:{stone_uri()},linear-gradient(180deg,#fff6dc 0%,#d9ccab 45%,#a69a7c 100%);"
               "background-blend-mode:multiply,normal;-webkit-background-clip:text;background-clip:text;text-shadow:none;"
               "filter:drop-shadow(-.018em -.018em 0 #fff3d6) drop-shadow(.03em .04em 0 #2a2218) drop-shadow(.05em 0 0 #0d0a06) drop-shadow(-.05em 0 0 #0d0a06) drop-shadow(0 .05em 0 #0d0a06) drop-shadow(0 -.05em 0 #0d0a06) drop-shadow(0 0 .05em rgba(255,240,200,.5)) drop-shadow(0 .09em .07em rgba(0,0,0,.8))}")
    css.append(".fx-news_cut{padding:.12em .15em .03em;margin:.02em .05em;box-shadow:0 .05em .12em rgba(0,0,0,.55);text-shadow:none}")
    if depth:
        steps = []
        for d in range(1, depth + 1):
            t = d / depth
            steps.append(f"{d}px {d}px 0 rgb({int(210 - 120 * t)},{int(24 - 18 * t)},{int(30 - 22 * t)})")
        steps.append(f"{depth + 6}px {depth + 10}px 26px rgba(0,0,0,.65)")
        css.append(f".punch{{text-shadow:{','.join(steps)}!important;-webkit-text-stroke:{max(6, depth // 2)}px #0d0d0d;paint-order:stroke fill;filter:drop-shadow(0 0 {max(3, depth // 4)}px rgba(255,255,255,.7))}}")

    body = []
    bg_src = bg.get("src")
    if bg_src:
        if SRC_BAD.search(str(bg_src)):
            raise KitError("bg.src có ký tự không an toàn (khoảng trắng, nháy, ngoặc, <, >, \\)")
        bx, by, bw, bh = (num(v, 0, 0, 100, "bg.box") for v in (bg.get("box") or [0, 0, 100, 100]))
        zoom = num(bg.get("scale", bg.get("zoom")), 1.0, 0.5, 3.0, "bg.scale")
        fade_css = ""
        if bg.get("fade_left") is not None:                  # mép trái ảnh mờ dần vào màu nền (khi dời ảnh sang phải chừa chỗ cho chữ)
            fl = num(bg.get("fade_left"), 0, 1, 60, "bg.fade_left")
            fade_css = f";-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 {fl:g}%);mask-image:linear-gradient(90deg,transparent 0,#000 {fl:g}%)"
        off = bg.get("offset") or [0, 0]
        if not (isinstance(off, list) and len(off) == 2):
            raise KitError("bg.offset dạng [dx%, dy%]")
        ox, oy = (num(v, 0, -80, 80, "bg.offset") for v in off)
        ppos = str(bg.get("pos", "50% 50%"))
        if not re.match(r"^\d{1,3}%\s+\d{1,3}%$", ppos):
            raise KitError("bg.pos dạng '50% 40%'")
        flt = str(bg.get("filter", "contrast(1.05) saturate(1.1)"))
        if not re.match(FILTER_RE, flt.strip() + " "):
            raise KitError("bg.filter chỉ nhận dạng 'brightness(.9) contrast(1.1)'")
        body.append(f'<div class="abs" style="left:{bx:g}%;top:{by:g}%;width:{bw:g}%;height:{bh:g}%;overflow:hidden">'
                    f'<img class="abs" src="{esc(bg_src)}" style="left:0;top:0;width:100%;height:100%;object-fit:cover;object-position:{ppos};'
                    f'transform:translate({ox:g}%,{oy:g}%) scale({zoom:g});transform-origin:{ppos};filter:{flt}{fade_css}"/></div>')
    scrim = bg.get("scrim", "none")
    s_op = num(bg.get("scrim_opacity"), 0.6, 0, 1, "bg.scrim_opacity")
    if scrim not in ("left", "right", "bottom", "top", "none"):
        raise KitError("bg.scrim: left|right|bottom|top|none")
    if scrim != "none":
        c0 = "0,0,0" if tone == "dark" else "255,255,255"
        ang = {"left": "90deg", "right": "270deg", "bottom": "0deg", "top": "180deg"}[scrim]
        body.append(f'<div class="abs" style="inset:0;background:linear-gradient({ang},rgba({c0},{s_op:g}) 0%,rgba({c0},{s_op * .55:g}) 38%,rgba({c0},0) 70%)"></div>')

    # ---- dấu chỉ mắt (SVG, toạ độ % khung): nét cọ độ dày thay đổi, tất định theo seed ----
    svg = []
    for mi, m in enumerate(spec.get("marks") or []):
        kind = m.get("type")
        col = color(m.get("color"), accent2)
        sw = num(m.get("width"), 24, 8, 60, "marks[].width")     # 24 px ở khung 1920 = 16 px ở khung 1280
        seed = int(num(m.get("seed"), 11 + mi * 7, 0, 10 ** 6, "seed"))
        if kind == "circle":
            cx, cy = num(m.get("cx"), 50, 0, 100, "cx") * W / 100, num(m.get("cy"), 50, 0, 100, "cy") * H / 100
            rx, ry = num(m.get("rx"), 8, 1, 60, "rx") * W / 100, num(m.get("ry"), 12, 1, 60, "ry") * H / 100
            rr = _rng(seed)
            n = 72
            for layer, (shrink_r, wmul, op) in enumerate(((1.0, 1.0, 1.0), (0.955, 0.5, 0.8))):
                pts, wd = [], []
                for k in range(n + 1):
                    t = k / n
                    a = -2.3 + 2 * math.pi * 1.1 * t
                    j = shrink_r * (1 + 0.04 * math.sin(a * 3 + mi + layer) + 0.025 * math.sin(a * 5.3) + 0.07 * t)
                    pts.append((cx + rx * j * math.cos(a), cy + ry * j * math.sin(a)))
                    wd.append(sw * wmul * (1 - 0.68 * t ** 1.2) * rr.uniform(0.92, 1.06))
                svg.append(f'<path d="{_ribbon(pts, wd, sw * 0.04, rr)}" fill="{col}" opacity="{op}"/>')
        elif kind in ("arrow", "line"):
            p1, p2 = m.get("from"), m.get("to")
            if not (isinstance(p1, list) and isinstance(p2, list) and len(p1) == 2 and len(p2) == 2):
                raise KitError(f"dấu {kind} cần from [x, y] và to [x, y] (%)")
            x1, y1 = num(p1[0], 0, 0, 100, "from.x") * W / 100, num(p1[1], 0, 0, 100, "from.y") * H / 100
            x2, y2 = num(p2[0], 0, 0, 100, "to.x") * W / 100, num(p2[1], 0, 0, 100, "to.y") * H / 100
            bend = num(m.get("bend"), 0.25 if kind == "arrow" else 0.0, -1, 1, "bend")
            dx, dy = x2 - x1, y2 - y1
            cxp, cyp = (x1 + x2) / 2 - dy * bend * 0.5, (y1 + y2) / 2 + dx * bend * 0.5
            head = sw * 3.6 if kind == "arrow" else 0.0
            tl = math.hypot(x2 - cxp, y2 - cyp) or 1.0
            ux, uy = (x2 - cxp) / tl, (y2 - cyp) / tl            # hướng tiếp tuyến ở đầu mũi tên
            ex, ey = x2 - ux * head * 0.8, y2 - uy * head * 0.8   # thân dừng trong đầu mũi tên
            pts = []
            for k in range(31):
                t = k / 30
                pts.append(((1 - t) ** 2 * x1 + 2 * (1 - t) * t * cxp + t * t * ex, (1 - t) ** 2 * y1 + 2 * (1 - t) * t * cyp + t * t * ey))
            rr = _rng(seed)
            wd = [sw * (1 - 0.55 * (k / 30) ** 1.2) * rr.uniform(0.94, 1.05) for k in range(31)]
            if kind == "arrow":
                svg.append(f'<path d="{_ribbon(pts, wd, sw * 0.04, rr)}" fill="{col}"/>')
                px_, py_ = -uy, ux
                tri = [(x2, y2), (x2 - ux * head + px_ * head * 0.55, y2 - uy * head + py_ * head * 0.55),
                       (x2 - ux * head * 0.72, y2 - uy * head * 0.72), (x2 - ux * head - px_ * head * 0.55, y2 - uy * head - py_ * head * 0.55)]
                svg.append(f'<path d="M{" L".join(f"{a:.1f} {b:.1f}" for a, b in tri)} Z" fill="{col}" stroke="{col}" stroke-width="5" stroke-linejoin="round"/>')
            else:
                svg.append(brush_stroke(pts, sw, col, seed, tail=True, dry=True, extra_layer=False))
                svg.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{sw * 0.75:g}" fill="{col}"/>')
        else:
            raise KitError(f"dấu chỉ mắt lạ {kind!r}: circle | arrow | line")
    if svg:
        body.append(f'<svg class="abs" style="left:0;top:0;filter:drop-shadow(0 4px 7px rgba(0,0,0,.5))" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{"".join(svg)}</svg>')

    # ---- khối chữ ----
    line_html = []
    for li, r in enumerate(layout):
        ln = r["ln"]
        inner = []
        for wi, p in enumerate(r["parts"]):
            w, f = p["w"], FONTS[p["font"]]
            classes = ["w"] + [f"fx-{n}" for n in w["fx"]] + (["punch"] if depth else []) + (["tall"] if stacked_mark(str(w["t"])) and any(n in TALL_FX for n in w["fx"]) else [])
            col = color(w.get("color") or ln["color"], pal["accent3"] if "size_jump" in w["fx"] else ink)
            style = [f"font-family:{f['css']},sans-serif", f"font-weight:{f['weight']}", f"font-style:{f['style']}"]
            if p["scale"] != 1.0:
                style.append(f"font-size:{p['scale']:g}em")
            plain = not any(n in w["fx"] for n in ("metal", "stone", "marker", "brush_box", "tag_box", "news_cut"))
            if plain:
                style.append(f"color:{col}")
                if outline:
                    style.append(f"-webkit-text-stroke:.06em {outline};paint-order:stroke fill")
            elif "tag_box" in w["fx"] and (w.get("color") or ln["color"]):
                style.append(f"background:{col}")
            if "news_cut" in w["fx"]:
                paper = PAPER_LINES[li % len(PAPER_LINES)]          # cùng một dòng cùng một màu giấy: mắt đọc theo dòng
                style += [f"background:{paper}", f"color:{'#f1ead6' if paper in DARK_PAPER else '#111'}",
                          f"clip-path:{PAPER_CLIPS[(wi + li) % 3]}", f"transform:rotate({[-3, 2.2, -1.4, 3][(wi + li) % 4]}deg)"]
            inner.append(f'<span class="{" ".join(classes)}" style="{";".join(style)}">{esc(w["t"])}</span>')
        base_f = FONTS[r["font"]]
        if pos == "left":
            place = f"left:{r['x0']:.0f}px"
        elif pos == "right":
            place = f"right:{W - r['x1']:.0f}px;text-align:right"
        else:
            place = f"left:{W / 2:.0f}px;transform:translateX(-50%)"
        word_gap = '<span class="sp sm"></span>' if any("news_cut" in w["fx"] for w in ln["words"]) else "<span class=sp></span>"
        line_inner = word_gap.join(inner)
        lift = f"z-index:{len(layout) - li};" if r["air"] else ""     # chỉ nâng lớp khi dòng dưới có băng; nâng hết thì bóng chữ đá phủ dấu dòng dưới
        line_html.append(f'<div class="kl big" style="{place};{lift}top:{r["y"]:.0f}px;font-size:{r["size"]:g}px;line-height:{r["h"]:.0f}px;'
                         f'font-family:{base_f["css"]},sans-serif">{line_inner}</div>')
    tf = f"transform-origin:{origin[0]:.0f}px {origin[1]:.0f}px;transform:{css_tf};" if css_tf else ""
    halo = blk.get("halo")
    if halo:
        hc = color(halo.get("color"), "#000000")
        if len(hc) != 7:
            raise KitError("block.halo.color dạng #rrggbb")
        ho = num(halo.get("opacity"), 0.55, 0, 1, "block.halo.opacity")
        rgb = ",".join(str(int(hc[i:i + 2], 16)) for i in (1, 3, 5))
        hw, hh = (rect_all[2] - rect_all[0]) * 0.75 + 120, (rect_all[3] - rect_all[1]) * 0.75 + 120
        body.append(f'<div class="abs" style="left:{origin[0] - hw:.0f}px;top:{origin[1] - hh:.0f}px;width:{2 * hw:.0f}px;height:{2 * hh:.0f}px;'
                    f'background:radial-gradient(ellipse closest-side,rgba({rgb},{ho:g}) 0%,rgba({rgb},{ho * .65:g}) 55%,rgba({rgb},0) 100%)"></div>')
    body.append(f'<div class="abs" style="left:0;top:0;width:{W}px;height:{H}px;isolation:isolate;{tf}">{"".join(line_html)}</div>')

    fg = spec.get("fg")
    if fg:                                                  # chủ thể PNG trong suốt đè lên một phần chữ
        if SRC_BAD.search(str(fg.get("src", ""))) or not fg.get("src"):
            raise KitError("fg.src thiếu hoặc có ký tự không an toàn")
        fpos = str(fg.get("pos", "50% 100%"))
        if not re.match(r"^\d{1,3}%\s+\d{1,3}%$", fpos):
            raise KitError("fg.pos dạng '50% 100%'")
        fx_, fy_, fw_, fh_ = (num(v, 0, 0, 100, "fg.box") for v in (fg.get("box") or [0, 0, 100, 100]))
        fit = fg.get("fit", "contain")
        if fit not in ("contain", "cover"):
            raise KitError("fg.fit: contain | cover")
        extra_css = ""
        if fg.get("border"):                               # khung viền (ảnh chèn kiểu ảnh dán): fg.border = màu, fg.rotate = độ nghiêng
            extra_css += f"border:10px solid {color(fg['border'], '#ffffff')};box-shadow:0 12px 30px rgba(0,0,0,.6);"
        if fg.get("rotate") is not None:
            extra_css += f"transform:rotate({num(fg['rotate'], 0, -20, 20, 'fg.rotate'):g}deg);"
        if fg.get("filter"):
            ff = str(fg["filter"])
            if not re.match(FILTER_RE, ff.strip() + " "):
                raise KitError("fg.filter chỉ nhận dạng 'brightness(1.2) contrast(1.1)'")
            extra_css += f"filter:{ff};"
        body.append(f'<img class="abs" src="{esc(fg["src"])}" style="left:{fx_:g}%;top:{fy_:g}%;width:{fw_:g}%;height:{fh_:g}%;'
                    f'object-fit:{fit};object-position:{fpos};{extra_css}"/>')

    note = f"<!-- thumb_kit: fx={','.join(fx_union) or '-'}; kênh={channel or '-'}; bảng màu={pal['name']}; sinh bằng motion/long/thumb_kit.py, sửa mô tả JSON rồi sinh lại -->"
    page = (f'<!doctype html><html lang="vi"><head><meta charset="UTF-8" />\n<link href="{link}" rel="stylesheet" />\n'
            f'<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>\n<style>\n' + "\n".join(css) + "\n</style></head><body>\n"
            f'{note}\n<div id="root" data-composition-id="main" data-start="0" data-duration="0.2" data-width="{W}" data-height="{H}" data-fps="30">\n'
            + "\n".join(body) + '\n</div><script>window.__timelines={main:gsap.timeline({paused:true})};</script></body></html>\n')
    return page, problems, warns


# ---------------------------------------------------------------------------------------------------------------
def _lint(page: str) -> tuple[list[str], list[str]]:
    """Chạy lại lint HTML + lint feed của thumb.py (nạp trễ: thumb.py kéo theo build_long)."""
    sys.path[:0] = [str(HERE), str(HERE.parents[1] / "motion"), str(HERE.parents[1])]
    import thumb as T  # noqa: WPS433
    warns, errs = T.lint_html(page)
    fw, fe = T.lint_feed(page)
    msgs = [f"CẢNH BÁO {w}" for w in warns + fw] + [f"LỖI {e}" for e in errs + fe]
    return msgs, errs + fe


def write_thumb(spec: dict, topic: str, tname: str, overwrite: bool = False, dry_run: bool = False,
                allow_lint: bool = False, out_dir: Path | None = None, lint: bool = True) -> tuple[int, str, Path | None]:
    """Trả (mã thoát, thông báo, đường dẫn). Không ghi khi có vấn đề hình học, khi file đã có (không --overwrite) hay lint lỗi."""
    if not SLUG.match(topic):
        return 2, f"topic {topic!r} không hợp lệ (chữ thường, số, gạch ngang)", None
    if not TNAME.match(tname):
        return 2, f"tên phương án {tname!r} không hợp lệ (dạng t1, t2...)", None
    try:
        page, problems, warns = build_full(spec)
    except KitError as e:
        return 2, f"LỖI mô tả: {e}", None
    if problems:
        return 1, "KHÔNG GHI, chữ không đạt:\n  - " + "\n  - ".join(problems), None
    dest = (out_dir or THUMBS) / f"{topic}_{tname}.html"
    if dest.exists() and not overwrite:
        return 1, f"{dest.name} đã có: thêm --overwrite nếu muốn ghi đè", dest
    msg, errs = "\n".join(warns), []
    if lint:
        msgs, errs = _lint(page)
        msg = "\n".join(([msg] if msg else []) + [f"THUMB LINT: {m}" for m in msgs])
    if errs and not allow_lint:
        return 1, msg + "\nKHÔNG GHI: lint thumb.py báo lỗi (dùng --allow-thumb nếu cố ý)", dest
    if not dry_run:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page, encoding="utf-8", newline="\n")
    return 0, (msg + "\n" if msg else "") + f"{'(thử, không ghi) ' if dry_run else 'đã ghi '}{dest.name}", dest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sinh thumbnail HTML với bộ kiểu chữ từ file mô tả JSON.")
    ap.add_argument("spec", nargs="?", help="file mô tả .json")
    ap.add_argument("topic", nargs="?", help="topic (thư mục output/long/<topic>)")
    ap.add_argument("tname", nargs="?", help="phương án: t1, t2, ...")
    ap.add_argument("--overwrite", action="store_true", help="cho ghi đè file thumbs/<topic>_tN.html đã có")
    ap.add_argument("--dry-run", action="store_true", help="kiểm tra và lint nhưng không ghi")
    ap.add_argument("--allow-thumb", action="store_true", help="vẫn ghi dù lint thumb.py báo lỗi")
    ap.add_argument("--effects", action="store_true", help="liệt kê hiệu ứng")
    ap.add_argument("--hints", action="store_true", help="gợi ý theo kênh")
    ap.add_argument("--fonts", action="store_true", help="liệt kê font")
    ap.add_argument("--preset", choices=sorted(CHANNEL_HINTS), help="in preset của kênh: bảng màu xoay vòng + hiệu ứng gợi ý")
    ap.add_argument("--suggest", choices=sorted(CHANNEL_HINTS), help="gợi ý bảng màu + hiệu ứng khác 3 thumbnail gần nhất (chỉ in)")
    ap.add_argument("--history", nargs="*", default=[], help="các mô tả JSON đã dùng gần đây (cho --suggest)")
    ap.add_argument("--history-dir", help="thư mục chứa mô tả JSON đã dùng; lấy 3 file mới nhất theo giờ sửa")
    a = ap.parse_args(argv)
    if a.effects:
        for k, v in EFFECTS.items():
            print(f"{k:10s} {'[khối] ' if v.get('block') else ''}{v['doc']}")
        return 0
    if a.hints:
        for k, v in CHANNEL_HINTS.items():
            print(f"{k}: {v['mood']}; hiệu ứng gợi ý {', '.join(v['fx'])}; bảng màu {', '.join(p_['name'] for p_ in v['palettes'])}")
        return 0
    if a.preset:
        h = CHANNEL_HINTS[a.preset]
        print(f"{a.preset}: {h['mood']}\n  hiệu ứng gợi ý: {', '.join(h['fx'])}; dấu chỉ mắt: {', '.join(h['marks'])}")
        for i, p_ in enumerate(h["palettes"]):
            print(f"  [{i}] {p_['name']:12s} nền {p_['base']} ({p_['tone']}) chữ {p_['ink']} nhấn {p_['accent']} / {p_['accent2']} / {p_['accent3']}")
        print('  dùng trong JSON: "channel": "%s", "palette": "<tên|số>"; ghi đè bằng bg.base, bg.tone, block.accent, block.accent2' % a.preset)
        return 0
    if a.suggest:
        files = [Path(x) for x in a.history]
        if a.history_dir:
            files += sorted(Path(a.history_dir).glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
        files = sorted({f for f in files if f.is_file()}, key=lambda f: f.stat().st_mtime, reverse=True)[:3]
        hist = []
        for f in files:
            try:
                hist.append(json.loads(f.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        g = suggest(a.suggest, hist)
        print(f"gợi ý cho {a.suggest} (đã đọc {len(hist)} mô tả gần nhất): bảng màu {g['palette']} (còn: {', '.join(g['palette_options'])}); "
              f"hiệu ứng {', '.join(g['fx']) or '-'}; tránh bảng {', '.join(g['avoid_palettes']) or '-'}, tránh hiệu ứng {', '.join(g['avoid_fx']) or '-'}")
        return 0
    if a.fonts:
        for k, v in FONTS.items():
            print(f"{k:9s} {v['css']} {v['weight']} {v['style']}")
        return 0
    if not (a.spec and a.topic and a.tname):
        ap.error("cần spec.json topic tN")
    try:
        spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"không đọc được mô tả: {e}")
        return 2
    code, msg, _ = write_thumb(spec, a.topic, a.tname, overwrite=a.overwrite, dry_run=a.dry_run, allow_lint=a.allow_thumb)
    print(msg)
    return code


if __name__ == "__main__":
    try:
        sys.path.insert(0, str(HERE.parents[1]))
        from factory.console import utf8_console
        utf8_console()
    except Exception:  # noqa: BLE001
        pass
    raise SystemExit(main())

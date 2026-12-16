"""Dựng HTML HyperFrames cho Short v2: cảnh ảnh/clip có chuyển động rõ, cắt/whip, phụ đề 1–3 từ, nhãn pill, thẻ hỏi A/B,
lớp vẽ đè (vòng đỏ, gạch, mũi tên, sticker — nét SVG kẻ ra bằng stroke-dashoffset trên cùng timeline).

Hiện/ẩn mọi phần tử theo thời gian do HyperFrames lo (`class="clip"` + data-start/data-duration) — GSAP chỉ lo
chuyển động, nên tua khung nào cũng ra cùng hình (tất định). Cảnh 1 và phụ đề 1 có data-start=0: hình + câu mở ở khung 0.
"""
from __future__ import annotations

import html as _html
import json
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps

from . import captions as C
from .spec import ARROW_HEAD_PX, CIRCLE_PAD, LINE_BOW, STICKER_PX, STICKER_TILT_DEG, STROKE_PX

W, H = C.W, C.H
WHIP_S = 0.2
PREP = {  # khung ảnh chuẩn bị (px hiển thị) theo chuyển động
    "push_in": (W, H), "pull_out": (W, H), "punch_in": (W, H),
    "pan_left": (round(W * 1.5), H), "pan_right": (round(W * 1.5), H),
    "tilt_up": (W, round(H * 1.3)), "tilt_down": (W, round(H * 1.3)),
}
OVERSAMPLE = 1.25   # ảnh lưu lớn hơn khung hiển thị để phóng 1,24 lần vẫn nét
INK = "#ff2b2b"     # đỏ bút dạ của lớp vẽ
STROKE = STROKE_PX
DASH_HIDE = 102     # dashoffset lúc chưa kẻ: dash 101 + gap 102 > pathLength 100 -> không lộ chấm đầu nét (linecap round)
DRAW_S = {"circle": 0.45, "strike": 0.24, "arrow": 0.32}
STICKER_TONE = {"red": ("#e8231f", "#fff"), "yellow": ("#ffd21f", "#1b130a"), "green": ("#2fbf71", "#fff")}
OVERLAY_TRACK0 = 8


def esc(s: str) -> str:
    return _html.escape(s, quote=True)


def prepare_image(src: Path, dst: Path, motion: str, focus=(0.5, 0.45)) -> tuple[int, int]:
    """Cắt phủ (cover) ảnh về khung của chuyển động, quanh điểm `focus`; lưu JPEG. Trả (rộng, cao) hiển thị."""
    bw, bh = PREP[motion]
    tw, th = round(bw * OVERSAMPLE), round(bh * OVERSAMPLE)
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    scale = max(tw / im.width, th / im.height)
    im = im.resize((max(tw, round(im.width * scale)), max(th, round(im.height * scale))), Image.LANCZOS)
    fx, fy = focus
    left = min(max(0, round(im.width * fx - tw / 2)), im.width - tw)
    top = min(max(0, round(im.height * fy - th / 2)), im.height - th)
    im = im.crop((left, top, left + tw, top + th))
    im = ImageEnhance.Contrast(im).enhance(1.04)
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, "JPEG", quality=86)
    return bw, bh


CLIP_MAX_SLOW = 1.5   # clip ngắn hơn thời gian chiếu: làm chậm đều tối đa chừng này, phần còn thiếu giữ khung cuối


def clip_filter(seconds: float, *, start: float = 0.0, slow: float = 1.0) -> str:
    """Bộ lọc ffmpeg cho một khung clip: làm chậm đều `slow` lần (nội suy blend cho mượt), phủ 1080x1920 30 fps,
    giữ khung cuối nếu clip hết sớm, rồi lấy đoạn [start, start + seconds + 0,4] của dòng thời gian đã làm chậm."""
    vf = ""
    if slow > 1.001:
        vf += f"setpts={slow:.4f}*(PTS-STARTPTS),minterpolate=fps=30:mi_mode=blend,"
    span = seconds + 0.4
    vf += (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,"
           f"tpad=stop_mode=clone:stop_duration={start + span:.2f},"
           f"trim=start={start:.3f}:duration={span:.2f},setpts=PTS-STARTPTS")
    return vf


def prepare_clip(src: Path, dst: Path, seconds: float, *, start: float = 0.0, slow: float = 1.0) -> None:
    """Clip mp4 -> 1080x1920 phủ khung, không tiếng, đủ độ dài cảnh. `start` = giây vào clip (khung reframe nối tiếp
    khung trước của cùng clip, không phát lại từ đầu); `slow` = hệ số làm chậm (xem clip_plan)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-an",
                    "-vf", clip_filter(seconds, start=start, slow=slow),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(dst)], check=True)


def media_seconds(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def clip_plan(scenes: list[dict], duration: float, src_seconds: dict[str, float]) -> dict[int, dict]:
    """Với mỗi cảnh clip j: {"start", "slow", "k"}. Các khung reframe của cùng một cảnh spec (cùng src_index) phát
    NỐI TIẾP một clip (start = giây đã chiếu từ khung đầu), clip ngắn hơn tổng thời gian chiếu thì làm chậm đều tới
    CLIP_MAX_SLOW rồi giữ khung cuối. k = thứ tự khung trong nhóm (đảo chiều zoom để không giật ở lần reframe)."""
    groups: dict = {}
    for j, sc in enumerate(scenes):
        if sc.get("clip"):
            groups.setdefault(sc.get("src_index", ("j", j)), []).append(j)
    out: dict[int, dict] = {}
    for js in groups.values():
        t0 = scenes[js[0]]["t0"]
        need = scenes[js[-1]]["t0"] + shown_seconds(scenes, js[-1], duration) - t0
        have = float(src_seconds.get(str(scenes[js[0]]["clip"]), 0.0) or 0.0)
        slow = min(CLIP_MAX_SLOW, max(1.0, need / have)) if have > 0 else 1.0
        for k, j in enumerate(js):
            out[j] = {"start": round(scenes[j]["t0"] - t0, 3), "slow": round(slow, 4), "k": k}
    return out


def motion_tween(sel: str, motion: str, t0: float, dur: float, size: tuple[int, int], focus) -> str:
    """Một tween GSAP tuyến tính (tốc độ đều -> chuyển động đo theo giây không tụt giữa cảnh)."""
    bw, bh = size
    ox, oy = f"{focus[0] * 100:.0f}%", f"{focus[1] * 100:.0f}%"
    base = f'tl.fromTo("{sel}", '
    if motion == "push_in":
        return base + f'{{scale:1.0}}, {{scale:1.24, duration:{dur:.3f}, ease:"none", transformOrigin:"{ox} {oy}"}}, {t0:.3f});'
    if motion == "pull_out":
        return base + f'{{scale:1.24}}, {{scale:1.0, duration:{dur:.3f}, ease:"none", transformOrigin:"{ox} {oy}"}}, {t0:.3f});'
    if motion == "punch_in":
        a = min(0.35, dur / 3)
        return (base + f'{{scale:1.32}}, {{scale:1.1, duration:{a:.3f}, ease:"expo.out", transformOrigin:"{ox} {oy}"}}, {t0:.3f});\n'
                + base + f'{{scale:1.1}}, {{scale:1.2, duration:{dur - a:.3f}, ease:"none", immediateRender:false, transformOrigin:"{ox} {oy}"}}, {t0 + a:.3f});')
    if motion in ("pan_left", "pan_right"):
        span = bw - W
        a, b = (0, -span) if motion == "pan_left" else (-span, 0)
        return base + f'{{x:{a}, scale:1.04}}, {{x:{b}, scale:1.1, duration:{dur:.3f}, ease:"none", transformOrigin:"50% 50%"}}, {t0:.3f});'
    if motion in ("tilt_up", "tilt_down"):
        span = bh - H
        a, b = (-span, 0) if motion == "tilt_up" else (0, -span)
        return base + f'{{y:{a}, scale:1.04}}, {{y:{b}, scale:1.1, duration:{dur:.3f}, ease:"none", transformOrigin:"50% 50%"}}, {t0:.3f});'
    raise ValueError(motion)


def font_css(hf_dir: Path) -> str:
    faces = json.loads((Path(hf_dir) / "studio" / "fonts" / "faces.json").read_text(encoding="utf-8"))
    return "\n".join(f["css"].replace("url('fonts/", "url('../studio/fonts/") for f in faces
                     if f.get("family") == "Be Vietnam Pro" and any(f"font-weight: {w}" in f["css"] for w in (700, 800, 900)))


CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 1080px; height: 1920px; overflow: hidden; background: #000; font-family: "Be Vietnam Pro", sans-serif; }
#root { position: relative; width: 1080px; height: 1920px; overflow: hidden; background: #000; }
.scene { position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; overflow: hidden; }
.scene .ph { position: absolute; left: 0; top: 0; display: block; will-change: transform; }
video.scene { object-fit: cover; }
#vig { position: absolute; inset: 0; z-index: 40; pointer-events: none;
  background: radial-gradient(120% 70% at 50% 50%, rgba(0,0,0,0) 55%, rgba(0,0,0,.45) 100%),
              linear-gradient(180deg, rgba(0,0,0,.35) 0px, rgba(0,0,0,0) 260px); }
.cap { position: absolute; left: 0; width: 1080px; z-index: 60; text-align: center; white-space: nowrap; }
.ci { display: inline-block; font-weight: 900; color: #fff; line-height: 1.08; letter-spacing: .01em;
  -webkit-text-stroke: 14px #000; paint-order: stroke fill;
  text-shadow: 0 8px 22px rgba(0,0,0,.85), 0 0 4px rgba(0,0,0,.9); }
.ci .kw { color: #ffd21f; }
.pill { position: absolute; top: 92px; left: 0; width: 1080px; z-index: 70; text-align: center; }
.pill span { display: inline-block; padding: 10px 30px; border-radius: 999px; background: rgba(12,9,6,.62);
  border: 2px solid rgba(255,210,31,.85); color: #ffe27a; font-weight: 800; font-size: 40px; letter-spacing: .08em; }
.ov { position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; z-index: 50; pointer-events: none; }
.ov svg { position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; overflow: visible; }
.ov .d { fill: none; stroke-linecap: round; stroke-linejoin: round; stroke-dasharray: 101 102; }
.ov .u { stroke: rgba(0,0,0,.5); }
.stk { position: absolute; padding: 18px 32px; border-radius: 22px; font-weight: 900; line-height: 1; white-space: nowrap;
  letter-spacing: .02em; border: 5px solid #fff; box-shadow: 0 12px 30px rgba(0,0,0,.55); }
#card { position: absolute; inset: 0; z-index: 80; background: linear-gradient(180deg, rgba(0,0,0,.35), rgba(0,0,0,.72) 40%, rgba(0,0,0,.78)); }
#card .q { position: absolute; top: 560px; left: 60px; width: 960px; text-align: center; color: #fff; font-weight: 900;
  font-size: 92px; line-height: 1.1; -webkit-text-stroke: 12px #000; paint-order: stroke fill; text-shadow: 0 8px 22px rgba(0,0,0,.9); }
#card .opt { position: absolute; left: 70px; width: 940px; min-height: 170px; border-radius: 34px; display: flex; align-items: center;
  gap: 30px; padding: 22px 34px; background: rgba(255,255,255,.95); color: #1b130a; font-weight: 800; font-size: 50px; line-height: 1.15;
  box-shadow: 0 14px 40px rgba(0,0,0,.55); }
#card .opt b { flex: 0 0 auto; width: 112px; height: 112px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
  font-size: 66px; font-weight: 900; color: #1b130a; }
#card #oa { top: 900px; } #card #oa b { background: #ffd21f; }
#card #ob { top: 1130px; } #card #ob b { background: #9fd3c7; }
"""


def caption_html(k: int, c: dict) -> str:
    inner = " ".join(f'<span class="kw">{esc(w["w"])}</span>' if w["kw"] else esc(w["w"]) for w in c["words"])
    top = C.CENTER_Y - round(c["px"] * 0.54)
    return (f'<div id="k{k}" class="cap clip" data-start="{c["t0"]:.3f}" data-duration="{c["t1"] - c["t0"]:.3f}" '
            f'data-track-index="5" style="top:{top}px"><span class="ci" style="font-size:{c["px"]}px">{inner}</span></div>')


def _xy(p) -> tuple[float, float]:
    return p[0] * W, p[1] * H


def circle_path(box, seed: int = 0, steps: int = 64) -> str:
    """Vòng vẽ tay quanh hộp chuẩn hoá [x, y, w, h]: ~1,12 vòng, bán kính nở dần + gợn nhẹ (tất định theo seed),
    nét đầu-cuối không trùng nhau nên trông như bút dạ khoanh."""
    x, y, w, h = box
    cx, cy = (x + w / 2) * W, (y + h / 2) * H
    rx, ry = w * W / 2 * (1 + CIRCLE_PAD), h * H / 2 * (1 + CIRCLE_PAD)   # × r tối đa ~1,06 -> hộp bao ≈ CIRCLE_PAD
    a0, sweep = -2.3 + 0.37 * (seed % 5), 2 * math.pi * 1.12
    pts = []
    for k in range(steps + 1):
        f = k / steps
        a = a0 + sweep * f
        r = (0.95 + 0.08 * f) * (1 + 0.03 * math.sin(3 * a + seed))
        pts.append(f"{cx + rx * r * math.cos(a):.1f} {cy + ry * r * math.sin(a):.1f}")
    return "M" + " L".join(pts)


def line_path(a, b, seed: int = 0, bow: float = 0.04) -> str:
    """Nét kẻ tay hơi cong (bow theo chiều dài, chiều cong theo seed) từ a tới b (chuẩn hoá)."""
    (ax, ay), (bx, by) = _xy(a), _xy(b)
    dx, dy = bx - ax, by - ay
    ln = math.hypot(dx, dy) or 1.0
    sgn = 1 if seed % 2 == 0 else -1
    mx, my = (ax + bx) / 2 - dy / ln * ln * bow * sgn, (ay + by) / 2 + dx / ln * ln * bow * sgn
    return f"M{ax:.1f} {ay:.1f} Q{mx:.1f} {my:.1f} {bx:.1f} {by:.1f}"


def arrow_head(a, b, size: float = ARROW_HEAD_PX) -> str:
    """Hai cánh đầu mũi tên tại b, cánh 28° quanh hướng tới (tiếp tuyến cuối của đường cong ~ hướng a->b)."""
    (ax, ay), (bx, by) = _xy(a), _xy(b)
    ang = math.atan2(by - ay, bx - ax)
    pts = [(bx - size * math.cos(ang + s * 0.49), by - size * math.sin(ang + s * 0.49)) for s in (1, -1)]
    return f"M{pts[0][0]:.1f} {pts[0][1]:.1f} L{bx:.1f} {by:.1f} L{pts[1][0]:.1f} {pts[1][1]:.1f}"


def _strokes(d: str, cls: str = "") -> str:
    """Nét đỏ + bóng tối bên dưới; cả hai có class `d` (kẻ ra bằng stroke-dashoffset, pathLength 100)."""
    return (f'<path class="d u{cls}" pathLength="100" d="{d}" style="stroke-width:{STROKE + 10}px;stroke-dashoffset:{DASH_HIDE}" />'
            f'<path class="d{cls}" pathLength="100" d="{d}" style="stroke:{INK};stroke-width:{STROKE}px;stroke-dashoffset:{DASH_HIDE}" />')


def overlay_tracks(overlays: list[dict]) -> list[int]:
    """Track HyperFrames cho từng nét: nét chồng thời gian sang track khác (greedy), bắt đầu từ OVERLAY_TRACK0."""
    ends: list[float] = []
    out = []
    for o in overlays:
        k = next((i for i, e in enumerate(ends) if e <= o["t0"] + 1e-6), None)
        if k is None:
            ends.append(o["t1"])
            k = len(ends) - 1
        else:
            ends[k] = o["t1"]
        out.append(OVERLAY_TRACK0 + k)
    return out


def overlay_html(m: int, o: dict, track: int) -> tuple[str, list[str]]:
    """Một nét vẽ đè: (thẻ HTML, các tween GSAP). Hiện/ẩn do data-start/duration; GSAP chỉ kẻ nét / bật sticker."""
    t0, dur = o["t0"], o["t1"] - o["t0"]
    head = (f'<div id="o{m}" class="ov clip" data-start="{t0:.3f}" data-duration="{dur:.3f}" '
            f'data-track-index="{track}" data-overlay="{o["type"]}">')
    tw = []
    sel = f"#o{m}"
    if o["type"] == "sticker":
        bg, fg = STICKER_TONE[o.get("tone", "red")]
        x, y = _xy(o["pos"])
        body = (f'<div class="stk" style="left:{x:.0f}px;top:{y:.0f}px;font-size:{STICKER_PX}px;background:{bg};color:{fg}">'
                f'{esc(o["text"].upper())}</div>')
        rot = -STICKER_TILT_DEG if m % 2 == 0 else STICKER_TILT_DEG - 1
        tw.append(f'tl.fromTo("{sel} .stk", {{xPercent:-50, yPercent:-50, scale:0, rotation:{rot * 3}}}, '
                  f'{{xPercent:-50, yPercent:-50, scale:1, rotation:{rot}, duration:0.24, ease:"back.out(2.6)"}}, {t0:.3f});')
        return head + body + "</div>", tw
    if o["type"] == "circle":
        paths = _strokes(circle_path(o["box"], seed=m))
    elif o["type"] == "strike":
        paths = _strokes(line_path(o["from"], o["to"], seed=m, bow=LINE_BOW["strike"]))
    else:
        paths = (_strokes(line_path(o["from"], o["to"], seed=m, bow=LINE_BOW["arrow"]))
                 + _strokes(arrow_head(o["from"], o["to"]), " hd"))
    d = DRAW_S[o["type"]]
    main = f"{sel} .d:not(.hd)" if o["type"] == "arrow" else f"{sel} .d"
    tw.append(f'tl.fromTo("{main}", {{strokeDashoffset:{DASH_HIDE}}}, {{strokeDashoffset:0, duration:{d}, ease:"power2.out"}}, '
              f'{t0:.3f});')
    if o["type"] == "arrow":       # đầu mũi tên: dash nằm hẳn trước điểm đầu nét (DASH_HIDE) tới lúc thân kẻ gần xong
        tw.append(f'tl.fromTo("{sel} .hd", {{strokeDashoffset:{DASH_HIDE}}}, {{strokeDashoffset:0, duration:0.12, ease:"none"}}, '
                  f'{t0 + d - 0.02:.3f});')
    svg = f'<svg viewBox="0 0 {W} {H}" width="{W}" height="{H}" xmlns="http://www.w3.org/2000/svg">{paths}</svg>'
    return head + svg + "</div>", tw


def shown_seconds(scenes: list[dict], j: int, duration: float) -> float:
    """Thời lượng cảnh j thực hiện trên hình (= data-duration): cảnh cuối kéo tới hết video (nền thẻ kết),
    cảnh đứng trước một cú whip giữ thêm WHIP_S. Clip phải dài ít nhất chừng này."""
    sc = scenes[j]
    nxt = scenes[j + 1] if j + 1 < len(scenes) else None
    tail = WHIP_S if (nxt and nxt["transition"] == "whip") else 0.0
    return round((sc["t1"] if nxt else duration) + tail - sc["t0"], 3)


def build_html(*, rid: str, scenes: list[dict], caps: list[dict], labels: list[dict], card: dict,
               card_start: float, duration: float, media_rel: str, fonts: str, overlays: list[dict] = ()) -> str:
    """scenes: lịch cảnh đã có `asset` (tên file trong media_rel), `size`, `kind` (image|clip).
    overlays: timing.overlays_timeline (giây tuyệt đối, toạ độ chuẩn hoá theo khung)."""
    tags, tw = [], []
    for j, sc in enumerate(scenes):
        t0, dur = sc["t0"], shown_seconds(scenes, j, duration)
        common = f'data-start="{t0:.3f}" data-duration="{dur:.3f}" data-track-index="{1 + j % 2}" style="z-index:{10 + j}"'
        src = f'{media_rel}/{sc["asset"]}'
        if sc["kind"] == "clip":
            tags.append(f'<video id="s{j}" class="scene clip" src="{src}" muted playsinline {common}></video>')
            z0, z1 = (1.0, 1.1) if sc.get("clip_k", 0) % 2 == 0 else (1.1, 1.0)   # reframe cùng clip: zoom đảo chiều, không giật
            tw.append(f'tl.fromTo("#s{j}", {{scale:{z0}}}, {{scale:{z1}, duration:{dur:.3f}, ease:"none"}}, {t0:.3f});')
        else:
            bw, bh = sc["size"]
            tags.append(f'<div id="s{j}" class="scene clip" {common}><img class="ph" id="p{j}" src="{src}" '
                        f'style="width:{bw}px;height:{bh}px" alt="" /></div>')
            tw.append(motion_tween(f"#p{j}", sc["motion"], t0, dur, (bw, bh), sc.get("focus", (0.5, 0.45))))
        if sc["transition"] == "whip" and j > 0:
            tw.append(f'tl.fromTo("#s{j}", {{x:430, filter:"blur(26px)"}}, {{x:0, filter:"blur(0px)", duration:{WHIP_S}, ease:"power3.out"}}, {t0:.3f});')
            tw.append(f'tl.fromTo("#s{j - 1}", {{x:0, filter:"blur(0px)"}}, {{x:-430, filter:"blur(26px)", duration:{WHIP_S}, ease:"power3.in", immediateRender:false}}, {t0:.3f});')
    for k, c in enumerate(caps):
        tags.append(caption_html(k, c))
        tw.append(f'tl.fromTo("#k{k} .ci", {{scale:0.84}}, {{scale:1, duration:0.12, ease:"back.out(3)"}}, {c["t0"]:.3f});')
    for n, lab in enumerate(labels):
        t1 = min(lab["t1"], card_start)
        if t1 - lab["t0"] > 0.05:
            tags.append(f'<div class="pill clip" data-start="{lab["t0"]:.3f}" data-duration="{t1 - lab["t0"]:.3f}" '
                        f'data-track-index="6"><span>{esc(lab["text"].upper())}</span></div>')
    ovs = list(overlays)
    for m, (o, track) in enumerate(zip(ovs, overlay_tracks(ovs))):
        tag, otw = overlay_html(m, o, track)
        tags.append(tag)
        tw += otw
    cd = duration - card_start
    tags.append(f'<div id="card" class="clip" data-start="{card_start:.3f}" data-duration="{cd:.3f}" data-track-index="7">'
                f'<div class="q">{esc(card["question"].upper())}</div>'
                f'<div class="opt" id="oa"><b>A</b><span>{esc(card["a"])}</span></div>'
                f'<div class="opt" id="ob"><b>B</b><span>{esc(card["b"])}</span></div></div>')
    tw.append(f'tl.fromTo("#card .q", {{scale:0.8}}, {{scale:1, duration:0.22, ease:"back.out(2.4)"}}, {card_start:.3f});')
    tw.append(f'tl.fromTo("#oa", {{x:-1100}}, {{x:0, duration:0.28, ease:"power3.out"}}, {card_start + 0.12:.3f});')
    tw.append(f'tl.fromTo("#ob", {{x:1100}}, {{x:0, duration:0.28, ease:"power3.out"}}, {card_start + 0.26:.3f});')
    body = "\n  ".join(tags)
    return f'''<!doctype html><html lang="vi"><head><meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920" /><title>{esc(rid)}</title>
<style>{fonts}{CSS}</style>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script></head>
<body><div id="root" data-composition-id="main" data-start="0" data-duration="{duration:.3f}" data-width="1080" data-height="1920">
  {body}
  <div id="vig"></div>
</div>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{ paused: true }}); window.__timelines.main = tl;
{chr(10).join(tw)}
tl.set({{}}, {{}}, {duration:.3f});
</script></body></html>'''

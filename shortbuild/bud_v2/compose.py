"""Dựng HTML HyperFrames cho Short v2: cảnh ảnh/clip có chuyển động rõ, cắt/whip, phụ đề 1–3 từ, nhãn pill, thẻ hỏi A/B.

Hiện/ẩn mọi phần tử theo thời gian do HyperFrames lo (`class="clip"` + data-start/data-duration) — GSAP chỉ lo
chuyển động, nên tua khung nào cũng ra cùng hình (tất định). Cảnh 1 và phụ đề 1 có data-start=0: hình + câu mở ở khung 0.
"""
from __future__ import annotations

import html as _html
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps

from . import captions as C

W, H = C.W, C.H
WHIP_S = 0.2
PREP = {  # khung ảnh chuẩn bị (px hiển thị) theo chuyển động
    "push_in": (W, H), "pull_out": (W, H), "punch_in": (W, H),
    "pan_left": (round(W * 1.5), H), "pan_right": (round(W * 1.5), H),
    "tilt_up": (W, round(H * 1.3)), "tilt_down": (W, round(H * 1.3)),
}
OVERSAMPLE = 1.25   # ảnh lưu lớn hơn khung hiển thị để phóng 1,24 lần vẫn nét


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


def prepare_clip(src: Path, dst: Path, seconds: float) -> None:
    """Clip mp4 -> 1080x1920 phủ khung, không tiếng, cắt đủ độ dài cảnh."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-t", f"{seconds + 0.4:.2f}", "-an",
                    "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(dst)], check=True)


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


def shown_seconds(scenes: list[dict], j: int, duration: float) -> float:
    """Thời lượng cảnh j thực hiện trên hình (= data-duration): cảnh cuối kéo tới hết video (nền thẻ kết),
    cảnh đứng trước một cú whip giữ thêm WHIP_S. Clip phải dài ít nhất chừng này."""
    sc = scenes[j]
    nxt = scenes[j + 1] if j + 1 < len(scenes) else None
    tail = WHIP_S if (nxt and nxt["transition"] == "whip") else 0.0
    return round((sc["t1"] if nxt else duration) + tail - sc["t0"], 3)


def build_html(*, rid: str, scenes: list[dict], caps: list[dict], labels: list[dict], card: dict,
               card_start: float, duration: float, media_rel: str, fonts: str) -> str:
    """scenes: lịch cảnh đã có `asset` (tên file trong media_rel), `size`, `kind` (image|clip)."""
    tags, tw = [], []
    for j, sc in enumerate(scenes):
        t0, dur = sc["t0"], shown_seconds(scenes, j, duration)
        common = f'data-start="{t0:.3f}" data-duration="{dur:.3f}" data-track-index="{1 + j % 2}" style="z-index:{10 + j}"'
        src = f'{media_rel}/{sc["asset"]}'
        if sc["kind"] == "clip":
            tags.append(f'<video id="s{j}" class="scene clip" src="{src}" muted playsinline {common}></video>')
            tw.append(f'tl.fromTo("#s{j}", {{scale:1.0}}, {{scale:1.1, duration:{dur:.3f}, ease:"none"}}, {t0:.3f});')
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

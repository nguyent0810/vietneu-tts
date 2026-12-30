"""Static contract checks for Long scene dictionaries.

``casewide.js`` deliberately ignores unknown properties.  That is friendly for
experimentation but disastrous in production: a misspelt visual instruction
silently becomes a blank or incomplete frame.  This module is intentionally
dependency-free so it can also audit archived specs without rendering them.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.console import utf8_console
sys.path.insert(0, str(Path(__file__).resolve().parent))
import canvas_scene


MIN_SHOT_S = 2.5
MAX_SHOT_S = 9.0
MAX_ENDCARD_S = 25.0
# Thẻ chữ đọc-được (date, file, ledger, source, timeline, chapter...): hoạt cảnh chạy một lần rồi giữ nguyên khung để người xem đọc,
# nên được dài hơn cảnh ảnh/clip. Tách đôi sẽ chạy lại hoạt cảnh lần hai (autosplit.py không tách thẻ <= MAX_CARD_S).
# Không áp cho photo / broll / print / kinetic / slam / question: các loại đó bị autosplit tách khi vượt MAX_SHOT_S.
MAX_CARD_S = 12.0
NON_CARD_TYPES = frozenset({"photo", "broll", "print", "pano", "endcard", "kinetic", "slam", "question"})
# pano (ảnh rộng lia theo lời): cảnh dài hơn cảnh thường vì máy cần thời gian đi giữa các điểm dừng.
MIN_PANO_S = 8.0
MAX_PANO_S = 20.0
PANO_SPEED_PX_S = 180.0      # tốc độ trung bình tối đa của máy, tính ở khung 1080p (casewide.js B.pano dùng cùng số)
FRAME_W, FRAME_H = 1920, 1080
# Tuỳ chọn điện ảnh trên photo/pano (casewide.js: CAM, CINE_FX, cineTrans). depth (2.5D) không port: cần macOS Vision.
CINE_CAMS = {"dolly", "push_in", "pull_out", "pan", "tilt_up"}
CINE_FX = {"fog", "dust", "rain", "god_rays", "candle_flicker", "embers", "mist_drift", "snow_ash"}
CINE_TRANSITIONS = {"dip_black", "flash_white", "whip", "light_leak", "match_dissolve"}   # hai tên cuối do hf_transitions.js (#674 P4)
PANO_CAMS = {"push_in", "pull_out"}
DESK_MARKS = {"marker", "circle", "cursor"}   # #674 P7

# These are read before casewide builds the scene, rather than by a B.<type>
# renderer.  Keep this small and explicit: it must not become a loophole for
# arbitrary misspellings.
COMMON = {
    "type", "at", "t0", "t1", "tr", "fade", "nocaps",
    "label", "tag", "credit", "illus", "srcnote", "stamp", "film", "focus",
    "bg", "vid", "ms", "loop", "sfx", "tone", "veil", "pan", "z0", "z1",
    # Cờ pipeline tự gắn trong lúc plan (không phải người viết): idcards.py mượn ảnh cảnh trước (#276).
    "img_borrowed",
    # #923: chuỗi phân cảnh (scene_kit.sequence): tên chuỗi + khoá ảnh gốc cho cổng lặp ảnh; engine bỏ qua.
    "seq", "identity",
}

# Keys read by B.<type> in motion/hf/assets/engine/casewide.js.  Theme-owned
# types (lab.js/chart.js) are deliberately not guessed; they produce a review
# warning, not a false block, until their own contract is added here.
SCENE_KEYS: dict[str, set[str]] = {
    "chapter": {"no", "k", "title", "sub", "titleAt", "num", "classic", "variant"},
    "broll": {"kin", "align", "cam"},
    "photo": {"punch", "img", "focus", "frame", "circles", "move", "reveal", "zoom", "kin", "align", "cam", "fx", "transition_in", "stops",
              "layout", "tilt", "zmax", "glide", "imgs", "tri"},   # #532: bố cục theo tỉ lệ ảnh (photo_layout.py gắn khi spec.photo_layout = "auto")
    "pano": {"img", "stops", "cam", "fx", "transition_in"},
    "print": {"img", "right", "maxW", "maxH", "pos", "caption", "circles", "rot", "side", "head", "cam", "fx", "transition_in"},
    "file": {"img", "pos", "cap", "name", "k", "desc", "rows", "items", "date", "style", "hint", "cam", "convicted", "conviction_source"},
    "kinetic": {"punch", "items", "align", "accent", "lay", "cam", "variant"},
    "slam": {"punch", "text", "fx", "sub", "white", "cam", "typestyle", "autoStrike", "variant"},   # SLAM[fx] (beat.js) đọc typestyle; kinetic_style gắn (#277)
    "brand": {"name", "sub"},
    "endcard": {"sub"},
    "question": {"text", "showAt", "cam", "variant"},
    "counter": {"punch", "from", "to", "prefix", "suffix", "year", "countAt", "until", "calls", "sub", "label", "img", "variant"},
    "bars": {"title", "unit", "max", "items", "calls", "variant", "icon", "base", "yearA", "yearB"},
    "myth": {"mythLab", "myth", "truthLab", "truth", "strikeAt", "truthAt", "variant"},
    "source": {"source", "ref", "snippet", "hlAt", "seal", "sealAt", "cardfill", "variant"},
    "units": {"title", "total", "cols", "lit", "litAt", "unitLabel"},
    "timeline": {"title", "items", "variant"},
    "map": {"geo", "routes", "pins", "zoom", "zoomK", "route", "arrows", "packets", "clock"},
    "quote": {"punch", "text", "at", "typeDur", "by", "dy", "lbl", "radio", "voiceAt", "voiceEnd", "qline", "fx", "quoteKinetic", "variant"},  # fx/quoteKinetic: kinetic_style (#277 p2) tự gắn
    "org": {"nodes", "y0", "packets"},
    "explode": {"layers", "title", "explodeAt"},
    "ledger": {"title", "rows", "total", "cardfill", "variant"},   # cardfill: cinematic v3 P6 (false = tắt)
    "split": {"title", "a", "b", "sign", "signAt", "cam", "fx", "transition_in"},
    "date": {"day", "dayAt", "date", "groupAt", "sub", "variant"},
    "cards": {"cards", "flips", "reads", "readAt", "sum", "sumAt", "zero", "zeroAt"},
    "evidence": {"img", "maxW", "maxH", "callouts"},
    "seismo": {"read", "hit", "hitAt"},
    "saint": {"img", "pos", "burnAt", "burnDur", "burnTo", "kin", "align"},
    "paper": {"mast", "date", "ed", "head", "vi", "img"},
    "pizzini": {"notes", "cipher"},
    "dots": {"total", "cols", "gh", "y0", "appearDur", "title", "groups"},
    "board": {"pins", "links"},
    "memorial": {"title", "names", "fs"},
    "calendar": {"from", "days", "endAt", "label", "months"},
    "sticker": {"items"},
    "sketch": {"art", "drawDur", "title"},
    # #733: 3 cảnh tuỳ chọn, chỉ bật khi spec ghi rõ type (casewide.js B.escape / B.glass / B.zoom)
    "escape": {"img", "bg", "bgFocus", "anchor", "border", "frame", "push", "pushAt", "head", "headAt", "tone"},
    "glass": {"text", "k", "by", "y", "size", "panelAt", "textAt", "bgTone"},
    # #674 P7: bàn hiện vật, chỉ có ở Long cinematic v3 (cine_v3_pre.js); tự chọn thì phải ghi type "desk"
    "desk": {"title", "items", "marks"},
    "zoom": {"img", "dive", "to", "over"},
    # #876 đợt B: 4 cảnh chuyển từ kho BUD/FS (casewide.js B.compare / B.stat / B.list / B.doc)
    "compare": {"title", "left", "right"},
    "stat": {"value", "suffix", "prefix", "dec", "ring", "of", "label", "sub", "until", "labelAt"},
    "list": {"title", "items", "how"},
    "doc": {"img", "moves", "marks"},
    "ruler": {"steps", "unit", "dir", "dim", "title", "note"},
    "flow": {"title", "unit", "note", "source", "out"},
    "lanes": {"title", "clock", "a", "b", "breaks", "meetAt", "meet"},
    "canvas": {"canh", "data", "img"},   # canvas_scene.py
    # Bộ style #258 (hf_styles.js gọi HF_LONG.visuals.<style>). Khoá đúng spec longform_styles.js.
    "woodcut": {"text", "motif", "value", "tone", "steps", "suggested", "role", "words", "until", "sid"},
    "papercut": {"scene", "time", "text", "sub", "steps", "suggested", "role", "words", "until", "sid"},
    "oneline": {"items", "title", "tone", "steps", "suggested", "role", "words", "until", "sid"},
    "film16": {"kicker", "title", "sub", "year", "leader", "caption", "file", "query", "museum", "steps", "suggested", "role", "words", "until", "sid"},
    "blueprint": {"scene", "items", "bars", "unit", "title", "sub", "scale", "code", "sheet", "steps", "suggested", "role", "words", "until", "sid"},
    "pencil": {"scene", "title", "sub", "notes", "steps", "suggested", "role", "words", "until", "sid"},
}

# #901: photo + draw (nét vẽ đè trên ảnh) và question variant "guess" (đoán trước, lật sau). Ghi tay, mặc định tắt.
SCENE_KEYS["photo"] |= {"draw"}
SCENE_KEYS["question"] |= {"options", "answer", "answerAt", "count", "countAt"}
# khoá bắt buộc của từng nét (ngoài "k" và "at"): toạ độ 0..1 theo ẢNH
DRAW_KINDS = {"circle": ("x", "y", "r"), "arrow": ("from", "to"), "dim": (), "label": ("x", "y", "text"),
              "ruler": ("from", "to", "text"), "number": ("x", "y", "n")}

# casewide.css: #caps starts at 930px (1004px in noir); ledger starts at
# y=150 with 46px/54px vertical padding, title ~= 72px plus its 18px margin,
# and rows at the listed line-height.  Count includes ``total``.
LEDGER_LIMITS = {
    "lab": (96, 6, 930),
    "chart": (96, 6, 930),
    "noir": (76, 8, 1004),
    "default": (76, 7, 930),
}


def _issue(ch: str, index: int, scene: dict[str, Any], text: str) -> str:
    return f"{ch}#{index} {scene.get('type', '?')}: {text}"


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_anchor(value: Any) -> bool:
    """Raw specs use a list anchor; planned scenes use a resolved number."""
    return _is_number(value) or (isinstance(value, (list, tuple)) and len(value) >= 1)


def _image_refs(value: Any) -> Iterable[str]:
    if isinstance(value, dict):
        for key, child in value.items():
            if key in {"img", "bg"} and isinstance(child, str):
                yield child
            if key == "imgs" and isinstance(child, list):   # #532 triptych
                yield from (k for k in child if isinstance(k, str))
            yield from _image_refs(child)
    elif isinstance(value, list):
        for child in value:
            yield from _image_refs(child)


def _validate_types(ch: str, index: int, scene: dict[str, Any], errors: list[str]) -> None:
    for key in ("pos",):
        if key in scene and not isinstance(scene[key], str):
            errors.append(_issue(ch, index, scene, f"{key} phải là chuỗi CSS, không phải {type(scene[key]).__name__}"))
    if "focus" in scene:
        focus = scene["focus"]
        if not (isinstance(focus, (list, tuple)) and len(focus) == 2 and all(_is_number(x) for x in focus)):
            errors.append(_issue(ch, index, scene, "focus phải là [x, y] gồm hai số"))
    if scene.get("type") == "photo":   # #532
        if "layout" in scene and scene["layout"] not in ("cover", "framed", "tilt", "wide", "triptych", "parallax"):
            errors.append(_issue(ch, index, scene, 'layout phải là "cover", "framed", "tilt", "wide", "triptych" hoặc "parallax"'))
        if "imgs" in scene and not (isinstance(scene["imgs"], list) and 2 <= len(scene["imgs"]) <= 3 and all(isinstance(k, str) for k in scene["imgs"])):
            errors.append(_issue(ch, index, scene, "imgs phải là danh sách 2-3 khoá ảnh (layout triptych)"))
        if "imgs" in scene and scene.get("layout") != "triptych":
            errors.append(_issue(ch, index, scene, 'imgs chỉ dùng với layout "triptych"'))
        for key in ("tilt", "glide"):
            val = scene.get(key)
            if key in scene and not (isinstance(val, (list, tuple)) and len(val) == 2 and all(_is_number(x) for x in val)):
                errors.append(_issue(ch, index, scene, f"{key} phải là [số, số]"))
        if "tilt" in scene and isinstance(scene["tilt"], (list, tuple)) and any(_is_number(x) and not 0 <= x <= 1 for x in scene["tilt"]):
            errors.append(_issue(ch, index, scene, "tilt nằm trong [0, 1] (0 = đỉnh ảnh, 1 = chân ảnh)"))
        if "zmax" in scene and (not _is_number(scene["zmax"]) or not 0 <= scene["zmax"] <= 0.3):
            errors.append(_issue(ch, index, scene, "zmax phải là số trong [0, 0.3]"))
    if scene.get("type") == "list":   # #876
        items = scene.get("items")
        if not (isinstance(items, list) and 1 <= len(items) <= 6 and all(isinstance(q, dict) and isinstance(q.get("text"), str) for q in items)):
            errors.append(_issue(ch, index, scene, "list cần items: 1-6 mục dạng {text, at}"))
        if "how" in scene and scene["how"] not in ("cascade", "stack", "spotlight"):
            errors.append(_issue(ch, index, scene, 'how phải là "cascade", "stack" hoặc "spotlight"'))
    if scene.get("type") == "compare" and not all(isinstance(scene.get(k), dict) and scene[k].get("title") for k in ("left", "right")):
        errors.append(_issue(ch, index, scene, "compare cần left và right là object có title"))
    if scene.get("type") == "stat" and not (_is_number(scene.get("value")) and isinstance(scene.get("label"), str)):
        errors.append(_issue(ch, index, scene, "stat cần value (số) và label (chuỗi)"))
    if scene.get("type") == "doc":
        for k, mv in enumerate(scene.get("moves") or []):
            if not (isinstance(mv, dict) and _is_number(mv.get("x")) and _is_number(mv.get("y")) and _is_anchor(mv.get("at"))):
                errors.append(_issue(ch, index, scene, f"moves[{k}] cần x, y (0..1) và at"))
    if scene.get("type") == "canvas":
        errors.extend(_issue(ch, index, scene, m) for m in canvas_scene.problems(scene))
    if scene.get("type") == "lanes":
        errors.extend(_issue(ch, index, scene, m) for m in lanes_problems(scene))
    if scene.get("type") == "flow":
        errors.extend(_issue(ch, index, scene, m) for m in flow_problems(scene))
    if scene.get("type") == "ruler":
        errors.extend(_issue(ch, index, scene, m) for m in ruler_problems(scene))
    if scene.get("type") == "desk":   # #674 P7
        items = scene.get("items")
        if not (isinstance(items, list) and 1 <= len(items) <= 5 and all(isinstance(q, dict) and isinstance(q.get("img"), str) for q in items)):
            errors.append(_issue(ch, index, scene, "desk cần items: 1-5 món dạng {img, cap?, at?, rot?}"))
        else:
            for k, mk in enumerate(scene.get("marks") or []):
                if not (isinstance(mk, dict) and mk.get("kind") in DESK_MARKS and isinstance(mk.get("item", 0), int) and 0 <= mk.get("item", 0) < len(items)):
                    errors.append(_issue(ch, index, scene, f"marks[{k}] cần kind trong {sorted(DESK_MARKS)} và item là chỉ số món"))
                elif mk["kind"] == "marker" and not items[mk.get("item", 0)].get("cap"):
                    errors.append(_issue(ch, index, scene, f"marks[{k}] marker cần món có cap (dòng chú thích để dạ quang)"))
    for key in ("maxW", "maxH"):
        if key in scene and (not _is_number(scene[key]) or scene[key] < 50):
            errors.append(_issue(ch, index, scene, f"{key} phải là số pixel >= 50"))
    if scene.get("type") == "print" and scene.get("head") and not (isinstance(scene.get("side"), dict) and scene["side"].get("h")):
        errors.append(_issue(ch, index, scene, "head của print bị engine bỏ qua; dùng side.h"))
    if scene.get("type") == "quote":
        if "lbl" in scene and not isinstance(scene["lbl"], str):
            errors.append(_issue(ch, index, scene, "lbl của quote phải là nhãn chuỗi mà engine hiển thị"))
        if "dy" in scene and not isinstance(scene["dy"], bool):
            errors.append(_issue(ch, index, scene, "dy của quote phải là true/false"))
    if ("label" in scene and scene.get("type") not in {"counter", "calendar", "seismo", "stat"}
            and not isinstance(scene["label"], dict)):
        errors.append(_issue(ch, index, scene, "label phải là object {k, v, s, at}; nhãn quote hiển thị dùng lbl hoặc dy"))


def _is_guess(scene: dict[str, Any]) -> bool:
    return scene.get("type") == "question" and scene.get("variant") == "guess"


def _ratio(v: Any) -> bool:
    return _is_number(v) and 0 <= v <= 1


def _in_scene(scene: dict[str, Any], at: Any) -> bool:
    """Mốc đã đổi ra giây phải nằm trong cảnh; mốc chưa đổi ([dòng, "từ"]) thì chưa soi."""
    if not (_is_number(at) and _is_number(scene.get("t0")) and _is_number(scene.get("t1"))):
        return True
    return scene["t0"] - 0.01 <= at <= scene["t1"] - 0.3


def _validate_draw(ch: str, index: int, scene: dict[str, Any], errors: list[str]) -> None:
    if scene.get("type") != "photo" or "draw" not in scene:
        return
    bad = lambda text: errors.append(_issue(ch, index, scene, text))
    marks = scene["draw"]
    if not (isinstance(marks, list) and 1 <= len(marks) <= 8 and all(isinstance(q, dict) for q in marks)):
        bad("draw phải là danh sách 1-8 nét dạng {k, at, ...}")
        return
    if scene.get("layout") in ("triptych", "parallax") or scene.get("depth"):
        bad("draw không đi cùng layout triptych/parallax hay depth (nét sẽ lệch khỏi ảnh)")
    if scene.get("kin"):
        bad("draw không đi cùng kin (chữ lớn đè lên nét vẽ); dùng nét k=label")
    for k, q in enumerate(marks):
        kind = q.get("k")
        if kind not in DRAW_KINDS:
            bad(f"draw[{k}].k phải là một trong {sorted(DRAW_KINDS)}")
            continue
        missing = [x for x in DRAW_KINDS[kind] + ("at",) if q.get(x) in (None, "")]
        if missing:
            bad(f"draw[{k}] ({kind}) thiếu {', '.join(missing)}")
            continue
        for key in ("x", "y"):
            if key in q and not _ratio(q[key]):
                bad(f"draw[{k}].{key} phải là số trong [0, 1] (tỉ lệ theo ảnh)")
        for key in ("from", "to"):
            if key in q and not (isinstance(q[key], (list, tuple)) and len(q[key]) == 2 and all(_ratio(v) for v in q[key])):
                bad(f"draw[{k}].{key} phải là [x, y] trong [0, 1]")
        for key in ("r", "ry"):
            if key in q and not (_is_number(q[key]) and 0 < q[key] <= 0.5):
                bad(f"draw[{k}].{key} phải là số trong (0, 0.5]")
        if kind == "dim":
            if "others" in q and not (_is_number(q["others"]) and 0 < q["others"] <= 0.85):
                bad(f"draw[{k}].others (độ tối của phần còn lại) phải trong (0, 0.85]")
            if not ("x" in q and "y" in q and "r" in q) and not any(o.get("k") in ("circle", "number") for o in marks):
                bad(f"draw[{k}] dim cần x, y, r hoặc một nét circle/number làm vùng sáng")
        if not _in_scene(scene, q["at"]):
            bad(f"draw[{k}].at = {q['at']} ngoài cảnh (phải kết thúc trước cảnh ít nhất 0,3 s)")


def _validate_guess(ch: str, index: int, scene: dict[str, Any], errors: list[str]) -> None:
    if not _is_guess(scene):
        return
    bad = lambda text: errors.append(_issue(ch, index, scene, text))
    opts = scene.get("options")
    if not (isinstance(opts, list) and 2 <= len(opts) <= 4 and all(isinstance(o, str) and o.strip() for o in opts)):
        bad("guess cần options: 2-4 chuỗi")
        return
    answer = scene.get("answer")
    if not (isinstance(answer, int) and not isinstance(answer, bool) and 0 <= answer < len(opts)):
        bad("guess cần answer là chỉ số lựa chọn đúng, đếm từ 0")
    count = scene.get("count", 3)
    if not (isinstance(count, int) and not isinstance(count, bool) and 2 <= count <= 5):
        bad("count (số nhịp đếm) phải là số nguyên 2-5")
        return
    t0, t1, at = scene.get("t0"), scene.get("t1"), scene.get("answerAt")
    if _is_number(at) and _is_number(t0) and _is_number(t1):
        start = scene.get("countAt", at - count)
        if at > t1 - 1.0:
            bad(f"answerAt = {at} quá sát cuối cảnh: đáp án cần đứng ít nhất 1 s")
        if _is_number(start) and (start < t0 + 0.9 or at - start < count * 0.5):
            bad(f"không đủ chỗ đếm {count} nhịp trước answerAt (đếm từ {start:.2f}, cảnh bắt đầu {t0:.2f}; lựa chọn cần 0,9 s để hiện)")


def _guess_unrevealed(ch: str, scenes: list) -> list[str]:
    """Đã khai đáp án thì phải lật: tại cảnh đó (answerAt) hoặc ở một cảnh guess SAU trong cùng chương, cùng text, có answerAt."""
    out = []
    for i, s in enumerate(scenes):
        if not (isinstance(s, dict) and _is_guess(s)) or s.get("answerAt") is not None:
            continue
        if not any(isinstance(q, dict) and _is_guess(q) and q.get("text") == s.get("text") and q.get("answerAt") is not None
                   and q.get("answer") == s.get("answer") and q.get("options") == s.get("options") for q in scenes[i + 1:]):
            out.append(_issue(ch, i, s, "khai đáp án mà không lật: thêm answerAt, hoặc một cảnh guess sau cùng text/options/answer có answerAt"))
    return out


RULER_SHAPES = {"circle", "square", "rod", "cell", "virus", "atom"}
# Đồ hoạ nhiều bậc chạy theo lời (ruler): giữ lâu như pano, không autosplit (tách sẽ chạy lại hoạt cảnh).
LONG_GRAPHIC_TYPES = frozenset({"ruler", "flow", "lanes", "canvas"})
MAX_GRAPHIC_S = 20.0


def ruler_problems(scene: dict[str, Any]) -> list[str]:
    steps = scene.get("steps")
    if not (isinstance(steps, list) and 2 <= len(steps) <= 7 and all(isinstance(q, dict) for q in steps)):
        return ["ruler cần steps: 2-7 bậc dạng {t, v, at, img?, shape?}"]
    out: list[str] = []
    if scene.get("dir", "in") not in ("in", "out"):
        out.append('dir phải là "in" (lao vào, v nhỏ dần) hoặc "out" (lùi ra, v lớn dần)')
    if scene.get("dim", "length") not in ("length", "area"):
        out.append('dim phải là "length" hoặc "area"')
    for k, q in enumerate(steps):
        if not (isinstance(q.get("t"), str) and q["t"].strip() and _is_number(q.get("v")) and q["v"] > 0 and _is_anchor(q.get("at"))):
            out.append(f"steps[{k}] cần t (chữ), v (số dương) và at")
        if "shape" in q and q["shape"] not in RULER_SHAPES:
            out.append(f"steps[{k}].shape phải là một trong {sorted(RULER_SHAPES)}")
    values = [q.get("v") for q in steps]
    if all(_is_number(v) for v in values):
        up = scene.get("dir") == "out"
        if any((b <= a) if up else (b >= a) for a, b in zip(values, values[1:])):
            out.append(f"v phải {'lớn' if up else 'nhỏ'} dần theo steps")
    return out


def flow_problems(scene: dict[str, Any]) -> list[str]:
    source, out_ = scene.get("source"), scene.get("out")
    if not (isinstance(source, dict) and isinstance(source.get("t"), str) and _is_number(source.get("v")) and source["v"] > 0 and _is_anchor(source.get("at"))):
        return ["flow cần source: {t, v (số dương), at}"]
    if not (isinstance(out_, list) and 2 <= len(out_) <= 6 and all(isinstance(q, dict) for q in out_)):
        return ["flow cần out: 2-6 nhánh dạng {t, v, at, acc?, s?}"]
    bad = [f"out[{k}] cần t (chữ), v (số dương) và at" for k, q in enumerate(out_)
           if not (isinstance(q.get("t"), str) and _is_number(q.get("v")) and q["v"] > 0 and _is_anchor(q.get("at")))]
    if not bad:
        total = sum(q["v"] for q in out_)
        if abs(total - source["v"]) > source["v"] * 0.001:
            bad.append(f"tổng nhánh {total:g} không khớp nguồn {source['v']:g}")
    return bad


def lane_year(value: Any) -> float | None:
    """Mốc của lanes thành năm thập phân: "1955", "3/1955", "28/3/1955", "1955-03-28"; sai dạng -> None (cùng phép tính với casewide.js)."""
    text = str(value or "").strip()
    m = re.fullmatch(r"(?:(?:(\d{1,2})/)?(\d{1,2})/)?(\d{3,4})", text)
    iso = re.fullmatch(r"(\d{4})-(\d{1,2})(?:-(\d{1,2}))?", text)
    if m:
        day, month, year = m.groups()
    elif iso:
        year, month, day = iso.groups()
    else:
        return None
    if (month and not 1 <= int(month) <= 12) or (day and not 1 <= int(day) <= 31):
        return None
    return int(year) + (int(month or 1) - 1) / 12 + (int(day or 1) - 1) / 372


def lanes_problems(scene: dict[str, Any]) -> list[str]:
    clock = scene.get("clock")
    lo, hi = (lane_year(clock.get("from")), lane_year(clock.get("to"))) if isinstance(clock, dict) else (None, None)
    if lo is None or hi is None or hi <= lo:
        return ["lanes cần clock: {from, to} đọc được và to sau from"]
    out: list[str] = []
    cuts: list[tuple[float, float]] = []
    for pair in scene.get("breaks") or []:
        ends = [lane_year(v) for v in pair] if isinstance(pair, (list, tuple)) and len(pair) == 2 else [None]
        if None in ends or not lo < ends[0] < ends[1] < hi:
            out.append(f"breaks {pair!r} phải là [from, to] nằm trong trục")
        else:
            cuts.append((ends[0], ends[1]))
    if any(b[0] < a[1] for a, b in zip(sorted(cuts), sorted(cuts)[1:])):
        out.append("breaks chồng nhau")
    meet = scene.get("meet") or {}
    end = lane_year(meet["x"]) if meet.get("x") else hi
    if end is None or not lo < end <= hi:
        out.append("meet.x phải nằm trong trục")
        end = hi
    if "meetAt" in scene and not _is_anchor(scene["meetAt"]):
        out.append("meetAt thiếu mốc neo")
    for side in ("a", "b"):
        lane = scene.get(side)
        events = lane.get("ev") if isinstance(lane, dict) else None
        if not (isinstance(events, list) and 1 <= len(events) <= 4 and isinstance(lane.get("t"), str)):
            out.append(f"{side} cần {{t, ev}} với 1-4 sự kiện")
            continue
        for k, e in enumerate(events):
            x = lane_year(e.get("x")) if isinstance(e, dict) else None
            if x is None or not isinstance(e.get("text"), str) or not _is_anchor(e.get("at")):
                out.append(f"{side}.ev[{k}] cần x (mốc thời gian), text và at")
            elif not lo <= x <= hi:
                out.append(f"{side}.ev[{k}] x={e['x']} nằm ngoài trục")
            elif any(a < x < b for a, b in cuts):
                out.append(f"{side}.ev[{k}] x={e['x']} rơi vào đoạn ngắt trục")
            elif ("meetAt" in scene or meet) and x > end:
                out.append(f"{side}.ev[{k}] x={e['x']} nằm sau điểm gặp")
    return out


def _validate_cine(ch: str, index: int, scene: dict[str, Any], errors: list[str]) -> None:
    """cam / fx / transition_in (photo, pano), stops (pano), route (map). Không khai thì không soi gì."""
    typ = scene.get("type")
    cine = typ in ("photo", "pano", "print", "split")
    if (cine or typ in ("broll", "kinetic", "slam", "question")) and "cam" in scene:
        allowed = PANO_CAMS if typ in ("pano", "broll") else {"push_in", "pan"} if typ in ("kinetic", "slam", "question") else CINE_CAMS
        if scene["cam"] not in allowed:
            errors.append(_issue(ch, index, scene, f"cam {scene['cam']!r} không hợp lệ; chọn trong {sorted(allowed)}"))
    if cine and "fx" in scene:
        names = scene["fx"] if isinstance(scene["fx"], list) else [scene["fx"]]
        if not names or len(names) > 3 or any(x not in CINE_FX for x in names):
            errors.append(_issue(ch, index, scene, f"fx phải là 1–3 tên trong {sorted(CINE_FX)}"))
    if "transition_in" in scene and scene["transition_in"] not in CINE_TRANSITIONS:
        errors.append(_issue(ch, index, scene, f"transition_in {scene['transition_in']!r} không hợp lệ; chọn trong {sorted(CINE_TRANSITIONS)}"))
    if typ == "pano":
        stops = scene.get("stops")
        if not (isinstance(stops, list) and len(stops) >= 2 and all(isinstance(q, dict) for q in stops)):
            errors.append(_issue(ch, index, scene, "pano cần stops: [{x, at}, ...] với ít nhất 2 điểm dừng"))
            return
        for k, q in enumerate(stops):
            if not (_is_number(q.get("x")) and 0 <= q["x"] <= 1):
                errors.append(_issue(ch, index, scene, f"stops[{k}].x phải là số trong [0, 1]"))
            if not _is_anchor(q.get("at")):
                errors.append(_issue(ch, index, scene, f"stops[{k}].at thiếu mốc neo"))
        times = [q["at"] for q in stops if _is_number(q.get("at"))]
        if len(times) == len(stops):   # cảnh đã plan(): mốc là giây, phải tăng dần và nằm trong cảnh
            if any(b <= a for a, b in zip(times, times[1:])):
                errors.append(_issue(ch, index, scene, "stops phải có at tăng dần (neo các điểm dừng theo đúng thứ tự lời đọc)"))
            if _is_number(scene.get("t0")) and _is_number(scene.get("t1")) and (times[0] < scene["t0"] - 0.01 or times[-1] > scene["t1"] + 0.01):
                errors.append(_issue(ch, index, scene, "stops có at ngoài khoảng cảnh"))
    if typ == "map" and "route" in scene:
        route = scene["route"]
        names = {q.get("name") for q in scene.get("pins") or [] if isinstance(q, dict)}
        if not (isinstance(route, list) and len(route) >= 2 and all(isinstance(x, str) for x in route)):
            errors.append(_issue(ch, index, scene, "route phải là danh sách ít nhất 2 tên ghim"))
        else:
            for name in route:
                if name not in names:
                    errors.append(_issue(ch, index, scene, f"route có ghim {name!r} không nằm trong pins của cảnh (mốc vẽ lấy từ pin.at)"))
            ats = {q.get("name"): q.get("at") for q in scene.get("pins") or [] if isinstance(q, dict)}
            seq = [ats.get(n) for n in route if _is_number(ats.get(n))]
            if len(seq) == len(route) and any(b < a for a, b in zip(seq, seq[1:])):
                errors.append(_issue(ch, index, scene, "route đi qua ghim theo thứ tự ngược với pin.at (đoạn đường sẽ vẽ trước khi ghim hiện)"))


def pano_speed_problems(ch: str, scenes: Iterable[dict[str, Any]], imgs: dict[str, Any]) -> list[str]:
    """Máy lia quá nhanh: quãng px giữa hai điểm dừng / khoảng thời gian giữa hai mốc phải <= PANO_SPEED_PX_S.

    Cần kích thước ảnh (``imgs[key]["w"|"h"]``, build_long ghi), nên chạy sau khi tải ảnh, trên cảnh đã plan().
    """
    out: list[str] = []
    for index, scene in enumerate(scenes):
        if not isinstance(scene, dict) or scene.get("type") != "pano":
            continue
        meta = imgs.get(scene.get("img")) or {}
        if not (_is_number(meta.get("w")) and _is_number(meta.get("h")) and meta["h"] > 0):
            continue
        travel = max(0.0, meta["w"] * max(FRAME_H / meta["h"], FRAME_W / meta["w"]) - FRAME_W)
        stops = [q for q in scene.get("stops") or [] if isinstance(q, dict) and _is_number(q.get("x")) and _is_number(q.get("at"))]
        stops.sort(key=lambda q: q["at"])
        for k in range(1, len(stops)):
            dist = abs(stops[k]["x"] - stops[k - 1]["x"]) * travel
            span = max(stops[k]["at"] - stops[k - 1]["at"], 1e-6)
            if dist / span > PANO_SPEED_PX_S + 0.5:
                out.append(f"{ch}#{index} pano: điểm dừng {k} cần {dist / span:.0f} px/s ({dist:.0f}px trong {span:.2f}s), tối đa {PANO_SPEED_PX_S:.0f} px/s — "
                           "đặt hai điểm dừng xa nhau hơn trong lời đọc hoặc bớt quãng x")
    return out


def _validate_kinetic(ch: str, index: int, scene: dict[str, Any], errors: list[str]) -> None:
    if scene.get("type") != "kinetic":
        return
    text = " ".join(str(item.get("text", "")) for item in scene.get("items", []) if isinstance(item, dict)).casefold()
    accents: list[Any] = [scene["accent"]] if "accent" in scene else []
    accents.extend(item.get("acc") for item in scene.get("items", []) if isinstance(item, dict) and isinstance(item.get("acc"), str))
    for accent in accents:
        values = accent if isinstance(accent, (list, tuple, set)) else [accent]
        for value in values:
            if isinstance(value, str) and value.casefold() not in text:
                errors.append(_issue(ch, index, scene, f"accent kinetic {value!r} không khớp chữ nào trong dòng"))


def _validate_duration(ch: str, index: int, scene: dict[str, Any], errors: list[str]) -> None:
    if not (_is_number(scene.get("t0")) and _is_number(scene.get("t1"))):
        return
    duration = scene["t1"] - scene["t0"]
    maximum = MAX_ENDCARD_S if scene.get("type") == "endcard" else MAX_SHOT_S
    minimum = MIN_SHOT_S
    if scene.get("type") == "pano":
        minimum, maximum = MIN_PANO_S, MAX_PANO_S
    elif scene.get("type") == "canvas":
        minimum, maximum = canvas_scene.MIN_S, canvas_scene.MAX_S
    elif scene.get("type") in LONG_GRAPHIC_TYPES:
        maximum = MAX_GRAPHIC_S
    elif scene.get("type") not in NON_CARD_TYPES or scene.get("draw") or _is_guess(scene):   # #901: nét vẽ / đoán cần giữ để đọc
        maximum = MAX_CARD_S
    if duration < minimum or duration > maximum:
        errors.append(_issue(ch, index, scene, f"thời lượng {duration:.2f}s ngoài [{minimum:.1f}s, {maximum:.1f}s]"))


def _validate_ledger(ch: str, index: int, scene: dict[str, Any], theme: str | None, errors: list[str]) -> None:
    if scene.get("type") != "ledger":
        return
    row_height, limit, caps_top = LEDGER_LIMITS.get(theme or "", LEDGER_LIMITS["default"])
    count = len(scene.get("rows") or []) + (1 if scene.get("total") else 0)
    if count > limit:
        errors.append(_issue(ch, index, scene, f"ledger có {count} dòng (rows + total), tối đa {limit}; CSS row {row_height}px, #caps y={caps_top}px"))


def validate_topic(
    chapters: Iterable[tuple[str, list[dict[str, Any]]]], imgs: dict[str, Any] | None = None, theme: str | None = None,
    check_scenes: bool = True, check_unused: bool = True,
) -> dict[str, Any]:
    """Validate planned or raw scenes; return machine-readable errors/warnings."""
    errors: list[str] = []
    warnings: list[str] = []
    uses: Counter[str] = Counter()
    for ch, scenes in chapters:
        for index, scene in enumerate(scenes):
            if not isinstance(scene, dict):
                errors.append(f"{ch}#{index} ?: cảnh phải là object")
                continue
            if check_scenes:
                typ = scene.get("type")
                if typ not in SCENE_KEYS:
                    warnings.append(_issue(ch, index, scene, "loại cảnh do theme/engine ngoài casewide.js; chưa đủ chứng cứ để kiểm key"))
                else:
                    allowed = COMMON | SCENE_KEYS[typ]
                    for key in scene:
                        if key not in allowed:
                            errors.append(_issue(ch, index, scene, f"key {key!r} không được engine đọc"))
                _validate_types(ch, index, scene, errors)
                _validate_draw(ch, index, scene, errors)
                _validate_guess(ch, index, scene, errors)
                _validate_kinetic(ch, index, scene, errors)
                _validate_duration(ch, index, scene, errors)
                _validate_cine(ch, index, scene, errors)
                _validate_ledger(ch, index, scene, theme, errors)
            refs = list(_image_refs(scene))
            uses.update(refs)
            if imgs is not None:   # GH-190: ảnh dùng trong cảnh mà spec.imgs không khai báo -> render đứng hình (Bao Thanh Thiên ch13, 185 s)
                for key in dict.fromkeys(refs):
                    if key not in imgs:
                        errors.append(_issue(ch, index, scene, f"ảnh {key!r} chưa khai báo trong spec.imgs"))
        if check_scenes:
            errors.extend(_guess_unrevealed(ch, scenes))
    declared = set((imgs or {}).keys())
    for key in (sorted(declared - set(uses)) if check_unused else []):   # chạy từng phần chương: không kết luận 'không dùng'
        errors.append(f"spec.imgs: ảnh {key!r} không có cảnh nào dùng")
    counts = Counter()
    for message in errors:
        if "thời lượng" in message:
            counts["A7"] += 1
        elif "ledger có" in message:
            counts["A9"] += 1
        elif message.startswith("spec.imgs") or "ảnh " in message and ("không có cảnh" in message or "chưa khai báo" in message):
            counts["A8"] += 1
        else:
            counts["A1"] += 1
    return {"errors": errors, "warnings": warnings, "counts": dict(counts), "image_uses": dict(uses)}


def _read_case(path: Path) -> dict[str, Any] | None:
    try:
        raw = path.read_text(encoding="utf-8")
        return json.loads(raw.split("=", 1)[1].strip().rstrip(";"))
    except (OSError, IndexError, json.JSONDecodeError):
        return None


def audit_topic(topic_dir: Path, output_root: Path) -> dict[str, Any]:
    """Audit source keys plus any already-built plans; never writes files."""
    spec = json.loads((topic_dir / "spec.json").read_text(encoding="utf-8"))
    theme = spec.get("theme") or {"MIM": "lab", "CK": "chart"}.get(spec.get("channel", "CL"))
    raw_chapters = []
    for path in sorted(topic_dir.glob("ch*.json")):
        raw_chapters.append((path.stem, json.loads(path.read_text(encoding="utf-8")).get("scenes") or []))
    # ``plan()`` resolves and renames cue aliases (for example hitAt -> at).
    # Only audit declarations in source scenes; validate the contract on the
    # exact planned scene dictionaries that the engine will receive.
    source = validate_topic(raw_chapters, spec.get("imgs") or {}, theme, check_scenes=False)
    planned_chapters = []
    for chapter, _ in raw_chapters:
        case = _read_case(output_root / topic_dir.name / chapter / "data.js")
        if case:
            planned_chapters.append((chapter, case.get("scenes") or []))
    planned = validate_topic(planned_chapters, None, theme)
    errors = source["errors"] + planned["errors"]
    counts = Counter(source["counts"])
    counts.update(planned["counts"])
    return {
        "topic": topic_dir.name,
        "channel": spec.get("channel", "CL"),
        "chapters": len(raw_chapters),
        "planned_chapters": len(planned_chapters),
        "errors": errors,
        "warnings": source["warnings"] + planned["warnings"],
        "counts": {rule: counts.get(rule, 0) for rule in ("A1", "A7", "A8", "A9")},
    }


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    parser = argparse.ArgumentParser(description="Audit Long scene parameters without rendering")
    parser.add_argument("topics", nargs="*", help="topic directory names")
    parser.add_argument("--all", action="store_true", help="audit all MIM and CK topics")
    parser.add_argument("--cl", nargs="*", default=[], help="additional CL topic names")
    args = parser.parse_args(argv)
    if not args.all and not args.topics and not args.cl:
        parser.error("pass topics, --all, or --cl")
    root = Path(__file__).resolve().parents[2]
    data_root, output_root = root / "data" / "long", root / "output" / "long"
    names = list(args.topics) + list(args.cl)
    if args.all:
        names += [p.name for p in data_root.iterdir() if p.is_dir() and (p / "spec.json").is_file()
                  and p.name.startswith(("mim-", "ck-"))]
    results = [audit_topic(data_root / name, output_root) for name in sorted(set(names))]
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 1 if any(result["errors"] for result in results) else 0


if __name__ == "__main__":  # pragma: no cover - exercised as a production CLI
    raise SystemExit(main())


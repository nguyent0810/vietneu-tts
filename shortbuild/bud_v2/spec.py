"""Spec của một Short BUD v2 (khuôn PO duyệt 12/12/2026) và các kiểm tĩnh trước khi tốn TTS/render.

Spec là dict/JSON. Ví dụ đầy đủ: `shortbuild/bud_v2/examples/demo_voi_chua.json`.

Khoá bắt buộc: id, day, slot (UTC, HH:MM), title, script (list câu; **từ khoá** tô vàng trên phụ đề, TTS bỏ dấu **),
scenes (list cảnh: image hoặc clip + at), end_card (question, a, b), packaging.source.

Đường dẫn ảnh/clip/nhạc: tuyệt đối thì dùng nguyên; tương đối thì thử theo thư mục chứa spec trước, rồi theo GỐC REPO
CỦA CODE ĐANG CHẠY (`shortbuild/bud_v2` nằm ở đâu thì gốc ở đó). Chạy từ một git worktree thì `output/...` và `bgm/...`
(gitignore) không có trong worktree -> ghi đường dẫn tuyệt đối tới repo chính.

Lớp vẽ đè (tuỳ chọn, mỗi cảnh): `scenes[i].overlays` = list nét vẽ tay hiện lên trên hình (dưới phụ đề):

    {"type": "circle",  "at": 0.6, "box": [x, y, w, h]}            # vòng đỏ tự vẽ quanh hộp (hoặc "point": [x, y], "r": 0.12)
    {"type": "strike",  "at": {"cue": "phép lạ"}, "from": [x, y], "to": [x, y]}   # gạch ngang (nét kẻ ra)
    {"type": "arrow",   "at": 1.2, "from": [x, y], "to": [x, y]}    # mũi tên kẻ từ from tới to
    {"type": "sticker", "at": {"line": 2, "word": 1}, "text": "Hoá ra…", "pos": [x, y], "tone": "red"}  # nhãn bật ra

- Toạ độ chuẩn hoá theo KHUNG HÌNH 1080×1920 (0..1, gốc trên-trái), không theo ảnh (ảnh còn đang chạy chuyển động).
- `at`: số = giây tính từ đầu cảnh (cảnh theo spec, gồm cả các khung reframe); {"cue": "từ"} = từ đầu tiên khớp kể từ
  đầu cảnh; {"line", "word"|"cue"} hoặc [câu, từ] = mốc từ như `scenes[].at`. Mốc phải rơi trong cảnh.
- Hiện tới lần cắt kế tiếp (hết khung đang chiếu); `hold` (giây, ≥ 0,5) để tắt sớm hơn.
- Vùng an toàn: y trong 0,10–0,80, x trong 0,04–0,96, KHÔNG chạm dải phụ đề y 0,52–0,66 (builder dừng nếu vi phạm).
- sticker: ≤ 3 từ, ≤ 16 ký tự; tone red | yellow | green (mặc định red); cùng luật chữ trên hình (không ghi công).
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

TITLE_MAX = 35
LABEL_MAX_CHARS = 22
LABEL_MAX_WORDS = 4
MOTIONS = ("push_in", "pull_out", "pan_left", "pan_right", "tilt_up", "tilt_down", "punch_in")
TRANSITIONS = ("cut", "whip", "auto")
OVERLAY_TYPES = ("circle", "strike", "arrow", "sticker")
STICKER_TONES = ("red", "yellow", "green")
STICKER_MAX_CHARS, STICKER_MAX_WORDS = 16, 3
SAFE_X = (0.04, 0.96)
SAFE_Y = (0.10, 0.80)          # trên: dưới pill nhãn; dưới: chừa nút/tiêu đề của trình phát Shorts
CAPTION_BAND = (0.52, 0.66)    # dải phụ đề (tâm 0,58 H, chữ ≤ 135 px + viền): nét vẽ không được đè
CIRCLE_PAD = 0.065             # vòng vẽ tay to hơn hộp ~6% mỗi chiều (shortbuild.bud_v2.compose.circle_path)
STICKER_PX = 64
STICKER_TILT_DEG = 6           # compose.overlay_html xoay −6° / 5°
STICKER_POP = 1.05
STROKE_PX = 15                 # compose.STROKE
LINE_BOW = {"strike": 0.025, "arrow": 0.04}   # độ cong nét kẻ tay (compose.line_path)
ARROW_HEAD_PX = 58

# Chữ trên hình không được ghi công / tên công cụ AI (luật 04/11) — cùng tinh thần shortbuild.guards._CREDIT.
_CREDIT = re.compile(r"\b(?:credit|credits|generated\s+by|made\s+with|chatgpt|grok|grokbot|midjourney|dall-?e|"
                     r"stable\s+diffusion|openai|gemini|google\s+flow|veo|ảnh\s+(?:minh\s+hoạ\s+)?ai|ảnh\s+ai)\b", re.IGNORECASE)
# Số hiệu kinh dài trên hình (vd "Tương Ưng 1.38", "Trường Bộ 30", "J 407", "Ud 4.5", "số 30"): để trong mô tả.
# "a.b" chỉ tính khi phần sau dấu chấm có 1–2 chữ số: số ngăn nghìn kiểu Việt ("2.500 năm", "84.000 pháp môn") không bị chặn.
_SUTTA_NO = re.compile(
    r"(?:(?<![\d.])\d{1,3}\s*[.:]\s*\d{1,2}\b(?![.\d]))|"
    r"(?:\b(?:trường\s+bộ|trung\s+bộ|tương\s+ưng|tăng\s+chi|tiểu\s+bộ|phật\s+tự\s+thuyết|pháp\s+cú|tiền\s+thân|"
    r"jātaka|jataka|dn|mn|sn|ud|dhp|snp|ja?)\s*(?:số\s*)?\d+)|(?:\bkinh\s+số\s+\d+)", re.IGNORECASE)


class SpecError(ValueError):
    """Spec sai khuôn v2 — dừng trước khi tốn TTS/render."""


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "")


def title_errors(title: str, limit: int = TITLE_MAX) -> list[str]:
    """Tiêu đề ≤35 ký tự (số liệu 12/12: ≤35 ký tự 881 view, >50 ký tự 360), không số hiệu kinh, không tên công cụ."""
    t = nfc(title).strip()
    out = []
    if not t:
        out.append("tiêu đề trống")
    elif len(t) > limit:
        out.append(f"tiêu đề {len(t)} ký tự > {limit}: {t!r}")
    if _SUTTA_NO.search(t):
        out.append(f"tiêu đề có số hiệu kinh: {t!r}")
    if _CREDIT.search(t):
        out.append(f"tiêu đề có tên công cụ/ghi công: {t!r}")
    return out


def onscreen_text_errors(text: str, where: str) -> list[str]:
    """Chữ sẽ lên hình (phụ đề, nhãn, thẻ kết): không credit/tên công cụ AI, không số hiệu kinh dài."""
    plain = nfc(re.sub(r"\*\*", "", text or ""))
    out = []
    if _CREDIT.search(plain):
        out.append(f"{where}: chữ trên hình có ghi công/tên công cụ: {plain!r}")
    if _SUTTA_NO.search(plain):
        out.append(f"{where}: chữ trên hình có số hiệu kinh (để trong mô tả): {plain!r}")
    return out


def _at(raw, n_lines: int, where: str) -> dict:
    """Chuẩn hoá mốc cảnh: 2 | [2, 4] | {"line": 2, "word": 4} | {"line": 2, "cue": "Kosambi"}."""
    if isinstance(raw, bool):
        raise SpecError(f"{where}: at không hợp lệ: {raw!r}")
    if isinstance(raw, int):
        at = {"line": raw, "word": 0}
    elif isinstance(raw, (list, tuple)) and len(raw) == 2 and all(isinstance(x, int) for x in raw):
        at = {"line": raw[0], "word": raw[1]}
    elif isinstance(raw, dict) and isinstance(raw.get("line"), int):
        at = {"line": raw["line"], "word": int(raw.get("word", 0))}
        if raw.get("cue"):
            at["cue"] = str(raw["cue"])
    else:
        raise SpecError(f"{where}: at phải là số câu, [câu, từ] hoặc {{line, word|cue}}: {raw!r}")
    if not 0 <= at["line"] < n_lines:
        raise SpecError(f"{where}: câu {at['line']} ngoài kịch bản ({n_lines} câu)")
    if at["word"] < 0:
        raise SpecError(f"{where}: chỉ số từ âm")
    return at


def _pt(v) -> bool:
    return (isinstance(v, (list, tuple)) and len(v) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool)
                                                                   for x in v) and all(0 <= float(x) <= 1 for x in v))


def _overlay_at(raw, n_lines: int, where: str) -> dict:
    """Mốc nét vẽ: số giây trong cảnh -> {"sec"}; {"cue"} -> từ khớp kể từ đầu cảnh; còn lại như mốc cảnh."""
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        if raw < 0:
            raise SpecError(f"{where}: at (giây trong cảnh) âm: {raw!r}")
        return {"sec": float(raw)}
    if isinstance(raw, dict) and "sec" in raw and not ({"line", "cue"} & raw.keys()):   # đã chuẩn hoá (gọi lại validate)
        return _overlay_at(raw["sec"], n_lines, where)
    if isinstance(raw, dict) and "line" not in raw:
        if not isinstance(raw.get("cue"), str) or not raw["cue"].strip():
            raise SpecError(f"{where}: at phải là giây, {{cue}}, {{line, word|cue}} hoặc [câu, từ]: {raw!r}")
        return {"cue": str(raw["cue"])}
    return _at(raw, n_lines, where)


def overlay_bbox(ov: dict) -> tuple[float, float, float, float]:
    """Hộp bao (x0, y0, x1, y1) chuẩn hoá mà nét vẽ chiếm trên khung (đã gồm độ to của nét/vòng vẽ tay)."""
    import math

    from .captions import H, W, text_width
    t = ov["type"]
    half_stroke = (STROKE_PX + 10) / 2                      # nét bóng dưới dày hơn nét đỏ 10 px
    if t == "circle":
        x, y, w, h = ov["box"]
        px, py = w * CIRCLE_PAD + half_stroke / W, h * CIRCLE_PAD + half_stroke / H
        return x - px, y - py, x + w + px, y + h + py
    if t in ("strike", "arrow"):
        (ax, ay), (bx, by) = ov["from"], ov["to"]
        ln = math.hypot((bx - ax) * W, (by - ay) * H)
        pad = half_stroke + 0.5 * ln * LINE_BOW[t]          # Bezier bậc 2 lệch tối đa nửa độ lệch điểm điều khiển
        if t == "arrow":
            pad += ARROW_HEAD_PX
        return min(ax, bx) - pad / W, min(ay, by) - pad / H, max(ax, bx) + pad / W, max(ay, by) + pad / H
    cx, cy = ov["pos"]
    text = nfc(ov["text"]).upper()
    # hộp sticker (compose.CSS .stk): chữ + letter-spacing .02em, padding 32/18, viền 5; xoay tối đa STICKER_TILT_DEG,
    # bật ra bằng back.out (vượt ~5%)
    bw = text_width(text, STICKER_PX) + 0.02 * STICKER_PX * len(text) + 2 * 32 + 2 * 5
    bh = STICKER_PX + 2 * 18 + 2 * 5
    a = math.radians(STICKER_TILT_DEG)
    hw = (bw / 2 * math.cos(a) + bh / 2 * math.sin(a)) * STICKER_POP
    hh = (bw / 2 * math.sin(a) + bh / 2 * math.cos(a)) * STICKER_POP
    return cx - hw / W, cy - hh / H, cx + hw / W, cy + hh / H


def overlay_errors(ov: dict, where: str) -> list[str]:
    """Kiểm hình học + chữ của một nét vẽ đã chuẩn hoá (vùng an toàn, không đè phụ đề)."""
    errs = []
    x0, y0, x1, y1 = overlay_bbox(ov)
    if x0 < SAFE_X[0] - 1e-9 or x1 > SAFE_X[1] + 1e-9 or y0 < SAFE_Y[0] - 1e-9 or y1 > SAFE_Y[1] + 1e-9:
        errs.append(f"{where}: ra ngoài vùng an toàn (x {SAFE_X}, y {SAFE_Y}): hộp "
                    f"[{x0:.2f}, {y0:.2f}, {x1:.2f}, {y1:.2f}]")
    if y0 < CAPTION_BAND[1] and y1 > CAPTION_BAND[0]:
        errs.append(f"{where}: đè dải phụ đề y {CAPTION_BAND} (hộp y {y0:.2f}–{y1:.2f}) — đặt cao hơn hoặc thấp hơn")
    return errs


def _overlay(raw, n_lines: int, where: str) -> tuple[dict | None, list[str]]:
    if not isinstance(raw, dict):
        return None, [f"{where}: phải là object"]
    ov = dict(raw)
    t = ov.get("type")
    if t not in OVERLAY_TYPES:
        return None, [f"{where}: type {t!r} không có (chọn {OVERLAY_TYPES})"]
    errs = []
    try:
        ov["at"] = _overlay_at(ov.get("at"), n_lines, where)
    except SpecError as exc:
        errs.append(str(exc))
    if ov.get("hold") is not None:
        h = ov["hold"]
        if isinstance(h, bool) or not isinstance(h, (int, float)) or h < 0.5:
            errs.append(f"{where}: hold phải là số giây ≥ 0,5: {h!r}")
    if t == "circle":
        if "box" in ov:
            b = ov["box"]
            if not (isinstance(b, list) and len(b) == 4 and _pt(b[:2]) and _pt(b[2:]) and b[2] > 0 and b[3] > 0
                    and b[0] + b[2] <= 1 and b[1] + b[3] <= 1):
                return None, errs + [f"{where}: box phải là [x, y, w, h] trong 0..1: {b!r}"]
        elif _pt(ov.get("point")):
            r = ov.get("r", 0.12)
            if isinstance(r, bool) or not isinstance(r, (int, float)) or not 0.03 <= r <= 0.4:
                return None, errs + [f"{where}: r (bán kính theo bề ngang) phải 0,03–0,4: {r!r}"]
            from .captions import H, W
            ry = r * W / H
            ov["box"] = [round(ov["point"][0] - r, 4), round(ov["point"][1] - ry, 4), round(2 * r, 4), round(2 * ry, 4)]
        else:
            return None, errs + [f"{where}: circle cần box [x, y, w, h] hoặc point [x, y]"]
    elif t in ("strike", "arrow"):
        if not (_pt(ov.get("from")) and _pt(ov.get("to"))):
            return None, errs + [f"{where}: {t} cần from và to là [x, y] trong 0..1"]
        if abs(ov["from"][0] - ov["to"][0]) * 1080 + abs(ov["from"][1] - ov["to"][1]) * 1920 < 80:
            errs.append(f"{where}: {t} quá ngắn (< 80 px)")
    else:
        raw_text = ov.get("text")
        text = nfc(raw_text).strip() if isinstance(raw_text, str) else ""
        if not text:
            return None, errs + [f"{where}: sticker cần text là chuỗi không rỗng"]
        if len(text) > STICKER_MAX_CHARS or len(text.split()) > STICKER_MAX_WORDS:
            errs.append(f"{where}: sticker quá dài (≤{STICKER_MAX_WORDS} từ, ≤{STICKER_MAX_CHARS} ký tự): {text!r}")
        errs += onscreen_text_errors(text, where)
        ov["text"] = text
        ov.setdefault("tone", "red")
        if ov["tone"] not in STICKER_TONES:
            errs.append(f"{where}: tone {ov['tone']!r} không có (chọn {STICKER_TONES})")
        if not _pt(ov.get("pos")):
            return None, errs + [f"{where}: sticker cần pos [x, y] trong 0..1"]
    errs += overlay_errors(ov, where)
    return ov, errs


def validate(spec: dict, *, check_files: bool = True) -> dict:
    """Kiểm + chuẩn hoá spec. Trả spec mới (không sửa spec vào). Lỗi gộp một lần trong SpecError."""
    s = json.loads(json.dumps(spec, ensure_ascii=False))
    errs: list[str] = []
    for k in ("id", "day", "slot", "title", "script", "scenes", "end_card"):
        if not s.get(k):
            errs.append(f"thiếu khoá {k}")
    if errs:
        raise SpecError("; ".join(errs))
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(s["day"])):
        errs.append(f"day phải dạng YYYY-MM-DD: {s['day']!r}")
    if not re.fullmatch(r"\d{2}:\d{2}", str(s["slot"])):
        errs.append(f"slot (UTC) phải dạng HH:MM: {s['slot']!r}")
    script = s["script"]
    if not isinstance(script, list) or not all(isinstance(x, str) and x.strip() for x in script):
        raise SpecError("script phải là list câu không rỗng")
    errs += title_errors(s["title"])
    for i, line in enumerate(script):
        errs += onscreen_text_errors(line, f"câu {i + 1}")
    s.setdefault("series", "bud")
    s.setdefault("lane", "bud_v2")
    s.setdefault("style", "v2_scenes")
    s.setdefault("batch_id", "bud_v2")
    pkg = s.setdefault("packaging", {})
    if not str(pkg.get("source", "")).strip():
        errs.append("packaging.source bắt buộc (BUD: nguồn kinh nằm ở mô tả)")
    scenes = s["scenes"]
    if not isinstance(scenes, list) or not scenes:
        raise SpecError("scenes phải là list không rỗng")
    for i, sc in enumerate(scenes):
        where = f"cảnh {i + 1}"
        media = sc.get("image") or sc.get("clip")
        if not media:
            errs.append(f"{where}: cần image hoặc clip")
        elif check_files and not Path(media).is_file():
            errs.append(f"{where}: không thấy file {media}")
        try:
            sc["at"] = _at(sc.get("at", 0 if i == 0 else None), len(script), where)
        except SpecError as exc:
            errs.append(str(exc))
        sc.setdefault("motion", MOTIONS[i % 4])
        if sc["motion"] not in MOTIONS:
            errs.append(f"{where}: motion {sc['motion']!r} không có (chọn {MOTIONS})")
        sc.setdefault("transition", "auto")
        if sc["transition"] not in TRANSITIONS:
            errs.append(f"{where}: transition {sc['transition']!r} không có (chọn {TRANSITIONS})")
        if sc.get("label") is not None:
            lab = nfc(sc["label"]).strip()
            if len(lab) > LABEL_MAX_CHARS or len(lab.split()) > LABEL_MAX_WORDS:
                errs.append(f"{where}: nhãn pill quá dài (≤{LABEL_MAX_WORDS} từ, ≤{LABEL_MAX_CHARS} ký tự): {lab!r}")
            errs += onscreen_text_errors(lab, f"{where} nhãn")
        focus = sc.setdefault("focus", [0.5, 0.45])
        if not (isinstance(focus, list) and len(focus) == 2 and all(0 <= float(v) <= 1 for v in focus)):
            errs.append(f"{where}: focus phải là [x, y] trong 0..1")
        ovs = sc.get("overlays")
        if ovs is not None:
            if not isinstance(ovs, list):
                errs.append(f"{where}: overlays phải là list")
                sc["overlays"] = []
            else:
                norm = []
                for k, raw in enumerate(ovs):
                    ov, oe = _overlay(raw, len(script), f"{where} nét {k + 1}")
                    errs += oe
                    if ov is not None:
                        norm.append(ov)
                sc["overlays"] = norm
    if scenes and isinstance(scenes[0].get("at"), dict) and ((scenes[0]["at"]["line"], scenes[0]["at"]["word"]) != (0, 0) or scenes[0]["at"].get("cue")):
        errs.append("cảnh 1 phải bắt đầu ở câu 0 từ 0 (giây 0 là hình gây chú ý)")
    card = s["end_card"]
    for k in ("question", "a", "b"):
        if not str(card.get(k, "")).strip():
            errs.append(f"end_card.{k} bắt buộc")
        else:
            errs += onscreen_text_errors(card[k], f"end_card.{k}")
    card.setdefault("seconds", 2.6)
    if not 2.0 <= float(card["seconds"]) <= 3.0:
        errs.append(f"end_card.seconds phải 2–3 s: {card['seconds']}")
    audio = s.setdefault("audio", {})
    audio.setdefault("music", "auto")
    audio.setdefault("ambience", "bowl")
    audio.setdefault("whoosh_every", 3)
    we = audio["whoosh_every"]
    if isinstance(we, bool) or not isinstance(we, int) or we < 0:
        errs.append(f"audio.whoosh_every phải là số nguyên ≥ 0 (0 = không whip): {we!r}")
    music = audio["music"]
    if check_files and isinstance(music, str) and music not in ("auto", "none") and not Path(music).is_file():
        errs.append(f"audio.music: không thấy file {music} (đường dẫn tương đối tính theo gốc repo đang chạy; "
                    f"trong worktree hãy ghi đường dẫn tuyệt đối)")
    if errs:
        raise SpecError(f"{s.get('id', '<spec>')}: " + " | ".join(errs))
    return s


def resolve_media(rel: str, spec_dir: Path, root: Path) -> str:
    """Đường dẫn tương đối: thử theo thư mục spec trước, rồi theo gốc repo (`root`) — ví dụ `output/cl_staging/...`."""
    if Path(rel).is_absolute():
        return rel
    for base in (spec_dir, root):
        cand = (base / rel).resolve()
        if cand.exists():
            return str(cand)
    return str((root / rel).resolve())


def load(path: Path, *, check_files: bool = True, root: Path | None = None) -> dict:
    p = Path(path)
    root = root or Path(__file__).resolve().parents[2]
    spec = json.loads(p.read_text(encoding="utf-8"))
    for sc in spec.get("scenes", []):
        for k in ("image", "clip"):
            if sc.get(k):
                sc[k] = resolve_media(sc[k], p.parent, root)
    audio = spec.get("audio") or {}
    if isinstance(audio.get("music"), str) and audio["music"] not in ("auto", "none"):
        audio["music"] = resolve_media(audio["music"], p.parent, root)
    return validate(spec, check_files=check_files)

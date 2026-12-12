"""Spec của một Short BUD v2 (khuôn PO duyệt 12/12/2026) và các kiểm tĩnh trước khi tốn TTS/render.

Spec là dict/JSON. Ví dụ đầy đủ: `shortbuild/bud_v2/examples/demo_voi_chua.json`.

Khoá bắt buộc: id, day, slot (UTC, HH:MM), title, script (list câu; **từ khoá** tô vàng trên phụ đề, TTS bỏ dấu **),
scenes (list cảnh: image hoặc clip + at), end_card (question, a, b), packaging.source.

Đường dẫn ảnh/clip/nhạc: tuyệt đối thì dùng nguyên; tương đối thì thử theo thư mục chứa spec trước, rồi theo GỐC REPO
CỦA CODE ĐANG CHẠY (`shortbuild/bud_v2` nằm ở đâu thì gốc ở đó). Chạy từ một git worktree thì `output/...` và `bgm/...`
(gitignore) không có trong worktree -> ghi đường dẫn tuyệt đối tới repo chính.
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

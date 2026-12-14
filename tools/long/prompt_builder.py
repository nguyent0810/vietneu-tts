"""Prompt ảnh EN tất định từ shotlist (PR2, 29/11): bible + template theo VAI, không chép câu lời đọc cho vai không người.

Khuôn: [Setting (token bible)] [cast — chỉ CHAR/REACT/INSERT] [template vai + khoảnh khắc/đạo cụ] [phong cách] [cấm].
Vai không người (ESTAB/SYMBOL/PLACE/BREATH/CALLBACK) luôn có "No people…"; không dùng câu khuôn "Show Vietnamese people"
(câu đó làm `long_media_mix.prompt_query` loại mọi prompt D25). Tên ảnh theo beat: `ai_b001`… (không đụng `ai_NN` theo câu).
`shot_en` của beat (LLM, PR7) nếu có sẽ thay phần khoảnh khắc; code không bịa mô tả nhân vật — chỉ xưng hô → tuổi/giới.
"""
from __future__ import annotations

import re

PERSON_ROLES = {"CHAR", "REACT", "INSERT"}
IMAGE_SOURCES = {"ai", "flow"}
STYLE = "Cinematic realistic documentary still, 16:9, warm natural light, restrained colors, realistic photography."
NO_PEOPLE = "No people, no faces."
PRON_EN = {"ông": "elderly Vietnamese man", "bà": "elderly Vietnamese woman", "bác": "older Vietnamese man",
           "chú": "middle-aged Vietnamese man", "cô": "Vietnamese woman", "chị": "Vietnamese woman",
           "anh": "young Vietnamese man", "cậu": "young Vietnamese man", "thầy": "Vietnamese master", "cụ": "very old Vietnamese elder"}
PROP_EN = {"tờ lịch": "wall calendar with crossed-out days", "mảnh phấn": "tailor's chalk", "cuốn sổ": "small notebook",
           "cốc nước": "glass of water", "ghế đẩu": "wooden stool", "cuộn bản vẽ": "rolled drawing", "bản vẽ": "drawing sheet",
           "máy may": "old sewing machine", "ngọn đèn": "lamp", "cây bút": "pen", "tờ giấy": "sheet of paper", "chén trà": "cup of tea",
           "bát hương": "incense bowl", "lư hương": "incense burner", "la bàn": "feng shui compass", "thước": "tape measure",
           "chìa khóa": "bunch of metal door keys", "phong bì": "envelope", "bàn thờ": "ancestral altar", "cửa sổ": "window", "điện thoại": "phone",
           "tấm ảnh": "old photograph", "lá thư": "letter", "chiếc nhẫn": "ring", "hộp gỗ": "wooden box", "bình hoa": "vase",
           "nén hương": "incense stick", "cái mõ": "wooden fish", "chuông": "small brass bell", "bát": "bowl"}
TEMPLATES = {
    "ESTAB": "Wide establishing shot of the setting, no person in focus; {props}; the place and the light tell this moment: {moment}.",
    "CHAR": "Medium shot of {cast}; candid moment: {moment}.",
    "REACT": "Close-up on the face of {cast}, a held reaction: {moment}.",
    "INSERT": "Extreme close-up of {props}, hands only, face not visible; moment: {moment}.",
    "SYMBOL": "Symbolic still life for the idea \"{moment}\"; objects and light only.",
    "PLACE": "Documentary b-roll of the wider place around the setting, {props}, no person in focus; cue: {moment}.",
    "BREATH": "Quiet atmospheric detail of the setting, {props}, slow and calm; cue: {moment}.",
    "CALLBACK": "Close-up of {motif}, from a new angle not used before, as a visual motif; cue: {moment}.",
}
RESHOOT = {
    "ESTAB": ["Reshoot from the opposite side of the room, different lens", "Reshoot as exterior view through the doorway"],
    "CHAR": ["Reshoot as over-the-shoulder medium shot from behind the other character", "Reshoot as a wide shot from across the room"],
    "REACT": ["Reshoot as profile close-up, rack focus", "Reshoot reflected in a window or mirror"],
    "INSERT": ["Reshoot as top-down close-up of the object on the table", "Reshoot as macro detail with shallow depth of field"],
    "SYMBOL": ["Reshoot with a different symbolic object, same idea", "Reshoot at a different time of day"],
    "PLACE": ["Reshoot from street level, different direction", "Reshoot as high-angle view"],
    "BREATH": ["Reshoot as a single detail in soft focus", "Reshoot looking out of the window"],
    "CALLBACK": ["Reshoot the motif from the opposite angle", "Reshoot the motif in a different light"],
}
GENERIC_RESHOOT = ["Reshoot with distinct framing and a different angle", "Reshoot as a tighter detail, no repetition of the previous frame"]


def image_name(beat: dict) -> str:
    return f"ai_b{int(beat['b']):03d}"


def bible_token(sl: dict) -> str:
    """Dòng Setting — có mặt trong mọi prompt; lint kiểm bằng chuỗi này. Tên nhân vật bị bỏ (world VN là câu mở)."""
    bible = sl.get("bible") or {}
    world = (bible.get("world_en") or "").strip() or (bible.get("world") or "").strip()
    world = _strip_cast(world, list(bible.get("cast") or {}))   # cả world_en (LLM có thể nhắc tên)
    return f"Setting for this whole video: {world.rstrip('.')}"


def _cast_desc(name: str, bible: dict) -> str:
    desc = (bible.get("cast") or {}).get(name, "").strip()
    if desc:
        return f"{name.split()[-1]} ({desc})"
    pron = name.split()[0].lower() if " " in name else ""
    return f"{name.split()[-1]} ({PRON_EN.get(pron, 'Vietnamese adult')})"


def _strip_cast(text: str, cast: list[str]) -> str:
    out = text
    for c in cast:   # re.I: xưng hô viết hoa đầu câu ("Chú Hòa")
        out = re.sub(rf"(?<!\w){re.escape(c)}(?!\w)", "", out, flags=re.I)
        out = re.sub(rf"(?<!\w){re.escape(c.split()[-1])}(?!\w)", "", out)
    return re.sub(r"\s+", " ", out).strip(" ,.;")


def _props_en(lines_text: str, bible: dict) -> str:
    low = lines_text.lower()
    found = [PROP_EN[p] for p in bible.get("props", []) if p in PROP_EN and re.search(rf"(?<!\w){re.escape(p)}(?!\w)", low)]
    if not found:
        found = [PROP_EN[p] for p in bible.get("props", [])[:2] if p in PROP_EN]
    return ", ".join(dict.fromkeys(found)) or "the objects of the setting"


def build_prompt(sl: dict, beat: dict, script: list[str]) -> str:
    bible = sl.get("bible") or {}
    role = beat["role"]
    cast_all = list(bible.get("cast") or {})
    text = " ".join(re.sub(r"\*\*", "", script[n - 1]) for n in beat["lines"] if 0 < n <= len(script))
    moment = (beat.get("shot_en") or "").strip() or text
    if role not in PERSON_ROLES:
        moment = _strip_cast(moment, cast_all)
    slots = {
        "cast": " and ".join(_cast_desc(c, bible) for c in beat.get("cast") or []) or "the main person",
        "moment": moment,
        "props": _props_en(text, bible),
        "motif": PROP_EN.get(beat.get("motif", ""), beat.get("motif") or "the recurring object"),
    }
    parts = [bible_token(sl) + "."]
    if role in PERSON_ROLES and beat.get("cast"):
        parts.append("Cast (same person in every shot): " + "; ".join(_cast_desc(c, bible) for c in beat["cast"]) + ".")
    body = TEMPLATES.get(role, TEMPLATES["SYMBOL"]).format(**slots)
    if int(beat.get("reshoot_n") or 0) > 0:   # ảnh gần giống đã bị reshoot: đổi góc theo vai
        body = reshoot_prefix(role, int(beat["reshoot_n"])) + ". " + body
    parts.append(body)
    palette = bible.get("palette") or {}
    if palette.get("base"):
        parts.append(f"Palette: {palette['base']}; accent: {palette.get('accent', '')}; avoid: {palette.get('avoid', '')}.")
    parts.append(STYLE)
    if role not in PERSON_ROLES:
        parts.append(NO_PEOPLE)
    neg = ", ".join(bible.get("negative") or [])
    parts.append(f"No {neg}." if neg else "No text.")
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


def prompts_for(sl: dict, script: list[str]) -> dict[str, str]:
    """Câu lặp nguyên văn (vd "Nam mô A Di Đà Phật." nhiều lần) cho cùng prompt -> ảnh trùng: lần lặp thứ n thêm
    góc máy reshoot theo vai, hết góc thì đánh số biến thể (14/12, A Di Đà câu 1179/1193)."""
    out: dict[str, str] = {}
    seen: dict[str, int] = {}
    for b in sl.get("beats", []):
        if b.get("source") not in IMAGE_SOURCES:
            continue
        p = base = build_prompt(sl, b, script)
        n = seen.get(base, 0)
        if n:
            opts = RESHOOT.get(b.get("role"), GENERIC_RESHOOT)
            p = f"{opts[(n - 1) % len(opts)]}. {base}"
            if n > len(opts):
                p = f"{p} (variation {n})"
        seen[base] = n + 1
        out[image_name(b)] = p
    return out


def reshoot_prefix(role: str, n: int) -> str:
    opts = RESHOOT.get(role, GENERIC_RESHOOT)
    return opts[n % len(opts)]


def lint(sl: dict, prompts: dict[str, str]) -> list[str]:
    """Tối thiểu: mọi prompt có token bible; không lặp y hệt; tên nhân vật chỉ ở vai có người; vai không người có 'no people'."""
    errs: list[str] = []
    token = bible_token(sl)
    beats = {image_name(b): b for b in sl.get("beats", [])}
    cast_tokens = [c.split()[-1] for c in (sl.get("bible") or {}).get("cast") or {}]
    seen: dict[str, str] = {}
    for name, p in prompts.items():
        if token not in p:
            errs.append(f"{name}: thiếu token bible")
        if p in seen:
            errs.append(f"{name}: prompt lặp y hệt {seen[p]}")
        seen.setdefault(p, name)
        b = beats.get(name)
        if b and b["role"] not in PERSON_ROLES:
            leak = [c for c in cast_tokens if re.search(rf"(?<!\w){re.escape(c)}(?!\w)", p)]
            if leak:
                errs.append(f"{name}: vai {b['role']} không người nhưng có cast {leak}")
            if "no people" not in p.lower():
                errs.append(f"{name}: vai {b['role']} thiếu 'no people'")
    return errs

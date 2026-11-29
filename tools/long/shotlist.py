"""Shot list Long (PR1, 29/11): một bước duy nhất sinh từ kịch bản + factpack TRƯỚC khi tạo ảnh.

Đầu ra `output/cl_staging/long/shotlist/<id>.json` (cạnh plan, gitignored; không phụ thuộc `research/d25/`):
bible tối thiểu (bối cảnh, nhân vật, đạo cụ, màu, cấm, mô-típ) + beat 1–3 câu + VAI HÌNH + nguồn + quota theo giây.
Tất định: không LLM, không mạng. Chỗ cần LLM (mô tả EN) để trống và ghi ở `bible.llm_todo`.

Vai: ESTAB thiết lập cảnh · CHAR nhân vật hành động · INSERT cận vật/tay · REACT mặt/mắt · DATA dữ liệu factpack
· SYMBOL ẩn dụ · PLACE b-roll nơi chốn · KEY chữ khoá · QUOTE trích · CHAPTER thẻ chương · BREATH thở · CALLBACK mô-típ.
Luật cứng: câu 1 và câu đầu sau thẻ chương = ESTAB; câu có thuật ngữ factpack không bao giờ CHAR/REACT;
không 3 beat liên tiếp cùng vai; CHAR ≤ 35% số beat. PR1 chỉ sinh + in; render/bridge không đọc file này.

    .venv/bin/python tools/long/media_plan.py shotlist L_fs_d25_c27dan [--write]
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "output/cl_staging/long"
SCHEMA = ROOT / "library/schema/shotlist.json"

WORDS_PER_MIN = 185.0          # ước giọng Long (long-video §4c)
PAUSE_S = 0.5
BEAT_MAX_LINES = 3
BEAT_MAX_S = 12.0
RUN_MAX = 2
CHAR_MAX_SHARE = 0.35
ROLES = ("ESTAB", "CHAR", "INSERT", "REACT", "DATA", "SYMBOL", "PLACE", "KEY", "QUOTE", "CHAPTER", "BREATH", "CALLBACK")
SOURCES = ("ai", "flow", "pexels", "hf", "text", "chapter")
QUOTA_TARGET = {"ai": .55, "flow": .05, "pexels": .12, "hf": .15, "text": .08, "chapter": .05}   # flow = 4–6 clip × ~6 s (PO 20/11)
ROLE_SOURCE = {"ESTAB": "ai", "CHAR": "ai", "INSERT": "ai", "REACT": "ai", "CALLBACK": "ai", "SYMBOL": "ai",
               "DATA": "hf", "PLACE": "pexels", "BREATH": "pexels", "KEY": "text", "QUOTE": "text", "CHAPTER": "chapter"}
# Vai thay thế khi vi phạm run ≤2 hoặc trần CHAR (vai đích vẫn hợp lệ với câu có factpack).
RUN_ALT = {"CHAR": "INSERT", "INSERT": "SYMBOL", "REACT": "INSERT", "DATA": "KEY", "SYMBOL": "PLACE",
           "PLACE": "BREATH", "KEY": "DATA", "BREATH": "PLACE", "QUOTE": "KEY", "CALLBACK": "INSERT", "ESTAB": "PLACE"}
PALETTE = {"fs": {"base": "chàm đêm / vàng đèn ấm / trắng phấn", "accent": "son đỏ chỉ cho dấu gạch lịch và điểm dữ liệu",
                  "avoid": "teal-orange, neon, nắng trưa"},
           "bud": {"base": "nâu trầm / vàng nghệ / kem", "accent": "vàng nghệ, ánh nến", "avoid": "neon, nhịp gắt, đồ hiện đại"}}
NEGATIVE = ["legible text", "captions", "watermark", "letterbox bars", "extra limbs", "distorted hands"]
FACT_FIXED = ("thiên hà thủy", "tam tai", "thái tuế", "kim lâu", "hoang ốc", "nạp âm", "sao hạn", "tuổi mụ", "bản mệnh",
              "tam địa sát", "lục hoang ốc")
_PRONOUN = r"(?:ông|bà|anh|chị|cô|cậu|chú|bác|cháu|mẹ|bố|cha|con|em|thầy|vua|hoàng hậu|thái tử|nhà sư|đức phật|ngài)"
_CAST_RE = re.compile(r"\b(ông|bà|anh|chị|cô|cậu|chú|bác|thầy|cụ)\s+([A-ZÀ-Ỹ][a-zà-ỹ]+)\b", re.I)
_NAME_STOP = {"Tết", "Tam", "Thái", "Kim", "Hoang", "Thiên", "Năm", "Nhưng", "Cô", "Chú", "Còn", "Tối", "Trước", "Giờ", "Tháng",
              "Ngày", "Sang", "Cuối", "Nghe", "Gặp", "Bản", "Với", "Cả", "Hai", "Mấy", "Vậy", "Cứ", "Mà", "Và", "Rồi", "Đinh",
              "Bính", "Giáp", "Canh", "Nhâm", "Mậu", "Lục", "Lư", "Đại", "Tùng", "Thành", "Phật", "Ngài", "Nam", "Bắc",
              "Ất", "Kỷ", "Tân", "Quý", "Mộc", "Thủy", "Hỏa", "Thổ", "Địa", "Sát", "Tai", "Lâu", "Ốc", "Hà", "Ngũ", "Hành",
              "Tử", "Thê", "Tuế", "Đông", "Tây", "Thượng", "Hạ", "Âm", "Dương"}
_CHI = {"ty", "suu", "dan", "mao", "thin", "ngo", "mui", "than", "dau", "tuat", "hoi"}   # đã fold
PROPS = ("tờ lịch", "mảnh phấn", "cuốn sổ", "cốc nước", "ghế đẩu", "cuộn bản vẽ", "bản vẽ", "máy may", "ngọn đèn", "cây bút",
         "tờ giấy", "chén trà", "bát hương", "lư hương", "la bàn", "thước", "chìa khóa", "phong bì", "bàn thờ", "cửa sổ",
         "điện thoại", "tấm ảnh", "lá thư", "chiếc nhẫn", "hộp gỗ", "bình hoa", "nén hương", "cái mõ", "chuông", "bát")
_METAPHOR = re.compile(r"\b(giống như|tựa như|tựa|như là|ví như|gợi ra|hình dung|như một|chẳng khác)\b|\bnhư\s+\w+\s+\w+", re.I)
_QUOTE = re.compile(r"[“\"]|người xưa (?:luận|nói|dạy)|sách (?:xưa|cổ)|kinh\s+\w+\s+\d|phật dạy|theo lời", re.I)
_REACT = re.compile(r"ánh mắt|nheo mắt|nhíu mày|khựng lại|mắt (?:sáng|đỏ|ướt)|cười (?:hiền|khẽ|nhẹ|hớn)|hớn hở|thở dài|lặng đi|"
                    r"gật đầu|lắc đầu|ngẩng đầu|giọng (?:reo|run|chùng)|sững", re.I)
_INSERT = re.compile(r"\b(ôm|cầm|kẹp|lật|rót|gấp|đặt|chỉ vào|ngón tay|bàn tay|vuốt|mở ra|xếp|ghi|viết|gạch|đếm|lần giở|vò)\b", re.I)
_ESTAB = re.compile(r"\b(tối nay|đêm ấy|sáng hôm|buổi (?:tối|sáng|chiều|trưa)|giữa trưa|ngoài (?:sân|phố|ngõ|hiên)|trong (?:bếp|phòng|tiệm|chùa|nhà)|"
                    r"kéo ghế|ngồi (?:xuống|sát)|dưới ngọn đèn|trên (?:sân thượng|mái)|căn (?:nhà|phòng|bếp)|tiệm|cổng chùa|sân chùa)\b", re.I)
_PLACE = re.compile(r"nhiều (?:gia đình|người|nhà)|ai cũng|khắp nơi|cả làng|cả phố|ngoài đường|công trường|thợ xây|đội thợ|khách quen", re.I)
_DATA = re.compile(r"\b(?:19|20)\d{2}\b|tuổi mụ|nạp âm|sao (?:la hầu|kế đô|thái bạch|vân hớn|mộc đức|thủy diệu|thổ tú|thái dương|thái âm)|"
                   r"kim lâu|hoang ốc|tam tai|thái tuế|tam hợp|lục hợp|xung|bản mệnh|mệnh\s+\w+|tương sinh|tương khắc|khắc|sinh cho", re.I)
_BREATH = re.compile(r"^(trước hết|rồi|vậy là|thế là|còn|cuối cùng|sau đó|bây giờ|giờ thì|nghe xong)\b", re.I)


# ---------------- tiện ích ----------------
def fold(s: str) -> str:
    s = (s or "").lower().replace("đ", "d")
    s = unicodedata.normalize("NFD", s)
    return re.sub(r"\s+", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")).strip()


def is_heading(line: str) -> bool:
    s = str(line or "").strip()
    return s.startswith("**") and s.endswith("**") and s.count("**") == 2


def sha1_lines(lines) -> str:
    return hashlib.sha1("\n".join(str(x) for x in lines).encode("utf-8")).hexdigest()


def sha1_text(text: str) -> str:
    return hashlib.sha1((text or "").encode("utf-8")).hexdigest()


def plain(line: str) -> str:
    return re.sub(r"\*\*", "", str(line or "")).strip()


def est_duration(line: str) -> float:
    """Giây đọc ước theo số tiếng (không nội suy ký tự), tối thiểu 1 s, cộng nghỉ 0,5 s."""
    n = len(plain(line).split())
    return max(1.0, n / WORDS_PER_MIN * 60.0) + PAUSE_S


# ---------------- factpack ----------------
def factpack_terms(fact: str) -> set[str]:
    """Thuật ngữ (đã fold) mà câu nhắc tới thì là câu giải thích dữ liệu: cố định + ô bảng factpack (can chi, nạp âm, sao, hạn)."""
    terms = {fold(t) for t in FACT_FIXED}
    for line in (fact or "").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) >= 9 and re.match(r"\d{4}", cells[0]):        # bảng ngang nhiều năm sinh (c27*)
            picks = [cells[1], cells[3], cells[7], cells[8].split("(")[0]] + cells[5].split("/") + cells[6].split("/")
        elif len(cells) in (2, 3) and re.match(r"(can chi|sao|nạp âm|năm xét|kim lâu|hoang ốc|tam tai|thái tuế)", cells[0], re.I):
            picks = re.split(r"/|·", cells[1])                         # bảng dọc một năm sinh (2003, p1988)
        else:
            continue
        for c in picks:
            c = re.sub(r"\b\d{4}\b", "", c).strip(" .")
            if len(c) > 3 and fold(c) not in ("khong", "—", "co", "nam tuoi"):
                terms.add(fold(c))
    return terms


def fact_terms_in(line: str, terms: set[str]) -> list[str]:
    f = fold(plain(line))
    return [t for t in sorted(terms) if re.search(rf"(?<![a-z]){re.escape(t)}(?![a-z])", f)]


def has_fact_term(line: str, terms: set[str]) -> bool:
    return bool(fact_terms_in(line, terms))


# ---------------- bible ----------------
def cast_names(script: list[str], terms: set[str] | None = None) -> list[str]:
    """Nhân vật: `chú Hòa`, `cô Thảo`… + tên riêng đứng giữa câu ≥ 2 lần. Tất định, không bịa mô tả.
    Loại chữ nằm trong thuật ngữ factpack (Thiên Hà **Thủy**, Kim **Lâu**) và can/chi/ngũ hành."""
    def in_term(name: str) -> bool:
        f = fold(name)
        return f in _CHI or any(re.search(rf"(?<![a-z]){re.escape(f)}(?![a-z])", t) for t in (terms or ()))
    counts: Counter = Counter()
    for line in script:
        text = plain(line)
        for pron, name in _CAST_RE.findall(text):   # có xưng hô thì tin (chú Hòa dù "hoa" nằm trong Lư Trung Hỏa)
            if name[0].isupper() and name not in _NAME_STOP and fold(name) not in _CHI:
                counts[f"{pron.lower()} {name}"] += 1
        for m in re.finditer(r"(?<![.!?]\s)(?<!^)\b([A-ZÀ-Ỹ][a-zà-ỹ]{1,})\b", text):
            name = m.group(1)
            if name[0].isupper() and name not in _NAME_STOP and not in_term(name) and m.start() > 0:
                counts[name] += 1
    out: list[str] = []
    for key, n in counts.most_common():
        bare = key.split()[-1]
        if n >= 2 and not any(k.endswith(" " + bare) or k == bare for k in out):
            out.append(key)
    # Tên trần (Thảo) được thay bằng dạng có xưng hô nếu có (chú Hòa > Hòa).
    merged = []
    for k in out:
        if " " not in k and any(o.endswith(" " + k) for o in out):
            continue
        merged.append(k)
    return merged[:6]


def has_prop(line: str, prop: str) -> bool:
    """Khớp đạo cụ trên chữ còn dấu + biên từ (bỏ dấu thì "thước"↔"thuộc", "bát"↔"bất")."""
    return bool(re.search(rf"(?<!\w){re.escape(prop)}(?!\w)", plain(line).lower()))


def props_in(script: list[str]) -> list[tuple[str, list[int]]]:
    found: dict[str, list[int]] = {}
    for i, line in enumerate(script, 1):
        for p in PROPS:
            if has_prop(line, p):
                found.setdefault(p, []).append(i)
    return sorted(found.items(), key=lambda kv: (-len(kv[1]), kv[1][0]))


def build_bible(row: dict, script: list[str], first_estab: str, cast: list[str]) -> dict:
    series = str(row.get("series") or "fs").lower()
    props = props_in(script)
    motifs = [{"name": p.replace(" ", "_"), "prop": p, "lines": ls} for p, ls in props if len(ls) >= 2][:4]
    return {
        "world": plain(first_estab),
        "world_en": "",
        "cast": {name: "" for name in cast},
        "props": [p for p, _ in props][:8],
        "palette": PALETTE.get(series, PALETTE["fs"]),
        "negative": list(NEGATIVE) + (["daylight"] if re.search(r"tối|đêm", fold(first_estab)) else []),
        "motifs": motifs,
        "llm_todo": ["world_en", "cast descriptions (EN)", "beats[].shot_en"],
    }


# ---------------- vai ----------------
def classify_role(line: str, terms: set[str], cast: list[str], *, first: bool, motif_props: set[str]) -> tuple[str, str]:
    """(vai, lý do) cho MỘT câu, chưa xét ngữ cảnh. Thứ tự: thẻ chương > mở đoạn > factpack > chữ khoá > trích > …"""
    text = plain(line)
    f = fold(text)
    if is_heading(line):
        return "CHAPTER", "thẻ chương"
    if first:
        return "ESTAB", "câu đầu video/chương: mở bằng hình"
    facts = fact_terms_in(line, terms)
    if facts:
        if _METAPHOR.search(text) and not re.search(r"\b(?:19|20)\d{2}\b", text):
            return "SYMBOL", f"ẩn dụ cho thuật ngữ {facts[0]}"
        if "**" in line:
            return "KEY", f"chữ khoá đánh dấu + thuật ngữ {facts[0]}"
        return "DATA", f"thuật ngữ factpack: {', '.join(facts[:3])}"
    if "**" in line:
        return "KEY", "cụm đánh dấu **"
    if _QUOTE.search(text):
        return "QUOTE", "dấu hiệu trích dẫn"
    # Đại từ dò trên chữ còn dấu (bỏ dấu thì "còn"→"con", "cô"→"co" khớp nhầm); tên riêng dò trên bản fold.
    has_cast = any(fold(c.split()[-1]) in set(re.findall(r"\w+", f)) for c in cast) or bool(re.search(rf"\b{_PRONOUN}\b", text.lower()))
    if motif_props and any(has_prop(text, p) for p in motif_props) and not has_cast:
        return "CALLBACK", "mô-típ xuất hiện lại không kèm nhân vật"
    if _METAPHOR.search(text) and not has_cast:
        return "SYMBOL", "câu ẩn dụ/giải thích không có nhân vật"
    if _ESTAB.search(text) and not _INSERT.search(text):
        return "ESTAB", "nơi/giờ thiết lập cảnh"
    if _INSERT.search(text):
        return "INSERT", "tay + vật"
    if _REACT.search(text):
        return "REACT", "biểu cảm mặt/mắt"
    if _PLACE.search(text) and not has_cast:
        return "PLACE", "nơi chốn chung/b-roll"
    if _DATA.search(text) and not has_cast:
        return "DATA", "từ vựng số liệu (không có trong factpack: cần soát)"
    if has_cast:
        return "CHAR", "nhân vật hành động"
    if _BREATH.search(text) or len(text.split()) <= 8:
        return "BREATH", "câu chuyển ngắn"
    return "SYMBOL", "câu giải thích không nhân vật"


def _cast_in(line: str, cast: list[str]) -> list[str]:
    f = fold(plain(line))
    return [c for c in cast if fold(c.split()[-1]) in set(re.findall(r"\w+", f))]


def assign_roles(script: list[str], terms: set[str], cast: list[str], motif_props: set[str]) -> list[dict]:
    out = []
    first = True
    for i, line in enumerate(script, 1):
        role, why = classify_role(line, terms, cast, first=first and not is_heading(line), motif_props=motif_props)
        out.append({"line": i, "role": role, "why": why, "facts": fact_terms_in(line, terms), "cast": _cast_in(line, cast),
                    "dur": est_duration(line)})
        first = is_heading(line)
    return out


# ---------------- beat ----------------
_SOLO = {"CHAPTER", "ESTAB", "KEY", "QUOTE", "CALLBACK"}


OPENING_SOLO_S = 40.0   # 40 s đầu mỗi câu một beat: cổng O3 cần ≥ 6 hình khác nhau (PR3)


def group_beats(items: list[dict]) -> list[dict]:
    beats: list[dict] = []
    t = 0.0
    for it in items:
        last = beats[-1] if beats else None
        t_start, t = t, t + it["dur"]
        if (last and last["role"] == it["role"] and it["role"] not in _SOLO and len(last["lines"]) < BEAT_MAX_LINES
                and last["hold_s"] + it["dur"] <= BEAT_MAX_S and last["cast"] == it["cast"] and t_start >= OPENING_SOLO_S):
            last["lines"].append(it["line"]); last["hold_s"] += it["dur"]
            last["fact_terms"] = sorted(set(last["fact_terms"]) | set(it["facts"]))
            continue
        beats.append({"b": len(beats) + 1, "lines": [it["line"]], "role": it["role"], "role_reason": it["why"],
                      "cast": list(it["cast"]), "fact_terms": list(it["facts"]), "hold_s": it["dur"]})
    return beats


def _alt_role(b: dict, forbidden: set[str]) -> str | None:
    cur = b["role"]
    for _ in range(len(RUN_ALT)):
        nxt = RUN_ALT.get(cur)
        if not nxt:
            return None
        if nxt not in forbidden and not (b["fact_terms"] and nxt in ("CHAR", "REACT")):
            return nxt
        cur = nxt
    return None


def enforce_rules(beats: list[dict], warnings: list[str]) -> None:
    """Run ≤2 cùng vai; CHAR ≤ 35% beat. Không đổi CHAPTER/ESTAB; câu factpack không về CHAR/REACT."""
    for i in range(2, len(beats)):
        r = beats[i]["role"]
        if r == beats[i - 1]["role"] == beats[i - 2]["role"] and r not in ("CHAPTER", "ESTAB"):
            alt = _alt_role(beats[i], {r})
            if alt:
                beats[i]["adjusted_from"] = r; beats[i]["role"] = alt
                beats[i]["role_reason"] += f"; đổi từ {r} vì 3 beat liên tiếp"
            else:
                warnings.append(f"beat {beats[i]['b']}: 3 beat liên tiếp vai {r}, không có vai thay")
    n = len(beats)
    chars = [b for b in beats if b["role"] == "CHAR"]
    allow = int(CHAR_MAX_SHARE * n)
    if len(chars) > allow:
        # Đổi từ beat CHAR có nhiều câu nhất rồi tới beat muộn hơn (ít giá trị thiết lập hơn), xen kẽ INSERT/SYMBOL.
        for k, b in enumerate(sorted(chars, key=lambda x: (-len(x["lines"]), -x["b"]))[: len(chars) - allow]):
            b["adjusted_from"] = "CHAR"; b["role"] = "INSERT" if k % 2 == 0 else "SYMBOL"
            b["role_reason"] += "; đổi từ CHAR vì vượt trần 35%"
        warnings.append(f"CHAR {len(chars)}/{n} beat > {CHAR_MAX_SHARE:.0%}: đã đổi {len(chars) - allow} beat sang INSERT/SYMBOL")
    for i in range(2, len(beats)):   # lần hai sau khi đổi CHAR có thể tạo run mới
        r = beats[i]["role"]
        if r == beats[i - 1]["role"] == beats[i - 2]["role"] and r not in ("CHAPTER", "ESTAB"):
            alt = _alt_role(beats[i], {r})
            if alt:
                beats[i]["adjusted_from"] = beats[i].get("adjusted_from", r); beats[i]["role"] = alt
                beats[i]["role_reason"] += f"; đổi từ {r} vì 3 beat liên tiếp"


def assign_sources(beats: list[dict], total_s: float) -> None:
    """Nguồn theo vai. ESTAB đầu video và ESTAB gần 50%/75% = clip Flow (PO 20/11: 4–6 cảnh động)."""
    t = 0.0
    estab_marks = {0.0: False, 0.25: False, 0.5: False, 0.75: False}
    for b in beats:
        b["source"] = ROLE_SOURCE[b["role"]]
        if b["role"] == "ESTAB":
            frac = t / total_s if total_s else 0.0
            for mark in estab_marks:
                if not estab_marks[mark] and (frac >= mark) and (mark == 0.0 or frac < mark + 0.15):
                    estab_marks[mark] = True; b["source"] = "flow"; break
        if b["role"] == "SYMBOL" and b["b"] % 2 == 0:
            b["source"] = "pexels"      # xen Pexels cho ẩn dụ tĩnh vật, giữ AI cho nửa còn lại
        t += b["hold_s"]


_URGENT = re.compile(r"đếm ngược|còn đúng|chỉ còn|gấp|hạn (?:chót|cuối)|hết hạn|tới hạn", re.I)
_PLACE_ROLES = ("ESTAB", "PLACE")


def assign_transitions(beats: list[dict], script: list[str], series: str = "fs") -> None:
    """PR5 — transition_in theo QUAN HỆ hai beat (bảng 2.7): cùng cảnh nối hành động = cut; vào thẻ chương = dip_black;
    sau thẻ chương = cut; vào DATA = iris (DATA nối DATA = cut); DATA về kể = cut; đổi nơi (ESTAB/PLACE sau vai khác)
    = dip_black (FS) / match_dissolve (BUD, êm); KEY gấp gáp = whip (FS); CALLBACK hoặc INSERT→SYMBOL cùng hình = match_dissolve.
    Giá trị cho beat ảnh nằm trong enum cine của bridge; `iris` chỉ cho visual DATA; `none` = beat mở."""
    fs = str(series).lower() != "bud"
    for i, b in enumerate(beats):
        r, pr = b["role"], beats[i - 1]["role"] if i else None
        text = " ".join(script[n - 1] for n in b["lines"] if 0 < n <= len(script))
        if i == 0:
            t = "none"
        elif r == "CHAPTER":
            t = "dip_black"
        elif pr == "CHAPTER":
            t = "cut"
        elif r == "DATA":
            t = "cut" if pr == "DATA" else "iris"
        elif r == "CALLBACK" or (pr == "INSERT" and r == "SYMBOL"):
            t = "match_dissolve"   # CALLBACK sau DATA vẫn match_dissolve (bảng 2.7)
        elif pr == "DATA":
            t = "cut"
        elif r in _PLACE_ROLES and pr not in _PLACE_ROLES:
            t = "dip_black" if fs else "match_dissolve"
        elif r == "KEY" and fs and _URGENT.search(text):
            t = "whip"
        else:
            t = "cut"
        b["transition_in"] = t


def ensure_callbacks(beats: list[dict], script: list[str], motifs: list[dict]) -> bool:
    """PR5 — mô-típ mở bài được gọi lại ở GIỮA (45–58 %) và KẾT (88–100 %): nếu cửa sổ chưa có CALLBACK thì đổi một beat
    SYMBOL/BREATH/INSERT/PLACE không thuật ngữ (dự phòng CHAR/REACT) thành CALLBACK mang `motif`. Trả về có đổi hay không."""
    if not motifs or not beats:
        return False
    total = sum(float(b.get("hold_s") or 0) for b in beats) or 1.0
    starts, t = [], 0.0
    for b in beats:
        starts.append(t); t += float(b.get("hold_s") or 0)
    prop = motifs[0]["prop"]
    changed = False
    for b in beats:   # CALLBACK do classify_role đặt (câu nhắc đạo cụ) nhưng chưa ghi mô-típ -> điền
        if b["role"] == "CALLBACK" and not b.get("motif"):
            text = " ".join(script[n - 1] for n in b["lines"] if 0 < n <= len(script))
            b["motif"] = next((m["prop"] for m in motifs if has_prop(text, m["prop"])), prop); changed = True
    for lo, hi in ((.45, .58), (.88, 1.01)):
        idx = [i for i, t0 in enumerate(starts) if lo <= t0 / total < hi]
        if any(beats[i]["role"] == "CALLBACK" for i in idx):
            continue
        cand = [i for i in idx if beats[i]["role"] in ("SYMBOL", "BREATH", "INSERT", "PLACE") and not beats[i].get("fact_terms")]
        if cand:   # không đổi CHAR/REACT (giữ vai nhân vật của PR1); không có ứng viên thì bỏ qua cửa sổ
            i = cand[-1] if hi > 1 else cand[0]
            b = beats[i]
            b["adjusted_from"] = b["role"]; b["role"] = "CALLBACK"; b["motif"] = prop
            b["role_reason"] = (b.get("role_reason") or "") + f"; gọi lại mô-típ {prop}"
            changed = True
    return changed


def quota(beats: list[dict]) -> dict:
    secs = Counter()
    for b in beats:
        secs[b["source"]] += b["hold_s"]
    total = sum(secs.values()) or 1.0
    return {"target": dict(QUOTA_TARGET), "actual": {k: round(secs.get(k, 0.0) / total, 4) for k in QUOTA_TARGET},
            "seconds": round(total, 2)}


# ---------------- dựng ----------------
_TIME_TOKENS = ("tối", "đêm", "sáng", "trưa", "chiều", "khuya", "bình minh", "hoàng hôn")


def opening_signature(script: list[str], bible: dict | None = None) -> str:
    """Chữ ký cảnh mở (sổ cái): đạo cụ có trong câu mở + mốc giờ trong ngày + nơi chốn (ESTAB regex), fold, sắp xếp."""
    first = plain(script[0]) if script else ""
    low = first.lower()
    toks = sorted({p for p in PROPS if has_prop(first, p)} | {t for t in _TIME_TOKENS if t in low})
    place = _ESTAB.search(first)
    if place:
        toks.append(fold(place.group(0)))
    return "|".join(fold(t) for t in toks) or fold(" ".join(first.split()[:6]))


def build(row: dict, fact: str = "", ledger: dict | None = None) -> dict:
    """`ledger` = `visual_ledger.avoid(kênh)`: cảnh báo cảnh mở trùng, xoay mô-típ ít dùng, ghi danh sách Pexels cần né."""
    script = [str(x) for x in (row.get("script") or [])]
    if not script:
        raise ValueError("plan không có script")
    terms = factpack_terms(fact)
    cast = cast_names(script, terms)
    props = props_in(script)
    motif_props = {p for p, ls in props if len(ls) >= 2}
    items = assign_roles(script, terms, cast, motif_props)
    first_estab = next((script[it["line"] - 1] for it in items if it["role"] == "ESTAB"), script[0])
    beats = group_beats(items)
    warnings: list[str] = []
    enforce_rules(beats, warnings)
    motifs = [{"name": p.replace(" ", "_"), "prop": p, "lines": ls} for p, ls in props if len(ls) >= 2][:4]
    ensure_callbacks(beats, script, motifs)
    total = sum(b["hold_s"] for b in beats)
    assign_sources(beats, total)
    assign_transitions(beats, script, str(row.get("series") or "fs"))
    for b in beats:
        b["hold_s"] = round(b["hold_s"], 2); b["shot_en"] = ""
        if b["role"] == "CALLBACK":
            b["motif"] = b.get("motif") or next((p for p in sorted(motif_props) if has_prop(script[b["lines"][0] - 1], p)),
                                                 (motifs[0]["prop"] if motifs else ""))
    roles = Counter(b["role"] for b in beats)
    if len(roles) < 7:
        warnings.append(f"chỉ {len(roles)} vai (cần ≥7): {dict(roles)}")
    q = quota(beats)
    for k, v in q["target"].items():
        if abs(q["actual"].get(k, 0.0) - v) > 0.10:
            warnings.append(f"nguồn {k}: {q['actual'].get(k, 0.0):.0%} lệch mục tiêu {v:.0%} quá 10 điểm")
    bible = build_bible(row, script, first_estab, cast)
    sig = opening_signature(script, bible)
    led = {}
    if isinstance(ledger, dict):   # PR6: sổ cái 8 bài gần cùng kênh (sổ có thể thiếu khoá; bài có thể không mô-típ)
        if sig in set(ledger.get("opening_signatures") or ()):
            warnings.append(f"cảnh mở trùng chữ ký `{sig}` với bài gần cùng kênh ({len(ledger.get('ids') or [])} bài trong sổ): đổi nơi/giờ/hành động mở")
        used = dict(ledger.get("motifs") or {})
        bible["motifs"] = sorted(bible.get("motifs") or [], key=lambda m: (int(used.get(m.get("prop"), 0) or 0), -len(m.get("lines") or [])))
        led = {"warn_pexels_queries": sorted((str(x) for x in (ledger.get("pexels_queries") or ())), key=str),   # query trùng: chỉ cảnh báo
               "avoid_pexels_ids": sorted((str(x) for x in (ledger.get("pexels_ids") or ())), key=str),            # id ảnh: né lúc render
               "recent_ids": [str(x) for x in (ledger.get("ids") or [])], "recent_worlds": sorted((str(x) for x in (ledger.get("worlds") or ())), key=str)}
    return {"id": str(row.get("id") or ""), "version": 1, "script_sha1": sha1_lines(script), "factpack_sha1": sha1_text(fact),
            "bible": bible, "beats": beats, "quota": q, "roles": dict(roles), "warnings": warnings,
            "opening_signature": sig, "ledger": led}


# ---------------- kiểm schema (không có jsonschema trong venv: kiểm required/enum/kiểu tối giản) ----------------
def _schema() -> dict:
    return json.loads(SCHEMA.read_text(encoding="utf-8"))


def validate(sl: dict) -> list[str]:
    sch = _schema(); errs: list[str] = []
    for k in sch["required"]:
        if k not in sl:
            errs.append(f"thiếu {k}")
    bp = sch["properties"]["beats"]["items"]
    for b in sl.get("beats", []):
        for k in bp["required"]:
            if k not in b:
                errs.append(f"beat {b.get('b')}: thiếu {k}")
        for k, spec in bp["properties"].items():
            if k in b and "enum" in spec and b[k] not in spec["enum"]:
                errs.append(f"beat {b.get('b')}: {k}={b[k]!r} không trong {spec['enum']}")
        if not (1 <= len(b.get("lines", [])) <= 3):
            errs.append(f"beat {b.get('b')}: lines phải 1–3 câu")
        if not (isinstance(b.get("hold_s"), (int, float)) and b["hold_s"] > 0):
            errs.append(f"beat {b.get('b')}: hold_s phải > 0")
    for k in sch["properties"]["bible"]["required"]:
        if k not in sl.get("bible", {}):
            errs.append(f"bible thiếu {k}")
    if not re.fullmatch(r"[0-9a-f]{40}", str(sl.get("script_sha1", ""))):
        errs.append("script_sha1 sai dạng")
    return errs


# ---------------- in / ghi ----------------
def report(sl: dict) -> list[str]:
    beats = sl["beats"]; n = len(beats) or 1
    roles = Counter(b["role"] for b in beats)
    out = [f"shotlist {sl['id']}: {len(beats)} beat / {sum(len(b['lines']) for b in beats)} câu, {sl['quota']['seconds']:.0f} s ước",
           "  vai: " + " · ".join(f"{r} {roles.get(r, 0)} ({roles.get(r, 0) / n:.0%})" for r in ROLES if roles.get(r))]
    out.append("  nguồn (giây): " + " · ".join(f"{k} {v:.0%}/{sl['quota']['target'][k]:.0%}" for k, v in sl["quota"]["actual"].items()))
    bible = sl["bible"]
    out.append(f"  bible: cast {list(bible['cast'])} · props {bible['props'][:5]} · mô-típ {[m['prop'] for m in bible['motifs']]}")
    fact_char = [b["b"] for b in beats if b["fact_terms"] and b["role"] in ("CHAR", "REACT")]
    out.append(f"  câu factpack mang CHAR/REACT: {fact_char or 0}")
    for w in sl["warnings"]:
        out.append(f"  !! {w}")
    return out


def write(sl: dict, data_root: Path | None = None) -> Path:
    out = (data_root or DATA) / "shotlist" / f"{sl['id']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(sl, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def factpack_for(pid: str, data_root: Path | None = None) -> str:
    """Factpack lô d25: research/d25/<key bỏ fs_d25_>/factpack.md; không có thì rỗng (vẫn sinh được, chỉ ít DATA)."""
    key = re.sub(r"^L_", "", pid).removeprefix("fs_d25_")
    path = (data_root or DATA) / "research/d25" / key / "factpack.md"
    return path.read_text(encoding="utf-8") if path.is_file() else ""

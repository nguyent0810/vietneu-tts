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

import copy
import hashlib
import json
import math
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
SOURCES = ("ai", "flow", "pexels", "hf", "text", "chapter", "public", "reuse", "library")   # public/reuse/library: chỉ do rebalance() đặt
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


def quota(beats: list[dict], effective: dict | None = None) -> dict:
    """Tỉ lệ giây theo nguồn. `effective` (sau rebalance) = mục tiêu hiệu lực cho mix/visual_gates; không có thì không ghi."""
    secs = Counter()
    for b in beats:
        secs[b["source"]] += b["hold_s"]
    total = sum(secs.values()) or 1.0
    keys = list(QUOTA_TARGET) + sorted(k for k in secs if k not in QUOTA_TARGET)   # v1: đúng các khoá cũ
    out = {"target": dict(QUOTA_TARGET), "actual": {k: round(secs.get(k, 0.0) / total, 4) for k in keys},
           "seconds": round(total, 2)}
    if effective is not None:
        out["effective"] = dict(effective)
    return out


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


# ---------------- cân lại nguồn khi AI cạn (thiết kế 02/12 §3) ----------------
from tools.long import rebalance_config as RC   # noqa: E402  (một chỗ cho mọi trần)

REBALANCE_CAPS = RC.REBALANCE_CAPS
KEEP_ORDER = RC.KEEP_ORDER
FALLBACK = RC.FALLBACK
AI_SOURCES = ("ai", "flow")
_REBAL_FIELDS = ("via", "demoted", "reuse_of", "crop", "cam", "pano_of", "clip_fallback", "motion", "keep_rank", "community",
                 "memory", "asset", "asset_why", "archival")
# `community_miss` (fill: nguồn cộng đồng không có asset hợp) KHÔNG bị xoá khi tính lại: lần sau beat đó đi thẳng AI.


def beat_image(b: dict) -> str:
    return f"ai_b{int(b['b']):03d}"   # = prompt_builder.image_name (không import vòng)


def rebalance_profile(series: str, world_en: str = "") -> str:
    """fs | bud | bud_ancient (thế giới cổ nhận biết như long_media_mix.ANCIENT_WORLD)."""
    if str(series or "").lower() != "bud":
        return "fs"
    ancient = re.search(r"\b(?:ancient|buddha.s time|early buddhist era|historically plausible|no modern objects)\b",
                        str(world_en or ""), re.I)
    return "bud_ancient" if ancient else "bud"


def _cat(src: str) -> str:
    return "ai" if src in AI_SOURCES else src


def _caps_for(profile: str, override: dict | None = None, library: bool = False, priority: str | None = None) -> dict:
    """Trần của profile (RC.CAPS_SET) + ghi đè riêng một tập (`override`, đã qua `caps_override`). `library=True` (lượt cân
    lại có nguồn kho): thêm trần riêng `library` (RC.LIBRARY_CAP) — không có nguồn kho thì trần y như trước.
    `priority="archival_first"` (thứ tự lấp PO 18/12): trần tái dùng hạ về RC.REUSE_FILL_CAP (ghi đè riêng tập vẫn thắng)."""
    caps = dict(REBALANCE_CAPS.get(profile) or REBALANCE_CAPS["fs"])
    if profile.startswith("bud") and not RC.BUD_CHAR_MAY_USE_MUSEUM:
        caps["reuse"] = max(caps["reuse"], RC.REUSE_CAP_NO_MUSEUM)
    if priority == "archival_first":
        caps["reuse"] = min(caps["reuse"], RC.REUSE_FILL_CAP)
    if library:
        caps["library"] = RC.LIBRARY_CAP.get(profile, RC.LIBRARY_CAP["fs"])
    caps.update(override or {})
    return caps


def caps_override(raw) -> dict:
    """Kiểm trần ghi đè của một tập: {khoá trong RC.CAP_KEYS: tỉ lệ giây 0..1}. Sai -> ValueError (không âm thầm bỏ qua)."""
    if not raw:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("caps_override phải là object {nguồn: tỉ lệ}")
    out = {}
    for k, v in raw.items():
        if k not in RC.CAP_KEYS:
            raise ValueError(f"caps_override: khoá lạ {k!r} (có: {', '.join(RC.CAP_KEYS)})")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= float(v) <= 1:
            raise ValueError(f"caps_override: {k}={v!r} phải là tỉ lệ 0..1")
        out[k] = round(float(v), 4)
    return dict(sorted(out.items()))


class _Ctx:
    """Trạng thái chung khi cân lại: giây theo loại, lượt dùng ảnh (reuse), nguồn theo beat (cổng chuỗi)."""

    def __init__(self, beats, have, profile, caps, script):
        self.beats, self.have, self.profile, self.caps, self.script = beats, have, profile, caps, script or []
        self.total = sum(float(b.get("hold_s") or 0) for b in beats) or 1.0
        self.start, t = {}, 0.0
        self.chapter, ch = {}, 0
        for b in beats:
            self.start[b["b"]] = t; t += float(b.get("hold_s") or 0)
            if b.get("role") == "CHAPTER":
                ch += 1
            self.chapter[b["b"]] = ch
        self.idx = {b["b"]: i for i, b in enumerate(beats)}
        self.secs = Counter()
        self.uses: dict[str, list[tuple[int, object]]] = {}
        for b in beats:   # lần dùng gốc: ảnh beat có file hiện ở câu đầu beat
            if b["source"] in AI_SOURCES and beat_image(b) in have:
                self.uses.setdefault(beat_image(b), []).append((b["lines"][0], None))
        self.box_of = None            # callable(tên ảnh) -> [x, y, w, h] 0..1 | None (hộp chủ thể; None = bảng REUSE_CROPS)
        self.clip_beats: set = set()  # beat khung đầu clip (không giữ + đổi tư thế trên clip)
        self.bible_props: list[str] = []
        self._props: dict[int, frozenset] = {}
        self._terms: dict[int, frozenset] = {}
        self.prompts: dict[str, str] = {}   # {ai_bNNN: phần riêng của prompt ảnh} (media_plan.beat_prompts)
        self.library = None           # callable(beat, lời, prompt, ảnh kho đã lấy) -> {"asset", "why"} | None (nguồn kho)
        self.lib_taken: set[str] = set()   # asset_id kho đã gắn trong tập (mỗi ảnh một lần)
        self.ancient: list[tuple[int, int]] = []   # tập lai BUD (`ancient_lines`): reuse/pano không vượt ranh truyện cổ/hiện đại

    def world(self, b) -> str:
        """"ancient" khi câu đầu beat nằm trong một đoạn `ancient_lines`, còn lại "main" (như asset_library.world_of)."""
        line = b["lines"][0] if b.get("lines") else 0
        return "ancient" if any(a <= line <= z for a, z in self.ancient) else "main"

    def same_world(self, pool, b) -> list:
        """Ảnh AI cùng thế giới với beat `b` (tập lai); tập thường giữ nguyên pool."""
        return [o for o in pool if self.world(o) == self.world(b)] if self.ancient else list(pool)

    def raw(self, b) -> str:
        return " ".join(self.script[n - 1] for n in b["lines"] if 0 < n <= len(self.script))

    def terms(self, b) -> frozenset:
        """Từ cụ thể của RC.CONCRETE_TERMS trong lời + prompt ảnh của beat."""
        if b["b"] not in self._terms:
            raw = " ".join(self.script[n - 1] for n in b["lines"] if 0 < n <= len(self.script))
            self._terms[b["b"]] = frozenset(concrete_terms(self.profile, raw, self.prompts.get(beat_image(b), "")))
        return self._terms[b["b"]]

    def props(self, b) -> frozenset:
        """Đạo cụ của bible được nhắc trong lời beat (tín hiệu "câu tả vật cụ thể")."""
        if b["b"] not in self._props:
            raw = " ".join(self.script[n - 1] for n in b["lines"] if 0 < n <= len(self.script))
            self._props[b["b"]] = frozenset(p for p in self.bible_props if has_prop(raw, p))
        return self._props[b["b"]]

    def text(self, b) -> str:
        return " ".join(plain(self.script[n - 1]) for n in b["lines"] if 0 < n <= len(self.script))

    def share_ok(self, cat: str, via: str | None, hold: float) -> bool:
        cap = self.caps.get(cat)
        if cap is not None and self.secs[cat] + hold > cap * self.total + 1e-6:
            return False
        sub = {"video": "pexels_video", "pdvideo": "pdvideo"}.get(via or "") if cat in ("pexels", "public") else None
        if sub and self.secs[sub] + hold > self.caps.get(sub, 1.0) * self.total + 1e-6:
            return False
        return True

    def add(self, cat: str, via: str | None, hold: float) -> None:
        self.secs[cat] += hold
        if cat == "pexels" and via == "video":
            self.secs["pexels_video"] += hold
        if cat == "public" and via == "pdvideo":
            self.secs["pdvideo"] += hold

    def makes_run(self, i: int, src: str, also=frozenset()) -> bool:
        """`also`: beat (số b) coi như đã mang nguồn `src` (chỗ để dành cho beat sẽ nhận nguồn đó ở lượt sau)."""
        seq = [src if b["b"] in also else b["source"] for b in self.beats]
        seq[i] = src
        lo = i
        while lo > 0 and seq[lo - 1] == src:
            lo -= 1
        hi = i
        while hi + 1 < len(seq) and seq[hi + 1] == src:
            hi += 1
        return hi - lo + 1 > RC.SOURCE_RUN_MAX

    def reuse_ok(self, name: str, line: int, crop) -> bool:
        used = self.uses.get(name, [])
        return (name in self.have and len(used) < RC.REUSE_MAX_USES
                and all(abs(line - ln) >= RC.REUSE_MIN_GAP_LINES for ln, _ in used)
                and all(c != crop for _, c in used))


def subject_crops(box, kind: str) -> list[list[float]]:
    """Hộp chủ thể [x, y, w, h] (0..1) -> khung cắt [fx, fy, zoom] của `_frame_local_image`: `face` lấy phần trên hộp,
    `detail` phần dưới, còn lại (crop/motif) trọn chủ thể; hai độ rộng (sát, lùi). `estab` là cảnh rộng -> không cắt theo hộp.
    Zoom kẹp trong REUSE_SUBJECT_MIN_ZOOM..MAX_ZOOM. Tất định."""
    if kind == "estab" or not (isinstance(box, (list, tuple)) and len(box) == 4):
        return []
    x, y, w, h = (float(v) for v in box)
    cx = x + w / 2
    cy, need = {"face": (y + .25 * h, max(w, .5 * h)), "detail": (y + .75 * h, max(w, .5 * h))}.get(kind, (y + h / 2, max(w, h)))
    out: list[list[float]] = []
    for pad in (1.15, 1.4):
        z = min(RC.REUSE_SUBJECT_MAX_ZOOM, max(RC.REUSE_SUBJECT_MIN_ZOOM, need * pad))
        fx, fy = ((c - z / 2) / (1 - z) for c in (cx, cy))
        crop = [round(min(1.0, max(0.0, fx)), 3), round(min(1.0, max(0.0, fy)), 3), round(z, 3)]
        if crop not in out:
            out.append(crop)
    return out


def _crop_for(ctx: _Ctx, name: str, line: int, kind: str):
    box = ctx.box_of(name) if RC.REUSE_SUBJECT_CROP and ctx.box_of is not None else None
    for crop in subject_crops(box, kind) + list(RC.REUSE_CROPS.get(kind, RC.REUSE_CROPS["crop"])):
        if ctx.reuse_ok(name, line, crop):
            return crop
    return None


def pick_reuse(ctx: _Ctx, b: dict, via: str) -> dict | None:
    """Ảnh AI đã có của chính bài cho beat `b`: crop mới + cam mới, ≤ REUSE_MAX_USES lần/ảnh, cách ≥ REUSE_MIN_GAP_LINES câu."""
    line, ch, cast = b["lines"][0], ctx.chapter[b["b"]], set(b.get("cast") or [])
    roles = {"face": ("CHAR", "REACT"), "crop": ("CHAR", "REACT", "INSERT") if b["role"] in ("CHAR", "REACT") else
             ("SYMBOL", "INSERT", "ESTAB", "PLACE", "CALLBACK"), "detail": ("INSERT", "CALLBACK", "CHAR"),
             "motif": ("CALLBACK", "INSERT"), "estab": ("ESTAB",)}.get(via, ("ESTAB",))
    tiers = []
    pool = ctx.same_world([o for o in ctx.beats if o is not b and o["source"] in AI_SOURCES and beat_image(o) in ctx.have], b)
    if via in ("crop", "detail", "motif") and ctx.props(b):   # câu nhắc đạo cụ của bible: ảnh của câu cùng đạo cụ trước
        tiers.append([o for o in pool if ctx.props(o) & ctx.props(b)])
    if via == "crop" and b["role"] in RC.CONCRETE_LEXICON_ROLES and ctx.terms(b):   # câu cụ thể theo từ điển: ảnh cùng từ trước
        tiers.append([o for o in pool if ctx.terms(o) & ctx.terms(b)])
    if via in ("crop", "face") and cast:
        tiers.append([o for o in pool if set(o.get("cast") or []) & cast and o["role"] in roles])
    if via == "motif" and b.get("motif"):
        tiers.append([o for o in pool if o.get("motif") == b.get("motif")])
    tiers.append([o for o in pool if o["role"] in roles])
    if via == "estab":
        tiers.append(list(pool))   # chốt cuối: ảnh bất kỳ gần nhất
    kind = via if via in RC.REUSE_CROPS else "crop"
    for tier in tiers:
        for o in sorted(tier, key=lambda o: (ctx.chapter[o["b"]] != ch, abs(o["lines"][0] - line), o["b"])):
            name = beat_image(o)
            crop = _crop_for(ctx, name, line, kind)
            if crop is not None:
                return {"reuse_of": name, "crop": crop, "cam": RC.REUSE_CAMS[int(b["b"]) % len(RC.REUSE_CAMS)]}
    return None


def _pick_pano(ctx: _Ctx, b: dict) -> list[str] | None:
    """Hai ảnh AI đã có cùng chương, gần beat nhất (ESTAB/PLACE/BREATH/CHAR) -> ghép pano (một file mới)."""
    line, ch = b["lines"][0], ctx.chapter[b["b"]]
    pool = sorted((o for o in ctx.same_world(ctx.beats, b) if o is not b and o["source"] in AI_SOURCES and beat_image(o) in ctx.have
                   and ctx.chapter[o["b"]] == ch and o["role"] in ("ESTAB", "PLACE", "BREATH", "CHAR")),
                  key=lambda o: (o["role"] != "ESTAB", abs(o["lines"][0] - line), o["b"]))
    ok = [beat_image(o) for o in pool if ctx.reuse_ok(beat_image(o), line, "pano")]
    return sorted(ok[:2]) if len(ok) >= 2 else None


def _option(ctx: _Ctx, i: int, b: dict, src: str, via: str) -> tuple[dict | None, str]:
    """-> (gán, lý do bỏ). Kiểm điều kiện mỹ thuật + trần + cổng (O1/O3, nhịp, chuỗi nguồn, reuse)."""
    t0, hold, role = ctx.start[b["b"]], float(b.get("hold_s") or 0), b["role"]
    if t0 < RC.OPENING_S and src in ("reuse", "hf", "library") and via != "pano":
        return None, f"{src}: cấm trong 0–{RC.OPENING_S:.0f} s (O1/O3)"
    if src == "hf":
        if t0 < RC.PACE_WINDOW_S and hold > RC.PACE_STATIC_MAX_S:
            return None, "hf: cảnh tĩnh > 8 s trong 120 s đầu"
        if not (b.get("fact_terms") or _DATA.search(ctx.text(b))):
            return None, "hf: câu không có dữ liệu"
    if src == "pexels" and ctx.profile == "bud_ancient" and role in ("CHAR", "INSERT"):
        return None, "pexels: bối cảnh cổ, CHAR/INSERT không đi Pexels"
    if src == "public" and role == "CHAR" and ctx.profile.startswith("bud") and not RC.BUD_CHAR_MAY_USE_MUSEUM:
        return None, "public: BUD CHAR không dùng tranh bảo tàng (BUD_CHAR_MAY_USE_MUSEUM)"
    if src == "library" and (ctx.library is None or role not in RC.LIBRARY_ROLES):
        return None, "library: không có nguồn kho cho vai này"
    if not ctx.share_ok(src, via, hold):
        return None, f"{src}{'/' + via if via else ''}: vượt trần"
    if ctx.makes_run(i, src):
        return None, f"{src}: tạo chuỗi > {RC.SOURCE_RUN_MAX} beat cùng nguồn"
    got: dict = {"source": src, "via": via}
    if src == "library":   # ảnh AI đã soát của tập/lô trước, khớp lời + prompt của beat (asset_library.Library.pick)
        hit = ctx.library(b, ctx.raw(b), ctx.prompts.get(beat_image(b), ""), frozenset(ctx.lib_taken))
        if not hit or not hit.get("asset"):
            return None, "library: kho không có ảnh khớp câu"
        got["asset"] = str(hit["asset"])
        if hit.get("why"):
            got["asset_why"] = str(hit["why"])
    if src == "reuse":
        if via in ("hold", "hold_move") and ctx.ancient and i > 0 and ctx.world(ctx.beats[i - 1]) != ctx.world(b):
            return None, f"reuse/{via}: beat trước khác thế giới (ancient_lines)"
        if via == "hold":
            prev = ctx.beats[i - 1] if i > 0 else None
            if prev and prev.get("via") in RC.HOLD_VIAS:
                return None, "reuse/hold: beat trước cũng đang giữ ảnh (không nối hai lần giữ)"
            if not prev or prev["role"] == "CHAPTER" or float(prev.get("hold_s") or 0) + hold > RC.REACT_HOLD_MAX_S:
                return None, f"reuse/hold: tổng > {RC.REACT_HOLD_MAX_S:.0f} s hoặc không có beat trước"
            if not (prev["source"] in AI_SOURCES and beat_image(prev) in ctx.have) and not prev.get("reuse_of"):
                return None, "reuse/hold: beat trước không có ảnh"
            got["reuse_of"] = prev.get("reuse_of") or beat_image(prev)
        elif via == "hold_move":
            prev = ctx.beats[i - 1] if i > 0 else None
            nxt = ctx.beats[i + 1] if i + 1 < len(ctx.beats) else None
            if RC.HOLD_MOVE_MAX_S <= 0:
                return None, "reuse/hold_move: tắt (HOLD_MOVE_MAX_S = 0)"
            if not prev or prev["role"] == "CHAPTER" or ctx.start[prev["b"]] < RC.OPENING_S:
                return None, f"reuse/hold_move: không có beat trước cùng chương ngoài 0–{RC.OPENING_S:.0f} s"
            if prev.get("via") in RC.HOLD_VIAS or (nxt and nxt.get("via") in RC.HOLD_VIAS):
                return None, "reuse/hold_move: beat liền kề đang giữ ảnh (không nối hai lần giữ)"
            if (prev["source"] != "ai" or beat_image(prev) not in ctx.have or prev["b"] in ctx.clip_beats
                    or prev.get("motion")):
                return None, "reuse/hold_move: beat trước không có ảnh AI gốc (hoặc là clip/parallax)"
            if float(prev.get("hold_s") or 0) + hold > RC.HOLD_MOVE_MAX_S:
                return None, f"reuse/hold_move: tổng giữ > {RC.HOLD_MOVE_MAX_S:.0f} s"
            got["reuse_of"] = beat_image(prev)
        elif via == "pano":
            pair = _pick_pano(ctx, b)
            if not pair:
                return None, "reuse/pano: không đủ 2 ảnh cùng chương"
            got["pano_of"] = pair
        else:
            r = pick_reuse(ctx, b, via)
            if not r:
                return None, f"reuse/{via}: hết ảnh hợp lệ (≤ {RC.REUSE_MAX_USES} lần, cách ≥ {RC.REUSE_MIN_GAP_LINES} câu)"
            got.update(r)
    return got, ""


def _note_use(ctx: _Ctx, b: dict, got: dict) -> None:
    """Ghi lượt dùng ảnh của một lần gán reuse (giữ ảnh beat trước — HOLD_VIAS — không phải lượt dùng mới) / ảnh kho."""
    if got.get("asset"):
        ctx.lib_taken.add(got["asset"])
    for name in [got.get("reuse_of"), *(got.get("pano_of") or [])]:
        if name and got.get("via") not in RC.HOLD_VIAS:
            ctx.uses.setdefault(name, []).append((b["lines"][0], got.get("crop") if got.get("reuse_of") == name else "pano"))


def concrete_terms(profile: str, text: str, prompt: str = "") -> list[str]:
    """Từ chỉ vật/nơi/người cụ thể (RC.CONCRETE_TERMS[profile]) có trong lời (tiếng Việt CÒN dấu, biên từ — "bát" không khớp
    "bất") hoặc trong phần riêng của prompt ảnh (tiếng Việt như trên + từ tiếng Anh, biên từ, không phân hoa thường)."""
    lex = RC.CONCRETE_TERMS.get(profile) or {}
    vi = unicodedata.normalize("NFC", plain(text) + " \n " + (prompt or "")).lower()
    out = [t for t in lex.get("vi", ()) if re.search(rf"(?<!\w){re.escape(unicodedata.normalize('NFC', t))}(?!\w)", vi)]
    en = (prompt or "").lower()
    out += [t for t in lex.get("en", ()) if re.search(rf"(?<![a-z]){re.escape(t)}s?(?![a-z])", en)]
    return out


def concrete_beat(ctx: _Ctx, b: dict) -> bool:
    """Câu tả vật/người cụ thể ở vai trừu tượng. `concrete: true|false` gắn tay trong shotlist thắng mọi thứ; không có thì:
    beat có cast, mô-típ, lời nhắc đạo cụ của bible; riêng vai RC.CONCRETE_LEXICON_ROLES (SYMBOL) còn xét từ điển
    RC.CONCRETE_TERMS trên lời + prompt ảnh của beat (bộ phân vai xếp câu tả cảnh không đại từ, vd "hai chiếc chén úp trên
    chạn", vào SYMBOL)."""
    if isinstance(b.get("concrete"), bool):
        return b["concrete"]
    if b.get("cast") or b.get("motif") or ctx.props(b):
        return True
    return b["role"] in RC.CONCRETE_LEXICON_ROLES and bool(ctx.terms(b))


def _reuse_first_options(ctx: _Ctx, b: dict) -> list[tuple[str, str]]:
    """Mục reuse thử TRƯỚC nguồn cộng đồng (PO 04/12): vai RC.REUSE_FIRST_ROLES lấy các mục reuse trong FALLBACK của vai
    (trừ hold/pano/estab — không phải ảnh đúng cảnh); câu cụ thể ở vai trừu tượng lấy RC.REUSE_FIRST_CONCRETE_VIAS."""
    if b["role"] in RC.REUSE_FIRST_ROLES:
        return [(s, v) for s, v in FALLBACK.get(b["role"], []) if s == "reuse" and v not in ("hold", "pano", "estab")]
    if b["role"] in RC.REUSE_FIRST_CONCRETE_ROLES and concrete_beat(ctx, b):
        return list(RC.REUSE_FIRST_CONCRETE_VIAS)
    return []


LIBRARY_OPTION = ("library", "image")


def _with_library(ctx: _Ctx, b: dict, opts: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Chèn nguồn kho vào bảng thay thế của vai: SAU các mục reuse đứng đầu, TRƯỚC nguồn cộng đồng / cảnh HF đầu tiên."""
    if ctx.library is None or b["role"] not in RC.LIBRARY_ROLES or LIBRARY_OPTION in opts:
        return list(opts)
    at = next((k for k, (src, _) in enumerate(opts) if src != "reuse"), len(opts))
    return list(opts[:at]) + [LIBRARY_OPTION] + list(opts[at:])


def _keep_rank(b: dict, ctx: _Ctx, estab_first: set, char_first: set, clip_beats: set) -> int:
    if ctx.start[b["b"]] < RC.OPENING_S or b["b"] in clip_beats or b["source"] == "flow":
        return 0
    role = b["role"]
    if role == "ESTAB":
        return 1 if b["b"] in estab_first else 6
    return {"REACT": 2, "CHAR": 3 if b["b"] in char_first else 4, "INSERT": 5, "SYMBOL": 8, "CALLBACK": 8}.get(role, 7)


def _archival_options(ctx: _Ctx, b: dict, clip_beats) -> list[tuple[str, str]]:
    """Bước 1 của thứ tự lấp PO 18/12: tư liệu thật đúng chủ thể (`public`) theo RC.ARCHIVAL_FIRST. Cùng cổng với nguồn
    cộng đồng: beat khung đầu clip / `community_miss` / vai không hạ đi AI; CHAR chỉ BUD; 0–40 s chỉ phim tư liệu."""
    if b["b"] in clip_beats or b["source"] == "flow" or b.get("community_miss") or b["role"] in RC.NEVER_DEMOTE_ROLES:
        return []
    if b["role"] == "CHAR" and not (ctx.profile in RC.COMMUNITY_CHAR_PROFILES and RC.BUD_CHAR_MAY_USE_MUSEUM):
        return []
    opts = list(RC.ARCHIVAL_FIRST.get(b["role"], []))
    if ctx.start[b["b"]] < RC.OPENING_S:
        opts = [o for o in opts if o in RC.COMMUNITY_OPENING]
    return opts


def fill_options(role: str, priority: str | None, motif: bool = False) -> list[tuple[str, str]]:
    """Bảng thay thế của beat hết lượt AI theo thứ tự nguồn (không gồm kho / chốt cuối)."""
    if (priority or RC.PRIORITY) == "archival_first":
        return RC.fill_chain(role, motif)
    return list(FALLBACK.get(role, []))


def final_chain(priority: str | None) -> tuple:
    return RC.FILL_FINAL_CHAIN if (priority or RC.PRIORITY) == "archival_first" else RC.FINAL_CHAIN


def _community_options(ctx: _Ctx, b: dict, clip_beats) -> list[tuple[str, str]]:
    """Nguồn cộng đồng thử trước AI (PO 02/12). 0–40 s chỉ nguồn có chuyển động thật; beat khung đầu clip và beat đã
    biết không có asset (`community_miss`) đi AI; CHAR chỉ lấy tranh bảo tàng ở BUD."""
    if b["b"] in clip_beats or b["source"] == "flow" or b.get("community_miss") or b["role"] in RC.NEVER_DEMOTE_ROLES:
        return []
    if b["role"] == "CHAR" and not (ctx.profile in RC.COMMUNITY_CHAR_PROFILES and RC.BUD_CHAR_MAY_USE_MUSEUM):
        return []
    opts = RC.community_first(ctx.profile, b["role"])   # 03/12: ghi đè theo profile (bud_ancient SYMBOL: bảo tàng trước)
    if ctx.start[b["b"]] < RC.OPENING_S:
        opts = [o for o in opts if o in RC.COMMUNITY_OPENING]
    return opts


def memory_cue(text: str) -> bool:
    """Lời gợi ký ức (RC.MEMORY_CUES trên chuỗi NFC chữ thường CÒN dấu) hoặc năm trong khung lịch sử không đứng sau
    sinh/tuổi/mệnh (RC.MEMORY_YEAR_CUE, RC.MEMORY_YEAR_BLOCK)."""
    raw = unicodedata.normalize("NFC", plain(text)).lower()
    if re.search(RC.MEMORY_CUES, raw):
        return True
    return any(not re.search(RC.MEMORY_YEAR_BLOCK, raw[:m.start()]) for m in re.finditer(RC.MEMORY_YEAR_CUE, raw))


def _memory_groups(ctx: _Ctx, beats: list[dict], demand_ids: set, clip_beats, fixed,
                   frozen_lines=frozenset()) -> list[list[tuple[dict, str]]]:
    """Khối ký ức theo lời (look PR 2, thiết kế §4.5 bước A). Hạt giống: lời khớp MEMORY_CUES, sau 0–40 s, vai MEMORY_ROLES,
    bảng cộng đồng của vai có ("public", ...). Mở rộng về sau tối đa MEMORY_BLOCK_MAX − 1 beat liền kề cùng chương (dừng ở
    MEMORY_STOP_ROLES, beat có clip / cố định / đã có ảnh AI; beat Pexels theo kế hoạch được đổi sang tư liệu — fill vẫn giữ
    Pexels đã đóng băng). Mỗi beat phải qua `_option` (trần public/pdvideo, chuỗi nguồn).
    ≤ max(1, tổng giây // MEMORY_SECONDS_PER_BLOCK) khối, cách nhau ≥ MEMORY_MIN_GAP_S, hạt giống sớm trước.
    Gán tạm vào ctx (giây + source) để các beat sau thấy; nhóm < MEMORY_BLOCK_MIN bị trả lại. -> [[(beat, via)]]."""
    limit = max(1, int(ctx.total // RC.MEMORY_SECONDS_PER_BLOCK))
    groups: list[list[tuple[dict, str]]] = []
    last_end = -1e9

    def free(b: dict) -> bool:
        return ((b["b"] in demand_ids or b["source"] == "pexels") and b["b"] not in clip_beats
                and not b.get("community_miss") and not any(n in frozen_lines for n in b["lines"]) and b["b"] not in fixed and b["role"] in RC.MEMORY_ROLES
                and ctx.start[b["b"]] >= RC.OPENING_S
                and any(src == "public" for src, _ in RC.community_first(ctx.profile, b["role"]) + list(FALLBACK.get(b["role"], []))))

    def take(i: int, b: dict) -> str | None:
        hold = float(b.get("hold_s") or 0)
        vias = (["pdvideo"] if hold <= RC.PDVIDEO_CURATED_MAX_S else []) + ["image"]
        for via in vias:
            got, _ = _option(ctx, i, b, "public", via)
            if got:
                if b["b"] not in demand_ids:   # beat Pexels đã tính giây ở trên: chuyển giây sang public
                    ctx.secs[_cat(b["source"])] -= hold
                    if b["source"] == "pexels" and b.get("via") == "video":
                        ctx.secs["pexels_video"] -= hold
                    b["_mem_prev"] = (b["source"], b.get("via"))
                b["source"], b["via"] = "public", via
                ctx.add("public", via, hold)
                return via
        return None

    def undo(grp):
        for b, via in grp:
            hold = float(b.get("hold_s") or 0)
            ctx.secs["public"] -= hold
            if via == "pdvideo":
                ctx.secs["pdvideo"] -= hold
            prev = b.pop("_mem_prev", None)
            b["source"] = prev[0] if prev else b["source_plan"]
            b.pop("via", None)
            if prev:
                ctx.add(_cat(prev[0]), prev[1], hold)
                if prev[1]:
                    b["via"] = prev[1]

    i = 0
    while i < len(beats) and len(groups) < limit:
        b = beats[i]
        if not (free(b) and memory_cue(ctx.text(b)) and ctx.start[b["b"]] - last_end >= RC.MEMORY_MIN_GAP_S):
            i += 1
            continue
        grp: list[tuple[dict, str]] = []
        j = i
        while j < len(beats) and len(grp) < RC.MEMORY_BLOCK_MAX:
            c = beats[j]
            if grp and (c["role"] in RC.MEMORY_STOP_ROLES or ctx.chapter[c["b"]] != ctx.chapter[b["b"]] or not free(c)):
                break
            via = take(j, c)
            if via is None:
                break
            grp.append((c, via))
            j += 1
        if len(grp) >= RC.MEMORY_BLOCK_MIN:
            for c, _ in grp:
                c.pop("_mem_prev", None)
            groups.append(grp)
            last = grp[-1][0]
            last_end = ctx.start[last["b"]] + float(last.get("hold_s") or 0)
            i = j
        else:
            undo(grp)
            i += 1
    return groups


def rebalance(sl: dict, *, have, capacity: dict, profile: str, script: list[str] | None = None,
              clips: dict | None = None, keep: dict | None = None, promote: bool = False, priority: str | None = None,
              look: dict | None = None, frozen_lines=None, caps: dict | None = None, box_of=None,
              prompts: dict | None = None, library=None, ancient=None) -> dict:
    """Hàm thuần (không mạng, không đĩa). Mặc định (RC.PRIORITY = community_first, PO 02/12): beat chưa có ảnh thử NGUỒN
    CỘNG ĐỒNG trước (COMMUNITY_FIRST theo vai, trong trần loại, luật thế giới, cổng mở bài); chỉ beat còn thiếu mới cần AI,
    giữ AI theo KEEP_ORDER tới hết capacity, phần còn lại đi FALLBACK theo vai. `priority="ai_first"` = thứ tự cũ.

    have     tên file đã có trong ai_media (`ai_b012`, `clip_01`)
    capacity {"images": n, "clips": n} — ảnh chụp sổ hạn mức (hoặc ép tay)
    profile  fs | bud | bud_ancient
    script   câu kịch bản (điều kiện cảnh HF: câu có dữ liệu)
    clips    {câu: clip_NN} (clip_todo của plan)
    keep     {b: {source, via, ...}} beat đã hạ mà đã có media -> giữ nguyên, trừ khi `promote`
    look     sl["look"] khi tập bật lớp vibe (look PR 2): đạo diễn chọn khối ký ức 2–3 beat tư liệu theo lời (§4.5), ghi
             `b["memory"]` + `look.memory`. None -> y như trước. Chỉ profile RC.MEMORY_PROFILES (bud_ancient: không).
    frozen_lines câu đã có media được bảo vệ (Pexels đã gắn/đóng băng, clip, lock): không vào khối ký ức.
    ancient  [(từ, tới)] đoạn truyện cổ của tập lai BUD (asset_library.parse_ancient_lines): reuse/pano chỉ lấy ảnh cùng
             thế giới với beat. None/[] -> như trước.
    caps     trần ghi đè riêng tập này ({"pexels": .5, ...}, khoá RC.CAP_KEYS). None -> lấy `sl["caps_override"]` (được giữ
             qua mọi lần ghi lại); `{}` -> bỏ ghi đè, về trần profile. Trần hiệu lực + nguồn của nó ghi ở
             `rebalance.caps` / `rebalance.caps_source`.
    box_of   callable(tên ảnh) -> hộp chủ thể [x, y, w, h] 0..1 | None: khung cắt reuse theo chủ thể (không có -> REUSE_CROPS).
    prompts  {ai_bNNN: phần riêng của prompt ảnh} — thêm tín hiệu "câu cụ thể" cho SYMBOL (RC.CONCRETE_TERMS).
    CHỈ KHI THIẾU LƯỢT AI (capacity ảnh < số beat thiếu ảnh): vai trong RC.REUSE_FIRST_ROLES (và câu tả vật/người cụ thể ở
    vai trừu tượng) thử reuse ảnh AI của tập TRƯỚC cộng đồng; lượt AI còn trống sau đó được trả lại cho các beat reuse-trước
    (hạng giữ cao trước) -> reuse-trước không bao giờ làm giảm số ảnh AI mới. Đủ lượt AI -> y như tắt cờ.
    library  callable(beat, lời, prompt ảnh, frozenset asset_id đã lấy) -> {"asset": id, "why": ...} | None — nguồn kho
             (`library/image`, PO 04/12; media_plan dựng từ library/assets/manifest.jsonl). CHỈ khi thiếu lượt AI, vai
             RC.LIBRARY_ROLES, ngoài 0–40 s, trong trần `library` (RC.LIBRARY_CAP) + luật chuỗi nguồn: ở lượt cộng đồng-trước
             thử SAU reuse-trước và TRƯỚC nguồn cộng đồng; ở bảng FALLBACK chèn sau các mục reuse đứng đầu. Lượt AI còn trống
             thì beat kho được trả về AI (như reuse-trước). None -> y như trước (không có khoá `library` nào trong kết quả).
    Luôn tính từ `source_plan` nên cùng đầu vào cho JSON y hệt. Không cần cân (đủ lượt, không thiếu clip) -> trả bản sao y nguyên."""
    have = {str(x) for x in have}
    priority = priority or RC.PRIORITY
    if priority not in RC.PRIORITIES:
        raise ValueError(f"priority lạ {priority!r} ({' | '.join(RC.PRIORITIES)})")
    archival = priority == "archival_first"
    caps_arg = caps   # tham số gốc (None = không truyền --cap); `caps` bên dưới là trần đang dùng
    over = caps_override(sl.get("caps_override") if caps_arg is None else caps_arg)
    over_from = None if not over else ("shotlist.caps_override" if caps_arg is None else "tham số caps (--cap)")
    caps = _caps_for(profile, over, library=library is not None, priority=priority)
    capacity = {"images": max(0, int((capacity or {}).get("images", 0))), "clips": max(0, int((capacity or {}).get("clips", 0)))}
    out = copy.deepcopy(sl)
    beats = [b for b in out.get("beats", []) if b.get("lines")]
    keep = {} if promote else {int(k): v for k, v in (keep or {}).items()}
    fixed: dict[int, dict] = {}
    for b in beats:
        prev = {k: b[k] for k in ("source", *_REBAL_FIELDS) if k in b}
        b.setdefault("source_plan", b["source"])
        for k in _REBAL_FIELDS:
            b.pop(k, None)
        b["source"] = b["source_plan"]
        if b["b"] in keep and prev.get("source") != b["source_plan"]:
            fixed[b["b"]] = prev
    ctx = _Ctx(beats, have, profile, caps, script)
    ctx.box_of = box_of
    ctx.prompts = {str(k): str(v) for k, v in (prompts or {}).items()}
    ctx.library = library
    ctx.ancient = list(ancient or [])
    ctx.bible_props = [str(p) for p in (out.get("bible") or {}).get("props") or []]
    beat_of_line = {n: b for b in beats for n in b["lines"]}
    clip_beats: dict[int, str] = {}
    for line, clip in sorted(((int(k), str(v)) for k, v in (clips or {}).items() if str(k).isdigit()), key=lambda x: x[0]):
        if line in beat_of_line:
            clip_beats.setdefault(beat_of_line[line]["b"], clip)
    demand = [b for b in beats if b["source"] in AI_SOURCES and beat_image(b) not in have and b["b"] not in fixed
              and b["role"] not in RC.NEVER_DEMOTE_ROLES]
    missing_clips = [bn for bn, clip in sorted(clip_beats.items()) if clip not in have]
    enough_ai = len(demand) <= capacity["images"] if priority == "ai_first" else not demand
    if enough_ai and len(missing_clips) <= capacity["clips"] and not fixed and not sl.get("rebalance") and look is None:
        same = copy.deepcopy(sl)
        if caps_arg is not None:   # không cần cân nhưng trần riêng tập vẫn được ghi nhớ cho lần sau
            same.pop("caps_override", None)
            if over:
                same["caps_override"] = over
        return same
    ctx.clip_beats = set(clip_beats)
    if over:
        out["caps_override"] = over
    else:
        out.pop("caps_override", None)
    plan_q = quota([{**b, "source": b["source_plan"]} for b in beats])["actual"]
    # hạng giữ AI
    estab_first, char_first, seen_estab, seen_cast = set(), set(), set(), {}
    for b in beats:
        ch = ctx.chapter[b["b"]]
        if b["role"] == "ESTAB" and ch not in seen_estab:
            seen_estab.add(ch); estab_first.add(b["b"])
        if b["role"] == "CHAR":
            got = seen_cast.setdefault(ch, set())
            if set(b.get("cast") or []) - got:
                char_first.add(b["b"])
            got.update(b.get("cast") or [])
    rank = {b["b"]: _keep_rank(b, ctx, estab_first, char_first, set(clip_beats)) for b in beats}
    demand_ids = {b["b"] for b in demand}
    # giây đã chiếm: beat ngoài cầu (có ảnh / nguồn khác) + beat cố định từ lần trước
    for b in beats:
        if b["b"] in fixed:
            b.update({k: v for k, v in fixed[b["b"]].items()})
            for name in [b.get("reuse_of"), *(b.get("pano_of") or [])]:
                if name and b.get("via") not in RC.HOLD_VIAS:   # giữ ảnh beat trước không phải một lần dùng mới
                    ctx.uses.setdefault(name, []).append((b["lines"][0], b.get("crop") if b.get("reuse_of") == name else "pano"))
            if b.get("asset"):   # ảnh kho đã gắn từ lần trước: không gắn lần hai trong tập
                ctx.lib_taken.add(str(b["asset"]))
        if b["b"] not in demand_ids:
            ctx.add(_cat(b["source"]), b.get("via"), float(b.get("hold_s") or 0))
    by_role: dict[str, Counter] = {}
    community: list[int] = []
    reuse_first: list[int] = []
    library_first: list[int] = []
    if look is not None:   # lượt 0 (look PR 2): khối ký ức theo lời, trước nguồn cộng đồng thường
        mem = []
        groups = (_memory_groups(ctx, beats, demand_ids, clip_beats, fixed, set(frozen_lines or ()))
                  if profile in RC.MEMORY_PROFILES else [])
        for gid, grp in enumerate(groups, 1):
            for b, via in grp:
                b["memory"], b["community"] = gid, True
                b["demoted"] = (f"khối ký ức {gid} (look, theo lời) -> public/{via}; fill chỉ lấy tư liệu công cộng, "
                                "không có asset hợp thì về AI")
                by_role.setdefault(b["role"], Counter())[f"public/{via} (ký ức)"] += 1
                community.append(b["b"])
            mem.append({"id": gid, "beats": [b["b"] for b, _ in grp]})
        out.setdefault("look", copy.deepcopy(look))["memory"] = mem
    # reuse trước cộng đồng không được ăn phần trần reuse của beat KHÔNG có nguồn cộng đồng (REACT, CALLBACK, CHAR của FS,
    # beat đã `community_miss`...) mà bảng FALLBACK của vai mở đầu bằng reuse: để dành đủ giây cho chúng (ước lượng trên:
    # tính cả beat rồi sẽ được giữ AI khi còn lượt) và không xếp reuse sát chúng thành chuỗi > SOURCE_RUN_MAX; beat có nguồn
    # cộng đồng thì nhường.
    reserved = {} if archival else {b["b"]: float(b.get("hold_s") or 0) for b in demand
                if not b.get("memory") and ctx.start[b["b"]] >= RC.OPENING_S   # 0–40 s cấm reuse; ký ức đi public
                and (FALLBACK.get(b["role"]) or [("", "")])[0][0] == "reuse" and not _community_options(ctx, b, clip_beats)}
    reuse_reserve = sum(reserved.values())
    short_ai = capacity["images"] < len(demand)   # reuse trước cộng đồng CHỈ khi thiếu lượt AI (Lead 04/12: còn lượt thì vẽ mới)
    archival_first: list[int] = []
    if archival:   # PO 18/12 bước 1: tư liệu thật đúng chủ thể trước AI (không reuse-trước, không stock trước AI)
        for i, b in enumerate(beats):
            if b["b"] not in demand_ids or b.get("memory"):
                continue
            for src, via in _archival_options(ctx, b, clip_beats):
                got, _why = _option(ctx, i, b, src, via)
                if not got:
                    continue
                b.update(got)
                ctx.add(_cat(src), via, float(b.get("hold_s") or 0))
                b["community"], b["archival"] = True, True
                b["demoted"] = (f"tư liệu trước (PO 18/12) -> {src}/{via}; fill không có tư liệu hợp thì về AI, hết lượt AI thì "
                                "b-roll chung rồi mới tái dùng")
                by_role.setdefault(b["role"], Counter())[f"{src}/{via} (tư liệu trước)"] += 1
                community.append(b["b"])
                archival_first.append(b["b"])
                break
    elif priority == "community_first":   # lượt 1: nguồn cộng đồng trước, theo thời gian
        for i, b in enumerate(beats):
            if b["b"] not in demand_ids or b.get("memory"):
                continue
            copts = _community_options(ctx, b, clip_beats)
            first = _reuse_first_options(ctx, b) if copts and short_ai else []
            if copts and short_ai and ctx.library is not None and b["role"] in RC.LIBRARY_ROLES:
                first = first + [LIBRARY_OPTION]   # kho: sau reuse của chính tập, trước cộng đồng (PO 04/12)
            for src, via in first + copts:
                if src == "reuse" and (not ctx.share_ok("reuse", via, float(b.get("hold_s") or 0) + reuse_reserve)
                                       or ctx.makes_run(i, "reuse", also=reserved)):   # không chắn chuỗi ≤ 3 của các beat đó
                    continue   # phần trần reuse còn lại để dành cho beat không có nguồn cộng đồng -> beat này đi cộng đồng
                got, _why = _option(ctx, i, b, src, via)
                if not got:
                    continue
                b.update(got)
                ctx.add(_cat(src), via, float(b.get("hold_s") or 0))
                if src == "reuse":   # PO 04/12: ảnh AI của chính tập trước nguồn cộng đồng (vai/câu cụ thể)
                    _note_use(ctx, b, got)
                    b["demoted"] = (f"reuse trước cộng đồng (PO 04/12) -> reuse/{via}; lúc fill không gắn được thì đi tiếp "
                                    "bảng thay thế của vai")
                    by_role.setdefault(b["role"], Counter())[f"reuse/{via} (reuse trước)"] += 1
                    reuse_first.append(b["b"])
                elif src == "library":
                    _note_use(ctx, b, got)
                    b["demoted"] = (f"kho trước cộng đồng (PO 04/12) -> library/{via} ({got['asset']}); lúc fill không gắn được "
                                    "thì đi tiếp bảng thay thế của vai")
                    by_role.setdefault(b["role"], Counter())[f"library/{via} (kho trước)"] += 1
                    library_first.append(b["b"])
                else:
                    b["community"] = True
                    b["demoted"] = f"cộng đồng trước (PO 02/12) -> {src}/{via}; không có asset hợp thì fill trả về AI"
                    by_role.setdefault(b["role"], Counter())[f"{src}/{via} (cộng đồng trước)"] += 1
                    community.append(b["b"])
                break
    # Lượt AI còn trống (reuse-trước đã lấy bớt beat): trả beat reuse-trước về AI, hạng giữ cao trước -> dùng hết lượt AI.
    spare = capacity["images"] - (len(demand) - len(community) - len(reuse_first) - len(library_first))
    if spare > 0 and (reuse_first or library_first):
        back = sorted((beats[ctx.idx[n]] for n in reuse_first + library_first), key=lambda b: (rank[b["b"]], b["b"]))[:spare]
        for b in back:
            hold, via, src = float(b.get("hold_s") or 0), b["via"], b["source"]
            ctx.secs[src] -= hold
            if src == "library":
                ctx.lib_taken.discard(b.get("asset"))
            elif via not in RC.HOLD_VIAS and (b["lines"][0], b.get("crop")) in ctx.uses.get(b.get("reuse_of"), []):
                ctx.uses[b["reuse_of"]].remove((b["lines"][0], b.get("crop")))
            c = by_role[b["role"]]
            c[f"library/{via} (kho trước)" if src == "library" else f"reuse/{via} (reuse trước)"] -= 1
            by_role[b["role"]] = +c
            if not by_role[b["role"]]:
                del by_role[b["role"]]
            for k in _REBAL_FIELDS:
                b.pop(k, None)
            b["source"] = b["source_plan"]
            (library_first if src == "library" else reuse_first).remove(b["b"])
    rest = [b for b in demand if b["b"] not in set(community) | set(reuse_first) | set(library_first)]
    ai_needed_s = sum(float(b.get("hold_s") or 0) for b in rest)
    order = sorted(rest, key=lambda b: (rank[b["b"]], -float(b.get("hold_s") or 0) if rank[b["b"]] == 4 else 0.0, b["b"]))
    kept = {b["b"] for b in order[:capacity["images"]]}
    demoted = {b["b"] for b in order[capacity["images"]:]}
    for b in order[:capacity["images"]]:
        ctx.add("ai", None, float(b.get("hold_s") or 0))
    unresolved, over_cap = [], []
    for i, b in enumerate(beats):
        if b["b"] not in demoted:
            continue
        skipped = []
        got = None
        # chốt cuối (trong trần, trong luật chuỗi): reuse ESTAB gần nhất của chương, rồi giữ ảnh beat trước (≤ 9 s).
        # Không lựa chọn nào vừa -> beat Ở LẠI AI (cần thêm ảnh ngoài lượt), báo `degraded`; KHÔNG vượt trần.
        chain = _with_library(ctx, b, fill_options(b["role"], priority, bool(b.get("motif"))))   # archival_first: kho đứng đầu
        for src, via in list(dict.fromkeys(chain + list(final_chain(priority)))):
            got, why = _option(ctx, i, b, src, via)
            if got:
                break
            skipped.append(why)
        b["keep_rank"] = KEEP_ORDER[rank[b["b"]]]
        if not got:
            unresolved.append(b["b"])
            b["demoted"] = "AI cạn nhưng không nguồn thay nào vừa trần/luật -> vẫn cần ảnh AI (degraded); " + "; ".join(skipped[-3:])
            continue
        b.update(got)
        _note_use(ctx, b, got)
        ctx.add(_cat(b["source"]), b.get("via"), float(b.get("hold_s") or 0))
        b["demoted"] = (f"AI cạn: hạng {b['keep_rank']} ngoài {capacity['images']} ảnh còn lượt -> {b['source']}/{b['via']}"
                        + (f" (bỏ: {'; '.join(skipped)})" if skipped else ""))
        by_role.setdefault(b["role"], Counter())[f"{b['source']}/{b['via']}"] += 1
    # clip: thiếu file mà hết lượt clip -> thứ tự dự phòng mục 4
    clip_fb = {}
    for bn in missing_clips[capacity["clips"]:]:
        b = beats[ctx.idx[bn]]
        b["clip_fallback"] = list(RC.CLIP_FALLBACK_LINE1 if 1 in b["lines"] else RC.CLIP_FALLBACK_ORDER)
        clip_fb[clip_beats[bn]] = b["clip_fallback"]
    # sàn cảnh động (bài ≥ 600 s: 1 cảnh / 3 phút): clip + pano/video đã hạ; thiếu thì parallax ở ESTAB giữa bài
    motion = {"required": 0, "planned": 0, "added_parallax": [], "missing": 0}
    if ctx.total >= RC.MIN_SECONDS_FOR_MOTION_FLOOR:
        motion["required"] = math.ceil(ctx.total / RC.SECONDS_PER_MOTION_SCENE)
        planned = len(clip_beats) + sum(1 for b in beats if b.get("via") in ("pano", "video", "pdvideo") and b["b"] not in clip_beats)
        short = max(0, motion["required"] - planned)
        moved = {b["reuse_of"] for b in beats if b.get("via") == "hold_move"}   # ảnh đang được giữ + đổi tư thế: không parallax
        base = [b for b in beats if b["b"] not in clip_beats and b["source"] in AI_SOURCES and beat_image(b) in have
                and beat_image(b) not in moved
                and ctx.start[b["b"]] >= RC.OPENING_S and float(b.get("hold_s") or 0) >= RC.PARALLAX_MIN_HOLD_S]
        for k in range(short):   # ESTAB giữa bài trước; hết ESTAB thì ảnh có chủ thể (CHAR/PLACE/BREATH/INSERT) để tách lớp
            target = ctx.total * (k + 1) / (short + 1)
            free = [b for b in base if not b.get("motion")]
            tier = [b for b in free if b["role"] == "ESTAB"] or [b for b in free if b["role"] in ("CHAR", "PLACE", "BREATH", "INSERT")]
            pick = min(tier, key=lambda b: (abs(ctx.start[b["b"]] - target), b["b"]), default=None)
            if pick is None:
                break
            pick["motion"] = "parallax"; motion["added_parallax"].append(pick["b"])
        motion["added_parallax"].sort()
        motion["planned"] = planned + len(motion["added_parallax"])
        motion["missing"] = max(0, motion["required"] - motion["planned"])
    q = quota(beats)
    effective = dict(q["actual"])
    effective["pexels_video"] = round(ctx.secs["pexels_video"] / ctx.total, 4)
    effective["pdvideo"] = round(ctx.secs["pdvideo"] / ctx.total, 4)
    ai_share = effective.get("ai", 0) + effective.get("flow", 0)
    degraded = ai_share < RC.AI_SOFT_FLOOR or bool(unresolved) or bool(over_cap)
    out["version"] = 2
    out["quota"] = quota(beats, effective)
    out["rebalance"] = {
        "capacity": capacity, "profile": profile, "caps": caps, "priority": priority,
        "caps_source": {"set": RC.CAPS_SET, "profile": profile, "override": over, "override_from": over_from},
        "reuse_first": len(reuse_first), "hold_move": sum(1 for b in beats if b.get("via") == "hold_move"),
        "archival_first": len(archival_first),
        "community": len(community), "ai_needed": len(rest), "ai_needed_share": round(ai_needed_s / ctx.total, 4),
        "ai_slack": max(0, capacity["images"] - len(rest)),
        "demand": len(demand), "kept": [b["b"] for b in order[:capacity["images"]]],   # thứ tự ưu tiên tạo
        "images_to_make": len(kept) + len(unresolved),
        "demoted": len(demoted), "fixed": sorted(fixed), "by_role": {r: dict(sorted(c.items())) for r, c in sorted(by_role.items())},
        "before": plan_q, "after": effective, "ai_share": round(ai_share, 4), "ai_floor": RC.AI_SOFT_FLOOR,
        "degraded": degraded, "unresolved": unresolved, "over_cap": over_cap, "clip_fallback": clip_fb, "motion": motion,
        # 03/12 PR 2: thứ tự xoay nhà video stock lúc render (pexels_long.prepare); shotlist cũ không có khoá -> chỉ Pexels
        "stock_order": list(RC.STOCK_VIDEO_ORDER.get(profile, ("pexels",))),
    }
    if library is not None:   # nguồn kho (PO 04/12): số beat nhận ảnh kho + asset_id theo beat (fill gắn đúng ảnh này)
        out["rebalance"]["library"] = sum(1 for b in beats if b["source"] == "library")
        out["rebalance"]["library_first"] = len(library_first)
    return out


def rebalance_report(sl: dict) -> list[str]:
    rb = sl.get("rebalance")
    if not rb:
        return []
    caps = rb.get("caps") or {}
    out = [f"  cân lại ({rb['profile']}, {rb.get('priority', 'ai_first')}, capacity ảnh {rb['capacity']['images']} / clip "
           f"{rb['capacity']['clips']}): beat thiếu ảnh {rb['demand']}, "
           + (f"tư liệu trước {rb.get('archival_first', 0)}, " if rb.get("priority") == "archival_first" else
              f"reuse trước cộng đồng {rb.get('reuse_first', 0)}, ")
           + f"cộng đồng nhận {rb.get('community', 0)}, "
           f"còn cần AI {rb.get('ai_needed', rb['demand'])} ({rb.get('ai_needed_share', 0):.0%} giây), giữ AI {len(rb['kept'])}, "
           f"hạ {rb['demoted']}, còn phải tạo {rb['images_to_make']} ảnh"]
    cs = rb.get("caps_source") or {}
    if cs:
        over = cs.get("override") or {}
        out.append(f"  trần đang dùng: bộ {cs.get('set')} / profile {cs.get('profile')}"
                   + (" + ghi đè riêng tập (" + cs.get("override_from", "?") + "): "
                      + ", ".join(f"{k}={v:.0%}" for k, v in over.items()) if over else " (không ghi đè riêng tập)"))
    if "hold_move" in rb:
        out.append(f"  giữ + đổi tư thế máy (hold_move): {rb['hold_move']} beat")
    keys = ["ai", "flow", "pexels", "public", "hf", "reuse", "text", "chapter"]
    if "library" in rb:
        out.append(f"  kho ảnh (library): {rb['library']} beat nhận ảnh kho, trong đó {rb.get('library_first', 0)} trước cộng đồng")
        keys.insert(6, "library")
    out.append("  nguồn (giây) kế hoạch/hiệu lực/trần: " + " · ".join(
        f"{k} {rb['before'].get(k, 0):.0%}/{rb['after'].get(k, 0):.0%}" + (f"/{caps[k]:.0%}" if k in caps else "") for k in keys))
    out.append(f"  con: pexels video {rb['after'].get('pexels_video', 0):.0%}/{caps.get('pexels_video', 0):.0%} · "
               f"pdvideo {rb['after'].get('pdvideo', 0):.0%}/{caps.get('pdvideo', 0):.0%}")
    for role, c in rb.get("by_role", {}).items():
        out.append(f"  hạ {role}: " + ", ".join(f"{k} {v}" for k, v in c.items()))
    m = rb.get("motion") or {}
    if m.get("required"):
        out.append(f"  cảnh động: cần {m['required']}, có kế hoạch {m['planned']} (thêm parallax beat {m['added_parallax']}), thiếu {m['missing']}")
    if rb.get("clip_fallback"):
        out.append(f"  clip dự phòng (hết lượt clip): {rb['clip_fallback']}")
    if rb.get("ai_share", 1) < rb.get("ai_floor", 0):
        out.append(f"  !! AI dưới sàn: {rb['ai_share']:.0%} < {rb['ai_floor']:.0%} (vẫn chạy, degraded)")
    if rb.get("unresolved"):
        out.append(f"  !! {len(rb['unresolved'])} beat không có nguồn thay, vẫn cần ảnh AI: {rb['unresolved'][:12]}")
    if rb.get("over_cap"):
        out.append(f"  !! {len(rb['over_cap'])} beat đi chốt cuối reuse vượt trần: {rb['over_cap'][:12]}")
    out.append(f"  degraded: {str(bool(rb.get('degraded'))).lower()}")
    return out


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
    out.append("  nguồn (giây): " + " · ".join(f"{k} {v:.0%}/{sl['quota']['target'].get(k, 0):.0%}" for k, v in sl["quota"]["actual"].items()))
    bible = sl["bible"]
    out.append(f"  bible: cast {list(bible['cast'])} · props {bible['props'][:5]} · mô-típ {[m['prop'] for m in bible['motifs']]}")
    fact_char = [b["b"] for b in beats if b["fact_terms"] and b["role"] in ("CHAR", "REACT")]
    out.append(f"  câu factpack mang CHAR/REACT: {fact_char or 0}")
    for w in sl["warnings"]:
        out.append(f"  !! {w}")
    out.extend(rebalance_report(sl))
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

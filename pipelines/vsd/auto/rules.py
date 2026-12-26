"""Luật nội dung VSD kiểm tất định (chạy TRƯỚC lượt soát agy, rẻ và không bao giờ sai kiểu mô hình).

Luật kênh: chỉ chuyện trước 1858; không chạm tranh chấp lãnh thổ hiện nay; không hạ thấp vùng miền; số liệu sử ghi
"sử chép" (hoặc "<sách> chép"); giai thoại gắn "tương truyền". Phần cần hiểu nghĩa (bịa lời, suy diễn, hạ thấp
vùng miền tinh vi) do lượt soát agy độc lập làm; ở đây chỉ chặn cái đo được bằng chữ.
"""
from __future__ import annotations

import re
import unicodedata

CUTOFF_YEAR = 1858
FACT_KINDS = ("su_lieu", "so_lieu", "tuong_truyen")

# Cụm chặn cứng (so sau khi bỏ dấu, chữ thường). Lãnh thổ hiện nay + vài từ miệt thị vùng miền phổ biến.
BLOCKED_TERMS = (
    "hoang sa", "truong sa", "bien dong", "tranh chap", "chu quyen bien", "duong luoi bo", "duong chin doan",
    "gac ma", "paracel", "spratly", "nam hai cuu doan",
    "parky", "bac ky cho", "nam ky an", "bac ky an", "dan mien nui moi ro", "moi ro", "nha que",
)
# Viết đủ dấu thì vô can, bỏ dấu mới trùng cụm chặn: "biển động" là sóng to, không phải "biển Đông".
INNOCENT = re.compile(r"\bbiển\s+động\b", re.I)
LEGEND_MARK = "tuong truyen"

# ---- trần đo được của bản lời (MỘT nguồn: lint ở spec.draft_lint và lời giao viết agy.write_prompt cùng đọc ở đây)
LINES_MIN, LINES_MAX = 8, 16              # số câu máy chặn
WORDS_MAX, FIRST_WORDS_MAX = 32, 22       # từ / câu (TTS hụt hơi), câu mở
# Đích khi viết (chặt hơn trần một nấc để bản đầu không sát vạch).
TARGET_LINES, TARGET_WORDS, TARGET_FIRST_WORDS = (9, 14), 30, 20
MIN_IMAGE_LINES = 3                       # ít nhất N câu dùng visual image
MAX_NUMBER = 1                            # tối đa N visual number (một cơ chế tròn mỗi video)
YEAR_ITEMS = (1, 2)                       # số mốc của visual year
# Trần ký tự chữ trên hình theo trường của visual ("quote" = visual.text của kind quote; "label" dùng chung cho nhãn
# mốc năm và nhãn số).
VISUAL_LIMITS = {"note": 28, "big": 10, "text": 22, "label": 18, "suffix": 8, "snippet": 70, "a_lab": 14, "a_val": 14,
                 "b_lab": 14, "b_val": 14, "quote": 90, "source": 40}
HOOK_WORDS_MAX = (16, 12)                 # thẻ mở: cụm 1, cụm 2
FOOT_MAX, CLOSE_MAX, TITLE_MAX = 32, 46, 60


def fold(text: str) -> str:
    t = unicodedata.normalize("NFD", (text or "").replace("**", "")).replace("đ", "d").replace("Đ", "D")
    t = "".join(c for c in t if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w]+", " ", t)).strip()


def has_phrase(text: str, phrase: str) -> bool:
    return f" {fold(phrase)} " in f" {fold(text)} "


def blocked_terms(text: str) -> list[str]:
    text = INNOCENT.sub(" ", unicodedata.normalize("NFC", text or ""))
    return [t for t in BLOCKED_TERMS if has_phrase(text, t)]


def late_years(text: str) -> list[int]:
    """Năm viết bằng số >= 1858 (chặn chuyện thời Pháp thuộc trở về sau)."""
    return [int(y) for y in re.findall(r"(?<!\d)(1[89]\d\d|20\d\d)(?!\d)", text or "") if int(y) >= CUTOFF_YEAR]


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)*", (text or "").replace("**", "")))


def fact_text(topic: dict) -> str:
    """Nguồn sự thật cho cổng số: CHỈ dữ kiện + nguồn + năm (không gồm title_hint/angle do người soạn viết tự do)."""
    parts = [f["text"] for f in topic.get("facts", [])]
    parts += [f"{s.get('name', '')} {s.get('where', '')}" for s in topic.get("sources", [])]
    parts += [str(topic.get("era_year", ""))]
    return "\n".join(parts)


# "sử chép", "Toàn thư chép", "Hậu Hán thư chép", "Đại Việt sử lược chép", "Cương mục chép"... (không nhận "cá chép").
CITE = re.compile(r"\b(?:su|thu|luoc|luc|ky|sach|muc|chi|bien|kinh|truyen)\s+chep\b")


def cites(text: str) -> bool:
    return bool(CITE.search(fold(text)))


def _bigrams(text: str) -> set[str]:
    w = fold(text).split()
    return {f"{a} {b}" for a, b in zip(w, w[1:])}


def visible_texts(draft: dict) -> list[tuple[str, int | None, str]]:
    """Mọi chữ người xem nghe/thấy: (nơi, câu gắn với nó hoặc None, chữ). Chữ trên hình gắn với câu đang đọc."""
    lines = draft.get("lines") or []
    n = len(lines)
    out: list[tuple[str, int | None, str]] = [("tiêu đề", None, str(draft.get("title", ""))),
                                              ("mô tả", -1, str(draft.get("description_first_line", ""))),
                                              ("dòng chân", None, str(draft.get("foot", "")))]
    for i, ln in enumerate(lines):
        out.append((f"câu {i + 1}", i, str(ln.get("text", ""))))
        v = ln.get("visual") if isinstance(ln.get("visual"), dict) and 0 < i < n - 1 else {}
        bits = [str(v[k]) for k in ("note", "big", "text", "source", "snippet", "suffix", "label", "a_lab", "a_val",
                                    "b_lab", "b_val") if isinstance(v.get(k), str)]
        if isinstance(v.get("value"), int) and not isinstance(v.get("value"), bool):
            bits.append(str(v["value"]))
        for it in v.get("items") or [] if isinstance(v.get("items"), list) else []:
            if isinstance(it, dict):
                bits += [str(it.get("yr", "")), str(it.get("label", ""))]
        if bits:
            out.append((f"chữ trên hình câu {i + 1}", i, " · ".join(bits).replace("[[", "").replace("]]", "")))
    if n:
        out.append(("chữ thẻ mở", 0, " ".join(str(x) for x in draft.get("hook_words") or [])))
        out.append(("câu kết trên hình", n - 1, str(draft.get("close_text", ""))))
    return out


def draft_issues(draft: dict, topic: dict) -> list[str]:
    """Lỗi tất định của một bản lời: áp cho lời đọc VÀ mọi chữ trên hình (thẻ mở, thẻ cảnh, dòng chân, câu kết),
    tiêu đề, mô tả. Luật so_lieu/tuong_truyen đối chiếu với dữ kiện trong FILE ĐỀ, không tin `facts` do bên viết tự khai."""
    issues: list[str] = []
    facts = {f["id"]: f for f in topic.get("facts", [])}
    lines = draft.get("lines") or []
    allowed_nums = numbers(fact_text(topic))
    other = [f for f in topic.get("facts", []) if f.get("kind", "su_lieu") != "so_lieu"]
    count_nums = set().union(*[numbers(f["text"]) for f in topic.get("facts", []) if f.get("kind") == "so_lieu"]) \
        - set().union(set(), *[numbers(f["text"]) for f in other])
    plain = set().union(set(), *[_bigrams(f["text"]) for f in topic.get("facts", []) if f.get("kind") != "tuong_truyen"])
    legend = [b for b in (_bigrams(f["text"]) - plain for f in topic.get("facts", []) if f.get("kind") == "tuong_truyen")
              if len(b) >= 2]
    anchor = {i: str(ln.get("text", "")) for i, ln in enumerate(lines)}
    for where, li, text in visible_texts(draft):
        for y in late_years(text):
            issues.append(f"{where}: nhắc năm {y} (kênh chỉ kể chuyện trước {CUTOFF_YEAR})")
        for t in blocked_terms(text):
            issues.append(f"{where}: có cụm cấm “{t}” (tranh chấp lãnh thổ / miệt thị vùng miền)")
        for num in sorted(numbers(text) - allowed_nums):
            issues.append(f"{where}: số {num} không có trong dữ kiện của đề")
        base = text if li == -1 else anchor.get(li, "")
        hit = sorted(numbers(text) & count_nums)
        if hit:
            if li is None:
                issues.append(f"{where}: không đặt số liệu sử ({', '.join(hit)}) ở đây vì không ghi được “sử chép”")
            elif not cites(base):
                issues.append(f"{where}: nêu số liệu sử ({', '.join(hit)}) mà câu đang đọc không ghi “sử chép”"
                              " (hoặc “<sách> chép”)")
        if any(len(b & _bigrams(text)) >= 2 for b in legend):
            if li is None or li == -1:
                # Tiêu đề, mô tả, dòng chân không gắn câu đọc nào: chính chữ đó phải nói "tương truyền".
                if not has_phrase(text, LEGEND_MARK):
                    issues.append(f"{where}: kể chi tiết giai thoại (dữ kiện tương truyền) mà không nói “tương truyền”"
                                  " — không đặt giai thoại ở đây")
            elif not has_phrase(base, LEGEND_MARK):
                issues.append(f"{where}: kể chi tiết của dữ kiện tương truyền mà câu đang đọc không nói “tương truyền”")
    fact_folds = [fold(f["text"]) for f in topic.get("facts", [])]
    src_folds = [fold(s.get("name", "")) for s in topic.get("sources", [])]
    for i, ln in enumerate(lines[1:-1], start=1):
        v = ln.get("visual") if isinstance(ln.get("visual"), dict) else {}
        if v.get("kind") == "quote" and isinstance(v.get("text"), str):
            q = fold(v["text"].replace("[[", "").replace("]]", ""))
            if q and not any(q in ff for ff in fact_folds):
                issues.append(f"chữ trên hình câu {i + 1}: trích dẫn “{v['text'][:60]}” không có nguyên văn trong dữ kiện"
                              " của đề")
        if v.get("kind") == "source" and isinstance(v.get("snippet"), str):
            q = fold(v["snippet"].replace("[[", "").replace("]]", ""))
            if q and not any(q in ff for ff in fact_folds):
                issues.append(f"chữ trên hình câu {i + 1}: thẻ nguồn “{v['snippet'][:60]}” không có nguyên văn trong dữ"
                              " kiện của đề")
        if v.get("kind") in ("quote", "source") and isinstance(v.get("source"), str):
            sv = fold(v["source"])
            if not sv or not any(sv == sf or sv in sf for sf in src_folds if sf):
                issues.append(f"chữ trên hình câu {i + 1}: nguồn “{v['source'][:40]}” không phải nguồn của đề")
    for i, ln in enumerate(lines):
        refs = ln.get("facts")
        if refs is None:
            refs = []
        if not isinstance(refs, list):
            issues.append(f"câu {i + 1}: facts phải là danh sách id")
            continue
        for ref in refs:
            if ref not in facts:
                issues.append(f"câu {i + 1}: dẫn dữ kiện {ref} không có trong đề")
        kinds = {facts[r].get("kind", "su_lieu") for r in refs if isinstance(r, str) and r in facts}
        if "tuong_truyen" in kinds and not has_phrase(ln["text"], LEGEND_MARK):
            issues.append(f"câu {i + 1}: kể giai thoại (dữ kiện tương truyền) mà không nói “tương truyền”")
        if "so_lieu" in kinds and not cites(ln["text"]):
            issues.append(f"câu {i + 1}: nêu số liệu sử mà không ghi “sử chép” (hoặc “<sách> chép”)")
        if not refs and i != len(lines) - 1:
            issues.append(f"câu {i + 1}: không dẫn dữ kiện nào của đề (mọi câu kể phải bám dữ kiện)")
    return list(dict.fromkeys(issues))


def topic_issues(topic: dict) -> list[str]:
    """Luật nội dung áp lên chính file chủ đề (Lead soạn): đề vi phạm thì không bao giờ vào vòng."""
    issues = []
    year = topic.get("era_year")
    if isinstance(year, int) and year >= CUTOFF_YEAR:
        issues.append(f"era_year {year} >= {CUTOFF_YEAR}")
    # Không gồm dòng nguồn: tên bản dịch/năm xuất bản (vd "bản dịch 1993") là hợp lệ.
    blob = "\n".join([topic.get("title_hint", ""), topic.get("angle", ""),
                      *[f.get("text", "") for f in topic.get("facts", [])], " ".join(topic.get("seo_keywords", []))])
    for t in blocked_terms(blob):
        issues.append(f"có cụm cấm “{t}”")
    for y in late_years(blob):
        issues.append(f"nhắc năm {y} >= {CUTOFF_YEAR}")
    return issues

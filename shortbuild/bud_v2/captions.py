"""Phụ đề chạy theo lời: 1–3 từ mỗi lần, IN HOA, chữ ~6–7% chiều cao, đặt ở 50–65% chiều cao (phần thuần)."""
from __future__ import annotations

import itertools
import re

H = 1920
W = 1080
BASE_PX = 128            # 6,7% chiều cao
MIN_PX = 112             # 5,8% — chụm dài hơn thì tách
MAX_TEXT_W = 960         # chừa lề 60 px mỗi bên
CENTER_Y = round(0.58 * H)
HOLD_S = 0.12            # giữ chụm cuối câu thêm chút sau từ cuối

_NARROW = set("IJ.,:;!'|1ÍÌỈĨỊ")
_WIDE = set("MWƯỨỪỬỮỰ")
_TRAIL = re.compile(r"[,.;:…]+$")


def upper(s: str) -> str:
    return s.upper()


def text_width(text: str, px: float) -> float:
    """Ước bề ngang chữ IN HOA đậm (Be Vietnam Pro 900) theo bảng hệ số ký tự; dư ~5% cho an toàn."""
    w = 0.0
    for ch in text:
        if ch == " ":
            w += 0.30
        elif ch in _NARROW:
            w += 0.36
        elif ch in _WIDE:
            w += 0.95
        else:
            w += 0.74
    return w * px * 1.05


def fit_px(text: str, base: int = BASE_PX, max_w: int = MAX_TEXT_W) -> int:
    """Cỡ chữ lớn nhất ≤ base để chụm vừa một dòng."""
    w = text_width(text, base)
    return base if w <= max_w else int(base * max_w / w)


def _display(word: str) -> str:
    return upper(_TRAIL.sub("", word))


def _clauses(ws: list[dict]) -> list[list[dict]]:
    """Cắt câu thành vế theo dấu câu cuối từ (, . ; : … ? !)."""
    out, cur = [], []
    for w in ws:
        cur.append(w)
        if _TRAIL.search(w["w"]) or w["w"].endswith(("?", "!")):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def split_clause(ws: list[dict], *, max_words: int = 3, min_px: int = MIN_PX) -> list[list[dict]]:
    """Chia một vế thành chụm 1–`max_words` từ bằng quy hoạch động: ưu tiên chụm 2–3 từ đều nhau, không cắt ngang
    cụm từ khoá (**…**), tránh chụm 1 từ lẻ, mỗi chụm phải vừa một dòng ở cỡ ≥ `min_px` (trừ khi chỉ một từ)."""
    n = len(ws)
    if n == 0:
        return []
    inf = float("inf")

    def cost(i: int, j: int) -> float:          # chụm ws[i:j]
        k = j - i
        if k > max_words:
            return inf
        if k > 1 and fit_px(" ".join(_display(x["w"]) for x in ws[i:j])) < min_px:
            return inf
        c = {1: 4.0, 2: 0.6, 3: 0.0}.get(k, 1.0) if n > 1 else 0.0
        if k == 1 and n > 1:
            c -= 0.01 * i       # hoà điểm: từ lẻ để cuối vế ("NHIỀU NGƯỜI | NGHĨ" hơn "NHIỀU | NGƯỜI NGHĨ")
        if 0 < i < n and ws[i - 1]["kw"] and ws[i]["kw"]:   # ranh giới trái cắt ngang cụm từ khoá
            c += 6.0
        return c

    best = [0.0] + [inf] * n
    prev = [0] * (n + 1)
    for j in range(1, n + 1):
        for i in range(max(0, j - max_words), j):
            v = best[i] + cost(i, j)
            if v < best[j]:
                best[j], prev[j] = v, i
    groups, j = [], n
    while j > 0:
        i = prev[j]
        groups.append(ws[i:j])
        j = i
    return groups[::-1]


def chunk_words(words: list[dict], *, max_words: int = 3, min_px: int = MIN_PX) -> list[dict]:
    """Gom từ thành chụm phụ đề trong từng câu: tối đa `max_words`, vừa một dòng ở cỡ ≥ `min_px`,
    ngắt ở dấu câu, giữ nguyên cụm từ khoá. Chụm hiện từ đầu từ đầu tiên tới đầu chụm sau (hoặc cuối câu + HOLD_S).
    Trả [{"words": [{"w","kw"}], "text", "t0", "t1", "px", "line"}]."""
    chunks: list[dict] = []
    by_line: dict[int, list[dict]] = {}
    for w in words:
        by_line.setdefault(w["line"], []).append(w)
    for li in sorted(by_line):
        groups = [g for cl in _clauses(by_line[li]) for g in split_clause(cl, max_words=max_words, min_px=min_px)]
        line_end = max(x["t1"] for x in by_line[li])
        for gi, g in enumerate(groups):
            text = " ".join(_display(x["w"]) for x in g)
            t0 = g[0]["t0"]
            t1 = groups[gi + 1][0]["t0"] if gi + 1 < len(groups) else line_end + HOLD_S
            chunks.append({"line": li, "words": [{"w": _display(x["w"]), "kw": x["kw"]} for x in g],
                           "text": text, "t0": round(t0, 3), "t1": round(t1, 3), "px": fit_px(text)})
    # câu sau bắt đầu sớm hơn lúc chụm trước tắt -> cắt chụm trước (không chồng hai chụm)
    for a, b in itertools.pairwise(chunks):
        a["t1"] = min(a["t1"], b["t0"])
    return chunks


def finalize(chunks: list[dict], card_start: float) -> list[dict]:
    """Chụm đầu tiên hiện từ khung 0 (câu mở hiện ngay); bỏ/cắt chụm đè lên thẻ kết."""
    out = []
    for c in chunks:
        if c["t0"] >= card_start - 0.05:
            continue
        c = dict(c)
        c["t1"] = min(c["t1"], card_start)
        out.append(c)
    if out:
        out[0]["t0"] = 0.0
    return out


def caption_errors(chunks: list[dict], *, max_words: int = 3, min_px: int = 100, max_px: int = 135) -> list[str]:
    """Kiểm phụ đề đã dựng: 1–3 từ, IN HOA, cỡ trong ~5,2–7% chiều cao, chụm đầu ở khung 0."""
    errs = []
    if chunks and chunks[0]["t0"] > 0:
        errs.append(f"phụ đề đầu hiện ở {chunks[0]['t0']} s, phải từ khung 0")
    for c in chunks:
        if not 1 <= len(c["words"]) <= max_words:
            errs.append(f"chụm {c['text']!r} có {len(c['words'])} từ")
        if c["text"] != upper(c["text"]):
            errs.append(f"chụm {c['text']!r} chưa IN HOA")
        if not min_px <= c["px"] <= max_px:
            errs.append(f"chụm {c['text']!r} cỡ {c['px']} px ngoài {min_px}-{max_px}")
        if c["t1"] <= c["t0"]:
            errs.append(f"chụm {c['text']!r} độ dài ≤ 0")
    if not 0.50 * H <= CENTER_Y <= 0.65 * H:
        errs.append("tâm phụ đề ngoài 50–65% chiều cao")
    return errs

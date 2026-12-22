"""Gợi ý bảng `say` cho Long mới (#987). CHỈ ĐỌC, CHỈ IN; chạy được trước `takes`.

    python scripts/say_suggest.py <topic>

Đọc lời trong data/long/<topic>/chNN.json (theo spec.chapters) và in hai nhóm:
  (a) từ trong lời đã có trong từ điển chung (data/say_lexicon.json): bật bằng `"say_shared": true` trong spec
      thì khỏi chép tay; bảng `say` riêng của topic vẫn thắng.
  (b) từ lạ chưa có cách đọc ở đâu (không trong từ điển chung, không trong `say` của topic): chữ Latin không phải
      tiếng Việt, chữ viết tắt in hoa, số kèm đơn vị. Đây là heuristic, có thể sót hoặc thừa.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motion" / "long"))
from factory.console import utf8_console  # noqa: E402

import say_lexicon  # noqa: E402

# Âm tiết tiếng Việt không dấu: phụ âm đầu + nguyên âm + phụ âm cuối hợp lệ. Từ ASCII không khớp coi là chữ nước ngoài.
_VN_SYL = re.compile(r"^(ngh|ng|nh|ch|gh|gi|kh|ph|qu|th|tr|[bcdghklmnpqrstvx])?[aeiouy]{1,3}(ch|ng|nh|[cmnpt])?$")
_FOREIGN_LETTERS = set("fjwz")
UNITS = ("%", "km", "kg", "cm", "mm", "mg", "ml", "gb", "mb", "tb", "kb", "mhz", "ghz", "hz", "kw", "kwh", "fps", "bpm",
         "usd", "vnd", "eur", "m", "g", "t", "k", "l", "w", "v", "°c", "°f", "$", "€", "£")
_NUM_UNIT = re.compile(r"^(?:[$€£]\d[\d.,]*|\d[\d.,]*(?:" + "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True)) + r"))$", re.I)
_NUM = re.compile(r"^\d[\d.,]*$")


def _strip_marks(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").replace("đ", "d").replace("Đ", "D")


def is_foreign_latin(word: str) -> bool:
    """Chữ Latin không phải tiếng Việt: chỉ gồm chữ ASCII (không dấu), dài >= 2, có f/j/w/z hoặc không khớp âm tiết Việt."""
    if len(word) < 2 or not re.fullmatch(r"[A-Za-z][A-Za-z'\-]*", word):
        return False
    parts = [p for p in re.split(r"[-']", word.lower()) if p]
    return any((set(p) & _FOREIGN_LETTERS) or not _VN_SYL.match(p) for p in parts)


def is_acronym(word: str) -> bool:
    return len(word) >= 2 and word.isupper() and re.fullmatch(r"[A-Z0-9][A-Z0-9&.\-]*", word) is not None and any(c.isalpha() for c in word)


def line_texts(topic: str, root: Path | None = None) -> list[str]:
    sd = (root or ROOT) / "data" / "long" / topic
    spec = json.loads((sd / "spec.json").read_text(encoding="utf-8"))
    out = []
    for c in spec.get("chapters", []):
        f = sd / f"{c}.json"
        if not f.exists():
            continue
        for x in json.loads(f.read_text(encoding="utf-8")).get("lines", []):
            out.append(x["t"] if isinstance(x, dict) else x)
    return out


def analyze(texts: list[str], topic_say: dict, lexicon: dict) -> tuple[list, list]:
    """(trong từ điển chung, lạ). Mỗi phần tử là (từ, số lần, ghi chú)."""
    topic_keys = {say_lexicon.norm_key(k) for k in topic_say}

    def covered(word: str, table) -> str | None:
        for k in ("=" + word, word.lower()):
            if k in table:
                return k
        return None

    known, unknown = Counter(), Counter()
    notes = {}
    for t in texts:
        toks = [say_lexicon.core(tok) for tok in t.split()]
        for i, w in enumerate(toks):
            if not w:
                continue
            k = covered(w, lexicon)
            if k:
                known[w] += 1
                notes[w] = lexicon[k] + (" (topic đã có bảng riêng, sẽ đè)" if covered(w, topic_keys) else "")
                continue
            if covered(w, topic_keys):
                continue
            kind = None
            if _NUM_UNIT.match(w):
                kind = "số kèm đơn vị"
            elif _NUM.match(w) and i + 1 < len(toks) and toks[i + 1].lower() in UNITS:
                w = f"{w} {toks[i + 1]}"
                kind = "số kèm đơn vị"
            elif is_acronym(w):
                kind = "viết tắt in hoa"
            elif is_foreign_latin(w):
                kind = "chữ Latin lạ"
            if kind:
                unknown[w] += 1
                notes[w] = kind
    return ([(w, n, notes[w]) for w, n in sorted(known.items())],
            [(w, n, notes[w]) for w, n in sorted(unknown.items(), key=lambda kv: (notes[kv[0]], kv[0].lower()))])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Gợi ý bảng say cho Long mới; chỉ đọc, chỉ in.")
    ap.add_argument("topic")
    ap.add_argument("--lexicon", help="file từ điển (mặc định data/say_lexicon.json)")
    a = ap.parse_args(argv)
    try:
        texts = line_texts(a.topic)
    except (OSError, ValueError) as e:
        print(f"không đọc được lời của topic {a.topic}: {type(e).__name__}: {e}")
        return 2
    try:
        spec = json.loads((ROOT / "data" / "long" / a.topic / "spec.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        spec = {}
    lex = say_lexicon.load_lexicon(Path(a.lexicon) if a.lexicon else None)
    known, unknown = analyze(texts, spec.get("say") or {}, lex)
    print(f"{a.topic}: {len(texts)} câu; từ điển chung {len(lex)} mục; say_shared={'bật' if spec.get('say_shared') else 'tắt'}")
    print(f"\n(a) Đã có trong từ điển chung ({len(known)}):")
    for w, n, note in known:
        print(f"  {w} x{n} -> {note}")
    print(f"\n(b) Từ lạ chưa có cách đọc ({len(unknown)}):")
    for w, n, kind in unknown:
        print(f"  {w} x{n}  [{kind}]")
    if known and not spec.get("say_shared"):
        print('\nGợi ý: thêm "say_shared": true vào spec.json để dùng nhóm (a) khỏi chép tay (tuỳ chọn).')
    return 0


if __name__ == "__main__":
    utf8_console()
    raise SystemExit(main())

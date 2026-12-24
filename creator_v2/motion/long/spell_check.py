"""Soát âm tiết bị bộ đọc đánh vần từng chữ (#987). CHỈ CẢNH BÁO, không bao giờ chặn.

Sự cố 24/12/2026: cách đọc `say` tự viết ("Phrăng", "Xtê", "Târgoviște") dùng âm tiết không hợp lệ trong tiếng Việt,
nên TTS đọc từng chữ cái. Không gì báo trước khi đọc giọng. Module này phiên âm LỜI ĐỌC CUỐI (sau khi áp `say`) bằng
chính bộ phiên âm của vieneu rồi tìm các âm tiết có dấu hiệu bị đánh vần.

Dấu hiệu: tên chữ cái trong phiên âm ("ếch", "pê hát", "ếm"...) hoặc chữ mở đầu bằng x + phụ âm ("Xtê").
Bỏ qua: chữ in hoa cả chữ (chữ viết tắt thật như GPU, IBM, cách đọc cố ý đánh vần), chữ 1 ký tự, số (đọc theo bộ chuẩn
hoá số của vieneu). Không nạp được bộ phiên âm thì báo một dòng và bỏ qua, không làm hỏng lệnh gọi.
Heuristic: có thể sót hoặc thừa; đọc danh sách rồi quyết.
"""
from __future__ import annotations

import re

# Phiên âm (IPA kiểu espeak). Tên chữ cái đứng một mình ("ích", "ef", "el", "em", "en", "a", "zi") chỉ tính khi CẢ phiên âm
# của chữ là tên chữ cái (tránh nhầm "Jeff" = dʒˈɛf); cụm dài ("pê hát", "circ", "đắp-bồ") tính khi nằm trong phiên âm.
_LETTER_NAMES = {"ˈɛks", "ˈɛf", "ˈɛl", "ˈɛm", "ˈɛn", "ˈɑːɹ", "zˈiː"}
_LONG_BAD = ("pˈehˈa", "sˈɜːkəm", "dˈʌbəl")
try:
    from say_lexicon import looks_vietnamese
except ImportError:      # không nạp được thì không lọc chữ Việt (có thể thừa cảnh báo "em", "en")
    def looks_vietnamese(w):
        return False

_X_CLUSTER = re.compile(r"(?i)^x[bcdđghklmnpqrstv]")
_WORD = re.compile(r"[^\W\d_]+")

HINT = ("viết lại thành âm tiết Việt hợp lệ, nối bằng gạch ngang (phụ âm đầu + vần + dấu), "
        "ví dụ Phrăng -> Phờ-răng, Xtê -> Xờ-tê; rồi nghe thử một câu")


def load_phonemizer():
    """Hàm phiên âm một chuỗi, hoặc None khi không nạp được vieneu/espeak."""
    try:
        from vieneu_utils import phonemize_text as P
        f = getattr(P, "phonemize_with_dict", None) or getattr(P, "phonemize_text", None)
        if f is None:
            return None
        f("a")              # thử một lần: thiếu espeak thì lỗi ở đây chứ không giữa chừng
        return f
    except Exception:
        return None


def why(word: str, phonemes: str) -> str | None:
    """Lý do một chữ bị nghi đánh vần, hoặc None. `word` là một đoạn chữ (đã tách ở gạch ngang)."""
    if len(word) < 2 or word.isupper():
        return None
    if _X_CLUSTER.match(word):
        return "bắt đầu bằng x + phụ âm, không có trong tiếng Việt"
    toks = phonemes.replace(".", " ").split()
    if (any(t in _LETTER_NAMES for t in toks) and not looks_vietnamese(word)) or any(b in phonemes for b in _LONG_BAD):
        return "phiên âm ra tên chữ cái hoặc cụm Latin"
    return None


def scan(lines, phonemize=None):
    """lines: [(nhãn, lời đọc cuối)]. Trả [{word, n, why, phonemes, where:[(nhãn, câu)]}], nhiều lần nhất trước.
    Không có bộ phiên âm (phonemize None và không nạp được) thì trả None để người gọi báo "không soát được"."""
    f = phonemize or load_phonemizer()
    if f is None:
        return None
    cache: dict[str, str] = {}
    hits: dict[str, dict] = {}
    for label, text in lines:
        for w in _WORD.findall(text):
            if len(w) < 2 or w.isupper():
                continue
            if w not in cache:
                try:
                    cache[w] = f(w)
                except Exception:
                    cache[w] = ""
            r = why(w, cache[w])
            if not r:
                continue
            h = hits.setdefault(w, {"word": w, "n": 0, "why": r, "phonemes": cache[w], "where": []})
            h["n"] += 1
            if len(h["where"]) < 3:
                h["where"].append((label, text))
    return sorted(hits.values(), key=lambda h: (-h["n"], h["word"].lower()))


def report(findings, n_lines: int, limit: int = 40) -> str:
    """Văn bản báo cáo (tiếng Việt). findings None = không soát được."""
    if findings is None:
        return "  [soát đánh vần] bỏ qua: không nạp được bộ phiên âm vieneu (không ảnh hưởng việc đọc giọng)"
    if not findings:
        return f"  [soát đánh vần] {n_lines} câu: không thấy âm tiết bị đánh vần"
    out = [f"  ! CẢNH BÁO [soát đánh vần] {len(findings)} chữ có thể bị đọc từng chữ cái trong {n_lines} câu "
           f"(chỉ cảnh báo, không chặn):"]
    for h in findings[:limit]:
        label, text = h["where"][0]
        out.append(f"    - {h['word']} x{h['n']} [{h['why']}] phiên âm: {h['phonemes']}")
        out.append(f"        {label}: {text[:90]}")
    if len(findings) > limit:
        out.append(f"    ... còn {len(findings) - limit} chữ nữa")
    out.append(f"    Cách sửa: {HINT}. Sửa trong `say` của topic TRƯỚC khi đọc giọng.")
    return "\n".join(out)


def collect_lines(chs, spoken, line_text, only=None):
    """[(nhãn, lời đọc cuối)] từ danh sách (tên chương, nội dung) của build_long.load."""
    out = []
    for name, ch in chs:
        if only and name not in only:
            continue
        for i, x in enumerate(ch["lines"], 1):
            out.append((f"{name} câu {i}", spoken(line_text(x))))
    return out


def warn_before_takes(chs, spoken, line_text, only=None, phonemize=None, printer=print) -> None:
    """Gọi ở đầu `takes`. Không bao giờ ném lỗi, không bao giờ chặn."""
    try:
        lines = collect_lines(chs, spoken, line_text, only)
        printer(report(scan(lines, phonemize), len(lines)))
    except Exception as e:      # cảnh báo không được làm hỏng bước giọng
        printer(f"  [soát đánh vần] bỏ qua do lỗi {type(e).__name__}")

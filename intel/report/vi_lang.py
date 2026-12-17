"""Soát tiếng của chữ mô hình viết cho bản tin (#897): Llama đôi khi viết lẫn chữ Hán ("cách庆祝") hay chữ Pháp
("Cách Célébration"). Heuristic, không mạng, không từ điển lớn:

- có ký tự CJK (Hán, kana, Hangul) -> lẫn tiếng;
- có chữ cái ngoài bảng chữ tiếng Việt (ç, ë, ï, ü, ñ, œ, ...) -> lẫn tiếng;
- một từ có dấu (é, è, ê... cũng là chữ Việt) nhưng không phải MỘT âm tiết tiếng Việt (phụ âm đầu + một cụm nguyên âm
  + phụ âm cuối hợp lệ, tối đa một dấu thanh), như "Célébration" -> lẫn tiếng;
- từ không dấu thuộc từ điển nhỏ từ nước ngoài hay gặp ("the", "celebration", "pour"...) -> lẫn tiếng.

Từ ASCII khác (YouTube, Short, Long, TikTok, LUFS) không bị coi là lẫn tiếng: kênh dùng các từ mượn này hằng ngày.
"""
from __future__ import annotations

import re
import unicodedata

_CJK = re.compile(r"[⺀-⿿　-〿぀-ヿ㄀-ㇿ㐀-䶿一-鿿가-힯"
                  r"豈-﫿＀-￯]")
_WORD = re.compile(r"[^\W\d_]+")
VOWELS = frozenset("aàáảãạăằắẳẵặâầấẩẫậeèéẻẽẹêềếểễệiìíỉĩịoòóỏõọôồốổỗộơờớởỡợuùúủũụưừứửữựyỳýỷỹỵ")
LETTERS = VOWELS | frozenset("bcdđghklmnpqrstvxfjwz")
_TONED = frozenset("àáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ")
_ONSET = "ngh|ng|nh|ch|gh|gi|kh|ph|qu|th|tr|b|c|d|đ|g|h|k|l|m|n|p|q|r|s|t|v|x"
_V = "".join(sorted(VOWELS))
_SYLLABLE = re.compile(rf"(?:{_ONSET})?[{_V}]+(?:ng|nh|ch|c|m|n|p|t)?")
FOREIGN_WORDS = frozenset({
    "the", "and", "of", "with", "for", "your", "what", "why", "how", "this", "that", "from", "about", "secret",
    "secrets", "meaning", "celebration", "celebrate", "lucky", "luck", "tips", "guide", "best",
    "les", "des", "une", "pour", "avec", "est", "dans", "sur", "célébration", "fête",
})


def _bad_word(word: str) -> bool:
    low = word.casefold()
    if low in FOREIGN_WORDS:
        return True
    if any(ch not in LETTERS for ch in low):
        return True                                          # chữ cái ngoài bảng chữ Việt (ç, ü, ñ, œ, ...)
    if low.isascii():
        return False                                         # từ mượn không dấu (YouTube, Short): cho qua
    return not _SYLLABLE.fullmatch(low) or sum(ch in _TONED for ch in low) > 1


def foreign(text: str) -> bool:
    """True nếu chữ lẫn tiếng nước ngoài theo heuristic ở đầu module."""
    text = unicodedata.normalize("NFC", text or "")
    if _CJK.search(text):
        return True
    return any(_bad_word(word) for word in _WORD.findall(text))

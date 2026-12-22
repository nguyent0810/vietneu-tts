"""Từ điển phát âm dùng chung cho Long MIM/CK/CL (#987). Tuỳ chọn: chỉ áp khi spec của topic ghi `"say_shared": true`.

Khoá giọng của `build_long.py` băm lời đọc SAU khi đã áp `say`, nên từ điển chung KHÔNG BAO GIỜ tự áp cho topic đang có:
topic không bật cờ thì `effective_say(spec)` trả đúng `spec["say"]` (cùng đối tượng, cùng nội dung), lời và khoá giọng
giống hệt từng byte so với trước khi có module này.

Topic bật cờ: từ điển chung nạp trước, `say` riêng của topic đè lên (cùng cú pháp khoá: "seoul" không phân biệt
hoa/thường, "=Di" khớp đúng hoa/thường). Chỗ cùng nghĩa thì bản của topic thắng; từ nào topic không nhắc tới mới lấy từ chung.

File từ điển: `data/say_lexicon.json`
    {"version": 1, "entries": {"seoul": {"say": "Xơ-un", "topics": 4}, "=IBM": {"say": "ai bi em", "topics": 4}}}
Dựng lại bằng `scripts/say_lexicon_build.py` (mặc định chỉ in). Mục Lead tự thêm ghi `"manual": true`: lần dựng lại giữ nguyên.

Đổi file từ điển là đổi lời (và khoá giọng) của topic ĐANG bật cờ ở những chữ liên quan: các câu đó phải đọc lại.
Chỉ dựng lại từ điển khi không còn Long bật cờ nào làm dở; `build_long.py <t> verify` báo câu thiếu giọng.

Từ điển chung áp cho MỌI topic bật cờ, nên chỉ nhận khoá không thể là chữ Việt: `risk(khoá)` nói vì sao một khoá
không nên vào (trùng hình âm tiết Việt như "ma", "san"; chỉ có số; nhiều chữ nên không bao giờ khớp).
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEXICON_PATH = ROOT / "data" / "say_lexicon.json"
VERSION = 1

# Cùng cách tách token với build_long.spoken(): bỏ dấu mở/đóng và dấu câu ở hai đầu, phần lõi là khoá tra.
_CORE = re.compile(r"^([\"“(]*)(.*?)([\"”)…,.;:?!]*)$")


def core(tok: str) -> str:
    return _CORE.match(tok).group(2)


def norm_key(k: str) -> str:
    """Khoá chuẩn: "=Di" giữ nguyên hoa/thường, khoá thường hạ chữ thường (đúng như `build_long.load`)."""
    return k if k.startswith("=") else k.lower()


# Hình một âm tiết tiếng Việt sau khi bỏ dấu: phụ âm đầu + vần + phụ âm cuối. Thà loại thừa còn hơn để lọt.
_VN_SYL = re.compile(
    r"^(?:ngh|ng|nh|ch|gh|gi|kh|ph|qu|th|tr|[bcdghklmnprstvx])?"
    r"(?:ieu|yeu|oai|oay|oao|oeo|uai|uao|uay|uoi|uou|uya|uye|uyu|"
    r"ai|ao|au|ay|eo|eu|ia|ie|iu|oa|oe|oi|oo|ua|ue|ui|uo|uu|uy|ya|ye|[aeiouy])"
    r"(ch|ng|nh|[cmnpt])?$")
_TONE_STOP = {"\u0301", "\u0323"}     # sắc, nặng: vần kết thúc bằng c/ch/p/t bắt buộc mang một trong hai thanh này


def looks_vietnamese(word: str) -> bool:
    """Chữ này có hình một âm tiết tiếng Việt không ("ma", "san", "kim", "đô": có; "chip", "lee", "max", "gdp": không)."""
    nfd = unicodedata.normalize("NFD", word.lower())
    base = "".join(c for c in nfd if unicodedata.category(c) != "Mn").replace("đ", "d")
    m = _VN_SYL.match(base) if base.isascii() and base.isalpha() else None
    if not m:
        return False
    if m.group(1) in ("c", "ch", "p", "t") and not (_TONE_STOP & set(nfd)):
        return False        # "chip", "mit", "dec": không dấu sắc/nặng thì không thể là chữ Việt
    return True


def risk(key: str) -> str | None:
    """Vì sao một khoá KHÔNG nên nằm trong từ điển CHUNG (None = được). Bảng `say` riêng của topic không bị soát."""
    exact = key.startswith("=")
    word = key[1:] if exact else key
    if not word or any(c.isspace() for c in word):
        return "nhiều chữ: lời được tách theo khoảng trắng nên khoá này không bao giờ khớp"
    if re.fullmatch(r"[\d.,]+", word):
        return "chỉ có số: cách đọc số tuỳ ngữ cảnh"
    if exact and len(word) >= 2 and word.isupper():
        return None         # "=AI", "=LO": chỉ khớp chữ IN HOA cả chữ, lời kể tiếng Việt hầu như không viết vậy
    if looks_vietnamese(word):
        return "trùng hình một âm tiết tiếng Việt: áp chung sẽ đọc sai chữ Việt ở topic khác"
    return None


def load_lexicon(path: Path | None = None) -> dict[str, str]:
    """{khoá: cách đọc}. File thiếu hoặc hỏng: in cảnh báo, trả {} (không làm hỏng lệnh sản xuất)."""
    p = Path(path) if path else LEXICON_PATH
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        entries = data["entries"]
        return {norm_key(k): v["say"] if isinstance(v, dict) else v for k, v in entries.items()
                if isinstance(k, str) and (v["say"] if isinstance(v, dict) else v)}
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"  ! WARNING từ điển say chung không nạp được ({type(e).__name__}), bỏ qua: {p.name}", flush=True)
        return {}


def merge(lexicon: dict[str, str], topic_say: dict | None) -> dict[str, str]:
    """Từ điển chung trước, `say` của topic đè lên. Khoá cùng nghĩa (cùng chữ thường, hoặc "=X" với "x") thì bản của topic thắng."""
    topic_say = dict(topic_say or {})
    taken = {norm_key(k) for k in topic_say}
    out = {}
    for k, v in lexicon.items():
        # "=X" của từ điển chung bị "x" của topic che (khoá thường của topic khớp mọi kiểu hoa/thường, gồm cả "X")
        if k in taken or (k.startswith("=") and k[1:].lower() in taken):
            continue
        out[k] = v
    out.update(topic_say)
    return out


def effective_say(spec: dict, path: Path | None = None) -> dict:
    """Bảng `say` để nạp vào SAY/SAY_EXACT. Không có `say_shared` thì trả ĐÚNG `spec.get("say") or {}` như hôm nay."""
    own = spec.get("say") or {}
    if not spec.get("say_shared"):
        return own
    return merge(load_lexicon(path), own)

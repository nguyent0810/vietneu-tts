"""Soát kịch bản video dài (30-90 phút) BUD / FS TRƯỚC khi tốn TTS + render.

Bạn đồng hành của skill `.claude/skills/long-script/`: mỗi luật ở đây khớp một luật trong SKILL.md và được rút từ
đường giữ chân thật của kênh (xem `references/evidence.md`). Thuần Python, không mạng, chỉ đọc.

Không lặp lại `hf_batch_render.retention_issues`: hàm đó vẫn là cổng của runner và được gọi nguyên vẹn ở đây
(mục "runner"). Lint đo thêm những thứ runner không đo: phân bố độ dài, liệt kê, "quý vị", câu mở lặp, từ lặp,
câu trừu tượng liền nhau, vòng mở / trả, bảng vòng `vong` nếu plan có, re-hook 25-50-75%, 90 giây đầu,
lời chào trong cold open, chương mở thiếu câu hỏi/móc, độ dài chương, câu kết chương, lời gọi đăng ký, bẫy TTS.
Plan `format: "nhan_vat"` thêm bốn CẢNH BÁO: `CAU_HOI_HEN_CHUONG`, `SO_CHUONG` (12–16 thẻ), `THOI_LUONG` (≥ 30 phút),
`NHAN_VAT` (protagonist trong cold open và ≥ 70% chương). Khuôn ấy không dùng đích 12–14 của `so_chuong`.
Plan `format: "tra_cuu"` (PO duyệt 05/11, #138): bảng tóm tắt trên màn hình trong 45s đầu (`tra_cuu_bang_muon`),
không hứa "bảng ở cuối" (`hua_bang_cuoi`).
Plan `format: "tuyen_tap"` (PO duyệt 05/11, #138): truyện 1 bắt đầu trước giây 60 (`tuyen_tap_truyen1_muon`),
không chương lý thuyết/dẫn nhập trước truyện 1 (`tuyen_tap_ly_thuyet_truoc_truyen1`).
Các heuristic lookup/tuyển tập/nhịp chỉ CẢNH BÁO theo 075b; ngưỡng hiện hành ở docs/script/audio-script.md.

Usage:
    python long_script_lint.py output/cl_staging/long/plan_long_w41.json --only L_bud_05
    python long_script_lint.py plan.json --only L_fs_06 --json
    python long_script_lint.py nhap.txt              # bản nháp: mỗi dòng một dòng kịch bản, **tiêu đề chương**
    python long_script_lint.py plan.json --only X --kind night   # Đêm nghe: bỏ luật móc mạnh
    python long_script_lint.py plan.json --only X --strict       # mã thoát 1 nếu có LỖI

Thời gian: nếu có `out/<id>.json` (segments TTS thật, cùng số dòng) cạnh file plan thì dùng giây thật; không thì ước
theo 185 tiếng/phút (mặc định của retention_issues; đo 30 bản trụ 10/2026: 179-189 tiếng/phút kể cả nghỉ).
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import statistics
import sys
from pathlib import Path

from audio_script_rules import comma_ending, markup_leaks, new_audio_plan
import hf_batch_render as HBR
import tts_lexicon

RATE = 185 / 60  # tiếng/giây -- mặc định của hf_batch_render.retention_issues

ERROR, WARN, INFO = "LỖI", "CẢNH BÁO", "GỢI Ý"

# ---------------------------------------------------------------- tách câu, đếm tiếng


def is_heading(line: str) -> bool:
    """Tiêu đề chương = câu in đậm TRỌN câu (giống hf_batch_render.chapter_spans)."""
    s = line.strip()
    return s.startswith("**") and s.endswith("**") and s.count("**") == 2


def plain(line: str) -> str:
    return line.replace("**", "").strip()


def sentences(text: str) -> list[str]:
    """Cùng bộ tách câu với adapter văn xuôi và retention_issues."""
    from tools.prose_split import split_sentences
    return split_sentences(text)


_DIG = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def _three(n: int, full: bool) -> list[str]:
    h, t, u = n // 100, n // 10 % 10, n % 10
    out = []
    if full or h:
        out += [_DIG[h], "trăm"]
    if t == 0:
        if u and (full or h):
            out += ["lẻ", _DIG[u]]
        elif u:
            out.append(_DIG[u])
    elif t == 1:
        out.append("mười")
        if u:
            out.append("lăm" if u == 5 else _DIG[u])
    else:
        out += [_DIG[t], "mươi"]
        if u:
            out.append({1: "mốt", 4: "tư", 5: "lăm"}.get(u, _DIG[u]))
    return out


def read_int(n: int) -> str:
    """Cách đọc tiếng Việt của một số nguyên (đủ để đếm tiếng và gợi ý cách viết)."""
    if n == 0:
        return "không"
    words, groups = [], []
    while n:
        groups.append(n % 1000)
        n //= 1000
    units = ["", "nghìn", "triệu", "tỷ"]
    for i in range(len(groups) - 1, -1, -1):
        g = groups[i]
        if not g:
            continue
        words += _three(g, full=i < len(groups) - 1)
        if units[i % 4]:
            words.append(units[i % 4])
    return " ".join(words)


def _num_syllables(tok: str) -> int:
    t = tok.strip(".,;:!?()\"'“”‘’…%")
    if "," in t and re.fullmatch(r"\d+,\d+", t):  # số thập phân kiểu Việt: 1,5
        a, b = t.split(",")
        return len(read_int(int(a)).split()) + 1 + len(b)
    digits = re.sub(r"[.,]", "", t)
    if digits.isdigit() and len(digits) <= 12:
        return len(read_int(int(digits)).split())
    return max(1, len(re.findall(r"\d", t)))


def syllables(text: str) -> int:
    """Số tiếng KHI ĐỌC: chữ số được đọc ra (1983 = 7 tiếng). Runner đếm token (1983 = 1) -> lint chặt hơn."""
    n = 0
    for tok in plain(text).split():
        if re.search(r"\d", tok):
            n += _num_syllables(tok)
        else:
            n += max(1, len([p for p in tok.split("-") if p.strip(".,;:!?\"'“”…()")]))
    return n


def tokens(text: str) -> int:
    """Số token (cách retention_issues và tốc độ 185/phút được đo)."""
    return len(plain(text).split())


# ---------------------------------------------------------------- phân loại câu (heuristic)

PERSON = (r"ông|bà|anh|chị|cô|cậu|chàng|nàng|vua|hoàng hậu|thái tử|công chúa|vị sư|nhà sư|sư|thầy|người thị giả|ngài|"
          r"bồ tát|đức phật|thương nhân|người lái buôn|cậu bé|cô bé|mẹ|cha|vợ|chồng|con trai|con gái|lão|người mẹ|người cha|"
          r"hắn|ma vương|người ấy|anh ấy|chị ấy|ông ấy|bà ấy|cô ấy")
NARRATIVE = re.compile(r"(?i)\b(kể rằng|ngày xưa|thuở|một hôm|một ngày|một đêm|một buổi|đêm ấy|đêm đó|sáng hôm|khi ấy|lúc ấy|"
                       r"hôm ấy|năm ấy|bấy giờ|tương truyền|chuyện kể)\b")
SENSORY = re.compile(r"(?i)\b(tay|chân|mắt|mặt|tóc|vai|lưng|da|xương|máu|nước mắt|giọng|tiếng|nhà|cửa|cửa sổ|bàn thờ|bàn|ghế|"
                     r"bát|chén|mâm|cơm|áo|nón|đèn|nến|nhang|hương|hoa|lọ|gương|giường|bếp|tiền|vàng|bạc|gậy|bình bát|"
                     r"cây|lá|sông|núi|đá|đường|chợ|chùa|tháp|am|ngựa|voi|xe|thuyền|mưa|gió|nắng|đêm|bình minh|hoàng hôn|"
                     r"trăng|sao trời|ngôi sao|lửa|khói|lạnh|nóng|cát|sa mạc|biển|rừng|khóc|cười|quỳ|cúi|ôm|cầm|mở|đóng|ngồi|"
                     r"nằm|đứng|chạy|ăn|uống|thở|run|đói|khát|mùi|thơm|tối|sáng|giờ Tý|ngày|tháng|gươm|kiếm|bùn|cỏ|hạt|rơm|"
                     r"mái|sân|giếng|ruộng|lúa|gạo|muối|sữa)\b")
NUMWORD = re.compile(r"(?i)\b(mười|mươi|trăm|nghìn|ngàn|triệu|tỷ|hai|ba|bốn|sáu|bảy|tám|chín)\b")
ABSTRACT = re.compile(r"(?i)\b(nghĩa là|tức là|được xem là|được hiểu là|được gọi là|gọi là|có nghĩa|bản chất|khái niệm|"
                      r"nguyên lý|nguyên tắc|quy luật|ý nghĩa|năng lượng|tâm thức|nhận thức|giáo lý|triết lý|vô thường|vô ngã|"
                      r"duyên khởi|nhân duyên|nghiệp|phiền não|chánh niệm|trí tuệ|từ bi|giải thoát|khổ đau|tham|sân|si|"
                      r"ngũ hành|tương sinh|tương khắc|âm dương|can chi|thiên can|địa chi|nạp âm|lục hợp|tam hợp|lục hại|"
                      r"lục xung|thái tuế|cát|hung|vận|khí|mệnh|tinh thần|hệ thống|quan hệ|yếu tố|khía cạnh|phương diện|"
                      r"điều quan trọng|nói cách khác|về mặt|thực chất|bởi lẽ|vì vậy|do đó|nhìn chung)\b")
META = re.compile(r"(?i)\b(video này|trong video|cuối video|đầu video|giữa video|phần cuối|đăng ký|bình luận|chia sẻ video|"
                  r"xem đến cuối|xem tiếp|kênh)\b")
CTA = re.compile(r"(?i)\b(đăng ký kênh|bấm đăng ký|nhấn đăng ký|bật chuông|để lại bình luận|viết .{0,30} bình luận)\b")
SUMMARY_END = re.compile(r"(?i)^(tóm lại|nói tóm lại|tóm gọn|như vậy|vậy là|tổng kết)\b")
# Lời chào khán giả ở cold open. "quý vị" có mã riêng (quy_vi), không nhét vào đây.
GREET = re.compile(r"(?i)(kính thưa|xin chào|kính chào|chào mừng|chào quý|chào các bạn|chào mọi người|thưa quý|quý khán giả)")
HOOK_MARK = re.compile(r"(?i)(vì sao|chuyện gì|điều gì|liệu\b|hay không)")
# Cửa sổ sốc (PO 15/11/2026): Long dồn sốc / kịch tính / nghịch lý vào 40 giây đầu.
SHOCK_WINDOW_S = 40
# TN1 (#772, PO 14/12): câu lời hứa -- người xem sẽ biết/nghe/hiểu điều gì -- trong ~90 giây sau cold open.
_P_SUBJ = (r"(\b(chúng ta|người xem|người nghe|bạn)\b|(?<!người )\bta\b"
           r"|(?<!một )(?<!bên )(?<!cho )(?<!tự )(?<!với )(?<!chính )(?<!riêng )\bmình\b)")
_P_VERB = r"(biết|hiểu|xem|nghe|thấy|nhận ra|tìm ra|trả lời|đi tìm|tìm hiểu|lần theo|nhìn lại|kể|nói rõ|giải thích|giải mã|mở ra|chỉ ra)"
_P_INVITE = r"(" + _P_SUBJ + r"|\b(hãy|cứ|mời bạn|chậm lại)\b)"
PROMISE = re.compile(
    r"(?i)(" + _P_SUBJ + r"[^.?!]{0,25}\bsẽ\b[^.?!]{0,40}\b" + _P_VERB + r"\b"
    r"|\b(lát nữa|phần sau|chương sau|chặng sau|dần|sau đây)\b[^.?!]{0,15}\bsẽ\s+(kể|nói rõ|trả lời|giải thích|chỉ ra)\b"
    r"|câu trả lời[^.?!]{0,30}\b(sẽ|nằm ở|ở chương|ở cuối|không đến ngay|đến sau|dần lộ)\b"
    r"|" + _P_INVITE + r"[^.?!]{0,45}\bđể (nghe|biết|hiểu|xem|thấy)\b"
    r"|" + _P_SUBJ + r"\s+cùng\s+(nhau\s+)?(xem|nghe|nhìn lại|lần theo|đi tìm|tìm hiểu)\b"
    r"|\b(hôm nay|đêm nay|ở đây|trong câu chuyện này)\b[^.?!]{0,25}" + _P_SUBJ + r"[^.?!]{0,25}\b" + _P_VERB + r"\b)")
PARADOX_MARK = re.compile(r"(?i)(\bnhưng\b|vậy mà|thế mà|không ngờ|ngược lại|lại là|lại rơi|chưa chắc)")
# Mở đầu bằng hình (PO 15/11/2026): giây đầu là clip / pano / ảnh có chuyển động máy quay hoặc hiệu ứng bắt mắt,
# câu nói đầu là sốc / nghịch lý; KHÔNG ném chữ khoá hay thẻ chữ lên màn hình ngay.
OPEN_VISUAL_S = 10
OPEN_MOTION_S = 40  # PO 20/11: clip/pano/visual có chuyển động riêng; 21/11: parallax chiều sâu cũng đạt; push_in/zoom không đủ.
VIDEO_EXT = (".mp4", ".mov", ".webm")
MOTION_VISUALS = {"pano", "studio", "shadow", "map", "footsteps", "breath", "hexagram", "luoshu",
                  "woodcut", "papercut", "oneline", "film16", "blueprint", "pencil", "shader"}
TEXT_VISUALS = {"word", "kinetic", "stat", "list", "quote", "ledger", "compare", "ask", "timeline", "callout"}
DEFINITION_HEAD = re.compile(r"(?i)(là gì|chìa khóa|trước hết|khái niệm|nguồn gốc|đến từ đâu|cơ bản|hiểu đúng về|giải thích)")
OPEN_LOOP = re.compile(r"(?i)(ở cuối video|cuối video|lát nữa|chút nữa|phần sau|chương sau|chặng sau|"
                       r"(ta|mình|chúng ta)( cũng)? sẽ (thấy|gặp|quay lại|trở lại|biết|kể|nói|nghe|tìm|trả lời|đi|leo)|ở chương (một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|\d+)\b|"
                       r"sẽ (kể|nói rõ|trả lời|giải thích)|câu hỏi thứ (nhất|hai|ba)|ba câu hỏi|phải chăng|"
                       r"hãy (giữ|nhớ) (câu hỏi|hình ảnh|chi tiết)|bí mật|điều bất ngờ|còn một điều|chưa phải (là )?tất cả|"
                       r"nhưng đó chưa phải|để sau|vẫn chưa ai|chưa ai biết)")
PAYOFF = re.compile(r"(?i)(còn nhớ|nhớ (câu hỏi|chuyện|cảnh|hình ảnh|chi tiết|lời|đêm|người)|(hãy|giờ|ta|mình|cùng) (quay|trở) lại|"
                    r"quay lại (với|câu hỏi)|câu trả lời (là|nằm|đây|đã|cho|đầu tiên)|đã có câu trả lời|"
                    r"giờ (thì )?(ta|mình|bạn) (đã )?(hiểu|biết|có thể)|"
                    r"như đã hứa|lời đáp|đó (chính )?là lý do|đây là câu trả lời|điều đã hứa|như đầu video|ở đầu video)")
# Công thức sáo làm lời kể nghe như văn mẫu (#266, PO 11/11). Chỉ CẢNH BÁO: người viết sửa hoặc ghi lý do.
CLICHE = re.compile(r"(?i)(bạn (đã )?có bao giờ tự hỏi|(có|đã) bao giờ bạn tự hỏi|ít ai biết (rằng|được)|điều kỳ diệu (đã )?xảy ra|"
                    r"đó (chính )?là lời phật dạy|giữa dòng đời (hối hả|vội vã|xô bồ)|"
                    r"hãy cùng (nhau )?(tìm hiểu|khám phá)|không phải ai cũng biết|cuộc sống vốn dĩ là|"
                    r"trong cuộc sống,? vạn vật đều)")
# Tính từ cảm xúc dồn dập thay cho chi tiết (#266).
EMO_ADJ = re.compile(r"(?i)\b(đau đớn|xót xa|nghẹn ngào|thổn thức|quặn thắt|vỡ oà|vỡ òa|tan nát|day dứt|não nề)\b")
FOREIGN = re.compile(r"[āīūṅñṭḍṇḷṃṁśṣ]", re.I)
# Đo bằng vieneu_utils.phonemize_text 14/10/2026: "năm 1-3 lần" -> "năm ngày một tháng ba lần"; "DN 16" -> "đi-en";
# "Sāriputta", "Jāṇussoṇi", "Vedehikā" -> âm tiếng Anh vỡ; ngoặc đơn bị bỏ mà không ngắt hơi. "3/4" -> "ba trên bốn",
# "1.068" / "2.500" / "1,5" / "12/7/2025" / "23:00" / "VIII" đọc đúng.
TTS_DATE = re.compile(r"\d\s*[-–]\s*\d")
TTS_ACRO = re.compile(r"\b(?![IVXLC]+\b)[A-ZĐ]{2,}\b")
TTS_RISK = re.compile(r"(%|&|\(|\)|\.\.\.|…|\bv\.v\b|\d\s*/\s*\d)")
CHI = HBR.CHI_NAME

TABLE_VISUAL_TYPES = ("lookup", "ledger", "years", "table")
_CUOI_VIDEO_RE = (
    # "từ đầu đến cuối video" là cả video, không phải mốc cuối; "cuối bài viết" không phải video.
    r"(?<!đến\s)(?<!tới\s)(?:(?:ở|vào|tại|phần|đoạn)\s+)?cuối\s+(?:cùng\s+)?(?:của\s+)?(?:video|clip|bài(?!\s+viết)|chương\s+trình)"
    r"|(?:ở\s+)?chương\s+cuối(?:\s+cùng)?"
)
_BANG_RE = r"bảng(?:\s+(?:tra\s*cứu|tra|tóm\s*tắt|tổng\s*hợp|đầy\s*đủ|này|đó))*"
_VERB_PUT = r"(?:chiếu|đưa|để|đặt|hiện|gửi|cho\s+xem|xem|có)"

PAT_CUOI_BANG = re.compile(
    rf"\b({_CUOI_VIDEO_RE})\b[^\n,;:—–]{{0,40}}?\b(?:sẽ\s+|mình\s+|tôi\s+|chúng\s+mình\s+|ta\s+|bạn\s+sẽ\s+)?{_VERB_PUT}\b[^\n,;:—–]{{0,30}}?\b{_BANG_RE}\b",
    re.I,
)
PAT_BANG_CUOI = re.compile(
    rf"("
    rf"\b(?:{_VERB_PUT}\b[^\n,;:—–]{{0,25}}?\b)?{_BANG_RE}\b[^\n,;:—–]{{0,40}}?\b(?:sẽ\s+|được\s+|mình\s+|tôi\s+|ta\s+)?(?:{_VERB_PUT}\b[^\n,;:—–]{{0,20}}?)?({_CUOI_VIDEO_RE})\b"
    rf")",
    re.I,
)
PAT_PAIR_PUT = re.compile(
    # "để bạn/cho bạn…" là mệnh đề mục đích, không phải động từ đặt bảng.
    rf"\b(?:mình\s+|tôi\s+|chúng\s+mình\s+|sẽ\s+|được\s+)?(?:để|đặt|chiếu|đưa|gửi)\b(?!\s+(?:bạn|cho|mọi|các|người))[^\n,;:—–]{{0,20}}?(?:\bnó\b[^\n,;:—–]{{0,15}}?)?({_CUOI_VIDEO_RE})\b"
    rf"|\b({_CUOI_VIDEO_RE})\b[^\n,;:—–]{{0,25}}?\b(?:mình\s+|tôi\s+|sẽ\s+)?(?:để|đặt|chiếu|đưa|gửi)\b(?!\s+(?:bạn|cho|mọi|các|người))(?:\s*nó\b)?",
    re.I,
)
_NEG_SPAN = (
    r"\b(?:không|chẳng|chưa|chả|khỏi|thay\s+vì)\s+"
    r"(?:hề\s+|phải\s+|được\s+|cần\s+)?(?:để|đặt|chiếu|đưa|gửi|hiện|có|ở\s+cuối|cuối)"
    r"|\bkhông\s+(?:hề|phải)\b"
    r"|\bkhông\s+phải\s+ở\s+cuối\b"
)
_NEG_HUA_BANG_RE = re.compile(rf"({_NEG_SPAN})", re.I)
HUA_BANG_CUOI = re.compile(rf"(?:{PAT_CUOI_BANG.pattern}|{PAT_BANG_CUOI.pattern})", re.I)
STORY_1_EXPLICIT_RE = re.compile(
    # "một" chỉ là số khi có thứ/số đứng trước hoặc đứng cuối tiêu đề / trước dấu hai chấm
    # ("Chuyện một vị tỳ kheo" là mạo từ).
    r"(?i)\b(?:truyện|chuyện|câu\s+chuyện|mẩu\s+chuyện)\s*"
    r"(?:thứ\s*(?:nhất|một|1)\b|số\s*(?:1|một)\b|1\b|một\s*(?:$|[:.\-–—*]))"
)
THEORY_HEAD_RE = re.compile(
    r"(?i)\b(là gì|chìa khóa|trước hết|khái niệm|nguồn gốc|đến từ đâu|cơ bản|hiểu đúng về|giải thích|"
    r"lý thuyết|thư tịch|dẫn nhập|tổng quan|giới thiệu|mở đầu|bối cảnh|tập thơ|tập sách|kinh sách|lời mở đầu|tìm hiểu)\b"
)

STOP = set("""là và của có không một những các cho với được này ấy đó thì mà người ta mình bạn ở trong đã sẽ đang cũng như
lại rồi nhưng khi để từ theo vì nên ra vào đến đi nào gì cái chỉ rất nhiều hơn thể còn nữa vẫn đều ai sao thế vậy hay hoặc
bị phải làm nói biết điều chúng mỗi cùng đây kia nó họ ngài ông bà anh chị cô con hai ba bốn năm sáu bảy tám chín mười
trên dưới sau trước giữa lúc thật một_""".split())


def kind_of(sent: str) -> str:
    """question | meta | story | concrete | abstract | neutral."""
    s = plain(sent)
    if s.endswith("?"):
        return "question"
    if META.search(s):
        return "meta"
    body = s[1:] if s else s
    proper = re.search(r"(?<![.!?:]\s)(?<!^)\b[A-ZĐÂĂÊÔƠƯÁÀẢÃẠ][\wÀ-ỹ]+", body)
    has_num = bool(re.search(r"\d", s) or NUMWORD.search(s))
    sensory = bool(SENSORY.search(s))
    person = bool(re.search(rf"(?i)\b({PERSON})\b", s))
    if (NARRATIVE.search(s) or (person and (sensory or ":" in s))) and not ABSTRACT.search(s):
        return "story"
    if has_num or sensory or proper or ":" in s:
        return "concrete"
    if ABSTRACT.search(s):
        return "abstract"
    return "neutral"


# ---------------------------------------------------------------- nạp kịch bản + thời gian


def load_row(path: Path, only: str | None) -> dict:
    if path.suffix == ".txt":
        lines = [x.rstrip() for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        return {"id": path.stem, "script": lines}
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = [data]
    rows = [r for r in data if not only or r.get("id") == only]
    if not rows:
        raise SystemExit(f"không thấy id {only!r} trong {path} (có: {[r.get('id') for r in data]})")
    if len(rows) > 1:
        raise SystemExit(f"{path} có {len(rows)} mục -- chọn một bằng --only ({[r.get('id') for r in rows]})")
    return rows[0]


def timeline(row: dict, plan_path: Path | None = None, rate: float = RATE) -> tuple[list[tuple[float, float]], str]:
    """[(giây đầu, giây cuối)] cho từng dòng. Giây thật nếu có out/<id>.json khớp số dòng."""
    script = row.get("script") or []
    if plan_path is not None:
        seg_file = plan_path.parent / "out" / f"{row.get('id')}.json"
        if seg_file.exists():
            try:
                segs = json.loads(seg_file.read_text(encoding="utf-8")).get("segments") or []
            except (OSError, ValueError):
                segs = []
            if len(segs) == len(script):
                return [(s["start"], s["end"]) for s in segs], f"giây thật ({seg_file.name})"
    out, t = [], 0.0
    for line in script:
        d = tokens(line) / rate
        out.append((t, t + d))
        t += d
    return out, f"ước {rate * 60:.0f} tiếng/phút"


def media_plan_warnings(row: dict, times: list[tuple[float, float]], rate: float = RATE) -> list[tuple[str, str]]:
    """Warnings for tiny manual media cuts and adjacent near-duplicate local images."""
    out: list[tuple[str, str]] = []
    media = row.get("media") or {}
    from library.tools.image_similarity import near_duplicate

    previous: tuple[int, str] | None = None
    duplicates = 0
    for sid_raw, spec in sorted(media.items(), key=lambda item: int(item[0]) if str(item[0]).isdigit() else 10**9):
        if not isinstance(spec, dict) or not str(sid_raw).isdigit():
            continue
        sid = int(sid_raw)
        path = next((spec.get(k) for k in ("path", "file", "src") if spec.get(k)), None)
        if path:
            path = str(path)
            if not Path(path).is_absolute():
                path = str(Path(__file__).resolve().parent / path)
            if previous and sid == previous[0] + 1 and near_duplicate(previous[1], path):
                duplicates += 1
            previous = (sid, path)
        else:
            previous = None

        cuts = spec.get("cuts") or []
        if not isinstance(cuts, list) or not cuts or sid < 1 or sid > len(times):
            continue
        line = str((row.get("script") or [])[sid - 1])
        start, end = times[sid - 1]
        points = [0.0]
        last = 0
        for cut in cuts:
            marker = str(cut.get("at", "")) if isinstance(cut, dict) else ""
            hit = line.lower().find(marker.lower(), last) if marker else -1
            if hit >= 0:
                points.append(sum(1 for _ in re.finditer(r"\S+", line[:hit])) / max(1, len(line.split())))
                last = hit + len(marker)
            else:
                points.append(len(points) / (len(cuts) + 1))
        points.append(1.0)
        spans = [(points[i + 1] - points[i]) * (end - start) for i in range(len(points) - 1)]
        short = [round(span, 2) for span in spans if span < 3.0]
        if short:
            out.append(("cut_ngan", f"câu {sid}: cuts tạo {len(short)} đoạn dưới 3s ({', '.join(map(str, short))}s; dùng {end-start:.1f}s dòng)"))
    if duplicates:
        out.append(("anh_lap_ke", f"{duplicates} cặp ảnh local gần giống nhau liền kề"))
    return out


# Cảnh style #258 được phép làm thẻ chương; mọi visual khác đè tiêu đề chương là rác.
STYLE_CARD_TYPES = {"woodcut", "papercut", "oneline", "blueprint", "film16", "pencil"}


def shotlist_gate_warnings(row: dict, data_root: Path | None = None) -> list[tuple[str, str]]:
    """PR6: cổng hình theo shotlist (bảng 2.8) ở mức CẢNH BÁO; plan không có shotlist -> rỗng, hành vi cũ.
    `data_root` = thư mục chứa plan (shotlist ở `<data_root>/shotlist/<id>.json`); mặc định thư mục Long chuẩn."""
    try:
        from tools.long import visual_gates as G
        return G.warnings_for_row(row, data_root)
    except Exception:  # noqa: BLE001
        return []


def khuon_lap_warnings(row: dict, data_root: Path | None = None) -> list[tuple[str, str]]:
    """PO 07/12: `cau_khuon_lap` — câu (≥ 8 tiếng) gần nguyên văn ở ≥ 2 trong 5 plan gần nhất cùng series, và câu mở
    lặp câu mở của một plan gần đây. Chỉ cho Long mới, cần `series` và thư mục plan; không có plan gần đây -> rỗng."""
    try:
        from tools.long import anti_repeat as AR
        return AR.khuon_lap(row, data_root)
    except Exception:  # noqa: BLE001
        return []


def visual_junk_warnings(row: dict) -> list[tuple[str, str]]:
    """PO 28/11: thẻ dựng từ nửa câu, timeline một chấm, visual đè tiêu đề chương."""
    script = [str(x) for x in (row.get("script") or [])]
    visuals = row.get("visuals") or {}
    found: list[str] = []
    if not isinstance(visuals, dict):
        return []

    def prefix_of(label: str, line: str) -> bool:
        a = re.sub(r"\*\*", "", str(label)).strip().strip(" ,.;:!?…").split()
        b = re.sub(r"\*\*", "", line).strip().strip(" ,.;:!?…").split()
        return bool(a) and len(b) > len(a) and b[:len(a)] == a

    from library.tools.plan_enrich import _CONTRAST_SPLIT
    for sid, spec in sorted(visuals.items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 10**9):
        if not isinstance(spec, dict) or not str(sid).isdigit():
            continue
        n = int(sid)
        line = (script[n - 1] if 0 < n <= len(script) else "").strip()
        typ = spec.get("type")
        heading = line.startswith("**") and line.endswith("**") and line.count("**") == 2
        if heading and typ not in STYLE_CARD_TYPES:
            found.append(f"câu {n}: {typ} đè tiêu đề chương")
            continue
        marked = set(re.findall(r"\*\*(.+?)\*\*", line))
        if typ == "timeline" and len({str(i.get("yr")) for i in spec.get("items") or [] if isinstance(i, dict)}) < 3:
            found.append(f"câu {n}: timeline dưới 3 mốc")
        elif typ in ("word", "kinetic_punch", "keyword_spotlight") and spec.get("text") \
                and spec["text"] not in marked and prefix_of(spec["text"], line):
            found.append(f"câu {n}: {typ} là nửa câu \"{spec['text']}\"")
        elif typ == "stat" and prefix_of(spec.get("label", ""), line):
            found.append(f"câu {n}: stat nhãn nửa câu")
        elif typ in ("timeline", "list") and spec.get("title") and prefix_of(spec["title"], line):
            found.append(f"câu {n}: {typ} tiêu đề nửa câu")
        elif typ == "compare":
            parts = _CONTRAST_SPLIT.split(line, maxsplit=1)
            if len(parts) == 2 and (prefix_of((spec.get("left") or {}).get("title", ""), parts[0])
                                    or prefix_of((spec.get("right") or {}).get("title", ""), parts[1])):
                found.append(f"câu {n}: compare vế nửa câu")
    return [("visual_vun", msg) for msg in found]


# ---------------------------------------------------------------- các phép đo


def beat_stretches(row: dict, rate: float = RATE) -> list[tuple[float, int, int]]:
    """Mọi đoạn liền không ngắt nhịp: [(giây, dòng đầu, dòng cuối)], giảm dần.
    ĐÚNG định nghĩa của hf_batch_render.retention_issues: ngắt = câu hỏi, chữ số, câu nói <= 6 tiếng, visual
    quote/ask/stamp; tiêu đề chương đặt lại về 0; giây = token / rate."""
    vis = row.get("visuals") or {}
    out, cur, start = [], 0.0, None
    for i, line in enumerate(row.get("script") or [], 1):
        if line.startswith("**") and line.endswith("**"):
            if cur:
                out.append((cur, start, i - 1))
            cur, start = 0.0, None
            continue
        t = line.replace("**", "")
        ss = [x.strip() for x in re.findall(r"[^.!?]+[.!?]?", t) if x.strip()]
        hit = ("?" in t or re.search(r"\d", t) or any(len(x.split()) <= 6 for x in ss)
               or (vis.get(str(i)) or {}).get("type") in ("quote", "ask", "stamp"))
        if hit:
            if cur:
                out.append((cur, start, i - 1))
            cur, start = 0.0, None
        else:
            start = start or i
            cur += len(t.split()) / rate
    if cur:
        out.append((cur, start, len(row.get("script") or [])))
    return sorted(out, reverse=True)


def list_issues(sent: str) -> str | None:
    """Liệt kê >= 4 mục SONG SONG trong một câu nói: chuỗi >= 4 cụm liền nhau (ngăn bởi dấu phẩy / và / hay / hoặc), mỗi cụm
    là tên riêng (<= 4 tiếng), con số, hoặc cụm ngắn <= 3 tiếng. Đồng vị kiểu "một người già, lưng còng, tóc bạc" không tính."""
    s = plain(sent).rstrip(".!?")
    s = s.rsplit(":", 1)[-1]  # "Ba thứ: A, B, C" -> chỉ phần sau dấu hai chấm
    items = [x.strip() for x in re.split(r",|\s+và\s+|\s+hay\s+|\s+hoặc\s+", s) if x.strip()]
    items = [re.sub(r"(?i)^(và|cả|rồi|hay|hoặc)\s+", "", x) for x in items]

    def kind(x: str) -> str | None:
        w = x.split()
        if re.fullmatch(r"\d[\d.]*", w[-1]) and len(w) <= 3:
            return "con số"
        if x[:1].isupper() and len(w) <= 4 and all(t[:1].isupper() for t in w):
            return "tên riêng"
        if len(w) <= 3:
            return "mục"
        return None

    best, run, kinds = 0, 0, collections.Counter()
    for k, x in enumerate(items):
        kd = kind(x) if k else (kind(x) if len(x.split()) <= 3 else None)
        run = run + 1 if kd else 0
        if kd:
            kinds[kd] += 1
        if run > best:
            best = run
    if best < 4:
        return None
    top = kinds.most_common(1)[0][0]
    return f"{best} {top}"


def opening_span(script: list[str]) -> tuple[int, int]:
    """Chương mở = cold open trước thẻ chương đầu. Dòng 1 đã là thẻ thì lấy cả chương đầu. Trả (dòng đầu, dòng cuối), 1-based."""
    heads = [i for i, x in enumerate(script, 1) if is_heading(x)]
    if not script:
        return 1, 0
    if not heads or heads[0] > 1:
        return 1, (heads[0] - 1) if heads else len(script)
    return 1, heads[1] - 1 if len(heads) > 1 else len(script)



def _media_moves(m) -> bool:
    """Media có chuyển động: clip, pano/camera/layers, cine, depth."""
    if not isinstance(m, dict):
        return False
    src = " ".join(str(m.get(k, "")) for k in ("path", "url", "file", "src")).lower().strip()
    if any(w.endswith(VIDEO_EXT) for w in src.split()) or m.get("kind") in ("clip", "video", "pexels_video", "flow", "explainer"):
        return True
    return any(m.get(k) for k in ("pan", "camera", "layers", "cine")) or m.get("layout") == "depth"


def opening_visual_issues(row: dict, script: list[str], times: list[tuple[float, float]]) -> list[tuple[str, str]]:
    """PO 15/11: giây đầu phải là hình động / hiệu ứng + câu sốc, không chữ khoá / thẻ chữ."""
    out: list[tuple[str, str]] = []
    if not script:
        return out
    from tools.visual_mix import media_motion_kind
    open_s = float(row.get("open_visual_s", OPEN_VISUAL_S))
    media, visuals = row.get("media") or {}, row.get("visuals") or {}
    early = [i for i, (a, _b) in enumerate(times[:len(script)], 1) if a < open_s] or [1]
    first = early[0]
    v1 = visuals.get(str(first)) if isinstance(visuals.get(str(first)), dict) else {}
    if not (_media_moves(media.get(str(first))) or v1.get("type") in MOTION_VISUALS):
        out.append(("mo_hinh_tinh", f"dòng {first} mở bằng ảnh tĩnh / không hình -- PO 15/11: mở bằng clip, pano, "
                    "ảnh có máy quay (cine/depth) hoặc hiệu ứng bắt mắt"))
    # Khác mo_hinh_tinh (chấp nhận máy quay trên ảnh): đòi chuyển động riêng trong 40s.
    motion_early = [i for i, (a, b) in enumerate(times[:len(script)], 1) if a < OPEN_MOTION_S and b > 0]
    if not any(media_motion_kind(media.get(str(i)), video_ext=VIDEO_EXT)
               or (visuals.get(str(i)) or {}).get("type") in MOTION_VISUALS for i in motion_early):
        out.append(("mo_40s_an_tuong", f"{OPEN_MOTION_S} giây đầu chưa có clip, pano, parallax chiều sâu hoặc visual "
                    "có chuyển động riêng -- ảnh tĩnh chỉ có push_in/zoom không tính; khác mo_hinh_tinh "
                    "(chấp nhận máy quay trên ảnh)"))
    m1 = media.get(str(first))
    if (_media_moves(m1) and not media_motion_kind(m1, video_ext=VIDEO_EXT)
            and v1.get("type") not in MOTION_VISUALS):
        out.append(("mo_cau1_clip_pano", f"dòng {first}: ảnh tĩnh chỉ có máy quay push_in/zoom "
                    "-- nên mở bằng clip, pano hoặc parallax chiều sâu; giữ ảnh này để chuyển tiếp"))
    for i in early:
        v = visuals.get(str(i))
        if isinstance(v, dict) and v.get("type") in TEXT_VISUALS:
            out.append(("mo_the_chu", f"dòng {i}: thẻ chữ '{v.get('type')}' trong {open_s:g} giây đầu -- để hình nói trước"))
        if not is_heading(script[i - 1]) and "**" in script[i - 1]:
            out.append(("mo_chu_khoa", f"dòng {i}: chữ khoá **...** trong {open_s:g} giây đầu -- bỏ, đừng ném chữ lên ngay"))
    head = " ".join(plain(script[i - 1]) for i in early[:3])
    if not (PARADOX_MARK.search(head) or "?" in head or HOOK_MARK.search(head)):
        out.append(("mo_cau_soc", f"{open_s:g} giây đầu (dòng {early[0]}-{early[min(2, len(early) - 1)]}) chưa có câu sốc / nghịch lý / câu hỏi"))
    return out

def has_question_or_hook(text: str) -> bool:
    """Câu hỏi hoặc câu móc: dấu ?, cụm mở vòng, hoặc 'vì sao' / 'chuyện gì' / 'điều gì' / 'liệu' / 'hay không'."""
    return "?" in text or bool(OPEN_LOOP.search(text) or HOOK_MARK.search(text))


def loop_table_issues(row: dict, script: list[str]) -> list[str]:
    """Bảng vòng trong plan, trường `vong`: [{"mo": "...", "dong": "cụm chữ ở chương đóng"}].

    Không có bảng thì bỏ qua (không bịa vòng). Có bảng: mỗi vòng cần cụm đóng, và cụm ấy phải nằm trong lời
    đọc từ sau thẻ chương đầu — chương mở là chỗ mở, không phải chỗ đóng.
    """
    table = row.get("vong")
    if not table:
        return []
    if not isinstance(table, list):
        return ["trường 'vong' không phải một bảng"]
    heads = [i for i, x in enumerate(script) if is_heading(x)]
    start = heads[0] + 1 if heads else 0
    blob = "\n".join(plain(x) for x in script[start:]).lower()
    out = []
    for i, item in enumerate(table, 1):
        if not isinstance(item, dict):
            out.append(f"vòng {i}: dòng bảng không đọc được")
            continue
        mo = str(item.get("mo") or "").strip()
        dong = str(item.get("dong") or "").strip()
        label = mo[:40] or f"vòng {i}"
        if not dong:
            out.append(f"vòng {i} ('{label}') chưa có cụm đóng")
        elif dong.lower() not in blob:
            out.append(f"vòng {i} ('{label}'): cụm đóng '{dong[:40]}' không thấy trong lời sau chương mở")
    return out


def opener(sent: str) -> str:
    w = re.sub(r"[^\wÀ-ỹ\s]", "", plain(sent).lower()).split()
    return " ".join(w[:2])


def bigrams(text: str) -> list[str]:
    w = [x for x in re.sub(r"[^\wÀ-ỹ\s]", " ", plain(text)).split()]
    out = []
    for a, b in zip(w, w[1:]):
        if a.lower() in STOP or b.lower() in STOP or a.isdigit() or b.isdigit():
            continue
        out.append(f"{a} {b}")
    return out


def pct(xs: list[int], q: float) -> int:
    if not xs:
        return 0
    s = sorted(xs)
    return s[min(len(s) - 1, int(q * len(s)))]


# "chương 6" hoặc "chương sáu" … "chương hai mươi chín". Cụm dài đứng trước để "mười hai" không bị đọc thành 10.
_CHAP_WORD = (
    r"mười\s+lăm"
    r"|mười\s+(?:một|hai|ba|bốn|tư|năm|sáu|bảy|tám|chín)"
    r"|hai\s+mươi(?:\s+(?:mốt|hai|ba|tư|bốn|lăm|năm|sáu|bảy|tám|chín))?"
    r"|một|hai|ba|bốn|tư|năm|sáu|bảy|tám|chín|mười"
)
_CHAP_REF = re.compile(rf"(?i)\bchương\s+(\d{{1,3}}|{_CHAP_WORD})\b")
_VN_CHAP = {
    "một": 1, "hai": 2, "ba": 3, "bốn": 4, "tư": 4, "năm": 5, "sáu": 6, "bảy": 7, "tám": 8, "chín": 9, "mười": 10,
    "mười một": 11, "mười hai": 12, "mười ba": 13, "mười bốn": 14, "mười tư": 14, "mười lăm": 15, "mười năm": 15,
    "mười sáu": 16, "mười bảy": 17, "mười tám": 18, "mười chín": 19, "hai mươi": 20, "hai mươi mốt": 21,
    "hai mươi hai": 22, "hai mươi ba": 23, "hai mươi tư": 24, "hai mươi bốn": 24, "hai mươi lăm": 25, "hai mươi năm": 25,
    "hai mươi sáu": 26, "hai mươi bảy": 27, "hai mươi tám": 28, "hai mươi chín": 29,
}


def _vn_chapter(phrase: str) -> int | None:
    p = re.sub(r"\s+", " ", phrase.strip().lower())
    if p.isdigit():
        return int(p)
    return _VN_CHAP.get(p)


def chapter_refs(sentence: str) -> list[int]:
    """Mọi số chương trong câu ('chương 6', 'chương sáu'). Bỏ 'chương sau' và số La Mã."""
    out = []
    for m in _CHAP_REF.finditer(sentence):
        n = _vn_chapter(m.group(1))
        if n is not None:
            out.append(n)
    return out


def _as_chapter(v) -> int | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip().isdigit():
        return int(v.strip())
    return None


def protagonist_name(row: dict) -> str:
    v = row.get("protagonist")
    if not isinstance(v, str):
        return ""
    return re.sub(r"\s+", " ", v).strip()


def _has_name(text: str, name: str) -> bool:
    if not name:
        return False
    return name.casefold() in re.sub(r"\s+", " ", text).casefold()


def heading_chapters(script: list[str]) -> list[dict]:
    """Chương đánh số = từng thẻ **...**, theo thứ tự. Dòng trước thẻ đầu không tính."""
    heads = [i for i, x in enumerate(script, 1) if is_heading(x)]
    out = []
    for k, a in enumerate(heads):
        b = (heads[k + 1] - 1) if k + 1 < len(heads) else len(script)
        out.append({
            "n": k + 1,
            "dòng": (a, b),
            "tiêu đề": plain(script[a - 1]),
            "text": "\n".join(plain(x) for x in script[a - 1:b]),
        })
    return out


def cold_open_text(script: list[str]) -> str:
    a, b = opening_span(script)
    if b < a:
        return ""
    return "\n".join(plain(x) for x in script[a - 1:b])


def spoken(script: list[str], times: list[tuple[float, float]]) -> list[tuple]:
    """(dòng, câu, tiếng đọc, loại, giây đầu dòng) — cùng cách lint đếm câu nói."""
    sents = []
    for i, line in enumerate(script, 1):
        if is_heading(line):
            continue
        t0 = times[i - 1][0] if i - 1 < len(times) else 0.0
        for s in sentences(plain(line)):
            sents.append((i, s, syllables(s), kind_of(s), t0))
    return sents


def _question_ids(row: dict, n: int) -> list[str]:
    raw = row.get("questions")
    if not isinstance(raw, list):
        return []
    out = []
    for q in raw:
        if not isinstance(q, dict) or _as_chapter(q.get("chapter")) != n:
            continue
        qid = q.get("id")
        if qid is None or not str(qid).strip():
            continue
        out.append(str(qid).strip())
    return out


def _answer_ids(row: dict, n: int) -> set[str]:
    """Id đã đánh dấu ở chương n. Plan: answers: [{\"chapter\": n, \"answers\": [q_id]}]."""
    raw = row.get("answers")
    if not isinstance(raw, list):
        return set()
    out = set()
    for item in raw:
        if not isinstance(item, dict) or _as_chapter(item.get("chapter")) != n:
            continue
        ids = item.get("answers")
        if not isinstance(ids, list):
            continue
        for qid in ids:
            if qid is not None and str(qid).strip():
                out.add(str(qid).strip())
    return out


def nhan_vat_facts(row: dict, script: list[str], sents: list, total: float, name: str | None = None) -> dict:
    """Số đo khuôn nhân vật. `name` chỉ để đối chiếu bài cũ chưa có trường protagonist."""
    if name is None:
        name = protagonist_name(row)
    else:
        name = re.sub(r"\s+", " ", name).strip()
    heads = heading_chapters(script)
    questions = []
    for i, s, _v, _k, t in sents:
        if t >= 90 or not s.endswith("?"):
            continue
        refs = chapter_refs(s)
        if refs:
            questions.append((i, refs))
    hit = sum(1 for c in heads if _has_name(c["text"], name)) if name else 0
    return {
        "chapters": len(heads),
        "seconds": total,
        "minutes": total / 60 if total else 0.0,
        "questions": questions,
        "name": name,
        "in_cold_open": bool(name) and _has_name(cold_open_text(script), name),
        "name_hits": hit,
    }


def nhan_vat_issues(row: dict, script: list[str], sents: list, total: float) -> list[tuple[str, str, str]]:
    """Bốn CẢNH BÁO của format nhan_vat. Người gọi chỉ chạy khi plan có format ấy."""
    f = nhan_vat_facts(row, script, sents, total)
    out = []

    def add(code, msg):
        out.append((WARN, code, msg))

    if len(f["questions"]) < 2:
        add("CAU_HOI_HEN_CHUONG",
            f"90 giây đầu có {len(f['questions'])} câu hỏi hẹn chương (cần ≥ 2; viết 'chương 6' hoặc 'chương sáu')")
    seen = []
    m = f["chapters"]
    for line, refs in f["questions"]:
        for n in refs:
            if n in seen:
                continue
            seen.append(n)
            if not 1 <= n <= m:
                add("CAU_HOI_HEN_CHUONG", f"dòng {line}: hẹn chương {n} nhưng bài có {m} thẻ chương")
                continue
            ids = _question_ids(row, n)
            if not ids:
                add("CAU_HOI_HEN_CHUONG",
                    f"chương {n} được hẹn ở dòng {line} nhưng plan không có questions[].id cho chương ấy")
                continue
            missing = [q for q in ids if q not in _answer_ids(row, n)]
            if missing:
                add("CAU_HOI_HEN_CHUONG",
                    f"chương {n} thiếu lời đáp cho {', '.join(missing)} (answers của chương ấy phải chứa các id này)")
    if not 12 <= m <= 16:
        add("SO_CHUONG", f"{m} thẻ chương — khuôn nhân vật cần 12–16")
    # 0,05 giây: bụi số thực quanh đúng 30:00. 5549 token (~29:59) vẫn trượt.
    if f["seconds"] < 30 * 60 - 0.05:
        mm, ss = int(f["seconds"] // 60), int(f["seconds"] % 60)
        add("THOI_LUONG", f"{mm}:{ss:02d} ({f['minutes']:.2f} phút) < 30:00 — khuôn nhân vật giữ từ 30 phút")
    name = protagonist_name(row)
    if not name:
        add("NHAN_VAT", "plan thiếu protagonist (tên nhân vật đúng như trong lời đọc)")
    else:
        if not f["in_cold_open"]:
            add("NHAN_VAT", f"cold open không có tên '{name}'")
        ratio = (f["name_hits"] / m) if m else 0.0
        if m == 0 or ratio < 0.70:
            add("NHAN_VAT", f"tên '{name}' có trong {f['name_hits']}/{m} chương ({ratio:.0%} < 70%)")
    return out


def _resolve_table_line(k: str, spec: dict, n_lines: int) -> int | None:
    """Lấy số dòng thật (1..n_lines) của bảng visual; ưu tiên khóa hợp lệ trước at/line."""
    key_line = _as_chapter(k)
    if key_line is not None and 1 <= key_line <= n_lines:
        return key_line
    top_at = _as_chapter(spec.get("at")) or _as_chapter(spec.get("line"))
    if top_at is not None and 1 <= top_at <= n_lines:
        return top_at
    step_ats = []
    for seq_key in ("rows", "items", "steps", "pins", "notes", "find", "turns"):
        seq = spec.get(seq_key)
        if not isinstance(seq, list):
            continue
        for x in seq:
            if isinstance(x, dict):
                a = _as_chapter(x.get("at"))
                if a is not None and 1 <= a <= n_lines:
                    step_ats.append(a)
    return min(step_ats) if step_ats else None


def _find_hua_bang_cuoi(s: str) -> str | None:
    """Tìm lời hứa bảng ở cuối trong một câu (xét phủ định theo từng mệnh đề)."""
    clauses = re.split(r"[,;:—–]", s)
    has_prior_bang = False
    for c in clauses:
        c_str = c.strip()
        if not c_str:
            continue
        if _NEG_HUA_BANG_RE.search(c_str):
            continue
        m = PAT_CUOI_BANG.search(c_str) or PAT_BANG_CUOI.search(c_str)
        if m:
            return m.group(0)
        if has_prior_bang:
            m_pair = PAT_PAIR_PUT.search(c_str)
            if m_pair:
                return m_pair.group(0)
        if re.search(rf"(?i)\b{_BANG_RE}\b", c_str) and not re.search(
            r"(?i)\b(ngay\s+đây|ở\s+đây|trên\s+màn\s+hình|ngay\s+đầu|dưới\s+đây|mời\s+bạn\s+xem|bạn\s+xem)\b", c_str
        ):
            has_prior_bang = True
    return None


def _find_hua_bang_cuoi_pair(s_prev: str, s: str) -> str | None:
    """Tìm lời hứa bảng ở cuối trải qua cặp câu liền kề."""
    if not re.search(rf"(?i)\b{_BANG_RE}\b", s_prev):
        return None
    if re.search(
        r"(?i)\b(ngay\s+đây|ở\s+đây|trên\s+màn\s+hình|ngay\s+đầu|dưới\s+đây|mời\s+bạn\s+xem|bạn\s+xem)\b", s_prev
    ):
        return None
    if re.search(r"(?i)\b(câu\s+chuyện|câu\s+hỏi|truyện)\b", s):
        return None
    clauses = re.split(r"[,;:—–]", s)
    for c in clauses:
        c_str = c.strip()
        if not c_str:
            continue
        if _NEG_HUA_BANG_RE.search(c_str):
            continue
        m = PAT_PAIR_PUT.search(c_str)
        if m:
            return f"{s_prev} {s}"
    return None


def tra_cuu_issues(
    row: dict,
    script: list[str],
    sents: list,
    times: list[tuple[float, float]],
    chapters: list[dict],
) -> list[tuple[str, str, str]]:
    """Hai luật cho Long tra cứu (PO duyệt 05/11, #138):
    1. Bảng tóm tắt trên màn hình trong 45 giây đầu (mã: tra_cuu_bang_muon).
    2. Không hứa bảng ở cuối (mã: hua_bang_cuoi).
    """
    out = []
    visuals = row.get("visuals") or {}
    table_visuals = []
    for k, spec in visuals.items():
        if isinstance(spec, dict) and spec.get("type") in TABLE_VISUAL_TYPES:
            line_idx = _resolve_table_line(str(k), spec, len(times))
            if line_idx is None:
                continue
            t_start = times[line_idx - 1][0]
            table_visuals.append((line_idx, t_start, spec))
    table_visuals.sort(key=lambda x: x[1])

    early_tables = [tv for tv in table_visuals if tv[1] <= 45.0 + 1e-4]
    if not early_tables:
        if table_visuals:
            first_line, first_time, first_spec = table_visuals[0]
            first_title = first_spec.get("title") or first_spec.get("type")
            lookup_note = ""
            for c in chapters:
                if re.search(r"(?i)\b(tra cứu|bảng tra|từng con giáp|sao hạn.*con giáp)\b", c["tiêu đề"]):
                    lookup_note = f"; phần tra cứu ở ~{c['giây'][0]}s"
                    break
            if not lookup_note and len(table_visuals) > 1 and table_visuals[-1][1] > first_time + 60:
                last_title = table_visuals[-1][2].get("title") or table_visuals[-1][2].get("type")
                lookup_note = f"; bảng '{last_title}' ở dòng {table_visuals[-1][0]}: ~{table_visuals[-1][1]:.0f}s"
            out.append((
                ERROR,  # Lead 17/11: giữ chặn — luật PO 05/11, đo tất định theo loại visual bảng
                "tra_cuu_bang_muon",
                f"không có bảng tóm tắt/tra cứu nào trên màn hình trong 45 giây đầu (bảng đầu tiên '{first_title}' ở dòng {first_line}: {first_time:.1f}s > 45s{lookup_note}) -- Long tra cứu cần có bảng tóm tắt trên màn hình trong 45 giây đầu",
            ))
        else:
            out.append((
                ERROR,  # Lead 17/11: giữ chặn — luật PO 05/11, đo tất định theo loại visual bảng
                "tra_cuu_bang_muon",
                "không có bảng tóm tắt/tra cứu nào trên màn hình ('lookup', 'ledger', 'years') -- Long tra cứu cần có bảng tóm tắt trên màn hình trong 45 giây đầu",
            ))

    matched_indices = set()
    for idx, (i, s, _v, _k, _t) in enumerate(sents):
        hit_text = _find_hua_bang_cuoi(s)
        if hit_text:
            matched_indices.add(idx)
            out.append((
                WARN,
                "hua_bang_cuoi",
                f"dòng {i}: câu hứa bảng ở cuối ('{hit_text}') -- Long tra cứu không hứa 'bảng ở cuối', cần hiện bảng tóm tắt ngay 45 giây đầu",
            ))
            continue
        if idx > 0 and (idx - 1) not in matched_indices:
            _i_prev, s_prev, *_ = sents[idx - 1]
            hit_pair_text = _find_hua_bang_cuoi_pair(s_prev, s)
            if hit_pair_text:
                matched_indices.add(idx)
                out.append((
                    WARN,
                    "hua_bang_cuoi",
                    f"dòng {i}: câu hứa bảng ở cuối ('{hit_pair_text}') -- Long tra cứu không hứa 'bảng ở cuối', cần hiện bảng tóm tắt ngay 45 giây đầu",
                ))
    return out


def tuyen_tap_issues(
    row: dict,
    script: list[str],
    sents: list,
    times: list[tuple[float, float]],
    chapters: list[dict],
) -> list[tuple[str, str, str]]:
    """Hai luật cho Long tuyển tập (PO duyệt 05/11, #138):
    1. Truyện 1 bắt đầu trước giây 60 (mã: tuyen_tap_truyen1_muon).
    2. Không chương lý thuyết / dẫn nhập trước truyện 1 (mã: tuyen_tap_ly_thuyet_truoc_truyen1).
    """
    out = []
    heading_chaps = [c for c in chapters if c["tiêu đề"] != "(mở đầu)"]

    story1_idx = None
    f_chap = _as_chapter(row.get("first_story_chapter"))
    if f_chap is not None and 1 <= f_chap <= len(heading_chaps):
        story1_idx = f_chap - 1

    f_line = _as_chapter(row.get("first_story_line"))

    if story1_idx is None and f_line is None:
        # Tiêu đề có "Truyện thứ nhất/Truyện 1/Câu chuyện thứ nhất" LUÔN là truyện 1 (thắng cả từ khoá lý thuyết như "nguồn gốc").
        for idx, c in enumerate(heading_chaps):
            if STORY_1_EXPLICIT_RE.search(c["tiêu đề"]):
                story1_idx = idx
                break
        # Nếu không có tiêu đề "truyện thứ nhất" -> chương đầu tiên không phải lý thuyết/mở đầu
        if story1_idx is None:
            for idx, c in enumerate(heading_chaps):
                if not THEORY_HEAD_RE.search(c["tiêu đề"]):
                    story1_idx = idx
                    break

    if f_line is not None and 1 <= f_line <= len(times):
        t_story1 = times[f_line - 1][0]
        story_label = f"dòng {f_line}"
        cutoff_idx = sum(1 for c in heading_chaps if c["dòng"][0] < f_line)
    elif story1_idx is not None:
        c_story = heading_chaps[story1_idx]
        t_story1 = times[c_story["dòng"][0] - 1][0]
        story_label = f"'{c_story['tiêu đề']}'"
        cutoff_idx = story1_idx
    elif heading_chaps:
        t_story1 = times[-1][1] if times else 0.0
        story_label = "chưa có chương truyện"
        cutoff_idx = len(heading_chaps)
    else:
        t_story1 = 0.0
        story_label = "mở đầu"
        cutoff_idx = 0

    if t_story1 >= 60.0:
        out.append((
            WARN,
            "tuyen_tap_truyen1_muon",
            f"truyện 1 ({story_label}) bắt đầu ở giây {t_story1:.1f} (≥ 60s) -- Long tuyển tập cần bắt đầu truyện 1 trước giây 60",
        ))

    for c_before in heading_chaps[:cutoff_idx]:
        out.append((
            WARN,
            "tuyen_tap_ly_thuyet_truoc_truyen1",
            f"chương '{c_before['tiêu đề']}' ở giây {c_before['giây'][0]} là chương lý thuyết/dẫn nhập trước truyện 1 -- Long tuyển tập không có chương lý thuyết trước truyện 1",
        ))

    return out


def survey_nhan_vat(row: dict, plan_path: Path | None = None, rate: float = RATE, name: str | None = None) -> dict:
    """Đo khuôn trên một plan (kể cả khi chưa gắn format). Không ghi file."""
    script = list(row.get("script") or [])
    times, time_src = timeline(row, plan_path, rate)
    total = times[-1][1] if times else 0.0
    facts = nhan_vat_facts(row, script, spoken(script, times), total, name=name)
    facts["thời gian"] = time_src
    facts["phút"] = round(total / 60, 1)
    return facts


def lint(row: dict, plan_path: Path | None = None, kind: str = "standard", rate: float = RATE, format: str | None = None) -> dict:
    script = list(row.get("script") or [])
    if not any(x.strip() for x in script):
        raise SystemExit(f"{row.get('id')}: kịch bản rỗng")
    times, time_src = timeline(row, plan_path, rate)
    total = times[-1][1] if times else 0.0
    issues: list[tuple[str, str, str]] = []  # (mức, mã, nội dung)

    fmt = format or row.get("format")

    def add(level, code, msg):
        issues.append((level, code, msg))

    for code, msg in media_plan_warnings(row, times, rate):
        add(WARN, code, msg)
    for code, msg in visual_junk_warnings(row):
        add(WARN, code, msg)
    for code, msg in shotlist_gate_warnings(row, Path(plan_path).parent if plan_path else None):
        add(WARN, code, msg)
    for code, msg in khuon_lap_warnings(row, Path(plan_path).parent if plan_path else None):
        add(WARN, code, msg)

    from library.tools.visual_schema import visual_empty, visual_ready
    visuals = row.get("visuals") or {}
    if isinstance(visuals, dict):
        for sid, spec in visuals.items():
            empty, empty_missing = visual_empty(spec)
            ready, missing = visual_ready(spec)
            if empty:
                typ = spec.get("type", "không rõ loại") if isinstance(spec, dict) else "không rõ loại"
                add(ERROR, "visual_rong", f"visual câu {sid} ({typ}) thiếu dữ liệu: {', '.join(empty_missing)}")
            elif not ready:
                typ = spec.get("type", "không rõ loại") if isinstance(spec, dict) else "không rõ loại"
                add(WARN, "visual_thieu_truong", f"visual câu {sid} ({typ}) có thể thiếu trường: {', '.join(missing)}")

    tts = row.get("tts") or {}
    line_fingerprints = tts.get("_line_fingerprints") or {}
    for tts_kind in ("pauses", "tempos", "cues"):  # KHÔNG đặt tên `kind`: sẽ đè tham số kind="night"
        overrides = tts.get(tts_kind) or {}
        saved = line_fingerprints.get(tts_kind) or {}
        for key in overrides:
            if not str(key).isdigit():
                add(ERROR, "tts_khoa_dong", f"tts.{tts_kind}[{key!r}] không phải số dòng hợp lệ")
                continue
            idx = int(key)
            if idx < 1 or idx > len(script):
                add(ERROR, "tts_khoa_dong", f"tts.{tts_kind}[{key}] trỏ tới dòng không tồn tại (kịch bản có {len(script)} dòng)")
                continue
            expected = saved.get(str(key))
            if expected is not None and expected != HBR._tts_line_fingerprint(script[idx - 1]):
                add(ERROR, "tts_van_tay_lech", f"tts.{tts_kind}[{key}] có vân tay không khớp câu hiện tại ở dòng {key}")

    # câu nói (không tính tiêu đề)
    sents = spoken(script, times)  # (dòng, câu, tiếng đọc, loại, giây đầu dòng)
    n = len(sents) or 1
    syl_s = [x[2] for x in sents]
    syl_l = [syllables(x) for x in script if not is_heading(x)]

    # 1. độ dài câu / dòng
    buckets = collections.Counter()
    for v in syl_s:
        buckets["<=6" if v <= 6 else "7-11" if v <= 11 else "12-18" if v <= 18 else "19-25" if v <= 25
                else "26-35" if v <= 35 else ">35"] += 1
    # PO 17/11: không cảnh báo, không chặn độ dài câu -- người viết tự do, nghe thử bằng tai (chỉ còn số thống kê).
    for i, x in enumerate(script, 1):
        if not is_heading(x) and comma_ending(plain(x)):
            add(ERROR if new_audio_plan(row) else WARN, "cau_tron",
                f"dòng {i}: câu bị tách giữa chừng (kết thúc dấu phẩy) -- viết câu trọn: {x[:60]}")
    for i, x in markup_leaks(script, row.get("silence") or []):
        add(ERROR, "markup_leak", f"dòng {i}: ký hiệu kỹ thuật lọt vào lời đọc: {x[:60]}")
    long_l = [i for i, x in enumerate(script, 1) if not is_heading(x) and syllables(x) > 45]
    short_share = buckets["<=6"] / n
    # 078: bỏ finding it_cau_ngan; chỉ giữ phân bố thống kê, không quota nhịp.

    # 2. đoạn không ngắt nhịp (định nghĩa runner)
    stretches = beat_stretches(row, rate)
    limit = 120 if kind == "night" else 90
    for sec, a, b in stretches[:5]:
        if sec > limit:
            add(WARN, "khong_ngat_nhip", f"dòng {a}-{b}: ~{sec:.0f} giây liền không câu hỏi/con số/câu ngắn -- chèn một nhịp")
        elif sec > 60:
            add(INFO, "khong_ngat_nhip", f"dòng {a}-{b}: ~{sec:.0f} giây không ngắt nhịp (ổn nhưng sát ngưỡng)")

    # 3. chương
    heads = [i for i, x in enumerate(script, 1) if is_heading(x)]
    bounds = ([1] if not heads or heads[0] != 1 else []) + heads
    chapters = []
    for k, a in enumerate(bounds):
        b = (bounds[k + 1] - 1) if k + 1 < len(bounds) else len(script)
        t0, t1 = times[a - 1][0], times[b - 1][1]
        title = plain(script[a - 1]) if is_heading(script[a - 1]) else "(mở đầu)"
        chapters.append({"dòng": [a, b], "giây": [round(t0), round(t1)], "phút": round((t1 - t0) / 60, 1), "tiêu đề": title})
    for c in chapters:
        a, b = c["dòng"]
        body = [s for s in sents if a <= s[0] <= b]
        if body and SUMMARY_END.search(body[-1][1]):
            add(WARN, "ket_chuong_tom_tat", f"dòng {body[-1][0]}: kết chương bằng tóm tắt ('{body[-1][1][:40]}') -- kết bằng câu cầu nối")
    # Bản trụ >= 20 phút (quyết định 21/10: 12-14 chương khoảng 2 phút). Đêm nghe giữ ngưỡng cũ.
    long30 = kind != "night" and total >= 20 * 60
    if long30:
        for c in chapters:
            if c["phút"] > 3.5:
                add(WARN, "chuong_dai", f"chương '{c['tiêu đề'][:40]}' {c['phút']} phút (> 3,5) -- tách cho mỗi chương khoảng 2 phút")
        # Khuôn nhân vật dùng SO_CHUONG (12–16 thẻ). Không cộng thêm đích 12–14 này.
        if fmt != "nhan_vat" and not 12 <= len(chapters) <= 14:
            add(WARN, "so_chuong", f"{len(chapters)} chương cho {total / 60:.0f} phút -- đích 12-14 chương, mỗi chương khoảng 2 phút")
    else:
        for c in chapters[1:-1]:
            if c["phút"] > 8.5:
                add(WARN, "chuong_dai", f"chương '{c['tiêu đề'][:40]}' {c['phút']} phút (> 8) -- tách hoặc chèn re-hook giữa chương")
        mids = [c["phút"] for c in chapters[1:-1]]
        if len(mids) >= 4 and statistics.median(mids) < 2:
            add(INFO, "chuong_ngan", f"trung vị chương {statistics.median(mids)} phút (< 2): thẻ chương dày cắt mạch kể -- cân nhắc "
                "gộp, giữ tiêu đề phụ trên màn hình")
        if heads and total > 600 and len(heads) < total / 60 / 8:
            add(WARN, "it_chuong", f"{len(heads)} chương cho {total / 60:.0f} phút -- bản trụ 30 phút cần 12-14 chương khoảng 2 phút")

    # 4. liệt kê
    for i, s, *_ in sents:
        why = list_issues(s)
        if why:
            add(WARN, "liet_ke", f"dòng {i}: liệt kê {why} trong một câu -- đọc tối đa 3, phần còn lại lên màn hình: {s[:60]}")
    for msg in HBR.crowded_chi_lines([plain(x) for x in script]):
        add(ERROR, "nhieu_chi", f"{msg} -- >= 4 tên chi trong một dòng, TTS đọc lồng (runner chặn)")
    if row.get("series") == "fs":
        for msg in HBR.zodiac_naming_errors(script):
            add(ERROR, "ten_con_vat", f"{msg} -- FS gọi con giáp bằng tên chi (runner chặn)")
        body_text = "\n".join(plain(x) for x in script if not is_heading(x))
        refs = len(re.findall(r"(?i)tham khảo", body_text))
        first_quarter = body_text[:max(1, len(body_text) // 4)]
        if refs > 1 or re.search(r"(?i)tham khảo", first_quarter):
            add(WARN, "rao_don", f"{refs} lần 'tham khảo'; giữ tối đa một lần ở cuối bài, tránh rào đón ở phần mở")
    for i, line in enumerate(script, 1):
        if is_heading(line):
            continue
        if re.search(r"(?i)quý vị", plain(line)):
            add(WARN, "quy_vi", f"dòng {i}: đang gọi 'quý vị' -- gọi 'bạn'")
        m = CLICHE.search(plain(line))
        if m:
            add(WARN, "cau_sao", f"dòng {i}: công thức sáo '{m.group(0)}' -- kể bằng cảnh cụ thể (writer-brief.md)")
    body = [plain(x) for x in script if not is_heading(x)]
    n_syl = sum(syllables(x) for x in body) or 1
    n_emo = sum(len(EMO_ADJ.findall(x)) for x in body)
    if n_emo >= 4 and n_emo * 1000 / n_syl > 2.0:
        add(WARN, "tinh_tu_cam_xuc", f"{n_emo} tính từ cảm xúc ({n_emo * 1000 / n_syl:.1f}/1.000 tiếng) -- để chi tiết gợi cảm xúc")
    n_dots = sum(x.count("...") + x.count("…") for x in body)
    if n_dots >= 6 and n_dots > len(body) / 15:
        add(INFO, "ba_cham", f"{n_dots} dấu ba chấm trên {len(body)} dòng -- tiết chế")

    # 5. câu mở lặp
    ops = [opener(s) for _, s, *_ in sents]
    cnt = collections.Counter(o for o in ops if o)
    rep_open = [(o, c) for o, c in cnt.most_common(8) if c >= max(4, int(0.02 * n) + 1)]
    for o, c in rep_open[:4]:
        add(INFO, "mo_cau_lap", f"{c} câu mở bằng '{o}'")
    for k in range(len(ops) - 2):
        if ops[k] and ops[k] == ops[k + 1] == ops[k + 2] and (k == 0 or ops[k - 1] != ops[k]):
            add(INFO, "mo_cau_lap", f"dòng {sents[k][0]}: ba câu liền mở bằng '{ops[k]}' (điệp có chủ ý thì giữ, tối đa 3)")

    # 6. từ lặp (cục bộ: cùng cụm 2 tiếng thường >= 3 lần trong 5 dòng)
    grams = [bigrams(x) if not is_heading(x) else [] for x in script]
    seen_local = set()
    for k in range(len(script)):
        win = collections.Counter(g for j in range(k, min(k + 5, len(script))) for g in grams[j])
        for g, c in win.items():
            if c >= 3 and g[0].islower() and g not in seen_local:
                seen_local.add(g)
                add(INFO, "tu_lap", f"dòng {k + 1}-{min(k + 5, len(script))}: '{g}' lặp {c} lần trong 5 dòng")
    top_grams = collections.Counter(g for gs in grams for g in gs).most_common(10)

    # 7. trừu tượng / cụ thể
    kinds = collections.Counter(x[3] for x in sents)
    concrete = kinds["story"] + kinds["concrete"]
    abstract = kinds["abstract"]
    run, best, best_at = 0, 0, 0
    for i, s, v, k, t in sents:
        run = run + 1 if k in ("abstract", "neutral") else 0
        if run > best:
            best, best_at = run, i
    if best >= 5:
        add(WARN, "truu_tuong_lien", f"{best} câu liền không cụ thể (tới dòng {best_at}) -- chèn ví dụ, con số, cảnh, câu hỏi")
    if abstract / n > 0.25:
        add(WARN, "truu_tuong", f"câu trừu tượng {abstract}/{n} ({abstract / n:.0%}) > 25%")

    # 8. vòng mở / trả + re-hook
    opens = [(i, t) for i, s, v, k, t in sents if OPEN_LOOP.search(s)]
    pays = [(i, t) for i, s, v, k, t in sents if PAYOFF.search(s)]
    if kind != "night" and total > 600:
        if len(opens) < 3:
            add(WARN, "it_vong_mo", f"chỉ {len(opens)} câu mở vòng (cần >= 3: 'lát nữa', 'ở cuối video', 'ta sẽ quay lại'...)")
        if opens and not pays:
            add(WARN, "khong_tra_vong", "có mở vòng nhưng không câu trả vòng nào ('còn nhớ...', 'quay lại với...', 'câu trả lời là...')")
        for mark in (0.25, 0.5, 0.75):
            lo, hi = total * (mark - 0.05), total * (mark + 0.05)
            near = [i for i, s, v, k, t in sents if lo <= t <= hi and (k == "question" or OPEN_LOOP.search(s) or PAYOFF.search(s))]
            if not near:
                add(WARN, "thieu_rehook", f"không có re-hook (câu hỏi / mở / trả vòng) quanh {int(mark * 100)}% "
                    f"({lo / 60:.0f}-{hi / 60:.0f} phút)")

    # 9. 90 giây đầu
    first = [x for x in sents if x[4] < 90]
    if kind != "night" and first:
        if first[0][3] not in ("story", "concrete"):
            add(WARN, "mo_dau_khong_cu_the", f"câu 1 không cụ thể ({first[0][3]}): {first[0][1][:60]}")
        if len(first) > 1 and first[1][3] not in ("story", "concrete", "question") and first[1][2] > 6:
            add(WARN, "cau2_khong_cu_the", f"câu 2 không cụ thể ({first[1][3]}): {first[1][1][:60]}")
        metas = [x for x in first if x[3] == "meta"]
        if metas and metas[0][4] < 25:
            add(WARN, "meta_som", f"dòng {metas[0][0]}: nói về video ở giây {metas[0][4]:.0f} (< 25) -- cảnh trước, lộ trình sau")
        if len(metas) > 2:
            add(WARN, "meta_nhieu", f"{len(metas)} câu nói về video/kênh trong 90 giây đầu (> 2): lộ trình gói trong 1-2 câu")
        abs_run, worst = 0, 0
        for x in sents:
            if x[4] >= 120:
                break
            abs_run = abs_run + 1 if x[3] == "abstract" else 0
            worst = max(worst, abs_run)
        if worst >= 3:
            add(WARN, "ly_thuyet_som", f"{worst} câu trừu tượng liền trong 2 phút đầu -- lý thuyết trước khi trả")
        for c in chapters[1:3]:
            if c["giây"][0] < 240 and DEFINITION_HEAD.search(c["tiêu đề"]):
                add(WARN, "chuong_dinh_nghia_som", f"chương '{c['tiêu đề']}' ở giây {c['giây'][0]}: chương định nghĩa ngay sau "
                    "mở đầu là chỗ rơi thứ hai ở F6/F1/F3 -- nhét định nghĩa vào câu trả lời, <= 2 câu")
        q = next((k for k, x in enumerate(first) if x[3] == "question"), None)
        if q is not None and not any(x[3] in ("concrete", "story") for x in first[q + 1:]):
            add(WARN, "chua_tra_som", "câu hỏi mở đầu chưa được trả một phần nào trong 90 giây đầu")
        payload = next((c for c in chapters[1:] if not DEFINITION_HEAD.search(c["tiêu đề"])), None)
        if payload and payload["giây"][0] > 150:
            add(WARN, "noi_dung_muon", f"chương nội dung đầu tiên ('{payload['tiêu đề'][:40]}') bắt đầu ở giây "
                f"{payload['giây'][0]} (> 150)")

    # 9b. cold open không chào; chương mở có câu hỏi hoặc câu móc. Đêm nghe bỏ (không móc gắt).
    if kind != "night":
        cold_open_max_s = float(row.get("cold_open_max_s", 60))
        a0, b0 = opening_span(script)
        if b0 >= a0:
            open_seconds = times[b0 - 1][1] - times[a0 - 1][0]
            if open_seconds > cold_open_max_s:
                add(WARN, "cold_open_dai", f"chương mở dài {open_seconds:.0f} giây (> {cold_open_max_s:g}; {time_src})")
            body = [s for s in sents if a0 <= s[0] <= b0]
            if body and not has_question_or_hook(" ".join(s[1] for s in body)):
                add(WARN, "chuong_mo_khong_moc", f"chương mở (dòng {a0}-{b0}) không có câu hỏi hay câu móc -- "
                    "một câu hỏi chưa trả, hoặc một câu hẹn ('lát nữa', 'vì sao')")
        for code, msg in opening_visual_issues(row, script, times):
            add(WARN, code, msg)
        shock_s = float(row.get("shock_window_s", SHOCK_WINDOW_S))
        early = " ".join(x[1] for x in sents if x[4] < shock_s)
        if early and not (has_question_or_hook(early) or PARADOX_MARK.search(early)):
            add(WARN, "soc_40s", f"{shock_s:g} giây đầu ({time_src}) chưa có câu hỏi, câu móc hay nghịch lý -- "
                "PO 15/11: Long dồn sốc / kịch tính / nghịch lý vào 40 giây đầu")
        for i, s, _v, _k, t in sents:
            if t >= cold_open_max_s:
                break
            hit = GREET.search(s)
            if hit:
                add(WARN, "cold_open_chao", f"dòng {i}: cold open ({cold_open_max_s:g} giây, {time_src}) có lời chào ('{hit.group()}') -- vào thẳng cảnh, thì hiện tại")
                break

    # 9b'. TN1: câu lời hứa trong cold open + 90 giây (mọi kind, cả Đêm nghe; chỉ GỢI Ý, không chặn).
    cold_max = float(row["cold_open_max_s"]) if row.get("cold_open_max_s") is not None else 60.0
    promise_s = float(row["loi_hua_max_s"]) if row.get("loi_hua_max_s") is not None else cold_max + 90.0
    if sents and total >= promise_s and not any(PROMISE.search(x[1]) for x in sents if x[4] < promise_s):
        add(INFO, "loi_hua", f"chưa thấy câu lời hứa trong {promise_s:g} giây đầu ({time_src}) -- một câu thật nói người "
            "xem sẽ biết/nghe/hiểu điều gì (TN1 #772, chỉ gợi ý)")

    # 9c. bảng vòng trong plan (nếu có). Vòng thiếu cụm đóng, hoặc cụm không có trong lời sau chương mở.
    for msg in loop_table_issues(row, script):
        add(WARN, "vong_khong_dong", msg)

    # 9d. Khuôn nhân vật. Chỉ khi plan ghi đúng format "nhan_vat" (skill long-script, quyết định 22/10).
    if fmt == "nhan_vat":
        for level, code, msg in nhan_vat_issues(row, script, sents, total):
            add(level, code, msg)

    # 9e. Long tra cứu (PO duyệt 05/11, issue #138). Bảng tóm tắt trong 45s đầu, không hứa bảng ở cuối.
    if fmt == "tra_cuu":
        for level, code, msg in tra_cuu_issues(row, script, sents, times, chapters):
            add(level, code, msg)

    # 9f. Long tuyển tập (PO duyệt 05/11, issue #138). Truyện 1 trước giây 60, không chương lý thuyết trước truyện 1.
    if fmt == "tuyen_tap":
        for level, code, msg in tuyen_tap_issues(row, script, sents, times, chapters):
            add(level, code, msg)

    # 10. lời gọi đăng ký
    ctas = [(i, t) for i, s, v, k, t in sents if CTA.search(s)]
    for i, t in ctas:
        if total and t < total * 0.85 and t > 60:
            add(INFO, "cta_giua", f"dòng {i}: lời gọi đăng ký ở {t / total:.0%} -- đặt sau lần trả vòng cuối")
    if kind != "night" and len(ctas) > 2:
        add(WARN, "cta_nhieu", f"{len(ctas)} câu gọi đăng ký/bình luận (> 2; xem lại loại CTA, không chặn)")

    # 11. bẫy TTS
    # hf_voice tự chạy tts_lexicon.apply trước khi đọc (trừ khi tts.lexicon=false): chỉ cảnh báo phần lexicon KHÔNG sửa được
    # (tên Pali chưa có trong tts_lexicon.json, viết tắt lạ...). Dòng nào lexicon đã đổi thì báo mức GỢI Ý.
    auto_fix = (row.get("tts") or {}).get("lexicon", True)
    for i, line in enumerate(script, 1):
        p0 = plain(line)
        p = tts_lexicon.apply(p0) if auto_fix else p0
        if p != p0:
            add(INFO, "tts_tu_sua", f"dòng {i}: lexicon tự đổi cách đọc: {p[:60]}")
        if FOREIGN.search(p):
            add(WARN, "tts_dau_la", f"dòng {i}: dấu Pali/Sanskrit ({FOREIGN.search(p).group()}) chưa có trong tts_lexicon.json -- "
                f"thêm tên Việt vào đó hoặc viết phiên âm Việt: {p[:50]}")
        if TTS_DATE.search(p):
            add(WARN, "tts_gach_noi", f"dòng {i}: '{TTS_DATE.search(p).group()}' bị đọc thành ngày tháng ('1-3' -> 'ngày một "
                f"tháng ba') -- viết 'từ một đến ba': {p[:50]}")
        if TTS_ACRO.search(p):
            add(WARN, "tts_viet_tat", f"dòng {i}: viết tắt '{TTS_ACRO.search(p).group()}' đọc kiểu tiếng Anh ('DN 16' -> 'đi-en') "
                f"-- lời đọc ghi 'Trường Bộ, kinh số mười sáu', mã kinh để trên màn hình: {p[:50]}")
        m = TTS_RISK.search(p)
        if m:
            add(INFO, "tts_ky_hieu", f"dòng {i}: '{m.group()}' -- viết bằng chữ như khi đọc: {p[:50]}")
        if p.count(":") >= 2 and re.search(r"(?i)\b(hỏi|thưa|đáp|nói|bảo)\b.*:.*\b(hỏi|thưa|đáp|nói|bảo)\b.*:", p):
            add(INFO, "hai_luot_thoai", f"dòng {i}: hai lượt thoại trong một dòng -- tách dòng để có nghỉ giữa hai người")

    if row.get("lane") == "long" and row.get("series") in {"fs", "bud"}:
        from tools.long_text_rotation import issues as text_rotation_issues
        for warning in text_rotation_issues(row):
            add(WARN, "chu_lap_hieu_ung", warning)
    runner = HBR.retention_issues({**row, "kind": kind})
    stats = {
        "id": row.get("id"), "format": fmt, "thời gian": time_src, "phút": round(total / 60, 1), "dòng": len(script), "câu nói": len(sents),
        "tiếng (đọc)": sum(syl_s),
        "tiếng/câu": {"p10": pct(syl_s, .1), "trung vị": int(statistics.median(syl_s)) if syl_s else 0,
                      "p90": pct(syl_s, .9), "max": max(syl_s or [0])},
        "tiếng/dòng": {"trung vị": int(statistics.median(syl_l)) if syl_l else 0, "p90": pct(syl_l, .9),
                       "max": max(syl_l or [0]), "dòng > 45": len(long_l)},
        "phân bố câu": {k: buckets[k] for k in ("<=6", "7-11", "12-18", "19-25", "26-35", ">35")},
        "câu ngắn <= 6": f"{buckets['<=6']}/{n} ({short_share:.0%})",
        "đoạn không ngắt dài nhất": (f"~{stretches[0][0]:.0f} giây (dòng {stretches[0][1]}-{stretches[0][2]})"
                                     if stretches else "0"),
        "loại câu": dict(kinds.most_common()),
        "cụ thể : trừu tượng": f"{concrete} : {abstract} ({concrete / n:.0%} : {abstract / n:.0%})",
        "mở vòng / trả vòng": f"{len(opens)} / {len(pays)}",
        "mở vòng ở (%)": [round(t / total * 100) for _, t in opens] if total else [],
        "trả vòng ở (%)": [round(t / total * 100) for _, t in pays] if total else [],
        "chương": chapters,
        "cụm 2 tiếng nhiều nhất": top_grams,
        "câu mở hay dùng": cnt.most_common(5),
    }
    return {"stats": stats, "issues": issues, "runner": runner}


def render_text(rep: dict) -> str:
    s, out = rep["stats"], []
    fmt_tag = f" · format {s['format']}" if s.get("format") else ""
    out.append(f"== {s['id']}{fmt_tag} · {s['phút']} phút · {s['dòng']} dòng · {s['câu nói']} câu · {s['tiếng (đọc)']} tiếng · {s['thời gian']}")
    out.append(f"tiếng/câu {s['tiếng/câu']}  tiếng/dòng {s['tiếng/dòng']}")
    out.append(f"phân bố câu {s['phân bố câu']}  · câu ngắn {s['câu ngắn <= 6']}")
    out.append(f"đoạn không ngắt dài nhất {s['đoạn không ngắt dài nhất']} · cụ thể:trừu tượng {s['cụ thể : trừu tượng']}")
    out.append(f"loại câu {s['loại câu']}")
    out.append(f"mở/trả vòng {s['mở vòng / trả vòng']} · mở ở % {s['mở vòng ở (%)']} · trả ở % {s['trả vòng ở (%)']}")
    out.append("chương:")
    for c in s["chương"]:
        out.append(f"  {c['giây'][0] // 60:>3}:{c['giây'][0] % 60:02d}  {c['phút']:>4} phút  dòng {c['dòng'][0]}-{c['dòng'][1]}  {c['tiêu đề'][:60]}")
    out.append(f"cụm lặp nhiều nhất: {', '.join(f'{g} ×{c}' for g, c in s['cụm 2 tiếng nhiều nhất'][:6])}")
    out.append(f"câu mở hay dùng: {', '.join(f'{o} ×{c}' for o, c in s['câu mở hay dùng'])}")
    out.append("runner (hf_batch_render.retention_issues): " + ("; ".join(rep["runner"]) or "đạt"))
    order = {ERROR: 0, WARN: 1, INFO: 2}
    by = collections.Counter(lv for lv, *_ in rep["issues"])
    out.append(f"-- {by[ERROR]} lỗi, {by[WARN]} cảnh báo, {by[INFO]} gợi ý")
    for lv, code, msg in sorted(rep["issues"], key=lambda x: order[x[0]]):
        out.append(f"[{lv}] {code}: {msg}")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("path", type=Path, help="plan_long_wNN.json, một row JSON, hoặc bản nháp .txt")
    ap.add_argument("--only", help="id trong file plan (bắt buộc nếu file có nhiều mục)")
    ap.add_argument("--format", choices=["nhan_vat", "tra_cuu", "tuyen_tap"],
                    help="dạng kịch bản (mặc định lấy từ trường 'format' trong plan nếu có)")
    ap.add_argument("--kind", choices=["standard", "night"], default="standard",
                    help="night = Đêm nghe lời Phật dạy: bỏ luật móc/re-hook/90 giây đầu, nới đoạn không ngắt lên 120 giây")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="mã thoát 1 nếu có LỖI")
    ap.add_argument("--max-info", type=int, default=25, help="số GỢI Ý tối đa in ra (text)")
    a = ap.parse_args(argv)
    row = load_row(a.path, a.only)
    rep = lint(row, a.path, a.kind, format=a.format)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        infos = [x for x in rep["issues"] if x[0] == INFO]
        if len(infos) > a.max_info:
            drop = set(map(id, infos[a.max_info:]))
            rep = {**rep, "issues": [x for x in rep["issues"] if id(x) not in drop]
                   + [(INFO, "...", f"còn {len(infos) - a.max_info} gợi ý (--max-info hoặc --json để xem hết)")]}
        print(render_text(rep))
    return 1 if a.strict and any(lv == ERROR for lv, *_ in rep["issues"]) else 0


if __name__ == "__main__":
    sys.exit(main())

"""Lint kịch bản Short BUD (14/10/2026) -- 10 luật rút từ audit #35-#104 + nghiên cứu hook/open-loop/loop.
Gọi từ build.py (theme bud) sau khi đo giọng. Spec "v2": true -> vi phạm là LỖI (dừng build); spec cũ -> cảnh báo.
Short MIM/CK/CL: short_retention() gọi từ build.py --preflight (bỏ qua bằng --allow-hook).
Chạy tay: python motion/stier/script_lint.py <slug> [...]   (không cần TTS: luật nhịp dùng ước lượng 3,3 từ/giây)."""
from __future__ import annotations
import json, re, sys, unicodedata
from pathlib import Path

SPECS = Path(__file__).resolve().parents[2] / "data" / "stier" / "specs"
STOP = set("""và là của có không cho với thì mà một những các này đó ấy rồi được đã đang sẽ cũng như khi nếu vì nên để
ta mình bạn tôi người ai gì nào đâu chỉ còn lại ra vào lên xuống thật rất hay hoặc nhé nha không? đi""".split())
NUMW = set("một hai ba bốn năm sáu bảy tám chín mười mươi trăm nghìn ngàn lẻ linh mốt tư lăm".split())
CITE = re.compile(r"\b(kinh|kệ|đức phật dạy|phật dạy|diễn ý)\b", re.I)
REHOOK = ("nhưng", "điều thứ hai", "phép thử", "thật ra", "mấu chốt", "điều lạ", "bí mật", "còn điều", "chưa hết",
          "vì sao", "điều quan trọng", "cái hay", "bất ngờ", "ngược lại", "đoán xem", "thử xem", "khoan")
GENERIC_CTA = re.compile(r"bình luận nhé\s*[.!]?\s*$", re.I)
GREET = re.compile(r"^(xin chào|chào|hôm nay|các bạn|mọi người ơi)\b", re.I)
WHITE3 = {"kinh pháp cú", "pháp cú kệ", "kinh tăng chi", "kinh tương ưng", "kinh trung bộ", "đức phật dạy", "quán thế âm"}


def nfc(s): return unicodedata.normalize("NFC", s)
def words(s): return re.findall(r"[\wÀ-ỹ]+", nfc(s).lower())


def recent(slug: str, n: int = 15, base: str | None = None) -> list[list[str]]:
    """Kịch bản bud gần nhất theo mtime (trừ chính nó / bản gốc của nó)."""
    me = {slug, base or "", slug.removesuffix("-v2")}
    fs = [f for f in SPECS.glob("bud-*.json") if f.stem not in me and f.stem.removesuffix("-v2") not in me]
    fs.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    out, seen = [], set()
    for f in fs:
        k = f.stem.removesuffix("-v2")
        if k in seen:
            continue
        seen.add(k)
        try:
            out.append(json.loads(f.read_text(encoding="utf-8"))["lines"])
        except Exception:     # noqa: BLE001
            continue
        if len(out) >= n:
            break
    return out


def grams(L, k=3):
    g = set()
    for l in L:
        w = words(l)
        g |= {" ".join(w[i:i + k]) for i in range(len(w) - k + 1)}
    return g


def lint(slug: str, spec: dict, lines: list[dict] | None = None, dur: float | None = None) -> tuple[list[str], list[str]]:
    """-> (errors, warnings). lines/dur (đo từ giọng) có thì luật nhịp dùng số đo thật."""
    E, W = [], []
    L = spec["lines"]
    strict = bool(spec.get("v2"))
    bad = E if strict else W
    rec = recent(slug, 15, spec.get("based_on"))
    hook, last = L[0], L[-1]
    nw = [len(words(l)) for l in L]
    tot = sum(nw)
    cum = [sum(nw[:i]) / tot for i in range(len(L))]          # vị trí bắt đầu từng câu (tỉ lệ)
    if lines and dur:
        cum = [ln["start"] / dur for ln in lines]
    # R1 hook
    if nw[0] > 12:
        bad.append(f"R1 hook {nw[0]} từ (> 12): {hook!r}")
    if GREET.search(hook) and not spec.get("special_date"):
        bad.append(f"R1 hook mở bằng chào/ngày ('{GREET.search(hook).group(0)}') -- vào thẳng tình huống")
    op = " ".join(words(hook)[:2])
    if any(" ".join(words(r[0])[:2]) == op for r in rec[:10]):
        bad.append(f"R1 hai chữ mở đầu '{op}' trùng 1 trong 10 kịch bản gần nhất")
    # R2 open loop + re-hook
    ci = next((i for i, l in enumerate(L) if CITE.search(l)), None)
    if ci is not None and cum[ci] < 0.25:
        bad.append(f"R2 trích dẫn/đáp án tới quá sớm (câu {ci}, {cum[ci]:.0%} < 25%) -- giữ vòng mở")
    mid = [i for i in range(1, len(L) - 1) if 0.3 <= cum[i] <= 0.75]
    if not any(any(m in nfc(L[i]).lower() for m in REHOOK) for i in mid):
        bad.append("R2 không có câu móc lại giữa video (30-75%): thêm 'nhưng…', 'phép thử…', 'thật ra…'")
    # R3 trích dẫn nói ngắn
    for i, l in enumerate(L):
        if CITE.search(l):
            head = re.split(r"diễn ý|:", nfc(l), maxsplit=1)[0]
            if len(words(head)) > 8:
                bad.append(f"R3 câu {i}: phần dẫn nguồn nói {len(words(head))} từ (> 8) -- số kệ để thẻ nguồn")
            run = mx = 0
            for w in words(head):
                run = run + 1 if w in NUMW else 0; mx = max(mx, run)
            if mx > 3:
                bad.append(f"R3 câu {i}: số đọc thành {mx} chữ -- đưa số lên màn hình")
    # R4 loop callback
    hk = {w for w in words(hook) if w not in STOP and len(w) > 1}
    if not hk & {w for w in words(last) if w not in STOP and len(w) > 1}:
        bad.append("R4 câu cuối không gọi lại chữ nào của hook (loop callback)")
    # R5 CTA
    if "?" not in last:
        bad.append("R5 câu cuối phải là câu hỏi")
    if GENERIC_CTA.search(last) and (strict or sum(bool(GENERIC_CTA.search(r[-1])) for r in rec[:5]) >= 2):
        bad.append("R5 CTA chung chung 'Bình luận nhé' -- hỏi một chữ/một số cụ thể")
    # R6 nhịp
    contem = spec.get("profile") == "chiem-nghiem"
    beat_s = (sum(float(b.get("s", 0)) for b in spec.get("beats", [])) + float(spec.get("gap", 0)) * (len(L) - 1)) if contem else 0.0
    rate = (tot / (dur - 1.0 - beat_s)) if dur else 3.3
    lo, hi = (2.6, 3.2) if contem else (2.6, 3.8)
    if dur and not lo <= rate <= hi:
        bad.append(f"R6 nhịp {rate:.2f} từ/giây (ngoài {lo}-{hi}, đã trừ {beat_s:.1f}s nghỉ)")
    for i, l in enumerate(L):
        if nw[i] > 22:
            bad.append(f"R6 câu {i} dài {nw[i]} từ (> 22)")
        for sen in re.split(r"[.!?]", nfc(l)):
            if len(words(sen)) > 14:
                bad.append(f"R6 câu {i}: một mệnh đề {len(words(sen))} từ (> 14) -- cắt cho giọng đọc")
    # R7 TTS
    for i, l in enumerate(L):
        if re.match(r"^\s*(trước|sau)\s*:", l, re.I):
            bad.append(f"R7 câu {i}: nhãn 'Trước:/Sau:' đọc lên rất máy")
        if re.search(r"[()/\[\]]|\b[A-Z]{2,}\b", l):
            bad.append(f"R7 câu {i}: ngoặc/gạch chéo/viết tắt -> TTS đọc sai: {l!r}")
        if re.search(r"\d", l):
            W.append(f"R7 câu {i}: có chữ số -- kiểm tra cách đọc")
    # R8 lặp cụm 3 từ
    mine = grams(L) - WHITE3
    hot = sorted(g for g in mine if sum(g in grams(r) for r in rec) > 3)
    if hot:
        bad.append(f"R8 cụm lặp ở > 3/15 kịch bản gần nhất: {hot[:5]}")
    # R9 cụ thể (chỉ cảnh báo)
    if not (re.search(r"\d", " ".join(L)) or any(w in NUMW for w in words(" ".join(L)))):
        W.append("R9 không có con số/chi tiết đếm được -- kiểm tra độ cụ thể bằng mắt")
    # R10 nguồn
    if not spec.get("sources"):
        E.append("R10 thiếu sources")
    if ci is not None and "diễn ý" not in nfc(" ".join(L)).lower() and not any(s.get("type") == "source" for s in spec.get("scenes", [])):
        bad.append("R10 có trích kinh nhưng không ghi 'diễn ý' (lời hoặc thẻ nguồn)")
    if spec.get("profile") == "chiem-nghiem":
        contemplative(spec, L, cum, bad, W)
    wv = tuple(spec.get("lint_waive") or ())   # miễn có ghi lý do trong spec (lint_waive_why), chỉ hạ thành cảnh báo
    if wv:
        W += [f"(miễn) {e}" for e in E if e.split()[0] in wv]
        E[:] = [e for e in E if e.split()[0] not in wv]
    return E, W



# ---- Profile "chiem-nghiem" (20/10/2026) -- xem /workspace/tiktok/skills/audio-script-chiem-nghiem/SKILL.md
CLICHE = ("tâm được an", "tâm được bình an", "buông bỏ", "buông bỏ để", "hãy buông", "bình an trong tâm", "chữa lành tâm hồn",
          "năng lượng tích cực", "sống chậm lại", "hạnh phúc đích thực", "giác ngộ", "nhận ra rằng", "vũ trụ",
          "tâm hồn được", "hãy yêu thương bản thân", "mọi thứ sẽ ổn", "bài học quý giá", "đời là vô thường", "nhân quả báo ứng")
LECTURE = ("bài học", "điều này cho thấy", "chúng ta cần", "chúng ta phải", "bạn nên", "bạn phải", "hãy luôn", "hãy biết",
           "ý nghĩa là", "thông điệp", "đừng bao giờ", "phải biết")
SENSE = ("lạnh", "ấm", "nóng", "gió", "mưa", "khói", "lửa", "ngọn", "đèn", "bụi", "mùi", "thơm", "ướt", "khô", "nặng", "nhẹ",
         "tiếng", "im", "lặng", "sáng", "tối", "chạng vạng", "bóng", "vàng", "trắng", "xám", "run", "chân", "tay", "ngực",
         "hơi thở", "thở", "da", "cửa", "gõ", "hạt", "đất", "cát", "nắng", "sương", "trăng", "lá", "nước", "hông")


def contemplative(spec, L, cum, bad, W):
    txt = nfc(" ".join(L)).lower()
    for c in CLICHE:
        if c in txt:
            bad.append(f"C1 sáo ngữ cấm: '{c}' -- thay bằng hình ảnh/cảm giác cụ thể")
    for i, l in enumerate(L):
        for c in LECTURE:
            if c in nfc(l).lower():
                bad.append(f"C2 câu {i}: giọng giảng '{c}' -- để câu chuyện tự nói")
    beats = spec.get("beats") or []
    if len(beats) < 3 or not any(float(b.get("s", 0)) >= 2.0 for b in beats):
        bad.append("C3 cần >= 3 'beats' (nghỉ thở, {after:i, s}) và ít nhất 1 nghỉ >= 2 s ở bước ngoặt")
    if any(not 0 <= int(b.get("after", -1)) < len(L) for b in beats):
        bad.append("C3 beat 'after' trỏ ngoài số câu")
    sw = {w for w in SENSE if re.search(rf"\b{w}\b", txt)}
    if len(sw) < 5:
        bad.append(f"C4 ít chất liệu giác quan ({len(sw)}/5): {sorted(sw)}")
    if not re.search(r"\bbạn\b", nfc(" ".join(L[-2:])).lower()):
        bad.append("C5 2 câu cuối phải mời người nghe (ngôi 'bạn'), không kết luận thay họ")
    fn_ = nfc(spec.get("faithful_note", "")).lower()
    if not fn_ or not ("diễn ý" in fn_ and re.search(r"chú giải|aṭṭhakathā|dhp|thig|\bsn\b|\ban\b|\bmn\b", fn_)):
        bad.append("C6 thiếu 'faithful_note' (chi tiết nào từ kinh, chi tiết nào từ chú giải, chỗ nào diễn ý)")
    if sum(nfc(l).count("!") for l in L):
        bad.append("C7 không dùng dấu chấm than trong giọng chiêm nghiệm")
    if any(len(words(l)) > 16 for l in L):
        W.append("C8 có câu > 16 từ -- giọng chậm cần câu ngắn")

# Short MIM / CK / CL (theme "case" = kênh CL). Gọi từ build.py --preflight; --allow-hook bỏ qua.
SHORT_THEMES = {"mim", "ck", "case", "gridcard"}
HOOK_VISUAL_TYPES = {"photo", "split", "counter", "hero", "doc", "evidence", "mug", "file", "crowd", "map",
                     "chart", "cards3d", "board", "ucard", "zone3", "loopcard"}   # zone3/loopcard (#913): cảnh mở có ảnh + chữ ngay khung 0
HOOK_VISUAL_KEYS = ("img", "bg", "vid", "clip")
# Không có "ai" (trùng "AI" của MIM) và "sao" trơn (trùng "ngôi sao"): câu hỏi kiểu đó phải có dấu "?".
QUESTION_WORDS = ("vì sao", "tại sao", "làm sao", "điều gì", "chuyện gì", "bao nhiêu", "thế nào")
DEFINE_MARKS = ("được gọi là", "nghĩa là", "là một")
_TITLE_NUM = set("""một hai ba bốn năm sáu bảy tám chín mười mươi trăm nghìn ngàn triệu tỷ tỉ mốt tư lăm rưỡi phẩy""".split())
_GENERIC_LATIN = {"web", "app", "video", "clip", "link", "online", "email", "internet", "wifi"}


def _raw_tokens(title: str) -> list[str]:
    return re.findall(r"[^\W_]+", nfc(title), flags=re.UNICODE)


def _ascii_word(token: str) -> bool:
    return bool(token) and all(("A" <= char <= "Z") or ("a" <= char <= "z") for char in token)


def _title_has_number(title: str) -> bool:
    if re.search(r"\d", title):
        return True
    return any(token in _TITLE_NUM for token in words(title))


def _title_has_proper(title: str) -> bool:
    """Tên riêng: viết tắt Latin (AI), tên Latin (George Smith, Google), hoặc chữ hoa giữa câu thường."""
    tokens = _raw_tokens(title)
    if not tokens:
        return False
    title_case = sum(token[:1].isupper() for token in tokens) / len(tokens) >= 0.6
    if not title_case:
        if any(token[:1].isupper() for token in tokens[1:]):
            return True
        first = tokens[0]
        return _ascii_word(first) and first[:1].isupper() and first.lower() not in _GENERIC_LATIN and (
            bool(re.fullmatch(r"[A-Z]{2,}", first)) or len(first) >= 3)
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if re.fullmatch(r"[A-Z]{2,}", token):
            return True
        if _ascii_word(token) and token[:1].isupper() and token.lower() not in _GENERIC_LATIN:
            nxt = tokens[index + 1] if index + 1 < len(tokens) else ""
            if (_ascii_word(nxt) and nxt[:1].isupper()) or len(token) >= 3:
                return True
        index += 1
    return False


def _abstract_question(title: str) -> bool:
    return bool(title) and title.rstrip().endswith("?") and not _title_has_number(title) and not _title_has_proper(title)


def short_retention(spec: dict) -> tuple[list[str], list[str]]:
    """MIM/CK/CL: câu 1 > 14 từ là lỗi; câu 2 định nghĩa và tiêu đề hỏi trừu tượng là cảnh báo."""
    theme = str(spec.get("theme") or "case").lower()
    if theme not in SHORT_THEMES:
        return [], []
    errors, warns = [], []
    lines = [line for line in (spec.get("lines") or []) if isinstance(line, str)]
    if lines and len(words(lines[0])) > 14:
        errors.append(f"câu 1 dài {len(words(lines[0]))} từ (> 14)")
    if len(lines) >= 2:
        second = nfc(lines[1]).lower()
        for mark in DEFINE_MARKS:
            if re.search(rf"(?<!\w){re.escape(mark)}(?!\w)", second):
                warns.append(f"câu 2 là câu định nghĩa ({mark!r})")
                break
    title = str(spec.get("title") or "")
    # YYYY-MM-DD là tiền tố của timestamp ISO.
    publish_at = str(spec.get("publish_at") or "")
    # #471 (chủ kênh 17/11, chuẩn 075b): hook_kind / câu 1 ≤ 9 từ / câu hỏi 3 giây là gợi ý (CB);
    # chỉ còn chặn tiêu đề > 60 ký tự và cảnh mở chữ trần/logo (hợp đồng hình) từ lịch 01/12.
    bad = errors if re.match(r"^\d{4}-\d{2}-\d{2}(?:$|[T ])", publish_at) and publish_at[:10] >= "2026-12-01" else warns
    if spec.get("hook_kind") not in {"bi_kich", "nghich_ly", "dong_ho"}:
        warns.append("hook_kind: nên khai bi_kich, nghich_ly hoặc dong_ho")
    if lines and len(words(lines[0])) > 9:
        warns.append(f"câu 1: {len(words(lines[0]))} từ (> 9)")
    # Xét dấu hỏi sau tối đa 10 từ.
    opening = nfc(" ".join(lines))
    tokens = list(re.finditer(r"[\wÀ-ỹ]+", opening))
    end = tokens[10].start() if len(tokens) > 10 else len(opening)
    window = opening[:end].lower()
    question = "?" in window or any(re.search(rf"(?<!\w){re.escape(mark)}(?!\w)", window) for mark in QUESTION_WORDS)
    if not question:
        warns.append("câu hỏi 3 giây: thiếu câu hỏi hoặc từ hỏi trong 10 từ đầu")
    scenes = spec.get("scenes") or []
    scene = scenes[0] if scenes and isinstance(scenes[0], dict) else {}
    ty = scene.get("type", "")
    if ty in {"logo", "kicker"} or not (ty in HOOK_VISUAL_TYPES or any(scene.get(k) for k in HOOK_VISUAL_KEYS)):
        bad.append("cảnh mở: cần hình, không dùng logo/kicker hoặc chữ trần")
    if len(title) > 60:
        bad.append(f"tiêu đề: {len(title)} ký tự (> 60)")
    if _abstract_question(title):
        warns.append("tiêu đề kết thúc bằng câu hỏi trừu tượng, không có số hay tên riêng")
    return errors, warns


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from factory.console import utf8_console
    utf8_console()
    rc = 0
    for slug in sys.argv[1:]:
        sp = json.loads((SPECS / f"{slug}.json").read_text(encoding="utf-8"))
        e, w = lint(slug, sp)
        print(f"{slug}: {len(e)} lỗi, {len(w)} cảnh báo")
        for x in e: print("  ERR ", x)
        for x in w: print("  warn", x)
        rc |= bool(e)
    sys.exit(rc)

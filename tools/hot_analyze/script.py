"""Lời văn: lấy bản lời (phụ đề người làm > faster-whisper > phụ đề tự động gốc vi) rồi đo nhịp, câu, cách xưng hô,
kiểu móc mở đầu, lời hứa, kêu gọi, liệt kê, lặp. Trích nguyên văn tối đa theo QuoteBudget (tổng <= 300 ký tự/video)."""
from __future__ import annotations

import html
import os
import re
import statistics
import subprocess
import unicodedata
from pathlib import Path

from .common import Metrics, QuoteBudget, optional_import

_TS = r"(\d{1,2}:)?\d{2}:\d{2}[.,]\d{3}"
_CUE = re.compile(rf"^\s*({_TS})\s*-->\s*({_TS})")
_TAG_TIME = re.compile(r"<(\d{1,2}:\d{2}:\d{2}\.\d{3}|\d{2}:\d{2}\.\d{3})>")
_ANY_TAG = re.compile(r"<[^>]+>")
SENT_END = re.compile(r"(?<=[.!?…])\s+|(?<=[.!?…])$")


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "")


def ts_to_s(ts: str) -> float:
    ts = ts.replace(",", ".")
    parts = ts.split(":")
    sec = float(parts[-1])
    if len(parts) >= 2:
        sec += int(parts[-2]) * 60
    if len(parts) == 3:
        sec += int(parts[0]) * 3600
    return sec


# ---------------- phụ đề VTT ----------------
def parse_vtt(text: str) -> tuple[list[dict], bool]:
    """(segments [{start,end,text,words?:[(t,w)]}], có_mốc_từng_chữ). Xử lý kiểu cuộn của phụ đề tự động YouTube:
    dòng có thẻ <hh:mm:ss.mmm> là chữ MỚI (lấy mốc thật); cue lặp lại dòng cũ bị bỏ."""
    text = nfc(text).replace("\r\n", "\n")
    cues = []
    cur = None
    for ln in text.split("\n"):
        m = _CUE.match(ln)
        if m:
            cur = {"start": ts_to_s(m[1]), "end": ts_to_s(m[3]), "lines": []}
            cues.append(cur)
            continue
        if cur is None:
            continue
        if ln.strip() == "":
            cur = None if cur["lines"] else cur
            continue
        cur["lines"].append(ln)
    word_mode = any(_TAG_TIME.search(ln) for c in cues for ln in c["lines"])
    segs: list[dict] = []
    if word_mode:
        for c in cues:
            for ln in c["lines"]:
                if not _TAG_TIME.search(ln):
                    continue
                words = []
                head, *rest = re.split(r"(<\d{1,2}:\d{2}:\d{2}\.\d{3}>|<\d{2}:\d{2}\.\d{3}>)", ln)
                t = c["start"]
                for w in html.unescape(_ANY_TAG.sub("", head)).split():
                    words.append((t, w))
                for i in range(0, len(rest) - 1, 2):
                    t = ts_to_s(rest[i].strip("<>"))
                    for w in html.unescape(_ANY_TAG.sub("", rest[i + 1])).split():
                        words.append((t, w))
                if words:
                    segs.append({"start": words[0][0], "end": c["end"], "text": " ".join(w for _, w in words),
                                 "words": words})
    else:
        last = None
        for c in cues:
            txt = " ".join(html.unescape(_ANY_TAG.sub("", ln)).strip() for ln in c["lines"]).strip()
            txt = re.sub(r"\s+", " ", txt)
            if not txt or txt == last:
                continue
            last = txt
            segs.append({"start": c["start"], "end": c["end"], "text": txt})
    return segs, word_mode


# ---------------- whisper ----------------
_MODEL = {}


def whisper_available() -> bool:
    return optional_import("faster_whisper") is not None


def load_pcm16k(path: str):
    """Giải mã bằng ffmpeg ra float32 16 kHz mono rồi đưa mảng cho faster-whisper.

    Không để faster-whisper tự giải mã qua PyAV: PyAV 19 bỏ tham số `metadata_errors` mà faster-whisper 1.2.0
    vẫn truyền, nên cả lượt 14/12 mất hết bản lời ("open() got an unexpected keyword argument")."""
    np = optional_import("numpy")
    if np is None:
        raise RuntimeError("thiếu numpy")
    p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vn", "-f", "s16le", "-ac", "1",
                        "-ar", "16000", "-"], capture_output=True, timeout=600)
    if p.returncode != 0:
        raise RuntimeError("ffmpeg giải mã lỗi: " + p.stderr.decode("utf-8", "replace")[-200:])
    return np.frombuffer(p.stdout, dtype="<i2").astype(np.float32) / 32768.0


def transcribe(wav: str) -> list[dict]:
    """faster-whisper small int8 CPU, tiếng Việt, VAD bật, beam 1 (nhẹ cho máy 2 lõi)."""
    fw = optional_import("faster_whisper")
    if fw is None:
        raise RuntimeError("thiếu faster-whisper")
    name = os.environ.get("HOT_ANALYZE_WHISPER_MODEL", "small")
    root = os.environ.get("HOT_ANALYZE_WHISPER_DIR", str(Path.home() / ".cache" / "hot_analyze" / "whisper"))
    if name not in _MODEL:
        _MODEL[name] = fw.WhisperModel(name, device="cpu", compute_type="int8",
                                       cpu_threads=int(os.environ.get("HOT_ANALYZE_THREADS", "2")), download_root=root)
    segs, _ = _MODEL[name].transcribe(load_pcm16k(wav), language="vi", beam_size=1, vad_filter=True,
                                      condition_on_previous_text=False)
    return [{"start": float(s.start), "end": float(s.end), "text": nfc(s.text.strip())} for s in segs if s.text.strip()]


# ---------------- hàm thuần trên bản lời ----------------
def clip_window(segs: list[dict], window_s: float | None) -> list[dict]:
    return [s for s in segs if window_s is None or s["start"] < window_s]


def timed_words(segs: list[dict]) -> tuple[list[tuple[float, str]], bool]:
    """[(mốc, chữ)], mốc_thật. Không có mốc từng chữ -> chia đều thời lượng câu (ước lượng)."""
    out = []
    exact = True
    for s in segs:
        if s.get("words"):
            out += [(t, w) for t, w in s["words"]]
            continue
        exact = False
        ws = s["text"].split()
        if not ws:
            continue
        step = max(0.0, s["end"] - s["start"]) / len(ws)
        out += [(s["start"] + i * step, w) for i, w in enumerate(ws)]
    return out, exact


def tokens(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", nfc(text).casefold())


def is_punctuated(text: str) -> bool:
    n = len(tokens(text))
    return n > 0 and len(re.findall(r"[.!?…]", text)) >= max(1, n / 40)


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?…])\s+", text.strip()) if tokens(s)]


QUESTION_HEUR = re.compile(r"(?<!\w)(tại sao|vì sao|sao lại|có phải|là gì|bao giờ|bao nhiêu|như thế nào|thế nào|ra sao|"
                           r"làm sao|có biết|có nên|liệu có|phải không|đúng không|không nhỉ)(?!\w)")
NUMBER_PHRASE = re.compile(r"(?<!\w)(hai|ba|bốn|năm|sáu|bảy|tám|chín|mười)\s+(con giáp|điều|cách|lý do|dấu hiệu|tuổi|"
                           r"loại|bước|việc|thứ|người|ngày|món|câu|bài học|sai lầm)(?!\w)")
CONFLICT = re.compile(r"(?<!\w)(nhưng|thật ra|sự thật|không ngờ|ai ngờ|hóa ra|hoá ra|bí mật|sai lầm|đừng|cấm|ngược lại|"
                      r"tưởng|nghịch lý|vậy mà|thế nhưng|ít ai biết|không ai biết)(?!\w)")
ADDRESS = re.compile(r"(?<!\w)(bạn|các bạn|quý vị|bà con|anh chị|cô chú|nếu bạn)(?!\w)")
STORY = re.compile(r"(?<!\w)(ngày xưa|thuở|có một|hôm ấy|hôm đó|vào một|chuyện kể|vào năm|năm ấy|năm đó|câu chuyện|"
                   r"đêm ấy|đêm đó|sáng hôm|một ngày)(?!\w)")
PROMISE = re.compile(r"(?<!\w)(sẽ\s+(?:\w+\s+){0,6}?(?:biết|hiểu|thấy|xem|rõ|khám phá|tìm ra)|câu trả lời|cuối video|"
                     r"phần cuối|lát nữa|ở phần sau|chờ đến|xem đến hết|xem hết|bật mí)(?!\w)")
CTA = {
    "subscribe": re.compile(r"(?<!\w)(đăng ký|đăng kí|subscribe|sub kênh)(?!\w)"),
    "like": re.compile(r"(?<!\w)(like|bấm thích|nhấn thích|thả tim)(?!\w)"),
    "bell": re.compile(r"(?<!\w)(chuông|bấm chuông|nhấn chuông)(?!\w)"),
    "share": re.compile(r"(?<!\w)(chia sẻ|share)(?!\w)"),
    "comment": re.compile(r"(?<!\w)(bình luận|comment|để lại ý kiến|viết xuống)(?!\w)"),
}
LIST_MARK = re.compile(r"(?<!\w)(thứ nhất|thứ hai|thứ ba|thứ tư|thứ năm|điều thứ|số một|số 1|số hai|số 2|số ba|số 3|"
                       r"đầu tiên|tiếp theo|cuối cùng|thứ \d+|top \d+)(?!\w)")


def hook_types(text: str) -> list[str]:
    t = nfc(text).casefold()
    out = []
    if "?" in t or QUESTION_HEUR.search(t):
        out.append("question")
    if re.search(r"\d", t) or NUMBER_PHRASE.search(t):
        out.append("number")
    if CONFLICT.search(t):
        out.append("conflict_paradox")
    if ADDRESS.search(t):
        out.append("direct_address")
    if STORY.search(t):
        out.append("story_scene")
    return out


def address_counts(text: str) -> dict:
    t = nfc(text).casefold()
    cac_ban = len(re.findall(r"(?<!\w)các bạn(?!\w)", t))
    ban_all = len(re.findall(r"(?<!\w)bạn(?!\w)", t))
    return {"ban": ban_all - cac_ban, "cac_ban": cac_ban, "quy_vi": len(re.findall(r"(?<!\w)quý vị(?!\w)", t)),
            "other_group": len(re.findall(r"(?<!\w)(bà con|anh chị|cô chú)(?!\w)", t))}


def repeat_trigram_share(toks: list[str]) -> float | None:
    """Tỉ lệ lần xuất hiện của bộ ba chữ liền nhau thuộc bộ ba có lặp lại (>= 2 lần). 0 = không lặp."""
    if len(toks) < 6:
        return None
    tri = [tuple(toks[i:i + 3]) for i in range(len(toks) - 2)]
    cnt: dict = {}
    for t in tri:
        cnt[t] = cnt.get(t, 0) + 1
    return sum(c for c in cnt.values() if c >= 2) / len(tri)


def first_match_time(segs: list[dict], rx: re.Pattern, until: float | None = None):
    for s in segs:
        if until is not None and s["start"] >= until:
            break
        m = rx.search(nfc(s["text"]).casefold())
        if m:
            return s["start"], m.group(0)
    return None, None


def analyze(segs: list[dict] | None, source: str | None, window_s: float | None, budget: QuoteBudget | None = None,
            word_times_exact: bool | None = None, null_reason: str | None = None) -> dict:
    """segs = bản lời đã có mốc; source = 'manual_subs'|'whisper'|'auto_subs'; window_s = độ dài đoạn phân tích."""
    m = Metrics("script")
    budget = budget or QuoteBudget()
    keys = ["source", "words", "wpm", "words_per_s_speech", "first_word_s", "words_per_s_3s", "sentences",
            "sentence_len_mean", "sentence_len_median", "short_sentence_share", "questions_per_min", "ban_per_min",
            "cac_ban_per_min", "quy_vi_per_min", "other_group_per_min", "first15_quote", "hook_types", "promise_90s",
            "promise_t", "promise_quote", "cta_counts", "cta_first_t", "list_markers", "repeat_trigram_share"]
    if not segs:
        m.null_many(keys, null_reason or "không có bản lời (không phụ đề, không whisper, hoặc video không lời)")
        return m.to_dict()
    segs = clip_window(segs, window_s)
    if not segs:
        m.null_many(keys, "không có lời trong đoạn phân tích")
        return m.to_dict()
    full = " ".join(s["text"] for s in segs)
    toks = tokens(full)
    minutes = window_s / 60 if window_s else None
    NO_DUR = "không biết độ dài video (thiếu duration và media) — không tính theo phút"
    m.set("source", source, "manual_subs > whisper(small,int8) > auto_subs (vi-orig)")
    m.set("window_s", round(window_s, 2) if window_s else None, "đoạn phân tích: Short cả video, Long 300 s đầu", NO_DUR)
    m.set("words", len(toks), "số chữ (âm tiết tiếng Việt) trong đoạn")
    m.set("wpm", len(toks) / minutes if minutes else None, "chữ / phút trên cả đoạn (tính cả quãng không lời)", NO_DUR)
    speech = sum(max(0.0, s["end"] - s["start"]) for s in segs)
    m.set("words_per_s_speech", len(toks) / speech if speech > 0 else None, "chữ / giây trong các đoạn có lời",
          "đoạn lời không có độ dài")
    tw, exact = timed_words(segs)
    if word_times_exact is not None:
        exact = exact and word_times_exact
    tmeth = "mốc từng chữ thật" if exact else "mốc chia đều trong câu (ước lượng)"
    if tw:
        t0 = tw[0][0]
        m.set("first_word_s", t0, "mốc chữ đầu tiên của bản lời (" + tmeth + ")")
        m.set("words_per_s_3s", sum(1 for t, _ in tw if t0 <= t < t0 + 3) / 3.0,
              "số chữ trong 3 s kể từ chữ đầu / 3 (cùng định nghĩa short_opening_measure; " + tmeth + ")")
    else:
        m.null_many(["first_word_s", "words_per_s_3s"], "bản lời rỗng")
    if is_punctuated(full):
        sents = split_sentences(full)
        lens = [len(tokens(s)) for s in sents]
        m.set("sentences", len(sents), "tách câu theo . ! ? …")
        m.set("sentence_len_mean", statistics.mean(lens), "chữ / câu")
        m.set("sentence_len_median", statistics.median(lens), "chữ / câu")
        m.set("short_sentence_share", sum(1 for n in lens if n <= 6) / len(lens), "câu <= 6 chữ / tổng câu")
        q = sum(1 for s in sents if s.endswith("?"))
        m.set("questions_per_min", q / minutes if minutes else None, "câu kết thúc bằng ? / phút", NO_DUR)
    else:
        m.null_many(["sentences", "sentence_len_mean", "sentence_len_median", "short_sentence_share"],
                    "bản lời không có dấu câu (phụ đề tự động) — không tách câu được")
        q = sum(1 for s in segs if QUESTION_HEUR.search(nfc(s["text"]).casefold()))
        m.set("questions_per_min", q / minutes if minutes else None,
              "dòng phụ đề có từ để hỏi (tại sao, là gì, có phải...) / phút — heuristic vì không có dấu ?", NO_DUR)
    ac = address_counts(full)
    for k in ("ban", "cac_ban", "quy_vi", "other_group"):
        m.set(f"{k}_per_min", ac[k] / minutes if minutes else None,
              {"ban": "'bạn' (không tính 'các bạn') / phút", "cac_ban": "'các bạn' / phút", "quy_vi": "'quý vị' / phút",
               "other_group": "'bà con|anh chị|cô chú' / phút"}[k], NO_DUR)
    first15 = " ".join(s["text"] for s in segs if s["start"] < 15.0)
    sents15 = split_sentences(first15) if is_punctuated(first15) else [first15]
    m.set("first15_quote", budget.take(" ".join(sents15[:2]), 150),
          "nguyên văn <= 2 câu đầu trong 15 s đầu, <= 150 ký tự", "15 s đầu không có lời hoặc hết ngân sách trích dẫn")
    m.set("hook_types", hook_types(first15) if first15.strip() else [],
          "heuristic từ khoá trên lời 15 s đầu: question/number/conflict_paradox/direct_address/story_scene")
    pt, pq = first_match_time(segs, PROMISE, until=90.0)
    m.set("promise_90s", pt is not None, "cụm hứa hẹn ('sẽ … biết/hiểu/thấy', 'câu trả lời', 'cuối video'...) trong 90 s đầu")
    m.set("promise_t", pt, "giây của câu chứa lời hứa đầu tiên", "không có lời hứa trong 90 s đầu")
    m.set("promise_quote", budget.take(pq, 60) if pq else None, "cụm khớp, <= 60 ký tự", "không có lời hứa")
    counts, firsts = {}, {}
    for name, rx in CTA.items():
        n = sum(len(rx.findall(nfc(s["text"]).casefold())) for s in segs)
        counts[name] = n
        firsts[name] = first_match_time(segs, rx)[0]
    m.set("cta_counts", counts, "số lần nhắc đăng ký/like/chuông/chia sẻ/bình luận trong đoạn phân tích")
    m.set("cta_first_t", firsts, "giây lần nhắc đầu tiên mỗi loại (null = không nhắc)")
    m.set("list_markers", len(LIST_MARK.findall(full.casefold())), "số dấu liệt kê (thứ nhất, số 1, đầu tiên, tiếp theo...)")
    m.set("repeat_trigram_share", repeat_trigram_share(toks), "lần xuất hiện của bộ-3-chữ lặp >= 2 lần / tổng bộ-3",
          "quá ít chữ")
    return m.to_dict()

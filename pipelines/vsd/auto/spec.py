"""Bản lời đã đạt -> spec studio VSD + đóng gói SEO. Cùng hình dạng spec với pipelines/vsd/tools/build_gt*_specs.py
(device hook_slam/pan_tour/stamp/time_spine/quote/count_ring/split/source_card/close; mốc thời gian dạng [câu, tỉ lệ]).

Kiểm hình dạng + lint lời (`draft_lint`) chạy trước lượt soát agy; lỗi ở đây được gộp vào lượt viết lại (tối đa VSD_MAX_REWRITES).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

from . import rotation, rules
from .config import ROOT

LANE = {"su": "vsd_su", "dia": "vsd_dia", "van": "vsd_van"}
KICK = {"su": "SỬ", "dia": "ĐỊA", "van": "VĂN"}
# Xoay khuôn giữa các bài (16/12): trước đây mọi bài chỉ 2 bộ cố định (son-mai+Mystic Force / dossier+Asian Drums) ->
# 5 Short/ngày cùng nhạc, cùng màu; chính sách Spam của YouTube nêu đích danh "cùng nhạc nền trên nhiều video".
THEMES = {True: ("son-mai", "archive"), False: ("dossier", "blueprint")}    # theo hook_card; đều đã dựng VSD dọc
LOOK_WINDOW = 6          # theme + nhạc: chọn cái ít dùng nhất trong 6 bài VSD gần nhất
OPEN_WINDOW = 3          # cảnh mở: không trùng y hệt 3 bài gần nhất
RECENT_STATES = ("ready", "rendering", "rendered", "uploading", "uploaded")
AI_NOTE = "Một số hình là phỏng dựng bằng AI ({}), không phải hiện vật hay cảnh thật."
LANE_TAGS = {"su": "#lichsuvietnam", "dia": "#dialyvietnam", "van": "#vanhocvietnam"}
FRAMING = {"image": "full-bleed", "stamp": "edge-band", "year": "world-camera", "quote": "center-hero",
           "number": "center-hero", "split": "stacked-split", "source": "card-on-field", "close": "edge-band"}
DEVICE = {"image": "pan_tour", "stamp": "stamp", "year": "time_spine", "quote": "quote", "number": "count_ring",
          "split": "split", "source": "source_card"}
LIMITS = rules.VISUAL_LIMITS       # cùng một dict: trần nằm ở rules.py (prompt viết lời đọc cùng chỗ)


def _words(s: str) -> int:
    return len(re.findall(r"[\wÀ-ỹ]+", (s or "").replace("**", "")))


def _ad():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import seo_check
    return seo_check


def variety_warnings(devs: list[str], hook_card: bool) -> list[str]:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import studio
    return studio.variety([{"device": d} for d in devs], "vsd", False, no_card=not hook_card)


def needs_card(draft: dict, hook_card: bool) -> bool:
    """Bài mở không thẻ (cảnh 0 = ảnh lướt) mà câu 2 cũng là ảnh thì hai cú máy quay liền nhau, không biến thể nào gỡ được
    (van_haithuonglanong_1782 trượt 6 bản). Mở bằng thẻ chữ hook_words có sẵn trong bản lời, khỏi viết lại."""
    lines = draft.get("lines") or []
    v = lines[1].get("visual") if len(lines) > 1 and isinstance(lines[1], dict) else None
    return hook_card or (isinstance(v, dict) and v.get("kind") == "image")


_MAP = re.compile(r"\b(?:bản đồ|sơ đồ|lược đồ|địa đồ|hoạ đồ|họa đồ|mặt bằng|maps?|diagram|plan)\b", re.I)


def note_fits(item: dict, img: dict, commons_search: bool = True) -> bool:
    """Giữ được chú thích ảnh không. Lượt soát lời đối chiếu chú thích với mô tả của key, tức với nguồn đầu tiên của đề; ảnh lấy từ
    nguồn kế thì chú thích chưa ai soát. Bản đồ/sơ đồ: vòng khoanh ở toạ độ cố định, không trỏ đúng chỗ mang tên;
    xét cả tên file thật tải về (ảnh tìm theo commons_query có thể ra bản đồ). commons_search=False: máy tắt tìm Commons."""
    first = next((s for k, s in (("library_tag", "library"), ("commons", "commons"), ("commons_query", "commons_search"),
                                 ("draw", "ai")) if item.get(k) and (commons_search or k != "commons_query")), None)
    words = [str(item.get(k) or "") for k in ("what", "commons", "commons_query", "draw")] + [str(img.get("file") or "")]
    return img.get("source") == first and not _MAP.search(" ".join(words).replace("_", " "))


def draft_lint(draft: dict, topic: dict, hook_card: bool = True) -> list[str]:
    """Hình dạng + lint lời + đóng gói. Dùng lint sẵn có: audio_script_rules (phẩy cuối câu, rò markup) và
    seo_check.ad_lint (cổng quảng cáo của uploader). [] = đạt."""
    out: list[str] = []
    lines = draft.get("lines")
    if not isinstance(lines, list) or not rules.LINES_MIN <= len(lines) <= rules.LINES_MAX:
        return [f"lines: cần {rules.LINES_MIN}–{rules.LINES_MAX} câu"]
    if any(not isinstance(ln, dict) or not isinstance(ln.get("text"), str) or not ln["text"].strip() for ln in lines):
        return ["lines: mỗi câu cần text"]
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from audio_script_rules import comma_ending, markup_leaks
    texts = [ln["text"] for ln in lines]
    for i, t in enumerate(texts):
        if comma_ending(t.replace("**", "")):
            out.append(f"câu {i + 1}: kết bằng dấu phẩy")
        if _words(t) > rules.WORDS_MAX:
            out.append(f"câu {i + 1}: {_words(t)} từ (> {rules.WORDS_MAX}, TTS đọc hụt hơi)")
        if t.count("**") % 2:
            out.append(f"câu {i + 1}: dấu ** lẻ")
    for i, _ in markup_leaks(texts):
        out.append(f"câu {i}: lọt URL/JSON/ngoặc nhọn vào lời đọc")
    if _words(texts[0]) > rules.FIRST_WORDS_MAX:
        out.append(f"câu 1: {_words(texts[0])} từ (> {rules.FIRST_WORDS_MAX}): câu mở phải gọn")
    keys = {v["key"] for v in topic["visuals"]["items"]}
    kinds = []
    for i, ln in enumerate(lines[:-1]):
        v = ln.get("visual") if isinstance(ln.get("visual"), dict) else {}
        k = v.get("kind")
        kinds.append(k)
        if i == 0:
            continue                                    # câu đầu: khung 0 là hình hook của đề
        if k not in FRAMING or k == "close":
            out.append(f"câu {i + 1}: visual.kind không hợp lệ")
            continue
        if k == "image" and v.get("key") not in keys:
            out.append(f"câu {i + 1}: visual image key '{v.get('key')}' không có trong HÌNH CÓ SẴN")
        if k == "stamp" and not (v.get("big") and v.get("text")):
            out.append(f"câu {i + 1}: stamp cần big + text")
        if k == "year":
            items = v.get("items") or []
            lo, hi = rules.YEAR_ITEMS
            if not isinstance(items, list) or not lo <= len(items) <= hi or any(
                    not isinstance(it, dict) or not str(it.get("yr", "")).strip() for it in items):
                out.append(f"câu {i + 1}: year cần {lo}–{hi} mốc có yr")
        if k == "quote" and not (v.get("text") and v.get("source")):
            out.append(f"câu {i + 1}: quote cần text + source")
        if k == "number" and not isinstance(v.get("value"), int):
            out.append(f"câu {i + 1}: number cần value nguyên")
        if k == "split" and not all(v.get(x) for x in ("a_lab", "a_val", "b_lab", "b_val")):
            out.append(f"câu {i + 1}: split cần a_lab, a_val, b_lab, b_val")
        if k == "source" and not (v.get("source") and v.get("snippet")):
            out.append(f"câu {i + 1}: source cần source + snippet")
        for f, n in LIMITS.items():
            fv = v.get("text") if (f == "quote" and k == "quote") else v.get(f)
            if f == "text" and k == "quote":
                continue
            if isinstance(fv, str) and len(fv.replace("**", "")) > n:
                out.append(f"câu {i + 1}: visual.{f} dài {len(fv)} ký tự (> {n})")
        for it in (v.get("items") or []) if k == "year" and isinstance(v.get("items"), list) else []:
            if not isinstance(it, dict) or len(str(it.get("label", ""))) > LIMITS["label"]:
                out.append(f"câu {i + 1}: nhãn mốc năm quá {LIMITS['label']} ký tự")
    body = kinds[1:]
    if sum(1 for k in body if k == "image") < rules.MIN_IMAGE_LINES:
        out.append(f"cần ít nhất {rules.MIN_IMAGE_LINES} câu dùng visual image")
    if body.count("number") > rules.MAX_NUMBER:
        out.append(f"tối đa {rules.MAX_NUMBER} visual number (một cơ chế tròn mỗi video)")
    for i in range(1, len(body)):
        a = lines[i].get("visual") or {}
        b = lines[i + 1].get("visual") or {}
        if body[i] == body[i - 1] and body[i] != "image":
            out.append(f"câu {i + 1}->{i + 2}: hai cảnh liền cùng kiểu {body[i]}")
        if body[i] == body[i - 1] == "image" and a.get("key") == b.get("key"):
            out.append(f"câu {i + 1}->{i + 2}: lặp cùng một hình liền nhau")
    if all(k in DEVICE for k in body):
        # Luật đa dạng của CHÍNH studio (>= 3 khung, khung/trục liền kề, <= 1 cơ chế tròn) trên đúng dãy thiết bị sẽ dựng:
        # cảnh 0 theo hook_card của đề, cảnh cuối là close. Khung/trục liền kề mà bộ dựng tự gỡ được (đổi thiết bị chở
        # cùng chữ, `untangle` trong build) thì KHÔNG đẩy về người viết (17/12: stamp -> close đốt 2 đề). Chỉ báo phần
        # còn lại. Bản dựng cuối được kiểm lại sau khi biết ảnh nào có (loop).
        hook_card = needs_card(draft, hook_card)
        devs = ["hook_slam" if hook_card else "pan_tour"] + [DEVICE[k] for k in body] + ["close"]
        scs, _ = rotation.untangle([{"device": d} for d in devs], _lint_alts, no_card=not hook_card,
                                   fixed={0, len(devs) - 1})
        out += [f"đa dạng cảnh (studio): {w} (cảnh N = câu N+1)" for w in rotation.warns(scs, not hook_card)]
    hw = draft.get("hook_words") or []
    h1, h2 = rules.HOOK_WORDS_MAX
    if len(hw) != 2 or len(str(hw[0])) > h1 or len(str(hw[1])) > h2 or not all(str(x).strip() for x in hw):
        out.append(f"hook_words: 2 cụm, ≤ {h1} và ≤ {h2} ký tự")
    if len(str(draft.get("foot", ""))) > rules.FOOT_MAX or not str(draft.get("foot", "")).strip():
        out.append(f"foot: 1–{rules.FOOT_MAX} ký tự")
    ct = str(draft.get("close_text", ""))
    if not ct.strip() or len(ct.replace("**", "")) > rules.CLOSE_MAX or ct.count("**") != 2:
        out.append(f"close_text: ≤ {rules.CLOSE_MAX} ký tự, in đậm đúng 1 cụm")
    # ---- đóng gói SEO (#854): tiêu đề ≤ 60, từ khoá trong 150 ký tự đầu của mô tả
    title, desc = str(draft.get("title", "")).strip(), str(draft.get("description_first_line", "")).strip()
    if not title or len(title) > rules.TITLE_MAX:
        out.append(f"tiêu đề: 1–{rules.TITLE_MAX} ký tự (đang {len(title)})")
    kws = topic["seo_keywords"]
    if not any(rules.has_phrase(desc[:150], k) for k in kws):
        out.append("mô tả: 150 ký tự đầu phải có ít nhất một từ khoá của đề")
    if not any(rules.has_phrase(title, k) for k in kws):
        out.append("tiêu đề: phải chứa nguyên một cụm từ khoá của đề (" + "; ".join(kws) + ")")
    sc = _ad()
    bad = sc.ad_block_reason(sc.ad_lint({"tiêu đề": title, "mô tả": desc, "chữ thumbnail": list(hw)}))
    if bad:
        out.append(f"cổng quảng cáo: {bad}")
    return out


# Thiết bị thay thế mà build CHẮC CHẮN dựng được cho từng thiết bị gốc (tập con của rotation.alternatives +
# _text_cands: source_card luôn có; window từ big của stamp; list_build từ mốc năm / hai vế; pan_tour:frame luôn có).
LINT_ALTS = {"stamp": ("window", "source_card"), "time_spine": ("list_build", "source_card"),
             "split": ("list_build", "source_card"), "count_ring": ("source_card",), "quote": ("source_card",),
             "pan_tour": ("pan_tour:frame",)}


def _lint_alts(i: int, sc: dict) -> list[dict]:
    out = []
    for t in LINT_ALTS.get(sc["device"], ()):
        d, _, v = t.partition(":")
        out.append({"device": d, **({"variant": v} if v else {})})
    return out


# ---------------------------------------------------------------- tự sửa tất định trước lint
# Chỉ cắt ở dấu ngắt cụm (phẩy, chấm giữa, gạch dài, mở ngoặc). Cắt ở dấu cách thì cụt tên riêng theo âm tiết
# ("MỤC BÃI CỌC YÊN" mất "GIANG"), nên không cắt ở đó.
_CLAUSE = re.compile(r"[,·—(]")


def _clip_clause(s: str, n: int) -> str:
    """Bỏ đuôi `s` từ dấu ngắt cụm cuối cùng sao cho còn ≤ n ký tự. Không có dấu như vậy -> trả nguyên `s` (có thể
    vẫn > n: để lint báo, không cắt giữa tên)."""
    s = s.strip()
    if len(s) <= n:
        return s
    cuts = [m.start() for m in _CLAUSE.finditer(s) if 0 < m.start() <= n]
    for c in sorted(cuts, reverse=True):
        out = s[:c].rstrip(" ,·—(-–")
        if out:
            return out
    return s


def _fit(s: str, n: int) -> str:
    """Chữ cho thẻ dựng tự động: nguyên `s` nếu vừa trần, không thì cắt ở dấu ngắt cụm, vẫn quá trần thì "" (bỏ)."""
    out = _clip_clause(s, n)
    return out if len(out) <= n else ""


def autofix(draft: dict) -> list[str]:
    """Sửa tại chỗ những lỗi đo được mà sửa tất định KHÔNG đổi nghĩa và KHÔNG đụng lời đọc (17/12: các đề trượt vì
    luật máy móc). Trả danh sách chỗ đã sửa ([] = không đổi gì). Chỉ:
      - visual.source quá trần -> bỏ đuôi từ dấu ngắt cụm (phẩy, ·, —, mở ngoặc); tên sách bỏ đuôi vẫn là tiền tố tên
        nguồn của đề, luật nguồn ở rules.draft_issues vẫn đối chiếu như cũ. Không có dấu thì để nguyên cho lint báo;
      - nhãn mốc năm / chú thích ảnh (note) quá trần -> bỏ trống (trường tuỳ chọn; cắt chữ có thể đổi nghĩa nên không cắt).
    Không nới luật sự thật nào: bản đã sửa vẫn qua đủ lint + luật kênh + lượt soát."""
    fixes: list[str] = []
    lines = draft.get("lines") if isinstance(draft.get("lines"), list) else []
    for i, ln in enumerate(lines[1:-1], start=1):
        v = ln.get("visual") if isinstance(ln, dict) else None
        if not isinstance(v, dict):
            continue
        cap = LIMITS["source"]
        if isinstance(v.get("source"), str) and len(v["source"].replace("**", "")) > cap \
                and _clip_clause(v["source"], cap) != v["source"].strip():
            new = _clip_clause(v["source"], cap)
            fixes.append(f"câu {i + 1}: visual.source {len(v['source'])} -> {len(new)} ký tự (“{new}”)")
            v["source"] = new
        if isinstance(v.get("note"), str) and len(v["note"].replace("**", "")) > LIMITS["note"]:
            fixes.append(f"câu {i + 1}: bỏ chú thích ảnh dài {len(v['note'])} ký tự (> {LIMITS['note']})")
            v["note"] = ""
        if v.get("kind") == "year" and isinstance(v.get("items"), list):
            for it in v["items"]:
                if isinstance(it, dict) and len(str(it.get("label", ""))) > LIMITS["label"]:
                    fixes.append(f"câu {i + 1}: bỏ nhãn mốc {it.get('yr', '?')} dài {len(str(it['label']))} ký tự"
                                 f" (> {LIMITS['label']})")
                    it["label"] = ""
    return fixes


# ---------------------------------------------------------------- dựng cảnh
def _pan(line, img, note, w=1080, h=1920):
    return {"device": "pan_tour", "line": line, "img": img["path"], "w": img["qa"]["w"], "h": img["qa"]["h"], "label": "",
            "ghost": "", "stops": [{"x": .5, "y": .5, "z": 1.0, "at": [line, 0.0], **({"note": note} if note else {})},
                                   {"x": .5, "y": .45, "z": 1.4, "at": [line, 1.0]}]}


def scene_for(i: int, v: dict, imgs: dict) -> dict:
    k = v["kind"]
    if k == "image":
        return _pan(i, imgs[v["key"]], (v.get("note") or "").upper())
    if k == "stamp":
        return {"device": "stamp", "line": i, "kick": "", "big": v["big"].upper(), "han": "",
                "stamps": [{"text": v["text"].upper(), "at": [i, 0.4], "x": 520, "y": 1080, "rot": -6}], "ghost": ""}
    if k == "year":
        items = v["items"][:2]
        return {"device": "time_spine", "line": i, "kick": "", "ghost": "",
                "items": [{"yr": str(it["yr"]), "label": str(it.get("label", "")), "at": [i, 0.15 + 0.4 * n]}
                          for n, it in enumerate(items)]}
    if k == "quote":
        return {"device": "quote", "line": i, "text": v["text"], "source": v["source"].upper(), "mode": "rise", "ghost": ""}
    if k == "number":
        return {"device": "count_ring", "line": i, "label": (v.get("label") or "").upper(), "value": int(v["value"]),
                "from": 0, "suffix": (v.get("suffix") or "").upper(), "at": [i, 0.3], "note": "", "noteAt": [i, 0.7],
                "ghost": ""}
    if k == "split":
        return {"device": "split", "line": i, "a": {"lab": v["a_lab"].upper(), "val": v["a_val"].upper(), "at": [i, 0.2]},
                "b": {"lab": v["b_lab"].upper(), "val": v["b_val"].upper(), "at": [i, 0.6]}, "ghost": ""}
    if k == "source":
        snip = v["snippet"] if "[[" in v["snippet"] else f"[[{v['snippet']}]]"
        return {"device": "source_card", "line": i, "source": v["source"].upper(), "ref": "", "snippet": snip,
                "hlAt": [i, 0.4], "seal": "", "sealAt": [i, 0.6], "ghost": ""}
    raise ValueError(f"visual kind lạ: {k}")


def hook_card_for(topic_id: str, mode: str) -> bool:
    if mode in ("card", "nocard"):
        return mode == "card"
    return int(hashlib.sha1(topic_id.encode()).hexdigest(), 16) % 2 == 0     # xen kẽ ổn định theo id


def hashtags(topic: dict) -> list[str]:
    tags = []
    for k in topic["seo_keywords"][:3]:
        t = "#" + rules.fold(k).replace(" ", "")
        if 3 < len(t) <= 30 and t not in tags:
            tags.append(t)
    return tags + [LANE_TAGS[topic["lane"]], "#vansudia", "#shorts"]


def _bolds(text: str) -> list[str]:
    return [b.strip() for b in re.findall(r"\*\*(.+?)\*\*", text or "") if b.strip()]


def _clash(a: str, b: str) -> bool:
    """Hai thiết bị liền nhau phạm luật đa dạng của studio (cùng khung, hoặc cùng trục chuyển động không tĩnh)."""
    import studio
    da, db = studio.DEVICES[a], studio.DEVICES[b]
    return da["framing"] == db["framing"] or (da["axis"] == db["axis"] and da["axis"] != "static")


def _text_cands(i: int, line: dict, topic: dict) -> list[dict]:
    """Ứng viên cảnh không ảnh cho câu i (stamp / window / source_card). Chữ trên hình chỉ lấy từ chính câu đọc và chú
    thích ảnh — hai thứ đã qua cổng sự thật + luật kênh — nên không có chữ chưa soát."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    v = line.get("visual") or {}
    bolds = [b.upper() for b in _bolds(line["text"])]
    note = (v.get("note") or "").upper()
    facts = {f["id"]: f for f in topic["facts"]}
    srcs = {s["id"]: s["name"] for s in topic["sources"]}
    ref = next((r for r in line.get("facts") or [] if r in facts), None)
    # Mọi chữ trên thẻ theo trần trong rules.py; quá trần thì bỏ đuôi ở dấu ngắt cụm hoặc bỏ hẳn, không cắt giữa từ.
    first = (srcs.get(facts[ref]["source"]) if ref else None) or topic["sources"][0]["name"]
    src_name = next((x for x in (_fit(nm.upper(), LIMITS["source"]) for nm in [first, *srcs.values()]) if x), "")
    text = line["text"].replace("**", "")
    # Thẻ nguồn trông như lời trích của sách: câu của bên viết chỉ được lên thẻ khi có nguyên văn trong dữ kiện.
    folds = [rules.fold(f["text"]) for f in topic["facts"]]

    def in_facts(t: str) -> bool:
        return bool(rules.fold(t)) and any(rules.fold(t) in ff for ff in folds)
    verbatim = in_facts(text)
    quoted = next((b for b in bolds if len(b) <= LIMITS["snippet"] and in_facts(b)), "")
    if verbatim and len(text) <= LIMITS["snippet"]:
        snip = re.sub(r"\*\*(.+?)\*\*", r"[[\1]]", line["text"])
    elif quoted:
        snip = f"[[{quoted}]]"
    else:
        part = _fit(text, LIMITS["snippet"]) if verbatim else ""
        snip = f"[[{part}]]" if part else ""
    cands = []
    if bolds and len(bolds[0]) <= LIMITS["big"]:
        second = _fit(note, LIMITS["text"]) if note else (_fit(bolds[1], LIMITS["text"]) if len(bolds) > 1 else "")
        cands.append({"device": "stamp", "line": i, "kick": "", "big": bolds[0], "han": "", "ghost": "",
                      "stamps": [{"text": second, "at": [i, 0.4], "x": 520, "y": 1080, "rot": -6}] if second else []})
    if bolds and len(bolds[0]) <= 12:
        cands.append({"device": "window", "line": i, "word": bolds[0], "fill": "solid", "lab": _fit(note, LIMITS["note"]), "sub": "",
                      "subAt": [i, 0.5], "ghost": "", "size": 170 if len(bolds[0]) > 6 else 260})
    cands.append({"device": "source_card", "line": i, "source": src_name, "ref": "", "snippet": snip, "hlAt": [i, 0.4],
                  "seal": "", "sealAt": [i, 0.6], "ghost": ""})
    return cands


def _repair_cands(lines: list[dict], topic: dict, ctx: dict):
    """Ứng viên cho rotation.untangle: cách dựng khác của cùng chữ (rotation.alternatives), rồi cảnh không ảnh từ chính
    câu đọc (_text_cands). Cảnh ảnh chỉ đổi biến thể, không bị thay bằng thẻ chữ."""
    def cands(i: int, sc: dict) -> list[dict]:
        out = rotation.alternatives(sc, ctx)
        if sc["device"] != "pan_tour":
            out += _text_cands(sc.get("line", i), lines[sc.get("line", i)], topic)
        return out
    return cands


def fallback_scene(i: int, line: dict, topic: dict, prev_dev: str | None, next_dev: str | None) -> dict:
    """Cảnh dựng bằng HyperFrames KHÔNG cần ảnh khi mọi nguồn ảnh của câu hỏng (PO 16/12)."""
    cands = _text_cands(i, line, topic)
    for c in cands:
        if not ((prev_dev and _clash(prev_dev, c["device"])) or (next_dev and _clash(c["device"], next_dev))):
            return c
    return cands[0]


# ---------------------------------------------------------------- xoay khuôn giữa các bài
def recent_specs(queue: Path, n: int = LOOK_WINDOW, exclude: str | None = None) -> list[dict]:
    """n spec VSD gần nhất trong queue/{ready..uploaded}/, mới nhất trước (theo mtime; đổi trạng thái là rename nên
    mtime = lúc xếp hàng). Bỏ `exclude` (chính bài đang dựng) và file hỏng."""
    rows = []
    for st in RECENT_STATES:
        d = Path(queue) / st
        if not d.is_dir():
            continue
        for p in d.glob("*.json"):
            if p.name.endswith((".log.json", ".studio.json")) or p.stem == exclude:
                continue
            try:
                sp = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(sp, dict):
                rows.append((p.stat().st_mtime, p.stem, sp))
    rows.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return [{**sp, "id": sp.get("id") or stem} for _, stem, sp in rows[:n]]


def _music():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import hf_music
    return hf_music


def bgm_pool() -> list[str]:
    """Bài nhạc Short VSD có tên gốc để ghi nguồn (hf_music.TITLES); có file trong bgm/ thì chỉ lấy bài có file."""
    hm = _music()
    pool = [f for f in hm.SHORT_POOL["vsd"] if f in hm.TITLES]
    have = [f for f in pool if (ROOT / "bgm" / f).is_file()]
    return have or pool


def _spec_bgm(sp: dict) -> str | None:
    return (sp.get("audio") or {}).get("bgm") or (sp.get("look_rotation") or {}).get("bgm")


def _least_used(options, used: list, rid: str) -> tuple[str, str]:
    """Ít dùng nhất trong `used` (mới nhất trước); hoà thì cái dùng lâu hơn (chưa dùng trước hết), rồi tất định theo id."""
    def key(o):
        age = used.index(o) if o in used else len(used) + 1
        return used.count(o), -age, hashlib.sha1(f"{rid}|{o}".encode()).hexdigest()
    pick = min(options, key=key)
    stat = ", ".join(f"{o}:{used.count(o)}" for o in options)
    return pick, f"ít dùng nhất trong {len(used)} bài gần nhất ({stat})"


def pick_look(rid: str, hook_card: bool, recent: list[dict]) -> dict:
    themes = [sp.get("theme") for sp in recent[:LOOK_WINDOW]]
    bgms = [_spec_bgm(sp) for sp in recent[:LOOK_WINDOW]]
    theme, t_why = _least_used(THEMES[hook_card], themes, rid + "|theme")
    bgm, b_why = _least_used(bgm_pool(), bgms, rid + "|bgm")
    return {"theme": theme, "bgm": bgm, "music": _music().title(bgm), "theme_why": t_why, "bgm_why": b_why,
            "window": [sp.get("id") for sp in recent[:LOOK_WINDOW]]}


def opening_sig(kicker: str, devs: list[str]) -> tuple:
    """Dấu mở bài: nhóm kicker (SỬ/ĐỊA/VĂN, phần trước ' · ') + thứ tự 3 thiết bị đầu."""
    return (str(kicker or "").split(" · ")[0], *devs[:3])


def _dedupe_opening(scenes: list[dict], lines: list[dict], topic: dict, kicker: str, hook_card: bool,
                    recent: list[dict]) -> dict:
    """Mở bài trùng y hệt một trong OPEN_WINDOW bài gần nhất -> đổi cảnh 1 sang cảnh không ảnh hợp lệ khác (không
    va khung/trục với cảnh 0 và 2, giữ luật variety_warnings của studio). Sửa `scenes` tại chỗ."""
    seen = {opening_sig(sp.get("kicker", ""), [sc.get("device") for sc in sp.get("scenes") or []])
            for sp in recent[:OPEN_WINDOW]}
    devs = [sc["device"] for sc in scenes]
    sig = opening_sig(kicker, devs)
    if sig not in seen:
        return {"sig": list(sig), "swapped": False, "why": f"khác {len(seen)} mở bài gần nhất"}
    for c in _text_cands(1, lines[1], topic):
        nd = devs[:1] + [c["device"]] + devs[2:]
        if c["device"] == devs[1] or opening_sig(kicker, nd) in seen:
            continue
        if _clash(devs[0], c["device"]) or (len(devs) > 2 and _clash(c["device"], devs[2])):
            continue
        if variety_warnings(nd, hook_card):
            continue
        scenes[1] = c
        return {"sig": list(opening_sig(kicker, nd)), "swapped": True,
                "why": f"mở bài trùng bài gần nhất ({'/'.join(sig[1:])}): cảnh 1 {devs[1]} -> {c['device']}"}
    return {"sig": list(sig), "swapped": False, "why": "mở bài trùng bài gần nhất nhưng không có ứng viên cảnh 1 hợp lệ"}


def build(queue_id: str, topic: dict, draft: dict, imgs: dict, hook_card: bool, out: str,
          recent: list[dict] | None = None, cach_ke: dict | None = None, commons_search: bool = True) -> dict:
    """imgs: key -> kết quả Resolver.get ('__hook__' = khung 0). Key thiếu trong imgs = không nguồn ảnh nào đạt:
    câu đó dựng bằng `fallback_scene`; khung 0 thiếu ảnh thì thẻ mở hook_slam chỉ có chữ. Chỉ ghi công/nhãn AI cho
    ảnh THẬT SỰ có trong spec. recent: spec VSD gần nhất (`recent_specs`, mới nhất trước) để xoay theme/nhạc/mở bài."""
    recent = recent or []
    lines = draft["lines"]
    n = len(lines)
    hook_img = imgs.get("__hook__")
    if hook_img is None or str(hook_img.get("source", "")).startswith(("texture", "reuse:")):
        # Không có ảnh mở riêng (nền giấy trống / ảnh mượn của câu khác lệch câu 1): luôn mở bằng thẻ chữ hook_words.
        hook_card = True
    hook_card = needs_card(draft, hook_card)
    look = pick_look(queue_id, hook_card, recent)
    hw = [str(x).upper() for x in draft["hook_words"]]
    kicker = f"{KICK[topic['lane']]} · NĂM {topic['era_year']}" if topic["era_year"] > 0 else \
        f"{KICK[topic['lane']]} · {-topic['era_year']} TCN"
    if hook_card:
        s0 = {"device": "hook_slam", "line": 0, "kick": "", "groups": [{"text": hw[0]}, {"text": hw[1], "big": True,
              "at": [0, 0.35]}], "markAt": [0, 0.35], "allAtStart": True, "ghost": ""}
        if hook_img:
            s0.update(img=hook_img["path"], imgPos="50% 45%")
    else:
        s0 = _pan(0, hook_img, "")
    body = []
    items = {v["key"]: v for v in topic["visuals"]["items"]}
    for i in range(1, n - 1):
        v = lines[i]["visual"]
        if v["kind"] == "image" and v.get("key") in imgs and not note_fits(items[v["key"]], imgs[v["key"]], commons_search):
            v = {**v, "note": ""}
        body.append(None if v["kind"] == "image" and v.get("key") not in imgs else scene_for(i, v, imgs))
    devs = [s0["device"]] + [b["device"] if b else None for b in body] + ["close"]
    fell = [j + 1 for j, b in enumerate(body) if b is None]
    for j, b in enumerate(body):
        if b is None:
            body[j] = fallback_scene(j + 1, lines[j + 1], topic, devs[j], devs[j + 2])
            devs[j + 1] = body[j]["device"]
    scenes = [s0] + body + [{"device": "close", "line": n - 1, "q": draft["close_text"], "markSpan": 2, "ghost": "",
                             "fade": True, "lh": 1.55}]
    # hook_poster (cần năm) chỉ chừa dải ảnh 270 px: khung 0 có ảnh thật thì không đổi sang kiểu ấy.
    photo = hook_img and not hook_img.get("ai") and hook_img.get("source") != "texture"
    yr = str(topic["era_year"]) if topic.get("era_year", 0) > 0 and not photo else ""
    # Gỡ khung/trục trùng liền kề (kể cả cảnh ngay trước close cố định): đổi cảnh sang thiết bị khác chở cùng chữ.
    repair = _repair_cands(lines, topic, {"year": yr})
    fixed = {0, len(scenes) - 1}
    scenes, untangled = rotation.untangle(scenes, repair, no_card=not hook_card, fixed=fixed)
    # Xoay kho thiết bị (ít dùng nhất trong 6 bài) + cổng trùng dãy cảnh (> 60% thì xếp lại), ưu tiên theo cách kể.
    ck = cach_ke or rotation.pick_cach_ke(queue_id, recent)
    lk2 = rotation.pick_look(queue_id, recent)              # bộ SFX, kiểu máy quay ảnh, bộ chuyển cảnh (ít dùng nhất)
    full = {"theme": look["theme"], "bgm": look["bgm"], **{k: lk2[k] for k in rotation.LOOK_KEYS[2:]}}
    scenes, dev_rec = rotation.gate(scenes, queue_id, recent, ck.get("prefer"), {"year": yr}, no_card=not hook_card,
                                    look=full)
    opening = _dedupe_opening(scenes, lines, topic, kicker, hook_card, recent)
    scenes, late = rotation.untangle(scenes, repair, no_card=not hook_card, fixed=fixed)   # chốt chặn sau xoay
    dev_rec["untangled"] = untangled + late
    if opening["swapped"] or late:
        dev_rec["seq"] = rotation.seq({"scenes": scenes})
        dev_rec["scene_sim_max"] = rotation.max_sim(dev_rec["seq"], recent)[0]
        dev_rec["sim_max"], dev_rec["sim_with"] = rotation.max_sim(rotation.full_seq({"scenes": scenes}, full), recent)
        dev_rec["ok"] = dev_rec["sim_max"] <= rotation.SIM_MAX
    scenes, cues = rotation.apply_look(scenes, [{"at": [0, 0.35], "sfx": "drum", "gain": .8}], lk2)
    used = {"__hook__"} if hook_img else set()
    used |= {lines[sc["line"]]["visual"].get("key") for sc in scenes[1:-1] if sc["device"] == "pan_tour"}
    imgs = {k: v for k, v in imgs.items() if k in used}
    ai_used = [k for k, v in imgs.items() if v.get("ai")]
    ai_what = ", ".join(topic["visuals"]["hook"]["what"] if k == "__hook__" else
                        next(v["what"] for v in topic["visuals"]["items"] if v["key"] == k) for k in ai_used)
    sources = ["Nguồn: " + "; ".join(f"{s['name']} ({s['where']})" for s in topic["sources"]) + "."]
    if ai_used:
        sources.append(AI_NOTE.format(ai_what[:200]))
    credits = list(dict.fromkeys(v["credit"].replace("\n", " ") for v in imgs.values() if v.get("credit")))
    sources += [f"Ảnh: {c}" for c in credits]
    # audio.bgm = bài đã XOAY (không còn ghim cố định): chọn ở đây để dòng ghi nguồn khớp đúng bài studio trộn.
    sources.append(f"Nhạc: {look['music']} — Kevin MacLeod (incompetech.com), CC BY 4.0.")
    spec = {"channel": "vsd", "tts": True, "tts_engine": "vieneu-3.9.1-fp32", "tail": 0.8, "loop": True, "capGroup": 3,
            "audio": {"pool": "vsd", "bgm": look["bgm"], "cues": cues},
            "out": out, "id": queue_id, "lane": LANE[topic["lane"]], "theme": look["theme"], "kicker": kicker,
            "foot": draft["foot"], "cine": "v3", "ai_realistic": bool(ai_used),
            "lines": [ln["text"] for ln in lines], "scenes": scenes,
            "look_rotation": {**look, **lk2, "opening": opening, "devices": dev_rec,
                              "cach_ke": {"id": ck["id"], "name": ck["name"], "why": ck.get("why", "")}}}
    if not hook_card:
        spec["hook_card"] = False
    spec["packaging"] = {"title": draft["title"].strip(), "description_first_line": draft["description_first_line"].strip(),
                         "hashtags": hashtags(topic), "sources": sources,
                         "ab": "VSD-AL-card" if hook_card else "VSD-AL-nocard", "lot": "VSD autoloop (#858)",
                         "topic_id": topic["id"], "images": {k: v.get("source", "") for k, v in imgs.items()},
                         "fallback_scenes": fell, "hook_image": bool(hook_img)}
    return spec


def spec_variety(sp: dict) -> list[str]:
    """Luật đa dạng của studio trên bản dựng cuối (sau khi biết câu nào rơi xuống cảnh không ảnh). Xét cả biến thể
    (hook_slam:fullbleed, pan_tour:frame…) như untangle/gate; chỉ xét tên thiết bị thì báo nhầm và viết lại vô ích."""
    return rotation.warns(sp["scenes"], sp.get("hook_card") is False)

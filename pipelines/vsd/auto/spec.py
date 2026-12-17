"""Bản lời đã đạt -> spec studio VSD + đóng gói SEO. Cùng hình dạng spec với pipelines/vsd/tools/build_gt*_specs.py
(device hook_slam/pan_tour/stamp/time_spine/quote/count_ring/split/source_card/close; mốc thời gian dạng [câu, tỉ lệ]).

Kiểm hình dạng + lint lời (`draft_lint`) chạy trước lượt soát agy; lỗi ở đây được gộp vào lượt viết lại duy nhất.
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
LIMITS = {"note": 28, "big": 10, "text": 22, "label": 18, "suffix": 8, "snippet": 70, "a_lab": 14, "a_val": 14,
          "b_lab": 14, "b_val": 14, "quote": 90, "source": 40}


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


def draft_lint(draft: dict, topic: dict, hook_card: bool = True) -> list[str]:
    """Hình dạng + lint lời + đóng gói. Dùng lint sẵn có: audio_script_rules (phẩy cuối câu, rò markup) và
    seo_check.ad_lint (cổng quảng cáo của uploader). [] = đạt."""
    out: list[str] = []
    lines = draft.get("lines")
    if not isinstance(lines, list) or not 8 <= len(lines) <= 16:
        return ["lines: cần 8–16 câu"]
    if any(not isinstance(ln, dict) or not isinstance(ln.get("text"), str) or not ln["text"].strip() for ln in lines):
        return ["lines: mỗi câu cần text"]
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from audio_script_rules import comma_ending, markup_leaks
    texts = [ln["text"] for ln in lines]
    for i, t in enumerate(texts):
        if comma_ending(t.replace("**", "")):
            out.append(f"câu {i + 1}: kết bằng dấu phẩy")
        if _words(t) > 32:
            out.append(f"câu {i + 1}: {_words(t)} từ (> 32, TTS đọc hụt hơi)")
        if t.count("**") % 2:
            out.append(f"câu {i + 1}: dấu ** lẻ")
    for i, _ in markup_leaks(texts):
        out.append(f"câu {i}: lọt URL/JSON/ngoặc nhọn vào lời đọc")
    if _words(texts[0]) > 22:
        out.append(f"câu 1: {_words(texts[0])} từ (> 22): câu mở phải gọn")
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
            if not isinstance(items, list) or not 1 <= len(items) <= 2 or any(
                    not isinstance(it, dict) or not str(it.get("yr", "")).strip() for it in items):
                out.append(f"câu {i + 1}: year cần 1–2 mốc có yr")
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
    if sum(1 for k in body if k == "image") < 3:
        out.append("cần ít nhất 3 câu dùng visual image")
    if body.count("number") > 1:
        out.append("tối đa 1 visual number (một cơ chế tròn mỗi video)")
    for i in range(1, len(body)):
        a = lines[i].get("visual") or {}
        b = lines[i + 1].get("visual") or {}
        if body[i] == body[i - 1] and body[i] != "image":
            out.append(f"câu {i + 1}->{i + 2}: hai cảnh liền cùng kiểu {body[i]}")
        if body[i] == body[i - 1] == "image" and a.get("key") == b.get("key"):
            out.append(f"câu {i + 1}->{i + 2}: lặp cùng một hình liền nhau")
    if all(k in DEVICE for k in body):
        # Luật đa dạng của CHÍNH studio (>= 3 khung, khung/trục liền kề, <= 1 cơ chế tròn) trên đúng dãy thiết bị sẽ dựng:
        # cảnh 0 theo hook_card của đề, cảnh cuối là close. Bản dựng cuối được kiểm lại sau khi biết ảnh nào có (loop).
        devs = ["hook_slam" if hook_card else "pan_tour"] + [DEVICE[k] for k in body] + ["close"]
        out += [f"đa dạng cảnh (studio): {w} (cảnh N = câu N+1)" for w in variety_warnings(devs, hook_card)]
    hw = draft.get("hook_words") or []
    if len(hw) != 2 or len(str(hw[0])) > 16 or len(str(hw[1])) > 12 or not all(str(x).strip() for x in hw):
        out.append("hook_words: 2 cụm, ≤ 16 và ≤ 12 ký tự")
    if len(str(draft.get("foot", ""))) > 32 or not str(draft.get("foot", "")).strip():
        out.append("foot: 1–32 ký tự")
    ct = str(draft.get("close_text", ""))
    if not ct.strip() or len(ct.replace("**", "")) > 46 or ct.count("**") != 2:
        out.append("close_text: ≤ 46 ký tự, in đậm đúng 1 cụm")
    # ---- đóng gói SEO (#854): tiêu đề ≤ 60, từ khoá trong 150 ký tự đầu của mô tả
    title, desc = str(draft.get("title", "")).strip(), str(draft.get("description_first_line", "")).strip()
    if not title or len(title) > 60:
        out.append(f"tiêu đề: 1–60 ký tự (đang {len(title)})")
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
    src_name = (srcs.get(facts[ref]["source"]) if ref else topic["sources"][0]["name"]).upper()[:40]
    text = line["text"].replace("**", "")
    snip = re.sub(r"\*\*(.+?)\*\*", r"[[\1]]", line["text"]) if len(text) <= 90 else f"[[{bolds[0] if bolds else text[:60]}]]"
    cands = []
    if bolds and len(bolds[0]) <= 10:
        second = note[:22] if note else (bolds[1][:22] if len(bolds) > 1 else "")
        cands.append({"device": "stamp", "line": i, "kick": "", "big": bolds[0], "han": "", "ghost": "",
                      "stamps": [{"text": second, "at": [i, 0.4], "x": 520, "y": 1080, "rot": -6}] if second else []})
    if bolds and len(bolds[0]) <= 12:
        cands.append({"device": "window", "line": i, "word": bolds[0], "fill": "solid", "lab": note[:28], "sub": "",
                      "subAt": [i, 0.5], "ghost": "", "size": 170 if len(bolds[0]) > 6 else 260})
    cands.append({"device": "source_card", "line": i, "source": src_name, "ref": "", "snippet": snip, "hlAt": [i, 0.4],
                  "seal": "", "sealAt": [i, 0.6], "ghost": ""})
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
          recent: list[dict] | None = None, cach_ke: dict | None = None) -> dict:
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
    look = pick_look(queue_id, hook_card, recent)
    hw = [str(x).upper() for x in draft["hook_words"]]
    kicker = f"{KICK[topic['lane']]} · NĂM {topic['era_year']}" if topic["era_year"] > 0 else \
        f"{KICK[topic['lane']]} · {-topic['era_year']} TCN"
    if hook_card:
        s0 = {"device": "hook_slam", "line": 0, "kick": kicker, "groups": [{"text": hw[0]}, {"text": hw[1], "big": True,
              "at": [0, 0.35]}], "markAt": [0, 0.35], "allAtStart": True, "ghost": ""}
        if hook_img:
            s0.update(img=hook_img["path"], imgPos="50% 45%")
    else:
        s0 = _pan(0, hook_img, "")
    body = []
    for i in range(1, n - 1):
        v = lines[i]["visual"]
        body.append(None if v["kind"] == "image" and v.get("key") not in imgs else scene_for(i, v, imgs))
    devs = [s0["device"]] + [b["device"] if b else None for b in body] + ["close"]
    fell = [j + 1 for j, b in enumerate(body) if b is None]
    for j, b in enumerate(body):
        if b is None:
            body[j] = fallback_scene(j + 1, lines[j + 1], topic, devs[j], devs[j + 2])
            devs[j + 1] = body[j]["device"]
    scenes = [s0] + body + [{"device": "close", "line": n - 1, "q": draft["close_text"], "markSpan": 2, "ghost": "",
                             "fade": True, "lh": 1.55}]
    # Xoay kho thiết bị (ít dùng nhất trong 6 bài) + cổng trùng dãy cảnh (> 60% thì xếp lại), ưu tiên theo cách kể.
    ck = cach_ke or rotation.pick_cach_ke(queue_id, recent)
    yr = str(topic["era_year"]) if topic.get("era_year", 0) > 0 else ""
    lk2 = rotation.pick_look(queue_id, recent)              # bộ SFX, kiểu máy quay ảnh, bộ chuyển cảnh (ít dùng nhất)
    full = {"theme": look["theme"], "bgm": look["bgm"], **{k: lk2[k] for k in rotation.LOOK_KEYS[2:]}}
    scenes, dev_rec = rotation.gate(scenes, queue_id, recent, ck.get("prefer"), {"year": yr}, no_card=not hook_card,
                                    look=full)
    opening = _dedupe_opening(scenes, lines, topic, kicker, hook_card, recent)
    if opening["swapped"]:
        dev_rec["seq"] = rotation.seq({"scenes": scenes})
        dev_rec["scene_sim_max"] = rotation.max_sim(dev_rec["seq"], recent)[0]
        dev_rec["sim_max"], dev_rec["sim_with"] = rotation.max_sim(rotation.full_seq({"scenes": scenes}, full), recent)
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
    spec = {"channel": "vsd", "tts": True, "tail": 0.8, "loop": True, "capGroup": 3,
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
    """Luật đa dạng của studio trên bản dựng cuối (sau khi biết câu nào rơi xuống cảnh không ảnh)."""
    return variety_warnings([sc["device"] for sc in sp["scenes"]], sp.get("hook_card") is not False)

"""Chuyển động Long v2 cho BUD/FS (port từ creator_v2 #675 / #680 P8 / #728).

OPT-IN theo plan: chỉ chạy khi row có `"motion_policy": "v2"` (builder đóng dấu cho Long MỚI qua
`hf_batch_render.wire_plan_row(legacy=False)`). Plan thiếu khoá -> bridge không gọi gì ở đây, biến `mp` không
vào composition, longform.js chạy y như cũ (render cũ không đổi một byte).

Phần Python (tất định, không random):
  * `plan_transitions(lines, media)`: kỷ luật chuyển cảnh. Mặc định CẮT (crossfade ngắn, chữ cảnh cũ thoát nhanh);
    hiệu ứng chỉ khi có lý do và còn ngân sách thời gian:
      - flash_white: ảnh cine ngay sau câu đỉnh (thẻ hỏi `ask`, media `shock: true`), tối đa 1 lần / 180 s
      - light_leak: ảnh cine khi năm được nhắc đổi so với năm trước đó, cách hiệu ứng trước >= 20 s
      - match_dissolve: hai ảnh cine liền nhau cùng bố cục + cùng chiều (ngang/dọc), cách >= 20 s
      - dip_black / whip (ảnh cine) hoặc kho chuyển cảnh cũ push/zoom/wipe/iris (cảnh khác, `ln.tr = "fx"`):
        cách hiệu ứng trước >= 30 s
    Thẻ chương giữ chuyển cảnh riêng (zoom/iris + vệt sáng) và tính là một hiệu ứng.
    `transition_in` ghi tay (cine.transition_in, media.transition_in của shotlist, visual.transition_in) giữ nguyên.
  * Letterbox 2.39:1 cho cảnh PHỎNG DỰNG: `media.label`/`tag` chứa "PHỎNG DỰNG" hoặc `media.letterbox: true`
    (`letterbox: false` tắt) -> `line.media.lb = true` (+ `lb_label`).
Phần động nằm ở longform.js (`motion2`): HUD tự ẩn, thanh letterbox dùng chung cho chuỗi cảnh, phụ đề nhích lên trên
thanh, nhãn dưới thanh trên, light_leak, crossfade chữ thoát nhanh.

Trần flash 180 s tính trên CẢ video: render theo chương, `hf_batch_render.render_chapters` gọi `flash_slots` trên cả
plan rồi truyền danh sách câu (số câu trong chương) được phép flash qua opts `mv2_flash`; bridge chỉ flash ở các câu đó.
Flash cũng phải cách thẻ chương trước >= 20 s.
"""
from __future__ import annotations

import re
import unicodedata

POLICY_KEY = "motion_policy"
POLICY = "v2"

FLASH_GAP = 180.0     # flash_white tối đa 1 lần mỗi 180 s
FX_GAP = 20.0         # light_leak / match_dissolve: cách hiệu ứng trước >= 20 s
SOFT_GAP = 30.0       # dip_black / whip / push...: cách hiệu ứng trước >= 30 s
SHOCK_VISUALS = {"ask", "question", "slam"}
REENACT_LABELS = ("PHỎNG DỰNG",)
LABEL_KEYS = ("label", "tag")
YEAR_RE = re.compile(r"(?<!\d)(1[5-9]\d\d|20\d\d)(?!\d)")
SOFT_CINE = ("dip_black", "whip")
FORCEABLE = ("push", "pushup", "zoom", "wipe", "iris", "blurfade")   # longform.js transition(): FORCEABLE
NO_FX = ("cut", "none")


def enabled(cfg: dict | None) -> bool:
    """`cfg` là row plan hoặc opts của bridge."""
    return isinstance(cfg, dict) and cfg.get(POLICY_KEY) == POLICY


def _upper(s) -> str:
    return unicodedata.normalize("NFC", str(s)).upper()


def reenact_label(spec: dict | None) -> str | None:
    """Nhãn PHỎNG DỰNG của media (None nếu không có)."""
    if not isinstance(spec, dict):
        return None
    for k in LABEL_KEYS:
        v = spec.get(k)
        if isinstance(v, str) and any(lab in _upper(v) for lab in REENACT_LABELS):
            return _upper(v).strip()
    return None


def is_reenactment(spec: dict | None) -> bool:
    """Cảnh phỏng dựng dùng khung 2.39:1; `letterbox` trong media ghi đè."""
    if not isinstance(spec, dict):
        return False
    if "letterbox" in spec:
        return bool(spec["letterbox"])
    return reenact_label(spec) is not None


def line_text(ln: dict) -> str:
    return " ".join(str(w.get("w", "")) for w in ln.get("words") or []) or " ".join(
        str(p.get("t", "")) for p in ln.get("key_parts") or [])


def line_years(ln: dict) -> list[str]:
    """Các năm 1500–2099 viết bằng số trong lời đọc + chữ của sơ đồ."""
    texts = [line_text(ln)]
    v = ln.get("visual")
    if isinstance(v, dict):
        for k in ("title", "label", "year", "text"):
            if isinstance(v.get(k), (str, int)):
                texts.append(str(v[k]))
    out: list[str] = []
    for t in texts:
        out.extend(YEAR_RE.findall(t))
    return out


def _spec(media: dict | None, ln: dict) -> dict:
    media = media or {}
    for key in (ln.get("sentence_id"), ln.get("source_sentence_id")):
        if key is None:
            continue
        s = media.get(str(key)) or media.get(key)
        if isinstance(s, dict):
            return s
    return {}


def _fixed_cine(spec: dict) -> bool:
    """Chuyển cảnh do người/shotlist ghi: không đụng."""
    cine = spec.get("cine")
    return "transition_in" in spec or (isinstance(cine, dict) and "transition_in" in cine)


def _orient(m: dict) -> str | None:
    w, h = m.get("w"), m.get("h")
    if not w or not h:
        return None
    return "wide" if w / h >= 1.25 else "tall"


def _group(ln: dict):
    return ln.get("media_cont") or (ln.get("media") and ln.get("sentence_id"))


def apply_letterbox(lines: list[dict], media: dict | None) -> int:
    n = 0
    for ln in lines:
        m = ln.get("media")
        if not isinstance(m, dict):
            continue
        spec = _spec(media, ln)
        if is_reenactment(spec):
            m["lb"] = True
            lab = reenact_label(spec)
            if lab:
                m["lb_label"] = lab
                # nhãn đã nằm dưới thanh trên: bỏ thẻ góc (media.tag) cùng nội dung, không hiện hai nhãn PHỎNG DỰNG
                if isinstance(m.get("tag"), str) and any(x in _upper(m["tag"]) for x in REENACT_LABELS):
                    m.pop("tag", None)
            n += 1
    return n


def _sid(ln: dict) -> int:
    return int(ln.get("source_sentence_id") or ln.get("sentence_id") or 0)


VIDEO_KINDS = {"video", "pdvideo", "clip", "pexels_video", "pixabay_video"}


def _is_heading(text) -> bool:
    t = str(text if not isinstance(text, dict) else text.get("text", "")).strip()
    return t.startswith("**") and t.endswith("**") and t.count("**") == 2


def _can_auto_flash(spec: dict) -> bool:
    """Ảnh tĩnh có thể nhận cine tự động: không clip, không pan, không chuyển cảnh ghi tay, không layout khung."""
    if not isinstance(spec, dict) or spec.get("pan") or _fixed_cine(spec):
        return False
    if str(spec.get("kind") or "") in VIDEO_KINDS:
        return False
    path = str(spec.get("path") or spec.get("url") or spec.get("q") or "")
    if path.lower().endswith((".mp4", ".mov", ".webm")):
        return False
    lay = spec.get("layout")
    return lay in (None, "full")


def _manual_flash(spec) -> bool:
    if not isinstance(spec, dict):
        return False
    cine = spec.get("cine")
    return spec.get("transition_in") == "flash_white" or (isinstance(cine, dict) and cine.get("transition_in") == "flash_white")


def flash_slots(script: list, visuals: dict | None, media: dict | None, starts: list[float],
                layout_chosen: dict | None = None) -> list[int]:
    """Câu (1-based, cả video) được phép flash_white tự động: ảnh ngay sau thẻ hỏi (hết `until` của nó) hoặc media
    `shock`, cách mọi flash khác (kể cả flash ghi tay) >= 180 s và cách thẻ chương gần nhất >= FX_GAP, theo giờ cả
    video. Ứng viên không thể tự flash (clip, pan, chuyển cảnh ghi tay, layout khung) không ăn ngân sách.
    Dùng cho render theo chương (mỗi chương một lần gọi bridge)."""
    visuals, media = visuals or {}, media or {}
    n = len(starts)
    cand = set()
    for k, v in visuals.items():
        if isinstance(v, dict) and v.get("type") in SHOCK_VISUALS and str(k).isdigit():
            cand.add(int(v.get("until") or int(k)) + 1)
    for k, m in media.items():
        if isinstance(m, dict) and m.get("shock") and str(k).isdigit():
            cand.add(int(k))
    heads = [starts[i] for i, t in enumerate(script or []) if i < n and _is_heading(t)]
    manual = sorted(starts[int(k) - 1] for k, m in media.items()
                    if str(k).isdigit() and 1 <= int(k) <= n and _manual_flash(m))
    out, taken = [], list(manual)
    for k in sorted(cand):
        spec = media.get(str(k)) or media.get(k)
        if not (1 <= k <= n) or not _can_auto_flash(spec):
            continue
        # chỉ ảnh thật sự nhận cine mới flash được: plan layout v2 -> theo lựa chọn đã tính; không có map -> cine ghi tay
        if layout_chosen is not None:
            ch = layout_chosen.get(k) or layout_chosen.get(str(k)) or {}
            if ch.get("pan") or (ch.get("layout") or "full") != "full":
                continue
            if not isinstance(spec.get("cine"), dict) and not isinstance(ch.get("cine"), dict):
                continue
        elif not isinstance(spec.get("cine"), dict):
            continue
        if script and k <= len(script) and _is_heading(script[k - 1]):
            continue
        t = starts[k - 1]
        last_head = max((h for h in heads if h <= t), default=-1e9)
        if t - last_head < FX_GAP:
            continue
        if any(abs(t - x) < FLASH_GAP for x in taken):
            continue
        out.append(k)
        taken.append(t)
    return out


def plan_transitions(lines: list[dict], media: dict | None = None, seed: str = "",
                     flash_ok: list[int] | set[int] | None = None) -> dict:
    """Gắn chuyển cảnh v2 vào `lines` (tại chỗ). Trả thống kê.
    `flash_ok`: số câu (trong lần render này) được phép flash -- ngân sách cả video do render_chapters tính."""
    flash_ok = None if flash_ok is None else {int(x) for x in flash_ok}
    # flash_white ghi tay (cả trước lẫn sau): flash tự động phải cách mọi mốc này >= FLASH_GAP
    manual_flash = [float(ln.get("start") or 0) for ln in lines
                    if isinstance(ln.get("media"), dict) and isinstance(ln["media"].get("cine"), dict)
                    and ln["media"]["cine"].get("transition_in") == "flash_white" and _fixed_cine(_spec(media, ln))]
    last_fx = -1e9
    last_flash = -1e9
    last_chapter = -1e9   # flash không sát thẻ chương (< FX_GAP)
    last_year = None
    year_shift = False
    prev = None          # dòng mở cảnh trước đó
    prev_cine = None     # media của cảnh trước nếu là ảnh cine
    soft_i = sum(ord(c) for c in seed) % 2
    stats = {"scenes": 0, "fx": 0, "cut": 0, "flash_white": 0, "light_leak": 0, "match_dissolve": 0,
             "dip_black": 0, "whip": 0, "generic_fx": 0, "chapter": 0, "fixed": 0}
    for i, ln in enumerate(lines):
        start = float(ln.get("start") or 0)
        ys = line_years(ln)
        # cảnh mới? (sơ đồ nối dài / cùng ảnh giữ tiếp = không chuyển cảnh)
        same_visual = bool(ln.get("visual_cont"))
        same_media = bool(i and ln.get("media_cont") and not ln.get("visual")
                          and not lines[i - 1].get("visual") and not lines[i - 1].get("visual_cont")
                          and ln.get("media_cont") == _group(lines[i - 1]))
        if i == 0 or same_visual or same_media:
            if ys:
                if last_year is not None and ys[-1] != last_year:
                    year_shift = True
                last_year = ys[-1]
            if i == 0:
                if ln.get("chapter_no"):   # render theo chương mở bằng thẻ chương: thẻ đó đã là một hiệu ứng
                    last_fx = last_chapter = start
                prev = ln
                m0 = ln.get("media")
                prev_cine = m0 if isinstance(m0, dict) and m0.get("cine") and not m0.get("pan") else None
            continue
        stats["scenes"] += 1
        gap = start - last_fx
        shock_prev = bool(prev and isinstance(prev.get("visual"), dict) and prev["visual"].get("type") in SHOCK_VISUALS)
        m = ln.get("media") if isinstance(ln.get("media"), dict) else None
        cine = m.get("cine") if m and not m.get("pan") else None
        choice = None
        if ln.get("chapter_no"):
            last_fx = last_chapter = start
            stats["chapter"] += 1
            ln["tr"] = "fx"
        elif cine is not None:
            spec = _spec(media, ln)
            if _fixed_cine(spec):
                stats["fixed"] += 1
                if (cine.get("transition_in") or "cut") != "cut":
                    last_fx = start
                    if cine.get("transition_in") == "flash_white":
                        last_flash = start
            else:
                shock = shock_prev or bool(spec.get("shock"))
                shifted = year_shift or bool(ys and last_year is not None and ys[0] != last_year)
                same_layout = bool(prev_cine is not None and prev_cine.get("layout") == m.get("layout")
                                   and prev_cine.get("src") != m.get("src")
                                   and _orient(prev_cine) == _orient(m) and _orient(m) is not None)
                if (shock and start - last_flash >= FLASH_GAP and start - last_chapter >= FX_GAP
                        and all(abs(start - mf) >= FLASH_GAP for mf in manual_flash)
                        and (flash_ok is None or _sid(ln) in flash_ok)):
                    choice = "flash_white"
                elif shifted and gap >= FX_GAP:
                    choice = "light_leak"
                elif same_layout and gap >= FX_GAP:
                    choice = "match_dissolve"
                elif gap >= SOFT_GAP:
                    soft_i += 1
                    choice = SOFT_CINE[soft_i % 2]
                cine["transition_in"] = choice or "cut"
                if choice:
                    last_fx = start
                    stats[choice] += 1
                    if choice == "flash_white":
                        last_flash = start
                else:
                    stats["cut"] += 1
            year_shift = False
        else:
            v_tr = ln["visual"].get("transition_in") if isinstance(ln.get("visual"), dict) else None
            if v_tr in NO_FX:            # ghi tay cắt: giữ cắt, không tính ngân sách
                ln["tr"] = "cut"
                stats["fixed"] += 1
            elif v_tr in FORCEABLE:      # ghi tay hiệu ứng: giữ
                ln["tr"] = "fx"
                last_fx = start
                stats["fixed"] += 1
            elif gap >= SOFT_GAP:
                ln["tr"] = "fx"
                last_fx = start
                stats["generic_fx"] += 1
            else:
                ln["tr"] = "cut"
                stats["cut"] += 1
        if ys:
            if last_year is not None and ys[-1] != last_year and cine is None:
                year_shift = True
            last_year = ys[-1]
        prev = ln
        prev_cine = m if cine is not None else None
    stats["fx"] = stats["scenes"] - stats["cut"] - stats["fixed"]
    return stats


def apply(lines: list[dict], media: dict | None, seed: str = "", flash_ok=None) -> dict:
    """Điểm vào cho bridge."""
    stats = plan_transitions(lines, media, seed, flash_ok)
    stats["letterbox"] = apply_letterbox(lines, media)
    return stats

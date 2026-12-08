"""Xếp tiếng thật (thư viện SFX chung) lên chương theo từ khoá trong lời đọc. Dùng cho sfx_long (opt-in) và pipeline khác.

    ev = plan(lines, mode="ytal")            # [{t, id, kind, dur, gain, rule}] — hàm thuần, tất định
    used = apply(put, ev)                    # put(t, sig(n, 2), gain) ; trả về danh sách id đã dùng

`lines` cùng dạng build_long.word_lines: [{"text", "start", "end", "words": [{"w", "t", "d"}]}], mốc t tính theo giây của chương.
Thiếu file / thiếu catalog -> bỏ qua êm (người gọi vẫn còn tiếng thủ tục). Khớp từ khoá CÓ phân biệt dấu (mưa ≠ mua).
"""
from __future__ import annotations

import re

from sfxlib import lookup

MODES = ("ytal", "mix")
# (rule, kind, từ khoá (1-2 chữ), tag tra cứu, độ dài tối đa s, gain, cooldown s)
RULES = [
    ("rain", "bed", ["mưa", "cơn mưa", "trời mưa"], ["rain"], 40, 1.0, 120),
    ("night", "bed", ["đêm", "nửa đêm", "khuya", "đêm khuya"], ["crickets"], 40, 1.0, 150),
    ("wind", "bed", ["gió", "sa mạc", "hoang mạc"], ["wind"], 40, 1.0, 120),
    ("stream", "bed", ["suối", "dòng suối", "dòng nước"], ["stream"], 35, 1.0, 120),
    ("birds", "bed", ["chim", "tiếng chim", "bình minh", "buổi sáng"], ["songbirds"], 35, 1.0, 150),
    ("waves", "bed", ["sóng", "biển", "bờ biển", "sóng biển"], ["waves"], 40, 1.0, 150),
    ("market", "bed", ["chợ", "phiên chợ"], ["marketplace"], 35, 1.0, 150),
    ("crowd", "bed", ["đám đông", "phố xá"], ["crowd"], 25, 1.0, 120),
    ("door", "hit", ["cửa", "cánh cửa", "mở cửa", "đóng cửa"], ["door"], 5, 1.0, 40),
    ("lock", "hit", ["ổ khóa", "chìa khóa", "khóa cửa", "khoá cửa", "chìa khoá"], ["lock"], 4, 1.0, 40),
    ("steps", "hit", ["bước chân", "tiếng bước", "đi bộ"], ["footsteps"], 6, 0.9, 40),
    ("gun", "hit", ["súng", "nổ súng", "tiếng súng", "bắn"], ["gunfire"], 6, 1.0, 45),
    ("explosion", "hit", ["vụ nổ", "nổ tung", "bom"], ["explosion"], 4, 1.0, 45),
    ("plane", "hit", ["máy bay", "phi cơ"], ["plane"], 8, 0.9, 60),
    ("radio", "hit", ["radio", "đài phát", "bộ đàm", "điện đài"], ["radio"], 5, 0.8, 45),
    ("typing", "hit", ["gõ phím", "bàn phím", "đánh máy"], ["typing"], 6, 0.9, 45),
    ("coins", "hit", ["tiền xu", "đồng xu", "đồng tiền"], ["coins"], 5, 1.0, 45),
    ("clock", "hit", ["đồng hồ", "tích tắc"], ["clock", "ticking"], 6, 0.9, 45),
    ("phone", "hit", ["điện thoại", "chuông điện thoại"], ["phone"], 5, 0.9, 45),
    ("siren", "hit", ["còi hú", "xe cảnh sát", "còi báo động"], ["siren"], 6, 0.9, 60),
    ("thunder", "hit", ["sấm", "sét", "sấm sét", "tiếng sấm"], ["thunder"], 6, 1.0, 60),
    ("bell", "hit", ["chuông", "hồi chuông", "tiếng chuông"], ["bell"], 6, 0.9, 60),
    ("paper", "hit", ["tờ báo", "lật trang", "tập hồ sơ", "giấy tờ"], ["paper"], 4, 0.9, 40),
    ("horse", "hit", ["xe ngựa", "vó ngựa", "ngựa"], ["horse"], 6, 0.9, 60),
]


def _clean(w: str) -> str:
    return re.sub(r"[^\w]+", "", w.lower())


def plan(lines, mode: str = "ytal", *, catalog: dict | None = None, root=None, seed: int = 0, max_hits: int = 12, max_beds: int = 3,
         recent=()) -> list[dict]:
    if mode not in MODES:
        return []
    try:
        cat = catalog or lookup.load_catalog()
    except Exception:
        return []
    scale = 1.0 if mode == "ytal" else 0.7
    toks = []
    for ln in lines or []:
        ws = ln.get("words") or []
        if ws:
            toks += [(_clean(w["w"]), float(w["t"])) for w in ws]
        else:
            toks += [(_clean(x), float(ln.get("start", 0.0))) for x in str(ln.get("text", "")).split()]
    used, events, last, nh, nb = list(recent), [], {}, 0, 0
    for i, (w, t) in enumerate(toks):
        bi = (w + " " + toks[i + 1][0]) if i + 1 < len(toks) else w
        for rule, kind, keys, tags, cap, gain, cool in RULES:
            if not (w in keys or bi in keys):
                continue
            if rule in last and t - last[rule] < cool:
                continue
            if (kind == "hit" and nh >= max_hits) or (kind == "bed" and nb >= max_beds):
                continue
            e = lookup.pick(tags=tags, kind=kind, exclude_recent=used, seed=seed + i, catalog=cat, root=root) \
                or lookup.pick(tags=tags, kind=kind, seed=seed + i, catalog=cat, root=root)
            if not e:
                continue
            last[rule] = t
            used.append(e["id"])
            nh += kind == "hit"; nb += kind == "bed"
            events.append({"t": round(max(0.0, t - (0.05 if kind == "hit" else 0.5)), 3), "id": e["id"], "kind": kind, "rule": rule,
                           "dur": round(min(e["duration"], cap) if kind == "hit" else cap, 2), "gain": round(gain * scale * (0.8 if kind == "bed" else 1.0), 3)})
    return events


def _fade(sig, sr, a, r):
    import numpy as np
    n = len(sig)
    i = np.arange(n)
    return sig * (np.minimum(1, i / max(1, a * sr)) * np.minimum(1, (n - i) / max(1, r * sr)))[:, None]


def apply(put, events, *, catalog: dict | None = None, root=None, bed_gain: float = 3.0, hit_gain: float = 0.9) -> list[str]:
    """Đọc file, cắt/lặp cho vừa, đặt bằng put(t, sig, gain). Bỏ qua mục thiếu file. Trả về id đã đặt."""
    cat = catalog or lookup.load_catalog()
    byid = {e["id"]: e for e in cat["items"]}
    placed = []
    for ev in events:
        e = byid.get(ev["id"])
        a = lookup.load_audio(e, root) if e else None
        if a is None:
            continue
        if ev["kind"] == "bed":
            sig = _fade(lookup.loop_fill(a, ev["dur"]), lookup.SR, 2.0, 3.0)
            g = ev["gain"] * bed_gain
        else:
            sig = _fade(a[: int(ev["dur"] * lookup.SR)], lookup.SR, 0.005, min(0.4, ev["dur"] / 3))
            g = ev["gain"] * hit_gain
        # put nhận tín hiệu stereo (n, 2): Mix.put gốc là mono, nên sfx_long dùng put_stereo riêng
        put(ev["t"], sig, g)
        placed.append(ev["id"])
    return placed

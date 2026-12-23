"""Xoay cách kể + xoay kho thiết bị studio + cổng trùng dãy cảnh cho Short VSD (PO/Lead 16/12/2026).

PO xem lo6_thienmu / lo6_quochieu: "timeline dùng chung một loại". Đo: hai bài cùng dãy hook_slam, time_spine, pan_tour…
giống nhau ~80%. Gốc của timeline là CÁCH KỂ, nên:

1. `CACH_KE`: 6 cách kể Short VSD, mỗi cách một khuôn nhịp + loại cảnh nên dùng. Autoloop chọn cách ít dùng nhất trong
   6 bài gần nhất và đưa vào lời giao viết như GỢI Ý (không phải luật). Lô viết tay (build_lo6_specs) đã có lời nên chỉ
   mượn bộ ưu tiên thiết bị của cách kể (`khuon`).
2. `POOL` + `alternatives`: kho thiết bị sẵn có hợp dữ kiện VSD (13 thiết bị). Mỗi cảnh đã dựng có thể đổi sang thiết
   bị/tham số khác CHỞ ĐÚNG CÁC CHỮ ĐÃ CÓ (không sinh chữ mới: chữ trên hình vẫn là chữ đã qua cổng sự thật).
   `rotate` chọn thiết bị ít dùng nhất trong 6 bài gần nhất, giữ luật đa dạng của studio (khung/trục liền kề).
3. `gate`: so dãy (thiết bị[:biến thể]) với 6 bài gần nhất (difflib ratio); > 0,6 thì xếp lại.
Mọi lựa chọn tất định theo id bài.
"""
from __future__ import annotations

import copy
import difflib
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WINDOW = 6            # số bài gần nhất để đếm "ít dùng"
SIM_MAX = 0.6         # cổng trùng dãy cảnh

# ---------------------------------------------------------------- 1. cách kể
CACH_KE = [
    {"id": "khoanh_khac", "name": "Giai thoại một khoảnh khắc",
     "hint": "Mở thẳng vào khoảnh khắc đỉnh (hình khung 0), lùi lại kể vì sao đi tới đó, rồi quay về đúng khoảnh khắc ấy với "
             "nghĩa mới. Nhịp: hình mở chữ đè -> 2–3 hình kể diễn biến (xen một thẻ chữ giữa hai hình) -> một mốc năm -> chữ lật -> kết.",
     "example": "“Chiếc thuyền đêm này vừa thoát khỏi giàn hỏa.” -> lùi về lời hứa gả năm 1301 -> … -> quay lại chiếc thuyền.",
     "prefer": {"hook_slam:fullbleed": 2, "pan_tour:split": 1, "stamp": 1}},
    {"id": "ba_chi_tiet", "name": "Ba chi tiết ít ai biết",
     "hint": "Nêu đối tượng quen thuộc rồi kể đúng ba chi tiết ít ai để ý, mỗi chi tiết một nhịp (một hình hoặc một thẻ), "
             "chi tiết thứ ba bất ngờ nhất. Nhịp: thẻ mở -> chi tiết 1 -> chi tiết 2 -> chi tiết 3 -> kết.",
     "example": "“Hồ Gươm có ba điều ít ai biết.” Thứ nhất… Thứ hai… Và thứ ba…",
     "prefer": {"list_build": 2, "ledger": 2, "pan_tour:frame": 1}},
    {"id": "xua_nay", "name": "Xưa – nay",
     "hint": "Đặt nơi chốn/sự vật hôm nay cạnh chính nó ngày xưa; đi từ cái người xem đang thấy ngược về gốc, kết bằng hai vế "
             "đặt cạnh nhau. Nhịp: hình hôm nay -> mốc năm -> hình xưa -> hai vế xưa/nay -> kết.",
     "example": "“Cây cầu bạn đi qua ở Hội An…” -> năm dựng -> tên xưa -> tên nay.",
     "prefer": {"split": 2, "pan_tour:split": 1, "time_spine": 1, "hook_slam:frame": 1}},
    {"id": "giai_ma", "name": "Giải mã một chữ / một câu",
     "hint": "Mở bằng một chữ, một tên gọi hay một câu lạ; từng bước lần ra nghĩa qua sách chép, chữ nghĩa được giải ở gần cuối. "
             "Nhịp: thẻ chữ -> thẻ nguồn/trích dẫn trước -> hình sau -> chữ được giải -> kết.",
     "example": "“Vì sao gọi là núi Thiên Mụ?” -> sách chép lời dân kể -> … -> “Thiên Mụ là bà già nhà trời”.",
     "prefer": {"window": 2, "source_card": 1, "quote:karaoke": 1, "hook_poster": 2}},
    {"id": "ban_do", "name": "Hành trình trên bản đồ",
     "hint": "Kể theo đường đi: mỗi chặng một địa danh, theo đúng thứ tự trên bản đồ; nơi đến cuối cùng là điểm lật. "
             "Nhịp: hình khởi hành -> chặng 1, 2, 3 (mỗi chặng một hình, giữa hai hình xen một mốc năm hoặc thẻ chữ) -> nơi đến -> kết.",
     "example": "“Đoàn thuyền rời Thăng Long…” -> qua … -> tới … -> và dừng ở …",
     "prefer": {"pan_tour": 1, "pan_tour:frame": 1, "list_build": 1, "time_spine": 1}},
    {"id": "nghich_ly", "name": "Nghịch lý",
     "hint": "Mở bằng một điều nghe như ngược đời nhưng có thật trong dữ kiện; giữ câu hỏi treo, lật dần bằng sử liệu, giải ở "
             "câu áp chót. Nhịp: thẻ nghịch lý -> chữ lật -> nguồn -> hình -> lời giải -> kết.",
     "example": "“Người bị đuổi khỏi trường thi lại được dân gọi là Thầy.”",
     "prefer": {"stamp": 2, "split": 1, "hook_slam:frame": 1, "source_card:noseal": 1}},
]
CACH_KE_IDS = [c["id"] for c in CACH_KE]

# ---------------------------------------------------------------- 2. kho thiết bị hợp VSD
# Loại dữ kiện -> thiết bị/tham số chở được nó (cột đầu là mặc định cũ). Đổi qua lại bằng `alternatives` (chỉ dùng chữ có sẵn).
POOL = {
    "mở bài (thẻ chữ + ảnh)": ["hook_slam", "hook_slam:fullbleed", "hook_slam:frame", "hook_poster (có năm đề)"],
    "ảnh / bản đồ / di tích": ["pan_tour", "pan_tour:frame", "pan_tour:split (có chú thích)"],
    "mốc năm (1–3)": ["time_spine", "ledger (nhãn ≤ 14 ký tự)", "list_build"],
    "chữ lật / tên gọi": ["stamp", "window"],
    "con số": ["count_ring", "window", "stamp"],
    "hai vế so sánh": ["split", "list_build"],
    "thẻ nguồn": ["source_card", "source_card:noseal"],
    "trích nguyên văn": ["quote:rise", "quote:karaoke"],
    "kết": ["close"],
}


def tok(sc: dict) -> str:
    """Dấu của một cảnh để đếm 'đã dùng' và so dãy: thiết bị[:biến thể/tham số đáng kể]."""
    d = sc.get("device", "?")
    if sc.get("variant"):
        return f"{d}:{sc['variant']}"
    if d == "quote":
        return f"quote:{sc.get('mode') or 'karaoke'}"
    if d == "source_card" and sc.get("seal") is False:
        return "source_card:noseal"
    return d


def seq(spec: dict) -> list[str]:
    return [tok(s) for s in spec.get("scenes") or []]


def _units(word: str) -> float:
    return sum(1.0 if ord(ch) > 0x2E80 else 0.62 for ch in str(word))


def _fit(word: str, cap: int = 300) -> int:
    return int(min(cap, 940 / max(_units(word), 1)))


def _plain(s) -> str:
    return str(s or "").replace("**", "").strip()


def _stamp_x(text: str) -> int:
    return int(max(90, min(520, 990 - (38 * len(text) + 100))))


def alternatives(sc: dict, ctx: dict | None = None) -> list[dict]:
    """Các cách dựng khác cho CÙNG chữ của cảnh `sc` (phần tử đầu = chính nó, đã bỏ variant). ctx: {"year": "1601"}."""
    ctx = ctx or {}
    d, line = sc["device"], sc.get("line")
    base = {k: v for k, v in sc.items() if k != "variant"}
    out = [base]
    if d == "pan_tour":
        out.append({**base, "variant": "frame"})
        if any((st or {}).get("note") for st in sc.get("stops") or []):
            out.append({**base, "variant": "split"})
    elif d == "hook_slam":
        if sc.get("img"):
            out += [{**base, "variant": "fullbleed"}, {**base, "variant": "frame"}]
        yr, gs = str(ctx.get("year") or ""), sc.get("groups") or []
        # chữ thẻ đã có năm thì không dựng poster: num to in lại đúng năm ấy (al_dia_cotco_hanoi_1812)
        if sc.get("img") and yr.isdigit() and len(yr) <= 4 and len(gs) == 2 and not any(yr in _plain(x.get("text")) for x in gs):
            out.append({"device": "hook_poster", "line": line, "num": yr, "kick": _plain(gs[0].get("text")),
                        "big": gs[1].get("text", ""), "markAt": sc.get("markAt", gs[1].get("at")), "img": sc["img"],
                        "imgPos": sc.get("imgPos", "50% 50%"), "ghost": ""})
    elif d == "time_spine":
        items = sc.get("items") or []
        if 1 <= len(items) <= 3:
            if all(len(_plain(it.get("label"))) <= 14 and len(str(it.get("yr", ""))) <= 4 for it in items):
                out.append({"device": "ledger", "line": line, "title": sc.get("kick", ""), "head": [], "ghost": "",
                            "rows": [{"y": str(it["yr"]), "at": it.get("at"),
                                      "cells": [{"k": "", "v": _plain(it.get("label")), "at": it.get("at")}]} for it in items]})
            out.append({"device": "list_build", "line": line, "title": sc.get("kick", ""), "ghost": "",
                        "items": [{"key": "", "text": str(it["yr"]), "sub": _plain(it.get("label")), "at": it.get("at")}
                                  for it in items]})
    elif d == "stamp":
        big = _plain(sc.get("big"))
        st = (sc.get("stamps") or [{}])[0]
        if big:
            out.append({"device": "window", "line": line, "word": big, "fill": "solid", "lab": "",
                        "sub": _plain(st.get("text")), "subAt": st.get("at", [line, 0.5]), "ghost": "", "size": _fit(big)})
    elif d == "window":
        word = _plain(sc.get("word"))
        text = _plain(sc.get("sub")) or _plain(sc.get("lab"))
        if word and _units(word) * 320 <= 900:      # stamp: chữ 320px một dòng
            out.append({"device": "stamp", "line": line, "kick": "", "big": word, "han": "", "ghost": "",
                        "stamps": [{"text": text, "at": sc.get("subAt", [line, 0.4]), "x": _stamp_x(text), "y": 1080,
                                    "rot": -6}] if text else []})
    elif d == "count_ring":
        word = f"{sc.get('value')}{_plain(sc.get('suffix'))}"
        if len(word) <= 10:
            out.append({"device": "window", "line": line, "word": word, "fill": "solid", "lab": _plain(sc.get("label")),
                        "sub": _plain(sc.get("note")), "subAt": sc.get("noteAt", [line, 0.6]), "ghost": "", "size": _fit(word)})
    elif d == "split":
        a, b = sc.get("a") or {}, sc.get("b") or {}
        if a.get("val") and b.get("val"):
            out.append({"device": "list_build", "line": line, "title": "", "ghost": "",
                        "items": [{"key": "", "text": _plain(p["val"]), "sub": _plain(p.get("lab")), "at": p.get("at")}
                                  for p in (a, b)]})
    elif d == "source_card":
        out.append({**base, "seal": "" if sc.get("seal") is False else False})
    elif d == "quote":
        out.append({**base, "mode": "karaoke" if sc.get("mode") == "rise" else "rise"})
    # bỏ ứng viên trùng dấu
    seen, uniq = set(), []
    for c in out:
        if tok(c) not in seen:
            seen.add(tok(c))
            uniq.append(c)
    return uniq


def _studio():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import studio
    return studio


def _warns(scenes: list[dict], no_card: bool) -> list[str]:
    return _studio().variety([{k: v for k, v in s.items()} for s in scenes], "vsd", False, no_card=no_card)


def warns(scenes: list[dict], no_card: bool) -> list[str]:
    return _warns(scenes, no_card)


def _adjacent_count(scenes: list[dict], no_card: bool) -> tuple[int, int]:
    """(số cảnh báo khung/trục liền kề, số cảnh báo khác) của studio.variety."""
    w = _warns(scenes, no_card)
    a = sum(1 for x in w if "cùng khung" in x or "cùng trục" in x)
    return a, len(w) - a


def _pair_clash(a: dict, b: dict) -> bool:
    st = _studio()
    ma, mb = st.device_meta(a), st.device_meta(b)
    return ma["framing"] == mb["framing"] or (ma["axis"] == mb["axis"] and ma["axis"] != "static")


def untangle(scenes: list[dict], cands, no_card: bool = False, fixed=()) -> tuple[list[dict], int]:
    """Gỡ cảnh liền kề cùng khung / cùng trục chuyển động (luật đa dạng của studio) bằng cách đổi cảnh KHÔNG cố định
    sang ứng viên `cands(i, scene)` (cùng chữ, thiết bị khác). Cảnh trong `fixed` (vd cảnh mở, close) không đổi -> cảnh
    kề nó được đổi. Chỉ nhận đổi làm GIẢM số cảnh báo liền kề mà không tăng cảnh báo khác. Tất định. Trả (cảnh, số lần đổi)."""
    cur = [copy.deepcopy(s) for s in scenes]
    fixed = set(fixed)
    moves = 0
    for _ in range(2 * len(cur)):
        adj, other = _adjacent_count(cur, no_card)
        if not adj:
            break
        bad = sorted({j for i in range(1, len(cur)) if _pair_clash(cur[i - 1], cur[i]) for j in (i - 1, i)} - fixed,
                     reverse=True)
        done = False
        for j in bad:
            for c in cands(j, cur[j]):
                if tok(c) == tok(cur[j]):
                    continue
                trial = cur[:j] + [copy.deepcopy(c)] + cur[j + 1:]
                ta, to = _adjacent_count(trial, no_card)
                if ta < adj and to <= other:
                    cur, moves, done = trial, moves + 1, True
                    break
            if done:
                break
        if not done:
            break
    return cur, moves


def _h(*parts) -> str:
    return hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()


def _counts(recent: list[dict]) -> dict:
    c: dict = {}
    for sp in recent[:WINDOW]:
        for t in seq(sp):
            c[t] = c.get(t, 0) + 1
    return c


def pick_cach_ke(rid: str, recent: list[dict], key: str = "cach_ke") -> dict:
    """Cách kể ít dùng nhất trong WINDOW bài gần nhất (đọc look_rotation[key]); hoà -> lâu chưa dùng, rồi băm theo id."""
    used = [(sp.get("look_rotation") or {}).get(key) for sp in recent[:WINDOW]]
    used = [u.get("id") if isinstance(u, dict) else u for u in used]

    def k(c):
        i = c["id"]
        age = used.index(i) if i in used else len(used) + 1
        return used.count(i), -age, _h(rid, key, i)
    pick = min(CACH_KE, key=k)
    return {**pick, "why": f"ít dùng nhất trong {len(used)} bài gần nhất ("
            + ", ".join(f"{c['id']}:{used.count(c['id'])}" for c in CACH_KE) + ")"}


def rotate(scenes: list[dict], rid: str, recent: list[dict], prefer: dict | None = None, ctx: dict | None = None,
           no_card: bool = False, avoid: list[list[str]] | None = None, salt: int = 0) -> list[dict]:
    """Chọn lại thiết bị/tham số cho từng cảnh: ít dùng nhất trong WINDOW bài gần nhất (tính cả lựa chọn của chính bài),
    trừ điểm ưu tiên của khuôn (`prefer`), phạt trùng dấu cùng vị trí với các dãy `avoid` (cổng trùng). Không thêm cảnh
    phạm luật đa dạng của studio: chỉ nhận ứng viên không làm tăng số cảnh báo so với dãy hiện có."""
    prefer, avoid = prefer or {}, avoid or []
    cur = [copy.deepcopy(s) for s in scenes]
    used = _counts(recent)
    base_w = len(_warns(cur, no_card))
    for i, sc in enumerate(cur):
        cands = alternatives(sc, ctx)
        if len(cands) < 2:
            used[tok(sc)] = used.get(tok(sc), 0) + 1
            continue

        def score(c, i=i):
            t = tok(c)
            al = sum(1 for a in avoid if i < len(a) and a[i] == t)
            return used.get(t, 0) - prefer.get(t, 0) + 3 * al, _h(rid, i, t, salt)
        chosen = cur[i]
        for c in sorted(cands, key=score):
            trial = cur[:i] + [c] + cur[i + 1:]
            if len(_warns(trial, no_card)) <= base_w:
                chosen = c
                break
        cur[i] = copy.deepcopy(chosen)
        used[tok(chosen)] = used.get(tok(chosen), 0) + 1
    return cur


def similarity(a: list[str], b: list[str]) -> float:
    return round(difflib.SequenceMatcher(None, a, b, autojunk=False).ratio(), 3)


def max_sim(s: list[str], recent: list[dict]) -> tuple[float, str | None]:
    """s: dãy đã có tiền tố nhìn/nghe (full_seq) hoặc chỉ dãy cảnh -- so với cùng dạng của từng bài gần nhất."""
    full = bool(s) and str(s[0]).startswith("theme=")
    best, who = 0.0, None
    for sp in recent[:WINDOW]:
        r = similarity(s, full_seq(sp) if full else seq(sp))
        if r > best:
            best, who = r, sp.get("id")
    return best, who


# ---------------------------------------------------------------- 3. xoay phần nhìn/nghe sẵn có (không viết mới)
# Bộ SFX theo loại cảnh (tên trong studio.SFX_NAMES; mức gain giữ nguyên của cue -> vẫn dưới giọng như cấu hình hiện tại).
SFX_SETS = {"trong_tran": ("drum", "whoosh", "drum_roll"), "giay_co": ("paper", "brush", "paper"),
            "chuong_chua": ("bell", "gong", "woodblock"), "mo_go": ("woodblock", "tick", "chime")}
# Kiểu máy quay ảnh pan_tour (tham số stops sẵn có: x, y, z). Một bộ = chu kỳ xoay trong bài.
MOTIONS = {"push": ((0, 0, 1.0), (0, -.05, 1.4)), "pull": ((0, -.05, 1.45), (0, 0, 1.0)),
           "pan": ((-.12, 0, 1.3), (.12, 0, 1.3)), "rise": ((0, .12, 1.25), (0, -.1, 1.25))}
# Số bộ mỗi loại khác nhau (SFX 4, máy quay 5, chuyển cảnh 3) để chu kỳ xoay lệch nhau -> tổ hợp không lặp theo cặp.
MOTION_SETS = {"day_vao": ("push", "rise"), "keo_ra": ("pull", "pan"), "lia": ("pan", "push", "pull"),
               "tron": ("rise", "pull", "push", "pan"), "nang": ("rise", "pan")}
# Chuyển cảnh có sẵn trong core.js (SEAM): một bộ = chu kỳ xoay giữa các cảnh của bài.
SEAM_SETS = {"mem": ("blur",), "truot": ("curve", "side", "hard"), "dap": ("zoom", "blur", "inv")}
LOOK_KEYS = ("theme", "bgm", "sfx_set", "image_motion", "seam_set")


def pick_option(rid: str, recent: list[dict], key: str, options) -> tuple[str, str]:
    """Lựa chọn ít dùng nhất trong WINDOW bài gần nhất (đọc look_rotation[key]); hoà -> lâu chưa dùng -> băm theo id."""
    used = [(sp.get("look_rotation") or {}).get(key) for sp in recent[:WINDOW]]
    used = [u.get("id") if isinstance(u, dict) else u for u in used]

    def k(o):
        age = used.index(o) if o in used else len(used) + 1
        return used.count(o), -age, _h(rid, key, o)
    pick = min(options, key=k)
    return pick, f"ít dùng nhất trong {len(used)} bài gần nhất (" + ", ".join(f"{o}:{used.count(o)}" for o in options) + ")"


def pick_look(rid: str, recent: list[dict]) -> dict:
    out = {}
    for key, opts in (("sfx_set", SFX_SETS), ("image_motion", MOTION_SETS), ("seam_set", SEAM_SETS)):
        out[key], out[key + "_why"] = pick_option(rid, recent, key, list(opts))
    return out


def _clamp(v, lo=.08, hi=.92):
    return round(min(hi, max(lo, v)), 3)


def apply_look(scenes: list[dict], cues: list[dict], look: dict) -> tuple[list[dict], list[dict]]:
    """Gắn kiểu máy quay ảnh, chuyển cảnh, bộ SFX đã chọn vào cảnh/cue (chỉ đổi tham số; mốc thời gian và chữ giữ nguyên).
    pan_tour có > 2 điểm dừng (tour viết tay) thì giữ nguyên."""
    sc, cu = copy.deepcopy(scenes), copy.deepcopy(cues)
    mv = MOTION_SETS[look["image_motion"]]
    k = 0
    for s in sc:
        st = s.get("stops") or []
        if s["device"] != "pan_tour" or len(st) != 2:
            continue
        m = MOTIONS[mv[k % len(mv)]]
        k += 1
        x0, y0 = float(st[0].get("x", .5)), float(st[0].get("y", .5))
        for p, (dx, dy, z) in zip(st, m):
            p.update(x=_clamp(x0 + dx), y=_clamp(y0 + dy), z=z)
        s["motion"] = mv[(k - 1) % len(mv)]
    seams = SEAM_SETS[look["seam_set"]]
    for i, s in enumerate(sc[1:], 1):
        s["seam"] = seams[(i - 1) % len(seams)]
    fx = SFX_SETS[look["sfx_set"]]
    for n, c in enumerate(cu):
        c["sfx"] = fx[n % len(fx)]
    return sc, cu


def look_of(sp: dict) -> dict:
    lr = sp.get("look_rotation") or {}
    return {"theme": sp.get("theme"), "bgm": (sp.get("audio") or {}).get("bgm"),
            **{k: lr.get(k) for k in LOOK_KEYS[2:]}}


def full_seq(sp: dict, look: dict | None = None) -> list[str]:
    """Dãy để so trùng: 5 yếu tố nhìn/nghe (theme, nhạc, bộ SFX, kiểu máy ảnh, bộ chuyển cảnh) + dãy cảnh."""
    lk = look if look is not None else look_of(sp)
    return [f"{k}={lk.get(k)}" for k in LOOK_KEYS] + seq(sp)


def gate(scenes: list[dict], rid: str, recent: list[dict], prefer: dict | None = None, ctx: dict | None = None,
         no_card: bool = False, passes: int = 3, look: dict | None = None) -> tuple[list[dict], dict]:
    """Xoay kho + cổng trùng: xoay (`rotate`); dãy cảnh còn giống > SIM_MAX với một bài trong WINDOW bài gần nhất thì
    xếp lại từng cảnh (thử mọi cách dựng khác, giữ cách nào hạ độ giống mà không phạm luật đa dạng) tới khi đạt hoặc hết
    lượt; bản gốc chưa xoay cũng được xét. Trả (scenes, bản ghi cho look_rotation)."""
    lk = look or {}
    sim_of = lambda sc: max_sim(full_seq({"scenes": sc}, lk), recent)  # noqa: E731
    before = sim_of(scenes)
    cur = rotate(scenes, rid, recent, prefer, ctx, no_card)
    sim, moves = sim_of(cur), 0
    base_w = len(_warns(cur, no_card))
    for _ in range(passes):
        if sim[0] <= SIM_MAX:
            break
        changed = False
        for i in range(len(cur)):
            for c in sorted(alternatives(cur[i], ctx), key=lambda c, i=i: _h(rid, "gate", i, tok(c))):
                trial = cur[:i] + [c] + cur[i + 1:]
                ts = sim_of(trial)
                if ts[0] < sim[0] and len(_warns(trial, no_card)) <= base_w:
                    cur, sim, moves, changed = trial, ts, moves + 1, True
            if sim[0] <= SIM_MAX:
                break
        if not changed:
            break
    if sim[0] > SIM_MAX and sim[0] > before[0]:  # xoay vẫn trượt cổng và còn giống hơn bản gốc: giữ bản gốc
        cur, sim = [copy.deepcopy(s) for s in scenes], before
    rec = {"seq": [tok(s) for s in cur], "scene_sim_max": max_sim([tok(s) for s in cur], recent)[0],
           "sim_before": before[0], "sim_max": sim[0], "sim_with": sim[1],
           "reshuffled": moves, "ok": sim[0] <= SIM_MAX, "window": [sp.get("id") for sp in recent[:WINDOW]]}
    return cur, rec


def write_hint(ck: dict) -> str:
    """Gợi ý ngắn cho lời giao viết (không phải luật)."""
    return (f"GỢI Ý CÁCH KỂ CHO BÀI NÀY (gợi ý, không bắt buộc; dữ kiện không hợp thì kể theo cách tự nhiên nhất): "
            f"{ck['name']}. {ck['hint']}\nVí dụ: {ck['example']}")

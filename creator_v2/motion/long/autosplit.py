"""Tự tách cảnh quá dài (> MAX_SHOT_S) thành các cảnh liên tiếp, chạy trong plan() trước khi đổi mốc ra giây.

Vì sao: bảng cắt cảnh của từng chủ đề (data/long/<t>/gen_scenes.py) tính theo giờ ƯỚC LƯỢNG; sau khi có giọng thật, nhiều cảnh
dài 9,0-10,8 s và cổng scene_params._validate_duration chặn bước html. Tách ở đây thay cho sửa tay từng chủ đề.

Thiết kế (xác định, không ngẫu nhiên, chạy lại không đổi vì cảnh mới neo bằng số giây):
- Chỉ đụng cảnh dài hơn MAX_SHOT_S. pano / endcard / thẻ chữ <= MAX_CARD_S không bị tách (thẻ chữ được phép dài tới MAX_CARD_S,
  xem scene_params: thẻ chạy xong hoạt cảnh rồi giữ, tách ra là chạy lại hoạt cảnh lần hai).
- Điểm cắt: ranh giới từ gần nửa nhất, ưu tiên ranh giới mệnh đề (từ trước kết thúc bằng , ; : . ? ! … — hoặc hết câu) trong
  +-25% quanh điểm giữa; mỗi phần >= MIN_SHOT_S + SLACK_S. Đệ quy nếu một nửa vẫn > MAX_SHOT_S.
- photo/print/broll: phần sau giữ cùng ảnh/clip nhưng đổi khung (máy đảo chiều, tiêu điểm xích vào giữa, print đổi bên,
  broll chạy tiếp clip từ ms + độ dài phần trước). Mốc (kin, circles, zoom, label...) rơi vào phần sau được chuyển sang phần sau.
- Cảnh chữ > MAX_CARD_S (hiếm) hoặc kinetic/slam/question > MAX_SHOT_S: chỉ tách khi có nền (vid / bg); phần sau là broll/photo
  giữ nền đó. Mốc của thẻ rơi vào phần sau bị kẹp về trước điểm cắt. Không có nền thì để nguyên, cổng thời lượng sẽ báo.
"""
from __future__ import annotations

import copy
import math
from typing import Any, Callable

import scene_params as SP

SLACK_S = 0.3             # mỗi phần tối thiểu MIN_SHOT_S + SLACK_S
CUT_LEAD_S = 0.05         # cắt sớm một chút trước chữ đầu của phần sau
WINDOW = 0.25             # ranh giới mệnh đề được ưu tiên trong +-25% thời lượng quanh điểm giữa
LATE_EDGE_S = 0.25        # mốc cách điểm cắt < 0,25 s coi như thuộc phần sau
_CLAUSE_END = tuple(",;:.?!…—–")
MEDIA = ("photo", "print", "broll")
PLAIN_HOLD = ("kinetic", "slam", "question")
_STRIP_PART2 = {"at", "label", "tag", "kin", "circles", "reveal", "zoom", "side", "stamp", "cam", "move", "stops", "sfx", "tr",
                "transition_in", "z0", "z1", "pan", "caption", "film"}
_MOVABLE_LISTS = ("kin", "circles")
_MOVABLE_DICTS = ("reveal", "zoom", "label", "tag", "stamp")
_CAM_ALT = {"push_in": "pull_out", "pull_out": "push_in", "dolly": "pan", "pan": "dolly", "tilt_up": "dolly"}


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _boundaries(lines: list[dict], lo: float, hi: float) -> list[tuple[float, bool]]:
    """(thời điểm bắt đầu từ, có phải ranh giới mệnh đề) cho từng từ trong (lo, hi)."""
    out, prev = [], None
    for line in lines:
        for k, w in enumerate(line.get("words", [])):
            t = float(w["t"])
            if prev is not None and lo < t < hi:
                out.append((t, k == 0 or prev.rstrip("\"”')»").endswith(_CLAUSE_END)))
            prev = w["w"]
    return out


def choose_cut(lines: list[dict], a: float, b: float) -> float | None:
    """Điểm cắt trong (a, b) hoặc None nếu không có chỗ nào để cả hai phần >= MIN_SHOT_S + SLACK_S."""
    lo, hi = a + SP.MIN_SHOT_S + SLACK_S, b - SP.MIN_SHOT_S - SLACK_S
    if lo > hi:
        return None
    mid, span = (a + b) / 2, b - a
    cands = [(t, c) for t, c in _boundaries(lines, lo - CUT_LEAD_S, hi + CUT_LEAD_S) if lo <= t - CUT_LEAD_S <= hi]
    if not cands:
        return round(min(max(mid, lo), hi), 3)   # giọng im / không có từ trong khoảng: cắt giữa
    near = [x for x in cands if x[1] and abs(x[0] - mid) <= WINDOW * span]
    pick = min(near or cands, key=lambda x: (abs(x[0] - mid), x[0]))
    return round(pick[0] - CUT_LEAD_S, 3)


def cut_points(lines: list[dict], a: float, b: float, limit: float = SP.MAX_SHOT_S) -> list[float]:
    """Các điểm cắt (tăng dần) để mọi phần <= limit (nếu có thể)."""
    if b - a <= limit:
        return []
    c = choose_cut(lines, a, b)
    if c is None:
        return []
    return cut_points(lines, a, c, limit) + [c] + cut_points(lines, c, b, limit)


def _alt_cam(scene: dict) -> str:
    cam = scene.get("cam")
    if cam in _CAM_ALT:
        return _CAM_ALT[cam]
    return "pull_out" if scene.get("move", "in") in ("in", "pan") else "push_in"


def _clamp_anchors(o: Any, A: Callable, limit: float) -> int:
    """Kẹp mọi mốc (ANCHORS / ANCHOR_LISTS) > limit về limit (thẻ chữ bị cắt ngắn). Trả số mốc đã kẹp."""
    from build import ANCHORS, ANCHOR_LISTS
    n = 0
    if isinstance(o, dict):
        for k, v in list(o.items()):
            if k in ANCHORS and isinstance(v, (int, float, list)) and not isinstance(v, bool):
                t = A(v)
                if t > limit:
                    o[k], n = round(limit, 3), n + 1
            elif k in ANCHOR_LISTS and isinstance(v, list):
                new = [min(A(x), limit) for x in v]
                n += sum(1 for x, y in zip(v, new) if A(x) > limit)
                o[k] = [round(x, 3) for x in new]
            else:
                n += _clamp_anchors(v, A, limit)
    elif isinstance(o, list):
        for x in o:
            n += _clamp_anchors(x, A, limit)
    return n


def _late(item: Any, A: Callable, ts: float) -> bool:
    at = item.get("at") if isinstance(item, dict) else None
    return at is not None and not isinstance(at, bool) and isinstance(at, (int, float, list)) and A(at) >= ts - LATE_EDGE_S


def _move_late(first: dict, second: dict, A: Callable, ts: float) -> None:
    """Chuyển các phần tử có mốc >= ts - LATE_EDGE_S từ phần đầu sang phần sau (cảnh ảnh/clip)."""
    for key in _MOVABLE_LISTS:
        items = first.get(key)
        if isinstance(items, list):
            late = [x for x in items if _late(x, A, ts)]
            if late:
                second[key] = copy.deepcopy(late)
                first[key] = [x for x in items if not _late(x, A, ts)]
                if not first[key]:
                    del first[key]
    for key in _MOVABLE_DICTS:
        if isinstance(first.get(key), dict) and _late(first[key], A, ts):
            second[key] = first.pop(key)
    side = first.get("side")
    if isinstance(side, dict) and isinstance(side.get("lines"), list):
        late = [x for x in side["lines"] if _late(x, A, ts)]
        if late:
            second["side"] = {"lines": copy.deepcopy(late)}
            side["lines"] = [x for x in side["lines"] if not _late(x, A, ts)]


def _media_split(cur: dict, start: float, ts: float, A: Callable) -> tuple[dict, dict]:
    """Tách cảnh ảnh/clip `cur` (bắt đầu `start`) tại ts: (phần đầu rút mốc muộn, phần sau cùng nguồn khung khác)."""
    typ = cur["type"]
    first = copy.deepcopy(cur)
    second = {k: copy.deepcopy(v) for k, v in cur.items() if k not in _STRIP_PART2}
    second["at"] = round(ts, 3)
    _move_late(first, second, A, ts)
    if typ == "broll":
        second["ms"] = round(float(cur.get("ms", 0)) + (ts - start), 3)   # chạy tiếp clip, không quay lại đầu
        second["cam"] = "pull_out" if cur.get("cam") != "pull_out" else "push_in"
    elif typ == "photo":
        second["cam"] = _alt_cam(cur)
        fx, fy = cur.get("focus") or [0.5, 0.4]
        second["focus"] = [round(fx + (0.5 - fx) * 0.5, 3), round(fy + (0.45 - fy) * 0.4, 3)]   # xích vào giữa = cận chi tiết
        if abs(fx - 0.5) < 0.05:
            second["focus"][0] = 0.62
    else:   # print
        second["right"] = not cur.get("right")
        second["cam"] = _alt_cam(cur)
        second.pop("rot", None)
    return first, second


def _hold_part(card: dict, start: float, ts: float, k: int) -> dict | None:
    """Phần sau của thẻ chữ quá dài: giữ nền của thẻ (broll nếu có vid, photo nếu có bg)."""
    cam = "pull_out" if k % 2 == 0 else "push_in"
    if card.get("vid"):
        return {"type": "broll", "vid": card["vid"], "ms": round(float(card.get("ms", 0)) + (ts - start), 3), "at": round(ts, 3),
                "cam": cam, **({"veil": card["veil"]} if "veil" in card else {})}
    if card.get("bg"):
        return {"type": "photo", "img": card["bg"], "at": round(ts, 3), "cam": cam, "focus": [0.5, 0.45]}
    return None


def apply(scenes: list[dict], lines: list[dict], dur: float, A: Callable) -> tuple[list[dict], dict[str, int]]:
    """Trả (danh sách spec mới, số lần cắt theo loại cảnh). Không đụng `scenes` gốc."""
    t0s = [0.0 if i == 0 else A(s["at"]) for i, s in enumerate(scenes)]
    out: list[dict] = []
    counts: dict[str, int] = {}
    for i, s in enumerate(scenes):
        a, b = t0s[i], (t0s[i + 1] if i + 1 < len(scenes) else dur)
        typ = s.get("type")
        media = typ in MEDIA
        limit = SP.MAX_SHOT_S if (media or typ in PLAIN_HOLD) else SP.MAX_CARD_S
        if s.get("draw") or (typ == "question" and s.get("variant") == "guess"):   # #901: tách là mất nét / lật đáp án sai chỗ
            out.append(s); continue
        if typ in ("pano", "endcard") or typ in SP.LONG_GRAPHIC_TYPES or b <= a or b - a <= limit:
            out.append(s); continue
        cuts = cut_points(lines, a, b)
        if not cuts or (not media and _hold_part(s, a, cuts[0], 0) is None):
            out.append(s); continue    # không có chỗ cắt / thẻ không có nền để giữ: để cổng thời lượng báo
        if media:
            cur, start = s, a
            for ts in cuts:
                first, cur2 = _media_split(cur, start, ts, A)
                out.append(first); cur, start = cur2, ts
            out.append(cur)
        else:
            first = copy.deepcopy(s)
            _clamp_anchors(first, A, cuts[0] - 0.5)
            out.append(first)
            out.extend(_hold_part(s, a, ts, k) for k, ts in enumerate(cuts))
        counts[typ] = counts.get(typ, 0) + len(cuts)
    return out, counts


# ---- gộp cảnh quá NGẮN (< MIN_SHOT_S sau khi có giọng thật) -------------------------------------------------------------
_ANCHOR_KEYS = _MOVABLE_LISTS + _MOVABLE_DICTS + ("side",)


def _carry(src: dict, dst: dict) -> bool:
    """Chuyển mốc chữ/nhãn (kin, circles, reveal, zoom, label, tag, stamp, side) từ cảnh bị gộp sang cảnh nhận. False nếu trùng khoá dict."""
    if src.get("draw"):   # #901: nét vẽ thuộc về đúng ảnh của nó, không chuyển sang cảnh khác
        return False
    for k in _MOVABLE_DICTS:
        if k in src and k in dst:
            return False
    if isinstance(src.get("side"), dict) and isinstance(dst.get("side"), dict):
        return False
    for k in _ANCHOR_KEYS:
        if k not in src:
            continue
        if k in _MOVABLE_LISTS and isinstance(dst.get(k), list) and isinstance(src[k], list):
            dst[k] = dst[k] + copy.deepcopy(src[k])
        else:
            dst[k] = copy.deepcopy(src[k])
    return True


def merge_short(scenes: list[dict], lines: list[dict], dur: float, A: Callable) -> tuple[list[dict], list[str], list[str]]:
    """Gộp cảnh ảnh/clip ngắn hơn MIN_SHOT_S (đo bằng giọng thật) vào cảnh kề: (1) cảnh trước là ảnh/clip thì nó dài ra,
    (2) không thì cảnh sau là ảnh/clip được kéo `at` lùi về `at` của cảnh ngắn. Mốc chữ/nhãn của cảnh bị gộp được chuyển sang cảnh nhận,
    lời đọc không mất. Cảnh chữ (kinetic/slam/question/quote/thẻ...), chapter, pano, endcard KHÔNG bao giờ bị gộp.
    Trả (spec mới, các dòng mô tả từng lần gộp, các cảnh ngắn chưa gộp được: để cổng thời lượng báo). Không đụng `scenes` gốc."""
    cur = [copy.deepcopy(s) for s in scenes]
    log: list[str] = []
    stuck: set[int] = set()
    while True:
        n = len(cur)
        t0s = [0.0 if i == 0 else A(s["at"]) for i, s in enumerate(cur)]
        hit = None
        for i, s in enumerate(cur):
            end = t0s[i + 1] if i + 1 < n else dur
            if id(s) in stuck or i == 0 or s.get("type") not in MEDIA or end - t0s[i] >= SP.MIN_SHOT_S:
                continue
            hit = (i, end - t0s[i])
            break
        if hit is None:
            break
        i, span = hit
        s = cur[i]
        if cur[i - 1].get("type") in MEDIA and _carry(s, cur[i - 1]):
            tgt, how = i - 1, f"nối vào cảnh {i - 1} ({cur[i - 1]['type']})"
        elif i + 1 < n and cur[i + 1].get("type") in MEDIA and _carry(s, cur[i + 1]):
            cur[i + 1]["at"] = s["at"]
            tgt, how = i + 1, f"kéo cảnh {i + 1} ({cur[i + 1]['type']}) lùi về at={s['at']!r}"
        else:
            stuck.add(id(s))
            continue
        log.append(f"cảnh {i} ({s['type']}) dài {span:.2f}s < {SP.MIN_SHOT_S:g}s: {how}")
        del cur[i]
    t0s = [0.0 if i == 0 else A(s["at"]) for i, s in enumerate(cur)]
    unresolved = [f"cảnh {i} ({s.get('type')}) dài {(t0s[i + 1] if i + 1 < len(cur) else dur) - t0s[i]:.2f}s < {SP.MIN_SHOT_S:g}s, không gộp được"
                  for i, s in enumerate(cur)
                  if s.get("type") not in ("chapter", "pano", "endcard")
                  and (t0s[i + 1] if i + 1 < len(cur) else dur) - t0s[i] < SP.MIN_SHOT_S]
    return cur, log, unresolved

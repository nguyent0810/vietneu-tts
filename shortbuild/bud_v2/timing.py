"""Mốc thời gian của Short v2: nối giọng TTS có khe, mốc từng từ, lịch cảnh theo câu/từ (phần thuần, có test)."""
from __future__ import annotations

import itertools
import math
import re

import numpy as np

_MARK = re.compile(r"\*\*(.+?)\*\*")


def parse_line(line: str) -> list[dict]:
    """Tách câu thành từ; từ nằm trong **…** là từ khoá (tô vàng). Trả [{"w": "voi", "kw": True}, ...]."""
    out: list[dict] = []
    pos = 0
    glue = False   # đoạn chữ ngay sau ** không cách (vd "**phép lạ**.") dính vào từ trước
    for m in [*_MARK.finditer(line), None]:
        chunk = line[pos:m.start() if m else len(line)]
        toks = chunk.split()
        if glue and toks and not chunk[:1].isspace() and out:
            out[-1]["w"] += toks.pop(0)
        out += [{"w": w, "kw": False} for w in toks]
        if m is None:
            break
        kws = m.group(1).split()
        if out and kws and m.start() > 0 and not line[m.start() - 1].isspace():
            out[-1]["w"] += kws.pop(0)
            out[-1]["kw"] = True
        out += [{"w": w, "kw": True} for w in kws]
        pos, glue = m.end(), True
    return out


def plain(line: str) -> str:
    return " ".join(w["w"] for w in parse_line(line))


def stitch(audio: np.ndarray, sr: int, segments: list[dict], gaps: tuple[float, float]) -> tuple[np.ndarray, list[dict]]:
    """Cắt từng câu theo manifest TTS rồi nối lại với khe cố định (câu 1 -> gaps[0], các câu sau -> gaps[1]).
    Cùng cách làm của lô r1023–r1026 (build_r1026.tts), tách ra để test được. Trả (âm thanh, segments mới)."""
    out, segs, t = [], [], 0.0
    for k, s in enumerate(segments):
        chunk = audio[int(s["start"] * sr): int(s["end"] * sr)]
        segs.append({"start": round(t, 3), "end": round(t + len(chunk) / sr, 3), "text": s.get("text", "")})
        out.append(chunk)
        t += len(chunk) / sr
        if k < len(segments) - 1:
            g = gaps[0] if k == 0 else gaps[1]
            out.append(np.zeros((round(g * sr),) + chunk.shape[1:], dtype=audio.dtype))
            t += round(g * sr) / sr
    return (np.concatenate(out) if out else audio[:0]), segs


def word_timeline(lines: list[str], segments: list[dict], *, offset: float = 0.0, env=None, hop: float = 0.005) -> list[dict]:
    """Mốc từng từ: mỗi câu chia theo năng lượng thật (hf_align.word_times) nếu có env, không thì theo số âm tiết.
    Trả [{"line", "i", "w", "kw", "t0", "t1"}] đã cộng `offset` (độ trễ giọng)."""
    import hf_align
    if len(lines) != len(segments):
        raise ValueError(f"số câu ({len(lines)}) khác số segment TTS ({len(segments)})")
    words = []
    for li, (line, seg) in enumerate(zip(lines, segments)):
        toks = parse_line(line)
        weights = [hf_align.token_weight(t["w"]) for t in toks]
        if env is not None:
            times = hf_align.word_times(env, hop, seg["start"], seg["end"], weights)
        else:
            times = hf_align._proportional(seg["start"], seg["end"], weights)
        for i, (tok, (t, d)) in enumerate(zip(toks, times)):
            words.append({"line": li, "i": i, "w": tok["w"], "kw": tok["kw"],
                          "t0": round(t + offset, 3), "t1": round(t + d + offset, 3)})
    return words


def line_spans(words: list[dict]) -> list[tuple[float, float]]:
    """(đầu, cuối) của từng câu theo mốc từ."""
    spans: dict[int, list[float]] = {}
    for w in words:
        a = spans.setdefault(w["line"], [w["t0"], w["t1"]])
        a[0], a[1] = min(a[0], w["t0"]), max(a[1], w["t1"])
    return [tuple(spans[k]) for k in sorted(spans)]


def _norm_tok(s: str) -> str:
    return re.sub(r"[^\w]", "", s.lower(), flags=re.UNICODE)


def anchor_time(words: list[dict], at: dict) -> float:
    """Giây bắt đầu của mốc cảnh: từ thứ `word` của câu `line`, hoặc từ đầu tiên khớp `cue` trong câu đó."""
    in_line = [w for w in words if w["line"] == at["line"]]
    if not in_line:
        raise ValueError(f"không có câu {at['line']}")
    if at.get("cue"):
        cue = [_norm_tok(x) for x in at["cue"].split()]
        toks = [_norm_tok(w["w"]) for w in in_line]
        for i in range(len(toks) - len(cue) + 1):
            if toks[i:i + len(cue)] == cue:
                return in_line[i]["t0"]
        raise ValueError(f"không thấy cue {at['cue']!r} trong câu {at['line']}")
    if at["word"] >= len(in_line):
        raise ValueError(f"câu {at['line']} chỉ có {len(in_line)} từ, mốc từ {at['word']}")
    return in_line[at["word"]]["t0"]


ALT_MOTION = {"push_in": "pan_left", "pull_out": "pan_right", "pan_left": "push_in", "pan_right": "pull_out",
              "tilt_up": "push_in", "tilt_down": "pull_out", "punch_in": "pan_right"}


def schedule_scenes(scenes: list[dict], words: list[dict], card_start: float, *, end: float | None = None,
                    max_scene: float = 4.5, min_scene: float = 1.0, whoosh_every: int = 3) -> list[dict]:
    """Lịch cảnh: cảnh i chạy từ mốc của nó tới mốc cảnh sau; cảnh đầu luôn từ 0; cảnh cuối tới lúc thẻ kết.
    Cảnh dài hơn `max_scene` được tách đều thành nhiều khung (cùng ảnh, đổi chuyển động: "reframe") để không cảnh
    nào quá 5 s. Mốc lùi/trùng hoặc cảnh ngắn hơn `min_scene` -> ValueError (spec sai, không tự đoán).
    Chuyển cảnh "auto": whip ở lần cắt 1, 1+N, 1+2N… (N = `whoosh_every`; 1 = mọi lần, 0 = không whip).
    Câu cuối ngắn làm mốc cảnh cuối rơi sát/sau lúc thẻ kết hiện: nếu có `end` (hết video) thì cảnh cuối thành nền
    của thẻ kết (`under_card`), chạy tới `end`, thay vì văng lỗi cảnh 0 s."""
    if not scenes:
        raise ValueError("không có cảnh")
    starts = [0.0] + [anchor_time(words, sc["at"]) for sc in scenes[1:]]
    bounds = starts + [card_start]
    if end is not None and len(scenes) > 1 and starts[-1] > card_start - min_scene and end - starts[-1] >= min_scene:
        bounds[-1] = end
    for i in range(len(scenes)):
        if bounds[i + 1] - bounds[i] < min_scene:
            raise ValueError(f"cảnh {i + 1} chỉ {bounds[i + 1] - bounds[i]:.2f} s (< {min_scene} s) — dời mốc 'at'")
    out: list[dict] = []
    for i, sc in enumerate(scenes):
        t0, t1 = bounds[i], bounds[i + 1]
        n = max(1, math.ceil((t1 - t0) / max_scene - 1e-9))
        step = (t1 - t0) / n
        motion = sc.get("motion", "push_in")
        for k in range(n):
            item = {**{k2: v for k2, v in sc.items() if k2 not in ("at", "overlays")}, "src_index": i,
                    "reframe": k > 0, "motion": motion if k % 2 == 0 else ALT_MOTION.get(motion, "push_in"),
                    "t0": round(t0 + k * step, 3), "t1": round(t1, 3) if k == n - 1 else round(t0 + (k + 1) * step, 3)}
            if k > 0:
                item["transition"] = "cut"      # khung reframe cùng ảnh: không whip/whoosh giữa ảnh
            if t1 > card_start + 1e-6:
                item["under_card"] = True
            out.append(item)
    cut_no = 0
    for j, sc in enumerate(out):
        if j == 0:
            sc["transition"] = "cut"
            continue
        if sc.get("reframe"):
            sc["transition"] = "cut"        # reframe cùng ảnh không phải lần chuyển cảnh thật: không tính lượt whip
            continue
        cut_no += 1
        tr = sc.get("transition", "auto")
        if tr == "auto":
            tr = "whip" if (whoosh_every and (cut_no - 1) % whoosh_every == 0) else "cut"
        sc["transition"] = tr
    return out


OVERLAY_MIN_S = 0.5     # nét vẽ hiện ít nhất chừng này trước lần cắt kế tiếp


def overlays_timeline(spec_scenes: list[dict], scheduled: list[dict], words: list[dict], card_start: float) -> list[dict]:
    """Nét vẽ đè theo giây tuyệt đối. Mốc: giây trong cảnh / cue kể từ đầu cảnh / mốc từ. Nét hiện tới lần cắt kế tiếp
    (hết khung đang chiếu, kể cả khung reframe) hoặc `hold` giây nếu sớm hơn; không bao giờ đè thẻ kết.
    Mốc rơi ngoài cảnh, hoặc còn < OVERLAY_MIN_S trước lần cắt -> ValueError (spec sai, không tự đoán).
    Trả [{"type", "t0", "t1", "scene", "n", ...hình học}] xếp theo t0."""
    out = []
    for i, sc in enumerate(spec_scenes):
        ovs = sc.get("overlays") or []
        if not ovs:
            continue
        items = [x for x in scheduled if x["src_index"] == i]
        s0, s1 = items[0]["t0"], min(items[-1]["t1"], card_start)
        for n, ov in enumerate(ovs):
            at, where = ov["at"], f"cảnh {i + 1} nét {n + 1}"
            if "sec" in at:
                t = s0 + at["sec"]
            elif "line" in at:
                t = anchor_time(words, at)
            else:
                # so theo t0 làm tròn 3 chữ số như s0/s1 (schedule_scenes); bỏ token rỗng (dấu câu rời, "—", "…")
                cue = [c for c in (_norm_tok(x) for x in at["cue"].split()) if c]
                pairs = [(tok, w) for w in words if s0 - 1e-6 <= round(w["t0"], 3) < s1 - 1e-6
                         for tok in [_norm_tok(w["w"])] if tok]
                toks, ws = [p[0] for p in pairs], [p[1] for p in pairs]
                hit = next((k for k in range(len(toks) - len(cue) + 1) if toks[k:k + len(cue)] == cue), None) if cue else None
                if hit is None:
                    raise ValueError(f"{where}: không thấy cue {at['cue']!r} trong lời đọc của cảnh")
                t = ws[hit]["t0"]
            t = round(t, 3)
            frame = next((x for x in items if x["t0"] - 1e-6 <= t < x["t1"]), None)
            if frame is None or t > s1 - OVERLAY_MIN_S + 1e-6:
                raise ValueError(f"{where}: mốc {t:.2f} s ngoài cảnh ({s0:.2f}–{s1:.2f} s) hoặc sát thẻ kết")
            t1 = min(frame["t1"], card_start)
            if ov.get("hold") is not None:
                t1 = min(t1, t + float(ov["hold"]))
            if t1 - t < OVERLAY_MIN_S - 1e-6:
                raise ValueError(f"{where}: chỉ hiện {t1 - t:.2f} s trước lần cắt (< {OVERLAY_MIN_S} s) — dời mốc 'at'")
            item = {k: v for k, v in ov.items() if k not in ("at", "hold", "point", "r")}
            item.update(t0=t, t1=round(t1, 3), scene=i, n=n)
            out.append(item)
    out.sort(key=lambda o: (o["t0"], o["scene"], o["n"]))
    return out


def labels_timeline(scenes: list[dict]) -> list[dict]:
    """Nhãn pill theo đoạn: cảnh có `label` mở đoạn mới, cảnh không ghi thì giữ nhãn trước. Trả [{"text", "t0", "t1"}]."""
    runs: list[dict] = []
    active: dict | None = None          # đoạn nhãn đang mở; label "" đóng lại (ẩn pill)
    for sc in scenes:
        lab = sc.get("label")
        if lab is None:
            if active is not None:
                active["t1"] = sc["t1"]
            continue
        lab = lab.strip()
        if not lab:
            active = None
        elif active is not None and active["text"] == lab and abs(active["t1"] - sc["t0"]) < 1e-6:
            active["t1"] = sc["t1"]
        else:
            active = {"text": lab, "t0": sc["t0"], "t1": sc["t1"]}
            runs.append(active)
    return runs


def sentence_gaps(spans: list[tuple[float, float]], *, pad: float = 0.04, min_len: float = 0.08) -> list[tuple[float, float]]:
    """Khe giữa các câu (bỏ `pad` hai đầu) để đo nền nhạc; khe ngắn hơn `min_len` bỏ qua."""
    out = []
    for (_, e), (s, _) in itertools.pairwise(spans):
        a, b = e + pad, s - pad
        if b - a >= min_len:
            out.append((round(a, 3), round(b, 3)))
    return out

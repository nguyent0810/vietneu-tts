"""Nhạc theo kịch bản cho Long (opt-in: spec "bgm_source": "score").

Thay vì mỗi chương một bài cố định, mỗi ô nhạc nền của chương được SINH RIÊNG theo đúng độ dài và theo mạch kể:
  1. Một chủ đề (motif + chủ âm) cho cả video, sinh tất định theo topic; lead nói trọn motif ở cold open, khoảng 50% và kết.
  2. Đường cường độ: nhạc dâng dần ~20 s trước mỗi câu đỉnh, im (còn drone rất nhỏ) quanh câu đỉnh, vào lại nhẹ rồi dâng lại.
  3. Riser/stinger ngắn tại mốc sốc (slam, flash_white, cards zeroAt, seismo), đổi năm, lật bài; tối đa 1 lần / 90 s mỗi chương;
     trùng tiếng động `sfx_long` cùng mốc thì chỉ giữ riser (kết thúc trước tiếng động), stinger nhẹ (năm, lật bài) bỏ hẳn.
Mốc lấy từ chính danh sách cảnh đã plan (cùng nguồn với transitions v2 / cine_auto): type slam/question/cards/seismo,
transition_in == flash_white, reveal/shock, năm đổi giữa hai cảnh (cine_auto.scene_years).

Có thư viện mẫu (fetch_samples.py): lead/riser/stinger bằng nhạc cụ thật (orch.py). Không có: engine tổng hợp cũ + stinger
tổng hợp; đường cường độ, im lặng quanh câu đỉnh và vị trí stinger vẫn đúng, nhưng không có motif chung.
Ràng buộc đầu ra: đỉnh <= -1 dBFS, dải 1-4 kHz thưa (lọc 1,3 kHz), mức nhạc dưới giọng do build_long.mix_chapter lo (ducking như cũ).
Bật: spec "bgm_source": "score" (variety.resolve_bgm đặt tên file giả; build_long.score_items sinh file thật lúc html).
Chạy tay một plan: python motion/bgm/score.py plan.json out.wav.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from scipy import signal

try:
    from . import gen, orch
except ImportError:      # chạy trực tiếp từ motion/bgm
    import gen
    import orch
SR = gen.SR

MIN_GAP = 90.0            # stinger/riser: tối đa 1 lần mỗi 90 s (mỗi chương)
SFX_WINDOW = 0.6          # tiếng động nặng của sfx_long trong +-0.6 s quanh mốc = trùng
RAMP = 20.0               # nhạc dâng trước câu đỉnh
DROP_FLOOR = 0.05         # còn drone rất nhỏ khi im
SLAM_DUCK = 1.1           # build_long đã hạ nhạc [at-1.0-0.1, at+0.4] cho slam: riser kết thúc đúng chỗ đó
MOOD_BASE = {"dark_tension": .62, "epic_reveal": .7, "investigative": .5, "melancholy": .38, "wonder": .45, "warm": .4}
PRIORITY = {"shock": 3, "year": 2, "flip": 1}


# ---------------------------------------------------------------- chủ đề
def theme(topic: str) -> dict:
    """Chủ đề nhạc của video: chủ âm + hai motif (bước theo bậc thang, độ dài theo phách). Tất định theo topic."""
    rng = gen._rng("score-theme", topic)
    root_pc = int(rng.integers(0, 12))
    m1, m2 = orch._make_motif(rng, .5), orch._make_motif(rng, .5)
    return {"root_pc": root_pc, "motif": [[int(s) for s in m1[0]], [float(d) for d in m1[1]]],
            "motif2": [[int(s) for s in m2[0]], [float(d) for d in m2[1]]]}


# ---------------------------------------------------------------- mốc từ cảnh
def sfx_hits(scenes: list) -> list[float]:
    """Các thời điểm tiếng động NẶNG (boom/thud lớn) mà sfx_long.build đặt, để stinger né."""
    hits = []
    for s in scenes:
        ty, t0 = s.get("type"), s.get("t0", 0.0)
        if ty == "slam" and "at" in s:
            hits.append(s["at"] + .05)
        elif ty == "chapter":
            hits.append(t0 + .05)
        elif ty == "seismo" and s.get("hitAt") is not None:
            hits.append(s["hitAt"])
        elif ty == "cards":
            for k in ("zeroAt", "sumAt"):
                if s.get(k) is not None:
                    hits.append(s[k] + .05)
        elif ty == "memorial":
            hits.append(t0 + .2)
        elif ty == "calendar" and s.get("endAt") is not None:
            hits.append(s["endAt"])
        elif ty == "counter" and s.get("until") is not None:
            hits.append(s["until"])
        elif ty == "split" and s.get("sign") and s.get("signAt") is not None:
            hits.append(s["signAt"] + .05)
        if s.get("stamp"):
            hits.append(s["stamp"]["at"] + .16)
        for q in s.get("sfx") or []:
            if q.get("k") in ("boom", "gavel", "bell", "slap", "thud"):
                hits.append(q["at"])
    return sorted(hits)


def _years(scene):
    try:
        from cine_auto import scene_years
    except ImportError:
        return []
    return scene_years(scene)


def raw_cues(scenes: list) -> list[dict]:
    """Ứng viên cue từ danh sách cảnh (thời gian trong chương). Chưa lọc 90 s / trùng sfx."""
    out, last_year, prev = [], None, None
    for s in scenes:
        ty, t0, t1 = s.get("type"), s.get("t0", 0.0), s.get("t1", 0.0)
        if ty == "slam" and "at" in s:
            out.append(dict(kind="shock", t=s["at"], reason="câu đỉnh (slam)", peak=True, slam=True))
        elif ty == "question":
            out.append(dict(kind="silence", t=t0, t_end=t1, reason="câu hỏi treo (nhạc im)", peak=True))
        elif ty == "seismo" and s.get("hitAt") is not None:
            out.append(dict(kind="shock", t=s["hitAt"], reason="cú chấn (seismo)", peak=True))
        elif ty == "cards":
            fl = s.get("flips") or []
            if fl:
                out.append(dict(kind="flip", t=fl[0], reason="lật bài", peak=False))
            if s.get("zeroAt") is not None:
                out.append(dict(kind="shock", t=s["zeroAt"], reason="bài cuối về 0", peak=True))
        if s.get("transition_in") == "flash_white" or s.get("reveal") or s.get("shock") or (prev and prev.get("type") in ("slam", "question") and ty in ("photo", "print", "split")):
            if ty not in ("slam", "question"):
                out.append(dict(kind="shock", t=t0, reason="mốc sốc (flash/reveal sau câu đỉnh)", peak=True))
        ys = _years(s)
        if ys:
            if last_year is not None and ys[0] != last_year:
                out.append(dict(kind="year", t=t0, reason=f"đổi năm {last_year} -> {ys[0]}", peak=False))
            last_year = ys[-1]
        prev = s
    return out


def plan_cues(scenes: list, dur: float) -> tuple[list[dict], list[dict]]:
    """Trả (cues giữ lại, bị bỏ kèm lý do). Cue giữ lại: kind, t, reason, peak, hit (có stinger), riser (giây), riser_end, sfx_conflict."""
    hits = sfx_hits(scenes)
    cand = [c for c in raw_cues(scenes) if 0.5 <= c["t"] <= dur - 0.5]
    keep, skipped = [], []
    stingers = sorted((c for c in cand if c["kind"] != "silence"), key=lambda c: (-PRIORITY[c["kind"]], c["t"]))
    for c in stingers:
        conflict = next((h for h in hits if -SFX_WINDOW <= h - c["t"] <= SFX_WINDOW), None)
        if any(abs(c["t"] - k["t"]) < MIN_GAP for k in keep):
            skipped.append({**c, "skip": f"cách cue khác < {MIN_GAP:.0f} s"})
            continue
        if conflict is not None and c["kind"] != "shock":
            skipped.append({**c, "skip": "trùng tiếng động sfx_long"})
            continue
        c = dict(c, sfx_conflict=conflict is not None, hit=conflict is None)
        if c["kind"] == "shock":
            c["riser"] = 2.0 if c.get("slam") else 2.5
            if c.get("slam"):
                c["riser_end"] = round(c["t"] - SLAM_DUCK, 3)
            else:
                c["riser_end"] = round(min(c["t"], conflict if conflict is not None else c["t"]) - .12, 3)
        else:
            c["riser"] = 0.0
        keep.append(c)
    keep += [dict(c) for c in cand if c["kind"] == "silence"]
    keep.sort(key=lambda c: c["t"])
    return keep, skipped


# ---------------------------------------------------------------- cường độ / im lặng / motif
def _ss(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def intensity_curve(dur: float, mood: str, cues: list, step: float = .5) -> np.ndarray:
    base = MOOD_BASE.get(mood, .5)
    t = np.arange(int(dur / step) + 2) * step
    x = t / max(dur, 1)
    cur = base * (.85 + .15 * np.sin(np.pi * np.clip(x, 0, 1)))
    peaks = sorted(c["t"] for c in cues if c.get("peak"))
    for p in peaks:                      # sau câu đỉnh: tụt rồi dâng lại (nhạc "vào lại sau khi chuyển hướng")
        cur = np.where(t > p, cur * (.5 + .5 * _ss((t - p) / 10.0)), cur)
    for p in peaks:                      # trước câu đỉnh: dâng dần
        top = min(1.0, base + .35)
        cur = np.where((t >= p - RAMP) & (t <= p), np.maximum(cur, base + (top - base) * _ss((t - (p - RAMP)) / RAMP)), cur)
    return np.clip(cur, .12, 1.0)


def dropouts(cues: list) -> list[tuple[float, float]]:
    out = []
    for c in cues:
        if c["kind"] != "shock":
            continue
        a = c["t"] - SLAM_DUCK if c.get("slam") else c.get("riser_end", c["t"] - .12)
        out.append((round(a, 3), round(c["t"] + 1.2, 3)))
    return out


def motif_times(dur: float, index: int, count: int, offset: float, total: float, cues: list) -> list[float]:
    """Giây (trong chương) lead nói motif: cold open (chương đầu), khoảng 50% video, kết (chương cuối)."""
    out = []
    if index == 0 and dur >= 20:
        out.append(3.0)
    mid = total * .5
    if total > 0 and offset <= mid < offset + dur:
        t = mid - offset
        after = [c["t"] + 2.0 for c in cues if c.get("peak") and abs(c["t"] + 2.0 - t) <= 30]     # tựa vào chỗ vào lại sau câu đỉnh
        if after:
            t = min(after, key=lambda a: abs(a - t))
        out.append(t)
    if index == count - 1:
        out.append(dur - 40.0)
    return sorted({round(float(np.clip(t, 3.0, max(3.0, dur - 12.0))), 2) for t in out if dur >= 20})


def plan_item(topic: str, mood: str, scenes: list, dur: float, start: float, end: float, index: int, count: int, offset: float, total: float) -> dict:
    """Plan một ô nhạc [start, end) của chương; mọi giây trong plan tính từ đầu ô. Trả dict JSON được."""
    cues, skipped = plan_cues(scenes, dur)
    L = end - start

    def inside(t):
        return start - 1e-6 <= t <= end

    def rebase(c):
        return dict(c, t=round(c["t"] - start, 3), **{k: round(c[k] - start, 3) for k in ("riser_end", "t_end") if k in c})

    sel = [rebase(c) for c in cues if inside(c["t"])]
    skipped = [rebase(c) for c in skipped if inside(c["t"])]
    motifs = [round(t - start, 2) for t in motif_times(dur, index, count, offset, total, cues) if start <= t <= end - 8]
    drops = dropouts(sel)
    # motif không được rơi vào chỗ nhạc im quanh câu đỉnh: dời sang ngay sau lúc nhạc vào lại
    motifs = [next((round(z + .6, 2) for a, z in drops if a - .3 <= t <= z + .5), t) for t in motifs]
    return {"topic": topic, "mood": mood, "seconds": round(L, 3), "cues": sel, "skipped": skipped, "drops": drops,
            "motif_at": motifs, "theme": theme(topic)}


# ---------------------------------------------------------------- sinh âm thanh
def _synth_cues(cues: list, N: int, root_pc: int, seed: str) -> np.ndarray:
    """Stem riser/stinger bằng tổng hợp (khi không có thư viện mẫu)."""
    rng = gen._rng("score-cue", seed)
    buf = np.zeros((2, N + 6 * SR))
    f0 = gen._hz(36 + root_pc)
    for c in cues:
        t, kind = c["t"], c["kind"]
        rd = c.get("riser") or 0
        if rd > 0 and c.get("riser_end", t) - rd >= 0:
            a = int((c["riser_end"] - rd) * SR)
            n = int(rd * SR)
            tt = np.arange(n) / SR
            env = (tt / rd) ** 2
            sweep = np.sin(2 * np.pi * np.cumsum(f0 * 2 * (1 + tt / rd * .5)) / SR)
            noise = signal.sosfilt(signal.butter(2, [200, 1100], "bandpass", fs=SR, output="sos"), rng.standard_normal(n)) * .6
            w = (sweep * .7 + noise) * env * .6
            buf[:, a:a + n] += w[None, :]
        if not c.get("hit", True):
            continue
        if kind == "shock":
            gen._thump(buf, t, f0 * .9, 1.0, rng)
            gen._pluck(buf, t, f0 * 2, .9, 1.6, rng)
        elif kind == "year":
            gen._pluck(buf, t, f0 * 4, .5, 1.4, rng)
            gen._pluck(buf, t + .22, f0 * 6, .35, 1.2, rng)
        elif kind == "flip":
            for k, r in enumerate((4, 5, 6)):
                gen._pluck(buf, t + .09 * k, f0 * r, .35, .7, rng)
    return buf


def generate(plan: dict, engine: str = "auto") -> tuple[np.ndarray, str]:
    """(audio (2, N) float32 @48k, engine thực dùng 'orch'|'synth')."""
    mood = plan["mood"]
    secs = max(20.0, float(plan["seconds"]))
    N = int(round(secs * SR))
    seed = f"{plan['topic']}:score:{mood}"
    cues = plan["cues"]
    use = gen.engine_for(engine)
    step = .5
    cur = intensity_curve(secs, mood, cues, step)
    if use == "orch":
        score = {"theme": plan["theme"], "curve": (step, cur), "motif_at": plan["motif_at"]}
        x = orch._master(orch.render(mood, secs, seed, score), secs, .8, 2.5)
    else:
        mix, _ = gen._synth("dark_tension" if mood == "epic_reveal" else mood, secs, seed)
        x = gen._master(mix, 0.8)
    # đường cong cường độ (chỉ hạ, không đẩy lên) + im lặng quanh câu đỉnh
    tt = np.arange(N) / SR
    g = 10 ** (-9.0 * (1 - np.interp(tt, np.arange(len(cur)) * step, cur)) / 20)
    for a, z in plan["drops"]:
        d = np.interp(tt, [a - .12, a, z, z + 1.2], [1, DROP_FLOOR, DROP_FLOOR, 1])
        g = g * d
    x = (x[:, :N] * g[None, :]).astype(np.float64)
    # stem riser/stinger: qua lowpass dải giọng, đỉnh ~ -10 dBFS (nhỏ hơn đỉnh nhạc)
    if cues:
        if use == "orch":
            stem = orch.render_cues(mood, secs, seed, cues, plan["theme"])[:, :N]
        else:
            stem = _synth_cues(cues, N, plan["theme"]["root_pc"], seed)[:, :N]
        lp = signal.butter(4, 1300, "lowpass", fs=SR, output="sos")
        stem = signal.sosfilt(lp, signal.sosfilt(signal.butter(2, 40, "highpass", fs=SR, output="sos"), stem, axis=1), axis=1)
        pk = float(np.abs(stem).max())
        if pk > 1e-6:
            stem *= 10 ** (-10 / 20) / pk
        x = x + stem
    lim = 10 ** (gen.PEAK_LIMIT_DB / 20)
    pk = float(np.abs(x).max())
    if pk > lim:
        x = x * (lim / pk)
    return x.astype(np.float32), use


def plan_hash(plan: dict) -> str:
    return hashlib.sha256(json.dumps(plan, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def build_item(plan: dict, dst: Path, meta_dir: Path) -> str:
    """Ghi dst (wav) nếu chưa có bản đúng plan; ghi .gen.json (cho credit mô tả) vào meta_dir. Trả engine."""
    dst = Path(dst)
    sidecar = dst.with_suffix(".score.json")
    h = plan_hash(plan)
    if dst.exists() and sidecar.exists() and json.loads(sidecar.read_text(encoding="utf-8")).get("hash") == h:
        return json.loads(sidecar.read_text(encoding="utf-8")).get("engine", "synth")
    audio, eng = generate(plan)
    gen.write_wav(dst, audio)
    sidecar.write_text(json.dumps({"hash": h, "engine": eng, "plan": plan}, ensure_ascii=False, indent=1), encoding="utf-8")
    meta_dir = Path(meta_dir)
    meta_dir.mkdir(parents=True, exist_ok=True)
    (meta_dir / (dst.stem + ".gen.json")).write_text(json.dumps({"mood": plan["mood"], "seed": f"{plan['topic']}:score", "engine": eng, "seconds": plan["seconds"], "score": True}), encoding="utf-8")
    return eng


def is_score(file: str) -> bool:
    import re
    return bool(re.fullmatch(r"gen_[a-z_]+_sc[0-9a-f]{8}\.wav", Path(file).name))


def score_name(mood_gen: str, topic: str, chapter: str, k: int) -> str:
    return f"gen_{mood_gen}_sc{hashlib.md5(f'{topic}|{chapter}|{k}|score'.encode()).hexdigest()[:8]}.wav"


def cue_report(plan: dict, offset: float = 0.0) -> list[dict]:
    """Danh sách cue dạng phẳng (giây tuyệt đối trong video/đoạn, loại, lý do) để soát bằng mắt."""
    out = []
    for c in plan["cues"]:
        row = {"giay": round(c["t"] + offset, 2), "loai": c["kind"], "ly_do": c["reason"]}
        if c["kind"] != "silence":
            row.update(riser=round(c.get("riser", 0), 1), stinger=bool(c.get("hit")), trung_sfx=bool(c.get("sfx_conflict")))
        out.append(row)
    out += [{"giay": round(t + offset, 2), "loai": "motif", "ly_do": "chủ đề nhạc của video"} for t in plan["motif_at"]]
    out += [{"giay": round(a + offset, 2), "loai": "im", "ly_do": f"nhạc im đến {z + offset:.1f} s quanh câu đỉnh"} for a, z in plan["drops"]]
    out += [{"giay": round(c["t"] + offset, 2), "loai": "bo_qua:" + c["kind"], "ly_do": c["skip"]} for c in plan["skipped"]]
    return sorted(out, key=lambda r: r["giay"])


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Sinh một ô nhạc theo kịch bản từ plan JSON (kết quả plan_item)")
    ap.add_argument("plan")
    ap.add_argument("out")
    ap.add_argument("--engine", choices=("auto", "orch", "synth"), default="auto")
    a = ap.parse_args(argv)
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    audio, eng = generate(plan, a.engine)
    gen.write_wav(a.out, audio)
    print(a.out, eng, gen.measure(audio))
    return 0


if __name__ == "__main__":
    sys.exit(main())

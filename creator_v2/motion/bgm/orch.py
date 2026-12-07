"""Phối khí nhạc nền bằng nhạc cụ thật: Claude soạn nốt (hợp âm, motif, bass, nhịp) bằng code, tất định theo seed,
rồi phát lại qua mẫu âm thanh VSCO-2 Community Edition (CC0, xem LICENSES.md; tải bằng fetch_samples.py).

Không cần fluidsynth/sfizz: bộ phát mẫu tự viết (đổi cao độ bằng nội suy, lặp mẫu dài có crossfade, reverb tổng hợp).
Lớp đệm (pad tổng hợp của gen.py) vẫn nằm dưới cùng; thiếu thư viện mẫu thì gen.generate() rơi về engine cũ.

Mood: melancholy | wonder | dark_tension | investigative | warm | epic_reveal.
Mỗi seed rút: thang, tông, tempo, nhịp (3/4 hoặc 4/4), nhạc cụ chính, tiến trình hợp âm, motif, hình thức bài, mẫu nhịp.
"""
import json
import re
from pathlib import Path

import numpy as np
from scipy import signal

try:
    from . import gen
except ImportError:       # chạy trực tiếp từ motion/bgm
    import gen
SR, SCALES, _hz, _rng = gen.SR, gen.SCALES, gen._hz, gen._rng

SAMPLES = Path(__file__).resolve().parents[2] / "output" / "music" / "_samples" / "vsco2ce"
ORCH_MOODS = ("melancholy", "wonder", "dark_tension", "investigative", "warm", "epic_reveal")
SRC_SR = 44100

_NOTE = re.compile(r"(?<![A-Za-z])([A-G])(#?)(\d)(?!\d)")
_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}

# instrument -> (thư mục, regex tên file (nhóm n = nốt hoặc 'v' = lớp lực), loại, hệ số mức)
INST = {
    "piano":      ("Keys/Upright Nr1", r"UR1_(?P<n>[A-G]#?\d)_(?P<v>pp|mf|f)_RR1", "pluck", 1.0),
    "flute":      ("Woodwinds/Flute/susvib", r"LDFlute_susvib_(?P<n>[A-G]#?\d)_v1_1", "sus", 0.9),
    "flute_stac": ("Woodwinds/Flute/stac", r"LDFlute_stac_(?P<n>[A-G]#?\d)_(?P<v>v1|v2)_rr1", "pluck", 0.9),
    "violins":    ("Strings/Violin Section/susVib", r"VlnEns_susVib_(?P<n>[A-G]#?\d)_v1", "sus", 0.8),
    "cello":      ("Strings/Cello Section/susvib", r"susvib_(?P<n>[A-G]#?\d)_v1_1", "sus", 0.9),
    "cello_pizz": ("Strings/Cello Section/pizzT", r"pizzT_(?P<n>[A-G]#?\d)_v1_RR1", "pluck", 1.0),
    "bass_pizz":  ("Strings/Solo Contrabass/Pizz", r"BKCtbss_Pizz_(?P<n>[A-G]#?\d)_v1_rr1", "pluck", 1.1),
    "violin_pizz": ("Strings/Violin Section/Pizz", r"VlnEns_Pizz_(?P<n>[A-G]#?\d)_v1_rr1", "pluck", 0.9),
    "harp":       ("Strings/Harp", r"KSHarp_(?P<n>[A-G]#?\d)_(?:mf|mp|f)", "pluck", 0.8),
    "glock":      ("Percussion/Glock", r"glock_medium_(?P<n>[A-G]#?\d)", "pluck", 0.5),
}
PERC = {   # không cao độ: các file theo thứ tự nhẹ -> mạnh
    "timpani": ("Percussion/Timpani", r"Timpani(?P<d>\d)_Hit_v(?P<v>[13])_rr1_Sum", 0.8),
    "bdrum": ("VSCO 1 Percussion/drums/bass", r"bdrum_(?:pp|p|mp|f)_1|bdrum_muted_mp_1", 0.7),
    "tenor": ("VSCO 1 Percussion/drums/tenor/tenor_lower", r"tenor_(?:pp|mf|f)_1", 0.5),
    "shaker": ("VSCO 1 Percussion/varWood/Camo's Shaker", r"shake\d", 0.35),
    "tick": ("VSCO 1 Percussion/varWood", r"claves_mf|wood_click_pp_1|wood_click_f|tambourine_up_2|tambourine_down_2", 0.3),
}

BAND_GOAL_DB = -15.0
_cache: dict = {}


def available() -> bool:
    return SAMPLES.is_dir() and all((SAMPLES / d).is_dir() for d, *_ in list(INST.values()) + list(PERC.values()))


def _midi(note: str) -> int:
    m = _NOTE.fullmatch(note)
    return 12 * (int(m.group(3)) + 1) + _PC[m.group(1)] + (1 if m.group(2) else 0)


def _load(path: Path) -> np.ndarray:
    import soundfile as sf
    x, sr = sf.read(str(path), dtype="float32")
    x = x.T if x.ndim > 1 else np.stack([x, x])
    if x.shape[0] == 1:
        x = np.repeat(x, 2, axis=0)
    if sr != SR:
        x = signal.resample_poly(x, SR // np.gcd(SR, sr), sr // np.gcd(SR, sr), axis=1).astype(np.float32)
    pk = float(np.abs(x).max()) or 1.0
    on = int(np.argmax(np.abs(x).max(axis=0) > 0.01 * pk))      # cắt khoảng lặng đầu
    x = x[:, max(0, on - 24):]
    return (x * (0.6 / pk)).astype(np.float32)


def _f0_low(x: np.ndarray) -> float:
    """Cao độ gần đúng (Hz) của mẫu trống định âm (đỉnh phổ 50-260 Hz sau 0.1 s)."""
    seg = x.mean(axis=0)[int(.1 * SR):int(1.6 * SR)]
    sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 1 << 19))
    f = np.fft.rfftfreq(1 << 19, 1 / SR)
    m = (f > 50) & (f < 260)
    return float(f[m][np.argmax(sp[m])])


def _bank(inst: str):
    """Pitched: danh sách (midi, lớp, mảng). Perc: danh sách mảng theo thứ tự file."""
    if inst in _cache:
        return _cache[inst]
    if inst in INST:
        d, rx, _, _ = INST[inst]
        out = []
        for p in sorted((SAMPLES / d).glob("*.wav")):
            m = re.fullmatch(rx, p.stem)
            if m:
                out.append((_midi(m.group("n")), (m.groupdict().get("v") or ""), _load(p)))
        # quy lớp lực về thứ tự nhẹ -> mạnh
        order = {"pp": 0, "mf": 1, "f": 2, "v1": 0, "v2": 1, "": 0}
        out = [(n, order.get(v, 0), a) for n, v, a in out]
    else:
        d, rx, _ = PERC[inst]
        out = []
        for p in sorted((SAMPLES / d).glob("*.wav")):
            m = re.fullmatch(rx, p.stem)
            if m:
                a = _load(p)
                out.append((p.stem, a, _f0_low(a) if inst == "timpani" else 0.0))
    if not out:
        raise FileNotFoundError(f"thiếu mẫu {inst} (chạy motion/bgm/fetch_samples.py)")
    _cache[inst] = out
    return out


def _shift(x: np.ndarray, rate: float, maxlen: int) -> np.ndarray:
    if abs(rate - 1) < 1e-4:
        return x[:, :maxlen]
    n = min(int((x.shape[1] - 1) / rate), maxlen)
    pos = np.arange(n) * rate
    return np.stack([np.interp(pos, np.arange(x.shape[1]), x[c]) for c in (0, 1)]).astype(np.float32)


def _extend(x: np.ndarray, need: int) -> np.ndarray:
    """Kéo dài mẫu sustain bằng lặp đoạn giữa có crossfade (0.35 s)."""
    if x.shape[1] >= need:
        return x[:, :need]
    a, b = int(x.shape[1] * .3), int(x.shape[1] * .88)
    seg = x[:, a:b]
    xf = int(.35 * SR)
    if seg.shape[1] < 3 * xf:
        return np.pad(x, ((0, 0), (0, need - x.shape[1])))
    out = x[:, :b].copy()
    ramp = np.sin(np.linspace(0, np.pi / 2, xf)) ** 2
    while out.shape[1] < need:
        out[:, -xf:] = out[:, -xf:] * (1 - ramp) + seg[:, :xf] * ramp
        out = np.concatenate([out, seg[:, xf:]], axis=1)
    return out[:, :need]


class Track:
    def __init__(self, n: int):
        self.dry = np.zeros((2, n), np.float32)
        self.send = np.zeros((2, n), np.float32)
        self.n = n

    def add(self, y: np.ndarray, t0: float, gain: float, pan: float, wet: float):
        a = int(t0 * SR)
        m = min(y.shape[1], self.n - a)
        if m <= 0 or a < 0:
            return
        pl, pr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        yy = y[:, :m] * gain
        # cân bằng giữ độ rộng của mẫu stereo
        for c, g in ((0, pl * 1.4142), (1, pr * 1.4142)):
            self.dry[c, a:a + m] += yy[c] * g
            self.send[c, a:a + m] += yy[c] * g * wet


def pitched(trk: Track, inst: str, midi: float, t0: float, dur: float, vel: float, pan=0.0, rel=0.5, wet=0.3, gain=1.0, swell=0.0):
    bank = _bank(inst)
    kind, base = INST[inst][2], INST[inst][3]
    layers = max(b[1] for b in bank) + 1
    layer = min(layers - 1, int(vel * layers * 0.999))
    cand = [b for b in bank if b[1] == layer] or bank
    best = min(cand, key=lambda b: (abs(b[0] - midi), b[0]))
    smp = best[2]
    rate = 2.0 ** ((midi - best[0]) / 12.0)
    if kind == "sus":
        need = int((dur + rel) * SR)
        y = _shift(_extend_src(smp, int(need * rate) + 8), rate, need)
        n = y.shape[1]
        env = np.ones(n)
        d = int(dur * SR)
        r = min(int(rel * SR), n - d) if n > d else 0
        if r > 0:
            env[d:d + r] = np.cos(np.linspace(0, np.pi / 2, r)) ** 2
            env[d + r:] = 0
        sw = int(min(swell, dur) * SR) if swell else 0
        env[:int(.012 * SR)] *= np.linspace(0, 1, int(.012 * SR))
        if sw:
            env[:sw] *= np.sin(np.linspace(0, np.pi / 2, sw)) ** 2
        y = y * env
    else:
        full = _shift(smp, rate, int(min(smp.shape[1] / rate, max(dur, .3) + rel + 2.5) * SR))
        y = full.copy()
        n = y.shape[1]
        d = int(dur * SR)
        r = int(rel * SR)
        if dur > 0 and d + r < n:       # nốt gõ: tắt sau dur (ngắt tiếng) thay vì để ngân hết mẫu
            env = np.ones(n)
            env[d:d + r] = np.cos(np.linspace(0, np.pi / 2, r)) ** 2
            env[d + r:] = 0
            y = y * env
    trk.add(y, t0, base * gain * vel ** 1.1, pan, wet)


def _extend_src(x, need):
    return _extend(x, need)


def perc(trk: Track, inst: str, t0: float, vel: float, pan=0.0, pick=0, wet=0.3, gain=1.0, midi=None):
    bank = _bank(inst)
    rate = 1.0
    if inst == "timpani":
        # chọn trống có cao độ gần nốt nhất, lệch <= 2 nửa cung
        f = _hz(midi) if midi else 100.0
        while f > 130:
            f /= 2
        while f < 62:
            f *= 2
        cand = [b for b in bank if (("v1" in b[0]) == (vel < .6))] or bank
        b = min(cand, key=lambda b: abs(np.log2(f / b[2])))
        rate = float(np.clip(f / b[2], 0.89, 1.12))
        smp = b[1]
    else:
        k = min(len(bank) - 1, int(pick) % len(bank)) if inst in ("shaker", "tick") else min(len(bank) - 1, int(vel * len(bank) * .999))
        smp = bank[k][1]
    y = _shift(smp, rate, int(min(smp.shape[1], 4.5 * SR)))
    n = y.shape[1]
    y = y * np.minimum(1, (n - np.arange(n)) / (0.6 * SR))      # đuôi tắt mượt
    trk.add(y, t0, PERC[inst][2] * gain * vel ** 1.3, pan, wet)


# ---------------------------------------------------------------- soạn nhạc
# Mỗi mood: thang, tông, bpm, số phách/ô, ô/hợp âm, các tiến trình (bậc), các "phối khí" (nhạc cụ chính + đệm), nhịp.
MOODP = {
    "melancholy": dict(scales=("minor", "dorian"), roots=(45, 52), bpm=(50, 64), bpb=(4, 3), bars=(2, 3),
                       progs=((0, 5, 2, 6), (0, 3, 5, 4), (0, 2, 3, 5), (0, 6, 5, 6), (5, 3, 0, 4), (0, 5, 3, 6)),
                       setups=(("piano", "cello", "strings"), ("cello", "piano", "strings"), ("flute", "piano", "strings"), ("piano", "harp", "pad")),
                       forms=("ABA", "AABA", "arc"), lead_dens=.5, perc=None, pad=1.0),
    "wonder": dict(scales=("lydian", "major"), roots=(50, 57), bpm=(66, 86), bpb=(3, 4), bars=(2, 2),
                   progs=((0, 1, 4, 5), (0, 4, 1, 3), (0, 2, 5, 1), (0, 3, 0, 4), (5, 4, 0, 1)),
                   setups=(("flute", "violin_pizz", "pad"), ("glock", "harp", "strings"), ("harp", "flute", "strings"), ("flute", "harp", "pad")),
                   forms=("ABA", "arc", "AABA"), lead_dens=.55, perc=None, pad=.9),
    "dark_tension": dict(scales=("phrygian", "minor"), roots=(36, 43), bpm=(48, 66), bpb=(4,), bars=(2, 3),
                         progs=((0, 5, 3, 4), (0, 1, 0, 6), (0, 3, 5, 4), (0, 0, 5, 6), (0, 1, 5, 4)),
                         setups=(("cello", "bass_pizz", "timp"), ("piano", "cello", "timp"), ("flute", "cello", "bdrum"), ("cello", "piano", "bdrum")),
                         forms=("arc", "ABA"), lead_dens=.22, perc="dark", pad=.9),
    "investigative": dict(scales=("dorian", "minor"), roots=(43, 50), bpm=(80, 100), bpb=(4,), bars=(2, 4),
                          progs=((0, 0, 3, 4), (0, 6, 5, 6), (0, 3, 0, 6), (0, 4, 3, 4), (0, 0, 6, 5)),
                          setups=(("piano", "cello_pizz", "tick"), ("flute_stac", "piano", "shaker"), ("piano", "bass_pizz", "shaker"), ("harp", "cello_pizz", "tick")),
                          forms=("AABA", "ABA", "arc"), lead_dens=.35, perc="pulse", pad=.55),
    "warm": dict(scales=("major", "mixolydian"), roots=(48, 55), bpm=(64, 80), bpb=(4, 3), bars=(2, 2),
                 progs=((0, 4, 5, 3), (0, 3, 4, 0), (0, 5, 3, 4), (0, 2, 3, 4), (0, 3, 0, 4)),
                 setups=(("piano", "flute", "strings"), ("flute", "piano", "strings"), ("piano", "harp", "cello"), ("harp", "flute", "strings")),
                 forms=("ABA", "AABA", "arc"), lead_dens=.5, perc=None, pad=1.0),
    "epic_reveal": dict(scales=("minor", "dorian"), roots=(38, 45), bpm=(84, 104), bpb=(4,), bars=(2, 2),
                        progs=((0, 5, 2, 6), (0, 6, 5, 4), (0, 3, 5, 6), (0, 2, 6, 3)),
                        setups=(("violins", "cello", "timp"), ("piano", "violins", "timp"), ("flute", "cello", "tenor"), ("cello", "piano", "tenor")),
                        forms=("build", "arc"), lead_dens=.45, perc="epic", pad=1.0),
}
# gain từng thành phần (tinh chỉnh theo số đo)
G = dict(lead=.9, acc=.55, bass=.7, strings=.45, pad=.4, perc=.8)


def _form(kind: str, nch: int, rng) -> list[float]:
    """Cường độ 0..1 cho từng hợp âm (đường cong hình thức)."""
    x = (np.arange(nch) + .5) / nch
    if kind == "arc":
        c = 0.25 + 0.75 * np.sin(np.pi * np.clip(x + rng.uniform(-.1, .12), 0, 1)) ** 1.3
    elif kind == "build":
        c = 0.2 + 0.8 * x ** 1.2
        c[int(nch * .85):] *= .8
    elif kind == "AABA":
        c = np.where((x > .5) & (x < .75), .45, .8) * (0.55 + .45 * np.sin(np.pi * x) ** .5)
    else:
        c = np.where((x > .3) & (x < .7), .85, .45) * (0.6 + .4 * np.sin(np.pi * x) ** .5)
    c = np.clip(c + rng.uniform(-.06, .06, nch), 0.12, 1)
    return list(map(float, c))


def _make_motif(rng, dens):
    n = int(rng.integers(3, 6))
    steps = [0]
    for _ in range(n - 1):
        steps.append(steps[-1] + int(rng.choice([-2, -1, -1, 1, 1, 2, 3, -3], p=[.1, .2, .2, .2, .2, .06, .02, .02])))
    durs = rng.choice([1, 1, 1.5, 2, .5], size=n).astype(float)
    durs[-1] = float(rng.choice([2, 3, 4]))
    return steps, list(durs)


def _vary(m, how, rng):
    steps, durs = list(m[0]), list(m[1])
    if how == "inv":
        steps = [-s for s in steps]
    elif how == "stretch":
        durs = [d * 1.5 for d in durs]
    elif how == "trunc":
        steps, durs = steps[:3], durs[:3]
        durs[-1] = max(durs[-1], 2.0)
    elif how == "retro":
        steps = [steps[-1] - s for s in reversed(steps)]
        steps = [s - steps[0] for s in steps]
        durs = durs[::-1]
    return steps, durs


def compose(mood: str, seconds: float, seed: str, theme: dict | None = None) -> dict:
    """theme (tuỳ chọn, "nhạc theo kịch bản"): {"root_pc", "motif", "motif2"} ghi đè chủ âm + hai motif để nhiều chương cùng một chủ đề."""
    P = MOODP[mood]
    rng = _rng("orch", mood, seed, int(seconds))
    scale = SCALES[P["scales"][int(rng.integers(len(P["scales"])))]]
    root = int(rng.integers(P["roots"][0], P["roots"][1] + 1))
    bpm = float(rng.uniform(*P["bpm"]))
    bpb = int(P["bpb"][int(rng.integers(len(P["bpb"])))])
    beat = 60.0 / bpm
    bars = int(rng.integers(P["bars"][0], P["bars"][1] + 1))
    nch = max(3, int(round(seconds / (bars * bpb * beat))))
    cs = seconds / nch
    setup = P["setups"][int(rng.integers(len(P["setups"])))]
    progs = [P["progs"][i] for i in rng.permutation(len(P["progs"]))[:2]]
    form = P["forms"][int(rng.integers(len(P["forms"])))]
    inten = _form(form, nch, rng)
    # nửa sau dùng tiến trình B (khác A) cho đoạn giữa
    chords = []
    for i in range(nch):
        pr = progs[1] if (form in ("ABA", "AABA", "arc") and .35 < (i + .5) / nch < .65) else progs[0]
        chords.append(pr[i % len(pr)])
    motif = _make_motif(rng, P["lead_dens"])
    motif2 = _make_motif(rng, P["lead_dens"])
    if theme:
        lo = P["roots"][0]
        root = lo + (int(theme["root_pc"]) - lo) % 12
        motif = (list(theme["motif"][0]), list(theme["motif"][1]))
        motif2 = (list(theme["motif2"][0]), list(theme["motif2"][1]))
    return dict(P=P, scale=scale, root=root, beat=beat, bpb=bpb, nch=nch, cs=cs, setup=setup, chords=chords, inten=inten,
                motif=motif, motif2=motif2, rng=rng, bpm=bpm, form=form, mood=mood, prog=progs)


def _deg(plan, d: int, base: int) -> int:
    o, k = divmod(d, 7)
    return base + plan["scale"][k] + 12 * o


def _fold_to(m: int, lo: int, hi: int) -> int:
    while m > hi:
        m -= 12
    while m < lo:
        m += 12
    return m


RANGE = {"piano": (55, 81), "flute": (62, 79), "flute_stac": (62, 79), "cello": (40, 67), "harp": (48, 79), "glock": (67, 84),
         "violins": (60, 84), "violin_pizz": (62, 86), "cello_pizz": (36, 60), "bass_pizz": (28, 52)}


def _chord_midis(plan, d, base):
    return [_deg(plan, d + k, base) for k in (0, 2, 4)]


def render(mood: str, seconds: float, seed: str, score: dict | None = None) -> np.ndarray:
    """Trả (2, N) float64 chưa master: phần nhạc cụ thật + pad tổng hợp, theo plan soạn tất định.
    score (tuỳ chọn, xem score.py): {"theme", "curve": (bước giây, mảng 0..1), "motif_at": [giây]} -> chủ đề chung,
    cường độ từng hợp âm theo đường cong kịch bản, và những chỗ lead nói rõ motif."""
    plan = compose(mood, seconds, seed, (score or {}).get("theme"))
    rng, P, scale, root, beat, bpb, cs, nch = plan["rng"], plan["P"], plan["scale"], plan["root"], plan["beat"], plan["bpb"], plan["cs"], plan["nch"]
    lead, acc, third = plan["setup"]
    N = int(round(seconds * SR))
    tail = 6 * SR
    trk = Track(N + tail)
    chords, inten = plan["chords"], plan["inten"]
    t_ch = [i * cs for i in range(nch)]
    if score and score.get("curve") is not None:
        step, arr = score["curve"]
        mid = (np.arange(nch) + .5) * cs
        inten[:] = [float(np.clip(np.interp(m, np.arange(len(arr)) * step, arr), .12, 1)) for m in mid]

    def vel_of(x, lo=.35, hi=.95):
        return float(np.clip(lo + (hi - lo) * x, .15, 1))

    # ---- 1) đệm dây/pad tổng hợp theo hợp âm
    pad_notes = []
    for i, d in enumerate(chords):
        ch = _chord_midis(plan, d, root + 12)
        pad_notes.append(ch)
    if third in ("strings", "cello", "pad") or lead in ("flute", "piano"):
        for i, ch in enumerate(pad_notes):
            if third == "pad" and mood != "epic_reveal":
                continue
            if inten[i] < .2 and i % 2:
                continue
            low = _fold_to(_deg(plan, chords[i], root), 38, 55)
            use = ("cello", "violins") if third == "strings" or mood == "epic_reveal" else (("cello",) if third == "cello" else ())
            for inst in use:
                if inst == "violins" and mood in ("dark_tension",):
                    continue
                notes = [low] if inst == "cello" else [_fold_to(n, 60, 76) for n in ch[:3]]
                for nn in notes[: 1 if inst == "cello" else 2]:
                    rng.random()
                    pitched(trk, inst, nn, t_ch[i] + float(rng.uniform(0, .25)), cs * 1.02, vel_of(inten[i], .3, .75) * (.8 if inst == "violins" else 1),
                            pan=-.25 if inst == "cello" else .3, rel=1.8, wet=.45, gain=G["strings"] * (.8 if mood != "epic_reveal" else 1.1), swell=min(2.5, cs * .45))

    # ---- 2) bass theo gốc hợp âm
    def bass_note(i):
        return _fold_to(_deg(plan, chords[i], root), 33, 50)

    if mood in ("dark_tension", "investigative") or "bass_pizz" in plan["setup"] or "cello_pizz" in plan["setup"]:
        inst = "bass_pizz" if "bass_pizz" in plan["setup"] or mood == "dark_tension" else "cello_pizz"
        for i in range(nch):
            if inten[i] < .25:
                continue
            nb = int(round(cs / beat))
            for b in range(0, nb, 1):
                tt = t_ch[i] + b * beat
                if mood == "investigative":
                    if b % 2 == 0 and rng.random() < .85:
                        pitched(trk, inst, bass_note(i) + (12 if inst == "cello_pizz" else 0) + (7 if (b % 4 == 2 and rng.random() < .3) else 0), tt, .4, vel_of(inten[i], .4, .8), pan=-.15, rel=.3, wet=.2, gain=G["bass"])
                elif b % bpb == 0 and rng.random() < .7 + .3 * inten[i]:
                    pitched(trk, inst, bass_note(i), tt, 1.2, vel_of(inten[i], .4, .85), pan=-.1, rel=.5, wet=.25, gain=G["bass"] * 1.1)

    # ---- 3) giai điệu (motif) thưa
    lo, hi = RANGE[lead]
    base_lead = _fold_to(root, lo, lo + 11)
    for i in range(nch):
        if rng.random() > P["lead_dens"] * (.35 + inten[i] * 1.0) or (inten[i] < .22):
            continue
        how = ("orig", "orig", "inv", "stretch", "trunc", "retro")[int(rng.integers(6))]
        steps, durs = _vary(plan["motif"] if rng.random() < .65 else plan["motif2"], how, rng)
        anchor = chords[i] + (0, 2, 4)[int(rng.integers(3))] + (7 if lo > 60 and rng.random() < .3 else 0)
        t = t_ch[i] + float(rng.choice([0, 0, beat, 2 * beat])) * (1 if cs > 5 * beat else 0)
        for s, du in zip(steps, durs):
            midi = _fold_to(_deg(plan, anchor + s, base_lead), lo, hi)
            dd = du * beat
            if t + dd > t_ch[i] + cs * 1.05:
                break
            pitched(trk, lead, midi, t, dd * (.97 if lead in ("flute", "cello") else 1.5), vel_of(inten[i], .4, .85) * float(rng.uniform(.88, 1.0)),
                    pan=float(rng.uniform(-.2, .25)), rel=.6, wet=.4, gain=G["lead"])
            t += dd

    # ---- 3b) motif của video (nhạc phim): lead nói trọn motif ở cold open, giữa và kết
    for ts in (score or {}).get("motif_at", ()):
        ci = int(min(nch - 1, max(0, ts // cs)))
        steps, durs = plan["motif"]
        t = float(ts)
        for s_, du in zip(steps, durs):
            midi = _fold_to(_deg(plan, chords[ci] + s_, base_lead), lo, hi)
            dd = du * beat * 1.15
            pitched(trk, lead, midi, t, dd * (.97 if lead in ("flute", "cello") else 1.5), .78, pan=0.0, rel=.8, wet=.45, gain=G["lead"] * 1.1)
            t += dd

    # ---- 4) đệm nhịp: arpeggio / ostinato theo mood
    if mood in ("warm", "melancholy", "wonder", "investigative") and acc not in ("cello", "strings"):
        inst = acc if acc in RANGE else "piano"
        for i in range(nch):
            if inten[i] < .3:
                continue
            ch = sorted(_fold_to(n, RANGE[inst][0], RANGE[inst][1] - 6) for n in _chord_midis(plan, chords[i], root))
            sub = beat / 2 if mood == "investigative" else beat
            nsteps = int(cs / sub)
            order = (0, 1, 2, 1) if bpb == 4 or mood == "investigative" else (0, 1, 2)
            for s in range(nsteps):
                if mood == "investigative":
                    if rng.random() < .35:
                        continue
                elif rng.random() > .55 + .3 * inten[i]:
                    continue
                n = ch[order[s % len(order)]] + (12 if (mood == "wonder" and s % 4 == 3) else 0)
                dur_n = (.25 if mood == "investigative" else 1.4) * beat
                pitched(trk, inst, n, t_ch[i] + s * sub + float(rng.uniform(0, .02)), dur_n, vel_of(inten[i], .3, .62) * (.8 if s % 2 else 1.0),
                        pan=.2 if s % 2 else -.1, rel=.3, wet=.35, gain=G["acc"])
    # sparkle thưa (wonder/warm)
    if mood in ("wonder", "warm") and third != "glock":
        for i in range(nch):
            if rng.random() < .35 * inten[i]:
                n = _fold_to(_deg(plan, chords[i] + 4 + int(rng.integers(0, 3)), root), 67, 84)
                pitched(trk, "glock" if mood == "wonder" else "harp", n, t_ch[i] + float(rng.uniform(.5, cs * .7)), .8, .5, pan=float(rng.uniform(-.5, .5)), rel=.4, wet=.6, gain=G["lead"] * .6)

    # ---- 5) bộ gõ
    kind = P["perc"]
    if kind:
        for i in range(nch):
            x = inten[i]
            nb = int(round(cs / beat))
            r0 = _fold_to(_deg(plan, chords[i], root), 36, 52)
            for b in range(nb):
                tt = t_ch[i] + b * beat
                if kind == "dark":
                    if third in ("timp", "bdrum", "bass_pizz"):
                        if b == 0 and x > .35 and rng.random() < .75:
                            (perc(trk, "timpani", tt, vel_of(x, .45, .9), pan=-.1, wet=.5, gain=G["perc"], midi=r0) if third != "bdrum" else
                             perc(trk, "bdrum", tt, vel_of(x, .3, .7), wet=.5, gain=G["perc"]))
                        if b % bpb == 2 and x > .6 and rng.random() < .35:
                            perc(trk, "bdrum", tt + beat * .5, .35, wet=.5, gain=G["perc"] * .8)
                elif kind == "pulse":
                    for h in (0, 1):
                        if rng.random() < (.8 if h == 0 else .45) and x > .25:
                            perc(trk, "shaker" if third == "shaker" else "tick", tt + h * beat / 2 + float(rng.uniform(0, .008)), vel_of(x, .25, .5) * (1 if h == 0 else .65),
                                 pan=.35 if h else -.2, pick=int(rng.integers(0, 8)), wet=.15, gain=G["perc"] * .55)
                elif kind == "epic":
                    if b % bpb == 0 and x > .3:
                        perc(trk, "timpani", tt, vel_of(x, .4, .9), wet=.5, gain=G["perc"], midi=r0)
                    if b % bpb == 2 and x > .5 and rng.random() < .7:
                        perc(trk, "bdrum", tt, vel_of(x, .35, .8), wet=.45, gain=G["perc"] * .9)
                    if third == "tenor" and b % bpb in (1, 3) and x > .65 and rng.random() < .55:
                        perc(trk, "tenor", tt, vel_of(x, .3, .6), pan=.2, wet=.4, gain=G["perc"] * .8)

    # ---- 6) pad tổng hợp (lớp đệm) theo cùng hợp âm
    pad = _synth_pad(plan, N, tail, P["pad"] * G["pad"])

    # ---- reverb dùng chung
    ir_len = int(2.6 * SR)
    ti = np.arange(ir_len) / SR
    wet = []
    for ear in (0, 1):
        r = _rng("orch-ir", mood, seed, ear)
        ir = r.standard_normal(ir_len) * np.exp(-ti / .7)
        ir = signal.sosfilt(signal.butter(2, 3000, "lowpass", fs=SR, output="sos"), ir)
        ir[: int(.015 * SR)] *= np.linspace(0, 1, int(.015 * SR))
        ir /= np.sqrt((ir ** 2).sum())
        wet.append(signal.oaconvolve(trk.send[ear].astype(np.float64) + pad[ear] * .5, ir)[: N + tail])
    mix = trk.dry.astype(np.float64) + pad + np.stack(wet) * 1.25
    return mix[:, :N + tail]


def render_cues(mood: str, seconds: float, seed: str, cues: list, theme: dict | None = None) -> np.ndarray:
    """Stem riêng (2, N+tail) cho riser/stinger bằng nhạc cụ thật.
    cue: {"kind": shock|year|flip, "t": mốc, "riser": giây (0 = không), "riser_end": giây, "hit": bool}."""
    plan = compose(mood, seconds, seed, theme)
    N = int(round(seconds * SR))
    trk = Track(N + 6 * SR)
    root = _fold_to(_deg(plan, 0, plan["root"]), 38, 50)
    fifth = _fold_to(_deg(plan, 4, plan["root"]), 50, 62)
    for c in cues:
        t, kind = float(c["t"]), c["kind"]
        rd = float(c.get("riser") or 0)
        if rd > 0:
            t0 = float(c.get("riser_end", t - .12)) - rd
            if t0 >= 0:
                pitched(trk, "violins", _fold_to(fifth + 12, 60, 76), t0, rd, .75, pan=.2, rel=.12, wet=.5, gain=.8, swell=rd * .95)
                pitched(trk, "cello", _fold_to(root + 12, 40, 64), t0, rd, .8, pan=-.2, rel=.12, wet=.4, gain=.9, swell=rd * .9)
                for k in range(6):       # cuộn timpani tăng dần cuối riser
                    perc(trk, "timpani", t0 + rd * (.45 + .09 * k * (1 + k / 8)), .3 + .09 * k, wet=.5, gain=G["perc"] * .8, midi=root)
        if c.get("hit", True):
            if kind == "shock":
                perc(trk, "timpani", t, .95, wet=.5, gain=G["perc"] * 1.1, midi=root)
                pitched(trk, "cello", root, t, 1.4, .9, pan=-.1, rel=1.0, wet=.4, gain=.9)
                pitched(trk, "bass_pizz", root - 12 if root > 40 else root, t, .8, .9, wet=.3, gain=.8)
            elif kind == "year":
                pitched(trk, "piano", _fold_to(root + 12, 55, 70), t, 1.4, .6, wet=.45, gain=.9)
                pitched(trk, "glock", _fold_to(fifth + 24, 67, 84), t + .22, .8, .5, pan=.3, wet=.6, gain=.7)
            elif kind == "flip":
                for k, iv in enumerate((0, 4, 7)):
                    pitched(trk, "harp", _fold_to(root + 24 + iv, 60, 79), t + .09 * k, .5, .55, pan=-.2 + .2 * k, wet=.5, gain=.8)
    return trk.dry.astype(np.float64) + trk.send.astype(np.float64) * .4


def _synth_pad(plan, N, tail, level):
    rng = _rng("orch-pad", plan["mood"], plan["root"], plan["nch"])
    cs, nch = plan["cs"], plan["nch"]
    t_all = np.arange(N + tail) / SR
    pad = np.zeros((2, N + tail))
    fade = int(min(3.5, cs * .45) * SR)
    detunes = ((-8, 4), (8, -4))
    for ci, d in enumerate(plan["chords"]):
        notes = [_deg(plan, d + k, plan["root"] + 12) for k in (0, 2, 4)]
        a = int(round(ci * cs * SR))
        L = int(cs * SR) + fade
        t = t_all[a:a + L]
        L = len(t)
        env = gen._smooth_env(L, fade, fade) * (.5 + .5 * plan["inten"][ci])
        for ear in (0, 1):
            acc = np.zeros(L)
            for n in notes:
                for dc in detunes[ear]:
                    acc += gen._osc(_hz(n) * 2.0 ** (dc / 1200.0), t, rng.random())
            pad[ear, a:a + L] += acc * env / (len(notes) * 2)
        f0 = _hz(notes[0] - 24)
        f0 = f0 * 2 if f0 > 120 else f0
        dr = (.6 * np.sin(2 * np.pi * f0 * t) + .2 * np.sin(2 * np.pi * 2 * f0 * t)) * env
        pad[:, a:a + L] += dr[None, :] * .35
    lp = signal.butter(2, 900, "lowpass", fs=SR, output="sos")
    return signal.sosfilt(lp, pad, axis=1) * level


def _level(x: np.ndarray, target_db: float = -20.0, power: float = .75, max_db: float = 7.0) -> np.ndarray:
    """Cân mức trôi chậm: kéo RMS cửa sổ ~6 s về gần mức đích để dao động RMS 5 s nhỏ (nhạc dưới giọng không lúc to lúc nhỏ)."""
    mono = x.mean(axis=0)
    hop = SR // 2
    nb = len(mono) // hop
    rms = np.sqrt(np.convolve((mono[:nb * hop].reshape(nb, hop) ** 2).mean(axis=1), np.ones(11) / 11, mode="same") + 1e-12)
    g = np.clip((10 ** (target_db / 20) / rms) ** power, 10 ** (-max_db / 20), 10 ** (max_db / 20))
    gt = np.interp(np.arange(len(mono)) / hop, (np.arange(nb) + .5), g)
    return x * gt[None, :]


def _master(x: np.ndarray, seconds: float, fade_in: float, fade_out: float) -> np.ndarray:
    N = int(round(seconds * SR))
    x = x[:, :N]
    hp = signal.butter(4, 35, "highpass", fs=SR, output="sos")
    lp = signal.butter(4, 1300, "lowpass", fs=SR, output="sos")
    x = signal.sosfilt(lp, signal.sosfilt(hp, x, axis=1), axis=1)
    for fc in (1000, 750, 600):       # giữ dải 1-4 kHz (giọng đọc) thưa: nhạc cụ sáng (sáo, harp, vĩ) thì hạ thêm lowpass
        if gen.measure(x[:, :min(x.shape[1], 120 * SR)])["band_1_4k_db"] <= BAND_GOAL_DB:
            break
        x = signal.sosfilt(signal.butter(2, fc, "lowpass", fs=SR, output="sos"), x, axis=1)
    x = _level(x)
    rms = float(np.sqrt(np.mean(x ** 2)))
    x = x * (10 ** (gen.TARGET_RMS_DB / 20) / max(rms, 1e-9))
    lim = 10 ** (gen.PEAK_LIMIT_DB / 20)
    pk = float(np.abs(x).max())
    if pk > lim:
        x = np.tanh(x / lim * .9) / np.tanh(.9) * lim * .98 if pk > lim * 1.5 else x * (lim / pk)
        x = np.clip(x, -lim, lim)
    for n, rev in ((int(fade_in * SR), False), (int(fade_out * SR), True)):
        if n > 0:
            ramp = np.sin(np.linspace(0, np.pi / 2, n)) ** 2
            if rev:
                x[:, -n:] *= ramp[::-1]
            else:
                x[:, :n] *= ramp
    return x


def generate(mood: str, seconds: float, seed: str, fade: float = 0.0) -> np.ndarray:
    """(2, N) float32 @48 kHz. Tất định theo (mood, seconds, seed) với cùng bộ mẫu."""
    mix = render(mood, float(seconds), str(seed))
    return _master(mix, float(seconds), fade or 0.8, fade or 2.5).astype(np.float32)


def describe(mood: str, seconds: float, seed: str) -> dict:
    """Tóm tắt phối khí (nhạc cụ, tempo, thang, hình thức, tiến trình, motif) để kiểm đa dạng; mọi giá trị hashable."""
    p = compose(mood, seconds, seed)
    return dict(setup=tuple(p["setup"]), bpm=round(p["bpm"], 1), bpb=p["bpb"], root=p["root"], scale=tuple(p["scale"]), form=p["form"],
                prog=tuple(tuple(x) for x in p["prog"]), motif=tuple(p["motif"][0]))

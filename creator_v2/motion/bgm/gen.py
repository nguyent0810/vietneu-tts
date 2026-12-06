"""Bộ sinh nhạc nền bằng code (tổng hợp thuần numpy/scipy, không model ngoài, không mẫu có bản quyền).

  python motion/bgm/gen.py --mood dark_tension --seconds 180 --seed <chuỗi> --out x.wav
  python motion/bgm/gen.py --measure x.wav          # in số đo (RMS, đỉnh, dao động RMS 5 s, năng lượng 1-4 kHz)

Mood: dark_tension | wonder | melancholy | investigative | warm | epic_reveal (mood cuối chỉ có ở engine nhạc cụ thật; engine cũ rơi về dark_tension).
Có thư viện mẫu (fetch_samples.py) thì generate() dùng motion/bgm/orch.py (piano, sáo, dây, bộ gõ); không thì engine tổng hợp dưới đây. Tất định theo (mood, seed, seconds).
Ra 48 kHz stereo 16-bit; loop được (đuôi reverb/pad gấp ngược vào đầu bài, không fade mặc định).

Thiết kế cho nhạc NỀN dưới giọng đọc: pad nhiều lớp lệch cao độ + lowpass trôi chậm, drone theo gốc hợp âm,
nốt gảy/xung thưa, reverb IR tổng hợp, lowpass cứng ~2 kHz nên dải 1-4 kHz (nơi giọng đọc sống) gần như trống.
Ràng buộc kiểm trong measure(): đỉnh <= -1 dBFS, RMS 5 s dao động <= 14 dB.

Dùng trong luồng dựng (opt-in): spec "bgm_source": "gen" hoặc bgm_picks.json "gen:<mood>:<seed>" -- xem variety.py.
"""
import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np
from scipy import signal

SR = 48000
MOODS = ("dark_tension", "wonder", "melancholy", "investigative", "warm", "epic_reveal")
LEGACY_MOODS = MOODS[:5]
TARGET_RMS_DB = -20.0     # mức RMS đầu ra; build_long tự hiệu chỉnh gain nhạc theo giọng nên mức tuyệt đối không quan trọng
PEAK_LIMIT_DB = -1.5
MAX_RMS_SWING_DB = 14.0

# bậc thang (nửa cung từ chủ âm)
SCALES = {
    "minor": (0, 2, 3, 5, 7, 8, 10),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "phrygian": (0, 1, 3, 5, 7, 8, 10),
    "lydian": (0, 2, 4, 6, 7, 9, 11),
    "major": (0, 2, 4, 5, 7, 9, 11),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
}

# Mỗi mood: thang, bpm, số ô nhịp mỗi hợp âm, tiến trình (bậc 0-6), kiểu nốt gảy.
MOOD = {
    "dark_tension": dict(scales=("phrygian", "minor"), bpm=(54, 62), bars=(2, 3), roots=(41, 45), prog=((0, 5, 3, 4), (0, 1, 0, 6), (0, 3, 5, 4)),
                         pl_prob=0.16, pl_oct=0, pl_decay=2.4, pulse="heart", pad_lp=(260, 760), wet=0.42, drone=0.9, pad=0.8, ext=True),
    "wonder": dict(scales=("lydian", "major"), bpm=(66, 76), bars=(2, 2), roots=(50, 55), prog=((0, 1, 4, 5), (0, 4, 1, 3), (0, 2, 5, 1)),
                   pl_prob=0.5, pl_oct=1, pl_decay=1.5, pulse=None, pad_lp=(400, 1100), wet=0.5, drone=0.45, pad=0.9, ext=False),
    "melancholy": dict(scales=("minor", "dorian"), bpm=(52, 60), bars=(2, 3), roots=(45, 50), prog=((0, 5, 2, 6), (0, 3, 5, 4), (0, 2, 3, 5)),
                       pl_prob=0.26, pl_oct=0, pl_decay=2.2, pulse=None, pad_lp=(300, 850), wet=0.5, drone=0.6, pad=1.0, ext=True),
    "investigative": dict(scales=("dorian", "minor"), bpm=(78, 90), bars=(2, 4), roots=(43, 48), prog=((0, 0, 3, 4), (0, 6, 5, 6), (0, 3, 0, 6)),
                          pl_prob=0.0, pl_oct=0, pl_decay=0.3, pulse="eighth", pad_lp=(350, 900), wet=0.3, drone=0.7, pad=0.7, ext=False),
    "warm": dict(scales=("major", "mixolydian"), bpm=(62, 72), bars=(2, 2), roots=(48, 53), prog=((0, 4, 5, 3), (0, 3, 4, 0), (0, 5, 3, 4)),
                 pl_prob=0.42, pl_oct=0, pl_decay=1.6, pulse=None, pad_lp=(450, 1200), wet=0.38, drone=0.4, pad=1.0, ext=False),
}


def _rng(*parts) -> np.random.Generator:
    h = hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "little"))


def _hz(midi) -> float:
    return 440.0 * 2.0 ** ((midi - 69) / 12.0)


# bảng sóng răng cưa band-limited (24 họa âm) để tra nhanh
_TAB_N = 4096
_k = np.arange(_TAB_N) / _TAB_N
_TABLE = sum(np.sin(2 * np.pi * h * _k) / h ** 1.15 for h in range(1, 25)).astype(np.float64)
_TABLE = np.append(_TABLE, _TABLE[0])
_TABLE /= np.abs(_TABLE).max()


def _osc(freq: float, t: np.ndarray, phase0: float) -> np.ndarray:
    ph = (freq * t + phase0) % 1.0 * _TAB_N
    i = ph.astype(np.int64)
    fr = ph - i
    return _TABLE[i] * (1 - fr) + _TABLE[i + 1] * fr


def _fold(buf: np.ndarray, n: int) -> np.ndarray:
    """Gấp phần dài hơn n vào đầu (loop liền mạch)."""
    out = buf[:n].copy()
    rest = buf[n:]
    while len(rest):
        m = min(len(rest), n)
        out[:m] += rest[:m]
        rest = rest[m:]
    return out


def _circ_filter(sos, x: np.ndarray, pre: int = SR * 3) -> np.ndarray:
    pre = min(pre, len(x))
    y = signal.sosfilt(sos, np.concatenate([x[-pre:], x]), axis=0)
    return y[pre:]


def _smooth_env(n: int, a: int, r: int) -> np.ndarray:
    e = np.ones(n)
    a, r = min(a, n // 2), min(r, n // 2)
    e[:a] = np.sin(np.linspace(0, np.pi / 2, a, endpoint=False)) ** 2
    e[n - r:] = np.cos(np.linspace(0, np.pi / 2, r, endpoint=False)) ** 2 if r else e[n - r:]
    return e


def _chord_notes(scale, degs, root_midi, ext: bool) -> list[int]:
    out = []
    for d in degs:
        o, k = divmod(d, 7)
        out.append(root_midi + scale[k] + 12 * o)
    return out


def _synth(mood: str, seconds: float, seed: str) -> tuple[np.ndarray, np.ndarray]:
    P = MOOD[mood]
    rng = _rng("bgmgen", mood, seed, seconds)
    N = int(round(seconds * SR))
    tail = SR * 6
    t_all = np.arange(N + tail) / SR
    scale = SCALES[P["scales"][int(rng.integers(len(P["scales"])))]]
    root = int(rng.integers(P["roots"][0], P["roots"][1] + 1))
    bpm = float(rng.uniform(*P["bpm"]))
    beat = 60.0 / bpm
    bars = int(rng.integers(P["bars"][0], P["bars"][1] + 1))
    nch = max(2, int(round(seconds / (bars * 4 * beat))))
    cs = seconds / nch                          # độ dài hợp âm làm tròn để lưới khớp vòng lặp
    prog = P["prog"][int(rng.integers(len(P["prog"])))]
    chords = [prog[i % len(prog)] for i in range(nch)]
    # hợp âm 3 nốt (chồng tam: bậc, +2, +4) và một nốt 7/9 tuỳ mood
    shapes = []
    for d in chords:
        degs = [d, d + 2, d + 4] + ([d + 6] if P["ext"] and rng.random() < 0.5 else [])
        shapes.append(_chord_notes(scale, degs, root, P["ext"]))

    pad = np.zeros((2, N + tail))
    drone = np.zeros((2, N + tail))
    fade = int(min(4.0, cs * 0.45) * SR)
    detunes = ((-9, -3, 5), (9, 3, -5))        # cent, mỗi tai một bộ
    for ci, notes in enumerate(shapes):
        a = int(round(ci * cs * SR))
        L = int(cs * SR) + fade
        t = t_all[a:a + L]
        L = len(t)
        env = _smooth_env(L, fade, fade)
        for ear in (0, 1):
            acc = np.zeros(L)
            for n in notes:
                for dc in detunes[ear]:
                    f = _hz(n + 12) * 2.0 ** (dc / 1200.0)
                    acc += _osc(f, t, rng.random())
            pad[ear, a:a + L] += acc * env / (len(notes) * 3)
        f0 = _hz(notes[0] - 12)
        f0 = f0 * 2 if f0 > 140 else f0
        dr = 0.7 * np.sin(2 * np.pi * f0 * t) + 0.22 * np.sin(2 * np.pi * 2 * f0 * t + 0.4)
        if mood == "dark_tension":
            dr += 0.2 * np.sin(2 * np.pi * 1.5 * f0 * t)
        trem = 1 + 0.12 * np.sin(2 * np.pi * (1 / rng.uniform(9, 17)) * t + rng.random() * 6)
        drone[:, a:a + L] += (dr * trem * env)[None, :]

    pad = np.stack([_fold(pad[0], N), _fold(pad[1], N)])
    drone = np.stack([_fold(drone[0], N), _fold(drone[1], N)])

    # lowpass trôi chậm: hai bản lọc trộn bằng LFO
    t_n = np.arange(N) / SR
    lo, hi = P["pad_lp"]
    s_lo = signal.butter(2, lo, "lowpass", fs=SR, output="sos")
    s_hi = signal.butter(2, hi, "lowpass", fs=SR, output="sos")
    lfo = 0.5 + 0.5 * np.sin(2 * np.pi * (1.0 / rng.uniform(40, 70)) * t_n + rng.random() * 6.28)
    # tuần hoàn: bội nguyên của chu kỳ -> làm tròn tần số LFO về bội của 1/seconds
    cyc = max(1, int(round(seconds / rng.uniform(40, 70))))
    lfo = 0.5 + 0.5 * np.sin(2 * np.pi * cyc * t_n / seconds + rng.random() * 6.28)
    padf = _circ_filter(s_lo, pad) * (1 - lfo) + _circ_filter(s_hi, pad) * lfo

    # xung/nốt gảy thưa
    pl = np.zeros((2, N + tail))
    steps = int(seconds / (beat / 2))
    sub = beat / 2
    pat = rng.random(steps)
    sect = np.interp(np.arange(steps) * sub, np.linspace(0, seconds, max(3, int(seconds // 25) + 1)), rng.random(max(3, int(seconds // 25) + 1)))
    for s in range(steps):
        ts = s * sub
        ci = min(nch - 1, int(ts // cs))
        notes = shapes[ci]
        if P["pulse"] == "heart":
            if s % 4 == 0 or (s % 4 == 1 and rng.random() < 0.7):
                _thump(pl, ts, 52 + 6 * (s % 4 == 1), 0.9 if s % 4 == 0 else 0.55, rng)
        elif P["pulse"] == "eighth":
            if rng.random() < 0.82:
                n = notes[0] if s % 4 != 2 else notes[2 if len(notes) > 2 else 0]
                _pluck(pl, ts, _hz(n + 12 + (12 if s % 8 == 5 else 0)), 0.12 if s % 2 else 0.2, 0.26, rng, harm=(1, 0.35, 0.1))
        if P["pl_prob"] > 0 and pat[s] < P["pl_prob"] * (0.5 + sect[s]):
            n = notes[int(rng.integers(len(notes)))] + 12 * (1 + P["pl_oct"]) + (12 if rng.random() < 0.25 else 0)
            _pluck(pl, ts, _hz(n), float(rng.uniform(0.25, 0.5)), P["pl_decay"], rng)
    pl = np.stack([_fold(pl[0], N), _fold(pl[1], N)])

    # reverb IR tổng hợp (nhiễu tắt dần, lọc nhẹ, hai tai khác nhau)
    ir_len = int(2.8 * SR)
    ti = np.arange(ir_len) / SR
    irs = []
    for ear in (0, 1):
        r = _rng("ir", mood, seed, ear)
        ir = r.standard_normal(ir_len) * np.exp(-ti / 0.75)
        ir = signal.sosfilt(signal.butter(2, 3200, "lowpass", fs=SR, output="sos"), ir)
        ir[: int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))
        irs.append(ir / np.sqrt((ir ** 2).sum()))
    send = padf * 0.6 + pl * 1.0
    wet = np.stack([signal.oaconvolve(send[e], irs[e]) for e in (0, 1)])
    wet = np.stack([_fold(wet[0], N), _fold(wet[1], N)])

    # biến thiên động nhẹ (<= ~3 dB) theo phần
    ncp = max(3, int(seconds // 30) + 1)
    cp = rng.uniform(-1.5, 1.5, ncp)
    cp[-1] = cp[0]
    dyn = 10 ** (np.interp(t_n, np.linspace(0, seconds, ncp), cp) / 20)
    mix = (padf * P["pad"] + drone * P["drone"] * 0.6 + pl * 0.55) * (1 - P["wet"] * 0.5) + wet * P["wet"] * 1.6
    mix *= dyn
    return mix, t_n


def _pluck(buf, ts, f, amp, decay, rng, harm=(1, 0.42, 0.16)):
    while f > 620:      # giữ nốt dưới dải giọng đọc (1-4 kHz)
        f /= 2
    a = int(ts * SR)
    L = int(min(decay * 4.0, 8.0) * SR)
    t = np.arange(L) / SR
    env = np.exp(-t / (decay * 0.5)) * np.minimum(1.0, t / 0.006)
    w = sum(h * np.sin(2 * np.pi * f * (i + 1) * t + rng.random() * 0.2) for i, h in enumerate(harm) if f * (i + 1) < 1500)
    pan = rng.uniform(0.25, 0.75)
    seg = w * env * amp * 0.4
    n = min(L, buf.shape[1] - a)
    if n > 0:
        buf[0, a:a + n] += seg[:n] * np.cos(pan * np.pi / 2)
        buf[1, a:a + n] += seg[:n] * np.sin(pan * np.pi / 2)


def _thump(buf, ts, f, amp, rng):
    a = int(ts * SR)
    L = int(0.55 * SR)
    t = np.arange(L) / SR
    env = np.exp(-t / 0.13) * np.minimum(1.0, t / 0.004)
    w = np.sin(2 * np.pi * (f + 22 * np.exp(-t / 0.04)) * t) * env * amp * 0.9
    n = min(L, buf.shape[1] - a)
    if n > 0:
        buf[:, a:a + n] += w[None, :n]


def _master(x: np.ndarray, fade: float) -> np.ndarray:
    """Lọc cuối (cắt dải giọng đọc), chuẩn hoá RMS, giữ đỉnh dưới ngưỡng."""
    x = np.stack([_circ_filter(signal.butter(4, 30, "highpass", fs=SR, output="sos"), x[0]),
                  _circ_filter(signal.butter(4, 30, "highpass", fs=SR, output="sos"), x[1])])
    lp = signal.butter(6, 1900, "lowpass", fs=SR, output="sos")
    x = np.stack([_circ_filter(lp, x[0]), _circ_filter(lp, x[1])])
    rms = float(np.sqrt(np.mean(x ** 2)))
    x = x * (10 ** (TARGET_RMS_DB / 20) / max(rms, 1e-9))
    pk = float(np.abs(x).max())
    lim = 10 ** (PEAK_LIMIT_DB / 20)
    if pk > lim:
        x = np.tanh(x / lim * 0.9) / np.tanh(0.9) * lim * 0.98 if pk > lim * 1.5 else x * (lim / pk)
        x = np.clip(x, -lim, lim)
    if fade > 0:
        n = int(fade * SR)
        ramp = np.sin(np.linspace(0, np.pi / 2, n)) ** 2
        x[:, :n] *= ramp
        x[:, -n:] *= ramp[::-1]
    return x


def generate(mood: str, seconds: float = 180.0, seed: str = "0", fade: float = 0.0, engine: str = "auto") -> np.ndarray:
    """Trả mảng float32 (2, N) ở 48 kHz. Tất định theo (mood, seconds, seed)."""
    if mood not in MOODS:
        raise ValueError(f"mood phải là một trong {MOODS}")
    if seconds < 20:
        raise ValueError("seconds >= 20")
    if engine in ("auto", "orch"):
        try:
            from . import orch
        except ImportError:        # chạy trực tiếp motion/bgm/gen.py
            import orch
        if orch.available():
            return orch.generate(mood, seconds, seed, fade)
        if engine == "orch":
            raise FileNotFoundError("thiếu thư viện mẫu: chạy motion/bgm/fetch_samples.py")
    mix, _ = _synth("dark_tension" if mood == "epic_reveal" else mood, float(seconds), str(seed))
    return _master(mix, fade).astype(np.float32)


def engine_for(engine: str = "auto") -> str:
    """Engine thực dùng: 'orch' (nhạc cụ thật) nếu có mẫu, ngược lại 'synth' (engine cũ)."""
    if engine == "synth":
        return "synth"
    try:
        from . import orch
    except ImportError:
        import orch
    return "orch" if orch.available() else "synth"


def write_wav(path, audio: np.ndarray) -> None:
    import soundfile as sf
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), audio.T, SR, subtype="PCM_16")


def measure(audio: np.ndarray, sr: int = SR) -> dict:
    """audio (2, N) hoặc (N,). rms_db, peak_db, swing 5 s (max-min RMS cửa sổ 5 s, dB), tỉ lệ năng lượng 1-4 kHz (dB so với tổng)."""
    a = np.atleast_2d(audio).astype(np.float64)
    mono = a.mean(axis=0)
    rms = 20 * np.log10(np.sqrt(np.mean(a ** 2)) + 1e-12)
    peak = 20 * np.log10(np.abs(a).max() + 1e-12)
    w = 5 * sr
    segs = [20 * np.log10(np.sqrt(np.mean(mono[i:i + w] ** 2)) + 1e-12) for i in range(0, max(1, len(mono) - w + 1), w)]
    f, p = signal.welch(mono, sr, nperseg=8192)
    tot = p.sum() + 1e-30
    band = p[(f >= 1000) & (f <= 4000)].sum()
    return {"rms_db": round(float(rms), 2), "peak_db": round(float(peak), 2),
            "swing_5s_db": round(float(max(segs) - min(segs)), 2) if segs else 0.0,
            "band_1_4k_db": round(float(10 * np.log10(band / tot + 1e-12)), 2)}


# Thư viện mẫu dùng cho engine phối khí. credit = None khi không cần ghi công. VSCO-2 CE là CC0 (không bắt buộc) nhưng Readme của tác giả xin ghi công, nên ghi.
# Thư viện CC BY (vd. Salamander Grand Piano) thì đặt credit="Piano: Salamander Grand Piano (Alexander Holm), CC BY 3.0".
SAMPLE_LIBS = {"vsco2ce": {"credit": "Mẫu nhạc cụ: VSCO 2 Community Edition (Versilian Studios, CC0) — vis.versilstudios.net/vsco-community.html", "license": "CC0-1.0"}}


def sample_credit_lines(files, lib_dir) -> list[str]:
    """Credit bắt buộc cho các file nhạc tự tạo trong `files` (đọc engine từ file .gen.json cạnh file nhạc)."""
    out = []
    for f in files:
        meta = Path(lib_dir) / (Path(f).stem + ".gen.json")
        if not meta.exists():
            continue
        import json
        if json.loads(meta.read_text(encoding="utf-8")).get("engine") != "orch":
            continue
        for lib in ("vsco2ce",):
            c = SAMPLE_LIBS[lib]["credit"]
            if c and c not in out:
                out.append(c)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mood", choices=MOODS)
    ap.add_argument("--seconds", type=float, default=180)
    ap.add_argument("--seed", default="0")
    ap.add_argument("--out")
    ap.add_argument("--fade", type=float, default=0.0, help="giây fade đầu/cuối (mặc định 0 = loop liền mạch)")
    ap.add_argument("--engine", choices=("auto", "orch", "synth"), default="auto", help="auto: nhạc cụ thật nếu có mẫu, không thì engine cũ")
    ap.add_argument("--measure", help="đo một file wav/mp3 rồi thoát")
    a = ap.parse_args(argv)
    if a.measure:
        import soundfile as sf
        x, sr = sf.read(a.measure, dtype="float32")
        print(measure(x.T if x.ndim > 1 else x, sr))
        return 0
    if not (a.mood and a.out):
        ap.error("cần --mood và --out")
    au = generate(a.mood, a.seconds, a.seed, a.fade, a.engine)
    write_wav(a.out, au)
    print(a.out, measure(au))
    return 0


if __name__ == "__main__":
    sys.exit(main())


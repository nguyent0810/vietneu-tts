"""Soạn 4 bài nhạc lặp vòng 10,0 s cho lô 2 Short BUD "thẻ kệ lặp vòng" (bud_kekelap_04..17), cùng cách làm với
compose_bud_kekelap_sen.py (bài 01): ngũ cung, không trống, không bass dưới 140 Hz, vòng tròn hoàn hảo (nốt / đuôi
reverb tràn quá 10 s gấp ngược vào đầu; lọc tuần hoàn), nên phát lặp không lộ mối nối.

  kekelap_mai_02     SÁNG  Son ngũ cung (G A B D E), 72 BPM, 12 phách. Harp kiểu đàn tranh dẫn giai điệu, có nốt luyến
                           (vuốt từ dưới lên), glockenspiel điểm sáng, pad violin rất mỏng.
  kekelap_truc_03    SÁNG  Fa ngũ cung (F G A C D), 90 BPM, 15 phách (5 ô 3/4). Sáo trúc trầm (flute quãng thấp) + violin
                           giữ nền + harp rải hợp âm thưa.
  kekelap_cello_04   TỐI   La thứ ngũ cung (A C D E G), 60 BPM, 10 phách. Cello ấm hát chậm, harp trầm rải, pad sin.
  kekelap_chuong_05  TỐI   Mi thứ ngũ cung (E G A B D), 72 BPM, 12 phách. Chuông chùa tổng hợp (partial không điều hoà,
                           ngân dài) đánh 2 tiếng / vòng, glock rất khẽ, violin + cello giữ nền.

Mẫu nhạc cụ: VSCO-2 CE (CC0) qua creator_v2/motion/bgm/orch.py; chuông tổng hợp bằng numpy (không mẫu).

    .venv/bin/python builders/short/compose_bud_kekelap_bgm.py            # cả 4 bài -> bgm/<tên>.wav + số đo
    .venv/bin/python builders/short/compose_bud_kekelap_bgm.py mai_02     # một bài
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "creator_v2"))
from motion.bgm import orch  # noqa: E402

SR = orch.SR
LOOP = 10.0
BGM = ROOT / "bgm"


def note(name: str) -> int:
    return orch._midi(name)


def bell(trk: orch.Track, midi: float, t0: float, vel: float, pan: float = 0.0, wet: float = .5, decay: float = 5.5):
    """Chuông chùa: partial không điều hoà (tỉ lệ chuông đồng), đánh mềm, ngân dài, hơi rung (beat giữa partial)."""
    f0 = orch._hz(midi)
    n = int((decay + 1.0) * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for ratio, amp, dk in ((0.5, .55, 1.0), (1.0, 1.0, .8), (1.19, .45, .55), (1.56, .35, .45), (2.0, .3, .38),
                           (2.66, .18, .25), (3.03, .12, .2)):
        f = f0 * ratio
        if f < 120 or f > 6000:
            continue
        beat = 1 + .25 * np.sin(2 * np.pi * (.7 + ratio * .3) * t)        # tiếng "ngân rung" của chuông
        y += amp * beat * np.sin(2 * np.pi * f * t + ratio) * np.exp(-t / (decay * dk))
    att = int(.006 * SR)
    y[:att] *= np.linspace(0, 1, att)
    y /= np.abs(y).max()
    st = np.stack([y, np.roll(y, 23)]).astype(np.float32)
    trk.add(st, t0, .32 * vel, pan, wet)


# ---------------------------------------------------------------- 4 bài
def mai_02(trk: orch.Track, B: float) -> dict:
    """Son ngũ cung, harp đàn tranh + luyến, glock điểm."""
    G3, A3, B3, D4, E4, G4, A4, B4, D5, E5, G5 = (note(x) for x in "G3 A3 B3 D4 E4 G4 A4 B4 D5 E5 G5".split())
    mel = [(0, 1.5, D5), (1.5, .5, E5), (2, 1, D5), (3, 1, B4),
           (4, 1, A4), (5, .5, B4), (5.5, .5, D5), (6, 2, E5),
           (8, 1, G5), (9, .5, E5), (9.5, .5, D5), (10, 1, B4), (11, 1, A4)]     # A4 dẫn về D5 đầu vòng
    for b, d, m in mel:
        if d >= 1:          # luyến: vuốt nhanh từ nốt ngũ cung dưới lên (kiểu nhấn đàn tranh)
            orch.pitched(trk, "harp", m - 2, b * B - .07, .12, .28, pan=-.1, rel=.1, wet=.3, gain=.5)
        orch.pitched(trk, "harp", m, b * B, max(d * B, 1.2), .62, pan=-.1, rel=.9, wet=.38, gain=.85)
    for b, m in ((0, G3), (1.5, D4), (3, B3), (4, E4 - 12 + 12), (6, G3 + 12), (7.5, D4), (9, A3), (10.5, E4)):
        orch.pitched(trk, "harp", m, b * B, 2.0, .42, pan=.25, rel=.8, wet=.35, gain=.6)
    for b, m, v in ((0, G5 + 12, .35), (6, D5 + 12, .3), (8, B4 + 12, .22)):
        orch.pitched(trk, "glock", m, b * B, 1.5, v, pan=.3, rel=1.0, wet=.55, gain=.45)
    for m in (G4, D5):
        orch.pitched(trk, "violins", m, 0, LOOP + .8, .25, pan=0, rel=1.2, wet=.6, gain=.18, swell=1.5)
    return {"key": "Son ngũ cung", "bpm": 72, "inst": "harp (đàn tranh, luyến) + glock + pad violin"}


def truc_03(trk: orch.Track, B: float) -> dict:
    """Fa ngũ cung 3/4, sáo trầm + harp rải + violin nền."""
    F4, G4, A4, C5, D5, F5, C4, D4, A3, F3 = (note(x) for x in "F4 G4 A4 C5 D5 F5 C4 D4 A3 F3".split())
    mel = [(0, 2, A4), (2, 1, G4),
           (3, 1.5, F4), (4.5, .5, G4), (5, 1, A4),
           (6, 2, C5), (8, 1, D5),
           (9, 1, C5), (10, 1, A4), (11, 1, G4),
           (12, 2, F4), (14, 1, G4)]                    # G4 dẫn về A4 đầu vòng
    for b, d, m in mel:
        orch.pitched(trk, "flute", m, b * B, d * B * .95, .5, pan=-.12, rel=.5, wet=.5, gain=.95, swell=.15)
    roots = [F3 + 12, D4, A3, C4, F3 + 12]
    for bar, r in enumerate(roots):
        b0 = bar * 3
        for k, iv in enumerate((0, 7, 12)):
            orch.pitched(trk, "harp", r + iv, (b0 + k) * B, 1.8, .42 - .06 * k, pan=.25, rel=.7, wet=.35, gain=.6)
    for m in (F4, C5):
        orch.pitched(trk, "violins", m, 0, LOOP + .8, .3, pan=.05, rel=1.2, wet=.6, gain=.2, swell=1.5)
    return {"key": "Fa ngũ cung 3/4", "bpm": 90, "inst": "sáo trầm + harp rải + violin nền"}


def cello_04(trk: orch.Track, B: float) -> dict:
    """La thứ ngũ cung, cello hát chậm + harp trầm."""
    A2, C3, D3, E3, G3, A3, C4, D4, E4, G4 = (note(x) for x in "A2 C3 D3 E3 G3 A3 C4 D4 E4 G4".split())
    mel = [(0, 2, E3), (2, 1, D3), (3, 1, C3),
           (4, 1.5, D3), (5.5, .5, E3), (6, 2, G3),
           (8, 1, E3), (9, 1, D3)]                       # D3 dẫn về E3 đầu vòng
    for b, d, m in mel:
        orch.pitched(trk, "cello", m + 12, b * B, d * B * .97, .5, pan=-.1, rel=.6, wet=.5, gain=.95, swell=.35)
    for b, m in ((0, A3), (1, E4), (2, C4), (4, D4 - 12 + 12), (5, A3), (6, C4), (7, G4), (8, E4), (9, A3)):
        orch.pitched(trk, "harp", m, b * B, 2.4, .34, pan=.28, rel=1.0, wet=.45, gain=.55)
    return {"key": "La thứ ngũ cung", "bpm": 60, "inst": "cello ấm + harp trầm + pad"}


def chuong_05(trk: orch.Track, B: float) -> dict:
    """Mi thứ ngũ cung, chuông chùa 2 tiếng / vòng + glock khẽ + dây nền."""
    E3, G3, A3, B3, D4, E4, G4, A4, B4, D5, E5 = (note(x) for x in "E3 G3 A3 B3 D4 E4 G4 A4 B4 D5 E5".split())
    bell(trk, G3, 0.0, 1.0, pan=-.15)
    bell(trk, E3 + 12, 6 * B, .7, pan=.15)
    for b, m, v in ((1.5, B4, .2), (3, E5, .18), (4.5, D5, .16), (7.5, A4, .2), (9, B4, .18), (10.5, G4, .15)):
        orch.pitched(trk, "glock", m, b * B, 1.6, v, pan=.3, rel=1.2, wet=.6, gain=.4)
    for m, g in ((E4, .2), (B4, .14)):
        orch.pitched(trk, "violins", m, 0, LOOP + .8, .3, pan=0, rel=1.2, wet=.6, gain=g, swell=1.5)
    orch.pitched(trk, "cello", E3 + 12, 0, LOOP + .8, .3, pan=0, rel=1.2, wet=.5, gain=.22, swell=1.5)
    return {"key": "Mi thứ ngũ cung", "bpm": 72, "inst": "chuông chùa tổng hợp + glock + dây nền"}


PIECES = {"mai_02": (mai_02, 72), "truc_03": (truc_03, 90), "cello_04": (cello_04, 60), "chuong_05": (chuong_05, 72)}


def render(fn, bpm: int, pad_midis: tuple = ()) -> tuple[np.ndarray, dict]:
    B = 60 / bpm
    N = int(round(LOOP * SR))
    tail = int(5.0 * SR)
    trk = orch.Track(N + tail)
    meta = fn(trk, B)
    t = np.arange(N + tail) / SR
    breath = .8 + .2 * np.sin(2 * np.pi * 2 * t / LOOP)
    pad = sum(np.sin(2 * np.pi * round(orch._hz(m), 1) * t + ph) for m, ph in pad_midis) if pad_midis else np.zeros_like(t)
    pad = np.stack([pad, np.roll(pad, 37)]) * breath * .010
    ir_len = int(3.0 * SR)
    ti = np.arange(ir_len) / SR
    wet = []
    for ear in (0, 1):
        r = np.random.default_rng(1812 + ear)
        ir = r.standard_normal(ir_len) * np.exp(-ti / .9)
        ir = signal.sosfilt(signal.butter(2, 3200, "lowpass", fs=SR, output="sos"), ir)
        ir[: int(.02 * SR)] *= np.linspace(0, 1, int(.02 * SR))
        ir /= np.sqrt((ir ** 2).sum())
        wet.append(signal.oaconvolve(trk.send[ear].astype(np.float64) + pad[ear] * .4, ir)[: N + tail])
    mix = trk.dry.astype(np.float64) + pad + np.stack(wet) * 1.2
    loop = mix[:, :N].copy()
    loop[:, :tail] += mix[:, N:N + tail]              # gấp đuôi vào đầu
    for sos in (signal.butter(2, 140, "highpass", fs=SR, output="sos"), signal.butter(2, 4800, "lowpass", fs=SR, output="sos")):
        pre = np.concatenate([loop, loop], axis=1)        # lọc tuần hoàn
        loop = signal.sosfilt(sos, pre, axis=1)[:, N:]
    loop *= .5 / np.abs(loop).max()
    return loop, meta


def band(x: np.ndarray) -> dict:
    m = x.mean(axis=0)
    X = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1 / SR)
    tot = X.sum()
    return {"lt150": round(float(X[f < 150].sum() / tot), 3), "150_2k": round(float(X[(f >= 150) & (f < 2000)].sum() / tot), 3),
            "gt2k": round(float(X[f >= 2000].sum() / tot), 3), "seam_jump": round(float(np.abs(x[:, -1] - x[:, 0]).max()), 5)}


PADS = {"mai_02": ((note("G4"), 0), (note("D5"), 1.1)), "truc_03": ((note("F4"), 0), (note("C5"), 1.3)),
        "cello_04": ((note("A3"), 0), (note("E4"), 1.1), (note("A4"), 2.2)), "chuong_05": ((note("E4"), 0), (note("B4"), 1.4))}


def main() -> None:
    if not orch.available():
        sys.exit("thiếu mẫu VSCO-2 CE: chạy creator_v2/motion/bgm/fetch_samples.py")
    want = sys.argv[1:] or list(PIECES)
    for k in want:
        fn, bpm = PIECES[k]
        x, meta = render(fn, bpm, PADS[k])
        out = BGM / f"kekelap_{k}.wav"
        pcm = (np.clip(x.T, -1, 1) * 32767).astype("<i2").tobytes()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "pipe:0", str(out)],
                       input=pcm, check=True)
        print(out.name, {"loop_s": LOOP, "bpm": bpm, **meta, **band(x)})


if __name__ == "__main__":
    main()

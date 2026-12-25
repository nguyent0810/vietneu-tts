"""Soạn nhạc lặp vòng 10,0 s cho Short BUD "thẻ kệ lặp vòng" (bud_kekelap_01) — PO 18/12: bỏ Healing (synth new-age).

Rê ngũ cung (D–E–F♯–A–B), 96 BPM, 4 ô nhịp 4/4 = 16 phách = đúng 10,0 s.
  * sáo (VSCO-2 CE Flute susvib) dẫn giai điệu chậm, câu cuối E–D–E dẫn về nốt mở đầu F♯;
  * harp gảy thưa kiểu đàn tranh, cuối vòng có vuốt ngũ cung đi lên vào đầu vòng;
  * pad sin rất mỏng (Rê + La), không trống, không bass dưới 150 Hz.
Render vòng tròn: nốt/đuôi reverb tràn quá 10 s được gấp ngược vào đầu, nên phát lặp không có mối nối.
Mẫu: creator_v2/output/music/_samples/vsco2ce (CC0; thiếu thì chạy creator_v2/motion/bgm/fetch_samples.py).

    .venv/bin/python builders/short/compose_bud_kekelap_sen.py      # -> bgm/kekelap_sen_01.wav + in số đo phổ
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
BPM, BEATS = 96, 16
BEAT = 60 / BPM
LOOP = BEATS * BEAT            # 10,0 s
OUT = ROOT / "bgm" / "kekelap_sen_01.wav"

D4, E4, FS4, A4, B4 = 62, 64, 66, 69, 71
A3, B3 = 57, 59
D5, E5, FS5, A5, B5 = 74, 76, 78, 81, 83

# (phách bắt đầu, số phách, nốt) — câu hỏi (ô 1–2), câu đáp (ô 3–4) về E–D–E -> F♯ đầu vòng sau.
MELODY = [(0, 2, FS5), (2, 1, E5), (3, 1, D5),
          (4, 1.5, E5), (5.5, .5, FS5), (6, 2, A5),
          (8, 1, B5), (9, 1, A5), (10, 1, FS5), (11, 1, E5),
          (12, 1, E5), (13, 2, D5), (15, 1, E5)]
# harp kiểu đàn tranh: gốc ô nhịp + quãng 5 + quãng 8, thưa (3 nốt/ô)
ROOTS = [D4, B3, E4, A3]
HARP = []
for bar, r in enumerate(ROOTS):
    b0 = bar * 4
    HARP += [(b0, r, .62), (b0 + 1, r + 7, .45), (b0 + 2.5, r + 12, .5)]
GLISS = [D4, E4, FS4, A4, B4, D5]          # vuốt lên cuối vòng, chạm đích đúng phách 0 vòng sau


def render() -> np.ndarray:
    N = int(round(LOOP * SR))
    tail = int(4.0 * SR)
    trk = orch.Track(N + tail)
    for b, d, m in MELODY:
        orch.pitched(trk, "flute", m, b * BEAT, d * BEAT * .96, .55, pan=-.08, rel=.45, wet=.45, gain=.9, swell=.18)
    for b, m, v in HARP:
        orch.pitched(trk, "harp", m, b * BEAT, 2.6, v, pan=.22, rel=.8, wet=.35, gain=.75)
    gl0 = LOOP - .36
    for i, m in enumerate(GLISS):
        orch.pitched(trk, "harp", m, gl0 + i * .06, 1.2, .32 + .04 * i, pan=.25, rel=.6, wet=.4, gain=.55)
    # pad: tần số làm tròn tới bội 0,1 Hz -> đúng số chu kỳ nguyên trong 10 s; nhịp thở 2 lần/vòng
    t = np.arange(N + tail) / SR
    breath = .8 + .2 * np.sin(2 * np.pi * 2 * t / LOOP)
    pad = sum(np.sin(2 * np.pi * round(orch._hz(m), 1) * t + ph) for m, ph in ((D4, 0), (A4, 1.1), (D5, 2.3)))
    pad = np.stack([pad, np.roll(pad, 37)]) * breath * .010
    # reverb: IR nhiễu tắt dần như orch.render
    ir_len = int(2.8 * SR)
    ti = np.arange(ir_len) / SR
    wet = []
    for ear in (0, 1):
        r = np.random.default_rng(1810 + ear)
        ir = r.standard_normal(ir_len) * np.exp(-ti / .8)
        ir = signal.sosfilt(signal.butter(2, 3200, "lowpass", fs=SR, output="sos"), ir)
        ir[: int(.02 * SR)] *= np.linspace(0, 1, int(.02 * SR))
        ir /= np.sqrt((ir ** 2).sum())
        wet.append(signal.oaconvolve(trk.send[ear].astype(np.float64) + pad[ear] * .4, ir)[: N + tail])
    mix = trk.dry.astype(np.float64) + pad + np.stack(wet) * 1.2
    loop = mix[:, :N].copy()
    loop[:, :tail] += mix[:, N:N + tail]       # gấp đuôi vào đầu: vòng tròn hoàn hảo
    # chỉ lọc tròn (lọc tuần hoàn) để không tạo mối nối: highpass 140 Hz, lowpass mềm 4,5 kHz
    for sos in (signal.butter(2, 140, "highpass", fs=SR, output="sos"), signal.butter(2, 4500, "lowpass", fs=SR, output="sos")):
        pre = np.concatenate([loop, loop], axis=1)
        loop = signal.sosfilt(sos, pre, axis=1)[:, N:]
    loop *= .5 / np.abs(loop).max()
    return loop


def band(x: np.ndarray) -> dict:
    m = x.mean(axis=0)
    X = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1 / SR)
    tot = X.sum()
    return {"lt150": round(float(X[f < 150].sum() / tot), 3), "150_2k": round(float(X[(f >= 150) & (f < 2000)].sum() / tot), 3),
            "gt2k": round(float(X[f >= 2000].sum() / tot), 3),
            "seam_jump": round(float(np.abs(x[:, -1] - x[:, 0]).max()), 5)}


def main() -> None:
    if not orch.available():
        sys.exit("thiếu mẫu VSCO-2 CE: chạy creator_v2/motion/bgm/fetch_samples.py")
    x = render()
    OUT.parent.mkdir(exist_ok=True)
    pcm = (np.clip(x.T, -1, 1) * 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "pipe:0", str(OUT)],
                   input=pcm, check=True)
    print(OUT, {"loop_s": LOOP, "bpm": BPM, **band(x)})


if __name__ == "__main__":
    main()

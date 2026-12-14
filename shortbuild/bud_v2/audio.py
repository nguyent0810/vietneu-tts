"""Âm thanh Short v2: giọng chính, nhạc nền NGHE ĐƯỢC dưới giọng (khe giữa câu −32…−18 dB, giọng cao hơn nhạc ≥ 8 dB
lúc đọc — đối thủ thắng để nhạc −15…−30 dB) hoặc chỉ chuông, whoosh nhỏ ở ~1/3 lần chuyển cảnh, tổng −14 LUFS,
đỉnh ≤ −1 dBTP. Đo lại trên file cuối và tự chỉnh nhạc (to lên / nhỏ xuống) cho vào cửa sổ."""
from __future__ import annotations

import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

from .qa import GAP_MAX_DB, GAP_MIN_DB, VOICE_OVER_MUSIC_MIN_DB, voice_over_music_db

SR = 48000
TARGET_LUFS = -14.0
TRUE_PEAK = -1.5         # chừa 0,5 dB so với trần −1 dBTP (bộ mã AAC làm đỉnh nhích lên)
GAP_AIM_DB = -26.0                          # nhắm giữa cửa sổ, chừa dư hai đầu
MUSIC_UNDER_VOICE_DB = 12.0   # nhạc thấp hơn giọng ~12 LU -> khe ≈ −26 dB sau chuẩn hoá −14 LUFS, giọng trên nhạc ~10 dB
WHOOSH_GUARD_S = 0.35


def rms_db(x: np.ndarray) -> float:
    if x.size == 0:
        return -120.0
    v = float(np.sqrt(np.mean(np.square(x, dtype=np.float64))))
    return round(float(20 * np.log10(max(v, 1e-6))), 1)


def gap_level_db(y: np.ndarray, sr: int, gaps: list[tuple[float, float]], exclude: list[float] = (),
                 guard: float = WHOOSH_GUARD_S) -> float | None:
    """Mức RMS (dBFS) gộp mọi khe giữa câu, bỏ ±guard quanh tiếng whoosh (tiếng động chuyển cảnh không phải nền).
    Không có khe nào -> None."""
    parts = []
    for a, b in gaps:
        segs = [(a, b)]
        for e in exclude:
            nxt = []
            for s0, s1 in segs:
                lo, hi = e - guard, e + guard
                if hi <= s0 or lo >= s1:
                    nxt.append((s0, s1))
                    continue
                if lo > s0:
                    nxt.append((s0, lo))
                if hi < s1:
                    nxt.append((hi, s1))
            segs = nxt
        for s0, s1 in segs:
            if s1 - s0 >= 0.05:
                parts.append(y[int(s0 * sr): int(s1 * sr)])
    if not parts:
        return None
    return rms_db(np.concatenate(parts))


def whoosh_times(scenes: list[dict]) -> list[float]:
    """Mốc whoosh = các lần cắt kiểu whip (lịch cảnh đã chọn ~1/3 số lần cắt)."""
    return [sc["t0"] for j, sc in enumerate(scenes) if j and sc.get("transition") == "whip"]


def sfx_track(path: Path, duration: float, *, whooshes: list[float], bowls: list[float], seed: int) -> None:
    """Lớp tiếng động tổng hợp (hf_sfx.Palette, tất định theo seed): whoosh nhỏ ở mốc whip, chuông xoay mở/kết."""
    import hf_sfx
    n = int(duration * SR) + SR
    bus = np.zeros((n, 2))
    pal = hf_sfx.Palette(seed)

    def put(t, sig, gain):
        i = int(max(0.0, t) * SR)
        if i >= n:
            return
        sig = sig[: n - i] * gain
        bus[i:i + len(sig), 0] += sig
        bus[i:i + len(sig), 1] += sig

    for t in whooshes:
        put(t - 0.22, pal.whoosh(0.42), 0.10)
    for k, t in enumerate(bowls):
        # chuông mở rất khẽ (ngân đè lên khe câu 1 -> đo khe), chuông thẻ kết rõ hơn (sau câu cuối không còn khe)
        put(t, pal.bowl(dur=3.0 if k == 0 else 4.0), 0.006 if k == 0 else 0.03)
    x = np.clip(bus[: int(duration * SR)], -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def lufs(path: Path) -> float:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True, check=False)
    lines = [ln for ln in r.stderr.splitlines() if ln.strip().startswith("I:")]
    if not lines:
        raise RuntimeError(f"không đo được LUFS {path}")
    return float(lines[-1].split()[1])


def true_peak(path: Path) -> float:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, check=False)
    m = re.findall(r"Peak:\s+(-?[\d.]+|-inf)\s+dBFS", r.stderr)
    if not m:
        raise RuntimeError(f"không đo được true peak {path}")
    return -120.0 if m[-1] == "-inf" else float(m[-1])


def decode_mono(path: Path, sr: int = SR) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def mix(*, voice: Path, voice_delay: float, duration: float, music: Path | None, sfx: Path | None,
        out_wav: Path, music_under_db: float = MUSIC_UNDER_VOICE_DB) -> dict:
    """Trộn giọng + nhạc (gain theo LUFS đo thật) + sfx rồi chuẩn hoá −14 LUFS / đỉnh −1,5 dBTP. Trả thông số."""
    import hyperframes_bridge as HB
    vl = lufs(voice)
    ins = ["-i", str(voice)]
    flt = [f"[0:a]aresample={SR},aformat=channel_layouts=stereo,adelay={int(voice_delay * 1000)}:all=1,apad[v]"]
    labels = ["[v]"]
    gain = 0.0
    if music:
        ml = lufs(music)
        gain = 10 ** ((vl - music_under_db - ml) / 20)
        ins += ["-stream_loop", "-1", "-i", str(music)]
        flt.append(f"[1:a]aresample={SR},aformat=channel_layouts=stereo,volume={gain:.5f},"
                   f"afade=t=in:d=0.4,afade=t=out:st={max(0.0, duration - 1.5):.2f}:d=1.5[m]")
        labels.append("[m]")
    if sfx:
        idx = 2 if music else 1
        ins += ["-i", str(sfx)]
        flt.append(f"[{idx}:a]aresample={SR},apad[s]")
        labels.append("[s]")
    flt.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:normalize=0[a]")
    with tempfile.TemporaryDirectory(prefix="bv2mix-") as td:
        raw = Path(td) / "raw.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(flt), "-map", "[a]",
                        "-t", f"{duration:.3f}", "-c:a", "pcm_f32le", "-ar", str(SR), "-ac", "2", str(raw)], check=True)
        got, g = HB.normalize_loudness(raw, out_wav, TARGET_LUFS, true_peak=TRUE_PEAK)
    return {"voice_lufs": round(vl, 1), "music_gain": round(gain, 5), "mix_lufs": round(got, 2), "norm_gain": g}


def speech_level_db(y: np.ndarray, sr: int, spans: list[tuple[float, float]], exclude: list[float] = (),
                    pad: float = 0.05) -> float | None:
    """Mức RMS (dBFS) gộp các đoạn đang đọc (span câu, bỏ `pad` hai đầu, bỏ quanh whoosh)."""
    segs = [(a + pad, b - pad) for a, b in spans if b - a > 2 * pad + 0.05]
    return gap_level_db(y, sr, segs, list(exclude))


def music_correction(gap_db: float | None, margin_db: float | None) -> float:
    """dB cần cộng vào music_under_db (dương = nhạc nhỏ đi) để khe vào −32…−18 dB và giọng ≥ nhạc + 8 dB, dư 1,5 dB.
    0 = đã ổn."""
    if gap_db is None:
        return 0.0
    if GAP_MIN_DB <= gap_db <= GAP_MAX_DB and (margin_db is None or margin_db >= VOICE_OVER_MUSIC_MIN_DB):
        return 0.0                                  # đã đạt cổng e_gap: không chỉnh nữa (tránh đẩy bản đạt ra ngoài)
    d = 0.0
    if gap_db > GAP_MAX_DB - 1.5:
        d = gap_db - GAP_AIM_DB
    elif gap_db < GAP_MIN_DB + 1.5:
        d = gap_db - GAP_AIM_DB                     # âm: nhạc to lên
    if d < 0 and margin_db is not None:
        # nhạc to lên bao nhiêu thì giọng-trên-nhạc hụt bấy nhiêu: chỉ tiêu phần dư của biên, không bật ngược về bản
        # trộn lấn giọng (khe −31,5 / biên 10,5 từng nhảy −26 / 5 rồi trượt ở lượt cuối)
        keep = VOICE_OVER_MUSIC_MIN_DB + (0.5 if gap_db < GAP_MIN_DB else 1.5)
        d = max(d, min(0.0, keep - margin_db))
    if margin_db is not None and margin_db < VOICE_OVER_MUSIC_MIN_DB + 1.5 and d >= 0:
        # hạ nhạc để giữ biên giọng, nhưng không hạ khe xuống dưới sàn −32 dB (và không tin sentinel −99 của biên)
        floor = GAP_MIN_DB + (0.5 if margin_db < VOICE_OVER_MUSIC_MIN_DB else 1.5)
        need = min(VOICE_OVER_MUSIC_MIN_DB + 2.5 - margin_db, max(0.0, gap_db - floor))
        d = max(d, need)
    return round(d, 2)


def mix_with_gap_target(*, gaps: list[tuple[float, float]], whooshes: list[float], spans: list[tuple[float, float]] = (),
                        max_tries: int = 3, **kw) -> dict:
    """Trộn rồi đo khe (+ mức đoạn đọc nếu có `spans`); khe ngoài −32…−18 dB hoặc giọng chưa cao hơn nhạc 8 dB (dư
    1,5 dB) thì chỉnh nhạc và trộn lại (tối đa max_tries)."""
    under = kw.pop("music_under_db", MUSIC_UNDER_VOICE_DB)
    info: dict = {}
    for _ in range(max_tries):
        info = mix(music_under_db=under, **kw)
        y = decode_mono(kw["out_wav"])
        gl = gap_level_db(y, SR, gaps, whooshes)
        margin = voice_over_music_db(speech_level_db(y, SR, list(spans), whooshes), gl) if spans else None
        info.update(gap_db=gl, voice_over_music_db=margin, music_under_db=under)
        d = music_correction(gl, margin)
        if not kw.get("music") or d == 0.0:
            break
        under += d
    return info


def mux(silent_mp4: Path, wav: Path, out_mp4: Path) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent_mp4), "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out_mp4)],
                   check=True)


def mux_peak_safe(silent_mp4: Path, wav: Path, out_mp4: Path, *, tp_max: float, tries: int = 2) -> list[float]:
    """mux rồi đo đỉnh thật trên mp4. AAC có khi đẩy đỉnh từ −1,5 lên ~0 dBTP (lô 6 14/12: ech, nguoidoi) -> hạ trần
    limiter của `wav` thêm đúng phần vượt (+0,5 dB) và mux lại, tối đa `tries` lần. Trả danh sách đỉnh đã đo."""
    import hyperframes_bridge as HB
    mux(silent_mp4, wav, out_mp4)
    peaks = [true_peak(out_mp4)]
    ceiling = TRUE_PEAK
    for _ in range(tries):
        if peaks[-1] <= tp_max:
            break
        ceiling -= peaks[-1] - tp_max + 0.5
        fixed = wav.with_name(wav.stem + "_tp.wav")
        HB.normalize_loudness(wav, fixed, TARGET_LUFS, true_peak=ceiling)
        fixed.replace(wav)
        mux(silent_mp4, wav, out_mp4)
        peaks.append(true_peak(out_mp4))
    return peaks

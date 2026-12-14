"""Âm thanh: độ to (EBU R128), vào lời, quãng lặng, nhạc nền dưới lời, mật độ tiếng động (transient).

Hai lượt ffmpeg (ebur128 + silencedetect trên tiếng trộn; silencedetect trên bản lọc dải tiếng nói 300-3400 Hz) và một
lượt numpy trên wav 16 kHz mono. Tham số silencedetect (-35 dB, 0,1 s; quãng ngắt > 0,3 s) GIỐNG
tools/ops/short_opening_measure.py để so được với Short của mình.
"""
from __future__ import annotations

import re
import wave

import numpy as np

from .common import Metrics, optional_import, run_cmd, sanitize

SILENCE_DB, SILENCE_D, PAUSE_MIN_S = -35, 0.1, 0.3
SPEECH_BAND = "highpass=f=300,lowpass=f=3400"
FRAME_S = 0.05
GAP_MARGIN_S = 0.25
BGM_FLOOR_DBFS = -50.0
_TS = r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"


# ---------------- tách stderr ffmpeg (hàm thuần) ----------------
def parse_ebur128(stderr: str) -> dict:
    """{'I': LUFS, 'LRA': LU, 'true_peak': dBFS} từ khối Summary cuối của ebur128. Thiếu -> None."""
    tail = stderr.rsplit("Summary:", 1)[1] if "Summary:" in stderr else ""

    def grab(pat):
        m = re.search(pat, tail)
        return float(m[1]) if m else None
    return {"I": grab(r"\bI:\s*(" + _TS + r")\s*LUFS"), "LRA": grab(r"\bLRA:\s*(" + _TS + r")\s*LU\b"),
            "true_peak": grab(r"\bPeak:\s*(" + _TS + r")\s*dBFS")}


def parse_silences(stderr: str) -> list[tuple[float, float | None]]:
    out: list[tuple[float, float | None]] = []
    for m in re.finditer(rf"silence_(start|end):\s*({_TS})", stderr):
        t = max(0.0, float(m[2]))
        if m[1] == "start":
            out.append((t, None))
        elif out and out[-1][1] is None:
            out[-1] = (out[-1][0], t)
    return out


def first_voice(silences, eps: float = 0.02, duration: float | None = None, tail_eps: float = 0.1) -> float | None:
    """Giây hết lặng đầu tiên. Không có quãng lặng ở 0 -> 0.0; lặng từ 0 tới hết -> None (ffmpeg mới in silence_end
    ngay ở EOF, nên quãng chạm cuối đoạn cũng là "lặng cả đoạn")."""
    if not silences or silences[0][0] > eps:
        return 0.0
    end = silences[0][1]
    if end is None or (duration is not None and end >= duration - tail_eps):
        return None
    return end


def pauses(silences, fv: float | None, duration: float, min_s: float = PAUSE_MIN_S) -> int | None:
    """Số quãng lặng > min_s sau lúc vào lời, bỏ quãng chạm cuối file (cùng cách short_opening_measure)."""
    if fv is None:
        return None
    n = 0
    for s, e in silences:
        if e is None or e >= duration - 0.05 or s < fv:
            continue
        if e - s > min_s:
            n += 1
    return n


def silent_total(silences, duration: float) -> float:
    """Tổng lặng trong [0, duration]; mốc ffmpeg vượt nhẹ cuối đoạn bị kẹp lại."""
    return sum(max(0.0, (min(e, duration) if e is not None else duration) - s) for s, e in silences if s < duration)


# ---------------- wav + numpy ----------------
def read_wav(path: str) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        sr, n, ch, sw = w.getframerate(), w.getnframes(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    if sw != 2:
        raise ValueError(f"wav {sw * 8}-bit, cần 16-bit")
    y = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        y = y.reshape(-1, ch).mean(axis=1)
    return y, sr


def frame_db(y: np.ndarray, sr: int, frame_s: float = FRAME_S) -> np.ndarray:
    n = int(sr * frame_s)
    k = len(y) // n
    if k == 0:
        return np.array([])
    rms = np.sqrt(np.mean(y[: k * n].reshape(k, n) ** 2, axis=1))
    return 20 * np.log10(np.maximum(rms, 1e-6))


def speech_gap_masks(n_frames: int, segs: list[dict], frame_s: float = FRAME_S, margin: float = GAP_MARGIN_S):
    t = (np.arange(n_frames) + 0.5) * frame_s
    speech = np.zeros(n_frames, bool)
    near = np.zeros(n_frames, bool)
    for s in segs:
        speech |= (t >= s["start"]) & (t <= s["end"])
        near |= (t >= s["start"] - margin) & (t <= s["end"] + margin)
    return speech, ~near


def music_bed(db: np.ndarray, segs: list[dict], frame_s: float = FRAME_S) -> dict:
    """So mức tiếng ở khe KHÔNG lời (theo mốc bản lời, chừa lề 0,25 s) với mức lúc có lời.
    Trả gap_s, speech_dbfs, gap_dbfs, music_under_voice_db (âm = nhạc nhỏ hơn lời), bgm_present, bgm_confidence."""
    out = {"gap_s": None, "speech_dbfs": None, "gap_dbfs": None, "music_under_voice_db": None, "bgm_present": None,
           "bgm_confidence": None, "reason": None}
    if len(db) == 0 or not segs:
        out["reason"] = "không có tiếng hoặc không có mốc lời"
        return out
    speech, gap = speech_gap_masks(len(db), segs, frame_s)
    gap_s = float(gap.sum() * frame_s)
    out["gap_s"] = round(gap_s, 2)
    if speech.sum() == 0:
        out["reason"] = "mốc lời không trùng đoạn tiếng"
        return out
    out["speech_dbfs"] = round(float(np.median(db[speech])), 2)
    if gap_s < 1.0:
        out["reason"] = "lời gần như liền (< 1 s khe không lời) — không tách được nhạc nền"
        return out
    g = float(np.median(db[gap]))
    out["gap_dbfs"] = round(g, 2)
    present = g > BGM_FLOOR_DBFS
    out["bgm_present"] = bool(present)
    out["music_under_voice_db"] = round(g - out["speech_dbfs"], 2) + 0.0 if present else None
    out["bgm_confidence"] = "cao" if gap_s >= 5 else ("vừa" if gap_s >= 2 else "thấp")
    if not present:
        out["reason"] = f"khe không lời im (< {BGM_FLOOR_DBFS:.0f} dBFS) — không có nhạc nền"
    return out


def onset_times_numpy(y: np.ndarray, sr: int, n_fft: int = 1024, hop: int = 256, k: float = 2.0) -> np.ndarray:
    """Onset bằng spectral flux + chọn đỉnh (đỉnh cục bộ ±3 khung, > trung vị + k·MAD, cách nhau >= 50 ms)."""
    if len(y) < n_fft * 2:
        return np.array([])
    win = np.hanning(n_fft).astype(np.float32)
    nfr = 1 + (len(y) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(nfr)[:, None]
    mag = np.abs(np.fft.rfft(y[idx] * win, axis=1))
    mag = np.log1p(100 * mag)
    flux = np.maximum(0, np.diff(mag, axis=0)).sum(axis=1)
    flux = np.concatenate([[0.0], flux])
    med = np.median(flux)
    mad = np.median(np.abs(flux - med)) + 1e-9
    th = med + k * 1.4826 * mad
    out, last = [], -1e9
    for i in range(3, len(flux) - 3):
        if flux[i] > th and flux[i] == flux[i - 3: i + 4].max():
            t = (i * hop + n_fft) / sr      # khung i là khung đầu tiên chứa tiếng mới ở đuôi cửa sổ
            if t - last >= 0.05:
                out.append(t)
                last = t
    return np.array(out)


def onset_times(y: np.ndarray, sr: int) -> tuple[np.ndarray, str]:
    lr = optional_import("librosa")
    if lr is not None:
        try:
            return np.asarray(lr.onset.onset_detect(y=y, sr=sr, units="time")), "librosa.onset.onset_detect"
        except Exception:  # noqa: BLE001 — rơi về bản numpy
            pass
    return onset_times_numpy(y, sr), "spectral flux numpy (median + 2·MAD, đỉnh ±3 khung)"


# ---------------- phân tích ----------------
def analyze(media: str | None, wav: str | None, window_s: float | None, segs: list[dict] | None) -> dict:
    m = Metrics("audio")
    keys_ff = ["lufs_integrated", "loudness_range_lu", "true_peak_dbfs", "first_voice_s_mix", "first_voice_s_speechband",
               "first_voice_s_transcript", "pauses_gt_0_3", "pauses_per_min", "speech_share_mix"]
    keys_np = ["speech_dbfs", "gap_dbfs", "gap_s", "music_under_voice_db", "bgm_present", "bgm_confidence",
               "onsets_per_min", "onsets_per_min_in_gaps"]
    if not media:
        m.null_many(keys_ff + keys_np, "không có media (không tải hoặc tải lỗi)")
        return m.to_dict()
    if not window_s:
        m.null_many(keys_ff + keys_np, "không biết độ dài đoạn phân tích (ffprobe không đọc được)")
        return m.to_dict()
    dur = window_s
    rc, _, se = run_cmd(["ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-i", media, "-t", str(window_s), "-vn",
                         "-af", f"silencedetect=noise={SILENCE_DB}dB:d={SILENCE_D},ebur128=peak=true", "-f", "null", "-"],
                        timeout=900)
    if rc != 0:
        m.null_many(keys_ff, "ffmpeg lỗi (" + sanitize((se.strip().splitlines() or ["?"])[-1])[:100] + ")")
    else:
        e = parse_ebur128(se)
        m.set("lufs_integrated", e["I"], "ffmpeg ebur128 Integrated (LUFS); YouTube chuẩn hoá về ~-14", "không có Summary")
        m.set("loudness_range_lu", e["LRA"], "ebur128 LRA (LU): nhỏ = nén đều", "không có Summary")
        m.set("true_peak_dbfs", e["true_peak"], "ebur128 peak=true (dBTP)", "không có Summary")
        sil = parse_silences(se)
        fv = first_voice(sil, duration=dur)
        meth = f"silencedetect noise={SILENCE_DB}dB d={SILENCE_D}s trên tiếng TRỘN (nhạc to hơn ngưỡng cũng tính là có tiếng)"
        m.set("first_voice_s_mix", fv, meth, "lặng cả đoạn")
        p = pauses(sil, fv, dur)
        m.set("pauses_gt_0_3", p, f"quãng lặng > {PAUSE_MIN_S}s sau lúc vào tiếng, bỏ quãng chạm cuối ({meth})", "lặng cả đoạn")
        m.set("pauses_per_min", p / (dur / 60) if p is not None and dur else None, "pauses_gt_0_3 / phút", "lặng cả đoạn")
        m.set("speech_share_mix", min(1.0, max(0.0, 1 - silent_total(sil, dur) / dur)) if dur else None,
              "thời gian không lặng / đoạn (tiếng trộn), kẹp [0, 1]")
        rc2, _, se2 = run_cmd(["ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-i", media, "-t", str(window_s), "-vn",
                               "-af", f"{SPEECH_BAND},silencedetect=noise={SILENCE_DB}dB:d={SILENCE_D}", "-f", "null", "-"],
                              timeout=900)
        if rc2 == 0:
            m.set("first_voice_s_speechband", first_voice(parse_silences(se2), duration=dur),
                  f"silencedetect trên bản lọc {SPEECH_BAND} (giảm trầm/cao của nhạc; nhạc dải giữa vẫn lọt)", "lặng cả đoạn")
        else:
            m.null("first_voice_s_speechband", "ffmpeg lọc dải lỗi")
    m.set("first_voice_s_transcript", segs[0]["start"] if segs else None,
          "mốc câu đầu tiên của bản lời (whisper VAD / phụ đề) — tách được nhạc mở đầu khỏi lời", "không có bản lời")
    if not wav:
        m.null_many(keys_np, "không tách được wav 16 kHz")
        return m.to_dict()
    try:
        y, sr = read_wav(wav)
    except (OSError, ValueError, wave.Error) as e:
        m.null_many(keys_np, f"đọc wav lỗi: {sanitize(str(e))}")
        return m.to_dict()
    y = y[: int(window_s * sr)]
    db = frame_db(y, sr)
    mb = music_bed(db, segs or [])
    why = mb["reason"] or "không đủ dữ liệu"
    meth_mb = (f"RMS khung {int(FRAME_S * 1000)} ms; khe = ngoài mọi câu của bản lời (lề {GAP_MARGIN_S}s); "
               f"nhạc nền có nếu trung vị khe > {BGM_FLOOR_DBFS:.0f} dBFS")
    for k in ("speech_dbfs", "gap_dbfs", "gap_s", "music_under_voice_db", "bgm_present", "bgm_confidence"):
        m.set(k, mb[k], meth_mb + (" ; music_under_voice_db = khe - lời (âm = nhạc nhỏ hơn lời)"
                                   if k == "music_under_voice_db" else ""), why)
    on, meth_on = onset_times(y, sr)
    minutes = len(y) / sr / 60
    m.set("onsets_per_min", len(on) / minutes if minutes > 0 else None,
          meth_on + " — GỒM cả âm tiết lời đọc, chỉ dùng so tương đối", "đoạn quá ngắn")
    if segs and minutes > 0:
        _, gap = speech_gap_masks(len(db), segs)
        gap_min = gap.sum() * FRAME_S / 60
        if gap_min >= 1 / 60:
            fidx = np.clip((on / FRAME_S).astype(int), 0, max(0, len(gap) - 1))
            m.set("onsets_per_min_in_gaps", float(gap[fidx].sum() / gap_min) if len(gap) else None,
                  meth_on + " trong khe không lời / phút khe — proxy tiếng động (SFX/whoosh)")
        else:
            m.null("onsets_per_min_in_gaps", "khe không lời < 1 s")
    else:
        m.null("onsets_per_min_in_gaps", "không có bản lời để biết khe")
    return m.to_dict()

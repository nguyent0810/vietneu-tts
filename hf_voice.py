"""Giọng đọc video dài: TTS TỪNG CÂU bằng VieNeu v3, mỗi câu một giọng / tốc độ / khoảng nghỉ.

Khác `_short_tts_render.py` (đọc cả kịch bản một giọng, khoảng lặng do bộ tách câu
quyết định): video dài cần
  - khoảng nghỉ CÓ CHỦ ĐÍCH sau từng câu (sau câu đỉnh 1,2-1,5 giây, sau câu hỏi 0,6),
    học từ V2 (motion/long/RETENTION.md) -- im lặng là một nhịp kể;
  - giọng thứ hai cho câu trích kinh / cổ thư (người nghe nghe ra "đây là lời kinh");
  - nhịp chậm hơn cho kênh Phật giáo (atempo, giữ cao độ);
  - cache theo từng câu: sửa một câu chỉ đọc lại câu đó.

Ra wav 48 kHz + manifest .json cùng dạng manifest cũ (segments khớp 1-1 với dòng
kịch bản) -> bridge / hf_align dùng y như trước.

    spec = {"voice": "Binh", "engine": "standard", "tempo": 0.86,
            "alt": {"voice": "Quang Sơn", "engine": "v3", "style": "tu_nhien", "tempo": 0.88, "lines": [17]},
            "pause": 0.4, "pauses": {"4": 1.4}}
    synth(lines, spec, out_wav)

Cờ giọng D (task 92a) nằm trong plan tts / tts_ruleset.json, không gõ tên kênh trong code:
  temperature  -- lần thử đầu; cascade đọc lại = giá trị này rồi phần còn lại của dãy cũ
  donor        -- reference codes của preset khác, chỉ v3; giọng alt không thừa kế
  text_mode    -- "speech" (số→chữ, gạch nối, phẩy liên từ) hoặc "production"
engine_id    -- bản VieNeu đọc các câu engine "v3" (tts_core/engines.json). Vắng = bản cũ. Câu "standard" luôn là bản cũ.
cues         -- {"12": "thở dài"}: tiếng cảm xúc trước câu 12, chỉ câu v3 của bản mới
Plan không có các khoá này giữ hành vi + khoá cache cũ (render lại #72).
"""
from __future__ import annotations

import hashlib
import os
import json
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

import tts_lexicon
from tts_core import key as tts_key, text as tts_text
from tts_core.guard import (  # noqa: F401 -- giữ tên cũ cho chỗ gọi V.cut_tail, V.pace_*
    _BREAKS, PACE_BASE_S, PACE_EXTRA_S, PACE_FLOOR, PACE_MAX, PACE_MIN_LINES, PACE_RETRIES, SYL_MIN_S, TAIL_BLOB_S, TAIL_GAP_S,
    _syllables, cut_tail, pace_medians, pace_ratio, pace_syllables, pace_too_short,
)

ROOT = Path(__file__).parent
CACHE = ROOT / "chunks_cache" / "voice_lines"
SR = 48000
CHAPTER_FRAME_SAMPLES = SR // 30
VERSION = "1"
# Phiên bản phần xử lý SAU cache câu (cut_tail, level, fade, khoảng nghỉ, ghép). Đổi phần ấy thì tăng số này: wav cũ của Long được
# ghép lại từ cache câu, không gọi mô hình. Phần TRƯỚC cache (đọc, trim, tempo) thì tăng VERSION. 2 = có cut_tail (#1008);
# 3 = đọc lại câu chậm bất thường (lặp cả câu), kể cả câu lấy từ cache.
PROCESS_VERSION = "3"
# Đổi phiên bản trọng số model (hoặc ghi chú bất kỳ làm cũ cache) mà không đụng code: đặt VIENEU_MODEL_TAG.
# Không đặt = khoá cache y hệt trước đây, cache hiện có còn dùng được. Đổi bản VieNeu thì dùng `engine_id` trong plan, KHÔNG dùng
# biến này: nó không vào khoá wav cả bài và không ghi lại trong manifest, quên đặt một lần là bài lẫn hai bản.
MODEL_TAG = os.environ.get("VIENEU_MODEL_TAG", "")
FADE_S = 0.008          # fade đầu/cuối mỗi câu khi ghép -- chặn tiếng click ở chỗ nối
LEVEL_TARGET_DB = -23.0  # RMS đích khi bật spec["level"]
LEVEL_MAX_DB = 4.0       # không kéo một câu quá ±4 dB
RETRY_V3 = (0.8, 0.7, 0.9, 0.6)
RETRY_STD = (1.0, 0.9, 1.1, 0.8)
RULESET_PATH = ROOT / "tts_ruleset.json"


def clean(line: str) -> str:
    return line.replace("**", "").strip()


def default_pause(line: str, base: float, is_alt: bool = False, pause_ctx: bool = False,
                  previous_line: str | None = None) -> float:
    t = clean(line)
    if line.startswith("**") and line.endswith("**"):
        return max(base, 0.9)                  # tiêu đề chương: để thẻ chương thở
    if t.endswith("?"):
        return max(base, 0.6)
    if pause_ctx:
        if is_alt:
            return max(base, 0.7)              # câu trích kinh / giọng thứ hai: để lời kinh lắng
        if t.endswith(":") or t.endswith("…"):
            return max(base, 0.5)              # câu dẫn vào thoại / liệt kê: ngắt trước phần theo sau
        tail = t.rstrip('"”’»)]\' ')  # câu kết bằng ngoặc kép/ngoặc đơn vẫn là câu trọn
        if tail.endswith((",", ";")) or not tail[-1:].endswith((".", "!", "?", ":", "…")):
            return max(0.15, base * 0.4)         # vế còn tiếp: nghỉ ngắn
        if tail.endswith(".") and previous_line and not previous_line.strip().startswith("**"):
            previous = clean(previous_line)
            words = len(previous.split())
            if len(t.split()) <= 6 and words > 6:
                return base + 0.3               # câu ngắn sau câu dài: nhấn nhịp đỉnh
    return base


def trim(a: np.ndarray, sr: int, pad: float = 0.04, thresh_db: float = -45) -> np.ndarray:
    """Cắt lặng hai đầu (TTS tự thêm lặng không đều) -> khoảng nghỉ do kịch bản quyết."""
    if not len(a):
        return a
    win = int(sr * 0.01)
    n = len(a) // win
    if n < 3:
        return a
    rms = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1) + 1e-12)
    loud = np.where(20 * np.log10(rms / (rms.max() + 1e-12)) > thresh_db)[0]
    if not len(loud):
        return a
    s = max(0, loud[0] * win - int(pad * sr))
    e = min(len(a), (loud[-1] + 1) * win + int(pad * sr))
    return a[s:e]


def tempo(a: np.ndarray, sr: int, k: float) -> np.ndarray:
    """Đổi nhịp giữ cao độ (ffmpeg atempo, WSOLA -- sạch hơn phase vocoder với giọng nói)."""
    if abs(k - 1.0) < 1e-3:
        return a
    with tempfile.TemporaryDirectory() as td:
        src, dst = Path(td) / "a.wav", Path(td) / "b.wav"
        sf.write(src, a, sr)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", f"atempo={k}", str(dst)], check=True)
        b, _ = sf.read(dst, dtype="float32")
    return b


def suspect(text: str, a: np.ndarray, sr: int) -> str | None:
    """Đọc lồng / cụt: giọng Việt ~13-19 ký tự/giây."""
    dur, n = len(a) / sr, len(text)
    if dur > max(3.0, n / 13 * 2.2):
        return f"dài bất thường {dur:.1f}s cho {n} ký tự"
    if n > 12 and dur < n / 30:
        return f"ngắn bất thường {dur:.1f}s"
    return None


def pick_device() -> str:
    """VIENEU_DEVICE nếu có; không thì mps (Mac) > cuda > cpu."""
    env = os.environ.get("VIENEU_DEVICE")
    if env:
        return env
    try:
        import torch  # noqa: PLC0415
        if torch.backends.mps.is_available():
            return "mps"
        if torch.cuda.is_available():
            return "cuda"
    except Exception:  # noqa: BLE001 -- không có torch / backend hỏng: rơi về cpu
        pass
    return "cpu"


def _load_ruleset_raw() -> dict:
    try:
        data = json.loads(RULESET_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load_ruleset() -> dict:
    """Hồ sơ giọng theo kênh (dữ liệu). Không có file thì dict rỗng."""
    data = _load_ruleset_raw()
    return {k: v for k, v in data.items() if not str(k).startswith("_") and isinstance(v, dict)}


def new_tts(channel: str, **fields) -> dict:
    """Spec tts cho render MỚI: ruleset kênh + voice/tempo/pause... Plan cũ không gọi hàm này."""
    # wire_plan_row gọi hàm này cả với plan đã có: bản đọc chỉ lấy từ chính plan, không lấy từ hồ sơ kênh
    spec = {"pause_ctx": True, **{k: v for k, v in (load_ruleset().get(channel) or {}).items() if k != "engine_id"}}
    spec.update(fields)
    return spec


def long_narrator(channel: str) -> dict:
    """Giọng kể Long mới của kênh (tts_ruleset.json -> _long_narrator). Kênh chưa khai thì {}."""
    data = _load_ruleset_raw().get("_long_narrator") or {}
    prof = data.get(channel) if isinstance(data, dict) else None
    return dict(prof) if isinstance(prof, dict) else {}


def apply_long_narrator(channel: str, tts: dict) -> dict:
    """Đè giọng kể của kênh lên tts chép từ plan mẫu. Bỏ `tempos`, `cues` (đánh số theo câu của kịch bản mẫu,
    không khớp kịch bản mới) và `engine_id` của plan mẫu. Giữ alt (giọng trích kinh), voice_ta, pause."""
    prof = long_narrator(channel)
    out = {k: v for k, v in tts.items() if k not in ("tempos", "cues", "voice_ke", "donor", "engine_id")}
    out.setdefault("pause_ctx", True)
    if not prof:
        return out
    out.update(prof)
    return out


def retry_temps(engine: str, first: float | None = None) -> tuple[float, ...]:
    """Lần thử đầu = first (nếu có); cascade đọc lại = phần còn lại của dãy cũ, bỏ trùng."""
    base = RETRY_V3 if engine == "v3" else RETRY_STD
    if first is None:
        return base
    first = float(first)
    rest = tuple(t for t in base if abs(t - first) > 1e-9)
    return (first, *rest)


def mix_donor(preset: dict, donor_preset: dict) -> dict:
    """Giữ speaker_emb giọng kênh, lấy codes của donor (chỉ v3). Không sửa dict gốc."""
    out = dict(preset)
    out["codes"] = donor_preset["codes"]
    return out


CUES = ("thở dài", "cười")             # "hắng giọng" của 3.9.1 hay dính vào chữ đầu câu mồi, tách ra lẫn lời: không nhận


CUE_CARRIER = "Bà ngồi xuống bên bếp."   # câu mồi không có dấu ngắt: khoảng nghỉ duy nhất nằm giữa tiếng cảm xúc và lời
CUE_REST_S = 0.3                        # nghỉ giữa tiếng cảm xúc và câu
CUE_TRIES = 12


def cut_cue(a: np.ndarray, sr: int) -> np.ndarray | None:
    """Tách tiếng cảm xúc khỏi "[thở dài] <câu mồi>". None = lượt này dính liền lời, không tách sạch được."""
    win = max(1, int(sr * 0.01))
    n = len(a) // win
    if not n:
        return None
    rms = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1))
    loud = np.flatnonzero(rms > rms.max() * 0.03)
    gaps = np.flatnonzero(np.diff(loud) > 18)              # nghỉ từ 0,18 s
    if not len(gaps):
        return None
    g = int(gaps[-1])
    start, end, voice_at = int(loud[0]), int(loud[g]) + 1, int(loud[g + 1])
    if not 12 <= end - start <= 150 or (int(loud[-1]) - voice_at) < 80:       # 0,12-1,5 s; phần sau phải đủ dài để là cả câu mồi
        return None
    if np.sqrt((rms[start:end] ** 2).mean()) < 0.2 * np.sqrt((rms[voice_at:int(loud[-1])] ** 2).mean()):       # thở nhỏ tới mức không nghe ra
        return None
    return a[max(0, start - 3) * win: min(end + 8, voice_at - 2) * win]


def cue_clip(cue: str, voice: str, style: str, spec: dict, idx: int, eng, make):
    """(tiếng cảm xúc đứng riêng, eng). Đọc riêng rồi chèn vào khoảng nghỉ trước câu: lời của câu giữ nguyên từng mẫu, nên cắt đuôi,
    soát tốc độ, phụ đề và cache câu không bị tiếng thở làm sai. Mỗi chỗ một hạt giống để hai lần thở không giống hệt nhau."""
    key = hashlib.sha1(f"cue3|{CUE_CARRIER}|{cue}|{voice}|{idx}|{line_seed(spec, idx)}{tts_key.suffix(spec.get('engine_id'))}".encode()).hexdigest()[:20]
    cp = CACHE / f"{key}.wav"
    if cp.exists():
        os.utime(cp)
        return sf.read(cp, dtype="float32")[0], eng
    eng = eng or make()
    for n in range(CUE_TRIES):
        raw, _ = eng.say(f"[{cue}] {CUE_CARRIER}", voice, style, "v3", temperature=0.8, seed=(line_seed(spec, idx) or idx * 10) + 1000 * n)
        clip = cut_cue(raw if raw.ndim == 1 else raw.mean(axis=1), SR)
        if clip is not None:
            clip = fade(clip.astype("float32") * min(1.0, 0.98 / float(np.abs(clip).max())), SR)
            sf.write(cp, clip, SR)
            return clip, eng
    raise RuntimeError(f"câu {idx}: {voice} đọc {CUE_TRIES} lần không tách được tiếng {cue!r}. Bỏ tts.cues của câu này hoặc đổi seed")


def spoken_text(text: str, spec: dict) -> str:
    use_lexicon = spec.get("lexicon", True)
    new = {"ranges": tts_text.fix_ranges} if tts_key.resolve(spec.get("engine_id")) else {}
    if spec.get("text_mode") == "speech":
        return tts_lexicon.speech_text(text, lexicon=use_lexicon, **new)
    return tts_lexicon.apply(text, **new) if use_lexicon else text


def uses_new_cache(spec: dict) -> bool:
    """Có temperature / donor / text_mode trong spec → khoá cache mới. Vắng cả ba = khoá cũ."""
    return "temperature" in spec or "donor" in spec or "text_mode" in spec


def _seed_call(seed: int | None) -> None:
    if seed is None:
        return
    np.random.seed(int(seed))
    random.seed(int(seed))


def list_available_voices(engine: str = "standard") -> list[tuple[str, str]]:
    """Liệt kê danh sách các giọng có sẵn trong cấu hình TTS theo engine."""
    voices_cfg = _load_ruleset_raw().get("_voices") or {}
    catalog = voices_cfg.get(engine) or {}
    res: list[tuple[str, str]] = []
    for g in ("nam", "nu"):
        for item in catalog.get(g, []):
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                res.append((str(item[0]), str(item[1])))
    return res


def resolve_voice_ta(spec: dict) -> str:
    """Trả về giọng 'ta' cho nhân vật từ spec['voice_ta'] hoặc mặc định theo engine trong cấu hình."""
    engine = spec.get("engine", "v3")
    raw = _load_ruleset_raw()
    v = spec.get("voice_ta")
    if not v:
        defaults = raw.get("_default_voice_ta") or {}
        return str(defaults.get(engine, spec.get("voice", "")))
    aliases = (raw.get("_aliases") or {}).get(engine) or {}
    return str(aliases.get(str(v), v))


def line_donor(spec: dict, idx: int, engine: str) -> str | None:
    """Donor chỉ v3. Giọng alt không thừa kế donor của giọng chính."""
    if engine != "v3":
        return None
    voices = spec.get("voices")
    if voices and 0 <= idx - 1 < len(voices) and voices[idx - 1] == "ta":
        d = spec.get("donor_ta")
        return str(d) if d else None
    alt = spec.get("alt") or {}
    if idx in (alt.get("lines") or []):
        d = alt.get("donor")
        return str(d) if d else None
    d = spec.get("donor")
    return str(d) if d else None


def line_temperature(spec: dict, idx: int) -> float | None:
    voices = spec.get("voices")
    if voices and 0 <= idx - 1 < len(voices) and voices[idx - 1] == "ta" and "temperature_ta" in spec:
        return float(spec["temperature_ta"])
    alt = spec.get("alt") or {}
    if idx in (alt.get("lines") or []) and "temperature" in alt:
        return float(alt["temperature"])
    if "temperature" in spec:
        return float(spec["temperature"])
    return None


class Voices:
    """Hai model: "v3" (v3turbo 48 kHz, 14 giọng) và "standard" (24 kHz -- giọng các
    kênh đang dùng: Binh cho Phật giáo, Sơn cho Phong Thuỷ). Nạp model nào cần thì nạp."""

    def __init__(self, engine_id: str | None = None):
        self.engine_id = tts_key.resolve(engine_id)
        self.m: dict = {}
        self.retries = 0     # số lần phải đọc lại vì nghi lỗi (đếm theo lượt gọi say)

    def _model(self, engine: str):
        if engine not in self.m:
            if engine == "v3" and self.engine_id:
                from tts_core import client  # noqa: PLC0415
                self.m[engine] = client.get(self.engine_id)
                return self.m[engine]
            from vieneu import Vieneu  # noqa: PLC0415
            dev = pick_device()
            self.m[engine] = (Vieneu() if engine == "v3" else
                              Vieneu(mode="standard", backbone_device=dev, codec_device=dev))
        return self.m[engine]

    def _payload(self, model, voice: str, donor: str | None, engine: str):
        me = model.get_preset_voice(voice)
        if not donor or engine != "v3":
            return me
        return mix_donor(me, model.get_preset_voice(donor))

    def _infer_once(self, v, text: str, payload, style: str, engine: str, temp: float, seed: int | None):
        from scipy.signal import resample_poly  # noqa: PLC0415
        kw = {"style": style} if engine == "v3" else {"skip_normalize": False}
        if getattr(v, "remote", False):                    # tiến trình khác: hạt giống phải gửi kèm
            kw["seed"] = seed
        _seed_call(seed)
        if engine != "v3" and seed is not None:
            bb = getattr(v, "backbone", None)
            orig = getattr(bb, "__call__", None) if bb is not None else None
            if orig is not None:
                def _call(*a, **k):
                    k["seed"] = seed
                    return orig(*a, **k)
                bb.__call__ = _call
                try:
                    a = np.asarray(v.infer(text, voice=payload, temperature=temp, **kw), dtype="float32")
                finally:
                    bb.__call__ = orig
            else:
                a = np.asarray(v.infer(text, voice=payload, temperature=temp, **kw), dtype="float32")
        else:
            a = np.asarray(v.infer(text, voice=payload, temperature=temp, **kw), dtype="float32")
        if v.sample_rate != SR:
            a = resample_poly(a, SR, v.sample_rate).astype("float32")
        return a

    def say(self, text: str, voice: str, style: str, engine: str = "v3",
            temperature: float | None = None, donor: str | None = None,
            seed: int | None = None) -> tuple[np.ndarray, str | None]:
        """Trả (audio, lý_do_nghi_lỗi). lý_do = None nghĩa là đạt; khác None nghĩa là CẢ các lần thử đều nghi lỗi
        và audio trả về là lần cuối -- người gọi phải báo, KHÔNG được coi như đạt."""
        v = self._model(engine)
        payload = self._payload(v, voice, donor, engine)
        best, why = None, None
        for n, temp in enumerate(retry_temps(engine, temperature)):
            a = self._infer_once(v, text, payload, style, engine, temp,
                                 None if seed is None else int(seed) + n)
            best, why = a, suspect(text, a, SR)
            if why is None:
                return a, None
            self.retries += 1
            print(f"    nghi lỗi ({why}), đọc lại temp={temp}", file=sys.stderr, flush=True)
        return best, why


def line_cfg(spec: dict, idx: int) -> tuple[str, str, float, str]:
    voices = spec.get("voices")
    alt = spec.get("alt") or {}
    role = voices[idx - 1] if (voices and 0 <= idx - 1 < len(voices)) else None

    if role == "ta":
        voice = resolve_voice_ta(spec)
        style = spec.get("style_ta", spec.get("style", "doc_truyen"))
        tempo_val = spec.get("tempo_ta", spec.get("tempo", 1.0))
        engine = spec.get("engine_ta", spec.get("engine", "v3"))
    elif idx in (alt.get("lines") or []):
        voice = alt.get("voice", spec["voice"])
        style = alt.get("style", spec.get("style", "doc_truyen"))
        tempo_val = alt.get("tempo", spec.get("tempo", 1.0))
        engine = alt.get("engine", spec.get("engine", "v3"))
    else:
        voice = spec.get("voice_ke", spec.get("voice", "Binh"))
        style = spec.get("style", "doc_truyen")
        tempo_val = spec.get("tempo", 1.0)
        engine = spec.get("engine", "v3")

    k = (spec.get("tempos") or {}).get(str(idx), tempo_val)
    return (voice, style, float(k), engine)


def fade(a: np.ndarray, sr: int, secs: float = FADE_S) -> np.ndarray:
    """Fade đầu/cuối vài mili giây để chỗ nối câu không click. Không đổi độ dài."""
    n = min(int(secs * sr), len(a) // 2)
    if n < 2:
        return a
    a = a.copy()
    ramp = np.linspace(0.0, 1.0, n, dtype="float32")
    a[:n] *= ramp
    a[-n:] *= ramp[::-1]
    return a


def level(a: np.ndarray, target_db: float = LEVEL_TARGET_DB, max_db: float = LEVEL_MAX_DB) -> np.ndarray:
    """Đưa RMS phần có tiếng về target_db (dBFS), tối đa ±max_db; không để vượt đỉnh 0,98."""
    voiced = a[np.abs(a) > 0.01 * (np.abs(a).max() + 1e-12)]
    if not len(voiced):
        return a
    rms_db = 20 * np.log10(np.sqrt(np.mean(voiced.astype("float64") ** 2)) + 1e-12)
    gain_db = float(np.clip(target_db - rms_db, -max_db, max_db))
    g = 10 ** (gain_db / 20)
    peak = float(np.abs(a).max()) * g
    if peak > 0.98:
        g *= 0.98 / peak
    return (a * g).astype("float32")


def cache_key(engine: str, voice: str, style: str, k: float, spoken: str,
              temperature: float | None = None, donor: str | None = None,
              text_mode: str | None = None, seed: int | None = None, engine_id: str | None = None) -> str:
    suffix = tts_key.suffix(engine_id) if engine == "v3" else ""
    raw = f"{VERSION}|{engine}|{voice}|{style}|{k}|{tts_text.sound_key(spoken) if suffix else spoken}"
    if temperature is not None or donor not in (None, "") or text_mode not in (None, ""):
        t = "" if temperature is None else f"{float(temperature):.2f}"
        raw += f"|{t}|{donor or ''}|{text_mode or ''}"
        if seed is not None:
            raw += f"|s{int(seed)}"
    if MODEL_TAG:
        raw += f"|{MODEL_TAG}"
    raw += suffix
    return hashlib.sha1(raw.encode()).hexdigest()[:20]


def line_seed(spec: dict, idx: int) -> int | None:
    return None if spec.get("seed") is None else int(spec["seed"]) + idx * 10


def line_key(spec: dict, idx: int, spoken: str) -> str:
    """Khoá cache của câu idx (từ 1). Chỗ nào cần tìm file câu đã đọc thì gọi hàm này, đừng tự ghép khoá."""
    voice, style, k, engine = line_cfg(spec, idx)
    eid = spec.get("engine_id")
    if not uses_new_cache(spec):
        return cache_key(engine, voice, style, k, spoken, engine_id=eid)
    return cache_key(engine, voice, style, k, spoken, temperature=line_temperature(spec, idx), donor=line_donor(spec, idx, engine),
                     text_mode=spec.get("text_mode") or "production", seed=line_seed(spec, idx), engine_id=eid)


def _reread_slow(takes: list[dict], eng: Voices | None, again: bool, make) -> tuple[list[tuple[int, str | None]], Voices | None]:
    """Đọc lại câu chậm bất thường với hạt giống và nhiệt độ khác, giữ bản gần tốc độ thường nhất, sửa `takes` tại chỗ và ghi đè cache.
    Trả [(số câu, None = đã đọc lại được | lý do còn nghi)]. Câu đã đánh dấu .suspect từ lần trước thì chỉ báo, không đọc lại nữa
    (trừ khi `again`): câu vốn chậm thật không được tốn mô hình ở mọi lần dựng."""
    def secs(tk, a):
        return len(a) / SR * tk["k"]
    group = lambda tk: (tk["engine"], tk["voice"], tk["style"])  # noqa: E731
    med = pace_medians([(tk["spoken"], secs(tk, tk["a"]), group(tk)) for tk in takes])
    rated = [pace_ratio(tk["spoken"], secs(tk, tk["a"]), med.get(group(tk))) for tk in takes]
    # Điệp khúc lặp nguyên văn dùng chung một file cache: chỉ xử lý một lần, bản tốt không bị bản hỏng ghi đè.
    # Bản trượt `suspect` ở lượt 1 (vd bị cụt) không chậm nhưng cũng không phải bản tốt.
    done = {tk["cp"]: (tk["raw"], tk["a"], None) for tk, (_, bad) in zip(takes, rated) if not bad and not tk["qa"]}
    out: list[tuple[int, str | None]] = []
    for i, (tk, (best, bad)) in enumerate(zip(takes, rated), 1):
        if not bad:
            continue
        if tk["cp"] in done:
            tk["raw"], tk["a"], why = done[tk["cp"]]
            if why is None:                              # lượt 1 có thể vừa để bản hỏng của câu này lại trong cache
                sf.write(tk["cp"], tk["raw"], SR)
                tk["sp"].unlink(missing_ok=True)
            out.append((i, why))
            continue
        first, tried = best, tk["sp"].exists()
        if again or not tried:
            temps = retry_temps(tk["engine"], tk["temp"])
            for n in range(1, PACE_RETRIES + 1):
                try:
                    eng = eng or make()
                    raw, why = eng.say(tk["spoken"], tk["voice"], tk["style"], tk["engine"], temperature=temps[n % len(temps)],
                                       donor=tk["donor"], seed=(i * 10 if tk["seed"] is None else tk["seed"]) + 1000 * n)
                except Exception as exc:  # noqa: BLE001 -- câu đang có vẫn dùng được: báo, đừng làm hỏng cả bài
                    print(f"    câu {i}: không đọc lại được ({type(exc).__name__}: {exc})"[:200], file=sys.stderr, flush=True)
                    break
                tried = n == PACE_RETRIES or tried
                raw = tempo(trim(raw, SR), SR, tk["k"])
                a = cut_tail(tk["spoken"], raw, SR, tk["k"])
                ratio, still = pace_ratio(tk["spoken"], secs(tk, a), med[group(tk)])
                if why is None and ratio < best and not pace_too_short(tk["spoken"], secs(tk, a), med[group(tk)]):
                    best, bad = ratio, still
                    tk.update(raw=raw, a=a, new=True)
                if not bad:
                    break
        why = f"chậm gấp {best:.1f} lần câu thường, nghi đọc lặp" if bad else None
        if why and tried and not tk["sp"].exists():      # cùng thứ tự với lượt 1: dấu .suspect trước, wav sau. Chưa thử đủ lượt (mô hình
            tk["sp"].write_text(why, encoding="utf-8")   # lỗi) thì không đánh dấu, lần dựng sau còn đọc lại
        if tk.get("new"):
            sf.write(tk["cp"], tk["raw"], SR)
        if not why:
            tk["sp"].unlink(missing_ok=True)
        print(f"  [{i}/{len(takes)}] chậm gấp {first:.1f} lần -> {'còn nghi' if why else 'đã đọc lại'} ({best:.1f})  {tk['text'][:50]}", flush=True)
        done[tk["cp"]] = (tk["raw"], tk["a"], why)
        out.append((i, why))
    return out, eng


def check_engine(spec: dict, n_lines: int) -> None:
    """Bài ghi engine mới mà không câu nào đọc bằng nó, hoặc ghi nhầm chỗ, thì báo lỗi thay vì lặng lẽ đọc bằng bản cũ."""
    tts_key.check_place(spec, "engine_id", "tts")
    tts_key.check_place(spec.get("alt") or {}, None, "tts.alt")
    cues = spec.get("cues") or {}
    if not isinstance(cues, dict) or "cues" in (spec.get("alt") or {}):
        raise ValueError('tts.cues phải là {"số câu": "thở dài"} và nằm ngay trong tts, không nằm trong tts.alt')
    for no, cue in cues.items():
        if cue not in CUES or no not in {str(i) for i in range(1, n_lines + 1)}:
            raise ValueError(f"tts.cues[{no!r}] = {cue!r}: khoá là chuỗi số câu 1–{n_lines}, giá trị là một trong {', '.join(CUES)}")
        if not tts_key.resolve(spec.get("engine_id")) or line_cfg(spec, int(no))[3] != "v3":
            raise ValueError(f"tts.cues câu {no}: chỉ câu v3 của bản mới (tts.engine_id) đọc được tiếng cảm xúc, bản cũ đọc thành chữ")
    if tts_key.resolve(spec.get("engine_id")) and all(line_cfg(spec, i)[3] != "v3" for i in range(1, n_lines + 1)):
        raise ValueError(f"tts.engine_id = {spec['engine_id']} nhưng mọi câu đều dùng engine {spec.get('engine')!r}: chỉ câu \"v3\" đọc bằng bản mới")


def synth(lines: list[str], spec: dict, out_wav: Path) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    eng = None
    check_engine(spec, len(lines))                         # sai thì dừng trước khi đọc câu nào
    engine_id = tts_key.resolve(spec.get("engine_id"))

    def make() -> Voices:
        return Voices(engine_id) if engine_id else Voices()
    parts, segs, t = [], [], 0.0
    sample_cursor = 0
    qa_failed: list[dict] = []
    tails: list[int] = []                    # câu vừa cắt tiếng thừa ở cuối
    use_level = bool(spec.get("level", False))
    pause_ctx = bool(spec.get("pause_ctx", False))
    alt_lines = set((spec.get("alt") or {}).get("lines") or [])
    voices = spec.get("voices")
    base = float(spec.get("pause", 0.35))
    pauses = {int(k): float(v) for k, v in (spec.get("pauses") or {}).items()}
    re_tts_suspect = bool(spec.get("qa_strict")) or os.environ.get("VIENEU_RETTS_SUSPECT") == "1"
    takes: list[dict] = []
    for i, line in enumerate(lines, 1):                  # lượt 1: đọc hoặc lấy từ cache; ghép ở lượt 2, sau khi soát tốc độ
        text = clean(line)
        spoken = spoken_text(text, spec)
        role = voices[i - 1] if (voices and 0 <= i - 1 < len(voices)) else None
        voice, style, k, engine = line_cfg(spec, i)
        donor = line_donor(spec, i, engine)
        first_temp = line_temperature(spec, i)
        seed = line_seed(spec, i)
        key = line_key(spec, i, spoken)
        cp = CACHE / f"{key}.wav"
        sp = CACHE / f"{key}.suspect"
        is_hit = cp.exists() and not (sp.exists() and re_tts_suspect)
        if is_hit:
            os.utime(cp)   # đánh dấu "vừa dùng" -- hf_cleanup chỉ dọn câu lâu không dùng
            a, _ = sf.read(cp, dtype="float32")
            why = None
            if sp.exists():
                why = sp.read_text(encoding="utf-8").strip() or "nghi lỗi từ cache"
                qa_failed.append({"line": i, "reason": why, "text": text[:80], "from_cache": True})
        else:
            if eng is None:
                eng = make()
            a, why = eng.say(spoken, voice, style, engine, temperature=first_temp,
                             donor=donor, seed=seed)
            a = tempo(trim(a, SR), SR, k)
            # Ghi dấu .suspect TRƯỚC wav: bị ngắt giữa hai lệnh thì câu nghi lỗi không lọt vào cache như câu sạch
            # (ngược lại, câu sạch còn dấu cũ chỉ bị coi là nghi lỗi -- an toàn).
            if why is not None:
                sp.write_text(why, encoding="utf-8")
                qa_failed.append({"line": i, "reason": why, "text": text[:80], "from_cache": False})
            sf.write(cp, a, SR)        # câu nghi lỗi sau mọi lần thử VẪN ghi cache
            if why is None:
                sp.unlink(missing_ok=True)
            tag_info = f" [{role}]" if role else ""
            print(f"  [{i}/{len(lines)}]{tag_info} {voice} {len(a) / SR:.1f}s  {text[:50]}", flush=True)
        if a.ndim > 1:
            a = a.mean(axis=1)
        # cut_tail áp cả câu lấy từ cache: cache giữ nguyên bản gốc
        takes.append({"text": text, "spoken": spoken, "role": role, "voice": voice, "style": style, "k": k, "engine": engine, "donor": donor,
                      "temp": first_temp, "seed": seed, "cp": cp, "sp": sp, "raw": a, "a": cut_tail(spoken, a, SR, k), "hit": is_hit,
                      "qa": why is not None})
    slow, eng = _reread_slow(takes, eng, re_tts_suspect, make)
    fixed = [i for i, why in slow if why is None]
    qa_failed = [q for q in qa_failed if q["line"] not in fixed]
    for i, why in slow:
        if why is not None and not any(q["line"] == i for q in qa_failed):
            qa_failed.append({"line": i, "reason": why, "text": takes[i - 1]["text"][:80], "from_cache": takes[i - 1]["hit"]})
    qa_failed.sort(key=lambda q: q["line"])
    for i, line in enumerate(lines, 1):
        tk = takes[i - 1]
        text, spoken, role, voice, a = tk["text"], tk["spoken"], tk["role"], tk["voice"], tk["a"]
        if len(a) < len(tk["raw"]):
            tails.append(i)
        if use_level:
            a = level(a)
        else:
            peak = float(np.abs(a).max())
            if peak > 0.98:
                a = (a * (0.98 / peak)).astype("float32")
        a = fade(a, SR)
        if (cue := (spec.get("cues") or {}).get(str(i))):    # chèn vào khoảng nghỉ trước câu, tròn khung hình để thẻ chương không trôi mốc
            clip, eng = cue_clip(cue, voice, tk["style"], spec, i, eng, make)
            room = np.zeros(-(-(len(clip) + int(CUE_REST_S * SR)) // CHAPTER_FRAME_SAMPLES) * CHAPTER_FRAME_SAMPLES, dtype="float32")
            room[: len(clip)] = clip
            parts.append(room)
            sample_cursor += len(room)
            t += len(room) / SR
        seg_start = sample_cursor / SR if pause_ctx else t
        seg_end = (sample_cursor + len(a)) / SR if pause_ctx else t + len(a) / SR
        seg = {"start": round(seg_start, 3), "end": round(seg_end, 3), "text": text, "voice": voice}
        if pause_ctx:  # mốc theo mẫu: khoá cache chương so khớp chính xác, không dính sai số làm tròn ms
            seg["s0"], seg["s1"] = sample_cursor, sample_cursor + len(a)
        if role:
            seg["role"] = role
        if cue:
            seg["cue"] = cue
        if spoken != text:
            seg["spoken"] = spoken
        segs.append(seg)
        is_second_voice = (i in alt_lines) or (role == "ta")
        gap = pauses.get(i, default_pause(line, base, is_second_voice, pause_ctx=pause_ctx,
                                          previous_line=lines[i - 2] if i > 1 else None)) if i < len(lines) else 0.6
        gap_samples = int(gap * SR)
        next_line = lines[i] if i < len(lines) else ""
        is_chapter_title = (i < len(lines) and i + 1 > 1 and next_line.startswith("**")
                            and next_line.endswith("**") and next_line.count("**") == 2)
        if pause_ctx and is_chapter_title:
            # Round in samples, not accumulated seconds: prior audio length is integral
            # samples, so every chapter title lands on an exact 30 fps boundary.
            gap_samples += (-(sample_cursor + len(a) + gap_samples)) % CHAPTER_FRAME_SAMPLES
        parts += [a, np.zeros(gap_samples, dtype="float32")]
        if pause_ctx:
            sample_cursor += len(a) + gap_samples
            t = sample_cursor / SR
        else:
            t += len(a) / SR + gap
    audio = np.concatenate(parts)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out_wav, audio, SR)
    retried = eng.retries if eng else 0
    manifest = {"output_file": out_wav.name, "process_version": PROCESS_VERSION, "voice": spec["voice"], "duration_s": round(len(audio) / SR, 2),
                "n_chunks": len(lines), "n_retried": retried, "n_failed_qa": len(qa_failed),
                "qa_failed_lines": qa_failed, "tail_cut_lines": tails, "slow_fixed_lines": fixed, "segments": segs,
                "content_type": "Long", "tts": spec}
    if engine_id:
        old = [i for i, tk in enumerate(takes, 1) if tk["engine"] != "v3"]
        manifest["engine"] = {"id": engine_id, **({"cau_ban_cu": old} if old else {}), **{k: tts_key.engines()[engine_id][k] for k in ("packages", "init", "style")}}
    if spec.get("voice_ta") or (voices and "ta" in voices):
        manifest["voice_ta"] = resolve_voice_ta(spec)
    if voices:
        manifest["voices_summary"] = {v: voices.count(v) for v in set(voices)}
    if spec.get("asr_check", os.environ.get("VIENEU_ASR_CHECK") == "1"):
        # Nghe lại câu rủi ro bằng ASR (hf_asr_check) -- TẮT mặc định. Lỗi ASR (thiếu model, không tải được) không làm
        # hỏng TTS: ghi vào manifest và đi tiếp.
        try:
            import hf_asr_check  # noqa: PLC0415
            rep = hf_asr_check.check(out_wav, manifest, model_name=spec.get("asr_model", hf_asr_check.DEFAULT_MODEL),
                                     check_all=bool(spec.get("asr_all", False)), alt_lines=alt_lines)
            manifest["asr"] = {k: rep[k] for k in ("model", "n_checked", "n_cached", "asr_seconds", "audio_seconds", "xrt")}
            manifest["asr_failed_lines"] = [{"line": r["line"], "wer": r["wer"], "ref": r["ref"], "hyp": r["hyp"]}
                                            for r in rep["flagged"]]
            manifest["n_failed_qa"] += len(rep["flagged"])
        except Exception as exc:  # noqa: BLE001
            manifest["asr_error"] = f"{type(exc).__name__}: {exc}"[:300]
            print(f"CẢNH BÁO: ASR không chạy được ({manifest['asr_error']}) -- bỏ qua bước soát ASR.", file=sys.stderr)
    out_wav.with_suffix(".json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    # python hf_voice.py script.txt spec.json out.wav
    lines = [l.strip() for l in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if l.strip()]
    spec = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    m = synth(lines, spec, Path(sys.argv[3]))
    for bad in m["qa_failed_lines"]:
        print(f"CẢNH BÁO QA: dòng {bad['line']} nghi lỗi sau mọi lần thử ({bad['reason']}): {bad['text']}", file=sys.stderr)
    for bad in m.get("asr_failed_lines", []):
        print(f"CẢNH BÁO QA: dòng {bad['line']} ASR lệch {bad['wer']:.0%} -- đáng lẽ: {bad['ref']} | nghe được: {bad['hyp']}",
              file=sys.stderr)
    print(json.dumps({"ok": True, "duration_s": m["duration_s"], "n_retried": m["n_retried"],
                      "n_failed_qa": m["n_failed_qa"]}))
    # qa_strict: dừng để người xem lại thay vì ghép tiếng hỏng vào video; mặc định chỉ cảnh báo (không chặn render).
    sys.exit(2 if (spec.get("qa_strict") and m["n_failed_qa"]) else 0)

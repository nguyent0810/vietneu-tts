"""Bước 2 của best-of-N: Whisper (large-v3-turbo, CUDA hoặc CPU) nghe lại các bản đọc trong tts/takes.json.

    python motion/long/stt_takes.py <topic>

Ghi tts/transcripts.json {tên_file: chữ nghe được}; file đã nghe rồi thì bỏ qua (chạy lại an toàn).
Chấm điểm + chọn bản ở `build_long.py <topic> pick` (cần bộ chuẩn hoá số->chữ của vieneu).

Tăng tốc (03/12/2026):
- Windows: tắt EcoQoS (power throttling) + ưu tiên ABOVE_NORMAL; tiến trình nền bị dồn vào nhân E (~3,5 nhân), 13,5 s/bản -> ~5,5 s/bản.
- Dừng sớm: nghe bản 0 của mọi câu trước, rồi bản 1, 2...; câu nào đã có bản lỗi <= STT_EARLY (mặc định 0.02) thì bỏ các bản còn lại.
  STT_EARLY=0 tắt. Chấm bằng đúng hàm của `pick` (take_score.py); không có bộ chuẩn hoá vieneu thì tự tắt dừng sớm.
"""
import pathlib, sys  # noqa: E401
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from factory.console import utf8_console  # noqa: E402
utf8_console()  # console Windows cp1252 không in được tiếng Việt (retro 2 mục 7)
import json
import os
import time
from pathlib import Path

import take_score

DEFAULT_THREADS = 6
DEFAULT_EARLY = 0.02


def tune_process():
    """Windows: tắt power throttling (EcoQoS) và đặt ưu tiên ABOVE_NORMAL. Nơi khác / lỗi: bỏ qua."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        h = k32.GetCurrentProcess()

        class PowerThrottling(ctypes.Structure):
            _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]

        st = PowerThrottling(1, 1, 0)     # ControlMask=EXECUTION_SPEED, StateMask=0 -> không throttle
        ok = bool(k32.SetProcessInformation(h, 4, ctypes.byref(st), ctypes.sizeof(st)))   # 4 = ProcessPowerThrottling
        k32.SetPriorityClass(h, 0x00008000)   # ABOVE_NORMAL_PRIORITY_CLASS
        return ok
    except Exception:
        return False


def patch_av():
    """PyAV bản cũ không nhận `metadata_errors` mà faster-whisper truyền vào av.open: bỏ kwarg đó khi gặp TypeError."""
    try:
        import av
    except Exception:
        return False
    orig = av.open
    if getattr(orig, "_stt_patched", False):
        return True

    def _open(*a, **kw):
        try:
            return orig(*a, **kw)
        except TypeError:
            if "metadata_errors" not in kw:
                raise
            kw.pop("metadata_errors")
            return orig(*a, **kw)
    _open._stt_patched = True
    av.open = _open
    return True


def get_threads():
    return int(os.environ.get("STT_THREADS", 0) or 0) or DEFAULT_THREADS


def get_early():
    try:
        return float(os.environ.get("STT_EARLY", DEFAULT_EARLY))
    except ValueError:
        return DEFAULT_EARLY


def select_device():
    import ctranslate2
    try:
        return ("cuda", "float16") if ctranslate2.get_cuda_device_count() > 0 else ("cpu", "int8")
    except RuntimeError:
        return "cpu", "int8"


def load_normalizer():
    try:
        from vieneu_utils.phonemize_text import PuncNormalizer
        return PuncNormalizer()
    except Exception:
        return None


def transcribe_all(rows, hyp, transcribe, save, nz=None, early=DEFAULT_EARLY, log=print, save_every=100):
    """Nghe theo thứ tự chỉ số take. `transcribe(file) -> str`; `save(hyp)` ghi transcripts.json.
    Trả về (số bản đã nghe, số bản bỏ qua nhờ dừng sớm)."""
    use_early = bool(nz) and early > 0
    rounds = max((len(r["files"]) for r in rows), default=0)
    done = skipped = 0
    t0 = time.time()
    for k in range(rounds):
        for r in rows:
            if k >= len(r["files"]):
                continue
            f = r["files"][k]
            if f in hyp:
                continue
            if use_early:
                best = take_score.best_error(r, hyp, nz)
                if best is not None and best <= early:
                    skipped += 1
                    continue
            hyp[f] = transcribe(f)
            done += 1
            if done % save_every == 0:
                save(hyp)
                log(f"  {done} bản ({time.time() - t0:.0f}s)")
    save(hyp)
    log(f"xong: nghe {done} bản, bỏ qua {skipped} bản nhờ dừng sớm ({time.time() - t0:.0f}s)")
    return done, skipped


def main(topic):
    tune_process()
    patch_av()
    if hasattr(os, "add_dll_directory"):
        for _d in (Path(sys.prefix) / "Lib" / "site-packages" / "nvidia").glob("*/bin"):
            os.add_dll_directory(str(_d))
            os.environ["PATH"] = str(_d) + os.pathsep + os.environ["PATH"]
    from faster_whisper import WhisperModel
    root = Path(__file__).resolve().parents[2]
    cache = root / "output" / "long" / topic / "tts"
    rows = json.loads((cache / "takes.json").read_text(encoding="utf-8"))
    out_f = cache / "transcripts.json"
    hyp = json.loads(out_f.read_text(encoding="utf-8")) if out_f.exists() else {}
    total = sum(len(r["files"]) for r in rows)
    print(f"{total - sum(f in hyp for r in rows for f in r['files'])} bản chưa nghe ({len(hyp)} đã có)", flush=True)
    device, compute_type = select_device()
    print(f"Thiết bị STT: {device} ({compute_type})", flush=True)
    threads = get_threads()
    m = WhisperModel("large-v3-turbo", device=device, compute_type=compute_type,
                     cpu_threads=threads if device == "cpu" else 0)
    if device == "cpu":
        print(f"Luồng CPU: {threads}", flush=True)
    early = get_early()
    nz = load_normalizer() if early > 0 else None
    if early > 0 and nz is None:
        print("Không có bộ chuẩn hoá vieneu trong venv này: tắt dừng sớm", flush=True)
    print(f"Dừng sớm: {early if nz else 'tắt'}", flush=True)

    def transcribe(f):
        # KHÔNG dùng initial_prompt = câu viết: Whisper sẽ "nghe" theo chữ mẫu và che mất lỗi đọc sai số/nuốt chữ
        segs, _ = m.transcribe(str(cache / f), language="vi", beam_size=5, vad_filter=False, condition_on_previous_text=False)
        return " ".join(s.text.strip() for s in segs)

    def save(h):
        out_f.write_text(json.dumps(h, ensure_ascii=False, indent=0), encoding="utf-8")

    transcribe_all(rows, hyp, transcribe, save, nz=nz, early=early, log=lambda s: print(s, flush=True))


if __name__ == "__main__":
    main(sys.argv[1])

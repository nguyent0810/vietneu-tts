"""Chạy motion/long/stt_takes.py với PyAV 19 (bỏ tham số metadata_errors mà faster-whisper truyền).

    python tools/lead/stt_wrap.py <đối số của stt_takes.py ...>

Chạy từ thư mục creator_v2. Trên Windows: tắt EcoQoS, ưu tiên AboveNormal, STT_THREADS=6 (audit 03/12: 16 luồng chỉ
ăn 3,5 nhân, 13,5 s/bản -> ~5,5 s/bản). Trên máy khác chỉ vá av.open.
"""
from __future__ import annotations

import os
import runpy
import sys


def _full_speed() -> None:
    import ctypes
    from ctypes import wintypes as w

    class S(ctypes.Structure):
        _fields_ = [("Version", w.ULONG), ("ControlMask", w.ULONG), ("StateMask", w.ULONG)]
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = w.HANDLE
    k.SetProcessInformation.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    s = S(1, 1, 0)
    k.SetProcessInformation(k.GetCurrentProcess(), 4, ctypes.byref(s), ctypes.sizeof(s))
    k.SetPriorityClass.argtypes = [w.HANDLE, w.DWORD]
    k.SetPriorityClass(k.GetCurrentProcess(), 0x8000)


def main() -> None:
    import av
    if os.name == "nt":
        try:
            _full_speed()
        except Exception as e:  # noqa: BLE001
            print("stt_wrap: bỏ qua full_speed:", e, flush=True)
    os.environ.setdefault("STT_THREADS", "6")
    _open = av.open

    def _patched(*a, **k):
        k.pop("metadata_errors", None)
        return _open(*a, **k)
    av.open = _patched
    sys.argv = ["motion/long/stt_takes.py"] + sys.argv[1:]
    runpy.run_path("motion/long/stt_takes.py", run_name="__main__")


if __name__ == "__main__":
    main()

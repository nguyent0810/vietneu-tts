"""Tiến trình nền chạy đủ nhân trên Windows.

Job tách rời (tools/runners) bị Windows xếp EcoQoS: dồn vào nhân E. Đo 03/12/2026 trên i7-12700:
STT 16 luồng chỉ ăn ~3,5 nhân (13,5 s/bản); TTS takes ăn 1,6 nhân, tắt throttling lên 4,4 nhân.
"""
import os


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

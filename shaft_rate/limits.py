"""Keep this project out of the way: idle priority, cores 0-1 only, one numeric thread.

Import before numpy.
"""
import os
import sys

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"


def apply(mask: int = 3) -> bool:
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
    h = k.GetCurrentProcess()
    ok = bool(k.SetPriorityClass(h, 0x40)) and bool(k.SetProcessAffinityMask(h, mask))
    if not ok:
        raise OSError("could not lower priority/affinity")
    return ok


apply()

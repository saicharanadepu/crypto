"""Opt-in diagnostics; no strategy or ledger changes."""
import time
import tracemalloc
import sys

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in (
                "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage",
            )
        ]

    def peak_rss_bytes():
        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        read = kernel.K32GetProcessMemoryInfo
        read.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD]
        read.restype = wintypes.BOOL
        if not read(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return counters.PeakWorkingSetSize
else:
    import resource

    def peak_rss_bytes():
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return rss * (1 if sys.platform == "darwin" else 1024)

def measure_cycle(conn, fetch, *, cycle=None):
    if cycle is None:
        from fresh_market_worker_v2 import run_cycle
        cycle=run_cycle
    calls={}
    def counted(step,asset):
        key=f"{asset}:{step}"
        calls[key]=calls.get(key,0)+1
        return fetch(step,asset)
    owned=not tracemalloc.is_tracing()
    if owned:
        tracemalloc.start()
    before=tracemalloc.get_traced_memory()[0]
    start=time.perf_counter()
    cpu_start=time.process_time()
    try:
        result=cycle(conn,fetch=counted)
        current,peak=tracemalloc.get_traced_memory()
        return result,dict(seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu_start,
            provider_calls=sum(calls.values()),
            calls_by_scope=calls,python_retained_bytes=current-before,
            python_peak_bytes=peak,process_lifetime_peak_rss_bytes=peak_rss_bytes())
    finally:
        if owned:
            tracemalloc.stop()

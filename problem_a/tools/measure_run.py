#!/usr/bin/env python3
"""OFFLINE: measure wall time and peak memory of the COMPLETE run (read -> match -> write).

Cross-platform and standard library only. This is a NEW helper; it does not replace any
existing local profiling tool.
  * POSIX  : child peak RSS from resource.getrusage(RUSAGE_CHILDREN)  (verified on Linux here)
  * Windows: polls GetProcessMemoryInfo via ctypes while the child runs and keeps the last
             PeakWorkingSetSize  (code path NOT executed in the Linux sandbox -> unverified)

    python3 tools/measure_run.py data/register_a.csv data/register_b.csv out/matches.csv
    python3 tools/measure_run.py ... --python-module     # run `python -m reconciler.main` instead of run.sh
"""
import argparse, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _win_peak_mb(proc):
    import ctypes
    from ctypes import wintypes

    class PMC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                           "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                           "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]

    k32, psapi = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("psapi", use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    h = k32.OpenProcess(0x0400 | 0x0010, False, proc.pid)   # QUERY_INFORMATION | VM_READ
    peak = 0
    pmc = PMC(); pmc.cb = ctypes.sizeof(PMC)
    while proc.poll() is None:
        if h and psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
            peak = max(peak, pmc.PeakWorkingSetSize)
        time.sleep(0.02)
    if h:
        k32.CloseHandle(h)
    return peak / (1024 * 1024)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a"); ap.add_argument("b"); ap.add_argument("out")
    ap.add_argument("--python-module", action="store_true", help="run python -m reconciler.main (default on Windows)")
    args = ap.parse_args()
    env = dict(os.environ, PYTHONPATH=str(ROOT) + os.pathsep + os.environ.get("PYTHONPATH", ""), OMP_NUM_THREADS="1")
    if os.name == "nt" or args.python_module:
        cmd = [sys.executable, "-B", "-m", "reconciler.main", args.a, args.b, args.out]
    else:
        cmd = ["sh", str(ROOT / "run.sh"), args.a, args.b, args.out]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    if os.name == "nt":
        proc = subprocess.Popen(cmd, env=env, cwd=str(ROOT))
        peak = _win_peak_mb(proc); rc = proc.wait(); how = "ctypes GetProcessMemoryInfo PeakWorkingSetSize (polled)"
    else:
        import resource
        rc = subprocess.run(cmd, env=env, cwd=str(ROOT)).returncode
        ru = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        peak = ru / (1024 * 1024) if sys.platform == "darwin" else ru / 1024
        how = "resource.getrusage(RUSAGE_CHILDREN).ru_maxrss"
    wall = time.perf_counter() - t0
    size = Path(args.out).stat().st_size if Path(args.out).exists() else -1
    print(f"command: {' '.join(cmd)}")
    print(f"exit code {rc} | wall {wall:.2f}s (process start to exit, includes interpreter start-up and output write) | "
          f"peak memory {peak:.0f} MB via {how} | output {size:,} bytes")
    sys.exit(rc)


if __name__ == "__main__":
    main()

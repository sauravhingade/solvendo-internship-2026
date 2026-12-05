#!/usr/bin/env python3
"""Offline evaluation of candidate generation.  NOT part of the submitted runtime.

Reads sample_key.csv (labels) -- the runtime never does.  By default only the DEV
half of the key (fixed split by A id, tools/split.py) is used.  The holdout half
is only read with --split holdout --final-holdout-check, and must not be used
for tuning.

    python3 tools/eval_candidates.py                      # dev report + 3 timed passes
    python3 tools/eval_candidates.py --set tok_min_shared=1 --repeats 1   # dev experiment
"""

import argparse
import collections
import dataclasses
import json
import statistics
import sys
import time
from pathlib import Path


def peak_rss_mb():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        get_process_memory_info = psapi.GetProcessMemoryInfo
        get_process_memory_info.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(ProcessMemoryCounters),
            wintypes.DWORD,
        ]
        get_process_memory_info.restype = wintypes.BOOL
        get_current_process = ctypes.WinDLL("kernel32").GetCurrentProcess
        get_current_process.restype = wintypes.HANDLE
        if not get_process_memory_info(
            get_current_process(), ctypes.byref(counters), counters.cb
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        return counters.PeakWorkingSetSize / (1024 * 1024)

    import resource

    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss / (1024 * 1024 if sys.platform == "darwin" else 1024)


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from reconciler.candidates import BLOCK_NAMES, Config  # noqa: E402
from reconciler.pipeline import candidate_stage  # noqa: E402
from reconciler.records import read_register  # noqa: E402
from split import is_dev  # noqa: E402


def parse_overrides(items):
    cfg = Config()
    types = {f.name: f.type for f in dataclasses.fields(Config)}
    for it in items:
        k, v = it.split("=", 1)
        if k not in types:
            sys.exit(f"unknown config field {k!r}; have {sorted(types)}")
        t = types[k]
        setattr(
            cfg,
            k,
            (v.lower() in ("1", "true", "yes"))
            if t in (bool, "bool")
            else (int(v) if t in (int, "int") else v),
        )
    return cfg


def pct(sorted_vals, q):
    return sorted_vals[min(len(sorted_vals) - 1, int(q * len(sorted_vals)))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", default=str(ROOT / "data/register_a.csv"))
    ap.add_argument("--b", default=str(ROOT / "data/register_b.csv"))
    ap.add_argument("--key", default=str(ROOT / "data/sample_key.csv"))
    ap.add_argument("--split", choices=["dev", "holdout"], default="dev")
    ap.add_argument(
        "--final-holdout-check",
        action="store_true",
        help="required to read holdout labels; never use for tuning",
    )
    ap.add_argument("--repeats", type=int, default=3, help="timed full passes")
    ap.add_argument(
        "--set",
        action="append",
        default=[],
        metavar="FIELD=VALUE",
        help="override a Config field",
    )
    ap.add_argument("--misses", type=int, default=12, help="missed dev pairs to print")
    ap.add_argument("--json", help="write the metrics to this path")
    args = ap.parse_args()
    if args.split == "holdout" and not args.final_holdout_check:
        sys.exit("refusing to read holdout labels without --final-holdout-check")
    cfg = parse_overrides(args.set)
    want = (lambda a: is_dev(a)) if args.split == "dev" else (lambda a: not is_dev(a))

    # ---------------------------------------------------------- timed passes
    runs = []
    for r in range(args.repeats):
        w0, c0 = time.perf_counter(), time.process_time()
        A, B, pairs, st = candidate_stage(args.a, args.b, cfg)
        w, c = time.perf_counter() - w0, time.process_time() - c0
        runs.append(
            {
                "wall_s": w,
                "cpu_s": c,
                **st["timing"],
                "blocks_s": dict(st["seconds"]),
                "peak_rss_mb": peak_rss_mb(),
            }
        )
    nb, na = len(B), len(A)
    print(
        f"== registers: A={na:,} rows, B={nb:,} rows | config overrides: {args.set or 'none'} | split: {args.split}"
    )
    print(
        f"\n== timing: full pass = read CSV + city vocab + normalise + all blocks (no scoring), {args.repeats} runs, 1 process"
    )
    for i, r in enumerate(runs, 1):
        print(
            f"  run {i}: wall {r['wall_s']:.2f}s  cpu {r['cpu_s']:.2f}s | read {r['read_csv']:.2f}  vocab {r['geo_vocab']:.2f}  "
            f"normalise {r['normalise']:.2f}  candidates {r['candidates']:.2f} | peak RSS so far {r['peak_rss_mb']:.0f} MB"
        )
    print(
        "  per-block seconds (last run):",
        {k: round(v, 2) for k, v in runs[-1]["blocks_s"].items()},
    )
    walls = [r["wall_s"] for r in runs]
    print(
        f"  wall min/median/max: {min(walls):.2f} / {statistics.median(walls):.2f} / {max(walls):.2f} s"
    )

    # --------------------------------------------------------- labels (dev)
    key_rows = [
        l.split(",")
        for l in Path(args.key).read_text(encoding="utf-8").splitlines()[1:]
        if l.strip()
    ]
    key_a = sorted({a for a, _ in key_rows if want(a)})
    truth = {(a, b) for a, b in key_rows if b and want(a)}
    print(
        f"\n== labels ({args.split}): {len(key_a):,} A rows in key ({sum(1 for a, b in key_rows if want(a) and not b):,} with no match), "
        f"{len(truth):,} true pairs"
    )
    ia = {r.rid: r.idx for r in A}
    ib = {r.rid: r.idx for r in B}
    by_a = collections.defaultdict(list)
    for k, m in pairs.items():
        by_a[k // nb].append((k % nb, m))

    # ------------------------------------------------------------ sizes
    cnt = [len(by_a.get(i, ())) for i in range(na)]
    sc = sorted(cnt)
    print(f"\n== candidate set: {len(pairs):,} pairs total")
    print(
        f"  candidates per A row: mean {len(pairs) / na:.2f}  median {statistics.median(cnt)}  p95 {pct(sc, 0.95)}  p99 {pct(sc, 0.99)}  max {sc[-1]}  "
        f"| A rows with 0 candidates: {sum(1 for c in cnt if c == 0):,} ({sum(1 for c in cnt if c == 0) / na:.1%})"
    )
    print("  per block (pairs proposing / pairs ONLY this block proposed):")
    tot = collections.Counter()
    only = collections.Counter()
    for m in pairs.values():
        for bit in BLOCK_NAMES:
            if m & bit:
                tot[bit] += 1
                if m == bit:
                    only[bit] += 1
    for bit, nm in BLOCK_NAMES.items():
        if tot[bit] or bit in (1, 2, 4, 8, 16):
            print(f"    {nm:9s} {tot[bit]:9,d} / {only[bit]:9,d}")
    dev_cands = [
        (i, j, m) for a in key_a for (j, m) in by_a.get(ia[a], ()) for i in (ia[a],)
    ]
    hit_set = {(a, b) for (a, b) in truth if ((ia[a] * nb + ib[b]) in pairs)}
    print(
        f"  candidates for the {len(key_a):,} {args.split} A rows: {len(dev_cands):,} "
        f"(candidate precision, info only: {len(hit_set) / max(1, len(dev_cands)):.3f})"
    )

    # ------------------------------------------------------------ recall
    n = len(truth)
    print(
        f"\n== candidate-generation RECALL on {args.split}: {len(hit_set):,}/{n:,} = {len(hit_set) / n:.4f}"
    )
    print("  by block (alone / lost if this block were removed):")
    for bit, nm in BLOCK_NAMES.items():
        alone = sum(1 for a, b in truth if pairs.get(ia[a] * nb + ib[b], 0) & bit)
        lost = sum(1 for a, b in truth if pairs.get(ia[a] * nb + ib[b], 0) == bit)
        if alone or bit in (1, 2, 4, 8, 16):
            print(
                f"    {nm:9s} alone {alone:4d} ({alone / n:.3f})   uniquely-found {lost:4d} ({lost / n:.4f})"
            )

    # ------------------------------------------------------------ misses
    raw_a = {r["record_id"]: r for r in read_register(args.a)}
    raw_b = {r["record_id"]: r for r in read_register(args.b)}
    Ar = {r.rid: r for r in A}
    Br = {r.rid: r for r in B}
    cat = collections.Counter()
    ex = collections.defaultdict(list)
    for a, b in sorted(truth - hit_set):
        x, y = Ar[a], Br[b]
        if not x.core or not y.core:
            c = "empty name on a side"
        elif not (set(x.core) & set(y.core)):
            c = "no shared name token (renamed-like)"
        elif len(set(x.core) & set(y.core)) < 2:
            c = "only 1 shared token"
        else:
            c = "shares >=2 tokens but none eligible / guard"
        corr = [
            nm
            for nm, ok in (
                ("date", bool(set(x.fulls) & set(y.fulls))),
                ("addr", bool(x.addr and x.addr == y.addr)),
                ("ref", bool(x.ref and x.ref == y.ref)),
            )
            if ok
        ]
        cat[c] += 1
        ex[c].append((a, b, corr))
    print(f"\n== missed {args.split} pairs: {len(truth - hit_set)} by category")
    for c, k in cat.most_common():
        print(f"    {k:4d}  {c}")
    print(
        "  corroborating evidence present in the MISSED pairs (same full date reading / same address / same ref):"
    )
    for c in cat:
        print(
            f"    {c}: {dict(collections.Counter(tuple(x[2]) or ('none',) for x in ex[c]))}"
        )
    shown = 0
    for c in cat:
        for a, b, corr in ex[c][: max(1, args.misses // max(1, len(cat)))]:
            ra, rb = raw_a[a], raw_b[b]
            print(
                f"  [{c}] corroboration present: {corr or 'none'}\n    {a} {ra['name']!r} {ra['jurisdiction']} {ra['city']!r} {ra['incorporated']!r}\n"
                f"    {b} {rb['name']!r} {rb['jurisdiction']} {rb['city']!r} {rb['incorporated']!r}"
            )

    # ------------------------------------------------------------ posting lists
    print(
        "\n== largest posting lists / groups, caps and skips (from the last timed run)"
    )
    print("  token repair:", st["repair"], "| examples:", st["repair_examples"])
    print("  token stats:", st["token"])
    print("  skipped:", st["skipped"])
    for k, v in st["largest"].items():
        print(f"  {k}: {v}")

    if args.json:
        Path(args.json).write_text(
            json.dumps(
                {
                    "config": dataclasses.asdict(cfg),
                    "candidates": len(pairs),
                    "recall": len(hit_set) / n,
                    "per_a_mean": len(pairs) / na,
                    "runs": runs,
                },
                indent=1,
            )
        )


if __name__ == "__main__":
    main()

"""Command line entry point:  python -m reconciler.main register_a.csv register_b.csv matches.csv"""
import argparse
import os
import sys
from time import perf_counter

from .candidates import Config
from .decide import decide, unique_id_pairs
from .pipeline import candidate_stage
from .scoring import ScoreContext


def write_matches(path, id_pairs):
    """Write 'A......,B......' lines: no header, UTF-8, LF line endings."""
    with open(path, "w", encoding="utf-8", newline="") as f:
        for a, b in id_pairs:
            f.write(f"{a},{b}\n")


def run(path_a, path_b, path_out, threshold=None, cfg=None, log=None):
    """Full pipeline. Returns a stats dict; writes path_out."""
    log = log or (lambda *_: None)
    t0 = perf_counter()
    A, B, pairs, st = candidate_stage(path_a, path_b, cfg or Config())
    t1 = perf_counter()
    ctx = ScoreContext(A, B)
    decided = decide(A, B, pairs, ctx, threshold)
    id_pairs, dup, bad = unique_id_pairs(A, B, decided)
    t2 = perf_counter()
    write_matches(path_out, id_pairs)
    t3 = perf_counter()
    stats = {
        "rows_a": len(A), "rows_b": len(B), "candidates": len(pairs), "matches": len(id_pairs),
        "tier2_matches": sum(1 for d in decided if d[3] == 2), "duplicates_dropped": dup, "malformed_dropped": bad,
        "seconds": {"candidates": round(t1 - t0, 2), "score_decide": round(t2 - t1, 2), "write": round(t3 - t2, 2),
                    "total_in_process": round(t3 - t0, 2)},
    }
    if bad:
        log(f"warning: dropped {bad} pair(s) whose record_id is not A###### / B######")
    if not id_pairs:
        log("warning: no matches found; matches.csv is empty (the format checker rejects an empty file)")
    return stats


def main(argv=None):
    ap = argparse.ArgumentParser(prog="reconciler", description="Match companies between two registers.")
    ap.add_argument("register_a"); ap.add_argument("register_b"); ap.add_argument("matches")
    ap.add_argument("--threshold", type=float, default=None, help="override the fitted tier-1 threshold")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    for p in (args.register_a, args.register_b):
        if not os.path.isfile(p):
            print(f"error: no such file: {p}", file=sys.stderr)
            return 2
    log = (lambda *_: None) if args.quiet else (lambda m: print(m, file=sys.stderr))
    st = run(args.register_a, args.register_b, args.matches, args.threshold, log=log)
    log(f"A={st['rows_a']:,} B={st['rows_b']:,} candidates={st['candidates']:,} matches={st['matches']:,} "
        f"(tier-2 ref-only: {st['tier2_matches']}) seconds={st['seconds']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

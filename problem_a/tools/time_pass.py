#!/usr/bin/env python3
"""One cold-process candidate-generation pass (for use with /usr/bin/time)."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
t = time.perf_counter()
from reconciler.pipeline import candidate_stage
A, B, pairs, st = candidate_stage(sys.argv[1], sys.argv[2])
phases = {k: round(v, 2) for k, v in st["timing"].items()}
print(f"pairs={len(pairs):,} in-process wall={time.perf_counter()-t:.2f}s phases={phases}")

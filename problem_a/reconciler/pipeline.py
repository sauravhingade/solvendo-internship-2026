"""Read -> normalise -> candidate generation, with phase timings."""
from time import perf_counter

from .candidates import Config, generate
from .records import GeoVocab, TokenRepair, prepare, read_register


def candidate_stage(path_a, path_b, cfg=None):
    """Return (A, B, pairs, stats). Keys of pairs: ia * len(B) + ib."""
    cfg = cfg or Config()
    t = {}
    t0 = perf_counter()
    raw_a, raw_b = read_register(path_a), read_register(path_b)
    t["read_csv"] = perf_counter() - t0
    t0 = perf_counter()
    geo = GeoVocab.build(raw_a + raw_b)
    t["geo_vocab"] = perf_counter() - t0
    t0 = perf_counter()
    A, B = prepare(raw_a, geo), prepare(raw_b, geo)
    repair = TokenRepair.build(A + B) if cfg.repair_tokens else None
    if repair:
        repair.apply(A)
        repair.apply(B)
    t["normalise"] = perf_counter() - t0
    t0 = perf_counter()
    pairs, st = generate(A, B, cfg)
    t["candidates"] = perf_counter() - t0
    st["timing"] = t
    st["repair"] = repair.stats if repair else None
    st["repair_examples"] = sorted(repair.repl.items())[:12] if repair else None
    return A, B, pairs, st

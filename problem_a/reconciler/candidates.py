"""Candidate generation: a union of explainable blocks. Standard library only.

Every candidate pair carries a bitmask saying which block(s) proposed it, so a
pair can always be explained ("same registry digits", "same name + >=2 shared
tokens", "same full date and same jurisdiction", ...).

This module only proposes pairs. It does no scoring and decides nothing.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from time import perf_counter

B_REF, B_NAME, B_TOKEN, B_DATE, B_ADDR, B_CITYYEAR = 1, 2, 4, 8, 16, 32
BLOCK_NAMES = {B_REF: "ref", B_NAME: "name", B_TOKEN: "token", B_DATE: "date",
               B_ADDR: "addr", B_CITYYEAR: "cityyear"}


@dataclass
class Config:
    repair_tokens: bool = True       # snap rare typo tokens to a unique frequent token (records.TokenRepair)
    # B1 registry digits
    ref_group_cap: int = 10          # skip a ref value shared by >cap rows on either side
    # B2 exact normalised core name
    min_core_chars: int = 4
    name_pair_cap: int = 400         # skip a name group when |A group| * |B group| exceeds this
    # B3 rare-token postings
    tok_df_cap: int = 600            # eligible token: df(A)+df(B) <= cap
    tok_work_budget: int = 20_000_000  # bound on sum(dfA*dfB) over eligible tokens
    tok_min_shared: int = 2          # distinct shared core tokens needed (>=1 must be eligible)
    # B4 / B5 / B6 name-independent blocks for possibly renamed companies
    renamed_geo: str = "agree"       # 'agree': jurisdictions known and equal; 'compatible': no conflict
    date_group_cap: int = 30
    addr_group_cap: int = 10
    enable_cityyear: bool = False    # B6: same city + same year (weak; measured only)
    cityyear_group_cap: int = 40
    jur_guard: bool = True           # drop name-based pairs whose effective jurisdictions conflict


def _geo_ok(a, b, mode):
    """Guard for name-independent blocks. Cities, when both known, must not conflict."""
    if a.city and b.city and a.city != b.city:
        return False
    if mode == "agree":
        return bool(a.jur) and a.jur == b.jur
    return not (a.jur and b.jur and a.jur != b.jur)


def generate(A, B, cfg=None):
    """Return (pairs, stats). pairs maps ia*len(B)+ib -> bitmask of proposing blocks."""
    cfg = cfg or Config()
    nb = len(B)
    pairs = {}
    st = {"seconds": {}, "skipped": {}, "largest": {}}

    def add(i, j, bit):
        k = i * nb + j
        pairs[k] = pairs.get(k, 0) | bit

    def jur_ok(a, b):
        return not (cfg.jur_guard and a.jur and b.jur and a.jur != b.jur)

    # ---- B1: equal registry-reference digits -------------------------------
    t0 = perf_counter()
    ga, gb = defaultdict(list), defaultdict(list)
    for r in A:
        if r.ref:
            ga[r.ref].append(r.idx)
    for r in B:
        if r.ref:
            gb[r.ref].append(r.idx)
    skipped = 0
    for ref, la in ga.items():
        lb = gb.get(ref)
        if not lb:
            continue
        if len(la) > cfg.ref_group_cap or len(lb) > cfg.ref_group_cap:
            skipped += 1
            continue
        for i in la:
            for j in lb:
                add(i, j, B_REF)       # no jurisdiction guard: a shared 8-digit ref is strong evidence
    st["skipped"]["ref_groups"] = skipped
    st["largest"]["ref_groups(A,B)"] = sorted(((len(ga[k]), len(gb[k]), k) for k in ga if k in gb), reverse=True)[:5]
    st["seconds"]["ref"] = perf_counter() - t0

    # ---- B2: equal normalised core name (legal form removed) ---------------
    t0 = perf_counter()
    ga, gb = defaultdict(list), defaultdict(list)
    for r in A:
        if len(r.core_key) >= cfg.min_core_chars:
            ga[r.core_key].append(r.idx)
    for r in B:
        if len(r.core_key) >= cfg.min_core_chars:
            gb[r.core_key].append(r.idx)
    skipped = 0
    for key, la in ga.items():
        lb = gb.get(key)
        if not lb:
            continue
        if len(la) * len(lb) > cfg.name_pair_cap:
            skipped += 1
            continue
        for i in la:
            for j in lb:
                if jur_ok(A[i], B[j]):
                    add(i, j, B_NAME)
    st["skipped"]["name_groups"] = skipped
    st["largest"]["name_groups(A,B)"] = sorted(((len(ga[k]), len(gb[k]), k) for k in ga if k in gb), reverse=True)[:5]
    st["seconds"]["name"] = perf_counter() - t0

    # ---- B3: rare-token postings -------------------------------------------
    t0 = perf_counter()
    tsa = [frozenset(r.core) for r in A]
    tsb = [frozenset(r.core) for r in B]
    dfa, dfb = Counter(), Counter()
    for s in tsa:
        dfa.update(s)
    for s in tsb:
        dfb.update(s)
    both = [t for t in dfb if t in dfa]
    over_cap = [t for t in both if dfa[t] + dfb[t] > cfg.tok_df_cap]
    elig = {t for t in both if dfa[t] + dfb[t] <= cfg.tok_df_cap}
    work = sum(dfa[t] * dfb[t] for t in elig)
    dropped = 0
    if work > cfg.tok_work_budget:   # safety valve: drop the most expensive tokens first
        for t in sorted(elig, key=lambda t: -dfa[t] * dfb[t]):
            if work <= cfg.tok_work_budget:
                break
            work -= dfa[t] * dfb[t]
            elig.discard(t)
            dropped += 1
    post = defaultdict(list)
    for j, s in enumerate(tsb):
        for t in s & elig:
            post[t].append(j)
    examined = 0
    for i, ta in enumerate(tsa):
        et = ta & elig
        if not et:
            continue
        a = A[i]
        seen = set()
        for t in et:
            for j in post[t]:
                if j in seen:
                    continue
                seen.add(j)
                examined += 1
                b = B[j]
                if cfg.jur_guard and a.jur and b.jur and a.jur != b.jur:
                    continue
                if len(ta & tsb[j]) >= cfg.tok_min_shared:
                    add(i, j, B_TOKEN)
    st["skipped"]["token_over_cap"] = len(over_cap)
    st["skipped"]["token_dropped_for_work_budget"] = dropped
    st["token"] = {"distinct_tokens_both_sides": len(both), "eligible": len(elig),
                   "est_work_sum_dfA_dfB": work, "pairs_examined": examined}
    st["largest"]["eligible_postings(B)"] = sorted(((len(v), t) for t, v in post.items()), reverse=True)[:8]
    st["largest"]["over_cap_tokens(dfA+dfB)"] = sorted(((dfa[t] + dfb[t], t) for t in over_cap), reverse=True)[:8]
    st["seconds"]["token"] = perf_counter() - t0

    # ---- B4: renamed? same full date + agreeing geography ------------------
    t0 = perf_counter()
    didx = defaultdict(list)
    for r in B:
        for c in r.fulls:
            didx[c].append(r.idx)
    skipped = 0
    for i, a in enumerate(A):
        if not a.fulls:
            continue
        seen = set()
        for c in a.fulls:
            lst = didx.get(c)
            if not lst:
                continue
            if len(lst) > cfg.date_group_cap:
                skipped += 1
                continue
            for j in lst:
                if j not in seen:
                    seen.add(j)
                    if _geo_ok(a, B[j], cfg.renamed_geo):
                        add(i, j, B_DATE)
    st["skipped"]["date_values"] = skipped
    st["largest"]["date_groups(B)"] = sorted(((len(v), k) for k, v in didx.items()), reverse=True)[:5]
    st["seconds"]["date"] = perf_counter() - t0

    # ---- B5: renamed? same normalised address + agreeing geography ---------
    t0 = perf_counter()
    ga, gb = defaultdict(list), defaultdict(list)
    for r in A:
        if r.addr:
            ga[r.addr].append(r.idx)
    for r in B:
        if r.addr:
            gb[r.addr].append(r.idx)
    skipped = 0
    for key, la in ga.items():
        lb = gb.get(key)
        if not lb:
            continue
        if len(la) > cfg.addr_group_cap or len(lb) > cfg.addr_group_cap:
            skipped += 1
            continue
        for i in la:
            for j in lb:
                if _geo_ok(A[i], B[j], cfg.renamed_geo):
                    add(i, j, B_ADDR)
    st["skipped"]["addr_groups"] = skipped
    st["largest"]["addr_groups(A,B)"] = sorted(((len(ga[k]), len(gb[k]), k) for k in ga if k in gb), reverse=True)[:5]
    st["seconds"]["addr"] = perf_counter() - t0

    # ---- B6 (optional, off by default): same city + same year --------------
    if cfg.enable_cityyear:
        t0 = perf_counter()
        gb = defaultdict(list)
        for r in B:
            if r.city and r.year:
                gb[(r.city, r.year)].append(r.idx)
        skipped = 0
        for i, a in enumerate(A):
            if a.city and a.year:
                lst = gb.get((a.city, a.year))
                if not lst:
                    continue
                if len(lst) > cfg.cityyear_group_cap:
                    skipped += 1
                    continue
                for j in lst:
                    if _geo_ok(a, B[j], cfg.renamed_geo):
                        add(i, j, B_CITYYEAR)
        st["skipped"]["cityyear_values"] = skipped
        st["seconds"]["cityyear"] = perf_counter() - t0

    return pairs, st

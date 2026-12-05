"""Pair scoring: an additive log-odds model over explainable features.

score(a, b) = sigmoid(BIAS + sum(WEIGHTS[f] * feature_f(a, b)))

Weights live in weights.py (fitted offline, plain constants). The runtime only does
arithmetic. Standard library only. Missing data is never evidence: every feature is 0
when either side is blank, and a separate 'missing/conflict' flag exists where a
disagreement is informative (e.g. two different known cities).
"""
import math
from collections import Counter

from . import weights as W
from .candidates import B_NAME, B_TOKEN, Config

FEATURES = (
    "name_wjac",        # IDF-weighted Jaccard of core-name tokens (0..1)
    "name_exact",       # identical core names
    "legal_missing",    # a legal form is blank on either side (corrupted tails look like this)
    "legal_conflict",   # both legal forms present and different
    "jur_agree", "jur_conflict",
    "city_agree", "city_conflict",
    "addr_equal",
    "year_agree", "year_conflict", "full_date_agree",
    "ref_equal", "ref_conflict",
)

# Weights set by hand instead of fitted, because the training data cannot show them:
# the candidate guard removes every jurisdiction conflict from name-based candidates
# (0 conflicts among all dev true pairs with both jurisdictions known), so the fit sees no
# variation. A strong negative prior keeps an unguarded conflict (e.g. via a ref match) out.
FIXED_PRIORS = {"jur_conflict": -4.0}


class ScoreContext:
    """Corpus statistics computed from the two input files (unsupervised)."""

    def __init__(self, A, B):
        df = Counter()
        for r in A:
            df.update(set(r.core))
        for r in B:
            df.update(set(r.core))
        n = max(2, len(A) + len(B))
        self.idf = {t: math.log(n / c) for t, c in df.items()}
        # distinctive tokens: same cap as the candidate token block (heads, not "group"/"and")
        cap = Config().tok_df_cap
        self.rare = {t for t, c in df.items() if c <= cap}


def name_vouched(a, b, mask, ctx):
    """Tier 1 test: the name itself supports the pair.

    True if a name block proposed it, or the two names share a distinctive token.
    Pairs proposed only by ref/date/address and with no distinctive shared token
    (renamed companies, blank names) are tier 2 and need a registry-digit match.
    """
    return bool(mask & (B_NAME | B_TOKEN)) or bool(set(a.core) & set(b.core) & ctx.rare)


def features(a, b, ctx):
    """Return the feature vector (list of floats) in FEATURES order."""
    ta, tb = set(a.core), set(b.core)
    wj = exact = 0.0
    if ta and tb:
        inter = ta & tb
        if inter:
            idf = ctx.idf
            den = sum(idf[t] for t in ta | tb)
            wj = sum(idf[t] for t in inter) / den if den > 0 else 0.0
        exact = 1.0 if a.core_key == b.core_key else 0.0
    la, lb = a.legal, b.legal
    return [
        wj, exact,
        1.0 if not la or not lb else 0.0,
        1.0 if la and lb and la != lb else 0.0,
        1.0 if a.jur and a.jur == b.jur else 0.0,
        1.0 if a.jur and b.jur and a.jur != b.jur else 0.0,
        1.0 if a.city and a.city == b.city else 0.0,
        1.0 if a.city and b.city and a.city != b.city else 0.0,
        1.0 if a.addr and a.addr == b.addr else 0.0,
        1.0 if a.year and a.year == b.year else 0.0,
        1.0 if a.year and b.year and a.year != b.year else 0.0,
        1.0 if a.fulls and b.fulls and set(a.fulls) & set(b.fulls) else 0.0,
        1.0 if a.ref and a.ref == b.ref else 0.0,
        1.0 if a.ref and b.ref and a.ref != b.ref else 0.0,
    ]


def sigmoid(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def score_vector(x, weights=None, bias=None):
    w = weights if weights is not None else W.WEIGHTS
    z = (W.BIAS if bias is None else bias) + sum(w.get(f, FIXED_PRIORS.get(f, 0.0)) * v for f, v in zip(FEATURES, x) if v)
    return sigmoid(z)


def score(a, b, ctx):
    return score_vector(features(a, b, ctx))


def explain(a, b, ctx):
    """Per-feature log-odds contributions, largest first (for debugging / the write-up)."""
    x = features(a, b, ctx)
    parts = [(f, v, W.WEIGHTS.get(f, FIXED_PRIORS.get(f, 0.0)) * v) for f, v in zip(FEATURES, x) if v]
    parts.sort(key=lambda p: -abs(p[2]))
    return {"bias": W.BIAS, "terms": parts, "probability": score_vector(x)}

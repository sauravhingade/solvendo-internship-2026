"""Match decision. Standard library only.

Two tiers, no one-to-one forcing:

  tier 1  the name vouches for the pair (a name block proposed it, or the names share a
          distinctive token): accept when the logistic score >= THRESHOLD.
  tier 2  only ref/date/address proposed it and the names share nothing distinctive
          (renamed company, blank name): accept ONLY on equal registry digits with no
          jurisdiction conflict. Dates and street addresses come from small pools, so
          coincidences are common; an 8-digit reference is near-unique.

Every pair that clears its bar is returned, so one A row may match several B rows
(duplicates inside a register) and rows with no good pair stay unmatched.
"""
import re

from . import weights as W
from .scoring import ScoreContext, name_vouched, score

_ID_A = re.compile(r"^A\d{6}$")
_ID_B = re.compile(r"^B\d{6}$")


def tier2_accept(a, b):
    return bool(a.ref) and a.ref == b.ref and not (a.jur and b.jur and a.jur != b.jur)


def decide(A, B, pairs, ctx=None, threshold=None):
    """Return a list of (ia, ib, probability, tier), sorted by (A id, B id)."""
    ctx = ctx or ScoreContext(A, B)
    thr = W.THRESHOLD if threshold is None else threshold
    nb = len(B)
    out = []
    for k, mask in pairs.items():
        i, j = divmod(k, nb)
        a, b = A[i], B[j]
        if name_vouched(a, b, mask, ctx):
            p = score(a, b, ctx)
            if p >= thr:
                out.append((i, j, p, 1))
        elif tier2_accept(a, b):
            out.append((i, j, 1.0, 2))
    out.sort(key=lambda t: (A[t[0]].rid, B[t[1]].rid))
    return out


def unique_id_pairs(A, B, decided):
    """Deduplicate on the printed ids and drop malformed ids.

    Returns (pairs, n_duplicates_dropped, n_malformed_dropped). Duplicate pairs can only
    appear if a register repeats a record_id; the format checker rejects duplicates.
    """
    seen, out, dup, bad = set(), [], 0, 0
    for i, j, _p, _t in decided:
        ra, rb = A[i].rid, B[j].rid
        if not (_ID_A.match(ra) and _ID_B.match(rb)):
            bad += 1
            continue
        if (ra, rb) in seen:
            dup += 1
            continue
        seen.add((ra, rb))
        out.append((ra, rb))
    return out, dup, bad

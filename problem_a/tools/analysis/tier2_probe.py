"""DEV-ONLY probe of 'name-unsupported' candidates (renamed-like or blank name). Offline."""
import sys, hashlib
sys.path.insert(0, 'tools'); sys.path.insert(0, '.')
import fit_scoring as F
from pathlib import Path
from split import is_dev
from reconciler.candidates import Config
from reconciler.pipeline import candidate_stage
from reconciler.scoring import FEATURES, ScoreContext, features
A, B, pairs, st = candidate_stage('data/register_a.csv', 'data/register_b.csv', Config())
nb = len(B); ctx = ScoreContext(A, B)
rows = [l.split(',') for l in Path('data/sample_key.csv').read_text().splitlines()[1:] if l.strip()]
dev = [(a, b) for a, b in rows if is_dev(a)]; truth = {(a, b) for a, b in dev if b}; dev_a = {a for a, _ in dev}
ia = {r.rid: r.idx for r in A}; by_a = {}
for k in pairs: by_a.setdefault(k // nb, []).append(k % nb)
ix = {f: i for i, f in enumerate(FEATURES)}
out = []
for a in sorted(dev_a):
    i = ia[a]
    for j in by_a.get(i, ()):
        x = features(A[i], B[j], ctx)
        if x[ix['name_disjoint']] or x[ix['name_missing']]:
            ra, rb = A[i], B[j]
            amb = (len(ra.fulls) > 1) or (len(rb.fulls) > 1)
            out.append(dict(a=a, b=rb.rid, y=(a, rb.rid) in truth, kind='blank-name' if x[ix['name_missing']] else 'renamed-like',
                            ref=bool(x[ix['ref_equal']]), addr=bool(x[ix['addr_equal']]), date=bool(x[ix['full_date_agree']]), amb=amb,
                            city=bool(x[ix['city_agree']]), jur=bool(x[ix['jur_agree']]), yr=bool(x[ix['year_agree']])))
print(f"name-unsupported dev candidates: {len(out)} (true {sum(o['y'] for o in out)})")
from collections import Counter
c = Counter()
for o in out:
    sig = ('ref' if o['ref'] else '') + ('+addr' if o['addr'] else '') + ('+date' if o['date'] else '') + ('(ambiguous)' if o['date'] and o['amb'] else '') + ('+city' if o['city'] else '')
    c[(o['kind'], sig.strip('+') or 'none', o['y'])] += 1
for k in sorted(c): print(f"  {k}: {c[k]}")

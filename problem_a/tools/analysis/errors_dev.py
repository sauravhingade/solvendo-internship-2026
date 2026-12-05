"""DEV-ONLY error listing with per-feature explanations. Offline."""
import sys
sys.path.insert(0, 'tools'); sys.path.insert(0, '.')
from pathlib import Path
from split import is_dev
from reconciler.candidates import Config, B_NAME, B_TOKEN
from reconciler.pipeline import candidate_stage
from reconciler.records import read_register
from reconciler.scoring import ScoreContext, explain, features, FEATURES, name_vouched
from reconciler import weights as W
A, B, pairs, st = candidate_stage('data/register_a.csv', 'data/register_b.csv', Config())
nb = len(B); ctx = ScoreContext(A, B)
rows = [l.split(',') for l in Path('data/sample_key.csv').read_text().splitlines()[1:] if l.strip()]
dev = [(a, b) for a, b in rows if is_dev(a)]; truth = {(a, b) for a, b in dev if b}; dev_a = {a for a, _ in dev}
ra = {r['record_id']: r for r in read_register('data/register_a.csv')}; rb = {r['record_id']: r for r in read_register('data/register_b.csv')}
ia = {r.rid: r.idx for r in A}
fp, fn = [], []
for a in sorted(dev_a):
    i = ia[a]
    for k in range(0, 0): pass
for k, m in pairs.items():
    i, j = divmod(k, nb)
    if A[i].rid not in dev_a: continue
    t = (A[i].rid, B[j].rid) in truth
    if name_vouched(A[i], B[j], m, ctx):
        e = explain(A[i], B[j], ctx); acc = e['probability'] >= W.THRESHOLD; p = e['probability']
    else:
        x = dict(zip(FEATURES, features(A[i], B[j], ctx))); acc = bool(x['ref_equal']) and not x['jur_conflict']; p = 1.0 if acc else 0.0
    if acc and not t: fp.append((p, A[i].rid, B[j].rid))
    if t and not acc: fn.append((p, A[i].rid, B[j].rid, name_vouched(A[i], B[j], m, ctx)))
def show(a, b): 
    x, y = ra[a], rb[b]; print(f"   {a} {x['name']!r} {x['jurisdiction']} {x['city']!r} {x['incorporated']!r} {x['address_line']!r}\n   {b} {y['name']!r} {y['jurisdiction']} {y['city']!r} {y['incorporated']!r} {y['address_line']!r}")
print(f"threshold {W.THRESHOLD} | FALSE POSITIVES on dev: {len(fp)}")
for p, a, b in sorted(fp, reverse=True): print(f" p={p:.2f}"); show(a, b)
print(f"\nFALSE NEGATIVES that were candidates (tier-1 below threshold / tier-2 not ref): {len(fn)}")
for p, a, b, t1 in sorted(fn, reverse=True)[:14]: print(f" p={p:.2f} tier1={t1}"); show(a, b)

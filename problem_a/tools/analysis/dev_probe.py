"""DEV-ONLY design probes (no holdout labels). Offline tool."""
import sys, collections, difflib
sys.path.insert(0, '.'); sys.path.insert(0, 'tools')
from split import is_dev
from reconciler.records import read_register, GeoVocab, prepare
from reconciler.normalize import norm_text

ra, rb = read_register('data/register_a.csv'), read_register('data/register_b.csv')
geo = GeoVocab.build(ra + rb)
A, B = prepare(ra, geo), prepare(rb, geo)
ia = {r.rid: r for r in A}; ib = {r.rid: r for r in B}
rawa = {r['record_id']: r for r in ra}; rawb = {r['record_id']: r for r in rb}
pairs = []
for line in open('data/sample_key.csv', encoding='utf-8').read().splitlines()[1:]:
    a, b = line.split(',')
    if b and is_dev(a): pairs.append((a, b))
alla = {l.split(',')[0] for l in open('data/sample_key.csv').read().splitlines()[1:]}
print("dev A ids:", sum(is_dev(a) for a in alla), "of", len(alla), "| dev true pairs:", len(pairs))
print("GeoVocab: full cities", len(geo.full), "| city->jur", len(geo.city_jur))
print("eff jur missing: A", sum(1 for r in A if not r.jur), "B", sum(1 for r in B if not r.jur),
      "| inferred from city: A", sum(1 for r in A if r.jur_src=='city'), "B", sum(1 for r in B if r.jur_src=='city'))
print("eff city missing: A", sum(1 for r in A if not r.city), "B", sum(1 for r in B if not r.city))
# dev checks of the guard assumptions
jc = collections.Counter(); cc = collections.Counter()
for a, b in pairs:
    x, y = ia[a], ib[b]
    jc['both known & agree' if x.jur and y.jur and x.jur==y.jur else 'both known & CONFLICT' if x.jur and y.jur else 'one/both unknown'] += 1
    cc['both known & agree' if x.city and y.city and x.city==y.city else 'both known & CONFLICT' if x.city and y.city else 'one/both unknown'] += 1
print("dev true pairs, effective jurisdiction:", dict(jc)); print("dev true pairs, effective city:", dict(cc))
# token differences between true pairs (dev) -> abbreviation evidence
sub = collections.Counter()
for a, b in pairs:
    ta, tb = list(ia[a].core), list(ib[b].core)
    if not ta or not tb: continue
    sm = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == 'replace' and (i2-i1) == (j2-j1) == 1: sub[(ta[i1], tb[j1])] += 1
        elif op in ('delete', 'insert'): sub[(' '.join(ta[i1:i2]) or '-', ' '.join(tb[j1:j2]) or '-')] += 1
print("\nmost frequent token edits among dev TRUE pairs (A token, B token):")
for (x, y), n in sub.most_common(45): print(f"  {n:4d}  {x!r} -> {y!r}")
# address agreement in dev true pairs
ac = collections.Counter(); ex = []
for a, b in pairs:
    x, y = ia[a].addr, ib[b].addr
    if x and y:
        if x == y: ac['equal'] += 1
        else: ac['differ'] += 1; ex.append((rawa[a]['address_line'] or rawa[a]['city'], rawb[b]['address_line'] or rawb[b]['city']))
    else: ac['one/both empty'] += 1
print("\naddress among dev true pairs:", dict(ac), ex[:5])
# token df
dfa, dfb = collections.Counter(), collections.Counter()
for r in A:
    for t in set(r.core): dfa[t] += 1
for r in B:
    for t in set(r.core): dfb[t] += 1
tot = {t: dfa[t] + dfb[t] for t in set(dfa) | set(dfb)}
import statistics
vals = sorted(tot.values())
print("\ntokens:", len(tot), "| df(A+B) quantiles 10/25/50/75/90/95/99:", [vals[int(len(vals)*q)] for q in (.1,.25,.5,.75,.9,.95,.99)])
print("first-token df(A+B) quantiles:", end=' ')
ft = collections.Counter(); 
for r in A+B:
    if r.core: ft[r.core[0]] += 1
v2 = sorted(ft.values()); print([v2[int(len(v2)*q)] for q in (.1,.25,.5,.75,.9,.99)], "| distinct first tokens", len(ft))
print("most common 25 tokens:", sorted(tot.items(), key=lambda x: -x[1])[:25])
# for dev true pairs: df of the rarest shared token
import math
best = collections.Counter()
for a, b in pairs:
    sh = set(ia[a].core) & set(ib[b].core)
    if not ia[a].core or not ib[b].core: best['empty name'] += 1; continue
    if not sh: best['no shared token'] += 1; continue
    m = min(tot[t] for t in sh)
    for cap in (10, 20, 40, 80, 150, 300): 
        if m <= cap: best[f'rarest shared df<={cap}'] += 1
print("\nrarest shared token df among dev true pairs (cumulative):", dict(best), "of", len(pairs))

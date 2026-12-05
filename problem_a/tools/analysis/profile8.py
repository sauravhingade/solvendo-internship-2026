import pandas as pd, re, collections
A = pd.read_csv('register_a.csv', dtype=str, keep_default_na=False).set_index('record_id')
B = pd.read_csv('register_b.csv', dtype=str, keep_default_na=False).set_index('record_id')
K = pd.read_csv('sample_key.csv', dtype=str, keep_default_na=False)
truth=collections.defaultdict(set)
for a,b in zip(K.a_record_id,K.b_record_id):
    truth[a]; 
    if b: truth[a].add(b)
LEGAL=set('ltd limited llc sa v bv nv gmbh plc sarl fze kk ag inc corporation corp ltda aktiengesellschaft kaisha incorporated co pte private pvt a c g l e k h m b s p'.split())
def core(s):
    s=s.casefold().replace('&',' and '); s=re.sub(r'[^a-z0-9 ]',' ',s); t=s.split()
    while t and t[-1] in LEGAL: t.pop()
    return ' '.join(t)
# city abbreviation check: are all city differences among true pairs prefix-style?
nonprefix=[]
for a,bs in truth.items():
    for b in bs:
        ca,cb=A.city[a].casefold(),B.city[b].casefold()
        if ca and cb and 'nan' not in (ca,cb) and ca!=cb:
            sh,lo=(ca,cb) if len(ca)<=len(cb) else (cb,ca)
            if not lo.startswith(sh): nonprefix.append((A.city[a],B.city[b]))
print("true-pair city differences that are NOT prefix abbreviations:",len(nonprefix),nonprefix[:12])
# city vocabulary per file
print("A city sample:",sorted(set(A.city))[:40]); 
print("cities (A) that are len==3 uppercase:",sorted({c for c in A.city if len(c)==3 and c.isupper()})[:40])
# index B by core name
Bc=collections.defaultdict(list)
for rid,n in zip(B.index,B.name): 
    c=core(n)
    if c: Bc[c].append(rid)
tp=fp=0; fp_ex=[]; a_with_cand=0; ones=0
for a,bs in truth.items():
    c=core(A.name[a]); 
    if not c: continue
    cand=Bc.get(c,[])
    # only count candidates whose jurisdiction is compatible
    ja=A.jurisdiction[a]; cand=[b for b in cand if not ja or not B.jurisdiction[b] or ja==B.jurisdiction[b]]
    if cand: a_with_cand+=1
    for b in cand:
        if b in bs: tp+=1
        else: fp+=1; fp_ex.append((a,b))
tot_true=sum(len(v) for v in truth.values())
print(f"\nPROBE (not the solution): exact core-name + compatible-jurisdiction on the 2500 sampled A rows:")
print(f"  candidate pairs={tp+fp}, true={tp}, false={fp} -> precision {tp/(tp+fp):.3f}, recall {tp/tot_true:.3f} (of {tot_true} true pairs)")
for a,b in fp_ex[:6]:
    print(" FP ex:",a,A.name[a],A.jurisdiction[a],A.city[a],A.incorporated[a],'||',b,B.name[b],B.jurisdiction[b],B.city[b],B.incorporated[b])
# one-to-many examples
print("\n-- A rows with >1 true B --")
shown=0
for a,bs in truth.items():
    if len(bs)>1 and shown<5:
        shown+=1; print(a,'|',A.name[a],A.jurisdiction[a],A.city[a],A.incorporated[a],A.registry_ref)
        for b in sorted(bs): print('   ',b,'|',B.name[b],B.jurisdiction[b],B.city[b],B.address_line[b],B.incorporated[b],B.registry_ref)
# within-file duplicate structure: same core name & jurisdiction within A
g=A.assign(core=A.name.map(core)).query("core!=''").groupby(['core','jurisdiction']).size()
print("\nA groups with same core name+jurisdiction: groups of size>=2:",(g>=2).sum(),"rows involved:",g[g>=2].sum())
g2=A.assign(core=A.name.map(core)).query("core!=''").groupby('core').size(); print("A core names appearing in >=2 rows (any jurisdiction):",(g2>=2).sum())

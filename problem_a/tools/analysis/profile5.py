import pandas as pd, re, collections
A = pd.read_csv('register_a.csv', dtype=str, keep_default_na=False).set_index('record_id')
B = pd.read_csv('register_b.csv', dtype=str, keep_default_na=False).set_index('record_id')
K = pd.read_csv('sample_key.csv', dtype=str, keep_default_na=False)
m = K[K.b_record_id!=''].reset_index(drop=True)
# sentinels / odd years in ALL text columns
for n,df in (('A',A),('B',B)):
    for c in ['name','jurisdiction','city','address_line','registry_ref']:
        vc = df[c][df[c].str.lower().isin(['n/a','na','-','null','none','unknown','?','tbd','nan'])].value_counts().to_dict()
        if vc: print(n,c,"sentinels:",vc)
    y = df.incorporated.str.extract(r'(\d{4})')[0].dropna().astype(int)
    print(n,"years <1800:",collections.Counter(y[y<1800]).most_common(3),"| >2024:",(y>2024).sum(), "| year histogram deciles:", y[y>=1800].quantile([0,.1,.5,.9,1]).tolist())
    print(n,"sample of year-0 rows:", df.incorporated[df.incorporated.str.contains(r'\b0000\b|^0$|^000')].head(5).tolist())
# registry_ref digits agreement in key
ra = A.loc[m.a_record_id,'registry_ref'].values; rb = B.loc[m.b_record_id,'registry_ref'].values
both = [(x,y) for x,y in zip(ra,rb) if x and y]
same = sum(x[1:]==y[1:] for x,y in both)
print(f"\nkey matches where BOTH have registry_ref: {len(both)}/{len(m)}; digits identical: {same}")
print("  differing examples:", [(x,y) for x,y in both if x[1:]!=y[1:]][:5])
oneonly = sum(1 for x,y in zip(ra,rb) if bool(x)!=bool(y)); print("  exactly one has ref:", oneonly, "| neither:", sum(1 for x,y in zip(ra,rb) if not x and not y))
# Are ref digits shared among NON-matching rows? (decoy/collision test, whole files)
Ad = A.registry_ref[A.registry_ref!=''].str[1:]; Bd = B.registry_ref[B.registry_ref!=''].str[1:]
print("\nA ref-digit dupes within A:", Ad.duplicated(keep=False).sum(), "| B within B:", Bd.duplicated(keep=False).sum())
common = set(Ad)&set(Bd); print("ref digits common to A and B (whole files):", len(common))
# of those, how many in key sample (A side) ... check against key for sampled A ids
keyA = set(K.a_record_id)
inv = A[A.registry_ref!=''].copy(); inv['d']=inv.registry_ref.str[1:]
bmap = collections.defaultdict(list)
for rid,d in zip(B.index[B.registry_ref!=''], B.registry_ref[B.registry_ref!=''].str[1:]): bmap[d].append(rid)
truth = collections.defaultdict(set)
for a,b in zip(K.a_record_id,K.b_record_id):
    if b: truth[a].add(b)
agree=dis=0; ex=[]
for rid,d in zip(inv.index, inv.d):
    if rid in keyA and d in bmap:
        if set(bmap[rid and d]) & truth[rid]: agree+=1
        else: dis+=1; ex.append((rid,d,bmap[d],truth[rid]))
print(f"sampled A rows whose ref digits appear in B: ref-hit is true match in {agree}, NOT a true match in {dis}")
print(ex[:4])

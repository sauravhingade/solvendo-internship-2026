import pandas as pd, re, collections, difflib, random
A = pd.read_csv('register_a.csv', dtype=str, keep_default_na=False).set_index('record_id')
B = pd.read_csv('register_b.csv', dtype=str, keep_default_na=False).set_index('record_id')
K = pd.read_csv('sample_key.csv', dtype=str, keep_default_na=False)
m = K[K.b_record_id!=''].reset_index(drop=True)
def basic(s): 
    s=s.casefold().replace('&',' and ')
    s=re.sub(r'[^a-z0-9 ]',' ',s); return re.sub(r'\s+',' ',s).strip()
# last tokens vocabulary (legal forms)
for n,df in (('A',A),('B',B)):
    toks = collections.Counter()
    for nm in df.name:
        t = basic(nm).split()
        if t: toks[t[-1]]+=1
    print(n,"top final tokens:",toks.most_common(45))
# raw-string vs normalized equality for key matches
raw_eq = sum(A.name[a]==B.name[b] for a,b in zip(m.a_record_id,m.b_record_id))
bas_eq = sum(basic(A.name[a])==basic(B.name[b]) for a,b in zip(m.a_record_id,m.b_record_id))
print(f"\nkey matches: {len(m)} | raw-equal names: {raw_eq} | equal after casefold/punct/&: {bas_eq}")
sims = [difflib.SequenceMatcher(None,basic(A.name[a]),basic(B.name[b])).ratio() for a,b in zip(m.a_record_id,m.b_record_id)]
s = pd.Series(sims); print("difflib ratio on basic-normalized names for TRUE pairs, quantiles:", s.quantile([.01,.05,.1,.25,.5]).round(3).to_dict())
print("true pairs with ratio<0.6:", (s<0.6).sum(), f"({(s<0.6).mean():.1%}) | <0.8: {(s<0.8).sum()} ({(s<0.8).mean():.1%})")
low = m[s.values<0.6].reset_index(drop=True)
print("\n-- sample of true pairs with low name similarity (name | jur | city | date | addr) --")
random.seed(3)
for i in random.sample(range(len(low)), min(14,len(low))):
    a,b=low.a_record_id[i],low.b_record_id[i]; ra,rb=A.loc[a],B.loc[b]
    print(f"{a} {ra['name']!r} {ra.jurisdiction} {ra.city!r} {ra.incorporated!r} {ra.address_line!r}\n{b} {rb['name']!r} {rb.jurisdiction} {rb.city!r} {rb.incorporated!r} {rb.address_line!r}\n")

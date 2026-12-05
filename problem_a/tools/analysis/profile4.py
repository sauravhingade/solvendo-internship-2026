import pandas as pd, re, collections
A = pd.read_csv('register_a.csv', dtype=str, keep_default_na=False)
B = pd.read_csv('register_b.csv', dtype=str, keep_default_na=False)
def fmt(s):
    s=s.strip()
    if s=='': return 'EMPTY'
    if re.fullmatch(r'\d{4}',s): return 'YYYY'
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}',s): return 'ISO'
    if re.fullmatch(r'\d{1,2} [A-Za-z]{3} \d{4}',s): return 'D Mon YYYY'
    if re.fullmatch(r'\d{2}/\d{2}/\d{4}',s): return 'NN/NN/YYYY'
    return 'OTHER:'+s
for n,df in (('A',A),('B',B)):
    f = df.incorporated.map(fmt)
    print(n, "date format counts:", f.value_counts().to_dict())
    sl = df.incorporated[f=='NN/NN/YYYY']
    p = sl.str.extract(r'(\d{2})/(\d{2})/(\d{4})').astype(int)
    print(f"  {n} slash dates: first>12: {(p[0]>12).sum()}, second>12: {(p[1]>12).sum()}, both<=12 (ambiguous): {((p[0]<=12)&(p[1]<=12)).sum()}")
    yrs = df.incorporated.str.extract(r'(\d{4})')[0].dropna().astype(int)
    print(f"  {n} year range: {yrs.min()}..{yrs.max()}")
    # does slash format order vary by jurisdiction?
    t = df[f=='NN/NN/YYYY'].copy(); q=t.incorporated.str.extract(r'(\d{2})/(\d{2})/')
    t['first_gt12']=q[0].astype(int)>12; t['second_gt12']=q[1].astype(int)>12
    print("  per-jurisdiction (first>12 / second>12):", t.groupby('jurisdiction')[['first_gt12','second_gt12']].sum().T.to_dict())
    # registry_ref
    r = df.registry_ref
    print(f"  {n} registry_ref patterns:", collections.Counter(re.sub(r'\d','9',x) if x else 'EMPTY' for x in r).most_common(4))
    # name tokens

import pandas as pd, re, collections, datetime as dt
A = pd.read_csv('register_a.csv', dtype=str, keep_default_na=False).set_index('record_id')
B = pd.read_csv('register_b.csv', dtype=str, keep_default_na=False).set_index('record_id')
K = pd.read_csv('sample_key.csv', dtype=str, keep_default_na=False)
m = K[K.b_record_id!=''].reset_index(drop=True)
MON = {x:i+1 for i,x in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split())}
def cands(s):
    """return (set of (y,m,d) full-date candidates, year or None)"""
    s=s.strip()
    if s in ('','N/A','-') or s.startswith('0000'): return set(),None
    if re.fullmatch(r'\d{4}',s): return set(),int(s)
    x=re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})',s)
    if x: return {(int(x[1]),int(x[2]),int(x[3]))},int(x[1])
    x=re.fullmatch(r'(\d{1,2}) ([A-Za-z]{3}) (\d{4})',s)
    if x: return {(int(x[3]),MON[x[2].lower()],int(x[1]))},int(x[3])
    x=re.fullmatch(r'(\d{2})/(\d{2})/(\d{4})',s)
    if x:
        p,q,y=int(x[1]),int(x[2]),int(x[3]); out=set()
        for d,mo in ((p,q),(q,p)):
            try: dt.date(y,mo,d); out.add((y,mo,d))
            except ValueError: pass
        return out,y
    return set(),None
inv=0
for n,df in (('A',A),('B',B)):
    bad=sum(1 for s in df.incorporated if re.fullmatch(r'\d{2}/\d{2}/\d{4}',s) and not cands(s)[0])
    iso_bad=0
    for s in df.incorporated:
        x=re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})',s)
        if x and x[1]!='0000':
            try: dt.date(int(x[1]),int(x[2]),int(x[3]))
            except ValueError: iso_bad+=1
    print(n,"slash dates valid under neither dd/mm nor mm/dd:",bad,"| invalid ISO dates:",iso_bad)
# date agreement for true pairs
cat=collections.Counter(); ex=[]
for a,b in zip(m.a_record_id,m.b_record_id):
    (da,ya),(db,yb)=cands(A.incorporated[a]),cands(B.incorporated[b])
    if ya is None or yb is None: cat['at least one has no usable date']+=1
    elif ya!=yb: cat['both have year, YEARS DIFFER']+=1; ex.append((A.incorporated[a],B.incorporated[b]))
    elif da and db: cat['both full dates, compatible' if da&db else 'both full dates, INCOMPATIBLE']+=1; 
    else: cat['years agree (>=1 side year-only)']+=1
print("\nTRUE pairs date agreement:",dict(cat)); print("  year-differ examples:",ex[:6])
# jurisdiction & city agreement for true pairs
jc=collections.Counter()
for a,b in zip(m.a_record_id,m.b_record_id):
    ja,jb=A.jurisdiction[a],B.jurisdiction[b]
    jc['one/both empty' if not ja or not jb else ('agree' if ja==jb else 'DISAGREE')]+=1
print("TRUE pairs jurisdiction:",dict(jc))
cc=collections.Counter(); cdis=collections.Counter()
for a,b in zip(m.a_record_id,m.b_record_id):
    ca,cb=A.city[a].casefold(),B.city[b].casefold()
    if not ca or not cb or 'nan' in (ca,cb): cc['one/both empty|NAN']+=1
    elif ca==cb: cc['agree exactly (casefold)']+=1
    else: cc['differ']+=1; cdis[(A.city[a],B.city[b])]+=1
print("TRUE pairs city:",dict(cc)); print("  most common city differences:",cdis.most_common(14))

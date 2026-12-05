import pandas as pd, re, collections, difflib
A = pd.read_csv('register_a.csv', dtype=str, keep_default_na=False).set_index('record_id')
B = pd.read_csv('register_b.csv', dtype=str, keep_default_na=False).set_index('record_id')
K = pd.read_csv('sample_key.csv', dtype=str, keep_default_na=False)
m = K[K.b_record_id!=''].reset_index(drop=True)
addr=re.compile(r'^\d+ .+, .+$')
for n,df in (('A',A),('B',B)):
    print(n,"city field looks like an address:",df.city.map(lambda s: bool(addr.match(s))).sum(),
          "| city=='NAN':",(df.city=='NAN').sum(),"| city 3-letter UPPER:",df.city.map(lambda s: len(s)==3 and s.isupper()).sum(),
          "| address_line non-empty & matches 'N Type, City':",df.address_line.map(lambda s: bool(addr.match(s))).sum(),"of",(df.address_line!='').sum())
    # rows with literally no geographic anchor
    nogeo=((df.jurisdiction=='')&(df.city.isin(['','NAN']))&(df.address_line=='')).sum(); print(n,"rows with no jurisdiction, city or address:",nogeo)
# city -> jurisdiction consistency (clean full-name cities only)
def clean_city(c):
    mm=addr.match(c); 
    return c.split(', ')[-1] if mm else c
cj=collections.defaultdict(collections.Counter)
for df in (A,B):
    for c,j in zip(df.city,df.jurisdiction):
        c=clean_city(c)
        if c and c!='NAN' and j and not (len(c)==3 and c.isupper()): cj[c][j]+=1
multi={c:dict(v) for c,v in cj.items() if len(v)>1}
print("\ndistinct full-name cities:",len(cj),"| cities appearing under >1 jurisdiction:",len(multi),multi)
# how many cities per jurisdiction
print("cities per jurisdiction:",{j:sum(1 for c in cj if j in cj[c]) for j in sorted({j for v in cj.values() for j in v})})
# 3-letter codes: are they unambiguous prefixes of full names?
full=set(cj); codes={c for df in (A,B) for c in df.city if len(c)==3 and c.isupper() and c!='NAN'}
amb={c:[f for f in full if f.upper().startswith(c)] for c in codes}
print("3-letter codes:",len(codes),"| ambiguous (map to >1 city):",{c:v for c,v in amb.items() if len(v)!=1})
# renamed pairs: what corroboration do they have?
def basic(s): s=s.casefold().replace('&',' and '); s=re.sub(r'[^a-z0-9 ]',' ',s); return re.sub(r'\s+',' ',s).strip()
sims=pd.Series([difflib.SequenceMatcher(None,basic(A.name[a]),basic(B.name[b])).ratio() for a,b in zip(m.a_record_id,m.b_record_id)])
low=m[sims.values<0.6]
corr=collections.Counter()
for a,b in zip(low.a_record_id,low.b_record_id):
    ra,rb=A.loc[a],B.loc[b]
    n=0; tags=[]
    if ra.registry_ref and rb.registry_ref: tags.append('ref')
    if ra.address_line and ra.address_line==rb.address_line: tags.append('addr')
    ya=re.search(r'\d{4}',ra.incorporated); yb=re.search(r'\d{4}',rb.incorporated)
    if ya and yb and ya[0]==yb[0] and ya[0]!='0000': tags.append('year' if len(ra.incorporated)==4 or len(rb.incorporated)==4 else 'fulldate')
    corr[tuple(tags) or ('NONE',)]+=1
print("\nrenamed-looking true pairs (name sim<0.6): n=",len(low),"corroboration available:",dict(corr))
print("   of which also lack city agreement:",sum(1 for a,b in zip(low.a_record_id,low.b_record_id) if not (A.city[a] and A.city[a].casefold()==B.city[b].casefold())))
# any A name empty in sample matches?
print("true pairs where A name empty:",sum(A.name[a]=='' for a in m.a_record_id),"| B name empty:",sum(B.name[b]=='' for b in m.b_record_id))
print("sampled A rows with empty name and their key status:", [(a,truth) for a,truth in zip(K.a_record_id,K.b_record_id) if A.name[a]==''][:8])

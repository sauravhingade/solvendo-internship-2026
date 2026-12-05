import pandas as pd, re, time, numpy as np, collections
t0=time.time()
A = pd.read_csv('register_a.csv', dtype=str, keep_default_na=False); B = pd.read_csv('register_b.csv', dtype=str, keep_default_na=False)
print("load csv: %.2fs"%(time.time()-t0))
# 1) naive blocking cost: pairs inside same jurisdiction (+ empty-jurisdiction wildcard)
ca=A.jurisdiction.value_counts(); cb=B.jurisdiction.value_counts()
same=sum(ca[j]*cb[j] for j in ca.index if j and j in cb.index)
wild=ca.get('',0)*len(B)+cb.get('',0)*len(A)
print(f"pairs if block only on jurisdiction (+wildcard for empty): {same+wild:,} vs full cross {len(A)*len(B):,}")
# 2) name-token blocking: pairs sharing a rare-ish token
def toks(s): return [t for t in re.sub(r'[^a-z0-9 ]',' ',s.casefold().replace('&',' and ')).split() if len(t)>2]
Bi=collections.defaultdict(list)
for i,n in enumerate(B.name): 
    for t in set(toks(n)): Bi[t].append(i)
sizes=np.array([len(v) for v in Bi.values()])
print("B distinct tokens:",len(Bi),"| posting-list size median/95%/max:",int(np.median(sizes)),int(np.percentile(sizes,95)),sizes.max())
top=sorted(((len(v),k) for k,v in Bi.items()),reverse=True)[:12]; print("most common tokens in B:",top)
# 3) sparse char-ngram TF-IDF + top-k via sparse matmul, timed on one slice
from sklearn.feature_extraction.text import TfidfVectorizer
t=time.time()
vec=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,3),min_df=2,dtype=np.float32,lowercase=True)
Xall=vec.fit_transform(pd.concat([A.name,B.name]).values)
Xa,Xb=Xall[:len(A)],Xall[len(A):]
print("tfidf fit+transform 100k names: %.1fs, nnz/row ~%.0f"%(time.time()-t,Xall.nnz/Xall.shape[0]))
t=time.time(); S=(Xa[:2000]@Xb.T); print("2000 A rows x all B sparse matmul: %.1fs, nnz=%d (projected full A: %.0fs)"%(time.time()-t,S.nnz,(time.time()-t)*25))

import pandas as pd, collections
A = pd.read_csv('register_a.csv', dtype=str, keep_default_na=False)
B = pd.read_csv('register_b.csv', dtype=str, keep_default_na=False)
K = pd.read_csv('sample_key.csv', dtype=str, keep_default_na=False)
print("key rows:", len(K), "| cols:", list(K.columns))
print("distinct a ids:", K.a_record_id.nunique(), "| rows with empty b:", (K.b_record_id=='').sum(), "| rows with b:", (K.b_record_id!='').sum())
print("a ids in register A:", K.a_record_id.isin(A.record_id).all(), "| b ids in register B:", K.b_record_id[K.b_record_id!=''].isin(B.record_id).all())
m = K[K.b_record_id!='']
print("distinct matched a:", m.a_record_id.nunique(), "distinct matched b:", m.b_record_id.nunique())
cnt = K.groupby('a_record_id').size()
print("rows per a_id distribution:", cnt.value_counts().to_dict())
bc = m.groupby('b_record_id').size()
print("a-ids per b_id distribution (matched only):", bc.value_counts().to_dict())
# A's with >1 match
multi = cnt[cnt>1].index
print("a ids with >1 key rows:", len(multi)); print(K[K.a_record_id.isin(list(multi)[:4])])
# is sample random across A id range?
ids = K.a_record_id.drop_duplicates().str[1:].astype(int)
print("sample A id range:", ids.min(), ids.max(), "| quartiles:", ids.quantile([.25,.5,.75]).tolist())
# B-id range for matches -> is B order correlated with A order?
bi = m.b_record_id.str[1:].astype(int); ai = m.a_record_id.str[1:].astype(int)
print("corr(a_idx,b_idx) among matches:", round(ai.corr(bi),4))
n_unmatched = K.drop_duplicates('a_record_id').b_record_id.eq('').sum()
n_sample_a = K.a_record_id.nunique()
print(f"fraction of sampled A rows with NO match: {n_unmatched}/{n_sample_a} = {n_unmatched/n_sample_a:.3f}")

import pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_colwidth',60); pd.set_option('display.max_columns',20)
A = pd.read_csv('register_a.csv', dtype=str, keep_default_na=False).set_index('record_id')
B = pd.read_csv('register_b.csv', dtype=str, keep_default_na=False).set_index('record_id')
K = pd.read_csv('sample_key.csv', dtype=str, keep_default_na=False)
m = K[K.b_record_id!=''].reset_index(drop=True)
import random; random.seed(1)
idx = random.sample(range(len(m)), 22)
for i in idx:
    a,b = m.a_record_id[i], m.b_record_id[i]
    ra, rb = A.loc[a], B.loc[b]
    print(f"{a} | {ra['name']!r} | {ra.jurisdiction} | {ra.city!r} | {ra.address_line!r} | {ra.incorporated!r} | {ra.registry_ref!r}")
    print(f"{b} | {rb['name']!r} | {rb.jurisdiction} | {rb.city!r} | {rb.address_line!r} | {rb.incorporated!r} | {rb.registry_ref!r}\n")

import pandas as pd, re
for n in 'ab':
    df = pd.read_csv(f'register_{n}.csv', dtype=str, keep_default_na=False, encoding='utf-8')
    print(f"\n===== register_{n}: rows={len(df)}, cols={list(df.columns)}")
    print("record_id unique:", df.record_id.is_unique, "| id pattern ok:", df.record_id.str.match(r'^[AB]\d{6}$').all(),
          "| min/max:", df.record_id.min(), df.record_id.max())
    for c in df.columns[1:]:
        s = df[c]
        empty = (s.str.strip()=='').sum()
        print(f"  {c:14s} empty={empty:6d} ({empty/len(df):.1%})  distinct_nonempty={s[s.str.strip()!=''].nunique()}")
    print("  whitespace-only or padded values:", {c:int((df[c]!=df[c].str.strip()).sum()) for c in df.columns})
    print("  jurisdiction values:", df.jurisdiction.value_counts().head(25).to_dict())
    print("  jurisdiction lowercase/odd:", df.jurisdiction[~df.jurisdiction.isin(['']) & ~df.jurisdiction.str.match(r'^[A-Z]{2}$')].value_counts().head().to_dict())
    print("  exact duplicate names (raw):", df.name.duplicated().sum(), "| after casefold:", df.name.str.casefold().duplicated().sum())
    print("  name length describe:", df.name.str.len().describe().round(1).to_dict())
    print("  non-ascii names:", df.name.str.contains(r'[^\x00-\x7f]').sum(), "| city non-ascii:", df.city.str.contains(r'[^\x00-\x7f]').sum(), "| addr non-ascii:", df.address_line.str.contains(r'[^\x00-\x7f]').sum())
    print("  ALL-UPPER names:", (df.name==df.name.str.upper()).sum(), "| all-lower:", (df.name==df.name.str.lower()).sum())
    print("  names w/ double spaces:", df.name.str.contains(r'\s{2,}').sum())

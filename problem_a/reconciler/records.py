"""Reading registers and turning raw rows into normalised Row objects.

Standard library only. City/jurisdiction vocabulary is derived from the two
input files at run time (nothing about specific cities is hard-coded).
"""
import csv
from collections import Counter, defaultdict

from .normalize import (
    _one_edit, address_parts, normalize_name, norm_jur, parse_date, ref_digits, split_city,
)

FIELDS = ("record_id", "name", "jurisdiction", "city", "address_line", "incorporated", "registry_ref")


def read_register(path):
    """Read a register CSV into a list of dicts (missing columns become '')."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        rows = []
        for r in rd:
            rows.append({k: (r.get(k) or "") for k in FIELDS})
    return rows


class GeoVocab:
    """City vocabulary learned from the input files.

    full:      set of normalised city names seen (>= min_support times)
    city_jur:  city -> jurisdiction, only where one jurisdiction explains
               >= purity of the rows that name that city
    """

    def __init__(self, full, city_jur):
        self.full = full
        self.city_jur = city_jur
        self._code_cache = {}

    @classmethod
    def build(cls, raw_rows, min_support=3, purity=0.99):
        cnt = Counter()
        jur = defaultdict(Counter)
        for r in raw_rows:
            city, is_code, _ = split_city(r["city"])
            _, acity = address_parts(r["address_line"])
            j = norm_jur(r["jurisdiction"])
            for c in ((city if not is_code else ""), acity):
                if c:
                    cnt[c] += 1
                    if j:
                        jur[c][j] += 1
        full = {c for c, n in cnt.items() if n >= min_support}
        city_jur = {}
        for c in full:
            tot = sum(jur[c].values())
            if tot >= min_support:
                j, n = jur[c].most_common(1)[0]
                if n / tot >= purity:
                    city_jur[c] = j
        return cls(full, city_jur)

    def resolve_code(self, code, jur):
        """Expand a 3-letter code to a full city name using prefix + jurisdiction."""
        key = (code, jur)
        if key in self._code_cache:
            return self._code_cache[key]
        cands = [c for c in self.full if c.replace(" ", "").startswith(code)]
        if len(cands) > 1 and jur:
            cands = [c for c in cands if self.city_jur.get(c) == jur]
        out = cands[0] if len(cands) == 1 else ""
        self._code_cache[key] = out
        return out


class TokenRepair:
    """Snap rare (suspect) name tokens to a unique frequent token.

    Dictionary = tokens with document frequency >= min_df (heads, descriptors and
    industry words all occur far more often than typos do).  A suspect token
    (df < min_df, length >= 3) is replaced when exactly one dictionary token is
      * within one edit (substitution, insertion, deletion, adjacent swap), or else
      * it is a truncation of exactly one dictionary token (1-3 trailing chars cut).
    Ambiguous cases are left alone. Nothing here is hard-coded to this dataset:
    the dictionary comes from the two input files.
    """

    def __init__(self, repl, stats):
        self.repl = repl
        self.stats = stats

    @classmethod
    def build(cls, rows, min_df=None, max_trunc=3):
        df = Counter()
        for r in rows:
            df.update(set(r.core))
        n = len(rows)
        min_df = min_df or max(20, n // 1000)
        dic = {t for t, c in df.items() if c >= min_df}
        dele = defaultdict(set)
        pref = defaultdict(set)
        for d in dic:
            dele[d].add(d)
            for i in range(len(d)):
                dele[d[:i] + d[i + 1:]].add(d)
            for k in range(1, max_trunc + 1):
                if len(d) - k >= 3:
                    pref[d[:-k]].add(d)
        repl, st = {}, Counter()
        for t, c in df.items():
            if c >= min_df or len(t) < 3:
                continue
            cand = set(dele.get(t, ()))
            for i in range(len(t)):
                cand |= dele.get(t[:i] + t[i + 1:], set())
            cand = {d for d in cand if d != t and _one_edit(t, d)}
            if len(cand) == 1:
                repl[t] = next(iter(cand)); st["edit1"] += 1
                continue
            if len(cand) > 1:
                st["ambiguous_edit1"] += 1
                continue
            pc = pref.get(t, set())
            if len(pc) == 1 and (len(t) >= 4 or any(len(d) - len(t) == 1 for d in pc)):
                repl[t] = next(iter(pc)); st["truncation"] += 1
        st["dictionary_tokens"] = len(dic)
        st["suspect_tokens"] = sum(1 for t, c in df.items() if c < min_df)
        st["min_df"] = min_df
        return cls(repl, dict(st))

    def apply(self, rows):
        changed = 0
        for r in rows:
            if r.core and any(t in self.repl for t in r.core):
                r.core = tuple(self.repl.get(t, t) for t in r.core)
                r.core_key = " ".join(r.core)
                changed += 1
        self.stats["rows_changed"] = self.stats.get("rows_changed", 0) + changed


class Row:
    __slots__ = ("idx", "rid", "core", "core_key", "legal", "jur", "jur_src", "city",
                 "addr", "year", "fulls", "ref")


def prepare(raw_rows, geo):
    """Normalise raw rows. jur is the *effective* jurisdiction: the stated one, else
    inferred from the city (only where the vocabulary says a city belongs to exactly
    one jurisdiction)."""
    out = []
    for i, r in enumerate(raw_rows):
        w = Row()
        w.idx = i
        w.rid = r["record_id"].strip()
        w.core, w.legal = normalize_name(r["name"])
        w.core_key = " ".join(w.core) if r["name"].strip() else ""
        if not w.core_key:
            w.core = ()
        j = norm_jur(r["jurisdiction"])
        city, is_code, emb_addr = split_city(r["city"])
        addr, acity = address_parts(r["address_line"])
        if is_code:
            city = geo.resolve_code(city, j)
        if not city:
            city = acity if acity in geo.full else ""
        if city and city not in geo.full:
            city = ""          # unseen/rare spelling: not trusted as an anchor
        w.jur_src = "raw" if j else ""
        if not j and city:
            j = geo.city_jur.get(city, "")
            w.jur_src = "city" if j else ""
        w.jur = j
        w.city = city
        w.addr = addr or emb_addr
        w.year, w.fulls = parse_date(r["incorporated"])
        w.ref = ref_digits(r["registry_ref"])
        out.append(w)
    return out

"""Field normalisation. Standard library only. Pure functions, no I/O."""
import re
import unicodedata
from datetime import date

_NON_ALNUM = re.compile(r"[^a-z0-9]+")

# Placeholder values that mean "no data" (compared after fold()).
MISSING = frozenset(
    {"", "n/a", "na", "nan", "null", "none", "-", "--", "?", "unknown", "tbd", "0000-00-00"}
)


def fold(s):
    """Casefold, strip accents, trim."""
    if not s.isascii():
        s = unicodedata.normalize("NFKD", s)
        s = "".join(c for c in s if not unicodedata.combining(c))
    return s.casefold().strip()


def is_missing(s):
    return fold(s) in MISSING


def norm_text(s):
    """Lowercase alphanumeric tokens separated by single spaces."""
    return _NON_ALNUM.sub(" ", fold(s)).strip()


# ---------------------------------------------------------------- names ----

# Abbreviation -> canonical long form. Chosen from token edits that recur among DEV true
# pairs only (tools/analysis/dev_probe.py); one-off typos are deliberately not listed.
ABBREV = {
    "intl": "international", "bros": "brothers", "pharma": "pharmaceuticals",
    "inds": "industries", "engg": "engineering", "chem": "chemicals",
    "ent": "enterprises", "tech": "technologies", "elec": "electronics",
    "infra": "infrastructure",
}

# Trailing legal-form spellings, keyed by the tail tokens joined without spaces.
# This makes "L.L.C.", "LLC", "N.V.", "G.M.B.H.", "Pte Ltd", "Pte. Limited" all collapse.
_LEGAL = {
    "ltd": "ltd", "limited": "ltd", "pteltd": "pte_ltd", "ptelimited": "pte_ltd",
    "pvtltd": "pvt_ltd", "pltd": "pvt_ltd", "pvtlimited": "pvt_ltd", "privateltd": "pvt_ltd",
    "privatelimited": "pvt_ltd", "coltd": "co_ltd", "colimited": "co_ltd",
    "llc": "llc", "sa": "sa", "sarl": "sarl", "bv": "bv", "nv": "nv", "gmbh": "gmbh",
    "plc": "plc", "fze": "fze", "kk": "kk", "kaisha": "kk", "kabushikikaisha": "kk",
    "ag": "ag", "aktiengesellschaft": "ag", "inc": "inc", "incorporated": "inc",
    "corp": "corp", "corporation": "corp", "ltda": "ltda",
}
# Misspelt final tokens seen in the raw data (typos of legal forms).
_TAIL_TYPO = {
    "lc": "llc", "td": "ltd", "tld": "ltd", "lltd": "ltd", "ldt": "ltd", "tda": "ltda",
    "ze": "fze", "saarl": "sarl", "ilmited": "limited", "limtied": "limited",
}
_FUZZY_TARGETS = ("limited", "corporation", "incorporated", "aktiengesellschaft", "kaisha", "private")


def _one_edit(a, b):
    """True if a and b are within one insertion, deletion, substitution or adjacent swap."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diff = [i for i in range(la) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return (len(diff) == 2 and diff[1] == diff[0] + 1
                and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    if la > lb:
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


def _canon_tail(tok):
    if tok in _LEGAL:
        return tok
    t = _TAIL_TYPO.get(tok)
    if t:
        return t
    if len(tok) >= 6:
        for tgt in _FUZZY_TARGETS:
            if _one_edit(tok, tgt):
                return tgt
    return tok


def normalize_name(raw):
    """Return (core_tokens: tuple[str], legal_class: str).

    The legal form is split off the end; it is evidence for scoring later but is
    excluded from name blocking so "Ltd"/"Limited"/"L.T.D." variants still meet.
    At least one core token is always kept.
    """
    s = fold(raw).replace("&", " and ").replace("o/s", " overseas ")
    toks = _NON_ALNUM.sub(" ", s).split()
    legal = ""
    if len(toks) >= 2:
        toks[-1] = _canon_tail(toks[-1])
        for k in (4, 3, 2, 1):
            if len(toks) - k < 1:
                continue
            c = _LEGAL.get("".join(toks[-k:]))
            if c:
                legal = c
                toks = toks[:-k]
                break
    core = tuple(ABBREV.get(t, t) for t in toks)
    return core, legal


# ------------------------------------------------------- jurisdiction -------

def norm_jur(raw):
    s = raw.strip().upper()
    return s if len(s) == 2 and s.isalpha() else ""


# ------------------------------------------------------ city / address ------

# "391 Trade Centre, Tokyo" -> trailing city part
_ADDR_TAIL = re.compile(r"^\s*\d+[A-Za-z]?\s+[^,]+,\s*(.+?)\s*$")


def split_city(raw):
    """Return (city_text, is_code, embedded_address_text).

    city_text is normalised text ('' if missing). is_code means a 3-letter
    uppercase abbreviation (e.g. 'SIN') to be resolved later against the
    vocabulary. The city column sometimes holds a full street address; then the
    city is its trailing part and the whole string is returned as an address.
    """
    s = raw.strip()
    if fold(s) in MISSING:
        return "", False, ""
    m = _ADDR_TAIL.match(s)
    if m:
        return norm_text(m.group(1)), False, norm_text(s)
    return norm_text(s), (len(s) == 3 and s.isalpha() and s.isupper()), ""


def address_parts(raw):
    """Return (address_key, city_text) for an address_line value.

    Only values shaped like "<number> <street>, <city>" give an address_key; a bare
    city name in this column yields key '' and is used as a city hint instead."""
    s = raw.strip()
    if fold(s) in MISSING:
        return "", ""
    m = _ADDR_TAIL.match(s)
    if m:
        return norm_text(s), norm_text(m.group(1))
    return "", norm_text(s)        # no street number: a bare city name, not an address key


# ---------------------------------------------------------------- dates -----

_MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
_RE_YEAR = re.compile(r"(\d{4})")
_RE_YMD = re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})")
_RE_DMY_NAME = re.compile(r"(\d{1,2})[-/. ]+([a-z]{3,9})[-/. ,]+(\d{4})")
_RE_MDY_NAME = re.compile(r"([a-z]{3,9})[-/. ]+(\d{1,2}),?[-/. ]+(\d{4})")
_RE_NUM3 = re.compile(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})")


def _ok(y, m, d):
    if not (1700 <= y <= 2100):
        return 0
    try:
        date(y, m, d)
    except ValueError:
        return 0
    return y * 10000 + m * 100 + d


def parse_date(raw):
    """Return (year, fulls) where fulls is a tuple of encoded dates y*10000+m*100+d.

    * year-only input  -> (year, ())
    * unambiguous date -> (year, (code,))
    * ambiguous dd/mm vs mm/dd -> (year, (code1, code2)): both readings are kept
      because the file does not say which order is used (it varies row by row).
    * placeholders, impossible dates (e.g. 31/02/1990) -> (0, ())
    """
    s = fold(raw)
    if s in MISSING:
        return 0, ()
    m = _RE_YEAR.fullmatch(s)
    if m:
        y = int(m[1])
        return (y, ()) if 1700 <= y <= 2100 else (0, ())
    m = _RE_YMD.fullmatch(s)
    if m:
        c = _ok(int(m[1]), int(m[2]), int(m[3]))
        return (int(m[1]), (c,)) if c else (0, ())
    m = _RE_DMY_NAME.fullmatch(s)
    if m and m[2][:3] in _MONTHS:
        c = _ok(int(m[3]), _MONTHS[m[2][:3]], int(m[1]))
        return (int(m[3]), (c,)) if c else (0, ())
    m = _RE_MDY_NAME.fullmatch(s)
    if m and m[1][:3] in _MONTHS:
        c = _ok(int(m[3]), _MONTHS[m[1][:3]], int(m[2]))
        return (int(m[3]), (c,)) if c else (0, ())
    m = _RE_NUM3.fullmatch(s)
    if m:
        p, q, y = int(m[1]), int(m[2]), int(m[3])
        cs = sorted({c for c in (_ok(y, q, p), _ok(y, p, q)) if c})
        return (y, tuple(cs)) if cs else (0, ())
    return 0, ()


# ------------------------------------------------------------ registry ref --

_NON_DIGIT = re.compile(r"\D")


def ref_digits(raw):
    """Digits of a registry reference; the leading file letter (A/B) is dropped."""
    d = _NON_DIGIT.sub("", raw)
    if len(d) < 6 or len(set(d)) == 1:
        return ""
    return d

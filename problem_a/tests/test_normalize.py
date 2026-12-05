import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from reconciler.normalize import normalize_name, parse_date, ref_digits, split_city, address_parts, norm_jur
from reconciler.records import GeoVocab, TokenRepair, prepare


class Names(unittest.TestCase):
    def test_legal_variants_collapse(self):
        for a, b in [("Reliance Industries Ltd.", "RELIANCE INDUSTRIES LIMITED"),
                     ("Bharwan Allied Motors LLC.", "Bharwan Allied Motors L.L.C."),
                     ("Draika United Holdings N.V.", "Draika United Holdings NV"),
                     ("Zalyer & Co Alloys B.V.", "Zalyer and Co Alloys BV"),
                     ("Yorith & Co Pharma Pte Limited", "Yorith and Co Pharmaceuticals Pte Ltd"),
                     ("Vikross Rubber P Ltd", "Vikross Rubber Private Limited")]:
            self.assertEqual(normalize_name(a)[0], normalize_name(b)[0], (a, b))
        self.assertEqual(normalize_name("Foo Bar Pte. Ltd.")[1], normalize_name("Foo Bar PTE LIMITED")[1])

    def test_keeps_a_core_token(self):
        self.assertEqual(normalize_name("Limited")[0], ("limited",))
        self.assertEqual(normalize_name("")[0], ())

    def test_typo_in_legal_tail(self):
        self.assertEqual(normalize_name("Foo Bar Limtied")[1], "ltd")


class Dates(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(parse_date("1957"), (1957, ()))
        self.assertEqual(parse_date("1988-12-24"), (1988, (19881224,)))
        self.assertEqual(parse_date("24 Dec 1988"), (1988, (19881224,)))
        self.assertEqual(parse_date("24/12/1988"), (1988, (19881224,)))
        self.assertEqual(parse_date("12/24/1988"), (1988, (19881224,)))

    def test_ambiguous_keeps_both_readings(self):
        self.assertEqual(parse_date("05/10/1964"), (1964, (19640510, 19641005)))
        self.assertEqual(parse_date("05/05/2001"), (2001, (20010505,)))
        self.assertTrue(set(parse_date("08/12/2011")[1]) & set(parse_date("8 Dec 2011")[1]))

    def test_junk_is_missing(self):
        for s in ("", "N/A", "-", "0000-00-00", "31/02/1990", "garbage", "0000"):
            self.assertEqual(parse_date(s), (0, ()), s)


class Misc(unittest.TestCase):
    def test_ref(self):
        self.assertEqual(ref_digits("A45369286"), ref_digits("B45369286"))
        self.assertEqual(ref_digits(""), "")
        self.assertEqual(ref_digits("A1"), "")

    def test_city_and_address(self):
        self.assertEqual(split_city("234 Tower, New York")[0], "new york")
        self.assertEqual(split_city("SIN")[1], True)
        self.assertEqual(split_city("NAN")[0], "")
        self.assertEqual(address_parts("391 Trade Centre, Tokyo"), ("391 trade centre tokyo", "tokyo"))
        self.assertEqual(address_parts("Chicago"), ("", "chicago"))   # bare city is not an address key
        self.assertEqual(norm_jur("gb"), "GB"); self.assertEqual(norm_jur("GBR"), "")

    def test_geo_resolves_codes_and_infers_jurisdiction(self):
        raw = [{"record_id": f"A{i}", "name": "x y", "jurisdiction": j, "city": c, "address_line": "", "incorporated": "", "registry_ref": ""}
               for i, (j, c) in enumerate([("IN", "Kolkata")] * 4 + [("DE", "Koln")] * 4 + [("SG", "Singapore")] * 4)]
        geo = GeoVocab.build(raw)
        self.assertEqual(geo.resolve_code("sin", ""), "singapore")
        self.assertEqual(geo.resolve_code("kol", ""), "")                # ambiguous without jurisdiction
        self.assertEqual(geo.resolve_code("kol", "DE"), "koln")           # resolved by jurisdiction
        r = prepare([{"record_id": "A9", "name": "n m", "jurisdiction": "", "city": "SIN", "address_line": "", "incorporated": "", "registry_ref": ""}], geo)[0]
        self.assertEqual((r.city, r.jur), ("singapore", "SG"))

    def test_token_repair(self):
        mk = lambda toks: type("R", (), {"core": tuple(toks), "core_key": " ".join(toks)})()
        rows = [mk(["shantara", "global"]) for _ in range(120)] + [mk(["shantraa", "global"]), mk(["allie", "x"])] + [mk(["allied", "y"]) for _ in range(120)]
        rep = TokenRepair.build(rows, min_df=100)
        rep.apply(rows)
        self.assertEqual(rows[120].core, ("shantara", "global"))
        self.assertEqual(rows[121].core, ("allied", "x"))


if __name__ == "__main__":
    unittest.main(verbosity=1)

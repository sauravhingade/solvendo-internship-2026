import csv, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from reconciler import weights as W
from reconciler.candidates import Config
from reconciler.decide import decide, tier2_accept, unique_id_pairs
from reconciler.main import run, write_matches
from reconciler.pipeline import candidate_stage
from reconciler.records import FIELDS
from reconciler.scoring import FEATURES, FIXED_PRIORS, ScoreContext, explain, score

HEAD = list(FIELDS)


def reg(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(HEAD); w.writerows(rows)


def fixture(tmp):
    """Tiny registers: 3 true matches (one with 2 B duplicates), 1 decoy, 1 unmatched A, 1 renamed, 1 ref-only."""
    A = [["A000001", "Zorvan Steel Ltd", "GB", "London", "", "1999", ""],
         ["A000002", "Kelmar Trading Pte Ltd", "SG", "Singapore", "12 Tower, Singapore", "04/05/2001", ""],
         ["A000003", "Pelana Foods LLC", "US", "Chicago", "", "", ""],
         ["A000004", "Quillon Marine GmbH", "DE", "Berlin", "", "", ""],          # unmatched: nothing similar in B
         ["A000005", "Draven Alloys SA", "BR", "", "", "", ""],                   # decoy: same name, other country
         ["A000006", "Oldname Textiles Ltd", "IN", "Mumbai", "", "", "A12345678"],  # renamed, ref shared
         ["A000007", "Mirrow Pigments AG", "DE", "Berlin", "9 Works, Berlin", "7 Mar 1980", ""]]  # renamed, only date+addr shared
    B = [["B000001", "ZORVAN STEEL LIMITED", "GB", "LON", "", "", ""],
         ["B000002", "Kelmar Trading Pte. Limited", "SG", "", "", "2001-05-04", ""],
         ["B000003", "Pelana Foods L.L.C.", "US", "Chicago", "", "", ""],
         ["B000004", "Pelana Foods LLC", "US", "", "", "", ""],                    # duplicate of B000003 in B
         ["B000005", "Draven Alloys S.A.", "FR", "Paris", "", "", ""],
         ["B000006", "Newname Capital Limited", "IN", "Mumbai", "", "", "B12345678"],
         ["B000007", "Zyrex Machines AG", "DE", "Berlin", "9 Works, Berlin", "1980-03-07", ""]]
    pa, pb = os.path.join(tmp, "a.csv"), os.path.join(tmp, "b.csv")
    reg(pa, A); reg(pb, B)
    return pa, pb


class Scoring(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.pa, self.pb = fixture(self.tmp)
        self.A, self.B, self.pairs, _ = candidate_stage(self.pa, self.pb, Config())
        self.ctx = ScoreContext(self.A, self.B)
        self.ix = lambda rid, rows: next(r for r in rows if r.rid == rid)

    def test_weights_cover_all_features(self):
        for f in FEATURES:
            self.assertTrue(f in W.WEIGHTS or f in FIXED_PRIORS, f)
        self.assertLess(FIXED_PRIORS["jur_conflict"], -1)

    def test_same_company_scores_high_and_explains(self):
        a, b = self.ix("A000001", self.A), self.ix("B000001", self.B)
        self.assertGreater(score(a, b, self.ctx), 0.9)
        e = explain(a, b, self.ctx)
        self.assertEqual(e["terms"][0][0], "name_exact")

    def test_unrelated_company_scores_low(self):
        a, b = self.ix("A000004", self.A), self.ix("B000002", self.B)
        self.assertLess(score(a, b, self.ctx), W.THRESHOLD)

    def test_jurisdiction_conflict_is_penalised(self):
        a, b = self.ix("A000005", self.A), self.ix("B000005", self.B)   # same name, BR vs FR
        self.assertLess(score(a, b, self.ctx), W.THRESHOLD)

    def test_conflicting_city_lowers_score(self):
        a, b = self.ix("A000003", self.A), self.ix("B000003", self.B)
        a.city = b.city = "chicago"      # (a 7-row fixture has no trusted city vocabulary, so set them directly)
        agree = score(a, b, self.ctx)
        b.city = "boston"
        self.assertLess(score(a, b, self.ctx), agree)


class Decisions(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.pa, self.pb = fixture(self.tmp)
        self.out = os.path.join(self.tmp, "m.csv")
        self.stats = run(self.pa, self.pb, self.out)
        self.got = {tuple(l.split(",")) for l in Path(self.out).read_text().splitlines()}

    def test_expected_pairs(self):
        for p in [("A000001", "B000001"), ("A000002", "B000002"), ("A000003", "B000003")]:
            self.assertIn(p, self.got)

    def test_multiple_valid_pairs_are_kept(self):          # no one-to-one forcing
        self.assertIn(("A000003", "B000004"), self.got)
        self.assertEqual(sum(1 for a, _ in self.got if a == "A000003"), 2)

    def test_unmatched_rows_stay_unmatched(self):
        self.assertFalse([p for p in self.got if p[0] == "A000004"])       # nothing similar anywhere
        self.assertNotIn(("A000005", "B000005"), self.got)                 # decoy in another country

    def test_renamed_needs_registry_digits(self):
        self.assertIn(("A000006", "B000006"), self.got)                    # shared registry digits -> accepted
        self.assertNotIn(("A000007", "B000007"), self.got)                 # only date + address -> not accepted
        a = next(r for r in candidate_stage(self.pa, self.pb)[0] if r.rid == "A000007")
        b = next(r for r in candidate_stage(self.pa, self.pb)[1] if r.rid == "B000007")
        self.assertFalse(tier2_accept(a, b))

    def test_output_format(self):
        raw = Path(self.out).read_bytes()
        self.assertNotIn(b"\r", raw)
        self.assertTrue(raw.endswith(b"\n"))
        for l in raw.decode().splitlines():
            self.assertRegex(l, r"^A\d{6},B\d{6}$")
        self.assertFalse(raw.startswith(b"a_record_id"))

    def test_deterministic(self):
        out2 = os.path.join(self.tmp, "m2.csv")
        run(self.pa, self.pb, out2)
        self.assertEqual(Path(self.out).read_bytes(), Path(out2).read_bytes())


class DuplicatePairs(unittest.TestCase):
    def test_repeated_record_id_cannot_create_duplicate_output_pairs(self):
        tmp = tempfile.mkdtemp()
        pa, pb = fixture(tmp)
        with open(pb, encoding="utf-8", newline="") as fh:
            rows = list(csv.reader(fh))
        rows.append(rows[1])                              # B000001 appears twice in the register
        reg(pb, rows[1:])
        out = os.path.join(tmp, "m.csv")
        st = run(pa, pb, out)
        lines = Path(out).read_text().splitlines()
        self.assertEqual(len(lines), len(set(lines)))
        self.assertEqual(st["duplicates_dropped"], 1)

    def test_malformed_ids_are_dropped_not_written(self):
        class R: 
            def __init__(s, rid): s.rid = rid
        A, B = [R("A000001"), R("oops")], [R("B000001")]
        pairs, dup, bad = unique_id_pairs(A, B, [(0, 0, 1, 1), (1, 0, 1, 1)])
        self.assertEqual((pairs, dup, bad), ([("A000001", "B000001")], 0, 1))

    def test_writer_has_no_header_and_lf(self):
        p = os.path.join(tempfile.mkdtemp(), "m.csv")
        write_matches(p, [("A000001", "B000001")])
        self.assertEqual(Path(p).read_bytes(), b"A000001,B000001\n")


class RuntimeHygiene(unittest.TestCase):
    def test_runtime_is_stdlib_only_and_never_names_the_key(self):
        r = subprocess.run([sys.executable, str(ROOT / "tools/check_runtime_purity.py")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_runtime_never_opens_a_key_file(self):
        for f in (ROOT / "reconciler").glob("*.py"):
            self.assertNotRegex(f.read_text(), r"sample_key|\.key\b|labels?\.csv", f.name)


if __name__ == "__main__":
    unittest.main(verbosity=1)

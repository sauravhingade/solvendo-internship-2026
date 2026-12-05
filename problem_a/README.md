# Problem A — The Reconciler

## Method (runtime = `reconciler/`, standard library only)

1. **Normalise** names (legal forms collapsed: Ltd/Limited/L.L.C./N.V./Pte Ltd..., abbreviations such as
   Intl/International, rare typo tokens snapped to a unique frequent token), jurisdiction, city (3-letter codes
   expanded from a vocabulary learned from the input files; a missing jurisdiction inferred from the city),
   addresses, dates (dd/mm and mm/dd both kept when ambiguous; impossible dates dropped) and registry digits.
2. **Candidates** = union of explainable blocks: equal registry digits; equal core name; shared distinctive tokens
   (>=2 shared, one of them rare, with a posting-list cap); and, for possibly renamed companies, same full date or
   same street address with agreeing jurisdiction. Every candidate carries the blocks that proposed it.
3. **Decide**, with no one-to-one forcing (an A row can match several B rows; rows without a good pair stay unmatched):
   * tier 1 — the name supports the pair: accept if a 13-feature logistic score >= 0.27. Weights are constants in
     `weights.py`, fitted offline on the dev split; `scoring.explain()` shows each feature's contribution.
   * tier 2 — nothing in the names supports it (renamed company, blank name): accept only on equal registry digits.
     Dates and street addresses come from small pools; on dev, address+city evidence on such pairs was right 7 times
     and wrong 69 times, so they are deliberately not accepted.

## Measured results (details in `results/`)

* Dev split (1,225 A rows, 791 true pairs), 5-fold out-of-fold, threshold 0.27: TP 732, FP 7, FN 59,
  precision 0.9905, recall 0.9254, F1 0.9569 (bootstrap 95% interval for F1 0.9465-0.9668).
  Candidate generation alone reaches 755/791 = 0.9545 recall, which caps recall.
* Complete run on both 50,000-row registers (read, match, write), Linux sandbox, one core:
  5.24-5.39 s wall (4 runs), 183 MB peak, 30,668 pairs; `check_format.py` passes.

## Not verified

* The holdout half of the labelled sample was never evaluated. Performance on the hidden files is unmeasured.
* Timing/memory were measured on one Linux sandbox, not on the grader's hardware; Python versions other than 3.12.3
  were only syntax-checked. The Windows branch of `tools/measure_run.py` has not been executed.
* About 36 of 791 dev true pairs (4.6%) never become candidates, mostly renamed companies with no corroborating field.
* The abbreviation table, legal-form typo list and caps were derived from this data generator; a different
  vocabulary would need them rebuilt (the city vocabulary and the token dictionary are rebuilt at run time).

#!/usr/bin/env python3
"""OFFLINE: score a matches.csv against the labelled sample (pair-level TP/FP/FN, P/R/F1).

Only A rows that appear in the chosen split of sample_key.csv are judged; predictions for
other A rows cannot be verified and are reported separately, never counted as errors.
Default split is DEV. Holdout labels need --split holdout --final-holdout-check and must
not be used for tuning.
"""
import argparse, collections, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from split import is_dev  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("matches")
    ap.add_argument("--key", default=str(ROOT / "data/sample_key.csv"))
    ap.add_argument("--split", choices=["dev", "holdout"], default="dev")
    ap.add_argument("--final-holdout-check", action="store_true")
    a = ap.parse_args()
    if a.split == "holdout" and not a.final_holdout_check:
        sys.exit("refusing to read holdout labels without --final-holdout-check")
    want = is_dev if a.split == "dev" else (lambda x: not is_dev(x))
    key = [l.split(",") for l in Path(a.key).read_text(encoding="utf-8").splitlines()[1:] if l.strip()]
    key_a = {x for x, _ in key if want(x)}
    truth = {(x, y) for x, y in key if y and want(x)}
    raw = [tuple(l.strip().split(",")) for l in Path(a.matches).read_text(encoding="utf-8").splitlines() if l.strip()]
    pred = set(raw)
    judged = {p for p in pred if p[0] in key_a}
    tp = len(judged & truth); fp = len(judged - truth); fn = len(truth - judged)
    P = tp / (tp + fp) if tp + fp else 0.0; R = tp / (tp + fn) if tp + fn else 0.0
    F = 2 * P * R / (P + R) if P + R else 0.0
    per_a = collections.Counter(x for x, _ in judged)
    print(f"split={a.split} | matches.csv rows {len(raw):,} (unique {len(pred):,}) | judged pairs (A in split key): {len(judged):,} | "
          f"not judged (A outside key sample): {len(pred) - len(judged):,}")
    print(f"TP {tp}  FP {fp}  FN {fn}  | precision {P:.4f}  recall {R:.4f}  F1 {F:.4f}  (truth pairs {len(truth)}, key A rows {len(key_a)})")
    print(f"A rows with a predicted match: {len(per_a)} | with >=2 predicted B: {sum(1 for v in per_a.values() if v >= 2)} "
          f"(key has {sum(1 for v in collections.Counter(x for x, _ in truth).values() if v >= 2)} such A rows) | key A rows left unmatched by us: {len(key_a - set(per_a))}")
    if a.split == "dev":
        print("note: weights/threshold were fitted on dev, so this is IN-SAMPLE; the out-of-fold figures in results/fit_scoring_dev.txt are the honest dev estimate.")


if __name__ == "__main__":
    main()

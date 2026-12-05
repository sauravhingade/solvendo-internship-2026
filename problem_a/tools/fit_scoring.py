#!/usr/bin/env python3
"""OFFLINE: fit the scoring weights and choose the decision threshold on the DEV split only.

Reads sample_key.csv (dev rows only; holdout labels are never read here), builds the real
candidate set, fits an L2 logistic regression in plain Python, estimates honest dev metrics
with 5-fold cross-validation grouped by A id, picks the F1-optimal threshold from the
out-of-fold predictions, and writes reconciler/weights.py.

    python3 tools/fit_scoring.py                 # report only (writes nothing)
    python3 tools/fit_scoring.py --write         # also (re)write reconciler/weights.py
"""
import argparse, hashlib, math, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from split import is_dev                                             # noqa: E402
from reconciler.candidates import Config                             # noqa: E402
from reconciler.pipeline import candidate_stage                       # noqa: E402
from reconciler.decide import tier2_accept                           # noqa: E402
from reconciler.scoring import FEATURES, FIXED_PRIORS, ScoreContext, features, name_vouched   # noqa: E402

FIT = [i for i, f in enumerate(FEATURES) if f not in FIXED_PRIORS]   # fitted columns


def solve(H, g):
    n = len(g)
    M = [row[:] + [g[i]] for i, row in enumerate(H)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        piv = M[c][c]
        for r in range(c + 1, n):
            f = M[r][c] / piv
            for k in range(c, n + 1):
                M[r][k] -= f * M[c][k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (M[r][n] - sum(M[r][k] * x[k] for k in range(r + 1, n))) / M[r][r]
    return x


def fit_logreg(X, y, l2, iters=60):
    """Newton / IRLS. Last column of X is the constant 1 (bias, not regularised)."""
    d = len(X[0]); w = [0.0] * d
    for _ in range(iters):
        g = [0.0] * d; H = [[0.0] * d for _ in range(d)]
        for xi, yi in zip(X, y):
            z = sum(wj * xj for wj, xj in zip(w, xi) if xj)
            p = 1 / (1 + math.exp(-z)) if z > -30 else 0.0
            r, s = p - yi, p * (1 - p)
            nz = [j for j in range(d) if xi[j]]
            for j in nz:
                g[j] += r * xi[j]
                for k in nz:
                    H[j][k] += s * xi[j] * xi[k]
        for j in range(d - 1):
            g[j] += l2 * w[j]; H[j][j] += l2
        H[d - 1][d - 1] += 1e-9
        delta = solve(H, g)
        w = [wj - dj for wj, dj in zip(w, delta)]
        if max(abs(v) for v in delta) < 1e-7:
            break
    return w


def prob(w, x):
    z = sum(wj * xj for wj, xj in zip(w, x) if xj)
    return 1 / (1 + math.exp(-z)) if z > -30 else 0.0


def metrics(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", default=str(ROOT / "data/register_a.csv"))
    ap.add_argument("--b", default=str(ROOT / "data/register_b.csv"))
    ap.add_argument("--key", default=str(ROOT / "data/sample_key.csv"))
    ap.add_argument("--l2", type=float, default=1.0)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--sweep-csv", default=str(ROOT / "results/dev_threshold_sweep.csv"))
    args = ap.parse_args()

    A, B, pairs, st = candidate_stage(args.a, args.b, Config())
    nb = len(B)
    ctx = ScoreContext(A, B)
    rows = [l.split(",") for l in Path(args.key).read_text(encoding="utf-8").splitlines()[1:] if l.strip()]
    dev_rows = [(a, b) for a, b in rows if is_dev(a)]                 # holdout labels are dropped here
    truth = {(a, b) for a, b in dev_rows if b}
    dev_a = {a for a, _ in dev_rows}
    ia = {r.rid: r.idx for r in A}
    X, y, aid, meta = [], [], [], []         # tier 1: pairs vouched for by a name block
    t2 = Counter()                           # tier 2: ref-only rule outcomes (accepted/rejected x true/false)
    by_a = {}
    for k, m in pairs.items():
        by_a.setdefault(k // nb, []).append((k % nb, m))
    ix = {f: i for i, f in enumerate(FEATURES)}
    for a in sorted(dev_a):
        i = ia[a]
        for j, m in by_a.get(i, ()):
            full = features(A[i], B[j], ctx)
            yy = 1 if (a, B[j].rid) in truth else 0
            if name_vouched(A[i], B[j], m, ctx):
                X.append([full[c] for c in FIT] + [1.0]); y.append(yy); aid.append(a); meta.append((i, j))
            else:
                t2[(tier2_accept(A[i], B[j]), bool(yy))] += 1
    n_true = len(truth)
    t2_tp, t2_fp = t2[(True, True)], t2[(True, False)]
    n_pos1 = sum(y)
    print(f"dev A rows {len(dev_a)} | dev true pairs {n_true}")
    print(f"tier 1 (name-vouched: name block OR shares a distinctive token) candidates {len(X)}: true {n_pos1}, false {len(y)-n_pos1}")
    print(f"tier 2 (ref/date/addr-only) candidates {sum(t2.values())}: rule 'equal registry digits' accepts TP {t2_tp} FP {t2_fp}; "
          f"rejects {t2[(False, True)]} true / {t2[(False, False)]} false")
    print(f"true pairs not in the candidate set at all: {n_true - n_pos1 - t2[(True, True)] - t2[(False, True)]}")

    fold = [hashlib.sha256(a.encode()).digest()[1] % args.folds for a in aid]
    oof = [0.0] * len(X)
    for f in range(args.folds):
        tr = [i for i in range(len(X)) if fold[i] != f]
        w = fit_logreg([X[i] for i in tr], [y[i] for i in tr], args.l2)
        for i in range(len(X)):
            if fold[i] == f:
                oof[i] = prob(w, X[i])
    w_all = fit_logreg(X, y, args.l2)
    ins = [prob(w_all, x) for x in X]

    def sweep(ps, taus):
        out = []
        for t in taus:
            tp = t2_tp + sum(1 for p, yy in zip(ps, y) if p >= t and yy)
            fp = t2_fp + sum(1 for p, yy in zip(ps, y) if p >= t and not yy)
            out.append((t, tp, fp, n_true - tp) + metrics(tp, fp, n_true - tp))
        return out

    taus = [round(0.05 + 0.01 * i, 2) for i in range(91)]
    S = sweep(oof, taus)
    best = max(s[6] for s in S)
    plateau = [s[0] for s in S if s[6] >= best - 0.001]
    tau = plateau[len(plateau) // 2]
    print(f"\nl2={args.l2} | out-of-fold best F1 {best:.4f}; thresholds within 0.001 of best: {plateau[0]}..{plateau[-1]} -> chosen {tau}")
    print("\nthreshold  TP   FP   FN   precision recall  F1      (5-fold out-of-fold, dev only)")
    show = sorted(set([0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9] + [round(tau + d, 2) for d in (-0.1, -0.05, -0.02, -0.01, 0, 0.01, 0.02, 0.05, 0.1)]))
    for s in S:
        if s[0] in show:
            print(f"  {s[0]:.2f}{'*' if s[0]==tau else ' '}   {s[1]:4d} {s[2]:4d} {s[3]:4d}   {s[4]:.4f}   {s[5]:.4f}  {s[6]:.4f}")
    import random
    per = {}
    for p, yy, a in zip(oof, y, aid):
        d = per.setdefault(a, [0, 0]); 
        if p >= tau: d[0 if yy else 1] += 1
    truth_per = Counter(a for a, _ in truth)
    # tier-2 accepted pairs per A (rule-based), so the interval covers the whole decision
    for a in sorted(dev_a):
        i = ia[a]
        for j, m in by_a.get(i, ()):
            if not name_vouched(A[i], B[j], m, ctx) and tier2_accept(A[i], B[j]):
                d = per.setdefault(a, [0, 0]); d[0 if (a, B[j].rid) in truth else 1] += 1
    keys = sorted(dev_a); rng = random.Random(20261205); bs = []
    for _ in range(1000):
        tp = fp = tr = 0
        for a in (rng.choice(keys) for _ in keys):
            v = per.get(a, [0, 0]); tp += v[0]; fp += v[1]; tr += truth_per.get(a, 0)
        pr, rc, f1 = metrics(tp, fp, tr - tp); bs.append((pr, rc, f1))
    lo = lambda i: sorted(b[i] for b in bs)[24]; hi = lambda i: sorted(b[i] for b in bs)[974]
    print(f"\nbootstrap 95% interval over dev A rows (1000 resamples, seed fixed) at {tau}: "
          f"P [{lo(0):.4f}, {hi(0):.4f}]  R [{lo(1):.4f}, {hi(1):.4f}]  F1 [{lo(2):.4f}, {hi(2):.4f}]")
    Si = sweep(ins, [tau])[0]
    print(f"\nin-sample (optimistic) at {tau}: TP {Si[1]} FP {Si[2]} FN {Si[3]} P {Si[4]:.4f} R {Si[5]:.4f} F1 {Si[6]:.4f}")

    print("\nlearned weights (log-odds), full dev fit:")
    for f, wv in zip([FEATURES[c] for c in FIT] + ["BIAS"], w_all):
        print(f"  {f:22s} {wv:+8.3f}")
    for f, wv in FIXED_PRIORS.items():
        print(f"  {f:22s} {wv:+8.3f}  (fixed prior, not fitted)")

    Path(args.sweep_csv).parent.mkdir(exist_ok=True)
    with open(args.sweep_csv, "w", encoding="utf-8", newline="") as f:
        f.write("threshold,tp,fp,fn,precision,recall,f1\n")
        for s in S:
            f.write(f"{s[0]:.2f},{s[1]},{s[2]},{s[3]},{s[4]:.4f},{s[5]:.4f},{s[6]:.4f}\n")
    if args.write:
        lines = ['"""Fitted constants for reconciler.scoring. Generated by tools/fit_scoring.py; do not edit by hand."""',
                 f"FEATURE_ORDER = {tuple(FEATURES[c] for c in FIT)!r}", "WEIGHTS = {"]
        lines += [f"    {FEATURES[c]!r}: {wv:.6f}," for c, wv in zip(FIT, w_all)]
        lines += ["}", f"BIAS = {w_all[-1]:.6f}", f"THRESHOLD = {tau}", f"L2 = {args.l2}", ""]
        (ROOT / "reconciler/weights.py").write_text("\n".join(lines), encoding="utf-8")
        print("\nwrote reconciler/weights.py")


if __name__ == "__main__":
    main()

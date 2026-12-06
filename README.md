# Solvendo Internship 2026 - Problem Submission

This repository contains the submission for two independent problems. The original task PDFs are kept in `prompt_history/`, and each solution is stored in its own problem folder.

## Problem A - The Reconciler

The task is to reconcile two 50,000-row company registers and identify records that represent the same entity. The solution normalizes names and other fields, generates candidate pairs, scores likely matches, and writes a CSV containing `A record ID, B record ID` pairs.

- `problem_a/` - Submitted implementation and supporting material
- `problem_a/reconciler/` - Standard-library-only runtime used to perform matching
- `problem_a/run.sh` - Entry point for running the reconciler
- `problem_a/matches.csv` - Generated match output
- `problem_a/claims.json` - Claimed precision, recall, F1, and measurement notes
- `problem_a/results/` - Evaluation, measurement, and output logs
- `problem_a/tools/` - Offline fitting, evaluation, audit, and profiling utilities
- `problem_a/tests/` - Unit tests
- `problem_a/SETUP.md` - Setup and execution instructions
- `problem_a/README.md` - Detailed method and measured results

Only `problem_a/reconciler/` is used by the runtime entry point. Register labels and test keys are not used by the submitted run.

## Problem B - Claim Verification

The task is to evaluate 30 international-law and treaty claims and classify each as `supported`, `contradicted`, or `unverifiable`. Each answer includes a confidence level, a primary source, and a brief reason.

- `problem_b/claims.json` - The 30 claims to evaluate
- `problem_b/batch1_answers.json`, `problem_b/batch2_answers.json`, `problem_b/batch3_answers.json` - Answer batches
- `problem_b/answers.json` - Final merged answer file
- `problem_b/claims_check.json` - Claimed aggregate metrics
- `problem_b/merge.py` - Merges answer batches by `claim_id`
- `problem_b/check_format.py` - Validates the final answer format

The merge script makes the last entry for each `claim_id` win, sorts entries by ID, and writes `answers.json`.

## Original Prompts

`prompt_history/problem_a.pdf` and `prompt_history/problem_b.pdf` preserve the original problem statements.

## Validate the Submissions

Problem B format:

```bash
cd problem_b
python3 check_format.py answers.json claims.json
```

Problem A format and unit tests:

```bash
cd problem_a
python3 check_format.py matches.csv
python3 -B -m unittest discover -s tests
```

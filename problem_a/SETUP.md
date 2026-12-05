# SETUP — Problem A (The Reconciler)

**Requirements:** Python 3.8 or newer and a POSIX shell (`sh`). Nothing else: no third-party
packages, no network, one process, one core. Developed and run on Python 3.12.3 (Linux);
other Python versions have only been syntax-checked, not run.

## Run

```
./run.sh register_a.csv register_b.csv matches.csv
```

If the executable bit was lost when unzipping: `chmod +x run.sh` (or `sh run.sh ...`).
To pick a specific interpreter: `PYTHON=python3.11 ./run.sh ...`.
Without a POSIX shell (plain Windows) run the module directly from this folder:

```
set PYTHONPATH=.
python -B -m reconciler.main register_a.csv register_b.csv matches.csv
```

`run.sh` only executes the package in `reconciler/`. It never reads any label or key file.
Output: `matches.csv`, two columns `a_record_id,b_record_id`, no header, UTF-8, LF line endings.

## Check

```
python3 check_format.py matches.csv                       # the supplied format checker
python3 -B -m unittest discover -s tests                  # unit tests (no data files needed)
python3 tools/check_runtime_purity.py                     # runtime is stdlib-only, never names the key
```

## Layout

* `reconciler/` — the submitted runtime (standard library only): `normalize.py`, `records.py`,
  `candidates.py`, `scoring.py`, `weights.py` (fitted constants), `decide.py`, `pipeline.py`, `main.py`.
* `tools/` — offline fitting / evaluation / measurement. Not used by `run.sh`. They need the
  registers and the labelled sample placed in `data/` (see `data/README.txt`).
* `tests/`, `results/` (saved outputs of the offline tools), `README.md` (method and results).

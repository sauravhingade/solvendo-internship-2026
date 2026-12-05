#!/usr/bin/env python3
"""OFFLINE: run the full pipeline in-process and list every file it opens (PEP 578 audit hook).
Fails if anything that looks like a label file is opened. Standard library only."""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
opened = []
def hook(event, args):
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        opened.append(os.fsdecode(args[0]))
sys.addaudithook(hook)
from reconciler.main import run
a, b = sys.argv[1], sys.argv[2]
out = os.path.join(tempfile.mkdtemp(), "m.csv")
run(a, b, out)
std = (sys.base_prefix, sys.prefix)
mine = sorted({p for p in opened if not p.startswith(std) and not p.endswith((".pyc", ".so")) and "__pycache__" not in p})
print("files opened by the full run (excluding the interpreter's own library files):")
for p in mine: print("  ", p)
bad = [p for p in opened if "sample_key" in p or "key" == Path(p).stem.lower()]
print("label-file opens:", bad or "none")
sys.exit(1 if bad else 0)

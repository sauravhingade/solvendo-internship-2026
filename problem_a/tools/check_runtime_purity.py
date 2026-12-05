#!/usr/bin/env python3
"""Offline guard: the submitted runtime (reconciler/) must be stdlib-only and must
never mention or open the label file. Fails with exit code 1 otherwise."""
import ast, sys
from pathlib import Path
root = Path(__file__).resolve().parent.parent / "reconciler"
bad = []
for f in sorted(root.glob("*.py")):
    src = f.read_text()
    for node in ast.walk(ast.parse(src)):
        mods = []
        if isinstance(node, ast.Import): mods = [n.name.split(".")[0] for n in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0: mods = [node.module.split(".")[0]]
        for m in mods:
            if m not in sys.stdlib_module_names: bad.append(f"{f.name}: non-stdlib import {m!r}")
            if m in ("tools", "tests"): bad.append(f"{f.name}: runtime imports {m}")
    for word in ("sample_key", "is_dev", "holdout"):
        if word in src: bad.append(f"{f.name}: mentions {word!r}")
print("\n".join(bad) or f"OK: {len(list(root.glob('*.py')))} runtime modules, stdlib-only, no label/split references")
sys.exit(1 if bad else 0)

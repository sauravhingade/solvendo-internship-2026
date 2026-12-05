"""Fixed dev/holdout split by A record id. OFFLINE TOOL: not part of the runtime.

Deterministic and seed-free: the split depends only on the A id string, so it
is identical on every machine and every run.
"""
import hashlib


def is_dev(a_id: str) -> bool:
    return hashlib.sha256(a_id.encode("ascii")).digest()[0] % 2 == 0

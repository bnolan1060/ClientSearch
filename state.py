"""Tracks which docket IDs have already been surfaced, so daily runs only
report genuinely new cases. Must only be updated after a run completes
successfully — main.py enforces that ordering, not this module.
"""
import json
import os
from pathlib import Path

DEFAULT_STATE_PATH = Path("data/seen_dockets.json")


def load_seen_dockets(path=DEFAULT_STATE_PATH):
    path = Path(path)
    if not path.exists():
        return set()
    with open(path) as f:
        return set(json.load(f))


def save_seen_dockets(docket_ids, path=DEFAULT_STATE_PATH):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with open(tmp_path, "w") as f:
        json.dump(sorted(docket_ids), f, indent=2)
    os.replace(tmp_path, path)  # atomic — avoids a half-written state file

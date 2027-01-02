"""One-time presentation receipt, independent of account tokens and setup recovery."""
import json
import os
from pathlib import Path

NAME = 'welcome.json'


def pending(folder):
    folder = Path(folder)
    receipt = folder / NAME
    if receipt.exists():
        try:return json.loads(receipt.read_text()).get('state') == 'pending'
        except (ValueError, OSError):return False  # never reset an existing person's choice
    try:
        if json.loads((folder / 'status.json').read_text()).get('status') == 'COMPLETE':
            return False  # an already configured build 885 profile is an upgrade
    except (ValueError, OSError):pass
    record(folder, 'pending')  # survives initialization becoming COMPLETE before presentation
    return True


def record(folder, state):
    if state not in ('pending', 'shown', 'deferred', 'complete'):
        raise ValueError('Unknown welcome state')
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / NAME
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps({'version': 1, 'state': state}) + '\n')
    os.replace(temp, path)

"""Audit of every Reimagined page in a built Windows skin for d-pad / keyboard use (version 1.1 last item).

    python scripts/audit_pc_dpad.py <skin folder>      # e.g. ...\\addons\\skin.arctic.fuse.3 of an unpacked beta
    python scripts/audit_pc_dpad.py <skin folder> --json out.json

For each window file in <skin>/1080i that the app made (not Fuse's own pages, not files that rely on <include>):
  unreachable  controls the arrow keys cannot reach from the window's start (same rules as test_pc_dpad_reach)
  no_back      no focusable Back / Close: id 9001, or a button that closes the window (Close, Action(Back), PreviousMenu, a Done / Cancel / Close label)
  no_focus     nothing focusable at all
  strand       the Back / Close control exists but a control cannot get to it by arrow keys
Pages that pass print as ok. Mirrors Kodi: no explicit onup / ondown / onleft / onright means the arrow does not move, inside a grouplist the children chain in order.
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_pc_dpad_reach as model

CLOSERS = ('close', 'action(back)', 'previousmenu', 'action(previousmenu)', 'dialog.close', 'activatewindow(home)', 'noop')
CLOSE_WORDS = ('back', 'close', 'done', 'cancel', 'not now', 'later', 'no thanks', 'dismiss', 'ok', 'got it')


def ours(text):
    head = text[:600]
    return 'Kodi-iOS' in head or 'Kodi iOS' in head or 'Kodi-Windows' in head or '<window' in head and 'kodi.ios' in text[:4000]


def closers(root, ids):
    found = []
    for node in root.iter('control'):
        ident = node.get('id')
        if ident not in ids:
            continue
        if ident == '9001':
            found.append(ident)
            continue
        clicks = ' '.join((c.text or '').lower() for c in node.findall('onclick'))
        label = ' '.join((node.findtext(x) or '') for x in ('label',)).lower()
        if any(k in clicks for k in ('close', 'back', 'previousmenu')) or label.strip(' []b/').strip() in CLOSE_WORDS:
            found.append(ident)
    return found


def audit_file(path):
    text = Path(path).read_text(encoding='utf-8', errors='ignore')
    if '<window' not in text[:4000]:
        return None
    if re.search(r'<include[ >]', text):
        return {'status': 'skipped', 'why': 'uses <include>'}
    try:
        default, ids, edges = model.graph(text)
        root = ET.fromstring(text)
    except Exception as error:
        return {'status': 'error', 'why': type(error).__name__}
    if not ids:
        return {'status': 'no_focus'}
    start = default if default in ids else ids[0]
    seen = model.reach(start, edges)
    out = {'status': 'ok', 'controls': len(ids)}
    miss = [i for i in ids if i not in seen]
    if miss:
        out['status'] = 'unreachable'
        out['unreachable'] = len(miss)
    close = closers(root, ids)
    if not close:
        out['status'] = 'no_back' if out['status'] == 'ok' else out['status'] + '+no_back'
    else:
        stuck = [i for i in ids if not any(c in model.reach(i, edges) for c in close)]
        if stuck:
            out['strand'] = len(stuck)
            out['status'] = 'strand' if out['status'] == 'ok' else out['status'] + '+strand'
    return out


def main(argv):
    skin = Path(argv[1]) / '1080i'
    report = {}
    for name in sorted(os.listdir(skin)):
        if not name.endswith('.xml'):
            continue
        text = (skin / name).read_text(encoding='utf-8', errors='ignore')
        if not (name.startswith('IOS') or ours(text) or name in ('Home.xml', 'DialogConfirm.xml', 'DialogKeyboard.xml', 'DialogNumeric.xml')):
            continue
        result = audit_file(skin / name)
        if result:
            report[name] = result
    counts = {}
    for name, result in report.items():
        counts[result['status']] = counts.get(result['status'], 0) + 1
        print('%-34s %s' % (name, ', '.join('%s=%s' % kv for kv in result.items())))
    print('\n' + ', '.join('%s %d' % kv for kv in sorted(counts.items())))
    if '--json' in argv:
        Path(argv[argv.index('--json') + 1]).write_text(json.dumps(report, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv)

"""Make the checked data that goes with a build (repair part 9) from a CLEAN test copy, after its Check all.

    python scripts/make_provider_starter.py <the test copy's userdata folder> [--with-links]

Never from the installed app: its history also holds what the owner searched for. --with-links ships a list of link digests and needs the owner's yes.
The file is written to migration/bundled-bootstrap/provider-starter.json and refused when it holds anything that is not allowed."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import provider_starter as starter  # noqa: E402

OUT = ROOT / 'migration/bundled-bootstrap' / starter.FILE


def installed(profile):
    """True for the installed app's own userdata."""
    parts = [p.lower() for p in Path(profile).resolve().parts]
    return any(a == 'programs' and b == 'kodi reimagined' for a, b in zip(parts, parts[1:])) or (len(parts) > 1 and parts[-2:] == ['kodi', 'userdata'])


def make(profile, with_links=False, out=OUT):
    if installed(profile):
        raise SystemExit('That is an installed app. Use a clean test copy.')
    data = starter.build(str(profile), with_links)
    found = starter.problems(data)
    if found:
        raise SystemExit('Refused:\n' + '\n'.join(found))
    total = sum(len(v) for v in data['checks'].values())
    if not total:
        raise SystemExit('No checks in that folder.')
    Path(out).write_text(json.dumps(data, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return total, len(data.get('links', {}))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('userdata', type=Path)
    parser.add_argument('--with-links', action='store_true')
    args = parser.parse_args(argv)
    print('%d results and %d links written' % make(args.userdata, args.with_links))


if __name__ == '__main__':
    main()

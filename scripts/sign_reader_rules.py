"""Sign a reader rules file for release (repair part 5). The key stays outside every repository; this script reads it through openssl and stores nothing.

    python scripts/sign_reader_rules.py rules.json --key C:/outside/reader-rules.pem [--pages folder-with-saved-pages]

Refuses to sign a file the app would refuse, and any pattern that does not finish in SECONDS on the saved pages and on made-up text in a separate process: a slow
pattern freezes all of Python in Kodi, and timing it inside the app cannot help."""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'migration/bundled-bootstrap/resources/lib'
sys.path.insert(0, str(LIB))
import reader_rules  # noqa: E402

SECONDS = 5
NASTY = tuple(unit * (20000 // len(unit)) for unit in ('a', ' ', '1', '<', 'a ', '<a ', '<tr>', '<li ', 'href="', 'class="gm" ', '</span> ', '/event/1/', '&#x3D;'))
_TRY = ('import re,sys,json; job=json.load(sys.stdin)\n'
        'p=re.compile(job["pattern"], re.S)\n'
        'for text in job["texts"]: p.findall(text)\n')


def starts(pattern):
    """The pattern's own literal start, then a long run of one thing, then something that does not fit: what freezes a careless pattern."""
    import sre_parse
    literal = ''
    for op, value in reader_rules._flat(sre_parse.parse(pattern)):
        if str(op) != 'LITERAL':
            break
        literal += chr(value)
    return tuple(literal + unit * 2000 + '\x01' for unit in ('a', '1', ' ', '"'))


def quick(pattern, texts, seconds=SECONDS):
    """True when the pattern is done with every text in time."""
    try:
        done = subprocess.run([sys.executable, '-I', '-c', _TRY], input=json.dumps({'pattern': pattern, 'texts': list(texts)}), text=True, timeout=seconds,
                              capture_output=True)
    except subprocess.TimeoutExpired:
        return False
    return done.returncode == 0


def refusals(data, pages=(), seconds=SECONDS):
    """Why this file must not be signed; [] when it may."""
    if len(data) > reader_rules.MAX_BYTES:
        return ['larger than %d bytes' % reader_rules.MAX_BYTES]
    try:
        _version, readers = reader_rules.parse(data)
    except (ValueError, UnicodeError) as error:
        return ['not a rules file: %s' % error]
    known, out = reader_rules.defaults(), []
    texts = NASTY + tuple(pages)
    for reader, entry in readers.items():
        if not reader_rules.entry_ok(reader, entry, known):
            out.append('%s: the app would refuse this entry' % reader)
            continue
        for name, value in entry.items():
            if reader_rules.kind_of(name) == 'pattern' and value != known[reader][name] and not quick(value, texts + starts(value), seconds):
                out.append('%s: %s is too slow' % (reader, name))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('rules', type=Path)
    parser.add_argument('--key', type=Path, required=True)
    parser.add_argument('--pages', type=Path)
    args = parser.parse_args(argv)
    if ROOT in args.key.resolve().parents:
        sys.exit('The key must not be inside the repository.')
    data = args.rules.read_bytes()
    pages = [p.read_text(encoding='utf-8', errors='replace') for p in sorted(args.pages.iterdir())] if args.pages else []
    problems = refusals(data, pages)
    if problems:
        sys.exit('Not signed:\n' + '\n'.join(problems))
    openssl = shutil.which('openssl')
    if not openssl:
        sys.exit('openssl was not found.')
    out = str(args.rules) + '.sig'
    subprocess.run([openssl, 'dgst', '-sha256', '-sign', str(args.key), '-out', out, str(args.rules)], check=True)
    print('Signed: ' + os.path.basename(out))


if __name__ == '__main__':
    main()

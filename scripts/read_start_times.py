"""Start times from a Windows test copy's kodi.log, for the speed table (vault: Version 1.5/Test list and speeds 1.5.md).

  python scripts/read_start_times.py C:/.../live15/portable_data/kodi.log [more logs]

Only lines that public 1.4 writes too are read, so both are measured the same way. A tap is Kodi's own line for the Select key (debug logging on);
without it the play is counted from the moment the add-on began, and the row says so. No title and no address is printed.

  card     tap -> the quality card filled (debrid: the ranked rows; hosted: the first file that opens)
  picture  quality tapped -> picture (no tap: the whole time, tap -> picture)
  waited   card + picture: the time without the person's choosing"""
import datetime
import re
import sys

LINE = re.compile(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+) .*?<[^>]*>: (.*)$')
PICTURE = re.compile(r'CRenderer\w*::Configure')
TAP_WINDOW = 60.0       # a Select longer before the add-on began belongs to something else


def seconds(text):
    return datetime.datetime.strptime(text, '%Y-%m-%d %H:%M:%S.%f').timestamp()


def read(lines):
    """-> (plays, home): one dict per play, and the seconds from Kodi's start to Home (None when the log does not say)."""
    plays, play, tapped, started, home = [], None, None, None, None
    for raw in lines:
        found = LINE.match(raw.rstrip('\r\n'))
        if not found:
            continue
        at, text = seconds(found.group(1)), found.group(2)
        if started is None and text.startswith('Starting Kodi'):
            started = at
        if started is not None and home is None and 'Home.xml' in text and ('Window Init' in text or 'Loading skin file' in text):
            home = at - started
        if ('HandleKey:' in text and 'action is Select' in text) or ('JSONRPC: Incoming request' in text and '"Input.Select"' in text):
            tapped = at
        if 'Kodi iOS trace open' in text and ' begin |' in text:
            known = tapped is not None and 0 <= at - tapped <= TAP_WINDOW
            play = {'begin': at, 'tap': tapped if known else at, 'tap_known': known, 'kind': '?', 'quality': '', 'result': ''}
            plays.append(play)
            tapped = None
            continue
        if play is None:
            continue
        if 'own: find total=' in text:
            play.setdefault('found', at)
        elif 'own: check services=' in text:
            play.setdefault('cache', at)
        elif 'own: rank top=' in text:
            play.setdefault('ready', at)
        elif 'own: hosted: found a playable file' in text:
            play.setdefault('ready', at)
            play['kind'] = 'hosted'
        elif 'own: quality sheet answer=' in text:
            play['pick'] = at
            tapped = None
        elif 'own: free route: hosted files' in text or 'own: hosted: playing' in text:
            play['kind'] = 'hosted'
        elif 'own: route=' in text and 'debrid=' in text and play['kind'] == '?':
            play['kind'] = 'debrid'
        elif 'own: play result=' in text:
            play['result'] = text.split('play result=', 1)[1].split()[0]
            quality = re.search(r'quality=(\S+)', text)
            play['quality'] = quality.group(1) if quality else play['quality']
        elif PICTURE.search(text):
            play.setdefault('picture', at)
    return plays, home


def times(play):
    """-> (card, picture, waited) in seconds, None where the log has no such moment."""
    tap, ready, pick, picture = play['tap'], play.get('ready'), play.get('pick'), play.get('picture')
    card = ready - tap if ready else None
    if pick and ready:      # waited: all of it except the time between the filled card and the tap on a quality
        last = picture - pick if picture else None
        waited = picture - tap - max(0.0, pick - ready) if picture else None
        return card, last, waited
    whole = picture - tap if picture else None
    return card, whole, whole


def middle(values):
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    half = len(values) // 2
    return values[half] if len(values) % 2 else (values[half - 1] + values[half]) / 2.0


def shown(value):
    return '-' if value is None else '%.1f s' % value


def report(path, lines):
    plays, home = read(lines)
    out = ['%s: %d play(s)%s' % (path, len(plays), '' if home is None else ', start to Home %.1f s' % home),
           '| # | way | quality | card | picture | waited | result |', '|---|---|---|---|---|---|---|']
    by_kind = {}
    for number, play in enumerate(plays, 1):
        card, picture, waited = times(play)
        note = play['result'] or ('play' if play.get('picture') else 'no picture')
        if not play['tap_known']:
            note += ' (from the add-on\'s start)'
        out.append('| %d | %s | %s | %s | %s | %s | %s |' % (number, play['kind'], play['quality'] or '-', shown(card), shown(picture), shown(waited), note))
        if play.get('picture'):
            by_kind.setdefault(play['kind'], []).append((card, picture, waited))
    for kind in sorted(by_kind):
        rows = by_kind[kind]
        out.append('middle of %d %s: card %s, picture %s, waited %s' % ((len(rows), kind) + tuple(shown(middle([row[i] for row in rows])) for i in range(3))))
    return '\n'.join(out)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    for path in argv[1:]:
        with open(path, encoding='utf-8', errors='replace') as handle:
            print(report(path, handle))
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))

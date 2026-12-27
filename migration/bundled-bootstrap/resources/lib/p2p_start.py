"""Windows: the words of the card while a P2P stream starts (board 40 Design/Boards/v1.2/p2p-loader-02 choice A, approved by Sir 2026-12-26: "yes i like A"): one card from start
to picture, every part in its place. The headline is the title's name and never changes; three boxes, always Peers, Speed and Loaded; one sentence under them.
view() turns what peer_card.Card knows into the Window(home) values IOSTorrent.* that windows/ui/peercard.py draws. An empty value is a grey dash: nothing nobody measured is shown,
and a box keeps its last measured number while the same step goes on. Steps: 1 VPN, 2 Finding peers, 3 Loading."""
import re

import peer_card as pc
from reimagined_words import t

# The Designer's limits, not measured:
SLOW_LEFT = 30          # seconds still to go: more than this is "Slower than usual."
SLOW_AFTER = 20         # seconds of loading without a picture: the same
QUIET = 5               # seconds without any data: "Nothing is arriving."
STEADY = 10             # the time left is worked out from the speed over this many seconds, not from one moment's

BOXES = ('Peers', 'Speed', 'Loaded')
KEYS = ['View', 'Msg', 'Link', 'Tiles', 'Start.Bar', 'Start.Pct']
YEAR = re.compile(r' \((\d{4})\)$')


def said(*sentences):
    return ' '.join(x + '.' if not x.endswith('.') else x for x in sentences if x)


def _of(have, known):
    """'18 of 192'; '18' when nobody said how many there are; '' when nobody counted."""
    return '' if have is None else t('%d of %d') % (have, known) if known and known >= have else str(have)


def _face(s, step, sub, msg, values=('', '', ''), pct=None, left='', link=False, view='load'):
    """One card: the same keys on every screen. `values`: Peers, Speed, Loaded, '' where not measured."""
    out = dict.fromkeys(KEYS + ['Head', 'Sub', 'Step', 'Bar.Left', 'Bar.Right'] + ['Tile.%d.%s' % (n, k) for n in (1, 2, 3) for k in ('Label', 'Value')], '')
    # A box does not go back to the dash while its step goes on; Loaded and the bar belong to one version, so they start again with the next.
    version = (step, s.get('number'), s.get('hash') if s.get('number') else None)
    kept = s.get('kept') or {}
    if kept.get('step') != step or view == 'failed':
        kept = {}
    if kept.get('version') != version:
        kept = {k: v for k, v in kept.items() if k in ('Peers', 'Speed')}
    values = [new or kept.get(name, '') for name, new in zip(BOXES, values)]
    if pct is None:
        pct = kept.get('pct')
    s['kept'] = dict(zip(BOXES, values), step=step, version=version, pct=pct)
    title = str(s.get('kicker') or '')
    out.update(View=view, Step=str(step), Head=YEAR.sub('', title), Sub=sub, Msg=msg, Link='1' if link else '', Tiles='3')
    for n, (name, value) in enumerate(zip(BOXES, values), 1):
        out['Tile.%d.Label' % n], out['Tile.%d.Value' % n] = t(name), value
    if pct is not None:
        out.update({'Start.Bar': '1', 'Start.Pct': str(pct), 'Bar.Left': '%d%%' % pct, 'Bar.Right': left})
    return out


def _steady(s, now, numbers):
    """-> (the real percent, the percent for the bar, seconds left) of the version in front. The bar never goes back: when it turns out that more is needed than was known
    (the end of the file), it goes on from where it is over what is left. The time is worked out from the speed of the last STEADY seconds, in steps of 5 from 10 s up
    (Sir, 2026-12-26: the bar jumped down and the time jumped about)."""
    pct, speed = pc.start_pct(numbers), numbers.get('speed')
    version = (s.get('number'), s.get('hash'))
    state = s.get('steady')
    if not state or state['version'] != version:
        state = s['steady'] = {'version': version, 'real': 0, 'base': (0, 0), 'bar': 0, 'speeds': []}
    state['speeds'] = [(at, v) for at, v in state['speeds'] if now - at < STEADY] + ([(now, speed)] if speed is not None else [])
    shown = None
    if pct is not None:
        if pct < state['real']:
            state['base'] = (state['bar'], pct)
        from_bar, from_real = state['base']
        shown = 100 if pct >= 100 else max(state['bar'], from_bar + (100 - from_bar) * max(0, pct - from_real) // (100 - from_real))
        state.update(real=pct, bar=shown)
    average = sum(v for _at, v in state['speeds']) / len(state['speeds']) if state['speeds'] and speed is not None else None
    left = pc.start_left(dict(numbers, speed=average))
    if left is not None and left >= 10:
        left = 5 * int(-(-left // 5))
    return pct, shown, left


def view(s, now):
    """s: peer_card.Card.s. now: the same clock as s['load_at'] (loading began) and s['moved_at'] (the last data of the version in front)."""
    year = YEAR.search(str(s.get('kicker') or ''))
    before = pc.joined(s.get('tag') or (year and year.group(1)))
    if s.get('mode') == 'failed':
        codes = list((s.get('ended') or {}).values())
        nobody = bool(codes) and all(c in ('nopeers', 'silent') for c in codes)
        msg = said(t('Nobody can send it right now') if nobody else t('No version started'), t('%d versions checked') % len(codes) if len(codes) > 1 else '')
        peers = _of(0, s.get('reachable')) if nobody and s.get('reachable') is not None else ''
        return _face(s, 3, before, msg, (peers, '', ''), link=True, view='failed')
    if s.get('phase') == 'vpn':
        return _face(s, 1, before, t('Nothing is loaded until the VPN is on.'), view='vpn')
    racing, number = s.get('racing'), s.get('number')
    if not number and not racing:
        reachable = s.get('reachable')
        return _face(s, 2, before, t('Checking who can send each version.'), ('' if reachable is None else str(reachable), '', ''), view='count')
    late = now - s['load_at'] if s.get('load_at') is not None else 0
    if not number:      # versions loading side by side: no honest percent yet
        msg = said(t('Trying %d versions') % racing, t('The first one ready starts.')) if racing > 1 else t('Loading the opening.')
        slow = late > SLOW_AFTER
        return _face(s, 3, before, said(t('Slower than usual')) if slow else msg, (_of(s.get('people'), s.get('reachable')), pc.speed_text({'speed': s.get('race_speed')}), ''), link=slow)
    numbers = s.get('numbers') or {}
    pct, shown, left = _steady(s, now, numbers)
    whole = pct is not None and numbers['loaded'] >= numbers['need']
    quiet = not whole and s.get('moved_at') is not None and now - s['moved_at'] >= QUIET
    slow = not whole and (late > SLOW_AFTER or (left or 0) > SLOW_LEFT)
    if quiet:
        msg = said(t('Nothing is arriving'))
    elif whole:
        msg = said(t('Starting the picture'))
    elif numbers.get('late'):
        msg = t('One more part, from the end of the file')
    else:
        msg = said(t('Slower than usual')) if slow else t('Loading the opening.')
    speed = pc.speed_text({'speed': 0}) if quiet else pc.speed_text(numbers)
    return _face(s, 3, pc.joined(before, s.get('label')), msg, (pc.people_text(numbers), speed, pc.start_text(numbers)),
                 pct=shown, left='' if quiet or whole else pc.left_text(left), link=quiet or slow)

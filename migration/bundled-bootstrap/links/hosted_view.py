"""What the Free hosted files pages (board v1.2/settings-35-hosted-sources-mockups.html) say: the list of 14, Sootio's page and one source's page. No Kodi here: the
page (hosted_page.py) paints what these answer. `data` is hosted_backend.get_state()'s dictionary: rows, counts, sootio_address."""
import time
from urllib.parse import urlsplit

import device_words
from reimagined_words import t

SOOTIO = 'sootio'
KEYS = ('hs.title', 'hs.head', 'hs.tone', 'hs.lines', 'hs.caption', 'hs.button', 'hs.button.k',
        'hs.shape', 'hs.name', 'hs.kind', 'hs.word', 'hs.icon', 'hs.on', 'hs.dim', 'hs.busy', 'hs.c1', 'hs.c1.title', 'hs.c1.text', 'hs.c1.tone', 'hs.c1.icon', 'hs.c1.tall', 'hs.c1.bar',
        'hs.c2', 'hs.c2.title', 'hs.c2.text', 'hs.c2.tone', 'hs.c2.icon', 'hs.c2.tall', 'hs.c3', 'hs.c3.title', 'hs.c3.text', 'hs.c3.tone', 'hs.c3.icon', 'hs.c3.tall')

# state -> (the word at the right, the tile's colour, the icon, the left card's colour)
STATES = {'working': ('Working', 'g', 'shield', 'green'), 'nostream': ('No stream', 'a', 'alert', 'amber'), 'blocked': ('Blocked', 'a', 'alert', 'amber'),
          'look': ('Needs a look', 'a', 'alert', 'amber'), 'resting': ('Resting', 'gy', 'clock', 'grey'), 'notchecked': ('Not checked', 'gy', 'minus', 'grey'),
          'off': ('Off', 'gy', 'power', 'grey'), 'checking': ('Checking', 'bl', 'spin', 'blue')}
LOOK = ('timeout', 'no-answer', 'unsupported', 'account-required')


def state_of(row):
    """One of STATES, from the backend's reason code."""
    code = row.get('reason_code') or 'not-checked'
    if not row.get('effective_enabled', True) or code == 'off':
        return 'off'
    if row.get('rest_seconds') or code == 'resting':
        return 'resting'
    if code == 'checking':
        return 'checking'
    if code == 'not-checked':
        return 'notchecked'
    if code == 'working':
        return 'working'
    if code == 'file-host-refused':
        return 'blocked'
    return 'look' if code in LOOK else 'nostream'


def time_left(seconds):
    """'14 min', or '3 h' for a long wait (a rest can last a day)."""
    minutes = max(1, int((seconds + 59) // 60))
    return t('%d h') % ((minutes + 59) // 60) if minutes >= 90 else t('%d min') % minutes


def asks_again(seconds):
    """The resting page's card title."""
    minutes = max(1, int((seconds + 59) // 60))
    if minutes >= 90:
        return t('Asks again in %d hours') % ((minutes + 59) // 60)
    return t('Asks again in 1 minute') if minutes == 1 else t('Asks again in %d minutes') % minutes


def rest_words(row):
    """'Used up for today, back at 16:01' for a site whose day is spent, 'Resting until 14:20' for any other rest (Sir, 2026-12-31), in the device's own way of writing a time."""
    import ends_at
    at = ends_at.device_clock(row.get('rest_until') or 0)
    return t('Used up for today, back at %s') % at if row.get('used_up') else t('Resting until %s') % at


USED_UP = 'All its visitors together have used up its day, so Kodi leaves it alone until then. Nothing is wrong on your side. Other free sources are tried meanwhile.'


def files_words(count):
    return t('1 file found') if count == 1 else t('%d files found') % count


def site_host(address):
    return urlsplit(address).netloc or address


def detail_of(row, state):
    """The second half of a row's small line."""
    last = row.get('last_check') or {}
    if state == 'working':
        said = files_words(int(last.get('files_found') or 1))
        first = last.get('seconds_to_first_file') or 0
        return '%s \u00b7 %.1f s' % (said, first) if first else said
    if state == 'off':
        return t('turned off') if not row.get('own_enabled', True) else t('Sootio is off')
    if state == 'resting':
        return rest_words(row)
    if state == 'blocked':
        return t('the file host refused the file')
    if state == 'nostream':
        return t('nothing for the test title')
    if state == 'notchecked':
        return t('not checked yet')
    if state == 'checking':
        return t('checking')
    return {'timeout': t('did not answer in time'), 'no-answer': t('no answer'), 'unsupported': t('answer could not be read'),
            'account-required': t('asks for a sign-in')}.get(row.get('reason_code'), t('no answer'))


def row_line(row, data):
    state = state_of(row)
    kind = t(row['kind'])
    if row['key'] == SOOTIO and state in ('working', 'notchecked'):
        return '%s \u00b7 %s \u00b7 %s' % (kind, t('address %s') % site_host(data.get('sootio_address', '')), t('asks %d sites') % data['counts']['sources'])
    return '%s \u00b7 %s' % (kind, detail_of(row, state))


def item(name, sub, state='', icon='', tone='', kind='row', switch='', dim=False, action=''):
    word = STATES[state][0] if state else ''
    return {'label': name, 'label2': sub, 'word': t(word) if word else '', 'state': state, 'icon': icon or (STATES[state][2] if state else ''),
            'tone': tone or (STATES[state][1] if state else 'gy'), 'kind': kind, 'sw': switch, 'dim': '1' if dim else '', 'action': action}


def blank():
    return dict.fromkeys(KEYS, '')


def list_view(data, running):
    """-> (window properties, the list's rows)."""
    out, counts, rows = blank(), data['counts'], data['rows']
    out['hs.title'] = t('Free hosted files')
    out['hs.tone'] = 'green'
    out['hs.head'] = t('%d of %d working') % (counts['working'], len(rows))
    out['hs.lines'] = '%s[CR]%s' % (t('%d sources \u00b7 Sootio asks ten of them') % counts['sources'],
                                    t('%d need a look \u00b7 %d not checked \u00b7 %d off') % (counts['need_a_look'], counts['not_checked'], counts['off']))
    out['hs.caption'] = t('%d PROVIDERS \u00b7 SCROLL FOR MORE') % len(rows)
    out['hs.button'], out['hs.button.k'] = (t('Stop'), 'stop') if running else (t('Check all'), 'white')
    items = []
    for row in rows:
        state = state_of(row)
        items.append(item(row['name'], row_line(row, data), state, action='open:' + row['key']))
    return out, items


def row_of(data, key):
    return next(r for r in data['rows'] if r['key'] == key)


def via_sootio(row):
    return row.get('kind') == 'Via Sootio'


def test_of(last):
    return t('a TV episode: %s' if last.get('test_type') == 'episode' else 'a film: %s') % last.get('title', '')


def last_check_line(row, state, ago, now, limit):
    """'Today, 4:12 PM \u00b7 a film: X \u00b7 1 file found \u00b7 first in 2.4 s', or '' when it was never checked."""
    last = row.get('last_check') or {}
    if not last.get('checked_at'):
        return ''
    parts = [ago(last['checked_at'], now)]
    if last.get('title'):
        parts.append(test_of(last))
    record = row.get('record') or {}
    if record.get('state') == 'working' and last.get('files_found'):
        parts.append(files_words(int(last['files_found'])))
        if last.get('seconds_to_first_file'):
            parts.append(t('first in %.1f s') % last['seconds_to_first_file'])
    elif state == 'blocked':
        parts.append(t('file refused'))
    elif row.get('reason_code') in ('timeout', 'no-answer'):
        parts.append(t('no answer in %d s') % limit)
    elif state == 'resting':
        parts.append(t('the file host said wait'))
    else:
        parts.append(t('no file'))
    return ' \u00b7 '.join(parts)


def problem_card(row, state):
    """The card about what is wrong or going on -> (title, text, 'card-tile' colours, icon, height class), or None. The card is plain (cd), blue (bx), amber (am) or
    green (gr); the icon's tile g, a, gy or bl, as the board pairs them. The states the board does not draw use the words the Providers
    pages already have."""
    name = row['name']
    if state == 'off':
        if not row.get('own_enabled', True):
            return t('Off'), t('It is off, so it is not asked.'), 'bx-gy', 'power', ''
        return (t('Sootio is off'), t('%s is asked through Sootio, so it is not asked now either. Its own switch is kept. Turn Sootio on to use it again.') % name,
                'bx-gy', 'power', 'tall')
    if state == 'checking':
        return t('Checking'), t('Asking for up to three titles that suit the site. Press Stop to end it.'), 'bx-bl', 'spin', 'tall'
    if state == 'blocked':
        return (t('The file host refused'), t(device_words.here('%s listed a file, but the place that holds the file said no. This often passes, or it is a limit on this PC. Try Check again later, or turn it off. Nothing is wrong on your side.')) % name,
                'am-a', 'alert', 'tall')
    if state == 'resting' and row.get('used_up'):
        return rest_words(row), t(USED_UP), 'bx-gy', 'clock', 'tall'
    if state == 'resting':
        return (rest_words(row), t('The place that holds %s\u2019s files asked Kodi to wait, so Kodi leaves it alone and tries again later. Nothing is wrong on your side. Other free sources are tried meanwhile.') % name,
                'bx-gy', 'clock', 'tall')
    if state == 'look' and row.get('reason_code') == 'timeout':
        return (t('Did not answer in time'), t('%s did not answer. It may be down for everyone. Try Check again, or turn it off so Kodi stops waiting for it.') % name,
                'am-a', 'alert', 'tall')
    if state == 'look':
        return t('What happened'), row.get('reason', ''), 'am-a', 'alert', ''
    if state == 'nostream':
        return t('What happened'), t('It answered, but had no file for the test title. It may be down or changed, or it may not carry it.'), 'am-a', 'alert', 'tall'
    if state == 'notchecked':
        return t('Not checked yet'), t('A check looks for up to three titles, stops at the first it finds, and reads one byte of the file. It also runs once after an update.'), 'bx-gy', 'minus', 'tall'
    return None


def _cards(out, cards):
    for n, card in enumerate(cards[:3], 1):
        title, text, tone, icon, tall = card
        out.update({'hs.c%d' % n: '1', 'hs.c%d.title' % n: title, 'hs.c%d.text' % n: text, 'hs.c%d.tone' % n: tone, 'hs.c%d.icon' % n: icon, 'hs.c%d.tall' % n: tall})


def _buttons(out, running):
    out['hs.button'], out['hs.button.k'] = (t('Stop'), 'stop') if running else (t('Check again'), 'white')


def _hero(out, row, state, data):
    out['hs.title'] = t('Providers')
    out['hs.name'] = row['name']
    out['hs.kind'] = '%s \u00b7 %s' % (t('Free hosted files'), t(row['kind']))
    out['hs.word'], out['hs.tone'] = t(STATES[state][0]), STATES[state][3]
    out['hs.on'] = 'on' if row.get('own_enabled', True) else 'off'


ASKED = 'Asked only when no debrid service is signed in and P2P is off. Usually does not work over a VPN.'


def sootio_view(data, running, ago, now, limit, note='', repairing=False, repaired=None):
    """Sootio's page. -> (properties, the scrolling list: the info card, the ten sites, the address, when it is asked, the last check).
    `repaired`: None, or (outcome, the address before) of the repair just finished."""
    out, row = blank(), row_of(data, SOOTIO)
    state = state_of(row)
    if repairing:
        state = 'checking'
    _hero(out, row, state, data)
    out['hs.shape'], out['hs.icon'] = 'sootio', 'swap'
    _buttons(out, running)
    address = site_host(data.get('sootio_address', ''))
    off = not row.get('own_enabled', True)
    sites = [r for r in data['rows'] if via_sootio(r)]
    kept = [(t('Address Kodi uses'), address, 'cd-bl', 'link', ''), (t('When it is asked'), t(ASKED), 'cd-gy', 'guard', 'tall')]
    if repairing:
        out['hs.shape'], out['hs.busy'] = 'repair', 'repair'
        _cards(out, [(t('Repairing'), t('Looking for Sootio\u2019s current address. Only addresses Kodi already knows are tried.'), 'bx-bl', 'spin', 'tall')] + kept)
        return out, []
    if repaired:
        outcome, before = repaired
        if outcome == 'not-trusted':
            out['hs.word'], out['hs.tone'] = t('Needs a look'), 'amber'
            kept[0] = (t('Address Kodi uses'), t('%s (unchanged)') % address, 'cd-bl', 'link', '')
            _cards(out, [(t('Kodi did not use the new address'), t('Sootio sent Kodi to an address Kodi does not know, so Kodi left it alone and changed nothing. It will wait before trying again.'), 'am-a', 'alert', 'tall')] + kept)
            out['hs.shape'] = 'repair'
            return out, []
        if outcome == 'repaired' and site_host(before) != address:
            _cards(out, [(t('Repaired'), t('Sootio had moved. Kodi checked that the new address really is Sootio and now uses %s. Check again to be sure it works.') % ('[B]%s[/B]' % address), 'gr-g', 'wrench', 'tall')] + kept)
            out['hs.shape'] = 'repair'
            return out, []
    if note:
        first = item(t('Nothing was sent'), note, icon='swap', tone='bl', kind='info')
    elif repaired and repaired[0] == 'repaired':      # it had not moved: the page as usual, but the top card says so (Home PC tester, 2026-12-30: the repair ended without a word)
        first = item(t('Nothing to repair'), t('Sootio has not moved, so its address stays as it is. If it finds nothing now, try again later.'), icon='wrench', tone='bl', kind='info')
    elif repaired:
        first = item(t('Repair failed'), t('Sootio did not answer the way it should. Nothing was changed. Try again later.'), icon='alert', tone='a', kind='info')
    elif off:
        first = item(t('Sootio is off'), t('It is off, so it is not asked. The ten sites below are not asked either. Their own switches are kept for when you turn Sootio on again.'),
                     icon='power', tone='gy', kind='info')
    else:
        first = item(t('One service, ten sites'), t('Sootio asks ten sites for files in one go. Turn Sootio off and none of the ten is asked. Their own switches are kept.'),
                     icon='swap', tone='bl', kind='info')
    items = [first]
    for site in sites:
        own = site.get('own_enabled', True)
        # with Sootio off each site still shows what its own check found and its own switch
        shown = state_of(dict(site, effective_enabled=own, reason_code=site['reason_code'] if site.get('effective_enabled') or not own else _checked_code(site)))
        line = detail_of(dict(site, own_enabled=own), shown)
        items.append(item(site['name'], line[:1].upper() + line[1:], shown, kind='site', switch='on' if own else 'off', dim=off, action='flip:' + site['key']))
    items.append(item(t('Address Kodi uses'), address, icon='link', tone='bl', kind='card'))
    items.append(item(t('When it is asked'), t(ASKED), icon='guard', tone='gy', kind='card'))
    said = last_check_line(row, state_of(row), ago, now, limit)
    if said:
        items.append(item(t('Last check'), said, icon='clock', tone='gy', kind='card'))
    out['hs.caption'] = t('THE TEN SITES IT ASKS \u00b7 SCROLL FOR MORE')
    return out, items


def _checked_code(row):
    """The reason its stored check gives, for a site whose own switch is on while Sootio is off (the backend then only says "off")."""
    record = row.get('record') or {}
    if not record.get('at'):
        return 'not-checked'
    if record.get('state') == 'working':
        return 'working'
    if record.get('state') == 'blocked' or record.get('verdict') in ('refuses', 'blocked'):
        return 'file-host-refused'
    if str(record.get('kind', '')).lower() in ('time-limit', 'timeout', 'no-answer'):
        return 'timeout'
    return 'no-test-title'


def source_view(data, key, running, ago, now, limit, note=''):
    """One source's page -> properties."""
    out, row = blank(), row_of(data, key)
    state = state_of(row)
    _hero(out, row, state, data)
    out['hs.shape'], out['hs.icon'] = 'source', STATES[state][2]
    _buttons(out, running)
    out['hs.busy'] = 'check' if state == 'checking' else ''
    sootio = row_of(data, SOOTIO)
    out['hs.dim'] = '1' if via_sootio(row) and not sootio.get('own_enabled', True) else ''
    if out['hs.dim'] and row.get('own_enabled', True):      # the board: the source keeps its own word and switch, the row dims and the page says why
        kept = state_of(dict(row, effective_enabled=True, reason_code=_checked_code(row)))
        out['hs.word'], out['hs.tone'], out['hs.icon'] = t(STATES[kept][0]), STATES[kept][3], STATES[kept][2]
    cards = []
    first = (t('Nothing was sent'), note, 'bx-bl', 'swap', 'tall') if note else problem_card(row, state)
    if first:
        cards.append(first)
    if state == 'resting':
        line = last_check_line(row, state, ago, now, limit) or t('the file host said wait')
        cards.append((asks_again(row.get('rest_seconds') or 0), line, 'cd-gy', 'clock', ''))
    if row.get('two_ways'):
        cards.append((t('Asked two ways'), t('By itself, and through Sootio. Usually does not work over a VPN.'), 'cd-bl', 'swap', ''))
    else:
        cards.append((t('Asked through Sootio'), t('Asked through Sootio, so it stops when Sootio is off. Usually does not work over a VPN.'), 'cd-bl', 'swap', ''))
    if state not in ('off', 'checking', 'resting'):
        said = last_check_line(row, state, ago, now, limit)
        if said:
            cards.append((t('Last check'), said, 'cd-gy', 'clock', ''))
    _cards(out, cards)
    return out

"""What the P2P page says in each state (board v1.2/settings-14-p2p-mockups.html, screens 1-5). Pure: facts in, window properties and buttons out, so it is tested without Kodi."""
import re
import time
import unicodedata

import vpn_check as vc
from reimagined_words import t, day_month

TITLE = 'P2P'
STARTING = 'starting'      # view(engine=): the engine is coming up (engine_want.py)
HIDDEN = '\u2022\u2022\u2022.\u2022\u2022\u2022.\u2022\u2022\u2022.\u2022\u2022'
ABOUT = (('Straight from other people', 'No debrid service needed for Stream or Download.'),
         ('Your PC shares too', 'It sends parts to others while you watch or download.'),
         ('Use a VPN', 'Without one, others can see your internet address.'))
ABOUT_ICONS = (('p2p_i_swap.png', 'blue'), ('p2p_i_globe.png', 'amber'), ('p2p_i_shield.png', 'ok'))
NOTE = 'Only download things you are allowed to.'

# Does a text fit where the page draws it? Kodi cannot say, so it is added up here from Inter's own widths (tenths of a pixel at size 26, ASCII 32-126; an accented
# letter is as wide as its plain one). A row's grey line is 878 wide: from 850 it counts as two lines (in the six languages the longest one-line text is 828 and the
# shortest two-line one 884).
WRAP_AT = 850
REGULAR = (73, 75, 121, 165, 167, 255, 167, 78, 95, 95, 130, 172, 75, 120, 75, 94, 164, 164, 164, 164, 164, 164, 164, 164, 164, 164, 75, 78, 172, 172, 172, 133, 251,
           179, 170, 190, 188, 156, 153, 194, 193, 70, 148, 175, 147, 235, 196, 199, 166, 199, 167, 167, 168, 193, 179, 256, 177, 176, 164, 95, 94, 95, 123, 119, 84,
           146, 159, 149, 159, 152, 96, 159, 154, 63, 63, 143, 63, 228, 154, 156, 159, 159, 98, 137, 85, 154, 146, 213, 142, 146, 144, 111, 86, 111, 172)
BOLD = (62, 88, 143, 169, 170, 264, 175, 88, 98, 98, 145, 176, 87, 122, 87, 101, 175, 175, 175, 175, 175, 175, 175, 175, 175, 175, 87, 89, 176, 176, 176, 145, 264,
        194, 172, 192, 188, 158, 153, 195, 194, 73, 152, 187, 147, 242, 198, 200, 168, 202, 171, 170, 174, 190, 194, 270, 192, 190, 173, 98, 101, 98, 127, 124, 95,
        151, 164, 153, 164, 155, 103, 164, 162, 70, 70, 151, 70, 237, 162, 159, 164, 164, 106, 146, 95, 162, 156, 221, 151, 157, 149, 122, 97, 122, 176)
OTHER = {'\u2019': (68, 81), '\u2018': (68, 81), '\u201c': (115, 140), '\u201d': (115, 138), '\u2013': (130, 130), '\u2026': (225, 261), '\u00df': (160, 171),
         '\u2022': (123, 123), '\u00b7': (75, 87), '\u2713': (229, 229), '\u00d7': (172, 176)}
HEADLINE_W, VALUE_W, SUB_W, CHIP_W = 656, 470, 460, 316      # the rooms on the page (a chip of three is 336: 10 px stay free at each side)


def width(text, size=26, bold=False):
    table, total = BOLD if bold else REGULAR, 0
    for char in text:
        code = ord(unicodedata.normalize('NFD', char)[0])
        total += table[code - 32] if 32 <= code < 127 else OTHER.get(char, (160, 170))[bold]
    return total * size / 260.0


def two_lines(text):
    return width(text) >= WRAP_AT


def _fit(props):
    """Marks the texts that are too long for their place; a text that fits is not marked and stays as the board draws it."""
    if width(props.get('p.headline', ''), 44, True) > HEADLINE_W:
        props['p.tall'] = '1'      # the two-line form of the headline and the line under it (settings-19 screen 4)
    for key in ('p.home', 'p.now'):
        value = props.get(key + '.value', '')
        if width(value, 50, True) > VALUE_W:
            if ':' in value and re.fullmatch(r'[0-9a-fA-F:.]+', value):      # a long IPv6 address: two smaller lines, cut at the colon nearest the middle
                cut = min((i for i, char in enumerate(value) if char == ':'), key=lambda i: abs(i - len(value) // 2)) + 1
                props[key + '.value'], props[key + '.size'] = value[:cut] + '[CR]' + value[cut:], 'address'
            else:
                props[key + '.size'] = 'small'
        if width(props.get(key + '.sub', '')) > SUB_W:
            props[key + '.subsize'] = 'small'
    if props.get('p.c3'):
        for n, mark in enumerate(('p.c1', 'p.c2', 'p.c3'), 1):
            sign = {'ok': '\u2713', 'bad': '\u00d7', 'unk': '?'}.get(props.get(mark + '.k'))
            if sign and width(sign + ' ' + props[mark], bold=True) > CHIP_W:
                props[mark + '.small'] = '1'


# The Port box (board v1.2/settings-20). Kodi sizes nothing by its words, so the pill and its mark come in steps of these widths (p2ppage.py draws each).
PILL_STEP, MARK_STEP, PORT_LINE_W = 20, 12, 560
LOGO_ROOM = '\u00a0' * 6      # the logo's place at the start of the line: 30 and a gap of 8


ASK_Y, ASK_GAP = 554, 12      # where the switch Ask before streaming begins above the Port box (p2ppage.py)


def _step(value, step):
    return int(-(-value // step) * step)


def _lines(text, size, room):
    """How many lines a text takes at its natural breaks."""
    count, used = 1, 0.0
    for word in text.split(' '):
        w = width(word, size)
        if used and used + width(' ', size) + w > room:
            count, used = count + 1, w
        else:
            used += (width(' ', size) if used else 0) + w
    return count


def _port_line(kind):
    """What stands under the pill. The second sentence starts a line of its own where the first one fits on one (the board's English)."""
    more, faster = t('More people can connect to you.'), t('P2P may start faster.')
    if kind == 'auto':
        return LOGO_ROOM + ' '.join((t('From Proton VPN.'), more, faster))
    first = more if kind == 'yours' else t('Optional. More people can connect to you.')
    return first + ('[CR]' if width(first, 24) <= PORT_LINE_W else ' ') + faster


def _port(props, port):
    """port: {'number': int or None, 'kind': 'auto' | 'yours' | '', 'later': it is not the one the running stream uses}."""
    number, kind = port.get('number'), port.get('kind') or 'add'
    props['p.port'] = '1'
    if number:
        mark = t('Auto') if kind == 'auto' else t('Yours')
        mark_w = _step(width(mark, 22, True) + 28, MARK_STEP)
        props.update({'p.port.k': kind, 'p.port.num': str(number), 'p.port.mark': mark, 'p.port.mw': str(mark_w),
                      'p.port.w': str(_step(26 + width(str(number), 31, True) + 16 + mark_w + 16 + 26 + 20, PILL_STEP))})
    else:
        kind = 'add'
        props.update({'p.port.k': 'add', 'p.port.add': t('Add port'), 'p.port.w': str(_step(22 + 28 + 10 + width(t('Add port'), 28, True) + 28, PILL_STEP))})
    if number and port.get('later'):
        props['p.port.later'] = t('Used from your next stream.')
    else:
        props['p.port.line'] = _port_line(kind)
        if kind == 'auto':
            props['p.port.logo'] = '1'
    # as tall as this language's longest text needs, whichever one is shown: the pill never moves
    if max(sum(_lines(part, 24, PORT_LINE_W) for part in _port_line(k).split('[CR]')) for k in ('auto', 'yours', 'add')) > 2:
        props['p.port.tall'] = '1'


def view(debrid, on, found=None, saved=0.0, show=False, waiting=False, engine=True, port=None, ask=None):
    """debrid: the name of the debrid service in use, or ''. on: the person's switch. found: vpn_flow.reading()'s answer (None while P2P is off or still being looked up).
    saved: when the home address was saved (time.time(), 0 = never). show: the person pressed Show home address. waiting: a title found no hosted file and can be tried again.
    ask: is it asked before a stream from P2P (p2p_ask)? None: that switch is not shown.
    -> {'props': {window property: text}, 'buttons': [action, ...] (the first is the big one), 'focus': 'switch' or an action or 'back'}."""
    props = {'p.title': TITLE, 'p.mode': 'about', 'p.tone': 'blue', 'p.switch': 'off', 'p.icon': 'p2p_i_swap.png'}
    if debrid:
        props.update({'p.tone': 'grey', 'p.icon': 'p2p_i_lock.png', 'p.headline': t('Debrid service signed in'), 'p.sub': t('Sign out to enable P2P.'), 'p.switch': 'grey'})      # Sir's words, 2026-12-25
        _facts(props, (('p2p_i_bolt.png', 'ok', t('%s is active') % debrid, t('Streams and downloads go through it. Nothing is shared with other people.')),
                       ('p2p_i_swap.png', 'grey', t('Want to use P2P?'), t('Sign out of your debrid service first.'))))
        return _done(props, [('services', t('Debrid services'))], 'services')
    if not on:
        props.update({'p.headline': t('P2P is off'), 'p.sub': t('Turn it on to stream and download without a debrid service.')})
        _facts(props, [(icon, tint, t(name), t(text)) for (name, text), (icon, tint) in zip(ABOUT, ABOUT_ICONS)])
        props['p.note'] = t(NOTE)
        return _done(props, [], 'switch')
    if ask is not None:
        props['p.ask'] = 'on' if ask else 'off'
    props.update({'p.switch': 'on', 'p.mode': 'vpn', 'p.tone': 'grey', 'p.icon': 'p2p_i_shield.png'})
    if found is None:
        props.update({'p.headline': t('Checking your VPN'), 'p.sub': t('This takes a few seconds.')})
        return _done(props, [], 'switch')
    state, home, now = found['state'], found.get('home') or '', found.get('now') or ''
    same = bool(home) and home == now
    when = ' ' + day_month(time.localtime(saved)) if saved else ''
    props.update({'p.home.label': t('Your home address'), 'p.home.value': (home if show else HIDDEN) if home else t('Not scanned'),
                  'p.home.sub': (t('Saved%s \u00b7 %s') % (when, t('shown') if show else t('hidden'))) if home else t('Turn your VPN off to scan'),
                  'p.now.label': t('What others see now'), 'p.now.value': ((t('Same as home') if same else now) or t('Could not check')) if home else (now or t('Could not check')),
                  'p.now.sub': '' if home else t('Cannot compare yet')})
    shown = ('show', t('Hide home address') if show else t('Show home address'))
    check = ('check', t('Check now'))
    if state == vc.UNSAVED:
        props.update({'p.tone': 'amber', 'p.icon': 'p2p_i_home.png', 'p.headline': t('One step left'), 'p.sub': t('Scan your home network so the app can confirm your VPN.')})
        _facts(props, (('p2p_i_lock.png', 'grey', t('Stays on this PC'), t('Your home address is saved here only.')),))
        return _done(props, [('scan', t('Scan home network')), check], 'scan')
    short = {t('VPN adapter in use'): t('VPN in use'), t('Not your home address'): t('Not your home'), t('Peer traffic stays on the VPN'): t('Stays on the VPN'),
             t('No VPN adapter in use'): t('No VPN in use'), t('This is your home address'): t('This is your home'), t('Peer engine not on a VPN adapter'): t('Not tied to the VPN'),
             t('Could not check the internet address'): t('Could not check')}      # the board's short words: three checks side by side
    for n, (words, ok) in enumerate((found.get('checks') or [])[:3], 1):
        props['p.c%d' % n], props['p.c%d.k' % n] = short.get(words, words), {True: 'ok', False: 'bad', None: 'unk'}[ok]
    if state == vc.ON and port:      # with the VPN confirmed only; the engine is not needed for it
        _port(props, port)
    if state == vc.ON and engine == STARTING:      # P2P was just switched on, or Kodi has just started: it is on its way
        props.update({'p.now.k': 'ok', 'p.now.sub': t('Your VPN'), 'p.headline': t('P2P is getting ready'), 'p.sub': t('This takes a few seconds.')})
        return _done(props, [check, shown], 'check')
    if state == vc.ON and not engine:      # a good VPN is not enough to say ready: without the engine every version fails (PC 2026-12-25: a stale lock kept it down)
        props.update({'p.tone': 'amber', 'p.icon': 'p2p_i_alert.png', 'p.now.k': 'ok', 'p.now.sub': t('Your VPN'), 'p.headline': t('The download engine is not running'),
                      'p.sub': t('The download engine did not answer. Try again in a moment.')})
        return _done(props, [check, shown], 'check')
    if state == vc.ON:
        props.update({'p.tone': 'ok', 'p.now.k': 'ok', 'p.now.sub': t('Your VPN'), 'p.headline': t('You are protected'), 'p.sub': t('Others see your VPN address, not your home one.')})
        more = [shown, ('scan', t('Scan home network again')), ('forget', t('Forget home network'))]
        if waiting:      # settings-18: carry on with the title that had no hosted file
            return _done(props, [('retry', t('Try again')), check] + more, 'retry')
        return _done(props, [check] + more, 'check')
    if state == vc.OFF:
        head, sub = t('Your VPN is off'), t('Others can see your home address. Turn your VPN on, then press Check now.')
    elif state == vc.UNBOUND:
        head, sub = t('P2P is not tied to your VPN'), t('If the VPN drops, others could see your home address.')
    else:
        head, sub = t('Your VPN could not be checked'), t('Nothing is sent until it is confirmed. Press Check now.')
    props.update({'p.tone': 'bad', 'p.icon': 'p2p_i_alert.png', 'p.headline': head, 'p.sub': sub, 'p.home.k': 'bad' if home else '', 'p.now.k': 'bad'})
    return _done(props, [check, shown], 'check')


def switch_off(debrid):
    """Screen 4 of board settings-19: debrid is on and nothing else found the title, so the person chooses to switch debrid off for P2P."""
    props = {'p.title': TITLE, 'p.mode': 'about', 'p.tone': 'blue', 'p.switch': 'off', 'p.icon': 'p2p_i_swap.png', 'p.tall': '1',
             'p.headline': t('Switch off %s to use P2P?') % debrid, 'p.sub': t('P2P only runs while debrid is switched off. You stay signed in.')}
    _facts(props, (('p2p_i_bolt.png', 'ok', t('%s gets switched off') % debrid, t('You stay signed in. Turn it back on in Debrid services any time.')),
                   ('p2p_i_swap.png', 'blue', t('You turn P2P on yourself'), t('The next page is your P2P page.')),
                   ('p2p_i_shield.png', 'amber', t('A VPN is needed for P2P'), t('It is checked first. Nothing is sent until it is confirmed.'))))
    return _done(props, [('switchoff', t('Switch off debrid and continue'))], 'switchoff')


def _facts(props, rows):
    for n, (icon, tint, name, text) in enumerate(rows, 1):
        props['p.r%d' % n], props['p.r%d.sub' % n], props['p.r%d.icon' % n], props['p.r%d.tint' % n] = name, text, icon, tint
        if two_lines(text):
            props['p.r%d.two' % n] = '1'


def _room(props):
    """The words above the switch Ask before streaming, moved up when they are too long to end above it. In English nothing moves (the board)."""
    if not (props.get('p.ask') and props.get('p.port')):
        return
    tall = bool(props.get('p.tall'))
    foot = (514 if tall else 458) + 34 * _lines(props.get('p.sub', ''), 26, 632)
    over = foot + ASK_GAP - (ASK_Y - (32 if props.get('p.port.tall') else 0))
    if over > 0:
        props['p.up'] = '24' if over <= 24 else 'all'      # all: without the icon


def _done(props, buttons, focus):
    for n, (_, label) in enumerate(buttons, 1):
        props['p.b%d' % n] = label
    _fit(props)
    _room(props)
    return {'props': props, 'buttons': [action for action, _ in buttons], 'focus': focus}


# Every property the page can set: the window clears the ones a state does not use.
KEYS = tuple(['p.title', 'p.mode', 'p.tone', 'p.switch', 'p.icon', 'p.headline', 'p.sub', 'p.note', 'p.tall', 'p.ask', 'p.up'] + ['p.r%d%s' % (n, s) for n in range(1, 4) for s in ('', '.sub', '.icon', '.tint', '.two')]
             + ['p.%s.%s' % (a, b) for a in ('home', 'now') for b in ('label', 'value', 'sub', 'k', 'size', 'subsize')]
             + ['p.port' + s for s in ('', '.k', '.num', '.mark', '.mw', '.w', '.add', '.line', '.later', '.logo', '.tall')]
             + ['p.c%d%s' % (n, s) for n in range(1, 4) for s in ('', '.k', '.small')]
             + ['p.b%d' % n for n in range(1, 6)])

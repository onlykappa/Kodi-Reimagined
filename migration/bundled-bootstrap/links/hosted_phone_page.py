"""portrait/IOSPhoneHosted.xml and IOSPhoneHostedSource.xml: Free hosted files on a phone, iPhone and Android (board v1.5/mobile-20): the list of 14, and the page of Sootio or
of one source. hosted_page.py runs them with the ids and window properties of the Windows pages; phone() below turns the Windows sentences of hosted_view.py into the board's
shorter ones.

The page scrolls as one, the card on top with it. Kodi cannot do that with a list inside a scrolling page (the list keeps the finger), so the two lists hosted_page.py fills
(61 and 62) stand outside the screen, only holding the rows, and each row on the screen is a button that reads its own item (row_of() says which)."""
import base64

import addons_phone_page as look
import hosted_view as view
from hosted_phone_icons import ICONS
from notifications_skin import lines_in
from reimagined_words import t

LIST_PAGE, SOURCE_PAGE = 'IOSPhoneHosted.xml', 'IOSPhoneHostedSource.xml'
ROWS, SITES, MAIN, REPAIR, STOP, SWITCH, BACK = 61, 62, 9811, 9812, 9813, 9850, 9001      # as in hosted_page.py
ROW_BUTTONS, SITE_BUTTONS = 6100, 6200      # the button of row n is this plus n
LISTED, TEN = 14, 10                        # hosted_providers.KEYS and EXTRA_HTTP (the test compares them)
AFTER = 3                                   # Sootio's page, after the ten sites: the address, when it is asked, the last check
GAP, ROW, BUTTON, FOOT = 24, 150, 128, 200
TX, LINE, MOST = 158, 46, 6                 # where a card's words start; the height of a line of small text; the most lines a card has
COLOUR = {'g': 'FF30D158', 'a': 'FFFF9F0A', 'gy': 'FFA1A1A6', 'bl': 'FF64B5FF'}
TILE = {'g': 'FF12421F', 'a': 'FF4A2F05', 'gy': 'FF3A3A3C', 'bl': 'FF0A3A70'}
HERO = {'green': ('g', 'FF122A1A'), 'amber': ('a', 'FF2C2812'), 'grey': ('gy', 'FF1C1C1E'), 'blue': ('bl', 'FF11253C')}      # the Providers page's card colours
CARDS = {'cd': ('FF1C1C1E', ''), 'bx': ('FF0F2238', '440A84FF'), 'am': ('FF2A1F0C', '44FF9F0A'), 'gr': ('FF0F3320', '4430D158')}
PAIRS = ('cd-bl', 'cd-gy', 'bx-bl', 'bx-gy', 'am-a', 'gr-g')
RAISED, DIMMED = 'FF2C2C2E', 45


# ---- the words --------------------------------------------------------------------------------------------------------------------------------------------------------
def _joined(*parts):
    return ' \u00b7 '.join(p for p in parts if p)


def _tall(text, width):
    """Lines of small text. A no-break space ("3.3 s") counts as a letter: Python would split there, Kodi does not."""
    return lines_in(text.replace('\u00a0', 'n'), 35, width, MOST)


def _row_line(row, data, said):
    """A row's grey line in the list; `said`: the Windows line, kept where the board has the same words."""
    state, kind = view.state_of(row), t(row['kind'])
    if row['key'] == view.SOOTIO and state in ('working', 'notchecked'):
        return _joined(kind, view.site_host(data.get('sootio_address', '')), t('asks %d sites') % data['counts']['sources'])
    if state == 'blocked':
        return _joined(kind, t('the file host refused'))
    if state == 'resting':
        return view.rest_words(row)      # without the kind: with it the line is too long for the row in Spanish
    return said


def _last_check(row, state, ago, now, limit):
    last, record = row.get('last_check') or {}, row.get('record') or {}
    when = ago(last['checked_at'], now)
    if record.get('state') == 'working' and last.get('files_found'):
        count, first = int(last['files_found']), last.get('seconds_to_first_file')
        return _joined(when, last.get('title', ''), t('1 file') if count == 1 else t('%d files') % count, '%.1f\u00a0s' % first if first else '')
    if state == 'blocked':
        return _joined(when, t('file refused'))
    if row.get('reason_code') in ('timeout', 'no-answer'):
        return _joined(when, t('no answer in %d s') % limit)
    return _joined(when, last.get('title', ''), t('the file host said wait') if state == 'resting' else t('no file'))


def _sentences(data, key, ago, now, limit):
    """{a card's title: the board's words under it}, for the cards the phone says shorter than Windows."""
    row = view.row_of(data, key)
    state, address = view.state_of(row), view.site_host(data.get('sootio_address', ''))
    out = {t('One service, ten sites'): t('Turn Sootio off and none is asked.'),
           t('Address Kodi uses'): address,
           t('When it is asked'): t('Only when no debrid service is signed in. Usually does not work over a VPN.'),
           t('Asked through Sootio'): t('So it stops when Sootio is off.'),
           t('Asked two ways'): t('By itself, and through Sootio.'),
           t('The file host refused'): t('It listed a file, but the place holding it said no. Try again later, or turn it off. Nothing is wrong on your side.'),
           t('Did not answer in time'): t('It may be down for everyone. Check again, or turn it off so Kodi stops waiting.'),
           view.rest_words(row): t(view.USED_UP) if row.get('used_up') else t('Its file host asked Kodi to wait, so Kodi leaves it alone. Nothing is wrong on your side.'),
           t('Checking'): t('Asking for up to three titles.'),
           t('Repairing'): t('Looking for its current address. Only addresses Kodi knows are tried.'),
           t('Repaired'): t('Sootio had moved. Kodi checked the new address and now uses %s. Check again to be sure.') % address,
           t('Kodi did not use the new address'): t('It is an address Kodi does not know, so nothing was changed.'),
           t('Sootio is off'): (t('The ten sites are not asked either. Their own switches are kept.') if key == view.SOOTIO
                                else t('So %s is not asked now. Its own switch is kept.') % row['name'])}
    if (row.get('last_check') or {}).get('checked_at'):
        out[t('Last check')] = _last_check(row, state, ago, now, limit)
        if state == 'resting':
            out[view.asks_again(row.get('rest_seconds') or 0)] = ago(row['last_check']['checked_at'], now)
    return out


def phone(props, items, data, key, ago, now, limit):
    """What hosted_view.py answered, in the board's words for a phone, with how many lines each card's text takes ('tall')."""
    out, items = dict(props), [dict(i) for i in items]
    if key is None:
        counts = data['counts']
        resting = sum(1 for r in data['rows'] if view.state_of(r) == 'resting')      # counted with "not checked" by the backend
        out['hs.lines'] = '%s[CR]%s' % (t('%d sources \u00b7 Sootio asks ten') % counts['sources'], _joined(
            t('%d need a look \u00b7 %d not checked \u00b7 %d off') % (counts['need_a_look'], counts['not_checked'] - resting, counts['off']), (t('%d resting') % resting).replace(' ', '\u00a0') if resting else ''))
        for row, item in zip(data['rows'], items):
            item['label2'] = _row_line(row, data, item['label2'])
        return out, items
    said = _sentences(data, key, ago, now, limit)
    width = 1080 - 2 * 54 - TX - 34
    for n in (1, 2, 3):
        card = 'hs.c%d' % n
        if out[card]:
            out[card + '.text'] = said.get(out[card + '.title'], out[card + '.text'])
            busy = 1 if n == 1 and out['hs.busy'] else 0      # the moving bar stands under the words
            out[card + '.tall'] = str(min(MOST, _tall(out[card + '.text'], width) + busy) or 1)
    for item in items:
        if item['kind'] != 'site':
            item['label2'] = said.get(item['label'], item['label2'])
            item['tall'] = str(max(1, _tall(item['label2'], width)))
    if out['hs.busy'] == 'repair':
        out['hs.icon'], out['hs.word'] = 'wrench', t('Repairing')
    return out, items


def row_of(control):
    """(the list, the item's number) of a row's button, or None for every other control."""
    for first, count, ident in ((ROW_BUTTONS, LISTED, ROWS), (SITE_BUTTONS, 1 + TEN, SITES)):
        if first <= control < first + count:
            return ident, control - first
    return None


# ---- the pages --------------------------------------------------------------------------------------------------------------------------------------------------------
W, HAS, IS, see = look.window_prop, look.on, look.when, look.see
BUSY, REPAIRING, STOPS, IS_SOOTIO = HAS('hs.busy'), IS('hs.busy', 'repair'), IS('hs.button.k', 'stop'), IS('hs.shape', 'sootio')


def _item(ident, n, what):
    return '$INFO[%s]' % _of(ident, n, what)


def _of(ident, n, what):
    return 'Container(%d).ListItemAbsolute(%d).%s' % (ident, n, what)


def _item_is(ident, n, name, value):
    return 'String.IsEqual(%s,%s)' % (_of(ident, n, 'Property(%s)' % name), value)


def _there(ident, n):
    return 'Integer.IsGreater(Container(%d).NumItems,%d)' % (ident, n)


def _store(ident):
    """The list hosted_page.py fills, outside the screen: it only holds the rows."""
    return ('<control type="list" id="%d"><left>-40</left><top>0</top><width>20</width><height>20</height><orientation>horizontal</orientation><onup>%d</onup><ondown>%d</ondown>'
            '<itemlayout width="20" height="20" /><focusedlayout width="20" height="20" /></control>' % (ident, BACK, MAIN))


def _group(p, height, condition, inner, dim=''):
    """One part of the scrolling page. `dim`: when it is shown faded."""
    fade = '<animation effect="fade" start="100" end="%d" time="0" condition="%s">Conditional</animation>' % (DIMMED, dim) if dim else ''
    return '<control type="group"><width>%d</width><height>%d</height>%s%s%s</control>' % (p.WIDTH, height, see(condition), fade, inner)


def _wrapped(x, y, w, h, text, colour):
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>p_foot</font><textcolor>%s</textcolor><label>%s</label>'
            '<autoscroll>false</autoscroll></control>' % (x, y, w, h, colour, text))


def _tile(p, x, y, size, picture, tone_is, extra=''):
    """The square with a line drawing, by tone: tone_is(tone) is the condition."""
    inner = size * 54 // 94
    return ''.join(p.surface(x, y, size, size, 'tile100.png', TILE[tone], 28, see(tone_is(tone))) +
                   p.icon(x + (size - inner) // 2, y + (size - inner) // 2, inner, p.MEDIA + 'hp_i_%s.png' % picture, COLOUR[tone], see(tone_is(tone))) for tone in COLOUR)


def _press(p, ident, x, y, w, h, nav):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>%s%s</control>'
            % (ident, x, y, w, h, p.settings_page.highlight(p, w, h), nav))


def _switch(p, x, y, on, off):
    return p.image(x, y, 130, 58, p.MEDIA + 'toggle_on.png', p.WHITE, see(on)) + p.image(x, y, 130, 58, p.MEDIA + 'toggle_off.png', p.WHITE, see(off))


def _row(p, ident, n, button, nav, site=False):
    """One provider: its tile, name, grey line and state; a chevron in the list, its switch on Sootio's page. The state stands beside the name, so the line has the whole width."""
    x, w = p.SIDE, p.WIDTH - 2 * p.SIDE
    room = w - TX - (34 + 130 + 24 if site else 34 + 34 + 20)
    out = p.surface(x, 0, w, ROW, 'card43.png', p.SURFACE, 43)
    out += _tile(p, x + 34, 28, 94, _item(ident, n, 'Property(icon)'), lambda tone: _item_is(ident, n, 'tone', tone))
    out += p.label(x + TX, 20, room - 290, 58, '[B]%s[/B]' % _item(ident, n, 'Label'), 'p_sub', p.WHITE, 'left', look.STILL)
    out += p.label(x + TX, 80, room, 48, _item(ident, n, 'Label2'), 'p_foot', p.GREY, 'left', look.STILL)
    for tone, colour in COLOUR.items():
        out += p.label(x + TX + room - 280, 20, 280, 58, _item(ident, n, 'Property(word)'), 'p_foot_b', colour, 'right', look.STILL + see(_item_is(ident, n, 'tone', tone)))
    if site:
        out += _switch(p, x + w - 34 - 130, (ROW - 58) // 2, _item_is(ident, n, 'sw', 'on'), _item_is(ident, n, 'sw', 'off'))
    else:
        out += p.icon(x + w - 34 - 34, (ROW - 34) // 2, 34, 'chevron-right.png', p.DIM)
    out += _press(p, button, x, 0, w, ROW, nav)
    return _group(p, ROW, (IS_SOOTIO + ' + ' if site else '') + _there(ident, n), out, _item_is(ident, n, 'dim', '1') if site else '')


def _card(p, condition, tall_is, title, text, picture, tone_is, fills, bar=False):
    """A card of words, as high as its text: tall_is(lines) and tone_is(tone) are conditions, `fills` [(condition, the card's colours)]."""
    x, w, out = p.SIDE, p.WIDTH - 2 * p.SIDE, ''
    for lines in range(1, MOST + 1):
        h = max(ROW, 20 + 58 + lines * LINE + 24)
        inner = ''
        for shown, (fill, edge) in fills:
            inner += p.surface(x, 0, w, h, 'card43.png', fill, 43, see(shown))
            if edge:
                inner += p.surface(x, 0, w, h, 'hp_edge.png', edge, 43, see(shown))
        inner += _tile(p, x + 34, (h - 94) // 2, 94, picture, tone_is)
        inner += p.label(x + TX, 20, w - TX - 34, 58, '[B]%s[/B]' % title, 'p_sub', p.WHITE, 'left', '<scroll>true</scroll>')
        inner += _wrapped(x + TX, 80, w - TX - 34, lines * LINE + 6, text, p.GREY)
        if bar and lines > 1:      # how far it is nobody knows: a piece of the bar travels along it
            track, piece, y = w - TX - 34, 200, h - 24 - 24
            inner += ('<control type="group"><left>%d</left><top>%d</top>%s%s<control type="group"><animation effect="slide" start="0,0" end="%d,0" time="1400" loop="true" condition="true">'
                      'Conditional</animation>%s</control></control>' % (x + TX, y, see(BUSY), p.surface(0, 0, track, 16, 'badge6.png', RAISED, 6), track - piece,
                                                                       p.surface(0, 0, piece, 16, 'badge6.png', 'FF0A84FF', 6)))
        out += _group(p, h, '%s + %s' % (condition, tall_is(lines)), inner)
    return out


def _window_card(p, n):
    name = 'hs.c%d' % n
    tones = lambda part, at: ' | '.join(IS(name + '.tone', pair) for pair in PAIRS if pair.split('-')[at] == part)
    return _card(p, '%s + !%s' % (HAS(name), IS_SOOTIO), lambda lines: IS(name + '.tall', str(lines)), W(name + '.title'), W(name + '.text'), W(name + '.icon'),
                 lambda tone: tones(tone, 1), [(tones(card, 0), colours) for card, colours in CARDS.items()], bar=n == 1)


def _item_card(p, n):
    return _card(p, '%s + %s' % (IS_SOOTIO, _there(SITES, n)), lambda lines: _item_is(SITES, n, 'tall', str(lines)), _item(SITES, n, 'Label'), _item(SITES, n, 'Label2'),
                 _item(SITES, n, 'Property(icon)'), lambda tone: _item_is(SITES, n, 'tone', tone),
                 [(_item_is(SITES, n, 'kind', 'info'), CARDS['bx']), ('!' + _item_is(SITES, n, 'kind', 'info'), CARDS['cd'])])


def _hero(p, h, picture, title, text, lines):
    x, w, inner = p.SIDE, p.WIDTH - 2 * p.SIDE, ''
    for tone, (_, fill) in HERO.items():
        inner += p.surface(x, 0, w, h, 'card43.png', fill, 43, see(IS('hs.tone', tone)))
    inner += _tile(p, x + 40, 40, 130, picture, lambda tone: IS('hs.tone', next(k for k, v in HERO.items() if v[0] == tone)))
    inner += p.label(x + 200, 32, w - 240, 72, title, 'p_h2', p.WHITE, 'left', '<scroll>true</scroll>')
    return inner + _wrapped(x + 200, 106, w - 240, lines * LINE + 6, text, p.GREY)


def _scroll(p, parts, bottom):
    return ('<control type="grouplist" id="9039"><left>0</left><top>%d</top><width>%d</width><bottom>%d</bottom><orientation>vertical</orientation><itemgap>%d</itemgap>'
            '<scrolltime tween="cubic" easing="out">260</scrolltime>%s</control>' % (look.TOP + 10, p.WIDTH, bottom, GAP, ''.join(parts)))


def _page(p, title, first, body):
    down = p.settings_page.nav_xml(p, ([], first))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s: Free hosted files (board v1.5/mobile-20), drawn by hosted_phone_page.py -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s</controls></window>\n'
            % (p.MARKER, BACK, p.backdrop() + body + look.head(p, [(title, '')], down, [('', 'noop')])))


def list_page(p):
    x, w = p.SIDE, p.WIDTH - 2 * p.SIDE
    order = [(BACK, ''), (MAIN, '')] + [(ROW_BUTTONS + n, _there(ROWS, n)) for n in range(LISTED)]
    moves = p.settings_page.nav(order)
    y = 106 + 3 * LINE + 24
    hero = _hero(p, y + BUTTON + 36, 'play', W('hs.head'), W('hs.lines'), 3)
    for shown, fill, ink in (('!' + STOPS, p.WHITE, 'FF000000'), (STOPS, RAISED, p.WHITE)):
        hero += p.surface(x + 40, y, w - 80, BUTTON, 'card43.png', fill, 43, see(shown)) + p.label(x + 40, y, w - 80, BUTTON, W('hs.button'), 'p_btn', ink, 'center', see(shown))
    hero += _press(p, MAIN, x + 40, y, w - 80, BUTTON, p.settings_page.nav_xml(p, moves[MAIN]))
    rows = [_row(p, ROWS, n, ROW_BUTTONS + n, p.settings_page.nav_xml(p, moves[ROW_BUTTONS + n])) for n in range(LISTED)]
    return _page(p, W('hs.title'), moves[BACK][1], _store(ROWS) + _scroll(p, [_group(p, y + BUTTON + 36, '', hero)] + rows + [look.gap(60)], 0))


def source_page(p):
    x, w = p.SIDE, p.WIDTH - 2 * p.SIDE
    order = ([(BACK, ''), (SWITCH, '!' + REPAIRING)] + [(SITE_BUTTONS + n, '%s + %s' % (IS_SOOTIO, _there(SITES, n))) for n in range(1, 1 + TEN)] +
             [(MAIN, '!' + STOPS), (STOP, STOPS)])
    moves = p.settings_page.nav(order)
    nav = lambda ident: p.settings_page.nav_xml(p, moves[ident])
    word = lambda colour: '%s \u00b7 [COLOR %s][B]%s[/B][/COLOR]' % (W('hs.kind'), colour, W('hs.word'))
    top, parts = 106 + 2 * LINE + 18, []
    # the card on top: with the switch, and without it while Sootio is repaired
    for shown, h in (('!' + REPAIRING, top + BUTTON + 36), (REPAIRING, top + 6)):
        inner = _hero(p, h, W('hs.icon'), W('hs.name'), '', 2)
        for tone, (short, _) in HERO.items():
            inner += '<control type="group">%s%s</control>' % (see(IS('hs.tone', tone)), _wrapped(x + 200, 106, w - 240, 2 * LINE + 6, word(COLOUR[short]), p.GREY))
        if shown.startswith('!'):
            fade = '<animation effect="fade" start="100" end="%d" time="0" condition="%s">Conditional</animation>' % (DIMMED, HAS('hs.dim'))
            inner += ('<control type="group">%s' % fade + p.surface(x + 40, top, w - 80, BUTTON, 'card43.png', RAISED, 43) +
                      p.label(x + 76, top, w - 80 - 72 - 150, BUTTON, '[B]Use for streaming[/B]', 'p_sub', p.WHITE, 'left', look.STILL) +
                      _switch(p, x + w - 40 - 36 - 130, top + (BUTTON - 58) // 2, IS('hs.on', 'on'), IS('hs.on', 'off')) + '</control>')
            inner += _press(p, SWITCH, x + 40, top, w - 80, BUTTON, nav(SWITCH))
        parts.append(_group(p, h, shown, inner))
    parts += [_window_card(p, n) for n in (1, 2, 3)]
    parts.append(_item_card(p, 0))
    parts += [_row(p, SITES, n, SITE_BUTTONS + n, nav(SITE_BUTTONS + n), site=True) for n in range(1, 1 + TEN)]
    parts += [_item_card(p, 1 + TEN + n) for n in range(AFTER)]
    y, half = p.HEIGHT - BUTTON - 40, (w - GAP) // 2
    pill = lambda ident, left, width, words, style, extra: p.pill_button(ident, left, y, width, BUTTON, words, [], style, extra=extra)
    bar = p.bottom_anchored(
        p.image(0, p.HEIGHT - FOOT, p.WIDTH, FOOT, p.MEDIA + 'white.png', p.BG) +
        pill(MAIN, x, half, W('hs.button'), 'primary', see('!' + STOPS) + nav(MAIN) + '<onright>%d</onright>' % REPAIR) +
        pill(REPAIR, x + half + GAP, half, 'Repair', 'solid', see('!' + STOPS) + nav(MAIN) + '<onleft>%d</onleft>' % MAIN) +
        pill(STOP, x, w, W('hs.button'), 'solid', see(STOPS) + nav(STOP)))
    return _page(p, W('hs.name'), moves[BACK][1], _store(SITES) + _scroll(p, parts + [look.gap(20)], FOOT) + bar)


def textures(p):
    out = {'hp_i_%s.png' % name: base64.b64decode(data) for name, data in ICONS.items()}
    out['hp_edge.png'] = p.outline(128, 128, 43, 3)
    return out


def files(p):
    """Everything this module draws, for pages.files."""
    out = {p.FOLDER + '/' + LIST_PAGE: list_page(p).encode(), p.FOLDER + '/' + SOURCE_PAGE: source_page(p).encode()}
    out.update({'extras/portrait/' + name: data for name, data in textures(p).items()})
    return out

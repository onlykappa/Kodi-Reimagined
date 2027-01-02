"""portrait/IOSPhoneReport.xml: Report a problem on a phone, iPhone and Android (board v1.5/mobile-13): the page, making the file, saved, what is in it, could not save.
report_page.py runs it and sets every word as a window property; rp.state says which of the five is shown."""
import addons_phone_page as look
from links_phone_parts import group, is_, prop, see
from reimagined_words import t

WINDOW = 'IOSPhoneReport.xml'
BACK, MAIN, SECOND, PLACE, LIST = 9001, 9811, 9812, 9821, 61
STATES = START, MAKING, SAVED, FAILED, INSIDE = 'start', 'making', 'saved', 'failed', 'inside'
BLUE, TEAL, RED = 'FF0A84FF', 'FF30B0C7', 'FFFF453A'
ROWS = (('list.png', BLUE), ('circle-info.png', TEAL), ('triangle-exclamation.png', RED))
HERO = {MAKING: ('FF11253C', 'FF0A3A70', 'FF64B5FF', 'file-lines-regular.png'), SAVED: ('FF122A1A', 'FF12421F', 'FF30D158', 'circle-check-regular.png'),
        FAILED: ('FF321516', 'FF4A1A1A', RED, 'triangle-exclamation.png')}
Y, GAP, ROW, STEP, LINE, SIZE = 214, 28, 188, 118, 50, 30
STEPS = 3


def text_width(p):
    return p.WIDTH - 2 * p.SIDE - 72


def _lines(p, x, y, w, h, text, colour, font='p_foot', more=''):
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><label>%s</label>'
            '<autoscroll>false</autoscroll>%s</control>' % (x, y, w, h, font, colour, text, more))


def _press(p, ident, x, y, w, h, nav):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>%s%s</control>'
            % (ident, x, y, w, h, p.settings_page.highlight(p, w, h), nav))


def _start(p):
    """What goes in, what stays out."""
    x, w = p.SIDE, p.WIDTH - 2 * p.SIDE
    y = Y + 56
    out = p.label(x + 14, Y - 6, w - 28, 50, '[UPPERCASE]%s[/UPPERCASE]' % prop('rp.caption'), 'p_foot_b', p.GREY, 'left', look.STILL)
    out += p.surface(x, y, w, ROW * 3, 'card43.png', p.SURFACE, 43)
    for n, (icon, colour) in enumerate(ROWS):
        top = y + n * ROW
        if n:
            out += p.image(x + look.TX, top, w - look.TX, 2, p.MEDIA + 'white.png', p.SEP)
        out += p.surface(x + 34, top + 47, 94, 94, 'tile100.png', colour, 28) + p.icon(x + 53, top + 66, 56, icon, p.WHITE)
        out += p.label(x + look.TX, top + 28, w - look.TX - 34, 58, '[B]%s[/B]' % prop('rp.r%d' % n), 'p_sub', p.WHITE, 'left', look.STILL)
        out += _lines(p, x + look.TX, top + 86, w - look.TX - 34, 92, prop('rp.l%d' % n), p.GREY)
    y += ROW * 3 + GAP
    box = 78 + 3 * 46 + 26
    out += p.surface(x, y, w, box, 'card43.png', 'FF0F2238', 43) + p.surface(x, y, w, box, 'rp_edge.png', '440A84FF', 43)
    out += p.icon(x + 36, y + 30, 42, 'lock.png', 'FF64B5FF')
    out += p.label(x + 96, y + 22, w - 130, 58, '[B]%s[/B]' % prop('rp.box'), 'p_foot', p.WHITE, 'left', '<scroll>true</scroll>')
    return out + _lines(p, x + 36, y + 84, w - 72, 3 * 46 + 6, prop('rp.boxtext'), 'FFC7C7CC'), y + box + GAP


def _hero(p, state, extra=0):
    x, w = p.SIDE, p.WIDTH - 2 * p.SIDE
    fill, tile, ink, icon = HERO[state]
    out = p.surface(x, Y, w, 206 + extra, 'card43.png', fill, 43) + p.surface(x + 38, Y + 38, 130, 130, 'tile100.png', tile, 28) + p.icon(x + 71, Y + 71, 64, icon, ink)
    out += p.label(x + 200, Y + 34, w - 236, 72, '[B]%s[/B]' % prop('rp.head'), 'p_h3', p.WHITE, 'left', '<scroll>true</scroll>')
    return out + p.label(x + 200, Y + 104, w - 236, 54, prop('rp.line'), 'p_foot', p.GREY, 'left', '<scroll>true</scroll>')


def _making(p):
    x, w = p.SIDE, p.WIDTH - 2 * p.SIDE
    out = _hero(p, MAKING, 46)
    out += p.surface(x + 38, Y + 206, w - 76, 16, 'badge6.png', p.SURFACE2, 6)
    for step, part in enumerate((22, 62, 88)):
        out += p.surface(x + 38, Y + 206, (w - 76) * part // 100, 16, 'badge6.png', BLUE, 6, see(is_('rp.step', step)))
    y = Y + 252 + GAP
    out += p.surface(x, y, w, STEP * STEPS, 'card43.png', p.SURFACE, 43)
    for n in range(STEPS):
        top, mid = y + n * STEP, y + n * STEP + (STEP - 56) // 2
        if n:
            out += p.image(x + 36, top, w - 36, 2, p.MEDIA + 'white.png', p.SEP)
        done = ' | '.join(is_('rp.step', s) for s in range(n + 1, STEPS))
        now = is_('rp.step', n)
        later = '![%s]' % ' | '.join(c for c in (done, now) if c)
        if done:      # the last step is never shown as done: the page is then on Saved
            out += p.icon(x + 36, mid, 56, 'circle-check.png', 'FF30D158', see(done))
        out += p.icon(x + 36, mid, 56, 'circle-notch.png', 'FF64B5FF', see(now) + '<animation effect="rotate" start="0" end="-360" center="%d,%d" time="1100" loop="true" condition="true">'
                      'Conditional</animation>' % (x + 64, mid + 28))
        out += p.icon(x + 36, mid, 56, 'circle-regular.png', p.DIM, see(later))
        out += p.label(x + 116, top, w - 116 - 136, STEP, '[B]%s[/B]' % prop('rp.s%d' % n), 'p_foot', p.WHITE, 'left', '<scroll>true</scroll>')
        wide = 250 if n == STEPS - 1 else 136      # the last step's own words are short
        for word, when in (('rp.done', done), ('rp.now', now), ('rp.next', later)):
            out += '' if not when else p.label(x + w - 36 - wide, top, wide, STEP, prop(word), 'p_foot', p.GREY, 'right', look.STILL + see(when))
    return out + _lines(p, x + 14, y + STEP * STEPS + 24, w - 28, 3 * 46, prop('rp.note'), p.GREY)


def _place(p, nav):
    x, y, w = p.SIDE + 38, Y + 196, p.WIDTH - 2 * p.SIDE - 76
    out = p.surface(x, y, w, 118, 'card43.png', p.SURFACE2, 43)
    out += p.label(x + 36, y, 276, 118, '[B]%s[/B]' % prop('rp.savedin'), 'p_foot', p.WHITE, 'left', '<scroll>true</scroll>')
    out += p.label(x + 316, y, w - 316 - 76, 118, prop('rp.place'), 'p_foot', p.WHITE, 'right', '<scroll>true</scroll>')
    return out + p.icon(x + w - 66, y + 43, 32, 'chevron-right.png', p.DIM) + _press(p, PLACE, x, y, w, 118, nav)


def _inside(p):
    """The file's own lines, cut to the page's width by report_rules.wrapped: Kodi draws no text over two lines in a list."""
    x, w = p.SIDE, p.WIDTH - 2 * p.SIDE
    at = lambda name, value: 'String.IsEqual(ListItem.Property(%s),%s)' % (name, value)
    row = ''.join(p.image(x, 0, w, LINE, p.MEDIA + texture, p.SURFACE, see(at('pos', pos)), border=border)
                  for pos, texture, border in (('first', 'row_first.png', '43,43,43,0'), ('mid', 'white.png', ''), ('last', 'row_last.png', '43,0,43,43')))
    row += p.label(x + 14, 0, w - 28, LINE - 4, '[UPPERCASE]$INFO[ListItem.Label][/UPPERCASE]', 'p_foot_b', p.GREY, 'left', look.STILL + see(at('kind', 'cap')))
    row += p.label(x + 36, 0, w - 60, LINE, '$INFO[ListItem.Label]', 'p_cap', 'FFD1D1D6', 'left', look.STILL + see(at('kind', 'text')))
    row += p.label(x + 14, 0, w - 28, LINE, '$INFO[ListItem.Label]', 'p_cap', p.GREY, 'left', look.STILL + see(at('kind', 'note')))
    return ('<control type="list" id="%d"><left>0</left><top>%d</top><width>%d</width><bottom>20</bottom><orientation>vertical</orientation><onup>%d</onup>'
            '<scrolltime tween="cubic" easing="out">260</scrolltime><preloaditems>2</preloaditems><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>'
            '</control>' % (LIST, look.TOP, p.WIDTH, BACK, p.WIDTH, LINE, row, p.WIDTH, LINE, row))


def page(p):
    x, w = p.SIDE, p.WIDTH - 2 * p.SIDE
    main, second = '![%s | %s]' % (is_('rp.state', MAKING), is_('rp.state', INSIDE)), '[%s | %s]' % (is_('rp.state', SAVED), is_('rp.state', FAILED))
    moves = p.settings_page.nav([(BACK, ''), (PLACE, is_('rp.state', SAVED)), (MAIN, main), (SECOND, second), (LIST, is_('rp.state', INSIDE))])
    nav = lambda ident: p.settings_page.nav_xml(p, moves[ident])
    start, foot = _start(p)
    note = lambda y: _lines(p, x + 14, y, w - 28, 2 * 46 + 6, '[COLOR FFFFFFFF][B]%s[/B][/COLOR] %s' % (prop('rp.sent'), prop('rp.todo')), p.GREY)
    body = group(start, is_('rp.state', START)) + group(_making(p), is_('rp.state', MAKING))
    body += group(_hero(p, SAVED, 146) + _place(p, nav(PLACE)) + note(Y + 352 + 22), is_('rp.state', SAVED)) + group(_hero(p, FAILED) + note(Y + 206 + 22), is_('rp.state', FAILED))
    body += group(_inside(p), is_('rp.state', INSIDE))
    # one white and one grey button, wherever the page has them: they slide to their place
    spots = {START: foot, SAVED: Y + 352 + 22 + 2 * 46 + 34, FAILED: Y + 206 + 22 + 2 * 46 + 34}
    slides = ''.join('<animation effect="slide" end="0,%d" time="0" condition="%s">Conditional</animation>' % (y, is_('rp.state', s)) for s, y in spots.items())
    buttons = look.button(p, MAIN, x, 0, w, prop('rp.main'), '', 'white', main, nav(MAIN)) + look.button(p, SECOND, x, look.BUTTON + GAP, w, prop('rp.second'), '', 'grey', second, nav(SECOND))
    body += '<control type="group">%s%s</control>' % (slides, buttons)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s: Report a problem (board v1.5/mobile-13), drawn by report_phone_page.py -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s</controls></window>\n'
            % (p.MARKER, BACK, p.backdrop() + body + look.head(p, [(prop('rp.title'), '')], p.settings_page.nav_xml(p, ([], moves[BACK][1])), [('', 'noop')])))


def textures(p):
    return {'rp_edge.png': p.outline(128, 128, 43, 3)}


def files(p):
    """Everything this module draws, for pages.files."""
    out = {p.FOLDER + '/' + WINDOW: page(p).encode()}
    out.update({'extras/portrait/' + name: data for name, data in textures(p).items()})
    return out


# ---- the words ------------------------------------------------------------------------------------------------------------------------------------------------------------------
def words(state, android=False, failing=True, version='1.5', step=0, name='', size='', place='', why=('', '')):
    """Every window property of one state."""
    out = {'rp.state': state, 'rp.title': t('In the file') if state == INSIDE else t('Report a problem')}
    if state == START:
        phone = t('Kodi Reimagined %s and your iPhone')
        out.update({'rp.caption': t('In the file'), 'rp.r0': t('The log'), 'rp.l0': t('What Kodi noted in the last run'), 'rp.r1': t('The version'), 'rp.l1': phone % version,
                    'rp.r2': t('Providers that are failing'), 'rp.l2': t('Names and a plain reason, like \u201cRefused this phone\u201d') if failing else t('None are failing right now'),
                    'rp.box': t('Keys, addresses and titles are left out.'),
                    'rp.boxtext': t('Sign-ins and keys, web addresses, and the titles of films and shows. Nothing is sent from here.'), 'rp.main': t('Make the file')})
    elif state == MAKING:
        out.update({'rp.head': t('Making the file'), 'rp.line': t('A few seconds'), 'rp.step': str(step), 'rp.s0': t('Log collected'), 'rp.s1': t('Taking out keys, addresses and titles'),
                    'rp.s2': t('Packing the file'), 'rp.done': t('done'), 'rp.now': t('now'), 'rp.next': t('next'),
                    'rp.note': t('You can leave this page. The file is saved in the same place either way.')})
    elif state == SAVED:
        out.update({'rp.head': t('Saved'), 'rp.line': '%s \u00b7 %s' % (name, size), 'rp.savedin': t('Saved in'), 'rp.place': place, 'rp.sent': t('Nothing was sent.'),
                    'rp.todo': t('If you want help, send the file yourself.'), 'rp.main': t('Share the file'), 'rp.second': t('See what is in it')})
    elif state == FAILED:
        out.update({'rp.head': t('Could not save the file'), 'rp.line': why[0], 'rp.sent': t('Nothing was sent.'), 'rp.todo': why[1], 'rp.main': t('Try again'), 'rp.second': t('Close')})
    return out


KEYS = tuple(sorted({key for state in STATES for key in words(state)}))

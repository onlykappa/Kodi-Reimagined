"""Play on TV over AirPlay: one card over the paused video from pressing Play on TV until the TV plays, or a problem
with buttons that fix it (owner-approved mockups, 2026-11-08: https://claude.ai/artifact/6rg8jopnvJRVKRUotRgNZM,
boards 1, 2, 3, 5 and 6). It replaces Kodi's generic progress box and OK alerts (owner: "these are uglyy").

- stage_view(stage): the three steps (open the movie, choose your TV, connect and play), which one runs, the bar.
- problem_view(kind, ...): what happened in plain words and the buttons that help (Try again, Pause uploads and try
  again, Open Settings, Keep watching here, Cancel). Each button returns an action word to cast.send_airplay.
- page(): 1080i/IOSAirPlayFlow.xml on Fuse's landscape canvas (Play on TV happens over the video), with Fuse's fonts
  like IOSPlayOnTV.xml. Board 4 (the phone as a remote while the TV plays) needs native pause/seek; not here yet.
- make(xbmc, xbmcgui): the window class; its bar is set through live_window.Guard (ISSUE-123).
"""
WINDOW = 'IOSAirPlayFlow.xml'
BANNER = 'IOSTVBanner.xml'      # ISSUE-345: the slim progress banner at the top (owner-approved mockup C)
BANNER_BAR, BANNER_STOP = 9810, 9811
CARD = 'IOSTVCard.xml'          # ISSUE-747: the card shown once a TV has been chosen (mockup play-on-tv-loader-mockups.html, board 2)
CARD_STOP = 9812
SLOW_AFTER = 20.0               # seconds on the card before the line says the movie is slow to reach the phone (the same words as airplay.SLOW_TEXT's start)
SLOW_WORDS = 'The movie is slow to reach this iPhone'
CLOSE, B1, B2, B3, LINK, BAR = 9500, 9701, 9702, 9703, 9705, 9710
STAGES = ('opening', 'waiting_tv', 'connecting')
STEPS = (('Opening the movie', 'reading its index'), ('Choose your TV', 'in the AirPlay list'),
         ('Connect and play', ''))
ACTIVE = {'opening': ('Opening the movie', 'reading its index'),
          'waiting_tv': ('Choose your TV', 'in the AirPlay list'),
          'connecting': ('Waiting for the TV to start playing', 'up to 15 s')}
DONE = ('Movie opened', 'TV chosen', '')
BAR_PCT = {'opening': 22, 'waiting_tv': 48, 'connecting': 74}
FOOT = {'opening': 'Usually a few seconds. Your downloads keep going, slower.',
        'waiting_tv': 'The TV and this iPhone must be on the same Wi-Fi.',
        'connecting': 'Kodi keeps playing here until the TV starts.'}
TITLES = {'opening': 'Play on TV', 'waiting_tv': 'Choose your TV', 'connecting': 'Connecting to your TV'}


def stage_view(stage, title='', quality='', skipped=(), converting=False, kind='movie', poster=''):
    """Window properties for a running stage. `skipped`: stages this attempt never needs (a direct link opens nothing).
    kind 'episode' says episode, not movie (owner, build 229: "it says reading movie not tv show"); poster is the art
    the card shows (it was never set, so the tile stayed grey)."""
    stage = stage if stage in STAGES else 'opening'
    now = STAGES.index(stage)
    props = {'mode': 'steps', 'title': TITLES[stage], 'sub': ' · '.join(x for x in (title, quality) if x),
             'foot': FOOT[stage], 'bar': str(BAR_PCT[stage]), 'b1.label': '', 'b2.label': '', 'b3.label': '',
             'link.label': '', 'cancel.label': 'Cancel'}
    for n, name in enumerate(STAGES):
        state = 'active' if n == now else 'done' if n < now or name in skipped else 'todo'
        label, note = (ACTIVE[name] if state == 'active' else (DONE[n], '') if state == 'done' else STEPS[n])
        if kind == 'episode':
            label = label.replace('the movie', 'the episode').replace('Movie opened', 'Episode opened')
        if state == 'todo':
            note = ''
        props.update({'step%d.state' % n: state, 'step%d.label' % n: label, 'step%d.note' % n: note,
                      'step%d.number' % n: str(n + 1) if state == 'todo' else ''})
    props['poster'] = poster or ''
    if converting and stage == 'opening':
        # r36: the TV took the sound only; the picture is being converted to H.264 for it.
        props.update({'title': 'Converting the picture for your TV', 'step0.label': 'Converting the picture to H.264',
                      'step0.note': 'your TV cannot show it as it is', 'foot': 'Kodi keeps playing here until the TV starts.'})
    return props


def busy_words(model):
    """'Interstellar is uploading to Google Drive at 0.3 MB/s' from the status model, or '' when nothing moves."""
    for job in (model or {}).get('jobs') or []:
        if job.get('state') in ('running', 'slowed') and job.get('kind') in ('conv', 'repack', 'copy', 'upload', 'down'):
            rate = float(job.get('rate') or 0)
            what = 'is downloading' if job.get('kind') == 'down' else 'is uploading to Google Drive'
            return '%s %s%s' % (job.get('title') or 'A video', what, ' at %.1f MB/s' % (rate / 1048576) if rate else '')
    return ''


STREAM_SIGNS = ('-19601', 'could not open the stream', 'position_slip')
CONNECTION_SIGNS = ('-1004', '-1009', '-1001', 'could not connect to the server', 'the internet connection appears to be offline',
                    'timed out', 'receiver closed', 'connection reset', 'network connection was lost', 'went to sleep',
                    'no usable wi-fi', 'needs wi-fi', 'not on wi-fi')   # build 1373 log: the phone had no Wi-Fi address for 5 s and the card offered another version


def failure_kind(lines, net=None, outcome=''):
    """('stream'|'connection'|'unknown', why) for a send that failed after the TV was asked. 'stream': trying the same stream again cannot work (Apple's player
    could not prepare it, -19601; or the TV took segments and never played, so the picture was the problem). 'connection': the receiver closed, the network was lost,
    the TV slept: the same stream may work again. The stream's signs win: they are specific. Owner log build 1371."""
    text = ' '.join(str(x) for x in (lines or ())).lower()
    for sign in STREAM_SIGNS:
        if sign in text:
            return 'stream', 'the player said %s' % sign
    if net and (net.get('tv_video') or 0) > 0 and outcome in ('failed', 'stopped'):
        return 'stream', 'the TV took %s video segment(s) and never played' % net.get('tv_video')
    for sign in CONNECTION_SIGNS:
        if sign in text:
            return 'connection', 'the log says %s' % sign
    return 'unknown', 'no sign of either'


def problem_view(kind, title='', reason='', busy='', settings=False, failure='', other=False):
    """Window properties for a problem (boards 5 and 6). kind: startup_timeout, slow_source, unreachable, selection_timeout,
    failed, mirroring. Buttons carry their action in '<b>.action'."""
    props = {'mode': 'problem', 'sub': title, 'foot': '', 'bar': '0', 'cancel.label': '', 'check1': '', 'check1.note': '',
             'check2': '', 'b1.label': '', 'b2.label': '', 'b3.label': '', 'link.label': '',
             'b1.action': '', 'b2.action': '', 'b3.action': '', 'link.action': ''}

    def buttons(*pairs, link=None):
        for n, pair in enumerate(pairs, 1):
            props['b%d.label' % n], props['b%d.action' % n] = pair
        if link:
            props['link.label'], props['link.action'] = link

    if kind == 'startup_timeout':
        props.update(title='The movie took too long to open', icon='clock.png')
        if busy:
            props['text'] = 'Your internet is busy: %s. The TV was never asked to connect, so your Wi-Fi and settings are fine.' % busy
            buttons(('Pause uploads and try again', 'pause_retry'), ('Try again', 'retry'), link=('Keep watching here', 'watch'))
        else:
            props['text'] = 'Opening it over your connection took longer than a minute. The TV was never asked to connect, so your Wi-Fi and settings are fine.'
            buttons(('Try again', 'retry'), link=('Keep watching here', 'watch'))
    elif kind == 'unreachable':
        props.update(title="Your TV can't reach this iPhone", icon='wifi.png',
                     text="The movie was ready, but the TV couldn't connect to it.",
                     check1='Local Network is on for Kodi', check2='The TV and this iPhone are on the same Wi-Fi')
        props['check1.note'] = 'Settings › Kodi'
        if settings:
            buttons(('Open Settings', 'settings'), ('Try again', 'retry'), ('Cancel', 'watch'))
        else:
            buttons(('Try again', 'retry'), ('Cancel', 'watch'))
    elif kind == 'slow_source':
        # r38 (owner, build 201: "port the wifi card"; uploads keep going in the background, so no pause button).
        props.update(title='The movie took too long to load', icon='wifi.png')
        props['text'] = ("The TV connected, but reading the movie from Drive took too long for playback to start.%s "
                         "Try again to reconnect to the movie." % (' %s at the same time.' % busy if busy else ''))
        buttons(('Try again', 'retry'), link=('Keep watching here', 'watch'))
    elif kind == 'too_slow':
        # Owner, 2026-12-05 (log d4a26dc8): a 20 GB 4K film at 0.3-1 MB/s played 30 seconds and failed; say so before the TV is asked.
        props.update(title="This version is too slow to cast", icon='wifi.png', text=reason)
        buttons(('Cast anyway', 'go'), link=('Keep watching here', 'watch'))
    elif kind == 'selection_timeout':
        props.update(title='No TV was chosen', icon='tv.png', text='Choose a TV in the AirPlay list to play there.')
        buttons(('Try again', 'retry'), link=('Keep watching here', 'watch'))
    elif kind == 'mirroring':
        props.update(title="AirPlay can't send this video", icon='tv.png', text=reason)
        buttons(('OK', 'watch'))
    else:
        props.update(title="AirPlay couldn't play this", icon='triangle-exclamation.png', text=reason or 'The TV did not answer.')
        # A stream-specific failure is not fixed by the same stream: the main button finds another version (`other`: the title is known, so the chooser can open for it).
        if other and failure == 'stream':
            buttons(('Find another version', 'other_version'), link=('Keep watching here', 'watch'))
        elif other and failure == 'unknown':
            buttons(('Find another version', 'other_version'), ('Try again', 'retry'), link=('Keep watching here', 'watch'))
        else:
            buttons(('Try again', 'retry'), link=('Keep watching here', 'watch'))
    props['size'] = 'long' if props['check1'] else 'mid' if props['link.label'] else 'short'
    props['layout'] = card_layout(props)
    return props


# Owner (2026-12-06): "i approve the new 3abc cards" (docs/design/play-on-tv-round2-mockups.html, board 2). The card is
# centred: a round orange icon, the title, a short grey line, then full-width capsules, one white main button. Kodi cannot
# size a card to its text, so one card is drawn per button set and number of text lines; `layout` names the one to show.
CARD_W, CARD_PAD, CARD_CHARS = 1300, 64, 50   # CARD_CHARS: characters per line, kept low so text never runs out of its box


def card_layout(props):
    """'<set><lines>': the button set (solo, link, stack, checks) and how many lines the text needs (1 to 4)."""
    base = ('checks' if props.get('check1') else 'stack' if props.get('b2.label') and props.get('link.label')
            else 'link' if props.get('link.label') else 'solo')
    lines = min(2 if base == 'checks' else 4, max(1, -(-len(str(props.get('text') or '')) // CARD_CHARS)))   # the checklist card has room for two
    return '%s%d' % (base, lines)


# Owner screenshot IMG_0156 (log a83e06c7): the problem card opened after the video had been closed, so Kodi drew the
# landscape (1080i) card on the upright screen: stretched, capsules turned into ovals, the title cut off. With no video
# on screen the problem is asked in the portrait choice sheet instead (choice_sheet.py, the app's own bottom sheet).
GLYPHS = {'go': ('tv.png', 'FF0A84FF'), 'retry': ('arrow-rotate-right.png', 'FF0A84FF'), 'pause_retry': ('pause.png', 'FFFF9F0A'),
          'settings': ('gear.png', 'FF8E8E93'), 'watch': ('mobile-screen.png', 'FF8E8E93')}


def _split(text):
    """(first sentence, the rest) of a problem's text."""
    text = str(text or '').strip()
    cut = text.find('. ')
    return (text, '') if cut < 0 else (text[:cut + 1], text[cut + 2:].strip())


def sheet_spec(props):
    """(choice_sheet spec, the action of each row) for problem_view's properties. Cancel / Back means 'watch'."""
    first, rest = _split(props.get('text'))
    checks = [c + (' (%s)' % props['%s.note' % k] if props.get('%s.note' % k) else '')
              for k in ('check1', 'check2') for c in [props.get(k)] if c]
    foot = ' '.join(x for x in (rest, ('Check: ' + '; '.join(checks) + '.') if checks else '') if x)
    rows, actions = [], []
    for n in (1, 2, 3):
        label, action = props.get('b%d.label' % n), props.get('b%d.action' % n)
        if label and action != 'watch':
            glyph, tint = GLYPHS.get(action, GLYPHS['retry'])
            rows.append({'label': label, 'glyph': glyph, 'tint': tint})
            actions.append(action)
    spec = {'heading': props.get('title') or 'Play on TV', 'sub': first, 'rows': rows, 'foot': foot,
            # No video on screen, so not "Keep watching here".
            'button': next((props.get('b%d.label' % n) for n in (1, 2, 3) if props.get('b%d.action' % n) == 'watch'), '')
            or ('Not now' if props.get('link.label') else 'Cancel')}
    return spec, actions


# --- layout (Fuse 1920x1080 landscape canvas; 1 pt of the approved boards = 2.687 units) ---------------------------
W, PAD = 1500, 54
MEDIA, ICONS = 'special://skin/extras/portrait/', 'special://skin/extras/icons/'
GREEN, BLUE, GREY, WHITE, SURF2, SURF3, SURF1 = 'FF30D158', 'FF0A84FF', '99EBEBF5', 'FFFFFFFF', 'FF2C2C2E', 'FF48484A', 'FF1C1C1E'
HEIGHTS = {'steps': 770, 'short': 560, 'mid': 680, 'long': 820}


def _p(key):
    return '$INFO[Window().Property(%s)]' % key


def _has(key):
    return '!String.IsEmpty(Window().Property(%s))' % key


def _is(key, value):
    return 'String.IsEqual(Window().Property(%s),%s)' % (key, value)


def _img(x, y, w, h, tex, color=WHITE, extra='', border=''):
    return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
            '<texture%s colordiffuse="%s">%s</texture>%s</control>'
            % (x, y, w, h, ' border="%s"' % border if border else '', color, tex, extra))


def _lab(x, y, w, h, text, font, color=WHITE, align='left', extra=''):
    return ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font>'
            '<textcolor>%s</textcolor><align>%s</align><aligny>center</aligny><scroll>false</scroll><label>%s</label>%s</control>'
            % (x, y, w, h, font, color, align, text, extra))


def _box(x, y, w, h, text, font, color=GREY):
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font>'
            '<textcolor>%s</textcolor><autoscroll>false</autoscroll><label>%s</label></control>' % (x, y, w, h, font, color, text))


def _capsule(ident, w, label, primary, cond, extra='', h=129):
    fill, text = (WHITE, 'FF000000') if primary else (SURF3, WHITE)
    pill = 'pill_128.png' if h >= 128 else 'pill_96.png'   # a cut-down border would point the round ends
    return ('<control type="button" id="%d"><width>%d</width><height>%d</height><label>%s</label><font>font_main_bold</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturenofocus border="%d" colordiffuse="%s">%s%s</texturenofocus>'
            '<texturefocus border="%d" colordiffuse="%s">%s%s</texturefocus><visible>%s</visible>%s</control>'
            % (ident, w, h, label, text, text, min(64, h // 2) if h >= 128 else 48, fill, MEDIA, pill, min(64, h // 2) if h >= 128 else 48, 'FFD1D1D6' if primary else 'FF5A5A5E', MEDIA, pill, cond, extra))


def _step(n, y):
    key = 'step%d.' % n
    state = lambda s: '<visible>%s</visible>' % _is(key + 'state', s)
    icon = (_img(PAD, y, 65, 65, MEDIA + 'dot.png', GREEN, state('done')) +
            _img(PAD + 8, y + 8, 50, 50, ICONS + 'check.png', 'FF000000', state('done')) +
            _img(PAD, y, 65, 65, MEDIA + 'ring.png', BLUE, state('active') +
                 '<animation effect="rotate" end="-360" center="auto" time="900" loop="true" reversible="false" condition="true">Conditional</animation>') +
            _img(PAD, y, 65, 65, MEDIA + 'ring.png', '4DEBEBF5', state('todo')) +
            _lab(PAD, y, 65, 65, _p(key + 'number'), 'font_mini_bold', GREY, 'center', state('todo')))
    label = (_lab(PAD + 97, y, W - 2 * PAD - 97 - 330, 65, _p(key + 'label'), 'font_main_bold', WHITE, 'left', state('active')) +
             _lab(PAD + 97, y, W - 2 * PAD - 97 - 330, 65, _p(key + 'label'), 'font_main', GREY, 'left',
                  '<visible>!%s</visible>' % _is(key + 'state', 'active')) +
             _lab(W - PAD - 320, y, 320, 65, _p(key + 'note'), 'font_mini', GREY, 'right'))
    return icon + label


CARD_LINE = 54   # height of one line of the card's text


def _card(base, lines, close_button):
    """One card (see card_layout): its height, then the group that draws it at its own height, centred on the screen."""
    inner, y = CARD_W - 2 * CARD_PAD, 52
    parts = [_img((CARD_W - 120) // 2, y, 120, 120, MEDIA + 'dot.png', '29FF9F0A'),
             _img((CARD_W - 68) // 2, y + 26, 68, 68, ICONS + _p('icon'), 'FFFF9F0A', '<aspectratio>keep</aspectratio>')]
    y += 146
    parts.append(_lab(CARD_PAD, y, inner, 64, _p('title'), 'font_head_bold', WHITE, 'center'))
    y += 78
    parts.append('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>font_main</font>'
                 '<textcolor>%s</textcolor><align>center</align><autoscroll>false</autoscroll><label>%s</label></control>'
                 % (CARD_PAD + 30, y, inner - 60, lines * CARD_LINE, GREY, _p('text')))
    y += lines * CARD_LINE
    nav = lambda up, down, left='', right='': ('<onup>%d</onup><ondown>%d</ondown>' % (up, down) +
                                              ('<onleft>%d</onleft>' % left if left else '') + ('<onright>%d</onright>' % right if right else ''))
    at = lambda x, top, control: '<control type="group"><left>%d</left><top>%d</top>%s</control>' % (x, top, control)
    link = base in ('link', 'stack')
    if base == 'checks':
        y += 24
        row = lambda top, h, n: (_img(34, top + (h - 56) // 2, 56, 56, MEDIA + 'ring.png', '66EBEBF5') +
                                 _lab(122, top + 10, inner - 140, 52, _p('check%d' % n), 'font_main', WHITE, 'left', '<visible>%s</visible>' % _has('check%d.note' % n)) +
                                 _lab(122, top, inner - 140, h, _p('check%d' % n), 'font_main', WHITE, 'left', '<visible>String.IsEmpty(Window().Property(check%d.note))</visible>' % n) +
                                 _lab(122, top + 60, inner - 140, 40, _p('check%d.note' % n), 'font_mini', GREY, 'left', '<visible>%s</visible>' % _has('check%d.note' % n)))
        panel = ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>230</height>' % (CARD_PAD, y, inner) +
                 _img(0, 0, inner, 230, MEDIA + 'row_only.png', SURF1, border='43') + row(0, 114, 1) +
                 _img(122, 114, inner - 158, 3, MEDIA + 'white.png', '1FEBEBF5') + row(116, 114, 2) + '</control>')
        parts.append(panel)
        y += 230
    y += 34
    down = LINK if link else B2 if base in ('checks',) else B1
    parts.append(at(CARD_PAD, y, _capsule(B1, inner, _p('b1.label'), True, _has('b1.label'),
                                          nav(CLOSE, B2 if base in ('stack', 'checks') else LINK if link else B1))))
    y += 129
    if base == 'stack':
        y += 20
        parts.append(at(CARD_PAD, y, _capsule(B2, inner, _p('b2.label'), False, _has('b2.label'), nav(B1, LINK))))
        y += 129
    if base == 'checks':
        y += 20
        half = (inner - 20) // 2
        parts.append(at(CARD_PAD, y, _capsule(B2, half, _p('b2.label'), False, _has('b2.label'), nav(B1, B2, '', B3))))
        parts.append(at(CARD_PAD + half + 20, y, _capsule(B3, half, _p('b3.label'), False, _has('b3.label'), nav(B1, B3, B2, ''))))
        y += 129
    if link:
        y += 8
        parts.append(at(CARD_PAD, y, '<control type="button" id="%d"><width>%d</width><height>118</height><label>%s</label><font>font_main_bold</font>'
                        '<textcolor>FF4FA8FF</textcolor><focusedcolor>FFFFFFFF</focusedcolor><align>center</align><aligny>center</aligny>'
                        '<texturefocus border="30" colordiffuse="26FFFFFF">%sround_s.png</texturefocus><texturenofocus />%s<visible>%s</visible></control>'
                        % (LINK, inner, _p('link.label'), MEDIA, nav(B2 if base == 'stack' else B1, LINK), _has('link.label'))))
        y += 118
    height = y + 30
    parts.insert(0, _img(0, 0, CARD_W, height, MEDIA + 'row_only.png', SURF2, border='43'))
    parts.append(close_button(CLOSE, CARD_W - 118 - 12, 12, '<ondown>%d</ondown>' % B1, size=118))
    top = (1080 - height) // 2
    return height, ('<control type="group"><visible>%s</visible><left>0</left><top>%d</top><width>%d</width><height>%d</height>%s</control>'
                    % (_is('layout', '%s%d' % (base, lines)), top, CARD_W, height, ''.join(parts)))


def _problem_cards(close_button):
    return ''.join(_card(base, lines, close_button)[1] for base in ('solo', 'link', 'stack', 'checks') for lines in ((1, 2) if base == 'checks' else (1, 2, 3, 4)))



def page(close_button):
    steps_body = (
        _img(0, 0, W, HEIGHTS['steps'], MEDIA + 'row_only.png', SURF2, border='43') +
        _img(PAD, PAD, 107, 161, MEDIA + 'white.png', 'FF3A3A3C') +
        _img(PAD, PAD, 107, 161, _p('poster'), WHITE, '<aspectratio>scale</aspectratio>') +
        _lab(PAD + 139, PAD + 20, W - 2 * PAD - 139 - 150, 64, _p('title'), 'font_head_bold') +
        _lab(PAD + 139, PAD + 88, W - 2 * PAD - 139 - 150, 50, _p('sub'), 'font_mini', GREY) +
        ''.join(_step(n, 270 + n * 92) for n in range(3)) +
        '<control type="progress" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>11</height>'
        '<texturebg border="5" colordiffuse="FF3A3A3C">%spill11.png</texturebg><midtexture border="5" colordiffuse="%s">%spill11.png</midtexture>'
        '<lefttexture /><righttexture /><overlaytexture /></control>' % (BAR, PAD, 560, W - 2 * PAD, MEDIA, BLUE, MEDIA) +
        _lab(PAD, 602, W - 2 * PAD - 360, 129, _p('foot'), 'font_mini', GREY) +
        '<control type="group"><left>%d</left><top>602</top>' % (W - PAD - 320) +
        _capsule(9704, 320, _p('cancel.label'), False, _has('cancel.label'), '<onup>%d</onup>' % CLOSE) + '</control>')
    problem = _problem_cards(close_button)
    anim = ('<animation effect="zoom" start="94" end="100" center="auto" time="220" tween="back" easing="out">WindowOpen</animation>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>'
            '<animation effect="fade" start="100" end="0" time="120">WindowClose</animation>')
    body = (
        _img(0, 0, 1920, 1080, MEDIA + 'white.png', '8C000000').replace('<width>1920</width>', '<width>100%</width>') +
        '<control type="group"><visible>%s</visible><centerleft>50%%</centerleft><top>130</top><width>%d</width>' % (_is('mode', 'steps'), W) + anim +
        steps_body + close_button(CLOSE, W - PAD - 118, 40, size=118) + '</control>' +
        '<control type="group"><visible>%s</visible><centerleft>50%%</centerleft><top>0</top><width>%d</width><height>1080</height>' % (_is('mode', 'problem'), CARD_W) +
        anim + problem + '</control>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Play on TV flow (owner-approved boards 1-3, 5, 6) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>\n' % (B1, body))


# ISSUE-345 (owner, log 53a92f39 and a83e06c7: Play on TV pressed again and again while nothing showed; owner-approved
# mockup C, docs/design/play-on-tv-connecting-mockups.html): one slim banner at the top of the video from the moment a TV
# is picked until the TV plays: the step, a thin bar and Stop; then "Playing on your TV" for two seconds.
BANNER_STEPS = {
    'opening': ('Getting the video ready for your TV', 'Step 1 of 3 · usually a few seconds'),
    'converting': ('Converting the picture for your TV', 'Step 1 of 3 · this video needs it'),
    'waiting_tv': ('Choose your TV in the AirPlay list', 'Step 2 of 3 · on the same Wi-Fi as this iPhone'),
    'connecting': ('Waiting for your TV to start playing', 'Step 3 of 3 · up to 15 s'),
}


# Owner (2026-11-16, build 544: "slow to prepare ... make a progress bar showing progress when it's preparing TV"; build 549: "it gets to about 50% then immediately
# plays"): the bar follows the whole wait, not each step. It climbs on one smooth curve that is tuned to how long this phone's last starts took (a repeat cast
# is about 6 s, a first 4K cast from Drive about 25 s), is lifted to the native phase's floor when the work is ahead of the curve (reading the video, first
# seconds ready, the TV connecting), never goes back, and stays under 97 % until the TV plays, when the banner fills it and then says "Playing on your TV".
# These are estimates: the native side reports no percentage.
EXPECTED = 14.0   # seconds a start is assumed to take until a real one has been measured
PHASE_FLOOR = {'inspecting': 15, 'ready': 40, 'connecting': 70, 'playing': 90}
GROUP_FLOOR = {'waiting_tv': 35, 'connecting': 70}
PHASE_WORDS = {'opening': 'Opening the video', 'inspecting': 'Reading the video', 'ready': 'Getting the first seconds ready'}


def progress_pct(elapsed, phase='', group='', last=0, expected=EXPECTED):
    """The bar's percent after `elapsed` seconds of the start: a smooth curve (about 80 % after `expected` seconds), lifted to the phase's floor, never below `last`, under 97."""
    import math
    expected = min(60.0, max(3.0, float(expected or EXPECTED)))
    value = 92.0 * (1 - math.exp(-max(0.0, float(elapsed)) / (expected / 2.2)))
    value = max(value, PHASE_FLOOR.get(phase, 0), GROUP_FLOOR.get(group, 0), last)
    return int(round(min(97.0, value)))


def next_expected(measured, previous=EXPECTED):
    """What the next start is expected to take: this start's real time, blended with the one before (one odd start does not swing it)."""
    try:
        measured = float(measured)
    except (TypeError, ValueError):
        return previous
    return round(min(60.0, max(3.0, 0.6 * measured + 0.4 * previous)), 1)


def banner_view(stage, converting=False, tv='', phase=''):
    """Properties of the banner for a running step. tv: a TV's own player (Roku, DLNA, Chromecast) by name: two steps,
    no AirPlay list to choose from."""
    key = 'converting' if converting and stage == 'opening' else stage if stage in BANNER_STEPS else 'opening'
    title, sub = BANNER_STEPS[key]
    if tv:   # the name goes on the smaller line: in the title a long Roku name was cut off (landscape rig)
        if key == 'connecting':
            sub = 'Step 2 of 2 · %s' % tv
        else:
            sub = sub.replace('Step 1 of 3', 'Step 1 of 2')
    if key in ('opening', 'converting') and phase in PHASE_WORDS:   # what the first step is doing now, in place of "usually a few seconds"
        sub = '%s · %s' % (sub.split(' · ')[0], PHASE_WORDS[phase])
    return {'title': title, 'sub': sub, 'bar': str(progress_pct(0, '', stage if stage in GROUP_FLOOR else '')), 'icon': 'tv.png', 'tint': '380A84FF',
            'stop': 'Stop', 'done': ''}


def banner_done(at=None, tv=''):
    """'Playing on your TV · From 27:03' with a green tick, no bar and no Stop."""
    sub = ''
    if at:
        at = int(at)
        sub = 'From %d:%02d:%02d' % (at // 3600, at // 60 % 60, at % 60) if at >= 3600 else 'From %d:%02d' % (at // 60, at % 60)
    sub = ' · '.join(x for x in (tv, sub) if x)
    return {'title': 'Playing on your TV', 'sub': sub, 'bar': '', 'icon': 'check.png', 'tint': '3830D158', 'stop': '', 'done': '1'}


def banner_page():
    """1080i/IOSTVBanner.xml: a modeless strip at the top of the landscape video (Fuse's 1920 canvas, centred)."""
    BW, BH = 1180, 196
    text_w = BW - 156 - 240
    body = ('<control type="group"><centerleft>50%%</centerleft><top>28</top><width>%d</width><height>%d</height>' % (BW, BH) +
            '<animation effect="slide" start="0,-240" end="0,0" time="220" tween="cubic" easing="out">WindowOpen</animation>'
            '<animation effect="fade" start="100" end="0" time="160">WindowClose</animation>' +
            _img(0, 0, BW, BH, MEDIA + 'row_only.png', 'F21C1C1E', border='43') +
            _img(34, (BH - 96) // 2, 96, 96, MEDIA + 'round_s.png', _p('tint'), border='24') +
            _img(54, (BH - 96) // 2 + 20, 56, 56, ICONS + _p('icon'), WHITE, '<aspectratio>keep</aspectratio>') +
            '<control type="group"><visible>%s</visible>' % _has('bar') +
            _lab(156, 30, text_w, 62, _p('title'), 'font_main_bold') +
            _lab(156, 92, text_w, 46, _p('sub'), 'font_mini', GREY) +
            '<control type="progress" id="%d"><left>156</left><top>148</top><width>%d</width><height>11</height>'
            '<texturebg border="5" colordiffuse="FF3A3A3C">%spill11.png</texturebg><midtexture border="5" colordiffuse="%s">%spill11.png</midtexture>'
            '<lefttexture /><righttexture /><overlaytexture /></control></control>' % (BANNER_BAR, text_w, MEDIA, BLUE, MEDIA) +
            '<control type="group"><visible>%s</visible>' % _has('done') +
            _lab(156, 44, BW - 190, 62, _p('title'), 'font_main_bold') +
            _lab(156, 104, BW - 190, 46, _p('sub'), 'font_mini', GREY) + '</control>' +
            # 100 px is about 45 pt on the phone: the mockup's small capsule, still over the 44 pt touch minimum.
            '<control type="group"><left>%d</left><top>%d</top>' % (BW - 214, (BH - 100) // 2) +
            _capsule(BANNER_STOP, 180, _p('stop'), False, _has('stop'), h=100).replace('<textcolor>FFFFFFFF</textcolor>', '<textcolor>FFFF453A</textcolor>', 1) +
            '</control></control>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Play on TV progress banner (mockup C, ISSUE-345) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>\n' % (BANNER_STOP, body))


# ISSUE-747 (owner, 2026-12-09, mockup board 2: "make it only show once a tv has been chosen on apple tv, bc it already loads when i press airplay"): a ring card over the
# video from the moment a TV is picked in Apple's list until it plays. Never while the list is open. The ring spins (the native side reports no percentage), three dots
# say which of the three steps runs, one plain line says what is happening. Stop is a neutral capsule.
CARD_STEPS = {'opening': ('Getting the movie ready', 1), 'inspecting': ('Getting the movie ready', 1), 'ready': ('Getting the first seconds ready', 2),
              'connecting': ('Waiting for the TV to start playing', 3)}


def card_view(phase='', tv='', slow=False, elapsed=0, read=None):
    """Properties of the card for the native phase ('' before the native side says one). `slow`: the card has been up for SLOW_AFTER seconds.
    ISSUE-769 (owner, build 1349): the line never changed and the slow words replaced what was really happening. `sub` now always says what the
    phone is doing, `note` says which step of 3 and how long it has taken, and the slow words join the note instead of replacing the step.
    `read`: (bytes here, bytes wanted) while the phone reads ahead. Build 1410 stood at "0 s" the whole time: now the number rises, or the line says who is waited for."""
    words, step = CARD_STEPS.get(phase, CARD_STEPS['opening'])
    note = 'Step %d of 3 \u00b7 %d s' % (step, max(0, int(elapsed)))
    if read and read[1] and read[0] >= 209715:
        note = '%s \u00b7 %.1f of %.0f MB' % (note, read[0] / 1048576, read[1] / 1048576)
    elif read and elapsed >= 3:
        note = "%s \u00b7 waiting for the movie's server" % note
    elif slow:
        note = '%s \u00b7 slow to reach this iPhone' % note
    return {'title': 'Connecting to %s' % (tv or 'your TV'), 'sub': words, 'note': note, 'dot1': '1' if step >= 1 else '', 'dot2': '1' if step >= 2 else '', 'dot3': '1' if step >= 3 else '',
            'stop': 'Stop', 'done': ''}


def card_done(at=None, tv=''):
    """'Playing on your TV' with the ring closed and green; no dots, no Stop."""
    sub = ''
    if at:
        at = int(at)
        sub = 'From %d:%02d:%02d' % (at // 3600, at // 60 % 60, at % 60) if at >= 3600 else 'From %d:%02d' % (at // 60, at % 60)
    return {'title': 'Playing on %s' % (tv or 'your TV'), 'sub': sub, 'note': '', 'dot1': '', 'dot2': '', 'dot3': '', 'stop': '', 'done': '1'}


def card_page():
    """1080i/IOSTVCard.xml: a centred card on Fuse's 1920 canvas (the mockup's 940 wide), modeless over the landscape video."""
    CW, CH = 940, 700
    ring = 200
    rx = (CW - ring) // 2
    spin = ('<control type="image"><left>%d</left><top>72</top><width>%d</width><height>%d</height><visible>%s</visible><texture colordiffuse="%s">%sqc_arc.png</texture>'
            '<animation effect="rotate" end="-360" center="auto" time="1100" tween="linear" loop="true" reversible="false" condition="true">Conditional</animation></control>'
            % (rx, ring, ring, '!' + _has('done')[1:], BLUE, MEDIA))
    track = _img(rx, 72, ring, ring, MEDIA + 'qc_track.png', '40FFFFFF').replace('<visible>', '<visible>')
    done_ring = ('<control type="image"><left>%d</left><top>72</top><width>%d</width><height>%d</height><visible>%s</visible><texture colordiffuse="%s">%sqc_track.png</texture></control>'
                 % (rx, ring, ring, _has('done'), GREEN, MEDIA))
    glyph_tv = '<control type="group"><visible>%s</visible>%s</control>' % ('!' + _has('done')[1:], _img(rx + 58, 130, 84, 84, ICONS + 'tv.png', WHITE, '<aspectratio>keep</aspectratio>'))
    glyph_ok = '<control type="group"><visible>%s</visible>%s</control>' % (_has('done'), _img(rx + 52, 124, 96, 96, ICONS + 'check.png', GREEN, '<aspectratio>keep</aspectratio>'))
    dots = ''
    for i in range(3):
        x = CW // 2 - 40 + i * 40
        dots += ('<control type="group"><visible>%s</visible>' % _has('dot1') +
                 _img(x, 520, 14, 14, MEDIA + 'pill11.png', '40FFFFFF', border='5') +
                 '<control type="group"><visible>%s</visible>%s</control></control>' % (_has('dot%d' % (i + 1)), _img(x, 520, 14, 14, MEDIA + 'pill11.png', WHITE, border='5')))
    body = ('<control type="group"><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>' % (CW, CH) +
            '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation><animation effect="fade" start="100" end="0" time="160">WindowClose</animation>' +
            _img(0, 0, CW, CH, MEDIA + 'qc_card.png', 'F51C1C1E', border='96') + track + spin + done_ring + glyph_tv + glyph_ok +
            _lab(40, 300, CW - 80, 70, _p('title'), 'font_main_bold', WHITE, 'center') +
            _lab(40, 376, CW - 80, 56, _p('sub'), 'font_mini', GREY, 'center') +
            _lab(40, 440, CW - 80, 50, _p('note'), 'font_mini', GREY, 'center', '<visible>%s</visible>' % _has('note')) + dots +
            '<control type="group"><left>%d</left><top>%d</top>' % ((CW - 220) // 2, 566) +
            _capsule(CARD_STOP, 220, _p('stop'), False, _has('stop'), h=96) + '</control></control>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Play on TV connecting card (ISSUE-747, mockup board 2) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>\n' % (CARD_STOP, body))


def make_card(xbmc, xbmcgui, on_stop):
    """The card's window class (modeless: show() never blocks the start). on_stop() runs when Stop is tapped."""
    import live_window

    class Card(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.guard = live_window.Guard(self)
            for k, v in getattr(self, 'props', {}).items():
                self.setProperty(k, v)

        def apply(self, props):
            self.props = dict(getattr(self, 'props', {}), **props)
            for k, v in props.items():
                self.setProperty(k, v)

        def onClick(self, control):
            if control == CARD_STOP and getattr(self, 'props', {}).get('stop'):
                on_stop()

        def onAction(self, action):
            pass   # Back and other keys go to the video under it; only Stop stops

        def finish(self):
            if hasattr(self, 'guard'):
                self.guard.close()
            else:
                self.close()

    return Card


def make_banner(xbmc, xbmcgui, on_stop):
    """The banner's window class (shown with show(): it never blocks the start). on_stop() runs when Stop is tapped."""
    import live_window

    class Banner(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.guard = live_window.Guard(self)
            for k, v in getattr(self, 'props', {}).items():
                self.setProperty(k, v)
            try:
                self.getControl(BANNER_BAR).setPercent(float(getattr(self, 'props', {}).get('bar') or 0))
            except Exception:
                pass

        def apply(self, props):
            self.props = dict(getattr(self, 'props', {}), **props)
            for k, v in props.items():
                self.setProperty(k, v)
            if hasattr(self, 'guard') and props.get('bar'):
                self.guard.percent(BANNER_BAR, props.get('bar'))

        def onClick(self, control):
            if control == BANNER_STOP and getattr(self, 'props', {}).get('stop'):
                on_stop()

        def onAction(self, action):
            pass   # Back and other keys go to the video under it; only Stop stops

        def finish(self):
            if hasattr(self, 'guard'):
                self.guard.close()
            else:
                self.close()

    return Banner


def make(xbmc, xbmcgui):
    """The window class (modeless while the attempt runs; choice() waits for a button)."""
    import live_window

    class Flow(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.guard = live_window.Guard(self)
            self.chosen = ''
            self.props = getattr(self, 'props', {})
            for k, v in self.props.items():
                self.setProperty(k, v)
            try:   # onInit runs on Kodi's side while the window opens: safe without the guard
                self.getControl(BAR).setPercent(float(self.props.get('bar') or 0))
            except Exception:
                pass

        def apply(self, props):
            self.props = dict(getattr(self, 'props', {}), **props)
            for k, v in props.items():
                self.setProperty(k, v)
            if hasattr(self, 'guard'):
                self.guard.percent(BAR, props.get('bar') or 0)
            if props.get('mode') == 'problem':
                try:
                    self.setFocusId(B1)
                except Exception:
                    pass

        def canceled(self):
            return getattr(self, 'chosen', '') in ('cancel', 'watch')

        def onClick(self, control):
            key = {B1: 'b1', B2: 'b2', B3: 'b3', LINK: 'link'}.get(control)
            if key:
                self.chosen = self.props.get(key + '.action') or 'watch'
            elif control in (CLOSE, 9704):
                self.chosen = 'cancel'

        def onAction(self, action):
            if action.getId() in (9, 10, 92, 110):
                self.chosen = 'cancel'

        def choice(self, monitor):
            while not self.chosen and not monitor.waitForAbort(0.15):
                pass
            return self.chosen or 'cancel'

        def finish(self):
            if hasattr(self, 'guard'):
                self.guard.close()
            else:
                self.close()

    return Flow

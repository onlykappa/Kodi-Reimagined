"""The sign-in pages for Google Drive and Trakt, drawn in the app's style (owner-approved docs/design/sign-in-pages-mockups.html, 2026-11-29).

Both add-ons draw their own plain dialog (Drive: a teal box with a QR code; Trakt: a code on a grey card). The same sheet replaces them:
a tile, "Sign in to <name>", what is happening, YOUR CODE in big letters with the time left, Open link (the main button: no typing,
no scanning), Remind me later, Cancel, and one line under them. The add-on's own code feeds it through window properties
(KodiIOS.code, KodiIOS.expires, KodiIOS.link). The XML goes in the add-on's `portrait` skin folder, which Kodi picks on this phone's
1080 x 2090 screen; the add-on's landscape file stays for any other screen.
"""
from reimagined_words import t
TINT_DRIVE = 'FF1A9E5C'
TINT_TRAKT = 'FFED1C24'

DRIVE = {'file': 'IOSSignInDrive.xml', 'icon': 'cloud.png', 'tint': TINT_DRIVE, 'title': 'Sign in to Google Drive',
         'sub': 'Google asked for a new sign-in. It takes about a minute.',
         'foot': 'Open link opens Safari to sign in. Come back to Kodi afterwards.',
         'open': 1004, 'later': 1005, 'cancel': 1003, 'new': 1006, 'hold': True, 'hidden': ('label', 1000), 'extra': (('image', 1001), ('textbox', 1002))}
TRAKT = {'file': 'IOSSignInTrakt.xml', 'icon': 'circle-check.png', 'tint': TINT_TRAKT, 'title': 'Sign in to Trakt',
         'sub': 'Trakt needs you to link this phone.', 'sub_pc': 'Trakt needs you to link this PC.',
         'foot': 'Open link opens trakt.tv/activate. Enter the code there if it asks.',
         'open': 207, 'later': 201, 'cancel': 206, 'new': 208,
         'new_action': 'Action(PreviousMenu)|AlarmClock(trakt,RunScript(script.trakt,action=auth_info),00:02,silent)', 'hidden': ('label', 203), 'extra': (('label', 205),), 'code_control': 204,
         'expires': 'The code works for 10 minutes.', 'open_action': 'RunScript(service.kodi.ios.bootstrap,open_url,url=https://trakt.tv/activate)',
         'cancel_action': 'Action(PreviousMenu)'}

# AllDebrid and TorBox (owner-approved docs/design/debrid-signin-mockups.html, 2026-12-06, screens 2-3): the same sheet with Open link and a grey Cancel capsule only.
# signin_sheet.py opens it and feeds KodiIOS.code / KodiIOS.expires; the service's own code decides what a tap does.
DEBRID_SIGNIN = {'file': 'IOSSignInAllDebrid.xml', 'icon': 'cloud-arrow-down.png', 'tint': 'FFE8A317', 'title': 'Sign in to AllDebrid', 'simple': True,
                 'sub': 'Enter the code at alldebrid.com/pin on any device.', 'foot': 'Open link opens AllDebrid in Safari. Come back to Kodi afterwards.',
                 'open': 1004, 'later': 1005, 'cancel': 1003, 'new': 1006, 'hidden': ('label', 1000), 'extra': ()}
TORBOX_SIGNIN = {'file': 'IOSSignInTorBox.xml', 'icon': 'box.png', 'tint': 'FF3FB950', 'title': 'Sign in to TorBox', 'simple': True,
                 'sub': 'Enter the code at tor.box/link on any device.', 'foot': 'Open link opens TorBox in Safari. Come back to Kodi afterwards.',
                 'open': 1004, 'later': 1005, 'cancel': 1003, 'new': 1006, 'hidden': ('label', 1000), 'extra': ()}
REALDEBRID_SIGNIN = {'file': 'IOSSignInRealDebrid.xml', 'icon': 'bolt.png', 'tint': 'FF5E5CE6', 'title': 'Sign in to Real-Debrid', 'simple': True, 'copy': True,
                     'sub': 'Enter the code at real-debrid.com/device on any device.', 'foot': 'Open link opens Real-Debrid in Safari. Come back to Kodi afterwards.',
                     'open': 1004, 'later': 1005, 'cancel': 1003, 'new': 1006, 'hidden': ('label', 1000), 'extra': ()}
PREMIUMIZE_SIGNIN = {'file': 'IOSSignInPremiumize.xml', 'icon': 'star.png', 'tint': 'FFFF375F', 'title': 'Sign in to Premiumize', 'simple': True, 'copy': True,
                     'sub': 'Enter the code at premiumize.me/device on any device.', 'foot': 'Open link opens Premiumize in Safari. Come back to Kodi afterwards.',
                     'open': 1004, 'later': 1005, 'cancel': 1003, 'new': 1006, 'hidden': ('label', 1000), 'extra': ()}

# Simkl (owner-approved docs/design/simkl-mockups.html, screen 2, 2026-12-22): the same code sheet as Real-Debrid; the tile is a light grey square with a black S ('letter').
SIMKL_SIGNIN = {'file': 'IOSSignInSimkl.xml', 'icon': 'tv.png', 'tint': 'FFD1D1D6', 'letter': 'S', 'title': 'Sign in to Simkl', 'simple': True, 'copy': True,
                'sub': 'Enter the code at simkl.com/pin on any device.', 'sub_pc': 'Enter the code at simkl.com/pin on your phone or computer.',
                'foot': 'Open link opens Simkl in Safari. Come back to Kodi afterwards.',
                'open': 1004, 'later': 1005, 'cancel': 1003, 'new': 1006, 'hidden': ('label', 1000), 'extra': ()}

SHEET_H = 1370
SIDE = 54


def window(p, spec):
    """The dialog XML (p: the portrait module). Controls the add-on's code still sets (labels, QR image, text box) are kept, invisible."""
    W = p.WIDTH - 2 * SIDE
    sheet_h = 1250 if spec.get('simple') else SHEET_H
    top = p.HEIGHT - sheet_h
    # Drive: for the first minute after Open link the ways out are hidden (owner logs 2c9ef6ae/5b0f5286: coming back from Safari after 25-35 s, a tap landed on Cancel or Get a new code and ended a
    # sign-in that was about to finish). The page shows them again when 120 s or less of the code's 3 minutes are left.
    away = ('<visible>String.IsEmpty(Window().Property(KodiIOS.opened)) | Integer.IsLess(Window().Property(KodiIOS.secs),120)</visible>' if spec.get('hold') else '')
    P = lambda k: '$INFO[Window().Property(KodiIOS.%s)]' % k
    has = lambda k: '!String.IsEmpty(Window().Property(KodiIOS.%s))' % k
    body = p.image(0, 0, p.WIDTH, p.HEIGHT, p.MEDIA + 'white.png', '99000000')   # tapping outside does nothing: Cancel is the way out
    sheet = p.surface(0, top, p.WIDTH, sheet_h + 120, 'group.png', p.SURFACE, 64)
    sheet += p.surface((p.WIDTH - 72) // 2, top + 20, 72, 10, 'pill_56.png', 'FF5A5A5F', 5)
    sheet += p.surface((p.WIDTH - 140) // 2, top + 64, 140, 140, 'tile100.png', spec['tint'], 40)
    if spec.get('letter'):
        sheet += p.label((p.WIDTH - 140) // 2, top + 64, 140, 140, '[B]%s[/B]' % spec['letter'], 'p_title', 'FF000000', 'center', '<aligny>center</aligny><scroll>false</scroll>')
    else:
        sheet += p.icon((p.WIDTH - 84) // 2, top + 92, 84, spec['icon'], p.WHITE)
    sheet += p.label(SIDE, top + 224, W, 90, '[B]%s[/B]' % spec['title'], 'p_h3', p.WHITE, 'center')
    sheet += p.label(SIDE + 40, top + 316, W - 80, 110, spec['sub'], 'p_foot', p.GREY, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')
    sheet += p.surface(SIDE, top + 450, W, 270, 'group.png', p.SURFACE2, 50)
    # With the phone's own Google sign-in (google_direct.py) there is no code to read out: the page says what the big word is.
    sheet += p.label(SIDE, top + 472, W, 50, '[B]YOUR CODE[/B]', 'p_cap', p.GREY, 'center', '<visible>String.IsEmpty(Window().Property(KodiIOS.direct))</visible>')
    sheet += p.label(SIDE, top + 472, W, 50, '[B]SIGN IN WITH[/B]', 'p_cap', p.GREY, 'center', '<visible>!String.IsEmpty(Window().Property(KodiIOS.direct))</visible>')
    if spec.get('code_control'):   # Trakt's own dialog sets this label (the code) itself
        sheet += ('<control type="label" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>120</height><font>p_title</font><textcolor>%s</textcolor>'
                  '<align>center</align><aligny>center</aligny><scroll>false</scroll></control>' % (spec['code_control'], SIDE, top + 520, W, p.WHITE))
        sheet += p.label(SIDE, top + 650, W, 50, spec['expires'], 'p_foot', p.GREY, 'center')
    else:
        sheet += p.label(SIDE, top + 520, W, 120, '[B]%s[/B]' % P('code'), 'p_title', p.WHITE, 'center', '<scroll>false</scroll>')
        sheet += p.label(SIDE, top + 650, W, 50, P('expires'), 'p_foot', p.GREY, 'center', '<visible>%s</visible>' % has('expires'))
    click = lambda ident: ('<onclick>SetProperty(KodiIOS.opened,true)</onclick><onclick>%s</onclick>' % spec['open_action'] if ident == spec['open'] and spec.get('open_action') else
                           '<onclick>%s</onclick>' % spec['cancel_action'] if ident == spec['cancel'] and spec.get('cancel_action') else '')
    pill = lambda ident, y, fill, text, onup, ondown: (
        '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>128</height>'
        '<label>[B]%s[/B]</label><font>p_body</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
        '<texturefocus border="64" colordiffuse="%s">%spill_128.png</texturefocus><texturenofocus border="64" colordiffuse="%s">%spill_128.png</texturenofocus>'
        '%s%s%s%s</control>' % (ident, SIDE, y, W, text, 'FF000000' if fill == p.WHITE else p.WHITE, 'FF000000' if fill == p.WHITE else p.WHITE,
                            fill, p.MEDIA, fill, p.MEDIA, '<onup>%d</onup>' % onup, '<ondown>%d</ondown>' % ondown, click(ident), away if ident == spec['later'] else ''))
    # A code that ran out, or one the page did not take: a fresh one (the page closes and the sign-in starts again).
    simple = spec.get('simple')
    if not simple:
      sheet += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>80</height><label>[B]Get a new code[/B]</label><font>p_foot_b</font>'
                '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />'
                '<onup>%d</onup><ondown>%d</ondown>%s%s</control>' % (spec['new'], SIDE, top + 728, W, p.ACCENT, p.WHITE, spec['cancel'], spec['open'],
                                                                   ''.join('<onclick>%s</onclick>' % a for a in spec.get('new_action', '').split('|') if a), away))
    if simple:   # Open link (white), Cancel (grey capsule): nothing else to choose
        sheet += pill(spec['open'], top + 790, p.WHITE, t('\u2197 Open link'), spec['cancel'], spec['cancel'])
        sheet += pill(spec['cancel'], top + 934, p.SURFACE2, t('Cancel'), spec['open'], spec['open'])
    else:
        sheet += pill(spec['open'], top + 820, p.WHITE, t('Open link'), spec['new'], spec['later'])
        sheet += pill(spec['later'], top + 964, p.SURFACE2, t('Remind me later'), spec['open'], spec['cancel'])
    cancel = ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>100</height><label>%s</label><font>p_body</font>'
              '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />'
              '<onup>%d</onup><ondown>%d</ondown>%s%s</control>' % (spec['cancel'], SIDE, top + 1106, W, t('Cancel'), p.GREY, p.WHITE, spec['later'], spec['new'], click(spec['cancel']), away))
    if not simple:
        sheet += cancel
    opened = 'KodiIOS.opened'
    sheet += p.label(SIDE + 30, top + (1090 if simple else 1216), W - 60, 110, spec['foot'], 'p_cap', p.GREY, 'center',
                     '<aligny>top</aligny><wrapmultiline>true</wrapmultiline><visible>String.IsEmpty(Window().Property(%s))</visible>' % opened)
    # After Open link: say what is going on, so nobody starts over while Safari is still at Google (owner log 5b0f5286: a new code at that moment ended the first one).
    sheet += p.label(SIDE + 30, top + 1216, W - 60, 110, t('Finish signing in in Safari, then come back. This page closes by itself when you are signed in. If it takes too long, the buttons come back in a moment.'),
                     'p_cap', p.WHITE, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline><visible>!String.IsEmpty(Window().Property(%s))</visible>' % opened)
    kept = ''
    for kind, ident in (spec['hidden'],) + tuple(spec['extra']):
        kept += '<control type="%s" id="%d"><left>0</left><top>0</top><width>10</width><height>10</height><visible>false</visible>%s</control>' % (
            kind, ident, '<font>p_cap</font>' if kind != 'image' else '')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="slide" start="0,300" end="0,0" time="260" tween="cubic" easing="out">WindowOpen</animation>'
            '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
            '<animation effect="fade" start="100" end="0" time="140">WindowClose</animation>'
            '<controls>%s</controls></window>\n') % (p.MARKER, spec['open'], p.bottom_anchored(body + sheet + kept))


def spaced(code):
    """'12717F' -> '1 2 7 1 7 F': the code in big, easy-to-read letters."""
    return ' '.join(str(code or ''))


def minutes(seconds):
    seconds = max(0, int(seconds))
    return t('Expires in %d:%02d') % divmod(seconds, 60)


def files(p):
    """{skin file: bytes}: Kodi finds these in the skin when the window is opened with this add-on's path (the add-ons' own dialogs are pointed at them by a patch)."""
    return {p.FOLDER + '/' + spec['file']: window(p, spec).encode() for spec in (DRIVE, TRAKT, DEBRID_SIGNIN, TORBOX_SIGNIN, REALDEBRID_SIGNIN, PREMIUMIZE_SIGNIN, SIMKL_SIGNIN, dict(TRAKT,file='IOSSignInTMDb.xml',new_action='AlarmClock(tmdb-trakt,RunScript(plugin.video.themoviedb.helper,authenticate_trakt),00:06,silent)',open_action='',cancel_action='',sub=t('Link Trakt to TMDb Helper for Home rows and recommendations.')))}

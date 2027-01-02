"""Windows-only sign-in sheets (Google Drive, Trakt, AllDebrid, TorBox and TMDb's Trakt link), drawn as a centred card in a 1080-high window.

The phone's sheets (signin_dialogs.py) are 1250 to 1370 units tall and rise from the bottom of a 2090-high page, so in a 1080-high window the top of the
sheet (the tile, the title, the first lines) is cut off. This draws the same sheet from the same specs (same control ids, the same click actions, the same
window properties KodiIOS.code / expires / opened / direct / secs) as an 800-wide card in the middle of the window, with the desktop fonts. The words that
name the phone or Safari name the PC and the browser.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import signin_dialogs as sd

CARD_W, PAD = 800, 40
INNER = CARD_W - 2 * PAD
BUTTON_H = 72
WORDS = (('Safari', 'your browser'), ('link this phone', 'link this PC'))


def _plain(text):
    for old, new in WORDS:
        text = text.replace(old, new)
    return text


def _label(x, y, w, h, text, font, color, align='center', extra=''):
    return p.label(x, y, w, h, text, font, color, align, extra)


def window(spec):
    simple = bool(spec.get('simple'))
    copy = bool(spec.get('copy'))    # Version 1.1: Real-Debrid and Premiumize get a Copy code pill on the PC (board docs/design/debrid-services-mockups.html)
    height = (862 if copy else 770) if simple else 880
    P = lambda k: '$INFO[Window().Property(KodiIOS.%s)]' % k
    has = lambda k: '!String.IsEmpty(Window().Property(KodiIOS.%s))' % k
    away = ('<visible>String.IsEmpty(Window().Property(KodiIOS.opened)) | Integer.IsLess(Window().Property(KodiIOS.secs),120)</visible>' if spec.get('hold') else '')
    opened = 'String.IsEmpty(Window().Property(KodiIOS.opened))'
    card = p.surface(0, 0, CARD_W, height, 'group.png', p.SURFACE, 72)
    card += p.surface((CARD_W - 96) // 2, 28, 96, 96, 'tile100.png', spec['tint'], 28)
    if spec.get('letter'):
        card += _label((CARD_W - 96) // 2, 28, 96, 96, '[B]%s[/B]' % spec['letter'], 'wd_title', 'FF000000', 'center', '<aligny>center</aligny><scroll>false</scroll>')
    else:
        card += p.icon((CARD_W - 56) // 2, 48, 56, spec['icon'], p.WHITE)
    card += _label(PAD, 138, INNER, 52, '[B]%s[/B]' % spec['title'], 'wd_page', p.WHITE)
    card += _label(PAD + 20, 196, INNER - 40, 70, _plain(spec.get('sub_pc') or spec['sub']), 'wd_body', p.GREY, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')
    box = 280
    card += p.surface(PAD, box, INNER, 190, "group.png", p.SURFACE2, 72)
    card += _label(PAD, box + 14, INNER, 32, '[B]YOUR CODE[/B]', 'wd_caption', p.GREY, 'center', '<visible>String.IsEmpty(Window().Property(KodiIOS.direct))</visible>')
    card += _label(PAD, box + 14, INNER, 32, '[B]SIGN IN WITH[/B]', 'wd_caption', p.GREY, 'center', '<visible>!String.IsEmpty(Window().Property(KodiIOS.direct))</visible>')
    if spec.get('code_control'):   # Trakt's own dialog sets this label (the code) itself
        card += ('<control type="label" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>90</height><font>wd_title</font><textcolor>%s</textcolor>'
                 '<align>center</align><aligny>center</aligny><scroll>false</scroll></control>' % (spec['code_control'], PAD, box + 50, INNER, p.WHITE))
        card += _label(PAD, box + 146, INNER, 32, spec['expires'], 'wd_caption', p.GREY)
    else:
        card += _label(PAD, box + 50, INNER, 90, '[B]%s[/B]' % P('code'), 'wd_title', p.WHITE, 'center', '<scroll>false</scroll>')
        card += _label(PAD, box + 146, INNER, 32, P('expires'), 'wd_caption', p.GREY, 'center', '<visible>%s</visible>' % has('expires'))

    def click(ident):
        if ident == spec['open'] and spec.get('open_action'):
            action = spec['open_action']
            if spec.get('code_control') and action.endswith('trakt.tv/activate)'):   # Trakt takes the code in the address (trakt.tv/activate/<code>), so the page opens with it filled in (PC #125 photo)
                action = action[:-1] + '/$INFO[Control.GetLabel(%d)])' % spec['code_control']
            return '<onclick>SetProperty(KodiIOS.opened,true)</onclick><onclick>%s</onclick>' % action
        if ident == spec['cancel'] and spec.get('cancel_action'):
            return '<onclick>%s</onclick>' % spec['cancel_action']
        return ''

    def pill(ident, y, fill, text, onup, ondown):
        dark = fill == p.WHITE
        return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>[B]%s[/B]</label><font>wd_button</font>'
                '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
                '<texturefocus border="36" colordiffuse="%s">%spill_72.png</texturefocus><texturenofocus border="36" colordiffuse="%s">%spill_72.png</texturenofocus>'
                '<onup>%d</onup><ondown>%d</ondown>%s%s</control>' % (ident, PAD, y, INNER, BUTTON_H, text, 'FF000000' if dark else p.WHITE, 'FF000000' if dark else p.WHITE,
                                                                       fill, p.MEDIA, fill, p.MEDIA, onup, ondown, click(ident), away if (ident == spec['later'] and not spec.get('copy')) else ''))
    if simple:
        if copy:
            card += pill(spec['open'], 494, p.WHITE, '↗ Open link', spec['cancel'], spec['later'])
            card += pill(spec['later'], 586, p.SURFACE2, 'Copy code', spec['open'], spec['cancel'])
            card += pill(spec['cancel'], 678, p.SURFACE2, 'Cancel', spec['later'], spec['open'])
            foot_y = 778
        else:
            card += pill(spec['open'], 494, p.WHITE, '↗ Open link', spec['cancel'], spec['cancel'])
            card += pill(spec['cancel'], 586, p.SURFACE2, 'Cancel', spec['open'], spec['open'])
            foot_y = 686
    else:
        card += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>52</height><label>[B]Get a new code[/B]</label><font>wd_body</font>'
                 '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />'
                 '<onup>%d</onup><ondown>%d</ondown>%s%s</control>' % (spec['new'], PAD, 482, INNER, p.ACCENT, p.WHITE, spec['cancel'], spec['open'],
                                                                    ''.join('<onclick>%s</onclick>' % a for a in spec.get('new_action', '').split('|') if a), away))
        card += pill(spec['open'], 546, p.WHITE, 'Open link', spec['new'], spec['later'])
        card += pill(spec['later'], 638, p.SURFACE2, 'Remind me later', spec['open'], spec['cancel'])
        card += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>60</height><label>Cancel</label><font>wd_body</font>'
                 '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><texturefocus /><texturenofocus />'
                 '<onup>%d</onup><ondown>%d</ondown>%s%s</control>' % (spec['cancel'], PAD, 730, INNER, p.GREY, p.WHITE, spec['later'], spec['new'], click(spec['cancel']), away))
        foot_y = 796
    card += _label(PAD + 10, foot_y, INNER - 20, 66, _plain(spec['foot']), 'wd_caption', p.GREY, 'center',
                   '<aligny>top</aligny><wrapmultiline>true</wrapmultiline><visible>%s</visible>' % opened)
    card += _label(PAD + 10, foot_y, INNER - 20, 66, 'Finish signing in in your browser, then come back. This page closes by itself when you are signed in.',
                   'wd_caption', p.WHITE, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline><visible>!%s</visible>' % opened)
    kept = ''
    for kind, ident in (spec['hidden'],) + tuple(spec['extra']):
        kept += '<control type="%s" id="%d"><left>0</left><top>0</top><width>10</width><height>10</height><visible>false</visible>%s</control>' % (
            kind, ident, '<font>wd_caption</font>' if kind != 'image' else '')
    backdrop = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '99000000')   # tapping outside does nothing: Cancel is the way out
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, desktop -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><animation effect="fade" start="100" end="0" time="140">WindowClose</animation>'
            '<controls>%s<control type="group"><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s</control>%s</controls></window>\n'
            ) % (p.MARKER, spec['open'], backdrop, CARD_W, height, card, kept)


def specs():
    tmdb = dict(sd.TRAKT, file='IOSSignInTMDb.xml', new_action='AlarmClock(tmdb-trakt,RunScript(plugin.video.themoviedb.helper,authenticate_trakt),00:06,silent)',
                open_action='', cancel_action='', sub='Link Trakt to TMDb Helper for Home rows and recommendations.')
    return (sd.DRIVE, sd.TRAKT, sd.DEBRID_SIGNIN, sd.TORBOX_SIGNIN, sd.REALDEBRID_SIGNIN, sd.PREMIUMIZE_SIGNIN, sd.SIMKL_SIGNIN, tmdb)


def install(skin):
    done = []
    for spec in specs():
        target = Path(skin) / '1080i' / spec['file']
        text = window(spec)
        if target.is_file() and target.read_text(encoding='utf-8') == text:
            continue
        target.write_text(text, encoding='utf-8')
        done.append(spec['file'])
    return done

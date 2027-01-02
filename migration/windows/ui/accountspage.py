"""Windows-only Accounts page (IOSAccounts.xml), drawn for a wide window: one centred list.

The shared page (settings_page.accounts_page) puts a big profile picture on top of one long list, in the phone's 972-wide column. Here the profile (picture,
name, "0 of 4 services signed in") sits at the top in the middle, fixed, and the same list (Streaming, Your sources, Storage & History, Profiles & Login Screen)
scrolls under it as one centred column the width of the window between the margins (1740), so the rows are not stretched across the window and not squeezed into a phone column either. The rows are
the shared row builders (same ids, properties, actions, pills and states); only the width and the top of the page are new.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import accounts as shared_accounts
import settings_page as sp

NAME = 'IOSAccounts.xml'
MARGIN = 90
COL_W = 1740                       # the list's rows, from the 90 margin to the 90 margin
LIST_TOP = 290
AVATAR = 112


ROW = 68
TILE = 42
GAP = 30
CARD_R = 26
M = 72
W = 1920 - 2 * M                   # rows run from margin to margin, as on the Settings home (approved mockup settings-accounts-proposed.html, board 2)
LIST_TOP = 170
GREEN, YELLOW = sp.GREEN, sp.YELLOW


def _list(ident, body):
    return ('<control type="grouplist" id="%d"><left>%d</left><top>%d</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap>'
            '<usecontrolcoords>true</usecontrolcoords><onup>9001</onup>%s</control>') % (ident, M, LIST_TOP, W, body)


def _heading(text):
    return ('<control type="group"><width>%d</width><height>44</height>' % W +
            p.label(24, 0, 800, 40, text.upper(), 'wd_caption', p.GREY, 'left', '<aligny>center</aligny>') + '</control>')


def _gap(h):
    return '<control type="group"><width>%d</width><height>%d</height></control>' % (W, h)


def _back(key):
    """A row's background where the rows that show change: rounded ends only for the first and last visible row (property pos.<key>, set by the shared script), a hairline above the others."""
    cond = lambda v: 'String.IsEqual(Window().Property(pos.%s),%s)' % (key, v)
    own = lambda v: '<visible>%s</visible>' % cond(v)
    out = p.surface(0, 0, W, ROW, 'round_s.png', p.SURFACE, CARD_R, own('only'))
    out += p.surface(0, 0, W, ROW, 'round_s.png', p.SURFACE, CARD_R, own('first')) + p.image(0, ROW // 2, W, ROW - ROW // 2, p.MEDIA + 'white.png', p.SURFACE, own('first'))
    out += p.surface(0, 0, W, ROW, 'round_s.png', p.SURFACE, CARD_R, own('last')) + p.image(0, 0, W, ROW // 2, p.MEDIA + 'white.png', p.SURFACE, own('last'))
    out += p.image(0, 0, W, ROW, p.MEDIA + 'white.png', p.SURFACE, own('mid'))
    out += p.image(96, 0, W - 96 - 24, 1, p.MEDIA + 'white.png', '24EBEBF5', '<visible>%s | %s</visible>' % (cond('mid'), cond('last')))
    return out


def _button(ident, moves, extra=''):
    focus = '<visible>Control.HasFocus(%d)</visible>' % ident
    return ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s%s</control>'
            % (ident, W, ROW, sp.nav_xml(p, moves), extra) +
            p.surface(0, 0, W, ROW, 'round_s.png', 'FFFFFFFF', CARD_R, focus) + p.surface(3, 3, W - 6, ROW - 6, 'round_s.png', 'FF2C2C2E', CARD_R - 3, focus))


def _tile(tint, glyph):
    return (p.surface(24, (ROW - TILE) // 2, TILE, TILE, 'tile84.png', tint, 21) + p.icon(29, (ROW - TILE) // 2 + 5, TILE - 10, glyph, p.WHITE))


def _wrap(visible, inner):
    return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (W, ROW, visible, inner)


def stream_row(n, moves):
    """One streaming service the person has signed in to (same properties as the shared row): name, an optional grey line, "Signed in" / "Sign in required" or the on/off switch."""
    P = lambda k: '$INFO[Window().Property(acct.%d.%s)]' % (n, k)
    has = lambda k: '!String.IsEmpty(Window().Property(acct.%d.%s))' % (n, k)
    none = lambda k: 'String.IsEmpty(Window().Property(acct.%d.%s))' % (n, k)
    is_ = lambda v: 'String.IsEqual(Window().Property(acct.%d.pill),%s)' % (n, v)
    dim = '<animation effect="fade" start="100" end="38" time="0" condition="%s">Conditional</animation>' % has('dim')
    inner = (_back('acct.%d' % n) + _button(9600 + n, moves, '<onright condition="%s">%d</onright>' % (has('pill'), sp.PILL_BASE + n)) +
             '<control type="group">' + dim + _tile(P('tint'), sp.icon_path(p, P('icon'))) +
             p.label(96, 0, 800, ROW, '[B]%s[/B]' % P('name'), 'wd_button', p.WHITE, 'left', '<aligny>center</aligny><scroll>false</scroll><visible>%s</visible>' % none('sub')) +
             p.label(96, 7, 800, 32, '[B]%s[/B]' % P('name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll><visible>%s</visible>' % has('sub')) +
             p.label(96, 36, 800, 26, P('sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll><visible>%s</visible>' % has('sub')) +
             p.label(W - 64 - 400, 0, 400, ROW, 'Signed in', 'wd_caption', GREEN, 'right', '<aligny>center</aligny><visible>%s + %s</visible>' % (has('signed'), none('pill'))) +
             p.label(W - 64 - 400, 0, 400, ROW, 'Sign in required', 'wd_caption', YELLOW, 'right', '<aligny>center</aligny><visible>%s</visible>' % has('attention')) +
             p.icon(W - 52, (ROW - 22) // 2, 22, 'chevron-right.png', p.GREY, '<visible>%s</visible>' % none('pill')) +
             p.image(W - 24 - 80, (ROW - 36) // 2, 80, 36, p.MEDIA + 'toggle_on.png', p.WHITE, '<visible>%s</visible>' % is_('on')) +
             p.image(W - 24 - 80, (ROW - 36) // 2, 80, 36, p.MEDIA + 'toggle_off.png', p.WHITE, '<visible>%s | %s</visible>' % (is_('off'), is_('dim'))) + '</control>' +
             '<control type="button" id="%d"><left>%d</left><top>0</top><width>140</width><height>%d</height><label></label><visible>%s</visible>%s<texturefocus /><texturenofocus />'
             '<onleft>%d</onleft></control>' % (sp.PILL_BASE + n, W - 140, ROW, has('pill'), sp.nav_xml(p, moves), 9600 + n))
    return _wrap('[%s | %s]' % (has('signed'), has('attention')), inner)


def action_row(ident, key, title, moves, cond):
    """"Add a service" / "Add a playlist": a grey tile with a plus, a blue title."""
    inner = (_back(key) + _button(ident, moves) + p.surface(24, (ROW - TILE) // 2, TILE, TILE, 'tile84.png', 'FF2C2C2E', 21) + p.icon(29, (ROW - TILE) // 2 + 5, TILE - 10, 'plus.png', p.ACCENT) +
             p.label(96, 0, 800, ROW, '[B]%s[/B]' % title, 'wd_button', p.ACCENT, 'left', '<aligny>center</aligny>') + p.icon(W - 52, (ROW - 22) // 2, 22, 'chevron-right.png', p.GREY))
    return _wrap(cond, inner)


def debrid_row(ident, moves, cond):
    """The one Debrid services row (approved board docs/design/debrid-services-mockups.html, Windows 3a): name, the grey line of the four services and, on the right, which one is in use
    ("Real-Debrid in use", "None in use", "Not signed in") and "Open". Properties debrid.line / debrid.status / debrid.tone."""
    tone = lambda v: '<visible>String.IsEqual(Window().Property(debrid.tone),%s)</visible>' % v
    status = ''.join(p.label(W - 64 - 520, 0, 520, ROW, '$INFO[Window().Property(debrid.status)]', 'wd_caption', color, 'right', '<aligny>center</aligny><scroll>false</scroll>' + tone(name))
                     for name, color in (('ok', GREEN), ('grey', 'FFEBEBF5'), ('dim', '99EBEBF5')))
    inner = (_back('add') + _button(ident, moves) + _tile('FF0A84FF', 'cloud-arrow-down.png') +
             p.label(96, 7, 800, 32, '[B]Debrid services[/B]', 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
             p.label(96, 36, 1000, 26, '$INFO[Window().Property(debrid.line)]', 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') + status +
             p.icon(W - 52, (ROW - 22) // 2, 22, 'chevron-right.png', p.GREY))
    return _wrap(cond, inner)


def playlist_row(n, moves):
    P = lambda k: '$INFO[Window().Property(src.%d.%s)]' % (n, k)
    inner = (_back('src.%d' % n) + _button(sp.PLAYLIST_BASE + n, moves) + _tile('FF8E5BE8', 'tower-broadcast.png') +
             p.label(96, 7, 800, 32, '[B]%s[/B]' % P('name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') + p.label(96, 36, 900, 26, P('sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') +
             p.label(W - 64 - 300, 0, 300, ROW, 'Ready', 'wd_caption', GREEN, 'right', '<aligny>center</aligny>') + p.icon(W - 52, (ROW - 22) // 2, 22, 'chevron-right.png', p.GREY))
    return _wrap('!String.IsEmpty(Window().Property(src.%d.name))' % n, inner)


def storage_row(n, y, first, moves):
    """Google Drive, Trakt: name, the status line under it (green or yellow when signed in), and a blue button when there is one."""
    P = lambda k: '$INFO[Window().Property(acct.%d.%s)]' % (n, k)
    signed = '!String.IsEmpty(Window().Property(acct.%d.signed))' % n
    attention = '!String.IsEmpty(Window().Property(acct.%d.attention))' % n
    button = '!String.IsEmpty(Window().Property(acct.%d.button))' % n
    watch = shared_accounts.SERVICES[n - 1]['section'] == shared_accounts.WATCH      # Watch history is one at a time: a switch on each signed-in service (acct.N.pill 'on' | 'off')
    pill = '!String.IsEmpty(Window().Property(acct.%d.pill))' % n
    out = '<control type="group"><left>0</left><top>%d</top><width>%d</width><height>%d</height>' % (y, W, ROW)
    out += _button(9600 + n, moves, '<onright condition="%s">%d</onright>' % (pill, sp.PILL_BASE + n) if watch else '')
    if not first:
        out += p.image(96, 0, W - 96 - 24, 1, p.MEDIA + 'white.png', '24EBEBF5', '<visible>!Control.HasFocus(%d)</visible>' % (9600 + n))
    letter = shared_accounts.SERVICES[n - 1].get('letter', '')      # Simkl: a light tile with a black S (board docs/design/simkl-mockups.html)
    logo = shared_accounts.SERVICES[n - 1].get('logo', '')      # the service's own logo tile (resources/logos), rounded already
    if logo:
        out += p.image(24, (ROW - TILE) // 2, TILE, TILE, p.MEDIA + logo)
    elif letter:
        out += p.surface(24, (ROW - TILE) // 2, TILE, TILE, 'tile84.png', P('tint'), 21) + p.label(24, (ROW - TILE) // 2, TILE, TILE, '[B]%s[/B]' % letter, 'wd_button', 'FF000000', 'center', '<aligny>center</aligny><scroll>false</scroll>')
    else:
        out += _tile(P('tint'), sp.icon_path(p, P('icon')))
    out += p.label(96, 7, 800, 32, '[B]%s[/B]' % P('name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>')
    out += p.label(96, 36, 1000, 26, P('text'), 'wd_caption', GREEN, 'left', '<scroll>false</scroll><visible>%s</visible>' % signed)
    out += p.label(96, 36, 1000, 26, P('text'), 'wd_caption', YELLOW, 'left', '<scroll>false</scroll><visible>%s</visible>' % attention)
    out += p.label(96, 36, 1000, 26, P('text'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll><visible>![%s | %s]</visible>' % (signed, attention))
    out += p.icon(W - 52, (ROW - 22) // 2, 22, 'chevron-right.png', p.GREY, '<visible>[%s | %s]%s</visible>' % (signed, attention, ' + String.IsEmpty(Window().Property(acct.%d.pill))' % n if watch else ''))
    if watch:
        is_ = lambda v: 'String.IsEqual(Window().Property(acct.%d.pill),%s)' % (n, v)
        out += (p.image(W - 24 - 80, (ROW - 36) // 2, 80, 36, p.MEDIA + 'toggle_on.png', p.WHITE, '<visible>%s</visible>' % is_('on')) +
                p.image(W - 24 - 80, (ROW - 36) // 2, 80, 36, p.MEDIA + 'toggle_off.png', p.WHITE, '<visible>%s</visible>' % is_('off')) +
                '<control type="button" id="%d"><left>%d</left><top>0</top><width>140</width><height>%d</height><label></label><visible>%s</visible>%s<texturefocus /><texturenofocus />'
                '<onleft>%d</onleft></control>' % (sp.PILL_BASE + n, W - 140, ROW, pill, sp.nav_xml(p, moves), 9600 + n))
    out += ('<control type="group"><left>%d</left><top>%d</top><visible>%s</visible>' % (W - 24 - 150, (ROW - 40) // 2, button) +
            p.surface(0, 0, 150, 40, 'round_s.png', 'FFFFFFFF', 20) + p.label(0, 0, 150, 40, P('button'), 'wd_caption', 'FF000000', 'center', '<aligny>center</aligny>') + '</control>')
    return out + '</control>'


SUBTITLES_ID = 9631
SUBTITLES_ACTION = 'RunScript(service.kodi.windows.bootstrap,subtitlekey)'


def subtitles_row(y, moves):
    """Subtitles (optional): the state comes from the Home property Windows.SubKey ('' = no key, 'subdl', 'opensubtitles', 'both'); a click opens the Add a subtitle key card."""
    have = '!String.IsEmpty(Window(Home).Property(Windows.SubKey))'
    none = 'String.IsEmpty(Window(Home).Property(Windows.SubKey))'
    out = '<control type="group"><left>0</left><top>%d</top><width>%d</width><height>%d</height>' % (y, W, ROW)
    out += _button(SUBTITLES_ID, moves, '<onclick>%s</onclick>' % SUBTITLES_ACTION)
    out += _tile('FF5E5CE6', 'closed-captioning.png')
    out += p.label(96, 7, 800, 32, '[B]Subtitles[/B]', 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>')
    out += p.label(96, 36, 1000, 26, "No key needed. Subtitles come from OpenSubtitles, through Stremio's public server", 'wd_caption', p.GREY, 'left', '<scroll>false</scroll><visible>%s</visible>' % none)
    out += p.label(96, 36, 1000, 26, 'Subtitle key saved', 'wd_caption', GREEN, 'left', '<scroll>false</scroll><visible>%s + !String.IsEqual(Window(Home).Property(Windows.SubKey),both)</visible>' % have)
    out += p.label(96, 36, 1000, 26, 'Two keys saved', 'wd_caption', GREEN, 'left', '<scroll>false</scroll><visible>String.IsEqual(Window(Home).Property(Windows.SubKey),both)</visible>')
    out += ('<control type="group"><left>%d</left><top>%d</top><visible>%s</visible>' % (W - 24 - 150, (ROW - 40) // 2, none) +
            p.surface(0, 0, 150, 40, 'round_s.png', 'FFFFFFFF', 20) + p.label(0, 0, 150, 40, 'Add key', 'wd_caption', 'FF000000', 'center', '<aligny>center</aligny>') + '</control>')
    out += p.icon(W - 52, (ROW - 22) // 2, 22, 'chevron-right.png', p.GREY, '<visible>%s</visible>' % have)
    return out + '</control>'


def page():
    P = lambda k: '$INFO[Window().Property(%s)]' % k
    services, links = shared_accounts.SERVICES, shared_accounts.LINKS
    stream = [n for n, svc in enumerate(services, 1) if svc['section'] == shared_accounts.STREAM]
    storage = [n for n, svc in enumerate(services, 1) if svc['section'] == shared_accounts.STORAGE]
    watch = [n for n, svc in enumerate(services, 1) if svc['section'] == shared_accounts.WATCH]      # Trakt (moved out of Optional) and Simkl: board docs/design/simkl-mockups.html, screen 1
    order = [(9600 + n, '[!String.IsEmpty(Window().Property(acct.%d.signed)) | !String.IsEmpty(Window().Property(acct.%d.attention))]' % (n, n)) for n in stream]
    order += [(sp.ADD_SERVICE_ID, '!String.IsEmpty(Window().Property(stream.add))')]
                                                                           # Your sources (playlists) is not on the PC page: it moves to Settings in 1.2 (owner 2026-12-22)
    order += [(9600 + n, '') for n in storage + watch] + [(SUBTITLES_ID, '')] + [(9611 + i, '') for i in range(len(links))]
    moves = sp.nav(order)
    note = lambda prop, color: ('<control type="group"><width>%d</width><height>56</height><visible>!String.IsEmpty(Window().Property(%s))</visible>' % (W, prop) +
                                p.label(24, 4, W - 48, 48, P(prop), 'wd_caption', color, 'left', '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>') + '</control>')
    body = _heading(shared_accounts.SECTIONS[0])
    body += ''.join(stream_row(n, moves[9600 + n]) for n in stream)
    body += debrid_row(sp.ADD_SERVICE_ID, moves[sp.ADD_SERVICE_ID], '!String.IsEmpty(Window().Property(stream.add))')
    body += note('stream.note.ok', GREEN) + note('stream.note', p.GREY) + _gap(GAP)
    body += _heading(shared_accounts.SECTIONS[2])
    h = ROW * len(storage)
    inner = ''.join(storage_row(n, i * ROW, i == 0, moves[9600 + n]) for i, n in enumerate(storage))
    body += ('<control type="group"><width>%d</width><height>%d</height>' % (W, h) + p.surface(0, 0, W, h, 'round_s.png', p.SURFACE, CARD_R) + inner + '</control>' + _gap(GAP))
    body += _heading(shared_accounts.SECTIONS[3])
    h = ROW * len(watch)
    inner = ''.join(storage_row(n, i * ROW, i == 0, moves[9600 + n]) for i, n in enumerate(watch))
    body += ('<control type="group"><width>%d</width><height>%d</height>' % (W, h) + p.surface(0, 0, W, h, 'round_s.png', p.SURFACE, CARD_R) + inner + '</control>' + _gap(GAP))
    body += _heading('Optional')
    h = ROW
    inner = subtitles_row(0, moves[SUBTITLES_ID])
    body += ('<control type="group"><width>%d</width><height>%d</height>' % (W, h) + p.surface(0, 0, W, h, 'round_s.png', p.SURFACE, CARD_R) + inner + '</control>' + _gap(GAP))
    # One card with a hairline, as the groups above: as two cards without a gap their round corners ran into each other (HOME PC, 2026-12-31).
    h = ROW * len(links)
    line = lambda i: p.image(96, 0, W - 96 - 24, 1, p.MEDIA + 'white.png', '24EBEBF5', '<visible>!Control.HasFocus(%d)</visible>' % (9611 + i)) if i else ''
    link_rows = '<control type="group"><width>%d</width><height>%d</height>' % (W, h) + p.surface(0, 0, W, h, 'round_s.png', p.SURFACE, CARD_R) + ''.join(
        '<control type="group"><left>0</left><top>%d</top><width>%d</width><height>%d</height>' % (i * ROW, W, ROW) + _button(9611 + i, moves[9611 + i]) + line(i) +
        _tile(c, g) + p.label(96, 0, 800, ROW, '[B]%s[/B]' % t, 'wd_button', p.WHITE, 'left', '<aligny>center</aligny>') + p.icon(W - 52, (ROW - 22) // 2, 22, 'chevron-right.png', p.GREY) + '</control>'
        for i, (t, g, c, a_) in enumerate(links)) + '</control>'
    body += link_rows + _gap(60)
    arrow = p.nav_button(9001, M - 10 + 18, 16, 'chevron-left.png', [('', 'Close')], '<ondown>9300</ondown>')
    title = p.label(M + 118, 32, 900, 76, 'Accounts', 'wd_page', p.WHITE, 'left')
    lead = p.label(M + 24, 108, 1400, 34, P('summary'), 'wd_caption', p.GREY, 'left', '<aligny>center</aligny>')
    page_body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + _list(9300, body) + title + lead + arrow
    root = ET.fromstring('<window><defaultcontrol always="true" condition="!String.IsEmpty(Window.Property(stream.add))">%d</defaultcontrol><defaultcontrol always="true">9601</defaultcontrol><onload>RunScript(service.kodi.windows.bootstrap,subtitlekeystate)</onload><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s</controls></window>' % (sp.ADD_SERVICE_ID, page_body))
    # The first row of the list has no Up of its own: Up goes to the back arrow (last, so the rows' own conditional Ups win).
    for node in root.iter('control'):
        ident = node.get('id') or ''
        if node.get('type') == 'button' and ident.isdigit() and int(ident) in [i for i, _ in order]:
            ET.SubElement(node, 'onup').text = '9001'
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Accounts page, desktop (one full-width list) -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]

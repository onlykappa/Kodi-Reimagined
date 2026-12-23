"""Windows-only first-open pages (Welcome, "Set up Kodi", the Debrid picker and "You're all set"), drawn to fit a 1080-high desktop window.

Owner-approved board docs/design/first-run-signin-mockups.html (2026-12-22). The phone's pages (onboarding_page.py) are a tall column on a 2090-high canvas; here "Set up Kodi" is
two panes across the whole window: the mark, title, "x of 4 done" bar and the white button on the left, the steps in grouped cards on the right (STREAMING, LIBRARY & DOWNLOADS,
WATCH HISTORY, MORE). Ids and window properties are the shared page's (firstrun.py): step n is button 9100 + n, the white button 9200, the small link 9201; done.N, sub.N, name.N,
act.N, primary, later, progress and count. The right card is 1110 wide so the Debrid services line ("AllDebrid, TorBox, Real-Debrid, Premiumize") fits whole.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(HERE))
import portrait as p
import status_ui as u
import firstrun
import onboarding_page as shared

NAME = firstrun.SETUP
FILES = (firstrun.SETUP, firstrun.WELCOME, firstrun.PICK, firstrun.ALLSET)
KEYS = firstrun.keys(True)                     # alldebrid, drive, download, trakt, home, subtitles, notify
HOME = KEYS.index('home')
DOWNLOAD = KEYS.index('download')
MARGIN = 90
LEFT_W = 560                                   # the title, note, bar and buttons
CARD_L, CARD_W, ROW_H, TILE = 720, 1110, 92, 64
HEAD_H, GROUP_GAP, TOP = 36, 22, 60
BUTTON_H, LATER_H = 96, 64
SUB_W = 636                                    # the grey line of a step: 22-unit text, 42 letters of "AllDebrid, TorBox, Real-Debrid, Premiumize" fit with room to spare
ACTION_W = 300


def _tile(key, tx, ty):
    if key == 'home':   # blue house, a green tick once the home network is saved
        n = HOME
        wait, done = '!String.IsEqual(Window.Property(done.%d),true)' % n, 'String.IsEqual(Window.Property(done.%d),true)' % n
        return (p.surface(tx, ty, TILE, TILE, 'tile84.png', 'FF0A84FF', 20, '<visible>%s</visible>' % wait) + p.icon(tx + 16, ty + 16, 32, p.ICONS + 'house.png', p.WHITE, '<visible>%s</visible>' % wait)
                + p.surface(tx, ty, TILE, TILE, 'tile84.png', 'FF30D158', 20, '<visible>%s</visible>' % done) + p.icon(tx + 16, ty + 16, 32, p.ICONS + 'check.png', p.WHITE, '<visible>%s</visible>' % done))
    return shared.tile(p, key, tx, ty, TILE, 20)


def _pane(body, title, text):
    body += p.image(MARGIN, 150, 110, 109, p.MEDIA + 'kodi_k.png')
    body += p.label(MARGIN, 290, LEFT_W, 90, title, 'wd_title')
    body += p.textbox(MARGIN, 385, LEFT_W, 110, text, 'wd_body', p.GREY)
    return body


def page():
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG)
    body = _pane(body, 'Set up Kodi', 'Sign in to what you use. Everything here can be changed later in Settings \u203a Accounts.')
    body += p.label(MARGIN, 510, LEFT_W, 40, '[B]$INFO[Window.Property(progress)][/B]', 'wd_body')
    body += shared.bar(p, MARGIN, 560, LEFT_W, len(firstrun.COUNTED_WINDOWS))
    body += p.pill_button(9200, MARGIN, 620, LEFT_W, BUTTON_H, '$INFO[Window.Property(primary)]', [], 'primary')
    body += p.label(MARGIN, 736, LEFT_W, LATER_H, '$INFO[Window.Property(later)]', 'wd_body', p.GREY, 'center')
    body += u.tap(p, 9201, MARGIN, 736, LEFT_W, LATER_H)
    body += p.textbox(MARGIN, 830, LEFT_W, 80, 'No debrid service? A P2P VPN works too; sources start a little slower. Windows may ask to let Kodi use the network. Choose Allow.', 'wd_caption', p.GREY)
    y = TOP
    for title, group in firstrun.WINDOWS_GROUPS:
        body += p.label(CARD_L + 24, y, 700, HEAD_H, title, 'wd_caption', p.GREY, 'left', '<aligny>center</aligny>')
        y += HEAD_H + 4
        body += u.card(p, CARD_L, y, CARD_W, ROW_H * len(group))
        for i, key in enumerate(group):
            n = KEYS.index(key)
            name, sub, action = firstrun.row_text(key, True)
            top = y + i * ROW_H
            if i:
                body += p.image(CARD_L + 40, top, CARD_W - 80, 2, p.MEDIA + 'white.png', '1FEBEBF5')
            tx, ty = CARD_L + 28, top + (ROW_H - TILE) // 2
            body += _tile(key, tx, ty)
            text_x, action_x = tx + TILE + 26, CARD_L + CARD_W - 40 - ACTION_W
            body += p.label(text_x, top + 10, 520, 40, '[B]' + name + '[/B]', 'wd_heading', p.WHITE, 'left', '<scroll>false</scroll>')
            not_done = '!String.IsEqual(Window.Property(done.%d),true)' % n
            body += p.label(text_x, top + 52, SUB_W, 30, sub, 'wd_caption', p.GREY, 'left', '<scroll>false</scroll><visible>!String.IsEqual(Window.Property(sub.%d),true)</visible>' % n)
            if key == 'alldebrid':      # AllDebrid can be signed in with no subscription (setup_items.SUBSCRIBE)
                body += p.label(text_x, top + 52, SUB_W, 30, 'Signed in, but needs a subscription', 'wd_caption', p.GREY, 'left',
                                '<scroll>false</scroll><visible>String.IsEqual(Window.Property(sub.%d),true)</visible>' % n)
            if key == 'download':   # always a place picked for the person: the row says which, never a tick
                body += p.label(action_x, top + (ROW_H - 44) // 2, ACTION_W, 44, '[B]$INFO[Window.Property(act.%d)][/B]' % n, 'wd_button', p.ACCENT, 'right', '<scroll>false</scroll>')
            else:
                for text, color, visible in (('[B]%s[/B]' % action, p.ACCENT, '%s + !String.IsEqual(Window.Property(sub.%d),true)' % (not_done, n)),
                                             ('[B]Subscribe \u203a[/B]', p.ACCENT, 'String.IsEqual(Window.Property(sub.%d),true)' % n),
                                             ('[B]\u2713  $INFO[Window.Property(name.%d)][/B]' % n, p.GREEN, 'String.IsEqual(Window.Property(done.%d),true)' % n)):
                    if 'Subscribe' in text and key != 'alldebrid':continue
                    body += p.label(action_x, top + (ROW_H - 44) // 2, ACTION_W, 44, text, 'wd_button', color, 'right', '<scroll>false</scroll><visible>%s</visible>' % visible)
            body += u.tap(p, 9100 + n, CARD_L, top, CARD_W, ROW_H)
        y += ROW_H * len(group) + GROUP_GAP
    return ('<?xml version="1.0" encoding="UTF-8"?><!-- Kodi-iOS player controls: approved first-run Set up Kodi, desktop (first-run-signin board) -->'
            '<window type="dialog"><defaultcontrol always="true">9100</defaultcontrol><controls>' + body + '</controls></window>')


def welcome():
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG)
    body += p.image((1920 - 130) // 2, 230, 130, 129, p.MEDIA + 'kodi_k.png')
    body += p.label(360, 390, 1200, 90, '[B]Welcome to Kodi Reimagined[/B]', 'wd_title', p.WHITE, 'center')
    body += p.label(510, 500, 900, 110, 'Films, shows and live sports in one place. Sign in to the services you use and you are ready in about two minutes.', 'wd_body', p.GREY, 'center',
                    '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')
    body += p.pill_button(9200, (1920 - 460) // 2, 660, 460, BUTTON_H, 'Get started', [], 'primary')
    if firstrun.RESTORE_ACTION:
        body += p.label(660, 780, 600, LATER_H, 'I already have a backup \u00b7 Restore', 'wd_body', p.ACCENT, 'center') + u.tap(p, 9201, 660, 780, 600, LATER_H)
    return ('<?xml version="1.0" encoding="UTF-8"?><!-- Kodi-iOS player controls: approved first-run Welcome, desktop (first-run-signin board) -->'
            '<window type="dialog"><defaultcontrol always="true">9200</defaultcontrol><controls>' + body + '</controls></window>')


PICK_L, PICK_W, PICK_ROW, PICK_TILE = 360, 1200, 112, 72


def picker():
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG)
    body += p.nav_button(9001, MARGIN - 18, 40, 'chevron-left.png', [])
    body += p.label(MARGIN + 100, 40, 600, 108, 'Set up Kodi', 'wd_body', p.ACCENT, 'left', '<aligny>center</aligny>')
    body += p.label(PICK_L, 190, PICK_W, 80, '[B]Pick your debrid service[/B]', 'wd_page', p.WHITE, 'left')
    body += p.label(PICK_L, 270, PICK_W, 40, 'One streams and downloads at a time. You can add others later.', 'wd_body', p.GREY, 'left')
    top = 340
    body += u.card(p, PICK_L, top, PICK_W, PICK_ROW * 4)
    for n, (key, name, pc_line, _phone, _action) in enumerate(firstrun.PICK_SERVICES):
        y = top + n * PICK_ROW
        if n:
            body += p.image(PICK_L + 40, y, PICK_W - 80, 2, p.MEDIA + 'white.png', '1FEBEBF5')
        body += shared.service_tile(p, key, PICK_L + 32, y + (PICK_ROW - PICK_TILE) // 2, PICK_TILE, 20)
        text_x = PICK_L + 32 + PICK_TILE + 28
        body += p.label(text_x, y + 18, 600, 40, '[B]%s[/B]' % name, 'wd_heading', p.WHITE, 'left', '<scroll>false</scroll>')
        body += p.label(text_x, y + 62, 600, 30, pc_line, 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
        for color, visible in ((p.ACCENT, '!String.IsEqual(Window.Property(pick.%d.done),true)' % n), (p.GREEN, 'String.IsEqual(Window.Property(pick.%d.done),true)' % n)):
            body += p.label(PICK_L + PICK_W - 40 - 260, y + (PICK_ROW - 44) // 2, 260, 44, '[B]$INFO[Window.Property(pick.%d.action)][/B]' % n, 'wd_button', color, 'right',
                            '<scroll>false</scroll><visible>%s</visible>' % visible)
        body += u.tap(p, shared.PICK_BASE + n, PICK_L, y, PICK_W, PICK_ROW)
    none_y = top + PICK_ROW * 4 + 30
    body += p.label(PICK_L, none_y, PICK_W, 70, firstrun.NO_SERVICE, 'wd_body', p.ACCENT, 'center') + u.tap(p, shared.PICK_NONE, PICK_L, none_y, PICK_W, 70)
    return ('<?xml version="1.0" encoding="UTF-8"?><!-- Kodi-iOS player controls: approved first-run Debrid picker, desktop (first-run-signin board) -->'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>' % shared.PICK_BASE + body + '</controls></window>')


def allset():
    """A centred column: the tick, the title, the line under it, up to firstrun.SLOTS rows from sum.N.* and Go to Home at the foot."""
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG)
    body += p.surface((1920 - 96) // 2, 40, 96, 96, 'tile100.png', p.GREEN, 48) + p.icon((1920 - 52) // 2, 62, 52, p.ICONS + 'check.png', p.WHITE)
    body += p.label(360, 150, 1200, 80, '[B]You\u2019re all set[/B]', 'wd_title', p.WHITE, 'center')
    body += p.label(360, 232, 1200, 40, 'Add more any time in Settings \u203a Accounts', 'wd_body', p.GREY, 'center')
    left, width, row_h, gap, tile_size, top = 410, 1100, 88, 8, 60, 296
    for n in range(1, firstrun.SLOTS + 1):
        y = top + (n - 1) * (row_h + gap)
        has = '!String.IsEmpty(Window.Property(sum.%d.name))' % n
        body += u.card(p, left, y, width, row_h, None, '<visible>%s</visible>' % has)
        tx = left + 28
        body += shared.summary_tile(p, n, tx, y + (row_h - tile_size) // 2, tile_size, 18)
        text_x = tx + tile_size + 26
        body += p.label(text_x, y + 8, 560, 40, '[B]$INFO[Window.Property(sum.%d.name)][/B]' % n, 'wd_heading', p.WHITE, 'left', '<scroll>false</scroll><visible>%s</visible>' % has)
        body += p.label(text_x, y + 50, 560, 30, '$INFO[Window.Property(sum.%d.sub)]' % n, 'wd_caption', p.GREY, 'left', '<scroll>false</scroll><visible>%s</visible>' % has)
        body += p.label(left + width - 40 - 260, y + (row_h - 44) // 2, 260, 44, '[B]$INFO[Window.Property(sum.%d.status)][/B]' % n, 'wd_button', p.GREEN, 'right', '<scroll>false</scroll><visible>%s</visible>' % has)
    body += p.pill_button(9200, (1920 - 460) // 2, 984, 460, 72, 'Go to Home', [], 'primary')
    return ('<?xml version="1.0" encoding="UTF-8"?><!-- Kodi-iOS player controls: approved first-run You\u2019re all set, desktop (first-run-signin board) -->'
            '<window type="dialog"><defaultcontrol always="true">9200</defaultcontrol><controls>' + body + '</controls></window>')


ORDER = tuple(9100 + n for n in range(len(KEYS))) + (9200, 9201)


def navigate(xml):
    """Up and Down walk the seven steps, and the main button and the small link; Left from a step goes to the main button, Right from either button to the first step."""
    import xml.etree.ElementTree as ET
    steps, buttons = ORDER[:len(KEYS)], ORDER[len(KEYS):]
    root = ET.fromstring(xml)
    for node in root.iter('control'):
        ident = node.get('id')
        if not (ident and ident.isdigit() and int(ident) in ORDER):
            continue
        ident = int(ident)
        group = steps if ident in steps else buttons
        at = group.index(ident)
        wanted = {'onup': group[at - 1] if at else None, 'ondown': group[at + 1] if at + 1 < len(group) else None,
                  'onleft': 9200 if ident in steps else None, 'onright': 9100 if ident in buttons else None}
        for tag, target in wanted.items():
            if target and node.find(tag) is None:
                ET.SubElement(node, tag).text = str(target)
    return ET.tostring(root, encoding='unicode')


def vertical(xml, ids):
    """Up and Down between a page's own controls (the picker's four rows then No service)."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml)
    for node in root.iter('control'):
        ident = node.get('id')
        if not (ident and ident.isdigit() and int(ident) in ids):
            continue
        at = ids.index(int(ident))
        for tag, target in (('onup', ids[at - 1] if at else None), ('ondown', ids[at + 1] if at + 1 < len(ids) else None)):
            if target and node.find(tag) is None:
                ET.SubElement(node, tag).text = str(target)
    return ET.tostring(root, encoding='unicode')


def pages():
    """{window file: its XML}: the four first-open windows as the PC draws them."""
    return {firstrun.SETUP: navigate(page()), firstrun.WELCOME: welcome(),
            firstrun.PICK: vertical(picker(), [shared.PICK_BASE + n for n in range(4)] + [shared.PICK_NONE, 9001]), firstrun.ALLSET: allset()}


def install(skin):
    changed = []
    for name, text in pages().items():
        text = '<?xml version="1.0" encoding="UTF-8"?>\n' + text if not text.startswith('<?xml') else text
        target = Path(skin) / '1080i' / name
        if target.is_file() and target.read_text(encoding='utf-8') == text:
            continue
        target.write_text(text, encoding='utf-8')
        changed.append(name)
    return changed

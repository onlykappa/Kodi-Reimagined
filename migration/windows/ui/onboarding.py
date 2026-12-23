"""Windows-only first-run checklist "Set up Kodi" (IOSOnboarding.xml), drawn to fit a 1080-high desktop window.

The phone's page (onboarding_page.py) is a 1500 units tall column: a 216-high row for each of four steps, a note, a white button and Skip pinned to the bottom of
a 2090-high canvas. In a wide 1080-high window it landed on top of itself, and in a centred column it left black bars. This draws the same page (five rows in two groups (Recommended, Optional), ids 9100-9104, button 9200,
Skip 9201, same window properties done.N, sub.N and primary) as two panes across the whole window: the mark, title, note and buttons on the left, the four steps
in one wide card on the right.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(HERE))
import portrait as p
import status_ui as u

NAME = 'IOSOnboarding.xml'
# Recommended: Google Drive, Streaming. Optional: Watch history (Trakt or Simkl), Subtitles, Notifications (on the PC a Windows notice, no permission to ask for: the row sends a test notice) (owner-approved mockup docs/design/windows-accounts-subtitles-mockups.html, board 0, 2026-12-13).
# Ids 9100-9105 follow KEYS_WINDOWS in the shared onboarding_page.py: drive, alldebrid, home, trakt, subtitles, notify. Private streaming > Home network: owner-approved board 40 Design/windows-signin-board/signin-home-network.html, 2026-12-20.
ROWS = (('Google Drive', 'Your media library', 'Sign in ›'),
        ('Debrid services', 'AllDebrid, TorBox, Real-Debrid, Premiumize', 'Add ›'),
        ('Home network', 'Saved on this PC only. Lets the app confirm your VPN.', 'Learn ›'),
        ('Watch history', 'Trakt or Simkl, or both', 'Choose ›'),
        ('Subtitles', 'A free key, copied once', 'Add key ›'),
        ('Notifications', 'Episodes, games and downloads', 'Try it ›'))
GROUPS = (('RECOMMENDED', 0, 2), ('PRIVATE STREAMING', 2, 3), ('OPTIONAL', 3, 6))
HOME = 2
MARGIN = 90
LEFT_W = 640                                   # the title, note and buttons
CARD_L, CARD_W, ROW_H, TILE = 860, 970, 108, 76
HEAD_H, GROUP_GAP, TOP = 40, 28, 80
BUTTON_H, SKIP_H = 96, 64


def _tile(n, tx, ty):
    if n == 0:
        return p.image(tx, ty, TILE, TILE, p.MEDIA + 'brand_drive.png')
    if n == 3:   # Watch history (was Trakt): a red tile with a tick; Choose opens the Trakt / Simkl menu (board docs/design/simkl-mockups.html, screen 4)
        return p.surface(tx, ty, TILE, TILE, 'tile84.png', 'FFFF453A', 22) + p.icon(tx + 18, ty + 18, 40, p.ICONS + 'circle-check.png', p.WHITE)
    if n == HOME:   # blue house, a green tick once the home network is saved
        wait, done = '!String.IsEqual(Window.Property(done.%d),true)' % n, 'String.IsEqual(Window.Property(done.%d),true)' % n
        return (p.surface(tx, ty, TILE, TILE, 'tile84.png', 'FF0A84FF', 22, '<visible>%s</visible>' % wait) + p.icon(tx + 18, ty + 18, 40, p.ICONS + 'house.png', p.WHITE, '<visible>%s</visible>' % wait)
                + p.surface(tx, ty, TILE, TILE, 'tile84.png', 'FF30D158', 22, '<visible>%s</visible>' % done) + p.icon(tx + 18, ty + 18, 40, p.ICONS + 'check.png', p.WHITE, '<visible>%s</visible>' % done))
    tint = {1: 'FFFF9F0A', 4: 'FF5E5CE6', 5: 'FF30B0C7'}[n]
    out = p.surface(tx, ty, TILE, TILE, 'tile84.png', tint, 22)
    glyph = {1: None, 4: 'closed-captioning.png', 5: 'bell.png'}[n]
    if glyph is None:
        return out + p.image(tx + 25, ty + 19, 32, 38, p.MEDIA + 'play.png', 'FF000000')
    return out + p.icon(tx + 18, ty + 18, 40, p.ICONS + glyph, p.WHITE)


def page():
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG)
    # Left pane: the mark, the title, what this is, the no-streaming note, the main button and Skip.
    body += p.image(MARGIN, 200, 110, 109, p.MEDIA + 'kodi_k.png')
    body += p.label(MARGIN, 340, LEFT_W, 90, 'Set up Kodi', 'wd_title')
    body += p.textbox(MARGIN, 430, LEFT_W, 124, 'Three things are recommended: a place for your library, a streaming account and your home network. The rest is optional and can wait.', 'wd_body', p.GREY)
    body += p.textbox(MARGIN, 560, LEFT_W, 140, '[B]No streaming service?[/B] A P2P VPN works too. Sources start a little slower. The home network step lets the app check that your VPN is on before it streams from peers.', 'wd_body', p.GREY)
    body += p.textbox(MARGIN, 705, LEFT_W, 50, 'Windows may ask to let Kodi use the network. Choose Allow.', 'wd_caption', p.GREY)
    body += p.pill_button(9200, MARGIN, 760, LEFT_W, BUTTON_H, '$INFO[Window.Property(primary)]', [], 'primary')
    body += p.label(MARGIN, 870, LEFT_W, SKIP_H, 'Skip for now', 'wd_body', p.GREY, 'center')
    body += u.tap(p, 9201, MARGIN, 870, LEFT_W, SKIP_H)
    # Right pane: RECOMMENDED card, then OPTIONAL card.
    y = TOP
    for title, first, last in GROUPS:
        body += p.label(CARD_L + 24, y, 700, HEAD_H, title, 'wd_caption', p.GREY, 'left', '<aligny>center</aligny>')
        if first == HOME:   # owner 2026-12-20: not a NEW tag but what it is for
            body += p.label(CARD_L + 24 + 250, y, 520, HEAD_H, '(Required for P2P streams)', 'wd_caption', p.GREY, 'left', '<aligny>center</aligny>')
        y += HEAD_H + 6
        body += u.card(p, CARD_L, y, CARD_W, ROW_H * (last - first))
        for n in range(first, last):
            name, sub, action = ROWS[n]
            top = y + (n - first) * ROW_H
            if n > first:
                body += p.image(CARD_L + 40, top, CARD_W - 80, 2, p.MEDIA + 'white.png', '1FEBEBF5')
            tx, ty = CARD_L + 32, top + (ROW_H - TILE) // 2
            body += _tile(n, tx, ty)
            text_x, action_x = tx + TILE + 28, CARD_L + CARD_W - 40 - 260
            body += p.label(text_x, top + 18, 520, 40, '[B]' + name + '[/B]', 'wd_page')
            if n == HOME:   # unsaved: what it is for; saved: the date
                body += p.label(text_x, top + 62, 640, 34, sub, 'wd_caption', p.GREY, 'left', '<visible>!String.IsEqual(Window.Property(done.%d),true)</visible>' % n)   # the longer lines of this row use the smaller type so they are not cut (seen on the PC, build 227f2c97)
                body += p.label(text_x, top + 62, 640, 34, '$INFO[Window.Property(homesub)]', 'wd_caption', p.GREY, 'left', '<visible>String.IsEqual(Window.Property(done.%d),true)</visible>' % n)
            else:
                body += p.label(text_x, top + 62, 520, 34, sub, 'wd_body', p.GREY, 'left', '<visible>!String.IsEqual(Window.Property(sub.%d),true)</visible>' % n)
                body += p.label(text_x, top + 62, 520, 34, 'Signed in, but needs a subscription', 'wd_body', p.GREY, 'left',
                                '<visible>String.IsEqual(Window.Property(sub.%d),true)</visible>' % n)
            for text, color, visible in ((action, p.ACCENT, '!String.IsEqual(Window.Property(done.%d),true) + !String.IsEqual(Window.Property(sub.%d),true)' % (n, n)),
                                         ('Subscribe ›', p.ACCENT, 'String.IsEqual(Window.Property(sub.%d),true)' % n),
                                         ('Saved \u2713' if n == HOME else '\u2713', p.GREEN, 'String.IsEqual(Window.Property(done.%d),true)' % n)):
                body += p.label(action_x, top + (ROW_H - 50) // 2, 260, 50, '[B]%s[/B]' % text, 'wd_heading', color, 'right', '<visible>%s</visible>' % visible)
            body += u.tap(p, 9100 + n, CARD_L, top, CARD_W, ROW_H)
        y += ROW_H * (last - first) + GROUP_GAP
    return ('<?xml version="1.0" encoding="UTF-8"?><!-- Kodi-iOS player controls: approved first-run checklist, desktop (wide) -->'
            '<window type="dialog"><defaultcontrol always="true">9100</defaultcontrol><controls>' + body + '</controls></window>')


ORDER = (9100, 9101, 9102, 9103, 9104, 9105, 9200, 9201)


def navigate(xml):
    """Up and Down walk the six steps, and the main button and Skip; Left from a step goes to the main button, Right from either button to the first step."""
    import xml.etree.ElementTree as ET
    steps, buttons = ORDER[:6], ORDER[6:]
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


def install(skin):
    text = navigate(page())
    text = '<?xml version="1.0" encoding="UTF-8"?>\n' + text if not text.startswith('<?xml') else text
    target = Path(skin) / '1080i' / NAME
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]

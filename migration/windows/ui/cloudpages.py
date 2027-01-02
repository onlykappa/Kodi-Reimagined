"""Windows-only pages for browsing cloud files, at desktop size: IOSFilesBrowser.xml (files_browser.py: Premiumize "Browse My Files", Google Drive "My Drive", Search and Exports) and
IOSDriveAccount.xml (one Google Drive account, drive_accounts_page.account_page). Same ids and window properties as the shared phone layout:
files browser: back 9001, the list 9300 (ListItem.Label, Label2, Property(kind) folder|video, Property(first)), Window properties title, busy, empty;
Drive account: back 9001, 9611 Use for new downloads, 9612 My Drive, 9613 Search, 9002 More; properties name, initial, tint, multi, here, other."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import settings_page as sp

BROWSER = 'IOSFilesBrowser.xml'
ACCOUNT = 'IOSDriveAccount.xml'
MARGIN = 90
W = 1740
CARD_R = 26
ROW = 84
TOP = 170
LIST_H = 800
BLUE, ORANGE, GREEN, SILVER, RED = 'FF0A84FF', 'FFFF9F0A', 'FF30D158', 'FF636366', 'FFFF453A'


def _window(first, controls):
    root = ET.fromstring('<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s</controls></window>'
                         % (first, p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + controls))
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS: cloud pages, desktop -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def _rim(w, h, visible):
    return (p.surface(0, 0, w, h, 'round_s.png', 'FFFFFFFF', CARD_R, visible) + p.surface(3, 3, w - 6, h - 6, 'round_s.png', 'FF2C2C2E', CARD_R - 3, visible))


def files_browser_xml():
    tile = 52
    kind = lambda v: 'String.IsEqual(ListItem.Property(kind),%s)' % v

    def item(focus):
        tag = 'focusedlayout' if focus else 'itemlayout'
        out = '<%s width="%d" height="%d">' % (tag, W, ROW)
        if focus:
            out += _rim(W, ROW, '<visible>Control.HasFocus(%d)</visible>' % 9300)
        out += p.image(110, 0, W - 134, 1, p.MEDIA + 'white.png', '24EBEBF5', '<visible>!String.IsEqual(ListItem.Property(first),1)</visible>')
        out += p.surface(24, (ROW - tile) // 2, tile, tile, 'tile84.png', BLUE, 24, '<visible>%s</visible>' % kind('folder'))
        out += p.surface(24, (ROW - tile) // 2, tile, tile, 'tile84.png', ORANGE, 24, '<visible>%s</visible>' % kind('video'))
        out += p.icon(32, (ROW - tile) // 2 + 8, tile - 16, 'folder.png', p.WHITE, '<visible>%s</visible>' % kind('folder'))
        out += p.icon(32, (ROW - tile) // 2 + 8, tile - 16, 'film.png', p.WHITE, '<visible>%s</visible>' % kind('video'))
        out += p.label(110, 0, W - 110 - 330, ROW, '$INFO[ListItem.Label]', 'wd_button', p.WHITE, 'left', '<aligny>center</aligny><scroll>false</scroll>')
        out += p.label(W - 64 - 34 - 220, 0, 220, ROW, '$INFO[ListItem.Label2]', 'wd_caption', p.GREY, 'right', '<aligny>center</aligny><scroll>false</scroll>')
        out += p.icon(W - 52, (ROW - 22) // 2, 22, 'chevron-right.png', p.GREY, '<visible>%s</visible>' % kind('folder'))
        return out + '</%s>' % tag

    card = p.surface(MARGIN, TOP, W, LIST_H, 'round_s.png', p.SURFACE, CARD_R)
    lst = ('<control type="list" id="9300"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>0</itemgap>'
           '<onup>9001</onup><scrolltime tween="cubic" easing="out">160</scrolltime>%s%s</control>' % (MARGIN, TOP, W, LIST_H, item(False), item(True)))
    state = ''.join([
        p.label(MARGIN, TOP + 300, W, 50, 'Loading\u2026', 'wd_body', p.GREY, 'center', '<visible>!String.IsEmpty(Window().Property(busy))</visible>'),
        p.label(MARGIN, TOP + 300, W, 50, '$INFO[Window().Property(empty)]', 'wd_body', p.GREY, 'center', '<visible>String.IsEmpty(Window().Property(busy)) + !String.IsEmpty(Window().Property(empty))</visible>')])
    arrow = p.nav_button(9001, MARGIN - 18, 40, 'chevron-left.png', [('', 'Close')], '<ondown>9300</ondown>')
    title = p.label(MARGIN + 100, 40, 1500, 108, '$INFO[Window().Property(title)]', 'wd_page', p.WHITE, 'left', '<scroll>false</scroll>')
    return _window(9300, card + lst + state + title + arrow)


def _row(ident, y, glyph, tint, name, sub, first, nav, value=''):
    h = 100
    out = ('<control type="button" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s</control>' % (ident, y, W, h, nav))
    focus = '<visible>Control.HasFocus(%d)</visible>' % ident
    out += p.surface(0, y, W, h, 'round_s.png', 'FFFFFFFF', CARD_R, focus) + p.surface(3, y + 3, W - 6, h - 6, 'round_s.png', 'FF2C2C2E', CARD_R - 3, focus)
    if not first:
        out += p.image(110, y, W - 134, 1, p.MEDIA + 'white.png', '24EBEBF5', '<visible>!Control.HasFocus(%d)</visible>' % ident)
    out += p.surface(28, y + 18, 64, 64, 'tile84.png', tint, 18) + p.icon(37, y + 27, 46, glyph, p.WHITE)
    out += p.label(120, y + 12, W - 120 - 200, 46, name, 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>')
    out += p.label(120, y + 56, W - 120 - 200, 36, sub, 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
    return out + p.icon(W - 62, y + 39, 22, 'chevron-right.png', p.GREY)


def drive_account_xml():
    P = lambda k: '$INFO[Window().Property(%s)]' % k
    multi = '!String.IsEmpty(Window().Property(multi))'
    here = '!String.IsEmpty(Window().Property(here))'
    av = 120
    card = ('<control type="group"><width>%d</width><height>%d</height>' % (W, av + 56) + p.surface(0, 0, W, av + 56, 'round_s.png', p.SURFACE, CARD_R) +
            p.surface(28, 28, av, av, 'avatar_s.png', P('tint')) + p.label(28, 28, av, av, P('initial'), 'wd_heading', p.WHITE, 'center', '<aligny>center</aligny>') +
            p.label(28 + av + 32, 44, W - av - 150, 50, P('name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(28 + av + 32, 96, W - av - 150, 36, 'Google Drive', 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') + '</control>')
    heading = lambda text, vis='': '<control type="group">%s<width>%d</width><height>64</height>%s</control>' % (
        '<visible>%s</visible>' % vis if vis else '', W, p.label(28, 0, W, 56, text.upper(), 'wd_caption', p.GREY, 'left', '<aligny>bottom</aligny>'))
    spacer = lambda h: '<control type="group"><width>%d</width><height>%d</height></control>' % (W, h)
    group = lambda h, inner, vis='': '<control type="group">%s<width>%d</width><height>%d</height>%s%s</control>' % (
        '<visible>%s</visible>' % vis if vis else '', W, h, p.surface(0, 0, W, h, 'round_s.png', p.SURFACE, CARD_R), inner)
    use = ('<control type="group"><visible>!%s</visible>' % here +
           p.label(120, 12, W - 320, 46, 'Use for new downloads', 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
           p.label(120, 56, W - 320, 36, 'Downloads now go to %s' % P('other'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') + '</control>' +
           '<control type="group"><visible>%s</visible>' % here +
           p.label(120, 12, W - 320, 46, 'Downloads go here', 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
           p.label(120, 56, W - 320, 36, 'New downloads upload to this account', 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') +
           p.icon(W - 90, 28, 44, 'check.png', GREEN, '<visible>%s</visible>' % here) + '</control>')
    use_button = ('<control type="button" id="9611"><left>0</left><top>0</top><width>%d</width><height>100</height><label></label><texturefocus /><texturenofocus /><onup>9001</onup><ondown>9612</ondown></control>' % W +
                  _rim(W, 100, '<visible>Control.HasFocus(9611)</visible>') + p.surface(28, 18, 64, 64, 'tile84.png', GREEN, 18) + p.icon(37, 27, 46, 'cloud.png', p.WHITE) + use)
    browse = (_row(9612, 0, 'folder.png', BLUE, 'My Drive', 'Every folder and video in this account', True, '<onup condition="%s">9611</onup><onup>9001</onup><ondown>9613</ondown>' % multi) +
              _row(9613, 100, 'magnifying-glass.png', SILVER, 'Search', 'Find a video by name', False, '<onup>9612</onup><ondown>9614</ondown>'))
    where = _row(9614, 0, 'circle-down.png', BLUE, 'Where downloads go', P('route'), True, '<onup>9613</onup><ondown>9002</ondown>')
    more = _row(9002, 0, 'ellipsis.png', SILVER, 'More', 'Exports and Remove account', True, '<onup>9614</onup>')
    body = (card + spacer(10) + heading('Downloads', multi) + group(100, use_button, multi) + heading('Browse') + group(200, browse) + spacer(30) + group(100, where) + spacer(30) + group(100, more) + spacer(120))
    shell = ('<control type="grouplist" id="9300"><left>%d</left><top>170</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap>'
             '<usecontrolcoords>true</usecontrolcoords>%s</control>' % (MARGIN, W, body))
    arrow = p.nav_button(9001, MARGIN - 18, 40, 'chevron-left.png', [('', 'Close')], '<ondown>9612</ondown>')
    title = p.label(MARGIN + 100, 40, 900, 108, 'Google Drive', 'wd_page', p.WHITE, 'left')
    return _window(9612, shell + title + arrow)


def install(skin):
    done = []
    for name, build in ((BROWSER, files_browser_xml), (ACCOUNT, drive_account_xml)):
        target = Path(skin) / '1080i' / name
        text = build()
        if target.is_file() and target.read_text(encoding='utf-8') == text:
            continue
        target.write_text(text, encoding='utf-8')
        done.append(name)
    return done

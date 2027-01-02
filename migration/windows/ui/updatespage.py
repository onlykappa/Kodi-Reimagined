"""Windows-only: Check for updates, one page of our own (Version 1.2 board 40 Design/Boards/v1.2/settings-13-updates-mockups.html, approved by the owner
2026-12-23). It replaces the updater's plain Kodi boxes (an OK box, a yes/no box and a progress box): no plain pop-up shows on the way to an update.

IOSUpdates.xml, opened by updater.py (Windows bootstrap), which sets the window properties and handles the presses:
  up.state   checking | current | ready | downloading | restarting | nocheck | failed
  up.title, up.sub          the card's two lines (You are up to date / Version 1.1 · checked just now, Could not check / Check your internet connection ...)
  up.name, up.size, up.keep the new version's name, its size and "Your accounts, library and settings stay." (state ready)
  up.heading, up.notes      "New since ..." and the release notes, as Kodi text with [B] (state ready); the notes box scrolls, the buttons never move
  up.done                   "303 of 488 MB" (state downloading); the bar is progress control 9620 (setPercent)
State restarting (Sir, 2026-12-27): the download card with "Restarting to update", its bar full, no number and no Cancel; Back does nothing.
Buttons: 9611 Check again, 9612 Close, 9613 Update now, 9614 Later, 9615 Cancel, 9616 Try again; 9631 is the notes' scroll bar (Right from the buttons goes
into the notes, Up and Down scroll, Left goes back). Back (9001) closes; while downloading it cancels, like Cancel.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import addonshome as home
import capsule

NAME = 'IOSUpdates.xml'
W, H, M = home.W, home.H, home.M
BACK, BLUE, CARD_R = home.BACK, home.BLUE, home.CARD_R
GREEN, RED, CARD, GREY = 'FF30D158', 'FFFF453A', 'FF1C1C1E', capsule.GREY
CHECK_AGAIN, CLOSE, UPDATE_NOW, LATER, CANCEL, TRY_AGAIN = 9611, 9612, 9613, 9614, 9615, 9616
BAR, NOTES, SCROLL = 9620, 9630, 9631
TITLE_FONT = 'wd_v12_title'            # the board's 20 px bold card titles, at x 2 (board canvas 960 wide)
STATE = 'Window().Property(up.state)'
IS = lambda *states: '[%s]' % ' | '.join('String.IsEqual(%s,%s)' % (STATE, s) for s in states)
PROP = lambda key: '$INFO[Window().Property(%s)]' % key

# Screens 1, 4 and 5: one card in the middle. Screen 2 and 3: the version card on the left, the notes on the right.
CW = 1200
CX = (W - CW) // 2
TILE = 108                              # .big .ico 54 px
CARD_PAD = 56
LEFT_W = 580                            # screen 2: the version card (290 px), the notes take the rest
TOP = 180
NOTES_X = M + LEFT_W + 36
NOTES_W = W - M - NOTES_X
PANEL_H = H - TOP - 60


def _button(ident, x, y, w, text, fill, ink, moves, visible):
    v = '<visible>%s</visible>' % visible
    return (capsule.button(ident, x, y, w, capsule.BT_H, fill, v) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s%s</control>' % (ident, x, y, w, capsule.BT_H, moves, v) +
            capsule.words(x, y, w, capsule.BT_H, text, ink, v))


def _tile(x, y):
    """The round tile over the card's title: a tick on green (up to date), an arrow on blue (a new version, downloading), ! on red (a problem) and the
    turning arrows while it looks."""
    out = ''
    for states, fill, glyph in ((('current',), GREEN, 'check.png'), (('ready', 'downloading', 'restarting'), BLUE, 'download.png'),
                                (('nocheck', 'failed'), RED, 'triangle-exclamation.png')):
        v = '<visible>%s</visible>' % IS(*states)
        out += capsule.pill(x, y, TILE, TILE, fill, v) + p.icon(x + 30, y + 30, 48, glyph, 'FFFFFFFF', v)
    v = '<visible>%s</visible>' % IS('checking')
    out += capsule.pill(x, y, TILE, TILE, GREY, v)
    out += ('<control type="image"><left>%d</left><top>%d</top><width>48</width><height>48</height><texture colordiffuse="FFFFFFFF">%s</texture>'
            '<aspectratio>keep</aspectratio><animation effect="rotate" end="-360" center="auto" time="1200" loop="true" condition="true">Conditional</animation>%s</control>'
            % (x + 30, y + 30, p.ICONS + 'arrows-rotate.png', v))
    return out


def middle_card():
    """Screens 1, 4 and 5: the tile, the title, the line under it, the bar while downloading, and the buttons."""
    shown = IS('checking', 'current', 'downloading', 'restarting', 'nocheck', 'failed')
    tall = IS('downloading', 'restarting')      # the cards with the bar
    h_short = CARD_PAD + TILE + 28 + 56 + 46 + 40 + capsule.BT_H + CARD_PAD
    h_tall = h_short + 20 + 16 + 46
    h_bar = CARD_PAD + TILE + 28 + 56 + 46 + 20 + 20 + CARD_PAD      # restarting: the card ends under its bar, there is nothing to press
    out = ''
    y = (H - h_tall) // 2 + 40                       # the downloading card's top; the shorter card sits 41 lower, so everything moves with it
    drop = (h_tall - h_short) // 2
    for h, top, cond in ((h_short, y + drop, '%s + !%s' % (shown, tall)), (h_tall, y, IS('downloading')), (h_bar, y, IS('restarting'))):
        out += p.surface(CX, top, CW, h, 'round_s.png', CARD, CARD_R, '<visible>%s</visible>' % cond)      # restarting keeps the top, so nothing jumps
    body = ''
    for top, cond in ((y + drop, '%s + !%s' % (shown, tall)), (y, tall)):
        v = '<visible>%s</visible>' % cond
        ty = top + CARD_PAD
        body += '<control type="group"><visible>%s</visible>' % cond + _tile(CX + (CW - TILE) // 2, ty) + '</control>'
        ty += TILE + 28
        body += p.label(CX + 40, ty, CW - 80, 56, '[B]%s[/B]' % PROP('up.title'), TITLE_FONT, p.WHITE, 'center', '<scroll>false</scroll>' + v)
        body += p.label(CX + 40, ty + 56, CW - 80, 46, PROP('up.sub'), capsule.BODY_FONT, p.GREY, 'center', '<scroll>false</scroll>' + v)
    # the bar (downloading and restarting)
    by = y + CARD_PAD + TILE + 28 + 56 + 46 + 20
    bar = ('<control type="progress" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>20</height>'
           '<texturebg border="10" colordiffuse="%s">%s</texturebg><midtexture border="10" colordiffuse="%s">%s</midtexture><visible>%s</visible></control>'
           % (BAR, CX + 64, by, CW - 128, GREY, p.MEDIA + capsule.texture(20), BLUE, p.MEDIA + capsule.texture(20), tall))
    bar += p.label(CX + 40, by + 20 + 8, CW - 80, 46, PROP('up.done'), capsule.BODY_FONT, p.GREY, 'center', '<visible>%s</visible>' % IS('downloading'))
    # the buttons: two side by side (screens 1 and 5), or Cancel across (screen 4)
    inner = CW - 2 * 64
    (l1, l2), w2 = capsule.split(inner, 2)
    short_y = y + drop + h_short - CARD_PAD - capsule.BT_H
    tall_y = y + h_tall - CARD_PAD - capsule.BT_H
    up = '<onup>%d</onup>' % BACK
    buttons = (_button(CHECK_AGAIN, CX + 64 + l1, short_y, w2, 'Check again', BLUE, p.WHITE, up + '<onright>%d</onright><onleft>%d</onleft>' % (CLOSE, CHECK_AGAIN), IS('current')) +
               _button(TRY_AGAIN, CX + 64 + l1, short_y, w2, 'Try again', BLUE, p.WHITE, up + '<onright>%d</onright><onleft>%d</onleft>' % (CLOSE, TRY_AGAIN), IS('nocheck', 'failed')) +
               _button(CLOSE, CX + 64 + l2, short_y, w2, 'Close', GREY, p.WHITE,
                       up + '<onleft condition="%s">%d</onleft><onleft condition="!%s">%d</onleft><onright>%d</onright>' % (IS('current'), CHECK_AGAIN, IS('current'), TRY_AGAIN, CLOSE),
                       IS('current', 'nocheck', 'failed')) +
               _button(CANCEL, CX + 64, tall_y, inner, 'Cancel', BLUE, p.WHITE, up + '<onleft>%d</onleft><onright>%d</onright>' % (CANCEL, CANCEL), IS('downloading')))
    return out + body + bar + buttons


def ready(TOP=TOP, PANEL_H=PANEL_H):
    """Screens 2 and 3: the version card with Update now and Later, and the notes box that scrolls. Safe update (safeupdatepage.py) has them lower, under its blue box."""
    v = '<visible>%s</visible>' % IS('ready')
    x, y = M, TOP
    out = p.surface(x, y, LEFT_W, PANEL_H, 'round_s.png', CARD, CARD_R, v)
    ty = y + CARD_PAD
    out += '<control type="group">%s' % v + _tile(x + (LEFT_W - TILE) // 2, ty) + '</control>'
    ty += TILE + 28
    out += p.label(x + 30, ty, LEFT_W - 60, 56, '[B]%s[/B]' % PROP('up.name'), TITLE_FONT, p.WHITE, 'center', '<scroll>false</scroll>' + v)
    out += p.label(x + 30, ty + 56, LEFT_W - 60, 40, PROP('up.size'), capsule.BODY_FONT, p.GREY, 'center', v)
    out += ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>84</height><font>%s</font><textcolor>%s</textcolor><align>center</align>'
            '<label>%s</label>%s</control>' % (x + 30, ty + 98, LEFT_W - 60, capsule.BODY_FONT, p.GREY, PROP('up.keep'), v))
    bx, bw = x + 48, LEFT_W - 96
    b1 = ty + 98 + 84 + 40
    into = '<onright>%d</onright>' % SCROLL
    out += _button(UPDATE_NOW, bx, b1, bw, 'Update now', BLUE, p.WHITE, '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft>%s' % (BACK, LATER, UPDATE_NOW, into), IS('ready'))
    out += _button(LATER, bx, b1 + capsule.BT_H + capsule.STACK, bw, 'Later', GREY, p.WHITE, '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft>%s' % (UPDATE_NOW, LATER, LATER, into), IS('ready'))
    # the notes: a card with a heading and a text box that scrolls; its scroll bar takes the focus (the board's .notes.f ring)
    ring = '<visible>%s + Control.HasFocus(%d)</visible>' % (IS('ready'), SCROLL)
    out += p.surface(NOTES_X - 6, y - 6, NOTES_W + 12, PANEL_H + 12, 'round_s.png', BLUE, CARD_R + 6, ring)
    out += p.surface(NOTES_X, y, NOTES_W, PANEL_H, 'round_s.png', CARD, CARD_R, v)
    out += p.label(NOTES_X + 48, y + 36, NOTES_W - 128, 56, '[B]%s[/B]' % PROP('up.heading'), capsule.NAME_FONT, p.WHITE, 'left', '<scroll>false</scroll>' + v)
    text_y = y + 36 + 56 + 16
    out += ('<control type="textbox" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>FFC7C7CC</textcolor>'
            '<autoscroll>false</autoscroll><pagecontrol>%d</pagecontrol><label>%s</label>%s</control>'
            % (NOTES, NOTES_X + 48, text_y, NOTES_W - 128, y + PANEL_H - 36 - text_y, capsule.BODY_FONT, SCROLL, PROP('up.notes'), v))
    out += ('<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>12</width><height>%d</height>'
            '<texturesliderbackground colordiffuse="33FFFFFF">%s</texturesliderbackground>'
            '<texturesliderbar colordiffuse="99FFFFFF">%s</texturesliderbar><texturesliderbarfocus colordiffuse="%s">%s</texturesliderbarfocus>'
            '<orientation>vertical</orientation><showonepage>false</showonepage><onleft>%d</onleft><onright>%d</onright>%s</control>'
            % (SCROLL, NOTES_X + NOTES_W - 40, y + 36, PANEL_H - 72, p.MEDIA + 'white.png', p.MEDIA + 'white.png', BLUE, p.MEDIA + 'white.png',
               UPDATE_NOW, SCROLL, v))
    return out


def page():
    title = p.label(M + 78 + 30, 36, 1300, 78, '[B]Check for updates[/B]', 'wd_s_title', p.WHITE, 'left', '<aligny>center</aligny>')
    down = ''.join('<ondown condition="%s">%d</ondown>' % (IS(*s), b) for s, b in ((('current',), CHECK_AGAIN), (('nocheck', 'failed'), TRY_AGAIN),
                                                                                       (('ready',), UPDATE_NOW), (('downloading',), CANCEL)))
    back = home.back(down, BACK, '', M)
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + middle_card() + ready() + back + title
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows Check for updates (Version 1.2 board settings-13) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><zorder>2</zorder>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><controls>%s</controls></window>\n' % (BACK, body))


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]

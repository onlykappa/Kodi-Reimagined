"""Windows-only: loading and progress (Version 1.2 board 40 Design/Boards/v1.2/popups-03-loading-mockups.html, approved by the owner 2026-12-23).

IOSLoading.xml, screen 3: the card with the turning ring, what it is doing, the item, one bar and a count, and Cancel. Opened (modeless) by
loading.Card (shared bootstrap lib), which stands in for Kodi's DialogProgress: create / update / iscanceled / close.
  ld.title, ld.sub, ld.count     Looking up titles / Movie name / 22 of 40; the bar is progress control 9821 (setPercent)
Cancel (9822) has the focus; it and Back set the flag the caller polls (iscanceled).

DialogExtendedProgressBar.xml, screen 4: the small corner note with the same ring ("Preparing · Getting this ready"). Our own background waits keep
Kodi's background box (it never takes focus) and set Window(home).Property(KodiIOS.Note) to its heading (loading.Note); the note is drawn only while the two are the same,
from the box's own heading (30) and text (31). Every other add-on's background box stays hidden as before (skin_textures.hidden_box). The note
also stays hidden while an approved loader or sheet is on screen (Advisor ruling 1: never two loaders).

Sizes are the board's CSS x 2 (frame 960 px for 1920).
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
import skin_textures
import holdmenu as hm

NAME, BOX, RING_NAME = 'IOSLoading.xml', 'DialogExtendedProgressBar.xml', 'IOSRing.xml'
W, H = hm.W, hm.H
BAR, CANCEL = 9821, 9822
TRACK = 'FF48484A'
PROP = lambda key: '$INFO[Window().Property(%s)]' % key
NOTE = 'Window(home).Property(KodiIOS.Note)'
# Approved loaders and sheets that already say what is happening (Advisor ruling 1): the note keeps out of their way.
QUIET = ('!String.IsEmpty(Window(home).Property(KodiIOS.SheetHolds))',
         '[!String.IsEmpty(Window(home).Property(KodiIOS.WatchHold)) + !String.IsEmpty(Window(home).Property(KodiIOS.BusyHold))]',
         '!String.IsEmpty(Window(home).Property(IOSOpen.Title))',
         '!String.IsEmpty(Window(home).Property(Addon.Install.Name))')   # the add-on page's own install bar reads the same box (install_progress.py)
# Ours only: the box on screen must carry the very heading loading.Note put in the property. A property left by a script that died matches no other add-on's box.
NOTE_SHOWN = '!String.IsEmpty(%s) + String.IsEqual(Control.GetLabel(30),%s) + ![%s]' % (NOTE, NOTE, ' | '.join(QUIET))
MARK = '<!-- Kodi Reimagined Windows: loading note (board popups-03) -->'

# Screen 3: .sheet 520 wide, corner 24, padding 30 20 22; ring 38 (3 px); title 18 px; grey 13 px; bar 260 x 4; Cancel 3 px #8e8e93 edge.
CW, CR = 1040, 48
RING, RING_LINE = 76, 6
TEXTURES = {'load_card.png': lambda: p.rounded(128, 128, CR), 'load_track.png': lambda: skin_textures.arc(p, RING, RING_LINE, 1.0),
            'load_arc.png': lambda: skin_textures.arc(p, RING, RING_LINE, 0.25),
            'load_track_s.png': lambda: skin_textures.arc(p, 48, 6, 1.0), 'load_arc_s.png': lambda: skin_textures.arc(p, 48, 6, 0.25),
            'load_note.png': lambda: p.rounded(96, 96, 32), 'load_note_edge.png': lambda: p.outline(96, 96, 32, 2),
            'load_pill.png': lambda: p.rounded(92, 92, 46), 'load_pill_edge.png': lambda: p.outline(92, 92, 46, 6), 'load_bar.png': lambda: p.rounded(8, 8, 4)}
RING_Y, TITLE_Y, SUB_Y, BAR_Y, COUNT_Y, BUTTON_Y, CH = 60, 168, 222, 286, 310, 382, 518
BAR_W, BT_W, BT_H = 520, 240, 92
CX, CY = (W - CW) // 2, (H - CH) // 2


def spinner(x, y, size, small=False, extra=''):
    suffix = '_s' if small else ''
    return (p.surface(x, y, size, size, 'load_track%s.png' % suffix, TRACK, 0, extra) +
            '<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture colordiffuse="%s">%sload_arc%s.png</texture>'
            '<animation effect="rotate" end="-360" center="auto" time="900" loop="true" condition="true">Conditional</animation>%s</control>'
            % (x, y, size, size, hm.BLUE, p.MEDIA, suffix, extra))


def page():
    centre = lambda y, h, text, font, ink: p.label(CX + 40, CY + y, CW - 80, h, text, font, ink, 'center', '<aligny>center</aligny><scroll>false</scroll>')
    bx = (W - BAR_W) // 2
    body = p.surface(CX, CY, CW, CH, 'load_card.png', hm.CARD, CR)
    body += spinner((W - RING) // 2, CY + RING_Y, RING)
    body += centre(TITLE_Y, 52, '[B]%s[/B]' % PROP('ld.title'), hm.TITLE_FONT, p.WHITE)
    body += centre(SUB_Y, 40, PROP('ld.sub'), hm.SUB_FONT, hm.SUB)
    body += ('<control type="progress" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>8</height>'
             '<texturebg border="4" colordiffuse="%s">%sload_bar.png</texturebg><midtexture border="4" colordiffuse="%s">%sload_bar.png</midtexture></control>'
             % (BAR, bx, CY + BAR_Y, BAR_W, hm.GREY, p.MEDIA, hm.BLUE, p.MEDIA))
    body += centre(COUNT_Y, 40, PROP('ld.count'), hm.SUB_FONT, hm.SUB)
    x, y = (W - BT_W) // 2, CY + BUTTON_Y
    focus = 'Control.HasFocus(%d)' % CANCEL
    body += p.surface(x, y, BT_W, BT_H, 'load_pill.png', hm.GREY, BT_H // 2)
    body += p.surface(x, y, BT_W, BT_H, 'load_pill_edge.png', 'FF8E8E93', BT_H // 2, '<visible>%s</visible>' % focus)
    body += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
             '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright></control>' % (CANCEL, x, y, BT_W, BT_H, CANCEL, CANCEL, CANCEL, CANCEL))
    body += p.label(x, y, BT_W, BT_H, '[B]Cancel[/B]', hm.ROW_FONT, p.WHITE, 'center', '<aligny>center</aligny><scroll>false</scroll>')
    dim = p.image(0, 0, W, H, p.MEDIA + 'white.png', '99000000')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows loading card (Version 1.2 board popups-03, screen 3) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><zorder>3</zorder>'
            '<animation effect="fade" start="0" end="100" time="120">WindowOpen</animation><controls>%s%s</controls></window>\n' % (CANCEL, dim, body))


def ring():
    """The plain loading circle (Sir, 2026-12-26: an episode press "just needs the basic loader"): the tap circle's own ring (tapcircle.py), no card and no words. A window of its
    own, so that Back still cancels."""
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-Windows plain loading circle -->\n<window type="dialog"><zorder>3</zorder>'
            '<controls><control type="image"><centerleft>50%</centerleft><centertop>50%</centertop><width>96</width><height>96</height>'
            '<texture colordiffuse="FFFFFFFF">special://skin/extras/portrait/ring.png</texture><animation effect="fade" start="0" end="100" time="120">WindowOpen</animation>'
            '<animation effect="rotate" end="-360" center="auto" time="1000" loop="true" condition="true">Conditional</animation></control></controls></window>\n')


# Screen 4: .toast right 26, bottom 26, corner 16, padding 14 20, ring 24 (3 px), gap 14; 15 px bold and a 13 px grey line.
NOTE_W, NOTE_H = 440, 124
NOTE_X, NOTE_Y = W - 52 - NOTE_W, H - 52 - NOTE_H


def note():
    v = '<visible>%s</visible>' % NOTE_SHOWN
    out = p.surface(NOTE_X, NOTE_Y, NOTE_W, NOTE_H, 'load_note.png', hm.CARD, 32) + p.surface(NOTE_X, NOTE_Y, NOTE_W, NOTE_H, 'load_note_edge.png', hm.EDGE, 32)
    out += spinner(NOTE_X + 40, NOTE_Y + (NOTE_H - 48) // 2, 48, small=True)
    tx = NOTE_X + 40 + 48 + 28
    out += p.label(tx, NOTE_Y + 22, NOTE_X + NOTE_W - 40 - tx, 42, '[B]$INFO[Control.GetLabel(30)][/B]', hm.ROW_FONT, p.WHITE, 'left', '<aligny>center</aligny><scroll>false</scroll>')
    out += p.label(tx, NOTE_Y + 64, NOTE_X + NOTE_W - 40 - tx, 38, '$INFO[Control.GetLabel(31)]', hm.SUB_FONT, hm.SUB, 'left', '<aligny>center</aligny><scroll>false</scroll>')
    return '%s<control type="group">%s%s</control>' % (MARK, v, out)


def patch_box(skin):
    """Adds the note to Kodi's background box (DialogExtendedProgressBar.xml); its hidden controls stay. True when changed."""
    path = Path(skin) / '1080i' / BOX
    if not path.is_file():
        return False
    text = path.read_text(encoding='utf-8')
    if MARK in text:
        start = text.index(MARK)
        end = text.index('</controls>', start)
        text = text[:start] + text[end:]
    new = text.replace('</controls>', note() + '</controls>', 1)
    if new == path.read_text(encoding='utf-8'):
        return False
    path.write_text(new, encoding='utf-8')
    return True


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    done = hm.install_textures(skin)
    for name, draw in TEXTURES.items():
        if not (media / name).is_file():
            media.mkdir(parents=True, exist_ok=True)
            (media / name).write_bytes(draw())
            done.append(name)
    for name, text in ((NAME, page()), (RING_NAME, ring())):
        target = Path(skin) / '1080i' / name
        if not (target.is_file() and target.read_text(encoding='utf-8') == text):
            target.write_text(text, encoding='utf-8')
            done.append(name)
    if patch_box(skin):
        done.append(BOX + ' (loading note)')
    return done

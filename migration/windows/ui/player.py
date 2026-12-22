"""Windows-only video controls (VideoOSD.xml), drawn for a desktop window.

The shared controls (player_osd.py) are the Apple TV player's layout for the phone in landscape: back top left, five round icons top right (picture, speed,
audio, subtitles and Play on TV), back 10 / play / forward 10 in the middle, the title, the seek bar and the times at the bottom, Info and Continue Watching
under it. The phone keeps 150 units clear at each side for the rounded corners and the Dynamic Island; a desktop window has neither, so the margin is 90.
Play on TV is AirPlay, which the Windows edition does not have (DEC-WIN-003), so its icon goes and the other four slide to the right edge. A desktop has
no volume keys under the glass, so a speaker (mute) with a quieter / louder pair and the level sit at the right end of the row under the seek bar.
Ids, actions and properties of every other control are the shared page's; the shared module is asked for its page, with only the margin changed.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import player_osd

MARGIN = 90
ICON_STEP = 207                      # the freed Play on TV slot: the other icons move this far to the right
MUTE, QUIETER, LOUDER = 7151, 7152, 7153
ROW_TOP = 947
PLAY_ON_TV = 'String.IsEqual(Window(Home).Property(KodiWindows.PlayOnTV),true) + !VideoPlayer.Content(livetv)'   # when the corner button is drawn
NO_PLAY_ON_TV = '!String.IsEqual(Window(Home).Property(KodiWindows.PlayOnTV),true) | VideoPlayer.Content(livetv)'
STEP = 5                             # one tap on quieter / louder moves the volume this many of Kodi's steps


def _num(node, tag):
    try:
        return float(node.findtext(tag))
    except (TypeError, ValueError):
        return None


def _set(node, tag, value):
    child = node.find(tag)
    if child is not None:
        child.text = str(int(round(value)))


def _volume():
    """Mute, quieter, the level and louder, in a group pinned MARGIN from the right edge, level with Info and Continue Watching (each tap re-arms the
    controls' hide timer, as the shared controls' own buttons do)."""
    icons = 'special://skin/extras/icons/'
    media = 'special://skin/extras/portrait/'

    def button(ident, x, action, nav):
        clicks = ''.join('<onclick>%s</onclick>' % action for _ in range(STEP))        # Kodi's own step is 1; five is a step the ear notices
        return ('<control type="button" id="%d"><left>%d</left><top>0</top><width>100</width><height>100</height><texturefocus /><texturenofocus />'
                '%s%s</control>' % (ident, x, clicks, nav))

    def glyph(ident, x, icon, visible=''):
        vis = '<visible>%s</visible>' % visible if visible else ''
        return ('<control type="image"><left>%d</left><top>26</top><width>48</width><height>48</height><aspectratio>keep</aspectratio>'
                '<texture colordiffuse="FFFFFFFF">%s%s</texture>%s<animation effect="fade" start="100" end="70" time="0" condition="Control.HasFocus(%d)">Conditional</animation></control>'
                % (x + 26, icons, icon, vis, ident))
    body = button(MUTE, 0, 'Action(Mute)', '<onleft>7142</onleft><onright>%d</onright><onup>7131</onup>' % QUIETER)
    body += glyph(MUTE, 0, 'volume-high.png', '!Player.Muted') + glyph(MUTE, 0, 'volume-xmark.png', 'Player.Muted')
    body += button(QUIETER, 110, 'Action(VolumeDown)', '<onleft>%d</onleft><onright>%d</onright><onup>7131</onup>' % (MUTE, LOUDER))
    body += glyph(QUIETER, 110, 'minus.png')
    body += ('<control type="progress"><left>220</left><top>42</top><width>200</width><height>16</height><info>Player.Volume</info>'
             '<texturebg border="8" colordiffuse="4DFFFFFF">%sdot.png</texturebg><lefttexture /><midtexture border="8" colordiffuse="FFFFFFFF">%sdot.png</midtexture><righttexture /></control>'
             % (media, media))
    body += button(LOUDER, 430, 'Action(VolumeUp)', '<onleft>%d</onleft><onup>7131</onup>' % QUIETER)
    body += glyph(LOUDER, 430, 'plus.png')
    xml = player_osd.rearm('<control type="group"><right>%d</right><width>540</width><top>%d</top><height>100</height>%s</control>' % (MARGIN, ROW_TOP, body))
    return ET.fromstring(xml)


def fit_canvas(controls):
    """Owner, 2026-12-21 (3:2 laptop, 1280 canvas: "this doesn't fit screen"): the shared page places everything from the top of a 1080 canvas, so on a taller canvas the title,
    seek bar and button row stopped about 200 units above the bottom and the back 10 / play / forward 10 row sat above the middle. The row of round buttons goes in a 1080 group
    centred on the canvas, and everything drawn after it (logo, tagline, seek bar, times, Info row, Continue Watching) in a 1080 group pinned to the canvas bottom, the way the
    show page was fixed (05375894). On a 16:9 canvas both groups are the canvas itself, so nothing moves there. Ids, focus and actions are unchanged."""
    kids = list(controls)
    middle = next((n for n in kids if n.find('.//control[@id="7112"]') is not None), None)
    if middle is None:
        return
    at = kids.index(middle)
    centre = ET.fromstring('<control type="group"><left>0</left><centertop>50%</centertop><width>1920</width><height>1080</height></control>')
    bottom = ET.fromstring('<control type="group"><left>0</left><bottom>0</bottom><width>1920</width><height>1080</height></control>')
    for node in kids[at:]:
        controls.remove(node)
    centre.append(middle)
    for node in kids[at + 1:]:
        bottom.append(node)
    controls.insert(at, centre)
    controls.insert(at + 1, bottom)


def place(osd_xml=None):
    """The controls for a desktop. osd_xml is accepted so a test can hand in a page; by default the shared generator's own page is used."""
    saved = player_osd.EDGE
    try:
        player_osd.EDGE = MARGIN
        text = osd_xml if osd_xml is not None else player_osd.window()
    finally:
        player_osd.EDGE = saved
    root = ET.fromstring(text)
    controls = root.find('controls')
    right = next((g for g in controls.findall('control') if g.get('type') == 'group' and g.findtext('right') == '0' and g.find('.//control[@id="7102"]') is not None), None)
    if right is None:
        raise ValueError('The video controls have no Play on TV icon to take out')
    # Play on TV (AirPlay sending, approved mockup 2026-12-13: a simple round button in the top right corner, in the row with the other icons). The button stays where the phone has it and
    # opens the Windows flow (service.kodi.windows.bootstrap playontv). It is drawn only when the service says sending works on this PC (window property KodiWindows.PlayOnTV, set once the
    # AirPlay helper is packed and proven) and the video is not live TV. When it is not drawn the other icons slide right into its slot, so the row has no gap.
    kids = list(right)
    for node in kids:
        if node.get('id') == '7102':
            at = kids.index(node)
            glyph = kids[at + 1] if at + 1 < len(kids) else None
            for each in [node] + ([glyph] if glyph is not None and 'airplay.png' in (glyph.findtext('texture') or '') else []):
                for old in each.findall('visible'):
                    each.remove(old)
                ET.SubElement(each, 'visible').text = PLAY_ON_TV
            for old in node.findall('onclick'):
                node.remove(old)
            ET.SubElement(node, 'onclick').text = 'RunScript(service.kodi.windows.bootstrap,playontv)'
        else:
            ET.SubElement(node, 'animation', {'effect': 'slide', 'end': '%d,0' % ICON_STEP, 'time': '0', 'condition': NO_PLAY_ON_TV}).text = 'Conditional'
    controls.append(_volume())
    for node in controls.iter('control'):
        if node.get('id') == '7142':
            ET.SubElement(node, 'onright').text = str(MUTE)
        if node.get('id') in ('7122', '7123'):    # Audio and Subtitles open the approved Windows sheets (board 9), not the phone's side menus (owner photo 2026-12-12)
            # PC #122: the phone's button carries three onclicks (two with an OSD_Timeout / Player.Paused condition, one plain). Every one was pointed at the Windows sheet, so one Enter
            # opened three stacked sheets and Back needed three presses. One plain onclick is kept.
            clicks = node.findall('onclick')
            for extra in clicks[:-1]:
                node.remove(extra)
            for click in clicks[-1:]:
                click.attrib.pop('condition', None)
                click.text = 'RunScript(service.kodi.windows.bootstrap,%s)' % ('audiosettings' if node.get('id') == '7122' else 'subtitlesettings')
        if node.get('id') == '7123':
            for old in node.findall('onright'):
                node.remove(old)
        if node.get('id') == '7113':
            for old in node.findall('onup'):
                old.text = '7123'
    fit_canvas(controls)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, desktop -->\n' % player_osd.MARKER + ET.tostring(root, encoding='unicode')


def menus(track_xml, picture_xml):
    """The Subtitles / Audio sheet keeps the same margin as the controls (it hung 140 from the right for the Dynamic Island), and the Picture sheet, drawn 560
    from the right for the phone's wider screen, sits in the middle of the window."""
    track = track_xml.replace('<right>140</right>', '<right>%d</right>' % MARGIN, 1)
    picture = picture_xml.replace('<right>560</right>', '<centerleft>50%</centerleft>', 1)
    return track, picture


INFO_FILE = 'Custom_1193_VideoOSDInfo.xml'
INFO_WIDER = 235                     # the card was 1505 wide from x 150; on a desktop it runs from MARGIN to the seek bar's right end (1920 - MARGIN)


def info(info_xml):
    """The Info card (episode still, title, plot, tags) starts where the controls do and ends where the seek bar does. Run again on its own output it changes
    nothing (the card's left edge says it has been done)."""
    root = ET.fromstring(info_xml)
    card = next((g for g in root.iter('control') if g.get('type') == 'group' and _num(g, 'width') == 1505), None)
    if card is None:
        return info_xml
    _set(card, 'left', MARGIN)
    _set(card, 'width', 1505 + INFO_WIDER)
    for node in card.iter('control'):
        if node is card:
            continue
        left, width = _num(node, 'left'), _num(node, 'width')
        if left == 1387:                                   # the close button hangs on the right edge
            _set(node, 'left', left + INFO_WIDER)
        elif width == 1505 or (left == 704 and width) or width == 1429:
            _set(node, 'width', width + INFO_WIDER)       # the card's surface, the title and plot column, the tag row
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: info card (board 08), desktop -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    done = []
    folder = Path(skin) / '1080i'
    target = folder / 'VideoOSD.xml'
    if not target.is_file():
        raise ValueError('The skin has no VideoOSD.xml')
    text = target.read_text(encoding='utf-8')
    new = place()
    if new != text:
        target.write_text(new, encoding='utf-8')
        done.append('VideoOSD.xml')
    track, picture = folder / 'IOSTrackMenu.xml', folder / 'IOSPictureMenu.xml'
    if track.is_file() and picture.is_file():
        old_t, old_p = track.read_text(encoding='utf-8'), picture.read_text(encoding='utf-8')
        new_t, new_p = menus(old_t, old_p)
        for path, old, fresh in ((track, old_t, new_t), (picture, old_p, new_p)):
            if fresh != old:
                path.write_text(fresh, encoding='utf-8')
                done.append(path.name)
    card = folder / INFO_FILE
    if card.is_file():
        old = card.read_text(encoding='utf-8')
        if 'desktop -->' not in old:
            card.write_text(info(old), encoding='utf-8')
            done.append(INFO_FILE)
    return done

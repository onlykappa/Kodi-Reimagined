"""The Skip intro button of both phones (board v1.5/player-02-skip-intro, approved 2026-12-30, screens 4a to 4e). A video always lies on its side here, so there is no standing one.

One button and one note, drawn into two windows by portrait.py: VideoFullScreen.xml (controls hidden) and VideoOSD.xml (controls shown). It stands in the same place in both, 14 points
higher than on the board (Designer, 2026-12-30): there it lay on a long title and on the touch area of the bar.

Over the video alone Kodi keeps every click for itself (CGUIWindowFullScreen opens the controls), so no button there would ever get a tap. A finger first moves the focus to what lies under
it, so the touch keymap makes a tap over the video a Select (TAP), which presses what has the focus: this button, or else the clear one behind it, which hands Kodi the click as before.

Every control here has a number: Kodi hides whatever has the number 0 in that window when a video starts (its old "blue bar"), and a control without a number has 0 (rig, 2026-12-30).

When it shows and where a press goes is skip_intro.py's (shared with Windows). Text only: nothing here asks Kodi or reads a setting."""
import re

PLACE = 'KodiIOS.SkipIntro'        # where a press goes; empty: no button
DONE = 'KodiIOS.SkipIntroDone'     # set for two seconds after a press
BUTTON, ALONE = 7161, 7162         # with the controls shown, and over the video alone
NOTE, NOTE_ALONE, TITLE, BEHIND = 7163, 7164, 7165, 7166
TAP = '<tap>Select</tap>'             # for <FullScreenVideo><touch>, only together with the clear button (BEHIND) in VideoFullScreen.xml
PLAY = 7112
TOP, HEIGHT = 688, 112             # the bar takes touches from 806 on
WIDEST = 560                       # the button is as wide as its words; German has the longest
GLYPH = 72                         # the arrows fill half of their picture
ROOM_FOR_GLYPH = '\u00a0' * 5      # the button measures its label, so this makes the room for the arrows
UP = '!String.IsEmpty(Window(Home).Property(%s)) + String.IsEmpty(Window(Home).Property(KodiIOS.TV.Starting))' % PLACE
NOTE_SIZE = (710, 96)              # 256 x 34 points
NOTE_TOP, NOTE_UNDER_ICONS = 55, 230      # with the controls shown its place belongs to the icons


def fades(leave):
    return ('<animation effect="fade" start="0" end="100" time="200">Visible</animation>'
            '<animation effect="fade" start="100" end="0" time="%d">Hidden</animation>' % leave)


def button(osd, clicks, ident, visible):
    # <enable>: Kodi still finds a button in a hidden group, and a tap there showed the note without a jump (rig, 2026-12-30)
    pairs = [c if isinstance(c, (tuple, list)) else ('', c) for c in clicks]      # (condition, command); '' or a plain command: always
    if ident == ALONE:      # it keeps the focus when it goes, and Kodi presses it all the same: then the press is a tap on the video like any other
        pairs = [('![%s]' % visible, 'Action(leftclick)')] + [(visible + (' + [%s]' % when if when else ''), command) for when, command in pairs]
    onclick = ''.join('<onclick%s>%s</onclick>' % (' condition="%s"' % osd.e(when) if when else '', osd.e(command)) for when, command in pairs)
    face = '<texture%s border="56">' + osd.MEDIA + 'glass_112.png</texture%s>'
    return ('<control type="group" id="%d0"><right>%d</right><top>%d</top><width>%d</width><height>%d</height><visible>%s</visible>%s'
            '<control type="grouplist" id="%d1"><left>0</left><top>0</top><width>%d</width><height>%d</height><orientation>horizontal</orientation><align>right</align>'
            '<control type="button" id="%d"><width max="%d">auto</width><height>%d</height>%s%s<label>Skip intro%s</label><font>font_huge_bold</font><textcolor>FFFFFFFF</textcolor>'
            '<focusedcolor>FFFFFFFF</focusedcolor><disabledcolor>FFFFFFFF</disabledcolor><enable>%s</enable><textoffsetx>50</textoffsetx><align>left</align><aligny>center</aligny>%s</control></control>'
            '<control type="image" id="%d2"><right>30</right><top>%d</top><width>%d</width><height>%d</height><aspectratio>keep</aspectratio><texture>%sforward-fast.png</texture></control></control>'
            % (ident, osd.EDGE, TOP, WIDEST, HEIGHT, osd.e(visible), fades(500), ident, WIDEST, HEIGHT, ident, WIDEST, HEIGHT, face % ('focus', 'focus'), face % ('nofocus', 'nofocus'), ROOM_FOR_GLYPH, osd.e(visible),
               onclick, ident, (HEIGHT - GLYPH) // 2, GLYPH, GLYPH, osd.ICONS))


def note(osd, ident, top, visible=''):
    width, height = NOTE_SIZE
    return ('<control type="group" id="%d"><centerleft>50%%</centerleft><top>%d</top><width>%d</width><height>%d</height><visible>%s</visible>%s'
            '<control type="image" id="%d1"><width>%d</width><height>%d</height><texture border="48">%sglass_96.png</texture></control>'
            '<control type="label" id="%d2"><width>%d</width><height>%d</height><font>font_midi_bold</font><textcolor>FFFFFFFF</textcolor><align>center</align><aligny>center</aligny>'
            '<label>Skipped the intro</label></control></control>'
            % (ident, top, width, height, osd.e('!String.IsEmpty(Window(Home).Property(%s))' % DONE + visible), fades(300), ident, width, height, osd.MEDIA, ident, width, height))


def without(xml, ident):
    """xml without our group of that number (a phone reads its own VideoFullScreen.xml back)."""
    start = xml.find('<control type="group" id="%d">' % ident)
    if start < 0:
        return xml
    depth = 0
    for tag in re.finditer(r'<control\b[^>]*?(/?)>|</control>', xml[start:]):
        depth += -1 if tag.group(0) == '</control>' else 0 if tag.group(1) else 1
        if not depth:
            return xml[:start] + xml[start + tag.end():]
    return xml


def add(xml, parts):
    head, end, tail = xml.rpartition('</controls>')
    return head + parts + end + tail


def shared():
    """(player_osd, the commands of a press), or None while the shared part is not in the app: then the windows stay as they are."""
    try:
        import player_osd
        import skip_intro
        return player_osd, skip_intro.clicks()
    except (ImportError, AttributeError):
        return None


def video_window(xml):
    """VideoFullScreen.xml with the button and the note over the video alone; the controls bring their own."""
    parts = shared()
    if not parts or '</controls>' not in (xml or ''):
        return xml
    osd, clicks = parts
    for ident in (BEHIND * 10, ALONE * 10, NOTE_ALONE):
        xml = without(xml, ident)
    alone = ' + ' + osd.HIDE_CONDITION
    behind = ('<control type="group" id="%d0"><control type="button" id="%d"><left>0</left><top>0</top><right>0</right><bottom>0</bottom><texturefocus /><texturenofocus /><label></label>'
              '<onclick>Action(leftclick)</onclick></control></control>' % (BEHIND, BEHIND))
    return add(xml, behind + button(osd, clicks, ALONE, UP + alone) + note(osd, NOTE_ALONE, NOTE_TOP, alone))


def short_title(osd, xml):
    """The controls' title ends before the button while that shows. It gets its width back when the button has faded out."""
    old = re.search(r'<control type="label"><left>%d</left><right>%d</right><top>760</top>.*?</control>' % (osd.EDGE, osd.EDGE), xml, re.S)
    if not old:
        return xml
    whole = re.sub(r'<visible>.*?</visible>', '', old.group(0))

    def when(label, visible, animation):
        return label.replace('</control>', '<visible>%s</visible>%s</control>' % (osd.e(visible), animation))
    # Two lines beside the button (Designer, 2026-12-30): Kodi rounds the lines that fit in the height up, and a line is 45 high. Same middle as the whole title.
    short = whole.replace('<right>%d</right>' % osd.EDGE, '<right>%d</right>' % (osd.EDGE + WIDEST + 40)).replace('<top>760</top><height>100</height>', '<top>768</top><height>84</height>')
    return xml.replace(old.group(0), '<control type="group" id="%d"><visible>!%s</visible>%s%s</control>' % (
        TITLE, osd.PANEL, when(whole, '![%s]' % UP, '<animation effect="fade" start="0" end="100" time="1" delay="500">Visible</animation>'),
        when(short, UP, '<animation effect="fade" start="100" end="0" time="1" delay="500">Hidden</animation>')))


def controls(xml):
    """VideoOSD.xml with the button above the end of the bar. It makes room for Continue Watching and for the picture card of a finger on the bar."""
    parts = shared()
    if not parts or '</controls>' not in (xml or ''):
        return xml
    osd, clicks = parts
    for ident in (BUTTON * 10, NOTE):
        xml = without(xml, ident)
    if 'id="%d"' % TITLE not in xml:
        xml = short_title(osd, xml)
    visible = UP + ' + !%s + ![Player.Seeking + Control.HasFocus(7131)]' % osd.PANEL
    ours = button(osd, ['SetFocus(%d)' % PLAY] + list(clicks), BUTTON, visible)
    ours = ours.replace('<onclick>', '<onleft>7113</onleft><onup>7113</onup><ondown>7131</ondown><onclick>', 1)
    return add(xml, osd.rearm(ours) + note(osd, NOTE, NOTE_UNDER_ICONS))

"""Windows-only video controls (VideoOSD.xml), drawn for a desktop window.

The shared controls (player_osd.py) are the Apple TV player's layout for the phone in landscape: back top left, five round icons top right (picture, speed,
audio, subtitles and Play on TV), back 10 / play / forward 10 in the middle, the title, the seek bar and the times at the bottom, Info and Continue Watching
under it. The phone keeps 150 units clear at each side for the rounded corners and the Dynamic Island; a desktop window has neither, so the margin is 90.
Play on TV is AirPlay, which the Windows edition does not have (DEC-WIN-003), so its icon goes and the other four slide to the right edge. A desktop has
no volume keys under the glass, so a speaker (mute) with a quieter / louder pair and the level sit at the right end of the row under the seek bar.
Ids, actions and properties of every other control are the shared page's; the shared module is asked for its page, with only the margin changed.
"""
import itertools
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(shared_files.LIB))
import player_osd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import capsule
import focusring
import skip_intro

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

    def button(ident, x, action):
        clicks = ''.join('<onclick>%s</onclick>' % action for _ in range(STEP))        # Kodi's own step is 1; five is a step the ear notices
        return ('<control type="button" id="%d"><left>%d</left><top>0</top><width>100</width><height>100</height><texturefocus /><texturenofocus />'
                '%s</control>' % (ident, x, clicks))

    def glyph(ident, x, icon, visible=''):
        vis = '<visible>%s</visible>' % visible if visible else ''
        return ('<control type="image"><left>%d</left><top>26</top><width>48</width><height>48</height><aspectratio>keep</aspectratio>'
                '<texture colordiffuse="FFFFFFFF">%s%s</texture>%s<animation effect="fade" start="100" end="70" time="0" condition="Control.HasFocus(%d)">Conditional</animation></control>'
                % (x + 26, icons, icon, vis, ident))
    body = button(MUTE, 0, 'Action(Mute)')
    body += glyph(MUTE, 0, 'volume-high.png', '!Player.Muted') + glyph(MUTE, 0, 'volume-xmark.png', 'Player.Muted')
    body += button(QUIETER, 110, 'Action(VolumeDown)')
    body += glyph(QUIETER, 110, 'minus.png')
    body += ('<control type="progress"><left>220</left><top>42</top><width>200</width><height>16</height><info>Player.Volume</info>'
             '<texturebg border="8" colordiffuse="4DFFFFFF">%sdot.png</texturebg><lefttexture /><midtexture border="8" colordiffuse="FFFFFFFF">%sdot.png</midtexture><righttexture /></control>'
             % (media, media))
    body += button(LOUDER, 430, 'Action(VolumeUp)')
    body += glyph(LOUDER, 430, 'plus.png')
    xml = player_osd.rearm('<control type="group"><right>%d</right><width>540</width><top>%d</top><height>100</height>%s</control>' % (MARGIN, ROW_TOP, body))
    return ET.fromstring(xml)


def skip_button(controls_up):
    """Skip intro. The button over the film alone looks the same but never has the ring: there Enter and any move of the mouse open the controls, with the button in the same place."""
    x, y, _, h = SKIP_AT
    ident = SKIP if controls_up else str(skip_intro.BUTTON + 1)
    lit, seen = 'Control.HasFocus(%s)' % ident, INTRO + (' + ' + SHUT if controls_up else '')

    def face(w, words, extra):
        return ('<control type="label"><left>28</left><top>0</top><width>%d</width><height>%d</height><font>font_midi_bold</font><textcolor>%s</textcolor><align>center</align><aligny>center</aligny>'
                '<scroll>false</scroll><label>Skip intro</label>%s</control><control type="image"><left>%d</left><top>%d</top><width>36</width><height>36</height><aspectratio>keep</aspectratio>'
                '<texture colordiffuse="%s">special://skin/extras/icons/forward-fast.png</texture>%s</control>' % (w - 102, h, words, extra, w - 70, (h - 36) // 2, words, extra))
    clicks = ([('', 'SetFocus(%s)' % PLAY)] if controls_up else []) + skip_intro.clicks()

    def drawn(w, when):
        body = capsule.pill(0, 0, w, h, 'FF58585C') + capsule.pill(2, 2, w - 4, h - 4, 'FF1C1C1E')
        if controls_up:
            body += capsule.pill(0, 0, w, h, 'FFFFFFFF', '<visible>%s</visible>' % lit) + face(w, 'FF000000', '<visible>%s</visible>' % lit)
            body += face(w, 'FFFFFFFF', '<visible>!%s</visible>' % lit) + focusring.image(0, 0, w, h, h // 2, ident, True)
        else:
            body += face(w, 'FFFFFFFF', '')
        return '<control type="group"><left>%d</left><top>0</top><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (SKIP_AT[2] - w, w, h, when, body)
    w = SKIP_AT[2]
    body = drawn(w, '![%s]' % LONG) + drawn(w + LONGER, LONG)
    button = ('<control type="button" id="%s"><left>0</left><top>0</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus />%s</control>'
              % (ident, w, h, ''.join('<onclick%s>%s</onclick>' % (' condition="%s"' % when if when else '', what) for when, what in clicks)))
    return ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><visible>%s</visible>'
            '<animation effect="fade" start="0" end="100" time="200">Visible</animation><animation effect="fade" start="100" end="0" time="500">Hidden</animation>%s%s</control>'
            % (x, y, w, h, seen, body, button))


def film_alone(xml):
    """VideoFullScreen.xml (the film with the controls hidden) with the button, and the note after a press. Run again on its own output it changes nothing; what an older version
    put there is replaced (ours is the last thing in the file). Every part has a number: Kodi hides whatever has none in this window when a video starts (phone rig, 2026-12-30)."""
    start = '<control type="group"><left>0</left><bottom>0</bottom><width>1920</width><height>1080</height>'
    first = start + '<control type="group"><left>%d</left><top>%d</top>' % SKIP_AT[:2]
    old = re.search(re.escape(first).replace('type="group"', 'type="group"(?: id="\\d+")?'), xml)
    if old:
        xml = xml[:old.start()] + xml[xml.rindex('</controls>'):]
    note = ('<control type="group"><centerleft>50%%</centerleft><top>140</top><width>512</width><height>76</height><visible>!String.IsEmpty(Window(Home).Property(%s))</visible>'
            '<animation effect="fade" start="0" end="100" time="200">Visible</animation><animation effect="fade" start="100" end="0" time="300">Hidden</animation>%s'
            '<control type="label"><left>0</left><top>0</top><width>512</width><height>76</height><font>font_mini_bold</font><textcolor>FFFFFFFF</textcolor><align>center</align>'
            '<aligny>center</aligny><scroll>false</scroll><label>Skipped the intro</label></control></control>' % (skip_intro.DONE, capsule.pill(0, 0, 512, 76, 'F01C1C1E')))
    numbers = itertools.count(PARTS)
    ours = re.sub(r'<control type="(\w+)">', lambda part: '<control type="%s" id="%d">' % (part.group(1), next(numbers)), '%s%s</control>%s' % (start, skip_button(False), note))
    head, end, tail = xml.rpartition('</controls>')
    if not end:
        raise ValueError('The film page has no controls')
    return head + ours + end + tail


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


RINGS = {'7101': 108, '7102': 108, '7121': 108, '7122': 108, '7123': 108, '7124': 108, '7111': 168, '7113': 168, '7112': 200, '7151': 84, '7152': 84, '7153': 84}      # the round buttons: the ring's size
DIMMED = re.compile(r'^Control\.HasFocus\(\d+\)$')


# --- The arrow keys (board v1.2/player-01-arrow-keys, approved 2026-12-27, choice A three times; Sir: "we need to ensure playback controls work with arrow keys") ---
BACK, NEXT, PICTURE, SPEED, AUDIO, SUBS, TV = '7101', '7103', '7124', '7121', '7122', '7123', '7102'
EARLIER, PLAY, LATER = '7111', '7112', '7113'
SLIDER, BAR = '7131', '7133'          # the slider is the mouse's and the finger's; BAR is the same bar for the keys (Left / Right skip by the Skip steps)
ENDS, INFO, CONTINUE, CARDS = '7132', '7141', '7142', '7201'
CLOSER = '7134'                       # unseen, there only while the panel is open: Back goes to it, and it closes the panel
TOP_ROW = (BACK, NEXT, PICTURE, SPEED, AUDIO, SUBS, TV)
TOP = 'Window(Home).Property(kr.osd.top)'       # the top button Down was pressed on: Up from Play / Pause goes back to it
PANEL = player_osd.PANEL
SHUT = '!' + PANEL
EPISODE, NO_EPISODE = player_osd.EPISODE, '![%s]' % player_osd.EPISODE
CLOSING = player_osd.ARM_WHEN.replace('!' + PANEL, PANEL)     # Continue Watching is being closed: the hide time starts again
DRAG = 'Player.Seeking + Control.HasFocus(%s)' % SLIDER
SEEK = 'Player.Seeking + [Control.HasFocus(%s) | Control.HasFocus(%s)]' % (SLIDER, BAR)
SKIP_BACK, SKIP_ON = 'Action(StepBack)', 'Action(StepForward)'
SKIP = str(skip_intro.BUTTON)         # Skip intro (board v1.5/player-02, approved 2026-12-30, way A): opening the controls puts the ring on it while it shows
INTRO = '!String.IsEmpty(Window(Home).Property(%s))' % skip_intro.PLACE
SKIP_AT = (1512, 744, 328, 88)        # the same place with the controls hidden or shown
LONG = ' | '.join('String.Contains(System.Language,%s)' % name for name in ('German', 'Portuguese'))      # their words are 308 and 285 wide (Inter Bold 34), the others 226 at most
PARTS = 71700                         # the numbers of its parts over the film alone
LONGER = 100                          # so much wider there, to the left; the right end stays
TEXT_RING = 32                        # the ring round a text button is 64 tall, 24 wider than the words at each side


def _down_from(ident):
    keep = 'SetProperty(kr.osd.top,%s,home)' % ident
    return [(keep, ''), (PLAY, SHUT), (CARDS, PANEL)]


def _came_from():
    others = [i for i in TOP_ROW if i != BACK]
    return ([(i, 'String.IsEqual(%s,%s)' % (TOP, i)) for i in others]
            + [(BACK, '![%s]' % ' | '.join('String.IsEqual(%s,%s)' % (TOP, i) for i in others))])


def path():
    """{button: {way: [(target or command, condition)]}}: the board's ring path table. A way that is not named is an edge."""
    to = lambda ident: [(ident, '')]
    return {
        BACK: {'right': [(NEXT, EPISODE), (PICTURE, NO_EPISODE)], 'down': _down_from(BACK)},
        NEXT: {'left': to(BACK), 'right': to(PICTURE), 'down': _down_from(NEXT)},
        PICTURE: {'left': [(NEXT, EPISODE), (BACK, NO_EPISODE)], 'right': to(SPEED), 'down': _down_from(PICTURE)},
        SPEED: {'left': to(PICTURE), 'right': to(AUDIO), 'down': _down_from(SPEED)},
        AUDIO: {'left': to(SPEED), 'right': to(SUBS), 'down': _down_from(AUDIO)},
        SUBS: {'left': to(AUDIO), 'right': [(TV, PLAY_ON_TV)], 'down': _down_from(SUBS)},
        TV: {'left': to(SUBS), 'down': _down_from(TV)},
        EARLIER: {'right': to(PLAY), 'up': to(BACK), 'down': to(BAR)},
        PLAY: {'left': to(EARLIER), 'right': to(LATER), 'up': _came_from(), 'down': [(SKIP, INTRO + ' + ' + SHUT), (BAR, '![%s + %s]' % (INTRO, SHUT))]},
        SKIP: {'up': to(PLAY), 'down': to(BAR)},
        LATER: {'left': to(PLAY), 'up': [(TV, PLAY_ON_TV), (SUBS, NO_PLAY_ON_TV)], 'down': to(BAR)},
        BAR: {'left': [(SKIP_BACK, '')], 'right': [(SKIP_ON, '')], 'up': [(SKIP, SHUT + ' + ' + INTRO), (PLAY, SHUT + ' + ' + INTRO[1:]), (CARDS, PANEL)], 'down': to(INFO)},
        INFO: {'right': to(CONTINUE), 'up': to(BAR)},
        CONTINUE: {'left': to(INFO), 'right': to(ENDS), 'up': [(CARDS, PANEL), (BAR, SHUT)]},
        ENDS: {'left': to(CONTINUE), 'right': to(str(MUTE)), 'up': to(BAR)},
        str(MUTE): {'left': to(ENDS), 'right': to(str(QUIETER)), 'up': to(ENDS)},
        str(QUIETER): {'left': to(str(MUTE)), 'right': to(str(LOUDER)), 'up': to(ENDS)},
        str(LOUDER): {'left': to(str(QUIETER)), 'up': to(ENDS)},
    }


def _act(node, way, action, when=''):
    child = ET.SubElement(node, way, {'condition': when} if when else {})
    child.text = action


def _rearm(node, way, when=player_osd.ARM_WHEN):
    for action in player_osd.ARM:
        _act(node, way, action, when)


def _the_bar(controls, parents):
    """Chosen with the keys, the bar is thick with a knob in the ring, and the frame card rides above it while it skips."""
    slider = next(n for n in controls.iter('control') if n.get('id') == SLIDER)
    bar = parents[slider]
    for node in bar.findall('control'):
        if node.get('type') == 'progress':
            seen = node.find('visible')
            seen.text = '%s + !Control.HasFocus(%s)' % (seen.text, BAR) if seen.text.startswith('!') else '[%s] | Control.HasFocus(%s)' % (seen.text, BAR)
    for node in controls.iter('control'):
        seen = node.find('visible')
        if seen is None or DRAG not in (seen.text or ''):
            continue
        if node.findtext('label') in ('$INFO[Player.Time]', '$INFO[Player.SeekTime]') or 'Integer.IsEqual(Player.Progress,' in seen.text:
            seen.text = seen.text.replace(DRAG, SEEK)
    button = ET.fromstring('<control type="button" id="%s"><left>0</left><right>0</right><top>6</top><height>48</height><texturefocus /><texturenofocus />'
                           '<onclick>PlayerControl(Play)</onclick>%s</control>' % (BAR, player_osd.LOCK))
    bar.insert(list(bar).index(slider), button)          # under the slider, so a click or a finger still gets the slider
    for percent in range(101):
        knob = ET.SubElement(bar, 'control', {'type': 'group'})
        ET.SubElement(knob, 'left').text = '%d%%' % percent
        ET.SubElement(knob, 'width').text = '1'
        ET.SubElement(knob, 'visible').text = 'Control.HasFocus(%s) + Integer.IsEqual(Player.Progress,%d)' % (BAR, percent)
        knob.append(ET.fromstring('<control type="image"><left>-20</left><top>10</top><width>40</width><height>40</height><texture colordiffuse="FFFFFFFF">%sdot.png</texture></control>' % player_osd.MEDIA))
        knob.append(ET.fromstring(focusring.image(-20, 10, 40, 40, 20, BAR, True)))


def _text_ring(ident, x, y, words, when=''):
    """The white ring round a text button's words: a picture that is as wide as the words (a disabled button of automatic width, its own words unseen)."""
    seen = 'Control.HasFocus(%s)%s' % (ident, ' + %s' % when if when else '')
    return ('<control type="button"><left>%d</left><top>%d</top><width max="640" min="40">auto</width><height>%d</height><label>%s</label><font>font_midi_bold</font>'
            '<textcolor>00FFFFFF</textcolor><disabledcolor>00FFFFFF</disabledcolor><textoffsetx>24</textoffsetx><aligny>center</aligny><texturefocus />'
            '<texturenofocus border="%d">%sfocus_%d.png</texturenofocus><enable>false</enable><visible>%s</visible></control>'
            % (x, y, 2 * TEXT_RING, player_osd.e(words), TEXT_RING, player_osd.MEDIA, TEXT_RING, player_osd.e(seen)))


def _text_rings(nodes, parents):
    for ident in (NEXT, INFO, CONTINUE):
        node = nodes[ident]
        holder = parents[node]
        holder.insert(list(holder).index(node), ET.fromstring(_text_ring(ident, _num(node, 'left') - 24, _num(node, 'top') + (_num(node, 'height') - 2 * TEXT_RING) // 2, node.findtext('label'))))
    ends = nodes[ENDS]
    holder = parents[ends]                 # the right-hand time: its words end at the group's right edge, so the ring is pushed there
    row = ('<control type="grouplist"><left>-116</left><top>%d</top><width>640</width><height>%d</height><align>right</align><orientation>horizontal</orientation><itemgap>0</itemgap>%s%s</control>'
           % ((50 - 2 * TEXT_RING) // 2, 2 * TEXT_RING,
              _text_ring(ENDS, 0, 0, '-$INFO[Player.TimeRemaining]', '!Skin.HasSetting(ios_osd_ends)'),
              _text_ring(ENDS, 0, 0, 'Ends at $INFO[Player.FinishTime]', 'Skin.HasSetting(ios_osd_ends)')))
    holder.insert(0, ET.fromstring(row))


def arrows(controls, root):
    """The player with the arrow keys or a remote: every button is reached and left as the board's table draws it, the chosen one has the white ring, the bar is a stop, Back goes one step up, and
    every key press starts the hide time again (the controls closed 3 seconds after they came up, whatever was being chosen)."""
    parents = {c: q for q in controls.iter() for c in q}
    _the_bar(controls, parents)
    parents = {c: q for q in controls.iter() for c in q}
    nodes = {n.get('id'): n for n in controls.iter('control') if n.get('type') == 'button' and n.get('id')}
    for ident, ways in path().items():
        node = nodes[ident]
        for way in ('left', 'right', 'up', 'down'):
            tag = 'on' + way
            for old in node.findall(tag):
                node.remove(old)
            steps = ways.get(way) or []
            for target, when in steps:
                _act(node, tag, target, when)
            if not steps or target.startswith('Action('):         # an edge or a skip: still a key press
                _rearm(node, tag)
    for ident, node in nodes.items():
        if ident == '7100':
            continue
        for action in player_osd.ARM:
            ET.SubElement(node, 'onfocus', {'condition': player_osd.ARM_WHEN}).text = action
    cards = next(n for n in controls.iter('control') if n.get('id') == CARDS)
    for old in cards.findall('ondown'):
        cards.remove(old)
    _act(cards, 'ondown', BAR)
    # Back with Continue Watching open closes the panel first. A Back that only runs commands still closes the controls afterwards (Kodi keeps a Back only when it moves the ring),
    # so it moves the ring to an unseen button, which closes the panel, puts the ring on Continue Watching and starts the hide time again. (Esc reads as Back here: the keymap.)
    for node in [n for i, n in nodes.items() if i != '7100'] + [cards]:
        _act(node, 'onback', CLOSER, PANEL)
    closer = ET.SubElement(controls, 'control', {'type': 'button', 'id': CLOSER})
    for tag, value in (('left', '-10'), ('top', '-10'), ('width', '1'), ('height', '1'), ('texturefocus', ''), ('texturenofocus', ''), ('visible', PANEL)):
        ET.SubElement(closer, tag).text = value
    _act(closer, 'onfocus', 'Skin.Reset(ios_osd_continue)')
    _act(closer, 'onfocus', 'SetFocus(%s)' % CONTINUE)
    _rearm(closer, 'onfocus', CLOSING)
    toggle = nodes[CONTINUE]
    at = next(i for i, c in enumerate(toggle) if c.tag == 'onclick' and c.text.startswith('Skin.ToggleSetting'))
    extra = [('CancelAlarm(osd_timeout,true)', SHUT), ('RunScript(service.kodi.windows.bootstrap,osdcards)', SHUT)] + [(a, CLOSING) for a in player_osd.ARM]
    for offset, (action, when) in enumerate(extra):
        child = ET.Element('onclick', {'condition': when})
        child.text = action
        toggle.insert(at + offset, child)
    for ident, size in RINGS.items():
        node = nodes[ident]
        holder = parents[node]
        ring = ET.fromstring(focusring.image(_num(node, 'left') + (_num(node, 'width') - size) // 2, _num(node, 'top') + (_num(node, 'height') - size) // 2, size, size, size // 2, ident, True))
        for extra in node.findall('visible') + node.findall('animation'):
            ring.append(ET.fromstring(ET.tostring(extra, encoding='unicode')))
        holder.insert(list(holder).index(node) + 1, ring)
        for glyph in holder.iter('control'):
            for fade in glyph.findall('animation'):
                if fade.get('effect') == 'fade' and DIMMED.match(fade.get('condition') or ''):
                    glyph.remove(fade)
    _text_rings(nodes, parents)
    ET.SubElement(root, 'onload').text = 'ClearProperty(kr.osd.top,home)'
    ET.SubElement(root, 'onload', {'condition': INTRO + ' + ' + SHUT}).text = 'SetFocus(%s)' % SKIP


def holds(xml):
    """A menu or card over the controls stops their hide time while it is up and starts it again when it goes (board player-01: the controls stay while any menu, sheet or card is open).
    Run again on its own output it changes nothing."""
    if 'kr.osd.sheet' in xml:
        return xml
    again = ''.join('<onunload condition="%s">%s</onunload>' % (player_osd.e(player_osd.ARM_WHEN), player_osd.e(a)) for a in player_osd.ARM)
    tags = ('<onload>CancelAlarm(osd_timeout,true)</onload><onload>SetProperty(kr.osd.sheet,1,home)</onload>'
            '<onunload>ClearProperty(kr.osd.sheet,home)</onunload>') + again
    return re.sub(r'<window\b[^>]*>', lambda m: m.group(0) + tags, xml, count=1)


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
    controls.append(ET.fromstring(skip_button(True)))
    for node in controls.iter('control'):
        if node.get('id') in ('7122', '7123'):    # Audio and Subtitles open the approved Windows sheets (board 9), not the phone's side menus (owner photo 2026-12-12)
            # PC #122: the phone's button carries three onclicks (two with an OSD_Timeout / Player.Paused condition, one plain). Every one was pointed at the Windows sheet, so one Enter
            # opened three stacked sheets and Back needed three presses. One plain onclick is kept.
            clicks = node.findall('onclick')
            for extra in clicks[:-1]:
                node.remove(extra)
            for click in clicks[-1:]:
                click.attrib.pop('condition', None)
                click.text = 'RunScript(service.kodi.windows.bootstrap,%s)' % ('audiosettings' if node.get('id') == '7122' else 'subtitlesettings')
    arrows(controls, root)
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
    parents = {c: q for q in root.iter() for c in q}
    for node in [n for n in card.iter('control') if n.get('id') == '9500']:      # its Close, with the white ring while chosen
        holder, w, h = parents[node], _num(node, 'width'), _num(node, 'height')
        holder.insert(list(holder).index(node) + 1, ET.fromstring(focusring.image((_num(node, 'left') or 0) + (w - 84) // 2, (_num(node, 'top') or 0) + (h - 84) // 2, 84, 84, 42, '9500', True)))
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
    film = folder / 'VideoFullScreen.xml'
    if film.is_file():
        old = film.read_text(encoding='utf-8')
        if film_alone(old) != old:
            film.write_text(film_alone(old), encoding='utf-8')
            done.append(film.name)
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
    for path in (folder / 'IOSTrackMenu.xml', card):
        if path.is_file():
            old = path.read_text(encoding='utf-8')
            if holds(old) != old:
                path.write_text(holds(old), encoding='utf-8')
                done.append(path.name)
    return done

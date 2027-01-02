"""Windows-only landscape "How would you like to get it?" (a movie tap).

The shared page (pages.watch_get_sheet, owner-approved board 1) is a phone card under a poster. On a wide screen the
poster and the choice sit side by side in one card over the poster's own colour glow. Keeps the shared contract:
Stream 9821, Download 9822, Cancel 9811, outside-the-card 9812, and the window properties watch_get.props fills
(title, sub, poster, head, hint, foot, foot_state busy|ready, glow). Same tokens, glyphs and capsules as the app.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import home

W, H = 1920, 1080
CARD_W, CARD_H = 1180, 700
CARD_X, CARD_Y = (W - CARD_W) // 2, (H - CARD_H) // 2
PAD = 56
POSTER = (392, 588)
STREAM, DOWNLOAD, CANCEL, OUTSIDE = 9821, 9822, 9811, 9812


def prop(key):
    return '$INFO[Window().Property(%s)]' % key


def state(value):
    return 'String.IsEqual(Window().Property(foot_state),%s)' % value


def vis(cond):
    return '<visible>%s</visible>' % cond


def nav(**ways):
    """All four directions of a button, so the keyboard pass (dpad.py) adds none of its own: a list of (condition, id) per direction, none = stay ('noop')."""
    out = ''
    for way in ('up', 'down', 'left', 'right'):
        for condition, target in ways.get(way) or [('', 'noop')]:
            out += '<on%s%s>%s</on%s>' % (way, ' condition="%s"' % condition if condition else '', target, way)
    return out


def button(ident, y, text, style, glyph, h, nav):
    xml = p.pill_button(ident, 0, y, CARD_W - POSTER[0] - 3 * PAD, h, text, [], style, glyph, nav, inline=True)
    return xml.replace('p_btn', 'wd_button')


def foot(x, y, w):
    spinner = ('<control type="group"><left>0</left><top>0</top><width>36</width><height>36</height>%s' % vis(state('busy')) +
               p.image(0, 0, 32, 32, p.MEDIA + 'qc_track.png', '40FFFFFF') +
               '<control type="image"><left>0</left><top>0</top><width>32</width><height>32</height><texture colordiffuse="FFFFFFFF">%sqc_arc.png</texture>'
               '<animation effect="rotate" end="-360" center="auto" time="900" tween="linear" loop="true" reversible="false" condition="true">Conditional</animation></control></control>' % p.MEDIA)
    tick = '<control type="group"><left>0</left><top>0</top><width>36</width><height>36</height>%s%s</control>' % (vis(state('ready')), p.icon(0, 0, 34, 'check.png', 'FF30D158'))
    text = (p.label(44, 0, w - 44, 36, prop('foot'), 'wd_caption', p.GREY, 'left', vis(state('busy')) + '<scroll>false</scroll>') +
            p.label(44, 0, w - 44, 36, '[B]%s[/B]' % prop('foot'), 'wd_caption', p.WHITE, 'left', vis(state('ready')) + '<scroll>false</scroll>'))
    return '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>36</height>%s%s%s</control>' % (x, y, w, spinner, tick, text)


def watch_xml():
    right = CARD_X + 2 * PAD + POSTER[0]
    inner_w = CARD_W - POSTER[0] - 3 * PAD
    glow = p.image(-300, -500, 2400, 2000, prop('glow'), 'FFFFFFFF', vis('!String.IsEmpty(Window().Property(glow))'), '>stretch')
    poster = (p.image(CARD_X + PAD, CARD_Y + PAD, POSTER[0], POSTER[1], p.MEDIA + 'white.png', p.SURFACE2, diffuse=p.MEDIA + 'poster_mask.png') +
              p.image(CARD_X + PAD, CARD_Y + PAD, POSTER[0], POSTER[1], prop('poster'), 'FFFFFFFF', vis('!String.IsEmpty(Window().Property(poster))'),
                      '>scale', p.MEDIA + 'poster_mask.png', background=True))
    text = (p.label(right, CARD_Y + PAD - 6, inner_w, 50, '[B]%s[/B]' % prop('title'), 'wd_heading', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(right, CARD_Y + PAD + 40, inner_w, 34, prop('sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') +
            p.label(right, CARD_Y + PAD + 120, inner_w, 40, '[B]%s[/B]' % prop('head'), 'wd_body', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(right, CARD_Y + PAD + 158, inner_w, 34, prop('hint'), 'wd_caption', p.GREY, 'left',       # "... or keep it": only with a Download button
                    vis(p.DOWNLOAD_ONE_SHOWN) + '<scroll>false</scroll>'))
    y0 = CARD_Y + PAD + 220
    buttons = ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>300</height>' % (right, y0, inner_w) +
               button(STREAM, 0, 'Stream', 'primary', p.MEDIA + 'play.png', 96,
                      nav(down=[(p.DOWNLOAD_ONE_SHOWN, DOWNLOAD), ('', CANCEL)])) +
               # No debrid service and P2P off: no Download, and Cancel moves up into its place (Sir, 2026-12-24).
               '<control type="group">' + vis(p.DOWNLOAD_ONE_SHOWN) +
               button(DOWNLOAD, 116, 'Download', 'glass', p.ICONS + 'download.png', 96, nav(up=[('', STREAM)], down=[('', CANCEL)])) + '</control>' +
               '<control type="group"><animation effect="slide" end="0,-116" time="0" condition="!%s">Conditional</animation>' % p.DOWNLOAD_ONE_SHOWN +
               button(CANCEL, 232, 'Cancel', 'glass', '', 72,
                      nav(up=[(p.DOWNLOAD_ONE_SHOWN, DOWNLOAD), ('', STREAM)])) + '</control></control>')
    card = p.image(CARD_X, CARD_Y, CARD_W, CARD_H, p.MEDIA + 'qc_card.png', 'F52C2C2E', border=96)
    anim = ('<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>'
            '<animation effect="fade" start="100" end="0" time="160" condition="String.IsEmpty(Window.Property(instant))">WindowClose</animation>')
    # The pointer can leave the focus on the outside tap: any arrow goes back to Stream.
    back = [('', STREAM)]
    outside = ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus />%s</control>'
               % (OUTSIDE, W, H, nav(up=back, down=back, left=back, right=back)))
    body = (p.image(0, 0, W, H, p.MEDIA + 'white.png', 'FF000000') + glow + p.image(0, 0, W, H, p.MEDIA + 'white.png', '66000000') +
            outside + card + poster + text + buttons)   # static (owner 2026-12-14): no spinner, no "Finding sources" line; the quality sheet that follows shows the search
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>'
            '<control type="group">%s%s</control></controls></window>\n') % (STREAM, anim, body)


HOLD = '!String.IsEmpty(Window(home).Property(KodiIOS.WatchHold)) + !String.IsEmpty(Window(home).Property(KodiIOS.BusyHold))'     # pages.busy_dialog: the hand-over after Stream (start of its condition)
SHEET = ' + String.IsEmpty(Window(home).Property(KodiIOS.SheetHolds))'    # pages.busy_dialog adds this: nothing is drawn while the quality sheet holds the screen
HOLD_LINES = {'head': 'How would you like to get it?', 'hint': 'Stream it now, or keep it to watch any time'}


def pressed(root):
    """Owner, 2026-12-21: after Stream the held copy looked exactly like the card for the ~6 s the source search takes, so it read as the card popping up again and Stream was
    pressed a second time. In the copy the Stream capsule shows it was taken: its play glyph becomes the turning ring and its word "Opening", and Download and Cancel are dimmed."""
    for group in root.iter('control'):
        kids = [kid for kid in group if kid.tag == 'control']
        ident = next((kid.get('id') for kid in kids if kid.get('type') == 'button'), None)
        if group.get('type') != 'group' or ident is None:
            continue
        if ident == str(STREAM):
            for node in group.iter('control'):
                if node.get('type') == 'image' and 'play.png' in (node.findtext('texture') or ''):
                    node.find('texture').text = p.MEDIA + 'qc_arc.png'
                    ET.SubElement(node, 'animation', {'effect': 'rotate', 'end': '-360', 'center': 'auto', 'time': '900', 'tween': 'linear', 'loop': 'true',
                                                      'reversible': 'false', 'condition': 'true'}).text = 'Conditional'
                if node.get('type') == 'label':
                    node.find('label').text = 'Opening'
        elif ident in (str(DOWNLOAD), str(CANCEL)):
            ET.SubElement(group, 'animation', {'effect': 'fade', 'start': '100', 'end': '40', 'time': '0', 'condition': 'true'}).text = 'Conditional'


def hold_xml(visible=HOLD + SHEET):
    """The wide card for the hand-over after Stream (`KodiIOS.WatchHold`). The shared busy dialog draws it as the phone's portrait card, which on this wide window sat in the top left
    corner over the poster (owner, PC 2026-12-12: "when a video opens this opens again in the corner and it's awful"). This is the same wide card as IOSWatchGet.xml, filled from the
    hold's own Window(home) properties, no loader, no taps and no focus. `visible` is the shared dialog's own condition for this card (it also says "not while the quality sheet is held")."""
    text = watch_xml()
    start, end = text.index('<control type="group">'), text.rindex('</control></controls>')
    body = text[start:end + len('</control>')]
    for key, name in (('title', 'Title'), ('sub', 'Sub'), ('poster', 'Poster'), ('glow', 'Glow')):
        body = body.replace('Window().Property(%s)' % key, 'Window(home).Property(KodiIOS.WatchHold.%s)' % name)
    for key, line in HOLD_LINES.items():
        body = body.replace('$INFO[Window().Property(%s)]' % key, line)
    root = ET.fromstring('<g>' + body + '</g>')
    pressed(root)
    for node in list(root.iter('control')):
        if node.get('id') == str(OUTSIDE):
            for holder in root.iter():
                if node in list(holder):
                    holder.remove(node)
        elif node.get('id'):
            del node.attrib['id']                     # not a button the busy dialog can focus or tap
    group = root.find('control')
    group.insert(0, ET.fromstring('<visible>%s</visible>' % visible.replace('&', '&amp;')))
    for tag in ('animation',):
        for old in group.findall(tag):
            group.remove(old)
    # Owner clip 2026-12-21 (3:2, 1280 canvas): IOSWatchGet's card is centred on the canvas (screenshape.centre_dialog), but this copy kept its 1080 tops, so after Stream the
    # card jumped about 100 units up. The card's own controls go in the same centred 1080 group; the full-canvas backdrop and the glow stay where they are. No change on 16:9.
    full = [n for n in group.findall('control') if n.findtext('bottom') is not None or (n.findtext('height') or '0').isdigit() and int(n.findtext('height') or 0) >= 1080]
    card = [n for n in group.findall('control') if n not in full]
    if card:
        holder = ET.fromstring('<control type="group"><left>0</left><centertop>50%</centertop><width>1920</width><height>1080</height></control>')
        at = list(group).index(card[0])
        for node in card:
            group.remove(node)
            holder.append(node)
        group.insert(at, holder)
    return ET.tostring(group, encoding='unicode')


def patch_busy(target):
    """Replaces the portrait hand-over card inside 1080i/DialogBusy.xml (the group visible while KodiIOS.WatchHold is set) with the wide one. Returns True when it was found."""
    path = Path(target) / 'DialogBusy.xml'
    if not path.is_file():
        return False
    tree = ET.parse(path)
    root = tree.getroot()
    for parent in root.iter():
        for child in list(parent):
            if child.tag == 'control' and child.get('type') == 'group' and (child.findtext('visible') or '').strip().startswith(HOLD):
                position = list(parent).index(child)
                parent.remove(child)
                parent.insert(position, ET.fromstring(hold_xml((child.findtext('visible') or '').strip())))
                tree.write(path, encoding='utf-8', xml_declaration=True)
                return True
    return False


LIVE_RING = 'String.IsEmpty(Window(home).Property(KodiIOS.LiveRing))'


# Kodi itself says whether our loading card is on screen (Advisor ruling 1: never two loaders). A property of ours stayed set when a script died with the card open,
# and the busy circle was then hidden until Kodi restarted.
CARD_UP = '!Window.IsVisible(IOSLoading.xml)'


def _hide_while(target, condition):
    path = Path(target) / 'DialogBusy.xml'
    if not path.is_file():
        return False
    tree = ET.parse(path)
    group = tree.getroot().find('controls/control')
    if group is None or group.get('type') != 'group' or any(condition in (v.text or '') for v in group.findall('visible')):
        return False
    group.insert(0, ET.fromstring('<visible>%s</visible>' % condition))
    tree.write(path, encoding='utf-8', xml_declaration=True)
    return True


def hide_for_live_ring(target):
    """Kodi's own busy spinner (DialogBusy) opens with the player; while the Live opening ring is up it is hidden, so there is one loader, not two. Returns True when it changed the file."""
    return _hide_while(target, LIVE_RING)


def hide_for_card(target):
    """The same while our loading card (popups-03) is up: the plain circle waits behind it, so there is one loader, not two. Returns True when it changed the file."""
    return _hide_while(target, CARD_UP)


def install(skin):
    skin = Path(skin)
    target = skin / '1080i'
    if not target.is_dir():
        raise ValueError('Stage the generated application skin first')
    (target / 'IOSWatchGet.xml').write_text(watch_xml(), encoding='utf-8')
    return ['IOSWatchGet.xml'] + (['DialogBusy.xml (hand-over card)'] if patch_busy(target) else []) + (['DialogBusy.xml (hidden under the live ring)'] if hide_for_live_ring(target) else []) + (['DialogBusy.xml (hidden under the loading card)'] if hide_for_card(target) else [])

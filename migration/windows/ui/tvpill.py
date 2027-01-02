"""The corner button while a film plays on the TV and its page is hidden (approved board airplay-01-hide-and-pill, 2026-12-23; Windows only).

A small round button, bottom right on every full page: our TV sign inside a ring that fills as the film plays. The mouse on it (or the focus) opens it out with the title and the TV; a press opens
the Playing on TV page again. playontv_ui.pill_props sets everything it shows (Home window, kw.tv.*). No control of a page points at it: with the arrow keys it is reached by Down from the bottom
row (playontv_ui.watch_edges sees that Down had nowhere to go; board v1.2/player-01) or by V, and Up goes back to where the ring was. It is not drawn in pop-ups and not over a video.
"""
import re
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

ROOT = Path(__file__).resolve().parents[3]
for folder in (shared_files.LIB,):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
import portrait as p

ID = 9890
MARK = '<!-- kodi-windows-tv-pill -->'
PROP = 'Window(Home).Property(kw.tv.%s)'
ACTION = 'RunScript(service.kodi.windows.bootstrap,playontv)'
PAGES = re.compile(r'^(Home|Dialog(VideoInfo|AddonInfo)|Settings\w*|SkinSettings|AddonBrowser|EventLog|FileManager|My\w+|Custom_11\d\d_(Hub|Search|Tools|Window_Shortcuts)|IOS\w+)\.xml$')
NOT = ('IOSWinPlayOnTV.xml', 'IOSWinPlayOnTVNow.xml', 'IOSWinLiveOpening.xml', 'IOSSportsOpening.xml', 'IOSAirPlayCheck.xml', 'SettingsScreenCalibration.xml')
RING, OUT_W, OUT_H = 104, 560, 124


def state(*names):
    return '[' + ' | '.join('String.IsEqual(%s,%s)' % (PROP % 'state', n) for n in names) + ']'


def _ring(x, y):
    """The ring at (x, y), 104 px: a faint whole ring, the filled part, the dark disc, the TV sign and the small sign of the state."""
    out = p.image(x, y, RING, RING, p.MEDIA + 'dot.png', 'FF2C2C2E')
    out += p.image(x, y, RING, RING, p.MEDIA + 'ring_20.png', 'FF3A3A3C')
    out += p.image(x, y, RING, RING, '$INFO[%s]' % (PROP % 'ring'), '$INFO[%s]' % (PROP % 'tint'))
    out += p.icon(x + 29, y + 29, 46, 'tv.png', p.WHITE)
    for names, disc, sign, ink in ((('paused',), p.WHITE, 'pause.png', 'FF000000'), (('finished',), 'FF30D158', 'check.png', 'FF000000'),
                                   (('lost',), 'FFFF9F0A', 'arrows-rotate.png', 'FF000000'), (('gone',), 'FFFF453A', 'exclamation.png', p.WHITE)):
        show = '<visible>%s</visible>' % state(*names)
        out += p.image(x + 70, y + 70, 40, 40, p.MEDIA + 'dot.png', disc, show) + p.icon(x + 80, y + 80, 20, sign, ink, show)
    return out


def pill(back):
    """back: the page's own first control, where Left, Right, Down and Back go from here ('' when it names none). Up goes where the ring came from (kw.tv.from)."""
    on = 'Control.HasFocus(%d)' % ID
    nav = ''.join('<on%s>SetFocus(%s)</on%s>' % (way, back, way) for way in ('left', 'right', 'down', 'back')) if back else ''
    came = PROP % 'from'
    nav += '<onup condition="!String.IsEmpty(%s)">SetFocus($INFO[%s])</onup>' % (came, came)
    if back:
        nav += '<onup condition="String.IsEmpty(%s)">SetFocus(%s)</onup>' % (came, back)
    small = '<control type="group"><visible>!%s</visible>%s</control>' % (on, _ring(OUT_W - RING, OUT_H - RING))
    y, x = (OUT_H - RING) // 2, OUT_W - RING - 10
    wide = p.surface(-4, -4, OUT_W + 8, OUT_H + 8, 'pill_132.png', 'FF0A84FF', 66) + p.surface(0, 0, OUT_W, OUT_H, 'pill_124.png', 'FF2C2C2E', 62)
    wide += p.label(44, 20, x - 64, 44, '[B]$INFO[%s][/B]' % (PROP % 'name'), 'wd_action', p.WHITE, 'left', '<aligny>center</aligny><scroll>false</scroll>')
    wide += p.label(44, 64, x - 64, 38, '$INFO[%s]' % (PROP % 'line'), 'wd_body', 'FFA1A1A6', 'left', '<aligny>center</aligny><scroll>false</scroll>')
    wide = '<control type="group"><visible>%s</visible>%s%s</control>' % (on, wide, _ring(x, y))
    button = ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus /><onclick>%s</onclick>%s</control>'
              % (ID, OUT_W - RING - 10, 0, RING + 10, OUT_H, ACTION, nav))
    return ('%s<control type="group"><visible>!String.IsEmpty(%s)</visible><right>48</right><bottom>48</bottom><width>%d</width><height>%d</height>%s%s%s</control>'
            % (MARK, PROP % 'state', OUT_W, OUT_H, small, wide, button))


def pages(folder):
    for path in sorted(Path(folder).glob('*.xml')):
        if PAGES.match(path.name) and path.name not in NOT:
            text = path.read_bytes().decode('utf-8')
            head = re.search(r'<window\b[^>]*>', text)
            if head and ('type="dialog"' not in head.group(0) or path.name == 'DialogAddonInfo.xml') and text.count('</controls>') == 1:
                yield path, text


def install(skin):
    done = []
    media = Path(skin) / 'extras/portrait'
    for size in (124, 132):
        target, data = media / ('pill_%d.png' % size), p.rounded(size, size, size / 2)
        if not target.is_file():
            target.write_bytes(data)
            done.append(target.name)
    for path, text in pages(Path(skin) / '1080i'):
        if MARK in text:
            continue
        first = re.search(r'<defaultcontrol[^>]*>\s*(\d+)\s*<', text)
        path.write_bytes(text.replace('</controls>', pill(first.group(1) if first else '') + '</controls>').encode('utf-8'))
        done.append(path.name)
    return done

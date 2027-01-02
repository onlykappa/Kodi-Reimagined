"""Windows-only landscape start-up: Fuse's "Arctic Fuse - Reticulating Splines" screen is gone, the app's own loader replaces it.

On the phone the shared generator writes an empty Custom_1198_Dialog_Startup.xml and a Startup.xml that goes straight to Home
(or shows the "Getting Kodi ready" cover on the first open) into the `portrait` folder. Windows reads `1080i`, which still held
Fuse's own two files, so its splash showed. This places the same shared files there; the cover is centred like every other
shared page (column.wrap). Kodi's own "KODI 21.3" picture is turned off by the initializer (advancedsettings splash=false).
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
import column

SPLASH = 'Custom_1198_Dialog_Startup.xml'
STARTUP = 'Startup.xml'
READY = 'IOSGettingReady.xml'      # the screen the Windows service opens over Home on a first open (startup_loader)


def lift_mark(xml):
    """The phone draws the K at 40 % of a 2090-high page, above the title; on the 1080-high desktop canvas that lands behind it. Lift it, a little smaller."""
    root = ET.fromstring(xml)
    for node in root.iter('control'):
        texture = node.findtext('texture') or ''
        if texture.endswith('kodi_k.png') or texture.endswith('kodi_glow.png'):
            node.find('centertop').text = '22%'
            if texture.endswith('kodi_k.png'):
                node.find('width').text, node.find('height').text = '340', '337'
            else:
                node.find('width').text = node.find('height').text = '800'
    # The line and its words use the width of the screen's centre column (1020 of 1080) instead of the phone's 900.
    scale = 1020.0 / 900
    for node in root.iter('control'):
        top = node.findtext('top')
        left, width = node.find('left'), node.find('width')
        if top in ('232', '262') and left is not None and width is not None and node.get('type') in ('image', 'label'):
            old = int(left.text)
            left.text = str(int(round(30 + (old - 90) * scale)))
            width.text = str(int(round(int(width.text) * scale)))
        if top == '0' and node.get('type') == 'label' and left is not None and left.text == '90':
            left.text, width.text = '30', '1020'
    return ET.tostring(root, encoding='unicode')


def files():
    import getting_ready
    return {SPLASH: p.SPLASH.decode(), STARTUP: lift_mark(column.wrap(p.startup_xml().decode())),
            READY: lift_mark(column.wrap(getting_ready.page(p._namespace())))}


HOME = 'Home.xml'
MARK = 'windows-first-cover'
LONGEST = '00:30'                                              # minutes:seconds the cover may stand over Home; the service needs it about 3 s, then its own screen is on top
GONE = 'Windows.FirstCoverGone'                                # Window(Home), so a new start of Kodi knows nothing of it


def home_cover(home, startup):
    """Home with the same cover on top of everything. The phone's Home has it (portrait.hubs_window), ours is its own page and had none: on a first launch Startup.xml goes to Home some
    seconds before the service can open its screen, and Home showed in between (package 241, 8.5 to 11.4 s). The service takes the cover off (finish_startup) behind that screen,
    also when set-up fails and on every later start. Should it not run at all, Home's own clock takes the cover away after LONGEST: Home without rows is better than no Home."""
    if MARK in home:
        return home
    import getting_ready
    inside = ''.join(ET.tostring(node, encoding='unicode') for node in ET.fromstring(startup).find('controls'))
    top, at = home.find('<onload'), home.rfind('</controls>')
    if not 0 <= top < at or not inside:
        raise ValueError('Home or the start page has a new form')
    clock = '<onload condition="[%s] + !System.HasAlarm(KodiFirstCover)">AlarmClock(KodiFirstCover,SetProperty(%s,1,home),%s,silent)</onload>' % (getting_ready.COVER, GONE, LONGEST)
    cover = '<!-- %s --><control type="group"><visible>[%s] + String.IsEmpty(Window(Home).Property(%s))</visible>%s</control>' % (MARK, getting_ready.COVER, GONE, inside)
    return home[:top] + clock + home[top:at] + cover + home[at:]


def install(skin):
    out = []
    for name, xml in files().items():
        (Path(skin) / '1080i' / name).write_text(xml, encoding='utf-8')
        out.append(name)
    home = Path(skin) / '1080i' / HOME
    if home.is_file():
        home.write_bytes(home_cover(home.read_bytes().decode('utf-8'), files()[STARTUP]).encode('utf-8'))
        out.append(HOME + ' (cover)')
    return out

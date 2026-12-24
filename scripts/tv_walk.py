"""Walk the TV version with a remote's keys only, and say what a remote cannot do. Works on the desktop Kodi rig and on an Android device or emulator.

  tv_walk.py [--adb] --skin APP/addons/skin.arctic.fuse.3 --out FOLDER [page ...]

For each page it presses Up, Down, Left and Right from every place it gets to until nothing is untried, then Back. It reports:
  unreached   controls that are on screen and can take focus, but no key press got there
  lost        presses after which nothing on screen had focus
  unseen      presses that moved the focus while the picture hardly changed: nobody on a sofa could tell what is selected
  trapped     places from which Back does not leave the page, or leaves more than one step
What it cannot judge: whether the highlight is clear enough from the sofa, and pages that need an account. Pictures are saved for that.
"""
import argparse
import base64
import collections
import io
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

BOOT = 'service.kodi.ios.bootstrap'
PROBE = 'script.kodi.android.probe'
ARROWS = ('Up', 'Down', 'Left', 'Right')
FOCUSABLE = {'button', 'togglebutton', 'radiobutton', 'spincontrol', 'spincontrolex', 'slider', 'sliderex', 'edit', 'list', 'fixedlist', 'panel', 'wraplist', 'scrollbar', 'colorbutton'}
LISTS = {'list', 'fixedlist', 'panel', 'wraplist'}
PLACES_PER_LIST = 3           # of a long list only this many positions are tried in every direction


PORT = int(os.environ.get('TV_WALK_PORT', 9090))


def rpc(method, params=None):
    with socket.create_connection(('127.0.0.1', PORT), timeout=8) as link:
        link.sendall(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}).encode())
        text, decoder = '', json.JSONDecoder()
        while True:
            part = link.recv(65536)
            if not part:
                raise RuntimeError('Kodi closed the connection')
            text += part.decode(errors='replace')
            while text:
                try:
                    value, end = decoder.raw_decode(text)
                except ValueError:
                    break
                text = text[end:].lstrip()
                if value.get('id') == 1:
                    if 'error' in value:
                        raise RuntimeError(str(value['error']))
                    return value['result']


def labels(*names):
    return rpc('XBMC.GetInfoLabels', {'labels': list(names)})


# Extra areas of a card for a finger or a mouse: they do what the card itself does, so a remote needs only the card. A notification: 9500 + n is the card.
SAME = {'IOSNotifications.xml': lambda ident, reached: 9700 < ident < 9900 and str(9500 + ident % 100) in reached}


def true(*conditions):
    return rpc('XBMC.GetInfoBooleans', {'booleans': list(conditions)}) if conditions else {}


def builtins(*commands):
    text = base64.urlsafe_b64encode(json.dumps(commands).encode()).decode().rstrip('=')
    rpc('Addons.ExecuteAddon', {'addonid': PROBE, 'params': ['builtins', text]})


class Desk:
    """The desktop rig: real key presses through X, which reach Kodi the same way the remote's do on Android (as keyboard keys)."""
    KEYS = {'Up': 'Up', 'Down': 'Down', 'Left': 'Left', 'Right': 'Right', 'OK': 'Return', 'Back': 'BackSpace', 'Play': 'XF86AudioPlay', 'Menu': 'Menu'}
    settle = .15

    def __init__(self):
        self.display = os.environ.get('DISPLAY', ':99')

    def key(self, name, hold=0):
        env = dict(os.environ, DISPLAY=self.display)
        if hold:
            subprocess.run(['xdotool', 'keydown', self.KEYS[name], 'sleep', str(hold), 'keyup', self.KEYS[name]], env=env, check=True)
        else:
            subprocess.run(['xdotool', 'key', self.KEYS[name]], env=env, check=True)

    def picture(self):
        from PIL import ImageGrab
        return ImageGrab.grab(xdisplay=self.display).convert('RGB')


class Device:
    """An Android device or emulator over adb."""
    KEYS = {'Up': 'DPAD_UP', 'Down': 'DPAD_DOWN', 'Left': 'DPAD_LEFT', 'Right': 'DPAD_RIGHT', 'OK': 'DPAD_CENTER', 'Back': 'BACK', 'Play': 'MEDIA_PLAY_PAUSE', 'Menu': 'MENU'}
    settle = .3

    def key(self, name, hold=0):
        subprocess.run(['adb', 'shell', 'input', 'keyevent', *(['--longpress'] if hold else []), 'KEYCODE_' + self.KEYS[name]], check=True, capture_output=True, timeout=60)

    def picture(self):
        from PIL import Image
        data = subprocess.run(['adb', 'exec-out', 'screencap', '-p'], check=True, capture_output=True, timeout=60).stdout
        return Image.open(io.BytesIO(data)).convert('RGB')


Place = collections.namedtuple('Place', 'window control position')


def place():
    """What has the focus now."""
    first = labels('System.CurrentControlID', 'Window.Property(xmlfile)')
    control = first['System.CurrentControlID']
    name = Path(first['Window.Property(xmlfile)'].replace('\\', '/')).name or 'window %s' % rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']['id']
    position = ''
    if control and control != '0':
        position = labels('Container(%s).CurrentItem' % control)['Container(%s).CurrentItem' % control]
    return Place(name, control, position)


def number(ident):
    return (int(ident), '') if ident.isdigit() else (0, ident)


def changed(before, after):
    """How many pixels differ clearly between two pictures."""
    from PIL import ImageChops
    return sum(ImageChops.difference(before, after).convert('L').histogram()[24:])


def controls(skin, window):
    """{id: (type, [conditions that must all hold for it to be on screen])} for the window file; None when the file uses includes, whose controls cannot be listed here."""
    path = Path(skin) / '1080i' / window
    if not path.is_file():
        return None
    root = ET.parse(path).getroot()
    if any(node.tag == 'include' for node in root.iter()):
        return None
    found = {}

    def walk(node, conditions):
        for child in node:
            if child.tag == 'controls':
                walk(child, conditions)
            elif child.tag == 'control':
                here = conditions + [v.text.strip() for v in child.findall('visible') if v.text and v.text.strip()]
                kind, ident = child.get('type'), child.get('id')
                if kind in FOCUSABLE and ident:
                    enable = [e.text.strip() for e in child.findall('enable') if e.text and e.text.strip()]
                    found[ident] = (kind, here + enable)
                elif kind in ('group', 'grouplist'):
                    walk(child, here)
    walk(root, [])
    return found


def hidden_tab(window, ident):
    """Home loads its Movies and TV pages in advance behind the tab that is shown."""
    if window != 'Home.xml' or not ident.isdigit():
        return False
    tab = labels('Window(home).Property(Portrait.Tab)').popitem()[1]
    return {14: 'movies', 15: 'movies', 24: 'tv', 25: 'tv', 4: '', 5: ''}.get(int(ident) // 1000, tab) != tab or int(ident) % 10000 == 4000


# layers that close a sheet when a mouse clicks beside it, and the wheel's scroll bars: never something a remote needs
NOT_FOR_KEYS = {'9097', '9098', '9099', '900', '901', '902'}      # 9097 and 900 to 902 are Home's one-pixel starting point and scroll strips


def on_screen(skin, window):
    """The focusable controls that are on screen now, or None when they cannot be listed."""
    listed = controls(skin, window)
    if listed is None:
        return None
    ask = {c for _, conditions in listed.values() for c in conditions if '$' not in c} | {'Control.IsVisible(%s)' % i for i in listed}
    values = true(*sorted(ask))
    items = labels(*['Container(%s).NumItems' % i for i, (kind, _) in listed.items() if kind in LISTS] or ['System.CurrentWindow'])
    return {ident: kind for ident, (kind, conditions) in listed.items()
            if ident not in NOT_FOR_KEYS and kind != 'scrollbar' and not hidden_tab(window, ident) and values.get('Control.IsVisible(%s)' % ident)
            and not any(values.get(c) is False for c in conditions)
            and not (kind in LISTS and items['Container(%s).NumItems' % ident] in ('', '0'))}


class Walk:
    def __init__(self, box, skin, out, presses=220, seconds=100):
        self.box, self.skin, self.out, self.limit, self.seconds = box, skin, Path(out), presses, seconds
        self.out.mkdir(parents=True, exist_ok=True)

    def press(self, key, before=None):
        """Press, wait until the focus stands still, and say where it is."""
        self.box.key(key)
        end = time.monotonic() + self.box.settle * 6      # a slow frame can hold a press back: "nothing moved" is only believed after this long
        now = before
        while True:
            time.sleep(self.box.settle / 2)
            again = place()
            if again == now and (now != before or time.monotonic() >= end):
                return now
            now = again

    def page(self, name):
        """Try every arrow from every place. The page must be open."""
        begun, count = time.monotonic(), 0
        start = here = place()
        self.box.picture().save(self.out / (name + '.png'))
        graph, report = {}, {'window': start.window, 'starts_on': start.control, 'lost': [], 'unseen': [], 'left_by_arrow': []}
        shown = on_screen(self.skin, start.window)
        if start.control in ('', '0'):
            report['lost'].append('at the start')
        picture = self.box.picture()
        while count < self.limit and time.monotonic() - begun < self.seconds:
            edges = graph.setdefault(here, {})
            untried = next((k for k in ARROWS if k not in edges), None)
            key = (untried if self.worth(graph, here) else None) or self.toward(graph, here)
            if key is None and untried and self.left(graph):
                key = untried          # no known way from here to what is left: find one
            if key is None:
                break
            fresh = key not in edges
            if fresh and picture is None:       # it came here on known ways: what was on the screen before this press is needed
                time.sleep(self.box.settle)
                picture = self.box.picture()
            there = self.press(key, here)
            count += 1
            if there.window != start.window:
                report['left_by_arrow'].append('%s from %s opened %s' % (key, here.control, there.window))
                edges[key] = here
                self.box.key('Back')
                time.sleep(1)
                there = place()
                if there.window != start.window:
                    report['left_by_arrow'][-1] += ', and Back did not return'
                    break
                here, picture = there, self.box.picture()
                continue
            edges[key] = there
            if fresh and there.control in ('', '0') and here.control not in ('', '0'):
                report['lost'].append('%s from %s' % (key, here.control))
            if fresh and there != here:
                time.sleep(self.box.settle)
                after = self.box.picture()
                if there.control not in ('', '0') and changed(picture, after) < 150:
                    time.sleep(1)       # a slow frame is no fault of the page
                    after = self.box.picture()
                if there.control not in ('', '0') and changed(picture, after) < 150:
                    report['unseen'].append('%s from %s to %s%s' % (key, here.control, there.control, ' item ' + there.position if there.position else ''))
                picture = after
            elif there != here:
                picture = None
            here = there
        reached = {p.control for p in graph} | {p.control for edges in graph.values() for p in edges.values()}
        # A page that scrolls or changes shows other controls later: only what is still on screen at the end can count as missed.
        still = on_screen(self.skin, start.window) or {}
        finished = count > 0 and key is None
        report.update(presses=count, finished=finished, places=len(graph), controls='not listable (includes)' if shown is None else len(shown),
                      reached=sorted(reached, key=number), unreached=[], one_way=[])
        missing = sorted((i for i in still if i not in reached and not (start.window in SAME and SAME[start.window](int(i), reached))), key=number)
        if finished:
            report.update(unreached=missing, one_way=self.one_way(graph, start))
        else:
            report['not_tried'] = missing          # it ran out of presses or time: this says nothing about the page
        return report

    @staticmethod
    def worth(graph, here):
        tried = [p for p in graph if p.control == here.control and p.window == here.window and graph[p]]
        return here in tried or len(tried) < PLACES_PER_LIST

    def left(self, graph):
        """Whether any place seen so far still has something untried."""
        seen = set(graph) | {to for edges in graph.values() for to in edges.values()}
        return any(self.worth(graph, at) and any(k not in graph.get(at, {}) for k in ARROWS) for at in seen)

    def toward(self, graph, here):
        """The first key on the shortest known way to a place with something untried."""
        queue, seen = collections.deque([(here, None)]), {here}
        while queue:
            at, first = queue.popleft()
            if at != here and self.worth(graph, at) and any(k not in graph.get(at, {}) for k in ARROWS):
                return first
            for key, to in graph.get(at, {}).items():
                if to not in seen:
                    seen.add(to)
                    queue.append((to, first or key))
        return None

    @staticmethod
    def one_way(graph, start):
        """Controls the arrows can leave the start for but never come back from."""
        back = collections.defaultdict(set)
        for at, edges in graph.items():
            for to in edges.values():
                back[to.control].add(at.control)
        seen, queue = {start.control}, [start.control]
        while queue:
            for before in back[queue.pop()]:
                if before not in seen:
                    seen.add(before)
                    queue.append(before)
        return sorted({p.control for p in graph} - seen, key=number)


# name: what opens it. Nothing here signs in, scans, downloads or changes a setting by opening.
SCRIPTS = ['library_status', 'notifications', 'accounts_page', 'sports', 'sports_leagues', 'sports_upcoming', 'sports_live', 'sports_edit', 'live', 'live_edit', 'live,sports', 'library_manager',
           'library_manager,tv', 'library_manager,freeup', 'favourites_page', 'favourites_import_page', 'profiles_page', 'skin_settings_page', 'section_page,player', 'section_page,system',
           'watch_history_page', 'download_route_page', 'debrid_choose_page', 'debrid_signin_page', 'torbox_signin_page', 'more_signin_page,realdebrid', 'more_signin_page,premiumize', 'trakt_page', 'simkl_page', 'upscale_settings', 'drive_accounts_page',
           'addon_updates', 'premiumize_cloud_page', 'how_it_works_page', 'providers_page', 'settings_search', 'customise_rows', 'playlist_page', 'tool_pages',
           'files_browser,Files,special%3A%2F%2Fskin%2F', 'onboarding', 'cast', 'airplay_settings']      # reimagined_values, recover and navigation_menu are no pages
HELPER = 'plugin://plugin.video.themoviedb.helper/'
PAGES = collections.OrderedDict([
    ('home', ['ActivateWindow(home)']),
    ('movies', ['SetProperty(Portrait.Tab,movies,home)']),
    ('tv', ['SetProperty(Portrait.Tab,tv,home)']),
    ('library', ['ActivateWindow(1103)']),
    ('search', ['ActivateWindow(1105)']),
    ('settings', ['ActivateWindow(settings)']),
    ('kodi-settings', ['ActivateWindow(interfacesettings)']),
    ('addons', ['ActivateWindow(addonbrowser)']),
    ('files', ['ActivateWindow(filemanager)']),
    ('system-info', ['ActivateWindow(systeminfo)']),
    ('event-log', ['ActivateWindow(eventlog)']),
    ('exit-menu', ['RunScript(service.kodi.windows.bootstrap,exit)']),
    ('movie', ['ActivateWindow(videos,%s?info=details&tmdb_type=movie&tmdb_id=10378,return)' % HELPER]),
    ('show', ['ActivateWindow(videos,%s?info=seasons&tmdb_type=tv&tmdb_id=1396,return)' % HELPER]),
    ('see-all', ['ActivateWindow(videos,%s?info=popular&tmdb_type=movie,return)' % HELPER]),
] + [(s.replace(',', '-'), ['RunScript(%s,%s)' % (BOOT, s)]) for s in SCRIPTS])
SLOW = {'home': 6, 'movies': 8, 'tv': 8, 'show': 20, 'movie': 20, 'see-all': 15, 'sports': 12, 'live': 10, 'live-sports': 10, 'sports_live': 10}


def back_steps(box, limit=6):
    """Press Back until Home; the windows passed."""
    passed = [place().window]
    for _ in range(limit):
        if home():
            break
        box.key('Back')
        time.sleep(1.2)
        passed.append(place().window)
    return passed


def home():
    return rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']['id'] == 10000


def first_run(device, limit=180):
    """Through the first start with the remote alone: OK on Welcome, "Skip for now" on the set-up page, until Home is there. Returns [(window, key)...]."""
    done, end = [], time.monotonic() + limit
    while time.monotonic() < end:
        here = place()
        if here.window == 'IOSWelcome.xml':
            key = 'OK'
        elif here.window == 'IOSOnboarding.xml':
            key = 'OK' if here.control in ('9200', '9201') else 'Left'        # Skip for now, left of the list
        elif here.window == 'Home.xml' and done:
            return done
        else:
            time.sleep(2)
            continue
        device.key(key)
        done.append((here.window, here.control, key))
        time.sleep(1.5)
    raise RuntimeError('the remote did not get from the first start to Home: at %s after %s' % (place(), done[-6:]))


SIGN_IN = {'Real-Debrid': 'more_signin_page,realdebrid', 'AllDebrid': 'debrid_signin_page', 'TorBox': 'torbox_signin_page', 'Trakt': 'RunScript(plugin.video.themoviedb.helper,authenticate_trakt)'}


def sign_in(device, folder):
    """Each service's page with a fresh code: is the picture to scan there, and does Back leave? Nobody signs in. {service: 'shown' | 'no picture' | what stood there instead}."""
    found = {}
    for name, page in SIGN_IN.items():
        builtins('Dialog.Close(all,true)', page if '(' in page else 'RunScript(service.kodi.ios.bootstrap,%s)' % page)
        end = time.monotonic() + 25          # the code comes from the service
        while time.monotonic() < end and 'SignIn' not in place().window:
            time.sleep(1)
        time.sleep(2)
        here = place().window
        if 'SignIn' not in here:
            found[name] = 'did not open: ' + here
            continue
        found[name] = 'shown' if labels('Window.Property(KodiTV.qr)')['Window.Property(KodiTV.qr)'].endswith('.png') else 'no picture'
        device.picture().save(str(folder / ('sign-in-%s.png' % name)))
        device.key('Back')
        time.sleep(2)
        if 'SignIn' in place().window:
            found[name] += ', Back did not leave'
    return found


def visit(walk, name):
    """Open one page from Home, walk it, and leave with Back."""
    top = name in ('home', 'movies', 'tv')
    try:
        builtins('Dialog.Close(all,true)', 'ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)')
        time.sleep(1.5)
        builtins(*PAGES[name])
        time.sleep(SLOW.get(name, 4))
        if home() and not top:
            time.sleep(4)
        if home() and not top:
            return {'did_not_open': True}
        report = walk.page(name)
        report['back'] = back_steps(walk.box)
        return report
    except Exception as error:
        return {'failed': '%s: %s' % (type(error).__name__, error)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--adb', action='store_true')
    parser.add_argument('--skin', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--presses', type=int, default=220)
    parser.add_argument('pages', nargs='*')
    args = parser.parse_args()
    box = Device() if args.adb else Desk()
    walk = Walk(box, args.skin, args.out, args.presses, int(os.environ.get('TV_WALK_SECONDS', 100)))
    results = args.out / 'walk.json'
    done = json.loads(results.read_text()) if results.is_file() else {}
    for name in args.pages or PAGES:
        done[name] = visit(walk, name)
        results.write_text(json.dumps(done, indent=1))
        print(name, json.dumps(done[name]), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())

"""A look at the iPhone app on Apple's own simulator (the Advisor, 2026-12-31): start it, take pictures, keep Kodi's log. Runs on a Mac with an Apple chip, never on a PC.

    python3 scripts/ios_simulator.py <the .ipa> <iphone|ipad> <folder for the pictures> [pages]

There is no second build of Kodi for it. A simulator on such a Mac runs the phone's own code; it only refuses files that are labelled for a real device. So every program file in the package gets the
simulator's label (relabel) and a signature without a name. Whether Kodi's drawing (OpenGL ES) works there is what the first run shows.

Kodi takes its home folder from where the app lies: in the simulator that is Library/Preferences, on a phone Documents. Both are the app's own.

With `pages` it goes on while the app runs: past the welcome page with one Back, as the Android rounds do, then Home, Settings, a film, a show and a few more, one picture each, and last a
test film of our own (coloured bars that move, a tone, no internet) that plays for 20 seconds and is stopped. The simulator
shares the Mac's own network, so Kodi's remote control (JSON-RPC on 127.0.0.1, on by default) answers this script directly. For Kodi's built-in commands a helper of ten lines goes into this copy of the
app; the package itself never has it.

An iPad whose package has pages for it held sideways (the skin's folder `tablet`) is turned on its side after that: the same pages once more, the film, and back. Apple has no
command for turning. First its own menu is tried, which is a turn by hand; where nobody may click there (a Mac without a person), a few lines beside the app ask iOS for it
(simulator/turn.m).

Nothing but the public package is used: no sign-in, no link, no server of ours. It always ends with 0: a look is not a test and must never stop a package. What happened stands in result.json."""
import base64
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import socket
import struct
import subprocess
import sys
import time
import zipfile

NAME = 'org.xbmc.kodi-ios'
MAGIC = b'\xcf\xfa\xed\xfe'
OLD_LABEL, LABEL, LOCKED = 0x25, 0x32, 0x2c      # LC_VERSION_MIN_IPHONEOS, LC_BUILD_VERSION, LC_ENCRYPTION_INFO_64 (the store's lock, which no simulator knows)
SIMULATOR = 7                                       # PLATFORM_IOSSIMULATOR
LOWEST = 14 << 16                                   # no simulator with an Apple chip is older than iOS 14
LOOKS = (30, 60, 120)                               # seconds after the start
DEVICES = {'iphone': ('iPhone 16 Pro', 'iPhone 15 Pro', 'iPhone'), 'ipad': ('iPad Air 11-inch (M2)', 'iPad Pro 11-inch (M4)', 'iPad')}


BOOT = 'service.kodi.ios.bootstrap'
TMDB = 'plugin.video.themoviedb.helper'
COMMANDS = 'script.kodi.look'
FILM = Path(__file__).resolve().parent / 'simulator/test-film.mp4'      # 45 seconds, made here with ffmpeg: smptebars, a white bar that moves, sine
FILM_IN_KODI = 'special://xbmc/addons/%s/%s' % (COMMANDS, FILM.name)
SUBTITLE = '1\n00:00:00,500 --> 00:00:44,000\nThis is a subtitle of two lines,\nas long as most of them are in a film.\n'
FILM_FACTS = ['Player.Process(videodecoder)', 'Player.Process(videowidth)', 'Player.Process(videoheight)', 'VideoPlayer.VideoCodec', 'VideoPlayer.AudioCodec']
HELPER_TEXT = """import base64, json, sys
import xbmc
for command in json.loads(base64.urlsafe_b64decode(sys.argv[1])):
    # Not waited for: a plugin needs Python while its page opens, and a film's page is over only when it is closed (runs 51519026460, 53070043229).
    xbmc.executebuiltin(command, not command.startswith(('ActivateWindow(videos,plugin://', 'RunScript(')))
"""
HELPER_XML = ('<addon id="%s" name="Look" version="1.0.0" provider-name="test"><requires><import addon="xbmc.python" version="3.0.1"/></requires>'
              '<extension point="xbmc.python.script" library="default.py"/><extension point="xbmc.addon.metadata"><platform>all</platform></extension></addon>' % COMMANDS)
ABOUT = 'RunScript(%s,add_tmdb=%%d,tmdb_type=%%s,call_auto=1190)' % TMDB
TOP = ('Dialog.Close(all,true)', 'ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)')
COLLECTION = 5104       # portrait.INFO_ID and the row's place in INFO_ROWS; the test compares them. Its neighbour Seasons can never be seen: a show's details page opens the show at once
# name, what to run, seconds for the page to fill, a row that must have something in it
PAGES = (
    ('home', TOP, 25, 0),
    ('movies', ('SetProperty(Portrait.Tab,movies,home)',), 20, 0),
    ('tv', ('SetProperty(Portrait.Tab,tv,home)',), 20, 0),
    ('film', TOP + (ABOUT % (603, 'movie'),), 30, 0),                       # The Matrix, as on Android: it belongs to a series
    ('film-collection-row', ('SetFocus(%d)' % COLLECTION,), 10, COLLECTION),
    ('show', TOP + ('ActivateWindow(videos,plugin://%s?info=seasons&tmdb_type=tv&tmdb_id=1396,return)' % TMDB,), 45, 0),
    ('season-2', TOP + ('ActivateWindow(videos,plugin://%s?info=episodes&tmdb_type=tv&tmdb_id=1396&season=2,return)' % TMDB,), 45, 0),      # a season's own page: it must open at its top (Kodi r43)
    ('library', TOP + ('ReplaceWindow(1103)',), 15, 0),
    ('search', ('ReplaceWindow(1105)',), 15, 0),
    ('settings', TOP + ('ActivateWindow(settings)',), 15, 0),
    ('accounts', TOP + ('RunScript(%s,accounts_page)' % BOOT,), 20, 0),
    ('sports', TOP + ('RunScript(%s,sports)' % BOOT,), 40, 0),
)

BOTH = ('home', 'search')      # Apple's own parts are on these: the tab bar and the search field
WINDOWS = 'service.kodi.windows.bootstrap'      # in a phone package: the small add-on of the sideways pages (tablet_addon.py)
TAB = lambda name: ('SetProperty(Portrait.Tab,%s,home)' % name, 'ActivateWindow(Home)')      # what the button Movies or TV does on Library and on Search (home.top_nav)
SIDE = {name: (name, commands, seconds, 0) for name, commands, seconds, row in PAGES if not row}
SIDE_PAGES = tuple(SIDE[name] for name in ('home', 'film', 'show', 'season-2', 'library')) + (
    ('movies', TAB('movies'), 30, (14000, range(15001, 15013))),      # from Library, TV from Search: there both stayed empty (run 53117454717). The top picture, and any of its rows: the first may have nothing to show (run 53126196191)
    SIDE['search'],
    ('tv', TAB('tv'), 30, (24000, range(25001, 25013))),
) + tuple(SIDE[name] for name in ('settings', 'accounts', 'sports')) + (
    ('settings-player', TOP + ('RunScript(%s,setpage,player)' % WINDOWS,), 20, 0),      # TOP: Kodi opens no window while Sports, a dialog, still lies over it (run 53115982386)
    ('add-ons', TOP + ('RunScript(%s,addons)' % WINDOWS,), 20, 0),
)
SEARCH, BOX, TAP, RESULTS = 11105, 5101, 5101, (5200, 5202)      # the Search page held sideways (windows/ui/hubs.py): its window, the box, what a finger hits (the box itself: tablet_pages.search_box takes the PC's button away), films and shows
WORD = 'The Matrix'
TURNED = 'iPad: turned, the pages are loaded '       # tablet_turn.py
TURNER = Path(__file__).resolve().parent / 'simulator/turn.m'
MENU = 'tell application "System Events" to tell process "Simulator" to click menu item "%s" of menu "Device" of menu bar 1'


def relabel(data):
    """This program file for the simulator, or None when it is no 64-bit program file. Only its list of load commands changes."""
    if data[:4] != MAGIC:
        return None
    count, size = struct.unpack_from('<II', data, 16)
    commands, at, found = [], 32, False
    for _ in range(count):
        kind, length = struct.unpack_from('<II', data, at)
        command = bytearray(data[at:at + length])
        if kind == LABEL:
            lowest, = struct.unpack_from('<I', command, 12)
            struct.pack_into('<II', command, 8, SIMULATOR, max(lowest, LOWEST))
            found = True
        elif kind == OLD_LABEL:
            lowest, kit = struct.unpack_from('<II', command, 8)
            command = bytearray(struct.pack('<6I', LABEL, 24, SIMULATOR, max(lowest, LOWEST), max(kit, LOWEST), 0))
            found = True
        elif kind == LOCKED:
            if struct.unpack_from('<I', command, 16)[0]:
                raise ValueError('this program file is locked by the store')
            command = b''
        if command:
            commands.append(bytes(command))
        at += length
    if not found:
        raise ValueError('no label in this program file')
    new = b''.join(commands)
    grown = len(new) - size
    if grown > 0 and any(data[32 + size:32 + size + grown]):
        raise ValueError('no room for the longer label')
    return data[:16] + struct.pack('<II', len(commands), len(new)) + data[24:32] + new + bytes(max(0, -grown)) + data[32 + max(size, len(new)):]


def unpack(ipa, folder):
    """The app folder, relabelled, and the names of its program files."""
    with zipfile.ZipFile(ipa) as package:
        package.extractall(folder)
    app = next((Path(folder) / 'Payload').glob('*.app'))
    programs = []
    for path in sorted(p for p in app.rglob('*') if p.is_file() and not p.is_symlink()):
        with open(path, 'rb') as handle:
            if handle.read(4) != MAGIC:
                continue
        path.write_bytes(relabel(path.read_bytes()))
        programs.append(path)
    info = app / 'Info.plist'
    words = plistlib.loads(info.read_bytes())
    words.update(CFBundleSupportedPlatforms=['iPhoneSimulator'], DTPlatformName='iphonesimulator', MinimumOSVersion='14.0')
    words.pop('UIRequiredDeviceCapabilities', None)
    info.write_bytes(plistlib.dumps(words, fmt=plistlib.FMT_BINARY))
    (app / words['CFBundleExecutable']).chmod(0o755)
    return app, programs


def add_helper(app):
    """The helper for Kodi's commands, in this copy of the app only, and in Kodi's own list, so that it is trusted without a question."""
    folder = next(app.rglob('addons/%s/addon.xml' % BOOT)).parents[1]
    listed = folder.parent / 'system/addon-manifest.xml'
    text = listed.read_text(encoding='utf-8')
    if text.count('</addons>') != 1:
        raise ValueError('Kodi\'s list of add-ons has a new form')
    (folder / COMMANDS).mkdir()
    (folder / COMMANDS / 'default.py').write_text(HELPER_TEXT, encoding='utf-8')
    (folder / COMMANDS / 'addon.xml').write_text(HELPER_XML, encoding='utf-8')
    shutil.copyfile(FILM, folder / COMMANDS / FILM.name)
    (folder / COMMANDS / (FILM.stem + '.srt')).write_text(SUBTITLE, encoding='utf-8')
    listed.write_text(text.replace('</addons>', '  <addon>%s</addon>\n</addons>' % COMMANDS), encoding='utf-8')


def rpc(method, params=None):
    """One question to Kodi. What it tells by itself in between is passed over."""
    with socket.create_connection(('127.0.0.1', 9090), timeout=10) as link:
        link.sendall(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}).encode())
        text, reader = '', json.JSONDecoder()
        while True:
            part = link.recv(65536)
            if not part:
                raise RuntimeError('Kodi closed the connection')
            text += part.decode('utf-8', 'replace')
            while text:
                try:
                    value, end = reader.raw_decode(text)
                except ValueError:
                    break
                text = text[end:].lstrip()
                if value.get('id') == 1:
                    if 'error' in value:
                        raise RuntimeError(str(value['error']))
                    return value['result']


def builtins(*commands):
    rpc('Addons.ExecuteAddon', {'addonid': COMMANDS, 'params': [base64.urlsafe_b64encode(json.dumps(commands).encode()).decode()]})


def on_home():
    return rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']['id'] == 10000


def within(seconds, true):
    """Whether it became true in this time. Kodi may not answer yet."""
    end = time.monotonic() + seconds
    while True:
        try:
            if true():
                return True
        except (OSError, RuntimeError):
            pass
        if time.monotonic() > end:
            return False
        time.sleep(2)


def video():
    return next((one['playerid'] for one in rpc('Player.GetActivePlayers') if one['type'] == 'video'), None)


def film_at():
    at = rpc('Player.GetProperties', {'playerid': video(), 'properties': ['time']})['time']
    return at['hours'] * 3600 + at['minutes'] * 60 + at['seconds'] + at['milliseconds'] / 1000


def film(picture):
    """The packed film for 20 seconds: does its clock run, is there a picture, and is it over after Stop? A clock alone is not enough: sound moves it too."""
    found = {}
    asked = time.monotonic()
    try:
        builtins(*TOP, 'PlayMedia(%s)' % FILM_IN_KODI)
        if not within(60, lambda: video() is not None and film_at() > 0):
            found['colours'] = [picture('film-does-not-start')]
            raise RuntimeError('it did not start within a minute')
        found['started after'] = round(time.monotonic() - asked, 1)
        first, since = film_at(), time.monotonic()
        time.sleep(5)
        found['colours'] = [picture('film-plays-1')]
        time.sleep(max(0, since + 20 - time.monotonic()))
        found['speed'] = round((film_at() - first) / (time.monotonic() - since), 2)       # 1 = real time
        found.update(rpc('XBMC.GetInfoLabels', {'labels': FILM_FACTS}))
        found['colours'].append(picture('film-plays-2'))
        found['plays'] = found['speed'] > .5 and found.get('Player.Process(videowidth)', '') not in ('', '0') and max(found['colours']) > 8
    except Exception as error:
        found['failed'] = '%s: %s' % (type(error).__name__, error)
    finally:
        try:
            if video() is not None:
                rpc('Player.Stop', {'playerid': video()})
            found['over after Stop'] = within(15, lambda: video() is None)
            time.sleep(5)
            picture('film-after-stop')
        except Exception as error:
            found['stop failed'] = '%s: %s' % (type(error).__name__, error)
    return found


def film_over(picture, turn=None):
    """The film again, paused, so that the controls stay: they, the subtitle menu and a subtitle, then all of it with the iPad turned while the film is on. For Kodi r44; an iPhone is the cross-check."""
    found = {}
    def look(name):
        found[name] = dict(rpc('XBMC.GetInfoLabels', {'labels': ['System.ScreenWidth', 'System.ScreenHeight', 'System.CurrentWindow']}), colours=picture('film-' + name))
    def start():
        builtins(*TOP, 'PlayMedia(%s)' % FILM_IN_KODI)
        if not within(60, lambda: video() is not None and film_at() > 0):
            raise RuntimeError('it did not start within a minute')
        time.sleep(4)
    def stop(name):
        """One picture at once, with nothing touched: the black cover must be gone and Home whole. One more later."""
        rpc('Player.Stop', {'playerid': video()})
        time.sleep(1.5)
        look(name + '-at-once')
        time.sleep(8)
        look(name + '-later')
    def controls(name):
        builtins('ActivateWindow(videoosd)')
        time.sleep(4)
        look(name)
        builtins('Dialog.Close(videoosd,true)')
        time.sleep(2)
    try:
        start()
        try:
            rpc('Player.SetSubtitle', {'playerid': video(), 'subtitle': 'on', 'enable': True})
        except Exception as error:
            found['no subtitle'] = str(error)[-200:]
        rpc('Player.PlayPause', {'playerid': video(), 'play': False})
        time.sleep(3)
        look('subtitle')
        controls('controls')
        builtins('RunScript(%s,tracks,subtitles)' % BOOT)
        time.sleep(6)
        look('menu')
        builtins('Dialog.Close(all,true)')
        time.sleep(2)
        if turn:
            found['turned by'] = turn(True)
            time.sleep(4)
            controls('turned')
            found['turned back by'] = turn(False)
            time.sleep(4)
            controls('turned-back')
        stop('stopped')
        if turn:
            start()
            found['turned again by'] = turn(True)
            time.sleep(4)
            stop('stopped-sideways')        # without sideways pages Home is upright only: does iOS turn back by itself, and is it whole?
            found['upright again by'] = turn(False)
            time.sleep(4)
            look('held-upright-again')
    except Exception as error:
        found['failed'] = '%s: %s' % (type(error).__name__, error)
        picture('film-over-stopped')
    finally:
        try:
            if video() is not None:
                rpc('Player.Stop', {'playerid': video()})
            found['over after Stop'] = within(15, lambda: video() is None)
            builtins(*TOP)
            time.sleep(4)
            look('home-after')
        except Exception as error:
            found['stop failed'] = '%s: %s' % (type(error).__name__, error)
    return found


def is_wide():
    size = rpc('XBMC.GetInfoLabels', {'labels': ['System.ScreenWidth', 'System.ScreenHeight']})
    return int(size['System.ScreenWidth']) > int(size['System.ScreenHeight'])


def menu(made, wide):
    """As a hand would: the simulator's own menu. It needs its window, which the rest of this script does without."""
    say('open', '-a', Path(say('xcode-select', '-p')) / 'Applications/Simulator.app', '--args', '-CurrentDeviceUDID', made)
    time.sleep(15)
    say('osascript', '-e', MENU % ('Rotate Left' if wide else 'Rotate Right'), limit=30)


def turner(made, helper):
    """turn(wide) -> how it was turned. The way that worked once is the only one from then on: after the helper's turn the simulated iPad itself still stands upright."""
    ways = {"Apple's menu": lambda wide: menu(made, wide)}
    if helper:
        ways['the helper'] = lambda wide: say('xcrun', 'simctl', 'spawn', made, 'notifyutil', '-p', 'kodi.look.' + ('sideways' if wide else 'upright'))

    def turn(wide):
        failed = []
        for name, way in list(ways.items()):
            try:
                way(wide)
                if within(20, lambda: is_wide() == wide):
                    for other in set(ways) - {name}:
                        del ways[other]
                    return name + (' (%s)' % '; '.join(failed) if failed else '')
                failed.append(name + ': the screen did not turn')
            except Exception as error:
                failed.append('%s: %s: %s' % (name, type(error).__name__, str(error)[-300:]))
        raise RuntimeError('; '.join(failed))
    return turn


def open_page(name, commands, seconds, row, picture, prefix=''):
    page = {'page': prefix + name}
    try:
        builtins(*commands)
        time.sleep(seconds)
        page['window'] = rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']
        if row:
            asked = [(one,) if isinstance(one, int) else tuple(one) for one in (row if isinstance(row, tuple) else (row,))]
            there = rpc('XBMC.GetInfoLabels', {'labels': ['Container(%d).NumItems' % one for some in asked for one in some]})
            most = [max(int(there['Container(%d).NumItems' % one] or 0) for one in some) for some in asked]
            page['in the row'] = most if isinstance(row, tuple) else most[0]
        if prefix:
            page['sideways'] = is_wide()
    except Exception as error:
        page['failed'] = '%s: %s' % (type(error).__name__, error)
    page['colours'] = picture(prefix + name)
    return page


def search_sideways(picture):
    """The Search page held sideways, as a person uses it: tap the box, type a name, see results, open one, go back. The tap is Kodi's own "select" on the button a finger would
    hit, and the word comes in through Kodi's remote control: no finger and no key of Apple's keyboard is tried. 'wrong' names what did not happen; the first miss ends it."""
    found = {'wrong': []}
    window = lambda: rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']['id']
    label = lambda name: rpc('XBMC.GetInfoLabels', {'labels': [name]})[name]
    filled = lambda: [int(label('Container(%d).NumItems' % row) or 0) for row in RESULTS]

    def must(true, seconds, what):
        found[what] = within(seconds, true)
        if not found[what]:
            found['wrong'].append('not so: ' + what)
            raise LookupError(what)
    try:
        builtins(*TOP, 'ClearProperty(Portrait.Search.Path,home)', 'ClearProperty(Portrait.Search.Query,home)', 'ActivateWindow(1105)')
        must(lambda: window() == SEARCH, 20, 'the Search page is open')
        seen = 'Control.IsVisible(%d)' % BOX
        must(lambda: rpc('XBMC.GetInfoBooleans', {'booleans': [seen]})[seen], 10, 'the box is there')
        builtins('SetFocus(%d)' % TAP, 'Action(Select)')
        time.sleep(4)
        picture('search-box-tapped')
        rpc('Input.SendText', {'text': WORD, 'done': True})
        must(lambda: label('Window(Home).Property(Portrait.Search.Query)').strip().lower() == WORD.lower(), 15, 'the typed word is searched')
        must(lambda: any(filled()), 45, 'there are results')
        time.sleep(8)                   # the posters
        found['films and shows'] = filled()
        picture('search-results')
        builtins('SetFocus(%d)' % next(row for row, many in zip(RESULTS, found['films and shows']) if many), 'Action(Select)')
        must(lambda: window() not in (SEARCH, 10000), 30, 'a result opens')
        time.sleep(10)
        found['opened'] = window()
        picture('search-opened')
        rpc('Input.Back')
        must(lambda: window() == SEARCH, 15, 'Back leads to the results')
        found['films and shows after Back'] = filled()
    except LookupError:
        picture('search-stopped')
    except Exception as error:
        found['wrong'].append('%s: %s' % (type(error).__name__, error))
        picture('search-stopped')
    finally:
        try:
            builtins('Dialog.Close(all,true)')      # an open keyboard would keep the pages from following the turn
            time.sleep(2)
        except Exception as error:
            found['wrong'].append('the page could not be closed: %s' % error)
    return found


def sideways(words, picture, step, turn):
    """The iPad on its side and back: do the pages follow both times, a picture of each, and the film."""
    found = {'pages': []}
    def follow(wide):
        direction = 'sideways' if wide else 'upright'
        before = words().count(TURNED + direction)
        found['turned %s by' % direction] = turn(wide)
        found['the pages follow %s' % direction] = within(60, lambda: words().count(TURNED + direction) > before)
        time.sleep(15)                  # the skin is loaded again
        step('turned %s by %s, the pages follow: %s' % (direction, found['turned %s by' % direction], 'yes' if found['the pages follow %s' % direction] else 'NO'))
    try:
        builtins(*TOP)
        time.sleep(5)
        follow(True)
        for one in SIDE_PAGES:
            found['pages'].append(open_page(*one, picture, 'side-'))
            step(json.dumps(found['pages'][-1], ensure_ascii=False))
        found['film'] = film(lambda name: picture('side-' + name))
        found['still sideways after the film'] = is_wide()
        step('the film, sideways: %s; still sideways after it: %s' % (json.dumps(found['film'], ensure_ascii=False), found['still sideways after the film']))
        found['search'] = search_sideways(lambda name: picture('side-' + name))
        step('the search, sideways: ' + json.dumps(found['search'], ensure_ascii=False))
        if is_wide():
            follow(False)
        picture('side-search-upright')
        field = 'Window(Home).Property(Portrait.SearchBar)'
        found['search']["Apple's field is back upright"] = rpc('XBMC.GetInfoLabels', {'labels': [field]})[field] == '1'
        if not found['search']["Apple's field is back upright"]:
            found['search']['wrong'].append("upright the Search page does not know of Apple's field")
        builtins(*TOP)
        time.sleep(5)
        picture('side-back')
    except Exception as error:
        found['failed'] = '%s: %s' % (type(error).__name__, error)
        step('sideways stopped: ' + found['failed'])
        picture('side-stopped')
    return found


def tour(data, picture, step, result, turn=None, dress=None, wide=True, alike=lambda page, now: 0.0):
    """data: the app's own folder on this Mac. picture(name) takes one and says how many colours it has. A page that fails is named, and the next one is still tried."""
    words = lambda: ''.join(path.read_text(encoding='utf-8', errors='replace') for path in data.rglob('kodi.log'))
    if not within(600, lambda: any(data.rglob('%s/startup-ready.json' % BOOT))):
        picture('setup-not-over')
        raise RuntimeError('the first set-up was not over after 10 minutes')
    step('the first set-up is over')
    def gone(name):
        share = alike('welcome', name)
        if share > .3:
            result['wrong'].append('the welcome page is still on the screen in the picture %s (%.2f of it)' % (name, share))
            step(result['wrong'][-1])
    if within(90, lambda: not on_home()):
        time.sleep(3)
        picture('welcome')
        rpc('Input.Back')
        left = within(20, on_home)
        time.sleep(1)
        picture('welcome-left')           # Home must be on the screen by itself: nothing is opened before this (the page stayed for 29 s on Android)
        step('welcome page left with Back: %s' % ('yes' if left else 'NO'))
        if not left:
            result['wrong'].append('Back did not leave the welcome page')
        gone('welcome-left')
    else:
        step('no welcome page came')
    step('the first lists are there: %s' % ('yes' if within(300, lambda: 'copies made or refreshed' in words()) else 'NO, after 5 minutes'))
    try:
        rpc('Settings.SetSettingValue', {'setting': 'screensaver.mode', 'value': ''})       # nobody touches the screen here: after three minutes Kodi dims it to a fifth (run 53110045292)
    except Exception as error:
        step('the screen saver stays on: %s' % error)
    for one in PAGES:
        result['pages'].append(open_page(*one, picture))
        step(json.dumps(result['pages'][-1], ensure_ascii=False))
        if one[0] == 'home':
            gone('home')
        if dress and one[0] in BOTH:      # the same page with the device set to dark and to light: the app must look the same (run 53110045292: a white bar in light)
            try:
                for way in ('dark', 'light'):
                    dress(way)
                    time.sleep(4)
                    picture('%s-%s' % (one[0], way))
            except Exception as error:
                step('no pictures in light and dark: %s' % error)
    result['film'] = film(picture)
    step('the film: ' + json.dumps(result['film'], ensure_ascii=False))
    result['over the film'] = film_over(picture, turn)
    step('over the film: ' + json.dumps(result['over the film'], ensure_ascii=False))
    if turn and wide:
        result['sideways'] = sideways(words, picture, step, turn)
        result['wrong'] += ['%s: the top picture is empty or no row is filled (%s)' % (page['page'], page['in the row']) for page in result['sideways']['pages'] if isinstance(page.get('in the row'), list) and not all(page['in the row'])]
        result['wrong'] += ['side-search: ' + text for text in result['sideways'].get('search', {}).get('wrong', ())]
    errors = {}
    for line in words().splitlines():
        found = re.search(r' (?:error|fatal) <[^>]*>: (.*)', line)
        if found:
            text = re.sub(r'0x[0-9a-f]+|\d{3,}', 'N', found[1])[:220]
            errors[text] = errors.get(text, 0) + 1
    result['errors in the log'] = sorted(errors.items(), key=lambda one: -one[1])[:60]


def say(*command, limit=120, fail=True, env=None):
    """What a command answers. An error carries its last words."""
    done = subprocess.run([str(part) for part in command], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=limit, env=dict(os.environ, **env) if env else None)
    text = done.stdout.decode('utf-8', 'replace').strip()
    if fail and done.returncode:
        raise RuntimeError('%s: %s' % (' '.join(str(part) for part in command[:4]), text[-600:]))
    return text


def start(made, out, helper, step):
    """The app is started. On a slow Mac the command may not come back although Kodi is up (run 53121495235): then its process or its log counts, and only without both it has failed."""
    begun = time.monotonic()
    try:
        say('xcrun', 'simctl', 'launch', '--stdout=%s' % (out / 'app-stdout.txt'), '--stderr=%s' % (out / 'app-stderr.txt'), made, NAME,
            env={'SIMCTL_CHILD_DYLD_INSERT_LIBRARIES': str(helper)} if helper else None)
        return time.monotonic()
    except subprocess.TimeoutExpired as late:
        def up():
            for question in (lambda: NAME in say('xcrun', 'simctl', 'spawn', made, 'launchctl', 'list', fail=False),
                             lambda: any(Path(say('xcrun', 'simctl', 'get_app_container', made, NAME, 'data')).rglob('kodi.log'))):
                try:
                    if question():
                        return True
                except (OSError, RuntimeError, subprocess.SubprocessError):
                    pass
            return False
        if not within(120, up):
            raise
        step('the start command did not come back in %d s, but the app is there' % late.timeout)
        return begun


def sign(programs, work):
    """A signature without a name for each file. Signed beside the app: inside it codesign would want to seal the whole folder, which holds Python's files where it expects programs."""
    for number, path in enumerate(programs):
        beside = Path(work) / ('sign-%d' % number)
        shutil.copyfile(path, beside)
        say('codesign', '--force', '--sign', '-', '--identifier', NAME if path.parent.suffix == '.app' else path.name, beside)
        shutil.copyfile(beside, path)
        beside.unlink()


def build_turner(work):
    """simulator/turn.m for the simulator, or None with its reason."""
    made = Path(work) / 'turn.dylib'
    try:
        say('xcrun', '--sdk', 'iphonesimulator', 'clang', '-arch', 'arm64', '-mios-simulator-version-min=16.0', '-fobjc-arc', '-dynamiclib', '-framework', 'UIKit', '-framework', 'Foundation', TURNER, '-o', made)
        return made, 'built'
    except Exception as error:
        return None, 'NOT built: %s' % str(error)[-600:]


def choose(listed, wanted):
    """(device type, runtime) from `simctl list -j`: the newest iOS that is there, and the first device of our list that it knows."""
    systems = [one for one in listed['runtimes'] if one.get('isAvailable') and one['identifier'].split('.')[-1].startswith('iOS-')]
    for system in sorted(systems, key=lambda one: [int(part) for part in one['version'].split('.')], reverse=True):
        knows = {one['identifier'] for one in system.get('supportedDeviceTypes', listed['devicetypes'])}
        for name in DEVICES[wanted]:
            for one in listed['devicetypes']:
                if one['identifier'] in knows and (one['name'] == name or name in ('iPhone', 'iPad') and one['name'].startswith(name)):
                    return one, system
    raise RuntimeError('this Mac has no simulator for ' + wanted)


def points(bmp):
    """The points of a small picture (BMP), each in a sixteenth of its colours."""
    start, = struct.unpack_from('<I', bmp, 10)
    width, height = struct.unpack_from('<ii', bmp, 18)
    deep = struct.unpack_from('<H', bmp, 28)[0] // 8
    line = (width * deep + 3) // 4 * 4
    return [tuple(part >> 4 for part in bmp[start + y * line + x * deep:start + y * line + x * deep + 3]) for y in range(abs(height)) for x in range(width)]


def colours(bmp):
    """How many clearly different colours it has: 1 or 2 is an empty screen."""
    return len(set(points(bmp)))


def still_there(page, now):
    """How much of what was lit in the picture of a page is unchanged in a later one. Black counts for nothing, every page of ours has it. The welcome page that stayed
    over Home with the tab bar on it gave 0.58 (iPad, run 53117317606), Home itself 0.01 to 0.07, the other pages up to 0.13."""
    page, now = points(page), points(now)
    lit = [(a, b) for a, b in zip(page, now) if max(a) > 1]
    return sum(max(abs(x - y) for x, y in zip(a, b)) <= 1 for a, b in lit) / len(lit) if lit and len(page) == len(now) else 0.0


def look(ipa, wanted, out, work, result, pages=False):
    begun = time.monotonic()
    def step(text):
        result['steps'].append('%4d s  %s' % (time.monotonic() - begun, text))
        print(result['steps'][-1], flush=True)
    app, programs = unpack(ipa, work)
    if pages:
        add_helper(app)
    helper, turns, wide = None, pages and wanted == 'ipad', any(app.rglob('skin.arctic.fuse.3/tablet/Home.xml'))
    if turns:
        helper, built = build_turner(work)
        step('the package has %s sideways pages; the helper for turning: %s' % ('its' if wide else 'NO', built))
    step('%d program files relabelled for the simulator' % len(programs))
    sign(programs, work)
    step('signed')
    device, system = choose(json.loads(say('xcrun', 'simctl', 'list', '-j', limit=300)), wanted)
    result['device'] = '%s, %s' % (device['name'], system['name'])
    made = say('xcrun', 'simctl', 'create', 'look-' + wanted, device['identifier'], system['identifier'])
    result['made'] = made
    say('xcrun', 'simctl', 'boot', made, limit=300)
    say('xcrun', 'simctl', 'bootstatus', made, '-b', limit=600)
    step('started: ' + result['device'])
    say('xcrun', 'simctl', 'install', made, app, limit=300)
    step('installed')
    started = start(made, out, helper, step)
    step('the app was started')
    kept = {}
    def picture(name):
        file, small = out / ('%s-%s.png' % (wanted, name)), Path(work) / 'small.bmp'
        say('xcrun', 'simctl', 'io', made, 'screenshot', file)
        say('sips', '-s', 'format', 'bmp', '-Z', '200', file, '--out', small)
        kept[name] = small.read_bytes()
        return colours(kept[name])
    for seconds in LOOKS:
        time.sleep(max(0, started + seconds - time.monotonic()))
        seen = picture('%03d-s' % seconds)
        runs = NAME in say('xcrun', 'simctl', 'spawn', made, 'launchctl', 'list', fail=False)
        result['pictures'].append({'seconds': seconds, 'colours': seen, 'app runs': runs})
        step('picture after %d s: %d colours, the app %s' % (seconds, seen, 'runs' if runs else 'is CLOSED'))
    result['drawn'] = any(one['colours'] > 8 and one['app runs'] for one in result['pictures'])
    if pages and result['pictures'][-1]['app runs']:      # an empty screen after two minutes may still be the first set-up
        tour(Path(say('xcrun', 'simctl', 'get_app_container', made, NAME, 'data')), picture, step, result, turner(made, helper) if turns else None, lambda way: say('xcrun', 'simctl', 'ui', made, 'appearance', way), wide,
             lambda page, now: still_there(kept[page], kept[now]) if page in kept else 0.0)
        result['drawn'] = result['drawn'] or any(page['colours'] > 8 for page in result['pages'])


def keep(out, result, began):
    """Kodi's log and a crash report, whatever happened before. Then the simulator goes."""
    made = result.pop('made', None)
    if made:
        try:
            data = Path(say('xcrun', 'simctl', 'get_app_container', made, NAME, 'data'))
            for path in data.rglob('*.log'):
                shutil.copyfile(path, out / path.name)
                result['logs'].append(path.name)
        except Exception as error:
            result['steps'].append('no log: %s' % error)
    for path in (Path.home() / 'Library/Logs/DiagnosticReports').glob('Kodi*'):
        if path.is_file() and path.stat().st_mtime >= began:
            shutil.copyfile(path, out / path.name)
            result['logs'].append(path.name)
    if made:
        say('xcrun', 'simctl', 'shutdown', made, fail=False)
        say('xcrun', 'simctl', 'delete', made, fail=False)


def main(ipa, wanted, out, pages=''):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    work = out.parent / ('work-' + wanted)
    work.mkdir()
    result = {'look': wanted, 'drawn': False, 'steps': [], 'pictures': [], 'pages': [], 'logs': [], 'wrong': []}
    began = time.time()
    try:
        look(ipa, wanted, out, work, result, pages == 'pages')
    except Exception as error:
        result['stopped'] = '%s: %s' % (type(error).__name__, error)
    try:
        keep(out, result, began)
    except Exception as error:
        result['steps'].append('not tidied: %s' % error)
    (out / 'result.json').write_text(json.dumps(result, indent=1), encoding='utf-8')
    lines = ['### %s in the simulator: %s' % (wanted, 'something is drawn, look at the pictures' if result['drawn'] else 'NOTHING drawn')] + ['- ' + text for text in result['steps']]
    lines += ['- **WRONG**: ' + text for text in result['wrong']]
    if 'stopped' in result:
        lines.append('- stopped: ' + result['stopped'])
    print('\n'.join(lines))
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as handle:
            handle.write('\n'.join(lines) + '\n')
    return result


if __name__ == '__main__':
    main(*sys.argv[1:5])

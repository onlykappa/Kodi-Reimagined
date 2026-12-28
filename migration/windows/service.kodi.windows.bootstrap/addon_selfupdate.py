"""The add-ons built into the app update themselves (Version 1.4; Sir: "built-in add-ons that update themselves", and a new version never breaks the one that works). Python 3.8.

1. Once a day, while nothing plays, the maker's own list is read (FEEDS). A newer version is fetched and tried on a copy: every one of our changes has to fit (addon_fixpack.py),
   what it needs has to be installed, and it may hold no program. If not, nothing happens and the version is not tried again.
2. When Kodi closes, the finished copy is moved into Kodi's own add-ons folder. Kodi takes it from there at the next start, because its number is higher. The copy inside the app
   is never touched: it is the last version that worked, always there.
3. At that next start the new one is on trial: Kodi must have it, switched on, and it must do its work (TMDb Helper answers with a list; a source add-on or Burst finishes a
   search, addon_trial.py). A failure moves it out again, the app's own is back at once, and the version is not tried again.
An update of the app that brings the same or a newer version, or other changes of ours, takes ours out again.

Not in FEEDS, on purpose: Elementum, Google Drive and its library. A new Elementum can take all our changes and still miss the privacy lock (0.1.123 did: it reads its settings in
a new way), and nothing on the PC can prove the lock without a torrent. Drive holds the sign-in. Both get new versions with an app update that was tested. Also not: the skin, and
Trakt (Kodi's own list has it; it comes with the app)."""
import io
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path, PurePosixPath

import addon_fixpack as fixpack

RAW = 'https://raw.githubusercontent.com/'
# name shown: the add-on people know; the first id is the one on trial, the others travel with it. feed: a Kodi list, or a GitHub project whose newest release holds the zip.
FEEDS = (
    {'name': 'POV', 'ids': ('plugin.video.pov',), 'list': RAW + 'kodifitzwell/repo/master/packages/addons.xml', 'zip': RAW + 'kodifitzwell/repo/master/{id}/{id}-{version}.zip'},
    {'name': 'Otaku', 'ids': ('plugin.video.otaku', 'context.otaku'), 'list': RAW + 'Goldenfreddy0703/repository.otaku/master/repo/zips/addons.xml',
     'zip': RAW + 'Goldenfreddy0703/repository.otaku/master/repo/zips/{id}/{id}-{version}.zip'},
    {'name': 'Prism', 'ids': ('plugin.video.prism', 'context.prism'), 'list': RAW + 'Goldenfreddy0703/repository.prism/main/repo/zips/addons.xml',
     'zip': RAW + 'Goldenfreddy0703/repository.prism/main/repo/zips/{id}/{id}-{version}.zip'},
    {'name': 'TMDb Helper', 'ids': ('plugin.video.themoviedb.helper', 'script.module.jurialmunkey', 'script.module.tmdbhelper.sync.trakt'),
     'list': RAW + 'jurialmunkey/repository.jurialmunkey/master/repo/zips/addons.xml', 'zip': RAW + 'jurialmunkey/repository.jurialmunkey/master/repo/zips/{id}/{id}-{version}.zip'},
    {'name': 'Elementum Burst', 'ids': ('script.elementum.burst',), 'release': 'https://api.github.com/repos/elgatito/script.elementum.burst/releases/latest',
     'zip': 'https://github.com/elgatito/script.elementum.burst/releases/download/v{version}/{id}-{version}.zip'},
)
RETIRED = ('plugin.video.pov', 'plugin.video.otaku', 'plugin.video.prism')
FEEDS = tuple(feed for feed in FEEDS if feed['ids'][0] not in RETIRED)
IDS = tuple(i for feed in FEEDS for i in feed['ids'])
PACKS = 'fixpacks'                 # next to this file, written by the package build (scripts/windows_fixpacks.py)
FOLDER = 'addon-updates'           # in our add-on's data folder: state.json, and ready/<id> for what is moved in when Kodi closes
FIRST, EVERY, AGAIN = 15 * 60, 24 * 3600, 6 * 3600     # seconds after the start; between looks; after a failed look
BIGGEST, FREE = 60 << 20, 1 << 30
HELPER = 'plugin.video.themoviedb.helper'
HELPER_ASK = 'plugin://plugin.video.themoviedb.helper/?info=popular&tmdb_type=movie'
PLAYERS, NAMES = 'resources/players', 'kodi-reimagined-players.txt'      # TMDb Helper's folder in Kodi's own add-ons folder is also where a person's own player files go
SHOWN = 'kw.addon.version.'         # + id, on Home (ui/addonparts.py)
TRIES = 2                          # failed searches in a row before a new version goes


def number(version):
    """Comparable: 5.2.10 above 5.2.9. A letter part (beta, matrix.1) counts by its digits after everything else."""
    version = (version or '').split(':')[-1]
    main, _, rest = version.partition('+')
    return tuple(int(n) for n in re.findall(r'\d+', main)), tuple(int(n) for n in re.findall(r'\d+', rest))


def released(version):
    """A plain finished version: no alpha, beta or test."""
    return bool(re.fullmatch(r'\d+(\.\d+)*(\+[a-z]+(\.\d+)*)?', (version or '').split(':')[-1]))


def get(url, limit=BIGGEST):
    if not url.startswith('https://'):
        raise ValueError('not a safe address')
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Kodi/21.3'}), timeout=30) as answer:
        data = answer.read(limit + 1)
    if len(data) > limit:
        raise ValueError('too big')
    return data


def newest(feed, fetch=get):
    """{id: version} the maker offers now."""
    if 'release' in feed:
        tag = str(json.loads(fetch(feed['release'], 4 << 20)).get('tag_name') or '')
        return {feed['ids'][0]: tag.lstrip('v')} if released(tag.lstrip('v')) else {}
    found = {}
    for node in ET.fromstring(fetch(feed['list'], 8 << 20)).iter('addon'):
        ident, version = node.get('id'), node.get('version') or ''
        if ident in feed['ids'] and released(version) and number(version) > number(found.get(ident, '0')):
            found[ident] = version
    return found


def unzip(data, ident, version):
    """{path inside the add-on: bytes}; only a plain zip of exactly this add-on in exactly this version."""
    files, total = {}, 0
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for entry in z.infolist():
            path = PurePosixPath(entry.filename)
            if entry.is_dir():
                continue
            if path.is_absolute() or '..' in path.parts or '\\' in entry.filename or ':' in entry.filename or path.parts[0] != ident or (entry.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('not a plain add-on')
            total += entry.file_size
            if total > 8 * BIGGEST:
                raise ValueError('too big')
            if any(p.startswith('.') or p in ('__pycache__', 'tests', 'test') for p in path.parts[1:]) or path.suffix in ('.pyc', '.pyo'):
                continue
            files['/'.join(path.parts[1:])] = z.read(entry)
    root = ET.fromstring(files.get('addon.xml') or b'<none/>')
    if root.get('id') != ident or root.get('version') != version:
        raise ValueError('another add-on or version')
    return files


def needs(files):
    root = ET.fromstring(files['addon.xml'])
    return {i.get('addon'): i.get('version') or '0' for i in root.findall('requires/import') if i.get('optional') != 'true'}


class Updates:
    """root: the app's folder (its add-ons folder is never written). home: Kodi's own folder. data: our add-on's data folder. have(id) -> its version in Kodi or ''."""
    def __init__(self, root, home, data, log, have=lambda ident: '', fetch=get, clock=time.time, packs=None):
        self.app, self.home = Path(root) / 'addons', Path(home) / 'addons'
        self.folder, self.log, self.have, self.fetch, self.clock = Path(data) / FOLDER, log, have, fetch, clock
        self.packs = Path(packs) if packs else Path(__file__).resolve().parent / PACKS
        self.state = self.read()

    # what we know, in one small file
    def read(self):
        try:
            state = json.loads((self.folder / 'state.json').read_text(encoding='utf-8'))
            if isinstance(state, dict):
                active = {feed['ids'][0] for feed in FEEDS}
                return {'looked': float(state.get('looked') or 0),
                        'sets': {key: value for key, value in dict(state.get('sets') or {}).items() if key in active},
                        'bad': {key: value for key, value in dict(state.get('bad') or {}).items() if key in active}}
        except (OSError, ValueError, TypeError):
            pass
        return {'looked': 0.0, 'sets': {}, 'bad': {}}
        # sets: {first id: {'stage': 'ready' | 'trial' | 'good', 'versions': {id: v}, 'fresh': [the ids this step changes], 'fixes': {id: digest}, 'from': v, 'was': the entry before}}

    def save(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        part = self.folder / 'state.json.part'
        part.write_text(json.dumps(self.state, sort_keys=True), encoding='utf-8')
        os.replace(part, self.folder / 'state.json')

    def pack(self, ident):
        try:
            return json.loads((self.packs / (ident + '.json')).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None

    def shipped(self, ident):
        return self.version(self.app / ident)

    @staticmethod
    def version(folder):
        try:
            return (ET.parse(str(folder / 'addon.xml')).getroot().get('version') or '').split(':')[-1]
        except (OSError, ET.ParseError):
            return ''

    def installed(self, ident):
        """The version that runs, ours or the app's."""
        return next((v for e in self.placed() for i, v in e['versions'].items() if i == ident and self.version(self.home / i) == v), '') or self.shipped(ident)

    def placed(self):
        """The entries of what lies in Kodi's folder now: one that is only ready is not there yet, the one before it may be."""
        return [e for e in (e if e['stage'] != 'ready' else e.get('was') for e in self.state['sets'].values()) if e]

    # 1. look, fetch, try on a copy
    def due(self):
        return not 0 <= self.clock() - self.state['looked'] < EVERY

    def look(self, stop=lambda: False):
        """-> the names of what is ready now. One maker that does not answer never keeps the others waiting."""
        ready, missed = [], False
        for feed in FEEDS:
            if stop():
                return ready
            first = feed['ids'][0]
            entry = self.state['sets'].get(first)
            if entry and entry['stage'] == 'trial' or not self.shipped(first):
                continue                                               # one at a time: a version on trial is judged first
            try:
                offered = newest(feed, self.fetch)
            except Exception as error:      # noqa: BLE001
                missed = True
                self.log('add-on updates: the list of %s did not come (%s)' % (feed['name'], type(error).__name__))
                continue
            wanted = {i: v for i, v in offered.items() if self.shipped(i) and number(v) > number(self.installed(i))}
            if not wanted or first not in wanted and not entry:
                continue
            if entry and entry['stage'] == 'ready' and all(entry['versions'].get(i) == v for i, v in wanted.items()):
                continue
            key = ' '.join('%s-%s' % pair for pair in sorted(wanted.items()))
            mine = self.fixes(feed['ids'])
            if self.state['bad'].get(first) == [key, mine]:
                continue
            try:
                self.prepare(feed, wanted, stop)
            except (fixpack.Unfit, ValueError, zipfile.BadZipFile, ET.ParseError, KeyError) as error:
                self.state['bad'][first] = [key, mine]
                self.log('add-on updates: %s %s is not taken, %s stays: %s' % (feed['name'], wanted.get(first) or '', self.installed(first), error))
            except Exception as error:      # noqa: BLE001      # the network or the disk: another time
                missed = True
                self.log('add-on updates: %s could not be fetched (%s)' % (feed['name'], type(error).__name__))
            else:
                if first in self.state['sets'] and self.state['sets'][first]['stage'] == 'ready':
                    ready.append(feed['name'])
        self.state['looked'] = self.clock() - (EVERY - AGAIN if missed else 0)
        self.save()
        return ready

    def fixes(self, ids):
        packs = {i: self.pack(i) for i in ids}
        return {i: fixpack.digest(p) for i, p in packs.items() if p}

    def prepare(self, feed, wanted, stop=lambda: False):
        first, done = feed['ids'][0], {}
        for ident, version in wanted.items():
            pack = self.pack(ident)
            if pack is None:
                raise ValueError('no list of our changes for ' + ident)
            files = unzip(self.fetch(feed['zip'].format(id=ident, version=version)), ident, version)
            if stop():
                return
            done[ident] = fixpack.fit(pack, files)
        for ident, files in done.items():
            for need, least in needs(files).items():
                has = wanted.get(need) or (self.installed(need) if need in feed['ids'] else '') or self.have(need)
                if need.startswith(('xbmc.', 'kodi.')):
                    continue
                if not has or number(has) < number(least):
                    raise ValueError('it needs %s %s' % (need, least))
        if shutil.disk_usage(str(self.home)).free < FREE:
            raise OSError('the disk is nearly full')
        shelf = self.folder / 'ready'
        for ident, files in done.items():
            target, part = shelf / ident, shelf / (ident + '.part')
            shutil.rmtree(str(part), ignore_errors=True)
            if any(p.startswith(PLAYERS + '/') for p in files):
                files = dict(files, **{NAMES: '\n'.join(sorted(p for p in files if p.startswith(PLAYERS + '/'))).encode('utf-8')})
            for path, data in files.items():
                place = part / path
                place.parent.mkdir(parents=True, exist_ok=True)
                place.write_bytes(data)
            shutil.rmtree(str(target), ignore_errors=True)
            os.rename(str(part), str(target))
        old = self.state['sets'].get(first)
        was = old if old and old['stage'] == 'good' else (old or {}).get('was')
        versions = dict((was or {}).get('versions') or {}, **wanted)   # one that was updated earlier and has nothing new now stays where it is
        self.state['sets'][first] = {'stage': 'ready', 'name': feed['name'], 'versions': versions, 'fresh': sorted(wanted), 'fixes': self.fixes(versions), 'from': self.installed(first), 'was': was}
        self.state['bad'].pop(first, None)
        self.save()
        self.log('add-on updates: %s %s is ready and comes in when Kodi closes' % (feed['name'], wanted.get(first) or ''))

    # 2. when Kodi closes
    def put_in(self):
        """Renames only, on one disk: a moment. All add-ons of a set or none."""
        done = []
        for first, entry in list(self.state['sets'].items()):
            if entry['stage'] != 'ready':
                continue
            moved = []
            try:
                if any(self.version(self.folder / 'ready' / i) != entry['versions'][i] for i in entry['fresh']):
                    raise OSError('not complete')
                self.home.mkdir(parents=True, exist_ok=True)
                for ident in entry['fresh']:
                    place, aside, own = self.home / ident, self.folder / 'before' / ident, self.persons(ident)
                    shutil.rmtree(str(aside), ignore_errors=True)
                    if place.exists():
                        aside.parent.mkdir(parents=True, exist_ok=True)
                        os.rename(str(place), str(aside))
                    moved.append(ident)
                    os.rename(str(self.folder / 'ready' / ident), str(place))
                    self.give(ident, own)
            except OSError as error:
                for ident in moved:                                    # as it was
                    self.take_out(ident)
                    self.bring_back(ident)
                self.before(first)
                self.state['looked'] = 0.0
                self.save()
                self.log('add-on updates: %s could not be put in (%s); nothing changed' % (entry['name'], error))
                continue
            entry['stage'], entry['failed'], entry['starts'] = 'trial', 0, 0
            done.append(entry['name'])
        if done:
            self.save()
            self.log('add-on updates: put in, on trial at the next start: ' + ', '.join(done))
        return done

    def persons(self, ident):
        """{path: bytes} of the player files in there that did not come with the add-on."""
        place = self.home / ident
        try:
            came = set((place / NAMES).read_text(encoding='utf-8').split('\n'))
        except OSError:
            came = set()
        return {p.relative_to(place).as_posix(): p.read_bytes() for p in (place / PLAYERS).glob('*') if p.is_file() and p.relative_to(place).as_posix() not in came} \
            if (place / PLAYERS).is_dir() else {}

    def give(self, ident, files):
        for path, data in files.items():
            target = self.home / ident / path
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)

    def take_out(self, ident):
        """The person's own files stay where they were."""
        place, own = self.home / ident, self.persons(ident)
        if place.exists():
            old = self.folder / 'old' / ('%s-%d' % (ident, int(self.clock() * 1000)))
            old.parent.mkdir(parents=True, exist_ok=True)
            os.rename(str(place), str(old))                            # in one step, so Kodi never sees half an add-on
            self.give(ident, own)
            shutil.rmtree(str(old), ignore_errors=True)                # only our own program files; settings and sign-ins live elsewhere

    def before(self, first):
        """The entry before this one counts again, or none."""
        was = self.state['sets'].pop(first).get('was')
        if was:
            self.state['sets'][first] = was

    def bring_back(self, ident):
        """What lay there before: the version before, or the copy the app itself keeps there (POV: bootstrap.install_payload)."""
        aside, payload = self.folder / 'before' / ident, self.app / 'service.kodi.ios.bootstrap/payload' / ident
        if (self.home / ident / 'addon.xml').exists():
            return
        if aside.exists() or (payload / 'addon.xml').is_file():
            own = self.persons(ident)
            shutil.rmtree(str(self.home / ident), ignore_errors=True)  # only those files, given back below
        else:
            return
        if aside.exists():
            os.rename(str(aside), str(self.home / ident))
        elif (payload / 'addon.xml').is_file():
            shutil.copytree(str(payload), str(self.home / ident))
        self.give(ident, own)

    # 3. at the start
    def ours(self):
        """The add-ons in Kodi's folder that we put there: kept_addons.put_back leaves them."""
        return [i for e in self.placed() for i, v in e['versions'].items() if self.version(self.home / i) == v]

    def versions(self):
        """{id: version} of ours that runs, '' where the app's own does: the add-on pages show these without the mark."""
        ours = self.ours()
        return {i: self.version(self.home / i) if i in ours else '' for i in IDS}

    def stale(self, entry):
        return entry.get('out') or any(number(self.shipped(i)) >= number(v) for i, v in entry['versions'].items()) or entry['fixes'] != self.fixes(entry['versions'])

    def settle(self):
        """First thing at a start: what an app update has overtaken goes, and a version on trial has had a start. -> the ids taken out."""
        out, changed = [], False
        for first in list(self.state['sets']):
            entry = self.state['sets'][first]
            here = entry if entry['stage'] != 'ready' else entry.get('was')
            whole = not here or all(self.version(self.home / i) == v for i, v in here['versions'].items())
            if not self.stale(entry) and whole:
                if entry['stage'] == 'trial':
                    entry['starts'] = entry.get('starts', 0) + 1
                    changed = True
                continue
            changed = True
            for ident, version in (here or {}).get('versions', {}).items():
                if self.version(self.home / ident) != version:
                    continue                                           # somebody else's by now: kept_addons.put_back sees to it
                try:
                    self.take_out(ident)
                    out.append(ident)
                except OSError as error:
                    self.log('add-on updates: %s could not be taken out (%s)' % (ident, type(error).__name__))
            for ident in entry['versions']:
                for place in ('ready', 'before'):
                    shutil.rmtree(str(self.folder / place / ident), ignore_errors=True)
                if ident in out:
                    self.bring_back(ident)
            del self.state['sets'][first]
            self.state['looked'] = 0.0
            self.log('add-on updates: %s comes from the app again' % entry['name'])
        if changed:
            self.save()
        return out

    def trials(self):
        return [first for first, e in self.state['sets'].items() if e['stage'] == 'trial' and e.get('starts') and not e.get('out')]      # Kodi has read its add-ons since it was put in

    def verdict(self, first, works, why=''):
        """works: True (it stays), False (once more, then it goes). -> 'good', 'back' or ''."""
        entry = self.state['sets'].get(first)
        if not entry or entry['stage'] != 'trial' or entry.get('out'):
            return ''
        if works:
            entry['stage'] = 'good'
            entry['was'] = None
            for ident in entry['fresh']:
                shutil.rmtree(str(self.folder / 'before' / ident), ignore_errors=True)
            self.save()
            self.log('add-on updates: %s %s works and stays' % (entry['name'], entry['versions'].get(first, '')))
            return 'good'
        entry['failed'] = entry.get('failed', 0) + 1
        if entry['failed'] < TRIES:
            self.save()
            return ''
        key = ' '.join('%s-%s' % (i, entry['versions'][i]) for i in entry['fresh'])
        self.state['bad'][first] = [key, self.fixes(next(f['ids'] for f in FEEDS if f['ids'][0] == first))]
        try:
            for ident in entry['fresh']:
                self.take_out(ident)
                self.bring_back(ident)
            self.before(first)
        except OSError:                                                # in use: the next start takes it out before anything opens it (settle)
            entry['stage'], entry['out'] = 'trial', True
        self.save()
        self.log('add-on updates: %s %s did not work (%s); back to %s' % (entry['name'], entry['versions'].get(first, ''), why, entry['from']))
        return 'back'


# The part that needs Kodi: the service's thread.
def _rpc(xbmc, method, params):
    import addons_data
    return addons_data.rpc(xbmc, method, params)


def never(xbmc):
    """The person told Kodi never to look for updates."""
    return _rpc(xbmc, 'Settings.GetSettingValue', {'setting': 'general.addonupdates'}).get('value') == 2


def helper_answers(xbmc, updates):
    """True, False, or None when that cannot be told (no internet)."""
    if _rpc(xbmc, 'Files.GetDirectory', {'directory': HELPER_ASK, 'media': 'files'}).get('files'):
        return True
    try:
        updates.fetch('https://api.themoviedb.org/3/configuration', 1 << 20)
    except urllib.error.HTTPError:
        pass                                                           # it answers (it wants a key), so the internet is there
    except Exception:      # noqa: BLE001
        return None
    return False


def judge(xbmc, updates, unfinished, tell):
    """One look at everything on trial."""
    import addon_trial
    rows = addon_trial.verdicts(addon_trial.take(str(updates.folder)), unfinished)
    for first in updates.trials():
        entry = updates.state['sets'][first]
        details = _rpc(xbmc, 'Addons.GetAddonDetails', {'addonid': first, 'properties': ['version', 'enabled', 'broken']}).get('addon') or {}
        why, works = '', rows.get(first)
        if details.get('version', '').split(':')[-1] != entry['versions'].get(first, details.get('version', '').split(':')[-1]) or not details.get('version') or details.get('broken'):
            works, why = False, 'Kodi did not take it'
        elif first == HELPER:
            works, why = helper_answers(xbmc, updates), 'no list came'
        if works is None:
            continue
        result = updates.verdict(first, works, why or 'its searches ended in an error')
        if result:
            tell(result, entry)
        if result == 'back':
            xbmc.executebuiltin('UpdateLocalAddons')


def show(home, updates):
    for ident, version in updates.versions().items():
        if home.getProperty(SHOWN + ident) != version:
            home.setProperty(SHOWN + ident, version)


def run(xbmc, xbmcgui, monitor, updates, profile):
    from shared import module, t
    import give_way

    def tell(result, entry):
        notices = module('notices')
        version = next((v for i, v in entry['versions'].items() if i in [f['ids'][0] for f in FEEDS]), '')
        show(xbmcgui.Window(10000), updates)
        if notices and result == 'good':
            notices.add(profile, 'update', t('%s was updated') % entry['name'], version)
        elif notices:
            notices.add(profile, 'info', t('%s %s did not work') % (entry['name'], version), t('The last working version is back: %s') % entry['from'])
    unfinished, began = {}, time.monotonic()
    gentle = give_way.Scroll(monitor)
    while not monitor.waitForAbort(60):
        try:
            if xbmc.Player().isPlaying():
                continue
            if updates.trials():
                judge(xbmc, updates, unfinished, tell)
            if time.monotonic() - began > FIRST and updates.due() and not never(xbmc):
                updates.look(stop=lambda: monitor.abortRequested() or gentle.waitForAbort(.01) or xbmc.Player().isPlaying())
        except Exception as error:      # noqa: BLE001
            xbmc.log('add-on updates: %s %s' % (type(error).__name__, str(error)[:120]), xbmc.LOGWARNING)

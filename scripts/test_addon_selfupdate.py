"""Built-in add-ons update themselves, and the last working version comes back (addon_selfupdate.py, addon_trial.py). A stand-in maker; no Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import io
import json
import shutil
import sys
import tempfile
import unittest
from unittest import mock
import zipfile
from pathlib import Path

import windows_fixpacks

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import addon_trial  # noqa: E402

pack = windows_fixpacks.module('addon_fixpack')
update = windows_fixpacks.module('addon_selfupdate')
POV, OTAKU, MENU = 'plugin.video.pov', 'plugin.video.otaku', 'context.otaku'
CODE = 'one = 1\ntwo = 2\nthree = 3\n%s\n'


def files(ident, version, extra='', needs='', ours=False):
    code = CODE % extra
    return {'addon.xml': ('<addon id="%s" version="%s%s"><requires>%s</requires></addon>' % (ident, '1:' if ours else '', version, needs)).encode(),
            'main.py': (code.replace('two = 2', 'two = 22') if ours else code).encode()}


def put(folder, content):
    for name, data in content.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)


class Maker:
    """The makers' servers."""
    def __init__(self):
        self.offers, self.asked, self.down = {}, [], False

    def __call__(self, url, limit=0):
        self.asked.append(url)
        if self.down:
            raise OSError('no network')
        if url.endswith('addons.xml'):
            return ('<addons>%s</addons>' % ''.join('<addon id="%s" version="%s"/>' % (i, c[0]) for i, c in self.offers.items())).encode()
        if 'api.github.com' in url:
            return b'{"tag_name": "v0.0.1"}'
        ident = url.rsplit('/', 1)[1].rsplit('-', 1)[0]
        out = io.BytesIO()
        with zipfile.ZipFile(out, 'w') as z:
            for name, data in self.offers[ident][1].items():
                z.writestr(ident + '/' + name, data)
        return out.getvalue()


FIXTURE_FEEDS = ({'name': 'POV', 'ids': ('plugin.video.pov',), 'list': 'https://raw.githubusercontent.com/kodifitzwell/repo/master/packages/addons.xml', 'zip': 'https://raw.githubusercontent.com/kodifitzwell/repo/master/{id}/{id}-{version}.zip'}, {'name': 'Otaku', 'ids': ('plugin.video.otaku', 'context.otaku'), 'list': 'https://raw.githubusercontent.com/Goldenfreddy0703/repository.otaku/master/repo/zips/addons.xml', 'zip': 'https://raw.githubusercontent.com/Goldenfreddy0703/repository.otaku/master/repo/zips/{id}/{id}-{version}.zip'}, {'name': 'Prism', 'ids': ('plugin.video.prism', 'context.prism'), 'list': 'https://raw.githubusercontent.com/Goldenfreddy0703/repository.prism/main/repo/zips/addons.xml', 'zip': 'https://raw.githubusercontent.com/Goldenfreddy0703/repository.prism/main/repo/zips/{id}/{id}-{version}.zip'}, {'name': 'TMDb Helper', 'ids': ('plugin.video.themoviedb.helper', 'script.module.jurialmunkey', 'script.module.tmdbhelper.sync.trakt'), 'list': 'https://raw.githubusercontent.com/jurialmunkey/repository.jurialmunkey/master/repo/zips/addons.xml', 'zip': 'https://raw.githubusercontent.com/jurialmunkey/repository.jurialmunkey/master/repo/zips/{id}/{id}-{version}.zip'}, {'name': 'Elementum Burst', 'ids': ('script.elementum.burst',), 'release': 'https://api.github.com/repos/elgatito/script.elementum.burst/releases/latest', 'zip': 'https://github.com/elgatito/script.elementum.burst/releases/download/v{version}/{id}-{version}.zip'})

class Case(unittest.TestCase):
    def setUp(self):
        # Generic update/rollback tests use historical stand-in maker feeds.
        patch = mock.patch.object(update, 'FEEDS', FIXTURE_FEEDS)
        patch.start()
        self.addCleanup(patch.stop)
        patch = mock.patch.object(update, 'IDS', tuple(i for feed in FIXTURE_FEEDS for i in feed['ids']))
        patch.start()
        self.addCleanup(patch.stop)
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.home, self.lines, self.maker, self.now = self.root / 'portable_data', [], Maker(), 1e9
        (self.home / 'addons').mkdir(parents=True)
        self.packs = self.root / 'packs'
        self.packs.mkdir()
        self.app({POV: '1.0', OTAKU: '1.0', MENU: '1.0'})

    def app(self, versions):
        for ident, version in versions.items():
            shutil.rmtree(self.root / 'addons' / ident, ignore_errors=True)
            put(self.root / 'addons' / ident, files(ident, version, ours=True))
            (self.packs / (ident + '.json')).write_text(json.dumps(pack.make(files(ident, version), files(ident, version, ours=True))))

    def start(self):
        """A start of Kodi: a new service that knows only what is on the disk."""
        self.u = update.Updates(self.root, self.home, self.home / 'data', self.lines.append, lambda i: '3.0' if i == 'lib.there' else '', self.maker, lambda: self.now, self.packs)
        return self.u.settle()

    def offer(self, ident, version, *a, **k):
        self.maker.offers[ident] = (version, files(ident, version, *a, **k))

    def runs(self, ident):
        """What Kodi takes: the higher number, its own folder or the app's."""
        found = []
        for place in (self.root / 'addons', self.home / 'addons'):
            if (place / ident / 'addon.xml').is_file():
                raw = update.ET.parse(str(place / ident / 'addon.xml')).getroot().get('version')
                found.append(((raw.startswith('1:'), update.number(raw)), raw, (place / ident / 'main.py').read_text()))
        return max(found)[1:]

    def through(self, ident=POV, version='1.1', *a):
        """Found, fetched, Kodi closed, Kodi started."""
        self.offer(ident, version, *a)
        self.start()
        self.assertTrue(self.u.look())
        self.u.put_in()
        self.start()


class Steps(Case):
    def test_the_whole_way_and_it_works(self):
        self.offer(POV, '1.1', 'four = 4')
        self.start()
        self.assertEqual(self.u.look(), ['POV'])
        self.assertEqual(self.runs(POV)[0], '1:1.0')                    # nothing changes while Kodi runs
        self.assertEqual(self.u.put_in(), ['POV'])
        self.assertEqual(self.u.trials(), [])                           # Kodi has not started with it yet
        self.start()
        self.assertEqual((self.u.trials(), self.u.ours()), ([POV], [POV]))
        version, code = self.runs(POV)
        self.assertEqual(version, '1:1.1')
        self.assertIn('two = 22', code)
        self.assertIn('four = 4', code)
        self.assertEqual(self.u.verdict(POV, True), 'good')
        self.assertEqual(self.start(), [])
        self.assertEqual((self.runs(POV)[0], self.u.trials(), self.u.versions()[POV]), ('1:1.1', [], '1.1'))
        self.assertEqual(self.u.look(), [])

    def test_it_does_not_work_and_the_last_one_is_back(self):
        self.through()
        self.assertEqual(self.u.verdict(POV, False), '')                # once may be bad luck
        self.assertEqual(self.u.verdict(POV, False, 'x'), 'back')
        self.assertEqual(self.runs(POV)[0], '1:1.0')
        self.start()
        self.assertEqual(self.u.look(), [])                             # the same one is not tried again
        self.offer(POV, '1.2')
        self.assertEqual(self.u.look(), ['POV'])                        # the next one is

    def test_back_goes_to_the_update_that_worked_before_it(self):
        self.through()
        self.u.verdict(POV, True)
        self.through(version='1.2')
        self.u.verdict(POV, False), self.u.verdict(POV, False)
        self.assertEqual((self.runs(POV)[0], self.u.ours()), ('1:1.1', [POV]))
        self.assertEqual(self.start(), [])
        self.assertEqual(self.runs(POV)[0], '1:1.1')

    def test_our_changes_do_not_fit(self):
        self.maker.offers[POV] = ('1.1', {**files(POV, '1.1'), 'main.py': b'two = 5\n'})
        self.start()
        self.assertEqual(self.u.look(), [])
        fetched = len(self.maker.asked)
        self.assertFalse((self.home / 'addons' / POV).exists())
        self.u.look()
        self.assertFalse(any(u.endswith('.zip') for u in self.maker.asked[fetched:]))      # not fetched again

    def test_what_it_needs_must_be_there(self):
        for need, there in (('<import addon="lib.there" version="2.0"/>', True), ('<import addon="lib.there" version="4.0"/>', False), ('<import addon="lib.none"/>', False),
                            ('<import addon="lib.none" optional="true"/>', True)):
            self.setUp()
            self.offer(POV, '1.1', needs=need)
            self.start()
            self.assertEqual(bool(self.u.look()), there, need)

    def test_two_that_belong_together(self):
        self.offer(OTAKU, '2.0'), self.offer(MENU, '2.0')
        self.start()
        self.u.look(), self.u.put_in(), self.start()
        self.assertEqual({self.runs(i)[0] for i in (OTAKU, MENU)}, {'1:2.0'})
        self.u.verdict(OTAKU, True)
        self.through(OTAKU, '2.1')                                      # only one of them is new now
        self.assertEqual((self.runs(OTAKU)[0], self.runs(MENU)[0]), ('1:2.1', '1:2.0'))
        self.u.verdict(OTAKU, False), self.u.verdict(OTAKU, False)
        self.assertEqual((self.runs(OTAKU)[0], self.runs(MENU)[0], sorted(self.u.ours())), ('1:2.0', '1:2.0', [MENU, OTAKU]))

    def test_half_a_set_never_goes_in(self):
        self.offer(OTAKU, '2.0'), self.offer(MENU, '2.0')
        self.start()
        self.u.look()
        shutil.rmtree(self.u.folder / 'ready' / MENU)
        self.assertEqual(self.u.put_in(), [])
        self.start()
        self.assertEqual({self.runs(i)[0] for i in (OTAKU, MENU)}, {'1:1.0'})
        self.assertEqual(self.u.look(), ['Otaku'])


class AppUpdates(Case):
    def test_the_app_brings_the_same_or_newer(self):
        self.through()
        self.u.verdict(POV, True)
        self.app({POV: '1.1'})
        self.assertEqual(self.start(), [POV])
        self.assertEqual((self.runs(POV)[0], self.u.ours()), ('1:1.1', []))
        self.assertFalse((self.home / 'addons' / POV).exists())

    def test_the_app_changes_our_fixes(self):
        self.through()
        put(self.packs, {POV + '.json': json.dumps(pack.make(files(POV, '1.0'), {**files(POV, '1.0', ours=True), 'more.py': b'x = 1\n'})).encode()})
        self.assertEqual(self.start(), [POV])
        self.assertEqual(self.u.look(), ['POV'])                        # and it is made again, with the new ones

    def test_the_apps_own_copy_in_kodis_folder_returns(self):
        """POV lies there from the first start (bootstrap.install_payload)."""
        payload = self.root / 'addons/service.kodi.ios.bootstrap/payload' / POV
        for place in (payload, self.home / 'addons' / POV):
            put(place, files(POV, '1.0'))
        self.through()
        self.assertEqual(self.runs(POV)[0], '1:1.1')
        self.u.verdict(POV, True)
        self.app({POV: '3.0'})
        self.start()
        self.assertEqual(update.Updates.version(self.home / 'addons' / POV), '1.0')
        self.assertEqual(self.runs(POV)[0], '1:3.0')

    def test_an_online_copy_over_ours_is_not_ours(self):
        self.through()
        put(self.home / 'addons' / POV, files(POV, '9.0'))
        self.start()
        self.assertEqual(self.u.ours(), [])                             # kept_addons.put_back moves it away
        self.assertTrue((self.home / 'addons' / POV).exists())


class Players(Case):
    """A person's own player files lie in the Helper's folder, which without an update is no add-on at all (players_dir.py)."""
    def player(self, name='mine.json'):
        path = self.home / 'addons' / POV / update.PLAYERS / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(name.encode())
        return path

    def there(self):
        return sorted(p.name for p in (self.home / 'addons' / POV / update.PLAYERS).glob('*'))

    def new(self, version='1.1'):
        self.maker.offers[POV] = (version, {**files(POV, version), 'resources/players/theirs.json': b'{}'})
        self.start(), self.u.look(), self.u.put_in(), self.start()

    def test_they_stay_through_all_of_it(self):
        self.player()
        self.new()
        self.assertEqual(self.there(), ['mine.json', 'theirs.json'])
        self.u.verdict(POV, True)
        self.player('later.json')
        self.new('1.2')
        self.assertEqual(self.there(), ['later.json', 'mine.json', 'theirs.json'])
        self.u.verdict(POV, False), self.u.verdict(POV, False)
        self.assertEqual((self.runs(POV)[0], self.there()), ('1:1.1', ['later.json', 'mine.json', 'theirs.json']))
        self.app({POV: '2.0'})
        self.start()
        self.assertEqual((self.runs(POV)[0], self.there()), ('1:2.0', ['later.json', 'mine.json']))

    def test_a_first_update_that_fails(self):
        self.player()
        self.new()
        self.u.verdict(POV, False), self.u.verdict(POV, False)
        self.assertEqual((self.runs(POV)[0], self.there()), ('1:1.0', ['mine.json']))


class Looking(Case):
    def test_once_a_day_and_sooner_after_a_failure(self):
        self.start()
        self.assertTrue(self.u.due())
        self.u.look()
        self.assertFalse(self.u.due())
        self.now += update.EVERY + 1
        self.assertTrue(self.u.due())
        self.maker.down = True
        self.u.look()
        self.assertFalse(self.u.due())
        self.now += update.AGAIN + 1
        self.assertTrue(self.u.due())
        self.now = 5                                                    # a clock that was set back
        self.assertTrue(self.u.due())

    def test_never_a_test_version(self):
        for version, fine in (('1.2.3', True), ('0.2.3+matrix.1', True), ('1.0~beta1', False), ('2.0-alpha', False), ('1.0b', False), ('', False)):
            self.assertEqual(update.released(version), fine, version)
        self.assertGreater(update.number('1:5.2.10'), update.number('5.2.9'))

    def test_a_zip_that_is_not_this_add_on(self):
        def zipped(entries):
            out = io.BytesIO()
            with zipfile.ZipFile(out, 'w') as z:
                for name, data in entries.items():
                    z.writestr(name, data)
            return out.getvalue()
        good = files(POV, '1.1')['addon.xml']
        self.assertIn('addon.xml', update.unzip(zipped({POV + '/addon.xml': good}), POV, '1.1'))
        for entries in ({POV + '/addon.xml': good, '../x.py': ''}, {POV + '/addon.xml': good, 'other/x.py': ''}, {POV + '/addon.xml': good, POV + '/../../x': ''}, {POV + '/x.py': ''}):
            with self.assertRaises(ValueError):
                update.unzip(zipped(entries), POV, '1.1')
        with self.assertRaises(ValueError):
            update.unzip(zipped({POV + '/addon.xml': good}), POV, '1.2')
        with self.assertRaises(ValueError):
            update.get('http://example.test/a')

    def test_a_broken_state_file_is_no_state(self):
        put(self.home / 'data' / update.FOLDER, {'state.json': b'{"sets": 5'})
        self.start()
        self.assertEqual(self.u.state['sets'], {})

    def test_what_never_updates_itself(self):
        """Elementum could take our changes and still miss the privacy lock; Drive holds the sign-in."""
        self.assertFalse({'plugin.video.elementum', 'plugin.googledrive', 'script.module.clouddrive.common', 'skin.arctic.fuse.3'} & set(update.IDS))


class Trial(Case):
    def test_only_what_is_on_trial_writes(self):
        self.start()
        folder = str(self.u.folder)
        addon_trial.saw(POV, 'works', folder)
        self.assertEqual(addon_trial.take(folder), [])
        self.through()
        addon_trial.saw(POV, 'works', folder), addon_trial.error(POV, OSError(), folder), addon_trial.error(POV, ImportError(), folder)
        self.assertEqual(addon_trial.take(folder), [(POV, 'works'), (POV, 'broken')])
        self.assertEqual(addon_trial.take(folder), [])

    def test_what_the_lines_say(self):
        left = {}
        self.assertEqual(addon_trial.verdicts([('a', 'broken'), ('a', 'works'), ('b', 'broken'), ('c', 'began')], left), {'a': True, 'b': False})
        self.assertEqual(addon_trial.verdicts([('c', 'began')], left), {})
        self.assertEqual(addon_trial.verdicts([('c', 'began')], left), {'c': False})      # Burst never got through

    def test_the_helper_answers_or_there_is_no_internet(self):
        self.start()
        class Kodi:
            files = []
            def executeJSONRPC(self, raw):
                return json.dumps({'result': {'files': self.files}})
        self.maker.down = True
        self.assertIsNone(update.helper_answers(Kodi(), self.u))
        self.maker.down = False
        self.u.fetch = lambda *a: b'{}'
        self.assertIs(update.helper_answers(Kodi(), self.u), False)
        Kodi.files = [{}]
        self.assertIs(update.helper_answers(Kodi(), self.u), True)

    def test_judge_with_kodi(self):
        self.through()
        told, ran = [], []
        class Kodi:
            version = '1:1.1'
            def executeJSONRPC(self, raw):
                return json.dumps({'result': {'addon': {'version': self.version, 'enabled': True}}})
            def executebuiltin(self, what):
                ran.append(what)
        tell = lambda result, entry: told.append((result, entry['name']))
        update.judge(Kodi(), self.u, {}, tell)
        self.assertEqual(told, [])                                      # nobody searched yet
        Kodi.version = '1:1.0'                                          # Kodi did not take it
        update.judge(Kodi(), self.u, {}, tell), update.judge(Kodi(), self.u, {}, tell)
        self.assertEqual((told, ran, self.runs(POV)[0]), ([('back', 'POV')], ['UpdateLocalAddons'], '1:1.0'))


if __name__ == '__main__':
    unittest.main()

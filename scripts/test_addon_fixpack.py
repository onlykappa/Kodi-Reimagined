"""Our changes to an add-on, put into a newer version of it by itself (addon_fixpack.py, scripts/windows_fixpacks.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

import addon_fixes
import provider_addons
import windows_fixpacks
import windows_kept

pack = windows_fixpacks.module('addon_fixpack')
update = windows_fixpacks.module('addon_selfupdate')
REAL = os.environ.get('PROVIDER_FIXTURES')
XML = '<addon id="a" version="%s" name="A"><requires><import addon="xbmc.python" version="3.0.0"/>%s</requires><extension point="xbmc.python.pluginsource" library="m.py"/>%s</addon>'
SERVICE = '<extension point="xbmc.service" library="s.py"/>'
MENU = '<extension point="kodi.context.item"><menu id="kodi.core.main"><item library="c.py"><label>1</label><visible>%s</visible></item></menu></extension>'
CODE = 'import x\n\n\ndef helper():\n    return 1\n\n\ndef go():\n    a = 1\n    b = 2\n    return a + b\n\n\ndef end():\n    return 3\n'


def addon(version='1.0.0', code=CODE, needs='', more='', **files):
    out = {'addon.xml': (XML % (version, needs, more)).encode(), 'm.py': code.encode()}
    out.update({name.replace('__', '.'): data for name, data in files.items()})
    return out


class Made(unittest.TestCase):
    def setUp(self):
        self.ours = addon('1:1.0.0', CODE.replace('    b = 2\n', '    b = helper() + 5\n'), new__py=b'added = 1\n')
        self.pack = pack.make(addon(gone__py=b'x = 1\n'), self.ours)

    def fit(self, *a, **k):
        return pack.fit(self.pack, addon(*a, **k))

    def test_moves_with_the_code_around_it(self):
        out = self.fit('1.1.0', '# news\n' * 7 + CODE.replace('return 3', 'return 4'), gone__py=b'x = 2\n')
        self.assertIn('    b = helper() + 5\n    return a + b', out['m.py'].decode())
        self.assertIn('return 4', out['m.py'].decode())
        self.assertEqual((out['new.py'], 'gone.py' in out), (b'added = 1\n', False))
        self.assertIn(b'version="1:1.1.0"', out['addon.xml'])

    def test_a_neighbour_may_change_but_not_the_place(self):
        self.assertIn(b'b = helper() + 5', self.fit('1.1.0', CODE.replace('def go():', 'def go(n=0):'))['m.py'])
        for code in (CODE.replace('    b = 2\n', '    b = 3\n'), CODE + CODE.replace('helper', 'other')):
            with self.assertRaisesRegex(pack.Unfit, 'not there once'):
                self.fit('1.1.0', code)

    def test_a_function_our_line_calls_must_still_be_there(self):
        """Elementum 0.1.123: every place was there, the function our line called was not."""
        with self.assertRaisesRegex(pack.Unfit, 'no longer has helper'):
            self.fit('1.1.0', CODE.replace('def helper', 'def assist'))

    def test_what_never_comes_in(self):
        for extra, why in (({'tool__exe': b''}, 'program'), ({'new__py': b''}, 'theirs now'), ({'bad__py': b'print "x"\n'}, 'does not compile'), ({'more': SERVICE}, 'service of its own')):
            with self.assertRaisesRegex(pack.Unfit, why):
                self.fit('1.1.0', **extra)
        with self.assertRaisesRegex(pack.Unfit, 'gone'):
            pack.fit(self.pack, {k: v for k, v in addon('1.1.0').items() if k != 'm.py'})

    def test_services_stay_off_and_menus_hidden(self):
        made = pack.make(addon(more=SERVICE + MENU % 'true', needs='<import addon="old.thing"/>'), addon('1:1.0.0', more=MENU % 'false'))
        out = pack.fit(made, addon('2.0.0', more=SERVICE + MENU % 'Player.HasVideo', needs='<import addon="old.thing"/>'))['addon.xml'].decode()
        self.assertNotIn('xbmc.service', out)
        self.assertNotIn('old.thing', out)
        self.assertIn('<visible>false</visible>', out)

    def test_every_place_that_reads_its_own_version(self):
        """A new version may read it in a new place: that one gets the same treatment."""
        out = self.fit('1.1.0', CODE + "\n\nv = ADDON.getAddonInfo('version')\n")['m.py'].decode()
        self.assertIn("getAddonInfo('version').split(':')[-1]", out)
        self.assertEqual(pack.READS.pattern, windows_kept.READS.pattern)

    def test_a_changed_picture_cannot_be_written_down(self):
        with self.assertRaises(pack.Unfit):
            pack.make(addon(p__png=b'\x89\x00a'), addon('1:1.0.0', p__png=b'\x89\x00b'))


@unittest.skipUnless(REAL, 'the makers\' files are not here (PROVIDER_FIXTURES)')
class Real(unittest.TestCase):
    """The makers' own files."""
    def built(self, archives):
        """{id: (theirs, ours)} the way the build does it."""
        with tempfile.TemporaryDirectory() as t:
            root, theirs = Path(t), {}
            for ident, path in archives.items():
                with zipfile.ZipFile(path) as z:
                    version = update.ET.fromstring(z.read(ident + '/addon.xml')).get('version')
                theirs[ident] = update.unzip(Path(path).read_bytes(), ident, version)
                for name, data in theirs[ident].items():
                    if not name.endswith(addon_fixes.TEXT):
                        continue                                       # no fix touches a picture; hundreds of files less to write
                    (root / ident / name).parent.mkdir(parents=True, exist_ok=True)
                    (root / ident / name).write_bytes(data)
            for fix, wants, _ in addon_fixes.FIXES:
                if set(wants) <= set(archives):
                    fix(root)
            windows_kept.keep(root, list(archives))
            return {i: (theirs[i], {**{p: d for p, d in theirs[i].items() if not p.endswith(addon_fixes.TEXT)}, **windows_fixpacks.ours(root / i)}) for i in archives}

    def test_the_ones_with_fixes(self):
        """Our own files come back from the version they were made for; and from a next version that moved everything down, with nothing else changed."""
        zips = {i: Path(REAL) / (i + '.zip') for i in ('script.elementum.burst', 'script.module.jurialmunkey', 'plugin.video.themoviedb.helper')}
        if not zips['script.elementum.burst'].is_file():
            self.skipTest('the phones fetch no Burst')
        for ident, (theirs, ours) in self.built(zips).items():
            with self.subTest(ident):
                made = pack.make(theirs, ours)
                self.assertTrue(made['files'])
                self.assertTrue(windows_fixpacks.same(pack.fit(made, theirs), ours))
                moved = {p: b'# next version\n\n' + d if p.endswith('.py') and not d.startswith((b'\xef', b'#')) and b'from __future__' not in d else d for p, d in theirs.items()}
                want = {p: b'# next version\n\n' + d if moved.get(p, b'') != theirs.get(p, b'') else d for p, d in ours.items()}
                self.assertTrue(windows_fixpacks.same(pack.fit(made, moved), want))

    def test_the_source_add_ons(self):
        """Only their addon.xml is changed (provider_addons.patched_manifest)."""
        specs = {s['id']: s for s in json.loads(provider_addons.LOCK.read_text())['packages']}
        for ident in [i for i in update.IDS if i in specs and (Path(REAL) / (i + '.zip')).is_file()]:
            with self.subTest(ident):
                theirs = update.unzip((Path(REAL) / (ident + '.zip')).read_bytes(), ident, specs[ident]['version'])
                ours = {**theirs, 'addon.xml': provider_addons.patched_manifest(theirs['addon.xml'], specs[ident])[0]}
                made = pack.make(theirs, ours)
                out = pack.fit(made, theirs)
                self.assertTrue(windows_fixpacks.same(out, pack._own_version(ours)))
                self.assertNotIn(b'xbmc.service', out['addon.xml'])


if __name__ == '__main__':
    unittest.main()

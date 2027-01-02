"""TMDb Helper updates itself on the phone (scripts/phone_selfupdate.py, lib/phone_addon_updates.py, addon_selfupdate.py). Stand-in add-ons and maker; no Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
for extra in ('scripts', 'migration/bundled-bootstrap/resources/lib', 'migration/windows/service.kodi.windows.bootstrap'):
    sys.path.append(str(shared_files.path(extra)))

import phone_addon_updates as phone
import phone_selfupdate as build
import pinned_addons

HELPER = build.IDS[0]


def files(ident, version, code="def go():\n    return 1\n"):
    return {'addon.xml': ('<addon id="%s" version="%s"><extension point="xbmc.addon.metadata"/></addon>' % (ident, version)).encode(), 'main.py': code.encode()}


def zipped(ident, version):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for path, data in files(ident, version).items():
            z.writestr(ident + '/' + path, data)
    return out.getvalue()


def write_addon(folder, content):
    folder.mkdir(parents=True, exist_ok=True)
    for path, data in content.items():
        (folder / path).write_bytes(data)


class Build(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp())
        self.addons = self.temp / 'app/addons'
        self.boot = self.addons / 'service.kodi.ios.bootstrap'
        self.zips = {i: zipped(i, '1.0.0') for i in build.IDS}
        self.sources = [{'id': i, 'version': '1.0.0', 'url': i, 'bytes': len(d), 'git_blob_sha': hashlib.sha1(b'blob %d\0' % len(d) + d).hexdigest()} for i, d in self.zips.items()]

    def ship(self):
        write_addon(self.addons / HELPER, files(HELPER, '1.0.0+ios.1', "def go():\n    return 'phone'\n"))
        for ident in build.IDS[1:]:
            write_addon(self.addons / ident, files(ident, '1.0.0'))

    def test_the_build_writes_the_rules_and_our_changes(self):
        self.ship()
        self.assertEqual(build.write(self.addons, self.boot, self.zips.get, self.sources), list(build.IDS))
        lib = self.boot / 'resources/lib'
        self.assertTrue(all((lib / name).is_file() for name in build.RULES))
        self.assertIn('main.py', json.loads((lib / 'fixpacks' / (HELPER + '.json')).read_text(encoding='utf-8'))['files'])

    def test_another_maker_archive_stops_the_build(self):
        self.ship()
        with self.assertRaises(ValueError):
            build.write(self.addons, self.boot, lambda url: self.zips[url] + b'x', self.sources)

    def test_an_app_without_tmdb_helper_gets_nothing(self):
        self.assertEqual(build.write(self.addons, self.boot, None, self.sources), [])


class OnThePhone(unittest.TestCase):
    def test_only_tmdb_helper_updates_itself(self):
        update = phone.rules()
        self.assertEqual([feed['ids'][0] for feed in update.FEEDS], [HELPER])
        self.assertNotIn('script.elementum.burst', update.IDS)

    def test_the_clean_up_leaves_the_copy_we_put_in(self):
        temp = Path(tempfile.mkdtemp())
        write_addon(temp / 'app' / HELPER, files(HELPER, '1.0.0+ios.1'))
        write_addon(temp / 'home' / HELPER, files(HELPER, '1:2.0.0'))
        self.assertEqual(pinned_addons.restore(temp / 'home', temp / 'app', temp / 'aside', keep=[HELPER]), [])
        self.assertEqual(len(pinned_addons.restore(temp / 'home', temp / 'app', temp / 'aside')), 1)


if __name__ == '__main__':
    unittest.main()

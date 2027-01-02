"""Built-in add-ons find their own files (Sir, 2026-12-27): no packed add-on may build a path to itself under special://home/addons, where it is not.

Stand-in files holding the makers' own lines; nothing of an add-on is run."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import addon_fixes
import addon_own_paths as paths
import addon_repairs

ROOT = Path(__file__).resolve().parents[1]


def stand_in(folder, ident, newline='\n'):
    """The add-on's files with just the lines the fix changes, each inside something that compiles."""
    bodies = {}
    for name, old, _new in paths.CHANGES[ident]:
        bodies.setdefault(name, [])
    for name, lines in bodies.items():
        olds = [old for where, old, _new in paths.CHANGES[ident] if where == name]
        if ident == paths.PRISM:
            text = ('import os\nimport xbmcaddon\n\n\nclass G:\n    def paths(self):\n' + ''.join('        %s\n' % o for o in olds))
        else:
            for old in olds:
                if old.startswith(('files_path =', 'path =', 'ADDON_PATH =', 'PLAYERS_BASEDIR', 'xbmcvfs.translatePath(')):
                    lines.append(old)
                elif old.startswith('open_file('):
                    lines.append('def read():\n    return %s' % old)
                elif old.endswith("lib/')"):
                    lines.append('pov_path = xbmcvfs.translatePath(' + old)
                else:
                    lines.append('value = %s' % old)
            text = '\n'.join(lines) + '\n'
        target = Path(folder) / ident / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.replace('\n', newline).encode('utf-8'))
    (Path(folder) / ident / 'addon.xml').write_text('<addon id="%s"/>' % ident)


class Paths(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addons = Path(temp.name)

    def test_every_place_is_changed_and_nothing_is_left(self):
        for newline in ('\n', '\r\n'):
            for _fix, ident in paths.ALL:
                stand_in(self.addons, ident, newline)
            self.assertGreaterEqual(len(paths.left_over(self.addons)), 16)
            for fix, _ident in paths.ALL:
                fix(self.addons)
            self.assertEqual(paths.left_over(self.addons), [])
            paths.check(self.addons)

    def test_the_new_lines_ask_kodi_where_the_add_on_is(self):
        asked = []

        class Addon:
            def __init__(self, ident):
                asked.append(ident)
                self.ident = ident

            def getAddonInfo(self, key):
                return 'C:\\App\\addons\\%s\\' % self.ident
        stand_in(self.addons, paths.POV)
        paths.paths_pov(self.addons)
        text = (self.addons / paths.POV / 'resources/lib/modules/kodi_utils.py').read_text(encoding='utf-8')
        values = []
        with patch.dict(sys.modules, {'xbmcaddon': types.SimpleNamespace(Addon=Addon)}):
            for line in text.splitlines():
                if line.startswith('value = ') and 'addon_ids' not in line:
                    values.append(eval(line[len('value = '):]))
        self.assertIn('C:\\App\\addons\\plugin.video.pov/resources/lib/debrids/', values)
        self.assertEqual(set(asked), {paths.POV})

    def test_a_new_place_or_a_changed_one_stops_the_build(self):
        stand_in(self.addons, paths.YOUTUBE)
        paths.paths_youtube(self.addons)
        with self.assertRaises(ValueError):                 # already changed: the maker's line is not there
            paths.paths_youtube(self.addons)
        extra = self.addons / 'plugin.video.new/main.py'
        extra.parent.mkdir()
        for line in ("X = 'special://home/addons/plugin.video.new/resources/'", "X = 'special://home/addons/%s/a.xml' % ident", 'X = f"special://home/addons/{ADDON_ID}/a"',
                     'X = os.path.join("special://home/addons/", ADDON_ID)', 'X = os.path.join("special://home/", f"addons/{self.ADDON_ID.lower()}")'):
            extra.write_text(line + '\n', encoding='utf-8')
            with self.assertRaises(ValueError, msg=line):
                paths.check(self.addons)
        for line in ("X = 'special://home/addons/packages/'", "X = 'special://home/addons/plugin.video.new.helper/icon.png'", "X = translatePath('special://home/addons/')"):
            extra.write_text(line + '\n', encoding='utf-8')
            paths.check(self.addons)

    def test_the_build_runs_it_and_the_try_on_list_has_it(self):
        build = (ROOT / 'scripts/windows_payload.py').read_text(encoding='utf-8')
        self.assertLess(build.index('provider_addons.install('), build.index("addon_repairs.run(addons,'windows',only=addon_repairs.OWN_PATHS)"))
        self.assertLess(build.index("addon_repairs.run(addons,'windows',only=addon_repairs.OWN_PATHS)"), build.index('addon_own_paths.check(addons)'))
        listed = {fix.__name__ for fix, _, _ in addon_fixes.FIXES}
        self.assertTrue({fix.__name__ for fix, _ in paths.ALL} <= listed)


class Retired(unittest.TestCase):
    def test_missing_kept_addon_still_stops_the_build(self):
        with tempfile.TemporaryDirectory() as folder:
            stand_in(folder, paths.HELPER)
            with self.assertRaisesRegex(ValueError, paths.YOUTUBE):      # YouTube is still required
                addon_repairs.run(folder, 'windows', only=addon_repairs.OWN_PATHS)

    def test_windows_pack_without_prism_or_pov_still_patches_kept_addons(self):
        with tempfile.TemporaryDirectory() as folder:
            stand_in(folder, paths.HELPER)
            stand_in(folder, paths.YOUTUBE)
            self.assertEqual(addon_repairs.run(folder, 'windows', only=addon_repairs.OWN_PATHS), list(addon_repairs.OWN_PATHS))
            paths.check(folder)
            stand_in(folder, paths.POV)      # a copy that comes back unrepaired stops the build
            with self.assertRaisesRegex(ValueError, paths.POV):
                paths.check(folder)


if __name__ == '__main__':
    unittest.main()

"""Every repair to somebody else's add-on is on Windows, the iPhone and Android, or has a written reason why not (addon_repairs.py).

Stand-in add-ons; nothing of an add-on is run. Finished packs are looked at too when their add-ons folder is given: KODI_PACK_WINDOWS, KODI_PACK_IPHONE, KODI_PACK_ANDROID."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import addon_fixes
import addon_repairs as repairs
import build_customized_ipa as ipa

SCRIPTS = Path(__file__).resolve().parent
PACKERS = {'windows': 'windows_payload', 'iphone': 'build_customized_ipa', 'android': 'android_payload'}
TREES = {}


def tree(module):
    if module not in TREES:
        TREES[module] = ast.parse((SCRIPTS / (module + '.py')).read_text(encoding='utf-8'))
    return TREES[module]


def function(module, name):
    return next((n for n in tree(module).body if isinstance(n, ast.FunctionDef) and n.name == name), None)


def calls(module, name):
    """[(what is called, as written, the call)] in one function of a packer, from top to bottom."""
    found = [(ast.unparse(n.func), n) for n in ast.walk(function(module, name)) if isinstance(n, ast.Call)]
    return sorted(found, key=lambda c: (c[1].lineno, c[1].col_offset))


def line(module, name, what):
    """The one line that calls `what`."""
    lines = [n.lineno for f, n in calls(module, name) if f == what]
    if len(lines) != 1:
        raise AssertionError('%s.%s calls %s %d times' % (module, name, what, len(lines)))
    return lines[0]


def names_of(call):
    """The repairs one run(...) puts in."""
    only = {k.arg: k.value for k in call.keywords}.get('only')
    return [r.name for r in repairs.REPAIRS] if only is None else list(eval(ast.unparse(only), {'addon_repairs': repairs}))


def reached(start):
    """Every function of the scripts that is called from `start`, however deep: {(module, name)}. An imported name is followed to where it comes from."""
    seen, todo = set(), [start]
    while todo:
        module, name = todo.pop()
        if (module, name) in seen or not (SCRIPTS / (module + '.py')).is_file() or function(module, name) is None:
            continue
        seen.add((module, name))
        body, aliases, froms = function(module, name), {}, {}
        for n in [*tree(module).body, *ast.walk(body)]:
            if isinstance(n, ast.Import):
                aliases.update({a.asname or a.name: a.name for a in n.names})
            elif isinstance(n, ast.ImportFrom):
                froms.update({a.asname or a.name: (n.module, a.name) for a in n.names})
        for n in ast.walk(body):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in aliases:
                todo.append((aliases[n.value.id], n.attr))
            elif isinstance(n, ast.Name):
                todo.append(froms.get(n.id, (module, n.id)))
    return seen


def packed(device):
    """The changes to other people's add-ons that end up in this device's app."""
    starts = {'windows': [('windows_payload', 'build')], 'iphone': [('build_import_review', 'build'), ('build_customized_ipa', 'build')], 'android': [('android_payload', 'build')]}
    there = {name for start in starts[device] for _module, name in reached(start)}
    if ('addon_repairs', 'run') in {f for start in starts[device] for f in reached(start)}:
        there |= {r.name for r in repairs.REPAIRS if (r.name, device) not in repairs.NOT_ON}
    return there


class Lists(unittest.TestCase):
    def test_every_change_is_on_all_three_or_has_a_reason(self):
        for device in repairs.DEVICES:
            there = packed(device)
            for fix, _addons, _why in addon_fixes.FIXES:
                reason = repairs.NOT_ON.get((fix.__name__, device))
                with self.subTest(device=device, change=fix.__name__):
                    if fix.__name__ in there:
                        self.assertIsNone(reason, 'a reason for something that is there')
                    else:
                        self.assertTrue((reason or '').strip(), 'not on this device, and no reason in NOT_ON')

    def test_the_reasons_name_changes_and_devices_that_exist(self):
        known = {fix.__name__ for fix, _, _ in addon_fixes.FIXES}
        self.assertEqual({name for name, _ in repairs.NOT_ON} - known, set())
        self.assertEqual({device for _, device in repairs.NOT_ON} - set(repairs.DEVICES), set())
        self.assertEqual({r.name for r in repairs.REPAIRS} - known, set())

    def test_no_second_copy(self):
        names = {r.name: r.function.__module__ for r in repairs.REPAIRS}
        self.assertEqual(len(names), len(repairs.REPAIRS))
        for path in sorted(SCRIPTS.glob('*.py')):
            text = path.read_text(encoding='utf-8')
            if not any('def %s(' % name in text for name in names):
                continue
            for n in ast.walk(ast.parse(text)):
                if isinstance(n, ast.FunctionDef) and n.name in names:
                    self.assertEqual(path.stem, names[n.name], 'a second %s' % n.name)


class Packers(unittest.TestCase):
    def test_windows_and_the_iphone_put_each_one_in_once(self):
        for device, where in (('windows', 'build'), ('iphone', 'prepare')):
            put_in = []
            for name, call in calls(PACKERS[device], where):
                if name == 'addon_repairs.run':
                    self.assertEqual(ast.literal_eval(call.args[1]), device)
                    put_in += names_of(call)
            self.assertEqual(put_in, [r.name for r in repairs.REPAIRS], device)      # once, and in this order

    def test_the_iphone_does_it_before_our_changes_are_written_down(self):
        packer = PACKERS['iphone']
        run = line(packer, 'prepare', 'addon_repairs.run')
        self.assertLess(line(packer, 'prepare', 'provider_addons.install'), run)      # everything is in by then
        self.assertLess(line(packer, 'prepare', 'add_phone_inputs'), run)             # YouTube
        self.assertLess(run, line(packer, 'prepare', 'phone_selfupdate.write'))
        self.assertLess(line(packer, 'build', 'prepare'), line(packer, 'build', 'addon_repairs.check'))

    def test_android_goes_through_the_iphones_assembly(self):
        packer = PACKERS['android']
        self.assertLess(line(packer, 'build', 'ipa.prepare'), line(packer, 'build', 'addon_repairs.check'))
        self.assertEqual([name for name, _ in calls(packer, 'build') if name.endswith('addon_repairs.run')], [])

    def test_all_three_ask_the_finished_files(self):
        for device, module in PACKERS.items():
            asked = [call for name, call in calls(module, 'build') if name == 'addon_repairs.check']
            self.assertEqual([ast.literal_eval(call.args[1]) for call in asked], [device])
            changing = [n.lineno for name, n in calls(module, 'build') if name in ('addon_repairs.run', 'addon_signins.run', 'android_youtube.add', 'unsigned')]
            self.assertLess(max(changing), asked[0].lineno)


def finished(folder):
    """Stand-ins that hold every repair."""
    for repair in repairs.REPAIRS:
        for ident in repair.addons:
            (folder / ident).mkdir(parents=True, exist_ok=True)
            (folder / ident / 'addon.xml').write_text('<addon id="%s"/>' % ident)
        for name, text in repair.proof:
            if text is not None:
                (folder / name).parent.mkdir(parents=True, exist_ok=True)
                with open(folder / name, 'ab') as f:
                    f.write(text.encode('utf-8') + b'\n')


class Check(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addons = Path(temp.name) / 'addons'
        finished(self.addons)

    def test_a_missing_one_stops_the_build_and_is_named(self):
        for device in repairs.DEVICES:
            repairs.check(self.addons, device)
        for repair in repairs.REPAIRS:
            for name, text in repair.proof:
                path = self.addons / name
                before = path.read_bytes() if path.is_file() else None
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'' if text is None else before.replace(text.encode('utf-8'), b''))
                with self.subTest(repair=repair.name, file=name):
                    for device in repairs.DEVICES:
                        with self.assertRaisesRegex(ValueError, repair.name):
                            repairs.check(self.addons, device)
                path.unlink() if before is None else path.write_bytes(before)
        repairs.check(self.addons, 'windows')

    def test_a_missing_add_on_is_named_and_windows_line_ends_count(self):
        for path in self.addons.rglob('*.py'):
            path.write_bytes(path.read_bytes().replace(b'\n', b'\r\n'))
        repairs.check(self.addons, 'iphone')
        (self.addons / repairs.YOUTUBE / 'addon.xml').unlink()
        with self.assertRaisesRegex(ValueError, 'paths_youtube.*' + repairs.YOUTUBE):
            repairs.check(self.addons, 'iphone')

    def test_it_reads_the_finished_archive_too(self):
        archive = self.addons.parent / 'app.zip'
        with zipfile.ZipFile(archive, 'w') as z:
            for path in self.addons.rglob('*'):
                if path.is_file():
                    z.write(path, 'Payload/addons/' + path.relative_to(self.addons).as_posix())
        with zipfile.ZipFile(archive) as z:
            repairs.check(zipfile.Path(z, 'Payload/addons/'), 'iphone')
        with zipfile.ZipFile(archive, 'a') as z:
            z.writestr('Payload/addons/' + repairs.DRIVE_LIBRARY + '/resources/__init__.py', b'')
            with self.assertRaisesRegex(ValueError, 'open_resources'):
                repairs.check(zipfile.Path(z, 'Payload/addons/'), 'iphone')


class Run(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addons = Path(temp.name)

    def test_in_order_and_never_twice(self):
        done = []
        fakes = tuple(repairs.Repair(self.fake(name, done), ('plugin.a',), 'why', (('plugin.a/%s.py' % name, 'mended'),)) for name in ('one', 'two', 'three'))
        (self.addons / 'plugin.a').mkdir()
        (self.addons / 'plugin.a/addon.xml').write_text('<addon/>')
        with mock.patch.object(repairs, 'REPAIRS', fakes), mock.patch.object(repairs, 'NOT_ON', {('three', 'iphone'): 'not needed there'}):
            self.assertEqual(repairs.run(self.addons, 'iphone'), ['one', 'two'])
            self.assertEqual(done, ['one', 'two'])
            repairs.check(self.addons, 'iphone')
            with self.assertRaisesRegex(ValueError, 'one is in the app already'):
                repairs.run(self.addons, 'iphone')
            with self.assertRaisesRegex(ValueError, 'two is in the app already'):
                repairs.run(self.addons, 'windows', only=('three', 'two'))      # nothing is written, not even three
            self.assertEqual(done, ['one', 'two'])
            self.assertEqual(repairs.run(self.addons, 'windows', only=('three',)), ['three'])

    def fake(self, name, done):
        def fix(addons):
            done.append(name)
            (Path(addons) / 'plugin.a' / (name + '.py')).write_text('mended')
        fix.__name__ = name
        return fix

    def test_a_missing_add_on_a_wrong_device_and_a_wrong_name_stop_the_build(self):
        with self.assertRaisesRegex(ValueError, repairs.TRAKT):
            repairs.run(self.addons, 'iphone')
        for wrong in (lambda: repairs.run(self.addons, 'phone'), lambda: repairs.check(self.addons, 'phone'), lambda: repairs.run(self.addons, 'windows', only=('paths_pov',))):
            with self.assertRaises(ValueError):
                wrong()


class IphoneReceipt(unittest.TestCase):
    """The iPhone's build compares every packed file with the reviewed bundle; the repairs have to be in its list of changes (build_customized_ipa.repair_receipt)."""
    def test_changed_and_removed_files_are_written_down(self):
        with tempfile.TemporaryDirectory() as temp:
            addons = Path(temp)
            finished(addons)
            changed, gone = addons / repairs.TRAKT / 'default.py', addons / repairs.DRIVE_LIBRARY / 'resources/__init__.py'
            gone.parent.mkdir(parents=True, exist_ok=True)
            changed.write_bytes(b'old')
            gone.write_bytes(b'')

            earlier = {'path': 'addons/script.trakt/default.py', 'before_sha256': 'maker', 'after_sha256': ipa.digest(b'old')}
            before = ipa.repair_sources(addons)
            changed.write_bytes(b'new')
            gone.unlink()
            self.assertEqual(ipa.repair_receipt(addons, before, [earlier]), [
                {'path': 'addons/script.trakt/default.py', 'before_sha256': 'maker', 'after_sha256': ipa.digest(b'new')},
                {'path': 'addons/script.module.clouddrive.common/resources/__init__.py', 'before_sha256': ipa.digest(b''), 'after_sha256': None}])

    def test_the_finished_app_is_compared_with_them(self):
        bundle = {'addons/a/kept.py': b'1', 'addons/a/changed.py': b'2', 'addons/a/gone.py': b''}
        patches = {'addons/a/changed.py': {'before_sha256': ipa.digest(b'2'), 'after_sha256': ipa.digest(b'3')}, 'addons/a/gone.py': {'before_sha256': ipa.digest(b''), 'after_sha256': None}}

        def compare(files, patches=patches):
            with tempfile.TemporaryDirectory() as temp, zipfile.ZipFile(Path(temp) / 'a.zip', 'w') as z:
                for name, data in files.items():
                    z.writestr('app/' + name, data)
                ipa.require_bundled_files(z, 'app', bundle, patches)
        good = {'addons/a/kept.py': b'1', 'addons/a/changed.py': b'3'}
        compare(good)
        for bad in (dict(good, **{'addons/a/kept.py': b'x'}), dict(good, **{'addons/a/changed.py': b'2'}), dict(good, **{'addons/a/gone.py': b''})):
            with self.assertRaises(AssertionError):
                compare(bad)
        with self.assertRaises(AssertionError):
            compare(good, dict(patches, **{'addons/a/gone.py': {'before_sha256': 'other', 'after_sha256': None}}))


class FinishedPacks(unittest.TestCase):
    def test_the_packs_that_were_given(self):
        given = {device: os.environ.get('KODI_PACK_' + device.upper()) for device in repairs.DEVICES}
        if not any(given.values()):
            self.skipTest('no finished pack was given')
        for device, folder in given.items():
            if folder:
                with self.subTest(device=device):
                    repairs.check(Path(folder), device)


if __name__ == '__main__':
    unittest.main()

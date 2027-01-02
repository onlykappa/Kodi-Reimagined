"""The add-ons that come with the app keep our version, are put back when an online copy lay over them, and stay out of My add-ons and the updates (Sir, 2026-12-23)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import re
import sys
import tempfile
import unittest
import types
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'), str(shared_files.LIB)]
import windows_updates as up  # noqa: E402
import addons_data as data  # noqa: E402
import engine_net  # noqa: E402
import kept_addons as kept  # noqa: E402
import preintegrated  # noqa: E402
import store_top  # noqa: E402
import windows_kept as build  # noqa: E402


def addon(base, name, version='1.0', body='', **files):
    folder = Path(base) / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'addon.xml').write_text('<?xml version="1.0"?>\n<addon id="%s" name="x" version="%s">%s</addon>' % (name, version, body), encoding='utf-8')
    for file, text in files.items():
        (folder / (file + '.py')).write_text(text, encoding='utf-8')
    return folder


class Build(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def test_what_the_build_changed_is_found_not_listed(self):
        for name in ('a.same', 'b.changed', 'c.unpacked'):
            addon(self.base, name, main='1')
        before = build.marks(self.base)
        (self.base / 'b.changed/main.py').write_text('2')
        addon(self.base, 'd.ours')                                      # not published by anybody
        self.assertEqual(build.changed(before, self.base, [{'id': 'c.unpacked', 'patches': ['x']}, {'id': 'a.same', 'patches': []}]), ['b.changed', 'c.unpacked'])

    def test_the_version_goes_up_and_the_add_on_reads_it_as_before(self):
        folder = addon(self.base, 'b.changed', '6.18.1+ios.1', main="V = ADDON.getAddonInfo('version')\nW = get_addon_info(\"version\")\nN = ADDON.getAddonInfo('name')\n")
        for _ in range(2):                                              # twice is the same as once
            self.assertEqual(build.keep(self.base, ['b.changed']), {'b.changed': '6.18.1+ios.1'})
            self.assertEqual(ET.parse(folder / 'addon.xml').getroot().get('version'), '1:6.18.1+ios.1')
            code = (folder / 'main.py').read_text()
            values = {}
            exec(code, {'ADDON': SimpleNamespace(getAddonInfo=lambda k: '1:6.18.1+ios.1' if k == 'version' else 'n:m'), 'get_addon_info': lambda k: '1:6.18.1+ios.1'}, values)
            self.assertEqual(values, {'V': '6.18.1+ios.1', 'W': '6.18.1+ios.1', 'N': 'n:m'})

    def test_elementums_engine_is_told_the_plain_version_or_nothing_is_built(self):
        folder = addon(self.base, 'plugin.video.elementum', '0.1.119')
        (folder / 'rpc.py').write_text('def f(ADDON):\n    info = {}\n    if 1:\n        for key in ("name", "version"):\n' + build.RPC_LINE + '    return info\n')
        build.keep(self.base, ['plugin.video.elementum'])
        values = {}
        exec((folder / 'rpc.py').read_text(), values)
        self.assertEqual(values['f'](SimpleNamespace(getAddonInfo=lambda k: '1:0.1.119')), {'name': '1:0.1.119', 'version': '0.1.119'})
        (folder / 'rpc.py').write_text('version = 1  # another way\n')
        with self.assertRaises(ValueError):
            build.keep(self.base, ['plugin.video.elementum'])

    def test_the_skin_shows_versions_and_needs_in_plain_words(self):
        parts = ap_parts()
        page = addon(self.base, 'skin.x', '1.0') / 'Includes_Windows_AddonPictures.xml'
        page.write_text(parts.variables(), encoding='utf-8')
        (self.base / 'skin.x/Labels.xml').write_text('<a>$INFO[System.AddonVersion(c.c),v,!] $INFO[System.AddonVersion(other)]</a>')
        addon(self.base, 'c.c', '1.6.8+ios.1', '<requires><import addon="xbmc.python"/><import addon="z"/></requires>')
        build.keep(self.base, ['c.c', 'skin.x'])
        self.assertEqual((self.base / 'skin.x/Labels.xml').read_text(), '<a>v1.6.8! $INFO[System.AddonVersion(other)]</a>')
        kinds = {v.get('name'): [(x.get('condition'), x.text) for x in v] for v in ET.parse(page).getroot()}
        itself, shown = [v for v in kinds['Windows_Addon_Version'] if 'kw.addon.version.' in (v[0] or '')], [v for v in kinds['Windows_Addon_Version'] if 'kw.addon.version.' not in (v[0] or '')]
        self.assertEqual(kinds['Windows_Addon_Version'], itself + shown)      # one that updated itself first: the build does not know its version
        updates = parts.bootstrap('addon_selfupdate')
        line = lambda i: ('String.IsEqual(ListItem.Property(Addon.ID),%s) + !String.IsEmpty(Window(Home).Property(kw.addon.version.%s))' % (i, i), '$INFO[Window(Home).Property(kw.addon.version.%s)]' % i)
        self.assertIn(line('plugin.video.themoviedb.helper'), itself)
        self.assertEqual(itself, [line(i) for i in updates.IDS])
        self.assertFalse(REMOVED & set(updates.IDS))
        self.assertEqual(shown, [('String.IsEqual(ListItem.AddonVersion,1:1.0)', '1.0'), ('String.StartsWith(ListItem.AddonVersion,1:1.6.8)', '1.6.8'), (None, '$INFO[ListItem.AddonVersion]')])
        self.assertEqual(kinds['Windows_Addon_Needs'], [('String.IsEqual(ListItem.Property(Addon.ID),c.c)', '2 add-ons'), (None, None)])


REMOVED = {'plugin.video.pov', 'plugin.video.otaku', 'plugin.video.prism', 'plugin.video.jacktook', 'plugin.video.magneto'}      # out of the app since 1.4


def ap_parts():
    import importlib.util
    spec = importlib.util.spec_from_file_location('kept_parts', ROOT / 'migration/windows/ui/addonparts.py')
    parts = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parts)
    return parts


class Start(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home, self.said = Path(temp.name), []

    def test_an_online_copy_over_ours_is_moved_and_nothing_else(self):
        for name in ('plugin.googledrive', 'plugin.video.elementum', 'plugin.video.mine'):
            addon(self.home / 'addons', name, main='online')
        (self.home / 'addons/plugin.video.themoviedb.helper/resources/players').mkdir(parents=True)      # the person's players, no add-on
        (self.home / 'addons/plugin.video.themoviedb.helper/resources/players/README.txt').write_text('x')
        settings = self.home / 'userdata/addon_data/plugin.googledrive/settings.xml'
        settings.parent.mkdir(parents=True)
        settings.write_text('mine')
        self.assertEqual(kept.put_back(str(self.home), self.said.append, bundled=['plugin.video.elementum'], stamp=lambda: 'now'), ['plugin.googledrive'])
        self.assertEqual((self.home / 'Replaced add-ons/plugin.googledrive now/main.py').read_text(), 'online')
        self.assertEqual(sorted(p.name for p in (self.home / 'addons').iterdir()), ['plugin.video.elementum', 'plugin.video.mine', 'plugin.video.themoviedb.helper'])
        self.assertEqual(settings.read_text(), 'mine')
        self.assertIn('plugin.googledrive', self.said[0])

    def test_a_move_that_fails_leaves_it_all_and_is_tried_again(self):
        addon(self.home / 'addons', 'script.trakt')
        (self.home / 'Replaced add-ons').write_text('a file in the way')
        self.assertEqual(kept.put_back(str(self.home), self.said.append), [])
        self.assertTrue((self.home / 'addons/script.trakt/addon.xml').is_file())
        (self.home / 'Replaced add-ons').unlink()
        self.assertEqual(kept.put_back(str(self.home), self.said.append), ['script.trakt'])

    def kodi(self, off):
        state = {i: i not in off for i in data.INTEGRATED}

        def answer(text):
            ask = json.loads(text)
            if ask['method'] == 'Addons.SetAddonEnabled':
                self.lock_at_start = self.lock()
                state[ask['params']['addonid']] = True
                return json.dumps({'result': 'OK'})
            return json.dumps({'result': {'addon': {'enabled': state[ask['params']['addonid']]}}})
        return SimpleNamespace(executeJSONRPC=answer), state

    def lock(self):
        path = self.home / 'addon_data/plugin.video.elementum/settings.xml'
        if not path.is_file():
            return False
        have = {n.get('id'): n.text for n in ET.parse(path).getroot().iter('setting')}
        return all(have.get(k) == v for k, v in engine_net.LOCK)

    def test_one_that_was_off_is_on_again_and_elementum_only_with_its_engine_shut(self):
        path = self.home / 'addon_data/plugin.video.elementum/settings.xml'
        path.parent.mkdir(parents=True)
        path.write_text('<settings version="2"><setting id="disable_dht" default="true">false</setting><setting id="download_path">D:/mine</setting></settings>')
        kodi, state = self.kodi({'script.trakt', 'plugin.video.elementum'})
        self.assertEqual(kept.turn_on(kodi, str(self.home), engine_net.LOCK, self.said.append), ['plugin.video.elementum', 'script.trakt'])
        self.assertTrue(self.lock_at_start)
        self.assertIn('D:/mine', path.read_text())
        self.assertEqual(kept.turn_on(kodi, str(self.home), engine_net.LOCK, self.said.append), [])

    def test_elementum_stays_off_when_its_engine_cannot_be_shut(self):
        path = self.home / 'addon_data/plugin.video.elementum/settings.xml'
        path.parent.mkdir(parents=True)
        path.write_text('<settings ver')
        kodi, state = self.kodi({'plugin.video.elementum'})
        self.assertEqual(kept.turn_on(kodi, str(self.home), engine_net.LOCK, self.said.append), [])
        self.assertFalse(state['plugin.video.elementum'])
        self.assertEqual(path.read_text(), '<settings ver')

    def test_the_service_shuts_the_engine_before_it_looks_at_the_add_ons(self):
        text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        run = text[text.index('def run():\n    import xbmc'):]
        self.assertLess(run.index('shut_engine(xbmc, xbmcgui, root, monitor)'), run.index('kept_addons.put_back('))
        self.assertLess(run.index('kept_addons.put_back('), run.index('kept_addons.turn_on('))


class Kodi:
    """Kodi's update list on the page, the add-on page over it, and the Home window."""
    LOGINFO, LOGWARNING = 1, 2

    def __init__(self, ids, own_row=True, notify=1, sure=True):
        self.ids, self.notify, self.home, self.did, self.told = list(ids), notify, {}, [], []
        self.own_row, self.page, self.row, self.busy, self.active, self.clock, self.sure = own_row, None, 0, {}, True, 0.0, sure

    items = property(lambda s: (['*all'] if s.own_row and len(s.ids) > 1 else []) + s.ids)
    setProperty = lambda s, k, v: s.home.__setitem__(k, v)
    getProperty = lambda s, k: s.home.get(k, '')
    clearProperty = lambda s, k: s.home.pop(k, None)
    abortRequested = lambda s: False
    log = lambda s, *a: None

    def waitForAbort(self, seconds=0):
        self.clock += seconds
        return False

    def listdir(self, path):
        return [], self.items and ['update_all'] + self.ids

    def executeJSONRPC(self, text):
        ask = json.loads(text)
        if ask['method'] == 'Settings.GetSettingValue':
            return json.dumps({'result': {'value': self.notify}})
        return json.dumps({'result': {'addons': [{'addonid': i, 'version': '1.0'} for i in self.ids]}})

    def getInfoLabel(self, label):
        if label == 'System.AddonUpdateCount':
            return str(len(self.ids))
        if label == 'Container.FolderPath':
            return up.FOLDER
        if label in ('Container.NumItems', 'Container(51).NumItems'):
            return str(len(self.items))
        found = re.match(r'Container\(51\)\.ListItem(?:Absolute\((\d+)\))?\.(.*)$', label)
        if not found:
            return ''
        n = int(found.group(1)) if found.group(1) else self.row
        if n >= len(self.items):
            return ''
        i, all_row = self.items[n], self.items[n] == '*all'
        return {'Property(Addon.ID)': '' if all_row else i, 'FolderPath': 'addons://update_all/' if all_row else 'addons://outdated/%s/' % i, 'FileNameAndPath': '' if all_row else i,
                'Label': 'Name ' + i, 'AddonVersion': '2.0', 'Icon': i + '.png', 'Property(Addon.Downloading)': 'true' if i in self.busy else '', 'Label2': '40%' if i in self.busy else ''}[found.group(2)]

    def getCondVisibility(self, cond):
        if cond == store_top.BROWSER:
            return self.active
        if cond == up.DETAIL:
            return self.page is not None
        if cond == up.BUSY:
            return self.page is not None
        if cond.startswith('Control.IsEnabled(6)'):
            return self.sure
        return cond in ('Control.IsVisible(51)', 'Control.HasFocus(51)') or cond.startswith('Integer.IsGreater(Container(53)')

    def executebuiltin(self, text, wait=False):
        self.did.append(text)
        if text.startswith('SetFocus(51,'):
            self.row = int(text.split(',')[1])
        elif text == 'Action(Select,addonbrowser)':
            if self.items[self.row] == '*all':
                self.did.append('KODI UPDATES ALL')
            else:
                self.page = self.items[self.row]
        elif text == 'SendClick(6)':
            self.did.append('UPDATED ' + self.page)
            self.home_quiet = self.home.get(up.PRESS)
            self.busy[self.page], self.page = 1, None
        elif text.startswith('Dialog.Close(addoninformation'):
            self.page = None


OURS = ['plugin.googledrive', 'script.module.certifi', 'metadata.album.universal']


class Updates(unittest.TestCase):
    def watch(self, kodi, shipped=OURS):
        return up.Watch(kodi, kodi, kodi.listdir, kodi.told.append, kodi.log, set(shipped))

    def test_a_fresh_start_has_no_updates_weeks_later_too(self):
        kodi = Kodi(OURS)
        self.watch(kodi).step(False, '')
        self.assertEqual((kodi.getProperty(up.COUNT), kodi.getProperty(up.READY), kodi.told), ('', 'true', []))

    def test_the_persons_own_is_counted_and_told_once(self):
        kodi = Kodi(OURS + ['plugin.video.mine'])
        watch = self.watch(kodi)
        for _ in range(60):
            watch.step(False, '')
        self.assertEqual((kodi.getProperty(up.COUNT), kodi.told), ('1', [1]))
        quiet = Kodi(['plugin.video.mine'], notify=0)
        self.watch(quiet).step(False, '')
        self.assertEqual((quiet.getProperty(up.COUNT), quiet.told), ('1', []))
        self.assertEqual((up.words(1), up.words(3)), ('1 add-on can be updated', '3 add-ons can be updated'))

    def test_a_library_one_of_theirs_brought_is_theirs(self):
        self.assertEqual(up.mine(['script.module.certifi', 'script.module.new', 'xbmc.python', 'plugin.video.elementum'], set(OURS)), ['script.module.new'])

    def test_the_page_shows_old_and_new_and_what_is_being_installed(self):
        kodi = Kodi(['plugin.googledrive', 'plugin.video.a', 'plugin.video.b'])
        kodi.busy['plugin.video.b'] = 1
        self.watch(kodi).page()
        self.assertEqual([kodi.getProperty('kw.up.1.' + k) for k in ('id', 'name', 'line', 'icon', 'state')], ['plugin.video.a', 'Name plugin.video.a', '1.0 \u2192 2.0', 'plugin.video.a.png', ''])
        self.assertEqual((kodi.getProperty('kw.up.2.state'), kodi.getProperty('kw.up.3.id'), kodi.getProperty(up.COUNT)), ('Installing 40%', '', '2'))
        self.assertEqual(up.waiting(kodi), ['plugin.video.a'])

    def test_the_page_has_as_many_rows_as_the_skin_draws(self):
        store = (ROOT / 'migration/windows/ui/addonstore.py').read_text(encoding='utf-8')
        self.assertIn('SLOTS = %d ' % up.SLOTS, store)

    def test_update_all_touches_only_what_the_page_shows(self):
        kodi = Kodi(['plugin.googledrive', 'plugin.video.a', 'plugin.video.b', 'script.module.certifi'])
        self.watch(kodi).page()
        self.assertEqual(up.update_all(kodi, kodi, kodi), 2)
        self.assertEqual([d for d in kodi.did if d.isupper() or d.startswith('UPDATED')], ['UPDATED plugin.video.a', 'UPDATED plugin.video.b'])
        self.assertEqual((kodi.home_quiet, kodi.getProperty(up.PRESS)), ('quiet', ''))

    def test_kodis_own_update_all_when_nothing_of_ours_is_in_it(self):
        kodi = Kodi(['plugin.video.a', 'plugin.video.b'])
        self.watch(kodi).page()
        self.assertEqual(up.update_all(kodi, kodi, kodi), 2)
        self.assertEqual([d for d in kodi.did if d.isupper() or d.startswith('UPDATED')], ['KODI UPDATES ALL'])

    def test_a_page_without_update_is_closed_and_nothing_is_pressed(self):
        kodi = Kodi(['plugin.googledrive', 'plugin.video.a'], sure=False)
        self.watch(kodi).page()
        self.assertEqual(up.update_all(kodi, kodi, kodi), 0)
        self.assertNotIn('SendClick(6)', kodi.did)
        self.assertIsNone(kodi.page)


class Visit(unittest.TestCase):
    def go(self, in_store, leaves=False, then='back'):
        did, home = [], {}
        state = {'browser': in_store, 'detail': 0, 'away': 0}

        def builtin(text, wait=False):
            did.append(text)
            if text.startswith(('ActivateWindow', 'Container.Update(addons://user')):
                state['browser'] = True
            elif text == 'Action(Back,addonbrowser)':
                state['browser'] = False

        def cond(text):
            if 'addoninformation' in text:
                state['detail'] -= 1
                if state['detail'] == 0 and leaves:
                    state['browser'], state['away'] = False, 6     # Open started the add-on
                return state['detail'] > 0
            if 'IsActive(home)' in text:
                return state['away'] == 1 and then == 'home'
            if state['away'] and 'addonbrowser' in text:
                state['away'] -= 1
                if state['away'] == 0 and then == 'back':
                    state['browser'] = True                        # Back from the add-on: Kodi's list again
            return state['browser']
        xbmc = SimpleNamespace(executebuiltin=builtin, getCondVisibility=cond, log=lambda *a: None, LOGINFO=1,
                               getInfoLabel=lambda text: preintegrated.FOLDER)
        window = SimpleNamespace(setProperty=home.__setitem__, clearProperty=lambda k: home.pop(k, None))
        real, store_top.go_to = store_top.go_to, lambda *a: state.update(detail=5, black=home.get(preintegrated.OPEN)) or 'page'
        try:
            again = preintegrated.visit(xbmc, window, SimpleNamespace(waitForAbort=lambda s: False), 'plugin.googledrive', in_store)
        finally:
            store_top.go_to = real
        self.assertEqual(state['black'], 'true')
        self.assertNotIn(store_top.HOLD, home)
        return did, again, home

    def test_a_list_that_closes_slowly_is_not_taken_for_an_opened_add_on(self):
        """Back without Open on a slow PC: the list goes 0.7 s after our Back. One Back only, and visit() returns (it would wait for Home or Settings)."""
        clock, sent, state = [0.0], [], {'detail': 0, 'gone': None}

        def builtin(text, wait=False):
            if text == 'Action(Back,addonbrowser)':
                sent.append(text); state['gone'] = state['gone'] or clock[0] + 0.7

        def cond(text):
            if 'addoninformation' in text:
                state['detail'] -= 1
                return state['detail'] > 0
            if 'IsActive(home)' in text:
                return False
            return state['gone'] is None or clock[0] < state['gone']

        def wait(seconds):
            clock[0] += seconds
            self.assertLess(clock[0], 30, 'visit() never returned')
            return False
        xbmc = SimpleNamespace(executebuiltin=builtin, getCondVisibility=cond, log=lambda *a: None, LOGINFO=1, getInfoLabel=lambda text: preintegrated.FOLDER)
        window = SimpleNamespace(setProperty=lambda *a: None, clearProperty=lambda k: None)
        real, store_top.go_to = store_top.go_to, lambda *a: state.update(detail=5) or 'page'
        try:
            self.assertTrue(preintegrated.visit(xbmc, window, SimpleNamespace(waitForAbort=wait), 'plugin.googledrive'))
        finally:
            store_top.go_to = real
        self.assertEqual(len(sent), 1)

    def test_the_page_is_the_real_add_ons_in_two_columns_of_five(self):
        """Sir, 2026-12-23: only the actual add-ons that are built in and set up; no services, no sources group, and not the two that were cut."""
        self.assertLessEqual(len(data.INTEGRATED), 2 * preintegrated.ROWS)
        self.assertIn('plugin.video.youtube', data.INTEGRATED)
        self.assertNotIn('plugin.video.youtube', data.kept())      # it must stay updatable
        self.assertEqual(set(data.INTEGRATED_NAMES) - set(data.INTEGRATED), {'plugin.video.pov', 'plugin.video.otaku', 'plugin.video.prism'})      # taken out of 1.4; only their names are still known
        self.assertLessEqual(set(data.INTEGRATED), set(data.INTEGRATED_NAMES))
        self.assertFalse(REMOVED & set(data.INTEGRATED))
        self.assertFalse([i for i in data.INTEGRATED if 'crew' in i or 'loop' in i])
        text = (ROOT / 'migration/windows/ui/preintegrated.py').read_text(encoding='utf-8')
        self.assertIn('ROW_H, ROWS, COL_W = 126, %d,' % preintegrated.ROWS, text)

    def test_back_from_an_add_on_returns_to_the_page_it_came_from(self):
        did, again, home = self.go(False)
        self.assertEqual((did[-1], again, home), ('Action(Back,addonbrowser)', True, {}))
        did, again, home = self.go(True)
        self.assertEqual((did[-2:], again), (['Container.Update(addons://outdated/,replace)', 'Container.SetViewMode(51)'], True))

    def test_back_from_an_opened_add_on_does_not_stop_on_kodis_list(self):
        did, again, home = self.go(False, True)
        self.assertEqual((did[-1], again, home), ('Action(Back,addonbrowser)', True, {}))
        did, again, _ = self.go(True, True)
        self.assertEqual((did[-2:], again), (['Container.Update(addons://outdated/,replace)', 'Container.SetViewMode(51)'], True))

    def test_leaving_the_add_on_for_home_brings_nothing_back(self):
        did, again, home = self.go(False, True, 'home')
        self.assertEqual((again, len(did), home), (False, 1, {}))


class YouTube(unittest.TestCase):
    """Sir, 2026-12-23: built in, always on, and the one with an Update button."""
    def test_it_may_update_and_is_still_built_in(self):
        import windows_updates
        self.assertEqual(data.updatable(), ('plugin.video.youtube', 'inputstream.adaptive'))
        self.assertIn('plugin.video.youtube', data.BUILT_IN)
        ids = ['plugin.video.youtube', 'plugin.video.pov', 'plugin.video.mine']
        self.assertEqual(windows_updates.mine(ids, set(ids[:2])), ['plugin.video.youtube', 'plugin.video.mine'])
        self.assertTrue(data.is_part('plugin.video.youtube'))      # never counted as the person's own

    def test_no_setup_questions_only_while_never_asked(self):
        import kept_addons
        for runs, written in ((0, 2), (5, 0)):
            done = []
            yt = types.SimpleNamespace(getSettingInt=lambda k: runs, setSettingBool=lambda *a: done.append(a), setSettingInt=lambda *a: done.append(a))
            kept_addons.quiet_youtube(lambda ident: yt, lambda text: None)
            self.assertEqual(len(done), written)


if __name__ == '__main__':
    unittest.main()

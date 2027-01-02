"""The Trakt page and pausing Trakt while Simkl is in use (Version 1.1, board docs/design/trakt-page-mockups.html; Advisor-approved pause conditions). A fake script.trakt Addon object
(a dict of settings) stands in for Kodi; nothing here touches Kodi, a screen, a token or the network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path.insert(0, str(BOOT / 'resources/lib'))
import accounts  # noqa: E402
import portrait  # noqa: E402
import rows_editor  # noqa: E402
import settings_page  # noqa: E402
import simkl_api  # noqa: E402
import simkl_page_ui  # noqa: E402
import simkl_sync as sy  # noqa: E402
import trakt_page_ui as ui  # noqa: E402
import trakt_rows  # noqa: E402
import trakt_settings  # noqa: E402
import watch_history_choice as wc  # noqa: E402
import watch_history_pause as wp  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, shared_files.path(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


win_trakt = load('win_traktpage', 'migration/windows/ui/traktpage.py')
TOKEN = '{"a": "SECRET-TOKEN"}'      # stands for Trakt's saved sign-in; the tests check it is never touched or copied


class FakeAddon(object):
    """script.trakt's settings: Kodi hands back strings. `writes` lists every setSetting call."""
    def __init__(self, **values):
        self.values = {k: 'true' for k in wp.KEYS}
        self.values.update({'authorization': TOKEN, 'user': 'user_a', 'trakt_sync_ratings': 'true', 'add_movies_to_trakt': 'true'})
        self.values.update(values)
        self.writes = []

    def getSetting(self, key):
        return self.values.get(key, '')

    def setSetting(self, key, value):
        self.writes.append((key, value))
        self.values[key] = value


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.p = self._tmp.name
        self.addon = FakeAddon()

    def paused(self):
        wc.write(self.p, wc.SIMKL)
        return wp.reconcile(self.p, True, True, self.addon)


class Pause(Base):
    def test_the_key_list_is_the_one_constant_and_never_holds_a_token(self):
        self.assertEqual(wp.KEYS, ('scrobble_movie', 'scrobble_episode', 'trakt_movie_playback', 'trakt_episode_playback', 'kodi_movie_playcount', 'kodi_episode_playcount',
                                   'sync_on_update', 'trakt_movie_playcount', 'trakt_episode_playcount'))
        self.assertFalse({'authorization', 'user'} & set(wp.KEYS))

    def test_pause_saves_the_originals_first_then_turns_the_keys_off(self):
        self.addon.values['kodi_movie_playcount'] = 'false'          # an original that is already off must come back off
        seen = []
        real = self.addon.setSetting
        self.addon.setSetting = lambda k, v: (seen.append(wp.saved(self.p)), real(k, v))      # the file is already there at the first write
        self.assertEqual(self.paused(), 'paused')
        self.assertTrue(seen and all(s is not None for s in seen))
        self.assertEqual(seen[0]['kodi_movie_playcount'], 'false')
        self.assertEqual(seen[0]['scrobble_movie'], 'true')
        for key in wp.KEYS:
            self.assertEqual(self.addon.values[key], 'false', key)
        self.assertEqual({k for k, _ in self.addon.writes}, set(wp.KEYS) - {'kodi_movie_playcount'})      # nothing outside the list, and nothing that was off already
        self.assertEqual(self.addon.values['authorization'], TOKEN)
        self.assertEqual((self.addon.values['trakt_sync_ratings'], self.addon.values['add_movies_to_trakt']), ('true', 'true'))

    def test_restore_puts_back_exactly_the_saved_values_and_deletes_the_file(self):
        self.addon.values.update({'kodi_movie_playcount': 'false', 'sync_on_update': 'false'})
        before = dict(self.addon.values)
        self.paused()
        self.assertTrue(wp.is_paused(self.p))
        self.assertEqual(wp.reconcile(self.p, True, True, self.addon), '')          # still paused: nothing more happens
        wc.write(self.p, wc.TRAKT)
        self.assertEqual(wp.reconcile(self.p, True, True, self.addon), 'restored')
        self.assertEqual(self.addon.values, before)
        self.assertFalse(wp.is_paused(self.p))

    def test_the_file_is_written_atomically_and_leaves_no_temp_file(self):
        self.paused()
        names = sorted(p.name for p in Path(self.p).iterdir())
        self.assertIn('watch-history-paused.json', names)
        self.assertFalse([n for n in names if n.startswith('.paused-')])
        data = json.loads((Path(self.p) / 'watch-history-paused.json').read_text(encoding='utf-8'))
        self.assertEqual(set(data['values']), set(wp.KEYS))
        self.assertNotIn('SECRET', json.dumps(data))

    def test_trakt_not_signed_in_or_unreadable_is_left_alone(self):
        wc.write(self.p, wc.SIMKL)
        self.assertEqual(wp.reconcile(self.p, False, True, self.addon), '')
        self.assertEqual(self.addon.writes, [])
        self.assertFalse(wp.is_paused(self.p))
        blank = FakeAddon()
        blank.values = {}
        self.assertEqual(wp.reconcile(self.p, True, True, blank), '')
        self.assertFalse(wp.is_paused(self.p))

    def test_restore_after_a_crash_left_the_file_behind(self):
        self.paused()
        self.addon.values['scrobble_movie'] = 'false'
        # the app died: next start, Trakt is the one in use again (or Simkl is gone): the originals come back
        for trakt, simkl, use in ((True, True, wc.TRAKT), (True, False, wc.TRAKT)):
            addon = FakeAddon(**{k: 'false' for k in wp.KEYS})
            wp._write(self.p, {k: 'true' for k in wp.KEYS}, True)
            wc.write(self.p, use)
            self.assertEqual(wp.reconcile(self.p, trakt, simkl, addon), 'restored')
            self.assertTrue(all(addon.values[k] == 'true' for k in wp.KEYS))
            self.assertFalse(wp.is_paused(self.p))

    def test_a_crash_half_way_through_pausing_finishes_the_pause_not_a_manual_switch(self):
        wp._write(self.p, {k: 'true' for k in wp.KEYS}, False)       # saved, not armed: the flags were still on when the app died
        wc.write(self.p, wc.SIMKL)
        self.assertEqual(wp.reconcile(self.p, True, True, self.addon), 'paused')
        self.assertEqual(wc.read(self.p), wc.SIMKL)
        self.assertTrue(all(self.addon.values[k] == 'false' for k in wp.KEYS))
        self.assertTrue(wp._load(self.p)['armed'])

    def test_a_second_pause_keeps_the_first_originals(self):
        self.paused()
        wp.pause(self.p, self.addon)
        self.assertEqual(set(wp.saved(self.p).values()), {'true'})

    def test_switching_scrobbling_back_on_by_hand_is_not_fought(self):
        self.addon.values['kodi_episode_playcount'] = 'false'
        self.paused()
        self.addon.setSetting('scrobble_episode', 'true')            # the person, in Trakt's own settings
        self.assertEqual(wp.reconcile(self.p, True, True, self.addon), 'switched')
        self.assertEqual(wc.read(self.p), wc.TRAKT)                  # Trakt is now the one in use (Simkl is paused by the one-at-a-time rule)
        self.assertFalse(wp.is_paused(self.p))
        self.assertEqual(self.addon.values['scrobble_episode'], 'true')
        self.assertEqual(self.addon.values['scrobble_movie'], 'true')
        self.assertEqual(self.addon.values['kodi_episode_playcount'], 'false')
        self.assertEqual(wp.reconcile(self.p, True, True, self.addon), '')       # and it stays that way: nothing pauses Trakt again
        self.assertEqual(wc.resolve(self.p, True, True), wc.TRAKT)

    def test_simkl_signing_out_puts_trakt_back(self):
        self.paused()
        wc.write(self.p, wc.SIMKL)
        self.assertEqual(wp.reconcile(self.p, True, False, self.addon), 'restored')
        self.assertTrue(all(self.addon.values[k] == 'true' for k in wp.KEYS))
        self.assertFalse(wp.is_paused(self.p))

    def test_the_simkl_page_sign_out_restores_trakt(self):
        self.paused()
        old = wp.kodi_state
        wp.kodi_state = lambda: (self.addon, True, False)
        self.addCleanup(setattr, wp, 'kodi_state', old)

        class Api(object):
            def sign_out(self, profile):
                return True
        notes = []
        self.assertTrue(simkl_page_ui.sign_out(self.p, lambda *a: notes.append(a), Api()))
        self.assertFalse(wp.is_paused(self.p))
        self.assertTrue(all(self.addon.values[k] == 'true' for k in wp.KEYS))

    def test_tapping_the_services_pauses_and_restores_through_the_choice(self):
        old = wp.kodi_state
        state = [True, True]
        wp.kodi_state = lambda: (self.addon, state[0], state[1])
        self.addCleanup(setattr, wp, 'kodi_state', old)
        wc.write(self.p, wc.TRAKT)
        self.assertEqual(wc.tap(self.p, wc.SIMKL, True, True), wc.SIMKL)             # Simkl turned on: Trakt is paused
        self.assertTrue(wp.is_paused(self.p))
        self.assertTrue(all(self.addon.values[k] == 'false' for k in wp.KEYS))
        self.assertEqual(wc.tap(self.p, wc.TRAKT, True, True), wc.TRAKT)             # Trakt turned back on: restored
        self.assertFalse(wp.is_paused(self.p))
        self.assertTrue(all(self.addon.values[k] == 'true' for k in wp.KEYS))
        wc.tap(self.p, wc.SIMKL, True, True)
        wc.set_active(self.p, wc.TRAKT)
        self.assertFalse(wp.is_paused(self.p))

    def test_it_is_quiet_without_kodi(self):
        self.assertEqual(wp.apply(self.p), '')
        wc.set_active(self.p, wc.SIMKL)
        self.assertEqual(wc.read(self.p), wc.SIMKL)


class Switches(Base):
    def test_the_four_switches_map_to_the_named_keys(self):
        self.assertEqual(wp.MARK, ('scrobble_movie', 'scrobble_episode'))
        self.assertEqual(wp.RESUME, ('trakt_movie_playback', 'trakt_episode_playback'))
        self.assertEqual(wp.IMPORT, ('kodi_movie_playcount', 'kodi_episode_playcount'))
        for key, keys in (('mark', wp.MARK), ('resume', wp.RESUME), ('import', wp.IMPORT)):
            self.assertTrue(ui.get(self.p, key, self.addon))
            self.assertFalse(ui.flip(self.p, key, self.addon))
            self.assertEqual([self.addon.values[k] for k in keys], ['false', 'false'])
            self.assertEqual(sum(1 for k in wp.KEYS if self.addon.values[k] == 'false'), 2, key)      # no other key moved
            self.assertTrue(ui.flip(self.p, key, self.addon))
        self.assertTrue(all(self.addon.values[k] == 'true' for k in wp.KEYS))

    def test_trakt_lists_on_home_is_the_apps_own_flag_and_changes_no_trakt_or_tmdb_setting(self):
        self.assertTrue(ui.get(self.p, 'home_lists'))                # on, as Home is today
        self.assertFalse(ui.flip(self.p, 'home_lists', self.addon))
        self.assertFalse(trakt_settings.get(self.p, 'home_lists'))
        self.assertEqual(self.addon.writes, [])
        self.assertTrue(ui.flip(self.p, 'home_lists', self.addon))

    def test_edits_while_paused_change_the_saved_copy_not_the_live_flags(self):
        self.paused()
        self.addon.writes.clear()
        self.assertTrue(ui.get(self.p, 'resume', self.addon))        # shows the saved copy (true), not the live flags (false)
        self.assertFalse(ui.flip(self.p, 'resume', self.addon))
        self.assertEqual(self.addon.writes, [])
        self.assertEqual(wp.saved(self.p)['trakt_movie_playback'], 'false')
        self.assertEqual(wp.saved(self.p)['scrobble_movie'], 'true')
        self.assertTrue(wp._load(self.p)['armed'])
        self.assertTrue(all(self.addon.values[k] == 'false' for k in wp.KEYS))
        wc.write(self.p, wc.TRAKT)
        wp.reconcile(self.p, True, True, self.addon)                  # Trakt back: the edit is what comes back
        self.assertEqual([self.addon.values[k] for k in wp.RESUME], ['false', 'false'])
        self.assertEqual(self.addon.values['scrobble_movie'], 'true')

    def test_props_in_use_and_paused(self):
        trakt_settings.mark_synced(self.p, 1000)
        on = ui.props(self.p, now=1060, addon_=self.addon, name='user_a', use='trakt')
        self.assertEqual((on['card.name'], on['card.line'], on['card.state']), ('user_a', 'In use \u00b7 last sync 1 min ago', 'on'))
        self.assertEqual(on['row.1.show'], '')
        self.assertEqual([on['row.%d.name' % n] for n in range(2, 8)], ['Mark what I watch', 'Resume points', 'Import watched history', 'Trakt lists on Home', 'Sync now', 'Sign out'])
        self.assertEqual(on['row.5.sub'], 'Watchlist, Up next, Recommended')
        self.assertEqual((on['row.6.dim'], on['sync.head']), ('', 'Sync'))
        self.paused()
        off = ui.props(self.p, addon_=self.addon, name='user_a', use='simkl')
        self.assertEqual((off['card.line'], off['card.state'], off['row.1.show'], off['row.1.name'], off['row.1.sub'], off['row.1.on']), ('Paused \u00b7 Simkl is in use', 'paused', 'true', 'Use Trakt', 'Pauses Simkl', 'off'))
        self.assertEqual((off['row.2.on'], off['row.6.dim'], off['sync.head']), ('on', 'true', 'Sync \u00b7 when in use'))      # the saved copy is shown, Sync now waits

    def test_use_trakt_tap_switches_back(self):
        old = wp.kodi_state
        wp.kodi_state = lambda: (self.addon, True, True)
        self.addCleanup(setattr, wp, 'kodi_state', old)
        self.paused()
        ui.tap(ui.USE, self.p, None, lambda *a: None, self.addon, trakt=True, simkl=True)
        self.assertEqual(wc.read(self.p), wc.TRAKT)
        self.assertFalse(wp.is_paused(self.p))


class SyncAndSignOut(Base):
    def test_sync_now_asks_trakts_own_sync_only_while_in_use(self):
        ran, notes = [], []
        self.assertTrue(ui.sync_now(self.p, lambda *a: notes.append(a), ran.append, use='trakt'))
        self.assertEqual(ran, ['RunScript(script.trakt,action=sync)'])
        self.assertGreater(trakt_settings.last_sync(self.p), 0)
        self.assertFalse(ui.sync_now(self.p, lambda *a: notes.append(a), ran.append, use='simkl'))
        self.assertEqual(len(ran), 1)

    def test_sign_out_asks_first_and_clears_only_trakts_own_sign_in(self):
        asked, notes = [], []
        choose = lambda spec: asked.append(spec) or 1                 # Cancel
        self.assertEqual(ui.tap(ui.SIGN_OUT, self.p, choose, lambda *a: notes.append(a), self.addon), '')
        self.assertEqual(self.addon.writes, [])
        self.assertEqual(asked[0]['heading'], 'Sign out of Trakt?')
        self.assertTrue(asked[0]['rows'][0]['danger'])
        self.assertEqual(ui.tap(ui.SIGN_OUT, self.p, lambda spec: 0, lambda *a: notes.append(a), self.addon), 'close')
        self.assertEqual(sorted(self.addon.writes), [('authorization', ''), ('user', '')])
        self.assertFalse(ui.trakt_signed(self.addon))
        self.assertEqual(notes[-1][1], 'Signed out of Trakt')

    def test_sign_out_while_paused_puts_the_flags_back_first_and_leaves_simkl(self):
        self.paused()
        trakt_settings.set(self.p, 'home_lists', False)
        self.assertTrue(ui.sign_out(self.p, lambda *a: None, self.addon))
        self.assertTrue(all(self.addon.values[k] == 'true' for k in wp.KEYS))
        self.assertFalse(wp.is_paused(self.p))
        self.assertEqual(self.addon.values['authorization'], '')
        self.assertEqual(wc.resolve(self.p, False, True), wc.SIMKL)    # Simkl is untouched and is now the one in use

    def test_the_account_row_opens_the_page(self):
        svc = next(s for s in accounts.SERVICES if s['key'] == 'trakt')
        self.assertEqual(svc['manage'], 'RunScript(service.kodi.ios.bootstrap,trakt_page)')
        self.assertEqual(svc['sign_in'], 'RunScript(script.trakt,action=auth_info)')


class Gates(Base):
    class Api(object):
        Problem = simkl_api.Problem

        def __init__(self):
            self.calls = []

        def signed_in(self, profile):
            return True

        def add_history(self, *a):
            self.calls.append(a)

        def scrobble(self, *a):
            self.calls.append(a)

    def setUp(self):
        Base.setUp(self)
        self.old = sy.trakt_signed
        sy.trakt_signed = lambda: True
        self.addCleanup(setattr, sy, 'trakt_signed', self.old)
        self.api = self.Api()

    def test_simkl_acts_only_while_it_is_the_service_in_use(self):
        movie = {'kind': 'movie', 'tmdb': '603'}
        wc.write(self.p, wc.TRAKT)
        self.assertEqual(sy.on_finished(self.p, movie, self.api, 99), 'skipped')
        self.assertEqual(sy.scrobble(self.p, 'start', movie, 10, self.api), 'skipped')
        self.assertEqual(sy.run_cycle(self.p, self.api, None), 'paused')
        self.assertEqual(self.api.calls, [])
        wc.write(self.p, wc.SIMKL)
        self.assertEqual(sy.on_finished(self.p, movie, self.api, 99), 'marked')
        self.assertEqual(sy.scrobble(self.p, 'start', movie, 10, self.api), 'ok')

    def test_the_player_hook_is_quiet_while_trakt_is_in_use(self):
        wc.write(self.p, wc.TRAKT)
        runtime = sy.Runtime(self.p, self.api, None, lambda: None, spawn=lambda fn: fn())
        runtime.event('Player.OnAVStart')
        self.assertIsNone(runtime.item)


class Rows(unittest.TestCase):
    PATHS = {'watchlist': 'plugin://plugin.video.themoviedb.helper/?info=trakt_watchlist&tmdb_type=movie',
             'reco': 'plugin://plugin.video.themoviedb.helper/?info=trakt_becauseyouwatched&tmdb_type=tv',
             'trending': 'plugin://plugin.video.themoviedb.helper/?info=trakt_trending&tmdb_type=movie',
             'other': 'plugin://plugin.video.themoviedb.helper/?info=popular&tmdb_type=movie'}

    def rows(self):
        return [{'label': k, 'path': v} for k, v in self.PATHS.items()]

    def test_lists_off_hides_only_the_trakt_lists_and_on_brings_back_only_those(self):
        off, changed = trakt_rows.apply_lists(self.rows(), False)
        self.assertTrue(changed)
        self.assertEqual([r['label'] for r in off if not rows_editor.is_on(r)], ['watchlist', 'reco'])      # trending needs no sign-in and is not a "list"
        shown, changed = trakt_rows.apply_lists(off, True)
        self.assertTrue(changed)
        self.assertEqual(shown, self.rows())

    def test_a_row_the_person_turned_off_stays_off(self):
        mine = [{'label': 'w', 'path': self.PATHS['watchlist'], 'disabled': 'true'}]
        self.assertEqual(trakt_rows.apply_lists(mine, True), (mine, False))
        self.assertEqual(trakt_rows.apply_lists(mine, False), (mine, False))

    def test_sync_reads_the_flag_and_changes_no_tmdb_setting(self):
        with tempfile.TemporaryDirectory() as profile:
            rows_editor.save(profile, 'homewidgets', self.rows())
            trakt_settings.set(profile, 'home_lists', False)
            self.assertEqual(trakt_rows.sync(profile, True), ['homewidgets'])
            hidden = [r['label'] for r in rows_editor.load(profile, 'homewidgets') if not rows_editor.is_on(r)]
            self.assertEqual(hidden, ['watchlist', 'reco'])
            trakt_settings.set(profile, 'home_lists', True)
            self.assertEqual(trakt_rows.sync(profile, True), ['homewidgets'])
            self.assertEqual(rows_editor.load(profile, 'homewidgets'), self.rows())
            self.assertEqual(trakt_rows.sync(profile, True), [])
            self.assertFalse((Path(profile) / 'addon_data/plugin.video.themoviedb.helper').exists())

    def test_signed_out_still_hides_even_with_lists_on(self):
        with tempfile.TemporaryDirectory() as profile:
            rows_editor.save(profile, 'homewidgets', self.rows())
            self.assertEqual(trakt_rows.sync(profile, False), ['homewidgets'])
            self.assertEqual([r['label'] for r in rows_editor.load(profile, 'homewidgets') if not rows_editor.is_on(r)], ['reco'])      # the existing sign-in hiding (trakt_rows.NEEDS) is unchanged


class Layouts(unittest.TestCase):
    def test_phone_and_windows_carry_the_window_contract(self):
        props = ['card.name', 'card.line', 'card.state', 'sync.head', 'row.1.show'] + ['row.%d.%s' % (n, k) for n in range(1, 8) for k in ('name', 'sub', 'kind', 'on', 'dim', 'tint', 'icon')]
        for name, text in (('phone', settings_page.trakt_page(portrait)), ('windows', win_trakt.page())):
            root = ET.fromstring(text.split('\n', 1)[1] if text.startswith('<?xml') else text)
            ids = [e.get('id') for e in root.iter('control') if e.get('id')]
            self.assertEqual(len(ids), len(set(ids)), name)
            for ident in ('9001', '9611', '9612', '9613', '9614', '9615', '9616', '9617'):
                self.assertIn(ident, ids, name)
            self.assertEqual(root.findtext('defaultcontrol'), '9612')      # Use Trakt (9611) is hidden while in use; the page opens on the first switch (trakt_page.py focuses 9611 when paused)
            for prop in props:
                self.assertIn('Window().Property(%s)' % prop, text, '%s lacks %s' % (name, prop))
            for word in ('toggle_on.png', 'toggle_off.png', 'FFFF453A', 'brand_trakt.png'):
                self.assertIn(word, text, name)
            self.assertNotIn('[B]S[/B]', text)
        self.assertIn('portrait/IOSTrakt.xml', settings_page.files(portrait, lambda n: '<window><controls /></window>'.encode()))

    def test_registered_and_installed(self):
        default = load('default_t', 'migration/bundled-bootstrap/default.py')
        self.assertIn('trakt_page', default.PAGES)
        self.assertTrue((BOOT / 'trakt_page.py').is_file())
        self.assertIn('traktpage.py', (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin) / '1080i').mkdir()
            self.assertEqual(win_trakt.install(skin), ['IOSTrakt.xml'])
            self.assertEqual(win_trakt.install(skin), [])


if __name__ == '__main__':
    unittest.main()

"""DEC-103: the pill switches on the Accounts page (docs/design/debrid-choice-mockups.html): which signed-in service is used."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap'))
import accounts  # noqa: E402
import debrid_choice as dc  # noqa: E402
import debrid_pick  # noqa: E402


class Svc(object):
    def __init__(self, name):
        self.name = name


BOTH = [Svc('debrid'), Svc('torbox')]


class Choice(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_default_is_alldebrid_only_when_both_signed_in(self):
        self.assertEqual([s.name for s in dc.apply(BOTH, self.p)], ['debrid'])

    def test_torbox_and_off(self):
        dc.write('torbox', self.p)
        self.assertEqual([s.name for s in dc.apply(BOTH, self.p)], ['torbox'])
        dc.write('off', self.p)
        self.assertEqual(dc.apply(BOTH, self.p), [])

    def test_off_means_none_even_with_one_service_signed_in(self):
        dc.write('off', self.p)
        self.assertEqual(dc.apply(BOTH[1:], self.p), [])        # the switch of the only service can be turned off: Kodi then uses no debrid (Version 1.1)
        dc.write('debrid', self.p)
        self.assertEqual([s.name for s in dc.apply(BOTH[1:], self.p)], ['torbox'])      # the saved one is not signed in: the one that is
        self.assertEqual(dc.apply([], self.p), [])

    def test_no_profile_means_no_choice(self):
        self.assertEqual(dc.apply(BOTH, None), BOTH)       # a host test with no Kodi and no folder: nothing is filtered
        self.assertEqual(dc.read('/nonexistent-dir-x/y'), dc.DEFAULT)

    def test_garbage_in_the_file_falls_back_to_the_default(self):
        (Path(self.p) / dc.NAME).write_text('banana')
        self.assertEqual(dc.read(self.p), dc.DEFAULT)
        self.assertFalse(dc.write('banana', self.p))

    def test_taps(self):
        both = ['debrid', 'torbox']
        self.assertEqual(dc.after_tap('debrid', both, 'debrid'), 'off')
        self.assertEqual(dc.after_tap('debrid', both, 'off'), 'debrid')
        self.assertEqual(dc.after_tap('torbox', both, 'off'), 'torbox')
        self.assertEqual(dc.after_tap('torbox', both, 'debrid'), 'debrid')      # greyed: nothing happens
        self.assertEqual(dc.after_tap('debrid', ['debrid'], 'debrid'), 'debrid')  # one service: no pill

    def test_rows_and_notes_use_the_approved_words(self):
        both = ['debrid', 'torbox']
        r = dc.rows(both, 'debrid')
        self.assertEqual((r['debrid']['pill'], r['debrid']['sub']), ('on', 'Signed in · in use'))
        self.assertEqual((r['torbox']['pill'], r['torbox']['sub']), ('dim', 'Turn AllDebrid off to use'))
        r = dc.rows(both, 'torbox')
        self.assertEqual(r['debrid']['sub'], 'Turn TorBox off to use')
        r = dc.rows(both, 'off')
        self.assertEqual((r['debrid']['pill'], r['debrid']['sub']), ('off', 'Signed in · off'))
        self.assertEqual(dc.rows(['torbox'], 'debrid'), {'torbox': {'pill': '', 'sub': 'In use'}})
        self.assertEqual(dc.note(both, 'debrid'), ('✓ Streams and downloads use AllDebrid', 'ok'))
        self.assertEqual(dc.note(both, 'torbox'), ('✓ Streams and downloads use TorBox', 'ok'))
        self.assertEqual(dc.note(both, 'off'), ('Streams use peers. Downloads need a service.', 'grey'))
        self.assertEqual(dc.note(['torbox'], ''), ('✓ Streams and downloads use TorBox', 'ok'))
        self.assertEqual(dc.note([], ''), ('Streams use peers. Downloads need a service.', 'grey'))


def state(signed):
    return {'signed': signed, 'text': '', 'button': '', 'action': ''}


class Page(unittest.TestCase):
    def props(self, ad, tb, choice):
        states = [state(ad), state(tb), state(True), state(True)]
        return accounts.properties(states, 'Master user', '', (), choice)

    def test_the_note_says_who_is_in_use_and_no_pills_are_drawn(self):
        # Version 1.1: the Accounts page has one Debrid services row; the per-service pills moved into the menu (debrid_services)
        for ad, tb, choice, ok in ((True, True, 'debrid', '✓ Streams and downloads use AllDebrid'), (True, True, 'torbox', '✓ Streams and downloads use TorBox'),
                                   (True, False, '', '✓ Streams and downloads use AllDebrid'), (False, True, 'torbox', '✓ Streams and downloads use TorBox'),
                                   (True, True, 'realdebrid', None)):
            p = self.props(ad, tb, choice)
            self.assertEqual((p['acct.1.pill'], p['acct.2.pill'], p['stream.add']), ('', '', 'true'))
            if ok:
                self.assertEqual(p['debrid.status'], ok.replace('\u2713 Streams and downloads use ', '') + ' in use')      # the row says who is in use
        p = self.props(True, True, 'off')
        self.assertEqual((p['debrid.status'], p['debrid.tone']), ('None in use', 'grey'))
        p = self.props(False, False, '')
        self.assertEqual((p['debrid.status'], p['debrid.tone']), ('Not signed in', 'dim'))


class Pool(unittest.TestCase):
    def test_the_drive_queue_adds_only_on_the_chosen_service_but_finds_either(self):
        def svc(name):
            return debrid_pick.Service(name, name, lambda: None, (), lambda e: '', lambda: False)
        pooled = debrid_pick.Pooled([svc('debrid'), svc('torbox')], allowed=['torbox'])
        self.assertEqual([s.name for s in pooled._first()], ['torbox'])
        self.assertEqual(pooled._by_tag('tb:5').name, 'torbox')       # a running TorBox job still finds TorBox
        self.assertEqual(pooled._by_tag('77').name, 'debrid')          # and an AllDebrid one AllDebrid
        self.assertEqual(debrid_pick.Pooled([svc('debrid')], allowed=[])._first(), [])


class DriveQueueFindsTheKey(unittest.TestCase):
    """ISSUE-648: build 1069 handed the drive queue the Kodi profile root, but the keys live in addon_data/service.kodi.ios.bootstrap, so a
    signed-in phone saw nobody signed in and every download said 'account required'."""
    def test_the_key_in_the_add_on_folder_is_found(self):
        import debrid_token
        with tempfile.TemporaryDirectory() as folder:
            self.assertTrue(debrid_token.save_own('key-for-test', folder))
            pooled = debrid_pick.drive_api(folder)
            self.assertEqual([s.name for s in pooled.pool], ['debrid'])
            self.assertEqual(pooled.allowed, ['debrid'])

    def test_service_gives_the_queue_the_add_on_folder_not_the_profile_root(self):
        text = (ROOT / 'migration/bundled-bootstrap/service.py').read_text()
        self.assertIn("debrid_pick.drive_api(profile/'addon_data'/'service.kodi.ios.bootstrap'", text)
        self.assertNotIn('debrid_pick.drive_api(profile,', text)


if __name__ == '__main__':
    unittest.main()

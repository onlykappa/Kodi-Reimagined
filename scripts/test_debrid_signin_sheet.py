"""Owner-approved docs/design/debrid-signin-mockups.html (2026-12-06): the AllDebrid / TorBox code sheet and the Add a service wording."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import debrid_choose_ui  # noqa: E402
import debrid_signin_ui  # noqa: E402
import portrait  # noqa: E402
import signin_dialogs  # noqa: E402
import signin_sheet  # noqa: E402
import torbox_signin_ui  # noqa: E402


class Window(unittest.TestCase):
    def xml(self, spec):
        return signin_dialogs.window(portrait, spec)

    def test_both_sheets_are_written_next_to_the_drive_and_trakt_ones(self):
        names = set(signin_dialogs.files(portrait))
        self.assertTrue({'%s/IOSSignInAllDebrid.xml' % portrait.FOLDER, '%s/IOSSignInTorBox.xml' % portrait.FOLDER} <= names)

    def test_only_open_link_and_cancel_are_offered(self):
        for spec in (signin_dialogs.DEBRID_SIGNIN, signin_dialogs.TORBOX_SIGNIN):
            text = self.xml(spec)
            self.assertIn('Open link', text)
            self.assertIn('[B]Cancel[/B]', text)
            self.assertNotIn('Remind me later', text)
            self.assertNotIn('Get a new code', text)
            self.assertIn('Sign in to', text)
            self.assertIn('YOUR CODE', text)

    def test_drive_and_trakt_keep_their_remind_me_later(self):
        self.assertIn('Remind me later', self.xml(signin_dialogs.DRIVE))
        self.assertIn('Get a new code', self.xml(signin_dialogs.TRAKT))


class Answers(unittest.TestCase):
    def test_the_flows_get_the_answers_they_always_had(self):
        self.assertEqual(signin_sheet.answer(signin_sheet.OPEN, True), 1)
        self.assertIsNone(signin_sheet.answer(signin_sheet.OPEN, False))
        self.assertEqual(signin_sheet.answer(signin_sheet.CANCEL, True), -1)
        self.assertIsNone(signin_sheet.answer(1, True))

    def test_a_spec_without_the_block_goes_to_the_choice_sheet(self):
        seen = []
        self.assertEqual(signin_sheet.choose({'heading': 'x'}, lambda spec: seen.append(spec) or 7), 7)

    def test_a_sheet_that_cannot_open_falls_back_to_the_choice_sheet(self):
        class Broken(object):
            class WindowXMLDialog(object):
                def __init__(self, *a):
                    raise RuntimeError('no skin file')
        spec = debrid_signin_ui.pin_spec('ABCD', can_open=True)
        self.assertEqual(signin_sheet.choose(spec, lambda s: 5, xbmcgui=Broken), 5)


class Closing(unittest.TestCase):
    def test_the_flow_closes_only_the_code_sheet_never_every_dialog(self):
        """PC 2026-12-12: Dialog.Close(all,true) from the worker closed Accounts under the sheet (Kodi dropped to Settings) and left input dead."""
        import threading
        calls = []
        class Gui(object):
            class WindowXMLDialog(object):
                def __init__(self, *a):self.gone = threading.Event()
                def setProperty(self, k, v):pass
                def setFocusId(self, i):pass
                def doModal(self):self.gone.wait(3)
                def close(self):calls.append('sheet.close');self.gone.set()
        spec = debrid_signin_ui.pin_spec('ABCD', can_open=False)
        threading.Timer(0.1, lambda:signin_sheet.close_open_sheet(lambda:calls.append('Dialog.Close(all)'))).start()
        self.assertEqual(signin_sheet.choose(spec, lambda s:5, xbmcgui=Gui), -1)
        self.assertEqual(calls, ['sheet.close'])
        self.assertEqual(signin_sheet._OPEN_SHEETS, [])

    def test_with_no_code_sheet_open_the_fallback_runs(self):
        calls = []
        self.assertFalse(signin_sheet.close_open_sheet(lambda:calls.append('fallback')))
        self.assertEqual(calls, ['fallback'])


class Specs(unittest.TestCase):
    def test_pin_specs_carry_the_code_and_keep_their_rows(self):
        for module, window in ((debrid_signin_ui, 'IOSSignInAllDebrid.xml'), (torbox_signin_ui, 'IOSSignInTorBox.xml')):
            spec = module.pin_spec('721277', can_open=True)
            self.assertEqual(spec['signin']['window'], window)
            self.assertEqual(spec['signin']['code'], '721277')
            self.assertTrue(spec['signin']['can_open'])
            self.assertEqual(len(spec['rows']), 2)
            self.assertEqual(signin_sheet.properties(spec['signin'])['KodiIOS.code'], '721277')

    def test_add_a_service_says_nothing_about_a_backup(self):
        spec = debrid_choose_ui.spec({'alldebrid': True, 'torbox': False})
        text = ' '.join([spec['sub']] + [r['detail'] for r in spec['rows']]).lower()
        self.assertNotIn('backup', text)
        self.assertNotIn('is down', text)
        self.assertIn('nothing switches by itself', text)
        self.assertEqual(spec['button'], 'Not now')


if __name__ == '__main__':
    unittest.main()
